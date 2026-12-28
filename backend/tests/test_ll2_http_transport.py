"""WP6b.3 step 4: the own transport and network backend (implementation
design 6.11.9.9 and 6.11.9.13; the transport part of HT-1 ... HT-4, HT-6,
HT-7, HT-9 ... HT-13, HT-15 and HT-17). Real loopback sockets and real TLS;
no external host, no database. The client itself follows in step 5."""

import ast
import inspect
import logging
import os
import socket
import ssl
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import httpcore
import httpx
import pytest

from app.ingestion.sources.launch_library_2 import http_transport
from app.ingestion.sources.launch_library_2.dns_resolver import DnsResolver, ResolvedAddress
from app.ingestion.sources.launch_library_2.http_deadline import (
    AttemptVerdict,
    HttpAttempt,
    InterventionKind,
)
from app.ingestion.sources.launch_library_2.http_transport import (
    DeadlineBackend,
    DeadlineStream,
    DeadlineTransport,
    SocketGuard,
)
from ll2_https_server import HOST, HttpsServer, make_certificate

TOLERANCE = 0.25                     # approved tolerance of the deadline tests
SHORT, LONG = 0.4, 20.0
KEY = "Token sekrit-ll2-key"
IN_TIME = AttemptVerdict.IN_TIME
EXCEEDED = AttemptVerdict.DEADLINE_EXCEEDED
NETWORK = AttemptVerdict.TRANSPORT_ERROR


def footprint():
    children = Path(f"/proc/self/task/{os.getpid()}/children").read_text().split()
    return len(os.listdir("/proc/self/fd")), threading.active_count(), children


@pytest.fixture(autouse=True)
def nothing_left_behind():
    before = footprint()
    yield
    assert footprint() == before


@pytest.fixture(scope="session")
def certificate(tmp_path_factory):
    return make_certificate(tmp_path_factory.mktemp("tls"))


@pytest.fixture
def serve(certificate):
    servers = []

    def start(script, **options) -> HttpsServer:
        servers.append(HttpsServer(script, certificate, **options))
        return servers[-1]

    yield start
    for server in servers:
        server.close()


class Addresses(DnsResolver):
    """A resolver with fixed addresses, without a helper process."""

    def __init__(self, *hosts: str):
        super().__init__()
        self.hosts = hosts or ("127.0.0.1",)

    def resolve(self, host, port, attempt):
        return [ResolvedAddress(socket.AF_INET, socket.SOCK_STREAM, 6, (ip, port))
                for ip in self.hosts]


class WatchdogOnly(DeadlineBackend):
    """HT-9: the approved test seam. The connect timeout is longer than the
    deadline, so only the watchdog can break off the connect."""

    def _connect_limit(self, timeout, remaining):
        return LONG, False


@pytest.fixture
def make(certificate):
    transports = []

    def build(*hosts: str, backend: type[DeadlineBackend] = DeadlineBackend,
              resolver=None) -> DeadlineTransport:
        context = ssl.create_default_context(cafile=str(certificate[0]))
        transports.append(DeadlineTransport(
            ssl_context=context, backend=backend(resolver or Addresses(*hosts))))
        return transports[-1]

    yield build
    for transport in transports:
        transport.close()


def fetch(transport, port, seconds=LONG, *, host=HOST, connect=LONG, read=LONG, write=LONG,
          method="GET", content=None, between=None, scheme="https"):
    """One attempt in the order the client will use: verdict first, then
    the end of the attempt."""
    result = SimpleNamespace(error=None, body=b"", response=None, chunks=0)
    client = httpx.Client(transport=transport, headers={"Authorization": KEY},
                          timeout=httpx.Timeout(read, connect=connect, write=write))
    attempt = result.attempt = transport.begin_attempt(seconds)
    try:
        request = client.build_request(method, f"{scheme}://{host}:{port}/2.3.0/launches/",
                                       content=content)
        result.response = client.send(request, stream=True)
        for chunk in result.response.iter_bytes():
            result.body += chunk
            result.chunks += 1
            if between is not None:
                between(attempt)
        attempt.confirm_body_complete()
        result.verdict = attempt.verdict()
    except httpx.TransportError as exc:
        result.verdict, result.error = attempt.verdict(exc), exc
    finally:
        if result.response is not None:
            result.response.close()
        transport.end_attempt()
    result.elapsed = time.monotonic() - attempt.started_at
    return result


def assert_deadline(result, seconds=SHORT) -> None:
    assert result.verdict is EXCEEDED
    assert seconds - 0.01 <= result.elapsed < seconds + TOLERANCE


