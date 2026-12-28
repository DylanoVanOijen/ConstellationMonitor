"""WP6b.3 step 3: DNS in a helper process (implementation design 6.11.9.10;
6.11.9.9 (8), V1; the component part of HT-7, HT-8 and HT-16). No external
DNS, no HTTP, no database: the real helper resolves only loopback names,
other behaviour comes from substitute helper programs."""

import ast
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import httpx
import pytest

from app.ingestion.sources.launch_library_2 import dns_resolver
from app.ingestion.sources.launch_library_2.dns_resolver import (
    ENVIRONMENT_ALLOWLIST,
    HELPER_PATH,
    KILL_WAIT_SECONDS,
    TERMINATE_WAIT_SECONDS,
    DnsDeadlineExceeded,
    DnsResolutionError,
    DnsResolver,
    ResolvedAddress,
    helper_environment,
)
from app.ingestion.sources.launch_library_2.http_deadline import (
    TIMER_JOIN_SECONDS,
    AttemptVerdict,
    HttpAttempt,
    InterventionKind,
)

TOLERANCE = 0.25                     # approved tolerance of the deadline tests
LONG = 20.0
ADDRESS = [int(socket.AF_INET), int(socket.SOCK_STREAM), 6, ["192.0.2.1", 443]]
ANSWER = json.dumps({"addresses": [ADDRESS]})
RESOLVED = ResolvedAddress(socket.AF_INET, socket.SOCK_STREAM, 6, ("192.0.2.1", 443))
IGNORE_TERM = "import signal; signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"


def descriptors() -> int:
    return len(os.listdir("/proc/self/fd"))


def children() -> set[str]:
    path = Path(f"/proc/self/task/{os.getpid()}/children")
    return set(path.read_text().split())


def ended(pid: int) -> bool:
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return True
    return state in "ZX"


@pytest.fixture(autouse=True)
def nothing_left_behind():
    before = descriptors(), children()
    yield
    assert (descriptors(), children()) == before


@pytest.fixture
def program(tmp_path):
    """A resolver with a substitute helper program."""
    def make(source: str) -> DnsResolver:
        path = tmp_path / "helper.py"
        path.write_text(textwrap.dedent(source))
        return DnsResolver(helper_path=path)
    return make


def real_helper_with(getaddrinfo: str) -> str:
    """The real helper program with a replaced ``getaddrinfo``."""
    return (f"import runpy, socket, time\n{getaddrinfo}\n"
            "socket.getaddrinfo = getaddrinfo\n"
            f"runpy.run_path({str(HELPER_PATH)!r}, run_name='__main__')\n")


HANGING = real_helper_with("def getaddrinfo(*a): time.sleep(60)")


@pytest.fixture
def started(monkeypatch):
    """Every helper process that was started."""
    processes = []
    original = dns_resolver._HelperProcess

    def popen(*args, **kwargs):
        processes.append(original(*args, **kwargs))
        return processes[-1]

    monkeypatch.setattr(dns_resolver, "_HelperProcess", popen)
    return processes


# --- Success -------------------------------------------------------------------


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1"])
def test_the_real_helper_resolves_a_local_name(host) -> None:
    attempt = HttpAttempt(LONG)
    resolver = DnsResolver()
    found = resolver.resolve(host, 443, attempt)
    expected = {(item[0], item[4]) for item in socket.getaddrinfo(
        host, 443, 0, socket.SOCK_STREAM)}
    assert {(item.family, item.sockaddr) for item in found} == expected
    assert attempt.intervention is None and resolver.leftovers == 0


def test_the_order_of_the_addresses_is_kept(program) -> None:
    second = [int(socket.AF_INET6), int(socket.SOCK_STREAM), 6, ["2001:db8::1", 443, 0, 0]]
    resolver = program(f"print({json.dumps({'addresses': [second, ADDRESS]})!r})")
    assert [a.sockaddr[0] for a in resolver.resolve("ll.test", 443, HttpAttempt(LONG))] == [
        "2001:db8::1", "192.0.2.1"]


# --- Failures before the deadline (HT-16) -----------------------------------------


def verdict_of(attempt: HttpAttempt) -> AttemptVerdict:
    return attempt.verdict(httpx.ConnectError("x"))


