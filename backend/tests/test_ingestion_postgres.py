"""Ingestion foundation (phase 3.4.2): PostgreSQL integration tests.

Only run against the isolated database in ``TEST_DATABASE_URL`` (see
tests/ingestion_support.py); skipped without it.
"""

import logging
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, inspect, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError, InvalidRequestError

from app.ingestion.registry import AdapterRegistry, SourceAdapterSpec
from app.ingestion.requests.recovery import StaleRunRecovery
from app.models.ingestion import (
    ExternalDataSource,
    ExternalRecord,
    ExternalRecordObservation,
    ExternalRecordPayload,
    ImmutableIngestionDataError,
    ImportRun,
)
from app.models.source import Source
from app.schemas.ingestion import (
    ExternalDataSourceCreate,
    ImportRunCompletion,
    ImportRunCreate,
    ImportRunFailure,
    PayloadRegistration,
)
from app.services.errors import (
    ServiceConflictError,
    ServiceNotFoundError,
    ServiceValidationError,
)
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ExternalRecordService,
    ImportRunService,
    RecordOutcome,
    compute_payload_hash,
)
from ingestion_support import db_clock, insert_running_run, pg  # noqa: F401  (fixture)


T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


class SpaceTrackTestConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page_size: int = 100
    request_interval_seconds: float = 2.0


class SpaceTrackTestParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    epoch_from: str | None = None


def _registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    registry.register(
        SourceAdapterSpec(
            key="spacetrack",
            entity_types=frozenset({"gp", "satcat"}),
            configuration_model=SpaceTrackTestConfig,
            parameters_model=SpaceTrackTestParameters,
        )
    )
    return registry


REGISTRY = _registry()


# --- helpers ----------------------------------------------------------------


def _create_source(pg, key: str = "source_a", *, is_active: bool = True) -> int:
    with pg() as db, db.begin():
        return ExternalDataSourceService(db, REGISTRY).create_data_source(
            ExternalDataSourceCreate(
                key=key,
                name=key.replace("_", " ").title(),
                base_url="https://example.org/api",
                is_active=is_active,
            ),
            account_scope_key="test_scope",
        ).id


def _create_run(
    pg,
    key: str = "source_a",
    *,
    start: bool = True,
    run_key: str | None = None,
    trigger_type: str = "manual",
    started_at: datetime = T0,
) -> int:
    with pg() as db, db.begin():
        run_id = ImportRunService(db, REGISTRY).create_import_run(
            key, ImportRunCreate(trigger_type=trigger_type, run_key=run_key)
        ).id
    if start:
        with pg() as db, db.begin():
            ImportRunService(db, REGISTRY).start_import_run(run_id, now=started_at)
    return run_id


def _register(
    pg,
    run_id: int,
    payload: dict,
    *,
    now: datetime,
    external_id: str = "rec-1",
    entity_type: str = "launch",
    subject: str | None = None,
    effective: datetime | None = None,
    updated: datetime | None = None,
):
    with pg() as db, db.begin():
        result = ExternalRecordService(db, REGISTRY).register_payload(
            run_id,
            PayloadRegistration(
                entity_type=entity_type,
                external_id=external_id,
                subject_external_id=subject,
                payload=payload,
                source_effective_at=effective,
                source_updated_at=updated,
            ),
            now=now,
        )
        return (
            result.outcome,
            result.external_record.id,
            result.payload.id,
            result.observation.id,
            result.is_current,
        )


def _complete(pg, run_id: int, now: datetime, **values) -> None:
    with pg() as db, db.begin():
        ImportRunService(db, REGISTRY).complete_import_run(
            run_id, ImportRunCompletion(**values) if values else None, now=now
        )


def _fail(pg, run_id: int, now: datetime, category: str = "network") -> None:
    with pg() as db, db.begin():
        ImportRunService(db, REGISTRY).fail_import_run(
            run_id,
            ImportRunFailure(error_category=category, error_summary="boom"),
            now=now,
        )


def _run(pg, run_id: int) -> ImportRun:
    with pg() as db:
        run = db.get(ImportRun, run_id)
        db.expunge(run)
        return run


def _count(pg, model) -> int:
    with pg() as db:
        return db.scalar(select(func.count()).select_from(model))


def _current_payload(pg, record_id: int) -> dict:
    with pg() as db:
        return ExternalRecordService(db).get_current_observation(
            record_id
        ).payload.payload


def _assert_counts_balanced(run: ImportRun) -> None:
    assert (
        run.records_created + run.records_updated
        + run.records_unchanged + run.records_failed
        == run.records_received
    )


# --- ExternalDataSource -----------------------------------------------------


def test_create_data_source(pg) -> None:
    source_id = _create_source(pg)

    with pg() as db:
        source = db.get(ExternalDataSource, source_id)
        assert source.key == "source_a"
        assert source.is_active is True
        assert source.configuration is None
        assert source.created_at.tzinfo is not None


def test_data_source_key_is_unique(pg) -> None:
    _create_source(pg)
    with pg() as db, db.begin():
        with pytest.raises(ServiceConflictError):
            ExternalDataSourceService(db).create_data_source(
                ExternalDataSourceCreate(key="source_a", name="Other"),
                account_scope_key="test_scope",
            )
    with pg() as db:
        db.add(ExternalDataSource(key="source_a", name="Duplicate"))
        with pytest.raises(IntegrityError):
            db.flush()


@pytest.mark.parametrize("key", ["Space", " space", "space track", ""])
def test_database_rejects_unnormalized_keys(pg, key: str) -> None:
    with pg() as db:
        db.add(ExternalDataSource(key=key, name="N"))
        with pytest.raises(IntegrityError):
            db.flush()


