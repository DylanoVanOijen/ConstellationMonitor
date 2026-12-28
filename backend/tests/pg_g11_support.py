"""PG-G11 (WP6b.4, implementation design 6.11.9.18 (6), (13)-(15)): the
harness, the computation and the classification. Test code only. The plan
and the register of an acceptance series are in ``pg_g11_series``.

* ``Harness`` runs beside the unchanged importer: it delays chosen
  transactions, tells the local HTTPS server how to answer, and keeps its
  own list of transactions, heartbeats and delays on ``time.monotonic``.
* ``Observer`` polls the committed run row from its own connection on the
  general test engine and brackets every sample with ``time.monotonic``.
* ``CommitLog`` is a trigger in the disposable test schema, independent of
  the harness: a row exists only if its transaction committed.
* ``SessionWatch`` looks for sessions that are not this process's own.
* ``RawData`` writes what these collect to disk during the run, so that it
  is kept when the run or its completion breaks off.
* ``analyse``, ``check_run`` and ``judge`` are pure: recorded data in;
  bounds, technical faults and the outcome out. The outcome (``classify``)
  and the technical validity are separate statements. ``monotonic_check``
  judges the same segments without any wall clock, for a clock fault.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import queue
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path as FilePath

import httpx
from sqlalchemy import event, text

from app.config import Settings
from app.ingestion.sources.launch_library_2.client import LL2Client
from app.models.ingestion import ImportRun
from ll2_https_server import HOST
from transaction_budget_support import SMALL_ENV

# --- The approved settings of 6.11.9.18 (6) ---------------------------------------------

PILOT_ENV = dict(SMALL_ENV, INGESTION_STALE_AFTER_MINUTES="1")
PILOT = Settings.from_env(PILOT_ENV)
W = PILOT.ingestion_transaction_budget_seconds
W_STMT = PILOT.ingestion_statement_budget_seconds
I_IDLE = PILOT.ingestion_idle_in_transaction_timeout_seconds
L_IMP = PILOT.ingestion_importer_lock_timeout_seconds
L = PILOT.ingestion_register_lock_timeout_seconds
T = PILOT.ingestion_stale_after_minutes * 60
D_H, R, C = 3.0, 1.0, 1.0
I = 1                               # override of HEARTBEAT_INTERVAL_SECONDS  # noqa: E741
JITTER = 0.5
BACKOFFS = (1.0 + JITTER, 2.0 + JITTER)
B_EXACT, B_CONSERVATIVE = BACKOFFS[1], 3.0
POLL = 0.1
STEP = 0.5                          # pause of the server between bytes or blocks
SLOW = 2.25                         # slow headers
# E1. The client restarts its interval after the heartbeat's commit, so
# blocks at multiples of ``I`` would race with it; these leave about 0.2 s
# on both sides of every threshold and end below ``D_h``.
BLOCKS = (0.0, 0.4, 0.8, 1.2, 1.6, 2.0, 2.4, 2.7)
BODY_BEAT_BLOCKS = (3, 6)           # the blocks at 1.2 and 2.4 s
RETRY_AFTER = 4
# Maxima of the measurement itself, approved for the acceptance series. The
# duration of a commit has none: it is behaviour of the system.
MAX_DRIFT, MAX_POLL_UNCERTAINTY, MAX_CLOCK_UNCERTAINTY = 0.005, 0.25, 0.05
SLOW_COMMIT = 0.05                  # per segment; reported above it, never a fault


@dataclass(frozen=True)
class Level:
    sleep: float                    # pg_sleep, inside a statement
    pause: float                    # Python, between two statements

    @property
    def total(self) -> float:
        return self.sleep + self.pause


LEVELS = {0: Level(0.0, 0.0), 1: Level(1.5, 0.0), 2: Level(1.5, 0.75)}


def b_bounded(backoff: float, *, interval: float = I) -> float:
    """``B_bounded`` of 6.11.9.11 with ``ε`` = 0; test code only (decision E)."""
    return max(4 * W + D_H + backoff, interval + R + W, 2 * W, interval + W)


LIMIT_EXACT, LIMIT_CONSERVATIVE = b_bounded(B_EXACT), b_bounded(B_CONSERVATIVE)


# --- Scenarios ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Path:
    """How one HTTP attempt is answered and whether its transactions, and
    the importer's next one, are delayed."""

    mode: str = "fast"              # fast | slow_headers | never | slow_body | limited
    delay: bool = False


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    # (request type, how often it was planned before + 1) -> path
    paths: dict = field(default_factory=dict)
    delay_waits: bool = False
    suppress: tuple[int, ...] = ()  # before-attempt heartbeats left out (N)
    delays: int = 0                 # expected number of delayed transactions
    levels: tuple[int, ...] = (1, 2)
    targets: dict = field(default_factory=dict)     # required segments: kind -> number
    first: tuple[str, ...] = ()     # expected transactions of the first listing request
    delayed: tuple[int, ...] = ()   # requests (in plan order) with a delayed path


_LIST, _COUNT = "launch_window_list", "launch_count"
_REQUEST = ("plan", "gate", "finish")
_WAITS = RETRY_AFTER // I + 1
SCENARIOS = {s.key: s for s in (
    Scenario("A", "normal reconciliation", levels=(0,), first=_REQUEST,
             targets={"attempt": 3, "attempt_data": 2, "attempt_read": 2, "database": 2,
                      "terminal": 1}),
    Scenario("B", "longest path", {
        (_LIST, 1): Path("never", True), (_LIST, 2): Path("never", True)},
        delays=8, targets={"attempt_backoff": 2}, delayed=(0, 1),
        first=(*_REQUEST, "before_attempt", *_REQUEST, "before_attempt", *_REQUEST)),
    Scenario("C", "slow answer, slow data transaction", {
        (_LIST, 1): Path("slow_headers", True),
        ("launch_detail", 1): Path("slow_headers", True)},
        delays=8, targets={"attempt_data": 2}, delayed=(0, 5), first=_REQUEST),
    Scenario("D", "slow answer, slow reconciliation reads", {
        (_COUNT, 3): Path("slow_headers", True),
        ("launch_scope_check", 1): Path("slow_headers", True)},
        delays=8, targets={"attempt_read": 2}, delayed=(3, 6), first=_REQUEST),
    Scenario("E1", "body in blocks", {(_LIST, 1): Path("slow_body")},
             levels=(0,), targets={"attempt_body": 1, "body": 1},
             first=("plan", "gate", "body", "body", "finish")),
    Scenario("E2", "HTTP 429 with a wait", {(_LIST, 1): Path("limited")},
             delay_waits=True, delays=_WAITS, targets={"attempt_wait": 1, "wait": _WAITS - 1},
             first=(*_REQUEST, *["wait"] * _WAITS, "before_attempt", *_REQUEST)),
    Scenario("N", "negative control", {
        (_LIST, 1): Path("never", True), (_LIST, 2): Path("never", True),
        (_LIST, 3): Path("fast", True)},
        suppress=(2, 3), delays=10, levels=(2,), targets={"suppressed": 1},
        delayed=(0, 1, 2), first=_REQUEST * 3),
)}


