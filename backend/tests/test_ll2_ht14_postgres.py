"""WP6b.3, HT-14: database heartbeats during a real HTTPS body
(implementation design 6.11.9.13):

* HT14-A: a body in blocks that is complete in time, with committed
  heartbeats between the blocks;
* HT14-B1: the body is complete in time, but the heartbeat after its last
  read returns only after the deadline and the watchdog's intervention;
* HT14-B2: the network operation is complete in time, but the finalisation
  of the request row returns only after the deadline;
* HT14-C1: the rest of the body never comes, in all three attempts;
* HT14-C2: a heartbeat runs past the deadline and the body is not complete;
  the next attempt succeeds;
* HT14-D: the heartbeat ends with a lock timeout (55P03) after the deadline;
* HT14-E: another session ends the run while the heartbeat waits. In D and E
  the heartbeat's own error comes before the deadline, without a retry.

Everything under test is real: ``LL2Importer.run``, the request register,
``commit_heartbeat`` on PostgreSQL 16, ``DeadlineTransport`` with its
watchdog, and TLS over loopback sockets. The test only observes, and it
replaces the client's injectable clock, which plans the heartbeats. The
deadline and the watchdog stay on the real ``time.monotonic``.

LL2 is never contacted; the database comes only from ``TEST_DATABASE_URL``.
"""

from __future__ import annotations

import array
import fcntl
import queue
import termios
import threading
import time
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

import httpx
import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.ingestion.budget import sqlstate_of
from app.ingestion.requests.register import FinishOutcome
from app.ingestion.requests.run_termination import (
    FAILED,
    NOT_RUNNING,
    STEP_FAILURE_AFTER_SCOPE_LOCK,
)
from app.ingestion.sources.launch_library_2.client import (
    HEARTBEAT_INTERVAL_SECONDS,
    LL2Client,
)
from app.ingestion.sources.launch_library_2.errors import LL2ImportRunNotRunningError
from app.ingestion.sources.launch_library_2.http_deadline import (
    AttemptVerdict,
    InterventionKind,
)
from app.ingestion.sources.launch_library_2.http_transport import DeadlineTransport
from ingestion_support import pg  # noqa: F401  (fixture)
from ll2_fake import NOW, FakeLL2, make_launch
from ll2_https_server import HOST
from request_register_support import run_row, scalar
from test_ll2_http_transport import (  # noqa: F401  (fixtures)
    certificate,
    make,
    nothing_left_behind,
    serve,
)
from test_wp6b2_transaction_budget import (  # noqa: F401  (registry: fixture)
    assert_clean_pool,
    create_ll2_source,
    ll2_config,
    registry,
    small_importer,
)
from transaction_budget_support import (  # noqa: F401  (no_real_client: autouse fixture)
    SMALL,
    budget_engine,
    held,
    no_real_client,
)

DEADLINE = 10.0             # real seconds; ample, so that it does not expire
WAIT = 5.0                  # the longest wait of the server for one heartbeat
BLOCKS = 5
PROVEN = BLOCKS - 1         # the server waits for a commit after all but the last


@pytest.fixture
def pg16(pg):  # noqa: F811
    """The isolated test database; anything but PostgreSQL 16 fails."""
    version = int(scalar(pg, "SHOW server_version_num"))
    assert 160000 <= version < 170000, f"HT-14 needs PostgreSQL 16, found {version}"
    return pg


class HeartbeatClock:
    """The client's injectable clock: every reading is one heartbeat
    interval later, so a heartbeat is due after every body block. Its values
    are far from ``time.monotonic``: a deadline on this clock would show."""

    def __init__(self) -> None:
        self.now = 1e9

    def __call__(self) -> float:
        self.now += HEARTBEAT_INTERVAL_SECONDS
        return self.now


@dataclass(frozen=True)
class Beat:
    """The client side of one heartbeat during a body."""

    attempt: object
    started: float
    ended: float
    deadline_at: float
    watchdog: tuple[bool, bool]         # running before and after
    intervention: object
    error: BaseException | None


@dataclass(frozen=True)
class Stored:
    """What a separate session reads: committed data only."""

    run_id: int
    status: str
    heartbeat_at: datetime
    xmin: str
    transaction: str                    # pg_xact_status of xmin
    requests: list[tuple[int, str]]
    read_at: float


def read_stored(pg) -> Stored:  # noqa: F811
    with pg() as db:
        run = db.execute(text(
            "SELECT id, status, heartbeat_at, xmin::text AS xmin, "
            "pg_xact_status(xmin::text::xid8) AS transaction FROM import_runs")).one()
        requests = db.execute(text(
            "SELECT id, status FROM external_api_requests ORDER BY id")).all()
        db.rollback()
    return Stored(run.id, run.status, run.heartbeat_at, run.xmin, run.transaction,
                  [tuple(row) for row in requests], time.monotonic())


class ObservedClient:
    """Builds the importer's client with its real hooks and records the
    attempts and the heartbeats during a body."""

    def __init__(self, transport: DeadlineTransport, settings):
        self.transport, self.settings = transport, settings
        self.attempts: list = []
        self.beats: queue.Queue[Beat] = queue.Queue()
        begin = transport.begin_attempt

        def recorded(seconds):
            self.attempts.append(begin(seconds))
            return self.attempts[-1]

        transport.begin_attempt = recorded

    def __call__(self, hooks) -> LL2Client:
        def heartbeat() -> None:
            attempt, error = self.attempts[-1], None
            running, started = attempt.watchdog_running, time.monotonic()
            try:
                hooks.heartbeat()               # the importer's own, committing
            except BaseException as exc:
                error = exc
                raise
            finally:
                self.beats.put(Beat(
                    attempt, started, time.monotonic(), attempt.deadline_at,
                    (running, attempt.watchdog_running), attempt.intervention, error))

        return LL2Client(self.settings, transport=self.transport, sleep=lambda s: None,
                         jitter=lambda: 0.0, monotonic=HeartbeatClock(),
                         **{**hooks.client_kwargs(), "on_body_progress": heartbeat})


