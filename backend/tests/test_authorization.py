"""Authorization of mutating endpoints (Phase 3.3E.3).

The mutating routes are discovered from the running application, so a
newly added route is automatically included in these tests.
"""

from collections.abc import Callable, Iterator
from datetime import timedelta

import pytest
from fastapi import APIRouter, Depends, FastAPI, WebSocket
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session, sessionmaker
from starlette.routing import Mount

from app.auth.authorization import (
    ADMIN_READ_PREFIX,
    SAFE_METHODS,
    assert_admin_read_routes_protected,
    assert_mutation_routes_protected,
    exempt_from_admin_mutation_policy,
    find_admin_read_violations,
    find_policy_violations,
    get_exemption_reason,
    iter_routes,
    require_admin,
    require_admin_mutation,
    route_dependency_calls,
)
from app.auth.dependencies import get_current_session, verify_origin
from app.auth.sessions import (
    AuthenticatedUser,
    create_session,
    derive_csrf_token,
    revoke_all_user_sessions,
    utc_now,
)
from app.config import get_settings
from app.main import app
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
)
from app.models.user import User, UserSession
from auth_support import (
    TEST_ORIGIN,
    TEST_SETTINGS,
    auth_headers,
    create_test_session,
)


# --- Route inventory --------------------------------------------------------

EXPECTED_ADMIN_MUTATIONS = {
    ("POST", "/api/constellations"),
    ("PATCH", "/api/constellations/{slug}"),
    ("POST", "/api/constellations/{slug}/architecture-versions"),
    ("PATCH", "/api/constellations/{slug}/architecture-versions/{version_id}"),
    (
        "PATCH",
        "/api/constellations/{slug}/architecture-versions/{version_id}/status",
    ),
    (
        "POST",
        "/api/constellations/{slug}/architecture-versions/{version_id}/shells",
    ),
    (
        "PATCH",
        "/api/constellations/{slug}/architecture-versions/{version_id}"
        "/shells/{shell_id}",
    ),
    (
        "POST",
        "/api/constellations/{slug}/architecture-versions/{version_id}"
        "/shells/{shell_id}/planes",
    ),
    (
        "PATCH",
        "/api/constellations/{slug}/architecture-versions/{version_id}"
        "/shells/{shell_id}/planes/{plane_id}",
    ),
    ("POST", "/api/satellites/{satellite_id}/assignments"),
    ("PATCH", "/api/satellites/{satellite_id}"),
    ("POST", "/api/satellite-generations"),
    ("PATCH", "/api/satellite-generations/{generation_id}"),
}

EXPECTED_EXEMPT_MUTATIONS = {
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
}

# GET routes that intentionally require a session.
AUTHENTICATED_GET_PATHS = {"/api/auth/me"}

# Read-only admin routes (Phase 3.3E.9.2): require an admin session.
_VERSION = "/api/admin/constellations/{slug}/architecture-versions"
EXPECTED_ADMIN_READS = {
    "/api/admin/constellation-categories",
    "/api/admin/constellations",
    "/api/admin/constellations/{slug}",
    _VERSION,
    _VERSION + "/{version_id}",
    _VERSION + "/{version_id}/shells",
    _VERSION + "/{version_id}/shells/{shell_id}/planes",
    "/api/admin/satellite-generations",
    "/api/admin/satellite-generations/{generation_id}",
    "/api/admin/satellites",
    "/api/admin/satellites/{satellite_id}",
    "/api/admin/satellites/{satellite_id}/assignments",
    "/api/admin/satellites/{satellite_id}/assignments/current",
    "/api/admin/organizations",
    "/api/admin/organizations/{organization_id}",
    "/api/admin/sources",
    "/api/admin/sources/{source_id}",
}

SAMPLE_PATH_VALUES = {
    "slug": "missing-constellation",
    "version_id": "999",
    "shell_id": "999",
    "plane_id": "999",
    "satellite_id": "999",
    "generation_id": "999",
    "organization_id": "999",
    "source_id": "999",
}


