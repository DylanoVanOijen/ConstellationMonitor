"""WP6b.3 step 2: the deadline of one HTTP attempt (implementation design
6.11.9.9 (5) and (8), V1 and V4). No network, no database.

The decision rules are tested with fixed moments. Tests of ``HttpAttempt``
replace the ``time`` module of ``http_deadline`` by a hand-moved clock, or
use the real clock where the timer thread itself is the subject."""

import inspect
import logging
import threading
import time
from types import SimpleNamespace

import httpx
import pytest

from app.ingestion.sources.launch_library_2 import http_deadline
from app.ingestion.sources.launch_library_2.errors import LL2ImportRunNotRunningError
from app.ingestion.sources.launch_library_2.http_deadline import (
    TIMER_JOIN_SECONDS,
    AttemptVerdict,
    HttpAttempt,
    InterventionKind,
    classify_attempt,
)

IN_TIME = AttemptVerdict.IN_TIME
EXCEEDED = AttemptVerdict.DEADLINE_EXCEEDED
NETWORK = AttemptVerdict.TRANSPORT_ERROR
UNCHANGED = AttemptVerdict.UNCHANGED

D = 190.0
BEFORE, AFTER = 189.999, 190.001
ERROR = httpx.ReadError("reset")
TOLERANCE = 0.25


# --- The decision rules (V4) -------------------------------------------------


@pytest.mark.parametrize(
    ("failed_at", "expected"), [(BEFORE, NETWORK), (D, EXCEEDED), (AFTER, EXCEEDED)])
def test_moment_of_failure_decides_not_the_moment_of_receipt(failed_at, expected) -> None:
    assert classify_attempt(deadline_at=D, error=ERROR, failed_at=failed_at,
                            received_at=D + 30) is expected


@pytest.mark.parametrize(
    ("received_at", "expected"), [(BEFORE, NETWORK), (D, EXCEEDED), (AFTER, EXCEEDED)])
def test_without_a_recorded_failure_the_receipt_counts(received_at, expected) -> None:
    assert classify_attempt(deadline_at=D, error=ERROR, received_at=received_at) is expected


@pytest.mark.parametrize(
    ("intervention_at", "expected"),
    [(99.0, EXCEEDED), (100.0, NETWORK), (101.0, NETWORK), (None, NETWORK)])
def test_only_an_intervention_before_the_failure_is_its_cause(intervention_at, expected) -> None:
    assert classify_attempt(deadline_at=D, error=ERROR, failed_at=100.0, received_at=D + 1,
                            intervention_at=intervention_at) is expected


@pytest.mark.parametrize("intervention_at", [None, D, AFTER, D + 5])
def test_failure_after_the_deadline_needs_no_intervention(intervention_at) -> None:
    assert classify_attempt(deadline_at=D, error=ERROR, failed_at=AFTER, received_at=AFTER,
                            intervention_at=intervention_at) is EXCEEDED


@pytest.mark.parametrize(
    ("completed_at", "expected"),
    [(BEFORE, IN_TIME), (D, EXCEEDED), (AFTER, EXCEEDED), (None, EXCEEDED)])
@pytest.mark.parametrize("intervention_at", [None, D, D + 5])
def test_normal_return(completed_at, expected, intervention_at) -> None:
    assert classify_attempt(deadline_at=D, body_completed_at=completed_at,
                            intervention_at=intervention_at) is expected


@pytest.mark.parametrize("error", [
    httpx.DecodingError("bad gzip"), KeyboardInterrupt(), RuntimeError("other")])
def test_other_exceptions_keep_their_classification_after_the_deadline(error) -> None:
    assert classify_attempt(deadline_at=D, error=error, received_at=D + 1, failed_at=D + 1,
                            intervention_at=D) is UNCHANGED


@pytest.mark.parametrize("error", [
    LL2ImportRunNotRunningError("run ended"), RuntimeError("lock timeout"),
    httpx.ReadError("even this type")])
def test_heartbeat_errors_come_first(error) -> None:
    assert classify_attempt(deadline_at=D, error=error, heartbeat_error=True,
                            received_at=D + 1, intervention_at=D) is UNCHANGED


@pytest.mark.parametrize("error_type", [
    httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteError,
    httpx.PoolTimeout, httpx.RemoteProtocolError])
def test_every_transport_error_type_follows_the_same_rule(error_type) -> None:
    error = error_type("x")
    assert classify_attempt(deadline_at=D, error=error, failed_at=BEFORE) is NETWORK
    assert classify_attempt(deadline_at=D, error=error, failed_at=D) is EXCEEDED


