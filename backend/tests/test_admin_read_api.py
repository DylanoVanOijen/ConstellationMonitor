"""Admin read API under /api/admin (Phase 3.3E.9.2), on PostgreSQL.

* Every admin read route answers 200 for an admin with real records,
  serializes exactly the admin contract and is marked no-store.
* The public twin of every admin route returns the admin records minus
  the internal admin notes (Phase 3.3E.9.3) and minus everything of a
  draft architecture version (Phase 3.3E.9.4); a public route that only
  reaches draft records answers the same 404 as a missing record.
  Public descriptions and Source.url stay public.
* Anonymous visitors get 401 on every admin route.
* An admin can still manage an architecture version through all five
  statuses and read it, with its shells and planes, via /api/admin.

The per-scenario authorization matrix (invalid, expired, revoked,
inactive, non-admin) is in tests/test_authorization.py.
"""

from collections.abc import Iterator
from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.auth.authorization import ADMIN_READ_PREFIX
from app.config import get_settings
from app.database import DATABASE_URL, Base, get_db
from app.main import app
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)
from app.models.organization import Organization
from app.models.satellite import Satellite, SatelliteAssignment
from app.models.satellite_generation import SatelliteGeneration
from app.models.source import Source
from auth_support import TEST_SETTINGS, auth_headers, create_test_session
from conftest import without_admin_only_fields
from test_response_contracts import ADMIN_SCHEMA_FIELDS
from app.schemas.constellation import (
    ArchitectureVersionAdminResponse,
    ConstellationAdminResponse,
    ConstellationCategoryAdminResponse,
    OrbitalPlaneAdminResponse,
    OrbitalShellAdminResponse,
)
from app.schemas.organization import OrganizationAdminResponse
from app.schemas.satellite import (
    SatelliteAdminPageResponse,
    SatelliteAdminResponse,
)
from app.schemas.satellite_assignment import SatelliteAssignmentAdminResponse
from app.schemas.satellite_generation import SatelliteGenerationAdminResponse
from app.schemas.source import SourceAdminResponse


STATUSES = ("draft", "announced", "planned", "operational", "superseded")
SLUG = "admin-read"
VERSIONS = f"/api/constellations/{SLUG}/architecture-versions"
DRAFT_VERSION_ID = 11
DRAFT_SHELL_ID = 21
PUBLIC_VERSION_ID = DRAFT_VERSION_ID + STATUSES.index("operational")
PUBLIC_SHELL_ID = DRAFT_SHELL_ID + STATUSES.index("operational")

# Public path -> admin contract of its /api/admin twin; real record IDs.
ROUTES: dict[str, type] = {
    "/api/constellation-categories": ConstellationCategoryAdminResponse,
    "/api/constellations": ConstellationAdminResponse,
    f"/api/constellations/{SLUG}": ConstellationAdminResponse,
    VERSIONS: ArchitectureVersionAdminResponse,
    f"{VERSIONS}/{DRAFT_VERSION_ID}": ArchitectureVersionAdminResponse,
    f"{VERSIONS}/{DRAFT_VERSION_ID}/shells": OrbitalShellAdminResponse,
    f"{VERSIONS}/{DRAFT_VERSION_ID}/shells/{DRAFT_SHELL_ID}/planes":
        OrbitalPlaneAdminResponse,
    "/api/satellite-generations": SatelliteGenerationAdminResponse,
    "/api/satellite-generations?constellation_id=1":
        SatelliteGenerationAdminResponse,
    "/api/satellite-generations/1": SatelliteGenerationAdminResponse,
    "/api/satellites": SatelliteAdminPageResponse,
    "/api/satellites/1": SatelliteAdminResponse,
    "/api/satellites/1/assignments": SatelliteAssignmentAdminResponse,
    "/api/satellites/1/assignments/current": SatelliteAssignmentAdminResponse,
    "/api/organizations": OrganizationAdminResponse,
    "/api/organizations/1": OrganizationAdminResponse,
    "/api/sources": SourceAdminResponse,
    "/api/sources/1": SourceAdminResponse,
}