class SteppedServer:
    """The server script: the first request gets its body in blocks, each
    released only after the commit of the heartbeat before it was read by a
    separate session. Every later request is answered at once."""

    def __init__(self, pg, fake: FakeLL2, client: ObservedClient):  # noqa: F811
        self.pg, self.fake, self.client = pg, fake, client
        self.failures: list[BaseException] = []
        self.requests = 0
        self.before: Stored | None = None
        self.sent: list[float] = []             # just before a block was sent
        self.proven: list[tuple[Beat, Stored]] = []

    def __call__(self, connection) -> None:
        # HttpsServer keeps only OSError; every failure must reach the test.
        try:
            self._answer(connection)
        except BaseException as exc:  # noqa: BLE001 - raised by the test
            self.failures.append(exc)

    def _answer(self, connection) -> None:
        target = connection.read_request().split(b" ")[1].decode()
        self.requests += 1
        first = self.requests == 1
        response = self.fake.handle(httpx.Request("GET", f"https://{HOST}{target}"))
        body = response.content
        head = (f"HTTP/1.1 {response.status_code} OK\r\nDate: {response.headers['Date']}\r\n"
                f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n").encode()
        if first:
            self._send_in_steps(connection, head, body)
        else:
            connection.send(head + body)
        connection.wait_for_end()

    def _send_in_steps(self, connection, head: bytes, body: bytes) -> None:
        size = -(-len(body) // BLOCKS)
        blocks = [body[at:at + size] for at in range(0, len(body), size)]
        assert len(blocks) == BLOCKS
        self.before = previous = read_stored(self.pg)
        connection.send(head)
        for block in blocks[:PROVEN]:
            self.sent.append(time.monotonic())
            connection.send(block)
            # The barrier: the client returned from the heartbeat. What is
            # not committed by then is not visible in the single read below.
            try:
                beat = self.client.beats.get(timeout=WAIT)
            except queue.Empty:
                raise AssertionError("no heartbeat after a body block") from None
            assert beat.error is None, f"heartbeat failed: {type(beat.error).__name__}"
            stored = read_stored(self.pg)
            assert stored.status == "running"
            assert stored.xmin != previous.xmin, "the heartbeat was not committed"
            assert stored.heartbeat_at > previous.heartbeat_at
            self.proven.append((beat, stored))
            previous = stored
        self.sent.append(time.monotonic())
        connection.send(blocks[-1])


def test_ht14_a_committed_heartbeats_during_a_body_that_is_in_time(
        pg16, registry, serve, make) -> None:  # noqa: F811
    create_ll2_source(pg16, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))], host=HOST)
    server = serve(lambda connection: script(connection))
    config = dict(base_url=f"https://{HOST}:{server.port}", host=HOST,
                  http_deadline_seconds=DEADLINE)
    transport = make()
    assert type(transport) is DeadlineTransport
    client = ObservedClient(transport, ll2_config(**config))
    script = SteppedServer(pg16, fake, client)

    with budget_engine(pg16) as engine:
        begun = time.monotonic()
        report = small_importer(engine, registry, fake, client_factory=client,
                                **config).run("initial")
        ended = time.monotonic()
        assert_clean_pool(engine)
    if script.failures:
        raise script.failures[0]
    server.join(script.requests)
    assert server.errors == []

    # The heartbeats: one committed transaction each, seen by another session
    # between two blocks of the same body.
    assert len(script.proven) == PROVEN >= 3 and len(script.sent) == BLOCKS
    versions = [script.before, *(stored for _, stored in script.proven)]
    assert len({stored.xmin for stored in versions}) == PROVEN + 1
    assert {stored.transaction for stored in versions} == {"committed"}
    assert {stored.run_id for stored in versions} == {report.import_run_id}
    first = client.attempts[0]
    (request_id, _), = script.before.requests
    for number, (beat, stored) in enumerate(script.proven):
        assert (script.sent[number] < beat.started < beat.ended < stored.read_at
                < script.sent[number + 1])
        assert stored.requests == [(request_id, "sending")]      # one request, in flight
        # The deadline: running, not extended, no intervention.
        assert beat.attempt is first and beat.deadline_at == first.deadline_at
        assert beat.watchdog == (True, True) and beat.intervention is None

    # The network operation: on the real clock, complete before the deadline.
    assert begun < first.started_at < ended
    assert first.deadline_at == first.started_at + DEADLINE
    completed_at = first._body_completed_at
    assert completed_at is not None
    assert script.sent[-1] < completed_at < first.deadline_at
    assert server.connections[0].ended_at < first.deadline_at
    for attempt in client.attempts:
        assert attempt.intervention is None and not attempt.watchdog_running

    # The stored request rows: one per connection, no retry.
    with pg16() as db:
        rows = db.execute(text(
            "SELECT * FROM external_api_requests ORDER BY id")).mappings().all()
        db.rollback()
    assert len(rows) == script.requests == len(server.connections) == len(client.attempts)
    assert (rows[0]["id"], rows[0]["request_type"]) == (request_id, "launch_window_list")
    for row in rows:
        assert row["import_run_id"] == report.import_run_id
        assert (row["status"], row["http_status"], row["response_body_status"]) == (
            "completed", 200, "complete")
        assert (row["error_category"], row["error_summary"]) == (None, None)
        assert (row["retry_of_request_id"], row["retry_reason"]) == (None, None)
    beats = [stored.heartbeat_at for _, stored in script.proven]
    assert rows[0]["sending_started_at"] < beats[0] < beats[-1] < rows[0]["finished_at"]

    # The stored run and its result.
    run = run_row(pg16, report.import_run_id)
    assert (run["status"], run["error_category"], run["error_summary"]) == (
        "completed", None, None)
    assert (run["records_received"], run["records_created"], run["records_failed"]) == (1, 1, 0)
    assert run["completed_at"] >= run["heartbeat_at"] > beats[-1]
    for table in ("import_runs", "external_records", "external_record_payloads",
                  "external_record_observations"):
        assert scalar(pg16, f"SELECT count(*) FROM {table}") == 1, table

    # The evidence, for the test report (pytest -rP).
    print(f"start    xmin={script.before.xmin} heartbeat_at={script.before.heartbeat_at}")
    for number, (beat, stored) in enumerate(script.proven):
        at = [f"{moment - first.started_at:.4f}" for moment in (
            script.sent[number], beat.started, beat.ended, stored.read_at,
            script.sent[number + 1])]
        print(f"beat {number + 1}   xmin={stored.xmin} ({stored.transaction}) "
              f"heartbeat_at={stored.heartbeat_at} | block sent, heartbeat started, ended, "
              f"read, next block sent: {' '.join(at)}")
    print(f"network  last read={completed_at - first.started_at:.4f} "
          f"connection ended={server.connections[0].ended_at - first.started_at:.4f} "
          f"deadline={DEADLINE} intervention={first.intervention}")
    print(f"stored   run={run['status']} requests={len(rows)} "
          f"{[(row['request_type'], row['status'], row['response_body_status']) for row in rows]}")


# --- HT14-B: the database returns after the deadline ----------------------------------