def ok(connection) -> None:
    connection.read_request()
    connection.send(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
    connection.wait_for_end()


def past_the_deadline(attempt) -> None:
    time.sleep(attempt.remaining() + 0.03)


# --- Normal requests, HTTP/1.1, keep-alive (HT-4, HT-6) ------------------------------


def test_a_real_https_request(serve, make) -> None:
    server = serve(ok)
    result = fetch(make(), server.port)
    assert (result.verdict, result.body, result.error) == (IN_TIME, b"ok", None)
    server.join()
    (connection,) = server.connections
    assert isinstance(connection.sock, ssl.SSLSocket)
    assert b"Authorization: " + KEY.encode() in connection.request
    assert f"Host: {HOST}".encode() in connection.request
    stream = result.response.extensions["network_stream"]
    assert isinstance(stream, DeadlineStream)


def test_http_1_1_even_when_the_server_prefers_http_2(serve, make) -> None:
    server = serve(ok, alpn=["h2", "http/1.1"])
    protocols = []

    def script(connection):
        protocols.append(connection.sock.selected_alpn_protocol())
        ok(connection)

    server.script = script
    transport = make()
    assert transport._pool._http1 is True and transport._pool._http2 is False
    result = fetch(transport, server.port)
    assert result.response.http_version == "HTTP/1.1" and protocols == ["http/1.1"]


def test_every_request_opens_a_new_connection(serve, make) -> None:
    server = serve(ok)
    transport = make()
    for number in range(1, 4):
        assert fetch(transport, server.port).verdict is IN_TIME
        assert transport._pool.connections == []
        server.join(number)                           # the server saw the end
        assert len(server.connections) == number


def test_each_attempt_has_its_own_deadline_and_connection(serve, make) -> None:
    server = serve(lambda c: (c.read_request(), c.wait_for_end()))
    transport = make()
    assert_deadline(fetch(transport, server.port, SHORT))
    server.script = ok
    second = fetch(transport, server.port)
    assert (second.verdict, second.body, len(server.connections)) == (IN_TIME, b"ok", 2)


# --- Integration with httpx, proxies (HT-17) -------------------------------------------


@pytest.mark.parametrize("name", ["HTTPS_PROXY", "https_proxy", "ALL_PROXY", "HTTP_PROXY"])
def test_proxy_variables_are_ignored(serve, make, monkeypatch, name) -> None:
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.setenv(name, "http://127.0.0.1:1")
    server = serve(ok)
    assert fetch(make(), server.port).verdict is IN_TIME
    assert len(server.connections) == 1


def test_the_whole_chain_with_the_real_dns_helper(serve, make) -> None:
    server = serve(ok)
    result = fetch(make(resolver=DnsResolver()), server.port, host="localhost")
    assert (result.verdict, result.body) == (IN_TIME, b"ok")


def test_a_changed_httpx_integration_is_detected(monkeypatch) -> None:
    monkeypatch.setattr(httpx.HTTPTransport, "__init__", lambda self, **kwargs: None)
    with pytest.raises(RuntimeError, match="unexpected httpx version"):
        DeadlineTransport(ssl_context=ssl.create_default_context())


def test_a_request_without_an_attempt_is_refused(make) -> None:
    with httpx.Client(transport=make()) as client, pytest.raises(RuntimeError):
        client.get(f"https://{HOST}/")


def test_only_one_attempt_at_a_time(make) -> None:
    transport = make()
    transport.begin_attempt(LONG)
    with pytest.raises(RuntimeError):
        transport.begin_attempt(LONG)
    transport.end_attempt()
    transport.end_attempt()


# --- TLS safety ----------------------------------------------------------------------


def record_raw(received):
    def script(connection):
        try:
            while part := connection.sock.recv(65536):
                received.append(part)
        finally:
            connection.ended_at = time.monotonic()
    return script


def test_plain_http_is_refused_before_connecting(serve, make) -> None:
    received = []
    server = serve(record_raw(received), tls=False)
    result = fetch(make(), server.port, scheme="http")
    assert isinstance(result.error, httpx.UnsupportedProtocol)
    assert server.connections == [] and received == []


def test_a_skipped_handshake_never_sends_plain_text() -> None:
    context = ssl.create_default_context()
    with context.wrap_socket(socket.socket(), server_hostname=HOST) as skipped:
        assert skipped.version() is None              # Python really skips it
    stream = DeadlineStream(socket.socket(), HttpAttempt(LONG), SocketGuard())
    with pytest.raises(httpcore.ConnectError, match="tls_not_established"):
        stream.start_tls(context, HOST, LONG)
    assert stream._sock.fileno() == -1


@pytest.mark.parametrize("wrapped", [False, True])
def test_a_stream_without_tls_refuses_to_send_and_receive(wrapped) -> None:
    for action in (lambda s: s.write(KEY.encode(), LONG), lambda s: s.read(10, LONG)):
        ours, theirs = socket.socketpair()
        with theirs:
            if wrapped:                               # an SSLSocket without a session
                ours = ssl.create_default_context().wrap_socket(
                    ours, server_hostname=HOST, do_handshake_on_connect=False)
            stream = DeadlineStream(ours, HttpAttempt(LONG), SocketGuard())
            with pytest.raises((httpcore.WriteError, httpcore.ReadError),
                               match="tls_not_established"):
                action(stream)
            assert theirs.recv(100) == b""            # closed, nothing was sent


def test_a_server_that_speaks_no_tls_receives_no_request(serve, make) -> None:
    received = []

    def script(connection):
        received.append(connection.sock.recv(65536))
        connection.send(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n")
        record_raw(received)(connection)

    server = serve(script, tls=False)
    result = fetch(make(), server.port)
    assert isinstance(result.error, httpx.ConnectError) and result.verdict is NETWORK
    server.join()
    assert received[0][0] == 0x16                     # a TLS handshake record
    assert KEY.encode() not in b"".join(received) and b"GET" not in b"".join(received)


@pytest.mark.parametrize("problem", ["untrusted", "wrong host"])
def test_a_wrong_certificate_receives_no_request(serve, make, problem) -> None:
    server = serve(ok)
    transport = make() if problem == "wrong host" else DeadlineTransport(
        ssl_context=ssl.create_default_context(), backend=DeadlineBackend(Addresses()))
    host = "other.test" if problem == "wrong host" else HOST
    result = fetch(transport, server.port, host=host)
    transport.close()
    assert isinstance(result.error, httpx.ConnectError) and result.verdict is NETWORK
    server.join()
    assert server.connections[0].request == b""


# --- Connecting (HT-9, HT-10) ----------------------------------------------------------


@pytest.fixture
def full_queue():
    """A port on every loopback address whose accept queue is full, so that
    a connect hangs in SYN_SENT."""
    listener = socket.socket()
    listener.bind(("0.0.0.0", 0))
    listener.listen(0)
    port = listener.getsockname()[1]
    fillers = []
    for _ in range(4):
        filler = socket.socket()
        filler.setblocking(False)
        filler.connect_ex(("127.0.0.1", port))
        fillers.append(filler)
    time.sleep(0.05)
    baseline = syn_sent(port)
    yield port
    assert syn_sent(port) <= baseline                 # nothing of the attempt is left
    for item in (*fillers, listener):
        item.close()


def syn_sent(port: int) -> int:
    lines = Path("/proc/net/tcp").read_text().splitlines()[1:]
    return sum(line.split()[2].endswith(f":{port:04X}") and line.split()[3] == "02"
               for line in lines)


def test_hanging_connect_ends_at_the_deadline(full_queue, make) -> None:
    result = fetch(make(), full_queue, SHORT)
    assert_deadline(result)
    assert isinstance(result.error, httpx.TransportError)


def test_ht9_the_watchdog_alone_breaks_off_a_hanging_connect(full_queue, make) -> None:
    result = fetch(make(backend=WatchdogOnly), full_queue, SHORT)
    assert_deadline(result)
    assert result.attempt.intervention.kind is InterventionKind.WATCHDOG


def test_ht9_seam_is_not_reachable_from_production() -> None:
    assert set(inspect.signature(DeadlineBackend).parameters) == {"resolver"}
    assert set(inspect.signature(DeadlineTransport).parameters) == {"ssl_context", "backend"}
    tree = ast.parse(Path(http_transport.__file__).read_text())
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                for alias in node.names}
    assert "os" not in imported                       # no way to read the environment
    package = Path(http_transport.__file__).parent
    users = [path.name for path in package.glob("*.py") if "_connect_limit" in path.read_text()]
    assert users == ["http_transport.py"]


@pytest.mark.parametrize(("timeout", "remaining", "expected"), [
    (10.0, 190.0, (10.0, False)), (None, 190.0, (10.0, False)),
    (10.0, 3.0, (3.0, True)), (10.0, 10.0, (10.0, True)),
    # The setting can only lower the maximum of 10 s.
    (5.0, 190.0, (5.0, False)), (15.0, 190.0, (10.0, False)), (15.0, 12.0, (10.0, False))])
def test_connect_limit_is_bounded_by_the_deadline(timeout, remaining, expected) -> None:
    assert DeadlineBackend(Addresses())._connect_limit(timeout, remaining) == expected


def test_the_socket_is_registered_before_connect(serve, make, monkeypatch) -> None:
    server = serve(ok)
    transport = make()
    seen = []

    class Socket(socket.socket):
        def connect(self, address):
            guard = transport.backend._current[1]
            seen.append((guard._duplicate is not None
                         and os.path.sameopenfile(guard._duplicate.fileno(), self.fileno()),
                         guard._duplicate.fileno() != self.fileno()))
            return super().connect(address)

    monkeypatch.setattr(http_transport.socket, "socket", Socket)
    assert fetch(transport, server.port).verdict is IN_TIME
    assert seen == [(True, True)]


@pytest.mark.parametrize("moment", ["before connect", "after connect"])
@pytest.mark.parametrize("backend", [DeadlineBackend, WatchdogOnly])
def test_deadline_between_registration_and_the_end_of_connect(
        serve, make, monkeypatch, moment, backend) -> None:
    received = []
    server = serve(record_raw(received), tls=False)
    transport = make(backend=backend)

    class Socket(socket.socket):
        def connect(self, address):
            if moment == "before connect":            # nothing to shut down yet
                past_the_deadline(transport.backend._current[0])
                self.settimeout(LONG)
                super().connect(address)
            else:
                super().connect(address)
                past_the_deadline(transport.backend._current[0])

    streams = []
    monkeypatch.setattr(http_transport, "DeadlineStream",
                        lambda *args: streams.append(args) or DeadlineStream(*args))
    monkeypatch.setattr(http_transport.socket, "socket", Socket)
    result = fetch(transport, server.port, SHORT)
    assert_deadline(result)
    assert result.attempt.intervention is not None
    assert streams == []                              # stopped by the check itself
    server.join()
    assert received == []                             # no TLS was started


def test_six_unreachable_addresses_share_one_deadline(full_queue, make) -> None:
    transport = make(*(f"127.0.0.{n}" for n in range(1, 7)))
    result = fetch(transport, full_queue, 0.5, connect=0.2)
    assert_deadline(result, 0.5)


def test_the_connect_timeout_holds_per_address(full_queue, make) -> None:
    result = fetch(make("127.0.0.1", "127.0.0.2"), full_queue, connect=0.2)
    assert isinstance(result.error, httpx.ConnectTimeout) and result.verdict is NETWORK
    assert 0.4 <= result.elapsed < 0.4 + TOLERANCE


def test_the_next_address_is_tried(serve, make) -> None:
    server = serve(ok)                                # listens on 127.0.0.1 only
    assert fetch(make("127.0.0.2", "127.0.0.1"), server.port).verdict is IN_TIME


def test_a_refused_connection_is_an_ordinary_network_error(make) -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    result = fetch(make(), port)
    assert isinstance(result.error, httpx.ConnectError) and result.verdict is NETWORK


@pytest.mark.parametrize("failing", ["dup", "socket"])
def test_no_descriptor_left_is_an_ordinary_network_error(serve, make, monkeypatch, failing) -> None:
    server = serve(ok)

    class Socket(socket.socket):
        def __init__(self, *args, **kwargs):
            if failing == "socket":
                raise OSError(24, "Too many open files")
            super().__init__(*args, **kwargs)

        def dup(self):
            raise OSError(24, "Too many open files")

    transport = make()
    monkeypatch.setattr(http_transport.socket, "socket", Socket)
    result = fetch(transport, server.port)
    assert isinstance(result.error, httpx.ConnectError) and result.verdict is NETWORK


def test_hanging_dns_through_the_transport(make, tmp_path) -> None:
    helper = tmp_path / "helper.py"
    helper.write_text("import time; time.sleep(60)")
    transport = make(resolver=DnsResolver(helper_path=helper))
    assert_deadline(fetch(transport, 443, SHORT))
    assert transport.backend.resolver.leftovers == 0


# --- TLS, sending, headers, body (HT-1, HT-2, HT-3, HT-6, HT-11) -----------------------------


def server_saw_the_end(server, result) -> None:
    server.join()
    ended = server.connections[0].ended_at
    assert ended is not None and ended - result.attempt.deadline_at < TOLERANCE


def test_hanging_tls_handshake(serve, make) -> None:
    received = []
    server = serve(record_raw(received), tls=False)
    result = fetch(make(), server.port, SHORT)
    assert_deadline(result)
    assert result.attempt.intervention.kind is InterventionKind.WATCHDOG
    server_saw_the_end(server, result)
    assert KEY.encode() not in b"".join(received)


def test_stalled_sending(serve, make) -> None:
    release = threading.Event()
    server = serve(lambda connection: release.wait(10))
    result = fetch(make(), server.port, SHORT, method="POST", content=b"x" * 64_000_000)
    release.set()
    assert_deadline(result)
    assert result.attempt.intervention.kind is InterventionKind.WATCHDOG


HEAD = b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n"
CHUNKED = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
UNTIL_CLOSE = b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n"


@pytest.mark.parametrize("script", [
    pytest.param(lambda c: None, id="headers absent"),
    pytest.param(lambda c: c.trickle(HEAD, 0.05), id="headers trickle"),
    pytest.param(lambda c: c.send(HEAD + b"part"), id="body hangs"),
    pytest.param(lambda c: (c.send(HEAD), c.trickle(b"x" * 1000, 0.05)), id="body trickles"),
    pytest.param(lambda c: c.send(CHUNKED + b"4\r\npart\r\n"), id="chunked body hangs"),
    pytest.param(lambda c: c.send(UNTIL_CLOSE + b"part"), id="body until close hangs"),
])
def test_the_watchdog_breaks_off_headers_and_body(serve, make, script) -> None:
    server = serve(lambda c: (c.read_request(), script(c), c.wait_for_end()))
    result = fetch(make(), server.port, SHORT)
    assert_deadline(result)
    assert result.attempt.intervention.kind is InterventionKind.WATCHDOG
    server_saw_the_end(server, result)


def test_truncated_normal_return_is_not_in_time(serve, make) -> None:
    server = serve(lambda c: (c.read_request(), c.send(UNTIL_CLOSE + b"part"), c.wait_for_end()))
    result = fetch(make(), server.port, SHORT)
    assert result.error is None and result.body == b"part"      # no exception at all
    assert_deadline(result)


# --- Complete bodies and the last needed read (HT-12, HT-13) ----------------------------------


@pytest.mark.parametrize("response", [
    pytest.param(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\nbody", id="content-length"),
    pytest.param(CHUNKED + b"4\r\nbody\r\n0\r\n\r\n", id="chunked"),
])
def test_body_read_in_time_stays_in_time_after_the_deadline(serve, make, response) -> None:
    # ``between`` stands for a heartbeat that runs past the deadline.
    server = serve(lambda c: (c.read_request(), c.send(response), c.wait_for_end()))
    result = fetch(make(), server.port, SHORT, between=past_the_deadline)
    assert (result.verdict, result.body, result.error) == (IN_TIME, b"body", None)
    assert result.attempt._body_completed_at < result.attempt.deadline_at
    assert result.attempt.intervention.kind is InterventionKind.WATCHDOG


@pytest.mark.parametrize(("first", "rest"), [
    pytest.param(b"HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\nbody", b"rest", id="content-length"),
    pytest.param(CHUNKED + b"4\r\nbody\r\n", b"0\r\n\r\n", id="only the final chunk missing"),
    pytest.param(UNTIL_CLOSE + b"body", b"", id="until close"),
])
def test_rest_in_the_system_buffer_does_not_count_as_read(serve, make, first, rest) -> None:
    def script(connection):
        connection.read_request()
        connection.send(first)
        time.sleep(0.1)
        connection.send(rest)                         # arrives before the deadline
        connection.wait_for_end()

    server = serve(script)
    result = fetch(make(), server.port, SHORT, between=past_the_deadline)
    assert result.verdict is EXCEEDED and result.body == b"body"


def test_a_long_body_in_many_reads(serve, make) -> None:
    body = os.urandom(3_000_000)
    pieces = b"".join(b"%x\r\n%s\r\n" % (len(p), p) for p in
                      (body[i:i + 70_000] for i in range(0, len(body), 70_000)))
    for response in (b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body,
                     CHUNKED + pieces + b"0\r\n\r\n"):
        server = serve(lambda c, r=response: (c.read_request(), c.send(r), c.wait_for_end()))
        result = fetch(make(), server.port)
        assert result.verdict is IN_TIME and result.body == body and result.chunks > 10


def test_responses_around_the_deadline(serve, make) -> None:
    delays = [0.02 * n for n in range(1, 21)]         # 0.02 ... 0.40 s, deadline 0.2 s
    pending = iter(delays)

    def script(connection):
        connection.read_request()
        time.sleep(next(pending))
        ok_body = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"
        connection.send(ok_body)
        connection.wait_for_end()

    server = serve(script)
    transport = make()
    verdicts = []
    for number, _ in enumerate(delays, 1):
        result = fetch(transport, server.port, 0.2)
        server.join(number)
        attempt = result.attempt
        in_time = (result.error is None and attempt._last_read_at is not None
                   and attempt._last_read_at < attempt.deadline_at)
        assert (result.verdict is IN_TIME) == in_time
        assert result.verdict in (IN_TIME, EXCEEDED)
        verdicts.append(result.verdict)
    assert {IN_TIME, EXCEEDED} == set(verdicts)


@pytest.mark.parametrize("late", [False, True])
def test_connection_lost_before_the_deadline_is_a_network_error(serve, make, late) -> None:
    server = serve(lambda c: (c.read_request(), c.send(HEAD + b"part")))
    between = past_the_deadline if late else None
    result = fetch(make(), server.port, SHORT if late else LONG, between=between)
    assert isinstance(result.error, httpx.TransportError)
    assert result.verdict is (EXCEEDED if late else NETWORK)


def test_ordinary_read_timeout_is_a_network_error(serve, make) -> None:
    server = serve(lambda c: (c.read_request(), c.wait_for_end()))
    result = fetch(make(), server.port, read=0.2)
    assert isinstance(result.error, httpx.ReadTimeout) and result.verdict is NETWORK


# --- Ownership of the descriptors, clean-up (V1, HT-15) ---------------------------------------


def connected_pair():
    ours, theirs = socket.socketpair()
    ours.settimeout(LONG)
    return ours, theirs


def test_the_guard_closes_only_its_own_duplicate() -> None:
    ours, theirs = connected_pair()
    with ours, theirs:
        guard = SocketGuard()
        assert guard.register(ours)
        duplicate = guard._duplicate
        assert duplicate.fileno() != ours.fileno() and not duplicate.get_inheritable()
        guard.release()
        guard.release()
        assert duplicate.fileno() == -1
        ours.sendall(b"still open")
        assert theirs.recv(100) == b"still open"


def test_abort_ends_the_connection_and_refuses_later_sockets() -> None:
    ours, theirs = connected_pair()
    with ours, theirs:
        guard = SocketGuard()
        guard.register(ours)
        guard.abort()
        assert ours.recv(10) == b"" and ours.fileno() >= 0
        assert guard.aborted and guard._duplicate is None
        assert guard.register(ours) is False and guard._duplicate is None


def test_a_second_registration_closes_the_first_duplicate() -> None:
    ours, theirs = connected_pair()
    with ours, theirs:
        guard = SocketGuard()
        guard.register(ours)
        first = guard._duplicate
        guard.register(theirs)
        assert first.fileno() == -1
        guard.release()


def test_a_failed_duplicate_keeps_the_earlier_one_owned() -> None:
    ours, theirs = connected_pair()
    with ours, theirs:
        guard = SocketGuard()
        guard.register(ours)
        first = guard._duplicate
        with pytest.raises(OSError):
            guard.register(ClosedSocket())
        assert guard._duplicate is first
        guard.release()
        assert first.fileno() == -1


# --- An error while closing never replaces the network error ------------------------------


@pytest.fixture
def closing_fails(monkeypatch):
    """Every client socket, duplicate and TLS socket closes and then raises.
    The sockets of the test server are not affected."""
    closed = []

    def failing(base):
        class Failing(base):
            pause = 0.0

            def close(self):
                if self.fileno() < 0:
                    return
                super().close()
                closed.append(base.__name__)
                time.sleep(Failing.pause)
                raise OSError(f"close failed {KEY}")
        return Failing

    plain, secured = failing(socket.socket), failing(ssl.SSLSocket)
    names = {name: getattr(socket, name) for name in dir(socket)}
    monkeypatch.setattr(http_transport, "socket", SimpleNamespace(**{**names, "socket": plain}))
    return SimpleNamespace(closed=closed, plain=plain, secured=secured, use=lambda transport: (
        setattr(transport._pool._ssl_context, "sslsocket_class", secured), transport)[1])


def assert_closing_was_logged(caplog, failing) -> None:
    messages = [r.getMessage() for r in caplog.records
                if "closing a socket failed" in r.getMessage()]
    assert messages == ["LL2 HTTP transport: closing a socket failed: error=OSError"] * len(messages)
    assert messages and failing.closed
    assert KEY not in caplog.text and "close failed" not in caplog.text


@pytest.mark.parametrize(("script", "options", "error", "verdict"), [
    (lambda c: c.read_request(), {}, httpx.RemoteProtocolError, NETWORK),
    (lambda c: (c.read_request(), c.send(HEAD + b"part")), {}, httpx.RemoteProtocolError, NETWORK),
    (lambda c: (c.read_request(), c.wait_for_end()), {"read": 0.2}, httpx.ReadTimeout, NETWORK),
    (lambda c: (c.read_request(), c.send(HEAD + b"part"), c.wait_for_end()), {"read": 0.2},
     httpx.ReadTimeout, NETWORK),
    (lambda c: (c.read_request(), c.wait_for_end()), {"seconds": SHORT},
     httpx.TransportError, EXCEEDED),
    (lambda c: (c.read_request(), c.send(HEAD + b"part"), c.wait_for_end()), {"seconds": SHORT},
     httpx.TransportError, EXCEEDED),
    (ok, {}, None, IN_TIME),
], ids=["lost-headers", "lost-body", "timeout-headers", "timeout-body", "deadline-headers",
        "deadline-body", "complete"])
def test_failing_close_keeps_the_error_and_the_verdict(
        serve, make, closing_fails, caplog, script, options, error, verdict) -> None:
    server = serve(script)
    result = fetch(closing_fails.use(make()), server.port, **options)
    assert result.verdict is verdict
    assert result.error is None if error is None else isinstance(result.error, error)
    # The clean-up went on: the duplicate and the TLS socket are both closed.
    assert {"socket", "SSLSocket"} <= set(closing_fails.closed)
    server.join()
    assert_closing_was_logged(caplog, closing_fails)


@pytest.mark.parametrize(("options", "error", "verdict"), [
    ({"connect": 0.2}, httpx.ConnectTimeout, NETWORK),
    ({"seconds": SHORT}, httpx.TransportError, EXCEEDED)], ids=["timeout", "deadline"])
def test_failing_close_after_a_hanging_handshake(
        serve, make, closing_fails, caplog, options, error, verdict) -> None:
    """Here ``wrap_socket`` closes the TLS socket itself and ignores an error."""
    server = serve(lambda c: c.wait_for_end(), tls=False)
    result = fetch(closing_fails.use(make()), server.port, **options)
    assert isinstance(result.error, error) and result.verdict is verdict
    assert "close failed" not in str(result.error)
    assert_closing_was_logged(caplog, closing_fails)


def test_failing_close_after_a_refused_certificate(serve, make, closing_fails) -> None:
    server = serve(ok)
    result = fetch(closing_fails.use(make()), server.port, host="wrong.test")
    assert isinstance(result.error, httpx.ConnectError) and result.verdict is NETWORK
    assert "CERTIFICATE_VERIFY_FAILED" in str(result.error)


@pytest.mark.parametrize(("options", "error", "verdict"), [
    ({"connect": 0.2}, httpx.ConnectTimeout, NETWORK),
    ({"seconds": SHORT}, httpx.TransportError, EXCEEDED)], ids=["timeout", "deadline"])
def test_failing_close_after_a_hanging_connect(
        full_queue, make, closing_fails, caplog, options, error, verdict) -> None:
    result = fetch(make(), full_queue, **options)
    assert isinstance(result.error, error) and result.verdict is verdict
    assert closing_fails.closed == ["socket"] * 2                # duplicate and socket
    assert_closing_was_logged(caplog, closing_fails)


def test_failing_close_does_not_stop_the_next_address(serve, make, closing_fails) -> None:
    server = serve(ok)
    result = fetch(closing_fails.use(make("127.0.0.2", "127.0.0.1")), server.port)
    assert (result.verdict, result.body) == (IN_TIME, b"ok")


def test_the_moment_of_the_failure_is_from_before_the_close(serve, make, closing_fails) -> None:
    """The error comes before the deadline; closing fails only after it."""
    closing_fails.secured.pause = SHORT + 0.1
    server = serve(lambda c: (c.read_request(), c.wait_for_end()))
    result = fetch(closing_fails.use(make()), server.port, SHORT, read=0.1)
    assert result.elapsed > SHORT
    assert isinstance(result.error, httpx.ReadTimeout) and result.verdict is NETWORK


def test_ctrl_c_during_connect_is_kept_when_closing_fails(make, closing_fails, monkeypatch) -> None:
    interruption = KeyboardInterrupt()

    def connect(self, address):
        raise interruption

    monkeypatch.setattr(closing_fails.plain, "connect", connect)
    transport = make()
    with pytest.raises(KeyboardInterrupt) as raised:
        fetch(transport, 443)
    assert raised.value is interruption and closing_fails.closed == ["socket"] * 2


@pytest.mark.parametrize("action", ["register", "release", "abort"])
def test_the_guard_survives_a_failing_close(closing_fails, caplog, action) -> None:
    ours, theirs = connected_pair()
    with ours, theirs:
        guard = SocketGuard()
        with closing_fails.plain(fileno=socket.dup(ours.fileno())) as source_:
            guard.register(source_)
            duplicate = guard._duplicate
            if action == "register":
                assert guard.register(ours) is True              # no network error
                guard.release()
            else:
                getattr(guard, action)()
            assert duplicate.fileno() == -1 and guard._duplicate is None
            assert_closing_was_logged(caplog, closing_fails)
            os.close(source_.detach())


class ClosedSocket:
    def dup(self):
        raise OSError(9, "Bad file descriptor")


def test_a_watchdog_that_cannot_start_leaves_no_attempt(make, monkeypatch) -> None:
    transport = make()

    def fail(self):
        raise RuntimeError("can't start new thread")

    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", fail)
        with pytest.raises(RuntimeError):
            transport.begin_attempt(LONG)
    transport.begin_attempt(LONG)
    transport.end_attempt()


def test_a_late_abort_does_not_hit_a_reused_descriptor() -> None:
    ours, theirs = connected_pair()
    guard = SocketGuard()
    guard.register(ours)
    number = guard._duplicate.fileno()
    guard.release()
    with ours, theirs:
        reused, other = socket.socketpair()           # takes the free number
        with reused, other:
            assert number in (reused.fileno(), other.fileno())
            guard.abort()
            reused.sendall(b"alive")
            assert other.recv(10) == b"alive"


def test_the_lock_is_free_while_breaking_off() -> None:
    entered, release = threading.Event(), threading.Event()
    closed = []
    guard = SocketGuard()
    guard._duplicate = SimpleNamespace(
        shutdown=lambda how: (entered.set(), release.wait(10)),
        close=lambda: closed.append(threading.current_thread()))
    thread = threading.Thread(target=guard.abort)
    thread.start()
    try:
        assert entered.wait(5)
        before = time.monotonic()
        guard.release()                               # does not close it a second time
        assert guard.register(None) is False
        assert time.monotonic() - before < 0.05 and closed == []
    finally:
        release.set()
        thread.join(5)
    assert closed == [thread]


def test_abort_racing_with_release_closes_once() -> None:
    for _ in range(300):
        ours, theirs = connected_pair()
        with ours, theirs:
            guard = SocketGuard()
            guard.register(ours)
            barrier = threading.Barrier(2)
            thread = threading.Thread(target=lambda: (barrier.wait(5), guard.abort()))
            thread.start()
            barrier.wait(5)
            guard.release()
            thread.join(5)
            assert guard._duplicate is None


def test_late_timer_thread_is_kept_and_never_blocks(make, caplog, monkeypatch) -> None:
    entered, release = threading.Event(), threading.Event()
    monkeypatch.setattr(SocketGuard, "abort", lambda self: (entered.set(), release.wait(10)))
    transport = make()
    attempt = transport.begin_attempt(0.02)
    try:
        assert entered.wait(5)
        before = time.monotonic()
        with caplog.at_level(logging.WARNING, logger="app.ingestion.ll2"):
            transport.end_attempt()
            assert time.monotonic() - before < 0.05 + 0.05
            assert transport.backend.late_watchdogs == 1
            transport.begin_attempt(LONG)             # the next one is not blocked
            transport.end_attempt()
            transport.close()
        assert "1 timer thread(s) left at close" in caplog.text
    finally:
        release.set()
        attempt._timer.join(5)
    transport.begin_attempt(LONG)
    transport.end_attempt()
    assert transport.backend._late == []


def test_interruption_while_connecting_or_reading_cleans_up(serve, make, monkeypatch) -> None:
    server = serve(lambda c: (c.read_request(), c.send(HEAD + b"part"), c.wait_for_end()))
    transport = make()

    def interrupt(*args):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        fetch(transport, server.port, between=interrupt)
    server.join()
    assert transport._pool.connections == [] and transport.backend._current is None

    class Socket(socket.socket):
        connect = interrupt

    monkeypatch.setattr(http_transport.socket, "socket", Socket)
    with pytest.raises(KeyboardInterrupt):
        fetch(transport, server.port)


def test_many_attempts_leave_nothing_behind(serve, make) -> None:
    server = serve(ok)
    transport = make()
    fetch(transport, server.port)
    server.join()
    before = footprint()
    for number in range(2, 32):
        server.script = ok if number % 2 else (lambda c: (c.read_request(), c.wait_for_end()))
        result = fetch(transport, server.port, LONG if number % 2 else 0.25)
        assert result.verdict is (IN_TIME if number % 2 else EXCEEDED)
        server.join(number)
        assert footprint() == before
