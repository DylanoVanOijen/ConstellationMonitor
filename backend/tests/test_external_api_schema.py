"""External API register schema (phase 3.5.3, WP2): PostgreSQL tests.

Covers the deferred account-scope trigger (PG-T1 ... PG-T9), the
immutability of the new tables (PG-I1 ... PG-I4), the request lifecycle
guards, CHECKs and class slots (PG-R1 ... PG-R9, PG-R7b/c/d, PG-R15),
the auth-event constraints and the catalog outcome and rejected-record
constraints (including the deferred run check, PG-S1 ... PG-S4).
PG-T10 is the unchanged ``test_ingestion_postgres.py`` suite; PG-I5 is
in ``test_external_data_source_registration.py`` (WP3); PG-R10 ...
PG-R14 belong to later work packages.

Only the isolated test database (TEST_DATABASE_URL, see
tests/ingestion_support.py); skipped without it. Rows are written with
raw SQL, as the register will (Core statements), so the database guards
are tested on their own.
"""

import json
import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DataError, DBAPIError, IntegrityError, NotSupportedError
from sqlalchemy.orm import Session

from app.models.external_api import (
    AUTH_REASON_CATEGORIES,
    ExternalApiAccountScope,
    ExternalApiRequest,
    ExternalDataSourceAccountScope,
)
from app.models.ingestion import ExternalDataSource, ImmutableIngestionDataError
from app.schemas.ingestion import ExternalDataSourceCreate, ImportRunFailure
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ImportRunService,
)
from ingestion_support import (  # noqa: F401  (fixture)
    db_clock,
    insert_running_run,
    pg,
    unlinked_session_factory,
)

TRIGGER = "trg_external_data_sources_require_account_scope"
INTEGRITY = "23000"
RESTRICT = "23001"
FOREIGN_KEY = "23503"
UNIQUE = "23505"
CHECK = "23514"
LOCK_WAIT_TIMEOUT = 10.0

FINAL = {
    "completed": (
        "status = 'completed', finished_at = clock_timestamp(), "
        "http_status = :http, response_body_status = :body, "
        "records_received = :records"
    ),
    "transport_error": (
        "status = 'transport_error', finished_at = clock_timestamp(), "
        "possibly_delivered = :delivered"
    ),
    "unknown": "status = 'unknown', finished_at = clock_timestamp()",
    "not_sent": (
        "status = 'not_sent', finished_at = clock_timestamp(), "
        "error_category = 'rate_limit'"
    ),
}


# --- Helpers ----------------------------------------------------------------


def _sqlstate(error: DBAPIError) -> str:
    return error.orig.sqlstate


def _expect(pg, sqlstate: str, work, *, commit: bool = False) -> DBAPIError:  # noqa: F811
    """Run ``work(db)`` in a fresh session; it must fail with ``sqlstate``
    (at the statement, or at commit when ``commit`` is set)."""
    with pg() as db:
        with pytest.raises(DBAPIError) as caught:
            work(db)
            db.flush()
            if commit:
                db.commit()
        db.rollback()
    assert _sqlstate(caught.value) == sqlstate, caught.value
    return caught.value


def _create_source(pg, key: str = "source_a") -> int:  # noqa: F811
    with pg() as db, db.begin():
        return ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key=key, name=key.replace("_", " ").title()),
            account_scope_key="test_scope",
        ).id


def _scope_id(db: Session, key: str) -> int:
    return db.scalar(
        select(ExternalApiAccountScope.id).where(ExternalApiAccountScope.key == key)
    )


def _source_scope_id(db: Session, source_id: int) -> int:
    return db.scalar(
        select(ExternalDataSourceAccountScope.account_scope_id).where(
            ExternalDataSourceAccountScope.external_data_source_id == source_id
        )
    )


def _run(pg, source_id: int, run_key: str | None = None) -> int:  # noqa: F811
    with pg() as db, db.begin():
        return insert_running_run(db, source_id, timedelta(0), run_key=run_key)


def _insert_request(
    db: Session,
    source_id: int,
    run_id: int,
    *,
    scope_id: int | None = None,
    request_class: str = "general",
    request_type: str = "satcat_full",
    parameters: str = "{}",
    **columns,
) -> int:
    values = {
        "external_data_source_id": source_id,
        "import_run_id": run_id,
        "account_scope_id": scope_id if scope_id is not None
        else _source_scope_id(db, source_id),
        "request_class": request_class,
        "request_type": request_type,
        **columns,
    }
    names = ", ".join([*values, "parameters"])
    params = ", ".join([*(f":{name}" for name in values), "CAST(:parameters AS jsonb)"])
    return db.execute(
        text(f"INSERT INTO external_api_requests ({names}) VALUES ({params}) RETURNING id"),
        {**values, "parameters": parameters},
    ).scalar_one()


def _to_sending(db: Session, request_id: int, slot: str | None = None) -> None:
    db.execute(
        text(
            "UPDATE external_api_requests SET status = 'sending', "
            "sending_started_at = clock_timestamp(), class_slot = :slot "
            "WHERE id = :id"
        ),
        {"id": request_id, "slot": slot},
    )


def _finish(
    db: Session,
    request_id: int,
    status: str,
    *,
    http: int | None = 200,
    body: str | None = "complete",
    records: int | None = None,
    delivered: bool | None = None,
) -> None:
    db.execute(
        text(f"UPDATE external_api_requests SET {FINAL[status]} WHERE id = :id"),
        {"id": request_id, "http": http, "body": body, "records": records,
         "delivered": delivered},
    )


def _request_in(pg, source_id: int, run_id: int, final: str | None = None,  # noqa: F811
                slot: str | None = None, **finish) -> int:
    """A committed request: planned, or driven to ``final``."""
    with pg() as db, db.begin():
        request_id = _insert_request(db, source_id, run_id)
        if final == "not_sent":
            _finish(db, request_id, "not_sent")
        elif final is not None:
            _to_sending(db, request_id, slot)
            if final != "sending":
                _finish(db, request_id, final, **finish)
        return request_id


