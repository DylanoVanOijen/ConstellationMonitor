"""WP6b.2: the transaction budget of the ingestion engine (implementation
design 6.11.9.2-6.11.9.8 and 6.11.9.13; WB-1 ... WB-6, WB-10 ... WB-12).

Test matrix of 6.11.9.13 for phase 6b.2: BG-1 ... BG-15, I-1, PG-G9,
PG-G3c, PG-G10, PG-G10r. Every PostgreSQL test runs on PostgreSQL 16, the
only supported version (6.10), on the isolated test database
(``TEST_DATABASE_URL``) in a temporary schema; LL2 is simulated, no real
request is made. Budgets are small (``W_stmt`` 3 s, ``I_idle`` 2 s,
``L_imp`` 2 s, ``L`` 1 s) so that the budget fires within seconds; the
values keep the relations of 6.11.9.12 (``W_stmt + I_idle <= W``,
``0 < I_idle < W_stmt``, ``L < L_imp <= W_stmt``).

Measurements (BG-9, BG-14 executemany, I-1) are collected in
``MEASUREMENTS`` and written as JSON to the path in the environment
variable ``CM_WP6B2_MEASUREMENTS`` when it is set. The shared helpers and
the BG-9 measurement steps live in ``transaction_budget_support``; the
opt-in BG-9 measurement with N repetitions is
``test_wp6b2_bg9_measurement.py`` (6.11.9.17 (9)).
"""

from __future__ import annotations

import dataclasses
import json
import os
import statistics
import threading
import time
from collections.abc import Callable
from datetime import timedelta

import httpx
import psycopg
import pytest
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    Table,
    bindparam,
    event,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.exc import (
    DBAPIError,
    IntegrityError,
    NoResultFound,
    OperationalError,
    SQLAlchemyError,
)
from sqlalchemy.orm import Session, sessionmaker

from app.config import ConfigurationError, Settings
from app.ingestion import budget as budget_module
from app.ingestion.budget import (
    COMMIT_DBAPI,
    COMMIT_PREPARING,
    IngestionBudgets,
    IngestionCommitPreparationError,
    IngestionExecutemanyRefused,
    WB4_CLOCK_TOLERANCE_MS,
    commit_phase_of,
    connection_lost,
    database_failure_summary,
    ingestion_budgets,
    install_transaction_budget,
    installed_budget,
    is_budget_cancel,
    sqlstate_of,
)
from app.ingestion.engine import (
    MARKER_KEY,
    MARKER_VERSION,
    check_ingestion_session_factory,
    create_ingestion_engine,
)
from app.ingestion.registry import AdapterRegistry
from app.ingestion.requests import RequestRegisterBudgetExceeded
from app.ingestion.requests.errors import (
    RequestRegisterLockTimeout,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.register import RequestRegister
from app.ingestion.requests.run_termination import STEP_FAILURE_AFTER_SCOPE_LOCK
from app.ingestion.sources.launch_library_2 import commands
from app.ingestion.sources.launch_library_2.adapter import register_launch_library_2
from app.ingestion.sources.launch_library_2.config import ACCOUNT_SCOPE_KEYS, LL2Settings
from app.ingestion.sources.launch_library_2.fingerprint import LAUNCH
from app.ingestion.sources.launch_library_2.importer import (
    ImporterCommitUncertain,
    LL2Importer,
    LL2ImportError,
)
from app.schemas.ingestion import ExternalDataSourceCreate
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ExternalRecordService,
    ImportRunService,
    commit_heartbeat,
)
from ingestion_support import pg  # noqa: F401  (fixture)
from ll2_fake import HOST, NOW, FakeLL2, make_launch
from request_register_support import (
    SHORT_LOCK_TIMEOUT,
    SpyPolicy,
    execute,
    hold_scope_lock,
    make_register,
    run_row,
    scalar,
    source_and_run,
)
from transaction_budget_support import (  # noqa: F401  (no_real_client: autouse fixture)
    BG9_FAST_TRIGGER_TABLE,
    BG9_LOCK_SQL,
    MEASURE_ENV,
    SMALL,
    SMALL_ENV,
    ScratchRow,
    backend_pid,
    budget_engine,
    commit_round_trip,
    commit_trigger_overshoot,
    create_scratch,
    deferred_trigger,
    held,
    idle_overshoot,
    lock_wait_overshoot,
    no_real_client,
    per_statement,
    prepare_bg9,
    statement_overshoot,
)

KEY = "launch_library_2"
W_STMT = 3.0
I_IDLE = 2.0
L_IMP = 2.0
UNREACHABLE = "postgresql+psycopg://nobody:not-a-secret@127.0.0.1:9/never_test"
MEASUREMENTS: dict[str, object] = {}


def _record(name: str, value: object) -> None:
    MEASUREMENTS[name] = value
    target = os.environ.get("CM_WP6B2_MEASUREMENTS")
    if target:
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(MEASUREMENTS, handle, indent=2, sort_keys=True)


# --- Helpers ----------------------------------------------------------------------------


def raised(action: Callable[[], object]) -> BaseException:
    try:
        action()
    except BaseException as exc:  # noqa: BLE001 - the test inspects it
        return exc
    pytest.fail("no exception was raised")


def classify(exc: BaseException) -> tuple[str, str]:
    return LL2Importer._classify_failure(exc)  # noqa: SLF001


class Trace:
    """An ordered log of the budget's ``set_config`` calls and of the
    statements and commits that follow them on one engine."""

    def __init__(self, engine, monkeypatch):
        self.entries: list[tuple] = []
        self.engine = engine
        budget = installed_budget(engine)
        assert budget is not None
        original = budget._set_remainder  # noqa: SLF001

        def spy(dbapi_connection, info, **kwargs):
            status = dbapi_connection.info.transaction_status.name
            try:
                original(dbapi_connection, info, **kwargs)
            finally:
                self.entries.append(("set", info.get(budget_module._REMAINDER_KEY),  # noqa: SLF001
                                     status, time.monotonic()))

        monkeypatch.setattr(budget, "_set_remainder", spy)
        event.listen(engine, "before_cursor_execute", self._statement)
        event.listen(engine, "commit", self._commit)

    def _statement(self, conn, cursor, statement, parameters, context, executemany):
        self.entries.append(("stmt", statement,
                             cursor.connection.info.transaction_status.name,
                             time.monotonic(), executemany))

    def _commit(self, conn):
        self.entries.append(("commit",))

    def close(self) -> None:
        event.remove(self.engine, "before_cursor_execute", self._statement)
        event.remove(self.engine, "commit", self._commit)

    @property
    def sets(self) -> list[tuple]:
        return [entry for entry in self.entries if entry[0] == "set"]

    def unbudgeted(self) -> list[str]:
        """Statements in ``IDLE``/``INTRANS`` (as seen after the listener)
        other than ``ROLLBACK TO SAVEPOINT`` that were not immediately
        preceded by ``set_config`` (BG-11, redefined)."""
        missing = []
        for index, entry in enumerate(self.entries):
            if entry[0] != "stmt":
                continue
            statement, status = entry[1], entry[2]
            previous = self.entries[index - 1] if index else None
            if statement.lstrip().upper().startswith("ROLLBACK TO SAVEPOINT"):
                assert previous is None or previous[0] != "set", "ROLLBACK TO SAVEPOINT budgeted"
                continue
            if status in ("INERROR", "UNKNOWN"):
                assert previous is None or previous[0] != "set", "budgeted in " + status
                continue
            if previous is None or previous[0] != "set":
                missing.append(statement)
        return missing


class CommitFault:
    """Phase (b) injection (approved 2026-12-23, option (a)): a DBAPI error
    from ``dialect.do_commit`` of one engine, so that the error passes
    through the real SQLAlchemy path (``_commit_impl``,
    ``_handle_dbapi_exception``, the ``handle_error`` listener). The commit
    listener (remainder and ``SET CONSTRAINTS ALL IMMEDIATE``) has already
    finished when ``do_commit`` runs. ``committed=True``: the real COMMIT
    runs and its response is lost (the data *is* committed);
    ``committed=False``: the server transaction is rolled back instead.
    Either way the connection is left without an open transaction, as
    after a real failed COMMIT, and a psycopg ``OperationalError`` is
    raised. Only the commits for which ``armed()`` is true fail."""

    def __init__(self, engine, monkeypatch, *, committed: bool,
                 armed: Callable[[], bool] = lambda: True):
        self.calls = 0
        self.injected = 0
        original = engine.dialect.do_commit

        def do_commit(dbapi_connection):
            self.calls += 1
            if not armed():
                return original(dbapi_connection)
            if committed:
                original(dbapi_connection)
            else:
                dbapi_connection.rollback()
            self.injected += 1
            raise psycopg.OperationalError("simulated: no response to COMMIT")

        monkeypatch.setattr(engine.dialect, "do_commit", do_commit)


def assert_clean_pool(engine) -> None:
    """No connection is checked out and the next checkout holds no
    (aborted) transaction."""
    assert engine.pool.checkedout() == 0
    with engine.connect() as connection:
        raw = connection.connection.dbapi_connection
        assert raw.info.transaction_status.name == "IDLE"
        assert connection.execute(text("SELECT 1")).scalar() == 1


@pytest.fixture
def registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    register_launch_library_2(registry)
    return registry


def create_ll2_source(pg, registry) -> int:  # noqa: F811
    with pg() as db:
        source = ExternalDataSourceService(db, registry).create_data_source(
            ExternalDataSourceCreate(key=KEY, name="Launch Library 2",
                                     base_url=f"https://{HOST}",
                                     configuration={"scope": {}}),
            account_scope_key=ACCOUNT_SCOPE_KEYS[KEY])
        db.commit()
        return source.id


def ll2_config(**values) -> LL2Settings:
    base = dict(source_key=KEY, base_url=f"https://{HOST}", host=HOST, page_size=5)
    base.update(values)
    return LL2Settings(**base)


def small_importer(engine, registry, fake: FakeLL2, *, settings: Settings = SMALL,
                   guard_step_hook=None, client_factory=None, **config) -> LL2Importer:
    ll2 = ll2_config(**config)
    fake.server_time = lambda: NOW
    return LL2Importer(
        sessionmaker(bind=engine, autoflush=False), ll2,
        client_factory=client_factory or (lambda hooks: fake.client(ll2, hooks)),
        clock=lambda: NOW, registry=registry, app_settings=settings,
        guard_step_hook=guard_step_hook,
    )


def all_runs(pg) -> list[dict]:  # noqa: F811
    with pg() as db:
        rows = db.execute(text("SELECT * FROM import_runs ORDER BY id")).mappings().all()
        db.rollback()
    return [dict(row) for row in rows]


# --- Settings, budgets, engine (no database) ---------------------------------------------


def test_budget_settings_defaults_and_overrides() -> None:
    defaults = Settings.from_env({"APP_ENV": "test"})
    assert ingestion_budgets(defaults) == IngestionBudgets(150, 140, 10, 30)
    assert defaults.ingestion_register_lock_timeout_seconds == 10   # L unchanged
    assert ingestion_budgets(SMALL) == IngestionBudgets(5, 3, 2, 2)


@pytest.mark.parametrize("name", [
    "INGESTION_TRANSACTION_BUDGET_SECONDS",
    "INGESTION_STATEMENT_BUDGET_SECONDS",
    "INGESTION_IDLE_IN_TRANSACTION_TIMEOUT_SECONDS",
    "INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS",
])
@pytest.mark.parametrize("value", ["0", "-1", "abc", "1.5"])
def test_budget_settings_must_be_positive_integers(name, value) -> None:
    with pytest.raises(ConfigurationError, match=name):
        Settings.from_env({"APP_ENV": "test", name: value})


def test_session_options_carry_the_backstops_and_idle_timeout() -> None:
    assert IngestionBudgets(150, 140, 10, 30).session_options() == (
        "-c statement_timeout=140000",
        "-c lock_timeout=30000",
        "-c idle_in_transaction_session_timeout=10000",
    )


