"""Migration e3b8d1f5a7c2 (external API register): MIG-1 ... MIG-8.

Runs the migration modules' own ``upgrade()``/``downgrade()`` inside
temporary schemas of the isolated test database (TEST_DATABASE_URL, see
tests/postgres_test_database.py), never through alembic/env.py (which
reads the application settings). Each schema gets the ``users`` table
(target of the auth-event FK) and the foundation revision d9a4f2c6b8e1
first. MIG-8 is the unchanged test_ingestion_migration.py.
"""

import importlib.util
import re
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError

from app.database import Base
from app.models.user import User
from ingestion_support import temporary_schema

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"
FOUNDATION_PATH = VERSIONS / "d9a4f2c6b8e1_add_ingestion_foundation.py"
MIGRATION_PATH = VERSIONS / "e3b8d1f5a7c2_add_external_api_register.py"

NEW_TABLES = {
    "external_api_account_scopes",
    "external_data_source_account_scopes",
    "external_api_requests",
    "external_api_auth_events",
    "external_catalog_import_outcomes",
    "external_catalog_rejected_records",
}
NEW_FUNCTIONS = {
    "external_data_sources_require_account_scope",
    "external_api_requests_guard_insert",
    "external_api_requests_guard_update",
    "external_catalog_import_outcomes_check_run",
}
FOUNDATION_FUNCTIONS = {"ingestion_prevent_modification", "import_runs_guard_update"}
SEED_SCOPES = {
    "spacetrack": "Space-Track",
    "launch_library_2_production": "Launch Library 2 (production)",
    "launch_library_2_development": "Launch Library 2 (development)",
}
APPEND_ONLY = (
    "external_api_account_scopes",
    "external_data_source_account_scopes",
    "external_api_auth_events",
    "external_catalog_import_outcomes",
    "external_catalog_rejected_records",
)
NEW_TRIGGERS = (
    {("external_data_sources", "trg_external_data_sources_require_account_scope")}
    | {(t, f"trg_{t}_immutable") for t in APPEND_ONLY}
    | {(t, f"trg_{t}_no_truncate") for t in APPEND_ONLY}
    | {("external_api_requests", f"trg_external_api_requests_{name}")
       for name in ("guard_insert", "guard_update", "no_delete", "no_truncate")}
    | {("external_catalog_import_outcomes",
        "trg_external_catalog_import_outcomes_check_run")}
)
FOUNDATION_TRIGGERS = {
    ("import_runs", "trg_import_runs_guard_update"),
    ("external_record_payloads", "trg_external_record_payloads_immutable"),
    ("external_record_payloads", "trg_external_record_payloads_no_truncate"),
    ("external_record_observations", "trg_external_record_observations_immutable"),
    ("external_record_observations", "trg_external_record_observations_no_truncate"),
}
LOCK_WAIT_TIMEOUT = 15.0


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


foundation = _load(FOUNDATION_PATH, "foundation_migration")
migration = _load(MIGRATION_PATH, "external_api_register_migration")


def _run(connection: Connection, function) -> None:
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        function()


def _tables(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names()) & NEW_TABLES


def _functions(connection: Connection) -> set[str]:
    return set(connection.execute(text(
        "SELECT proname FROM pg_proc "
        "WHERE pronamespace = current_schema()::regnamespace")).scalars())


def _triggers(connection: Connection) -> set[tuple[str, str]]:
    rows = connection.execute(text(
        "SELECT c.relname, t.tgname FROM pg_trigger t "
        "JOIN pg_class c ON c.oid = t.tgrelid "
        "WHERE NOT t.tgisinternal "
        "AND c.relnamespace = current_schema()::regnamespace"))
    return {tuple(row) for row in rows}


def _scopes(connection: Connection) -> dict[str, str]:
    return dict(connection.execute(text(
        "SELECT key, name FROM external_api_account_scopes")).all())


def _state(connection: Connection) -> tuple:
    """Everything a refused migration step must leave unchanged."""
    tables = _tables(connection)
    counts = {
        table: connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
        for table in sorted(tables | {"external_data_sources", "import_runs"})
    }
    return (tables, _functions(connection), _triggers(connection), counts)