def _method_path_pairs(
    predicate: Callable[[APIRoute], bool],
) -> set[tuple[str, str]]:
    pairs = set()
    for entry in iter_routes(app.routes):
        if not isinstance(entry.route, APIRoute) or not predicate(entry.route):
            continue
        for method in entry.methods:
            pairs.add((method, entry.path))
    return pairs


def _discovered_mutations() -> set[tuple[str, str]]:
    return {
        pair
        for pair in _method_path_pairs(lambda route: True)
        if pair[0] not in SAFE_METHODS
    }


def _discovered_admin_mutations() -> list[tuple[str, str]]:
    return sorted(
        pair
        for pair in _method_path_pairs(
            lambda route: get_exemption_reason(route.endpoint) is None
        )
        if pair[0] not in SAFE_METHODS
    )


def _is_admin_read_path(path: str) -> bool:
    return path.startswith(ADMIN_READ_PREFIX + "/")


def _discovered_public_gets() -> list[str]:
    return sorted(
        path
        for method, path in _method_path_pairs(lambda route: True)
        if method == "GET"
        and path not in AUTHENTICATED_GET_PATHS
        and not _is_admin_read_path(path)
    )


def _discovered_admin_reads() -> list[str]:
    return sorted(
        path
        for method, path in _method_path_pairs(lambda route: True)
        if method == "GET" and _is_admin_read_path(path)
    )


ADMIN_MUTATIONS = _discovered_admin_mutations()
PUBLIC_GETS = _discovered_public_gets()
ADMIN_READS = _discovered_admin_reads()


def _url(path: str) -> str:
    return path.format(**SAMPLE_PATH_VALUES)


def test_application_has_no_policy_violations() -> None:
    assert find_policy_violations(app) == []


def test_mutating_route_inventory_is_complete() -> None:
    """Fails when a mutating route is added, removed or reclassified.

    A new mutating route must depend on require_admin_mutation (or be
    explicitly exempted) and then be added to the expected sets above.
    """
    discovered = _discovered_mutations()

    assert set(ADMIN_MUTATIONS) == EXPECTED_ADMIN_MUTATIONS
    assert discovered == EXPECTED_ADMIN_MUTATIONS | EXPECTED_EXEMPT_MUTATIONS


def test_every_admin_mutation_depends_on_admin_policy() -> None:
    for entry in iter_routes(app.routes):
        if not entry.is_mutating:
            continue
        assert isinstance(entry.route, APIRoute), entry.path
        calls = route_dependency_calls(entry.route)
        if get_exemption_reason(entry.route.endpoint) is None:
            assert require_admin_mutation in calls, entry.path
        else:
            assert verify_origin in calls, entry.path


def test_no_delete_endpoints_exist() -> None:
    methods = {method for method, _ in _method_path_pairs(lambda r: True)}

    assert "DELETE" not in methods


def test_public_get_routes_do_not_depend_on_authentication() -> None:
    for entry in iter_routes(app.routes):
        if not isinstance(entry.route, APIRoute) or entry.is_mutating:
            continue
        calls = route_dependency_calls(entry.route)
        requires_session = get_current_session in calls
        expected = (
            entry.path in AUTHENTICATED_GET_PATHS
            or _is_admin_read_path(entry.path)
        )
        assert requires_session == expected, entry.path


# --- Admin read routes (Phase 3.3E.9.2) -------------------------------------


def test_admin_read_inventory_is_complete() -> None:
    """Fails when an admin read route is added, removed or renamed."""
    assert set(ADMIN_READS) == EXPECTED_ADMIN_READS


def test_admin_read_prefix_contains_only_get_routes() -> None:
    methods = {
        method
        for method, path in _method_path_pairs(lambda route: True)
        if _is_admin_read_path(path)
    }

    assert methods <= SAFE_METHODS


def test_every_admin_read_depends_on_require_admin() -> None:
    """Reads use read authorization, not the mutation policy."""
    for entry in iter_routes(app.routes):
        if not _is_admin_read_path(entry.path):
            continue
        assert isinstance(entry.route, APIRoute), entry.path
        calls = route_dependency_calls(entry.route)
        assert require_admin in calls, entry.path
        assert require_admin_mutation not in calls, entry.path


