"""WP6b.3 step 5: the deadline, the DNS helper and the own transport in the
LL2 client (implementation design 6.11.9.9, 6.11.9.13 and 9.4; LL2-13).

Part 1 uses ``httpx.MockTransport`` and a hand-moved clock, so moments just
before, exactly at and after the deadline are exact. Part 2 uses real
loopback HTTPS; there heartbeats are plain functions, so it is no evidence
for HT-14 (real heartbeats on PostgreSQL). No external host, no database."""

import gzip
import logging
import signal
import threading
import time
from types import SimpleNamespace

import httpx
import pytest

from app.ingestion.sources.launch_library_2 import client as client_module
from app.ingestion.sources.launch_library_2 import http_deadline
from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.client import (
    DEFAULT_RATE_LIMIT_WAIT_SECONDS,
    LL2Client,
    LL2ImportRunNotRunningError,
    LL2NetworkError,
)
from app.ingestion.sources.launch_library_2.config import LL2Settings
from app.ingestion.sources.launch_library_2.dns_resolver import DnsResolver
from app.ingestion.sources.launch_library_2.http_deadline import HttpAttempt, InterventionKind
from app.ingestion.sources.launch_library_2.http_transport import (
    DeadlineBackend,
    DeadlineStream,
    DeadlineTransport,
)
from app.ingestion.sources.launch_library_2.importer import LL2Importer
from ll2_fake import MemoryRegister
from test_ll2_dns_resolver import HANGING
from test_ll2_http_transport import (  # noqa: F401 (fixtures)
    HOST,
    SHORT,
    TOLERANCE,
    certificate,
    closing_fails,
    make,
    nothing_left_behind,
    serve,
)

LISTING = build.count(scope={"net__gte": "2019-01-01T00:00:00Z",
                             "include_suborbital": "false"},
                      filters={"last_updated__gte": "2026-01-01T00:00:00Z"})
BODY = b'{"count": 0, "next": null, "previous": null, "results": []}'
SECRET = "sekrit-ll2-key-0123456789"
EXCEEDED = "http_deadline_exceeded"
DEADLINE = 190.0
STEP = 0.001


def connect(transport, *, port=None, seconds=DEADLINE, heartbeat=None, before=None,
            sleeps=None, **options):
    register = MemoryRegister()
    base = f"https://{HOST}" + (f":{port}" if port else "")
    settings = LL2Settings(source_key="launch_library_2", base_url=base, host=HOST,
                           api_key=SECRET, connect_timeout_seconds=20.0,
                           read_timeout_seconds=20.0, http_deadline_seconds=seconds)
    client = LL2Client(settings, register=register, transport=transport,
                       sleep=(sleeps if sleeps is not None else []).append,
                       jitter=lambda: 0.0, on_body_progress=heartbeat,
                       before_attempt=before, **options)
    return client, register


def outcome(row):
    return tuple(row.get(name) for name in (
        "status", "http_status", "body_status", "possibly_delivered",
        "error_category", "summary"))


def before_headers(summary, category="network"):
    return "transport_error", None, None, True, category, summary


def in_body(summary, category="network", body="read_error"):
    return "completed", 200, body, None, category, summary


COMPLETE = in_body(None, None, "complete")
UNKNOWN = ("unknown", None, None, None, "unknown_error")


def run_message(error):
    """What the importer stores on the run for this error."""
    return LL2Importer._classify_failure(error)


# --- Part 1: exact moments ----------------------------------------------------------


class Clock:
    def __init__(self):
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(http_deadline, "time", clock)
    return clock


@pytest.fixture
def attempts(monkeypatch):
    """Every attempt that the client begins."""
    made = []
    original = LL2Client._begin_attempt

    def begin(self):
        made.append(original(self))
        return made[-1]

    monkeypatch.setattr(LL2Client, "_begin_attempt", begin)
    return made


@pytest.fixture
def progress_after_every_block(monkeypatch):
    monkeypatch.setattr(client_module, "HEARTBEAT_INTERVAL_SECONDS", 0)