def test_marker_version_2_records_the_budgets_and_listeners_come_first() -> None:
    engine = create_ingestion_engine(SMALL, url=UNREACHABLE, extra_options=["-csearch_path=x"])
    try:
        marker = engine.info[MARKER_KEY]
        assert MARKER_VERSION == 2 and marker.version == 2
        assert marker.budgets == ingestion_budgets(SMALL)
        budget = installed_budget(engine)
        assert budget is not None and budget.budgets == marker.budgets
        for name in ("before_cursor_execute", "commit", "begin", "rollback", "handle_error"):
            assert event.contains(engine, name, getattr(budget, name))
    finally:
        engine.dispose()


def test_failed_listener_installation_leaves_no_marker(monkeypatch) -> None:
    from app.ingestion import engine as ingestion_engine

    created: list = []
    original = ingestion_engine.create_engine
    monkeypatch.setattr(ingestion_engine, "create_engine",
                        lambda *a, **k: created.append(original(*a, **k)) or created[-1])

    def broken(engine, budgets):
        raise ConfigurationError("simulated installation failure")

    monkeypatch.setattr(ingestion_engine, "install_transaction_budget", broken)
    with pytest.raises(ConfigurationError, match="simulated"):
        create_ingestion_engine(SMALL, url=UNREACHABLE)
    assert len(created) == 1 and MARKER_KEY not in vars(created[0]).get("info", {})


def test_an_engine_without_listeners_is_refused_before_the_marker(monkeypatch) -> None:
    from app.ingestion import engine as ingestion_engine

    monkeypatch.setattr(ingestion_engine, "install_transaction_budget",
                        lambda engine, budgets: None)
    with pytest.raises(ConfigurationError, match="transaction budget is not installed"):
        create_ingestion_engine(SMALL, url=UNREACHABLE)


def test_importer_boundary_compares_the_budgets() -> None:
    engine = create_ingestion_engine(SMALL, url=UNREACHABLE)
    try:
        factory = sessionmaker(bind=engine)
        check_ingestion_session_factory(factory, SMALL)
        other = Settings.from_env(dict(SMALL_ENV, INGESTION_STATEMENT_BUDGET_SECONDS="4"))
        with pytest.raises(ConfigurationError, match="other settings"):
            check_ingestion_session_factory(factory, other)
        with pytest.raises(ConfigurationError, match="other settings"):
            LL2Importer(factory, ll2_config(), app_settings=other).run("initial")
    finally:
        engine.dispose()


@pytest.mark.parametrize("version", [MARKER_VERSION - 1, MARKER_VERSION + 1])
def test_a_marker_with_another_version_is_refused_fail_closed(version) -> None:
    """The marker decision of 6.11.9.6 (owner, 2026-12-24): only the
    current marker version with matching settings is accepted; version 1
    is not supported. A marker that differs only in its version is refused
    with ``ConfigurationError`` before any run row or HTTP."""
    engine = create_ingestion_engine(SMALL, url=UNREACHABLE)
    try:
        factory = sessionmaker(bind=engine)
        marker = engine.info[MARKER_KEY]
        assert check_ingestion_session_factory(factory, SMALL) is marker
        engine.info[MARKER_KEY] = dataclasses.replace(marker, version=version)
        assert engine.info[MARKER_KEY].options == marker.options
        assert engine.info[MARKER_KEY].budgets == marker.budgets
        assert installed_budget(engine) is not None
        with pytest.raises(ConfigurationError, match="other settings"):
            check_ingestion_session_factory(factory, SMALL)
        importer = LL2Importer(factory, ll2_config(), app_settings=SMALL)
        with pytest.raises(ConfigurationError, match="other settings"):
            importer.run("initial")
        with pytest.raises(ConfigurationError, match="other settings"):
            importer.retry(1)
        assert engine.pool.checkedout() == 0
    finally:
        engine.dispose()


# --- BG-4: the general engine and the installer -------------------------------------------


def test_bg4_installer_refuses_the_general_engine_and_a_marked_engine(monkeypatch) -> None:
    import app.database

    marked = create_ingestion_engine(SMALL, url=UNREACHABLE)
    try:
        with pytest.raises(ConfigurationError, match="already carries an ingestion marker"):
            install_transaction_budget(marked, ingestion_budgets(SMALL))
        monkeypatch.setattr(app.database, "engine", marked)
        with pytest.raises(ConfigurationError, match="general engine"):
            install_transaction_budget(marked, ingestion_budgets(SMALL))
    finally:
        marked.dispose()


def test_bg4_only_the_ingestion_engine_installs_the_budget() -> None:
    """Architecture: ``install_transaction_budget`` is called only by
    ``app/ingestion/engine.py``; recovery, the API and the general engine
    never import the budget module."""
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1] / "app"
    callers = {path.relative_to(app_dir).as_posix()
               for path in app_dir.rglob("*.py")
               if "install_transaction_budget(" in path.read_text(encoding="utf-8")}
    assert callers == {"ingestion/engine.py", "ingestion/budget.py"}
    for name in ("database.py", "ingestion/requests/recovery.py", "main.py"):
        path = app_dir / name
        if path.exists():
            assert "ingestion.budget" not in path.read_text(encoding="utf-8")


def test_bg4_no_effect_on_the_general_test_engine(pg) -> None:  # noqa: F811
    general = pg.kw["bind"]
    assert installed_budget(general) is None
    with budget_engine(pg) as engine, engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        with pg() as db:
            assert db.scalar(text("SHOW statement_timeout")) == "0"
            assert db.scalar(text("SHOW idle_in_transaction_session_timeout")) == "0"
            assert db.scalar(text("SHOW lock_timeout")) == "0"
            db.rollback()


# --- Server version (PostgreSQL 16 policy) -------------------------------------------------


def test_the_budget_tests_run_on_postgresql_16(pg) -> None:  # noqa: F811
    assert 160000 <= int(scalar(pg, "SHOW server_version_num")) < 170000