def test_application_has_no_admin_read_violations() -> None:
    assert find_admin_read_violations(app) == []


def test_admin_read_guard_detects_unprotected_route() -> None:
    probe = _probe_app()
    router = APIRouter(prefix=ADMIN_READ_PREFIX)

    @router.get("/open")
    def open_read() -> dict:
        return {}

    @router.get("/protected", dependencies=[Depends(require_admin)])
    def protected_read() -> dict:
        return {}

    probe.include_router(router)

    assert [v.path for v in find_admin_read_violations(probe)] == [
        "/api/admin/open"
    ]
    with pytest.raises(RuntimeError, match="/api/admin/open"):
        assert_admin_read_routes_protected(probe)


def test_admin_read_guard_rejects_mutations_under_admin_prefix() -> None:
    probe = _probe_app()

    @probe.post(
        "/api/admin/items",
        dependencies=[Depends(require_admin_mutation)],
    )
    def create_item() -> dict:
        return {}

    assert [v.path for v in find_admin_read_violations(probe)] == [
        "/api/admin/items"
    ]


def test_admin_read_guard_accepts_router_level_protection() -> None:
    probe = _probe_app()
    router = APIRouter(
        prefix=ADMIN_READ_PREFIX,
        dependencies=[Depends(require_admin)],
    )

    @router.get("/items")
    def items() -> dict:
        return {}

    probe.include_router(router)

    assert find_admin_read_violations(probe) == []
    assert_admin_read_routes_protected(probe)


# --- Route guard (deny-by-default) ------------------------------------------


def _probe_app() -> FastAPI:
    return FastAPI()


def _violation_paths(probe: FastAPI) -> list[str]:
    return [violation.path for violation in find_policy_violations(probe)]


def test_guard_detects_unprotected_mutating_route() -> None:
    probe = _probe_app()

    @probe.post("/new-mutation")
    def new_mutation() -> dict:
        return {}

    assert _violation_paths(probe) == ["/new-mutation"]
    with pytest.raises(RuntimeError, match="/new-mutation"):
        assert_mutation_routes_protected(probe)


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_guard_detects_every_unsafe_method(method: str) -> None:
    probe = _probe_app()
    getattr(probe, method)("/item")(lambda: {})

    assert _violation_paths(probe) == ["/item"]


def test_guard_accepts_protected_and_read_only_routes() -> None:
    probe = _probe_app()

    @probe.post("/protected", dependencies=[Depends(require_admin_mutation)])
    def protected() -> dict:
        return {}

    @probe.get("/public")
    def public() -> dict:
        return {}

    assert find_policy_violations(probe) == []
    assert_mutation_routes_protected(probe)


def test_guard_detects_unprotected_route_in_included_router() -> None:
    probe = _probe_app()
    router = APIRouter(prefix="/nested")

    @router.post("/items")
    def create_item() -> dict:
        return {}

    probe.include_router(router, prefix="/api")

    assert _violation_paths(probe) == ["/api/nested/items"]


def test_guard_accepts_router_and_include_level_protection() -> None:
    probe = _probe_app()
    protected_router = APIRouter(
        dependencies=[Depends(require_admin_mutation)]
    )
    include_protected_router = APIRouter()

    @protected_router.post("/a")
    def a() -> dict:
        return {}

    @include_protected_router.post("/b")
    def b() -> dict:
        return {}

    probe.include_router(protected_router)
    probe.include_router(
        include_protected_router,
        dependencies=[Depends(require_admin_mutation)],
    )

    assert find_policy_violations(probe) == []


def test_guard_requires_origin_check_on_exempt_routes() -> None:
    probe = _probe_app()

    @probe.post("/exempt-without-origin")
    @exempt_from_admin_mutation_policy("test")
    def without_origin() -> dict:
        return {}

    @probe.post(
        "/exempt-with-origin",
        dependencies=[Depends(verify_origin)],
    )
    @exempt_from_admin_mutation_policy("test")
    def with_origin() -> dict:
        return {}

    assert _violation_paths(probe) == ["/exempt-without-origin"]