def expected_transactions(scenario: Scenario) -> list[str]:
    """Every root transaction of the run in order: run start, the first
    listing request, and the rest of the reconciliation (page; count of the
    page's window; two more counts; lookup by id, detail; its data; scope
    check; completion; the final read, which is only closed)."""
    return ["importer", "importer>before_attempt", "importer", *scenario.first,
            "importer", "before_attempt", *_REQUEST, "before_attempt", *_REQUEST,
            "before_attempt", *_REQUEST, "importer>before_attempt", *_REQUEST,
            "before_attempt", *_REQUEST, "importer", "before_attempt", *_REQUEST,
            "importer>importer_heartbeat", "importer", "importer"]


def expected_delays(scenario: Scenario) -> list[int]:
    """The positions in ``expected_transactions`` that must be delayed: plan,
    gate and finish of a delayed request and the next importer transaction."""
    ops = expected_transactions(scenario)
    if scenario.delay_waits:
        return [i for i, op in enumerate(ops) if op == "wait"]
    plans = [i for i, op in enumerate(ops) if op == "plan"]
    wanted: list[int] = []
    for n in scenario.delayed:
        finish = ops.index("finish", plans[n])
        wanted += [plans[n], ops.index("gate", plans[n]), finish]
        if ops[finish + 1] != "plan":               # N: the heartbeat was left out
            wanted.append(finish + 1)
    return wanted


# --- The archives of the pilots ---------------------------------------------------------------

_MEASUREMENTS = FilePath(__file__).resolve().parents[2] / "docs/measurements"
ARCHIVES = (_MEASUREMENTS / "pg-g11", _MEASUREMENTS / "pg-g11-pilot-2")


class ArchiveError(RuntimeError):
    """The archives of the pilots are evidence: nothing is written there."""


def outside_archives(path: FilePath | str) -> FilePath:
    """The resolved path of something that will be written, also through a
    link; refused when it is or lies in an archive."""
    path = FilePath(path).resolve()
    for archive in ARCHIVES:
        if path.is_relative_to(archive.resolve()):
            raise ArchiveError(f"{archive.name} is an archive and is never written to")
    return path


# --- Raw data, stored during the run ------------------------------------------------------


# A reference for one write of the raw data: one interval of the observer.
# For diagnosis only; it is no limit and never decides about a run.
WRITE_REFERENCE = POLL


class RawData:
    """The raw data of one run, one JSON line per item, in the order in which
    it was collected. ``put`` only queues; a thread writes and syncs, so the
    measured transactions do not wait for the disk. The file is new and only
    ever appended to. ``measured`` marks the end of the measuring phase: what
    fails after it is the completion of the run, not the measurement.

    ``statistics`` says what the writing itself did. It is counted by the
    writing thread, so ``put`` does nothing extra."""

    def __init__(self, path: FilePath | str, **header):
        self.error: str | None = None
        self._taken = self._written = self._writes = self._failed = 0
        self._longest_queue = self._above = 0
        self._total, self._longest = 0.0, None
        self._file = open(outside_archives(path), "xb")     # never replaces a file
        self._n = 0
        self._write([("header", header)])
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def __enter__(self) -> RawData:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def put(self, stream: str, value) -> None:
        # A copy: the harness completes a transaction's record later.
        self._queue.put((stream, dict(value) if isinstance(value, dict) else value))

    def measured(self) -> None:
        self.put("phase", "measured")

    def close(self) -> None:
        """Write everything that was collected, then close the file."""
        if self._thread.is_alive():
            self._queue.put(None)
            self._thread.join()
        self._file.close()

    def _write(self, items: list[tuple]) -> None:
        lines = []
        for stream, value in items:
            self._n += 1
            lines.append(json.dumps({"n": self._n, "stream": stream, "value": value},
                                    separators=(",", ":"), default=str) + "\n")
        self._file.write("".join(lines).encode())
        self._file.flush()
        os.fsync(self._file.fileno())

    def _run(self) -> None:
        going = True
        while going:
            items = [self._queue.get()]
            # What arrives after ``None`` stays in the queue: it is too late.
            while items[-1] is not None and not self._queue.empty():
                items.append(self._queue.get())
            if items[-1] is None:
                going = False
                items.pop()
            if not items:
                continue
            self._taken += len(items)
            self._longest_queue = max(self._longest_queue, len(items))
            # After an error nothing more is written, so the mark of
            # ``measured`` cannot follow a hole.
            if self.error is not None:
                continue
            begun = time.monotonic()
            try:
                self._write(items)
                self._written += len(items)
            except Exception as exc:  # noqa: BLE001 - the missing mark shows it
                self.error = type(exc).__name__
                self._failed += 1
            took = time.monotonic() - begun
            self._writes += 1
            self._total += took
            self._longest = took if self._longest is None else max(self._longest, took)
            self._above += took > WRITE_REFERENCE

    def statistics(self) -> dict:
        """What the writing did, once the file is closed. No statistics at
        all (``None`` in a record) means: not measured. Here 0 is a measured
        zero, and ``None`` a value that does not exist: without a write there
        is no longest write.

        ``writes``: attempts to write, one batch of waiting items each, with
        the failed ones; the header, before the run, is not one of them.
        ``total_s`` and ``longest_s``: their duration, of the conversion to
        JSON, the write and the sync. ``longest_queue``: the most items that
        waited together; only a write shortens the queue, so this is seen
        when a batch is taken. ``items_not_stored``: accepted, but not in the
        file for certain, also what came after the file was closed."""
        if self._thread.is_alive():
            raise RuntimeError("the raw data is still being written")
        late = self._queue.qsize()
        return {"writes": self._writes, "failed_writes": self._failed, "error": self.error,
                "total_s": self._total, "longest_s": self._longest,
                "longest_queue": self._longest_queue,
                "items_accepted": self._taken + late, "items_stored": self._written,
                "items_not_stored": self._taken + late - self._written, "items_too_late": late,
                "reference_s": WRITE_REFERENCE, "writes_above_reference": self._above}


class Stream(list):
    """A list that also passes every added item to the raw data."""

    def __init__(self, name: str, raw: RawData | None):
        super().__init__()
        self._name, self._raw = name, raw

    def append(self, item) -> None:
        super().append(item)
        if self._raw is not None:
            self._raw.put(self._name, item)


