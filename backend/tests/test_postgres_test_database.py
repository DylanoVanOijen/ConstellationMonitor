"""Safety of the PostgreSQL test configuration (tests/postgres_test_database.py).

Most checks are pure (no connection). The last ones connect to the
isolated test database and are skipped without TEST_DATABASE_URL.
"""

import ast
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

import postgres_test_database as safety
from postgres_test_database import (
    MissingTestDatabaseError,
    UnsafeTestDatabaseError,
    canonical_host,
    isolated_test_database_url,
    temporary_postgres_schema,
    validate_test_database_url,
    verify_connected_database,
)

SAFE_URL = "postgresql+psycopg://tester:s3cret@127.0.0.1:55432/constellation_monitor_test"
DEV_ENV = {}  # development defaults: localhost:5432/constellation_monitor


def _refused(url: str, environ=None, match: str | None = None):
    with pytest.raises(UnsafeTestDatabaseError, match=match) as exc_info:
        validate_test_database_url(url, DEV_ENV if environ is None else environ)
    assert "s3cret" not in str(exc_info.value)
    return exc_info.value


# --- Missing configuration --------------------------------------------------


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_missing_test_database_url(raw) -> None:
    with pytest.raises(MissingTestDatabaseError):
        validate_test_database_url(raw, DEV_ENV)


def test_missing_url_skips_instead_of_falling_back(monkeypatch) -> None:
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_NAME", "constellation_monitor")
    with pytest.raises(pytest.skip.Exception, match="TEST_DATABASE_URL is not set"):
        isolated_test_database_url()


def test_safe_url_is_accepted() -> None:
    url = validate_test_database_url(SAFE_URL, DEV_ENV)
    assert url.database == "constellation_monitor_test"
    assert url.port == 55432


# --- Database name, driver, host --------------------------------------------


@pytest.mark.parametrize(
    "database",
    [
        "constellation_monitor",
        "latest",
        "contest",
        "test",
        "_test",
        "my_test_db",
        "constellation_monitor_TEST",
        "testing",
    ],
)
def test_invalid_database_name(database: str) -> None:
    _refused(
        f"postgresql+psycopg://tester:s3cret@127.0.0.1:55432/{database}",
        match="name ends in '_test'",
    )


def test_database_name_is_required() -> None:
    _refused("postgresql+psycopg://tester:s3cret@127.0.0.1:55432", match="_test")


@pytest.mark.parametrize(
    "url",
    ["sqlite:///constellation_monitor_test", "mysql://u@localhost/x_test", "::not a url"],
)
def test_only_postgresql_urls(url: str) -> None:
    _refused(url)


@pytest.mark.parametrize(
    "host",
    ["db.example.org", "10.0.0.5", "192.168.1.20", "0.0.0.0", "[2001:db8::1]", "prod-db"],
)
def test_wrong_host(host: str) -> None:
    _refused(
        f"postgresql+psycopg://tester:s3cret@{host}:5432/constellation_monitor_test",
        match="not a loopback address",
    )


def test_remote_host_only_when_explicitly_allowed() -> None:
    url = "postgresql+psycopg://tester:s3cret@ci-db.internal:5432/ci_test"
    _refused(url)
    allowed = validate_test_database_url(
        url, {"TEST_DATABASE_ALLOWED_HOSTS": "other, CI-DB.internal"}
    )
    assert allowed.host == "ci-db.internal"


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://tester:s3cret@/constellation_monitor_test",
        "postgresql:///constellation_monitor_test",
    ],
)
def test_host_must_be_explicit(url: str) -> None:
    _refused(url, match="host explicitly")


@pytest.mark.parametrize(
    "query",
    [
        "host=prod-db",
        "HOST=prod-db",
        "hostaddr=10.0.0.5",
        "port=5432",
        "dbname=constellation_monitor",
        "service=production",
    ],
)
def test_query_parameters_cannot_change_the_target(query: str) -> None:
    _refused(f"{SAFE_URL}?{query}", match="query parameters")


def test_harmless_query_parameters_are_allowed() -> None:
    assert validate_test_database_url(f"{SAFE_URL}?sslmode=disable", DEV_ENV)


@pytest.mark.parametrize(
    ("spelling", "canonical"),
    [
        ("localhost", "loopback"),
        ("LOCALHOST.", "loopback"),
        ("127.0.0.1", "loopback"),
        ("127.1.2.3", "loopback"),
        ("::1", "loopback"),
        ("[::1]", "loopback"),
        ("0:0:0:0:0:0:0:1", "loopback"),
        ("::ffff:127.0.0.1", "loopback"),
        ("DB.Example.org", "db.example.org"),
    ],
)
def test_host_normalisation(spelling: str, canonical: str) -> None:
    assert canonical_host(spelling) == canonical


# --- Same target as the development configuration ---------------------------


