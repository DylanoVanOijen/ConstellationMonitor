"""A local HTTPS server on a real loopback socket for the WP6b.3 tests.

The certificate is made by OpenSSL in a temporary directory during the
test run; nothing of it is stored in the repository."""

import shutil
import socket
import ssl
import subprocess
import threading
import time
from pathlib import Path

import pytest

HOST = "ll.test"


def make_certificate(directory: Path) -> tuple[Path, Path]:
    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.fail("ENVIRONMENT PROBLEM: OpenSSL is not installed; the HTTPS tests of "
                    "WP6b.3 need the 'openssl' program and are never skipped", pytrace=False)
    certificate, key = directory / "certificate.pem", directory / "key.pem"
    result = subprocess.run(
        [openssl, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
         "-nodes", "-days", "2", "-subj", f"/CN={HOST}",
         "-addext", f"subjectAltName=DNS:{HOST},DNS:localhost",
         "-keyout", str(key), "-out", str(certificate)],
        capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        pytest.fail(f"ENVIRONMENT PROBLEM: OpenSSL made no certificate: {result.stderr}",
                    pytrace=False)
    return certificate, key


class Connection:
    """The server side of one accepted connection."""

    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.request = b""
        self.ended_at: float | None = None      # the client's end was seen

    def read_request(self) -> bytes:
        while b"\r\n\r\n" not in self.request:
            part = self.sock.recv(65536)
            if not part:
                break
            self.request += part
        return self.request

    def send(self, data: bytes) -> None:
        self.sock.sendall(data)

    def trickle(self, data: bytes, pause: float) -> None:
        for index in range(len(data)):
            self.send(data[index:index + 1])
            time.sleep(pause)

    def wait_for_end(self) -> None:
        """Until the client ends the connection."""
        try:
            while self.sock.recv(65536):
                pass
        except OSError:
            pass
        self.ended_at = time.monotonic()


class HttpsServer:
    """Runs ``script(connection)`` for every connection, in a thread.
    ``tls=False`` leaves the raw TCP bytes to the script."""

    def __init__(self, script, certificate: tuple[Path, Path], *, tls: bool = True,
                 alpn: list[str] | None = None):
        self.script = script
        self.connections: list[Connection] = []
        self.errors: list[BaseException] = []
        self._tls = None
        if tls:
            self._tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self._tls.load_cert_chain(*certificate)
            if alpn:
                self._tls.set_alpn_protocols(alpn)
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._listener.settimeout(0.05)
        self.port = self._listener.getsockname()[1]
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._thread = threading.Thread(target=self._accept)
        self._thread.start()

    def _accept(self) -> None:
        while not self._stop.is_set():
            try:
                sock, _ = self._listener.accept()
            except TimeoutError:
                continue
            thread = threading.Thread(target=self._serve, args=(sock,))
            thread.start()
            self._threads.append(thread)

    def _serve(self, sock: socket.socket) -> None:
        sock.settimeout(10)
        connection = Connection(sock)
        self.connections.append(connection)
        try:
            if self._tls is not None:
                connection.sock = self._tls.wrap_socket(sock, server_side=True)
            self.script(connection)
        except OSError as exc:
            self.errors.append(exc)
            connection.ended_at = connection.ended_at or time.monotonic()
        finally:
            connection.sock.close()
            sock.close()

    def join(self, expected: int = 1) -> None:
        """Until ``expected`` connections in total were accepted and every
        one has been handled."""
        limit = time.monotonic() + 5
        while len(self._threads) < expected:
            assert time.monotonic() < limit, "an expected connection did not arrive"
            time.sleep(0.001)
        for thread in list(self._threads):
            thread.join(10)
            assert not thread.is_alive(), "a server thread did not end"

    def close(self) -> None:
        self._stop.set()
        self._thread.join(5)
        self.join(0)
        self._listener.close()
