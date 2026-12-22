"""WP3 of phase 3.5.3: data source registration with its required
account scope, on real PostgreSQL (TEST_DATABASE_URL).

Proofs (docs/phase-3-5-3-implementation-design.md, sections 1, 1.1, 4.5,
4.6 and 6.6):

* WP3-1 ... WP3-5, PG-I5: ``create_data_source(..., account_scope_key=)``
  (duplicate check, scope lookup before any insert, source, link);
* WP3-6 ... WP3-8: ``ll2-register-source`` with the LL2 scope mapping and
  the commit-time ``IntegrityError`` (O-13);
* WP3-11: the ``pg`` sessions no longer link a source themselves;
* PG-L1 / PG-L1n (O-10): the real foreign-key path of
  ``external_api_requests`` against the run lock of ``_lock_import_run``.

The test without ``account_scope_key`` (WP3-3) and the mapping checks
(WP3-7) need no database. Every other session is a separate connection;
"waits" is proven through ``pg_stat_activity``, "does not wait" with
``SET LOCAL lock_timeout`` plus a negative control that must fail with
``LockNotAvailable`` (SQLSTATE 55P03).
"""

import inspect
import sys
import time
import types
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.ingestion.registry import AdapterRegistry
from app.ingestion.sources.launch_library_2 import commands
from app.ingestion.sources.launch_library_2 import config as ll2_config
from app.ingestion.sources.launch_library_2.adapter import register_launch_library_2
from app.models.external_api import (
    ExternalApiAccountScope,
    ExternalDataSourceAccountScope,
)
from app.models.ingestion import ExternalDataSource
from app.schemas.ingestion import ExternalDataSourceCreate, ImportRunCreate
from app.services.errors import ServiceConflictError, ServiceValidationError
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ImportRunService,
    _lock_import_run,
)
from ingestion_support import pg  # noqa: F401  (fixture)

TRIGGER = "trg_external_data_sources_require_account_scope"
RUN_FK = "fk_external_api_requests_import_run_source"
LOCK_NOT_AVAILABLE = "55P03"
FOREIGN_KEY = "23503"
LOCK_WAIT_TIMEOUT = 10.0

# The approved mapping (decision 48), written out so that the test checks
# the content and not only that the code agrees with itself.
EXPECTED_LL2_SCOPES = {
    "launch_library_2": "launch_library_2_production",
    "launch_library_2_dev": "launch_library_2_development",
    "launch_library_2_dev_historical": "launch_library_2_development",
}

RUN_ROW = "SELECT id FROM import_runs WHERE id = :id"
INSERT_REQUEST = (
    "INSERT INTO external_api_requests (external_data_source_id, "
    "import_run_id, account_scope_id, request_class, request_type, "
    "parameters) VALUES (:source, :run, :scope, 'general', 'pg_l1', "
    "CAST('{}' AS jsonb)) RETURNING id"
)


# --- Helpers ----------------------------------------------------------------


def _create(pg, key: str = "source_a", scope: str = "test_scope", **fields) -> int:  # noqa: F811
    with pg() as db, db.begin():
        return ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key=key, name=key.replace("_", " ").title(),
                                     **fields),
            account_scope_key=scope,
        ).id


def _links(pg) -> list[tuple[str, str]]:  # noqa: F811
    """(source key, scope key) of every link, ordered by source key."""
    with pg() as db:
        return [tuple(row) for row in db.execute(
            select(ExternalDataSource.key, ExternalApiAccountScope.key)
            .join(ExternalDataSourceAccountScope,
                  ExternalDataSourceAccountScope.external_data_source_id
                  == ExternalDataSource.id)
            .join(ExternalApiAccountScope,
                  ExternalApiAccountScope.id
                  == ExternalDataSourceAccountScope.account_scope_id)
            .order_by(ExternalDataSource.key)
        ).all()]


def _count(pg, table: str) -> int:  # noqa: F811
    with pg() as db:
        return db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def _counts(pg) -> tuple[int, int]:  # noqa: F811
    return (_count(pg, "external_data_sources"),
            _count(pg, "external_data_source_account_scopes"))


def _backend_pid(db: Session) -> int:
    return db.execute(text("SELECT pg_backend_pid()")).scalar_one()


