"""Run locks under concurrency, on real PostgreSQL (TEST_DATABASE_URL).

Several sessions (connections) work on the same import run at once. A
background thread is checked to be really waiting for the row lock (via
pg_stat_activity) before the holder commits, so the interleavings are
deterministic rather than timing-based.
"""

import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.models.ingestion import ExternalRecordObservation, ImportRun
from app.schemas.ingestion import (
    ExternalDataSourceCreate,
    ImportRunCreate,
    ImportRunFailure,
    PayloadRegistration,
)
from app.services.errors import ServiceConflictError, ServiceValidationError
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ExternalRecordService,
    ImportRunService,
    RecordOutcome,
)
from ingestion_support import pg  # noqa: F401  (fixture)

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
LOCK_WAIT_TIMEOUT = 10.0


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


@pytest.fixture
def running_run(pg) -> int:
    with pg() as db, db.begin():
        ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key="source_a", name="Source A")
        )
        run = ImportRunService(db).create_import_run(
            "source_a", ImportRunCreate(trigger_type="manual")
        )
        ImportRunService(db).start_import_run(run.id, now=T0)
        return run.id


def _registration(external_id: str, payload: dict | None = None) -> PayloadRegistration:
    return PayloadRegistration(
        entity_type="launch",
        external_id=external_id,
        payload=payload if payload is not None else {"id": external_id},
    )


def _register(db: Session, run_id: int, external_id: str, now: datetime, payload=None):
    return ExternalRecordService(db).register_payload(
        run_id, _registration(external_id, payload), now=now
    )


def _run_row(pg, run_id: int) -> dict:
    with pg() as db:
        return dict(
            db.execute(
                text(
                    "SELECT status, records_received, records_created, "
                    "records_updated, records_unchanged, records_failed, "
                    "heartbeat_at FROM import_runs WHERE id = :id"
                ),
                {"id": run_id},
            ).mappings().one()
        )


def _observations(pg) -> int:
    with pg() as db:
        return db.scalar(select(func.count()).select_from(ExternalRecordObservation))


def _backend_pid(db: Session) -> int:
    return db.execute(text("SELECT pg_backend_pid()")).scalar_one()


def _wait_until_blocked(pg, pid: int, future: Future) -> None:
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


def _in_thread(pg, work, pids: list[int]):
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


# --- The underlying problem -------------------------------------------------