@pytest.mark.parametrize(("raises", "reason"), [
    ("socket.gaierror(socket.EAI_NONAME, 'sekrit')", f"dns_error {int(socket.EAI_NONAME)}"),
    ("UnicodeError('sekrit')", "dns_error"),
    ("OSError('sekrit')", "dns_error"),
])
def test_dns_error_is_an_ordinary_network_error(program, raises, reason) -> None:
    resolver = program(real_helper_with(f"def getaddrinfo(*a): raise {raises}"))
    attempt = HttpAttempt(LONG)
    with pytest.raises(DnsResolutionError) as caught:
        resolver.resolve("ll.test", 443, attempt)
    assert not isinstance(caught.value, DnsDeadlineExceeded)
    assert str(caught.value) == reason
    assert verdict_of(attempt) is AttemptVerdict.TRANSPORT_ERROR


@pytest.mark.parametrize("source", [
    "raise SystemExit(3)",
    "import os; os.abort()",
    "print('no json')",
    "print('[]')",
    "print('{}')",
    "print('{\"addresses\": []}')",
    "print('{\"addresses\": [[2, 1, 6, [\"192.0.2.1\"]]]}')",
    "print('{\"addresses\": [[1, 1, 0, [\"/tmp/x\", 1]]]}')",
    "print('{\"addresses\": [[[], 1, 0, [\"x\", 1]]]}')",
    "print('{\"addresses\": [[2, 1, 6, [192, 443]]]}')",
    f"print({ANSWER[:-4]!r})",
    "print('x' * 200000)",
])
def test_crash_or_unusable_answer_is_an_ordinary_network_error(program, source) -> None:
    attempt = HttpAttempt(LONG)
    with pytest.raises(DnsResolutionError, match="unusable_answer") as caught:
        program(source).resolve("ll.test", 443, attempt)
    assert not isinstance(caught.value, DnsDeadlineExceeded)
    assert verdict_of(attempt) is AttemptVerdict.TRANSPORT_ERROR


@pytest.mark.parametrize("executable", ["/nonexistent/python", "", None, "python3"])
def test_failed_start_is_an_ordinary_network_error(monkeypatch, caplog, executable) -> None:
    monkeypatch.setattr(dns_resolver.sys, "executable", executable)
    attempt = HttpAttempt(LONG)
    with caplog.at_level(logging.WARNING, logger="app.ingestion.ll2"):
        with pytest.raises(DnsResolutionError, match="start_failed"):
            DnsResolver().resolve("ll.test", 443, attempt)
    assert verdict_of(attempt) is AttemptVerdict.TRANSPORT_ERROR
    assert "start failed" in caplog.text


def test_failure_before_the_deadline_keeps_its_moment(program) -> None:
    # Handled after the deadline, but it failed before it.
    attempt = HttpAttempt(1.0)
    with pytest.raises(DnsResolutionError):
        program("raise SystemExit(3)").resolve("ll.test", 443, attempt)
    time.sleep(attempt.remaining() + 0.01)
    assert verdict_of(attempt) is AttemptVerdict.TRANSPORT_ERROR


# --- The deadline (HT-7) --------------------------------------------------------------


def expect_deadline(resolver: DnsResolver, attempt: HttpAttempt) -> None:
    with pytest.raises(DnsDeadlineExceeded):
        resolver.resolve("ll.test", 443, attempt)
    assert time.monotonic() - attempt.deadline_at < TOLERANCE
    assert attempt.intervention.kind is InterventionKind.TIME_LIMIT
    assert verdict_of(attempt) is AttemptVerdict.DEADLINE_EXCEEDED


def test_hanging_dns_ends_at_the_deadline(program, started) -> None:
    resolver = program(HANGING)
    expect_deadline(resolver, HttpAttempt(0.4))
    assert started[0].returncode is not None and resolver.leftovers == 0


def test_deadline_that_passes_while_the_process_starts(program, monkeypatch) -> None:
    original, processes = dns_resolver._HelperProcess, []

    def slow_start(*args, **kwargs):
        processes.append(original(*args, **kwargs))
        time.sleep(0.3)                                # past the deadline of 0.2 s
        return processes[-1]

    monkeypatch.setattr(dns_resolver, "_HelperProcess", slow_start)
    resolver = program(f"print({ANSWER!r})")            # its answer is ready in the pipe
    monkeypatch.setattr(resolver, "_read_answer", lambda *a: pytest.fail("answer was read"))
    expect_deadline(resolver, HttpAttempt(0.2))
    assert processes[0].returncode is not None