def _in_thread(pg, work: Callable[[Session], object], pids: list[int]):  # noqa: F811
    """Run ``work(db)`` in its own session; commit on success, roll back
    on failure (the exception reaches the future)."""
    def target():
        with pg() as db:
            db.execute(text("SET lock_timeout = '15s'"))
            pids.append(_backend_pid(db))
            try:
                result = work(db)
                db.commit()
                return result
            except BaseException:
                db.rollback()
                raise
    return target


def _wait_until_blocked(pg, pids: list[int], future: Future) -> None:  # noqa: F811
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    while not pids:
        if time.monotonic() > deadline:
            pytest.fail("background session did not start")
        time.sleep(0.01)
    with pg() as monitor:
        while time.monotonic() < deadline:
            if future.done():
                future.result()
                pytest.fail("the concurrent registration did not wait")
            waiting = monitor.execute(
                text("SELECT wait_event_type = 'Lock' FROM pg_stat_activity "
                     "WHERE pid = :pid"),
                {"pid": pids[0]},
            ).scalar()
            monitor.rollback()
            if waiting:
                return
            time.sleep(0.02)
    pytest.fail("timed out waiting for the concurrent registration to block")


@pytest.fixture
def ll2_registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    register_launch_library_2(registry)
    return registry


# --- WP3-1 (PG-T1, service variant) -----------------------------------------


@pytest.mark.parametrize("scope", ["test_scope", "spacetrack"])
def test_wp3_1_service_writes_source_and_link(pg, scope: str) -> None:  # noqa: F811
    source_id = _create(pg, scope=scope)
    assert _counts(pg) == (1, 1)
    assert _links(pg) == [("source_a", scope)]
    with pg() as db:
        link = db.get(ExternalDataSourceAccountScope, source_id)
        assert link is not None and link.external_data_source_id == source_id


def test_wp3_1_source_and_link_visible_in_the_same_transaction(pg) -> None:  # noqa: F811
    """Both rows are flushed by the service (the link immediately after
    the source), so the deferred check at commit finds the link."""
    with pg() as db:
        source = ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key="source_a", name="A"),
            account_scope_key="test_scope",
        )
        assert db.execute(
            text("SELECT count(*) FROM external_data_source_account_scopes "
                 "WHERE external_data_source_id = :id"), {"id": source.id}
        ).scalar_one() == 1
        # the check passes now, before commit
        db.execute(text(f"SET CONSTRAINTS {TRIGGER} IMMEDIATE"))
        db.commit()
    assert _counts(pg) == (1, 1)


# --- WP3-2 (PG-I5) -------------------------------------------------------------


@pytest.mark.parametrize("scope", ["unknown_scope", "", "Test_Scope", "test_scope "])
def test_wp3_2_pg_i5_unknown_scope_inserts_nothing(pg, scope: str) -> None:  # noqa: F811
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        statements.append(statement)

    with pg() as db:
        engine = db.get_bind()
        event.listen(engine, "before_cursor_execute", record)
        try:
            with pytest.raises(ServiceValidationError) as caught:
                ExternalDataSourceService(db).create_data_source(
                    ExternalDataSourceCreate(key="source_a", name="A"),
                    account_scope_key=scope,
                )
            # lookup before any insert: no INSERT reached the database,
            # and the transaction is still usable
            assert not [s for s in statements if s.lstrip().upper().startswith("INSERT")]
            assert db.execute(
                text("SELECT count(*) FROM external_data_sources")
            ).scalar_one() == 0
        finally:
            event.remove(engine, "before_cursor_execute", record)
        db.rollback()
    assert f"Unknown account scope '{scope}'" in str(caught.value)
    assert _counts(pg) == (0, 0)


def test_wp3_2_unknown_scope_is_checked_before_the_configuration(pg) -> None:  # noqa: F811
    """Order of section 4.6: an unknown scope is reported even when the
    configuration would be invalid too."""
    with pg() as db, db.begin():
        with pytest.raises(ServiceValidationError, match="Unknown account scope"):
            ExternalDataSourceService(db).create_data_source(
                ExternalDataSourceCreate(key="no_adapter", name="N",
                                         configuration={"x": 1}),
                account_scope_key="unknown_scope",
            )
    assert _counts(pg) == (0, 0)


