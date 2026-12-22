"""WP1 of phase 3.5.3: run lock, run clock and committed heartbeats, on
real PostgreSQL (TEST_DATABASE_URL).

Proofs of docs/phase-3-5-3-implementation-design.md, section 1.1:

* PG-L15 / PG-L15n: the run lock is ``FOR NO KEY UPDATE`` (W1);
* PG-L2, PG-H12: writers of one run stay serialised (W1);
* PG-K1, PG-K5, PG-K6: run timestamps from the database clock (W2);
* PG-H7, PG-H8, PG-H13: the XID sentinel of ``commit_heartbeat`` (W4).

Every session is a separate connection. A session is proven to wait for
a lock through ``pg_stat_activity``; "does not wait" is proven with
``SET LOCAL lock_timeout`` plus a negative control that must fail with
``LockNotAvailable`` (SQLSTATE 55P03).
"""

import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models.ingestion import ImportRun
from app.schemas.ingestion import (
    ExternalDataSourceCreate,
    ImportRunCompletion,
    ImportRunCreate,
    ImportRunFailure,
    PayloadRegistration,
)
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ExternalRecordService,
    HeartbeatBoundaryError,
    ImportRunService,
    _lock_import_run,
    commit_heartbeat,
)
from ingestion_support import db_clock, pg  # noqa: F401  (fixture)

LOCK_WAIT_TIMEOUT = 10.0
LOCK_NOT_AVAILABLE = "55P03"
# A fixed application time far from the database clock: a value that
# must never end up in a run timestamp.
FAKE_NOW = datetime(2001, 1, 1, tzinfo=timezone.utc)

RUN_ROW = "SELECT id FROM import_runs WHERE id = :id"


@pytest.fixture
def source_id(pg) -> int:  # noqa: F811
    with pg() as db, db.begin():
        return ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key="source_a", name="Source A"),
            account_scope_key="test_scope",
        ).id


def _new_run(pg, *, start: bool = True) -> int:  # noqa: F811
    with pg() as db, db.begin():
        run_id = ImportRunService(db).create_import_run(
            "source_a", ImportRunCreate(trigger_type="manual")
        ).id
    if start:
        with pg() as db, db.begin():
            ImportRunService(db).start_import_run(run_id)
    return run_id


@pytest.fixture
def running_run(pg, source_id) -> int:  # noqa: F811
    return _new_run(pg)


def _run(pg, run_id: int) -> ImportRun:  # noqa: F811
    with pg() as db:
        run = db.get(ImportRun, run_id)
        db.expunge(run)
        return run


def _xid(db: Session):
    return db.execute(text("SELECT pg_current_xact_id_if_assigned()")).scalar()


def _try_row_lock(pg, run_id: int, mode: str) -> str | None:  # noqa: F811
    """In a new session and transaction with ``lock_timeout = 2s``, take
    ``mode`` on the run row. Returns ``None`` when the row was locked,
    else the SQLSTATE of the failure. The transaction is rolled back."""
    with pg() as db:
        try:
            db.execute(text("SET LOCAL lock_timeout = '2s'"))
            locked = db.execute(text(f"{RUN_ROW} {mode}"), {"id": run_id}).scalar()
            assert locked == run_id
            return None
        except OperationalError as exc:
            return getattr(exc.orig, "sqlstate", None)
        finally:
            db.rollback()


def _backend_pid(db: Session) -> int:
    return db.execute(text("SELECT pg_backend_pid()")).scalar_one()


def _in_thread(pg, work: Callable[[Session], object], pids: list[int]):  # noqa: F811
    """Run ``work(db)`` in its own session and transaction; commit."""
    def target():
        with pg() as db:
            db.execute(text("SET lock_timeout = '15s'"))
            pids.append(_backend_pid(db))
            result = work(db)
            db.commit()
            return result
    return target


def _wait_for_pid(pids: list[int]) -> int:
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    while not pids:
        if time.monotonic() > deadline:
            pytest.fail("background session did not start")
        time.sleep(0.01)
    return pids[0]