class Stream(httpx.SyncByteStream):
    """Body blocks; a callable block is called instead of sent."""

    def __init__(self, *blocks, on_close=None):
        self.blocks = blocks
        self.on_close = on_close
        self.closed = 0

    def __iter__(self):
        for block in self.blocks:
            if callable(block):
                block()
            else:
                yield block

    def close(self):
        self.closed += 1
        if self.on_close is not None:
            self.on_close()


def throwing(error):
    def throw():
        raise error
    return throw


MOMENTS = [(-STEP, False), (0.0, True), (STEP, True)]


@pytest.mark.parametrize("phase", ["headers", "body"])
@pytest.mark.parametrize(("offset", "expired"), MOMENTS)
def test_transport_error_before_at_and_after_the_deadline(
        clock, attempts, phase, offset, expired) -> None:
    def fail():
        clock.now = attempts[-1].deadline_at + offset
        raise httpx.ReadTimeout("slow")

    def handler(request):
        if phase == "headers":
            fail()
        return httpx.Response(200, stream=Stream(b"{", fail))

    sleeps = []
    client, register = connect(httpx.MockTransport(handler), sleeps=sleeps)
    with pytest.raises(LL2NetworkError) as raised:
        client.list_launches(LISTING)
    summary = EXCEEDED if expired else "ReadTimeout"
    row = before_headers(summary) if phase == "headers" else in_body(summary)
    # The same retry decision, whatever the classification (HT-5).
    assert [outcome(r) for r in register.rows] == [row] * 3
    assert [r["retry_reason"] for r in register.rows] == [None, "network_error", "network_error"]
    assert sleeps == [1.0, 2.0]
    # Request rows and run message use the same determination (V3).
    assert run_message(raised.value) == (
        "network", f"Launch Library 2 unreachable ({summary})")


@pytest.mark.parametrize("phase", ["headers", "body"])
def test_error_before_the_deadline_that_is_handled_later_keeps_its_type(
        clock, attempts, phase) -> None:
    def fail():
        clock.now = attempts[-1].deadline_at - STEP
        attempts[-1].record_failure()
        clock.now += 60
        raise httpx.ReadError("reset")

    def handler(request):
        if phase == "headers":
            fail()
        return httpx.Response(200, stream=Stream(b"{", fail))

    client, register = connect(httpx.MockTransport(handler))
    with pytest.raises(LL2NetworkError, match="ReadError"):
        client.list_launches(LISTING)
    assert {r["summary"] for r in register.rows} == {"ReadError"}


@pytest.mark.parametrize(("order", "summary"), [
    (("intervention", "failure"), EXCEEDED), (("failure", "intervention"), "ReadError")])
def test_intervention_before_and_after_the_failure(clock, attempts, order, summary) -> None:
    """Both moments lie before the deadline: only the order decides."""
    def handler(request):
        for number, event in enumerate(order):
            clock.now = attempts[-1].deadline_at - 1 + number * STEP
            if event == "failure":
                attempts[-1].record_failure()
            else:
                assert attempts[-1].record_intervention(InterventionKind.WATCHDOG)
        raise httpx.ReadError("reset")

    client, register = connect(httpx.MockTransport(handler))
    with pytest.raises(LL2NetworkError) as raised:
        client.list_launches(LISTING)
    assert {r["summary"] for r in register.rows} == {summary}
    assert summary in str(raised.value)


@pytest.mark.parametrize(("offset", "expired"), MOMENTS)
def test_normal_return_before_at_and_after_the_deadline(clock, attempts, offset, expired) -> None:
    def arrive():
        if len(attempts) == 1:
            clock.now = attempts[0].deadline_at + offset

    client, register = connect(httpx.MockTransport(
        lambda request: httpx.Response(200, stream=Stream(BODY, arrive))))
    assert client.list_launches(LISTING).page.count == 0
    assert [outcome(r) for r in register.rows] == (
        [in_body(EXCEEDED), COMPLETE] if expired else [COMPLETE])