def test_no_process_after_the_deadline(started) -> None:
    attempt = HttpAttempt(0.01)
    time.sleep(0.02)
    expect_deadline(DnsResolver(), attempt)
    assert started == []


def test_complete_answer_whose_stream_ends_too_late_is_rejected(program) -> None:
    expect_deadline(program(
        f"import time; print({ANSWER!r}, flush=True); time.sleep(60)"), HttpAttempt(0.4))


@pytest.mark.parametrize("step", ["_read_answer", "_end"])
def test_answer_that_becomes_usable_too_late_is_rejected(program, monkeypatch, step) -> None:
    resolver = program(f"print({ANSWER!r})")
    original = getattr(resolver, step)
    attempt = HttpAttempt(1.0)

    def late(*args):
        result = original(*args)
        time.sleep(attempt.remaining() + 0.01)
        return result

    monkeypatch.setattr(resolver, step, late)
    expect_deadline(resolver, attempt)


# --- Clean-up (V1) -----------------------------------------------------------------------


def test_the_limits_of_v1() -> None:
    assert (TERMINATE_WAIT_SECONDS, KILL_WAIT_SECONDS, TIMER_JOIN_SECONDS) == (0.05, 0.10, 0.05)


def test_helper_that_ignores_sigterm_is_killed(program, started) -> None:
    resolver = program(IGNORE_TERM + "import time; time.sleep(60)")
    expect_deadline(resolver, HttpAttempt(0.5))
    assert started[0].returncode == -signal.SIGKILL and resolver.leftovers == 0


def test_a_good_answer_survives_a_helper_that_does_not_stop(program, started) -> None:
    resolver = program(IGNORE_TERM + f"""
import os, time
print({ANSWER!r}, flush=True)
os.close(1)
time.sleep(60)
""")
    assert resolver.resolve("ll.test", 443, HttpAttempt(LONG)) == [RESOLVED]
    assert started[0].returncode == -signal.SIGKILL


class Unkillable:
    """Wraps a real process, but behaves as if no signal ends it."""

    def __init__(self, process):
        self.process, self.pid, self.stdout = process, process.pid, process.stdout
        self.signals, self.waits, self.immortal = [], [], True

    def send_signal(self, number):
        self.signals.append(number)

    def kill(self):
        self.send_signal(signal.SIGKILL)

    def wait(self, timeout):
        self.waits.append(timeout)
        time.sleep(timeout)
        raise subprocess.TimeoutExpired("helper", timeout)

    def poll(self):
        if self.immortal:
            return None
        self.process.kill()
        return self.process.wait(5)


@pytest.fixture
def unkillable(monkeypatch):
    processes = []
    original = dns_resolver._HelperProcess

    def popen(registry, *args, **kwargs):
        process = original(registry, *args, **kwargs)
        if processes:
            return process                              # only the first one
        processes.append(Unkillable(process))
        registry[:] = processes                         # registered like a real one
        return processes[0]

    monkeypatch.setattr(dns_resolver, "_HelperProcess", popen)
    yield processes
    for item in processes:
        item.process.kill()
        item.process.wait(5)


def test_leftover_never_blocks_and_is_checked_before_the_next_lookup(
        program, unkillable, caplog) -> None:
    resolver = program(f"print({ANSWER!r})")
    with caplog.at_level(logging.WARNING, logger="app.ingestion.ll2"):
        before = time.monotonic()
        assert resolver.resolve("ll.test", 443, HttpAttempt(LONG)) == [RESOLVED]
        assert time.monotonic() - before < 2
    (first,) = unkillable
    assert first.signals == [signal.SIGTERM, signal.SIGKILL]
    assert first.waits == [0.05, 0.10]
    assert resolver.leftovers == 1 and "did not end in time" in caplog.text
    assert "ll.test" not in caplog.text

    # Still there: the next lookup works and does not wait for it.
    assert resolver.resolve("ll.test", 443, HttpAttempt(LONG)) == [RESOLVED]
    assert resolver.leftovers == 1 and len(first.waits) == 2
    first.immortal = False
    assert resolver.resolve("ll.test", 443, HttpAttempt(LONG)) == [RESOLVED]
    assert resolver.leftovers == 0


