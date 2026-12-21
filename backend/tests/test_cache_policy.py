"""API cache policy (phase 3.3E.9.5), on PostgreSQL.

Every response of the API, whatever produced it, carries exactly one
``Cache-Control: no-store`` and no other caching header:

* public and admin GET responses, mutations, auth endpoints;
* 401, 403, 404, 405, 409 and 422 responses, CORS preflight responses;
* the 500 response for an unexpected exception.

The existing security headers stay on every response, CORS keeps
working, and the response bodies are unchanged.
"""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app import read_queries
from app.auth.authorization import iter_routes
from app.auth.dependencies import get_current_user, get_login_rate_limiter
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import AuthenticatedUser, derive_csrf_token
from app.auth.users import create_user
from app.config import get_settings
from app.database import DATABASE_URL, Base, get_db
from app.main import CORS_ALLOWED_HEADERS, CORS_ALLOWED_METHODS, app
from app.security_headers import DOCS_PATHS
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
)
from auth_support import (
    TEST_ORIGIN,
    TEST_SETTINGS,
    auth_headers,
    create_test_session,
)


SLUG = "cache-policy"
VERSIONS = f"/api/constellations/{SLUG}/architecture-versions"
LOGIN_EMAIL = "cache-policy-admin@example.com"
# A throw-away password, only valid inside this test's own schema.
LOGIN_PASSWORD = f"cache-policy-{uuid4().hex}"

# Headers that would let a cache store or revalidate a response.
CONFLICTING_CACHE_HEADERS = (
    "expires",
    "pragma",
    "age",
    "etag",
    "last-modified",
    "surrogate-control",
    "cdn-cache-control",
)

SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "x-frame-options": "DENY",
    "cross-origin-opener-policy": "same-origin",
    "content-security-policy": (
        "default-src 'none'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'none'"
    ),
}


def assert_no_store(response, context: str = "") -> None:
    context = context or f"{response.request.method} {response.request.url}"
    values = response.headers.get_list("cache-control")
    assert values == ["no-store"], (context, values)
    for header in CONFLICTING_CACHE_HEADERS:
        assert header not in response.headers, (context, header)
    for header, value in SECURITY_HEADERS.items():
        if header == "content-security-policy" and (
            response.request.url.path in DOCS_PATHS
        ):
            # Existing, deliberate exception (app/security_headers.py):
            # the docs pages load Swagger UI / ReDoc from a CDN.
            assert header not in response.headers, context
            continue
        assert response.headers.get(header) == value, (context, header)


# --- Fixtures ----------------------------------------------------------------


def _seed(db: Session) -> None:
    category = ConstellationCategory(id=1, name="Cache", slug="cache")
    constellation = Constellation(
        id=1,
        name="Cache policy",
        slug=SLUG,
        category=category,
    )
    db.add_all([
        category,
        constellation,
        ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="Public version",
            status="operational",
        ),
        ArchitectureVersion(
            id=2,
            constellation=constellation,
            name="Draft version",
            status="draft",
        ),
    ])
    create_user(db, email=LOGIN_EMAIL, password=LOGIN_PASSWORD)
    db.commit()
    # Explicit ids do not advance the PostgreSQL sequences.
    for table in (
        "constellation_categories",
        "constellations",
        "architecture_versions",
    ):
        db.execute(text(
            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
            f"(SELECT max(id) FROM {table}))"
        ))
    db.commit()


@pytest.fixture(scope="module")
def cache_database() -> Iterator[sessionmaker[Session]]:
    schema_name = f"cache_policy_{uuid4().hex}"
    admin_engine = create_engine(DATABASE_URL)
    with admin_engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        connection.execute(text(f'CREATE SCHEMA "{schema_name}"'))

    schema_engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-csearch_path={schema_name}"},
    )
    try:
        Base.metadata.create_all(bind=schema_engine)
        session_factory = sessionmaker(
            bind=schema_engine,
            expire_on_commit=False,
        )
        with session_factory() as db:
            _seed(db)
        yield session_factory
    finally:
        schema_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema_name}" CASCADE'))
        admin_engine.dispose()


@pytest.fixture
def api(cache_database: sessionmaker[Session]) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with cache_database() as db:
            yield db

    limiter = LoginRateLimiter(
        max_attempts_per_account=100,
        max_attempts_per_ip=100,
        window_seconds=60,
    )
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    app.dependency_overrides[get_login_rate_limiter] = lambda: limiter
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_settings, None)
    app.dependency_overrides.pop(get_login_rate_limiter, None)


@pytest.fixture(scope="module")
def admin_token(cache_database: sessionmaker[Session]) -> str:
    _, token = create_test_session(
        cache_database,
        email="cache-session-admin@example.com",
    )
    return token


def _cookie(token: str) -> dict[str, str]:
    return {"Cookie": f"{TEST_SETTINGS.session_cookie_name}={token}"}