def test_expired_normal_returns_exhaust_as_a_network_error(clock, attempts, caplog) -> None:
    def late():
        clock.now += 191

    client, register = connect(httpx.MockTransport(
        lambda request: httpx.Response(200, stream=Stream(BODY, late))))
    with caplog.at_level(logging.WARNING), pytest.raises(LL2NetworkError) as raised:
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [in_body(EXCEEDED)] * 3
    assert run_message(raised.value) == (
        "network", f"Launch Library 2 unreachable ({EXCEEDED})")
    assert EXCEEDED in caplog.text and SECRET not in caplog.text


@pytest.mark.parametrize("seconds", [190.0, 120.0])
def test_every_retry_gets_a_new_deadline(clock, attempts, seconds) -> None:
    """Three attempts of 150 % of the deadline each; the next one starts
    with a full new deadline, also after the wait of a 429."""
    replies = [None, httpx.Response(503), httpx.Response(429, headers={"Retry-After": "1"}),
               httpx.Response(200, content=BODY)]

    def handler(request):
        assert attempts[-1].remaining() == seconds
        reply = replies.pop(0)
        if reply is None:
            clock.now += 1.5 * seconds
            raise httpx.ReadTimeout("slow")
        clock.now += 0.9 * seconds
        return reply

    client, register = connect(httpx.MockTransport(handler), seconds=seconds)
    client.list_launches(LISTING)
    assert len(attempts) == len(set(map(id, attempts))) == 4
    assert [a.deadline_at - a.started_at for a in attempts] == [seconds] * 4
    starts = [a.started_at for a in attempts]
    assert starts == sorted(set(starts)) and starts[-1] - starts[0] > seconds
    assert [r["retry_reason"] for r in register.rows] == [
        None, "network_error", "http_5xx", "after_rate_limit_wait"]


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("phase", ["headers", "body"])
@pytest.mark.parametrize("error", [KeyboardInterrupt, RuntimeError, httpx.InvalidURL])
def test_other_exceptions_keep_their_classification(clock, phase, late, error) -> None:
    exc = error("x")

    def fail():
        clock.now += 191 if late else 1
        raise exc

    def handler(request):
        if phase == "headers":
            fail()
        return httpx.Response(200, stream=Stream(b"{", fail))

    client, register = connect(httpx.MockTransport(handler))
    with pytest.raises(error) as raised:
        client.list_launches(LISTING)
    assert raised.value is exc
    (row,) = register.rows
    assert outcome(row) == (UNKNOWN + (error.__name__,) if phase == "headers"
                            else in_body(error.__name__, "unknown_error"))


@pytest.mark.parametrize("late", [False, True])
def test_decoding_error_before_and_after_the_deadline(clock, late) -> None:
    def pause():
        clock.now += 191 if late else 1

    client, register = connect(httpx.MockTransport(lambda request: httpx.Response(
        200, headers={"Content-Encoding": "gzip"}, stream=Stream(pause, b"not gzip"))))
    with pytest.raises(httpx.DecodingError):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert outcome(row) == in_body("DecodingError", "parse_error", "decode_error")


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("error", [
    LL2ImportRunNotRunningError("run ended"), RuntimeError("lock timeout"),
    httpx.ReadError("even this type is no network error here")])
def test_heartbeat_error_comes_first(clock, progress_after_every_block, late, error) -> None:
    def heartbeat():
        clock.now += 191 if late else 1
        raise error

    client, register = connect(httpx.MockTransport(
        lambda request: httpx.Response(200, stream=Stream(BODY))), heartbeat=heartbeat)
    with pytest.raises(type(error)) as raised:
        client.list_launches(LISTING)
    assert raised.value is error
    (row,) = register.rows                                   # no network retry
    assert outcome(row) == (
        in_body("import_run_not_running", "internal_error")
        if isinstance(error, LL2ImportRunNotRunningError)
        else in_body(type(error).__name__, "unknown_error"))


# --- LL2-13: every httpx exception type (decision 72) ------------------------------------


def subclasses(base) -> set[type]:
    found = set()
    for sub in base.__subclasses__():
        if sub.__module__.startswith("httpx"):
            found |= {sub} | subclasses(sub)
    return found


TRANSPORT_ERRORS = sorted(subclasses(httpx.TransportError) | {httpx.TransportError},
                          key=lambda t: t.__name__)
