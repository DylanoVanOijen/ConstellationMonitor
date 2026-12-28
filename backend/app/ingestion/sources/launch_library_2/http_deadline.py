"""The deadline of one HTTP attempt (WP6b.3; implementation design
6.11.9.9, decisions (2), (4)-(6) and (8), V1, V3 and V4).

* ``classify_attempt``: the pure decision whether an attempt was in time,
  ran into the deadline, or keeps its existing classification.
* ``HttpAttempt``: the state of one attempt: start and deadline, the
  watchdog timer, a recorded intervention, and the moments of the network
  operations.

All moments come from the real ``time.monotonic``, never from the
injectable clock of the client (6.11.9.9 (8), note 4). This module does no
network or database work.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

import httpx

from app.ingestion.redaction import get_ingestion_logger

logger = get_ingestion_logger("app.ingestion.ll2")

# V1: the longest wait for the timer thread after its cancellation. A
# fixed constant, not a setting.
TIMER_JOIN_SECONDS = 0.05


class AttemptVerdict(StrEnum):
    # The network operation was completed in time.
    IN_TIME = "in_time"
    # ``http_deadline_exceeded`` (the deadline rows of WB-16).
    DEADLINE_EXCEEDED = "http_deadline_exceeded"
    # The existing network classification with the exception type.
    TRANSPORT_ERROR = "transport_error"
    # The deadline does not apply: the error keeps its own classification
    # (heartbeat error, decoding error, Ctrl-C, any other exception).
    UNCHANGED = "unchanged"


class InterventionKind(StrEnum):
    # The watchdog timer fired.
    WATCHDOG = "watchdog"
    # A time limit derived from the remaining deadline expired.
    TIME_LIMIT = "time_limit"


@dataclass(frozen=True)
class Intervention:
    kind: InterventionKind
    at: float


def classify_attempt(
    *,
    deadline_at: float,
    error: BaseException | None = None,
    heartbeat_error: bool = False,
    received_at: float | None = None,
    failed_at: float | None = None,
    intervention_at: float | None = None,
    body_completed_at: float | None = None,
) -> AttemptVerdict:
    """The classification of V4. All moments are on one monotonic clock.

    ``error``: what the client caught, ``None`` for a normal return;
    ``heartbeat_error``: it came from a database heartbeat;
    ``received_at``: when the client received it;
    ``failed_at``: when the network operation failed, if recorded;
    ``intervention_at``: when an intervention was recorded, if any;
    ``body_completed_at``: when the last read needed for the complete body
    returned; ``None`` when the end of the body was not confirmed.

    Exactly at the deadline is not in time.
    """
    if error is None:
        in_time = body_completed_at is not None and body_completed_at < deadline_at
        return AttemptVerdict.IN_TIME if in_time else AttemptVerdict.DEADLINE_EXCEEDED
    if heartbeat_error or not isinstance(error, httpx.TransportError):
        return AttemptVerdict.UNCHANGED
    # Without a recorded failed operation the moment of receipt counts.
    moment = failed_at if failed_at is not None else received_at
    if moment is None:
        raise ValueError("a transport error needs failed_at or received_at")
    if moment >= deadline_at:
        return AttemptVerdict.DEADLINE_EXCEEDED
    # Only an intervention recorded before the failure can be its cause.
    if intervention_at is not None and intervention_at < moment:
        return AttemptVerdict.DEADLINE_EXCEEDED
    return AttemptVerdict.TRANSPORT_ERROR


class HttpAttempt:
    """One HTTP attempt; the deadline starts when the object is made.

    ``on_expire`` breaks off the network operation. It runs on the timer
    thread, after the intervention was recorded and outside the lock of
    this object, so it cannot block ``stop``. It must not wait, and it may
    still run just after ``stop`` returned: its owner must accept that.

    ``tracks_reads``: the transport reports its socket reads
    (``record_read``). False only for an injected test transport; then the
    moment at which the end of the body is confirmed counts instead.
    """

    def __init__(self, seconds: float, *, on_expire: Callable[[], None] | None = None,
                 tracks_reads: bool = True):
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("the deadline must be a positive number of seconds")
        self.started_at = time.monotonic()
        self.deadline_at = self.started_at + seconds
        self._on_expire = on_expire
        self._tracks_reads = tracks_reads
        # Guards the state below; held only for assignments, never while
        # waiting or calling out.
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._stopped = False
        self._intervention: Intervention | None = None
        self._last_read_at: float | None = None
        self._failed_at: float | None = None
        self._body_completed_at: float | None = None

    # --- Deadline and watchdog ---------------------------------------------

    def remaining(self) -> float:
        """Seconds until the deadline, never negative."""
        return max(0.0, self.deadline_at - time.monotonic())

    def expired(self) -> bool:
        return time.monotonic() >= self.deadline_at

    def start(self) -> None:
        """Start the watchdog timer (once)."""
        with self._lock:
            if self._timer is not None or self._stopped:
                raise RuntimeError("the watchdog of an attempt starts only once")
            timer = threading.Timer(self.remaining(), self._fire)
            timer.name = "ll2-http-watchdog"
            timer.daemon = True
            timer.start()
            self._timer = timer

    def stop(self) -> bool:
        """End the watchdog; may be called more than once. Waits at most
        ``TIMER_JOIN_SECONDS``. Returns whether the timer thread has ended;
        if not, ``watchdog_running`` tells later, without waiting."""
        with self._lock:
            self._stopped = True
            timer = self._timer
        if timer is None:
            return True
        timer.cancel()
        if timer is not threading.current_thread():
            timer.join(TIMER_JOIN_SECONDS)
        if timer.is_alive():
            logger.warning("LL2 HTTP watchdog: the timer thread did not end in time")
            return False
        return True

    @property
    def watchdog_running(self) -> bool:
        timer = self._timer
        return timer is not None and timer.is_alive()

    @property
    def intervention(self) -> Intervention | None:
        return self._intervention

    def record_intervention(self, kind: InterventionKind) -> bool:
        """Record an intervention *before* it is carried out. The first one
        counts; False when there already is one or the attempt was
        stopped."""
        with self._lock:
            if self._stopped or self._intervention is not None:
                return False
            self._intervention = Intervention(kind, time.monotonic())
            return True

    def _fire(self) -> None:
        self.record_intervention(InterventionKind.WATCHDOG)
        # Also after an earlier intervention of another kind: the network
        # operation may still be running.
        with self._lock:
            if self._stopped:
                return
        if self._on_expire is None:
            return
        try:
            self._on_expire()
        except Exception as exc:  # noqa: BLE001 - only the type, never the text
            logger.error("LL2 HTTP watchdog: breaking off failed: error=%s",
                         type(exc).__name__)

    # --- Moments of the network operations -----------------------------------

    def record_read(self) -> None:
        """Directly after a socket read returned."""
        now = time.monotonic()
        with self._lock:
            self._last_read_at = now
            self._failed_at = None

    def record_success(self) -> None:
        """Directly after another network operation succeeded. A failure
        that was overcome (an address that did not answer, a write error
        that httpcore ignores) no longer counts."""
        with self._lock:
            self._failed_at = None

    def record_failure(self) -> None:
        """Directly after a network operation failed; the last one counts."""
        now = time.monotonic()
        with self._lock:
            self._failed_at = now

    def confirm_body_complete(self) -> None:
        """The HTTP library confirmed the end of the body. The moment of the
        last socket read counts, not this later moment."""
        now = time.monotonic()
        with self._lock:
            self._body_completed_at = self._last_read_at if self._tracks_reads else now

    # --- Decision ------------------------------------------------------------

    def verdict(self, error: BaseException | None = None, *,
                heartbeat_error: bool = False) -> AttemptVerdict:
        """Classify the attempt (V4). Call it first when the client receives
        ``error`` or the normal return, before any clean-up."""
        received_at = time.monotonic()
        with self._lock:
            intervention = self._intervention
            failed_at = self._failed_at
            body_completed_at = self._body_completed_at
        return classify_attempt(
            deadline_at=self.deadline_at,
            error=error,
            heartbeat_error=heartbeat_error,
            received_at=received_at,
            failed_at=failed_at,
            intervention_at=None if intervention is None else intervention.at,
            body_completed_at=body_completed_at,
        )