def _add_source(connection: Connection, key: str) -> int:
    return connection.execute(
        text("INSERT INTO external_data_sources (key, name) "
             "VALUES (:key, :name) RETURNING id"),
        {"key": key, "name": key},
    ).scalar_one()


def _add_linked_source(connection: Connection, key: str, scope_key: str) -> int:
    source_id = _add_source(connection, key)
    connection.execute(
        text("INSERT INTO external_data_source_account_scopes "
             "(external_data_source_id, account_scope_id) "
             "SELECT :source, id FROM external_api_account_scopes WHERE key = :scope"),
        {"source": source_id, "scope": scope_key},
    )
    return source_id


@pytest.fixture
def schema_engine():
    """A temporary schema with ``users`` and the foundation revision."""
    with temporary_schema("external_api_migration") as engine:
        with engine.begin() as connection:
            Base.metadata.create_all(connection, tables=[User.__table__])
            _run(connection, foundation.upgrade)
        yield engine


@pytest.fixture
def upgraded(schema_engine) -> Engine:
    with schema_engine.begin() as connection:
        _run(connection, migration.upgrade)
    return schema_engine


# --- MIG-1 ------------------------------------------------------------------


def test_mig1_revision_chain_and_single_head() -> None:
    assert migration.revision == "e3b8d1f5a7c2"
    assert migration.down_revision == "d9a4f2c6b8e1"
    pattern = re.compile(r"""^down_revision[^=]*=\s*["']([0-9a-f]+)["']""", re.MULTILINE)
    children = [
        path.name for path in VERSIONS.glob("*.py")
        if (match := pattern.search(path.read_text())) and match.group(1) == "d9a4f2c6b8e1"
    ]
    assert children == [MIGRATION_PATH.name]
    revisions = re.compile(r"""^revision[^=]*=\s*["']([0-9a-f]+)["']""", re.MULTILINE)
    downs = {pattern.search(p.read_text()).group(1)
             for p in VERSIONS.glob("*.py") if pattern.search(p.read_text())}
    heads = {revisions.search(p.read_text()).group(1)
             for p in VERSIONS.glob("*.py")} - downs
    assert heads == {"e3b8d1f5a7c2"}


# --- MIG-2 / MIG-7 ----------------------------------------------------------


def test_mig2_upgrade_of_an_empty_installation(schema_engine) -> None:
    with schema_engine.begin() as connection:
        before_triggers = _triggers(connection)
        _run(connection, migration.upgrade)
        assert _tables(connection) == NEW_TABLES
        assert NEW_FUNCTIONS | FOUNDATION_FUNCTIONS <= _functions(connection)
        assert _triggers(connection) == before_triggers | NEW_TRIGGERS
        assert before_triggers == FOUNDATION_TRIGGERS
        assert _scopes(connection) == SEED_SCOPES
        assert connection.execute(text(
            "SELECT count(*) FROM external_data_source_account_scopes")).scalar_one() == 0
        deferred = connection.execute(text(
            "SELECT tgdeferrable, tginitdeferred, tgconstraint <> 0 FROM pg_trigger "
            "WHERE tgname = 'trg_external_data_sources_require_account_scope'")).one()
        assert tuple(deferred) == (True, True, True)


def test_mig2_new_sources_need_a_scope_after_upgrade(upgraded) -> None:
    with pytest.raises(DBAPIError) as caught:
        with upgraded.begin() as connection:
            _add_source(connection, "lonely")
    assert caught.value.orig.sqlstate == "23000"
    with upgraded.begin() as connection:
        _add_linked_source(connection, "spacetrack", "spacetrack")
        assert connection.execute(text(
            "SELECT count(*) FROM external_data_sources")).scalar_one() == 1