OTHER_ERRORS = sorted(
    (subclasses(httpx.HTTPError) | subclasses(httpx.StreamError)
     | {httpx.InvalidURL, httpx.CookieConflict, httpx.StreamError})
    - set(TRANSPORT_ERRORS), key=lambda t: t.__name__)


def instance(kind):
    if kind is httpx.HTTPStatusError:
        return kind("x", request=None, response=None)
    if issubclass(kind, httpx.StreamError) and kind is not httpx.StreamError:
        return kind()
    return kind("x")


def test_ll2_13_the_list_of_types_is_complete() -> None:
    names = {t.__name__ for t in TRANSPORT_ERRORS}
    assert names == {
        "TransportError", "TimeoutException", "ConnectTimeout", "ReadTimeout", "WriteTimeout",
        "PoolTimeout", "NetworkError", "ConnectError", "ReadError", "WriteError", "CloseError",
        "ProtocolError", "LocalProtocolError", "RemoteProtocolError", "ProxyError",
        "UnsupportedProtocol"}
    assert client_module.PROVEN_NOT_SENT == frozenset()


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("phase", ["headers", "body"])
@pytest.mark.parametrize("kind", TRANSPORT_ERRORS, ids=lambda t: t.__name__)
def test_ll2_13_transport_errors(clock, kind, phase, late) -> None:
    def fail():
        clock.now += 191 if late else 1
        raise kind("x")

    def handler(request):
        if phase == "headers":
            fail()
        return httpx.Response(200, stream=Stream(b"{", fail))

    client, register = connect(httpx.MockTransport(handler))
    with pytest.raises(LL2NetworkError):
        client.list_launches(LISTING)
    summary = EXCEEDED if late else kind.__name__
    row = before_headers(summary) if phase == "headers" else in_body(summary)
    assert [outcome(r) for r in register.rows] == [row] * 3


@pytest.mark.parametrize("kind", OTHER_ERRORS, ids=lambda t: t.__name__)
def test_ll2_13_unlisted_types_are_unknown(kind) -> None:
    client, register = connect(httpx.MockTransport(lambda request: throwing(instance(kind))()))
    with pytest.raises(kind):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert outcome(row) == UNKNOWN + (kind.__name__,)


# --- Closing: after the status, before the finalisation --------------------------------


def spy_on_finalisation(register, log):
    for name in ("finish_completed", "finish_transport_error", "finish_unknown"):
        def spied(*args, _original=getattr(register, name), **kwargs):
            log.append("finalised")
            return _original(*args, **kwargs)
        setattr(register, name, spied)


@pytest.mark.parametrize("case", ["complete", "expired", "network", "decoding", "heartbeat"])
def test_failing_close_changes_nothing_and_comes_before_the_finalisation(
        clock, progress_after_every_block, monkeypatch, caplog, case) -> None:
    log = []
    streams = []

    def closing():
        log.append("closed")
        raise OSError(f"close failed {SECRET}")

    def late():
        clock.now += 191

    blocks, headers = {"complete": (BODY,), "expired": (BODY, late),
                       "network": (b"{", throwing(httpx.ReadError("reset"))),
                       "decoding": (b"no gzip",), "heartbeat": (BODY,)}[case], {}
    if case == "decoding":
        headers = {"Content-Encoding": "gzip"}
    verdict = HttpAttempt.verdict
    monkeypatch.setattr(HttpAttempt, "verdict", lambda self, *a, **k: (
        log.append("verdict"), verdict(self, *a, **k))[1])

    def handler(request):
        streams.append(Stream(*blocks, on_close=closing))
        return httpx.Response(200, headers=headers, stream=streams[-1])

    client, register = connect(
        httpx.MockTransport(handler),
        heartbeat=throwing(RuntimeError("lock timeout")) if case == "heartbeat" else None)
    spy_on_finalisation(register, log)
    expected, count, error = {
        "complete": (COMPLETE, 1, None),
        "expired": (in_body(EXCEEDED), 3, LL2NetworkError),
        "network": (in_body("ReadError"), 3, LL2NetworkError),
        "decoding": (in_body("DecodingError", "parse_error", "decode_error"), 1,
                     httpx.DecodingError),
        "heartbeat": (in_body("RuntimeError", "unknown_error"), 1, RuntimeError)}[case]
    with caplog.at_level(logging.DEBUG):
        if error is None:
            assert client.list_launches(LISTING).page.count == 0
        else:
            with pytest.raises(error):
                client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [expected] * count
    assert log == ["verdict", "closed", "finalised"] * count
    assert [s.closed for s in streams] == [1] * count
    assert caplog.text.count("closing the connection failed: error=OSError") == count
    assert SECRET not in caplog.text