# What a raw file says. ``missing``: there is none, so whether anything was
# collected is not known. ``none``: the measurement collected nothing.
# ``incomplete``: it broke off. ``complete``: the measuring phase ended.
RAW_MISSING, RAW_NONE, RAW_INCOMPLETE, RAW_COMPLETE = "missing", "none", "incomplete", "complete"


def raw_state(path: FilePath | str) -> dict:
    """The state of a raw file, with its checksum and the number of items per
    stream. Counts whole lines only; nothing is repaired or filled in."""
    try:
        data = FilePath(path).read_bytes()
    except FileNotFoundError:
        return {"state": RAW_MISSING, "items": {}, "damaged": False, "sha256": None}
    items: dict[str, int] = {}
    measured, damaged = False, not data.endswith(b"\n")
    for n, line in enumerate(data.splitlines(), start=1):
        try:
            entry = json.loads(line)
            stream, value = entry["stream"], entry["value"]
            if entry["n"] != n or (stream == "header") != (n == 1):
                raise ValueError("a line is missing")
        except (ValueError, KeyError, TypeError):
            damaged = True
            break
        if stream == "phase":
            measured = measured or value == "measured"
        elif stream not in ("header", "suspended_s"):
            items[stream] = items.get(stream, 0) + 1
    state = RAW_NONE if not items and not damaged else (
        RAW_COMPLETE if measured and not damaged else RAW_INCOMPLETE)
    return {"state": state, "items": items, "damaged": damaged,
            "sha256": hashlib.sha256(data).hexdigest()}


# --- Harness ----------------------------------------------------------------------------


