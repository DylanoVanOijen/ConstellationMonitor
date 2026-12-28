"""DNS under the deadline of an HTTP attempt (WP6b.3; implementation design
6.11.9.10, WB-15 Option B2; 6.11.9.9 (8), V1).

``getaddrinfo`` cannot be broken off inside a process, so every lookup
runs in a helper process (``dns_helper.py``) that can be killed. The
helper gets the host, the port and the deadline, and a closed environment
allowlist: no API key and no database password.

Accepted residual risk (project owner): starting the helper is itself not
interruptible. The deadline keeps running meanwhile and is checked as
soon as the start returns.
"""

from __future__ import annotations

import json
import os
import selectors
import signal
import socket
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.sources.launch_library_2.http_deadline import (
    HttpAttempt,
    InterventionKind,
)

logger = get_ingestion_logger("app.ingestion.ll2")

HELPER_PATH = Path(__file__).resolve().with_name("dns_helper.py")

# The only variables the helper receives: the two that change how the
# system resolver works. PATH is not needed (the interpreter is started by
# its absolute path) and neither is LANG (only numbers are returned).
ENVIRONMENT_ALLOWLIST = ("RES_OPTIONS", "LOCALDOMAIN")

# V1: upper bounds, fixed constants and not settings. Together with
# ``http_deadline.TIMER_JOIN_SECONDS`` at most 0.20 s per attempt.
TERMINATE_WAIT_SECONDS = 0.05
KILL_WAIT_SECONDS = 0.10

MAX_ANSWER_BYTES = 64 * 1024


class ResolvedAddress(NamedTuple):
    family: int
    type: int
    proto: int
    sockaddr: tuple


class DnsResolutionError(OSError):
    """The lookup failed. An ``OSError``, like ``socket.gaierror``, so the
    network layer treats it as an ordinary connect error. The text is a
    fixed reason without the host or any other detail."""


class DnsDeadlineExceeded(DnsResolutionError):
    """The deadline of the attempt passed before a usable answer."""


def helper_environment(environ: Mapping[str, str]) -> dict[str, str]:
    return {name: environ[name] for name in ENVIRONMENT_ALLOWLIST if name in environ}


def _parse_answer(answer: bytes) -> list[ResolvedAddress]:
    """The addresses of a complete, valid answer; else DnsResolutionError."""
    unusable = DnsResolutionError("dns_helper_unusable_answer")
    try:
        data = json.loads(answer)
    except ValueError:
        raise unusable from None
    if not isinstance(data, dict):
        raise unusable
    if "error" in data:
        number = data["error"]
        raise DnsResolutionError(
            f"dns_error {number}" if type(number) is int else "dns_error")
    try:
        found = [ResolvedAddress(family, kind, proto, tuple(address))
                 for family, kind, proto, address in data["addresses"]]
    except (KeyError, TypeError, ValueError):
        raise unusable from None
    for item in found:
        length = {socket.AF_INET: 2, socket.AF_INET6: 4}.get(item.family) \
            if type(item.family) is int else None
        if (len(item.sockaddr) != length or type(item.type) is not int
                or type(item.proto) is not int or not isinstance(item.sockaddr[0], str)
                or any(type(part) is not int for part in item.sockaddr[1:])):
            raise unusable
    if not found:
        raise unusable
    return found


class _HelperProcess(subprocess.Popen):
    """Registers itself before it starts: when Ctrl-C interrupts the start,
    the caller never receives the object, but it can still be ended."""

    def __init__(self, registry: list, *args, **kwargs):
        registry.append(self)
        super().__init__(*args, **kwargs)