def _wait_until_blocked(pg, pid: int, future: Future) -> None:  # noqa: F811
    """Wait until backend ``pid`` waits for a lock (fails if it finished)."""
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    with pg() as monitor:
        while time.monotonic() < deadline:
            if future.done():
                future.result()  # surface an exception
                pytest.fail("the concurrent call did not wait for the run lock")
            waiting = monitor.execute(
                text(
                    "SELECT wait_event_type = 'Lock' FROM pg_stat_activity "
                    "WHERE pid = :pid"
                ),
                {"pid": pid},
            ).scalar()
            monitor.rollback()
            if waiting:
                return
            time.sleep(0.02)
    pytest.fail("timed out waiting for the concurrent call to block")


# --- W1: the lock mode (PG-L15, PG-L15n) -------------------------------------


def test_pg_l15_run_lock_is_for_no_key_update(pg, running_run) -> None:
    """PG-L15: while A holds the lock of ``_lock_import_run``, ``FOR KEY
    SHARE`` (the lock of a foreign-key check) succeeds and ``FOR SHARE``
    fails. Only ``FOR NO KEY UPDATE`` conflicts with the second and not
    with the first."""
    with pg() as a:
        _lock_import_run(a, running_run)  # open transaction, not committed

        assert _try_row_lock(pg, running_run, "FOR KEY SHARE") is None
        assert a.in_transaction()  # A still holds its lock
        assert _try_row_lock(pg, running_run, "FOR SHARE") == LOCK_NOT_AVAILABLE
        a.rollback()

    # Without a holder both succeed (the failure above came from A).
    assert _try_row_lock(pg, running_run, "FOR SHARE") is None


def test_pg_l15n_negative_control_detects_for_update(pg, running_run) -> None:
    """PG-L15n: with A holding a raw ``FOR UPDATE`` the same ``FOR KEY
    SHARE`` fails, so PG-L15 can tell the two lock modes apart."""
    with pg() as a:
        a.execute(text(f"{RUN_ROW} FOR UPDATE"), {"id": running_run})
        assert _try_row_lock(pg, running_run, "FOR KEY SHARE") == LOCK_NOT_AVAILABLE
        a.rollback()


# --- W1: writers of one run stay serialised (PG-L2, PG-H12) -------------------


def test_pg_l2_two_writers_of_one_run_are_serialised(pg, running_run) -> None:
    """PG-L2: two sessions that both take ``_lock_import_run`` (through
    ``register_failed_record``): the second waits until the first
    commits; no update is lost."""
    pids: list[int] = []
    with ThreadPoolExecutor(max_workers=1) as pool, pg() as a:
        ImportRunService(a).register_failed_record(running_run, reason="a")
        future = pool.submit(
            _in_thread(
                pg,
                lambda db: ImportRunService(db)
                .register_failed_record(running_run, reason="b")
                .records_failed,
                pids,
            )
        )
        _wait_until_blocked(pg, _wait_for_pid(pids), future)
        a.commit()
        assert future.result(timeout=LOCK_WAIT_TIMEOUT) == 2

    run = _run(pg, running_run)
    assert (run.records_received, run.records_failed) == (2, 2)


def test_pg_h12_heartbeat_waits_for_a_for_no_key_update_holder(pg, running_run) -> None:
    """PG-H12: a heartbeat waits for another session that holds the run
    row ``FOR NO KEY UPDATE`` (raw SQL), and is written after it."""
    before = _run(pg, running_run).heartbeat_at
    pids: list[int] = []
    with ThreadPoolExecutor(max_workers=1) as pool, pg() as a:
        a.execute(text(f"{RUN_ROW} FOR NO KEY UPDATE"), {"id": running_run})
        future = pool.submit(
            _in_thread(
                pg,
                lambda db: ImportRunService(db)
                .heartbeat_import_run(running_run)
                .heartbeat_at,
                pids,
            )
        )
        _wait_until_blocked(pg, _wait_for_pid(pids), future)
        released = a.execute(text("SELECT clock_timestamp()")).scalar_one()
        a.commit()
        written = future.result(timeout=LOCK_WAIT_TIMEOUT)

    assert written > released > before
    assert _run(pg, running_run).heartbeat_at == written


# --- W2: the database clock (PG-K1, PG-K5, PG-K6) ----------------------------


def test_pg_k1_heartbeat_comes_from_clock_timestamp(pg, running_run) -> None:
    """PG-K1: ``heartbeat_at`` lies between two ``clock_timestamp()``
    reads of the same transaction, not at the value the caller passed."""
    with pg() as db:
        first = db.execute(text("SELECT clock_timestamp()")).scalar_one()
        heartbeat = (
            ImportRunService(db)
            .heartbeat_import_run(running_run, now=FAKE_NOW)
            .heartbeat_at
        )
        last = db.execute(text("SELECT clock_timestamp()")).scalar_one()
        db.commit()
    assert first <= heartbeat <= last
    assert heartbeat != FAKE_NOW
    assert _run(pg, running_run).heartbeat_at == heartbeat