class Harness:
    def __init__(self, scenario: Scenario, level: Level, fake, raw: RawData | None = None):
        self.scenario, self.level, self.fake, self._raw = scenario, level, fake, raw
        # A transaction is passed on twice: when it begins and when it ends.
        self.transactions: list[dict] = Stream("transaction_begun", raw)
        self.delays: list[dict] = Stream("delay", raw)
        self.events: list[dict] = Stream("event", raw)
        self.server_failures: list[str] = Stream("server_failure", raw)
        self.blocks: list[tuple[float, float]] = Stream("block", raw)  # planned offset, sent at
        self._open: dict[int, dict] = {}
        self._planned: dict[str, int] = {}
        self._op = "importer"
        self._path = Path()
        self._pending = False
        self._attempts = 0
        self._register_session = None
        self._sessions: list = []

    # Importer side ----------------------------------------------------------------------

    def attach(self, importer) -> None:
        factory = importer.session_factory
        event.listen(factory, "after_begin", self._after_begin)
        event.listen(factory, "after_flush", self._after_flush)
        event.listen(factory, "after_commit", self._after_commit)
        event.listen(factory, "after_rollback", self._after_rollback)

    def client(self, settings, transport):
        def build(hooks) -> LL2Client:
            register = hooks.register
            self._register_session = register._session  # noqa: SLF001
            for name in ("plan", "gate", "finish_completed", "finish_transport_error",
                         "finish_unknown", "mark_not_sent"):
                setattr(register, name, self._register_call(name, getattr(register, name)))
            kwargs = {**hooks.client_kwargs(),
                      "before_attempt": self._before_attempt(hooks.heartbeat),
                      "on_body_progress": self._hook("body", hooks.heartbeat),
                      "on_wait": self._hook("wait", hooks.heartbeat)}
            return LL2Client(settings, transport=transport, sleep=self._sleep,
                             jitter=lambda: JITTER, **kwargs)
        return build

    def _event(self, name: str, **values) -> None:
        self.events.append({"at": time.monotonic(), "event": name, **values})

    def _hook(self, op: str, call):
        def run() -> None:
            previous, self._op = self._op, op
            try:
                call()
            finally:
                self._op = previous
        return run

    def _before_attempt(self, call):
        def run() -> None:
            self._attempts += 1
            if self._attempts in self.scenario.suppress:
                self._event("heartbeat_suppressed", attempt=self._attempts)
                return
            self._hook("before_attempt", call)()
        return run

    def _register_call(self, name: str, call):
        op = "finish" if name.startswith(("finish", "mark")) else name

        def run(*args, **kwargs):
            if op == "plan":
                kind = args[0]
                self._planned[kind] = self._planned.get(kind, 0) + 1
                self._path = self.scenario.paths.get((kind, self._planned[kind]), Path())
                self._event("plan", type=kind, number=self._planned[kind],
                            mode=self._path.mode)
            previous, self._op = self._op, op
            try:
                return call(*args, **kwargs)
            finally:
                self._op = previous
                if op == "finish":
                    self._event("finish", method=name)
                    self._pending = self._path.delay
        return run

    def _sleep(self, seconds: float) -> None:
        self._event("sleep", seconds=seconds)
        time.sleep(seconds)

    # Session events: the root transaction only ----------------------------------------------

    def _after_begin(self, session, transaction, connection) -> None:
        if transaction.nested:
            return
        self._sessions.append(session)              # keeps id() unique
        register = session is self._register_session
        record = {"session": "register" if register else "importer", "op": self._op,
                  "begin": time.monotonic(), "end": None, "outcome": None, "heartbeat": None}
        self._open[id(session)] = record
        self.transactions.append(record)
        if register:
            wanted = self._path.delay and self._op in ("plan", "gate", "finish")
        else:
            wanted = self._pending or (self.scenario.delay_waits and self._op == "wait")
            self._pending = False
        if wanted:
            self._delay(connection, record)

    def _delay(self, connection, record) -> None:
        begun = time.monotonic()
        connection.execute(text("SELECT pg_sleep(:s)"), {"s": self.level.sleep})
        slept = time.monotonic()
        if self.level.pause:
            time.sleep(self.level.pause)
        ended = time.monotonic()
        self.delays.append({
            "transaction": len(self.transactions) - 1, "session": record["session"],
            "op": record["op"], "at": begun, "planned_sleep": self.level.sleep,
            "real_sleep": slept - begun, "planned_pause": self.level.pause,
            "real_pause": ended - slept})

    def _after_flush(self, session, context) -> None:
        record = self._open.get(id(session))
        for item in session.dirty:
            if record is not None and isinstance(item, ImportRun) and item.heartbeat_at:
                record["heartbeat"] = item.heartbeat_at.timestamp()
                record["written"] = time.monotonic()    # after the UPDATE, before the commit

    def _after_commit(self, session) -> None:
        if session.in_nested_transaction():
            return
        self._end(session, "committed")

    def _after_rollback(self, session) -> None:
        self._end(session, "rolled back")

    def _end(self, session, outcome: str) -> None:
        record = self._open.pop(id(session), None)
        if record is not None:
            record["end"], record["outcome"] = time.monotonic(), outcome
            if self._op != "importer" and record["session"] == "importer":
                record["op"] = f"{record['op']}>{self._op}" if record["op"] != self._op \
                    else record["op"]
            if self._raw is not None:
                self._raw.put("transaction_ended", record)

    # Server side (one request at a time) -------------------------------------------------------

    def serve(self, connection) -> None:
        try:
            self._answer(connection)
        except OSError:
            pass                                    # the client ended the attempt
        except BaseException as exc:  # noqa: BLE001 - reported by the test
            self.server_failures.append(f"{type(exc).__name__}: {exc}")

    def _answer(self, connection) -> None:
        target = connection.read_request().split(b" ")[1].decode()
        mode = self._path.mode
        if mode == "limited":
            connection.send(f"HTTP/1.1 429 Too Many\r\nRetry-After: {RETRY_AFTER}\r\n"
                            "Content-Length: 2\r\n\r\n{}".encode())
            connection.wait_for_end()
            return
        response = self.fake.handle(httpx.Request("GET", f"https://{HOST}{target}"))
        body = response.content
        head = f"HTTP/1.1 {response.status_code} OK\r\n"
        if "Date" in response.headers:
            head += f"Date: {response.headers['Date']}\r\n"
        head = (head + "Content-Type: application/json\r\n"
                f"Content-Length: {len(body)}\r\n\r\n").encode()
        if mode == "never":
            connection.trickle(head, STEP)          # until the client ends it
        elif mode == "slow_headers":
            begun, sent = time.monotonic(), 0
            while (left := begun + SLOW - time.monotonic()) > 0:
                connection.send(head[sent:sent + 1])
                sent += 1
                time.sleep(min(STEP, left))
            connection.send(head[sent:] + body)
        elif mode == "slow_body":
            connection.send(head)
            size = -(-len(body) // len(BLOCKS))
            begun = time.monotonic()
            for n, offset in enumerate(BLOCKS):
                time.sleep(max(0.0, begun + offset - time.monotonic()))
                connection.send(body[n * size:(n + 1) * size])
                self.blocks.append((offset, time.monotonic()))
        else:
            connection.send(head + body)
        connection.wait_for_end()


# --- Observer ----------------------------------------------------------------------------

# No parameters: psycopg uses the simple query protocol, so
# ``statement_timestamp()`` lies before the snapshot of the same statement
# and ``clock_timestamp()``, evaluated while it runs, after it.
SAMPLE_SQL = (
    "SELECT id, status, heartbeat_at, completed_at, xmin::text, statement_timestamp(), "
    "clock_timestamp() FROM import_runs ORDER BY id DESC LIMIT 1")
SAMPLE_FIELDS = ("m0", "m1", "run_id", "status", "heartbeat", "completed", "xmin",
                 "statement", "clock")


class Observer:
    def __init__(self, engine, skip_run_id: int, raw: RawData | None = None):
        self._engine, self._skip = engine, skip_run_id
        self.samples: list[tuple] = Stream("sample", raw)       # SAMPLE_FIELDS
        self.error: str | None = None
        self.before_run = 0                 # samples before the measured run existed
        self.late = 0                       # polls that started a whole interval late
        self._stop, self._ready = threading.Event(), threading.Event()
        self._thread = threading.Thread(target=self._run)

    def __enter__(self) -> Observer:
        self._thread.start()
        assert self._ready.wait(10), "the observer did not start"
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join(10)

    def _run(self) -> None:
        try:
            with self._engine.connect().execution_options(
                    isolation_level="AUTOCOMMIT") as connection:
                cursor = connection.connection.dbapi_connection.cursor()
                due = time.monotonic()
                while True:
                    stopping = self._stop.is_set()          # one last sample after the stop
                    m0 = time.monotonic()
                    cursor.execute(SAMPLE_SQL)
                    row = cursor.fetchone()
                    m1 = time.monotonic()
                    self._store(m0, m1, row)
                    self._ready.set()
                    if stopping:
                        return
                    due += POLL
                    if (now := time.monotonic()) > due + POLL:
                        self.late, due = self.late + 1, now
                    self._stop.wait(max(0.0, due - now))
        except BaseException as exc:  # noqa: BLE001 - reported by the test
            self.error = type(exc).__name__

    def _store(self, m0, m1, row) -> None:
        if row is None or row[0] == self._skip:
            self.before_run += 1
            return
        run_id, status, heartbeat, completed, xmin, statement, clock = row
        self.samples.append((
            m0, m1, run_id, status, heartbeat.timestamp(),
            None if completed is None else completed.timestamp(), xmin,
            statement.timestamp(), clock.timestamp()))


# --- Independent registration in the database ------------------------------------------------

_LOG = "pg_g11_commit_log"


class UnsafeSchemaError(RuntimeError):
    """The trigger may only be created in a disposable test schema."""


class CommitLog:
    """A trigger on ``import_runs`` in the disposable schema of the ``pg``
    fixture. ``written_at`` is the moment the trigger RAN, not the commit;
    that a row is visible to another session proves the commit. The row lock
    of the run is held until the commit, so within one run ``seq`` follows
    the commit order. A rolled-back transaction leaves only a gap in ``seq``."""

    def __init__(self, factory):
        self._factory = factory
        with factory() as db:
            self.schema = db.scalar(text("SELECT current_schema()"))
        # No ``assert``: this check must also hold under ``python -O``.
        if not isinstance(self.schema, str) or not self.schema.startswith("ingestion_test_"):
            raise UnsafeSchemaError(f"not a disposable test schema: {self.schema!r}")

    def _run(self, *statements: str) -> None:
        with self._factory() as db:
            for statement in statements:
                db.execute(text(statement))
            db.commit()

    def install(self) -> None:
        name = f'"{self.schema}"'
        self._run(
            f"CREATE TABLE {name}.{_LOG} (seq bigint GENERATED ALWAYS AS IDENTITY, "
            "run_id bigint NOT NULL, operation text NOT NULL, status text NOT NULL, "
            "heartbeat_at timestamptz, completed_at timestamptz, xid xid8 NOT NULL, "
            "row_xmin text NOT NULL, written_at timestamptz NOT NULL)",
            f"CREATE FUNCTION {name}.{_LOG}_write() RETURNS trigger LANGUAGE plpgsql AS $$ "
            f"BEGIN INSERT INTO {name}.{_LOG} (run_id, operation, status, heartbeat_at, "
            "completed_at, xid, row_xmin, written_at) VALUES (NEW.id, TG_OP, NEW.status, "
            "NEW.heartbeat_at, NEW.completed_at, pg_current_xact_id(), NEW.xmin::text, "
            "clock_timestamp()); RETURN NULL; END $$",
            f"CREATE TRIGGER {_LOG}_insert AFTER INSERT ON {name}.import_runs "
            f"FOR EACH ROW EXECUTE FUNCTION {name}.{_LOG}_write()",
            f"CREATE TRIGGER {_LOG}_update AFTER UPDATE ON {name}.import_runs FOR EACH ROW "
            "WHEN (OLD.heartbeat_at IS DISTINCT FROM NEW.heartbeat_at "
            "OR OLD.status IS DISTINCT FROM NEW.status "
            "OR OLD.completed_at IS DISTINCT FROM NEW.completed_at) "
            f"EXECUTE FUNCTION {name}.{_LOG}_write()")

    def enable(self, on: bool) -> None:
        word = "ENABLE" if on else "DISABLE"
        self._run(*(f'ALTER TABLE "{self.schema}".import_runs {word} TRIGGER {_LOG}_{kind}'
                    for kind in ("insert", "update")))

    def rows(self, run_id: int) -> list[dict]:
        """The committed rows, read by another session than the writer's."""
        with self._factory() as db:
            found = db.execute(text(
                "SELECT seq, operation, status, heartbeat_at, completed_at, xid::text AS xid, "
                f"row_xmin, written_at, pg_xact_status(xid) AS outcome FROM {_LOG} "
                "WHERE run_id = :run ORDER BY seq"), {"run": run_id}).mappings().all()
            db.rollback()
        return [{key: value.timestamp() if hasattr(value, "timestamp") else value
                 for key, value in row.items()} for row in found]


class SessionWatch:
    """The client sessions on the test database, every second, from before
    until after the run. ``own`` is filled by the caller with the process's
    own backends; a new one can be seen before it is added, so the
    comparison is made at the end."""

    def __init__(self, engine):
        self._engine, self.seen, self.looks, self.error = engine, set(), 0, None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run)

    def __enter__(self) -> SessionWatch:
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join(10)

    def _run(self) -> None:
        try:
            with self._engine.connect().execution_options(
                    isolation_level="AUTOCOMMIT") as connection:
                while True:
                    stopping = self._stop.is_set()
                    self.seen.update(connection.scalars(text(
                        "SELECT pid FROM pg_stat_activity WHERE datname = current_database() "
                        "AND backend_type = 'client backend'")))
                    self.looks += 1
                    if stopping:
                        return
                    self._stop.wait(1.0)
        except BaseException as exc:  # noqa: BLE001 - reported by the test
            self.error = type(exc).__name__