# --- WP3-3 (no database) ------------------------------------------------------


def test_wp3_3_account_scope_key_is_required_and_keyword_only() -> None:
    parameter = inspect.signature(
        ExternalDataSourceService.create_data_source
    ).parameters["account_scope_key"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty

    service = ExternalDataSourceService(db=None)  # never reached
    data = ExternalDataSourceCreate(key="source_a", name="A")
    with pytest.raises(TypeError, match="account_scope_key"):
        service.create_data_source(data)
    with pytest.raises(TypeError):
        service.create_data_source(data, "test_scope")


# --- WP3-4 -------------------------------------------------------------------


@pytest.mark.parametrize("scope", ["test_scope", "spacetrack", "unknown_scope"])
def test_wp3_4_existing_key_is_a_conflict_and_changes_nothing(pg, scope) -> None:  # noqa: F811
    """The duplicate check comes first (decision B): also with another or
    an unknown scope the result is a conflict, and the stored link stays."""
    _create(pg)
    with pg() as db, db.begin():
        with pytest.raises(ServiceConflictError):
            ExternalDataSourceService(db).create_data_source(
                ExternalDataSourceCreate(key="source_a", name="Other"),
                account_scope_key=scope,
            )
    assert _counts(pg) == (1, 1)
    assert _links(pg) == [("source_a", "test_scope")]


# --- WP3-5 -------------------------------------------------------------------


@pytest.mark.parametrize("first_outcome", ["commit", "rollback"])
def test_wp3_5_concurrent_registration_of_one_key(pg, first_outcome) -> None:  # noqa: F811
    """A has inserted source and link (not committed); B registers the
    same key: B's duplicate check cannot see A's row, so B waits at the
    unique index (proven). A commits: B gets ``ServiceConflictError``.
    A rolls back: B succeeds. Either way exactly one source, one link."""
    pids: list[int] = []

    def second(db: Session) -> int:
        return ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key="source_a", name="Second"),
            account_scope_key="spacetrack",
        ).id

    with ThreadPoolExecutor(max_workers=1) as pool, pg() as a:
        ExternalDataSourceService(a).create_data_source(
            ExternalDataSourceCreate(key="source_a", name="First"),
            account_scope_key="test_scope",
        )
        future = pool.submit(_in_thread(pg, second, pids))
        _wait_until_blocked(pg, pids, future)
        if first_outcome == "commit":
            a.commit()
        else:
            a.rollback()
        if first_outcome == "commit":
            with pytest.raises(ServiceConflictError):
                future.result(timeout=LOCK_WAIT_TIMEOUT)
        else:
            future.result(timeout=LOCK_WAIT_TIMEOUT)

    assert _counts(pg) == (1, 1)
    expected = ("First", "test_scope") if first_outcome == "commit" else ("Second", "spacetrack")
    with pg() as db:
        assert db.scalar(select(ExternalDataSource.name)) == expected[0]
    assert _links(pg) == [("source_a", expected[1])]


# --- WP3-6 ... WP3-8: ll2-register-source -------------------------------------


@pytest.mark.parametrize("source_key", sorted(EXPECTED_LL2_SCOPES))
def test_wp3_6_ll2_sources_get_their_scope_and_stay_idempotent(
    pg, ll2_registry, source_key  # noqa: F811
) -> None:
    with pg() as db:
        code, output = commands.register_source_command(
            db, source_key, net_from=date(2020, 1, 1), registry=ll2_registry)
    assert code == commands.EXIT_OK
    assert output.startswith(f"Registered data source '{source_key}' (id=")
    assert _links(pg) == [(source_key, EXPECTED_LL2_SCOPES[source_key])]

    # same scope again: unchanged, no second link
    with pg() as db:
        code, output = commands.register_source_command(
            db, source_key, net_from=date(2020, 1, 1), registry=ll2_registry)
    assert code == commands.EXIT_OK
    assert "is already registered with this scope" in output
    assert "nothing changed" in output

    # another scope: refused, unchanged
    with pg() as db:
        code, output = commands.register_source_command(
            db, source_key, net_from=date(2021, 1, 1), registry=ll2_registry)
    assert code == commands.EXIT_ERROR
    assert "already registered with scope" in output
    assert _counts(pg) == (1, 1)
    assert _links(pg) == [(source_key, EXPECTED_LL2_SCOPES[source_key])]