def test_leftover_at_the_deadline_stays_within_the_tolerance(program, unkillable) -> None:
    resolver = program(HANGING)
    expect_deadline(resolver, HttpAttempt(0.4))
    assert resolver.leftovers == 1


def test_close_cleans_up_without_waiting(program, unkillable, caplog) -> None:
    resolver = program(f"print({ANSWER!r})")
    resolver.resolve("ll.test", 443, HttpAttempt(LONG))
    (first,) = unkillable
    with caplog.at_level(logging.WARNING, logger="app.ingestion.ll2"):
        before = time.monotonic()
        resolver.close()
        assert time.monotonic() - before < 0.05
    assert "1 process(es) left at close" in caplog.text and len(first.waits) == 2
    first.immortal = False
    resolver.close()
    assert resolver.leftovers == 0


def test_failing_clean_up_changes_nothing_and_is_logged_safely(
        program, started, monkeypatch, caplog) -> None:
    resolver = program(f"print({ANSWER!r})")
    original = resolver._read_answer

    def read_then_refuse_signals(process, attempt):
        def refuse(number):
            raise PermissionError("sekrit")

        process.send_signal = refuse
        return original(process, attempt)

    monkeypatch.setattr(resolver, "_read_answer", read_then_refuse_signals)
    with caplog.at_level(logging.WARNING, logger="app.ingestion.ll2"):
        assert resolver.resolve("ll.test", 443, HttpAttempt(LONG)) == [RESOLVED]
    assert "PermissionError" in caplog.text and "sekrit" not in caplog.text
    assert resolver.leftovers == 1
    started[0].wait(5)
    resolver.close()
    assert resolver.leftovers == 0


def test_interruption_during_the_start_still_ends_the_helper(program, monkeypatch) -> None:
    # Ctrl-C between the start and the moment the caller has the object.
    original, processes = dns_resolver._HelperProcess, []

    def interrupted(*args, **kwargs):
        processes.append(original(*args, **kwargs))
        raise KeyboardInterrupt

    monkeypatch.setattr(dns_resolver, "_HelperProcess", interrupted)
    resolver = program(HANGING)
    with pytest.raises(KeyboardInterrupt):
        resolver.resolve("ll.test", 443, HttpAttempt(LONG))
    assert processes[0].returncode is not None and resolver.leftovers == 0