# --- Computation (pure) ---------------------------------------------------------------------


WITHIN, EXCEEDED, INCONCLUSIVE = "within_limit", "exceeded", "inconclusive"
OUTCOMES = (WITHIN, INCONCLUSIVE, EXCEEDED)         # from favourable to unfavourable


def classify(lower: float, upper: float, limit: float) -> str:
    """The one outcome of a measured interval. The criterion is "below the
    limit", so an interval that starts exactly on the limit has exceeded it.
    Anything that is no interval raises ``ValueError``: it has no outcome."""
    for value in (lower, upper, limit):
        if isinstance(value, bool) or not isinstance(value, int | float) or (
                not math.isfinite(value)):
            raise ValueError(f"not a finite number: {value!r}")
    if lower > upper:
        raise ValueError(f"lower bound {lower} above upper bound {upper}")
    if limit <= 0:
        raise ValueError(f"not a limit: {limit}")
    if upper < limit:
        return WITHIN
    return EXCEEDED if lower >= limit else INCONCLUSIVE


def worst(outcomes) -> str:
    return max(outcomes, key=OUTCOMES.index)


# Technical faults: the measurement did not work. ``True``: a fault of the
# measurement itself, for which a replacement run is allowed. ``False``: the
# run did not take the expected path or gave no result; that can be a defect
# of the application, so the series is blocked until it has been assessed.
FAULTS = {
    "clock_step": True, "clock_drift": True, "clock_uncertainty": True,
    "observer_failed": True, "observer_uncertainty": True, "records_disagree": True,
    "delay_not_as_planned": True, "suppression_not_as_planned": True,
    "server_failed": True, "other_session": True,
    "unexpected_status": False, "unexpected_path": False, "analysis_failed": False,
    "interrupted": False, "raw_data_not_stored": False,
}
# With one of these the wall-clock bounds of a run cannot be trusted.
CLOCK_FAULTS = frozenset({"clock_step", "clock_drift", "clock_uncertainty"})


def fault(code: str, detail: str = "") -> dict:
    if code not in FAULTS:
        raise ValueError(f"unknown fault: {code}")
    return {"code": code, "detail": detail}


def clock_check(samples: list[dict]) -> dict:
    """Steps: the intervals of the clock difference of two consecutive
    samples do not overlap. Drift: from the narrowest sample of the first
    ten to that of the last ten."""
    spans = [(s["clock"] - s["m1"], s["clock"] - s["m0"]) for s in samples]
    steps = [i for i in range(1, len(spans))
             if spans[i][0] > spans[i - 1][1] or spans[i][1] < spans[i - 1][0]]

    def best(part):
        low, high = min(part, key=lambda span: span[1] - span[0])
        return (low + high) / 2, (high - low) / 2

    (first, e1), (last, e2) = best(spans[:10]), best(spans[-10:])
    return {"steps": steps, "drift_s": last - first, "drift_error_s": e1 + e2,
            "round_trip_max_s": max(high - low for low, high in spans)}


def _kind(before: dict, after: dict, between: list[dict]) -> tuple[str, float]:
    """The segment between two committed heartbeats and its own exact limit."""
    plans = sum(e["event"] == "plan" for e in between)
    finished = any(e["event"] == "finish" for e in between)
    backoff = sum(e["seconds"] for e in between if e["event"] == "sleep")
    ops = before["op"], after["op"]
    if plans > 1:
        return "suppressed", LIMIT_EXACT
    if plans == 0 and not finished:
        if ops[0] == ops[1] == "wait":
            return "wait", I + W
        if ops[0] == ops[1] == "body":
            return "body", I + R + W
        return "database", 2 * W
    if after["op"] == "wait":
        return "attempt_wait", 4 * W + D_H
    if after["op"] == "body":
        return "attempt_body", 4 * W + D_H
    if backoff:
        return "attempt_backoff", 4 * W + D_H + backoff
    if after["op"].startswith("importer>") or after["op"] == "importer_heartbeat":
        return "attempt_read", 4 * W + D_H
    if after["op"] == "importer":
        return "attempt_data", 4 * W + D_H
    return "attempt", 4 * W + D_H


def _beats(transactions: list[dict]) -> tuple[list[dict], dict]:
    """The committed heartbeats and the terminal transaction, which changes
    the status and leaves the heartbeat as it is."""
    writes = [t for t in transactions if t["outcome"] == "committed" and t["heartbeat"]
              and t["session"] == "importer"]
    beats = [t for i, t in enumerate(writes)
             if i == 0 or t["heartbeat"] > writes[i - 1]["heartbeat"]]
    return beats, writes[-1]