# --- Successful responses ----------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/api/health",
        "/api/constellations",
        f"/api/constellations/{SLUG}",
        VERSIONS,
        f"{VERSIONS}/1",
        f"{VERSIONS}/1/shells",
        "/api/satellites",
        "/api/satellite-generations",
        "/api/organizations",
        "/api/sources",
    ],
)
def test_public_get_is_no_store(api, path) -> None:
    response = api.get(path)

    assert response.status_code == 200
    assert_no_store(response)


def test_public_get_body_is_unchanged(api) -> None:
    # The cache policy only adds a header: the public contract (no
    # drafts, no notes) is untouched.
    response = api.get(VERSIONS)

    assert response.json() == [{
        "id": 1,
        "name": "Public version",
        "status": "operational",
        "valid_from": None,
        "valid_until": None,
    }]


@pytest.mark.parametrize(
    "path",
    [
        "/api/admin/constellations",
        f"/api/admin/constellations/{SLUG}/architecture-versions",
        f"/api/admin/constellations/{SLUG}/architecture-versions/2",
    ],
)
def test_admin_get_is_no_store(api, admin_token, path) -> None:
    response = api.get(path, headers=_cookie(admin_token))

    assert response.status_code == 200
    assert_no_store(response)


def test_every_get_route_is_no_store(api, admin_token) -> None:
    """Sweep over every GET route of the app, public and admin."""
    values = {
        "{slug}": SLUG,
        "{version_id}": "1",
        "{shell_id}": "999",
        "{satellite_id}": "999",
        "{generation_id}": "999",
        "{organization_id}": "999",
        "{source_id}": "999",
    }
    paths = []
    for entry in iter_routes(app.routes):
        if "GET" in entry.methods:
            path = entry.path
            for placeholder, value in values.items():
                path = path.replace(placeholder, value)
            assert "{" not in path, entry.path
            paths.append(path)
    # 19 public data/health routes, 17 admin reads, /api/auth/me and
    # whatever documentation routes the test settings enable.
    assert len([p for p in paths if p.startswith("/api/admin/")]) == 17
    assert "/api/auth/me" in paths
    assert len(paths) >= 37

    for path in paths:
        for headers in ({}, _cookie(admin_token)):
            response = api.get(path, headers=headers)
            assert response.status_code < 500, path
            assert_no_store(response, f"GET {path} {sorted(headers)}")


def test_mutation_is_no_store(api, admin_token) -> None:
    response = api.post(
        "/api/constellations",
        json={"name": f"Cache mutation {uuid4().hex[:8]}", "category_id": 1},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 201, response.text
    assert_no_store(response)

    patched = api.patch(
        f"/api/constellations/{response.json()['slug']}",
        json={"description": "Changed"},
        headers=auth_headers(admin_token),
    )
    assert patched.status_code == 200, patched.text
    assert_no_store(patched)


def test_login_me_and_logout_are_no_store(api) -> None:
    login = api.post(
        "/api/auth/login",
        json={"email": LOGIN_EMAIL, "password": LOGIN_PASSWORD},
        headers={"Origin": TEST_ORIGIN},
    )
    assert login.status_code == 200, login.text
    assert_no_store(login)
    token = login.cookies.get(TEST_SETTINGS.session_cookie_name)
    assert token

    me = api.get("/api/auth/me", headers=_cookie(token))
    assert me.status_code == 200
    assert_no_store(me)

    logout = api.post(
        "/api/auth/logout",
        headers={**auth_headers(token)},
    )
    assert logout.status_code == 204
    assert_no_store(logout)


# --- Error responses ---------------------------------------------------------


def test_401_responses_are_no_store(api) -> None:
    for response in (
        api.get("/api/auth/me"),
        api.get("/api/admin/constellations"),
        api.post(
            "/api/constellations",
            json={"name": "X", "category_id": 1},
            headers={"Origin": TEST_ORIGIN},
        ),
        api.post(
            "/api/auth/login",
            json={"email": LOGIN_EMAIL, "password": "wrong-password"},
            headers={"Origin": TEST_ORIGIN},
        ),
    ):
        assert response.status_code == 401, response.text
        assert_no_store(response)


def test_403_responses_are_no_store(api, admin_token) -> None:
    missing_csrf = api.post(
        "/api/constellations",
        json={"name": "X", "category_id": 1},
        headers={**_cookie(admin_token), "Origin": TEST_ORIGIN},
    )
    wrong_origin = api.post(
        "/api/constellations",
        json={"name": "X", "category_id": 1},
        headers=auth_headers(admin_token, origin="https://evil.example"),
    )
    # Only the admin role exists; a non-admin is simulated the same way
    # as in tests/test_authorization.py, without adding a role.
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=999, email="viewer@example.com", role="viewer"
    )
    try:
        viewer_read = api.get("/api/admin/constellations")
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    for response in (missing_csrf, wrong_origin, viewer_read):
        assert response.status_code == 403, response.text
        assert_no_store(response)