@pytest.mark.parametrize("complete", [True, False])
def test_ctrl_c_while_closing_is_raised_after_the_finalisation(clock, complete) -> None:
    blocks = (BODY,) if complete else (b"{", throwing(httpx.ReadError("reset")))
    client, register = connect(httpx.MockTransport(lambda request: httpx.Response(
        200, stream=Stream(*blocks, on_close=throwing(KeyboardInterrupt())))))
    with pytest.raises(KeyboardInterrupt):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert outcome(row) == (COMPLETE if complete else in_body("ReadError"))


# --- Life cycle and ``watchdog_active`` --------------------------------------------------


def test_the_default_transport_has_an_active_watchdog(monkeypatch) -> None:
    client, _ = connect(None)
    closed = []
    original = DnsResolver.close
    monkeypatch.setattr(DnsResolver, "close",
                        lambda self: (closed.append(self), original(self)))
    assert client.watchdog_active is True
    transport = client._http._transport
    assert isinstance(transport, DeadlineTransport)
    assert client._http._mounts == {}                        # no proxy transports
    assert transport._pool._http1 is True and transport._pool._http2 is False
    client.close()
    assert closed == [transport.backend.resolver]


def test_an_injected_transport_has_no_watchdog(make) -> None:
    client, _ = connect(httpx.MockTransport(lambda request: httpx.Response(200)))
    assert client.watchdog_active is False
    client, _ = connect(make())
    assert client.watchdog_active is True
    with pytest.raises(AttributeError):
        client.watchdog_active = False


# --- Part 2: real HTTPS ------------------------------------------------------------------


@pytest.fixture
def https(serve, make):
    """A client on a local HTTPS server with the given script."""
    clients = []

    def build_client(script, *, resolver=None, **options):
        server = serve(script)
        client, register = connect(make(resolver=resolver), port=server.port, **options)
        clients.append(client)
        return client, register, server

    yield build_client
    for client in clients:
        client.close()


HEAD = b"HTTP/1.1 200 OK\r\n"
LENGTH = HEAD + b"Content-Length: %d\r\n\r\n" % len(BODY)
CHUNKED = HEAD + b"Transfer-Encoding: chunked\r\n\r\n"


def chunk(data: bytes) -> bytes:
    return b"%x\r\n%s\r\n" % (len(data), data)


def answer(*parts):
    def script(connection):
        connection.read_request()
        for part in parts:
            part(connection) if callable(part) else connection.send(part)
        connection.wait_for_end()
    return script


def assert_broken_off(attempts):
    """Every attempt was broken off and its timer thread has ended."""
    for attempt in attempts:
        assert not attempt.watchdog_running
        assert attempt.intervention is not None


def test_a_normal_request_over_https(https, attempts) -> None:
    client, register, server = https(answer(LENGTH, BODY))
    assert client.watchdog_active
    assert client.list_launches(LISTING).page.count == 0
    assert [outcome(r) for r in register.rows] == [COMPLETE]
    assert attempts[0].intervention is None and not attempts[0].watchdog_running
    assert f"Authorization: Token {SECRET}".encode() in server.connections[0].request