def test_session_options_reach_the_server(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine, engine.connect() as connection:
        raw = connection.connection.dbapi_connection
        with raw.cursor() as cursor:
            cursor.execute("SELECT name, setting FROM pg_settings WHERE name IN "
                           "('statement_timeout', 'lock_timeout', "
                           "'idle_in_transaction_session_timeout')")
            settings = dict(cursor.fetchall())
        raw.rollback()
    assert settings == {"statement_timeout": "3000", "lock_timeout": "2000",
                        "idle_in_transaction_session_timeout": "2000"}


# --- BG-1, BG-2, BG-2b, BG-3: the budget fires -------------------------------------------


def test_bg1_a_statement_longer_than_the_rest_gets_57014(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine, engine.connect() as connection:
        started = time.monotonic()
        exc = raised(lambda: connection.execute(text("SELECT pg_sleep(10)")))
        elapsed = time.monotonic() - started
        connection.rollback()
    assert isinstance(exc, OperationalError) and sqlstate_of(exc) == "57014"
    assert is_budget_cancel(exc) and not connection_lost(exc)
    assert database_failure_summary(exc) == "transaction_budget_exceeded"
    assert W_STMT - 0.2 <= elapsed < W_STMT + 1.5


def test_bg2_idle_time_counts_and_the_used_up_budget_stops_the_next_statement(
        pg, monkeypatch) -> None:  # noqa: F811
    create_scratch(pg)
    with budget_engine(pg) as engine, engine.connect() as connection:
        trace = Trace(engine, monkeypatch)
        connection.execute(text("SELECT pg_sleep(1.6)"))
        time.sleep(1.6)                                   # < I_idle, but the rest is used up
        exc = raised(lambda: connection.execute(
            text("INSERT INTO bg_rows (id, v) VALUES (1, 'never')")))
        connection.rollback()
        trace.close()
    assert sqlstate_of(exc) == "57014" and is_budget_cancel(exc)
    # The listener's own pg_sleep raised: the INSERT was never sent.
    assert trace.entries[-1][0] == "set" and trace.entries[-1][1] == 1
    assert not any(e[0] == "stmt" and "INSERT" in e[1] for e in trace.entries)
    assert scalar(pg, "SELECT count(*) FROM bg_rows") == 0


def test_bg2b_a_pause_longer_than_i_idle_ends_the_session_and_the_pool_recovers(
        pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        with engine.connect() as connection:
            pid = backend_pid(connection)
            connection.execute(text("SELECT 1"))
            time.sleep(I_IDLE + 0.8)
            exc = raised(lambda: connection.execute(text("SELECT 1")))
        assert isinstance(exc, DBAPIError) and exc.connection_invalidated
        assert sqlstate_of(exc) == "25P03"
        assert database_failure_summary(exc) == "idle_in_transaction_timeout"
        assert classify(exc) == ("database_error",
                                 "idle_in_transaction_timeout: Database error "
                                 f"({type(exc).__name__})")
        with engine.connect() as connection:              # a new connection works
            assert backend_pid(connection) != pid
            assert connection.execute(text("SELECT 1")).scalar() == 1
        assert engine.pool.checkedout() == 0


def test_bg3_lock_wait_gets_55p03_within_the_rest_and_57014_beyond_it(pg) -> None:  # noqa: F811
    create_scratch(pg)
    execute(pg, "INSERT INTO bg_rows (id, v) VALUES (1, 'a')")
    with budget_engine(pg) as engine, held(pg, "SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE"):
        with engine.connect() as connection:
            started = time.monotonic()
            lock = raised(lambda: connection.execute(
                text("SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE")))
            lock_elapsed = time.monotonic() - started
            connection.rollback()
        with engine.connect() as connection:
            connection.execute(text("SELECT pg_sleep(1.8)"))  # rest ~1.2 s < L_imp
            started = time.monotonic()
            budget = raised(lambda: connection.execute(
                text("SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE")))
            budget_elapsed = time.monotonic() - started
            connection.rollback()
    assert sqlstate_of(lock) == "55P03" and L_IMP - 0.2 <= lock_elapsed < L_IMP + 1.0
    assert database_failure_summary(lock) == "importer_lock_timeout"
    assert database_failure_summary(lock, heartbeat=True) == "import_run_lock_timeout"
    assert sqlstate_of(budget) == "57014" and is_budget_cancel(budget)
    assert budget_elapsed < L_IMP


# --- BG-5: a register operation over budget -------------------------------------------------


def test_bg5_register_over_budget_is_budget_exceeded_and_unreliable(pg) -> None:  # noqa: F811
    source_id, run_id = source_and_run(pg)
    with budget_engine(pg) as engine:
        register = make_register(sessionmaker(bind=engine), source_id, run_id, SpyPolicy(),
                                 lock_timeout=SHORT_LOCK_TIMEOUT)
        handle = register.plan("general", {})

        def slow(name, db):
            if name == "gate:before_update":
                db.execute(text("SELECT pg_sleep(10)"))

        register._step_hook = slow  # noqa: SLF001
        exc = raised(lambda: register.gate(handle))
        assert isinstance(exc, RequestRegisterBudgetExceeded)
        assert exc.summary == "transaction_budget_exceeded"
        assert register.unreliable
        assert isinstance(raised(lambda: register.plan("general", {})),
                          RequestRegisterUnavailable)
        register.close()
    assert scalar(pg, "SELECT status FROM external_api_requests WHERE id = :id",
                  id=handle.id) == "planned"


# --- BG-6, BG-6b: COMMIT ------------------------------------------------------------------


def test_bg6_a_slow_deferred_trigger_at_commit_is_cancelled_and_nothing_commits(
        pg) -> None:  # noqa: F811
    deferred_trigger(pg, "bg_slow_commit", "PERFORM pg_sleep(10);")
    with budget_engine(pg) as engine:
        with Session(engine) as db:
            db.execute(text("INSERT INTO bg_slow_commit VALUES (1)"))
            started = time.monotonic()
            exc = raised(db.commit)
            elapsed = time.monotonic() - started
        assert_clean_pool(engine)
    # The acceptance requirement of BG-6: 57014 and nothing committed.
    assert sqlstate_of(exc) == "57014"
    assert scalar(pg, "SELECT count(*) FROM bg_slow_commit") == 0
    assert elapsed < W_STMT + 1.0
    # Since the approved BG-6 fix the deferred work runs inside the commit
    # listener's SET CONSTRAINTS ALL IMMEDIATE: phase (a), COMMIT not sent.
    assert isinstance(exc, IngestionCommitPreparationError)
    assert commit_phase_of(exc) == COMMIT_PREPARING and is_budget_cancel(exc)
    assert database_failure_summary(exc) == "transaction_budget_exceeded"


def test_bg6b_the_value_set_before_commit_equals_the_rest(pg, monkeypatch) -> None:  # noqa: F811
    deferred_trigger(pg, "bg_logged",
                      "INSERT INTO bg_seen SELECT setting FROM pg_settings "
                      "WHERE name = 'statement_timeout';")
    execute(pg, "CREATE TABLE bg_seen (setting text)")
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with Session(engine) as db:
            db.execute(text("INSERT INTO bg_logged VALUES (1)"))
            time.sleep(1.0)
            db.commit()
        trace.close()
    commit_index = trace.entries.index(("commit",))
    commit_set = trace.entries[commit_index - 1]        # the budget's commit listener
    assert commit_set[0] == "set"                       # ran just before the COMMIT
    seen = int(scalar(pg, "SELECT setting FROM bg_seen"))
    assert seen == commit_set[1]
    assert 1000 < seen < W_STMT * 1000 - 900


# --- BG-7: no XID from the listener; the heartbeat on the ingestion engine ------------------


def test_bg7_listener_statements_assign_no_xid_and_the_heartbeat_works(
        pg, monkeypatch) -> None:  # noqa: F811
    source_id, run_id = source_and_run(pg)
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with Session(engine) as db:
            db.execute(text("SELECT 1"))
            assert db.scalar(text("SELECT pg_current_xact_id_if_assigned()")) is None
            db.execute(text("SELECT now(), clock_timestamp()"))
            assert db.scalar(text("SELECT pg_current_xact_id_if_assigned()")) is None
            db.rollback()
            before = run_row(pg, run_id)["heartbeat_at"]
            commit_heartbeat(db, run_id)                    # sentinel NULL, commits
            assert run_row(pg, run_id)["heartbeat_at"] > before
            db.execute(text("UPDATE import_runs SET heartbeat_at = heartbeat_at "
                            "WHERE id = :id"), {"id": run_id})
            assert db.scalar(text("SELECT pg_current_xact_id_if_assigned()")) is not None
            db.rollback()
        trace.close()
    assert len(trace.sets) >= 6 and trace.unbudgeted() == []
    assert int(scalar(pg, "SHOW server_version_num")) >= 160000


# --- BG-8: no statement_timeout leaks ------------------------------------------------------


def test_bg8_no_statement_timeout_leaks_after_commit_rollback_or_57014(pg) -> None:  # noqa: F811
    def session_value(connection) -> str:
        raw = connection.connection.dbapi_connection
        with raw.cursor() as cursor:                    # outside the listeners
            cursor.execute("SELECT setting FROM pg_settings WHERE name = 'statement_timeout'")
            value = cursor.fetchone()[0]
        raw.rollback()
        return value

    with budget_engine(pg) as engine, engine.connect() as connection:
        connection.execute(text("SELECT pg_sleep(0.3)"))
        connection.commit()
        assert session_value(connection) == "3000"
        connection.execute(text("SELECT pg_sleep(0.3)"))
        connection.rollback()
        assert session_value(connection) == "3000"
        raised(lambda: connection.execute(text("SELECT pg_sleep(10)")))
        connection.rollback()
        assert session_value(connection) == "3000"


# --- BG-9: measuring epsilon -----------------------------------------------------------------


def _summary(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {"n": len(ordered), "max_ms": round(ordered[-1] * 1000, 2),
            "p95_ms": round(ordered[max(0, int(len(ordered) * 0.95) - 1)] * 1000, 2),
            "median_ms": round(statistics.median(ordered) * 1000, 2)}


def test_bg9_measure_epsilon(pg) -> None:  # noqa: F811
    """BG-9 (6.11.9.2 (7)): (a) COMMIT round trip with and without a
    deferred trigger, (b) the overshoot of 57014 beyond the remainder for a
    statement, a lock wait and a COMMIT with a slow deferred trigger, (c)
    the overshoot of 25P03 beyond I_idle, (d) the listener overhead per
    statement. Reported, not decided: the owner sets ``ε_max`` (WB-2).

    The steps come from ``transaction_budget_support`` (shared with the
    opt-in measurement ``test_wp6b2_bg9_measurement.py``, 6.11.9.17 (9));
    this test keeps its small repetition counts 40 / 4 / 3 / 3 / 1 and
    fails at the first unexpected outcome."""
    settings = Settings.from_env(MEASURE_ENV)
    w_stmt = settings.ingestion_statement_budget_seconds
    i_idle = settings.ingestion_idle_in_transaction_timeout_seconds
    prepare_bg9(pg)
    results: dict[str, object] = {}
    with budget_engine(pg, settings) as engine:
        # (a) COMMIT round trips.
        for label, table in (("commit_plain", None),
                             ("commit_deferred_trigger", BG9_FAST_TRIGGER_TABLE)):
            results[label] = _summary([commit_round_trip(engine, table, number)
                                       for number in range(40)])
        # (b) Overshoot of 57014 beyond the remainder.
        statement, lock, commit = [], [], []
        for _ in range(4):
            value, exc = statement_overshoot(engine, w_stmt)
            assert exc is not None, "the statement was not cancelled"
            statement.append(value)
        with held(pg, BG9_LOCK_SQL):
            for _ in range(3):
                value, exc = lock_wait_overshoot(engine, w_stmt)
                assert sqlstate_of(exc) == "57014"
                lock.append(value)
        commit_outcomes = []
        for number in range(3):
            value, outcome = commit_trigger_overshoot(engine, w_stmt, number)
            commit_outcomes.append(outcome)
            commit.append(value)
        results["commit_deferred_trigger_outcomes"] = commit_outcomes
        results["overshoot_57014_statement"] = _summary(statement)
        results["overshoot_57014_lock_wait"] = _summary(lock)
        results["overshoot_57014_commit_deferred_trigger"] = _summary(commit)
        # (c) Overshoot of 25P03 beyond I_idle, observed from another session.
        idle = []
        for _ in range(3):
            value, follow_up = idle_overshoot(pg, engine, i_idle)
            assert value is not None, "the idle session was not ended in time"
            assert follow_up is not None, "the ended session still answered"
            idle.append(value)
        results["overshoot_25P03"] = _summary(idle)
        # (d) Listener overhead per statement: ingestion engine vs general engine.
        budgeted = per_statement(sessionmaker(bind=engine))
        plain = per_statement(pg)
        results["listener_overhead_per_statement_ms"] = round((budgeted - plain) * 1000, 3)
        results["statement_ingestion_engine_ms"] = round(budgeted * 1000, 3)
        results["statement_general_engine_ms"] = round(plain * 1000, 3)
    results["server_version_num"] = int(scalar(pg, "SHOW server_version_num"))
    _record("BG-9", results)
    worst = max(results[k]["max_ms"] for k in results  # type: ignore[index]
                if isinstance(results[k], dict))
    # Hard ceiling of the margin rule with the default values (6.11.9.2 (8)).
    assert worst < 26_000


# --- BG-10: the heartbeat waiting for recovery's run lock ------------------------------------


def test_bg10_heartbeat_waits_for_a_short_run_lock_and_commits(pg) -> None:  # noqa: F811
    source_id, run_id = source_and_run(pg)
    holder = pg()
    holder.execute(text("SELECT id FROM import_runs WHERE id = :id FOR NO KEY UPDATE"),
                   {"id": run_id})
    timer = threading.Timer(1.0, holder.commit)
    with budget_engine(pg) as engine, Session(engine) as db:
        timer.start()
        started = time.monotonic()
        commit_heartbeat(db, run_id)
        elapsed = time.monotonic() - started
    timer.join()
    holder.close()
    assert 0.8 <= elapsed < L_IMP


# --- BG-11 (redefined): every statement is preceded by set_config -----------------------------


def test_bg11_every_statement_is_preceded_by_set_config(pg, monkeypatch) -> None:  # noqa: F811
    create_scratch(pg)
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with Session(engine) as db:
            # Server-generated ids: the ORM uses INSERT … RETURNING, the
            # insertmanyvalues route (with explicit ids it would be an
            # executemany, refused since the WB-3 decision; see below).
            db.add_all([ScratchRow(v=f"v{n}") for n in range(1, 30)])          # insertmanyvalues
            db.flush()
            with db.begin_nested():                                           # SAVEPOINT/RELEASE
                db.add(ScratchRow(v="nested"))
            try:
                with db.begin_nested():
                    db.add(ScratchRow(v="v1"))                                # unique violation
                    db.flush()
            except IntegrityError:
                pass                                                          # ROLLBACK TO SAVEPOINT
            db.commit()
            row = db.scalars(select(ScratchRow).where(ScratchRow.v == "v1")).one()
            assert row.id > 0                                                 # expired: reload
            db.commit()
        trace.close()
    statements = [entry[1] for entry in trace.entries if entry[0] == "stmt"]
    assert any(s.startswith("SAVEPOINT") for s in statements)
    assert any(s.startswith("RELEASE SAVEPOINT") for s in statements)
    assert any(s.startswith("ROLLBACK TO SAVEPOINT") for s in statements)
    assert trace.unbudgeted() == []


def test_bg14_fallback_orm_flush_with_explicit_keys_is_refused(pg) -> None:  # noqa: F811
    """FACT (SQLAlchemy 2.1, psycopg): an ORM flush of several new objects
    with explicit primary keys and nothing to fetch is an executemany
    without RETURNING. On the ingestion engine it is refused before the
    batch is sent; nothing is stored; the pool stays clean."""
    create_scratch(pg)
    with budget_engine(pg) as engine:
        with Session(engine) as db:
            db.add_all([ScratchRow(id=n, v=f"v{n}") for n in range(1, 30)])
            exc = raised(db.flush)
            db.rollback()
        assert_clean_pool(engine)
    assert type(exc) is IngestionExecutemanyRefused
    assert exc.statement_kind == "INSERT" and exc.rows == 29
    assert scalar(pg, "SELECT count(*) FROM bg_rows") == 0


def test_bg11_an_importer_run_is_budgeted_statement_by_statement(
        pg, registry, monkeypatch) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(n, NOW - timedelta(days=1), flights=(n * 10, n * 10 + 1))
                    for n in range(1, 8)])
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        report = small_importer(engine, registry, fake).run("reconciliation")
        trace.close()
    assert report.status in ("completed", "completed_with_warnings")
    statements = [entry for entry in trace.entries if entry[0] == "stmt"]
    assert len(statements) > 100
    assert trace.unbudgeted() == []
    _record("BG-11 importer run", {
        "statements": len(statements),
        "executemany_calls": sum(1 for entry in statements if entry[4]),
        "savepoints": sum(1 for entry in statements if entry[1].startswith("SAVEPOINT")),
    })


# --- BG-12, PG-G9: 57014 in a data transaction through the importer -------------------------


def _slow_data_transaction(monkeypatch, sql: str) -> list[float]:
    original = LL2Importer._register_launches  # noqa: SLF001
    elapsed: list[float] = []

    def slow(self, db, state, results):
        original(self, db, state, results)
        if not elapsed:
            started = time.monotonic()
            try:
                db.execute(text(sql))
            finally:
                elapsed.append(time.monotonic() - started)

    monkeypatch.setattr(LL2Importer, "_register_launches", slow)
    return elapsed


def test_bg12_pg_g9_budget_in_a_data_transaction_fails_the_run(
        pg, registry, monkeypatch) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(n, NOW - timedelta(days=1)) for n in range(1, 4)])
    elapsed = _slow_data_transaction(monkeypatch, "SELECT pg_sleep(20)")
    with budget_engine(pg) as engine:
        report = small_importer(engine, registry, fake).run("initial")
    requests_at_failure = len(fake.requests)
    row = run_row(pg, report.import_run_id)
    assert report.status == "failed" and row["status"] == "failed"
    assert row["error_category"] == "database_error"
    assert row["error_summary"].startswith("transaction_budget_exceeded: Database error")
    assert len(fake.requests) == requests_at_failure == 1     # no HTTP after the failure
    assert elapsed[0] < W_STMT + 1.0
    _record("PG-G9 statement", {"elapsed_s": round(elapsed[0], 3), "w_stmt_s": W_STMT})