def test_a_transport_error_needs_a_moment() -> None:
    with pytest.raises(ValueError):
        classify_attempt(deadline_at=D, error=ERROR)


# --- HttpAttempt with a hand-moved clock ---------------------------------------


@pytest.fixture
def clock(monkeypatch):
    state = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(http_deadline, "time", SimpleNamespace(monotonic=lambda: state.now))
    return state


def test_deadline_and_remaining_time(clock) -> None:
    attempt = HttpAttempt(190)
    assert (attempt.started_at, attempt.deadline_at) == (1000.0, 1190.0)
    clock.now = 1189.0
    assert attempt.remaining() == 1.0 and not attempt.expired()
    clock.now = 1190.0
    assert attempt.remaining() == 0.0 and attempt.expired()
    clock.now = 1200.0
    assert attempt.remaining() == 0.0


@pytest.mark.parametrize("seconds", [0, -1, float("inf"), float("nan")])
def test_invalid_deadlines_are_refused(seconds) -> None:
    with pytest.raises(ValueError):
        HttpAttempt(seconds)


def test_the_clock_is_not_injectable() -> None:
    assert set(inspect.signature(HttpAttempt).parameters) == {
        "seconds", "on_expire", "tracks_reads"}


def test_failure_before_the_deadline_handled_later_stays_a_network_error(clock) -> None:
    attempt = HttpAttempt(190)
    clock.now = 1189.0
    attempt.record_failure()
    clock.now = 1191.0
    assert attempt.record_intervention(InterventionKind.WATCHDOG)
    assert attempt.verdict(ERROR) is NETWORK


def test_time_limit_recorded_before_the_failure_is_the_cause(clock) -> None:
    attempt = HttpAttempt(190)
    clock.now = 1189.5
    attempt.record_intervention(InterventionKind.TIME_LIMIT)
    clock.now = 1189.6
    attempt.record_failure()
    assert attempt.verdict(ERROR) is EXCEEDED


def test_the_last_operation_counts(clock) -> None:
    # A write error that httpcore ignores, then a read that fails too late.
    attempt = HttpAttempt(190)
    clock.now = 1100.0
    attempt.record_failure()
    clock.now = 1190.0
    attempt.record_failure()
    assert attempt.verdict(ERROR) is EXCEEDED


@pytest.mark.parametrize("overcome", ["record_read", "record_success"])
def test_an_overcome_failure_no_longer_counts(clock, overcome) -> None:
    attempt = HttpAttempt(190)
    clock.now = 1100.0
    attempt.record_failure()
    getattr(attempt, overcome)()
    clock.now = 1190.0                   # raised by the library itself
    assert attempt.verdict(ERROR) is EXCEEDED


def test_completed_in_time_then_watchdog_during_a_heartbeat(clock) -> None:
    attempt = HttpAttempt(190)
    clock.now = 1189.0
    attempt.record_read()
    clock.now = 1195.0
    attempt.record_intervention(InterventionKind.WATCHDOG)
    attempt.confirm_body_complete()
    assert attempt.verdict() is IN_TIME


@pytest.mark.parametrize("moment", [1190.0, 1191.0])
def test_last_read_at_or_after_the_deadline_is_not_in_time(clock, moment) -> None:
    attempt = HttpAttempt(190)
    clock.now = moment
    attempt.record_read()
    attempt.confirm_body_complete()
    assert attempt.verdict() is EXCEEDED


def test_normal_return_without_a_confirmed_body_is_not_in_time(clock) -> None:
    attempt = HttpAttempt(190)
    attempt.record_read()
    clock.now = 1191.0
    assert attempt.verdict() is EXCEEDED


def test_missing_read_moment_and_the_fallback_for_test_transports(clock) -> None:
    own, injected = HttpAttempt(190), HttpAttempt(190, tracks_reads=False)
    for attempt in (own, injected):
        attempt.confirm_body_complete()
    assert own.verdict() is EXCEEDED
    assert injected.verdict() is IN_TIME
    late = HttpAttempt(190, tracks_reads=False)
    clock.now = late.deadline_at
    late.confirm_body_complete()
    assert late.verdict() is EXCEEDED


@pytest.mark.parametrize("error", [httpx.DecodingError("x"), KeyboardInterrupt()])
def test_attempt_leaves_other_exceptions_alone(clock, error) -> None:
    attempt = HttpAttempt(190)
    clock.now = 1195.0
    attempt.record_intervention(InterventionKind.WATCHDOG)
    assert attempt.verdict(error) is UNCHANGED