SHORT_DEADLINE = 1.0        # real seconds; expires while a lock is held
TOLERANCE = 0.25            # approved tolerance of the deadline tests
# The default budgets: every lock timeout is far longer than the deadline.
BUDGETS = Settings.from_env({"APP_ENV": "test"})


def blocked_by(pg, holder: int, table: str) -> list[int]:  # noqa: F811
    """The backends that wait for a lock of backend ``holder`` in a statement
    on ``table``, read in a session (and a statistics snapshot) of its own."""
    with pg() as db:
        pids = db.execute(text(
            "SELECT pid FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
            "AND :holder = ANY(pg_blocking_pids(pid)) AND query LIKE :pattern"),
            {"holder": holder, "pattern": f"%{table}.%"}).scalars().all()
        db.rollback()
    return list(pids)


def wait_until_blocked(pg, holder: int, table: str, limit: float) -> tuple[int, float]:  # noqa: F811
    """The one waiting backend and when it was seen; fails at ``limit``."""
    while time.monotonic() < limit:
        if pids := blocked_by(pg, holder, table):
            (pid,) = pids
            return pid, time.monotonic()
    raise AssertionError(f"precondition not reached: nothing waited on {table} in time")


class TimedClient(ObservedClient):
    """Also records the network classification, the end of every attempt and
    the finalisations, and what a heartbeat had committed when it returned.
    Every recorded call is passed on unchanged."""

    def __init__(self, pg, transport: DeadlineTransport, settings):  # noqa: F811
        super().__init__(transport, settings)
        self.pg = pg
        self.verdicts: list[tuple[AttemptVerdict, float]] = []
        self.ends: list[tuple[bool, float]] = []        # watchdog running, moment
        self.finishes: list[tuple[float, float, object]] = []
        self.watch_next_heartbeat = False
        self.returned: tuple[float, Stored] | None = None
        begin, end = transport.begin_attempt, transport.end_attempt

        def begin_attempt(seconds):
            attempt = begin(seconds)
            decide = attempt.verdict

            def verdict(*args, **kwargs):
                result = decide(*args, **kwargs)
                self.verdicts.append((result, time.monotonic()))
                return result

            attempt.verdict = verdict
            return attempt

        def end_attempt():
            end()
            self.ends.append((self.attempts[-1].watchdog_running, time.monotonic()))

        transport.begin_attempt, transport.end_attempt = begin_attempt, end_attempt

    def __call__(self, hooks) -> LL2Client:
        finish = hooks.register.finish_completed

        def finish_completed(*args, **kwargs):
            started = time.monotonic()
            outcome = finish(*args, **kwargs)
            self.finishes.append((started, time.monotonic(), outcome))
            return outcome

        def heartbeat() -> None:
            hooks.heartbeat()
            if self.watch_next_heartbeat:
                self.watch_next_heartbeat = False
                moment = time.monotonic()
                # Read here, before the importer can change the run again.
                self.returned = moment, read_stored(self.pg)

        hooks.register.finish_completed = finish_completed
        return super().__call__(replace(hooks, heartbeat=heartbeat))


class LateHeartbeatServer(SteppedServer):
    """HT14-B1: a second session locks the run row before the last block, so
    the heartbeat after the last needed read waits until the watchdog has
    intervened."""

    chunked = False

    def _send_in_steps(self, connection, head: bytes, body: bytes) -> None:
        middle = len(body) // 2
        first, last = body[:middle], body[middle:]
        if self.chunked:
            length = f"Content-Length: {len(body)}".encode()
            assert length in head
            head = head.replace(length, b"Transfer-Encoding: chunked")
            first = b"%x\r\n%s\r\n" % (len(first), first)
            # The final chunk in the same write (one TLS record): the read
            # that returns the last data also returns the end of the body.
            last = b"%x\r\n%s\r\n0\r\n\r\n" % (len(last), last)
        self.before = read_stored(self.pg)
        connection.send(head + first)
        beat = self.client.beats.get(timeout=SHORT_DEADLINE)
        assert beat.error is None
        self.previous = read_stored(self.pg)
        assert self.previous.xmin != self.before.xmin, "the heartbeat was not committed"
        attempt = beat.attempt

        with held(self.pg, "SELECT id FROM import_runs WHERE id = :run FOR NO KEY UPDATE",
                  run=self.before.run_id) as holder:
            self.holder = holder.scalar(text("SELECT pg_backend_pid()"))
            self.client.watch_next_heartbeat = True
            self.sent.append(time.monotonic())
            connection.send(last)
            self.waiter, self.blocked_at = wait_until_blocked(
                self.pg, self.holder, "import_runs", attempt.deadline_at)
            self.last_read_at = attempt._last_read_at
            assert attempt.intervention is None, "precondition not reached: too late"
            # The timer thread ends after it intervened: no polling.
            attempt._timer.join(WAIT)
            assert not attempt.watchdog_running
            self.intervention = attempt.intervention
            self.aborted = self.client.transport.backend._current[1].aborted
            connection.wait_for_end()
            self.broken_off_at = connection.ended_at
            # The heartbeat still waits, after the intervention.
            assert blocked_by(self.pg, self.holder, "import_runs") == [self.waiter]
            assert self.client.beats.empty() and self.client.returned is None
            self.released_at = time.monotonic()


class LateFinalisationServer(SteppedServer):
    """HT14-B2: a second session locks the account scope, so the
    finalisation of the request row waits until the deadline has passed."""

    def _send_in_steps(self, connection, head: bytes, body: bytes) -> None:
        middle = len(body) // 2
        self.before = read_stored(self.pg)
        attempt = self.client.attempts[-1]
        with held(self.pg, "SELECT s.id FROM external_api_account_scopes s "
                           "JOIN external_api_requests r ON r.account_scope_id = s.id "
                           "WHERE r.id = :request FOR UPDATE OF s",
                  request=self.before.requests[0][0]) as holder:
            self.holder = holder.scalar(text("SELECT pg_backend_pid()"))
            connection.send(head + body[:middle])
            assert self.client.beats.get(timeout=SHORT_DEADLINE).error is None
            self.sent.append(time.monotonic())
            connection.send(body[middle:])
            connection.wait_for_end()           # the client closed the connection
            self.closed_at = connection.ended_at
            self.waiter, self.blocked_at = wait_until_blocked(
                self.pg, self.holder, "external_api_account_scopes", attempt.deadline_at)
            # Seen waiting in every sample until after the deadline.
            self.samples = 0
            sampled = self.blocked_at
            while sampled <= attempt.deadline_at:
                sampled = time.monotonic()
                assert blocked_by(self.pg, self.holder,
                                  "external_api_account_scopes") == [self.waiter]
                self.samples += 1
            self.still_blocked_at = sampled
            self.during = read_stored(self.pg)
            assert self.client.finishes == []
            self.released_at = time.monotonic()


