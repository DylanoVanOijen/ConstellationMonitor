"""WP6b.1: the separate, lazy ingestion engine (EN-1; implementation
design 6.11.9.6 and 6.11.9.13).

The unit tests never connect: the ingestion engine is lazy, so an engine
on an unreachable URL can be built and checked without any database. The
PostgreSQL tests use only the isolated test database
(``TEST_DATABASE_URL``). LL2 is simulated; no real request is made.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app import cli
from app.config import ConfigurationError, Settings, get_settings
from app.ingestion import engine as ingestion_engine
from app.ingestion.budget import ingestion_budgets
from app.ingestion.engine import (
    MARKER_KEY,
    IngestionEngineMarker,
    create_ingestion_engine,
    ingestion_engine_options,
    require_ingestion_engine,
    require_ingestion_session_factory,
)
from app.ingestion.sources.launch_library_2 import commands
from app.ingestion.sources.launch_library_2.client import LL2Client
from app.ingestion.sources.launch_library_2.config import LL2Settings
from app.ingestion.sources.launch_library_2.importer import LL2Importer
from app.models.ingestion import ImportRun
from ingestion_support import ingestion_pg, pg  # noqa: F401  (fixture)
from ll2_fake import HOST, NOW, FakeLL2, make_launch
from postgres_test_database import isolated_test_database_url, verify_connected_database

KEY = "launch_library_2"
ENV = {"APP_ENV": "test"}
SETTINGS = Settings.from_env(ENV)
# Never connected to: the engine is lazy (port 9 is the discard port).
UNREACHABLE = "postgresql+psycopg://nobody:not-a-secret@127.0.0.1:9/never_test"
# The general engine is never used here (tests/test_postgres_test_database.py):
# the CLI's general session factory is a SQLite stand-in, and the refusal
# of "the general engine" is proven with a stand-in put in its place.
GENERAL_SESSIONS = sessionmaker(bind=create_engine("sqlite+pysqlite://"))
RUN_ACTIONS = (["initial"], ["incremental"], ["reconcile"], ["retry", "--run-id", "1"])
APP_DIR = Path(__file__).resolve().parents[1] / "app"


@pytest.fixture(autouse=True)
def no_real_client(monkeypatch):
    """Any LL2Client created without a mock transport fails the test."""
    original = LL2Client.__init__

    def guarded(self, settings, *, transport=None, **kwargs):
        assert transport is not None, "a test tried to create a real LL2 client"
        original(self, settings, transport=transport, **kwargs)

    monkeypatch.setattr(LL2Client, "__init__", guarded)


class EngineSpy:
    """An ingestion engine factory that records every engine it built and
    whether it was disposed."""

    def __init__(self, build=None) -> None:
        self.engines: list = []
        self.disposed: list = []
        self._build = build or (lambda settings: create_ingestion_engine(
            settings, url=UNREACHABLE))

    def __call__(self, settings: Settings):
        engine = self._build(settings)
        self.engines.append(engine)
        original = engine.dispose

        def dispose(*args, **kwargs):
            self.disposed.append(engine)
            return original(*args, **kwargs)

        engine.dispose = dispose
        return engine


# --- EN-1: construction, options, marker ------------------------------------------------


def test_en1_marker_only_on_a_completely_configured_engine() -> None:
    engine = create_ingestion_engine(SETTINGS, url=UNREACHABLE, platform="linux")
    try:
        marker = engine.info[MARKER_KEY]
        # Version 2 since WP6b.2: the marker also records the budgets.
        assert isinstance(marker, IngestionEngineMarker) and marker.version == 2
        assert marker.budgets == ingestion_budgets(SETTINGS)
        options = marker.options
        assert (options.pool_size, options.max_overflow, options.pool_timeout_seconds) == (
            3, 2, 30)
        assert (options.connect_timeout_seconds, options.keepalives,
                options.keepalives_idle_seconds, options.keepalives_interval_seconds,
                options.keepalives_count, options.tcp_user_timeout_ms) == (
            10, 1, 10, 5, 3, 20_000)
        assert options.hide_parameters is False
        assert engine.pool.size() == 3 and engine.pool.timeout() == 30
        assert engine.dialect.driver == "psycopg"
        assert require_ingestion_engine(engine) is marker
        assert engine.pool.checkedout() == 0          # lazy: nothing opened
    finally:
        engine.dispose()


def test_en1_marker_is_immutable() -> None:
    engine = create_ingestion_engine(SETTINGS, url=UNREACHABLE)
    try:
        marker = engine.info[MARKER_KEY]
        with pytest.raises(AttributeError):
            marker.version = 2  # type: ignore[misc]
        with pytest.raises(AttributeError):
            marker.options.pool_timeout_seconds = 1  # type: ignore[misc]
    finally:
        engine.dispose()


def test_en1_connect_args_per_platform() -> None:
    linux = ingestion_engine_options(SETTINGS, platform="linux").connect_args()
    assert linux == {"connect_timeout": 10, "keepalives": 1, "keepalives_idle": 10,
                     "keepalives_interval": 5, "keepalives_count": 3,
                     "tcp_user_timeout": 20_000}
    for platform in ("darwin", "win32"):
        options = ingestion_engine_options(SETTINGS, platform=platform)
        assert options.tcp_user_timeout_ms is None
        assert "tcp_user_timeout" not in options.connect_args()


def test_en1_production_hides_parameters() -> None:
    settings = Settings.from_env({"APP_ENV": "production",
                                  "ALLOWED_ORIGINS": "https://example.org"})
    engine = create_ingestion_engine(settings, url=UNREACHABLE)
    try:
        assert engine.hide_parameters is True
        assert engine.info[MARKER_KEY].options.hide_parameters is True
    finally:
        engine.dispose()


def test_en1_settings_defaults_and_overrides() -> None:
    assert (SETTINGS.ingestion_db_connect_timeout_seconds,
            SETTINGS.ingestion_db_pool_timeout_seconds,
            SETTINGS.ingestion_db_tcp_user_timeout_ms) == (10, 30, 20_000)
    custom = Settings.from_env(dict(ENV, INGESTION_DB_CONNECT_TIMEOUT_SECONDS="7",
                                    INGESTION_DB_POOL_TIMEOUT_SECONDS="12",
                                    INGESTION_DB_TCP_USER_TIMEOUT_MS="15000"))
    options = ingestion_engine_options(custom, platform="linux")
    assert (options.connect_timeout_seconds, options.pool_timeout_seconds,
            options.tcp_user_timeout_ms) == (7, 12, 15_000)


@pytest.mark.parametrize("name", ["INGESTION_DB_CONNECT_TIMEOUT_SECONDS",
                                  "INGESTION_DB_POOL_TIMEOUT_SECONDS",
                                  "INGESTION_DB_TCP_USER_TIMEOUT_MS"])
@pytest.mark.parametrize("value", ["0", "-1", "ten"])
def test_en1_invalid_settings_are_refused(name, value) -> None:
    with pytest.raises(ConfigurationError, match=name):
        Settings.from_env(dict(ENV, **{name: value}))


def _capture_created(monkeypatch) -> list:
    created: list = []
    original = ingestion_engine.create_engine

    def capture(*args, **kwargs):
        engine = original(*args, **kwargs)
        created.append(engine)
        return engine

    monkeypatch.setattr(ingestion_engine, "create_engine", capture)
    return created


def test_en1_failed_configuration_leaves_no_marker(monkeypatch) -> None:
    created = _capture_created(monkeypatch)

    def broken(engine, options):
        raise ConfigurationError("simulated configuration failure")

    monkeypatch.setattr(ingestion_engine, "_check_configured", broken)
    with pytest.raises(ConfigurationError, match="simulated"):
        create_ingestion_engine(SETTINGS, url=UNREACHABLE)
    assert len(created) == 1 and MARKER_KEY not in vars(created[0]).get("info", {})


def test_en1_wrong_dialect_leaves_no_marker(monkeypatch) -> None:
    created = _capture_created(monkeypatch)
    with pytest.raises(ConfigurationError, match="PostgreSQL with psycopg"):
        create_ingestion_engine(SETTINGS, url="sqlite+pysqlite://")
    assert len(created) == 1 and MARKER_KEY not in vars(created[0]).get("info", {})


def test_en1_interrupted_marking_leaves_no_marker(monkeypatch) -> None:
    created = _capture_created(monkeypatch)

    class Interrupted(BaseException):
        pass

    def interrupted(*args):
        raise Interrupted

    monkeypatch.setattr(ingestion_engine, "IngestionEngineMarker", interrupted)
    with pytest.raises(Interrupted):
        create_ingestion_engine(SETTINGS, url=UNREACHABLE)
    assert len(created) == 1 and MARKER_KEY not in vars(created[0]).get("info", {})


def test_en1_tests_never_build_the_engine_from_the_development_configuration() -> None:
    with pytest.raises(RuntimeError, match="development"):
        create_ingestion_engine(SETTINGS)


@pytest.fixture
def general_stand_in(monkeypatch):
    """A marked ingestion engine put in the place of ``app.database.engine``:
    being the general engine must outweigh any marker."""
    import app.database

    stand_in = create_ingestion_engine(SETTINGS, url=UNREACHABLE)
    monkeypatch.setattr(app.database, "engine", stand_in)
    yield stand_in
    stand_in.dispose()


def test_en1_unmarked_and_general_engines_are_refused(general_stand_in) -> None:
    plain = create_engine("sqlite+pysqlite://")
    try:
        for candidate in (None, object(), plain, general_stand_in):
            with pytest.raises(ConfigurationError, match="ingestion engine"):
                require_ingestion_engine(candidate)
        for factory in (sessionmaker(bind=plain), sessionmaker(bind=general_stand_in),
                        sessionmaker(), lambda: None):
            with pytest.raises(ConfigurationError, match="ingestion engine"):
                require_ingestion_session_factory(factory)
    finally:
        plain.dispose()


def test_en1_an_engine_built_elsewhere_has_no_marker_storage() -> None:
    plain = create_engine("sqlite+pysqlite://")
    try:
        assert "info" not in vars(plain)
        assert ingestion_engine.ingestion_marker(plain) is None
    finally:
        plain.dispose()


def test_en1_a_marked_engine_cannot_be_marked_again() -> None:
    engine = create_ingestion_engine(SETTINGS, url=UNREACHABLE)
    try:
        options = ingestion_engine_options(SETTINGS)
        with pytest.raises(ConfigurationError, match="already"):
            ingestion_engine._check_configured(engine, options)
    finally:
        engine.dispose()


# --- EN-1: CLI routing, laziness and disposal (no database) ------------------------------


def _enable_runs(monkeypatch) -> list:
    """Bypass SU-1 for the routing test only and record what the importer
    would receive; nothing is imported."""
    calls: list = []

    def spy(session_factory, source_key, action, **kwargs):
        calls.append((session_factory, source_key, action, kwargs))
        return commands.EXIT_OK, "spy"

    monkeypatch.setattr(commands, "run_start_refusal", lambda: None)
    monkeypatch.setattr(commands, "import_command", spy)
    return calls


@pytest.mark.parametrize("argv", RUN_ACTIONS)
def test_en1_the_four_run_actions_use_one_ingestion_engine(monkeypatch, argv) -> None:
    calls = _enable_runs(monkeypatch)
    spy = EngineSpy()
    general_sessions = GENERAL_SESSIONS
    code = cli.main(["ll2-import", *argv[:1], "--source", KEY, *argv[1:]],
                    session_factory=general_sessions, environ=ENV,
                    ingestion_engine_factory=spy)
    assert code == 0
    assert len(spy.engines) == 1 and spy.disposed == spy.engines
    (session_factory, source_key, action, kwargs), = calls
    assert (source_key, action) == (KEY, argv[0])
    assert kwargs["run_id"] == (1 if argv[0] == "retry" else None)
    assert session_factory is not general_sessions
    assert session_factory.kw["bind"] is spy.engines[0]
    assert session_factory.kw["bind"] is not GENERAL_SESSIONS.kw["bind"]
    assert require_ingestion_session_factory(session_factory) is spy.engines[0].info[MARKER_KEY]
    assert session_factory.kw["autoflush"] is False
    assert spy.engines[0].pool.checkedout() == 0


@pytest.mark.parametrize("argv", RUN_ACTIONS)
def test_en1_no_engine_while_su1_refuses(argv, capsys) -> None:
    spy = EngineSpy()
    code = cli.main(["ll2-import", *argv[:1], "--source", KEY, *argv[1:]],
                    session_factory=GENERAL_SESSIONS, environ=ENV,
                    ingestion_engine_factory=spy)
    assert code == 1 and "not enabled" in capsys.readouterr().err
    assert spy.engines == []


def test_en1_no_engine_for_a_configuration_error(monkeypatch, capsys) -> None:
    calls = _enable_runs(monkeypatch)
    spy = EngineSpy()
    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=GENERAL_SESSIONS,
                    environ=dict(ENV, INGESTION_DB_POOL_TIMEOUT_SECONDS="0"),
                    ingestion_engine_factory=spy)
    assert code == 1 and "Configuration error" in capsys.readouterr().err
    assert spy.engines == [] and calls == []


def test_en1_failed_engine_creation_reaches_no_importer(monkeypatch, capsys) -> None:
    calls = _enable_runs(monkeypatch)

    def failing(settings):
        raise ConfigurationError("DB_PASSWORD environment variable is not set")

    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=GENERAL_SESSIONS, environ=ENV,
                    ingestion_engine_factory=failing)
    err = capsys.readouterr().err
    assert code == 1 and "Configuration error: DB_PASSWORD" in err
    assert calls == []


@pytest.mark.parametrize("unmarked", ["plain", "general"])
def test_en1_the_importer_never_gets_an_unmarked_engine(monkeypatch, capsys,
                                                        general_stand_in, unmarked) -> None:
    calls = _enable_runs(monkeypatch)
    engine = create_engine("sqlite+pysqlite://") if unmarked == "plain" else general_stand_in
    disposed: list = []
    original = engine.dispose
    monkeypatch.setattr(engine, "dispose",
                        lambda *a, **k: (disposed.append(True), original(*a, **k)))
    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=GENERAL_SESSIONS, environ=ENV,
                    ingestion_engine_factory=lambda settings: engine)
    assert code == 1 and "separate ingestion engine" in capsys.readouterr().err
    assert calls == [] and disposed == [True]


def test_en1_engine_is_disposed_when_the_import_raises(monkeypatch) -> None:
    monkeypatch.setattr(commands, "run_start_refusal", lambda: None)

    def exploding(*args, **kwargs):
        raise RuntimeError("unexpected failure inside the import")

    monkeypatch.setattr(commands, "import_command", exploding)
    spy = EngineSpy()
    with pytest.raises(RuntimeError, match="unexpected failure"):
        cli.main(["ll2-import", "initial", "--source", KEY],
                 session_factory=GENERAL_SESSIONS, environ=ENV,
                 ingestion_engine_factory=spy)
    assert len(spy.engines) == 1 and spy.disposed == spy.engines


def test_en1_default_factory_is_lazy_and_targets_the_application_database(
        monkeypatch) -> None:
    calls = _enable_runs(monkeypatch)
    built: list = []

    def default(settings):
        built.append(settings)
        return create_ingestion_engine(settings, url=UNREACHABLE)

    monkeypatch.setattr(ingestion_engine, "default_ingestion_engine_factory", default)
    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=GENERAL_SESSIONS, environ=ENV)
    assert code == 0 and len(built) == 1 and len(calls) == 1


# --- EN-1: other commands keep the general engine (PostgreSQL) ---------------------------


@pytest.fixture
def no_ingestion_engine(monkeypatch):
    """Any ingestion engine built by the CLI fails the test."""
    def refuse(*args, **kwargs):
        raise AssertionError("an ingestion engine was created")

    monkeypatch.setattr(ingestion_engine, "default_ingestion_engine_factory", refuse)
    monkeypatch.setattr(ingestion_engine, "create_ingestion_engine", refuse)


def test_en1_other_commands_use_the_general_session_factory(pg, no_ingestion_engine,  # noqa: F811
                                                            capsys, monkeypatch) -> None:
    used: list = []

    def tracking():
        used.append(True)
        return pg()

    assert cli.main(["ll2-register-source", "--source", KEY],
                    session_factory=tracking, environ=ENV) == 0
    assert cli.main(["ll2-import", "status", "--source", KEY],
                    session_factory=tracking, environ=ENV) == 0
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
    try:
        assert cli.main(["ingestion", "fail-stale"], session_factory=tracking) == 0
    finally:
        get_settings.cache_clear()
    assert len(used) == 3
    capsys.readouterr()


# --- EN-1: the real engine on the isolated test database (PostgreSQL) --------------------


def _schema(pg) -> str:  # noqa: F811
    with pg() as db:
        return db.scalar(text("SELECT current_schema()"))


def _test_engine_factory(schema: str) -> EngineSpy:
    url = isolated_test_database_url()
    return EngineSpy(lambda settings: create_ingestion_engine(
        settings, url=url, extra_options=[f"-csearch_path={schema}"]))


def test_en1_connection_options_reach_libpq(pg) -> None:  # noqa: F811
    spy = _test_engine_factory(_schema(pg))
    engine = spy(SETTINGS)
    try:
        with engine.connect() as connection:
            verify_connected_database(connection, isolated_test_database_url())
            assert connection.scalar(text("SELECT current_schema()")) == _schema(pg)
            parameters = connection.connection.dbapi_connection.info.get_parameters()
        expected = {"connect_timeout": "10", "keepalives": "1", "keepalives_idle": "10",
                    "keepalives_interval": "5", "keepalives_count": "3"}
        if engine.info[MARKER_KEY].options.tcp_user_timeout_ms is not None:
            expected["tcp_user_timeout"] = "20000"
        assert {key: parameters.get(key) for key in expected} == expected
        assert "password" not in parameters
        assert engine.pool.checkedout() == 0
    finally:
        engine.dispose()


def test_en1_a_real_run_through_the_cli_uses_and_disposes_the_ingestion_engine(
        pg, monkeypatch, capsys) -> None:  # noqa: F811
    with pg() as db:
        commands.register_source_command(db, KEY)
    fake = FakeLL2([make_launch(1, NOW.replace(hour=10), flights=(31001,))])
    fake.server_time = lambda: NOW
    environ = dict(ENV, LL2_PAGE_SIZE="5")
    original = commands.import_command
    received: list = []

    def with_fake_client(session_factory, source_key, action, **kwargs):
        received.append(session_factory)
        return original(session_factory, source_key, action,
                        client_factory=lambda hooks: fake.client(
                            commands._settings(KEY, environ), hooks),
                        clock=lambda: NOW, **kwargs)

    monkeypatch.setattr(commands, "run_start_refusal", lambda: None)
    monkeypatch.setattr(commands, "import_command", with_fake_client)
    spy = _test_engine_factory(_schema(pg))
    general_used: list = []

    def general_sessions():
        general_used.append(True)
        return pg()

    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=general_sessions, environ=environ,
                    ingestion_engine_factory=spy)
    out = capsys.readouterr().out
    assert code == 0 and "completed" in out
    assert general_used == []
    assert len(spy.engines) == 1 and spy.disposed == spy.engines
    assert received[0].kw["bind"] is spy.engines[0]
    assert spy.engines[0].pool.checkedout() == 0
    assert fake.requests                               # the simulated LL2 was used
    with pg() as db:
        assert db.scalar(select(ImportRun.status)) == "completed"


# --- EN-1: the importer boundary (direct calls; 6.11.9.6 "Importer check") ---------------


def _direct_importer(session_factory, fake):
    config = LL2Settings(source_key=KEY, base_url=f"https://{HOST}", host=HOST, page_size=5)
    fake.server_time = lambda: NOW
    return LL2Importer(session_factory, config,
                       client_factory=lambda hooks: fake.client(config, hooks),
                       clock=lambda: NOW)


def _register(session_factory) -> None:
    with session_factory() as db:
        commands.register_source_command(db, KEY)


def _no_run_rows(session_factory) -> bool:
    with session_factory() as db:
        return db.scalar(select(ImportRun.id)) is None


def test_en1_direct_importer_on_the_ingestion_engine_runs(ingestion_pg) -> None:  # noqa: F811
    _register(ingestion_pg)
    fake = FakeLL2([make_launch(1, NOW.replace(hour=10))])
    report = _direct_importer(ingestion_pg, fake).run("initial")
    assert report.status == "completed" and fake.requests


@pytest.mark.parametrize("kind", ["run", "retry"])
def test_en1_direct_importer_refuses_an_unmarked_engine(pg, kind) -> None:  # noqa: F811
    _register(pg)
    fake = FakeLL2([make_launch(1, NOW.replace(hour=10))])
    importer = _direct_importer(pg, fake)
    with pytest.raises(ConfigurationError, match="separate ingestion engine"):
        importer.run("initial") if kind == "run" else importer.retry(1)
    assert fake.requests == [] and _no_run_rows(pg)


def test_en1_direct_importer_refuses_the_general_engine(general_stand_in) -> None:
    fake = FakeLL2()
    importer = _direct_importer(sessionmaker(bind=general_stand_in), fake)
    with pytest.raises(ConfigurationError, match="separate ingestion engine"):
        importer.run("initial")
    assert fake.requests == []
    assert general_stand_in.pool.checkedout() == 0     # refused before any connection


def test_en1_direct_importer_refuses_an_engine_built_with_other_settings(
        ingestion_pg) -> None:  # noqa: F811
    _register(ingestion_pg)
    other = Settings.from_env(dict(ENV, INGESTION_DB_POOL_TIMEOUT_SECONDS="31"))
    config = LL2Settings(source_key=KEY, base_url=f"https://{HOST}", host=HOST, page_size=5)
    fake = FakeLL2([make_launch(1, NOW.replace(hour=10))])
    importer = LL2Importer(ingestion_pg, config, clock=lambda: NOW, app_settings=other,
                           client_factory=lambda hooks: fake.client(config, hooks))
    with pytest.raises(ConfigurationError, match="other settings"):
        importer.run("initial")
    assert fake.requests == [] and _no_run_rows(ingestion_pg)


@pytest.mark.parametrize("action", ["initial", "retry"])
def test_en1_import_command_refuses_an_unmarked_engine(pg, action) -> None:  # noqa: F811
    _register(pg)
    fake = FakeLL2([make_launch(1, NOW.replace(hour=10))])
    code, text_ = commands.import_command(
        pg, KEY, action, run_id=1, environ=ENV,
        client_factory=lambda hooks: fake.client(commands._settings(KEY, ENV), hooks))
    assert code == commands.EXIT_ERROR
    assert text_.startswith("Configuration error:") and "separate ingestion engine" in text_
    assert fake.requests == [] and _no_run_rows(pg)


def test_en1_import_command_refuses_without_a_database() -> None:
    code, text_ = commands.import_command(GENERAL_SESSIONS, KEY, "initial", environ=ENV)
    assert code == commands.EXIT_ERROR and "separate ingestion engine" in text_


def test_en1_cli_refuses_an_unmarked_engine_end_to_end(pg, monkeypatch, capsys) -> None:  # noqa: F811
    """The CLI check and the importer boundary both refuse; the CLI one
    comes first."""
    _register(pg)
    monkeypatch.setattr(commands, "run_start_refusal", lambda: None)
    schema = _schema(pg)
    unmarked = sessionmaker(bind=pg.kw["bind"])
    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=unmarked, environ=ENV,
                    ingestion_engine_factory=lambda settings: create_engine(
                        "sqlite+pysqlite://"))
    assert code == 1 and "separate ingestion engine" in capsys.readouterr().err
    assert _no_run_rows(pg) and schema


# --- Architecture -----------------------------------------------------------------------


def test_en1_only_two_modules_create_engines() -> None:
    """The general engine (``app/database.py``) and the ingestion engine
    (``app/ingestion/engine.py``) are the only engines of the application."""
    creators: set[str] = set()
    for path in APP_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and getattr(node.func, "id", getattr(node.func, "attr", None))
                    == "create_engine"):
                creators.add(path.relative_to(APP_DIR).as_posix())
    assert creators == {"database.py", "ingestion/engine.py"}


def test_en1_cli_import_creates_no_ingestion_engine() -> None:
    """``app.cli`` imports the ingestion engine module only inside the
    run path, never at module level."""
    tree = ast.parse((APP_DIR / "cli.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [getattr(node, "module", None) or ""] + [a.name for a in node.names]
            assert not any("ingestion" in name for name in names), names