def test_lookup_by_key_and_inactive_source(pg) -> None:
    source_id = _create_source(pg)
    _create_source(pg, "inactive_source", is_active=False)

    with pg() as db, db.begin():
        service = ExternalDataSourceService(db)
        assert service.get_by_key("source_a").id == source_id
        with pytest.raises(ServiceNotFoundError):
            service.get_by_key("unknown")
        with pytest.raises(ServiceNotFoundError):
            service.get_by_key("Space Track")
        with pytest.raises(ServiceConflictError):
            service.get_active_by_key("inactive_source")
        with pytest.raises(ServiceConflictError):
            ImportRunService(db).create_import_run(
                "inactive_source", ImportRunCreate(trigger_type="manual")
            )


def test_configuration_requires_a_typed_adapter_model(pg) -> None:
    with pg() as db, db.begin():
        with pytest.raises(ServiceValidationError, match="no typed configuration"):
            ExternalDataSourceService(db, REGISTRY).create_data_source(
                ExternalDataSourceCreate(
                    key="no_adapter", name="N", configuration={"page_size": 5}
                ),
                account_scope_key="test_scope",
            )

    with pg() as db, db.begin():
        source = ExternalDataSourceService(db, REGISTRY).create_data_source(
            ExternalDataSourceCreate(
                key="spacetrack", name="Space-Track", configuration={"page_size": 5}
            ),
            account_scope_key="spacetrack",
        )
        source_id = source.id
    with pg() as db:
        assert db.get(ExternalDataSource, source_id).configuration == {
            "page_size": 5,
            "request_interval_seconds": 2.0,
        }


@pytest.mark.parametrize(
    "configuration",
    [{"page_size": "S3cr3tValue42"}, {"unknown": "S3cr3tValue42"}],
)
def test_invalid_typed_configuration_does_not_echo_input(pg, configuration) -> None:
    with pg() as db, db.begin():
        with pytest.raises(ServiceValidationError) as exc_info:
            ExternalDataSourceService(db, REGISTRY).create_data_source(
                ExternalDataSourceCreate(
                    key="spacetrack", name="N", configuration=configuration
                ),
                account_scope_key="spacetrack",
            )
    assert "S3cr3tValue42" not in str(exc_info.value)
    assert "configuration" in str(exc_info.value)


# --- Import run lifecycle ---------------------------------------------------


def test_create_start_and_complete(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg, start=False)
    run = _run(pg, run_id)
    assert (run.status, run.attempt, run.retry_of_import_run_id) == ("pending", 1, None)
    assert run.started_at is None and run.heartbeat_at is None

    before = db_clock(pg)
    with pg() as db, db.begin():
        ImportRunService(db).start_import_run(run_id, now=T0)
    after = db_clock(pg)
    run = _run(pg, run_id)
    assert run.status == "running"
    # Database clock, one value for both; the injected now is ignored.
    assert before <= run.started_at <= after
    assert run.heartbeat_at == run.started_at

    _register(pg, run_id, {"v": 1}, now=at(1))
    before = db_clock(pg)
    _complete(pg, run_id, at(2))
    after = db_clock(pg)
    run = _run(pg, run_id)
    assert run.status == "completed"
    assert before <= run.completed_at <= after
    assert (run.records_received, run.records_created) == (1, 1)
    _assert_counts_balanced(run)


def test_typed_parameters(pg) -> None:
    with pg() as db, db.begin():
        ExternalDataSourceService(db, REGISTRY).create_data_source(
            ExternalDataSourceCreate(key="spacetrack", name="Space-Track"),
            account_scope_key="spacetrack",
        )
    with pg() as db, db.begin():
        run = ImportRunService(db, REGISTRY).create_import_run(
            "spacetrack",
            ImportRunCreate(
                trigger_type="historical", parameters={"epoch_from": "2020-01-01"}
            ),
        )
        assert run.parameters == {"epoch_from": "2020-01-01"}
        with pytest.raises(ServiceValidationError):
            ImportRunService(db, REGISTRY).create_import_run(
                "spacetrack",
                ImportRunCreate(trigger_type="manual", parameters={"other": 1}),
            )