def run_late(pg, registry, serve, make, script_type, **options):  # noqa: F811
    """One import with the short deadline; the script must have succeeded."""
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))], host=HOST)
    server = serve(lambda connection: script(connection))
    config = dict(base_url=f"https://{HOST}:{server.port}", host=HOST,
                  http_deadline_seconds=SHORT_DEADLINE)
    transport = make()
    assert type(transport) is DeadlineTransport
    client = TimedClient(pg, transport, ll2_config(**config))
    script = script_type(pg, fake, client)
    vars(script).update(options)
    with budget_engine(pg, BUDGETS) as engine:
        report = small_importer(engine, registry, fake, settings=BUDGETS,
                                client_factory=client, **config).run("initial")
        assert_clean_pool(engine)
    if script.failures:
        raise script.failures[0]
    server.join(script.requests)
    assert server.errors == []
    return report, script, client, server


def assert_stored_as_completed(pg, report, script, client, server) -> dict:  # noqa: F811
    """The request rows (one per connection, no retry) and the run, as
    stored; returns the row of the first request."""
    with pg() as db:
        rows = db.execute(text(
            "SELECT * FROM external_api_requests ORDER BY id")).mappings().all()
        db.rollback()
    assert len(rows) == script.requests == len(server.connections) == len(client.attempts)
    assert [row["request_type"] for row in rows] == [
        "launch_window_list", "launch_count", "launch_count", "launch_count"]
    assert [(rows[0]["id"], "sending")] == script.before.requests
    for row in rows:
        assert row["import_run_id"] == report.import_run_id
        assert (row["status"], row["http_status"], row["response_body_status"]) == (
            "completed", 200, "complete")
        assert (row["error_category"], row["error_summary"]) == (None, None)
        assert (row["retry_of_request_id"], row["retry_reason"]) == (None, None)
    run = run_row(pg, report.import_run_id)
    assert (run["status"], run["error_category"], run["error_summary"]) == (
        "completed", None, None)
    assert (run["records_received"], run["records_created"], run["records_failed"]) == (1, 1, 0)
    for table in ("import_runs", "external_records", "external_record_payloads",
                  "external_record_observations"):
        assert scalar(pg, f"SELECT count(*) FROM {table}") == 1, table
    assert {outcome for _, _, outcome in client.finishes} == {FinishOutcome.FINISHED}
    assert len(client.finishes) == len(rows)
    return dict(rows[0])


@pytest.mark.parametrize("chunked", [False, True], ids=["content-length", "chunked"])
def test_ht14_b1_a_heartbeat_that_returns_after_the_deadline(
        pg16, registry, serve, make, chunked) -> None:  # noqa: F811
    report, script, client, server = run_late(
        pg16, registry, serve, make, LateHeartbeatServer, chunked=chunked)
    attempt = client.attempts[0]
    returned_at, stored = client.returned
    verdict, decided_at = client.verdicts[0]

    # The required order, all on the real monotonic clock.
    assert attempt.deadline_at == attempt.started_at + SHORT_DEADLINE
    assert script.intervention.kind is InterventionKind.WATCHDOG and script.aborted
    assert (script.last_read_at < attempt.deadline_at < script.intervention.at < returned_at)
    assert script.sent[0] < script.last_read_at < script.blocked_at < attempt.deadline_at
    assert script.intervention.at < script.released_at < returned_at < decided_at
    # The watchdog really broke off the connection, while the heartbeat waited.
    assert (script.intervention.at - 0.01 < script.broken_off_at
            < min(attempt.deadline_at + TOLERANCE, script.released_at))
    # It was the last needed read: no network operation followed it.
    assert attempt._body_completed_at == attempt._last_read_at == script.last_read_at
    assert attempt._failed_at is None

    # The late heartbeat succeeded: a new committed version of the running
    # run, seen by another session while the request was still in flight.
    beat = client.beats.get_nowait()
    assert beat.attempt is attempt and beat.error is None
    assert script.last_read_at < beat.started < script.blocked_at
    assert stored.xmin not in (script.before.xmin, script.previous.xmin)
    assert (stored.transaction, stored.status) == ("committed", "running")
    assert stored.heartbeat_at > script.previous.heartbeat_at
    assert stored.requests == script.before.requests

    # The intervention did not change the classification.
    assert verdict is AttemptVerdict.IN_TIME
    assert attempt.intervention is script.intervention
    assert client.ends[0][0] is False
    assert decided_at < client.ends[0][1] < client.finishes[0][0]
    assert_stored_as_completed(pg16, report, script, client, server)

    at = {name: f"{moment - attempt.started_at:.4f}" for name, moment in (
        ("last_read", script.last_read_at), ("heartbeat_started", beat.started),
        ("seen_blocked", script.blocked_at), ("deadline", attempt.deadline_at),
        ("intervention", script.intervention.at), ("broken_off", script.broken_off_at),
        ("lock_released", script.released_at), ("heartbeat_returned", returned_at),
        ("classified", decided_at))}
    print(f"B1 {at} verdict={verdict} waiter={script.waiter} holder={script.holder} "
          f"xmin={script.previous.xmin}->{stored.xmin} ({stored.transaction})")


def test_ht14_b2_a_finalisation_that_returns_after_the_deadline(
        pg16, registry, serve, make) -> None:  # noqa: F811
    report, script, client, server = run_late(
        pg16, registry, serve, make, LateFinalisationServer)
    attempt = client.attempts[0]
    verdict, decided_at = client.verdicts[0]
    running, ended_at = client.ends[0]
    finish_started, finish_returned, _ = client.finishes[0]

    # The network operation: complete, classified and ended in time.
    assert attempt.deadline_at == attempt.started_at + SHORT_DEADLINE
    completed_at = attempt._body_completed_at
    assert script.sent[0] < completed_at < decided_at < ended_at < attempt.deadline_at
    assert verdict is AttemptVerdict.IN_TIME
    assert running is False                     # stopped before the finalisation
    assert script.closed_at < attempt.deadline_at

    # The finalisation waited for the lock from before until after the deadline.
    assert ended_at < finish_started < script.blocked_at < attempt.deadline_at
    assert attempt.deadline_at < script.still_blocked_at < script.released_at < finish_returned
    assert script.samples > 1
    assert script.during.requests == script.before.requests    # still ``sending``
    assert script.during.status == "running"

    # The expired deadline changed nothing afterwards.
    assert attempt.intervention is None and not attempt.watchdog_running
    assert attempt._failed_at is None
    assert_stored_as_completed(pg16, report, script, client, server)

    at = {name: f"{moment - attempt.started_at:.4f}" for name, moment in (
        ("last_read", completed_at), ("classified", decided_at), ("watchdog_stopped", ended_at),
        ("finalisation_started", finish_started), ("seen_blocked", script.blocked_at),
        ("deadline", attempt.deadline_at), ("still_blocked", script.still_blocked_at),
        ("lock_released", script.released_at), ("finalisation_returned", finish_returned))}
    print(f"B2 {at} verdict={verdict} waiter={script.waiter} holder={script.holder} "
          f"samples={script.samples} during={script.during.requests}")


