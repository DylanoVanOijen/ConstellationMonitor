from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.database import Base, get_db
from app.database import engine as development_engine
from app.main import app
from auth_support import TEST_SETTINGS, auth_headers, create_test_session
from postgres_test_database import temporary_postgres_schema


def _refuse_development_database(*args, **kwargs):
    raise RuntimeError(
        "Tests may not connect to the DB_* (development) database; "
        "PostgreSQL tests use tests/postgres_test_database.py "
        "(TEST_DATABASE_URL)"
    )


@pytest.fixture(autouse=True, scope="session")
def block_development_database() -> Iterator[None]:
    """The application engine (DB_* / DATABASE_URL) never connects
    during the tests, so nothing can fall back to the development
    database (e.g. a route whose get_db is not overridden)."""
    event.listen(development_engine, "do_connect", _refuse_development_database)
    yield
    event.remove(development_engine, "do_connect", _refuse_development_database)


@pytest.fixture(autouse=True, scope="session")
def block_development_ingestion_engine() -> Iterator[None]:
    """The separate ingestion engine (WP6b.1) is never built from the
    DB_* (development) configuration during the tests: tests pass the
    isolated test database as ``url`` explicitly."""
    from app.ingestion import engine as ingestion_engine

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ingestion_engine, "database_url_from_environment",
                      _refuse_development_database)
        yield


@pytest.fixture
def test_database() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    excluded_tables = {
        "satellite_constellation_memberships",
        "satellite_assignments",
        # External API register (phase 3.5.3): PostgreSQL-only CHECK
        # expressions; present in PostgreSQL, absent here (SQ-1).
        "external_api_account_scopes",
        "external_data_source_account_scopes",
        "external_api_requests",
        "external_api_auth_events",
        "external_catalog_import_outcomes",
        "external_catalog_rejected_records",
    }
    sqlite_tables = [
        table
        for table in Base.metadata.tables.values()
        if table.name not in excluded_tables
    ]

    Base.metadata.create_all(bind=engine, tables=sqlite_tables)

    def override_get_db() -> Iterator[Session]:
        with testing_session_local() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    yield testing_session_local

    app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(bind=engine, tables=sqlite_tables)
    engine.dispose()


@pytest.fixture
def client(test_database: sessionmaker[Session]) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def authenticate_admin() -> Iterator[
    Callable[[sessionmaker[Session]], dict[str, str]]
]:
    """Return a function that creates an admin session in a database.

    The function returns the headers for an authenticated mutation and
    installs the deterministic test settings for the duration of a test.
    """
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS

    def authenticate(
        session_factory: sessionmaker[Session],
    ) -> dict[str, str]:
        _, token = create_test_session(session_factory)
        return auth_headers(token)

    yield authenticate

    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def admin_client(
    test_database: sessionmaker[Session],
    authenticate_admin: Callable[[sessionmaker[Session]], dict[str, str]],
) -> Iterator[TestClient]:
    """A client with a valid admin session, Origin and CSRF header."""
    headers = authenticate_admin(test_database)

    with TestClient(app, headers=headers) as test_client:
        yield test_client


# Internal admin notes (Phase 3.3E.9.3): present in admin responses of
# architecture versions, shells, planes and assignments, never in public
# responses.
ADMIN_ONLY_FIELDS = frozenset({"notes"})


def without_admin_only_fields(payload):
    """The public view of an admin payload: drop internal notes."""
    if isinstance(payload, list):
        return [without_admin_only_fields(item) for item in payload]
    if isinstance(payload, dict):
        return {
            key: without_admin_only_fields(value)
            for key, value in payload.items()
            if key not in ADMIN_ONLY_FIELDS
        }
    return payload


class PublicReadClient:
    """An anonymous client on the public GET endpoints."""

    api = "public"

    def __init__(self, client: TestClient) -> None:
        self._client = client

    def get(self, url: str, **kwargs):
        return self._client.get(url, **kwargs)

    @staticmethod
    def expect(payload):
        """Expected public JSON for the admin-shaped ``payload``."""
        return without_admin_only_fields(payload)

    def __getattr__(self, name: str):
        return getattr(self._client, name)


class AdminReadClient:
    """Sends GET requests to the /api/admin twin of a public API path.

    ``/api/constellations/x`` becomes ``/api/admin/constellations/x``;
    every other method is passed through unchanged.
    """

    api = "admin"

    def __init__(self, client: TestClient) -> None:
        self._client = client

    @staticmethod
    def expect(payload):
        """Admin responses keep every field, including internal notes."""
        return payload

    def get(self, url: str, **kwargs):
        assert url.startswith("/api/") and not url.startswith("/api/admin/")
        return self._client.get("/api/admin/" + url[len("/api/"):], **kwargs)

    def __getattr__(self, name: str):
        return getattr(self._client, name)


@pytest.fixture(params=["public", "admin"])
def read_client(
    request: pytest.FixtureRequest,
    test_database: sessionmaker[Session],
) -> Iterator[PublicReadClient | AdminReadClient]:
    """Read through both APIs (Phase 3.3E.9.2).

    * ``public``: an anonymous client on the public GET endpoints.
    * ``admin``: the module's admin session on the /api/admin endpoints.

    Read tests that use this fixture run once per API, so the public
    contract keeps its coverage and the admin API gets the same. Compare
    full payloads with ``read_client.expect(...)``: written in admin shape,
    it drops the internal notes for the public API.
    """
    if request.param == "public":
        with TestClient(app) as anonymous:
            yield PublicReadClient(anonymous)
    else:
        yield AdminReadClient(request.getfixturevalue("admin_client"))


@pytest.fixture
def postgres_constraint_database():
    """A fresh schema in the isolated test database (TEST_DATABASE_URL)."""
    with temporary_postgres_schema("constraint_test") as schema_engine:
        Base.metadata.create_all(bind=schema_engine)
        yield sessionmaker(
            bind=schema_engine,
            expire_on_commit=False,
        )