@pytest.mark.parametrize("consume_rest, summary", [
    (True, "transaction_budget_exceeded"),     # rest < L_imp: the budget fires first
    (False, "importer_lock_timeout"),          # rest > L_imp: 55P03 (L_imp)
])
def test_pg_g9_lock_wait_in_a_data_transaction(pg, registry, monkeypatch, consume_rest,
                                               summary) -> None:  # noqa: F811
    create_scratch(pg)
    execute(pg, "INSERT INTO bg_rows (id, v) VALUES (1, 'a')")
    create_ll2_source(pg, registry)
    lock_sql = "SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE"
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    original = LL2Importer._register_launches  # noqa: SLF001

    def slow(self, db, state, results):
        original(self, db, state, results)
        if consume_rest:
            db.execute(text("SELECT pg_sleep(1.8)"))
        db.execute(text(lock_sql))

    monkeypatch.setattr(LL2Importer, "_register_launches", slow)
    with held(pg, lock_sql), budget_engine(pg) as engine:
        report = small_importer(engine, registry, fake).run("initial")
    row = run_row(pg, report.import_run_id)
    assert row["status"] == "failed" and row["error_category"] == "database_error"
    assert row["error_summary"].startswith(f"{summary}: Database error"), row
    assert len(fake.requests) == 1


# --- BG-13: savepoints, INERROR, commit preparation ------------------------------------------


def test_bg13_savepoint_recovery_after_integrity_error_gets_a_fresh_remainder(
        pg, monkeypatch) -> None:  # noqa: F811
    create_scratch(pg)
    execute(pg, "INSERT INTO bg_rows (id, v) VALUES (1, 'taken')")
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with Session(engine) as db:
            db.execute(text("SELECT 1"))
            time.sleep(0.3)
            try:
                with db.begin_nested():
                    db.execute(text("INSERT INTO bg_rows (id, v) VALUES (2, 'taken')"))
            except IntegrityError:
                pass
            mark = len(trace.entries)
            assert db.execute(text("SELECT count(*) FROM bg_rows")).scalar() == 1  # no 25P02
            db.commit()
        trace.close()
    statements = [e for e in trace.entries if e[0] == "stmt"]
    rollback = next(e for e in statements if e[1].startswith("ROLLBACK TO SAVEPOINT"))
    assert rollback[2] == "INERROR"
    index = trace.entries.index(rollback)
    assert trace.entries[index - 1][0] == "stmt"        # no set_config before it
    fresh = trace.entries[mark]
    assert fresh[0] == "set" and fresh[2] == "INTRANS"  # fresh remainder after the recovery
    assert fresh[1] < trace.sets[0][1]                  # recomputed: smaller than at the start
    assert trace.unbudgeted() == []


def test_bg13_the_service_savepoint_path_on_the_ingestion_engine(pg, registry,
                                                                  monkeypatch) -> None:  # noqa: F811
    """The idempotent insert of ``ExternalRecordService`` (6.11.9.1): a
    concurrent insert is resolved inside a savepoint; on the ingestion
    engine the ``ROLLBACK TO SAVEPOINT`` is not budgeted and succeeds."""
    source_id = create_ll2_source(pg, registry)
    with pg() as db:
        ExternalRecordService(db, registry).get_or_create_record(
            source_id, LAUNCH, "abc", NOW)
        db.commit()
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with Session(engine) as db:
            service = ExternalRecordService(db, registry)
            original = service._find_record  # noqa: SLF001
            calls = []

            def first_misses(*args):
                calls.append(args)
                return None if len(calls) == 1 else original(*args)

            monkeypatch.setattr(service, "_find_record", first_misses)
            record, created = service.get_or_create_record(source_id, LAUNCH, "abc", NOW)
            assert created is False and record.external_id == "abc"
            db.commit()
        trace.close()
    assert any(e[0] == "stmt" and e[1].startswith("ROLLBACK TO SAVEPOINT")
               for e in trace.entries)
    assert trace.unbudgeted() == []


def test_bg13_commit_listener_in_an_aborted_transaction_runs_no_set_config(
        pg, monkeypatch) -> None:  # noqa: F811
    create_scratch(pg)
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with engine.connect() as connection:
            connection.execute(text("INSERT INTO bg_rows (id, v) VALUES (1, 'a')"))
            raised(lambda: connection.execute(text("SELECT 1/0")))
            assert connection.connection.dbapi_connection.info.transaction_status.name == \
                "INERROR"
            sets_before = len(trace.sets)
            connection.commit()            # PostgreSQL answers COMMIT with a rollback
            assert len(trace.sets) == sets_before
        trace.close()
    assert scalar(pg, "SELECT count(*) FROM bg_rows") == 0


def test_bg13_a_failing_commit_listener_statement_is_commit_preparation_error(
        pg) -> None:  # noqa: F811
    create_scratch(pg)
    with budget_engine(pg) as engine:
        with Session(engine) as db:
            db.execute(text("INSERT INTO bg_rows (id, v) VALUES (1, 'a')"))
            db.execute(text("SELECT pg_sleep(1.6)"))
            time.sleep(1.6)                           # rest used up before COMMIT
            exc = raised(db.commit)
        assert engine.pool.checkedout() == 0
        # The server transaction was rolled back: the pool hands out a clean
        # connection (no aborted transaction leaks to the next checkout).
        with engine.connect() as connection:
            status = connection.connection.dbapi_connection.info.transaction_status.name
            assert status == "IDLE"
            assert connection.execute(text("SELECT 1")).scalar() == 1
    assert isinstance(exc, IngestionCommitPreparationError)
    assert exc.commit_phase == COMMIT_PREPARING and commit_phase_of(exc) == COMMIT_PREPARING
    assert sqlstate_of(exc) == "57014" and is_budget_cancel(exc) and not connection_lost(exc)
    assert classify(exc) == ("database_error", "transaction_budget_exceeded: Database error "
                                               "(IngestionCommitPreparationError)")
    assert scalar(pg, "SELECT count(*) FROM bg_rows") == 0      # COMMIT was not sent


# --- BG-14: insertmanyvalues and executemany --------------------------------------------------


def test_bg14_insertmanyvalues_one_set_config_per_batch_and_57014_beyond(
        pg, monkeypatch) -> None:  # noqa: F811
    execute(pg, "CREATE TABLE bg_batch (id serial PRIMARY KEY, v int)")
    execute(pg, "CREATE FUNCTION bg_batch_slow() RETURNS trigger LANGUAGE plpgsql AS "
                "$$ BEGIN PERFORM pg_sleep(0.4); RETURN NULL; END $$")
    execute(pg, "CREATE TRIGGER bg_batch_slow BEFORE INSERT ON bg_batch "
                "FOR EACH STATEMENT EXECUTE FUNCTION bg_batch_slow()")
    table = Table("bg_batch", MetaData(), Column("id", Integer, primary_key=True),
                  Column("v", Integer))
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        with engine.connect() as connection:
            connection = connection.execution_options(insertmanyvalues_page_size=5)
            exc = raised(lambda: connection.execute(
                insert(table).returning(table.c.id), [{"v": n} for n in range(60)]))
            connection.rollback()
        trace.close()
    batches = [e for e in trace.entries if e[0] == "stmt" and "INSERT INTO bg_batch" in e[1]]
    assert len(batches) >= 5
    assert trace.unbudgeted() == []
    remainders = [trace.entries[trace.entries.index(b) - 1][1] for b in batches]
    assert remainders == sorted(remainders, reverse=True) and len(set(remainders)) == len(
        remainders)
    assert sqlstate_of(exc) == "57014" and is_budget_cancel(exc)
    assert len(batches) < 12                            # stopped before all 12 batches
    _record("BG-14 insertmanyvalues", {"batches_sent": len(batches),
                                       "remainders_ms": remainders})


def test_bg14_executemany_measured_against_the_remainder(pg, monkeypatch) -> None:  # noqa: F811
    """executemany fires the listener once for the whole call; whether
    PostgreSQL applies ``statement_timeout`` per pipelined statement or to
    the whole call decides the WB-3 fallback (the owner chooses it if the
    total can exceed the remainder). Measured and reported, not decided.

    *Kept as the measurement behind the WB-3 decision (2026-12-23:
    executemany refused on the ingestion engine): the refusal listener is
    removed for this one engine here, so the unrefused behaviour stays
    measured; the refusal itself is tested below.*"""
    execute(pg, "CREATE TABLE bg_many (id int PRIMARY KEY, v int)")
    execute(pg, "INSERT INTO bg_many SELECT n, 0 FROM generate_series(1, 8) AS n")
    execute(pg, "CREATE FUNCTION bg_row_slow() RETURNS trigger LANGUAGE plpgsql AS "
                "$$ BEGIN PERFORM pg_sleep(0.6); RETURN NEW; END $$")
    execute(pg, "CREATE TRIGGER bg_row_slow BEFORE UPDATE ON bg_many "
                "FOR EACH ROW EXECUTE FUNCTION bg_row_slow()")
    table = Table("bg_many", MetaData(), Column("id", Integer, primary_key=True),
                  Column("v", Integer))
    statement = (update(table).where(table.c.id == bindparam("b_id"))
                 .values(v=bindparam("b_v")))
    with budget_engine(pg) as engine:
        budget = installed_budget(engine)
        trace = Trace(engine, monkeypatch)
        event.remove(engine, "do_executemany", budget.do_executemany)
        with engine.connect() as connection:
            started = time.monotonic()
            try:
                connection.execute(statement, [{"b_id": n, "b_v": n} for n in range(1, 9)])
                outcome, state = "completed", None
            except DBAPIError as exc:
                outcome, state = "cancelled", sqlstate_of(exc)
            elapsed = time.monotonic() - started
            connection.rollback()
        trace.close()
    calls = [e for e in trace.entries if e[0] == "stmt" and "UPDATE bg_many" in e[1]]
    assert len(calls) == 1 and calls[0][4] is True                 # one executemany call
    remainder_ms = trace.entries[trace.entries.index(calls[0]) - 1][1]
    assert trace.entries[trace.entries.index(calls[0]) - 1][0] == "set"
    total_can_exceed = outcome == "completed" and elapsed * 1000 > remainder_ms
    result = {"outcome": outcome, "sqlstate": state, "elapsed_ms": round(elapsed * 1000),
              "remainder_ms": remainder_ms, "statements": 8, "per_statement_ms": 600,
              "total_can_exceed_remainder": total_can_exceed}
    _record("BG-14 executemany", result)
    print("BG-14 executemany:", result)
    assert outcome in ("completed", "cancelled")
    if outcome == "cancelled":
        assert state == "57014" and elapsed * 1000 < remainder_ms + 1000


# --- BG-14 fallback (WB-3): executemany refused on the ingestion engine ----------------------


def _executemany_target(pg) -> Table:  # noqa: F811
    """``bg_em`` with rows 1..8 and a BEFORE UPDATE / BEFORE INSERT row
    trigger that draws from the sequence ``bg_em_calls``. A sequence is
    not transactional: every row the server touched stays counted even
    after a rollback, so ``bg_em_calls`` proves whether the database
    executed any statement of a batch."""
    execute(pg, "CREATE TABLE bg_em (id int PRIMARY KEY, v int NOT NULL)")
    execute(pg, "INSERT INTO bg_em SELECT n, 0 FROM generate_series(1, 8) AS n")
    execute(pg, "CREATE SEQUENCE bg_em_calls")
    execute(pg, "CREATE FUNCTION bg_em_touch() RETURNS trigger LANGUAGE plpgsql AS "
                "$$ BEGIN PERFORM nextval('bg_em_calls'); RETURN NEW; END $$")
    execute(pg, "CREATE TRIGGER bg_em_touch BEFORE INSERT OR UPDATE ON bg_em "
                "FOR EACH ROW EXECUTE FUNCTION bg_em_touch()")
    return Table("bg_em", MetaData(), Column("id", Integer, primary_key=True),
                 Column("v", Integer))