# --- HT14-C: the body is not complete at the deadline ---------------------------------

EXPIRED = ("completed", 200, "read_error", "network", "http_deadline_exceeded")
COMPLETE = ("completed", 200, "complete", None, None)


def stored_requests(pg) -> list[dict]:  # noqa: F811
    with pg() as db:
        rows = db.execute(text(
            "SELECT * FROM external_api_requests ORDER BY id")).mappings().all()
        db.rollback()
    return [dict(row) for row in rows]


def result_of(row: dict) -> tuple:
    return tuple(row[name] for name in (
        "status", "http_status", "response_body_status", "error_category", "error_summary"))


def unread_bytes(sock) -> int:
    """What the operating system holds for ``sock`` (FIONREAD), unread."""
    size = array.array("i", [0])
    fcntl.ioctl(sock.fileno(), termios.FIONREAD, size)
    return size[0]


@pytest.fixture
def backoffs(monkeypatch):
    """The attempt number of every backoff before a network retry."""
    seen = []
    original = LL2Client._backoff

    def backoff(self, attempt):
        seen.append(attempt)
        original(self, attempt)

    monkeypatch.setattr(LL2Client, "_backoff", backoff)
    return seen


def assert_expired(attempt, verdict) -> None:
    """Broken off by the watchdog at the deadline, before the body was
    complete: the HTTP library never confirmed its end."""
    assert attempt.deadline_at == attempt.started_at + SHORT_DEADLINE
    assert attempt.intervention.kind is InterventionKind.WATCHDOG
    assert attempt.deadline_at < attempt.intervention.at < attempt.deadline_at + TOLERANCE
    assert attempt._body_completed_at is None
    assert verdict is AttemptVerdict.DEADLINE_EXCEEDED
    assert not attempt.watchdog_running


@dataclass
class Stalled:
    """One attempt of HT14-C1, as the server saw it."""

    before: Stored
    proven: list[tuple[Beat, Stored]]
    last_sent_at: float
    last_data_at: float                 # the client's last read that returned data
    ended_at: float


class StalledServer(SteppedServer):
    """HT14-C1: every request gets two of the three parts of its body, each
    followed by a proven heartbeat commit, and then nothing more."""

    def __init__(self, *args):
        super().__init__(*args)
        self.stalled: list[Stalled] = []

    def _answer(self, connection) -> None:
        target = connection.read_request().split(b" ")[1].decode()
        self.requests += 1
        response = self.fake.handle(httpx.Request("GET", f"https://{HOST}{target}"))
        body = response.content
        before = previous = read_stored(self.pg)
        self.before = self.before or before
        connection.send(f"HTTP/1.1 200 OK\r\nDate: {response.headers['Date']}\r\n"
                        f"Content-Length: {len(body)}\r\n\r\n".encode())
        third, proven = len(body) // 3, []
        for part in (body[:third], body[third:2 * third]):
            sent_at = time.monotonic()
            connection.send(part)
            beat = self.client.beats.get(timeout=SHORT_DEADLINE)
            assert beat.error is None
            stored = read_stored(self.pg)
            assert stored.xmin != previous.xmin, "the heartbeat was not committed"
            assert stored.heartbeat_at > previous.heartbeat_at
            proven.append((beat, stored))
            previous = stored
        # The client is waiting for more: this read returned the last part.
        last_data_at = beat.attempt._last_read_at
        connection.wait_for_end()               # only the client can end this
        self.stalled.append(Stalled(before, proven, sent_at, last_data_at,
                                    connection.ended_at))


def test_ht14_c1_the_rest_of_the_body_never_comes(
        pg16, registry, serve, make, backoffs) -> None:  # noqa: F811
    report, script, client, server = run_late(pg16, registry, serve, make, StalledServer)
    assert (script.requests, len(server.connections), len(client.attempts),
            len(client.verdicts), len(client.finishes)) == (3,) * 5
    assert backoffs == [1, 2]                   # none after the last attempt

    rows = stored_requests(pg16)
    ids = [row["id"] for row in rows]
    for number, (attempt, (verdict, decided_at), seen) in enumerate(
            zip(client.attempts, client.verdicts, script.stalled, strict=True)):
        assert_expired(attempt, verdict)
        assert attempt.intervention.at < decided_at < attempt.deadline_at + TOLERANCE
        assert attempt.deadline_at < seen.ended_at < attempt.deadline_at + TOLERANCE
        # Two heartbeats, committed while this request was in flight.
        history = [(earlier, "completed") for earlier in ids[:number]]
        assert len({stored.xmin for stored in (seen.before, *(s for _, s in seen.proven))}) == 3
        for beat, stored in seen.proven:
            assert beat.attempt is attempt and beat.deadline_at == attempt.deadline_at
            assert beat.watchdog == (True, True) and beat.intervention is None
            assert beat.ended < stored.read_at < attempt.deadline_at
            assert (stored.transaction, stored.status) == ("committed", "running")
            assert stored.requests == [*history, (ids[number], "sending")]
        assert (seen.last_sent_at < seen.last_data_at < seen.proven[-1][0].started
                < attempt.deadline_at)
        # The next read waited until the intervention and then returned the
        # end of the connection (no data): recorded as a read, and too late.
        assert attempt.intervention.at < attempt._last_read_at < decided_at
        assert attempt._failed_at is None
    for earlier, later in zip(client.attempts, client.attempts[1:]):
        assert later.started_at > earlier.intervention.at          # a new deadline each

    # The whole stored history: three attempts in one chain.
    assert [result_of(row) for row in rows] == [EXPIRED] * 3
    assert [row["request_type"] for row in rows] == ["launch_window_list"] * 3
    assert [(row["retry_of_request_id"], row["retry_reason"]) for row in rows] == [
        (None, None), (ids[0], "network_error"), (ids[1], "network_error")]
    # Headers were received, so delivery is certain and the column is empty.
    assert [row["possibly_delivered"] for row in rows] == [None] * 3
    assert rows[0]["parameters"] == rows[1]["parameters"] == rows[2]["parameters"]
    assert {row["import_run_id"] for row in rows} == {report.import_run_id}

    run = run_row(pg16, report.import_run_id)
    assert (run["status"], run["error_category"], run["error_summary"]) == (
        "failed", "network", "Launch Library 2 unreachable (http_deadline_exceeded)")
    assert (run["records_received"], run["records_created"]) == (0, 0)
    assert (report.status, report.error_category) == ("failed", "network")
    assert scalar(pg16, "SELECT count(*) FROM import_runs") == 1
    assert scalar(pg16, "SELECT count(*) FROM external_records") == 0

    for attempt, seen, row in zip(client.attempts, script.stalled, rows, strict=True):
        at = {name: f"{moment - attempt.started_at:.4f}" for name, moment in (
            ("last_data", seen.last_data_at), ("intervention", attempt.intervention.at),
            ("empty_read", attempt._last_read_at), ("server_saw_end", seen.ended_at))}
        print(f"C1 {at} xmin={'->'.join(s.xmin for s in (seen.before, *(x for _, x in seen.proven)))} "
              f"id={row['id']} {result_of(row)} retry_of={row['retry_of_request_id']} "
              f"reason={row['retry_reason']} possibly_delivered={row['possibly_delivered']}")
    print(f"C1 run={run['status']} {run['error_category']} {run['error_summary']!r}")