def test_guard_rejects_raw_starlette_mutation_routes() -> None:
    probe = _probe_app()

    async def raw(request):  # pragma: no cover - never called
        return None

    probe.add_route("/raw", raw, methods=["POST"])

    assert _violation_paths(probe) == ["/raw"]


def test_guard_rejects_websockets_and_mounts() -> None:
    probe = _probe_app()

    @probe.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:  # pragma: no cover
        await websocket.close()

    probe.router.routes.append(Mount("/static", app=FastAPI()))

    assert sorted(_violation_paths(probe)) == ["/static", "/ws"]


def test_exemption_requires_reason() -> None:
    with pytest.raises(ValueError):
        exempt_from_admin_mutation_policy("  ")


# --- Fixtures for request-level tests ----------------------------------------


@pytest.fixture
def settings_override() -> Iterator[None]:
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    yield
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def anonymous_client(
    client: TestClient,
    settings_override: None,
) -> TestClient:
    return client


def _set_role(
    session_factory: sessionmaker[Session],
    user_id: int,
    role: str,
) -> None:
    """Store a role the CHECK constraint does not allow (SQLite only).

    Simulates a non-admin or corrupt role without adding a real role.
    """
    with session_factory() as db:
        db.execute(text("PRAGMA ignore_check_constraints = ON"))
        db.execute(update(User).where(User.id == user_id).values(role=role))
        db.commit()
        db.execute(text("PRAGMA ignore_check_constraints = OFF"))


def _shift_session(
    session_factory: sessionmaker[Session],
    **values,
) -> None:
    with session_factory() as db:
        db.execute(update(UserSession).values(**values))
        db.commit()


def _headers_valid(db_factory) -> dict[str, str]:
    _, token = create_test_session(db_factory)
    return auth_headers(token)


def _headers_invalid_token(db_factory) -> dict[str, str]:
    create_test_session(db_factory)
    return auth_headers("not-a-real-session-token")


def _headers_absolute_expired(db_factory) -> dict[str, str]:
    _, token = create_test_session(db_factory)
    now = utc_now()
    _shift_session(
        db_factory,
        created_at=now - timedelta(hours=13),
        expires_at=now - timedelta(seconds=1),
    )
    return auth_headers(token)


def _headers_idle_expired(db_factory) -> dict[str, str]:
    _, token = create_test_session(db_factory)
    _shift_session(
        db_factory,
        last_seen_at=utc_now() - timedelta(minutes=31),
    )
    return auth_headers(token)


def _headers_inactive_user(db_factory) -> dict[str, str]:
    user_id, token = create_test_session(db_factory)
    with db_factory() as db:
        db.get(User, user_id).is_active = False
        db.commit()
    return auth_headers(token)


def _headers_revoked(db_factory) -> dict[str, str]:
    user_id, token = create_test_session(db_factory)
    with db_factory() as db:
        revoke_all_user_sessions(db, user_id)
        db.commit()
    return auth_headers(token)


def _headers_with_role(role: str) -> Callable[..., dict[str, str]]:
    def build(db_factory) -> dict[str, str]:
        user_id, token = create_test_session(db_factory)
        _set_role(db_factory, user_id, role)
        return auth_headers(token)

    return build


def _headers_without(header: str) -> Callable[..., dict[str, str]]:
    def build(db_factory) -> dict[str, str]:
        headers = _headers_valid(db_factory)
        del headers[header]
        return headers

    return build


def _headers_unknown_origin(db_factory) -> dict[str, str]:
    _, token = create_test_session(db_factory)
    return auth_headers(token, origin="https://evil.example.com")


def _headers_invalid_csrf(db_factory) -> dict[str, str]:
    headers = _headers_valid(db_factory)
    headers["X-CSRF-Token"] = "0" * 64
    return headers


def _headers_csrf_of_other_session(db_factory) -> dict[str, str]:
    user_id, token = create_test_session(db_factory)
    with db_factory() as db:
        other_token, _ = create_session(
            db, db.get(User, user_id), TEST_SETTINGS
        )
        db.commit()
    headers = auth_headers(token)
    headers["X-CSRF-Token"] = derive_csrf_token(other_token)
    return headers


