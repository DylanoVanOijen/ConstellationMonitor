"""Migration d9a4f2c6b8e1: upgrade, guarded downgrade and re-upgrade.

Runs the migration module's own ``upgrade()``/``downgrade()`` inside a
temporary schema of the isolated test database (TEST_DATABASE_URL, see
tests/ingestion_support.py). The full Alembic chain is checked
separately with the alembic CLI against the isolated database.
"""

import importlib.util
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from ingestion_support import temporary_schema


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "d9a4f2c6b8e1_add_ingestion_foundation.py"
)
INGESTION_TABLES = {
    "external_data_sources",
    "import_runs",
    "external_records",
    "external_record_payloads",
    "external_record_observations",
}
FUNCTIONS = {"ingestion_prevent_modification", "import_runs_guard_update"}


def _load_migration():
    spec = importlib.util.spec_from_file_location("ingestion_migration", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(connection, function) -> None:
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        function()


def _tables(connection) -> set[str]:
    return set(inspect(connection).get_table_names()) & INGESTION_TABLES


def _functions(connection) -> set[str]:
    rows = connection.execute(
        text(
            "SELECT proname FROM pg_proc "
            "WHERE pronamespace = current_schema()::regnamespace"
        )
    )
    return {row[0] for row in rows} & FUNCTIONS


@pytest.fixture
def schema_engine():
    with temporary_schema("ingestion_migration") as engine:
        yield engine


def test_migration_revision_chain() -> None:
    migration = _load_migration()
    assert migration.revision == "d9a4f2c6b8e1"
    assert migration.down_revision == "c8d2e4f6a1b3"


def test_upgrade_then_downgrade_of_an_empty_installation(schema_engine) -> None:
    migration = _load_migration()
    with schema_engine.begin() as connection:
        _run(connection, migration.upgrade)
        assert _tables(connection) == INGESTION_TABLES
        assert _functions(connection) == FUNCTIONS
        triggers = {
            row[0]
            for row in connection.execute(
                text(
                    "SELECT tgname FROM pg_trigger t "
                    "JOIN pg_class c ON c.oid = t.tgrelid "
                    "WHERE c.relnamespace = current_schema()::regnamespace "
                    "AND NOT t.tgisinternal"
                )
            )
        }
        assert triggers == {
            "trg_import_runs_guard_update",
            "trg_external_record_payloads_immutable",
            "trg_external_record_payloads_no_truncate",
            "trg_external_record_observations_immutable",
            "trg_external_record_observations_no_truncate",
        }

    with schema_engine.begin() as connection:
        _run(connection, migration.downgrade)
        assert _tables(connection) == set()
        assert _functions(connection) == set()

    # Upgrade again after the downgrade.
    with schema_engine.begin() as connection:
        _run(connection, migration.upgrade)
        assert _tables(connection) == INGESTION_TABLES


def _insert_history(connection) -> None:
    connection.execute(
        text(
            "INSERT INTO external_data_sources (key, name) "
            "VALUES ('spacetrack', 'Space-Track')"
        )
    )
    connection.execute(
        text(
            "INSERT INTO import_runs (external_data_source_id, trigger_type, "
            "status, started_at, heartbeat_at) "
            "VALUES (1, 'manual', 'running', now(), now())"
        )
    )
    connection.execute(
        text(
            "INSERT INTO external_records (external_data_source_id, "
            "entity_type, external_id, first_seen_at, last_seen_at) "
            "VALUES (1, 'gp', '1001', now(), now())"
        )
    )
    connection.execute(
        text(
            "INSERT INTO external_record_payloads (external_data_source_id, "
            "external_record_id, payload, payload_hash) "
            "VALUES (1, 1, '{}'::jsonb, repeat('a', 64))"
        )
    )
    connection.execute(
        text(
            "INSERT INTO external_record_observations (external_data_source_id, "
            "external_record_id, external_record_payload_id, import_run_id, "
            "retrieved_at) VALUES (1, 1, 1, 1, now())"
        )
    )


def test_downgrade_is_refused_when_ingestion_data_exists(schema_engine) -> None:
    migration = _load_migration()
    with schema_engine.begin() as connection:
        _run(connection, migration.upgrade)
        _insert_history(connection)

    with schema_engine.connect() as connection:
        with pytest.raises(RuntimeError) as exc_info:
            with connection.begin():
                _run(connection, migration.downgrade)
    message = str(exc_info.value)
    assert "Refusing to downgrade d9a4f2c6b8e1" in message
    assert "external_record_observations=1" in message
    assert "external_data_sources=1" in message

    # Nothing was dropped or deleted.
    with schema_engine.connect() as connection:
        assert _tables(connection) == INGESTION_TABLES
        assert _functions(connection) == FUNCTIONS
        for table in INGESTION_TABLES:
            assert connection.execute(
                text(f"SELECT count(*) FROM {table}")
            ).scalar_one() == 1


def test_downgrade_is_refused_for_a_single_registered_source(schema_engine) -> None:
    migration = _load_migration()
    with schema_engine.begin() as connection:
        _run(connection, migration.upgrade)
        connection.execute(
            text("INSERT INTO external_data_sources (key, name) VALUES ('x', 'X')")
        )
    with schema_engine.connect() as connection:
        with pytest.raises(RuntimeError, match="external_data_sources=1"):
            with connection.begin():
                _run(connection, migration.downgrade)