class IncompleteServer(SteppedServer):
    """HT14-C2: the first request gets its body in three parts. The second
    part is read, and the heartbeat after it waits for the run row until the
    watchdog has intervened. ``variant`` tells what happens to the third."""

    variant = ""

    def _send_in_steps(self, connection, head: bytes, body: bytes) -> None:
        third = len(body) // 3
        first, second, rest = body[:third], body[third:2 * third], body[2 * third:]
        if self.variant == "only-the-final-chunk":
            length = f"Content-Length: {len(body)}".encode()
            assert length in head
            head = head.replace(length, b"Transfer-Encoding: chunked")
            second += rest                      # all data; only the end is missing
            first, second = (b"%x\r\n%s\r\n" % (len(part), part) for part in (first, second))
            rest = b"0\r\n\r\n"
        self.before = read_stored(self.pg)
        connection.send(head + first)
        beat = self.client.beats.get(timeout=SHORT_DEADLINE)
        assert beat.error is None
        self.previous = read_stored(self.pg)
        assert self.previous.xmin != self.before.xmin, "the heartbeat was not committed"
        attempt = beat.attempt

        with held(self.pg, "SELECT id FROM import_runs WHERE id = :run FOR NO KEY UPDATE",
                  run=self.before.run_id) as holder:
            self.holder = holder.scalar(text("SELECT pg_backend_pid()"))
            self.client.watch_next_heartbeat = True
            connection.send(second)
            self.waiter, self.blocked_at = wait_until_blocked(
                self.pg, self.holder, "import_runs", attempt.deadline_at)
            self.last_read_at = attempt._last_read_at
            # The client's own socket, through the duplicate of the watchdog.
            client_socket = self.client.transport.backend._current[1]._duplicate
            assert unread_bytes(client_socket) == 0
            self.unread = 0
            if self.variant != "never-sent":
                connection.send(rest)
                while self.unread < len(rest):
                    assert time.monotonic() < attempt.deadline_at, "precondition not reached"
                    self.unread = unread_bytes(client_socket)
            self.rest = len(rest)
            self.ready_at = time.monotonic()
            assert attempt.intervention is None, "precondition not reached: too late"
            attempt._timer.join(WAIT)           # ends after it intervened
            assert not attempt.watchdog_running
            assert attempt._last_read_at == self.last_read_at
            connection.wait_for_end()
            self.broken_off_at = connection.ended_at
            assert blocked_by(self.pg, self.holder, "import_runs") == [self.waiter]
            assert self.client.beats.empty() and self.client.returned is None
            self.released_at = time.monotonic()


@pytest.mark.parametrize("variant", [
    "never-sent", "in-the-system-buffer", "only-the-final-chunk"])
def test_ht14_c2_a_late_heartbeat_and_an_incomplete_body(
        pg16, registry, serve, make, backoffs, variant) -> None:  # noqa: F811
    report, script, client, server = run_late(
        pg16, registry, serve, make, IncompleteServer, variant=variant)
    attempt, retry = client.attempts[:2]
    (verdict, decided_at), (retry_verdict, _) = client.verdicts[:2]
    returned_at, stored = client.returned

    # The heartbeat ran past the deadline; the watchdog intervened meanwhile.
    assert_expired(attempt, verdict)
    assert (script.last_read_at < script.blocked_at < script.ready_at < attempt.deadline_at
            < attempt.intervention.at < script.released_at < returned_at < decided_at)
    assert attempt.deadline_at < script.broken_off_at < script.released_at
    # Nothing was read after it, also not what the system already held: the
    # next read was refused.
    assert attempt._last_read_at == script.last_read_at
    assert returned_at < attempt._failed_at
    if variant == "never-sent":
        assert script.unread == 0
    else:
        assert script.unread >= script.rest > 0

    # Both heartbeats were committed, the second one after the deadline.
    beat = client.beats.get_nowait()
    assert beat.attempt is attempt and beat.error is None
    assert len({script.before.xmin, script.previous.xmin, stored.xmin}) == 3
    assert script.previous.transaction == stored.transaction == "committed"
    assert script.before.heartbeat_at < script.previous.heartbeat_at < stored.heartbeat_at
    assert stored.status == "running" and stored.requests == script.before.requests

    # One retry, with its own deadline; it and the later requests succeed.
    assert backoffs == [1]
    assert retry.started_at > decided_at
    assert retry.deadline_at == retry.started_at + SHORT_DEADLINE
    assert retry_verdict is AttemptVerdict.IN_TIME
    for later in client.attempts[1:]:
        assert later.intervention is None and later._body_completed_at < later.deadline_at

    rows = stored_requests(pg16)
    assert len(rows) == script.requests == len(server.connections) == len(client.attempts) == 5
    assert [(rows[0]["id"], "sending")] == script.before.requests
    assert [row["request_type"] for row in rows] == ["launch_window_list"] * 2 + ["launch_count"] * 3
    assert [result_of(row) for row in rows] == [EXPIRED] + [COMPLETE] * 4
    assert [(row["retry_of_request_id"], row["retry_reason"]) for row in rows] == [
        (None, None), (rows[0]["id"], "network_error")] + [(None, None)] * 3
    assert rows[0]["parameters"] == rows[1]["parameters"]
    # Headers were received, so delivery is certain and the column is empty.
    assert [row["possibly_delivered"] for row in rows] == [None] * 5
    assert {row["import_run_id"] for row in rows} == {report.import_run_id}

    run = run_row(pg16, report.import_run_id)
    assert (run["status"], run["error_category"], run["error_summary"]) == (
        "completed", None, None)
    assert (run["records_received"], run["records_created"], run["records_failed"]) == (1, 1, 0)
    with pg16() as db:
        assert db.execute(text("SELECT external_id FROM external_records")).scalars().all() == [
            *script.fake.launches]
        db.rollback()
    for table in ("import_runs", "external_record_payloads", "external_record_observations"):
        assert scalar(pg16, f"SELECT count(*) FROM {table}") == 1, table

    at = {name: f"{moment - attempt.started_at:.4f}" for name, moment in (
        ("last_read", script.last_read_at), ("seen_blocked", script.blocked_at),
        ("intervention", attempt.intervention.at), ("broken_off", script.broken_off_at),
        ("lock_released", script.released_at), ("heartbeat_returned", returned_at),
        ("read_refused", attempt._failed_at), ("classified", decided_at))}
    print(f"C2 {variant} {at} rest={script.rest} unread={script.unread} "
          f"xmin={script.before.xmin}->{script.previous.xmin}->{stored.xmin}")
    print("C2 " + " | ".join(
        f"{row['id']} {row['request_type']} {row['response_body_status']} {row['error_summary']} "
        f"retry_of={row['retry_of_request_id']} {row['retry_reason']} "
        f"pd={row['possibly_delivered']}" for row in rows) + f" | run={run['status']}")