def _segments(samples, transactions, events, log) -> list[dict]:
    """Every segment from commit to commit. The commit of a heartbeat lies
    between its value (database clock, read before the commit) and ``end``
    (the harness, after ``COMMIT`` returned), converted to the database
    clock with the difference interval of the nearest sample.

    The width of the bounds has two parts that add up to it exactly:
    ``clock_uncertainty_s``, the conversion of both ``end`` times (error of
    the measurement), and the two commit durations, from the heartbeat value
    to the end of the commit (behaviour of the system). Both stay inside the
    bounds; only the first can make a run technically invalid."""
    beats, terminal = _beats(transactions)
    seen = {s["heartbeat"] for s in samples}
    logged = None if log is None else {row["heartbeat_at"] for row in log}
    completed = samples[-1]["completed"]

    def on_database_clock(end: float) -> tuple[float, float]:
        near = min(samples, key=lambda s: abs(s["m0"] - end))
        return end + near["clock"] - near["m1"], end + near["clock"] - near["m0"]

    found = []
    for n, a in enumerate(beats):
        last = n + 1 == len(beats)
        b = terminal if last else beats[n + 1]
        between = [e for e in events if a["end"] <= e["at"] <= b["end"]]
        kind, limit = ("terminal", 2 * W) if last else _kind(a, b, between)
        (early_a, late_a), (early_b, late_b) = map(on_database_clock, (a["end"], b["end"]))
        value_b = completed if last else b["heartbeat"]
        lower, upper = value_b - late_a, late_b - a["heartbeat"]
        if logged is None:
            evidence = "harness only"
        elif not {a["heartbeat"], b["heartbeat"]} <= logged:
            evidence = "not confirmed"
        else:
            apart = a["heartbeat"] in seen and (last or b["heartbeat"] in seen)
            evidence = "observed apart" if apart else "registered"
        found.append({"kind": kind, "from": a["op"], "to": "terminal" if last else b["op"],
                      "from_value": a["heartbeat"], "lower_s": lower, "upper_s": upper,
                      "uncertainty_s": upper - lower,
                      "clock_uncertainty_s": (late_a - early_a) + (late_b - early_b),
                      "commit_from_s": early_a - a["heartbeat"],
                      "commit_to_s": early_b - value_b,
                      "limit_s": limit, "evidence": evidence,
                      "outcome": classify(lower, upper, limit)})
    return found


def analyse(samples: list[dict], transactions: list[dict], events: list[dict],
            log: list[dict] | None = None) -> dict:
    offsets = [(s["clock"] - s["m1"], s["clock"] - s["m0"]) for s in samples]
    beats, _ = _beats(transactions)
    segments = _segments(samples, transactions, events, log)
    index = {t["heartbeat"]: i for i, t in enumerate(beats)}
    gaps, first = [], 0
    for i in range(1, len(samples)):
        value = samples[i - 1]["heartbeat"]
        ended = samples[i]["status"] != "running"
        if samples[i]["heartbeat"] == value and not ended:
            continue
        upper = samples[i]["clock"] - value
        lower = samples[i - 1]["statement"] - value
        correction = max(0.0, offsets[first][1] - offsets[i][0])
        gap = {"value": value, "to": "terminal" if ended else samples[i]["heartbeat"],
               "upper_s": upper, "lower_s": lower, "uncertainty_s": upper - lower,
               "clock_correction_s": correction, "conservative_s": upper + correction}
        a = index.get(value)
        b = len(beats) if ended else index.get(samples[i]["heartbeat"])
        if a is None or b is None:
            gap.update(kind="unknown", limit_s=None, missed=None, parts=[], outcome=None)
        else:
            parts = segments[a:b]
            gap.update(missed=b - a - 1, parts=[part["kind"] for part in parts],
                       tail_s=beats[a]["end"] - (value - sum(offsets[first]) / 2))
            if b - a == 1:
                gap.update(kind=parts[0]["kind"], limit_s=parts[0]["limit_s"], outcome=classify(
                    lower, gap["conservative_s"], parts[0]["limit_s"]))
            else:
                # The observer did not see these apart: no outcome per segment.
                gap.update(kind="merged", limit_s=None, outcome=None)
        gaps.append(gap)
        first = i
        if ended:
            break
    seen = {s["heartbeat"] for s in samples}
    largest = max(gaps, key=lambda gap: gap["conservative_s"])
    return {"gaps": gaps, "segments": segments, "largest": largest,
            "clock": clock_check(samples), "heartbeats_committed": len(beats),
            "heartbeats_missed": sum(t["heartbeat"] not in seen for t in beats),
            "outcome": largest_gap(gaps),
            "limit_exact_s": LIMIT_EXACT, "limit_conservative_s": LIMIT_CONSERVATIVE}


def largest_gap(gaps: list[dict]) -> str:
    return classify(max(gap["lower_s"] for gap in gaps),
                    max(gap["conservative_s"] for gap in gaps), LIMIT_EXACT)


def judge(scenario: Scenario, result: dict) -> dict:
    """The outcome of a run, apart from its validity: the worst of every
    segment against its own limit and the largest gap against the exact
    limit. ``unexpected`` leaves out what N must exceed; for every other
    scenario it equals ``outcome``."""
    intended = "suppressed" if scenario.suppress else None
    segments = [s["outcome"] for s in result["segments"] if s["kind"] != intended]
    gaps = [gap for gap in result["gaps"] if intended is None or intended not in gap["parts"]]
    everything = [s["outcome"] for s in result["segments"]] + [largest_gap(result["gaps"])]
    return {"outcome": worst(everything),
            "unexpected": worst(segments + ([largest_gap(gaps)] if gaps else [])),
            "control_shown": negative_control(result) if intended else None}


