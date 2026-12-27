"""Shared fixtures for the ingestion PostgreSQL tests.

The database comes exclusively from ``postgres_test_database`` (the
validated ``TEST_DATABASE_URL``): skipped without it, refused when it
does not demonstrably point to an isolated test database. Each test gets
its own schema, dropped afterwards.

Run timestamps come from the database clock (decisions 69, 78), so tests
never compare them with a fake application clock: they read
``clock_timestamp()`` before and after a call (``db_clock``), and they
prepare stale runs with a raw ``INSERT`` relative to the database clock
(``insert_running_run``; inserts are not guarded, while an ``UPDATE`` may
not move a heartbeat back).

Every data source needs an account-scope link at commit (deferred
trigger, phase 3.5.3). ``create_data_source`` writes it from the
required ``account_scope_key`` (WP3); the fixture only seeds the scopes,
so a source inserted any other way is refused at commit.
"""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import Engine, insert, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.database import Base
from app.ingestion.engine import create_ingestion_engine
from app.models.external_api import ExternalApiAccountScope
from postgres_test_database import (
    isolated_test_database_url,
    temporary_postgres_schema,
    verify_connected_database,
)

# Kept as an alias for the ingestion test modules.
temporary_schema = temporary_postgres_schema


# Account scopes seeded into every test schema (section 4.6 of the
# implementation design): the three production scopes plus test_scope.
TEST_ACCOUNT_SCOPES: tuple[tuple[str, str], ...] = (
    ("spacetrack", "Space-Track"),
    ("launch_library_2_production", "Launch Library 2 (production)"),
    ("launch_library_2_development", "Launch Library 2 (development)"),
    ("test_scope", "Test scope"),
)


def seed_account_scopes(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            insert(ExternalApiAccountScope),
            [{"key": key, "name": name} for key, name in TEST_ACCOUNT_SCOPES],
        )


@pytest.fixture
def pg() -> Iterator[sessionmaker[Session]]:
    """A session factory on a fresh schema built from the models, with
    the test account scopes seeded. Nothing links a data source
    automatically: ``create_data_source(..., account_scope_key=...)``
    does, anything else is refused at commit by the deferred trigger."""
    with temporary_postgres_schema("ingestion_test") as engine:
        Base.metadata.create_all(bind=engine)
        seed_account_scopes(engine)
        yield sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def ingestion_pg() -> Iterator[sessionmaker[Session]]:
    """As ``pg``, but bound to the separate ingestion engine (WP6b.1;
    implementation design 6.11.9.6): every test that runs the LL2 importer
    uses it, because the importer refuses any other engine. The engine is
    built with ``create_ingestion_engine`` on the isolated test database
    (never from ``DB_*``) with the temporary schema as ``search_path``, and
    with the current settings, as the importer compares them; it is
    verified on connect and disposed before the schema is dropped."""
    with temporary_postgres_schema("ingestion_test") as schema_engine:
        Base.metadata.create_all(bind=schema_engine)
        seed_account_scopes(schema_engine)
        with schema_engine.connect() as connection:
            schema = connection.scalar(text("SELECT current_schema()"))
        url = isolated_test_database_url()
        engine = create_ingestion_engine(
            get_settings(), url=url, extra_options=[f"-csearch_path={schema}"])
        try:
            with engine.connect() as connection:
                verify_connected_database(connection, url)
            yield sessionmaker(bind=engine, autoflush=False)
        finally:
            engine.dispose()


def unlinked_session_factory(pg: sessionmaker[Session]) -> sessionmaker[Session]:
    """A separate session factory on the same schema, for tests that
    insert data sources and links by hand (PG-T*). Since WP3 the ``pg``
    sessions add no link either; the name is kept for those tests."""
    return sessionmaker(bind=pg.kw["bind"], autoflush=False)


def db_clock(pg: sessionmaker[Session]) -> datetime:
    """The database clock (``clock_timestamp()``), read in its own
    short transaction."""
    with pg() as db:
        value = db.execute(text("SELECT clock_timestamp()")).scalar_one()
        db.rollback()
    return value.astimezone(timezone.utc)


def insert_running_run(
    db: Session,
    source_id: int,
    heartbeat_age: timedelta,
    *,
    run_key: str | None = None,
    records_received: int = 0,
    records_created: int = 0,
) -> int:
    """Insert a ``running`` run whose ``started_at`` and ``heartbeat_at``
    are ``clock_timestamp() - heartbeat_age``. Flushes nothing else; the
    caller commits."""
    return db.execute(
        text(
            "WITH c AS (SELECT clock_timestamp() - :age AS t) "
            "INSERT INTO import_runs (external_data_source_id, run_key, "
            "attempt, status, trigger_type, started_at, heartbeat_at, "
            "records_received, records_created) SELECT :source, :run_key, "
            "1, 'running', 'manual', c.t, c.t, :received, :created FROM c "
            "RETURNING id"
        ),
        {
            "source": source_id,
            "run_key": run_key,
            "age": heartbeat_age,
            "received": records_received,
            "created": records_created,
        },
    ).scalar_one()