# --- HT14-D and HT14-E: the heartbeat itself fails, after the deadline -----------------


class FailingHeartbeatServer(SteppedServer):
    """The only request gets two of the three parts of its body. A second
    session holds the run row, so the heartbeat after the second part waits
    until the watchdog has intervened; ``_after_intervention`` then decides
    how that heartbeat ends."""

    lock = ""

    def __init__(self, *args):
        super().__init__(*args)
        self.guard_steps: list[str] = []

    def guard_step(self, name: str, db) -> None:
        """The existing step hook of the terminal transition guard."""
        self.guard_steps.append(name)

    def _send_in_steps(self, connection, head: bytes, body: bytes) -> None:
        third = len(body) // 3
        self.before = read_stored(self.pg)
        connection.send(head + body[:third])
        beat = self.client.beats.get(timeout=SHORT_DEADLINE)
        assert beat.error is None
        self.previous = read_stored(self.pg)
        assert self.previous.xmin != self.before.xmin, "the heartbeat was not committed"
        attempt = beat.attempt

        with held(self.pg, self.lock, run=self.before.run_id) as holder:
            self.holder = holder.scalar(text("SELECT pg_backend_pid()"))
            connection.send(body[third:2 * third])      # the rest is never sent
            self.waiter, self.blocked_at = wait_until_blocked(
                self.pg, self.holder, "import_runs", attempt.deadline_at)
            self.last_read_at = attempt._last_read_at
            assert attempt.intervention is None, "precondition not reached: too late"
            attempt._timer.join(WAIT)                   # ends after it intervened
            assert not attempt.watchdog_running
            connection.wait_for_end()
            self.broken_off_at = connection.ended_at
            # The same heartbeat still waits, after the intervention.
            assert blocked_by(self.pg, self.holder, "import_runs") == [self.waiter]
            assert self.client.beats.empty()
            self.still_blocked_at = time.monotonic()
            self._after_intervention(holder)

    def _after_intervention(self, holder) -> None:
        raise NotImplementedError


class LockTimeoutServer(FailingHeartbeatServer):
    """HT14-D: the lock is kept until the heartbeat has failed, its request
    row is final and the importer is about to record the failed run."""

    lock = "SELECT id FROM import_runs WHERE id = :run FOR NO KEY UPDATE"

    def __init__(self, *args):
        super().__init__(*args)
        self.at_guard, self.released = threading.Event(), threading.Event()

    def guard_step(self, name: str, db) -> None:
        super().guard_step(name, db)
        if name == STEP_FAILURE_AFTER_SCOPE_LOCK:
            self.at_guard.set()
            self.released.wait(WAIT)

    def _after_intervention(self, holder) -> None:
        try:
            self.beat = self.client.beats.get(timeout=WAIT)
            assert self.at_guard.wait(WAIT), "the failure transition was not reached"
            with self.pg() as db:                       # the lock is still held
                free = db.execute(text("SELECT id FROM import_runs WHERE id = :run "
                                       "FOR NO KEY UPDATE SKIP LOCKED"),
                                  {"run": self.before.run_id}).all()
                db.rollback()
            assert free == []
            self.during = read_stored(self.pg)
            self.released_at = time.monotonic()
            holder.rollback()
        finally:
            self.released.set()


class EndedRunServer(FailingHeartbeatServer):
    """HT14-E: the second session has ended the run, as ``fail-stale`` would,
    and commits that only after the intervention."""

    lock = ("UPDATE import_runs SET status = 'failed', completed_at = clock_timestamp(), "
            "error_category = 'interrupted', error_summary = 'ended by another session' "
            "WHERE id = :run")

    def _after_intervention(self, holder) -> None:
        self.during = read_stored(self.pg)              # not committed: still running
        self.ended_run = whole_run(holder)
        self.released_at = time.monotonic()
        holder.commit()
        self.beat = self.client.beats.get(timeout=WAIT)


def whole_run(db) -> dict:
    """Every column of the only run, and its row version."""
    return dict(db.execute(text(
        "SELECT *, xmin::text AS row_version FROM import_runs")).mappings().one())


def run_failing(pg, registry, serve, make, script_type, settings):  # noqa: F811
    """As ``run_late``, with the given budgets and the guard's step hook;
    also returns the lock timeout in force in the importer's sessions."""
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))], host=HOST)
    server = serve(lambda connection: script(connection))
    config = dict(base_url=f"https://{HOST}:{server.port}", host=HOST,
                  http_deadline_seconds=SHORT_DEADLINE)
    transport = make()
    assert type(transport) is DeadlineTransport
    client = TimedClient(pg, transport, ll2_config(**config))
    script = script_type(pg, fake, client)
    with budget_engine(pg, settings) as engine:
        report = small_importer(engine, registry, fake, settings=settings,
                                client_factory=client, guard_step_hook=script.guard_step,
                                **config).run("initial")
        assert_clean_pool(engine)
        with engine.connect() as connection:
            lock_timeout = connection.scalar(text("SHOW lock_timeout"))
    if script.failures:
        raise script.failures[0]
    server.join(script.requests)
    assert server.errors == []
    return report, script, client, server, lock_timeout


