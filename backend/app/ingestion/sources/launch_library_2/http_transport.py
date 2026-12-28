"""The own HTTP transport under the deadline of an attempt (WP6b.3;
implementation design 6.11.9.9, decisions (1), (4), (7) and (8)).

* ``DeadlineTransport``: a small ``httpx.HTTPTransport`` with an own
  ``httpcore`` pool: HTTPS and HTTP/1.1 only, no keep-alive, no proxy.
* ``DeadlineBackend``: DNS in the helper process, then a socket that the
  watchdog knows *before* ``connect()``.
* ``DeadlineStream``: one connection; records the moment of every socket
  operation and never sends anything outside TLS.
* ``SocketGuard``: what the watchdog may break off.

Who owns which descriptor:

* The client's socket belongs to ``DeadlineBackend`` while connecting and
  to ``DeadlineStream`` afterwards. TLS moves it to an ``SSLSocket``; the
  watchdog never touches it.
* The duplicate (``socket.dup()``) belongs to the guard. Whoever takes it
  out of the guard, under its lock, is from then on the only owner, and
  shuts it down or closes it outside the lock. So it is closed exactly
  once and a descriptor number that is in use again is never hit.

One attempt at a time, from one thread; only the watchdog runs elsewhere.
"""

from __future__ import annotations

import select
import socket
import ssl
import threading
import typing

import httpcore
import httpx

from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.sources.launch_library_2.dns_resolver import (
    DnsDeadlineExceeded,
    DnsResolver,
    ResolvedAddress,
)
from app.ingestion.sources.launch_library_2.http_deadline import (
    HttpAttempt,
    InterventionKind,
)

logger = get_ingestion_logger("app.ingestion.ll2")

# The maximum per address (decision 104), also when the request carries no
# connect timeout. The setting can only lower it.
DEFAULT_CONNECT_TIMEOUT_SECONDS = 10.0


def _close_socket(sock: socket.socket) -> None:
    """Close ``sock``; an error is only logged, with its type and never its
    text. So it cannot replace the network error that is being handled,
    count as one itself, or stop the rest of the clean-up."""
    try:
        sock.close()
    except Exception as exc:  # noqa: BLE001 - only the type, never the text
        logger.warning("LL2 HTTP transport: closing a socket failed: error=%s",
                       type(exc).__name__)