def test_pg_k5_heartbeat_never_goes_back_after_a_clock_step(pg, source_id) -> None:
    """PG-K5: a run whose heartbeat is later than ``clock_timestamp()``
    (as after a database clock step back; raw INSERT, inserts are not
    guarded): a heartbeat raises nothing and leaves it unchanged."""
    with pg() as db, db.begin():
        run_id = db.execute(
            text(
                "INSERT INTO import_runs (external_data_source_id, attempt, "
                "status, trigger_type, started_at, heartbeat_at) VALUES "
                "(:source, 1, 'running', 'manual', "
                "clock_timestamp() - interval '1 hour', "
                "clock_timestamp() + interval '1 hour') RETURNING id"
            ),
            {"source": source_id},
        ).scalar_one()
    ahead = _run(pg, run_id).heartbeat_at

    with pg() as db, db.begin():
        ImportRunService(db).heartbeat_import_run(run_id)
    with pg() as db, db.begin():
        ImportRunService(db).register_failed_record(run_id, reason="x")

    run = _run(pg, run_id)
    assert run.heartbeat_at == ahead
    assert run.records_failed == 1


def test_pg_k6_run_constraints_hold_without_an_injected_clock(pg, source_id) -> None:
    """PG-K6: start, complete and fail through the services, without an
    injected clock: ``ck_import_runs_heartbeat`` and
    ``ck_import_runs_period`` hold, every timestamp from the database
    clock; an injected ``now`` changes nothing."""
    before = db_clock(pg)
    completed = _new_run(pg)
    with pg() as db, db.begin():
        ImportRunService(db).heartbeat_import_run(completed)
    with pg() as db, db.begin():
        ImportRunService(db).complete_import_run(completed, now=FAKE_NOW)
    failed = _new_run(pg)
    with pg() as db, db.begin():
        ImportRunService(db).fail_import_run(
            failed,
            ImportRunFailure(error_category="network", error_summary="lost"),
            now=FAKE_NOW,
        )
    after = db_clock(pg)

    for run_id, status in ((completed, "completed"), (failed, "failed")):
        run = _run(pg, run_id)
        assert run.status == status
        assert before <= run.started_at <= run.heartbeat_at <= run.completed_at <= after


def test_pg_k6_completion_never_precedes_a_heartbeat_ahead_of_the_clock(
    pg, source_id
) -> None:
    """PG-K6, monotone rule: ``completed_at = max(clock, started_at,
    heartbeat_at)``, so a heartbeat ahead of the database clock cannot
    violate ``ck_import_runs_period`` or make completion fail."""
    for finish in ("complete", "fail"):
        with pg() as db, db.begin():
            run_id = db.execute(
                text(
                    "INSERT INTO import_runs (external_data_source_id, "
                    "attempt, status, trigger_type, started_at, heartbeat_at) "
                    "VALUES (:source, 1, 'running', 'manual', "
                    "clock_timestamp() + interval '1 hour', "
                    "clock_timestamp() + interval '2 hours') RETURNING id"
                ),
                {"source": source_id},
            ).scalar_one()
        with pg() as db, db.begin():
            service = ImportRunService(db)
            if finish == "complete":
                service.complete_import_run(run_id, ImportRunCompletion())
            else:
                service.fail_import_run(
                    run_id, ImportRunFailure(error_category="network", error_summary="x")
                )
        run = _run(pg, run_id)
        assert run.completed_at == run.heartbeat_at >= run.started_at


# --- W4: the XID sentinel of commit_heartbeat (PG-H7, PG-H8, PG-H13) ---------


def _register(db: Session, run_id: int, external_id: str) -> None:
    ExternalRecordService(db).register_payload(
        run_id,
        PayloadRegistration(
            entity_type="launch", external_id=external_id, payload={"id": external_id}
        ),
    )