def _catalog(connection: Connection) -> dict:
    """The new objects, normalised so that two schemas can be compared."""
    schema = connection.execute(text("SELECT current_schema()")).scalar_one()

    def rows(sql: str) -> list:
        return sorted(
            tuple(str(v).replace(f"{schema}.", "") for v in row)
            for row in connection.execute(text(sql), {"tables": list(NEW_TABLES)})
        )

    return {
        "columns": rows(
            "SELECT table_name, column_name, data_type, character_maximum_length, "
            "is_nullable, column_default FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = ANY(:tables)"),
        "constraints": rows(
            "SELECT conrelid::regclass::text, conname, contype, "
            "condeferrable, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE connamespace = current_schema()::regnamespace "
            "AND conrelid::regclass::text = ANY(:tables)"),
        "indexes": rows(
            "SELECT tablename, indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = current_schema() AND tablename = ANY(:tables)"),
        "triggers": rows(
            "SELECT tgname, pg_get_triggerdef(t.oid) FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE NOT t.tgisinternal "
            "AND c.relnamespace = current_schema()::regnamespace"),
        "functions": rows(
            "SELECT proname, prosrc FROM pg_proc "
            "WHERE pronamespace = current_schema()::regnamespace"),
    }


def test_mig2_migration_matches_the_models(upgraded) -> None:
    """The frozen SQL of the migration builds the same tables,
    constraints, indexes, triggers and functions as the models."""
    with upgraded.connect() as connection:
        from_migration = _catalog(connection)
    with temporary_schema("external_api_models") as engine:
        with engine.begin() as connection:
            Base.metadata.create_all(connection)
            from_models = _catalog(connection)
    assert from_migration["columns"] == from_models["columns"]
    assert from_migration["constraints"] == from_models["constraints"]
    assert from_migration["indexes"] == from_models["indexes"]
    new_trigger_names = {name for _, name in NEW_TRIGGERS}
    assert ([t for t in from_migration["triggers"] if t[0] in new_trigger_names]
            == [t for t in from_models["triggers"] if t[0] in new_trigger_names])

    def functions(catalog):
        return {name: " ".join(src.split()) for name, src in catalog["functions"]
                if name in NEW_FUNCTIONS}

    assert functions(from_migration) == functions(from_models)
    assert set(functions(from_migration)) == NEW_FUNCTIONS


# --- MIG-3 / MIG-4 ----------------------------------------------------------


def test_mig3_existing_sources_get_their_approved_scope(schema_engine) -> None:
    expected = {
        "launch_library_2": "launch_library_2_production",
        "launch_library_2_dev": "launch_library_2_development",
        "launch_library_2_dev_historical": "launch_library_2_development",
        "spacetrack": "spacetrack",
    }
    with schema_engine.begin() as connection:
        for key in expected:
            _add_source(connection, key)
    with schema_engine.begin() as connection:
        _run(connection, migration.upgrade)
        links = dict(connection.execute(text(
            "SELECT s.key, sc.key FROM external_data_source_account_scopes l "
            "JOIN external_data_sources s ON s.id = l.external_data_source_id "
            "JOIN external_api_account_scopes sc ON sc.id = l.account_scope_id")).all())
    assert links == expected


def test_mig4_unknown_source_key_fails_and_changes_nothing(schema_engine) -> None:
    with schema_engine.begin() as connection:
        _add_source(connection, "launch_library_2")
        _add_source(connection, "mystery_source")
        _add_source(connection, "another_one")
        before = _state(connection)
    with pytest.raises(RuntimeError) as caught:
        with schema_engine.begin() as connection:
            _run(connection, migration.upgrade)
    assert "another_one, mystery_source" in str(caught.value)
    assert "no default scope" in str(caught.value)
    with schema_engine.connect() as connection:
        assert _state(connection) == before
        assert _tables(connection) == set()


# --- MIG-5 ------------------------------------------------------------------


def test_mig5_downgrade_of_an_empty_installation(upgraded) -> None:
    with upgraded.begin() as connection:
        _run(connection, migration.downgrade)
        assert _tables(connection) == set()
        functions = _functions(connection)
        assert not functions & NEW_FUNCTIONS
        assert FOUNDATION_FUNCTIONS <= functions
        assert _triggers(connection) == FOUNDATION_TRIGGERS
    # the foundation downgrade succeeds afterwards
    with upgraded.begin() as connection:
        _run(connection, foundation.downgrade)
        assert not _functions(connection) & FOUNDATION_FUNCTIONS
        assert "external_data_sources" not in inspect(connection).get_table_names()