def admin_path(public_path: str) -> str:
    return ADMIN_READ_PREFIX + public_path.removeprefix("/api")


def test_routes_cover_every_admin_read_route() -> None:
    from test_authorization import EXPECTED_ADMIN_READS

    covered = {
        admin_path(path).split("?")[0]
        for path in ROUTES
    }
    templates = {
        path.replace("{slug}", SLUG)
        .replace("{version_id}", str(DRAFT_VERSION_ID))
        .replace("{shell_id}", str(DRAFT_SHELL_ID))
        .replace("{generation_id}", "1")
        .replace("{satellite_id}", "1")
        .replace("{organization_id}", "1")
        .replace("{source_id}", "1")
        for path in EXPECTED_ADMIN_READS
    }

    assert covered == templates


# --- Fixtures ----------------------------------------------------------------


def _seed(db: Session) -> None:
    category = ConstellationCategory(id=1, name="Admin read", slug="admin-read")
    constellation = Constellation(
        id=1,
        name="Admin read",
        slug=SLUG,
        operator="Operator",
        description="Description",
        website="https://example.com",
        category=category,
    )
    source = Source(
        id=1,
        name="Source",
        source_type="official",
        url="https://example.com/source",
        description="Source description",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    db.add_all([
        category,
        constellation,
        source,
        Organization(
            id=1,
            name="Organization",
            organization_type="operator",
            country_code="NL",
            website="https://example.com/org",
            description="Organization description",
        ),
    ])

    shells = {}
    for index, status in enumerate(STATUSES):
        version = ArchitectureVersion(
            id=DRAFT_VERSION_ID + index,
            constellation=constellation,
            name=f"Version {status}",
            status=status,
            notes=f"Notes {status}",
        )
        shell = OrbitalShell(
            id=DRAFT_SHELL_ID + index,
            architecture_version=version,
            name=f"Shell {status}",
            altitude_km=550.0,
            notes=f"Shell notes {status}",
        )
        db.add_all([
            version,
            shell,
            OrbitalPlane(
                id=31 + index,
                shell=shell,
                plane_number=1,
                raan_deg=10.0,
                notes=f"Plane notes {status}",
            ),
        ])
        shells[status] = shell

    generation = SatelliteGeneration(
        id=1,
        constellation=constellation,
        name="Generation",
        designation="G1",
        manufacturer="Manufacturer",
        description="Generation description",
        valid_from=date(2025, 1, 1),
        source=source,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    satellite = Satellite(
        id=1,
        name="Satellite",
        norad_catalog_id=12345,
        generation=generation,
    )
    db.add_all([
        generation,
        satellite,
        SatelliteAssignment(
            satellite=satellite,
            shell=shells["draft"],
            status="active",
            valid_from=datetime(2020, 1, 1, tzinfo=timezone.utc),
            notes="Assignment notes",
            certainty="confirmed",
            source_id=1,
            assignment_method="external_import",
        ),
        # An earlier assignment in a public (operational) version.
        SatelliteAssignment(
            satellite=satellite,
            shell=shells["operational"],
            status="historical",
            valid_from=datetime(2018, 1, 1, tzinfo=timezone.utc),
            valid_until=datetime(2019, 1, 1, tzinfo=timezone.utc),
            notes="Historical assignment notes",
            certainty="confirmed",
            source_id=1,
            assignment_method="external_import",
        ),
    ])
    db.commit()


def _schema(prefix: str) -> tuple[str, sessionmaker[Session], object, object]:
    schema_name = f"{prefix}_{uuid4().hex}"
    admin_engine = create_engine(DATABASE_URL)
    with admin_engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        connection.execute(text(f'CREATE SCHEMA "{schema_name}"'))
    schema_engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-csearch_path={schema_name}"},
    )
    Base.metadata.create_all(bind=schema_engine)
    factory = sessionmaker(bind=schema_engine, expire_on_commit=False)
    return schema_name, factory, admin_engine, schema_engine


def _drop(schema_name, admin_engine, schema_engine) -> None:
    schema_engine.dispose()
    with admin_engine.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{schema_name}" CASCADE'))
    admin_engine.dispose()


@pytest.fixture(scope="module")
def read_database() -> Iterator[sessionmaker[Session]]:
    schema_name, factory, admin_engine, schema_engine = _schema("admin_read")
    try:
        with factory() as db:
            _seed(db)
        yield factory
    finally:
        _drop(schema_name, admin_engine, schema_engine)


def _install(factory: sessionmaker[Session]) -> None:
    def override_get_db() -> Iterator[Session]:
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS


def _uninstall() -> None:
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture(scope="module")
def admin_token(read_database: sessionmaker[Session]) -> str:
    _, token = create_test_session(read_database)
    return token


@pytest.fixture
def clients(
    read_database: sessionmaker[Session],
    admin_token: str,
) -> Iterator[tuple[TestClient, TestClient]]:
    """(anonymous client, admin client) against the seeded schema."""
    _install(read_database)
    try:
        with TestClient(app) as anonymous, TestClient(
            app,
            cookies={TEST_SETTINGS.session_cookie_name: admin_token},
        ) as admin:
            yield anonymous, admin
    finally:
        _uninstall()


# --- Every admin route with real records -------------------------------------


@pytest.mark.parametrize("path", sorted(ROUTES))
def test_admin_route_serves_the_admin_contract(clients, path) -> None:
    _, admin = clients

    response = admin.get(admin_path(path))

    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    items = body if isinstance(body, list) else [body]
    assert items, path
    for item in items:
        assert set(item) == ADMIN_SCHEMA_FIELDS[ROUTES[path]], path


# Public routes that only reach records of the draft version, with a
# route for a record that does not exist. Since Phase 3.3E.9.4 the public
# API answers both identically (404).
HIDDEN_PUBLIC_ROUTES = {
    f"{VERSIONS}/{DRAFT_VERSION_ID}": f"{VERSIONS}/999",
    f"{VERSIONS}/{DRAFT_VERSION_ID}/shells": f"{VERSIONS}/999/shells",
    f"{VERSIONS}/{DRAFT_VERSION_ID}/shells/{DRAFT_SHELL_ID}/planes":
        f"{VERSIONS}/999/shells/999/planes",
}
# The only current assignment of satellite 1 is in the draft version.
HIDDEN_CURRENT_ASSIGNMENT = "/api/satellites/1/assignments/current"

# Public routes that answer 200, including the twins of an operational
# version so the public version, shell and plane contracts stay covered.
PUBLIC_TWIN_ROUTES = sorted(
    (set(ROUTES) - set(HIDDEN_PUBLIC_ROUTES) - {HIDDEN_CURRENT_ASSIGNMENT})
    | {
        f"{VERSIONS}/{PUBLIC_VERSION_ID}",
        f"{VERSIONS}/{PUBLIC_VERSION_ID}/shells",
        f"{VERSIONS}/{PUBLIC_VERSION_ID}/shells/{PUBLIC_SHELL_ID}/planes",
    }
)


def _public_view(path: str, admin_payload):
    """What the public may see of an admin response (Phase 3.3E.9.4)."""
    if path == VERSIONS:
        admin_payload = [
            version for version in admin_payload
            if version["status"] != "draft"
        ]
    if path.endswith("/assignments"):
        admin_payload = [
            assignment for assignment in admin_payload
            if assignment["shell_id"] != DRAFT_SHELL_ID
        ]
    return without_admin_only_fields(admin_payload)


@pytest.mark.parametrize("path", PUBLIC_TWIN_ROUTES)
def test_public_twin_is_admin_minus_notes_and_drafts(clients, path) -> None:
    anonymous, admin = clients

    public = anonymous.get(path)
    private = admin.get(admin_path(path))

    assert public.status_code == private.status_code == 200
    assert public.json() == _public_view(path, private.json())
    # Every API response is no-store since Phase 3.3E.9.5.
    assert public.headers["cache-control"] == "no-store"


def test_public_twins_drop_exactly_the_draft_records(clients) -> None:
    anonymous, admin = clients

    public_versions = anonymous.get(VERSIONS).json()
    admin_versions = admin.get(admin_path(VERSIONS)).json()
    public_history = anonymous.get("/api/satellites/1/assignments").json()
    admin_history = admin.get(
        admin_path("/api/satellites/1/assignments")
    ).json()

    assert len(admin_versions) - len(public_versions) == 1
    assert sorted(v["status"] for v in public_versions) == sorted(
        set(STATUSES) - {"draft"}
    )
    assert [a["shell_id"] for a in admin_history] == [
        PUBLIC_SHELL_ID,
        DRAFT_SHELL_ID,
    ]
    assert [a["shell_id"] for a in public_history] == [PUBLIC_SHELL_ID]


@pytest.mark.parametrize("path", sorted(HIDDEN_PUBLIC_ROUTES))
def test_hidden_draft_routes_answer_like_missing_ones(clients, path) -> None:
    anonymous, admin = clients

    hidden = anonymous.get(path)
    missing = anonymous.get(HIDDEN_PUBLIC_ROUTES[path])

    assert hidden.status_code == missing.status_code == 404
    assert hidden.content == missing.content
    # The admin twin still serves the draft.
    assert admin.get(admin_path(path)).status_code == 200


def test_hidden_current_assignment_answers_like_no_current_one(clients) -> None:
    anonymous, admin = clients

    hidden = anonymous.get(HIDDEN_CURRENT_ASSIGNMENT)

    assert hidden.status_code == 404
    assert hidden.json() == {"detail": "Current assignment not found"}
    assert admin.get(
        admin_path(HIDDEN_CURRENT_ASSIGNMENT)
    ).json()["shell_id"] == DRAFT_SHELL_ID


# --- Internal notes are admin-only (Phase 3.3E.9.3) ---------------------------

# Routes whose records carry internal admin notes, with the seeded value.
NOTES_ROUTES = {
    VERSIONS: "Notes draft",
    f"{VERSIONS}/{DRAFT_VERSION_ID}": "Notes draft",
    f"{VERSIONS}/{DRAFT_VERSION_ID}/shells": "Shell notes draft",
    f"{VERSIONS}/{DRAFT_VERSION_ID}/shells/{DRAFT_SHELL_ID}/planes":
        "Plane notes draft",
    "/api/satellites/1/assignments": "Assignment notes",
    "/api/satellites/1/assignments/current": "Assignment notes",
}


def _keys_anywhere(payload) -> set[str]:
    if isinstance(payload, list):
        return set().union(*(_keys_anywhere(item) for item in payload))
    if isinstance(payload, dict):
        return set(payload).union(
            *(_keys_anywhere(value) for value in payload.values())
        )
    return set()


@pytest.mark.parametrize("path", sorted(set(ROUTES) | set(PUBLIC_TWIN_ROUTES)))
def test_no_public_response_contains_notes_at_any_depth(clients, path) -> None:
    anonymous, _ = clients

    response = anonymous.get(path)

    hidden = path in HIDDEN_PUBLIC_ROUTES or path == HIDDEN_CURRENT_ASSIGNMENT
    assert response.status_code == (404 if hidden else 200)
    assert "notes" not in _keys_anywhere(response.json())
    for status in STATUSES:
        assert f"otes {status}" not in response.text


@pytest.mark.parametrize("path", sorted(NOTES_ROUTES))
def test_admin_responses_keep_the_internal_notes(clients, path) -> None:
    _, admin = clients

    body = admin.get(admin_path(path)).json()
    items = body if isinstance(body, list) else [body]

    assert all("notes" in item for item in items)
    assert NOTES_ROUTES[path] in {item["notes"] for item in items}


def test_public_descriptions_and_source_url_stay_public(clients) -> None:
    anonymous, _ = clients

    generation = anonymous.get("/api/satellite-generations/1").json()
    organization = anonymous.get("/api/organizations/1").json()
    source = anonymous.get("/api/sources/1").json()
    listed_sources = anonymous.get("/api/sources").json()

    assert generation["description"] == "Generation description"
    assert organization["description"] == "Organization description"
    assert source["description"] == "Source description"
    assert source["url"] == "https://example.com/source"
    assert listed_sources[0]["url"] == "https://example.com/source"
    assert anonymous.get(f"/api/constellations/{SLUG}").json()[
        "description"
    ] == "Description"


def test_admin_can_still_edit_and_read_internal_notes(
    manage_database: sessionmaker[Session],
) -> None:
    _, token = create_test_session(manage_database)

    with TestClient(app, headers=auth_headers(token)) as admin:
        created = admin.post(
            VERSIONS,
            json={"name": "Notes", "notes": "Internal plan"},
        )
        version_id = created.json()["id"]
        assert created.json()["notes"] == "Internal plan"

        updated = admin.patch(
            f"{VERSIONS}/{version_id}",
            json={"notes": "Revised internal plan"},
        )
        assert updated.status_code == 200
        assert updated.json()["notes"] == "Revised internal plan"

        shell = admin.post(
            f"{VERSIONS}/{version_id}/shells",
            json={"name": "Shell", "notes": "Shell internal"},
        ).json()
        plane = admin.post(
            f"{VERSIONS}/{version_id}/shells/{shell['id']}/planes",
            json={"plane_number": 1, "notes": "Plane internal"},
        ).json()
        assert shell["notes"] == "Shell internal"
        assert plane["notes"] == "Plane internal"

        read = admin.get(admin_path(f"{VERSIONS}/{version_id}")).json()
        shells = admin.get(admin_path(f"{VERSIONS}/{version_id}/shells")).json()
        planes = admin.get(
            admin_path(f"{VERSIONS}/{version_id}/shells/{shell['id']}/planes")
        ).json()
        assert read["notes"] == "Revised internal plan"
        assert shells[0]["notes"] == "Shell internal"
        assert planes[0]["notes"] == "Plane internal"

    with TestClient(app) as anonymous:
        # A new version is a draft and therefore not public at all.
        draft = anonymous.get(f"{VERSIONS}/{version_id}")
        draft_shells = anonymous.get(f"{VERSIONS}/{version_id}/shells")
        assert draft.status_code == draft_shells.status_code == 404
        assert "Revised internal plan" not in draft.text
        assert "Shell internal" not in draft_shells.text

    with TestClient(app, headers=auth_headers(token)) as admin:
        announced = admin.patch(
            f"{VERSIONS}/{version_id}/status",
            json={"status": "announced"},
        )
        assert announced.status_code == 200, announced.text
        assert admin.get(
            admin_path(f"{VERSIONS}/{version_id}")
        ).json()["notes"] == "Revised internal plan"

    with TestClient(app) as anonymous:
        # Once public, the version is readable, still without its notes.
        public = anonymous.get(f"{VERSIONS}/{version_id}")
        public_shells = anonymous.get(f"{VERSIONS}/{version_id}/shells")
        public_planes = anonymous.get(
            f"{VERSIONS}/{version_id}/shells/{shell['id']}/planes"
        )
        assert public.status_code == 200
        assert public_shells.status_code == public_planes.status_code == 200
        assert "notes" not in public.json()
        assert "Revised internal plan" not in public.text
        assert "Shell internal" not in public_shells.text
        assert "Plane internal" not in public_planes.text


@pytest.mark.parametrize("path", sorted(ROUTES))
def test_anonymous_gets_401_on_every_admin_route(clients, path) -> None:
    anonymous, _ = clients

    response = anonymous.get(admin_path(path))

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}
    assert response.headers["cache-control"] == "no-store"