def suspend_clock() -> float:
    """``CLOCK_BOOTTIME`` minus ``CLOCK_MONOTONIC``. It grows only while the
    system is suspended, when ``time.monotonic`` stands still."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


def monotonic_check(scenario: Scenario, transactions: list[dict], events: list[dict],
                    samples: list[dict], suspended_s: float | None) -> dict:
    """The segments of a run judged on ``time.monotonic`` of the harness
    alone, against the same limits. A commit lies between ``written``, right
    after the update of the heartbeat, and the ``end`` of its transaction; no
    wall clock can shift these bounds. Data without ``written`` uses
    ``begin``, which is earlier and so only makes the bounds wider.

    ``reliable`` is false, and there is no outcome, when a time is missing or
    contradicts another one: nothing is repaired. ``unexpected`` leaves out
    what N must exceed, as in ``judge``. This is no validity of the run."""
    def unreliable(reason: str) -> dict:
        return {"reliable": False, "reason": reason, "unexpected": None, "segments": []}

    def number(value) -> bool:
        return isinstance(value, int | float) and not isinstance(value, bool) and (
            math.isfinite(value))

    def rising(values: list) -> bool:
        return all(map(number, values)) and all(a <= b for a, b in zip(values, values[1:]))

    if not number(suspended_s) or abs(suspended_s) > MAX_DRIFT:
        return unreliable("the system was suspended, or this is not known")
    if not rising([t.get("begin") for t in transactions]):
        return unreliable("the begin of a transaction is missing or runs back")
    if any(t.get("outcome") is not None and not rising(
            [t["begin"], t.get("written", t["begin"]), t.get("end")]) for t in transactions):
        return unreliable("a time of a transaction is missing or out of order")
    if not rising([e.get("at") for e in events]):
        return unreliable("the time of an event is missing or runs back")
    if not samples or not rising([s.get(key) for s in samples for key in ("m0", "m1")]):
        return unreliable("the time of a sample is missing or runs back")
    writes = [t for t in transactions if t["outcome"] == "committed" and t["heartbeat"]
              and t["session"] == "importer"]
    if not rising([t["end"] for t in writes]):
        return unreliable("the commits of the heartbeats run back")
    # A changed value is a heartbeat, also a lower one after a step back. An
    # unchanged one is not counted, which can only make a segment longer.
    beats = [t for i, t in enumerate(writes[:-1])
             if i == 0 or t["heartbeat"] != writes[i - 1]["heartbeat"]]
    if not beats:
        return unreliable("no committed heartbeat")
    found = []
    for a, b in zip(beats, [*beats[1:], writes[-1]]):
        between = [e for e in events if a["end"] <= e["at"] <= b["end"]]
        kind, limit = ("terminal", 2 * W) if b is writes[-1] else _kind(a, b, between)
        lower = max(0.0, b.get("written", b["begin"]) - a["end"])
        upper = b["end"] - a.get("written", a["begin"])
        found.append({"kind": kind, "from_value": a["heartbeat"], "lower_s": lower,
                      "upper_s": upper, "limit_s": limit,
                      "exact_start": "written" in a, "exact_end": "written" in b,
                      "outcome": classify(lower, upper, limit)})
    intended = "suppressed" if scenario.suppress else None
    return {"reliable": True, "reason": None, "segments": found,
            "unexpected": worst(s["outcome"] for s in found if s["kind"] != intended)}


OVERLAP, UNCERTAIN, CONTRADICTION, MISSING = (
    "overlap", "within_uncertainty", "contradiction", "missing")


def clock_overlap(result: dict | None, monotonic: dict | None) -> dict:
    """Do the database clock and the monotonic clock agree on every segment?
    For diagnosis only: no fault, no signal, no criterion.

    For a segment from the commit of ``a`` to that of ``b``:

    * database clock (``analyse``): ``[value(b) - late(a), late(b) - value(a)]``
      with ``late(x)`` the ``end`` of ``x`` on that clock, by ``m0`` and
      ``clock`` of the nearest sample;
    * monotonic clock (``monotonic_check``):
      ``[written(b) - end(a), end(b) - written(a)]``.

    Both hold the real duration, so ``apart_s``, the higher lower bound minus
    the lower upper bound, is 0 or less if the clocks agree:

    * ``overlap``: ``apart_s`` <= 0; touching is overlap;
    * ``within_uncertainty``: apart, by no more than the drift that was
      measured in this run with its own error, and never more than the
      existing ``MAX_DRIFT``. The uncertainty of the conversion and the
      commits are in the bounds already;
    * ``contradiction``: further apart. One of the clocks is wrong;
    * ``missing``: bounds are absent or unusable, or the clocks do not show
      the same segment. Never read as agreement.

    ``unseen_shift_s``: the largest shift of one clock within the segment that
    could still leave an overlap, so what this comparison cannot see."""
    def missing(reason: str, **segment) -> dict:
        return {**segment, "state": MISSING, "reason": reason, "apart_s": None,
                "unseen_shift_s": None}

    def bounds(segment: dict | None) -> tuple[float, float] | None:
        try:
            lower, upper = segment["lower_s"], segment["upper_s"]
            classify(lower, upper, 1.0)             # only to check: finite, in order
        except (KeyError, TypeError, ValueError):
            return None
        return lower, upper

    def keyed(segments: list[dict]) -> dict:
        """By the heartbeats at both ends: the clocks may not count alike."""
        values = [s.get("from_value") for s in segments]
        return {(a, b): s for a, b, s in zip(values, [*values[1:], "terminal"], segments)
                if a is not None}

    walls = keyed((result or {}).get("segments") or [])
    reliable = (monotonic or {}).get("reliable") is True
    real = keyed(monotonic["segments"]) if reliable else {}
    clock = (result or {}).get("clock") or {}
    drift = [clock.get("drift_s"), clock.get("drift_error_s")]
    known = all(isinstance(v, int | float) and math.isfinite(v) for v in drift)
    allowed = min(abs(drift[0]) + drift[1], MAX_DRIFT) if known else None
    found = []
    for key in [*walls, *(key for key in real if key not in walls)]:
        name = {"from_value": key[0], "kind": (walls.get(key) or real.get(key)).get("kind")}
        wall, mono = bounds(walls.get(key)), bounds(real.get(key))
        if wall is None or mono is None:
            absent = [text for text, value in (("database", wall), ("monotonic", mono))
                      if value is None]
            found.append(missing(f"no usable bounds of the {' and the '.join(absent)} clock",
                                 **name))
            continue
        apart = max(wall[0], mono[0]) - min(wall[1], mono[1])
        entry = {**name, "reason": None, "apart_s": apart,
                 "unseen_shift_s": max(mono[1] - wall[0], wall[1] - mono[0])}
        if apart <= 0:
            entry["state"] = OVERLAP
        elif allowed is None:
            entry = missing("apart, and the drift of this run is not known", **name)
        else:
            entry["state"] = UNCERTAIN if apart <= allowed else CONTRADICTION
        found.append(entry)
    counts = {state: sum(s["state"] == state for s in found)
              for state in (OVERLAP, UNCERTAIN, CONTRADICTION, MISSING)}
    state = next((state for state in (CONTRADICTION, MISSING, UNCERTAIN) if counts[state]),
                 OVERLAP if found else MISSING)
    return {"state": state, "counts": counts, "allowed_s": allowed,
            "monotonic_reason": (monotonic or {}).get("reason"), "segments": found}


def slow_commits(result: dict) -> list[dict]:
    """Segments whose two commits together took longer than
    ``SLOW_COMMIT``. Reported, never a fault."""
    return [{"segment": s["kind"], "from": s["from"], "to": s["to"],
             "commit_from_s": s["commit_from_s"], "commit_to_s": s["commit_to_s"]}
            for s in result["segments"]
            if s["commit_from_s"] + s["commit_to_s"] > SLOW_COMMIT]


def check_log(log: list[dict], samples: list[dict], transactions: list[dict]) -> list[dict]:
    """The trigger's rows against the harness's list and the samples."""
    faults = []
    writes = [t for t in transactions if t["outcome"] == "committed" and t["heartbeat"]
              and t["session"] == "importer"]
    last: dict[str, dict] = {}                      # a transaction may write more than once
    for row in log:
        last[row["xid"]] = row
    commits = list(last.values())
    if any(row["outcome"] != "committed" for row in log):
        faults.append(fault("records_disagree", "log: a visible row is not committed"))
    order = [row["xid"] for row in log]
    if len(last) != 1 + sum(a != b for a, b in zip(order, order[1:])):
        faults.append(fault("records_disagree", "log: transactions of one run interleave"))
    if [row["heartbeat_at"] for row in commits] != [t["heartbeat"] for t in writes]:
        faults.append(fault("records_disagree", f"log: {len(commits)} transactions, harness: "
                            f"{len(writes)}, or other values or another order"))
        return faults
    for row, transaction in zip(commits, writes):
        near = min(samples, key=lambda s: abs(s["m0"] - transaction["end"]))
        if row["written_at"] > transaction["end"] + near["clock"] - near["m0"]:
            faults.append(fault("records_disagree", "log: a trigger ran after the commit"))
    states = {(row["heartbeat_at"], row["status"]): row["row_xmin"] for row in commits}
    if any(states.get((s["heartbeat"], s["status"])) != s["xmin"] for s in samples):
        faults.append(fault("records_disagree", "log: a sample shows an unrecorded row version"))
    return faults


def check_run(scenario: Scenario, result: dict, samples: list[dict],
              transactions: list[dict], delays: list[dict], events: list[dict],
              blocks: list, log: list[dict] | None) -> list[dict]:
    """The technical faults of a run. An exceeded limit, an inconclusive
    segment and a slow transaction or commit are never among them."""
    faults = []
    if [t["op"] for t in transactions] != expected_transactions(scenario):
        faults.append(fault("unexpected_path", "another order or number of transactions"))
    if [d["transaction"] for d in delays] != expected_delays(scenario):
        faults.append(fault("delay_not_as_planned", "missing, or in another transaction"))
    if any(d["real_sleep"] < d["planned_sleep"] - 0.05 or d["real_pause"] < d["planned_pause"]
           for d in delays):
        faults.append(fault("delay_not_as_planned", "shorter than planned"))
    suppressed = [e["attempt"] for e in events if e["event"] == "heartbeat_suppressed"]
    if suppressed != list(scenario.suppress):
        faults.append(fault("suppression_not_as_planned", f"attempts {suppressed}"))
    segments = result["segments"]
    for kind, number in scenario.targets.items():
        found = sum(s["kind"] == kind for s in segments)
        if found < number:
            faults.append(fault("unexpected_path", f"segment {kind}: {found} of {number}"))
    if any(s["evidence"] == "not confirmed" for s in segments):
        faults.append(fault("records_disagree", "a segment is not confirmed by the trigger"))
    if log is not None:
        faults += check_log(log, samples, transactions)
    beats, _ = _beats(transactions)
    place = {t["heartbeat"]: i for i, t in enumerate(beats)}
    for s in samples:
        i = place.get(s["heartbeat"])
        if i is None or s["m1"] < beats[i]["begin"] or (
                i + 1 < len(beats) and s["m0"] > beats[i + 1]["end"]):
            faults.append(fault("records_disagree", "a sample does not fit the harness's list"))
            break
    clock = result["clock"]
    if clock["steps"]:
        faults.append(fault("clock_step", f"{len(clock['steps'])}"))
    if abs(clock["drift_s"]) > MAX_DRIFT:
        faults.append(fault("clock_drift", f"{clock['drift_s']:.4f} s"))
    if (most := max(g["uncertainty_s"] for g in result["gaps"])) > MAX_POLL_UNCERTAINTY:
        faults.append(fault("observer_uncertainty", f"{most:.3f} s"))
    if (most := max(s["clock_uncertainty_s"] for s in segments)) > MAX_CLOCK_UNCERTAINTY:
        faults.append(fault("clock_uncertainty", f"{most:.3f} s"))
    if scenario.key == "E1" and len(blocks) != len(BLOCKS):
        faults.append(fault("server_failed", f"body blocks: {len(blocks)}"))
    return faults


def body_timing(transactions: list[dict], blocks: list) -> dict:
    """E1: whether each body heartbeat began after its own block was sent
    and before the next one, and whether the body ended within ``D_h``,
    counted from the gate's commit, which lies before the start of the
    attempt. ``remarks`` are reported and are no fault: a slow heartbeat
    commit alone can cause them. That both heartbeats exist is checked by
    ``check_run``."""
    beats = [t for t in transactions if t["op"] == "body"]
    gate = next(t for t in transactions if t["op"] == "gate")["end"]
    finish = next(t for t in transactions if t["op"] == "finish")["begin"]
    remarks = []
    if len(beats) != len(BODY_BEAT_BLOCKS) or len(blocks) != len(BLOCKS):
        remarks.append(f"body heartbeats: {len(beats)}, blocks: {len(blocks)}")
    elif any(not blocks[n][1] - 0.01 <= t["begin"] < blocks[n + 1][1]
             for n, t in zip(BODY_BEAT_BLOCKS, beats)):
        remarks.append("a body heartbeat came at another block than expected")
    if finish - gate >= D_H:
        remarks.append(f"body not within D_h: {finish - gate:.3f} s")
    start = blocks[0][1] if blocks else gate
    return {"remarks": remarks, "expected_s": [BLOCKS[n] for n in BODY_BEAT_BLOCKS],
            "heartbeat_begin_s": [t["begin"] - start for t in beats],
            "heartbeat_end_s": [t["end"] - start for t in beats],
            "blocks_sent_s": [sent - start for _, sent in blocks],
            "body_end_after_gate_s": finish - gate, "D_h": D_H}


def negative_control(result: dict) -> bool:
    """N: the observer's lower bound and the segment's own lower bound both
    lie above the conservative limit."""
    own = [s for s in result["segments"] if s["kind"] == "suppressed"]
    return (max(gap["lower_s"] for gap in result["gaps"]) >= LIMIT_CONSERVATIVE
            and len(own) == 1 and own[0]["lower_s"] >= LIMIT_CONSERVATIVE
            and own[0]["outcome"] == EXCEEDED)