class DnsResolver:
    """Resolves one name at a time; owned by one client (one thread)."""

    def __init__(self, *, helper_path: Path = HELPER_PATH):
        if not helper_path.is_absolute():
            raise ValueError("the DNS helper needs an absolute path")
        self._helper_path = helper_path
        self._leftovers: list[subprocess.Popen] = []
        # The helper between its creation and its clean-up.
        self._starting: list[subprocess.Popen] = []

    @property
    def leftovers(self) -> int:
        """Helper processes whose clean-up has not succeeded yet."""
        return len(self._leftovers)

    def resolve(self, host: str, port: int, attempt: HttpAttempt) -> list[ResolvedAddress]:
        """The addresses of ``host``. Raises ``DnsDeadlineExceeded`` at the
        deadline and ``DnsResolutionError`` for every other failure; the
        moment is recorded in ``attempt`` before any clean-up."""
        self.reap()
        if attempt.expired():
            raise self._deadline(attempt)
        try:
            process = self._start(host, port, attempt)
            # The start cannot be broken off, so check directly after it.
            if attempt.expired():
                raise self._deadline(attempt)
            answer = self._read_answer(process, attempt)
            try:
                found = _parse_answer(answer)
            except DnsResolutionError:
                attempt.record_failure()
                raise
            self._end(process)
        finally:
            # Every other way out, also Ctrl-C during the start itself.
            for process in list(self._starting):
                self._end(process)
        # The clean-up takes time as well: no answer is used too late.
        if attempt.expired():
            raise self._deadline(attempt)
        attempt.record_success()
        return found

    def reap(self) -> None:
        """Clean up what was left behind, without waiting."""
        remaining = []
        for process in self._leftovers:
            try:
                if process.poll() is None:
                    process.kill()
                    if process.poll() is None:
                        remaining.append(process)
            except OSError as exc:
                logger.warning("LL2 DNS helper: clean-up failed: pid=%s error=%s",
                               process.pid, type(exc).__name__)
                remaining.append(process)
        self._leftovers = remaining

    def close(self) -> None:
        """The last clean-up, for ``client.close()``; never waits. What is
        still left is taken over by the operating system."""
        self.reap()
        if self._leftovers:
            logger.warning("LL2 DNS helper: %d process(es) left at close",
                           len(self._leftovers))

    # --- Internals -----------------------------------------------------------

    @staticmethod
    def _deadline(attempt: HttpAttempt) -> DnsDeadlineExceeded:
        attempt.record_intervention(InterventionKind.TIME_LIMIT)
        attempt.record_failure()
        return DnsDeadlineExceeded("dns_deadline_exceeded")

    def _start(self, host: str, port: int, attempt: HttpAttempt) -> subprocess.Popen:
        try:
            if not os.path.isabs(sys.executable or ""):
                raise OSError("no absolute interpreter path")
            # -I: no PYTHON* variables, no user site, and neither the
            # script's nor the current directory on the import path.
            # -S: no site-packages.
            return _HelperProcess(
                self._starting,
                [sys.executable, "-I", "-S", str(self._helper_path),
                 host, str(port), repr(attempt.deadline_at)],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, bufsize=0, close_fds=True, cwd="/",
                env=helper_environment(os.environ),
            )
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self._starting.clear()                 # ``Popen`` cleaned it up itself
            attempt.record_failure()
            logger.warning("LL2 DNS helper: start failed: error=%s", type(exc).__name__)
            raise DnsResolutionError("dns_helper_start_failed") from None

    def _read_answer(self, process: subprocess.Popen, attempt: HttpAttempt) -> bytes:
        """Everything up to the end of the stream, before the deadline."""
        answer = b""
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                ready = selector.select(attempt.remaining())
                if attempt.expired():
                    raise self._deadline(attempt)
                if not ready:
                    continue
                part = os.read(process.stdout.fileno(), MAX_ANSWER_BYTES)
                if not part:
                    return answer
                answer += part
                if len(answer) > MAX_ANSWER_BYTES:
                    attempt.record_failure()
                    raise DnsResolutionError("dns_helper_unusable_answer")

    def _end(self, process: subprocess.Popen) -> None:
        """V1: end the helper, first normally and then by force, with bounded
        waits. Never raises an ordinary error: the result of the attempt
        does not depend on the clean-up."""
        # Registered first, so that an interruption (Ctrl-C) during the
        # clean-up does not lose the process.
        self._starting.clear()
        if getattr(process, "pid", None) is None:
            return                                 # interrupted before it existed
        self._leftovers.append(process)
        try:
            process.stdout.close()
        except OSError:
            pass
        for number, limit in ((signal.SIGTERM, TERMINATE_WAIT_SECONDS),
                              (signal.SIGKILL, KILL_WAIT_SECONDS)):
            try:
                process.send_signal(number)      # nothing when it already ended
                process.wait(limit)
                self._leftovers.remove(process)
                return
            except subprocess.TimeoutExpired:
                continue
            except OSError as exc:
                logger.warning("LL2 DNS helper: clean-up failed: pid=%s error=%s",
                               process.pid, type(exc).__name__)
        logger.warning("LL2 DNS helper: process %s did not end in time; it is checked "
                       "again later", process.pid)