def test_pg_h7_commit_heartbeat_refuses_unsafe_boundaries(pg, running_run) -> None:
    """PG-H7: refused after a data write and after ``_lock_import_run``
    without a write (nothing committed); allowed in a read-only
    transaction and in a new transaction after a commit or rollback."""
    initial = _run(pg, running_run)

    # After a data write through an existing service.
    with pg() as db:
        _register(db, running_run, "uncommitted")
        with pytest.raises(HeartbeatBoundaryError):
            commit_heartbeat(db, running_run)
        db.rollback()
    with pg() as db:
        ImportRunService(db).register_failed_record(running_run, reason="x")
        with pytest.raises(HeartbeatBoundaryError):
            commit_heartbeat(db, running_run)
        db.rollback()

    # After the run lock alone (a row lock, no write).
    with pg() as db:
        _lock_import_run(db, running_run)
        with pytest.raises(HeartbeatBoundaryError):
            commit_heartbeat(db, running_run)
        db.rollback()

    unchanged = _run(pg, running_run)
    assert unchanged.heartbeat_at == initial.heartbeat_at  # nothing committed
    assert (unchanged.records_received, unchanged.records_failed) == (0, 0)

    # A read-only transaction passes, and the heartbeat is committed.
    with pg() as db:
        assert db.get(ImportRun, running_run).status == "running"
        commit_heartbeat(db, running_run)
        assert not db.in_transaction()
    after_read = _run(pg, running_run).heartbeat_at
    assert after_read > initial.heartbeat_at

    # A new transaction after a commit passes.
    with pg() as db:
        _register(db, running_run, "committed")
        db.commit()
        commit_heartbeat(db, running_run)
    run = _run(pg, running_run)
    assert run.heartbeat_at > after_read
    assert run.records_received == 1


def test_pg_h8_transaction_id_assignment_in_postgresql(pg, running_run) -> None:
    """PG-H8: the PostgreSQL property the sentinel relies on. Plain reads
    assign no transaction id; a row write and a row lock (also
    ``FOR KEY SHARE``) do, also inside a savepoint; once assigned it
    stays for the transaction; a new transaction starts without one."""
    with pg() as db:
        assert _xid(db) is None
        db.execute(text("SELECT count(*) FROM import_runs")).scalar()
        assert _xid(db) is None
        db.execute(text(f"{RUN_ROW} FOR KEY SHARE"), {"id": running_run})
        assert _xid(db) is not None
        db.rollback()

        assert _xid(db) is None
        db.execute(
            text("UPDATE import_runs SET records_failed = records_failed WHERE id = :id"),
            {"id": running_run},
        )
        assert _xid(db) is not None
        db.commit()

        assert _xid(db) is None
        with db.begin_nested():
            db.execute(text(f"{RUN_ROW} FOR NO KEY UPDATE"), {"id": running_run})
        assert _xid(db) is not None  # the top-level transaction got one too
        db.rollback()

        assert _xid(db) is None
        savepoint = db.begin_nested()
        db.execute(
            text("UPDATE import_runs SET records_failed = records_failed WHERE id = :id"),
            {"id": running_run},
        )
        savepoint.rollback()
        assert _xid(db) is not None  # stays assigned after ROLLBACK TO SAVEPOINT
        db.rollback()


def test_pg_h13_refusal_after_a_rolled_back_savepoint_write(pg, running_run) -> None:
    """PG-H13: conservative refusal. After a write through an existing
    service inside a savepoint that was rolled back, the transaction holds
    no write and no lock, but the sentinel still refuses."""
    initial = _run(pg, running_run)
    with pg() as db:
        savepoint = db.begin_nested()
        _register(db, running_run, "rolled-back")
        savepoint.rollback()
        with pytest.raises(HeartbeatBoundaryError):
            commit_heartbeat(db, running_run)
        db.rollback()

    run = _run(pg, running_run)
    assert run.heartbeat_at == initial.heartbeat_at
    assert run.records_received == 0
    with pg() as db:
        assert db.scalar(select(ImportRun.id).where(ImportRun.id == running_run))


def test_commit_heartbeat_refuses_a_run_that_is_not_running(pg, source_id) -> None:
    """The heartbeat itself still refuses a run that is no longer
    ``running`` (existing ``ServiceConflictError``), committing nothing."""
    from app.services.errors import ServiceConflictError

    run_id = _new_run(pg, start=False)
    with pg() as db:
        with pytest.raises(ServiceConflictError):
            commit_heartbeat(db, run_id)
        db.rollback()
    assert _run(pg, run_id).heartbeat_at is None