def test_wp3_6_all_ll2_sources_side_by_side(pg, ll2_registry) -> None:  # noqa: F811
    for source_key in EXPECTED_LL2_SCOPES:
        with pg() as db:
            code, _ = commands.register_source_command(db, source_key,
                                                       registry=ll2_registry)
        assert code == commands.EXIT_OK
    assert _links(pg) == sorted(EXPECTED_LL2_SCOPES.items())


def test_wp3_6_unknown_ll2_key_is_still_refused(pg, ll2_registry) -> None:  # noqa: F811
    with pg() as db:
        code, output = commands.register_source_command(
            db, "launch_library_2_other", registry=ll2_registry)
    assert code == commands.EXIT_ERROR
    assert output == "Unknown LL2 data source 'launch_library_2_other'"
    assert _counts(pg) == (0, 0)


def test_wp3_6_mapping_to_an_unknown_scope_is_refused(
    pg, ll2_registry, monkeypatch  # noqa: F811
) -> None:
    """A mapping entry naming a scope that is not in the database is
    reported as an error by the command; nothing is committed."""
    monkeypatch.setitem(commands.ACCOUNT_SCOPE_KEYS, "launch_library_2",
                        "missing_scope")
    with pg() as db:
        code, output = commands.register_source_command(
            db, "launch_library_2", registry=ll2_registry)
        assert not db.in_transaction()  # rolled back
    assert code == commands.EXIT_ERROR
    assert output == "Error: Unknown account scope 'missing_scope'"
    assert _counts(pg) == (0, 0)


def test_wp3_7_ll2_mapping_is_the_approved_one() -> None:
    assert ll2_config.ACCOUNT_SCOPE_KEYS == EXPECTED_LL2_SCOPES
    assert set(ll2_config.ACCOUNT_SCOPE_KEYS) == set(ll2_config.SOURCE_KEYS)
    assert commands.ACCOUNT_SCOPE_KEYS is ll2_config.ACCOUNT_SCOPE_KEYS


def _import_source(source: str, path: Path, name: str, monkeypatch) -> None:
    """Execute ``source`` as a fresh module ``name`` (registered in
    ``sys.modules`` for the duration of the test, as dataclasses need)."""
    module = types.ModuleType(name)
    module.__file__ = str(path)
    monkeypatch.setitem(sys.modules, name, module)
    exec(compile(source, str(path), "exec"), module.__dict__)


def test_wp3_7_import_time_assertion_detects_a_missing_key(monkeypatch) -> None:
    """Negative control: the module source with one mapping entry removed
    fails at import with the assertion; the unmodified source imports."""
    path = Path(ll2_config.__file__)
    source = path.read_text()
    entry = '    DEVELOPMENT_HISTORICAL_SOURCE_KEY: "launch_library_2_development",\n'
    assert source.count(entry) == 1
    with pytest.raises(AssertionError, match="ACCOUNT_SCOPE_KEYS must cover"):
        _import_source(source.replace(entry, ""), path,
                       "ll2_config_without_entry", monkeypatch)
    _import_source(source, path, "ll2_config_copy", monkeypatch)


class _UnlinkedService(ExternalDataSourceService):
    """Inserts the source without its link: the programming error that
    O-13 is about (a source inserted outside the creation path)."""
    calls = 0

    def create_data_source(self, data, *, account_scope_key):
        type(self).calls += 1
        values = data.model_dump()
        source = ExternalDataSource(**values)
        self.db.add(source)
        self.db.flush()
        return source


def test_wp3_8_o13_commit_refused_by_the_deferred_trigger(
    pg, ll2_registry, monkeypatch, caplog  # noqa: F811
) -> None:
    _UnlinkedService.calls = 0
    monkeypatch.setattr(commands, "ExternalDataSourceService", _UnlinkedService)
    with pg() as db:
        code, output = commands.register_source_command(
            db, "launch_library_2", registry=ll2_registry)
        assert not db.in_transaction()  # rolled back
        assert db.scalar(select(ExternalDataSource.id)) is None  # usable
    assert code == commands.EXIT_ERROR
    assert output == (
        "Error: data source 'launch_library_2' could not be registered: the "
        "database refused the commit (integrity check); nothing changed"
    )
    assert _UnlinkedService.calls == 1  # no retry
    assert TRIGGER not in output and "23000" not in output
    assert any("refused by a database integrity check" in r.getMessage()
               for r in caplog.records)
    assert _counts(pg) == (0, 0)


