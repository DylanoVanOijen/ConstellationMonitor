"""A small, testable HTTP client for the Launch Library 2 API (2.3.0).

* ``httpx`` with explicit timeouts, no redirects, and an injectable
  transport (tests use ``httpx.MockTransport``; no real requests).
* GET only. Retries: network errors and 502/503/504 up to 3 attempts,
  500 once more, exponential backoff with jitter. No retry on
  400/401/403/404.
* 429: ``Retry-After`` when present, otherwise ``/api-throttle/``
  (``next_use_secs``); waits up to ``max_rate_limit_wait_seconds`` while
  calling ``on_wait`` (heartbeats), beyond that ``LL2RateLimitError``.
* Every request is an ``LL2Request`` of the central builder
  (``request_builder``; D34, decisions 147-150): the stored parameters,
  the path and the query come from one validated representation, and
  retries reuse it. A ``next`` URL is never followed: the next page is
  rebuilt from the original request plus the validated offset.
* The API key is sent as ``Authorization: Token <key>`` to the
  configured host only and never appears in logs or error messages.

Request governance (WP6a; implementation design 6.12.9, 9.4-9.6; D33,
decisions 131, 136, 138; D34, decisions 144, 146). Per HTTP attempt::

    _count_request()          (budget; a refused budget creates no row)
    before_attempt()          (the importer's committed heartbeat)
    control A                 (the importer's session outside a transaction)
    register.plan()           (row ``planned``)
    register.gate()           (row ``sending``, committed)
    control B                 (importer and register sessions outside a
                               transaction; else ``transport_error``,
                               not delivered, ``transport_not_started``)
    begin the attempt         (own deadline and watchdog, WP6b.3)
    send, headers, body       (streamed; ``on_body_progress`` heartbeats)
    network status            (6.11.9.9 (8), V4), stop the watchdog, close
    register.finish_*()       (exactly one finalisation per attempt)

The client itself performs no database work: the heartbeat and the
session check are callables of the importer, and the register owns its
own session. ``seal()`` refuses every later attempt in-process.

Without an injected transport the client uses ``DeadlineTransport``: one
hard deadline per HTTP attempt (``http_deadline_seconds``) over DNS,
connect, TLS, request, headers and body; HTTPS and HTTP/1.1 only, no
keep-alive and no proxy (6.11.9.9).
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Protocol

import httpx

from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.requests.errors import (
    RequestGateRefused,
    RequestParameterError,
    RequestRegisterConfigurationError,
    RequestRegisterInvariantError,
    RequestRegisterSealed,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.register import FinishOutcome, GateResult, RequestHandle
from app.ingestion.requests.vocabulary import (
    REASON_IMPORT_RUN_NOT_RUNNING,
    REASON_UNRESOLVED_REQUEST,
    SUMMARY_ALREADY_RECOVERED,
)
from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.config import LL2Settings
from app.ingestion.sources.launch_library_2.errors import (  # noqa: F401 (re-exported)
    LL2AuthenticationError,
    LL2BudgetExceededError,
    LL2ClientError,
    LL2ConfigurationError,
    LL2ImportRunNotRunningError,
    LL2NetworkError,
    LL2NextPageLimitError,
    LL2ParseError,
    LL2RateLimitError,
    LL2RequestConfigurationError,
    LL2RequestGateRefusedError,
    LL2RequestGovernanceError,
    LL2RequestRegisterError,
    LL2SourceError,
    UnsafeNextUrlError,
)
from app.ingestion.sources.launch_library_2.http_deadline import (
    AttemptVerdict,
    HttpAttempt,
)
from app.ingestion.sources.launch_library_2.http_transport import DeadlineTransport
from app.ingestion.sources.launch_library_2.request_builder import (  # noqa: F401
    LL2Request,
    validate_next_url,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LL2Page,
    LL2ResponseError,
    parse_page,
)

logger = get_ingestion_logger("app.ingestion.ll2")

NETWORK_RETRY_STATUSES = frozenset({502, 503, 504})
MAX_ATTEMPTS = 3
MAX_ATTEMPTS_ON_500 = 2
MAX_CONSECUTIVE_RATE_LIMITS = 5
DEFAULT_RATE_LIMIT_WAIT_SECONDS = 60
HEARTBEAT_INTERVAL_SECONDS = 60
BACKOFF_BASE_SECONDS = 1.0

# The one place for httpx exception types proven (by test evidence) to
# occur before any byte of the request was sent (9.4, decision 72; LL2-13
# to verify). Until a type is proven it is recorded as possibly
# delivered; none is proven yet.
PROVEN_NOT_SENT: frozenset[type[BaseException]] = frozenset()

# Fixed summary of a request finalised by a failed control B (D34,
# decision 146).
SUMMARY_TRANSPORT_NOT_STARTED = "transport_not_started"
SUMMARY_IMPORT_RUN_NOT_RUNNING = "import_run_not_running"

_LISTING_TYPES = frozenset({
    "launch_window_list", "launch_count", "launch_next_page",
    "launch_id_lookup", "launch_scope_check",
})


class LL2RequestRegistrar(Protocol):
    """What the client needs of ``RequestRegister`` (9.2). Production
    code passes the real register; unit tests an in-memory fake."""

    account_scope_key: str

    def plan(self, request_type: str, parameters: Any, *,
             retry_of: RequestHandle | None = None,
             retry_reason: str | None = None) -> RequestHandle: ...

    def gate(self, handle: RequestHandle) -> GateResult: ...

    def finish_completed(self, handle: RequestHandle, *, http_status: int,
                         body_status: str, category: str | None = None,
                         summary: str | None = None,
                         records_received: int | None = None) -> FinishOutcome: ...

    def finish_transport_error(self, handle: RequestHandle, *, possibly_delivered: bool,
                               category: str = "network",
                               summary: str | None = None) -> FinishOutcome: ...

    def finish_unknown(self, handle: RequestHandle, *,
                       summary: str | None = None) -> FinishOutcome: ...

    def mark_not_sent(self, handle: RequestHandle, *, category: str,
                      summary: str | None = None) -> FinishOutcome: ...

    def in_transaction(self) -> bool: ...


@dataclass(frozen=True)
class LL2PageResponse:
    page: LL2Page
    server_date: datetime | None


@dataclass(frozen=True)
class _Response:
    """A completely read response (headers and body)."""

    status_code: int
    headers: httpx.Headers
    content: bytes

    def json(self) -> Any:
        return json.loads(self.content)


class _NetworkFailure(Exception):
    """Internal: an attempt ended with a transport error (before or
    during the body) or ran into its deadline; carries the finalised
    handle for the retry and the summary of the request row, which the
    run-level message repeats (6.11.9.9 (8), V3)."""

    def __init__(self, handle: RequestHandle, summary: str, cause: str | None):
        self.handle = handle
        self.summary = summary
        self.cause = cause              # exception type, for the technical log


class _BodyStream(httpx.SyncByteStream):
    """httpx closes a response by itself at the end of its body, before the
    client has determined the network status. This postpones that until
    ``release``, so an error while closing cannot look like a read error."""

    def __init__(self, stream: Any):
        self._stream = stream

    def __iter__(self) -> Iterator[bytes]:
        yield from self._stream

    def release(self) -> None:
        self._stream.close()


def _retry_after_seconds(response: Any) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        return None
    return max(0.0, (moment - datetime.now(timezone.utc)).total_seconds())


def _server_date(response: Any) -> datetime | None:
    value = response.headers.get("Date")
    if not value:
        return None
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def _status_category(status: int) -> str | None:
    """The request error category of a response with a complete body
    (9.4); ``None`` for a success (200, and 404 where it is an answer)."""
    if status in (200, 404):
        return None
    if status == 429:
        return "rate_limit"
    if status in (401, 403):
        return "authentication"
    if status == 400:
        return "configuration"
    return "source_error"


class LL2Client:
    def __init__(
        self,
        settings: LL2Settings,
        *,
        register: LL2RequestRegistrar,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        on_wait: Callable[[], None] | None = None,
        before_attempt: Callable[[], None] | None = None,
        on_body_progress: Callable[[], None] | None = None,
        importer_in_transaction: Callable[[], bool] | None = None,
        jitter: Callable[[], float] = random.random,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        if register is None:
            raise TypeError("LL2Client needs a request register (9.2)")
        self.settings = settings
        headers = {"User-Agent": settings.user_agent, "Accept": "application/json"}
        if settings.api_key:
            headers["Authorization"] = f"Token {settings.api_key}"
        if transport is None:
            transport = DeadlineTransport()
        # None: an injected test transport without a watchdog.
        self._deadline = transport if isinstance(transport, DeadlineTransport) else None
        self._http = httpx.Client(
            base_url=settings.base_url,
            headers=headers,
            timeout=httpx.Timeout(
                settings.read_timeout_seconds,
                connect=settings.connect_timeout_seconds,
            ),
            follow_redirects=False,
            transport=transport,
        )
        self._register = register
        self._sleep = sleep
        self._on_wait = on_wait
        self._before_attempt = before_attempt
        self._on_body_progress = on_body_progress
        self._importer_in_transaction = importer_in_transaction
        self._jitter = jitter
        self._monotonic = monotonic
        self._sealed = False
        self._heartbeat_error: BaseException | None = None
        self.request_count = 0

    def close(self) -> None:
        """Also closes the transport and with it the network backend and
        the DNS resolver."""
        self._http.close()

    def __enter__(self) -> LL2Client:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @property
    def watchdog_active(self) -> bool:
        """Whether every attempt of this client runs under the watchdog of
        ``DeadlineTransport`` (6.11.9.9 (8), V2); False for another,
        injected transport. An indicator only: nothing is refused here."""
        return self._deadline is not None

    @property
    def sealed(self) -> bool:
        return self._sealed

    def seal(self) -> None:
        """No new transport action after this (6.12.2). The client sends
        one request at a time, so when the importer seals it no attempt
        is in flight."""
        self._sealed = True

    # --- Public API ------------------------------------------------------

    def list_launches(self, request: LL2Request) -> LL2PageResponse:
        """A listing, count, id lookup or scope check built by the
        builder."""
        if not isinstance(request, LL2Request) or request.request_type not in _LISTING_TYPES:
            raise LL2RequestGovernanceError("list_launches needs a listing LL2Request")
        response = self._request(request)
        return LL2PageResponse(self._page(response), _server_date(response))

    def next_page(self, original: LL2Request, next_url: str) -> tuple[LL2Request, LL2PageResponse]:
        """The page behind ``next_url``, rebuilt from ``original`` (never
        followed literally; D34, decision 150). Returns the rebuilt
        request (the original of the page after it) and the page."""
        request = build.next_page(original, next_url, host=self.settings.host)
        response = self._request(request)
        return request, LL2PageResponse(self._page(response), _server_date(response))

    def get_launch(self, launch_id: str) -> dict[str, Any] | None:
        """The detail endpoint (no filters); None when LL2 answers 404."""
        response = self._request(build.detail(launch_id), allow_404=True)
        if response is None:
            return None
        data = self._json(response)
        if not isinstance(data, dict):
            raise LL2ParseError("Unexpected Launch Library 2 launch detail shape")
        return data

    def throttle_status(self) -> dict[str, Any] | None:
        """``/api-throttle/`` (does not count against the LL2 limit per
        the LL2 FAQ; not counted in ``request_count``); None when
        unavailable. Registered and gated like every request (9.5): a
        gate refusal while the own run is running means "unavailable"
        (D14); an ended own run raises ``LL2ImportRunNotRunningError``
        (decision 87)."""
        request = build.throttle_status()
        handle = self._prepare(request, None, None, throttle=True)
        if handle is None:
            return None
        try:
            response = self._transport(handle, request)
        except _NetworkFailure:
            return None
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        try:
            data = response.json()
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    # --- Internals ---------------------------------------------------------

    def _page(self, response: _Response) -> LL2Page:
        try:
            return parse_page(self._json(response))
        except LL2ResponseError as exc:
            raise LL2ParseError(str(exc)) from None

    @staticmethod
    def _json(response: _Response) -> Any:
        try:
            return response.json()
        except ValueError:
            raise LL2ParseError(
                "Launch Library 2 returned invalid JSON"
            ) from None

    def _count_request(self) -> None:
        self.request_count += 1
        if self.request_count > self.settings.max_requests_per_run:
            raise LL2BudgetExceededError(
                "Request budget per run exceeded "
                f"({self.settings.max_requests_per_run})"
            )

    def _backoff(self, attempt: int) -> None:
        self._sleep(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)) + self._jitter())

    def _wait(self, seconds: float) -> None:
        remaining = seconds
        while remaining > 0:
            if self._on_wait is not None:
                self._on_wait()
            chunk = min(remaining, HEARTBEAT_INTERVAL_SECONDS)
            self._sleep(chunk)
            remaining -= chunk
        if self._on_wait is not None:
            self._on_wait()

    def _rate_limit_wait(self, response: _Response) -> float:
        wait = _retry_after_seconds(response)
        if wait is None:
            status = self.throttle_status()
            next_use = status.get("next_use_secs") if status else None
            if isinstance(next_use, int | float) and not isinstance(next_use, bool):
                wait = float(max(next_use, 0))
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS if wait is None else wait

    # --- Request governance -------------------------------------------------

    @contextmanager
    def _governed(self) -> Iterator[None]:
        """Map register errors to client errors (9.6; 5.1.2, decisions
        114, 115, 117-119); the invariant error before the general
        ``RequestRegisterUnavailable`` mapping."""
        try:
            yield
        except RequestRegisterInvariantError as exc:
            raise LL2RequestGovernanceError(
                f"Request register invariant violation ({exc.summary})") from exc
        except RequestRegisterUnavailable as exc:
            if exc.summary == SUMMARY_ALREADY_RECOVERED:
                raise LL2ImportRunNotRunningError(
                    "The request was already recovered by fail-stale; it was not "
                    "sent.") from exc
            raise LL2RequestRegisterError(
                f"Request register unavailable ({exc.summary})") from exc
        except RequestRegisterConfigurationError as exc:
            raise LL2RequestConfigurationError(str(exc)) from exc
        except RequestRegisterSealed as exc:
            raise LL2RequestGovernanceError(str(exc)) from exc
        except RequestParameterError as exc:
            raise LL2RequestGovernanceError(str(exc)) from exc

    def _check_outcome(self, outcome: object) -> None:
        """Decision 136: a request already recovered stops the run's
        processing (decision 81 report); no second finalisation."""
        if outcome == FinishOutcome.ALREADY_RECOVERED:
            raise LL2ImportRunNotRunningError(
                "A request of this run was already finalised by recovery "
                "(fail-stale); processing stopped.")
        if outcome != FinishOutcome.FINISHED:
            raise LL2RequestGovernanceError("unexpected finalisation outcome")

    def _finish(self, call: Callable[[], object]) -> None:
        with self._governed():
            outcome = call()
        self._check_outcome(outcome)

    def _finish_quietly(self, call: Callable[[], object]) -> None:
        """A finalisation while another exception propagates: that
        exception is never replaced (9.4); a failure here only logs."""
        try:
            call()
        except Exception as exc:  # noqa: BLE001 - must not mask the cause
            logger.error(
                "LL2 request finalisation failed while another error "
                "propagates: error=%s", type(exc).__name__,
            )

    def _prepare(self, request: LL2Request, retry_of: RequestHandle | None,
                 retry_reason: str | None, *, throttle: bool = False) -> RequestHandle | None:
        """Heartbeat, control A, ``plan`` and ``gate`` of one attempt;
        returns the ``sending`` handle (``None``: a throttle request
        refused while the own run is running, D14)."""
        if self._sealed or getattr(self._register, "sealed", False):
            raise LL2RequestGovernanceError(
                "LL2 request refused: the client is sealed (6.12.2)")
        if self._before_attempt is not None:
            self._before_attempt()                     # committed heartbeat (decision 146)
        if self._importer_in_transaction is not None and self._importer_in_transaction():
            raise LL2RequestGovernanceError(           # control A: no row, no HTTP
                "transaction control A failed: the importer's session holds an open "
                "transaction before plan")
        with self._governed():
            handle = self._register.plan(
                request.request_type, request.stored(),
                retry_of=retry_of, retry_reason=retry_reason,
            )
        try:
            with self._governed():
                result = self._register.gate(handle)
        except RequestGateRefused as refusal:
            if refusal.reason == REASON_IMPORT_RUN_NOT_RUNNING:
                raise LL2ImportRunNotRunningError(
                    "No request was sent. This is not a rate limit and not an "
                    "HTTP 429.") from None
            if throttle:
                return None                            # D14: throttle status unavailable
            if refusal.reason == REASON_UNRESOLVED_REQUEST:
                raise LL2RequestGateRefusedError(
                    "Request refused by the internal request gate: a request in "
                    f"account scope '{getattr(self._register, 'account_scope_key', '?')}' "
                    "is unresolved (possibly a 'sending' request of an interrupted "
                    "run). This is not an HTTP 429 from Launch Library 2. Run "
                    "'ingestion fail-stale' to recover, then retry this run.") from None
            error = LL2RequestGateRefusedError(
                f"Request refused by the internal request gate ({refusal.reason})")
            error.category = refusal.error_category
            raise error from None
        if result.decision != "allow":
            # LL2 scopes have no account windows, so a deferral cannot
            # occur; fail closed without sending.
            self._finish(lambda: self._register.mark_not_sent(
                handle, category="internal_error", summary="unexpected_gate_deferral"))
            raise LL2RequestGovernanceError("unexpected deferral by the request gate")
        # Control B (decision 146): after the gate commit, before transport.
        if ((self._importer_in_transaction is not None and self._importer_in_transaction())
                or self._register.in_transaction()):
            self._finish(lambda: self._register.finish_transport_error(
                handle, possibly_delivered=False, category="internal_error",
                summary=SUMMARY_TRANSPORT_NOT_STARTED))
            raise LL2RequestGovernanceError(
                "transaction control B failed: a session holds an open transaction "
                "after the gate; the request was not sent")
        return handle

    def _begin_attempt(self) -> HttpAttempt:
        """A new deadline for every HTTP attempt, on the real monotonic
        clock and never on the injectable one."""
        seconds = self.settings.http_deadline_seconds
        if self._deadline is not None:
            return self._deadline.begin_attempt(seconds)
        # An injected test transport records no socket reads (note 4).
        return HttpAttempt(seconds, tracks_reads=False)

    def _read_body(self, response: httpx.Response) -> bytes:
        chunks: list[bytes] = []
        last = self._monotonic()
        for chunk in response.iter_bytes():
            chunks.append(chunk)
            if (self._on_body_progress is not None
                    and self._monotonic() - last >= HEARTBEAT_INTERVAL_SECONDS):
                try:
                    self._on_body_progress()
                except BaseException as exc:
                    self._heartbeat_error = exc
                    raise
                last = self._monotonic()
        return b"".join(chunks)

    def _end_attempt(self, response: httpx.Response | None) -> BaseException | None:
        """Stop the watchdog and close the connection, after the network
        status was determined and before the finalisation. An error here is
        only logged: it changes no status and prevents no finalisation. An
        interruption (Ctrl-C) is returned, to be raised after the
        finalisation."""
        steps: list[tuple[str, Callable[[], None]]] = []
        if self._deadline is not None:
            steps.append(("watchdog", self._deadline.end_attempt))
        if response is not None:
            steps.append(("response", response.close))
            if isinstance(response.stream, _BodyStream):
                steps.append(("connection", response.stream.release))
        interruption: BaseException | None = None
        for name, step in steps:
            try:
                step()
            except Exception as exc:  # noqa: BLE001 - only the type, never the text
                logger.warning("LL2 HTTP attempt: closing the %s failed: error=%s",
                               name, type(exc).__name__)
            except BaseException as exc:  # noqa: BLE001 - raised by the caller
                interruption = exc
        return interruption

    def _finish_attempt(self, call: Callable[[], object],
                        interruption: BaseException | None) -> None:
        if interruption is not None:
            self._finish_quietly(call)
            raise interruption
        self._finish(call)

    def _transport(self, handle: RequestHandle, request: LL2Request) -> _Response:
        """Send one gated attempt and finalise its row (9.4). Raises
        ``_NetworkFailure`` for a transport error or an expired deadline
        (row finalised), the original exception for anything else (row
        finalised quietly). In every case the network status is determined
        first, then the attempt is ended, then the row is finalised."""
        response: httpx.Response | None = None
        attempt: HttpAttempt | None = None
        self._heartbeat_error = None
        started = self._monotonic()
        try:
            http_request = self._http.build_request(
                "GET", request.path, params=request.query or None)
            attempt = self._begin_attempt()
            response = self._http.send(http_request, stream=True)   # headers received
            response.stream = _BodyStream(response.stream)
            content = self._read_body(response)
            attempt.confirm_body_complete()
            verdict = attempt.verdict()
        except BaseException as exc:
            verdict = AttemptVerdict.UNCHANGED if attempt is None else attempt.verdict(
                exc, heartbeat_error=exc is self._heartbeat_error)
            self._heartbeat_error = None
            interruption = self._end_attempt(response)
            error = type(exc).__name__
            if verdict is not AttemptVerdict.UNCHANGED:             # a transport error
                expired = verdict is AttemptVerdict.DEADLINE_EXCEEDED
                summary = verdict.value if expired else error
                if response is None:                                # before headers
                    delivered = expired or type(exc) not in PROVEN_NOT_SENT
                    call = lambda: self._register.finish_transport_error(  # noqa: E731
                        handle, possibly_delivered=delivered,
                        category="network", summary=summary)
                else:                                               # during the body
                    status = response.status_code
                    call = lambda: self._register.finish_completed(  # noqa: E731
                        handle, http_status=status, body_status="read_error",
                        category="network", summary=summary)
                self._finish_attempt(call, interruption)
                raise _NetworkFailure(handle, summary, error) from None
            if response is None:
                self._finish_quietly(lambda: self._register.finish_unknown(
                    handle, summary=error))
            else:
                status = response.status_code
                if isinstance(exc, httpx.DecodingError):
                    outcome = ("decode_error", "parse_error", error)
                elif isinstance(exc, LL2ImportRunNotRunningError):
                    outcome = ("read_error", "internal_error", SUMMARY_IMPORT_RUN_NOT_RUNNING)
                else:
                    outcome = ("read_error", "unknown_error", error)
                self._finish_quietly(lambda: self._register.finish_completed(
                    handle, http_status=status, body_status=outcome[0],
                    category=outcome[1], summary=outcome[2]))
            if interruption is not None:
                raise interruption
            raise
        interruption = self._end_attempt(response)
        status = response.status_code
        if verdict is not AttemptVerdict.IN_TIME:
            # A normal return, but the body was not read completely in time.
            self._finish_attempt(lambda: self._register.finish_completed(
                handle, http_status=status, body_status="read_error",
                category="network", summary=verdict.value), interruption)
            raise _NetworkFailure(handle, verdict.value, None)
        self._finish_attempt(lambda: self._register.finish_completed(
            handle, http_status=status, body_status="complete",
            category=_status_category(status),
            summary=None if _status_category(status) is None else f"HTTP {status}"),
            interruption)
        logger.info(
            "LL2 request: GET %s status=%s duration_ms=%d",
            request.path, status, (self._monotonic() - started) * 1000,
        )
        return _Response(status, response.headers, content)

    def _request(
        self,
        request: LL2Request,
        *,
        allow_404: bool = False,
    ) -> _Response | None:
        attempt = 0
        rate_limited = 0
        previous: RequestHandle | None = None
        reason: str | None = None
        while True:
            attempt += 1
            self._count_request()
            handle = self._prepare(request, previous, reason)
            try:
                response = self._transport(handle, request)
            except _NetworkFailure as failure:
                logger.warning(
                    "LL2 request failed: path=%s error=%s exception=%s attempt=%s",
                    request.path, failure.summary, failure.cause, attempt,
                )
                if attempt >= MAX_ATTEMPTS:
                    raise LL2NetworkError(
                        f"Launch Library 2 unreachable ({failure.summary})"
                    ) from None
                self._backoff(attempt)
                previous, reason = failure.handle, "network_error"
                continue

            status = response.status_code
            if status == 200:
                return response
            if status == 404 and allow_404:
                return None
            if status == 429:
                rate_limited += 1
                wait = self._rate_limit_wait(response)
                if (
                    wait > self.settings.max_rate_limit_wait_seconds
                    or rate_limited > MAX_CONSECUTIVE_RATE_LIMITS
                ):
                    raise LL2RateLimitError(
                        f"Launch Library 2 rate limit reached; next request "
                        f"possible in {int(wait)} s"
                    )
                logger.warning("LL2 rate limited: waiting %d s", int(wait))
                self._wait(wait)
                attempt = 0
                previous, reason = handle, "after_rate_limit_wait"
                continue
            if status in (401, 403):
                raise LL2AuthenticationError(
                    f"Launch Library 2 refused the credentials (HTTP {status})"
                )
            if status == 400:
                raise LL2ConfigurationError(
                    "Launch Library 2 refused the request parameters (HTTP 400)"
                )
            if status in NETWORK_RETRY_STATUSES and attempt < MAX_ATTEMPTS:
                self._backoff(attempt)
                previous, reason = handle, "http_5xx"
                continue
            if status == 500 and attempt < MAX_ATTEMPTS_ON_500:
                self._backoff(attempt)
                previous, reason = handle, "http_5xx"
                continue
            if 300 <= status < 400:
                raise LL2SourceError(
                    f"Launch Library 2 answered with a redirect (HTTP {status}); "
                    "redirects are not followed"
                )
            raise LL2SourceError(f"Launch Library 2 answered HTTP {status}")