def _headers_none(db_factory) -> dict[str, str]:
    return {"Origin": TEST_ORIGIN}


NOT_AUTHENTICATED = (401, {"detail": "Not authenticated"})
NOT_ADMIN = (403, {"detail": "Admin privileges required"})
BAD_ORIGIN = (403, {"detail": "Origin not allowed"})
BAD_CSRF = (403, {"detail": "Invalid CSRF token"})

REJECTION_SCENARIOS = {
    "no-session": (_headers_none, NOT_AUTHENTICATED),
    "invalid-token": (_headers_invalid_token, NOT_AUTHENTICATED),
    "absolute-expired": (_headers_absolute_expired, NOT_AUTHENTICATED),
    "idle-expired": (_headers_idle_expired, NOT_AUTHENTICATED),
    "inactive-user": (_headers_inactive_user, NOT_AUTHENTICATED),
    "revoked-session": (_headers_revoked, NOT_AUTHENTICATED),
    "non-admin-role": (_headers_with_role("editor"), NOT_ADMIN),
    "empty-role": (_headers_with_role(""), NOT_ADMIN),
    "wrong-case-role": (_headers_with_role("ADMIN"), NOT_ADMIN),
    "missing-origin": (_headers_without("Origin"), BAD_ORIGIN),
    "unknown-origin": (_headers_unknown_origin, BAD_ORIGIN),
    "missing-csrf": (_headers_without("X-CSRF-Token"), BAD_CSRF),
    "invalid-csrf": (_headers_invalid_csrf, BAD_CSRF),
    "csrf-of-other-session": (_headers_csrf_of_other_session, BAD_CSRF),
}


# Rejections that apply to reads: authentication (401) and role (403).
# Origin and CSRF are mutation-only checks and must not affect reads.
READ_REJECTION_SCENARIOS = {
    name: scenario
    for name, scenario in REJECTION_SCENARIOS.items()
    if scenario[1] in (NOT_AUTHENTICATED, NOT_ADMIN)
}


# --- Request-level authorization for every admin read route ------------------


def test_read_rejection_scenarios_cover_401_and_403() -> None:
    assert set(READ_REJECTION_SCENARIOS) == {
        "no-session",
        "invalid-token",
        "absolute-expired",
        "idle-expired",
        "inactive-user",
        "revoked-session",
        "non-admin-role",
        "empty-role",
        "wrong-case-role",
    }


@pytest.mark.parametrize("scenario", sorted(READ_REJECTION_SCENARIOS))
@pytest.mark.parametrize("path", ADMIN_READS)
def test_admin_read_routes_reject_unauthorized_requests(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
    path: str,
    scenario: str,
) -> None:
    build_headers, (expected_status, expected_body) = (
        READ_REJECTION_SCENARIOS[scenario]
    )
    headers = build_headers(test_database)

    response = anonymous_client.get(_url(path), headers=headers)

    assert response.status_code == expected_status
    assert response.json() == expected_body