DEV_AS_TEST_NAME = {"DB_HOST": "localhost", "DB_PORT": "5432", "DB_NAME": "cm_test"}


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://tester:s3cret@localhost/cm_test",
        "postgresql+psycopg://tester:s3cret@127.0.0.1:5432/cm_test",
        "postgresql+psycopg2://other:s3cret@LOCALHOST.:5432/cm_test",
        "postgresql://tester:s3cret@[::1]/cm_test",
        "postgresql://tester:s3cret@[0:0:0:0:0:0:0:1]:5432/cm_test",
        "postgresql://tester:s3cret@127.0.0.1:5432/CM_test",
        "  postgresql://tester:s3cret@localhost:5432/cm_test  ",
    ],
)
def test_same_target_as_development_in_other_notation(url: str) -> None:
    _refused(url, DEV_AS_TEST_NAME, match="development database")


def test_same_database_name_on_another_port_is_refused() -> None:
    # Docker can publish one server on several ports: the name decides.
    _refused(
        "postgresql://tester:s3cret@127.0.0.1:55432/cm_test",
        DEV_AS_TEST_NAME,
        match="development database",
    )


def test_same_target_as_database_url_is_refused() -> None:
    environ = {"DATABASE_URL": "postgresql+psycopg://app:pw@localhost:55432/shared_test"}
    _refused(
        "postgresql://tester:s3cret@127.0.0.1:55432/shared_test",
        environ,
        match="development database",
    )


def test_development_defaults_apply_when_db_settings_are_unset() -> None:
    targets = safety.development_targets({})
    assert [t.describe() for t in targets] == ["loopback:5432/constellation_monitor"]


def test_different_database_on_the_same_server_is_allowed() -> None:
    assert validate_test_database_url(
        "postgresql://tester:s3cret@localhost:5432/cm_other_test",
        DEV_AS_TEST_NAME,
    )


# --- current_database() after connecting ------------------------------------


class _FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one(self):
        return self.value


class _FakeConnection:
    def __init__(self, database: str):
        self.database = database
        self.statements: list[str] = []

    def execute(self, statement, *args):
        self.statements.append(str(statement))
        if "current_database" in str(statement):
            return _FakeResult(self.database)
        return _FakeResult(None)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeEngine:
    def __init__(self, database: str):
        self.connection = _FakeConnection(database)
        self.began = False
        self.disposed = False

    def connect(self):
        return self.connection

    def begin(self):
        self.began = True
        return self.connection

    def dispose(self):
        self.disposed = True


def test_mismatching_current_database_is_refused() -> None:
    url = make_url(SAFE_URL)
    with pytest.raises(UnsafeTestDatabaseError, match="'constellation_monitor'"):
        verify_connected_database(_FakeConnection("constellation_monitor"), url)
    verify_connected_database(_FakeConnection("constellation_monitor_test"), url)


def test_unsafe_url_is_refused_before_any_connection(monkeypatch) -> None:
    created = []
    monkeypatch.setattr(safety, "create_engine", lambda *a, **k: created.append(a))
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@localhost/constellation_monitor")
    with pytest.raises(pytest.fail.Exception, match="_test"):
        with temporary_postgres_schema("never"):
            pass
    assert created == []


def test_mismatch_after_connecting_stops_before_creating_anything(monkeypatch) -> None:
    engines: list[_FakeEngine] = []

    def fake_create_engine(*args, **kwargs):
        engines.append(_FakeEngine("constellation_monitor"))
        return engines[-1]

    monkeypatch.setattr(safety, "create_engine", fake_create_engine)
    monkeypatch.setenv("TEST_DATABASE_URL", SAFE_URL)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    for name in ("DB_HOST", "DB_PORT", "DB_NAME"):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(pytest.fail.Exception, match="Connected to database"):
        with temporary_postgres_schema("never"):
            pass
    assert len(engines) == 1
    assert engines[0].began is False  # no CREATE EXTENSION / SCHEMA
    assert engines[0].disposed is True
    assert all("CREATE" not in s for s in engines[0].connection.statements)


def test_real_connection_reports_the_expected_database() -> None:
    url = isolated_test_database_url()
    engine = safety.verified_engine(url)
    try:
        with engine.connect() as connection:
            verify_connected_database(connection, url)
            with pytest.raises(UnsafeTestDatabaseError):
                verify_connected_database(
                    connection, url.set(database="another_database_test")
                )
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()


# --- No fallback to the development configuration ---------------------------


def test_application_engine_cannot_connect_during_tests() -> None:
    from app.database import engine

    with pytest.raises(RuntimeError, match="may not connect to the DB_"):
        with engine.connect():
            pass


BACKEND = Path(__file__).resolve().parents[1]
TEST_FILES = sorted((BACKEND / "tests").glob("*.py")) + [BACKEND / "test_database.py"]


@pytest.mark.parametrize("path", TEST_FILES, ids=lambda p: p.name)
def test_no_test_module_uses_the_development_database(path: Path) -> None:
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "app.database":
            for alias in node.names:
                assert alias.name not in {"DATABASE_URL", "SessionLocal"}, path
                if alias.name == "engine":
                    # Only to block it (conftest) or to prove it is blocked.
                    assert path.name in {
                        "conftest.py",
                        "test_postgres_test_database.py",
                    }, path
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "id", None) == "create_engine"
            and path.name != "postgres_test_database.py"
        ):
            first = node.args[0] if node.args else None
            assert isinstance(first, ast.Constant) and str(first.value).startswith(
                "sqlite"
            ), f"{path.name}:{node.lineno} creates a non-SQLite engine"