def _status(pg, request_id: int) -> str:  # noqa: F811
    with pg() as db:
        return db.execute(
            text("SELECT status FROM external_api_requests WHERE id = :id"),
            {"id": request_id},
        ).scalar_one()


def _count(pg, table: str) -> int:  # noqa: F811
    with pg() as db:
        return db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


@pytest.fixture
def env(pg):  # noqa: F811
    """One source (linked to test_scope by create_data_source) with a
    running run."""
    source_id = _create_source(pg)
    return {"source": source_id, "run": _run(pg, source_id)}


# --- PG-T: deferred account-scope trigger -----------------------------------


def test_pg_t1_source_and_link_in_one_transaction_commit(pg) -> None:  # noqa: F811
    # create_data_source writes the link (WP3); a source and link written
    # by hand in one transaction follow.
    source_id = _create_source(pg)
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db, db.begin():
        source = ExternalDataSource(key="source_b", name="Source B")
        db.add(source)
        db.flush()
        db.add(ExternalDataSourceAccountScope(
            external_data_source_id=source.id,
            account_scope_id=_scope_id(db, "spacetrack"),
        ))
        second_id = source.id
    with pg() as db:
        links = db.execute(
            select(ExternalDataSourceAccountScope.external_data_source_id,
                   ExternalApiAccountScope.key)
            .join(ExternalApiAccountScope)
            .order_by(ExternalDataSourceAccountScope.external_data_source_id)
        ).all()
    assert links == [(source_id, "test_scope"), (second_id, "spacetrack")]