class SocketGuard:
    """The duplicate socket through which the watchdog breaks off an
    attempt. The lock is held only to change the state, never during a
    shutdown, a close or a wait."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._duplicate: socket.socket | None = None
        self._aborted = False

    @property
    def aborted(self) -> bool:
        return self._aborted

    def register(self, sock: socket.socket) -> bool:
        """Duplicate ``sock``; False (nothing registered) after ``abort``."""
        with self._lock:
            if self._aborted:
                return False
            # ``dup`` does not block. It copies the timeout, so the caller
            # sets that first: both descriptors share the blocking mode.
            duplicate = sock.dup()
            previous, self._duplicate = self._duplicate, duplicate
        if previous is not None:
            _close_socket(previous)
        return True

    def abort(self) -> None:
        """Break off the connection; called by the watchdog. Every later
        registration is refused."""
        with self._lock:
            self._aborted = True
            taken, self._duplicate = self._duplicate, None
        if taken is None:
            return
        try:
            taken.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass          # not connected yet: the check after connect() decides
        finally:
            _close_socket(taken)

    def release(self) -> None:
        """The connection is done: close the duplicate, without a shutdown."""
        with self._lock:
            taken, self._duplicate = self._duplicate, None
        if taken is not None:
            _close_socket(taken)


def _deadline_error(attempt: HttpAttempt, error: type[Exception]) -> Exception:
    attempt.record_intervention(InterventionKind.TIME_LIMIT)
    attempt.record_failure()
    return error("http_deadline_exceeded")


class DeadlineStream(httpcore.NetworkStream):
    """One connection. Timeouts per operation stay as they are; the total
    deadline is enforced by the watchdog through the guard."""

    def __init__(self, sock: socket.socket, attempt: HttpAttempt, guard: SocketGuard):
        self._sock = sock
        self._attempt = attempt
        self._guard = guard

    def _over(self) -> bool:
        return self._guard.aborted or self._attempt.expired()

    def _require_tls(self, error: type[Exception]) -> None:
        """Nothing is read or written unless a TLS session exists.
        ``wrap_socket`` skips the handshake for a socket that is no longer
        connected and then returns an ``SSLSocket`` that would send plain
        text; ``version()`` is None for such a socket."""
        if not isinstance(self._sock, ssl.SSLSocket) or self._sock.version() is None:
            self._attempt.record_failure()
            self.close()
            raise error("tls_not_established")

    def start_tls(self, ssl_context: ssl.SSLContext, server_hostname: str | None = None,
                  timeout: float | None = None) -> DeadlineStream:
        try:
            if self._over():
                raise _deadline_error(self._attempt, httpcore.ConnectTimeout)
            try:
                self._sock.settimeout(timeout)
                self._sock = ssl_context.wrap_socket(
                    self._sock, server_hostname=server_hostname)
            except TimeoutError as exc:
                self._attempt.record_failure()
                raise httpcore.ConnectTimeout(str(exc)) from exc
            except OSError as exc:
                self._attempt.record_failure()
                raise httpcore.ConnectError(str(exc)) from exc
            self._require_tls(httpcore.ConnectError)
            if self._over():
                raise _deadline_error(self._attempt, httpcore.ConnectTimeout)
        except BaseException:
            self.close()
            raise
        self._attempt.record_success()
        return self

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        self._require_tls(httpcore.ReadError)
        if self._over():
            # What the system still holds counts as not read (decision (5)).
            raise _deadline_error(self._attempt, httpcore.ReadTimeout)
        try:
            self._sock.settimeout(timeout)
            data = self._sock.recv(max_bytes)
        except TimeoutError as exc:
            self._attempt.record_failure()
            raise httpcore.ReadTimeout(str(exc)) from exc
        except OSError as exc:
            self._attempt.record_failure()
            raise httpcore.ReadError(str(exc)) from exc
        self._attempt.record_read()
        return data

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        rest = memoryview(buffer)
        while rest:
            self._require_tls(httpcore.WriteError)
            if self._over():
                raise _deadline_error(self._attempt, httpcore.WriteTimeout)
            try:
                self._sock.settimeout(timeout)
                rest = rest[self._sock.send(rest):]
            except TimeoutError as exc:
                self._attempt.record_failure()
                raise httpcore.WriteTimeout(str(exc)) from exc
            except OSError as exc:
                self._attempt.record_failure()
                raise httpcore.WriteError(str(exc)) from exc
        self._attempt.record_success()

    def close(self) -> None:
        # Both descriptors: the connection ends only when both are closed.
        self._guard.release()
        _close_socket(self._sock)

    def get_extra_info(self, info: str) -> typing.Any:
        if info == "ssl_object" and isinstance(self._sock, ssl.SSLSocket):
            return self._sock
        if info == "is_readable":
            if self._sock.fileno() < 0:
                return True
            poll = select.poll()
            poll.register(self._sock.fileno(), select.POLLIN)
            return bool(poll.poll(0))
        return None


class DeadlineBackend(httpcore.NetworkBackend):
    def __init__(self, resolver: DnsResolver | None = None):
        self.resolver = DnsResolver() if resolver is None else resolver
        self._current: tuple[HttpAttempt, SocketGuard] | None = None
        # V1: attempts whose timer thread did not end in time.
        self._late: list[HttpAttempt] = []

    # --- The attempt ---------------------------------------------------------

    def begin_attempt(self, seconds: float) -> HttpAttempt:
        """Start the deadline and the watchdog of the next attempt."""
        if self._current is not None:
            raise RuntimeError("the previous HTTP attempt has not ended")
        self._late = [late for late in self._late if late.watchdog_running]
        guard = SocketGuard()
        attempt = HttpAttempt(seconds, on_expire=guard.abort)
        # First known, then started: an interruption (Ctrl-C) in between
        # leaves an attempt that ``end_attempt`` can still stop.
        self._current = attempt, guard
        try:
            attempt.start()
        except BaseException:
            self.end_attempt()
            raise
        return attempt

    def end_attempt(self) -> None:
        """Stop the watchdog (V1: waits at most 0.05 s) and give up the
        duplicate. May be called more than once."""
        if self._current is None:
            return
        attempt, guard = self._current
        self._current = None
        if not attempt.stop():
            self._late.append(attempt)
        guard.release()

    @property
    def late_watchdogs(self) -> int:
        return sum(late.watchdog_running for late in self._late)

    def close(self) -> None:
        self.end_attempt()
        self.resolver.close()
        if self.late_watchdogs:
            logger.warning("LL2 HTTP watchdog: %d timer thread(s) left at close",
                           self.late_watchdogs)

    # --- httpcore ------------------------------------------------------------

    def connect_tcp(self, host: str, port: int, timeout: float | None = None,
                    local_address: str | None = None,
                    socket_options: typing.Iterable | None = None) -> httpcore.NetworkStream:
        if self._current is None:
            raise RuntimeError("no HTTP attempt has begun")
        attempt, guard = self._current
        try:
            addresses = self.resolver.resolve(host, port, attempt)
        except DnsDeadlineExceeded as exc:
            raise httpcore.ConnectTimeout(str(exc)) from exc
        except OSError as exc:
            raise httpcore.ConnectError(str(exc)) from exc
        error: Exception = httpcore.ConnectError("no address")
        for address in addresses:
            try:
                sock = self._connect(address, timeout, attempt, guard)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                error = exc
                if guard.aborted or attempt.expired():
                    break                       # one deadline for all addresses
                continue
            return DeadlineStream(sock, attempt, guard)
        raise error

    def connect_unix_socket(self, *args, **kwargs) -> httpcore.NetworkStream:
        raise NotImplementedError("LL2 is reached over TCP only")

    def _connect_limit(self, timeout: float | None, remaining: float) -> tuple[float, bool]:
        """The time limit of one ``connect()`` and whether it comes from the
        deadline. Never more than 10 s, and always bounded by the remaining
        deadline.

        TEST SEAM (HT-9, approved by the project owner): only a subclass in
        the tests overrides this, to show that the watchdog alone can break
        off a connect. There is deliberately no argument, setting or
        environment variable for it."""
        limit = (DEFAULT_CONNECT_TIMEOUT_SECONDS if timeout is None
                 else min(timeout, DEFAULT_CONNECT_TIMEOUT_SECONDS))
        return (remaining, True) if remaining <= limit else (limit, False)

    def _connect(self, address: ResolvedAddress, timeout: float | None,
                 attempt: HttpAttempt, guard: SocketGuard) -> socket.socket:
        remaining = attempt.remaining()
        if remaining <= 0:
            raise _deadline_error(attempt, httpcore.ConnectTimeout)
        limit, from_deadline = self._connect_limit(timeout, remaining)
        sock: socket.socket | None = None
        try:
            try:
                sock = socket.socket(address.family, address.type, address.proto)
                sock.settimeout(limit)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                if not guard.register(sock):
                    raise _deadline_error(attempt, httpcore.ConnectTimeout)
                sock.connect(address.sockaddr)
            except TimeoutError as exc:
                if from_deadline:
                    raise _deadline_error(attempt, httpcore.ConnectTimeout) from exc
                attempt.record_failure()
                raise httpcore.ConnectTimeout(str(exc)) from exc
            except OSError as exc:
                attempt.record_failure()
                raise httpcore.ConnectError(str(exc)) from exc
            # The watchdog may have fired between the registration and
            # connect(), when there was nothing to shut down yet.
            if guard.aborted or attempt.expired():
                raise _deadline_error(attempt, httpcore.ConnectTimeout)
        except BaseException:
            guard.release()
            if sock is not None:
                _close_socket(sock)
            raise
        attempt.record_success()
        return sock


class DeadlineTransport(httpx.HTTPTransport):
    """``begin_attempt`` before and ``end_attempt`` after every request.

    httpx has no public setting for a network backend, so this replaces the
    internal attribute ``_pool`` (httpx 0.28.1; guarded by HT-17). A
    transport that is passed to ``httpx.Client`` also switches off its proxy
    variables."""

    def __init__(self, *, ssl_context: ssl.SSLContext | None = None,
                 backend: DeadlineBackend | None = None):
        context = httpx.create_ssl_context() if ssl_context is None else ssl_context
        super().__init__(verify=context)
        if not isinstance(getattr(self, "_pool", None), httpcore.ConnectionPool):
            raise RuntimeError("unexpected httpx version: HTTPTransport has no pool")
        self._pool.close()
        self.backend = DeadlineBackend() if backend is None else backend
        self._pool = httpcore.ConnectionPool(
            ssl_context=context,
            max_keepalive_connections=0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=self.backend,
        )

    def begin_attempt(self, seconds: float) -> HttpAttempt:
        return self.backend.begin_attempt(seconds)

    def end_attempt(self) -> None:
        self.backend.end_attempt()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.scheme != "https":
            raise httpx.UnsupportedProtocol("LL2 is reached over HTTPS only", request=request)
        return super().handle_request(request)

    def close(self) -> None:
        try:
            super().close()
        finally:
            self.backend.close()