@pytest.mark.parametrize(("script", "row"), [
    (answer(), before_headers(EXCEEDED)),
    (answer(lambda c: c.trickle(HEAD * 3, 0.03)), before_headers(EXCEEDED)),
    (answer(LENGTH, BODY[:5]), in_body(EXCEEDED)),
    (answer(LENGTH, lambda c: c.trickle(BODY, 0.03)), in_body(EXCEEDED)),
    # HT-12: ends as a normal, truncated return after the shutdown.
    (answer(HEAD + b"\r\n", BODY[:5]), in_body(EXCEEDED)),
    (answer(CHUNKED, chunk(BODY)), in_body(EXCEEDED)),
], ids=["no-headers", "slow-headers", "body-stops", "slow-body", "truncated", "no-final-chunk"])
def test_the_deadline_ends_every_attempt(https, attempts, script, row) -> None:
    """HT-1 ... HT-5, HT-12 through the client: three attempts, each with
    its own connection and deadline."""
    ends = []
    client, register, server = https(script, seconds=SHORT)
    spy = client._end_attempt
    client._end_attempt = lambda response: (spy(response), ends.append(time.monotonic()))[0]
    with pytest.raises(LL2NetworkError) as raised:
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [row] * 3
    assert run_message(raised.value) == (
        "network", f"Launch Library 2 unreachable ({EXCEEDED})")
    for attempt, end in zip(attempts, ends, strict=True):
        assert attempt.deadline_at - attempt.started_at == pytest.approx(SHORT)
        assert -0.01 <= end - attempt.deadline_at < TOLERANCE
    assert_broken_off(attempts)
    server.join(3)
    assert len(server.connections) == 3
    assert all(c.ended_at is not None for c in server.connections)


def test_after_an_expired_attempt_the_retry_succeeds(https, attempts) -> None:
    replies = [answer(), answer(LENGTH, BODY)]
    client, register, _ = https(lambda c: replies.pop(0)(c), seconds=SHORT)
    client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [before_headers(EXCEEDED), COMPLETE]
    assert register.rows[1]["retry_reason"] == "network_error"
    assert attempts[1].deadline_at > attempts[0].deadline_at + SHORT - 0.01


def test_a_hanging_throttle_request_means_unavailable(https) -> None:
    """HT-2 for ``/api-throttle/``: the existing default wait applies."""
    client, register, _ = https(answer(), seconds=SHORT)
    assert client.throttle_status() is None
    assert client._rate_limit_wait(SimpleNamespace(headers={})) == DEFAULT_RATE_LIMIT_WAIT_SECONDS
    assert [(r["type"], outcome(r)) for r in register.rows] == [
        ("throttle_status", before_headers(EXCEEDED))] * 2


def test_hanging_dns_stays_possibly_delivered(https, tmp_path, attempts) -> None:
    """HT-7: nothing was sent, but WB-16 stays conservative."""
    helper = tmp_path / "helper.py"
    helper.write_text(HANGING)
    client, register, server = https(answer(), seconds=SHORT,
                                     resolver=DnsResolver(helper_path=helper))
    with pytest.raises(LL2NetworkError, match=EXCEEDED):
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [before_headers(EXCEEDED)] * 3
    assert server.connections == [] and client._deadline.backend.resolver.leftovers == 0


@pytest.mark.parametrize("source", [
    'print(\'{"error": -2}\')', "raise SystemExit(1)", "print('nonsense')"])
def test_a_dns_failure_is_an_ordinary_network_error(https, tmp_path, source) -> None:
    """HT-16."""
    helper = tmp_path / "helper.py"
    helper.write_text(source)
    client, register, _ = https(answer(), resolver=DnsResolver(helper_path=helper))
    with pytest.raises(LL2NetworkError, match="ConnectError"):
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [before_headers("ConnectError")] * 3


def test_a_lost_connection_before_the_deadline_keeps_its_type(https) -> None:
    client, register, _ = https(lambda c: c.read_request())
    with pytest.raises(LL2NetworkError, match="RemoteProtocolError"):
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [before_headers("RemoteProtocolError")] * 3


def past_the_deadline(attempts):
    time.sleep(attempts[-1].remaining() + 0.03)


@pytest.mark.parametrize("parts", [
    (LENGTH + BODY,), (CHUNKED + chunk(BODY) + b"0\r\n\r\n",)], ids=["length", "chunked"])