def test_attempt_leaves_heartbeat_errors_alone(clock) -> None:
    attempt = HttpAttempt(190)
    clock.now = 1195.0
    attempt.record_intervention(InterventionKind.WATCHDOG)
    assert attempt.verdict(RuntimeError("55P03"), heartbeat_error=True) is UNCHANGED


# --- Watchdog thread (real clock) ------------------------------------------------


def test_watchdog_records_before_it_breaks_off() -> None:
    seen, fired = [], threading.Event()

    def on_expire() -> None:
        seen.append(attempt.intervention)
        fired.set()

    attempt = HttpAttempt(0.05, on_expire=on_expire)
    attempt.start()
    assert fired.wait(5)
    attempt.record_failure()
    assert attempt.stop() and not attempt.watchdog_running
    assert seen[0] is not None and seen[0].kind is InterventionKind.WATCHDOG
    assert attempt.verdict(ERROR) is EXCEEDED


def test_watchdog_still_breaks_off_after_an_earlier_time_limit() -> None:
    fired = threading.Event()
    attempt = HttpAttempt(0.05, on_expire=fired.set)
    attempt.record_intervention(InterventionKind.TIME_LIMIT)
    attempt.start()
    assert fired.wait(5)
    attempt.stop()
    assert attempt.intervention.kind is InterventionKind.TIME_LIMIT


def test_stop_before_the_deadline_prevents_the_intervention() -> None:
    calls = []
    attempt = HttpAttempt(60, on_expire=lambda: calls.append(1))
    attempt.start()
    assert attempt.watchdog_running
    assert attempt.stop() and attempt.stop()          # repeated stop is allowed
    assert not attempt.watchdog_running
    attempt._fire()                                    # a timer that comes too late
    assert calls == [] and attempt.intervention is None
    assert attempt.record_intervention(InterventionKind.TIME_LIMIT) is False


def test_start_only_once_and_stop_without_start() -> None:
    attempt = HttpAttempt(60)
    attempt.start()
    try:
        with pytest.raises(RuntimeError):
            attempt.start()
    finally:
        assert attempt.stop()
    never_started = HttpAttempt(60)
    assert never_started.stop()
    with pytest.raises(RuntimeError):
        never_started.start()


def test_stop_does_not_wait_for_a_hanging_break_off(caplog) -> None:
    entered, release = threading.Event(), threading.Event()

    def hang() -> None:
        entered.set()
        release.wait(10)

    attempt = HttpAttempt(0.01, on_expire=hang)
    attempt.start()
    try:
        assert entered.wait(5)
        before = time.monotonic()
        with caplog.at_level(logging.WARNING, logger="app.ingestion.ll2"):
            assert attempt.stop() is False
        assert time.monotonic() - before < TIMER_JOIN_SECONDS + TOLERANCE
        assert attempt.watchdog_running and "did not end in time" in caplog.text
        attempt.record_failure()                       # the state is not blocked
        assert attempt.verdict(ERROR) is EXCEEDED
    finally:
        release.set()
        attempt._timer.join(5)
    assert not attempt.watchdog_running


def test_failing_break_off_is_logged_without_its_text(caplog) -> None:
    def fail() -> None:
        raise OSError("sekrit-detail")

    attempt = HttpAttempt(60, on_expire=fail)
    with caplog.at_level(logging.ERROR, logger="app.ingestion.ll2"):
        attempt._fire()
    assert "OSError" in caplog.text and "sekrit-detail" not in caplog.text


def test_concurrent_registration_has_one_winner() -> None:
    threads_count = 16
    for _ in range(20):
        attempt = HttpAttempt(60)
        barrier = threading.Barrier(threads_count)
        results: list[bool] = []

        def register() -> None:
            barrier.wait(5)
            results.append(attempt.record_intervention(InterventionKind.TIME_LIMIT))

        threads = [threading.Thread(target=register) for _ in range(threads_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
        assert len(results) == threads_count and results.count(True) == 1


def test_stop_racing_with_the_timer_leaves_no_thread() -> None:
    before = set(threading.enumerate())
    for _ in range(100):
        attempt = HttpAttempt(0.001, on_expire=lambda: None)
        attempt.start()
        time.sleep(0.001)
        attempt.stop()
        settled = attempt.intervention
        assert attempt.record_intervention(InterventionKind.TIME_LIMIT) is False
        assert attempt.intervention is settled         # nothing changes after stop
        attempt._timer.join(5)
    assert set(threading.enumerate()) <= before