def test_pg_t2_source_without_link_is_refused_at_commit(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db:
        db.add(ExternalDataSource(key="lonely", name="Lonely"))
        db.flush()  # the check is deferred: flushing succeeds
        with pytest.raises(IntegrityError) as caught:
            db.commit()
    assert _sqlstate(caught.value) == INTEGRITY
    assert caught.value.orig.diag.constraint_name == TRIGGER
    assert _count(pg, "external_data_sources") == 0


def test_pg_t3_two_linked_sources_in_one_transaction(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db, db.begin():
        scope = _scope_id(db, "test_scope")
        sources = [ExternalDataSource(key=k, name=k.upper()) for k in ("a", "b")]
        db.add_all(sources)
        db.flush()
        db.add_all([
            ExternalDataSourceAccountScope(
                external_data_source_id=s.id, account_scope_id=scope)
            for s in sources
        ])
    assert _count(pg, "external_data_sources") == 2
    assert _count(pg, "external_data_source_account_scopes") == 2


def test_pg_t4_one_unlinked_source_rolls_back_everything(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db:
        linked = ExternalDataSource(key="linked", name="Linked")
        db.add_all([linked, ExternalDataSource(key="unlinked", name="Unlinked")])
        db.flush()
        db.add(ExternalDataSourceAccountScope(
            external_data_source_id=linked.id,
            account_scope_id=_scope_id(db, "test_scope"),
        ))
        db.flush()
        with pytest.raises(IntegrityError) as caught:
            db.commit()
    assert caught.value.orig.diag.constraint_name == TRIGGER
    assert _count(pg, "external_data_sources") == 0
    assert _count(pg, "external_data_source_account_scopes") == 0


def test_pg_t5_link_to_unknown_scope_fails_immediately(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)

    def work(db):
        source = ExternalDataSource(key="source_x", name="X")
        db.add(source)
        db.flush()
        db.add(ExternalDataSourceAccountScope(
            external_data_source_id=source.id, account_scope_id=999_999))
        db.flush()

    _expect(unlinked, FOREIGN_KEY, work)


def test_link_to_unknown_source_and_second_link_are_refused(pg, env) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with pg() as db:
        scope = _scope_id(db, "spacetrack")
    _expect(unlinked, FOREIGN_KEY, lambda db: db.add(ExternalDataSourceAccountScope(
        external_data_source_id=999_999, account_scope_id=scope)))
    _expect(unlinked, UNIQUE, lambda db: db.add(ExternalDataSourceAccountScope(
        external_data_source_id=env["source"], account_scope_id=scope)))


def test_pg_t6_unlinked_source_then_rollback(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db:
        db.add(ExternalDataSource(key="tmp", name="Tmp"))
        db.flush()
        db.rollback()
    assert _count(pg, "external_data_sources") == 0


def test_pg_t7_set_constraints_immediate_without_link_fails(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db:
        db.add(ExternalDataSource(key="tmp", name="Tmp"))
        db.flush()
        with pytest.raises(IntegrityError) as caught:
            db.execute(text(f"SET CONSTRAINTS {TRIGGER} IMMEDIATE"))
        db.rollback()
    assert caught.value.orig.diag.constraint_name == TRIGGER
    assert _count(pg, "external_data_sources") == 0


def test_pg_t8_set_constraints_immediate_after_link_passes(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db, db.begin():
        source = ExternalDataSource(key="tmp", name="Tmp")
        db.add(source)
        db.flush()
        db.add(ExternalDataSourceAccountScope(
            external_data_source_id=source.id,
            account_scope_id=_scope_id(db, "test_scope"),
        ))
        db.flush()
        db.execute(text(f"SET CONSTRAINTS {TRIGGER} IMMEDIATE"))
    assert _count(pg, "external_data_sources") == 1


def test_pg_t9_source_in_rolled_back_savepoint(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db, db.begin():
        savepoint = db.begin_nested()
        db.add(ExternalDataSource(key="tmp", name="Tmp"))
        db.flush()
        savepoint.rollback()
    assert _count(pg, "external_data_sources") == 0


def test_source_inserted_and_deleted_in_one_transaction(pg) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db, db.begin():
        source = ExternalDataSource(key="tmp", name="Tmp")
        db.add(source)
        db.flush()
        db.delete(source)
    assert _count(pg, "external_data_sources") == 0


def test_update_of_linked_source_needs_no_new_link(pg, env) -> None:  # noqa: F811
    with pg() as db, db.begin():
        db.execute(
            text("UPDATE external_data_sources SET name = 'Renamed' WHERE id = :id"),
            {"id": env["source"]},
        )
    _expect(pg, FOREIGN_KEY, lambda db: db.execute(
        text("UPDATE external_data_sources SET id = id + 1000 WHERE id = :id"),
        {"id": env["source"]},
    ))


# --- PG-I: immutability -----------------------------------------------------


def _auth_event(db: Session, env: dict, request_id: int, **overrides) -> int:
    values = {
        "external_data_source_id": env["source"],
        "import_run_id": env["run"],
        "external_api_request_id": request_id,
        "event_type": "auth_success",
        "reason_category": "whoami_logged_in_true",
        "reason": None,
        "actor_type": "system",
        "actor_user_id": None,
        **overrides,
    }
    return db.execute(
        text(
            "INSERT INTO external_api_auth_events ("
            + ", ".join(values) + ") VALUES ("
            + ", ".join(f":{k}" for k in values) + ") RETURNING id"
        ),
        values,
    ).scalar_one()


RULES = [f"rule_{n}" for n in range(1, 9)]
VALIDATED = {
    **{rule: "passed" for rule in RULES},
    "outcome_case": 4,
    "baseline_status": "validated",
    "records_received": 2,
    "records_validated": 2,
    "records_rejected": 0,
    "data_length": 2,
}
NOT_VALIDATED_CASE_1 = {
    **{rule: "not_evaluated" for rule in RULES},
    "rule_1": "failed",
    "outcome_case": 1,
    "baseline_status": "not_validated",
}


def _outcome(db: Session, source_id: int, run_id: int, request_id: int,
             **fields) -> int:
    values = {
        "external_data_source_id": source_id,
        "import_run_id": run_id,
        "external_api_request_id": request_id,
        "import_kind": "first_baseline",
        "rule_set_version": 1,
        **fields,
    }
    extra = values.pop("extra_metadata_keys", None)
    names = list(values)
    params = [f":{k}" for k in values]
    if extra is not None:
        names.append("extra_metadata_keys")
        params.append("CAST(:extra AS jsonb)")
    return db.execute(
        text(
            f"INSERT INTO external_catalog_import_outcomes ({', '.join(names)}) "
            f"VALUES ({', '.join(params)}) RETURNING id"
        ),
        {**values, "extra": extra},
    ).scalar_one()


def _rejected(db: Session, source_id: int, run_id: int, request_id: int,
              **fields) -> int:
    values = {
        "external_data_source_id": source_id,
        "import_run_id": run_id,
        "external_api_request_id": request_id,
        "row_position": 0,
        "norad_cat_id_raw": None,
        "rejection_category": "missing_norad_cat_id",
        "description": "NORAD_CAT_ID is missing",
        **fields,
    }
    excerpt = values.pop("row_excerpt", '{"OBJECT_NAME": "X"}')
    return db.execute(
        text(
            "INSERT INTO external_catalog_rejected_records ("
            + ", ".join(values) + ", row_excerpt) VALUES ("
            + ", ".join(f":{k}" for k in values)
            + ", CAST(:excerpt AS jsonb)) RETURNING id"
        ),
        {**values, "excerpt": excerpt},
    ).scalar_one()


def _fail_run(db: Session, run_id: int) -> None:
    ImportRunService(db).fail_import_run(
        run_id, ImportRunFailure(error_category="validation_error",
                                 error_summary="catalog not validated"))


def _complete_run(db: Session, run_id: int) -> None:
    ImportRunService(db).complete_import_run(run_id)


@pytest.fixture
def history(pg, env):  # noqa: F811
    """One row in every append-only table (run failed, case-1 outcome)."""
    request_id = _request_in(pg, env["source"], env["run"], "completed", records=1)
    with pg() as db, db.begin():
        _auth_event(db, env, request_id)
        _rejected(db, env["source"], env["run"], request_id)
        _outcome(db, env["source"], env["run"], request_id, **NOT_VALIDATED_CASE_1)
        _fail_run(db, env["run"])
    return {**env, "request": request_id}


IMMUTABLE_TABLES = (
    "external_api_account_scopes",
    "external_data_source_account_scopes",
    "external_api_auth_events",
    "external_catalog_import_outcomes",
    "external_catalog_rejected_records",
)


@pytest.mark.parametrize("table", IMMUTABLE_TABLES)
def test_pg_i1_i2_append_only_tables_refuse_changes(pg, history, table) -> None:  # noqa: F811
    column = {
        "external_api_account_scopes": "description = 'x'",
        "external_data_source_account_scopes": "created_at = now()",
        "external_api_auth_events": "reason = 'x'",
        "external_catalog_import_outcomes": "rule_set_version = 2",
        "external_catalog_rejected_records": "description = 'x'",
    }[table]
    before = _count(pg, table)
    assert before > 0
    for statement in (f"UPDATE {table} SET {column}", f"DELETE FROM {table}",
                      f"TRUNCATE {table} CASCADE"):
        _expect(pg, RESTRICT, lambda db, s=statement: db.execute(text(s)))
    assert _count(pg, table) == before


def test_pg_i1_orm_events_refuse_changes_and_scope_lock_is_allowed(pg, env) -> None:  # noqa: F811
    with pg() as db:
        scope = db.scalars(
            select(ExternalApiAccountScope)
            .where(ExternalApiAccountScope.key == "test_scope")
            .with_for_update()
        ).one()  # FOR UPDATE does not fire the UPDATE trigger
        scope.description = "changed"
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()
        db.rollback()
    with pg() as db:
        link = db.get(ExternalDataSourceAccountScope, env["source"])
        db.delete(link)
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()
        db.rollback()


def test_pg_i3_requests_refuse_delete_and_truncate(pg, env) -> None:  # noqa: F811
    _request_in(pg, env["source"], env["run"])
    for statement in ("DELETE FROM external_api_requests",
                      "TRUNCATE external_api_requests CASCADE"):
        _expect(pg, RESTRICT, lambda db, s=statement: db.execute(text(s)))
    assert _count(pg, "external_api_requests") == 1


def test_pg_i4_truncate_of_external_data_sources_is_refused(pg, env) -> None:  # noqa: F811
    with pg() as db:
        with pytest.raises(NotSupportedError):  # 0A000: referenced by FKs
            db.execute(text("TRUNCATE external_data_sources"))
        db.rollback()
    _expect(pg, RESTRICT, lambda db: db.execute(
        text("TRUNCATE external_data_sources CASCADE")))
    assert _count(pg, "external_data_sources") == 1


# --- PG-R: request lifecycle ------------------------------------------------


@pytest.mark.parametrize("status", ["sending", "completed", "transport_error",
                                    "unknown", "not_sent"])
def test_pg_r1_insert_must_be_planned(pg, env, status) -> None:  # noqa: F811
    _expect(pg, RESTRICT, lambda db: _insert_request(
        db, env["source"], env["run"], status=status,
        sending_started_at=datetime.now(timezone.utc)))


def test_pg_r2_planned_at_comes_from_the_database_clock(pg, env) -> None:  # noqa: F811
    before = db_clock(pg)
    with pg() as db, db.begin():
        request_id = _insert_request(
            db, env["source"], env["run"],
            planned_at=datetime(2001, 1, 1, tzinfo=timezone.utc))
    after = db_clock(pg)
    with pg() as db:
        planned_at = db.get(ExternalApiRequest, request_id).planned_at
    assert before <= planned_at <= after


@pytest.mark.parametrize("final", ["completed", "transport_error", "unknown",
                                   "not_sent"])
def test_pg_r3_allowed_transitions(pg, env, final) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"], final,
                             records=3, delivered=True)
    assert _status(pg, request_id) == final


FORBIDDEN = [
    ("planned", FINAL["completed"]),
    ("planned", "status = 'unknown', finished_at = clock_timestamp()"),
    ("planned", "status = 'planned'"),
    ("sending", FINAL["not_sent"].replace(", error_category = 'rate_limit'", "")
     + ", sending_started_at = NULL, class_slot = NULL"),
    ("sending", "status = 'planned', sending_started_at = NULL"),
    ("sending", "status = 'sending'"),
    ("completed", "error_summary = 'later'"),
    ("completed", "status = 'unknown', http_status = NULL, "
                  "response_body_status = NULL"),
    ("transport_error", "error_summary = 'later'"),
    ("unknown", "status = 'completed', http_status = 200, "
                "response_body_status = 'complete'"),
    ("not_sent", "error_summary = 'later'"),
]


@pytest.mark.parametrize(("start", "assignment"), FORBIDDEN)
def test_pg_r4_forbidden_transitions(pg, env, start, assignment) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"],
                             None if start == "planned" else start,
                             delivered=False)
    _expect(pg, RESTRICT, lambda db: db.execute(
        text(f"UPDATE external_api_requests SET {assignment} WHERE id = :id"),
        {"id": request_id, "http": 200, "body": "complete", "records": None},
    ))
    assert _status(pg, request_id) == start


IDENTITY_CHANGES = [
    "request_class = 'other'",
    "request_type = 'other'",
    "parameters = '{\"a\": 1}'::jsonb",
    "planned_at = planned_at - interval '1 hour'",
    "import_run_id = import_run_id + 1",
    "external_data_source_id = external_data_source_id + 1",
    "account_scope_id = account_scope_id + 1",
    "retry_reason = 'administrator'",
]


@pytest.mark.parametrize("change", IDENTITY_CHANGES)
def test_pg_r5_identity_is_frozen(pg, env, change) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"])
    _expect(pg, RESTRICT, lambda db: db.execute(
        text(f"UPDATE external_api_requests SET status = 'sending', "
             f"sending_started_at = clock_timestamp(), {change} WHERE id = :id"),
        {"id": request_id},
    ))


@pytest.mark.parametrize("change", [
    "sending_started_at = sending_started_at - interval '1 second'",
    "class_slot = '2026-12-23'",
])
def test_pg_r5_start_of_sending_is_frozen(pg, env, change) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"], "sending",
                             slot="2026-12-22")
    _expect(pg, RESTRICT, lambda db: db.execute(
        text("UPDATE external_api_requests SET status = 'unknown', "
             f"finished_at = clock_timestamp(), {change} WHERE id = :id"),
        {"id": request_id},
    ))


LIFECYCLE_VIOLATIONS = [
    # (start, assignment)
    ("sending", "status = 'completed', finished_at = clock_timestamp(), "
                "response_body_status = 'complete'"),            # no http_status
    ("sending", "status = 'transport_error', finished_at = clock_timestamp()"),
    ("sending", "status = 'unknown'"),                            # no finished_at
    ("sending", "status = 'unknown', finished_at = clock_timestamp(), "
                "http_status = 500"),
    ("planned", "status = 'sending'"),                            # no start
    ("planned", "status = 'not_sent'"),                           # no finished_at
    ("planned", "status = 'not_sent', finished_at = clock_timestamp(), "
                "class_slot = 'x'"),
]


@pytest.mark.parametrize(("start", "assignment"), LIFECYCLE_VIOLATIONS)
def test_pg_r6_lifecycle_check(pg, env, start, assignment) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"],
                             None if start == "planned" else start)
    _expect(pg, CHECK, lambda db: db.execute(
        text(f"UPDATE external_api_requests SET {assignment} WHERE id = :id"),
        {"id": request_id},
    ))


R15_VIOLATIONS = [
    ("sending", "status = 'completed', finished_at = clock_timestamp(), "
                "http_status = 200"),                             # no body status
    ("sending", "status = 'completed', finished_at = clock_timestamp(), "
                "http_status = 200, response_body_status = 'read_error', "
                "records_received = 5"),
    ("sending", "status = 'completed', finished_at = clock_timestamp(), "
                "http_status = 200, response_body_status = 'decode_error', "
                "records_received = 0"),
    ("sending", "status = 'transport_error', finished_at = clock_timestamp(), "
                "possibly_delivered = true, response_body_status = 'read_error'"),
    ("sending", "status = 'unknown', finished_at = clock_timestamp(), "
                "response_body_status = 'complete'"),
    ("planned", "status = 'sending', sending_started_at = clock_timestamp(), "
                "response_body_status = 'complete'"),
    ("planned", "status = 'not_sent', finished_at = clock_timestamp(), "
                "response_body_status = 'complete'"),
    ("sending", "status = 'completed', finished_at = clock_timestamp(), "
                "http_status = 200, response_body_status = 'partial'"),
]


@pytest.mark.parametrize(("start", "assignment"), R15_VIOLATIONS)
def test_pg_r15_response_body_status_lifecycle(pg, env, start, assignment) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"],
                             None if start == "planned" else start)
    _expect(pg, CHECK, lambda db: db.execute(
        text(f"UPDATE external_api_requests SET {assignment} WHERE id = :id"),
        {"id": request_id},
    ))


def test_pg_r15_allowed_body_statuses(pg, env) -> None:  # noqa: F811
    for body, records in (("complete", 7), ("complete", None),
                          ("read_error", None), ("decode_error", None)):
        request_id = _request_in(pg, env["source"], env["run"], "completed",
                                 body=body, records=records)
        assert _status(pg, request_id) == "completed"


@pytest.mark.parametrize(("columns", "parameters"), [
    ({"request_class": "Satcat"}, "{}"),
    ({"request_class": "1satcat"}, "{}"),
    ({"request_type": "satcat-full"}, "{}"),
    ({"request_type": "a" * 51}, "{}"),
    ({}, "[]"),
    ({}, '"text"'),
])
def test_request_format_checks(pg, env, columns, parameters) -> None:  # noqa: F811
    expected = DataError if len(columns.get("request_type", "")) > 50 else IntegrityError
    with pg() as db:
        with pytest.raises(expected):
            _insert_request(db, env["source"], env["run"],
                            parameters=parameters, **columns)
        db.rollback()


@pytest.mark.parametrize("assignment", [
    "http_status = 99", "http_status = 600", "records_received = -1",
    "error_category = 'whatever'",
])
def test_request_value_checks(pg, env, assignment) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"], "sending")
    base = ("status = 'completed', finished_at = clock_timestamp(), "
            "response_body_status = 'complete', ")
    if not assignment.startswith("http_status"):
        base += "http_status = 200, "
    _expect(pg, CHECK, lambda db: db.execute(
        text(f"UPDATE external_api_requests SET {base}{assignment} WHERE id = :id"),
        {"id": request_id},
    ))


def test_request_needs_matching_run_and_link(pg, env) -> None:  # noqa: F811
    other = _create_source(pg, "source_b")
    other_run = _run(pg, other)
    with pg() as db:
        spacetrack = _scope_id(db, "spacetrack")
    # run of another source
    _expect(pg, FOREIGN_KEY, lambda db: _insert_request(
        db, env["source"], other_run))
    # a scope that is not the source's own scope
    _expect(pg, FOREIGN_KEY, lambda db: _insert_request(
        db, env["source"], env["run"], scope_id=spacetrack))


# --- PG-R7: retries ---------------------------------------------------------


def _retry(db: Session, env: dict, previous: int, reason: str | None,
           run_id: int | None = None, source_id: int | None = None) -> int:
    return _insert_request(
        db, source_id or env["source"], run_id or env["run"],
        retry_of_request_id=previous, retry_reason=reason)


def test_pg_r7_retry_pair_and_reason(pg, env) -> None:  # noqa: F811
    previous = _request_in(pg, env["source"], env["run"], "transport_error",
                           delivered=False)
    _expect(pg, CHECK, lambda db: _retry(db, env, previous, None))
    _expect(pg, CHECK, lambda db: _insert_request(
        db, env["source"], env["run"], retry_reason="network_error"))
    _expect(pg, CHECK, lambda db: _retry(db, env, previous, "impatience"))


def test_pg_r7_retry_of_another_source_is_refused(pg, env) -> None:  # noqa: F811
    other = _create_source(pg, "source_b")
    other_run = _run(pg, other)
    previous = _request_in(pg, other, other_run, "unknown")
    _expect(pg, FOREIGN_KEY, lambda db: _retry(db, env, previous, "administrator"))


def test_pg_r7b_second_follow_up_is_refused(pg, env) -> None:  # noqa: F811
    previous = _request_in(pg, env["source"], env["run"], "transport_error",
                           delivered=False)
    with pg() as db, db.begin():
        _retry(db, env, previous, "network_error")
    _expect(pg, UNIQUE, lambda db: _retry(db, env, previous, "network_error"))
    with pg() as db:
        assert db.execute(text(
            "SELECT count(*) FROM external_api_requests "
            "WHERE retry_of_request_id = :id"), {"id": previous}).scalar_one() == 1


def _backend_pid(db: Session) -> int:
    return db.execute(text("SELECT pg_backend_pid()")).scalar_one()


def _wait_until_blocked(pg, pid: int, future: Future) -> None:  # noqa: F811
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    with pg() as monitor:
        while time.monotonic() < deadline:
            if future.done():
                future.result()
                pytest.fail("the concurrent insert did not wait")
            waiting = monitor.execute(
                text("SELECT wait_event_type = 'Lock' FROM pg_stat_activity "
                     "WHERE pid = :pid"), {"pid": pid}).scalar()
            monitor.rollback()
            if waiting:
                return
            time.sleep(0.02)
    pytest.fail("timed out waiting for the concurrent insert to block")


def test_pg_r7b_concurrent_follow_ups(pg, env) -> None:  # noqa: F811
    previous = _request_in(pg, env["source"], env["run"], "transport_error",
                           delivered=False)
    pids: list[int] = []

    def second():
        with pg() as db:
            db.execute(text("SET lock_timeout = '15s'"))
            pids.append(_backend_pid(db))
            try:
                _retry(db, env, previous, "network_error")
                db.commit()
            except IntegrityError as error:
                db.rollback()
                return _sqlstate(error)
            return "committed"

    with ThreadPoolExecutor(max_workers=1) as pool, pg() as first:
        _retry(first, env, previous, "network_error")
        future = pool.submit(second)
        deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
        while not pids and time.monotonic() < deadline:
            time.sleep(0.01)
        _wait_until_blocked(pg, pids[0], future)
        first.commit()
        assert future.result(timeout=LOCK_WAIT_TIMEOUT) == UNIQUE
    with pg() as db:
        assert db.execute(text(
            "SELECT count(*) FROM external_api_requests "
            "WHERE retry_of_request_id = :id"), {"id": previous}).scalar_one() == 1


R7C_REFUSED = [
    # (previous state, finish kwargs, reason, other run)
    ("unknown", {}, "network_error", False),
    ("unknown", {}, "http_5xx", False),
    (None, {}, "network_error", False),            # planned
    ("sending", {}, "network_error", False),
    ("sending", {}, "administrator", False),       # not final, even for admins
    ("transport_error", {"delivered": True}, "network_error", True),
    ("completed", {"http": 200}, "http_5xx", False),
    ("completed", {"http": 429}, "http_5xx", False),
    ("completed", {"http": 503}, "after_rate_limit_wait", False),
    ("completed", {"http": 200, "body": "complete"}, "network_error", False),
    ("completed", {"http": 200, "body": "decode_error"}, "network_error", False),
    ("not_sent", {}, "network_error", False),
]


@pytest.mark.parametrize(("state", "finish", "reason", "other_run"), R7C_REFUSED)
def test_pg_r7c_retry_rules_in_the_database(pg, env, state, finish, reason,  # noqa: F811
                                            other_run) -> None:
    previous = _request_in(pg, env["source"], env["run"], state, **finish)
    run_id = _run(pg, env["source"], "second") if other_run else None
    _expect(pg, CHECK, lambda db: _retry(db, env, previous, reason, run_id))


R7D_ALLOWED = [
    ("transport_error", {"delivered": False}, "network_error", False),
    ("transport_error", {"delivered": True}, "network_error", False),
    ("completed", {"http": 200, "body": "read_error"}, "network_error", False),
    ("completed", {"http": 503}, "http_5xx", False),
    ("completed", {"http": 500}, "http_5xx", False),
    ("completed", {"http": 429}, "after_rate_limit_wait", False),
    ("unknown", {}, "administrator", True),
    ("not_sent", {}, "administrator", True),
    ("completed", {"http": 200}, "administrator", False),
]


@pytest.mark.parametrize(("state", "finish", "reason", "other_run"), R7D_ALLOWED)
def test_pg_r7d_allowed_retries(pg, env, state, finish, reason, other_run) -> None:  # noqa: F811
    previous = _request_in(pg, env["source"], env["run"], state, **finish)
    run_id = _run(pg, env["source"], "second") if other_run else None
    with pg() as db, db.begin():
        retry_id = _retry(db, env, previous, reason, run_id)
    assert _status(pg, retry_id) == "planned"


# --- PG-R8/R9: class slots --------------------------------------------------


def _slot_request(pg, env) -> int:  # noqa: F811
    with pg() as db, db.begin():
        return _insert_request(db, env["source"], env["run"],
                               request_class="satcat")


@pytest.mark.parametrize(("final", "finish"), [
    ("sending", {}),
    ("completed", {}),
    ("unknown", {}),
    ("transport_error", {"delivered": True}),
])
def test_pg_r8_class_slot_backstop(pg, env, final, finish) -> None:  # noqa: F811
    # Direct updates bypassing the gate: a counting row holds its slot.
    first, second = _slot_request(pg, env), _slot_request(pg, env)
    with pg() as db, db.begin():
        _to_sending(db, first, "2026-12-22")
        if final != "sending":
            _finish(db, first, final, **finish)
    _expect(pg, UNIQUE, lambda db: _to_sending(db, second, "2026-12-22"))
    assert _status(pg, second) == "planned"


def test_pg_r9_undelivered_transport_error_frees_the_slot(pg, env) -> None:  # noqa: F811
    first, second, third = (_slot_request(pg, env) for _ in range(3))
    with pg() as db, db.begin():
        _to_sending(db, first, "2026-12-22")
        _finish(db, first, "transport_error", delivered=False)
        _to_sending(db, second, "2026-12-22")
        _finish(db, second, "transport_error", delivered=True)
    # a possibly delivered transport error keeps the slot
    _expect(pg, UNIQUE, lambda db: _to_sending(db, third, "2026-12-22"))
    # another class or day is free
    with pg() as db, db.begin():
        _to_sending(db, third, "2026-12-23")
    assert _status(pg, third) == "sending"


def test_class_slot_is_per_scope(pg, env) -> None:  # noqa: F811
    unlinked = unlinked_session_factory(pg)
    with unlinked() as db, db.begin():
        source = ExternalDataSource(key="spacetrack", name="Space-Track")
        db.add(source)
        db.flush()
        db.add(ExternalDataSourceAccountScope(
            external_data_source_id=source.id,
            account_scope_id=_scope_id(db, "spacetrack")))
        spacetrack_id = source.id
    other_run = _run(pg, spacetrack_id)
    with pg() as db, db.begin():
        mine = _insert_request(db, env["source"], env["run"], request_class="satcat")
        theirs = _insert_request(db, spacetrack_id, other_run,
                                 request_class="satcat")
        _to_sending(db, mine, "2026-12-22")
        _to_sending(db, theirs, "2026-12-22")
    assert _status(pg, theirs) == "sending"


def test_orm_reads_requests_with_viewonly_relationships(pg, env) -> None:  # noqa: F811
    previous = _request_in(pg, env["source"], env["run"], "unknown")
    with pg() as db, db.begin():
        retry_id = _retry(db, env, previous, "administrator")
    from sqlalchemy.orm import selectinload
    with pg() as db:
        request = db.scalars(
            select(ExternalApiRequest)
            .options(selectinload(ExternalApiRequest.retry_of),
                     selectinload(ExternalApiRequest.import_run))
            .where(ExternalApiRequest.id == retry_id)
        ).one()
        assert request.retry_of.id == previous
        assert request.import_run.id == env["run"]
        assert request.parameters == {}


# --- Auth events ------------------------------------------------------------


@pytest.fixture
def auth(pg, env):  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"], "completed")
    with pg() as db, db.begin():
        user_id = db.execute(text(
            "INSERT INTO users (email, password_hash) "
            "VALUES ('admin@example.test', 'x') RETURNING id")).scalar_one()
    return {**env, "request": request_id, "user": user_id}


ADMIN_EVENT = {
    "event_type": "auth_block_cleared",
    "reason_category": "administrator_unblock",
    "reason": "credentials rotated",
    "actor_type": "administrator",
    "import_run_id": None,
    "external_api_request_id": None,
}


def test_auth_event_system_and_administrator(pg, auth) -> None:  # noqa: F811
    with pg() as db, db.begin():
        _auth_event(db, auth, auth["request"])
        _auth_event(db, auth, None, **ADMIN_EVENT, actor_user_id=auth["user"])
    assert _count(pg, "external_api_auth_events") == 2


def test_pg_a8_administrator_needs_a_known_user(pg, auth) -> None:  # noqa: F811
    _expect(pg, CHECK, lambda db: _auth_event(db, auth, None, **ADMIN_EVENT))
    _expect(pg, FOREIGN_KEY, lambda db: _auth_event(
        db, auth, None, **ADMIN_EVENT, actor_user_id=999_999))
    _expect(pg, CHECK, lambda db: _auth_event(
        db, auth, auth["request"], actor_user_id=auth["user"]))


PAIRS = [(event, category) for event, categories in AUTH_REASON_CATEGORIES.items()
         for category in categories]


@pytest.mark.parametrize(("event_type", "category"), PAIRS)
def test_pg_a9_listed_pairs_are_accepted(pg, auth, event_type, category) -> None:  # noqa: F811
    with pg() as db, db.begin():
        if event_type == "auth_block_cleared":
            _auth_event(db, auth, None, **{**ADMIN_EVENT, "reason_category": category},
                        actor_user_id=auth["user"])
        else:
            _auth_event(db, auth, auth["request"], event_type=event_type,
                        reason_category=category)


CROSS_PAIRS = [
    (event, category)
    for event in AUTH_REASON_CATEGORIES
    for other, categories in AUTH_REASON_CATEGORIES.items() if other != event
    for category in categories
] + [(event, "something_else") for event in AUTH_REASON_CATEGORIES]


@pytest.mark.parametrize(("event_type", "category"), CROSS_PAIRS)
def test_pg_a9_other_pairs_are_refused(pg, auth, event_type, category) -> None:  # noqa: F811
    if event_type == "auth_block_cleared":
        work = lambda db: _auth_event(  # noqa: E731
            db, auth, None, **{**ADMIN_EVENT, "reason_category": category},
            actor_user_id=auth["user"])
    else:
        work = lambda db: _auth_event(  # noqa: E731
            db, auth, auth["request"], event_type=event_type,
            reason_category=category)
    _expect(pg, CHECK, work)


def test_auth_event_shape_and_reason(pg, auth) -> None:  # noqa: F811
    user = auth["user"]
    _expect(pg, CHECK, lambda db: _auth_event(db, auth, None))  # system without request
    _expect(pg, CHECK, lambda db: _auth_event(
        db, auth, auth["request"], **{**ADMIN_EVENT, "external_api_request_id":
                                      auth["request"]}, actor_user_id=user))
    _expect(pg, CHECK, lambda db: _auth_event(
        db, auth, None, **{**ADMIN_EVENT, "reason": "   "}, actor_user_id=user))
    _expect(pg, CHECK, lambda db: _auth_event(
        db, auth, None, **{**ADMIN_EVENT, "reason": None}, actor_user_id=user))
    _expect(pg, CHECK, lambda db: _auth_event(
        db, auth, auth["request"], event_type="auth_logout"))
    _expect(pg, CHECK, lambda db: _auth_event(
        db, auth, auth["request"], reason="x" * 1001))
    with pg() as db, db.begin():
        _auth_event(db, auth, auth["request"], reason="x" * 1000)


def test_auth_event_request_and_run_of_the_same_source(pg, auth) -> None:  # noqa: F811
    other = _create_source(pg, "source_b")
    other_run = _run(pg, other)
    other_request = _request_in(pg, other, other_run, "completed")
    _expect(pg, FOREIGN_KEY, lambda db: _auth_event(db, auth, other_request))
    _expect(pg, FOREIGN_KEY, lambda db: _auth_event(
        db, auth, auth["request"], import_run_id=other_run))


# --- Catalog import outcomes ------------------------------------------------


@pytest.fixture
def catalog(pg, env):  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"], "completed", records=2)
    return {**env, "request": request_id}


def test_pg_s1_validated_with_running_run_is_refused_at_commit(pg, catalog) -> None:  # noqa: F811
    _expect(pg, CHECK, lambda db: _outcome(
        db, catalog["source"], catalog["run"], catalog["request"], **VALIDATED),
        commit=True)
    assert _count(pg, "external_catalog_import_outcomes") == 0


@pytest.mark.parametrize("status", ["completed", "completed_with_warnings"])
def test_pg_s2_validated_with_completed_run(pg, catalog, status) -> None:  # noqa: F811
    from app.schemas.ingestion import ImportRunCompletion
    with pg() as db, db.begin():
        _outcome(db, catalog["source"], catalog["run"], catalog["request"], **VALIDATED)
        ImportRunService(db).complete_import_run(
            catalog["run"], ImportRunCompletion(status=status))
    assert _count(pg, "external_catalog_import_outcomes") == 1


def test_pg_s3_not_validated_needs_a_failed_run(pg, catalog) -> None:  # noqa: F811
    def work(db):
        _outcome(db, catalog["source"], catalog["run"], catalog["request"],
                 **NOT_VALIDATED_CASE_1)
        _complete_run(db, catalog["run"])

    _expect(pg, CHECK, work, commit=True)
    with pg() as db, db.begin():
        _outcome(db, catalog["source"], catalog["run"], catalog["request"],
                 **NOT_VALIDATED_CASE_1)
        _fail_run(db, catalog["run"])
    assert _count(pg, "external_catalog_import_outcomes") == 1


def test_pg_s4_one_outcome_per_request(pg, catalog) -> None:  # noqa: F811
    def work(db):
        _outcome(db, catalog["source"], catalog["run"], catalog["request"],
                 **NOT_VALIDATED_CASE_1)
        _outcome(db, catalog["source"], catalog["run"], catalog["request"],
                 **NOT_VALIDATED_CASE_1)

    _expect(pg, UNIQUE, work)


@pytest.mark.parametrize("final", [None, "sending", "transport_error", "unknown",
                                   "not_sent"])
def test_outcome_needs_a_completed_request(pg, env, final) -> None:  # noqa: F811
    request_id = _request_in(pg, env["source"], env["run"], final, delivered=True)

    def work(db):
        _outcome(db, env["source"], env["run"], request_id, **NOT_VALIDATED_CASE_1)
        _fail_run(db, env["run"])

    _expect(pg, CHECK, work, commit=True)


def test_outcome_and_rejected_row_belong_to_their_run_and_source(pg, catalog) -> None:  # noqa: F811
    second_run = _run(pg, catalog["source"], "second")
    other = _create_source(pg, "source_b")
    other_run = _run(pg, other)
    for writer in (_outcome, _rejected):
        fields = NOT_VALIDATED_CASE_1 if writer is _outcome else {}
        # request of another run
        _expect(pg, FOREIGN_KEY, lambda db, w=writer, f=fields: w(
            db, catalog["source"], second_run, catalog["request"], **f))
        # run of another source
        _expect(pg, FOREIGN_KEY, lambda db, w=writer, f=fields: w(
            db, other, catalog["run"], catalog["request"], **f))


OUTCOME_VIOLATIONS = [
    {**VALIDATED, "outcome_case": 2},
    {**VALIDATED, "rule_8": "failed"},
    {**NOT_VALIDATED_CASE_1, "outcome_case": 4},
    {**NOT_VALIDATED_CASE_1, "records_received": 0},
    {**NOT_VALIDATED_CASE_1, "rule_1": "passed", "rule_2": "passed"},
    {**NOT_VALIDATED_CASE_1, "rule_3": "passed"},
    {**NOT_VALIDATED_CASE_1, "rule_2": "failed"},                 # rule dependency
    {**VALIDATED, "baseline_status": "not_validated", "outcome_case": 2},  # no failure
    {**VALIDATED, "baseline_status": "not_validated", "outcome_case": 2,
     "rule_3": "failed"},                                          # 4-6 evaluated
    {**VALIDATED, "baseline_status": "not_validated", "outcome_case": 3},
    {**VALIDATED, "records_validated": 1},
    {**VALIDATED, "data_length": 3},
    {**VALIDATED, "records_received": None},
    {**VALIDATED, "metadata_total": -1},
    {**VALIDATED, "metadata_limit_offset": -1},
    {**VALIDATED, "rule_4": "skipped"},
    {**VALIDATED, "import_kind": "delta"},
    {**VALIDATED, "rule_set_version": 0},
    {**VALIDATED, "extra_metadata_keys": '{"a": 1}'},
]


@pytest.mark.parametrize("fields", OUTCOME_VIOLATIONS)
def test_outcome_checks(pg, catalog, fields) -> None:  # noqa: F811
    _expect(pg, CHECK, lambda db: _outcome(
        db, catalog["source"], catalog["run"], catalog["request"], **fields))


@pytest.mark.parametrize("fields", [
    {**VALIDATED, "baseline_status": "not_validated", "outcome_case": 2,
     "rule_4": "failed"},
    {**VALIDATED, "baseline_status": "not_validated", "outcome_case": 2,
     "rule_3": "failed", "rule_4": "not_evaluated", "rule_5": "not_evaluated",
     "rule_6": "not_evaluated"},
    {**VALIDATED, "baseline_status": "not_validated", "outcome_case": 3,
     "rule_7": "failed", "records_validated": 1, "records_rejected": 1,
     "metadata_total": 2, "extra_metadata_keys": '["EXTRA"]'},
    {**NOT_VALIDATED_CASE_1, "rule_1": "passed", "rule_2": "failed"},
])
def test_outcome_not_validated_cases_are_accepted(pg, catalog, fields) -> None:  # noqa: F811
    with pg() as db, db.begin():
        _outcome(db, catalog["source"], catalog["run"], catalog["request"], **fields)
        _fail_run(db, catalog["run"])


# --- Rejected records -------------------------------------------------------


def test_rejected_record_constraints(pg, catalog) -> None:  # noqa: F811
    ids = (catalog["source"], catalog["run"], catalog["request"])
    with pg() as db, db.begin():
        _rejected(db, *ids, row_position=0)
        _rejected(db, *ids, row_position=1, rejection_category="row_not_object",
                  row_excerpt='{"json_type": "array"}', norad_cat_id_raw="x" * 50)
    _expect(pg, UNIQUE, lambda db: _rejected(db, *ids, row_position=0))
    for fields in ({"row_position": -1}, {"rejection_category": "too_old"},
                   {"description": "  "}, {"row_excerpt": "[1]"},
                   {"row_excerpt": '"x"'}):
        _expect(pg, CHECK, lambda db, f=fields: _rejected(
            db, *ids, **{"row_position": 9, **f}))
    with pg() as db:
        with pytest.raises(DataError):
            _rejected(db, *ids, row_position=9, norad_cat_id_raw="x" * 51)
        db.rollback()


def test_rejected_record_excerpt_size_limit(pg, catalog) -> None:  # noqa: F811
    ids = (catalog["source"], catalog["run"], catalog["request"])

    def excerpt(total: int) -> str:
        value = json.dumps({"k": "x" * (total - len('{"k": ""}'))})
        assert len(value) == total
        return value

    with pg() as db, db.begin():
        _rejected(db, *ids, row_position=0, row_excerpt=excerpt(8192))
        size = db.execute(text(
            "SELECT octet_length(row_excerpt::text) FROM "
            "external_catalog_rejected_records")).scalar_one()
    assert size == 8192
    _expect(pg, CHECK, lambda db: _rejected(
        db, *ids, row_position=1, row_excerpt=excerpt(8193)))