def test_heartbeat_past_the_deadline_leaves_a_timely_body_timely(
        https, attempts, progress_after_every_block, parts) -> None:
    client, register, _ = https(answer(*parts), seconds=SHORT,
                                heartbeat=lambda: past_the_deadline(attempts))
    client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [COMPLETE]          # no retry
    # The watchdog was neither paused nor extended by the heartbeat.
    assert attempts[0].intervention.kind is InterventionKind.WATCHDOG
    assert attempts[0].intervention.at - attempts[0].deadline_at < TOLERANCE


@pytest.mark.parametrize("parts", [
    (LENGTH + BODY[:5],),
    # The rest arrives during the heartbeat, but only at the system.
    (LENGTH + BODY[:5], lambda c: time.sleep(0.1), BODY[5:]),
    (CHUNKED + chunk(BODY), lambda c: time.sleep(0.1), b"0\r\n\r\n"),
], ids=["never-sent", "in-the-system-buffer", "only-the-final-chunk"])
def test_heartbeat_past_the_deadline_with_an_incomplete_body(
        https, attempts, progress_after_every_block, parts) -> None:
    client, register, _ = https(answer(*parts), seconds=SHORT,
                                heartbeat=lambda: past_the_deadline(attempts))
    with pytest.raises(LL2NetworkError, match=EXCEEDED):
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [in_body(EXCEEDED)] * 3


@pytest.mark.parametrize("complete", [True, False])
@pytest.mark.parametrize("error", [LL2ImportRunNotRunningError("run ended"),
                                   RuntimeError("lock timeout")])
def test_failing_heartbeat_past_the_deadline(
        https, attempts, progress_after_every_block, error, complete) -> None:
    def heartbeat():
        past_the_deadline(attempts)
        raise error

    client, register, _ = https(answer(LENGTH + (BODY if complete else BODY[:5])),
                                seconds=SHORT, heartbeat=heartbeat)
    with pytest.raises(type(error)):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert outcome(row) == (in_body("import_run_not_running", "internal_error")
                            if isinstance(error, LL2ImportRunNotRunningError)
                            else in_body("RuntimeError", "unknown_error"))


def test_slow_finalisation_does_not_change_a_timely_attempt(https, attempts) -> None:
    client, register, server = https(answer(LENGTH, BODY), seconds=SHORT)
    original = register.finish_completed
    seen = []

    def finish(*args, **kwargs):
        # The watchdog has stopped and the server has seen the end already.
        seen.append(attempts[-1].watchdog_running)
        server.join(1)
        past_the_deadline(attempts)
        return original(*args, **kwargs)

    register.finish_completed = finish
    client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [COMPLETE] and seen == [False]
    assert attempts[0].intervention is None


@pytest.mark.parametrize("late", [False, True])
def test_decoding_error_over_https(https, attempts, progress_after_every_block, late) -> None:
    """One good gzip block, then (perhaps after the deadline) a bad one that
    was already read with it."""
    good = gzip.compress(BODY)
    head = HEAD + b"Content-Encoding: gzip\r\nTransfer-Encoding: chunked\r\n\r\n"
    bad = b"\x1f\x8b\x08\x00 no gzip"
    client, register, _ = https(
        answer(head + chunk(good[:15]) + chunk(bad) + b"0\r\n\r\n"), seconds=SHORT,
        heartbeat=(lambda: past_the_deadline(attempts)) if late else None)
    with pytest.raises(httpx.DecodingError):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert outcome(row) == in_body("DecodingError", "parse_error", "decode_error")
    assert (attempts[0].intervention is not None) is late


@pytest.mark.parametrize("phase", ["dns", "headers", "body"])
def test_ctrl_c_during_the_network_operation(https, tmp_path, attempts, phase) -> None:
    """A real signal; afterwards everything is cleaned up (HT-15)."""
    resolver = None
    if phase == "dns":
        helper = tmp_path / "helper.py"
        helper.write_text(HANGING)
        resolver = DnsResolver(helper_path=helper)
    client, register, server = https(
        answer(LENGTH, BODY[:5]) if phase == "body" else answer(), resolver=resolver)

    def interrupt(number, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGALRM, interrupt)
    try:
        signal.setitimer(signal.ITIMER_REAL, 0.3)
        started = time.monotonic()
        with pytest.raises(KeyboardInterrupt):
            client.list_launches(LISTING)
        assert time.monotonic() - started < 0.3 + TOLERANCE
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    (row,) = register.rows
    assert outcome(row) == (in_body("KeyboardInterrupt", "unknown_error") if phase == "body"
                            else UNKNOWN + ("KeyboardInterrupt",))
    assert not attempts[0].watchdog_running and attempts[0].intervention is None
    if phase != "dns":
        server.join(1)
        assert server.connections[0].ended_at is not None