def test_upgrade_downgrade_upgrade_cycle(upgraded) -> None:
    with upgraded.begin() as connection:
        _run(connection, migration.downgrade)
    with upgraded.begin() as connection:
        _run(connection, migration.upgrade)
        assert _tables(connection) == NEW_TABLES
        assert _scopes(connection) == SEED_SCOPES


def test_mig7_deferred_trigger_present_after_upgrade_absent_after_downgrade(
    upgraded,
) -> None:
    trigger = ("external_data_sources",
               "trg_external_data_sources_require_account_scope")
    with upgraded.begin() as connection:
        assert trigger in _triggers(connection)
        _run(connection, migration.downgrade)
        assert trigger not in _triggers(connection)
    with upgraded.begin() as connection:  # sources without a scope again allowed
        _add_source(connection, "after_downgrade")


# --- MIG-6: refused downgrades ----------------------------------------------


def _expect_refused_downgrade(engine: Engine, *fragments: str) -> None:
    with engine.connect() as connection:
        before = _state(connection)
    with pytest.raises(RuntimeError) as caught:
        with engine.begin() as connection:
            _run(connection, migration.downgrade)
    for fragment in fragments:
        assert fragment in str(caught.value)
    assert "nothing was changed" in str(caught.value)
    with engine.connect() as connection:
        assert _state(connection) == before
        assert _scopes(connection).keys() >= SEED_SCOPES.keys()


def test_mig6_downgrade_with_a_registered_source(upgraded) -> None:
    with upgraded.begin() as connection:
        _add_linked_source(connection, "launch_library_2", "launch_library_2_production")
    _expect_refused_downgrade(upgraded, "external_data_source_account_scopes=1")


def test_mig6b_downgrade_with_an_extra_scope(upgraded) -> None:
    with upgraded.begin() as connection:
        connection.execute(text(
            "INSERT INTO external_api_account_scopes (key, name) "
            "VALUES ('extra_scope', 'Extra')"))
    _expect_refused_downgrade(upgraded, "extra_scope")


def _source_run_request(connection: Connection, *, completed: bool) -> dict:
    source = _add_linked_source(connection, "spacetrack", "spacetrack")
    run = connection.execute(text(
        "INSERT INTO import_runs (external_data_source_id, attempt, status, "
        "trigger_type, started_at, heartbeat_at) VALUES (:s, 1, 'running', "
        "'manual', clock_timestamp(), clock_timestamp()) RETURNING id"),
        {"s": source}).scalar_one()
    request = connection.execute(text(
        "INSERT INTO external_api_requests (external_data_source_id, "
        "import_run_id, account_scope_id, request_class, request_type) "
        "SELECT :s, :r, account_scope_id, 'general', 'satcat_full' "
        "FROM external_data_source_account_scopes WHERE external_data_source_id = :s "
        "RETURNING id"), {"s": source, "r": run}).scalar_one()
    if completed:
        connection.execute(text(
            "UPDATE external_api_requests SET status = 'sending', "
            "sending_started_at = clock_timestamp() WHERE id = :id"), {"id": request})
        connection.execute(text(
            "UPDATE external_api_requests SET status = 'completed', "
            "finished_at = clock_timestamp(), http_status = 200, "
            "response_body_status = 'complete' WHERE id = :id"), {"id": request})
    return {"source": source, "run": run, "request": request}


def _fill(connection: Connection, table: str) -> None:
    if table == "external_data_source_account_scopes":
        _add_linked_source(connection, "spacetrack", "spacetrack")
        return
    ids = _source_run_request(connection, completed=table != "external_api_requests")
    if table == "external_api_auth_events":
        connection.execute(text(
            "INSERT INTO external_api_auth_events (external_data_source_id, "
            "import_run_id, external_api_request_id, event_type, reason_category, "
            "actor_type) VALUES (:source, :run, :request, 'auth_success', "
            "'whoami_logged_in_true', 'system')"), ids)
    elif table == "external_catalog_rejected_records":
        connection.execute(text(
            "INSERT INTO external_catalog_rejected_records (external_data_source_id, "
            "import_run_id, external_api_request_id, row_position, "
            "rejection_category, description, row_excerpt) VALUES (:source, :run, "
            ":request, 0, 'row_not_object', 'not an object', "
            "'{\"json_type\": \"array\"}')"), ids)
    elif table == "external_catalog_import_outcomes":
        connection.execute(text(
            "INSERT INTO external_catalog_import_outcomes (external_data_source_id, "
            "import_run_id, external_api_request_id, import_kind, rule_set_version, "
            "rule_1, rule_2, rule_3, rule_4, rule_5, rule_6, rule_7, rule_8, "
            "outcome_case, baseline_status) VALUES (:source, :run, :request, "
            "'first_baseline', 1, 'failed', 'not_evaluated', 'not_evaluated', "
            "'not_evaluated', 'not_evaluated', 'not_evaluated', 'not_evaluated', "
            "'not_evaluated', 1, 'not_validated')"), ids)
        connection.execute(text(
            "UPDATE import_runs SET status = 'failed', completed_at = clock_timestamp(), "
            "error_category = 'validation_error', error_summary = 'x' WHERE id = :run"),
            ids)