def test_wp3_8_o13_control_same_service_with_link_commits(
    pg, ll2_registry, monkeypatch  # noqa: F811
) -> None:
    """Control for WP3-8: the unmodified service registers normally, so
    the refusal above came from the missing link."""
    with pg() as db:
        code, _ = commands.register_source_command(
            db, "launch_library_2", registry=ll2_registry)
    assert code == commands.EXIT_OK
    assert _counts(pg) == (1, 1)


# --- WP3-11 ------------------------------------------------------------------


def test_wp3_11_pg_sessions_do_not_link_a_source(pg) -> None:  # noqa: F811
    """Without the WP2 listener a source inserted through the ORM by a
    ``pg`` session has no link and is refused at commit."""
    with pg() as db:
        db.add(ExternalDataSource(key="orm_only", name="ORM only"))
        db.flush()
        assert db.execute(
            text("SELECT count(*) FROM external_data_source_account_scopes")
        ).scalar_one() == 0
        with pytest.raises(IntegrityError) as caught:
            db.commit()
    assert caught.value.orig.diag.constraint_name == TRIGGER
    assert _counts(pg) == (0, 0)


# --- PG-L1 / PG-L1n (O-10): the real foreign-key path ----------------------


@pytest.fixture
def run_env(pg) -> dict[str, int]:  # noqa: F811
    """A source with its link (created by the service) and a running run
    created and started by ``ImportRunService``."""
    source_id = _create(pg)
    with pg() as db, db.begin():
        run_id = ImportRunService(db).create_import_run(
            "source_a", ImportRunCreate(trigger_type="manual")).id
    with pg() as db, db.begin():
        ImportRunService(db).start_import_run(run_id)
    with pg() as db:
        scope_id = db.scalar(
            select(ExternalDataSourceAccountScope.account_scope_id).where(
                ExternalDataSourceAccountScope.external_data_source_id == source_id))
    return {"source": source_id, "run": run_id, "scope": scope_id}


def _insert_request(db: Session, env: dict[str, int], *, run: int | None = None,
                    source: int | None = None) -> int:
    """A plain ``INSERT`` without any locking clause: the only lock it can
    take on the run row is that of its foreign-key check."""
    return db.execute(text(INSERT_REQUEST), {
        "source": source if source is not None else env["source"],
        "run": run if run is not None else env["run"],
        "scope": env["scope"],
    }).scalar_one()


def _try_insert(pg, env) -> str | None:  # noqa: F811
    """In a new session with ``lock_timeout = 2s``: insert a request for
    the run and commit. ``None`` on success, else the SQLSTATE."""
    with pg() as db:
        try:
            db.execute(text("SET LOCAL lock_timeout = '2s'"))
            _insert_request(db, env)
            db.commit()
            return None
        except OperationalError as exc:
            db.rollback()
            return getattr(exc.orig, "sqlstate", None)


def _try_run_lock(pg, run_id: int, mode: str) -> str | None:  # noqa: F811
    with pg() as db:
        try:
            db.execute(text("SET LOCAL lock_timeout = '2s'"))
            assert db.execute(text(f"{RUN_ROW} {mode}"), {"id": run_id}).scalar() == run_id
            return None
        except OperationalError as exc:
            return getattr(exc.orig, "sqlstate", None)
        finally:
            db.rollback()