def test_admin_reads_all_five_statuses_with_shells_planes_assignments(
    clients,
) -> None:
    _, admin = clients

    versions = admin.get(admin_path(VERSIONS)).json()
    assert sorted(v["status"] for v in versions) == sorted(STATUSES)

    for index, status in enumerate(STATUSES):
        version_id = DRAFT_VERSION_ID + index
        shell_id = DRAFT_SHELL_ID + index
        detail = admin.get(admin_path(f"{VERSIONS}/{version_id}"))
        shells = admin.get(admin_path(f"{VERSIONS}/{version_id}/shells"))
        planes = admin.get(
            admin_path(f"{VERSIONS}/{version_id}/shells/{shell_id}/planes")
        )
        assert detail.json()["status"] == status
        assert [s["id"] for s in shells.json()] == [shell_id]
        assert [p["shell_id"] for p in planes.json()] == [shell_id]

    current = admin.get(admin_path("/api/satellites/1/assignments/current"))
    assert current.json()["shell_id"] == DRAFT_SHELL_ID


def test_admin_read_404s_match_the_public_ones(clients) -> None:
    anonymous, admin = clients
    for path in (
        "/api/constellations/missing",
        f"{VERSIONS}/999",
        f"{VERSIONS}/999/shells",
        f"{VERSIONS}/{DRAFT_VERSION_ID}/shells/999/planes",
        "/api/satellite-generations/999",
        "/api/satellite-generations?constellation_id=999",
        "/api/satellites/999",
        "/api/satellites/999/assignments",
        "/api/organizations/999",
        "/api/sources/999",
    ):
        public = anonymous.get(path)
        private = admin.get(admin_path(path))
        assert private.status_code == public.status_code == 404, path
        assert private.json() == public.json(), path