@pytest.mark.parametrize("table", migration.OPERATIONAL_TABLES)
def test_mig6c_downgrade_with_a_row_in_an_operational_table(upgraded, table) -> None:
    with upgraded.begin() as connection:
        _fill(connection, table)
    _expect_refused_downgrade(upgraded, f"{table}=1")


# --- MIG-6d / MIG-6e: concurrency -------------------------------------------


def _pid(connection: Connection) -> int:
    return connection.execute(text("SELECT pg_backend_pid()")).scalar_one()


def _wait_until_blocked(engine: Engine, pid: int, future: Future) -> None:
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    with engine.connect() as monitor:
        while time.monotonic() < deadline:
            if future.done():
                future.result()
                pytest.fail("the concurrent statement did not wait")
            waiting = monitor.execute(text(
                "SELECT wait_event_type = 'Lock' FROM pg_stat_activity "
                "WHERE pid = :pid"), {"pid": pid}).scalar()
            monitor.rollback()
            if waiting:
                return
            time.sleep(0.02)
    pytest.fail("timed out waiting for the concurrent statement to block")


def _in_thread(engine: Engine, work, pids: list[int]):
    def target():
        with engine.begin() as connection:
            pids.append(_pid(connection))
            return work(connection)
    return target


def _first_pid(pids: list[int]) -> int:
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    while not pids:
        if time.monotonic() > deadline:
            pytest.fail("background connection did not start")
        time.sleep(0.01)
    return pids[0]


@pytest.mark.parametrize("writer_commits", [True, False])
def test_mig6d_downgrade_waits_for_an_open_link_insert(upgraded, writer_commits) -> None:
    pids: list[int] = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        writer = upgraded.connect()
        transaction = writer.begin()
        try:
            _add_linked_source(writer, "spacetrack", "spacetrack")
            future = pool.submit(_in_thread(
                upgraded, lambda c: _run(c, migration.downgrade), pids))
            _wait_until_blocked(upgraded, _first_pid(pids), future)
            if writer_commits:
                transaction.commit()
            else:
                transaction.rollback()
        finally:
            writer.close()
        if writer_commits:
            with pytest.raises(RuntimeError, match="external_data_source_account_scopes=1"):
                future.result(timeout=LOCK_WAIT_TIMEOUT)
        else:
            future.result(timeout=LOCK_WAIT_TIMEOUT)
    with upgraded.connect() as connection:
        assert bool(_tables(connection)) is writer_commits


def test_mig6e_insert_waits_for_the_downgrade_and_then_fails(upgraded) -> None:
    pids: list[int] = []

    def insert(connection: Connection) -> None:
        connection.execute(text(
            "INSERT INTO external_api_account_scopes (key, name) "
            "VALUES ('late_scope', 'Late')"))

    with ThreadPoolExecutor(max_workers=1) as pool:
        with upgraded.begin() as connection:
            _run(connection, migration.downgrade)  # holds the locks until commit
            future = pool.submit(_in_thread(upgraded, insert, pids))
            _wait_until_blocked(upgraded, _first_pid(pids), future)
        with pytest.raises(DBAPIError) as caught:
            future.result(timeout=LOCK_WAIT_TIMEOUT)
    assert caught.value.orig.sqlstate == "42P01"  # undefined_table
    with upgraded.connect() as connection:
        assert _tables(connection) == set()