def test_a_failing_socket_close_keeps_a_complete_answer(https, monkeypatch, caplog) -> None:
    original = DeadlineStream.close

    def close(self):
        original(self)
        raise OSError(f"close failed {SECRET}")

    monkeypatch.setattr(DeadlineStream, "close", close)
    client, register, server = https(answer(LENGTH, BODY))
    assert client.list_launches(LISTING).page.count == 0
    assert [outcome(r) for r in register.rows] == [COMPLETE] and len(server.connections) == 1
    assert "closing the connection failed: error=OSError" in caplog.text
    assert SECRET not in caplog.text


@pytest.mark.parametrize(("script", "options", "row", "rows"), [
    (answer(), {"seconds": SHORT}, before_headers(EXCEEDED), 3),
    (answer(LENGTH, BODY[:5]), {"seconds": SHORT}, in_body(EXCEEDED), 3),
    (answer(HEAD + b"\r\n", BODY[:5]), {"seconds": SHORT}, in_body(EXCEEDED), 3),
    (lambda c: c.read_request(), {}, before_headers("RemoteProtocolError"), 3),
    (lambda c: (c.read_request(), c.send(LENGTH + BODY[:5])), {},
     in_body("RemoteProtocolError"), 3),
    (answer(LENGTH, BODY), {}, COMPLETE, 1),
], ids=["deadline-headers", "deadline-body", "deadline-truncated", "lost-headers", "lost-body",
        "complete"])
def test_failing_socket_close_changes_no_row_retry_or_message(
        https, closing_fails, caplog, script, options, row, rows) -> None:
    """The same rows, retries and run message as without the error."""
    sleeps = []
    client, register, server = https(script, sleeps=sleeps, **options)
    closing_fails.use(client._deadline)
    if rows == 1:
        client.list_launches(LISTING)
    else:
        with pytest.raises(LL2NetworkError) as raised:
            client.list_launches(LISTING)
        assert run_message(raised.value) == (
            "network", f"Launch Library 2 unreachable ({row[-1]})")
    assert [outcome(r) for r in register.rows] == [row] * rows      # every row finalised
    assert sleeps == [1.0, 2.0][:rows - 1]
    server.join(rows)
    assert len(server.connections) == rows
    assert "closing a socket failed: error=OSError" in caplog.text
    assert SECRET not in caplog.text and "close failed" not in caplog.text


def test_the_next_request_works_after_every_kind_of_end(https, attempts) -> None:
    """The transport never keeps an attempt open; nothing is left (HT-15)."""
    good = answer(LENGTH, BODY)
    script = SimpleNamespace(now=good)
    client, register, _ = https(lambda c: script.now(c), seconds=SHORT)
    for bad in (answer(), answer(LENGTH, BODY[:5]), lambda c: c.read_request()) * 3:
        script.now = bad
        assert client.throttle_status() is None
        script.now = good
        assert client.list_launches(LISTING).page.count == 0
        assert client._deadline.backend._current is None
        assert client._deadline.backend.late_watchdogs == 0
    assert sum(r["body_status"] == "complete" for r in register.rows
               if "body_status" in r) == 9
    assert "ll2-http-watchdog" not in {t.name for t in threading.enumerate()}


def test_a_watchdog_that_cannot_start_sends_nothing(https, monkeypatch) -> None:
    def refuse(self, seconds):
        raise RuntimeError("can't start new thread")

    monkeypatch.setattr(DeadlineBackend, "begin_attempt", refuse)
    client, register, server = https(answer(LENGTH, BODY))
    with pytest.raises(RuntimeError):
        client.list_launches(LISTING)
    assert [outcome(r) for r in register.rows] == [UNKNOWN + ("RuntimeError",)]
    assert server.connections == []