def _touched(pg) -> int:  # noqa: F811
    """Rows the server has executed a statement for (see above)."""
    return scalar(pg, "SELECT CASE WHEN is_called THEN last_value ELSE 0 END "
                      "FROM bg_em_calls")


def _em_update(table: Table):
    return (update(table).where(table.c.id == bindparam("b_id"))
            .values(v=bindparam("b_v")))


class DialectCalls:
    """Counts the real ``do_execute`` / ``do_executemany`` calls of one
    engine's dialect (the calls go through unchanged)."""

    def __init__(self, engine, monkeypatch):
        self.execute = 0
        self.executemany = 0
        dialect = engine.dialect
        original_execute, original_many = dialect.do_execute, dialect.do_executemany

        def do_execute(*args, **kwargs):
            self.execute += 1
            return original_execute(*args, **kwargs)

        def do_executemany(*args, **kwargs):
            self.executemany += 1
            return original_many(*args, **kwargs)

        monkeypatch.setattr(dialect, "do_execute", do_execute)
        monkeypatch.setattr(dialect, "do_executemany", do_executemany)


def test_bg14_fallback_listener_is_part_of_the_installed_budget(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        budget = installed_budget(engine)
        assert budget is not None
        assert event.contains(engine, "do_executemany", budget.do_executemany)
        event.remove(engine, "do_executemany", budget.do_executemany)
        assert installed_budget(engine) is None        # incomplete: refused as unmarked


def test_bg14_fallback_executemany_refused_before_the_database(pg, monkeypatch) -> None:  # noqa: F811
    """Tests 1-4 and 8: refused in ``do_executemany``, nothing of the batch
    executed (sequence untouched, ``do_executemany`` of the dialect never
    called), no partial batch even when the caller commits afterwards,
    the connection clean at the next checkout, never 57014 or
    ``transaction_budget_exceeded``."""
    table = _executemany_target(pg)
    rows = [{"b_id": n, "b_v": n} for n in range(1, 9)]
    with budget_engine(pg) as engine:
        calls = DialectCalls(engine, monkeypatch)
        trace = Trace(engine, monkeypatch)
        # Core connection: refused, then the transaction is rolled back.
        with engine.connect() as connection:
            core = raised(lambda: connection.execute(_em_update(table), rows))
            status_after = connection.connection.dbapi_connection.info.transaction_status.name
        assert_clean_pool(engine)
        # ORM session: refused; the caller even commits what is left.
        with Session(engine) as db:
            db.execute(text("UPDATE bg_em SET v = 100 WHERE id = 1"))
            orm = raised(lambda: db.execute(_em_update(table), rows))
            db.commit()
        assert_clean_pool(engine)
        trace.close()
    for exc in (core, orm):
        assert type(exc) is IngestionExecutemanyRefused
        assert not isinstance(exc, SQLAlchemyError)          # not a database failure
        assert exc.statement_kind == "UPDATE" and exc.rows == 8
        assert sqlstate_of(exc) is None and not is_budget_cancel(exc)
        assert database_failure_summary(exc) is None
        assert classify(exc) == ("internal_error",
                                 "Unexpected error (IngestionExecutemanyRefused)")
    # Before the database: the dialect never ran the batch, the server
    # touched no row of it, and the refusal opened no server error.
    assert calls.executemany == 0
    assert _touched(pg) == 1                       # only the single UPDATE of id 1
    assert status_after == "INTRANS"              # no statement of the batch failed there
    # No partial batch: only the single statement was committed.
    assert dict(scalar_rows(pg)) == {1: 100, **{n: 0 for n in range(2, 9)}}
    # The budget listener ran for the call (set before it), as for any statement.
    batch = [e for e in trace.entries if e[0] == "stmt" and e[4] is True]
    assert len(batch) == 2 and all(
        trace.entries[trace.entries.index(e) - 1][0] == "set" for e in batch)


def scalar_rows(pg) -> list[tuple[int, int]]:  # noqa: F811
    with pg() as db:
        return [tuple(row) for row in db.execute(text("SELECT id, v FROM bg_em ORDER BY id"))]


def test_bg14_fallback_register_propagates_the_refusal_unchanged(pg) -> None:  # noqa: F811
    """A refusal inside a register transaction is a defect: rolled back,
    propagated unchanged, the register stays reliable (decision 115)."""
    table = _executemany_target(pg)
    with budget_engine(pg) as engine:
        source_id, run_id = source_and_run(pg, key="src_executemany")
        register = make_register(sessionmaker(bind=engine), source_id, run_id,
                                 lock_timeout=SHORT_LOCK_TIMEOUT)
        exc = raised(lambda: register._transaction(  # noqa: SLF001
            "probe", lambda db: db.execute(_em_update(table),
                                           [{"b_id": n, "b_v": 7} for n in range(1, 9)])))
        assert not register.unreliable
        register.close()
        assert_clean_pool(engine)
    assert type(exc) is IngestionExecutemanyRefused
    assert _touched(pg) == 0
    assert dict(scalar_rows(pg)) == {n: 0 for n in range(1, 9)}


def test_bg14_fallback_execute_and_insertmanyvalues_still_work(pg, monkeypatch) -> None:  # noqa: F811
    """Tests 5 and 6: a single ``execute`` and insertmanyvalues run
    through ``do_execute``, one budgeted call per batch, and their rows
    are committed. FACT (SQLAlchemy 2.1, psycopg dialect):
    ``use_insertmanyvalues_wo_returning`` is false, so insertmanyvalues is
    the INSERT … RETURNING route; a multi-row INSERT *without* RETURNING
    is a DBAPI executemany and is refused like any other."""
    table = _executemany_target(pg)
    with budget_engine(pg) as engine:
        calls = DialectCalls(engine, monkeypatch)
        trace = Trace(engine, monkeypatch)
        with Session(engine) as db:
            db.execute(_em_update(table), {"b_id": 1, "b_v": 11})
            returned = db.execute(
                insert(table).returning(table.c.id).execution_options(
                    insertmanyvalues_page_size=4),
                [{"id": n, "v": n} for n in range(101, 111)]).scalars().all()
            assert engine.dialect.use_insertmanyvalues
            assert not engine.dialect.use_insertmanyvalues_wo_returning
            without_returning = raised(lambda: db.execute(
                insert(table), [{"id": n, "v": n} for n in range(201, 211)]))
            db.commit()
        assert_clean_pool(engine)
        trace.close()
    assert calls.executemany == 0
    assert sorted(returned) == list(range(101, 111))
    assert type(without_returning) is IngestionExecutemanyRefused
    assert without_returning.statement_kind == "INSERT" and without_returning.rows == 10
    assert _touched(pg) == 1 + 10
    assert scalar(pg, "SELECT count(*) FROM bg_em WHERE id > 100") == 10
    assert scalar(pg, "SELECT v FROM bg_em WHERE id = 1") == 11
    # insertmanyvalues: one budgeted statement per batch (4 + 4 + 2 rows);
    # ``context.executemany`` is true for them, but they go through do_execute.
    inserts = [e for e in trace.entries if e[0] == "stmt" and "INSERT INTO bg_em" in e[1]
               and "RETURNING" in e[1]]
    assert len(inserts) == 3
    assert trace.unbudgeted() == []


def test_bg14_fallback_general_engine_keeps_executemany(pg, monkeypatch) -> None:  # noqa: F811
    """Test 7: an engine without the ingestion listeners (the ``pg``
    fixture's plain engine on the isolated test database, never the dev
    database) still runs executemany through the dialect, also while an
    ingestion engine with the refusal exists."""
    table = _executemany_target(pg)
    general = pg.kw["bind"]
    with budget_engine(pg) as ingestion:
        assert installed_budget(general) is None
        assert general.dialect is not ingestion.dialect
        calls = DialectCalls(general, monkeypatch)
        with general.begin() as connection:
            connection.execute(_em_update(table), [{"b_id": n, "b_v": 5} for n in range(1, 9)])
        refused = raised(lambda: _run_on(ingestion, table))
    assert calls.executemany == 1
    assert _touched(pg) == 8
    assert dict(scalar_rows(pg)) == {n: 5 for n in range(1, 9)}
    assert type(refused) is IngestionExecutemanyRefused


def _run_on(engine, table: Table) -> None:
    with engine.connect() as connection:
        connection.execute(_em_update(table), [{"b_id": n, "b_v": 9} for n in range(1, 3)])


# --- BG-15: the classification matrix of 6.11.9.7 --------------------------------------------


def _register_case(engine, pg, work: Callable[[Session], object]) -> BaseException:  # noqa: F811
    source_id, run_id = source_and_run(pg, key=f"src_{time.monotonic_ns()}")
    register = make_register(sessionmaker(bind=engine), source_id, run_id,
                             lock_timeout=SHORT_LOCK_TIMEOUT)
    exc = raised(lambda: register._transaction("probe", work))  # noqa: SLF001
    assert register.unreliable                                  # every row: unreliable
    register.close()
    return exc


def _importer_case(engine, sql: str, *, pause: float = 0.0) -> BaseException:
    with Session(engine) as db:
        def run():
            if pause:
                db.execute(text("SELECT 1"))
                time.sleep(pause)
            db.execute(text(sql))
        return raised(run)


RAISED = "DO $$ BEGIN RAISE EXCEPTION 'probe' USING ERRCODE = '{code}'; END $$"


@pytest.mark.parametrize("row, code", [
    ("6", "40001"), ("7", "40P01"), ("9", "53000"), ("9", "58000"), ("9", "XX000"),
    ("10", "22012"), ("10", "23505"), ("10", "42P01"), ("10", "P0001"), ("11", "ZZ999"),
])
def test_bg15_unchanged_rows_keep_their_summary(pg, row, code) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        exc = _importer_case(engine, RAISED.format(code=code))
        reg = _register_case(engine, pg, lambda db: db.execute(text(RAISED.format(code=code))))
    assert sqlstate_of(exc) == code and not connection_lost(exc)
    category, summary = classify(exc)
    assert category == "database_error"
    assert summary == f"Database error ({type(exc).__name__})"      # unchanged
    assert type(reg) is RequestRegisterUnavailable
    assert reg.summary.startswith("probe failed (")


def test_bg15_row_8_class_08_is_connection_lost(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        exc = _importer_case(engine, RAISED.format(code="08006"))
        reg = _register_case(engine, pg, lambda db: db.execute(text(RAISED.format(code="08006"))))
    assert classify(exc)[1].startswith("database_connection_lost: ")
    assert type(reg) is RequestRegisterUnavailable


def test_bg15_row_3_budget_and_operator_cancel(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        budget = _importer_case(engine, "SELECT pg_sleep(10)")
        reg_budget = _register_case(engine, pg, lambda db: db.execute(text("SELECT pg_sleep(10)")))

        def cancelled(connection_factory):
            with connection_factory() as db:
                pid = db.connection().connection.dbapi_connection.info.backend_pid
                timer = threading.Timer(0.5, lambda: execute(
                    pg, "SELECT pg_cancel_backend(:p)", p=pid))
                timer.start()
                try:
                    return raised(lambda: db.execute(text("SELECT pg_sleep(2.5)")))
                finally:
                    timer.join()

        operator = cancelled(lambda: Session(engine))

        def reg_work(db):
            pid = db.connection().connection.dbapi_connection.info.backend_pid
            timer = threading.Timer(0.5, lambda: execute(pg, "SELECT pg_cancel_backend(:p)",
                                                         p=pid))
            timer.start()
            try:
                db.execute(text("SELECT pg_sleep(2.5)"))
            finally:
                timer.join()

        reg_operator = _register_case(engine, pg, reg_work)
    assert classify(budget)[1].startswith("transaction_budget_exceeded: ")
    assert isinstance(reg_budget, RequestRegisterBudgetExceeded)
    assert sqlstate_of(operator) == "57014" and not is_budget_cancel(operator)
    assert classify(operator)[1].startswith("statement_cancelled: ")
    assert type(reg_operator) is RequestRegisterUnavailable          # not the budget subclass


# --- WB-4 tolerance (approved 2026-12-23): 50 ms, attribution only -----------------------------


class _Cancelled(Exception):
    def __init__(self, sqlstate: str | None):
        super().__init__(sqlstate)
        self.sqlstate = sqlstate


def _info(remainder_ms: int, started: float = 0.0) -> dict:
    return {budget_module._REMAINDER_KEY: remainder_ms,  # noqa: SLF001
            budget_module._STARTED_KEY: started}  # noqa: SLF001


def test_wb4_tolerance_is_one_central_value_of_50_ms() -> None:
    assert WB4_CLOCK_TOLERANCE_MS == 50
    source = open(budget_module.__file__, encoding="utf-8").read()
    # Used in exactly one comparison; never in the SQL that sets a timeout.
    assert source.count("+ WB4_CLOCK_TOLERANCE_MS") == 1
    assert "WB4" not in budget_module._REMAINDER_SQL  # noqa: SLF001
    assert "50" not in budget_module._REMAINDER_SQL  # noqa: SLF001


@pytest.mark.parametrize("remainder_ms, elapsed_s, expected", [
    (3000, 3.0, True),          # exactly the remainder
    (3000, 3.5, True),          # later than the remainder
    (3050, 3.0, True),          # 50 ms short: the boundary, still the budget
    (3049, 3.0, True),          # 49 ms short
    (3051, 3.0, False),         # 51 ms short: outside the tolerance
    (3100, 3.0, False),         # 100 ms short
    (3000, 0.5, False),         # an early cancel (e.g. an operator after 0.5 s)
])
def test_wb4_boundary_is_deterministic(remainder_ms, elapsed_s, expected) -> None:
    exc = _Cancelled("57014")
    assert budget_module._budget_cancel(  # noqa: SLF001
        _info(remainder_ms), exc, now=elapsed_s) is expected


@pytest.mark.parametrize("sqlstate", [None, "55P03", "25P03", "40001", "08006"])
def test_wb4_other_sqlstates_are_never_the_budget(sqlstate) -> None:
    assert budget_module._budget_cancel(  # noqa: SLF001
        _info(1000), _Cancelled(sqlstate), now=99.0) is False


def test_wb4_without_listener_marks_never_the_budget() -> None:
    exc = _Cancelled("57014")
    for info in ({}, {budget_module._REMAINDER_KEY: 1},  # noqa: SLF001
                 {budget_module._STARTED_KEY: 0.0}):  # noqa: SLF001
        assert budget_module._budget_cancel(info, exc, now=99.0) is False  # noqa: SLF001


def _shift_start_mark(engine, monkeypatch, seconds: float) -> None:
    """Moves the client start mark ``seconds`` later after every remainder:
    a deterministic client/server clock difference of ``seconds``."""
    budget = installed_budget(engine)
    original = budget._set_remainder  # noqa: SLF001

    def shifted(dbapi_connection, info, **kwargs):
        original(dbapi_connection, info, **kwargs)
        info[budget_module._STARTED_KEY] += seconds  # noqa: SLF001

    monkeypatch.setattr(budget, "_set_remainder", shifted)


@pytest.mark.parametrize("shift, budget_expected", [(0.030, True), (0.200, False)])
def test_wb4_real_budget_cancel_with_a_clock_difference(
        pg, monkeypatch, shift, budget_expected) -> None:  # noqa: F811
    """A real budget 57014 (statement path, importer and register) with a
    client/server difference of 30 ms (within) and 200 ms (outside)."""
    with budget_engine(pg) as engine:
        _shift_start_mark(engine, monkeypatch, shift)
        exc = _importer_case(engine, "SELECT pg_sleep(10)")
        reg = _register_case(engine, pg, lambda db: db.execute(text("SELECT pg_sleep(10)")))
        assert_clean_pool(engine)
    assert sqlstate_of(exc) == "57014"
    assert is_budget_cancel(exc) is budget_expected
    summary = "transaction_budget_exceeded" if budget_expected else "statement_cancelled"
    assert classify(exc) == ("database_error", f"{summary}: Database error (OperationalError)")
    if budget_expected:
        assert isinstance(reg, RequestRegisterBudgetExceeded)
    else:
        assert type(reg) is RequestRegisterUnavailable


def test_wb4_commit_preparation_budget_cancel_within_the_tolerance(
        pg, monkeypatch) -> None:  # noqa: F811
    """Phase (a) uses the same rule: a 57014 of the commit listener with a
    30 ms clock difference stays ``transaction_budget_exceeded``."""
    deferred_trigger(pg, "bg_slow_commit3", "PERFORM pg_sleep(10);")
    with budget_engine(pg) as engine:
        _shift_start_mark(engine, monkeypatch, 0.030)
        with Session(engine) as db:
            db.execute(text("INSERT INTO bg_slow_commit3 VALUES (1)"))
            exc = raised(db.commit)
        assert_clean_pool(engine)
    assert isinstance(exc, IngestionCommitPreparationError)
    assert commit_phase_of(exc) == COMMIT_PREPARING and is_budget_cancel(exc)
    assert database_failure_summary(exc) == "transaction_budget_exceeded"


def test_wb4_tolerance_changes_no_postgresql_timeout(pg) -> None:  # noqa: F811
    """The effective statement_timeout is exactly the remainder the listener
    computed (no 50 ms added); the session timeouts stay the settings."""
    with budget_engine(pg) as engine:
        with engine.connect() as connection:
            settings = dict(connection.execute(text(
                "SELECT name, setting FROM pg_settings WHERE name IN "
                "('statement_timeout', 'lock_timeout', "
                "'idle_in_transaction_session_timeout')")).all())
            remainder = connection.info[budget_module._REMAINDER_KEY]  # noqa: SLF001
            connection.rollback()
    budgets = ingestion_budgets(SMALL)
    assert int(settings["statement_timeout"]) == remainder <= budgets.statement_budget_ms
    assert int(settings["lock_timeout"]) == budgets.importer_lock_timeout_seconds * 1000
    assert int(settings["idle_in_transaction_session_timeout"]) == (
        budgets.idle_in_transaction_timeout_seconds * 1000)
    assert budgets.session_options() == (
        f"-c statement_timeout={budgets.statement_budget_ms}",
        f"-c lock_timeout={budgets.importer_lock_timeout_seconds * 1000}",
        f"-c idle_in_transaction_session_timeout="
        f"{budgets.idle_in_transaction_timeout_seconds * 1000}")


def test_bg15_row_4_lock_timeouts(pg) -> None:  # noqa: F811
    create_scratch(pg)
    execute(pg, "INSERT INTO bg_rows (id, v) VALUES (1, 'a')")
    sql = "SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE"
    with budget_engine(pg) as engine, held(pg, sql):
        importer = _importer_case(engine, sql)
        reg = _register_case(engine, pg, lambda db: db.execute(text(sql)))
    assert classify(importer)[1].startswith("importer_lock_timeout: ")
    setattr(importer, "ingestion_step", "heartbeat")
    assert classify(importer)[1].startswith("import_run_lock_timeout: ")
    assert isinstance(reg, RequestRegisterLockTimeout)               # unchanged (L)


def test_bg15_row_5_idle_in_transaction(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        importer = _importer_case(engine, "SELECT 1", pause=I_IDLE + 0.8)

        def idle(db):
            db.execute(text("SELECT 1"))
            time.sleep(I_IDLE + 0.8)
            db.execute(text("SELECT 1"))

        reg = _register_case(engine, pg, idle)
    assert classify(importer)[1].startswith("idle_in_transaction_timeout: ")
    assert type(reg) is RequestRegisterUnavailable


def test_bg15_rows_9_and_13_lost_connections(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        with Session(engine) as db:
            db.execute(text("SELECT 1"))
            pid = db.connection().connection.dbapi_connection.info.backend_pid
            execute(pg, "SELECT pg_terminate_backend(:p)", p=pid)
            time.sleep(0.2)
            terminated = raised(lambda: db.execute(text("SELECT 1")))
        with Session(engine) as db:
            db.execute(text("SELECT 1"))
            db.connection().connection.dbapi_connection.close()
            closed = raised(lambda: db.execute(text("SELECT 1")))

        def close_raw(db):
            db.execute(text("SELECT 1"))
            db.connection().connection.dbapi_connection.close()
            db.execute(text("SELECT 1"))

        reg = _register_case(engine, pg, close_raw)
        assert engine.pool.checkedout() == 0
    assert connection_lost(terminated)
    assert classify(terminated)[1].startswith("database_connection_lost: ")
    assert sqlstate_of(closed) is None and connection_lost(closed)
    assert classify(closed)[1].startswith("database_connection_lost: ")
    assert type(reg) is RequestRegisterUnavailable


def test_bg15_row_12_no_sqlstate_and_non_sqlalchemy_errors_are_unchanged(pg) -> None:  # noqa: F811
    with budget_engine(pg) as engine:
        with Session(engine) as db:
            exc = raised(lambda: db.execute(text("SELECT 1 WHERE false")).scalar_one())
    assert isinstance(exc, NoResultFound)
    assert classify(exc) == ("database_error", "Database error (NoResultFound)")
    assert classify(ValueError("x")) == ("internal_error", "Unexpected error (ValueError)")


def test_bg15_row_1_commit_preparation_is_a_statement_error(pg) -> None:  # noqa: F811
    """Row 1, phase (a): the commit listener's statements fail (a refused
    deferred constraint, the budget used up). The COMMIT is not sent; the
    importer classifies the original error like a statement; the register
    keeps "commit outcome uncertain" (decision 115, not downgraded)."""
    create_scratch(pg)
    deferred_trigger(pg, "bg_refuse", "RAISE EXCEPTION 'refused' USING ERRCODE = '23514';")
    with budget_engine(pg) as engine:
        with Session(engine) as db:
            db.execute(text("INSERT INTO bg_refuse VALUES (1)"))
            refused = raised(lambda: LL2Importer._commit(db))  # noqa: SLF001
        assert_clean_pool(engine)
        reg_refused = _register_case(
            engine, pg, lambda db: db.execute(text("INSERT INTO bg_refuse VALUES (2)")))
        with Session(engine) as db:
            db.execute(text("SELECT pg_sleep(1.6)"))
            time.sleep(1.6)
            used_up = raised(lambda: LL2Importer._commit(db))  # noqa: SLF001
        assert_clean_pool(engine)

        def spend(db):
            db.execute(text("SELECT pg_sleep(1.6)"))
            time.sleep(1.6)

        reg_used_up = _register_case(engine, pg, spend)
        assert_clean_pool(engine)
    assert isinstance(refused, IngestionCommitPreparationError)
    assert commit_phase_of(refused) == COMMIT_PREPARING and sqlstate_of(refused) == "23514"
    assert classify(refused) == ("database_error",
                                 "Database error (IngestionCommitPreparationError)")
    assert scalar(pg, "SELECT count(*) FROM bg_refuse") == 0
    assert isinstance(used_up, IngestionCommitPreparationError)
    assert classify(used_up) == ("database_error", "transaction_budget_exceeded: Database "
                                                   "error (IngestionCommitPreparationError)")
    for reg in (reg_refused, reg_used_up):
        assert type(reg) is RequestRegisterUnavailable
        assert reg.summary == "probe commit outcome uncertain (IngestionCommitPreparationError)"


@pytest.mark.parametrize("committed", [True, False])
def test_bg15_row_2_a_failing_dbapi_commit_is_always_uncertain(
        pg, monkeypatch, committed) -> None:  # noqa: F811
    """Row 2, phase (b), by injection into ``dialect.do_commit``: the
    importer gets ``ImporterCommitUncertain`` whether the data was in fact
    committed or not; the register reports "commit outcome uncertain"."""
    create_scratch(pg)
    with budget_engine(pg) as engine:
        trace = Trace(engine, monkeypatch)
        armed = {"on": True}
        fault = CommitFault(engine, monkeypatch, committed=committed,
                            armed=lambda: armed["on"])
        with Session(engine) as db:
            db.execute(text("INSERT INTO bg_rows (id, v) VALUES (1, 'a')"))
            uncertain = raised(lambda: LL2Importer._commit(db))  # noqa: SLF001
        assert_clean_pool(engine)
        armed["on"] = False                 # only the probe's own commit fails

        def probe(db):
            db.execute(text("INSERT INTO bg_rows (id, v) VALUES (2, 'b')"))
            armed["on"] = True

        reg = _register_case(engine, pg, probe)
        armed["on"] = False
        assert_clean_pool(engine)
        trace.close()
    assert fault.injected == 2
    # Really phase (b): the commit listener finished (remainder and SET
    # CONSTRAINTS) and the error came from the DBAPI COMMIT.
    commit_index = trace.entries.index(("commit",))
    assert trace.entries[commit_index - 1][0] == "set"
    assert isinstance(uncertain, ImporterCommitUncertain)
    assert not isinstance(uncertain.original, IngestionCommitPreparationError)
    assert isinstance(uncertain.original, OperationalError)
    assert commit_phase_of(uncertain.original) == COMMIT_DBAPI
    assert classify(uncertain) == ("database_error",
                                   "commit_outcome_uncertain: Database error (OperationalError)")
    assert type(reg) is RequestRegisterUnavailable
    assert reg.summary == "probe commit outcome uncertain (OperationalError)"
    # The real outcome differs per variant; the classification does not.
    assert scalar(pg, "SELECT count(*) FROM bg_rows") == (2 if committed else 0)


# --- PG-G3c: three summaries through the importer -----------------------------------------


@pytest.mark.parametrize("case", ["lock", "budget", "error"])
def test_pg_g3c_register_failures_through_the_importer(pg, registry, monkeypatch,
                                                         case) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    original = RequestRegister._step  # noqa: SLF001

    def step(self, name, db):
        if name == "gate:before_update":
            if case == "budget":
                db.execute(text("SELECT pg_sleep(10)"))
            elif case == "error":
                db.execute(text(RAISED.format(code="40001")))
        original(self, name, db)

    monkeypatch.setattr(RequestRegister, "_step", step)
    with budget_engine(pg) as engine:
        if case == "lock":
            # Held until the register's own wait of L (1 s) ended in its
            # RequestRegisterLockTimeout, released right then, so that the
            # failure transition of the guard gets the lock (deterministic;
            # a fixed release time raced with a slow start of the run).
            holder = hold_scope_lock(pg, ACCOUNT_SCOPE_KEYS[KEY])
            original_transaction = RequestRegister._transaction  # noqa: SLF001
            timed_out = []

            def transaction(self, *args, **kwargs):
                try:
                    return original_transaction(self, *args, **kwargs)
                except RequestRegisterLockTimeout:
                    if not timed_out:
                        timed_out.append(True)
                        holder.rollback()
                    raise

            monkeypatch.setattr(RequestRegister, "_transaction", transaction)
            try:
                report = small_importer(engine, registry, fake).run("initial")
            finally:
                holder.close()
            assert timed_out == [True]
        else:
            report = small_importer(engine, registry, fake).run("initial")
    row = run_row(pg, report.import_run_id)
    expected = {"lock": "Request register unavailable (account_scope_lock_timeout)",
                "budget": "Request register unavailable (transaction_budget_exceeded)",
                "error": "Request register unavailable (gate failed (OperationalError))"}
    assert row["status"] == "failed" and row["error_category"] == "database_error"
    assert row["error_summary"] == expected[case]
    assert fake.requests == []                                 # never an HTTP request


# --- PG-G10: the heartbeat lock timeout L_imp ---------------------------------------------


def test_pg_g10_heartbeat_55p03_is_import_run_lock_timeout(
        pg, registry, monkeypatch) -> None:  # noqa: F811
    """The heartbeat's lock wait ends with 55P03 after ``L_imp``.

    Measured on both clocks (2026-12-23 analysis): the server enforces
    ``lock_timeout`` with its own realtime clock, which in the Docker
    Desktop test VM can step forward by more than 0.6 s; a lock timeout
    then fires early in real time (the client clock), although the server
    counted the full ``L_imp``. The setting in force and the server-clock
    wait are therefore asserted as well; the client-clock asserts are kept
    unchanged, and their message shows both clocks."""
    import app.ingestion.sources.launch_library_2.importer as importer_module

    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    holder: list[Session] = []
    ll2 = ll2_config()
    wait: dict[str, object] = {}
    original_heartbeat = importer_module.commit_heartbeat

    def heartbeat(db, run_id, registry=None):
        if wait:
            return original_heartbeat(db, run_id, registry)
        setting, server_started = db.execute(text(
            "SELECT current_setting('lock_timeout'), "
            "extract(epoch FROM clock_timestamp())")).one()
        client_started = time.monotonic()
        try:
            return original_heartbeat(db, run_id, registry)
        except Exception as exc:
            wait.update(
                setting=setting, sqlstate=sqlstate_of(exc),
                client_s=time.monotonic() - client_started,
                server_s=float(scalar(pg, "SELECT extract(epoch FROM clock_timestamp())")
                               - server_started))
            raise

    monkeypatch.setattr(importer_module, "commit_heartbeat", heartbeat)

    def client_factory(hooks):
        run_id = scalar(pg, "SELECT max(id) FROM import_runs")
        session = pg()
        session.execute(text("SELECT id FROM import_runs WHERE id = :id FOR NO KEY UPDATE"),
                        {"id": run_id})
        holder.append(session)
        return fake.client(ll2, hooks)

    def release(name, db):
        if name == STEP_FAILURE_AFTER_SCOPE_LOCK and holder:
            holder[0].rollback()
            holder[0].close()

    with budget_engine(pg) as engine:
        started = time.monotonic()
        report = small_importer(engine, registry, fake, client_factory=client_factory,
                                guard_step_hook=release).run("initial")
        elapsed = time.monotonic() - started
    row = run_row(pg, report.import_run_id)
    assert row["status"] == "failed" and row["error_category"] == "database_error"
    assert row["error_summary"].startswith("import_run_lock_timeout: Database error")
    assert fake.requests == []
    # L_imp itself is the lock timeout in force (not L = 1 s), and the
    # server counted at least L_imp - 0.2 s on its own clock.
    assert wait["setting"] == f"{int(L_IMP)}s" and wait["sqlstate"] == "55P03"
    assert wait["server_s"] >= L_IMP - 0.2, wait
    assert L_IMP - 0.2 <= elapsed < L_IMP + 3, {"run_elapsed_client_s": elapsed, **wait}


# --- PG-G10r: 55P03 on the source lock during run creation ----------------------------------


SOURCE_LOCK = "SELECT id FROM external_data_sources WHERE key = :k FOR UPDATE"
CREATION_TEXT = ("Source lock not obtained within 2 s; no import run was created and "
                 "nothing was sent. Try again later.")


def test_pg_g10r_run_creation_lock_timeout_creates_nothing(pg, registry) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    with budget_engine(pg) as engine, held(pg, SOURCE_LOCK, k=KEY):
        exc = raised(lambda: small_importer(engine, registry, fake).run("initial"))
    assert isinstance(exc, LL2ImportError) and str(exc) == CREATION_TEXT
    assert all_runs(pg) == []
    assert scalar(pg, "SELECT count(*) FROM external_api_requests") == 0
    assert fake.requests == []


def test_pg_g10r_retry_lock_timeout_leaves_the_failed_run_unchanged(
        pg, registry) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    fake.before = lambda f, request: httpx.Response(400)
    with budget_engine(pg) as engine:
        failed = small_importer(engine, registry, fake).run("initial")
        assert failed.status == "failed"
        before_runs = all_runs(pg)
        before_requests = scalar(pg, "SELECT count(*) FROM external_api_requests")
        sent = len(fake.requests)
        with held(pg, SOURCE_LOCK, k=KEY):
            exc = raised(lambda: small_importer(engine, registry, fake).retry(
                failed.import_run_id))
    assert isinstance(exc, LL2ImportError) and str(exc) == CREATION_TEXT
    assert all_runs(pg) == before_runs                       # no attempt row, run unchanged
    assert scalar(pg, "SELECT count(*) FROM external_api_requests") == before_requests
    assert len(fake.requests) == sent


def test_pg_g10r_import_command_exit_code_1(pg, registry, monkeypatch) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    monkeypatch.setattr(commands, "get_settings", lambda: SMALL)
    monkeypatch.setattr("app.ingestion.sources.launch_library_2.importer.get_settings",
                        lambda: SMALL)
    env = {"APP_ENV": "test"}
    with budget_engine(pg) as engine, held(pg, SOURCE_LOCK, k=KEY):
        code, output = commands.import_command(
            sessionmaker(bind=engine, autoflush=False), KEY, "initial", environ=env,
            registry=registry,
            client_factory=lambda hooks: fake.client(commands._settings(KEY, env), hooks),
            clock=lambda: NOW)
    assert code == 1 and output == f"Error: {CREATION_TEXT}"
    assert all_runs(pg) == [] and fake.requests == []


def test_run_creation_budget_and_lost_connection_create_nothing(
        pg, registry, monkeypatch) -> None:  # noqa: F811
    """WB-6: ``57014`` and a lost connection during run creation map to
    ``LL2ImportError``; other database errors keep today's behaviour."""
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    original = LL2Importer._lock_source  # noqa: SLF001
    for mode in ("budget", "lost", "other"):
        def lock_source(self, db, mode=mode):
            source = original(self, db)
            if mode == "budget":
                db.execute(text("SELECT pg_sleep(10)"))
            elif mode == "lost":
                db.connection().connection.dbapi_connection.close()
                db.execute(text("SELECT 1"))
            else:
                db.execute(text(RAISED.format(code="40001")))
            return source

        with monkeypatch.context() as patch:
            patch.setattr(LL2Importer, "_lock_source", lock_source)
            with budget_engine(pg) as engine:
                exc = raised(lambda: small_importer(engine, registry, fake).run("initial"))
        if mode == "other":
            assert isinstance(exc, OperationalError) and sqlstate_of(exc) == "40001"
        else:
            reason = {"budget": "Run creation was cancelled (transaction_budget_exceeded)",
                      "lost": "The database connection was lost during run creation "
                              "(database_connection_lost)"}[mode]
            assert isinstance(exc, LL2ImportError)
            assert str(exc) == (f"{reason}; no import run was created and nothing was "
                                "sent. Try again later.")
        assert all_runs(pg) == [] and fake.requests == []


def _refuse_run_rows_at_commit(pg, condition: str) -> None:  # noqa: F811
    """A deferred constraint trigger on ``import_runs`` that refuses the
    rows matching ``condition`` (SQLSTATE 23514). Since the approved BG-6
    fix it fires inside the commit listener's SET CONSTRAINTS (phase (a))."""
    execute(pg, "CREATE FUNCTION bg_refuse_run() RETURNS trigger LANGUAGE plpgsql AS "
                f"$$ BEGIN IF {condition} THEN RAISE EXCEPTION 'refused' USING "
                "ERRCODE = '23514'; END IF; RETURN NULL; END $$")
    execute(pg, "CREATE CONSTRAINT TRIGGER bg_refuse_run AFTER INSERT OR UPDATE ON "
                "import_runs DEFERRABLE INITIALLY DEFERRED FOR EACH ROW "
                "EXECUTE FUNCTION bg_refuse_run()")


def uncertain_creation(run_id: int) -> str:
    """The ``LL2ImportError`` text of an uncertain creation commit (WB-6,
    approved as design behaviour 2026-12-24), naming the flushed run id."""
    return ("The commit of the run creation has an uncertain outcome "
            f"(commit_outcome_uncertain; OperationalError): an import run (id {run_id}) "
            "may have been created and started, but nothing was sent. Check "
            "`ll2-import status`; a run left running is recovered by `ingestion "
            "fail-stale` once it is stale.")


def still_running(run_id: int) -> str:
    return (f"Import run {run_id} of '{KEY}' is still running; wait for it or mark it "
            "failed with 'ingestion fail-stale'")


def started_run_ids(monkeypatch) -> list[int]:
    """The ids passed to ``start_import_run`` from now on (the run row the
    creation flushed), whether or not its commit goes through."""
    started: list[int] = []
    original = ImportRunService.start_import_run

    def spy(self, import_run_id, *args, **kwargs):
        started.append(import_run_id)
        return original(self, import_run_id, *args, **kwargs)

    monkeypatch.setattr(ImportRunService, "start_import_run", spy)
    return started


@pytest.mark.parametrize("committed", [True, False])
def test_run_creation_commit_phase_b_is_uncertain_and_says_so(
        pg, registry, monkeypatch, committed) -> None:  # noqa: F811
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    started = started_run_ids(monkeypatch)
    with budget_engine(pg) as engine:
        fault = CommitFault(engine, monkeypatch, committed=committed,
                            armed=lambda: fault.calls == 1)       # the creation commit
        exc = raised(lambda: small_importer(engine, registry, fake).run("initial"))
        assert_clean_pool(engine)
    assert fault.injected == 1 and len(started) == 1
    assert isinstance(exc, LL2ImportError) and str(exc) == uncertain_creation(started[0])
    assert isinstance(exc.__cause__, ImporterCommitUncertain)
    assert commit_phase_of(exc.__cause__.original) == COMMIT_DBAPI
    runs = all_runs(pg)
    # Committed: the run exists and is running (fail-stale recovers it),
    # which is why the message never claims that no run was created.
    # Not committed: no row with the named id exists.
    assert [(run["id"], run["status"]) for run in runs] == (
        [(started[0], "running")] if committed else [])
    assert fake.requests == []
    assert scalar(pg, "SELECT count(*) FROM external_api_requests") == 0


@pytest.mark.parametrize("committed", [True, False])
def test_retry_creation_commit_phase_b_is_uncertain_and_says_so(
        pg, registry, monkeypatch, committed) -> None:  # noqa: F811
    """WB-6 for ``retry`` (owner decision 2026-12-24): an uncertain
    commit of the retry's creation is an ``LL2ImportError`` naming the
    attempt's id; no ``_execute``, no request row, no HTTP, the failed run
    unchanged. Committed: exactly one attempt, ``running``, and a second
    retry is refused while it runs (no second attempt). Not committed: no
    attempt row, and a later retry creates exactly one attempt."""
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    fake.before = lambda f, request: httpx.Response(400)
    with budget_engine(pg) as engine:
        failed = small_importer(engine, registry, fake).run("initial")
        assert failed.status == "failed"
        before_runs = all_runs(pg)
        before_requests = scalar(pg, "SELECT count(*) FROM external_api_requests")
        sent = len(fake.requests)
        started = started_run_ids(monkeypatch)
        fault = CommitFault(engine, monkeypatch, committed=committed,
                            armed=lambda: fault.calls == 1)       # the retry's creation commit
        exc = raised(lambda: small_importer(engine, registry, fake).retry(
            failed.import_run_id))
        assert_clean_pool(engine)
        assert fault.injected == 1 and len(started) == 1
        attempt_id = started[0]
        assert isinstance(exc, LL2ImportError) and str(exc) == uncertain_creation(attempt_id)
        assert isinstance(exc.__cause__, ImporterCommitUncertain)
        assert commit_phase_of(exc.__cause__.original) == COMMIT_DBAPI
        after_runs = all_runs(pg)
        assert after_runs[:len(before_runs)] == before_runs      # the failed run unchanged
        assert scalar(pg, "SELECT count(*) FROM external_api_requests") == before_requests
        assert len(fake.requests) == sent                        # nothing sent
        if committed:
            [attempt] = after_runs[len(before_runs):]
            assert (attempt["id"], attempt["status"], attempt["attempt"],
                    attempt["retry_of_import_run_id"], attempt["run_key"]) == (
                attempt_id, "running", 2, failed.import_run_id, before_runs[0]["run_key"])
            # The follow-up retry of the same failed run is refused.
            again = raised(lambda: small_importer(engine, registry, fake).retry(
                failed.import_run_id))
            assert isinstance(again, LL2ImportError)
            assert str(again) == still_running(attempt_id)
            assert all_runs(pg) == after_runs
            assert len(started) == 1 and len(fake.requests) == sent
        else:
            assert after_runs == before_runs                     # no attempt row
            # A later retry creates exactly one attempt (and runs it).
            small_importer(engine, registry, fake).retry(failed.import_run_id)
            attempts = [run for run in all_runs(pg)
                        if run["retry_of_import_run_id"] == failed.import_run_id]
            assert len(attempts) == 1 and attempts[0]["attempt"] == 2
            assert attempts[0]["id"] != attempt_id
        assert_clean_pool(engine)


def test_follow_up_after_a_committed_uncertain_run_creation_is_refused(
        pg, registry, monkeypatch) -> None:  # noqa: F811
    """WB-6 (owner decision 2026-12-24): after the creation commit went
    through but its response was lost, every follow-up attempt (each run
    kind, a retry of that run, and the CLI) is refused by the active-run
    check while the run is ``running``: no second run, the run is not
    marked failed, nothing is sent; the CLI exits with 1."""
    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    started = started_run_ids(monkeypatch)
    monkeypatch.setattr(commands, "get_settings", lambda: SMALL)
    monkeypatch.setattr("app.ingestion.sources.launch_library_2.importer.get_settings",
                        lambda: SMALL)
    env = {"APP_ENV": "test"}
    with budget_engine(pg) as engine:
        fault = CommitFault(engine, monkeypatch, committed=True,
                            armed=lambda: fault.calls == 1)       # the creation commit
        first = raised(lambda: small_importer(engine, registry, fake).run("initial"))
        assert fault.injected == 1 and len(started) == 1
        run_id = started[0]
        assert isinstance(first, LL2ImportError) and str(first) == uncertain_creation(run_id)
        before = all_runs(pg)
        assert [(run["id"], run["status"]) for run in before] == [(run_id, "running")]
        refusals = [raised(lambda kind=kind: small_importer(engine, registry, fake).run(kind))
                    for kind in ("initial", "incremental", "reconciliation")]
        refusals.append(raised(lambda: small_importer(engine, registry, fake).retry(run_id)))
        code, output = commands.import_command(
            sessionmaker(bind=engine, autoflush=False), KEY, "initial", environ=env,
            registry=registry,
            client_factory=lambda hooks: fake.client(commands._settings(KEY, env), hooks),
            clock=lambda: NOW)
        assert_clean_pool(engine)
    assert fault.injected == 1                     # every later commit passed unchanged
    for exc in refusals:
        assert isinstance(exc, LL2ImportError) and str(exc) == still_running(run_id)
    assert code == 1 and output == f"Error: {still_running(run_id)}"
    assert all_runs(pg) == before                  # no second run, status still running
    assert started == [run_id]                     # no other run was started
    assert fake.requests == []
    assert scalar(pg, "SELECT count(*) FROM external_api_requests") == 0


def test_run_creation_refused_deferred_constraint_keeps_todays_behaviour(
        pg, registry) -> None:  # noqa: F811
    """Phase (a) during run creation with a SQLSTATE other than 55P03,
    57014 or a lost connection: propagated unchanged (WB-6), nothing
    created, nothing sent."""
    create_ll2_source(pg, registry)
    _refuse_run_rows_at_commit(pg, "TG_OP = 'INSERT'")
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    with budget_engine(pg) as engine:
        exc = raised(lambda: small_importer(engine, registry, fake).run("initial"))
        assert_clean_pool(engine)
    assert isinstance(exc, IngestionCommitPreparationError) and sqlstate_of(exc) == "23514"
    assert all_runs(pg) == [] and fake.requests == []


# --- The heartbeat's own commit through the importer -----------------------------------------


@pytest.mark.parametrize("committed", [True, False])
def test_heartbeat_commit_phase_b_is_commit_outcome_uncertain(
        pg, registry, monkeypatch, committed) -> None:  # noqa: F811
    """Phase (b) of the heartbeat's commit (injection into
    ``dialect.do_commit`` while the first heartbeat commits)."""
    import app.ingestion.sources.launch_library_2.importer as importer_module

    create_ll2_source(pg, registry)
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    state = {"armed": False}
    original = importer_module.commit_heartbeat

    def heartbeat(db, run_id, registry=None):
        state["armed"] = True
        try:
            original(db, run_id, registry)
        finally:
            state["armed"] = False

    monkeypatch.setattr(importer_module, "commit_heartbeat", heartbeat)
    with budget_engine(pg) as engine:
        fault = CommitFault(engine, monkeypatch, committed=committed,
                            armed=lambda: state["armed"])
        report = small_importer(engine, registry, fake).run("initial")
        assert_clean_pool(engine)
    assert fault.injected == 1
    row = run_row(pg, report.import_run_id)
    assert row["status"] == "failed" and row["error_category"] == "database_error"
    assert row["error_summary"] == "commit_outcome_uncertain: Database error (OperationalError)"
    assert fake.requests == []


def test_heartbeat_refused_deferred_constraint_is_a_statement_error(
        pg, registry) -> None:  # noqa: F811
    """Phase (a) of the heartbeat's commit: a deferred constraint refuses
    inside SET CONSTRAINTS; COMMIT not sent; ordinary database error."""
    create_ll2_source(pg, registry)
    _refuse_run_rows_at_commit(
        pg, "TG_OP = 'UPDATE' AND OLD.status = 'running' AND NEW.status = 'running'")
    fake = FakeLL2([make_launch(1, NOW - timedelta(days=1))])
    with budget_engine(pg) as engine:
        report = small_importer(engine, registry, fake).run("initial")
        assert_clean_pool(engine)
    row = run_row(pg, report.import_run_id)
    assert row["status"] == "failed" and row["error_category"] == "database_error"
    assert row["error_summary"] == "Database error (IngestionCommitPreparationError)"
    assert fake.requests == []


# --- I-1: the longest legitimate pause inside a transaction ---------------------------------


def test_i1_idle_gaps_inside_importer_transactions_stay_well_below_i_idle(
        pg, registry, monkeypatch) -> None:  # noqa: F811
    """I-1: a page of 100 detailed launches with payload flights, a
    reconciliation with id lookups (phase B) and the completion guard,
    on the default budgets (``I_idle`` 10 s)."""
    create_ll2_source(pg, registry)
    launches = [make_launch(n, NOW - timedelta(days=1), flights=(n * 10, n * 10 + 1, n * 10 + 2))
                for n in range(1, 101)]
    fake = FakeLL2(launches)
    defaults = Settings.from_env({"APP_ENV": "test"})
    gaps: list[float] = []
    with budget_engine(pg, defaults) as engine:
        last: dict[int, float] = {}

        def on_statement(conn, cursor, statement, parameters, context, executemany):
            key = id(conn.connection.dbapi_connection)
            now = time.monotonic()
            status = cursor.connection.info.transaction_status.name
            if status == "INTRANS" and key in last:
                gaps.append(now - last[key])
            last[key] = now

        def on_end(conn):
            last.pop(id(conn.connection.dbapi_connection), None)

        event.listen(engine, "before_cursor_execute", on_statement)
        event.listen(engine, "commit", on_end)
        event.listen(engine, "rollback", on_end)
        first = small_importer(engine, registry, fake, settings=defaults,
                               page_size=100).run("initial")
        fake.hidden_from_listing.update(launch["id"] for launch in launches[:10])
        second = small_importer(engine, registry, fake, settings=defaults,
                                page_size=100).run("reconciliation")
    assert first.status in ("completed", "completed_with_warnings")
    assert second.status in ("completed", "completed_with_warnings")
    longest = max(gaps)
    _record("I-1", {"statements_measured": len(gaps), "max_gap_ms": round(longest * 1000, 2),
                    "p99_gap_ms": round(sorted(gaps)[int(len(gaps) * 0.99) - 1] * 1000, 2),
                    "i_idle_s": 10})
    assert longest < 5.0                                  # well below I_idle = 10 s