def test_completion_with_warnings_and_failed_records(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _register(pg, run_id, {"v": 1}, now=at(1))
    with pg() as db, db.begin():
        ImportRunService(db).register_failed_record(
            run_id, reason="unparseable line 7", now=at(2)
        )
    with pg() as db, db.begin():
        with pytest.raises(ServiceValidationError):
            ImportRunService(db).complete_import_run(run_id, now=at(3))
    _complete(
        pg, run_id, at(3),
        status="completed_with_warnings",
        error_category="parse_error",
        warning_summary="1 record could not be parsed",
    )
    run = _run(pg, run_id)
    assert run.status == "completed_with_warnings"
    assert (run.records_received, run.records_failed) == (2, 1)
    # The failed record moved the heartbeat forward on the database clock.
    assert run.started_at <= run.heartbeat_at <= run.completed_at
    _assert_counts_balanced(run)


def test_failed_import_stays_visible_and_redacted(pg, caplog) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _register(pg, run_id, {"v": 1}, now=at(1))

    caplog.set_level(logging.INFO, logger="app.ingestion")
    before = db_clock(pg)
    with pg() as db, db.begin():
        ImportRunService(db).fail_import_run(
            run_id,
            ImportRunFailure(
                error_category="authentication",
                error_summary=(
                    'login failed: {"identity": "alice", "password": "hunter2"} '
                    "Authorization: Token abcdef123456"
                ),
            ),
            now=at(2),
        )
    after = db_clock(pg)

    run = _run(pg, run_id)
    assert run.status == "failed"
    assert before <= run.completed_at <= after
    for secret in ("hunter2", "alice", "abcdef123456"):
        assert secret not in run.error_summary
        assert secret not in caplog.text
    assert f"import_run_id={run_id}" in caplog.text
    assert "error_category=authentication" in caplog.text
    assert run.records_created == 1


@pytest.mark.parametrize(
    ("setup", "action"),
    [
        ("pending", "complete"),
        ("pending", "resume"),
        ("running", "start"),
        ("completed", "start"),
        ("completed", "complete"),
        ("completed", "fail"),
        ("completed", "resume"),
        ("failed", "start"),
        ("failed", "complete"),
        ("failed", "fail"),
        ("failed", "resume"),
        ("failed", "heartbeat"),
    ],
)
def test_invalid_status_transitions(pg, setup: str, action: str) -> None:
    _create_source(pg)
    run_id = _create_run(pg, start=setup != "pending")
    if setup == "completed":
        _complete(pg, run_id, at(1))
    elif setup == "failed":
        _fail(pg, run_id, at(1))

    with pg() as db, db.begin():
        service = ImportRunService(db)
        with pytest.raises(ServiceConflictError):
            {
                "start": lambda: service.start_import_run(run_id, now=at(5)),
                "complete": lambda: service.complete_import_run(run_id, now=at(5)),
                "fail": lambda: service.fail_import_run(
                    run_id,
                    ImportRunFailure(error_category="network", error_summary="x"),
                    now=at(5),
                ),
                "resume": lambda: service.resume_import_run(run_id, now=at(5)),
                "heartbeat": lambda: service.heartbeat_import_run(run_id, now=at(5)),
            }[action]()
    assert _run(pg, run_id).status == setup


def test_payloads_only_accepted_while_running(pg) -> None:
    _create_source(pg)
    pending = _create_run(pg, start=False)
    done = _create_run(pg)
    _complete(pg, done, at(1))

    for run_id in (pending, done):
        with pytest.raises(ServiceConflictError):
            _register(pg, run_id, {"v": 1}, now=at(2))
    assert _count(pg, ExternalRecordObservation) == 0


def test_retrieved_at_is_set_by_the_service(pg) -> None:
    """PG-K7 (D27, decision 96): ``retrieved_at`` is the caller's
    provenance time and is not compared with ``started_at`` (database
    clock), so a registration whose ``now`` lies before the run start is
    accepted and stored as given."""
    _create_source(pg)
    run_id = _create_run(pg)
    started_at = _run(pg, run_id).started_at
    assert at(5) < started_at  # the fixed test clock lies before the start

    _, _, _, observation_id, _ = _register(pg, run_id, {"v": 1}, now=at(5))
    with pg() as db:
        assert db.get(ExternalRecordObservation, observation_id).retrieved_at == at(5)

    # Without an explicit clock the service uses the current time.
    before = datetime.now(timezone.utc)
    with pg() as db, db.begin():
        result = ExternalRecordService(db).register_payload(
            run_id,
            PayloadRegistration(entity_type="launch", external_id="x", payload={}),
        )
        assert before <= result.observation.retrieved_at <= datetime.now(timezone.utc)

    # The other checks are unchanged: a run that is not running is refused.
    _complete(pg, run_id, at(6))
    with pytest.raises(ServiceConflictError):
        _register(pg, run_id, {"v": 2}, now=at(5))


# --- Database guards on import runs -----------------------------------------


@pytest.mark.parametrize(
    "values",
    [
        {"status": "bogus"},
        {"trigger_type": "cron"},
        {"records_received": -1},
        {"records_created": 1},
        {"error_category": "oops"},
        {"run_key": " padded "},
        {"attempt": 2},  # attempt > 1 without retry_of
        {"status": "running"},  # running without started_at
        {"status": "failed", "completed_at": T0},  # failed without error
        {"heartbeat_at": T0},  # heartbeat without start
    ],
)
def test_database_rejects_invalid_import_runs(pg, values) -> None:
    source_id = _create_source(pg)
    with pg() as db:
        fields = {
            "external_data_source_id": source_id,
            "trigger_type": "manual",
        } | values
        db.add(ImportRun(**fields))
        with pytest.raises(IntegrityError):
            db.flush()


@pytest.mark.parametrize(
    "statement",
    [
        # finished runs are immutable
        "UPDATE import_runs SET error_summary = 'changed' WHERE id = :done",
        "UPDATE import_runs SET status = 'running', completed_at = NULL "
        "WHERE id = :done",
        # forbidden transition, even when the row checks would pass
        "UPDATE import_runs SET status = 'pending', started_at = NULL, "
        "heartbeat_at = NULL WHERE id = :running",
        # counts never decrease
        "UPDATE import_runs SET records_received = 0, records_created = 0 "
        "WHERE id = :running",
        # identity cannot change
        "UPDATE import_runs SET run_key = 'other' WHERE id = :running",
        "UPDATE import_runs SET trigger_type = 'historical' WHERE id = :running",
        # heartbeats never go back
        "UPDATE import_runs SET heartbeat_at = started_at WHERE id = :running",
    ],
)
def test_database_trigger_guards_import_runs(pg, statement: str) -> None:
    _create_source(pg)
    done = _create_run(pg)
    _complete(pg, done, at(1))
    running = _create_run(pg, run_key="k")
    _register(pg, running, {"v": 1}, now=at(5))

    with pg() as db:
        with pytest.raises(IntegrityError, match="import run"):
            db.execute(text(statement), {"done": done, "running": running})


# --- Retry, resume, heartbeat and stale runs --------------------------------


def test_retry_of_a_failed_run(pg) -> None:
    _create_source(pg)
    first = _create_run(pg, run_key="catalog-2027-01")
    _register(pg, first, {"v": 1}, now=at(1))
    _fail(pg, first, at(2))

    # A new run with the same run_key is refused; the retry is explicit.
    with pg() as db, db.begin():
        with pytest.raises(ServiceConflictError, match="resume or retry"):
            ImportRunService(db).create_import_run(
                "source_a",
                ImportRunCreate(trigger_type="manual", run_key="catalog-2027-01"),
            )

    with pg() as db, db.begin():
        second = ImportRunService(db).retry_import_run(first).id
    retry = _run(pg, second)
    assert retry.retry_of_import_run_id == first
    assert retry.attempt == 2
    assert retry.status == "pending"
    assert retry.run_key == "catalog-2027-01"
    assert retry.trigger_type == "manual"

    original = _run(pg, first)
    assert (original.status, original.records_created) == ("failed", 1)

    # Only once per failed run; the chain continues from the latest.
    with pg() as db, db.begin():
        with pytest.raises(ServiceConflictError, match="already retried"):
            ImportRunService(db).retry_import_run(first)
    with pg() as db, db.begin():
        ImportRunService(db).start_import_run(second, now=at(3))
    _fail(pg, second, at(4))
    with pg() as db, db.begin():
        third = ImportRunService(db).retry_import_run(second)
        assert (third.attempt, third.retry_of_import_run_id) == (3, second)
        third_id = third.id
    with pg() as db:
        latest = ImportRunService(db).get_import_run_by_key(
            "source_a", "catalog-2027-01"
        )
        assert latest.id == third_id
        assert latest.retry_of.retry_of.id == first


@pytest.mark.parametrize("status", ["pending", "running", "completed"])
def test_only_failed_runs_can_be_retried(pg, status: str) -> None:
    _create_source(pg)
    run_id = _create_run(pg, start=status != "pending")
    if status == "completed":
        _complete(pg, run_id, at(1))
    with pg() as db, db.begin():
        with pytest.raises(ServiceConflictError, match="Only a failed"):
            ImportRunService(db).retry_import_run(run_id)


def test_retry_relations_are_enforced_by_the_database(pg) -> None:
    source_a = _create_source(pg)
    _create_source(pg, "source_b")
    failed_a = _create_run(pg)
    _fail(pg, failed_a, at(1))
    with pg() as db, db.begin():
        ImportRunService(db).retry_import_run(failed_a)
    source_b = _run(pg, _create_run(pg, "source_b")).external_data_source_id

    with pg() as db:  # retry pointing to a run of another source
        db.add(
            ImportRun(
                external_data_source_id=source_b,
                trigger_type="manual",
                retry_of_import_run_id=failed_a,
                attempt=2,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
    with pg() as db:  # second retry of the same run
        db.add(
            ImportRun(
                external_data_source_id=source_a,
                trigger_type="manual",
                retry_of_import_run_id=failed_a,
                attempt=2,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()


def test_resume_a_running_run_does_not_double_count(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg, run_key="resumable")
    items = [({"n": i}, f"r{i}") for i in range(3)]
    for payload, external_id in items[:2]:
        _register(pg, run_id, payload, now=at(1), external_id=external_id)

    with pg() as db, db.begin():
        service = ImportRunService(db)
        resumed = service.get_import_run_by_key("source_a", "resumable")
        assert resumed.id == run_id
        service.resume_import_run(run_id, now=at(30))

    before = db_clock(pg)
    outcomes = [
        _register(pg, run_id, payload, now=at(31), external_id=external_id)[0]
        for payload, external_id in items
    ]
    after = db_clock(pg)
    assert outcomes == [
        RecordOutcome.DUPLICATE,
        RecordOutcome.DUPLICATE,
        RecordOutcome.CREATED,
    ]
    run = _run(pg, run_id)
    assert (run.records_received, run.records_created) == (3, 3)
    assert before <= run.heartbeat_at <= after
    assert _count(pg, ExternalRecordObservation) == 3


def test_heartbeat_never_goes_back(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    with pg() as db, db.begin():
        ImportRunService(db).heartbeat_import_run(run_id, now=at(10))
    first = _run(pg, run_id).heartbeat_at
    with pg() as db, db.begin():
        ImportRunService(db).heartbeat_import_run(run_id, now=at(5))
    second = _run(pg, run_id).heartbeat_at
    assert second >= first  # database clock, only forward
    # A heartbeat ahead of the database clock (moved forward with an
    # UPDATE) is never moved back by a later heartbeat.
    with pg() as db, db.begin():
        ahead = db.execute(
            text(
                "UPDATE import_runs SET heartbeat_at = clock_timestamp() "
                "+ interval '1 hour' WHERE id = :id RETURNING heartbeat_at"
            ),
            {"id": run_id},
        ).scalar_one()
    with pg() as db, db.begin():
        ImportRunService(db).heartbeat_import_run(run_id)
    assert _run(pg, run_id).heartbeat_at == ahead


def test_stale_running_runs_are_detected_and_failed(pg) -> None:
    source_id = _create_source(pg)
    # Last sign of life two hours ago on the database clock; one record
    # registered before (raw INSERT: inserts are not guarded).
    with pg() as db, db.begin():
        stale = insert_running_run(
            db, source_id, timedelta(hours=2), run_key="crashed",
            records_received=1, records_created=1,
        )
    fresh = _create_run(pg)
    with pg() as db, db.begin():
        ImportRunService(db).heartbeat_import_run(fresh, now=at(50))
    pending = _create_run(pg, start=False)

    with pg() as db:
        found = ImportRunService(db).find_stale_import_runs(timedelta(minutes=30))
        assert [run.id for run in found] == [stale]
    assert _run(pg, stale).status == "running"  # finding is read-only

    # WP5 (D32, decision 122): recovery one run per transaction, with the
    # same stale query as the diagnostic above.
    before = db_clock(pg)
    with pg() as db:
        report = StaleRunRecovery(
            db, stale_after=timedelta(minutes=30), lock_timeout=timedelta(seconds=10),
        ).run()
    assert [run.run_id for run in report.recovered] == [stale]
    assert report.stop is None and not report.incomplete
    after = db_clock(pg)
    assert before <= _run(pg, stale).completed_at <= after

    run = _run(pg, stale)
    assert run.status == "failed"
    assert run.error_category == "interrupted"
    assert run.error_summary.startswith("No heartbeat since ")
    assert run.error_summary.endswith(
        "(stale after 1800 s); the process was presumably interrupted")
    assert run.records_created == 1
    assert _run(pg, fresh).status == "running"
    assert _run(pg, pending).status == "pending"

    # The operator starts a new attempt.
    with pg() as db, db.begin():
        retry = ImportRunService(db).retry_import_run(stale)
        assert (retry.attempt, retry.run_key) == (2, "crashed")

    with pg() as db:
        with pytest.raises(ServiceValidationError):
            ImportRunService(db).find_stale_import_runs(timedelta(0))


# --- Records, payloads and observations -------------------------------------


def test_same_payload_is_stored_once_and_observed_per_run(pg) -> None:
    _create_source(pg)
    run_ids = []
    results = []
    for day in range(3):  # an identical daily import
        run_id = _create_run(pg, started_at=at(day * 1440))
        run_ids.append(run_id)
        results.append(_register(pg, run_id, {"a": 1, "b": 2}, now=at(day * 1440 + 1)))
        _complete(pg, run_id, at(day * 1440 + 2))

    outcomes = [result[0] for result in results]
    assert outcomes == [
        RecordOutcome.CREATED,
        RecordOutcome.UNCHANGED,
        RecordOutcome.UNCHANGED,
    ]
    assert len({result[2] for result in results}) == 1  # one payload row
    assert _count(pg, ExternalRecordPayload) == 1
    assert _count(pg, ExternalRecordObservation) == 3

    with pg() as db:
        observations = ExternalRecordService(db).list_observations(results[0][1])
        assert [o.import_run_id for o in observations] == run_ids
        assert [o.retrieved_at for o in observations] == [
            at(1), at(1441), at(2881)
        ]
        record = db.get(ExternalRecord, results[0][1])
        assert (record.first_seen_at, record.last_seen_at) == (at(1), at(2881))


def test_duplicate_within_a_run_is_not_stored_or_counted(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    first = _register(pg, run_id, {"a": 1, "b": 2}, now=at(1))
    second = _register(pg, run_id, {"b": 2, "a": 1}, now=at(2))

    assert (first[0], second[0]) == (RecordOutcome.CREATED, RecordOutcome.DUPLICATE)
    assert second[3] == first[3]
    assert _count(pg, ExternalRecordObservation) == 1
    run = _run(pg, run_id)
    assert run.records_received == 1
    _assert_counts_balanced(run)

    with pg() as db:  # also enforced by the database
        existing = db.get(ExternalRecordObservation, first[3])
        db.add(
            ExternalRecordObservation(
                external_data_source_id=existing.external_data_source_id,
                external_record_id=existing.external_record_id,
                external_record_payload_id=existing.external_record_payload_id,
                import_run_id=existing.import_run_id,
                retrieved_at=at(3),
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()


def test_changed_payload_and_reverting_content(pg) -> None:
    _create_source(pg)
    results = []
    for index, payload in enumerate(({"name": "A"}, {"name": "B"}, {"name": "A"})):
        run_id = _create_run(pg, started_at=at(index * 10))
        results.append(_register(pg, run_id, payload, now=at(index * 10 + 1)))
        _complete(pg, run_id, at(index * 10 + 2))

    assert [r[0] for r in results] == [
        RecordOutcome.CREATED,
        RecordOutcome.UPDATED,
        RecordOutcome.UPDATED,
    ]
    assert results[2][2] == results[0][2]  # content A reused, not copied
    assert _count(pg, ExternalRecordPayload) == 2
    assert _current_payload(pg, results[0][1]) == {"name": "A"}
    with pg() as db:
        payloads = ExternalRecordService(db).list_payloads(results[0][1])
        assert [p.payload for p in payloads] == [{"name": "A"}, {"name": "B"}]
        assert payloads[0].payload_hash == compute_payload_hash({"name": "A"})


def test_counts_stay_consistent_over_mixed_outcomes(pg) -> None:
    _create_source(pg)
    run_1 = _create_run(pg)
    _register(pg, run_1, {"v": 1}, now=at(1), external_id="a")
    _register(pg, run_1, {"v": 1}, now=at(1), external_id="b")
    _complete(pg, run_1, at(2))

    run_2 = _create_run(pg, started_at=at(10))
    _register(pg, run_2, {"v": 1}, now=at(11), external_id="a")  # unchanged
    _register(pg, run_2, {"v": 2}, now=at(11), external_id="b")  # updated
    _register(pg, run_2, {"v": 2}, now=at(12), external_id="b")  # duplicate
    _register(pg, run_2, {"v": 1}, now=at(12), external_id="c")  # created
    with pg() as db, db.begin():
        ImportRunService(db).register_failed_record(run_2, now=at(13))
    _complete(pg, run_2, at(14), status="completed_with_warnings")

    run = _run(pg, run_2)
    assert (
        run.records_received, run.records_created, run.records_updated,
        run.records_unchanged, run.records_failed,
    ) == (4, 1, 1, 1, 1)
    _assert_counts_balanced(run)


# --- Time model: historical imports and missing source times ----------------


def test_historical_import_fetched_later_does_not_replace_newer_data(pg) -> None:
    """An LL2-style record: last_updated is the source time."""
    _create_source(pg)
    current_run = _create_run(pg)
    newer = {"name": "Falcon 9 | Starlink", "status": "Success"}
    _, record_id, newer_payload, _, _ = _register(
        pg, current_run, newer, now=at(1), updated=datetime(2026, 11, 30, tzinfo=timezone.utc)
    )
    _complete(pg, current_run, at(2))

    # Weeks later a historical backfill delivers an older state.
    historical_run = _create_run(pg, trigger_type="historical", started_at=at(50000))
    older = {"name": "Falcon 9 | Starlink", "status": "TBD"}
    outcome, same_record, older_payload, _, is_current = _register(
        pg, historical_run, older, now=at(50001),
        updated=datetime(2026, 10, 1, tzinfo=timezone.utc),
    )

    assert same_record == record_id
    assert outcome is RecordOutcome.UNCHANGED  # current content unchanged
    assert is_current is False
    assert older_payload != newer_payload  # but the older content is kept
    assert _current_payload(pg, record_id) == newer
    assert _count(pg, ExternalRecordPayload) == 2


def test_newer_source_time_wins_even_when_retrieved_earlier(pg) -> None:
    _create_source(pg)
    run_1 = _create_run(pg)
    _, record_id, _, _, _ = _register(
        pg, run_1, {"rev": 2}, now=at(1), updated=at(-10)
    )
    _complete(pg, run_1, at(2))
    run_2 = _create_run(pg, started_at=at(10))
    outcome = _register(pg, run_2, {"rev": 1}, now=at(11), updated=at(-20))[0]

    assert outcome is RecordOutcome.UNCHANGED
    assert _current_payload(pg, record_id) == {"rev": 2}


def test_missing_source_times(pg) -> None:
    _create_source(pg)
    # Without source times, the latest regular retrieval is current.
    run_1 = _create_run(pg)
    _, record_id, _, _, _ = _register(pg, run_1, {"rev": 1}, now=at(1))
    _complete(pg, run_1, at(2))
    run_2 = _create_run(pg, started_at=at(10))
    assert _register(pg, run_2, {"rev": 2}, now=at(11))[0] is RecordOutcome.UPDATED
    _complete(pg, run_2, at(12))
    assert _current_payload(pg, record_id) == {"rev": 2}

    # A historical run without source times never replaces regular data.
    historical = _create_run(pg, trigger_type="historical", started_at=at(20))
    outcome, _, _, _, is_current = _register(pg, historical, {"rev": 0}, now=at(21))
    _complete(pg, historical, at(22))
    assert (outcome, is_current) == (RecordOutcome.UNCHANGED, False)
    assert _current_payload(pg, record_id) == {"rev": 2}

    # A known source time ranks above observations without one.
    run_3 = _create_run(pg, started_at=at(30))
    assert _register(pg, run_3, {"rev": 3}, now=at(31), updated=at(-100))[0] is (
        RecordOutcome.UPDATED
    )
    _complete(pg, run_3, at(32))
    run_4 = _create_run(pg, started_at=at(40))
    assert _register(pg, run_4, {"rev": 4}, now=at(41))[0] is RecordOutcome.UNCHANGED
    assert _current_payload(pg, record_id) == {"rev": 3}

    with pg() as db:
        observations = ExternalRecordService(db).list_observations(record_id)
        assert [o.source_updated_at for o in observations] == [
            None, None, None, at(-100), None
        ]


def test_gp_element_sets_one_record_per_gp_id(pg) -> None:
    with pg() as db, db.begin():
        ExternalDataSourceService(db, REGISTRY).create_data_source(
            ExternalDataSourceCreate(key="spacetrack", name="Space-Track"),
            account_scope_key="spacetrack",
        )
        source_id = db.scalar(select(ExternalDataSource.id))
    with pg() as db, db.begin():
        run = ImportRunService(db, REGISTRY).create_import_run(
            "spacetrack", ImportRunCreate(trigger_type="historical")
        )
        ImportRunService(db, REGISTRY).start_import_run(run.id, now=T0)
        run_id = run.id

    def gp(gp_id: int, norad: int, epoch: datetime, created: datetime):
        return _register(
            pg, run_id,
            {"GP_ID": str(gp_id), "NORAD_CAT_ID": str(norad),
             "EPOCH": epoch.isoformat(), "CREATION_DATE": created.isoformat()},
            now=at(1), entity_type="gp", external_id=str(gp_id),
            subject=str(norad), effective=epoch, updated=created,
        )

    day = timedelta(days=1)
    epoch = datetime(2026, 11, 1, tzinfo=timezone.utc)
    # Registered out of order on purpose.
    results = {
        "middle": gp(1002, 25544, epoch + day, epoch + 2 * day),
        "newest": gp(1003, 25544, epoch + 2 * day, epoch + 3 * day),
        "oldest": gp(1001, 25544, epoch, epoch + day),
        "other": gp(2001, 48274, epoch + 5 * day, epoch + 6 * day),
    }

    assert all(r[0] is RecordOutcome.CREATED for r in results.values())
    assert len({r[1] for r in results.values()}) == 4  # one record per GP_ID

    with pg() as db:
        ordered = ExternalRecordService(db).list_subject_observations(
            source_id, "gp", "25544"
        )
        assert [o.external_record.external_id for o in ordered] == [
            "1003", "1002", "1001"
        ]
        assert [o.source_effective_at for o in ordered] == [
            epoch + 2 * day, epoch + day, epoch
        ]
        assert ordered[0].source_updated_at == epoch + 3 * day
        assert ordered[0].external_record.subject_external_id == "25544"
        latest = ExternalRecordService(db).list_subject_observations(
            source_id, "gp", "25544", limit=1
        )
        assert [o.external_record.external_id for o in latest] == ["1003"]

    # The adapter declares which entity types this source produces.
    with pytest.raises(ServiceValidationError, match="not declared"):
        _register(pg, run_id, {}, now=at(2), entity_type="launch")


def test_subject_is_set_once(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _, record_id, _, _, _ = _register(pg, run_id, {"v": 1}, now=at(1))
    _register(pg, run_id, {"v": 2}, now=at(2), subject="25544")  # fill in
    with pg() as db:
        assert db.get(ExternalRecord, record_id).subject_external_id == "25544"
    with pytest.raises(ServiceValidationError, match="belongs to subject"):
        _register(pg, run_id, {"v": 3}, now=at(3), subject="99999")


def test_external_record_without_internal_satellite(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    outcome, record_id, _, _, _ = _register(
        pg, run_id, {"OBJECT_NAME": "UNKNOWN"}, now=at(1),
        entity_type="satcat", external_id="99999",
    )
    assert outcome is RecordOutcome.CREATED
    with pg() as db:
        assert db.scalar(text("SELECT count(*) FROM satellites")) == 0
        assert db.scalar(
            text("SELECT count(*) FROM satellite_constellation_memberships")
        ) == 0
        targets = {
            fk["referred_table"]
            for fk in inspect(db.connection()).get_foreign_keys("external_records")
        }
    assert targets == {"external_data_sources"}


def test_get_or_create_record_is_idempotent(pg) -> None:
    source_id = _create_source(pg)
    with pg() as db, db.begin():
        record, created = ExternalRecordService(db).get_or_create_record(
            source_id, "launch", "abc", T0
        )
        first_id = record.id
        assert created
    with pg() as db, db.begin():
        record, created = ExternalRecordService(db).get_or_create_record(
            source_id, "launch", "abc", at(1)
        )
        assert (record.id, created) == (first_id, False)


@pytest.mark.parametrize(
    "values",
    [
        {"entity_type": "GP"},
        {"entity_type": "gp history"},
        {"entity_type": " gp"},
        {"entity_type": ""},
        {"external_id": " 42"},
        {"subject_external_id": ""},
        {"last_seen_at": T0 - timedelta(days=1)},
    ],
)
def test_database_rejects_invalid_external_records(pg, values) -> None:
    source_id = _create_source(pg)
    fields = {
        "external_data_source_id": source_id,
        "entity_type": "gp",
        "external_id": "42",
        "first_seen_at": T0,
        "last_seen_at": T0,
    } | values
    with pg() as db:
        db.add(ExternalRecord(**fields))
        with pytest.raises(IntegrityError):
            db.flush()


def test_new_entity_types_need_no_migration(pg) -> None:
    source_id = _create_source(pg)
    with pg() as db, db.begin():
        for entity_type in ("launch", "agency", "pad", "gp_history", "tip"):
            ExternalRecordService(db).get_or_create_record(
                source_id, entity_type, "1", T0
            )
    assert _count(pg, ExternalRecord) == 5


def test_identity_is_unique_per_source_and_type(pg) -> None:
    source_a = _create_source(pg)
    source_b = _create_source(pg, "source_b")
    with pg() as db, db.begin():
        for source_id, entity_type in (
            (source_a, "gp"), (source_a, "satcat"), (source_b, "gp"),
        ):
            ExternalRecordService(db).get_or_create_record(
                source_id, entity_type, "42", T0
            )
    with pg() as db:
        db.add(
            ExternalRecord(
                external_data_source_id=source_a, entity_type="gp",
                external_id="42", first_seen_at=T0, last_seen_at=T0,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()


# --- Relations and composite foreign keys -----------------------------------


def test_relations_are_consistent(pg) -> None:
    source_id = _create_source(pg)
    run_id = _create_run(pg)
    _, record_id, payload_id, observation_id, _ = _register(
        pg, run_id, {"v": 1}, now=at(1)
    )
    with pg() as db:
        observation = db.get(ExternalRecordObservation, observation_id)
        assert observation.external_data_source_id == source_id
        assert observation.external_record.id == record_id
        assert observation.payload.id == payload_id
        assert observation.payload.external_record_id == record_id
        assert observation.import_run.id == run_id
        assert observation.import_run.external_data_source_id == source_id


def test_composite_foreign_keys_reject_mismatches(pg) -> None:
    _create_source(pg)
    _create_source(pg, "source_b")
    run_a = _create_run(pg)
    run_b = _create_run(pg, "source_b")
    _, record_1, payload_1, _, _ = _register(pg, run_a, {"v": 1}, now=at(1), external_id="1")
    _, record_2, payload_2, _, _ = _register(pg, run_a, {"v": 2}, now=at(1), external_id="2")
    source_a = _run(pg, run_a).external_data_source_id
    source_b = _run(pg, run_b).external_data_source_id

    bad_rows = [
        # payload of another record
        ExternalRecordObservation(
            external_data_source_id=source_a, external_record_id=record_1,
            external_record_payload_id=payload_2, import_run_id=run_a,
            retrieved_at=at(2),
        ),
        # run of another source
        ExternalRecordObservation(
            external_data_source_id=source_a, external_record_id=record_1,
            external_record_payload_id=payload_1, import_run_id=run_b,
            retrieved_at=at(2),
        ),
        # payload stored under the wrong source
        ExternalRecordPayload(
            external_data_source_id=source_b, external_record_id=record_1,
            payload={"v": 9}, payload_hash=compute_payload_hash({"v": 9}),
        ),
        # malformed hash
        ExternalRecordPayload(
            external_data_source_id=source_a, external_record_id=record_1,
            payload={"v": 9}, payload_hash="ABC",
        ),
    ]
    for row in bad_rows:
        with pg() as db:
            db.add(row)
            with pytest.raises(IntegrityError):
                db.flush()


# --- Immutability, deletes and lazy loading ---------------------------------


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE external_record_payloads SET payload = '{\"x\": 1}'::jsonb",
        "DELETE FROM external_record_payloads",
        "TRUNCATE external_record_payloads CASCADE",
        "UPDATE external_record_observations SET retrieved_at = now()",
        "DELETE FROM external_record_observations",
        "TRUNCATE external_record_observations",
        "TRUNCATE external_data_sources CASCADE",
    ],
)
def test_database_triggers_make_raw_data_immutable(pg, statement) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _register(pg, run_id, {"v": 1}, now=at(1))

    with pg() as db:
        with pytest.raises(DBAPIError, match="immutable"):
            db.execute(text(statement))
    assert _count(pg, ExternalRecordPayload) == 1
    assert _count(pg, ExternalRecordObservation) == 1


def test_orm_and_core_cannot_change_raw_data(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _, _, payload_id, observation_id, _ = _register(pg, run_id, {"v": 1}, now=at(1))

    with pg() as db:
        db.get(ExternalRecordPayload, payload_id).payload = {"v": 2}
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()
    with pg() as db:
        with pytest.raises(DBAPIError):
            db.execute(update(ExternalRecordObservation).values(retrieved_at=at(5)))
    with pg() as db:
        with pytest.raises(DBAPIError):
            db.execute(delete(ExternalRecordPayload))
    with pg() as db:
        assert db.get(ExternalRecordPayload, payload_id).payload == {"v": 1}
        assert db.get(ExternalRecordObservation, observation_id).retrieved_at == at(1)


def _assert_restrict_violation(exc: IntegrityError) -> None:
    # The database refused (foreign_key_violation / restrict_violation);
    # the ORM did not try to null out the foreign key first.
    assert exc.orig.sqlstate in {"23503", "23001"}, exc.orig.sqlstate


@pytest.mark.parametrize("model", [ExternalRecord, ImportRun, ExternalDataSource])
def test_orm_delete_of_parents_with_history_is_blocked(pg, model) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _register(pg, run_id, {"v": 1}, now=at(1))
    _complete(pg, run_id, at(2))

    with pg() as db:
        db.delete(db.scalars(select(model)).one())
        with pytest.raises(IntegrityError) as exc_info:
            db.flush()
        _assert_restrict_violation(exc_info.value)

    for counted in (ExternalDataSource, ImportRun, ExternalRecord,
                    ExternalRecordPayload, ExternalRecordObservation):
        assert _count(pg, counted) == 1


def test_large_collections_are_never_loaded_implicitly(pg) -> None:
    _create_source(pg)
    run_id = _create_run(pg)
    _, record_id, payload_id, _, _ = _register(pg, run_id, {"v": 1}, now=at(1))

    with pg() as db:
        run = db.get(ImportRun, run_id)
        record = db.get(ExternalRecord, record_id)
        payload = db.get(ExternalRecordPayload, payload_id)
        for access in (
            lambda: run.observations,
            lambda: record.observations,
            lambda: record.payloads,
            lambda: payload.observations,
            lambda: run.data_source.import_runs,
            lambda: run.data_source.external_records,
        ):
            with pytest.raises(InvalidRequestError, match="lazy='raise'"):
                access()
        # Explicit, targeted queries keep working.
        assert len(ExternalRecordService(db).list_observations(record_id)) == 1
        assert len(ExternalRecordService(db).list_payloads(record_id)) == 1


# --- Isolation and existing data --------------------------------------------


def test_failure_of_one_source_does_not_block_another(pg) -> None:
    _create_source(pg)
    _create_source(pg, "source_b")
    run_a = _create_run(pg)
    run_b = _create_run(pg, "source_b")

    with pytest.raises(ServiceValidationError):
        _register(pg, run_a, {"bad": float("nan")}, now=at(1))
    _fail(pg, run_a, at(2), category="validation_error")

    _register(pg, run_b, {"ok": True}, now=at(1))
    _complete(pg, run_b, at(2))
    assert _run(pg, run_a).status == "failed"
    assert _run(pg, run_b).status == "completed"


def test_ingestion_does_not_touch_existing_sources(pg) -> None:
    with pg() as db, db.begin():
        db.add(Source(name="Operator publication", source_type="document"))
    _create_source(pg)
    run_id = _create_run(pg)
    _register(pg, run_id, {"v": 1}, now=at(1))

    with pg() as db:
        assert [(s.name, s.source_type) for s in db.scalars(select(Source))] == [
            ("Operator publication", "document")
        ]
        inspector = inspect(db.connection())
        referencing = sorted(
            table
            for table in inspector.get_table_names()
            for fk in inspector.get_foreign_keys(table)
            if fk["referred_table"] == "sources"
        )
    assert referencing == [
        "satellite_assignments",
        "satellite_constellation_memberships",
        "satellite_generations",
        "tle_records",
    ]