@pytest.mark.parametrize(
    "path",
    [
        "/api/constellations/missing",
        f"{VERSIONS}/2",  # draft: hidden like a missing version
        f"{VERSIONS}/999",
        "/api/satellites/999",
        "/api/does-not-exist",
        "/does-not-exist",
    ],
)
def test_404_responses_are_no_store(api, path) -> None:
    response = api.get(path)

    assert response.status_code == 404
    assert_no_store(response)


def test_draft_404_is_still_identical_to_missing(api) -> None:
    hidden = api.get(f"{VERSIONS}/2")
    missing = api.get(f"{VERSIONS}/999")

    assert hidden.content == missing.content
    assert dict(hidden.headers) == dict(missing.headers)


def test_405_response_is_no_store(api) -> None:
    response = api.delete("/api/constellations")

    assert response.status_code == 405
    assert_no_store(response)


def test_409_response_is_no_store(api, admin_token) -> None:
    # Only draft versions are editable (existing business rule).
    response = api.patch(
        f"{VERSIONS}/1",
        json={"name": "Renamed"},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 409, response.text
    assert_no_store(response)


def test_validation_errors_are_no_store(api, admin_token) -> None:
    for response in (
        api.get("/api/satellites/not-a-number"),
        api.get(
            "/api/admin/satellites/not-a-number",
            headers=_cookie(admin_token),
        ),
        api.post(
            "/api/constellations",
            json={"name": ""},
            headers=auth_headers(admin_token),
        ),
        api.post(
            "/api/auth/login",
            json={"email": "not-an-email"},
            headers={"Origin": TEST_ORIGIN},
        ),
    ):
        assert response.status_code == 422, response.text
        assert_no_store(response)


def test_unexpected_server_error_is_no_store(api, monkeypatch) -> None:
    def explode(db):
        raise RuntimeError("unexpected failure for the cache policy test")

    monkeypatch.setattr(read_queries, "list_constellations", explode)

    response = api.get("/api/constellations")

    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    assert "unexpected failure" not in response.text
    assert_no_store(response)


def test_unexpected_server_error_still_reaches_the_server(
    cache_database,
    monkeypatch,
) -> None:
    """The exception is not swallowed: the server still sees and logs it."""
    def explode(db):
        raise RuntimeError("must propagate")

    monkeypatch.setattr(read_queries, "list_constellations", explode)

    def override_get_db() -> Iterator[Session]:
        with cache_database() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            with pytest.raises(RuntimeError, match="must propagate"):
                client.get("/api/constellations")
    finally:
        app.dependency_overrides.pop(get_db, None)


# --- CORS --------------------------------------------------------------------


def test_cors_preflight_still_works_and_is_no_store(api) -> None:
    response = api.options(
        "/api/constellations",
        headers={
            "Origin": TEST_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == TEST_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert set(
        response.headers["access-control-allow-methods"].split(", ")
    ) >= set(CORS_ALLOWED_METHODS)
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    for header in CORS_ALLOWED_HEADERS:
        assert header.lower() in allowed_headers
    assert response.headers["access-control-max-age"] == "600"
    assert_no_store(response)


def test_cors_preflight_from_unknown_origin_is_rejected(api) -> None:
    response = api.options(
        "/api/constellations",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    assert_no_store(response)


def test_cors_headers_on_credentialed_get(api, admin_token) -> None:
    response = api.get(
        "/api/admin/constellations",
        headers={**_cookie(admin_token), "Origin": TEST_ORIGIN},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == TEST_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert_no_store(response)


def test_csrf_token_is_still_derived_from_the_session(admin_token) -> None:
    # Guard for the helpers above: mutations really carry a CSRF token.
    assert auth_headers(admin_token)["X-CSRF-Token"] == derive_csrf_token(
        admin_token
    )


def test_unexpected_server_error_keeps_cors_headers(api, monkeypatch) -> None:
    """A cross-origin 500 stays readable as a 500 for the frontend."""
    def explode(db):
        raise RuntimeError("unexpected failure")

    monkeypatch.setattr(read_queries, "list_constellations", explode)

    response = api.get("/api/constellations", headers={"Origin": TEST_ORIGIN})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == TEST_ORIGIN
    assert_no_store(response)


def test_routes_cannot_override_the_cache_policy() -> None:
    """A route that sets its own caching headers is overruled."""
    from fastapi import FastAPI, Response

    from app.cache_control import NoStoreMiddleware

    probe = FastAPI()

    @probe.get("/cached")
    def cached(response: Response):
        response.headers["Cache-Control"] = "public, max-age=3600"
        response.headers["Expires"] = "Thu, 01 Jan 2099 00:00:00 GMT"
        response.headers["Pragma"] = "cache"
        return {"ok": True}

    probe.add_middleware(NoStoreMiddleware)

    with TestClient(probe) as client:
        response = client.get("/cached")

    assert response.headers.get_list("cache-control") == ["no-store"]
    assert "expires" not in response.headers
    assert "pragma" not in response.headers
    assert response.json() == {"ok": True}