def test_pg_l1_precondition_the_run_reference_is_an_immediate_foreign_key(
    pg, run_env  # noqa: F811
) -> None:
    """The column under test is a real, enforced, non-deferrable foreign
    key to ``import_runs``: its check (and lock) happens at the INSERT,
    not at commit, and the insert guard trigger does not read the run."""
    with pg() as db:
        row = db.execute(text(
            "SELECT c.contype, c.confrelid::regclass::text, c.condeferrable, "
            "c.convalidated FROM pg_constraint c "
            "WHERE c.conname = :name AND c.conrelid = 'external_api_requests'::regclass"
        ), {"name": RUN_FK}).one()
        guards = db.execute(text(
            "SELECT p.prosrc FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE t.tgrelid = 'external_api_requests'::regclass "
            "AND NOT t.tgisinternal"
        )).scalars().all()
    assert tuple(row) == ("f", "import_runs", False, True)
    assert guards and not any("import_runs" in body for body in guards)

    # enforced at the statement: a run of another source is refused
    other = _create(pg, "source_b")
    with pg() as db:
        with pytest.raises(DBAPIError) as caught:
            _insert_request(db, run_env, source=other)
        db.rollback()
    # source_b is linked to the same scope: only the run reference fails
    assert caught.value.orig.sqlstate == FOREIGN_KEY
    assert caught.value.orig.diag.constraint_name == RUN_FK


def test_pg_l1_precondition_the_insert_locks_the_run_row(pg, run_env) -> None:  # noqa: F811
    """Without PG-L1's holder: an uncommitted request insert (no locking
    clause) holds a lock on the run row that conflicts with ``FOR
    UPDATE`` but not with ``FOR NO KEY UPDATE`` or ``_lock_import_run``:
    the ``FOR KEY SHARE`` of the foreign-key check. So PG-L1 below
    exercises a lock that exists, not an absent one."""
    with pg() as b:
        _insert_request(b, run_env)  # open transaction
        assert _try_run_lock(pg, run_env["run"], "FOR UPDATE") == LOCK_NOT_AVAILABLE
        assert _try_run_lock(pg, run_env["run"], "FOR NO KEY UPDATE") is None
        with pg() as a:
            a.execute(text("SET LOCAL lock_timeout = '2s'"))
            assert _lock_import_run(a, run_env["run"]).id == run_env["run"]
            a.rollback()
        b.rollback()
    assert _try_run_lock(pg, run_env["run"], "FOR UPDATE") is None


@pytest.mark.parametrize("holder", ["lock_only", "lock_and_counter_update"])
def test_pg_l1_request_insert_while_run_lock_is_held(pg, run_env, holder) -> None:  # noqa: F811
    """PG-L1: A holds the run lock of ``_lock_import_run`` in an open
    transaction (alone, or after a counter update of the run as the
    importer does through ``register_failed_record``); B inserts a
    request for that run through the real foreign key and commits within
    the lock timeout while A still holds its lock."""
    with pg() as a:
        if holder == "lock_only":
            _lock_import_run(a, run_env["run"])
        else:
            assert ImportRunService(a).register_failed_record(
                run_env["run"], reason="pg_l1").records_failed == 1
        a_xid = a.execute(text("SELECT pg_current_xact_id()")).scalar()

        assert _try_insert(pg, run_env) is None

        # A still holds its lock: its transaction is open and the row is
        # still locked against FOR SHARE (conflicts with FOR NO KEY UPDATE)
        assert a.in_transaction()
        assert a.execute(text("SELECT pg_current_xact_id()")).scalar() == a_xid
        assert _try_run_lock(pg, run_env["run"], "FOR SHARE") == LOCK_NOT_AVAILABLE
        a.commit()
    assert _count(pg, "external_api_requests") == 1
    with pg() as db:
        failed = db.execute(text("SELECT records_failed FROM import_runs WHERE id = :id"),
                            {"id": run_env["run"]}).scalar_one()
    assert failed == (0 if holder == "lock_only" else 1)


def test_pg_l1n_negative_control_for_update_blocks_the_insert(pg, run_env) -> None:  # noqa: F811
    """PG-L1n: with A holding a raw ``FOR UPDATE`` on the run row the same
    insert fails with 55P03, so PG-L1 can detect the conflict; after A
    ends the same insert succeeds (the failure came from A's lock)."""
    with pg() as a:
        a.execute(text(f"{RUN_ROW} FOR UPDATE"), {"id": run_env["run"]})
        assert _try_insert(pg, run_env) == LOCK_NOT_AVAILABLE
        a.rollback()
    assert _count(pg, "external_api_requests") == 0
    assert _try_insert(pg, run_env) is None
    assert _count(pg, "external_api_requests") == 1
