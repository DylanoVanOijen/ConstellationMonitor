"""Shared helpers for the WP6b.2 transaction-budget tests and the BG-9
measurement (phase 3.5.3, implementation design 6.11.9.2-6.11.9.8,
6.11.9.13 and 6.11.9.17).

Used by ``test_wp6b2_transaction_budget.py`` (the regular suite,
including the small BG-9 measurement ``test_bg9_measure_epsilon``) and
by the opt-in measurement ``test_wp6b2_bg9_measurement.py``
(``CM_BG9_REPETITIONS``). Both take the engine, the scratch tables and
the BG-9 measurement steps from here, so that the method of 6.11.9.2
point 7 exists only once.

The database comes exclusively from ``postgres_test_database`` through
the ``pg`` fixture of ``ingestion_support`` (isolated PostgreSQL 16 test
database, temporary schema). LL2 is never contacted: the autouse fixture
``no_real_client`` fails any test that creates a real client; a test
module activates it by importing it.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import Text, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.config import Settings
from app.ingestion.budget import sqlstate_of
from app.ingestion.engine import create_ingestion_engine
from app.ingestion.sources.launch_library_2.client import LL2Client
from postgres_test_database import isolated_test_database_url, verify_connected_database
from request_register_support import execute, scalar

# Small budgets so that the budget fires within seconds; they keep the
# relations of 6.11.9.12 (``W_stmt + I_idle <= W``, ``0 < I_idle < W_stmt``,
# ``L < L_imp <= W_stmt``).
SMALL_ENV = {
    "APP_ENV": "test",
    "INGESTION_TRANSACTION_BUDGET_SECONDS": "5",
    "INGESTION_STATEMENT_BUDGET_SECONDS": "3",
    "INGESTION_IDLE_IN_TRANSACTION_TIMEOUT_SECONDS": "2",
    "INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS": "2",
    "INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS": "1",
}
SMALL = Settings.from_env(SMALL_ENV)

# The budgets of the BG-9 measurement (6.11.9.17 (1)): ``W`` 3 s,
# ``W_stmt`` 2 s, ``I_idle`` 1 s, ``L_imp`` 2 s, ``L`` 1 s.
MEASURE_ENV = dict(SMALL_ENV, INGESTION_TRANSACTION_BUDGET_SECONDS="3",
                   INGESTION_STATEMENT_BUDGET_SECONDS="2",
                   INGESTION_IDLE_IN_TRANSACTION_TIMEOUT_SECONDS="1",
                   INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS="2")


@pytest.fixture(autouse=True)
def no_real_client(monkeypatch):
    """Any LL2Client created without a mock transport fails the test."""
    original = LL2Client.__init__

    def guarded(self, settings, *, transport=None, **kwargs):
        assert transport is not None, "a test tried to create a real LL2 client"
        original(self, settings, transport=transport, **kwargs)

    monkeypatch.setattr(LL2Client, "__init__", guarded)


# --- Engine and connections ---------------------------------------------------------------


def current_schema(pg) -> str:
    """The temporary schema of the ``pg`` fixture."""
    with pg() as db:
        return db.scalar(text("SELECT current_schema()"))


@contextmanager
def budget_engine(pg, settings: Settings = SMALL):
    """A marked ingestion engine with ``settings`` on the test schema."""
    url = isolated_test_database_url()
    engine = create_ingestion_engine(
        settings, url=url, extra_options=[f"-csearch_path={current_schema(pg)}"])
    try:
        with engine.connect() as connection:
            verify_connected_database(connection, url)
        yield engine
    finally:
        engine.dispose()


def backend_pid(connection) -> int:
    return connection.connection.dbapi_connection.info.backend_pid


@contextmanager
def held(pg, sql: str, **params) -> Iterator[Session]:
    """A session of the general test engine holding the lock of ``sql``."""
    holder = pg()
    holder.execute(text(sql), params)
    try:
        yield holder
    finally:
        holder.rollback()
        holder.close()


# --- Scratch tables ---------------------------------------------------------------------


class Scratch(DeclarativeBase):
    pass


class ScratchRow(Scratch):
    __tablename__ = "bg_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    v: Mapped[str] = mapped_column(Text, unique=True)


def create_scratch(pg) -> None:
    with pg() as db, db.begin():
        Scratch.metadata.create_all(bind=db.connection())


def deferred_trigger(pg, table: str, body: str) -> None:
    """A table ``table`` with a deferred constraint trigger that runs
    ``body`` at commit."""
    execute(pg, f"CREATE TABLE {table} (id int PRIMARY KEY)")
    execute(pg, f"CREATE FUNCTION {table}_fn() RETURNS trigger LANGUAGE plpgsql AS "
                f"$$ BEGIN {body} RETURN NULL; END $$")
    execute(pg, f"CREATE CONSTRAINT TRIGGER {table}_trg AFTER INSERT ON {table} "
                f"DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION {table}_fn()")


# --- BG-9: the measurement steps of 6.11.9.2 point 7 -----------------------------------------
#
# One function per sample. Each returns the raw value in seconds and the
# outcome; judging the outcome is left to the caller (the regular test
# asserts, the opt-in measurement classifies valid / failed / invalid).

BG9_FAST_TRIGGER_TABLE = "bg_fast_commit"
BG9_SLOW_TRIGGER_TABLE = "bg_slow_commit2"
BG9_LOCK_SQL = "SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE"
BG9_LOCK_PAUSE_SECONDS = 0.5
BG9_IDLE_POLL_SECONDS = 0.01
BG9_IDLE_GIVE_UP_SECONDS = 10
BG9_STATEMENTS_PER_MEAN = 200


def prepare_bg9(pg) -> None:
    """The scratch row of the lock wait and the two trigger tables."""
    create_scratch(pg)
    execute(pg, "INSERT INTO bg_rows (id, v) VALUES (1, 'a')")
    deferred_trigger(pg, BG9_FAST_TRIGGER_TABLE, "")
    deferred_trigger(pg, BG9_SLOW_TRIGGER_TABLE, "PERFORM pg_sleep(10);")


def commit_round_trip(engine, table: str | None, number: int) -> float:
    """(a) The ``COMMIT`` round trip (including the commit listener) after
    ``SELECT 1`` or, with ``table``, after an insert into a table with a
    deferred trigger. An error propagates."""
    with Session(engine) as db:
        if table:
            db.execute(text(f"INSERT INTO {table} VALUES (:n)"), {"n": number})
        else:
            db.execute(text("SELECT 1"))
        started = time.monotonic()
        db.commit()
        return time.monotonic() - started


def statement_overshoot(engine, w_stmt: float) -> tuple[float, Exception | None]:
    """(b) A statement longer than the remainder: client time minus
    ``W_stmt``, and the error it raised (``None``: it did not fail)."""
    with engine.connect() as connection:
        started = time.monotonic()
        try:
            connection.execute(text("SELECT pg_sleep(10)"))
            error = None
        except Exception as exc:  # noqa: BLE001 - returned to the caller
            error = exc
        value = time.monotonic() - started - w_stmt
        connection.rollback()
    return value, error


def lock_wait_overshoot(engine, w_stmt: float) -> tuple[float, Exception | None]:
    """(b) A lock wait beyond the remainder, while ``BG9_LOCK_SQL`` is held
    by another session (the caller holds it with ``held``): client time
    minus (``W_stmt`` - the preceding pause), and the error raised."""
    with engine.connect() as connection:
        connection.execute(text(f"SELECT pg_sleep({BG9_LOCK_PAUSE_SECONDS})"))
        started = time.monotonic()
        try:
            connection.execute(text(BG9_LOCK_SQL))
            error = None
        except Exception as exc:  # noqa: BLE001 - returned to the caller
            error = exc
        value = time.monotonic() - started - (w_stmt - BG9_LOCK_PAUSE_SECONDS)
        connection.rollback()
    return value, error


def commit_trigger_overshoot(engine, w_stmt: float, number: int) -> tuple[float, str]:
    """(b) A ``COMMIT`` with a slow deferred trigger: client time minus
    (``W_stmt`` - the server time already elapsed in the transaction), and
    the outcome (``"committed"`` or the SQLSTATE)."""
    with Session(engine) as db:
        db.execute(text(f"INSERT INTO {BG9_SLOW_TRIGGER_TABLE} VALUES (:n)"), {"n": number})
        started_tx = db.scalar(text("SELECT extract(epoch FROM clock_timestamp() "
                                    "- now())"))
        started = time.monotonic()
        try:
            db.commit()
            outcome = "committed"
        except SQLAlchemyError as exc:      # phase (a) since the BG-6 fix
            outcome = sqlstate_of(exc)
        # The overshoot beyond the remainder at COMMIT, whatever the outcome.
        return time.monotonic() - started - (w_stmt - float(started_tx)), outcome


def idle_overshoot(pg, engine, i_idle: float) -> tuple[float | None, Exception | None]:
    """(c) The overshoot of ``25P03`` beyond ``I_idle``: the time until the
    backend disappears from ``pg_stat_activity``, polled from another
    session, minus ``I_idle`` (``None``: still there after
    ``I_idle + BG9_IDLE_GIVE_UP_SECONDS``), and the error of the next
    statement on the ended session (``None``: it did not fail)."""
    with engine.connect() as connection:
        pid = backend_pid(connection)
        connection.execute(text("SELECT 1"))
        started = time.monotonic()
        value: float | None = None
        while scalar(pg, "SELECT count(*) FROM pg_stat_activity WHERE pid = :p", p=pid):
            time.sleep(BG9_IDLE_POLL_SECONDS)
            if time.monotonic() - started >= i_idle + BG9_IDLE_GIVE_UP_SECONDS:
                break
        else:
            value = time.monotonic() - started - i_idle
        try:
            connection.execute(text("SELECT 1"))
            follow_up = None
        except Exception as exc:  # noqa: BLE001 - returned to the caller
            follow_up = exc
    return value, follow_up


def per_statement(factory: Callable[[], Session]) -> float:
    """(d) The mean time of ``SELECT 1`` over ``BG9_STATEMENTS_PER_MEAN``
    statements in one transaction of ``factory``."""
    with factory() as db:
        started = time.monotonic()
        for _ in range(BG9_STATEMENTS_PER_MEAN):
            db.execute(text("SELECT 1"))
        elapsed = time.monotonic() - started
        db.rollback()
    return elapsed / BG9_STATEMENTS_PER_MEAN