@pytest.mark.parametrize("path", ADMIN_READS)
def test_admin_read_routes_reject_a_bare_invalid_cookie(
    anonymous_client: TestClient,
    path: str,
) -> None:
    response = anonymous_client.get(
        _url(path),
        headers={"Cookie": f"{TEST_SETTINGS.session_cookie_name}=garbage"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


@pytest.mark.parametrize("path", ADMIN_READS)
def test_admin_read_routes_admit_admin_without_origin_or_csrf(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
    path: str,
) -> None:
    """A valid admin session passes; reads need no Origin or CSRF header.

    The sample IDs do not exist, so detail routes answer 404 from the
    query layer (after authorization); collections answer 200.
    """
    _, token = create_test_session(test_database)
    headers = {"Cookie": f"{TEST_SETTINGS.session_cookie_name}={token}"}

    response = anonymous_client.get(_url(path), headers=headers)

    assert response.status_code in {200, 404}
    assert response.headers["cache-control"] == "no-store"


# --- Request-level authorization for every mutating route --------------------


@pytest.mark.parametrize("scenario", sorted(REJECTION_SCENARIOS))
@pytest.mark.parametrize(("method", "path"), ADMIN_MUTATIONS)
def test_mutating_routes_reject_unauthorized_requests(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
    method: str,
    path: str,
    scenario: str,
) -> None:
    build_headers, (expected_status, expected_body) = (
        REJECTION_SCENARIOS[scenario]
    )
    headers = build_headers(test_database)

    response = anonymous_client.request(
        method,
        _url(path),
        json={"unexpected": "payload"},
        headers=headers,
    )

    assert response.status_code == expected_status
    assert response.json() == expected_body


@pytest.mark.parametrize(("method", "path"), ADMIN_MUTATIONS)
def test_mutating_routes_admit_valid_admin_request(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
    method: str,
    path: str,
) -> None:
    """A valid admin request passes authorization and reaches the
    existing validation and business logic (404/422 here, because the
    referenced resources do not exist and the payload is invalid)."""
    headers = _headers_valid(test_database)

    response = anonymous_client.request(
        method,
        _url(path),
        json={"unexpected": "payload"},
        headers=headers,
    )

    assert response.status_code in {404, 422}


def test_require_admin_rejects_non_admin_roles() -> None:
    for role in ("editor", "", "ADMIN", " admin", "viewer"):
        with pytest.raises(Exception) as exc_info:
            require_admin(AuthenticatedUser(id=1, email="x@y.z", role=role))
        assert exc_info.value.status_code == 403

    admin = AuthenticatedUser(id=1, email="x@y.z", role="admin")
    assert require_admin(admin) is admin


# --- No information leakage before authorization -----------------------------


def _seed_versions(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db:
        category = ConstellationCategory(
            id=1, name="Communication", slug="communication"
        )
        constellation = Constellation(
            id=1,
            name="Existing",
            slug="existing",
            category=category,
        )
        db.add_all([
            category,
            constellation,
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Draft",
                status="draft",
            ),
            ArchitectureVersion(
                id=2,
                constellation=constellation,
                name="Operational",
                status="operational",
            ),
        ])
        db.commit()


LEAK_PROBES = [
    # (url, payload) pairs that produce different results for an admin:
    # 201 (valid), 409 (not a draft), 404 (missing), 422 (invalid).
    (
        "/api/constellations/existing/architecture-versions/1/shells",
        {"name": "Primary"},
    ),
    (
        "/api/constellations/existing/architecture-versions/2/shells",
        {"name": "Primary"},
    ),
    (
        "/api/constellations/missing/architecture-versions/1/shells",
        {"name": "Primary"},
    ),
    (
        "/api/constellations/existing/architecture-versions/1/shells",
        {"name": 123, "altitude_km": -1},
    ),
    (
        "/api/constellations/existing/architecture-versions/abc/shells",
        {"name": "Primary"},
    ),
]


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        ("no-session", NOT_AUTHENTICATED),
        ("non-admin-role", NOT_ADMIN),
        ("missing-csrf", BAD_CSRF),
    ],
)
def test_rejections_do_not_reveal_business_state(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
    scenario: str,
    expected: tuple[int, dict],
) -> None:
    _seed_versions(test_database)
    headers = REJECTION_SCENARIOS[scenario][0](test_database)

    responses = [
        anonymous_client.post(url, json=payload, headers=headers)
        for url, payload in LEAK_PROBES
    ]

    # Every probe yields the exact same response.
    assert len({(r.status_code, r.text) for r in responses}) == 1
    assert responses[0].status_code == expected[0]
    assert responses[0].json() == expected[1]

    with test_database() as db:
        assert db.scalar(text("SELECT count(*) FROM orbital_shells")) == 0


def test_admin_still_gets_business_rule_responses(
    admin_client: TestClient,
    test_database: sessionmaker[Session],
) -> None:
    _seed_versions(test_database)

    statuses = [
        admin_client.post(url, json=payload).status_code
        for url, payload in LEAK_PROBES
    ]

    assert statuses == [201, 409, 404, 422, 422]