def test_interruption_before_the_process_exists(program, monkeypatch) -> None:
    def interrupted(self, *args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(subprocess.Popen, "_execute_child", interrupted)
    resolver = program(HANGING)
    with pytest.raises(KeyboardInterrupt):
        resolver.resolve("ll.test", 443, HttpAttempt(LONG))
    assert resolver.leftovers == 0 and resolver._starting == []


def test_interruption_during_the_clean_up_does_not_lose_the_process(
        program, started, monkeypatch) -> None:
    resolver = program(HANGING)

    def interrupted(process, attempt):
        def wait(timeout):
            del process.wait
            raise KeyboardInterrupt

        process.wait = wait
        raise DnsResolutionError("x")

    monkeypatch.setattr(resolver, "_read_answer", interrupted)
    with pytest.raises(KeyboardInterrupt):
        resolver.resolve("ll.test", 443, HttpAttempt(LONG))
    assert resolver.leftovers == 1
    started[0].wait(5)
    resolver.close()
    assert resolver.leftovers == 0


def test_interruption_during_dns_cleans_up(program, started, monkeypatch) -> None:
    resolver = program(HANGING)

    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(resolver, "_read_answer", interrupted)
    with pytest.raises(KeyboardInterrupt):
        resolver.resolve("ll.test", 443, HttpAttempt(LONG))
    assert started[0].returncode is not None and resolver.leftovers == 0


def test_repeated_lookups_leave_nothing_behind(program) -> None:
    before = descriptors(), children()
    good = program(f"print({ANSWER!r})")
    for _ in range(10):
        good.resolve("ll.test", 443, HttpAttempt(LONG))
    bad = program(HANGING)
    for _ in range(10):
        expect_deadline(bad, HttpAttempt(0.1))
    assert (descriptors(), children()) == before


# --- What the helper receives, and its own end (HT-8) ---------------------------------------


SECRETS = {"LL2_API_KEY": "sekrit-key", "DB_PASSWORD": "sekrit-db",
           "DATABASE_URL": "postgresql://u:sekrit@h/d", "PYTHONPATH": "/sekrit",
           "PATH": "/sekrit/bin", "LANG": "nl_NL.UTF-8"}


def test_environment_allowlist() -> None:
    assert ENVIRONMENT_ALLOWLIST == ("RES_OPTIONS", "LOCALDOMAIN")
    assert helper_environment({**SECRETS, "RES_OPTIONS": "timeout:1"}) == {
        "RES_OPTIONS": "timeout:1"}
    assert helper_environment(SECRETS) == {}


def test_the_process_receives_no_secrets(program, monkeypatch, tmp_path) -> None:
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("RES_OPTIONS", "timeout:1")
    monkeypatch.setenv("LOCALDOMAIN", "example.test")
    out = tmp_path / "seen.json"
    resolver = program(f"""
        import json, os, sys
        seen = dict(
            environ=open("/proc/self/environ").read(), argv=sys.orig_argv, path=sys.path,
            cwd=os.getcwd(), stdin=os.readlink("/proc/self/fd/0"),
            fds=[f for f in os.listdir("/proc/self/fd")
                 if int(f) > 2 and os.path.exists("/proc/self/fd/" + f)])
        open({str(out)!r}, "w").write(json.dumps(seen))
        print({ANSWER!r})
    """)
    attempt = HttpAttempt(LONG)
    with socket.socket() as open_socket:                # must not be inherited
        assert open_socket.fileno() > 2
        resolver.resolve("ll.test", 443, attempt)
    seen = json.loads(out.read_text())
    assert set(filter(None, seen["environ"].split("\0"))) == {
        "RES_OPTIONS=timeout:1", "LOCALDOMAIN=example.test"}
    assert seen["argv"] == [sys.executable, "-I", "-S", str(tmp_path / "helper.py"),
                            "ll.test", "443", repr(attempt.deadline_at)]
    assert "sekrit" not in json.dumps(seen)
    assert (seen["cwd"], seen["stdin"], seen["fds"]) == ("/", "/dev/null", [])
    assert not any("site-packages" in p or "constellation" in p for p in seen["path"])


def test_the_helper_uses_only_the_standard_library() -> None:
    names = set()
    for node in ast.walk(ast.parse(HELPER_PATH.read_text())):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module)
    assert HELPER_PATH.is_absolute()
    assert names == {"json", "signal", "socket", "sys", "time"}


def test_a_relative_helper_path_is_refused() -> None:
    with pytest.raises(ValueError):
        DnsResolver(helper_path=Path("dns_helper.py"))


def run_helper(path: Path, seconds: float, **kwargs) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-I", "-S", str(path), "localhost", "443",
         repr(time.monotonic() + seconds)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={}, **kwargs)


def test_the_helper_ends_itself_even_with_an_inherited_ignored_alarm(program, tmp_path) -> None:
    program(HANGING)
    previous = signal.signal(signal.SIGALRM, signal.SIG_IGN)
    try:
        before = time.monotonic()
        process = run_helper(tmp_path / "helper.py", 0.4)
    finally:
        signal.signal(signal.SIGALRM, previous)
    assert process.wait(5) == -signal.SIGALRM
    assert 0.4 <= time.monotonic() - before < 0.4 + TOLERANCE


def test_the_helper_does_nothing_after_the_deadline() -> None:
    assert run_helper(HELPER_PATH, -1).wait(5) == 1


def test_the_helper_ends_itself_when_the_parent_is_gone(program, tmp_path) -> None:
    program(HANGING)
    deadline = time.monotonic() + 1.0
    parent = subprocess.run(
        [sys.executable, "-I", "-S", "-c", textwrap.dedent(f"""
            import os, subprocess, sys
            child = subprocess.Popen(
                [sys.executable, "-I", "-S", {str(tmp_path / "helper.py")!r},
                 "ll.test", "443", {deadline!r}.__repr__()],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={{}})
            print(child.pid, flush=True)
            os._exit(0)
        """)], capture_output=True, text=True, timeout=5, check=True)
    pid = int(parent.stdout)
    assert not ended(pid)                               # the orphan still runs
    while not ended(pid) and time.monotonic() < deadline + TOLERANCE:
        time.sleep(0.01)
    assert ended(pid)