def test_plain_for_update_keeps_stale_identity_map_values(pg, running_run) -> None:
    """Why populate_existing is needed: SQLAlchemy's identity map keeps
    the values of an object loaded earlier, even from a FOR UPDATE read
    that returned the newer row."""
    with pg() as a:
        loaded = a.get(ImportRun, running_run)
        assert loaded.records_received == 0

        with pg() as b, b.begin():
            _register(b, running_run, "by-b", at(1))

        plain = a.scalar(
            select(ImportRun).where(ImportRun.id == running_run).with_for_update()
        )
        assert plain is loaded and plain.records_received == 0  # stale
        refreshed = a.scalar(
            select(ImportRun)
            .where(ImportRun.id == running_run)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        assert refreshed.records_received == 1
        a.rollback()


# --- Run loaded before the lock in the same session -------------------------


def test_registration_after_preloading_the_run_counts_correctly(pg, running_run) -> None:
    with pg() as a:
        # The documented resume pattern loads the run before locking it.
        run = ImportRunService(a).get_import_run(running_run)
        assert run.records_received == 0

        # Meanwhile another transaction registers and commits.
        with pg() as b, b.begin():
            assert _register(b, running_run, "by-b", at(1)).outcome is RecordOutcome.CREATED

        result = _register(a, running_run, "by-a", at(2))
        assert result.outcome is RecordOutcome.CREATED
        assert run.records_received == 2  # refreshed, then incremented
        a.commit()

    row = _run_row(pg, running_run)
    assert (row["records_received"], row["records_created"]) == (2, 2)
    assert row["heartbeat_at"] == at(2)
    assert _observations(pg) == 2


def test_counter_changed_by_another_transaction_is_seen_by_status_checks(
    pg, running_run
) -> None:
    with pg() as a:
        run = ImportRunService(a).get_import_run(running_run)
        assert run.records_failed == 0

        with pg() as b, b.begin():
            ImportRunService(b).register_failed_record(running_run, now=at(1))

        # With a stale records_failed (0) this would wrongly succeed.
        with pytest.raises(ServiceValidationError, match="failed records"):
            ImportRunService(a).complete_import_run(running_run, now=at(2))
        assert run.records_failed == 1
        a.rollback()

    row = _run_row(pg, running_run)
    assert row["status"] == "running"
    assert (row["records_received"], row["records_failed"]) == (1, 1)


def test_heartbeat_after_preloading_does_not_undo_newer_progress(pg, running_run) -> None:
    with pg() as a:
        # Keep a reference: the identity map holds objects weakly, and the
        # stale object must still be there when the lock is taken.
        run = ImportRunService(a).get_import_run(running_run)
        assert run.heartbeat_at == T0
        with pg() as b, b.begin():
            _register(b, running_run, "by-b", at(10))
        ImportRunService(a).heartbeat_import_run(running_run, now=at(5))
        assert run.heartbeat_at == at(10)
        a.commit()
    row = _run_row(pg, running_run)
    assert row["heartbeat_at"] == at(10)
    assert row["records_received"] == 1


# --- Two registrations at the same time -------------------------------------


def test_two_concurrent_registrations_in_one_run(pg, running_run) -> None:
    pids: list[int] = []
    with ThreadPoolExecutor(max_workers=1) as pool, pg() as a:
        _register(a, running_run, "first", at(1))  # holds the run lock

        future = pool.submit(
            _in_thread(pg, lambda db: _register(db, running_run, "second", at(2)).outcome, pids)
        )
        _wait_until_blocked(pg, _wait_for_pid(pids), future)
        a.commit()
        assert future.result(timeout=LOCK_WAIT_TIMEOUT) is RecordOutcome.CREATED

    row = _run_row(pg, running_run)
    assert (row["records_received"], row["records_created"]) == (2, 2)
    assert row["records_updated"] == row["records_unchanged"] == row["records_failed"] == 0
    assert row["heartbeat_at"] == at(2)
    assert _observations(pg) == 2


def test_the_same_payload_registered_concurrently_is_stored_once(pg, running_run) -> None:
    pids: list[int] = []
    with ThreadPoolExecutor(max_workers=1) as pool, pg() as a:
        _register(a, running_run, "same", at(1), {"v": 1})

        future = pool.submit(
            _in_thread(
                pg,
                lambda db: _register(db, running_run, "same", at(2), {"v": 1}).outcome,
                pids,
            )
        )
        _wait_until_blocked(pg, _wait_for_pid(pids), future)
        a.commit()
        assert future.result(timeout=LOCK_WAIT_TIMEOUT) is RecordOutcome.DUPLICATE

    row = _run_row(pg, running_run)
    assert (row["records_received"], row["records_created"]) == (1, 1)
    assert _observations(pg) == 1


def test_many_parallel_registrations_keep_exact_counts(pg, running_run) -> None:
    workers = 6
    per_worker = 5

    def work(worker: int) -> None:
        for index in range(per_worker):
            with pg() as db, db.begin():
                db.execute(text("SET LOCAL lock_timeout = '15s'"))
                _register(db, running_run, f"w{worker}-{index}", at(1 + index))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in [pool.submit(work, w) for w in range(workers)]:
            future.result(timeout=60)

    row = _run_row(pg, running_run)
    total = workers * per_worker
    assert (row["records_received"], row["records_created"]) == (total, total)
    assert _observations(pg) == total


# --- Status change racing with a registration -------------------------------


def test_registration_waiting_for_a_failing_run_is_refused(pg, running_run) -> None:
    pids: list[int] = []
    with ThreadPoolExecutor(max_workers=1) as pool, pg() as a:
        ImportRunService(a).fail_import_run(
            running_run,
            ImportRunFailure(error_category="network", error_summary="lost"),
            now=at(1),
        )  # holds the run lock, not yet committed

        future = pool.submit(
            _in_thread(pg, lambda db: _register(db, running_run, "late", at(2)), pids)
        )
        _wait_until_blocked(pg, _wait_for_pid(pids), future)
        a.commit()
        with pytest.raises(ServiceConflictError, match="not running"):
            future.result(timeout=LOCK_WAIT_TIMEOUT)

    row = _run_row(pg, running_run)
    assert (row["status"], row["records_received"]) == ("failed", 0)
    assert _observations(pg) == 0


def test_registration_with_a_preloaded_running_run_is_refused_after_failure(
    pg, running_run
) -> None:
    with pg() as worker:
        run = ImportRunService(worker).get_import_run(running_run)
        assert run.status == "running"  # stale after the next step

        with pg() as operator, operator.begin():
            ImportRunService(operator).fail_import_run(
                running_run,
                ImportRunFailure(error_category="interrupted", error_summary="stop"),
                now=at(1),
            )

        with pytest.raises(ServiceConflictError, match="not running"):
            _register(worker, running_run, "late", at(2))
        assert run.status == "failed"
        worker.rollback()

    assert _observations(pg) == 0


def test_stale_handling_skips_a_run_that_is_registering(pg, running_run) -> None:
    with pg() as a:
        # Registration in progress: the committed heartbeat is still T0.
        _register(a, running_run, "busy", at(90))
        with pg() as operator, operator.begin():
            failed = ImportRunService(operator).fail_stale_import_runs(
                timedelta(minutes=30), now=at(100)
            )
            assert failed == []  # locked row skipped
        a.commit()

    row = _run_row(pg, running_run)
    assert (row["status"], row["records_received"]) == ("running", 1)