def test_malformed_json_is_rejected_before_auth_without_revealing_data(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
) -> None:
    """Known, documented limitation: FastAPI parses the JSON body before
    running dependencies. Syntactically invalid JSON therefore yields a
    generic 422 for anyone; it contains no resource or business data."""
    _seed_versions(test_database)

    responses = [
        anonymous_client.post(
            url,
            content=b"{not json",
            headers={
                "Content-Type": "application/json",
                "Origin": TEST_ORIGIN,
            },
        )
        for url in (
            "/api/constellations/existing/architecture-versions/1/shells",
            "/api/constellations/missing/architecture-versions/1/shells",
        )
    ]

    assert [r.status_code for r in responses] == [422, 422]
    assert responses[0].json() == responses[1].json()
    assert responses[0].json()["detail"][0]["type"] == "json_invalid"


def test_rejected_mutation_has_no_side_effects(
    anonymous_client: TestClient,
    test_database: sessionmaker[Session],
) -> None:
    with test_database() as db:
        db.add(ConstellationCategory(
            id=1, name="Communication", slug="communication"
        ))
        db.commit()

    response = anonymous_client.post(
        "/api/constellations",
        json={"name": "Sneaky", "category_id": 1},
        headers={"Origin": TEST_ORIGIN},
    )

    assert response.status_code == 401
    with test_database() as db:
        assert db.scalar(select(func.count(Constellation.id))) == 0


def test_admin_can_create_and_update_constellation(
    admin_client: TestClient,
    test_database: sessionmaker[Session],
) -> None:
    with test_database() as db:
        db.add(ConstellationCategory(
            id=1, name="Communication", slug="communication"
        ))
        db.commit()

    created = admin_client.post(
        "/api/constellations",
        json={"name": "Admin Created", "category_id": 1},
    )
    updated = admin_client.patch(
        "/api/constellations/admin-created",
        json={"operator": "Operator"},
    )

    assert created.status_code == 201
    assert updated.status_code == 200
    assert updated.json()["operator"] == "Operator"


# --- Public GET endpoints ---------------------------------------------------


@pytest.mark.parametrize("path", PUBLIC_GETS)
def test_public_get_routes_need_no_session(
    anonymous_client: TestClient,
    path: str,
) -> None:
    response = anonymous_client.get(_url(path))

    assert response.status_code in {200, 404}


@pytest.mark.parametrize("path", PUBLIC_GETS)
def test_public_get_routes_ignore_invalid_session_cookie(
    anonymous_client: TestClient,
    path: str,
) -> None:
    response = anonymous_client.get(
        _url(path),
        headers={"Cookie": f"{TEST_SETTINGS.session_cookie_name}=garbage"},
    )

    assert response.status_code in {200, 404}


def test_public_get_inventory_is_unchanged() -> None:
    assert PUBLIC_GETS == sorted([
        "/",
        "/api/constellation-categories",
        "/api/constellations",
        "/api/constellations/{slug}",
        "/api/constellations/{slug}/architecture-versions",
        "/api/constellations/{slug}/architecture-versions/{version_id}",
        "/api/constellations/{slug}/architecture-versions/{version_id}"
        "/shells",
        "/api/constellations/{slug}/architecture-versions/{version_id}"
        "/shells/{shell_id}/planes",
        "/api/health",
        "/api/organizations",
        "/api/organizations/{organization_id}",
        "/api/satellite-generations",
        "/api/satellite-generations/{generation_id}",
        "/api/satellites",
        "/api/satellites/{satellite_id}",
        "/api/satellites/{satellite_id}/assignments",
        "/api/satellites/{satellite_id}/assignments/current",
        "/api/sources",
        "/api/sources/{source_id}",
        "/api/stats",
    ])


def test_cors_preflight_allows_csrf_header() -> None:
    origin = get_settings().allowed_origins[0]
    with TestClient(app) as client:
        response = client.options(
            "/api/constellations",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrf-token",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "x-csrf-token" in response.headers[
        "access-control-allow-headers"
    ].lower()