def assert_heartbeat_error_came_first(pg, script, client, server, backoffs) -> dict:  # noqa: F811
    """The deadline had expired and the body was incomplete, but the failed
    heartbeat decided; one request, no retry. Returns its stored row."""
    (attempt,), ((verdict, decided_at),) = client.attempts, client.verdicts
    assert attempt.deadline_at == attempt.started_at + SHORT_DEADLINE
    assert attempt.intervention.kind is InterventionKind.WATCHDOG
    assert (script.last_read_at < script.blocked_at < attempt.deadline_at
            < attempt.intervention.at < script.still_blocked_at < script.beat.ended < decided_at)
    assert attempt.intervention.at < attempt.deadline_at + TOLERANCE
    assert attempt.deadline_at < script.broken_off_at < script.still_blocked_at
    assert script.beat.attempt is attempt and script.beat.started < script.blocked_at
    # Without the heartbeat error this attempt would have been expired.
    assert attempt._body_completed_at is None
    assert attempt._last_read_at == script.last_read_at and attempt._failed_at is None
    assert attempt.verdict() is AttemptVerdict.DEADLINE_EXCEEDED
    assert verdict is AttemptVerdict.UNCHANGED
    assert client.ends[0][0] is False

    # Still the version of the last successful heartbeat, one request row.
    assert script.during.xmin == script.previous.xmin != script.before.xmin
    assert script.during.heartbeat_at == script.previous.heartbeat_at
    assert script.during.status == "running"
    assert backoffs == []
    assert script.requests == len(server.connections) == len(client.finishes) == 1
    assert client.finishes[0][2] is FinishOutcome.FINISHED
    (row,) = stored_requests(pg)
    assert [(row["id"], "sending")] == script.before.requests
    assert (row["retry_of_request_id"], row["retry_reason"], row["possibly_delivered"]) == (
        None, None, None)
    assert scalar(pg, "SELECT count(*) FROM external_records") == 0
    return row


def test_ht14_d_a_heartbeat_lock_timeout_after_the_deadline(
        pg16, registry, serve, make, backoffs) -> None:  # noqa: F811
    # The small budgets: L_imp = 2 s for the importer's sessions, longer than
    # the deadline and shorter than the statement budget; L = 1 s elsewhere.
    limit = SMALL.ingestion_importer_lock_timeout_seconds
    assert SHORT_DEADLINE < limit < SMALL.ingestion_statement_budget_seconds
    report, script, client, server, lock_timeout = run_failing(
        pg16, registry, serve, make, LockTimeoutServer, SMALL)
    row = assert_heartbeat_error_came_first(pg16, script, client, server, backoffs)

    # The cause: PostgreSQL ended the wait for the row that was still locked.
    error = script.beat.error
    assert type(error) is OperationalError
    assert isinstance(error.orig, psycopg.errors.LockNotAvailable)
    assert sqlstate_of(error) == "55P03" and lock_timeout == f"{limit}s"
    waited = script.beat.ended - script.beat.started
    # Wide below: the server clock of the test VM can step (see PG-G10).
    assert limit - 0.8 < waited < limit + 0.5
    assert script.beat.ended < script.released_at

    # The request row, already final while the run row was still locked.
    assert script.during.requests == [(row["id"], "completed")]
    assert result_of(row) == (
        "completed", 200, "read_error", "unknown_error", "OperationalError")

    # The run, recorded after the release.
    assert script.guard_steps[0] == STEP_FAILURE_AFTER_SCOPE_LOCK
    with pg16() as db:
        run = whole_run(db)
        db.rollback()
    expected = ("failed", "database_error",
                "import_run_lock_timeout: Database error (OperationalError)")
    assert (run["status"], run["error_category"], run["error_summary"]) == expected
    assert (report.status, report.error_category, report.error_summary) == expected
    assert report.transition == FAILED and run["completed_at"] is not None

    show("D", client.attempts[0], script, client,
         f"waited={waited:.4f} lock_timeout={lock_timeout} sqlstate={sqlstate_of(error)} "
         f"orig={type(error.orig).__name__}", row, run)


def test_ht14_e_the_run_is_ended_while_the_heartbeat_waits(
        pg16, registry, serve, make, backoffs) -> None:  # noqa: F811
    report, script, client, server, _ = run_failing(
        pg16, registry, serve, make, EndedRunServer, BUDGETS)
    row = assert_heartbeat_error_came_first(pg16, script, client, server, backoffs)

    # The heartbeat went on only after the commit, and found the ended run.
    assert script.still_blocked_at < script.released_at < script.beat.ended
    assert type(script.beat.error) is LL2ImportRunNotRunningError
    assert script.during.requests == script.before.requests     # still in flight
    assert result_of(row) == (
        "completed", 200, "read_error", "internal_error", "import_run_not_running")

    # The run: every column and the row version as the other session left it.
    with pg16() as db:
        run = whole_run(db)
        db.rollback()
    assert run == script.ended_run
    assert (run["status"], run["error_category"], run["error_summary"]) == (
        "failed", "interrupted", "ended by another session")
    assert run["row_version"] not in (script.before.xmin, script.previous.xmin)
    assert run["heartbeat_at"] == script.previous.heartbeat_at
    # The importer reports it and starts no transition of its own.
    assert script.guard_steps == [] and report.transition == NOT_RUNNING
    assert (report.status, report.error_category, report.stored_run_status) == (
        "failed", "internal_error", "failed")
    assert report.error_summary.startswith("import_run_not_running: ")

    show("E", client.attempts[0], script, client,
         f"error={type(script.beat.error).__name__} report={report.error_category}", row, run)


def show(name, attempt, script, client, detail, row, run) -> None:
    """The evidence, for the test report (pytest -rP)."""
    at = {label: f"{moment - attempt.started_at:.4f}" for label, moment in (
        ("last_read", script.last_read_at), ("heartbeat_started", script.beat.started),
        ("seen_blocked", script.blocked_at), ("intervention", attempt.intervention.at),
        ("still_blocked", script.still_blocked_at), ("lock_released", script.released_at),
        ("heartbeat_failed", script.beat.ended), ("classified", client.verdicts[0][1]))}
    print(f"{name} {at} waiter={script.waiter} holder={script.holder} {detail}")
    print(f"{name} xmin={script.before.xmin}->{script.previous.xmin}->{run['row_version']} "
          f"request={result_of(row)} retry={row['retry_reason']} | run={run['status']} "
          f"{run['error_category']} {run['error_summary']!r}")