# --- Managing a version through all five statuses ----------------------------


@pytest.fixture
def manage_database() -> Iterator[sessionmaker[Session]]:
    schema_name, factory, admin_engine, schema_engine = _schema("admin_manage")
    try:
        with factory() as db:
            category = ConstellationCategory(id=1, name="Manage", slug="manage")
            db.add_all([
                category,
                Constellation(id=1, name="Manage", slug=SLUG, category=category),
            ])
            db.commit()
        _install(factory)
        yield factory
    finally:
        _uninstall()
        _drop(schema_name, admin_engine, schema_engine)


def test_admin_manages_and_reads_a_version_through_every_status(
    manage_database: sessionmaker[Session],
) -> None:
    _, token = create_test_session(manage_database)

    with TestClient(app, headers=auth_headers(token)) as admin:
        created = admin.post(VERSIONS, json={"name": "Lifecycle"})
        assert created.status_code == 201
        version_id = created.json()["id"]
        assert created.json()["status"] == "draft"

        shell = admin.post(
            f"{VERSIONS}/{version_id}/shells",
            json={"name": "Lifecycle shell"},
        )
        assert shell.status_code == 201
        shell_id = shell.json()["id"]
        plane = admin.post(
            f"{VERSIONS}/{version_id}/shells/{shell_id}/planes",
            json={"plane_number": 1},
        )
        assert plane.status_code == 201

        for status in ("draft", "announced", "planned", "operational",
                       "superseded"):
            if status != "draft":
                changed = admin.patch(
                    f"{VERSIONS}/{version_id}/status",
                    json={"status": status},
                )
                assert changed.status_code == 200, changed.text
                assert changed.json()["status"] == status

            listed = admin.get(admin_path(VERSIONS))
            detail = admin.get(admin_path(f"{VERSIONS}/{version_id}"))
            shells = admin.get(admin_path(f"{VERSIONS}/{version_id}/shells"))
            planes = admin.get(
                admin_path(f"{VERSIONS}/{version_id}/shells/{shell_id}/planes")
            )
            assert [v["status"] for v in listed.json()] == [status]
            assert detail.json()["status"] == status
            assert [s["id"] for s in shells.json()] == [shell_id]
            assert [p["plane_number"] for p in planes.json()] == [1]

        # Existing business rules are unchanged: only drafts are editable
        # and superseded is final.
        locked = admin.patch(
            f"{VERSIONS}/{version_id}",
            json={"notes": "too late"},
        )
        assert locked.status_code == 409
        final = admin.patch(
            f"{VERSIONS}/{version_id}/status",
            json={"status": "operational"},
        )
        assert final.status_code == 409
