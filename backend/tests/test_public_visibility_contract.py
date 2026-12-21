"""Public visibility contract (phase 3.3E.9.1).

Established publication policy for architecture versions:

* ``draft``: admins only.
* ``announced``, ``planned``, ``operational``, ``superseded``: public.

Shells and planes follow the visibility of their parent architecture
version. Satellite assignments that reference a shell inside a draft
version are not public. A hidden draft record must be indistinguishable
from a record that does not exist (same 404 status and body).

The policy is enforced since phase 3.3E.9.4 (app.visibility, applied
in SQL by app.read_queries). The tests that described the future
contract in 3.3E.9.1 were ``xfail(strict=True)``; they are now ordinary
tests.

The fixtures run against PostgreSQL (a throw-away schema per module),
because satellite assignments rely on a GiST exclusion constraint and a
composite foreign key that the SQLite test database does not create.

This module also pins the fields of every public response schema, so an
unintended extension of a public response becomes visible.

Since phase 3.3E.9.2 admins read through the separate /api/admin
endpoints; the admin tests below use those routes.
"""

from collections.abc import Iterator
from datetime import datetime, timezone
import typing
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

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
from app.models.satellite import Satellite, SatelliteAssignment
from app.auth.authorization import ADMIN_READ_PREFIX
from app.schemas.constellation import (
    ArchitectureVersionPublicResponse,
    ConstellationCategoryPublicResponse,
    ConstellationPublicResponse,
    OrbitalPlanePublicResponse,
    OrbitalShellPublicResponse,
)
from app.schemas.organization import OrganizationPublicResponse
from app.schemas.satellite import (
    SatellitePublicPageResponse,
    SatellitePublicResponse,
)
from app.schemas.satellite_assignment import SatelliteAssignmentPublicResponse
from app.schemas.satellite_generation import (
    SatelliteGenerationPublicResponse,
    SatelliteGenerationPublicSummary,
)
from app.schemas.source import SourcePublicResponse
from app.schemas.stats import StatsPublicResponse
from auth_support import TEST_SETTINGS, create_test_session


SLUG = "visibility-contract"
BASE = f"/api/constellations/{SLUG}/architecture-versions"

PUBLIC_STATUSES = ("announced", "planned", "operational", "superseded")
ALL_STATUSES = ("draft", *PUBLIC_STATUSES)

# Recognisable fixture IDs per status: version 10x, shell 20x, plane 30x,
# satellite 40x (one current assignment each).
VERSION_IDS = {status: 101 + index for index, status in enumerate(ALL_STATUSES)}
SHELL_IDS = {status: 201 + index for index, status in enumerate(ALL_STATUSES)}
PLANE_IDS = {status: 301 + index for index, status in enumerate(ALL_STATUSES)}
SATELLITE_IDS = {
    status: 401 + index for index, status in enumerate(ALL_STATUSES)
}

# A satellite with a past assignment in a public (operational) version
# and a current assignment in the draft version.
MIXED_SATELLITE_ID = 410

# A satellite whose current assignment is public (operational), with a
# history of draft -> planned (public) -> draft -> operational.
CURRENT_PUBLIC_HISTORY_SATELLITE_ID = 411

# A satellite without a current assignment: a historical public
# (superseded) assignment followed by a historical draft assignment.
HISTORICAL_ONLY_SATELLITE_ID = 412

MISSING_ID = 999_999

ASSIGNMENT_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
MIXED_SWITCH = datetime(2024, 1, 1, tzinfo=timezone.utc)
HISTORY_STEPS = (
    datetime(2020, 1, 1, tzinfo=timezone.utc),
    datetime(2021, 1, 1, tzinfo=timezone.utc),
    datetime(2022, 1, 1, tzinfo=timezone.utc),
    datetime(2023, 1, 1, tzinfo=timezone.utc),
)

DRAFT_SHELL_IDS = {SHELL_IDS["draft"]}
DRAFT_PLANE_IDS = {PLANE_IDS["draft"]}
DRAFT_VERSION_IDS = {VERSION_IDS["draft"]}


def version_name(status: str) -> str:
    return f"Contract version {status}"


def shell_name(status: str) -> str:
    return f"Contract shell {status}"


def assignment_notes(status: str) -> str:
    return f"Contract assignment {status}"


# --- Fixtures ----------------------------------------------------------------


def _seed(db: Session) -> None:
    category = ConstellationCategory(
        id=1,
        name="Contract category",
        slug="contract-category",
    )
    constellation = Constellation(
        id=1,
        name="Visibility contract",
        slug=SLUG,
        category=category,
    )
    db.add_all([category, constellation])

    shells: dict[str, OrbitalShell] = {}
    planes: dict[str, OrbitalPlane] = {}
    for status in ALL_STATUSES:
        version = ArchitectureVersion(
            id=VERSION_IDS[status],
            constellation=constellation,
            name=version_name(status),
            status=status,
            valid_from=None,
            valid_until=None,
            notes=f"Contract notes {status}",
        )
        shell = OrbitalShell(
            id=SHELL_IDS[status],
            architecture_version=version,
            name=shell_name(status),
            notes=f"Contract shell notes {status}",
        )
        plane = OrbitalPlane(
            id=PLANE_IDS[status],
            shell=shell,
            plane_number=1,
            notes=f"Contract plane notes {status}",
        )
        satellite = Satellite(
            id=SATELLITE_IDS[status],
            name=f"Contract satellite {status}",
        )
        assignment = SatelliteAssignment(
            satellite=satellite,
            shell=shell,
            plane=plane,
            status="active",
            valid_from=ASSIGNMENT_START,
            valid_until=None,
            notes=assignment_notes(status),
            certainty="confirmed",
            source_id=None,
            assignment_method="manual",
        )
        db.add_all([version, shell, plane, satellite, assignment])
        shells[status] = shell
        planes[status] = plane

    mixed = Satellite(id=MIXED_SATELLITE_ID, name="Contract satellite mixed")
    db.add_all([
        mixed,
        SatelliteAssignment(
            satellite=mixed,
            shell=shells["operational"],
            plane=planes["operational"],
            status="historical",
            valid_from=ASSIGNMENT_START,
            valid_until=MIXED_SWITCH,
            notes="Contract mixed public",
            certainty="confirmed",
            assignment_method="manual",
        ),
        SatelliteAssignment(
            satellite=mixed,
            shell=shells["draft"],
            plane=planes["draft"],
            status="active",
            valid_from=MIXED_SWITCH,
            valid_until=None,
            notes="Contract mixed draft",
            certainty="confirmed",
            assignment_method="manual",
        ),
    ])

    def assignment(satellite, status, valid_from, valid_until, notes):
        return SatelliteAssignment(
            satellite=satellite,
            shell=shells[status],
            plane=planes[status],
            status="historical" if valid_until else "active",
            valid_from=valid_from,
            valid_until=valid_until,
            notes=notes,
            certainty="confirmed",
            assignment_method="manual",
        )

    current_public = Satellite(
        id=CURRENT_PUBLIC_HISTORY_SATELLITE_ID,
        name="Contract satellite current public",
    )
    historical_only = Satellite(
        id=HISTORICAL_ONLY_SATELLITE_ID,
        name="Contract satellite historical only",
    )
    first, second, third, fourth = HISTORY_STEPS
    db.add_all([
        current_public,
        assignment(current_public, "draft", first, second,
                   "Contract history draft 1"),
        assignment(current_public, "planned", second, third,
                   "Contract history planned"),
        assignment(current_public, "draft", third, fourth,
                   "Contract history draft 2"),
        assignment(current_public, "operational", fourth, None,
                   "Contract history operational"),
        historical_only,
        assignment(historical_only, "superseded", first, second,
                   "Contract historical superseded"),
        assignment(historical_only, "draft", second, third,
                   "Contract historical draft"),
    ])
    db.commit()


@pytest.fixture(scope="module")
def contract_database() -> Iterator[sessionmaker[Session]]:
    """A seeded PostgreSQL schema shared by the (read-only) tests here."""
    schema_name = f"visibility_contract_{uuid4().hex}"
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
            connection.execute(
                text(f'DROP SCHEMA "{schema_name}" CASCADE')
            )
        admin_engine.dispose()


@pytest.fixture(scope="module")
def admin_session_token(contract_database: sessionmaker[Session]) -> str:
    _, token = create_test_session(contract_database)
    return token


@pytest.fixture
def contract_app(contract_database: sessionmaker[Session]) -> Iterator[None]:
    def override_get_db() -> Iterator[Session]:
        with contract_database() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    yield
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def anonymous(contract_app: None) -> Iterator[TestClient]:
    """No session cookie, no CSRF header: a public visitor."""
    with TestClient(app) as client:
        yield client


class _AdminReadClient:
    """Sends GET requests to the /api/admin twin of a public API path."""

    def __init__(self, client: TestClient) -> None:
        self._client = client

    def get(self, path: str, **kwargs):
        assert path.startswith("/api/"), path
        if not path.startswith("/api/auth/"):
            path = ADMIN_READ_PREFIX + path.removeprefix("/api")
        return self._client.get(path, **kwargs)


@pytest.fixture
def admin(contract_app: None, admin_session_token: str) -> Iterator[_AdminReadClient]:
    """A signed-in admin reading through the /api/admin endpoints."""
    with TestClient(
        app,
        cookies={TEST_SETTINGS.session_cookie_name: admin_session_token},
    ) as client:
        yield _AdminReadClient(client)


@pytest.fixture
def anonymous_admin_reads(contract_app: None) -> Iterator[_AdminReadClient]:
    """A public visitor trying the /api/admin endpoints."""
    with TestClient(app) as client:
        yield _AdminReadClient(client)


def _version_url(status: str) -> str:
    return f"{BASE}/{VERSION_IDS[status]}"


def _shells_url(status: str) -> str:
    return f"{_version_url(status)}/shells"


def _planes_url(status: str) -> str:
    return f"{_shells_url(status)}/{SHELL_IDS[status]}/planes"


def _assignments_url(satellite_id: int) -> str:
    return f"/api/satellites/{satellite_id}/assignments"


def _version_names(client: TestClient) -> set[str]:
    response = client.get(BASE)
    assert response.status_code == 200
    return {version["name"] for version in response.json()}


def _same_response(hidden, missing) -> None:
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json() == missing.json()


# --- Fixture sanity ----------------------------------------------------------


def test_fixture_contains_every_status_once(
    contract_database: sessionmaker[Session],
) -> None:
    with contract_database() as db:
        statuses = sorted(
            db.scalars(
                text("SELECT status FROM architecture_versions")
            ).all()
        )
    assert statuses == sorted(ALL_STATUSES)


# --- Anonymous: public statuses stay public --------------------


@pytest.mark.parametrize("status", PUBLIC_STATUSES)
def test_anonymous_collection_lists_public_version(anonymous, status) -> None:
    assert version_name(status) in _version_names(anonymous)


@pytest.mark.parametrize("status", PUBLIC_STATUSES)
def test_anonymous_can_read_public_version_detail(anonymous, status) -> None:
    response = anonymous.get(_version_url(status))

    assert response.status_code == 200
    assert response.json()["name"] == version_name(status)
    assert response.json()["status"] == status


@pytest.mark.parametrize("status", PUBLIC_STATUSES)
def test_anonymous_can_read_shells_of_public_version(anonymous, status) -> None:
    response = anonymous.get(_shells_url(status))

    assert response.status_code == 200
    assert [shell["id"] for shell in response.json()] == [SHELL_IDS[status]]


@pytest.mark.parametrize("status", PUBLIC_STATUSES)
def test_anonymous_can_read_planes_of_public_version(anonymous, status) -> None:
    response = anonymous.get(_planes_url(status))

    assert response.status_code == 200
    assert [plane["id"] for plane in response.json()] == [PLANE_IDS[status]]


@pytest.mark.parametrize("status", PUBLIC_STATUSES)
def test_anonymous_can_read_assignments_in_public_version(
    anonymous,
    status,
) -> None:
    response = anonymous.get(_assignments_url(SATELLITE_IDS[status]))

    assert response.status_code == 200
    assert [a["shell_id"] for a in response.json()] == [SHELL_IDS[status]]


@pytest.mark.parametrize("status", PUBLIC_STATUSES)
def test_anonymous_can_read_current_assignment_in_public_version(
    anonymous,
    status,
) -> None:
    response = anonymous.get(
        f"{_assignments_url(SATELLITE_IDS[status])}/current"
    )

    assert response.status_code == 200
    assert response.json()["shell_id"] == SHELL_IDS[status]
    assert response.json()["satellite_id"] == SATELLITE_IDS[status]
    # Internal admin notes are not public (Phase 3.3E.9.3).
    assert "notes" not in response.json()


def test_anonymous_sees_public_part_of_mixed_assignment_history(
    anonymous,
) -> None:
    response = anonymous.get(_assignments_url(MIXED_SATELLITE_ID))

    assert response.status_code == 200
    assert SHELL_IDS["operational"] in {
        a["shell_id"] for a in response.json()
    }


# --- Anonymous: draft is hidden ----------------------------------------------


def test_anonymous_collection_excludes_draft_version(anonymous) -> None:
    assert _version_names(anonymous) == {
        version_name(status) for status in PUBLIC_STATUSES
    }


def test_anonymous_draft_version_detail_is_indistinguishable_from_missing(
    anonymous,
) -> None:
    _same_response(
        anonymous.get(_version_url("draft")),
        anonymous.get(f"{BASE}/{MISSING_ID}"),
    )


def test_anonymous_draft_shells_are_indistinguishable_from_missing(
    anonymous,
) -> None:
    _same_response(
        anonymous.get(_shells_url("draft")),
        anonymous.get(f"{BASE}/{MISSING_ID}/shells"),
    )


def test_anonymous_draft_planes_are_indistinguishable_from_missing(
    anonymous,
) -> None:
    _same_response(
        anonymous.get(_planes_url("draft")),
        anonymous.get(
            f"{BASE}/{MISSING_ID}/shells/{SHELL_IDS['draft']}/planes"
        ),
    )


def test_anonymous_draft_shell_planes_via_draft_version_and_missing_shell_match(
    anonymous,
) -> None:
    # A missing shell under the hidden version must look the same as the
    # existing draft shell: neither may confirm the version exists.
    _same_response(
        anonymous.get(_planes_url("draft")),
        anonymous.get(f"{_shells_url('draft')}/{MISSING_ID}/planes"),
    )


def test_anonymous_assignments_exclude_draft_shell(anonymous) -> None:
    response = anonymous.get(_assignments_url(SATELLITE_IDS["draft"]))

    assert response.status_code == 200
    assert response.json() == []


def test_anonymous_current_assignment_in_draft_is_indistinguishable_from_none(
    anonymous,
) -> None:
    # The only current assignment is in the draft version: the response
    # must equal the existing 404 for "no current assignment".
    hidden = anonymous.get(
        f"{_assignments_url(SATELLITE_IDS['draft'])}/current"
    )

    assert hidden.status_code == 404
    assert hidden.json() == {"detail": "Current assignment not found"}


def test_anonymous_mixed_history_hides_draft_assignment(anonymous) -> None:
    response = anonymous.get(_assignments_url(MIXED_SATELLITE_ID))

    assert response.status_code == 200
    assert [a["shell_id"] for a in response.json()] == [
        SHELL_IDS["operational"]
    ]


def test_anonymous_mixed_current_assignment_in_draft_is_hidden(
    anonymous,
) -> None:
    response = anonymous.get(
        f"{_assignments_url(MIXED_SATELLITE_ID)}/current"
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Current assignment not found"}


def test_invalid_session_cookie_is_treated_as_anonymous(
    contract_app: None,
) -> None:
    with TestClient(
        app,
        cookies={TEST_SETTINGS.session_cookie_name: "not-a-valid-token"},
    ) as client:
        response = client.get(_version_url("draft"))

    assert response.status_code == 404


# --- All five statuses (phase 3.3E.9.4) --------------------------------------


@pytest.mark.parametrize("status", ALL_STATUSES)
def test_status_decides_public_visibility_of_version_shells_and_planes(
    anonymous,
    status,
) -> None:
    public = status in PUBLIC_STATUSES
    listed = version_name(status) in _version_names(anonymous)
    detail = anonymous.get(_version_url(status))
    shells = anonymous.get(_shells_url(status))
    planes = anonymous.get(_planes_url(status))

    assert listed is public
    assert detail.status_code == (200 if public else 404)
    assert shells.status_code == (200 if public else 404)
    assert planes.status_code == (200 if public else 404)


@pytest.mark.parametrize("status", ALL_STATUSES)
def test_status_decides_public_visibility_of_assignments(
    anonymous,
    status,
) -> None:
    public = status in PUBLIC_STATUSES
    history = anonymous.get(_assignments_url(SATELLITE_IDS[status]))
    current = anonymous.get(
        f"{_assignments_url(SATELLITE_IDS[status])}/current"
    )

    assert history.status_code == 200
    assert [a["shell_id"] for a in history.json()] == (
        [SHELL_IDS[status]] if public else []
    )
    assert current.status_code == (200 if public else 404)


# --- Identical 404s for hidden and missing records ---------------------------


def _same_not_found(hidden, missing) -> None:
    """Status, body and body-describing headers are byte-identical."""
    assert hidden.status_code == missing.status_code == 404
    assert hidden.content == missing.content
    for header in ("content-type", "content-length"):
        assert hidden.headers.get(header) == missing.headers.get(header)


@pytest.mark.parametrize(
    ("hidden_path", "missing_path"),
    [
        pytest.param(
            _version_url("draft"),
            f"{BASE}/{MISSING_ID}",
            id="version-detail",
        ),
        pytest.param(
            _shells_url("draft"),
            f"{BASE}/{MISSING_ID}/shells",
            id="shells",
        ),
        pytest.param(
            _planes_url("draft"),
            f"{BASE}/{MISSING_ID}/shells/{MISSING_ID}/planes",
            id="planes-missing-version-and-shell",
        ),
        pytest.param(
            _planes_url("draft"),
            f"{_shells_url('operational')}/{MISSING_ID}/planes",
            id="planes-missing-shell-in-public-version",
        ),
        pytest.param(
            # The draft shell addressed through a public version.
            f"{_shells_url('operational')}/{SHELL_IDS['draft']}/planes",
            f"{_shells_url('operational')}/{MISSING_ID}/planes",
            id="draft-shell-under-public-version",
        ),
        pytest.param(
            f"{_assignments_url(SATELLITE_IDS['draft'])}/current",
            f"{_assignments_url(HISTORICAL_ONLY_SATELLITE_ID)}/current",
            id="current-assignment-draft-vs-none",
        ),
    ],
)
def test_hidden_records_are_indistinguishable_from_missing(
    anonymous,
    hidden_path,
    missing_path,
) -> None:
    _same_not_found(anonymous.get(hidden_path), anonymous.get(missing_path))


def test_hidden_version_404_carries_no_draft_information(anonymous) -> None:
    for path in (
        _version_url("draft"),
        _shells_url("draft"),
        _planes_url("draft"),
    ):
        body = anonymous.get(path).text.lower()
        assert "draft" not in body, path
        assert "status" not in body, path
        assert "admin" not in body, path


# --- Assignment edge cases (phase 3.3E.9.4) ----------------------------------


def _public_history(anonymous, satellite_id: int) -> list[str]:
    response = anonymous.get(_assignments_url(satellite_id))
    assert response.status_code == 200
    return [_status_of_shell(a["shell_id"]) for a in response.json()]


def _admin_history(admin, satellite_id: int) -> list[str]:
    response = admin.get(_assignments_url(satellite_id))
    assert response.status_code == 200
    return [_status_of_shell(a["shell_id"]) for a in response.json()]


def _status_of_shell(shell_id: int) -> str:
    (status,) = [s for s, sid in SHELL_IDS.items() if sid == shell_id]
    return status


def test_edge_1_only_draft_assignment(anonymous, admin) -> None:
    satellite_id = SATELLITE_IDS["draft"]

    assert _public_history(anonymous, satellite_id) == []
    assert anonymous.get(
        f"{_assignments_url(satellite_id)}/current"
    ).status_code == 404
    # The satellite itself stays public.
    assert anonymous.get(f"/api/satellites/{satellite_id}").status_code == 200
    assert _admin_history(admin, satellite_id) == ["draft"]


def test_edge_2_public_assignment(anonymous) -> None:
    satellite_id = SATELLITE_IDS["operational"]

    assert _public_history(anonymous, satellite_id) == ["operational"]
    current = anonymous.get(f"{_assignments_url(satellite_id)}/current")
    assert current.status_code == 200
    assert current.json()["shell_id"] == SHELL_IDS["operational"]


def test_edge_3_public_and_draft_assignment(anonymous, admin) -> None:
    assert _public_history(anonymous, MIXED_SATELLITE_ID) == ["operational"]
    assert _admin_history(admin, MIXED_SATELLITE_ID) == [
        "operational",
        "draft",
    ]
    assert anonymous.get(
        f"/api/satellites/{MIXED_SATELLITE_ID}"
    ).status_code == 200


def test_edge_4_historical_public_and_draft_assignments(
    anonymous,
    admin,
) -> None:
    satellite_id = HISTORICAL_ONLY_SATELLITE_ID

    assert _public_history(anonymous, satellite_id) == ["superseded"]
    assert _admin_history(admin, satellite_id) == ["superseded", "draft"]
    # Neither scope has a current assignment here.
    for client in (anonymous, admin):
        current = client.get(f"{_assignments_url(satellite_id)}/current")
        assert current.status_code == 404
        assert current.json() == {"detail": "Current assignment not found"}


def test_edge_5_current_assignment_in_draft(anonymous, admin) -> None:
    public_current = anonymous.get(
        f"{_assignments_url(MIXED_SATELLITE_ID)}/current"
    )
    admin_current = admin.get(
        f"{_assignments_url(MIXED_SATELLITE_ID)}/current"
    )

    assert public_current.status_code == 404
    assert public_current.json() == {"detail": "Current assignment not found"}
    assert admin_current.status_code == 200
    assert admin_current.json()["shell_id"] == SHELL_IDS["draft"]
    # The earlier public assignment is still in the public history.
    assert _public_history(anonymous, MIXED_SATELLITE_ID) == ["operational"]


def test_edge_6_current_public_with_draft_history(anonymous, admin) -> None:
    satellite_id = CURRENT_PUBLIC_HISTORY_SATELLITE_ID

    assert _public_history(anonymous, satellite_id) == [
        "planned",
        "operational",
    ]
    assert _admin_history(admin, satellite_id) == [
        "draft",
        "planned",
        "draft",
        "operational",
    ]
    current = anonymous.get(f"{_assignments_url(satellite_id)}/current")
    assert current.status_code == 200
    assert current.json()["shell_id"] == SHELL_IDS["operational"]
    assert current.json() == {
        key: value
        for key, value in admin.get(
            f"{_assignments_url(satellite_id)}/current"
        ).json().items()
        if key != "notes"
    }


def test_public_history_is_the_ordered_public_subset_of_admin_history(
    anonymous,
    admin,
) -> None:
    for satellite_id in (
        *SATELLITE_IDS.values(),
        MIXED_SATELLITE_ID,
        CURRENT_PUBLIC_HISTORY_SATELLITE_ID,
        HISTORICAL_ONLY_SATELLITE_ID,
    ):
        public = anonymous.get(_assignments_url(satellite_id)).json()
        full = admin.get(_assignments_url(satellite_id)).json()
        expected = [
            {key: value for key, value in item.items() if key != "notes"}
            for item in full
            if item["shell_id"] not in DRAFT_SHELL_IDS
        ]
        assert public == expected, satellite_id


def test_filtering_assignments_never_hides_a_satellite(anonymous, admin) -> None:
    public_ids = {
        s["id"] for s in anonymous.get("/api/satellites").json()["items"]
    }
    admin_ids = {
        s["id"] for s in admin.get("/api/satellites").json()["items"]
    }

    assert public_ids == admin_ids
    assert {
        SATELLITE_IDS["draft"],
        MIXED_SATELLITE_ID,
        CURRENT_PUBLIC_HISTORY_SATELLITE_ID,
        HISTORICAL_ONLY_SATELLITE_ID,
    } <= public_ids


# --- No draft data anywhere in a public response -----------------------------

DRAFT_TEXT = (
    version_name("draft"),
    shell_name("draft"),
    "Contract notes draft",
    "Contract shell notes draft",
    "Contract plane notes draft",
    assignment_notes("draft"),
    "Contract mixed draft",
    "Contract history draft",
    "Contract historical draft",
)

DRAFT_REFERENCES = {
    "architecture_version_id": DRAFT_VERSION_IDS,
    "shell_id": DRAFT_SHELL_IDS,
    "plane_id": DRAFT_PLANE_IDS,
}


def _public_urls(anonymous) -> list[str]:
    urls = [
        "/api/constellations",
        f"/api/constellations/{SLUG}",
        BASE,
        "/api/satellites",
        "/api/satellite-generations",
        "/api/organizations",
        "/api/sources",
    ]
    for status in ALL_STATUSES:
        urls += [
            _version_url(status),
            _shells_url(status),
            _planes_url(status),
        ]
    satellites = anonymous.get("/api/satellites").json()
    assert satellites["next_cursor"] is None  # the fixture fits one page
    for satellite in satellites["items"]:
        urls += [
            f"/api/satellites/{satellite['id']}",
            _assignments_url(satellite["id"]),
            f"{_assignments_url(satellite['id'])}/current",
        ]
    return urls


def _draft_references(payload, path: str = "$") -> list[str]:
    found = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            if value in DRAFT_REFERENCES.get(key, ()):
                found.append(f"{path}.{key}={value}")
            found += _draft_references(value, f"{path}.{key}")
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            found += _draft_references(item, f"{path}[{index}]")
    return found


def test_no_public_response_contains_draft_data_at_any_depth(
    anonymous,
) -> None:
    urls = _public_urls(anonymous)
    assert len(urls) > 30

    for path in urls:
        response = anonymous.get(path)
        assert response.status_code in (200, 404), path
        for text_value in DRAFT_TEXT:
            assert text_value not in response.text, (path, text_value)
        if response.status_code == 200:
            assert _draft_references(response.json()) == [], path
            assert "notes" not in response.text, path

    # Version ids in collections are top-level ``id`` fields.
    version_ids = {v["id"] for v in anonymous.get(BASE).json()}
    assert version_ids.isdisjoint(DRAFT_VERSION_IDS)


def test_admin_sees_every_draft_record(admin) -> None:
    assert {v["id"] for v in admin.get(BASE).json()} == set(
        VERSION_IDS.values()
    )
    version = admin.get(_version_url("draft"))
    assert version.status_code == 200
    assert version.json()["notes"] == "Contract notes draft"
    assert [s["id"] for s in admin.get(_shells_url("draft")).json()] == [
        SHELL_IDS["draft"]
    ]
    assert [p["id"] for p in admin.get(_planes_url("draft")).json()] == [
        PLANE_IDS["draft"]
    ]


# --- Filtering happens in SQL, not after loading ------------------------------


def test_public_queries_filter_drafts_in_the_database(
    contract_database: sessionmaker[Session],
    anonymous,
) -> None:
    """The draft rows are excluded by the SQL itself.

    Every statement that reads versions or assignments for a public
    request carries the status allowlist in its WHERE clause, so draft
    rows are never loaded and then hidden afterwards.
    """
    engine = contract_database.kw["bind"]
    statements: list[str] = []

    def before(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", before)
    try:
        for path in (
            BASE,
            _version_url("draft"),
            _shells_url("draft"),
            _planes_url("draft"),
            _assignments_url(MIXED_SATELLITE_ID),
            f"{_assignments_url(MIXED_SATELLITE_ID)}/current",
            _assignments_url(CURRENT_PUBLIC_HISTORY_SATELLITE_ID),
        ):
            anonymous.get(path)
    finally:
        event.remove(engine, "before_cursor_execute", before)

    reads = [
        statement
        for statement in statements
        if "architecture_versions" in statement
        or "FROM satellite_assignments" in statement
    ]
    # One statement per request: versions, version, shells, planes
    # (shell JOIN version) and three assignment reads.
    assert len(reads) == 7
    for statement in reads:
        assert "architecture_versions.status IN" in statement, statement


# --- Missing records: baseline 404s ---------------------------


def test_missing_records_return_404(anonymous) -> None:
    assert anonymous.get(f"{BASE}/{MISSING_ID}").json() == {
        "detail": "Architecture version not found"
    }
    assert anonymous.get(f"{BASE}/{MISSING_ID}/shells").json() == {
        "detail": "Architecture version not found"
    }
    assert anonymous.get(
        f"{_shells_url('operational')}/{MISSING_ID}/planes"
    ).json() == {"detail": "Orbital shell not found"}


def test_no_public_shell_or_plane_detail_route_exists() -> None:
    """Shells and planes are only exposed as collections.

    If a public GET detail route for a shell or plane is added, it must
    get its own visibility contract tests here before this list changes.
    """
    detail_routes = sorted(
        route.path
        for route in app.routes
        if isinstance(route, APIRoute)
        and "GET" in route.methods
        and (
            route.path.endswith("/shells/{shell_id}")
            or route.path.endswith("/planes/{plane_id}")
        )
    )

    assert detail_routes == []


# --- Admin: drafts stay readable -------------------------------


def test_admin_collection_lists_all_statuses(admin) -> None:
    assert _version_names(admin) == {
        version_name(status) for status in ALL_STATUSES
    }


@pytest.mark.parametrize("status", ALL_STATUSES)
def test_admin_can_read_version_detail(admin, status) -> None:
    response = admin.get(_version_url(status))

    assert response.status_code == 200
    assert response.json()["status"] == status


@pytest.mark.parametrize("status", ALL_STATUSES)
def test_admin_can_read_shells_and_planes(admin, status) -> None:
    shells = admin.get(_shells_url(status))
    planes = admin.get(_planes_url(status))

    assert shells.status_code == 200
    assert [shell["name"] for shell in shells.json()] == [shell_name(status)]
    assert planes.status_code == 200
    assert [plane["id"] for plane in planes.json()] == [PLANE_IDS[status]]


def test_admin_can_read_draft_assignments(admin) -> None:
    history = admin.get(_assignments_url(SATELLITE_IDS["draft"]))
    current = admin.get(f"{_assignments_url(SATELLITE_IDS['draft'])}/current")
    mixed = admin.get(_assignments_url(MIXED_SATELLITE_ID))

    assert history.status_code == 200
    assert [a["shell_id"] for a in history.json()] == [SHELL_IDS["draft"]]
    assert current.status_code == 200
    assert current.json()["notes"] == assignment_notes("draft")
    assert [a["shell_id"] for a in mixed.json()] == [
        SHELL_IDS["operational"],
        SHELL_IDS["draft"],
    ]


@pytest.mark.parametrize("status", ALL_STATUSES)
def test_anonymous_cannot_use_admin_read_endpoints(
    anonymous_admin_reads,
    status,
) -> None:
    for path in (
        BASE,
        _version_url(status),
        _shells_url(status),
        _planes_url(status),
        _assignments_url(SATELLITE_IDS[status]),
        f"{_assignments_url(SATELLITE_IDS[status])}/current",
    ):
        response = anonymous_admin_reads.get(path)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Not authenticated"}, path


def test_admin_session_is_actually_recognised(admin) -> None:
    # Guards the admin tests above: they must run with a real session,
    # not silently as an anonymous visitor.
    response = admin.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"


# --- Public response allowlists --------------------------------

# Every field that is public today. Extending a public response must be
# a deliberate change to this table. Internal admin notes (``notes``) are
# not public since Phase 3.3E.9.3; descriptions and Source.url are.
PUBLIC_SCHEMA_FIELDS: dict[type[BaseModel], set[str]] = {
    ConstellationCategoryPublicResponse: {"id", "name", "slug"},
    ConstellationPublicResponse: {
        "id", "name", "slug", "operator", "description", "website",
        "category",
    },
    ArchitectureVersionPublicResponse: {
        "id", "name", "status", "valid_from", "valid_until",
    },
    OrbitalShellPublicResponse: {
        "id", "architecture_version_id", "name", "altitude_km",
        "inclination_deg", "eccentricity", "orbit_type", "plane_count",
        "satellites_per_plane", "planned_satellite_count",
        "raan_spacing_deg", "mean_anomaly_spacing_deg",
    },
    OrbitalPlanePublicResponse: {
        "id", "shell_id", "plane_number", "raan_deg", "inclination_deg",
        "argument_of_perigee_deg", "mean_anomaly_offset_deg",
        "planned_satellite_count",
    },
    SatellitePublicResponse: {
        "id", "norad_catalog_id", "name", "international_designator",
        "object_type", "launch_date", "decay_date", "generation_id",
        "generation",
    },
    # Keyset page envelope (Phase 3.3E.9.7.1); no total count.
    SatellitePublicPageResponse: {"items", "next_cursor"},
    SatelliteGenerationPublicSummary: {
        "id", "constellation_id", "name", "designation",
    },
    SatelliteGenerationPublicResponse: {
        "id", "constellation_id", "name", "designation", "manufacturer",
        "description", "valid_from", "valid_until", "source_id",
        "created_at", "satellite_count",
    },
    SatelliteAssignmentPublicResponse: {
        "id", "satellite_id", "shell_id", "plane_id", "status",
        "valid_from", "valid_until", "certainty", "source_id",
        "assignment_method", "created_at",
    },
    OrganizationPublicResponse: {
        "id", "name", "organization_type", "country_code", "website",
        "description",
    },
    SourcePublicResponse: {
        "id", "name", "source_type", "url", "description", "created_at",
    },
    # Dashboard counts (Phase 3.3E.9.6); no architecture version counts.
    StatsPublicResponse: {
        "constellations", "satellites", "organizations", "sources",
    },
}

# The response model of every public data GET route.
PUBLIC_ROUTE_MODELS: dict[str, type[BaseModel] | None] = {
    "/": None,
    "/api/health": None,
    "/api/constellation-categories": ConstellationCategoryPublicResponse,
    "/api/constellations": ConstellationPublicResponse,
    "/api/constellations/{slug}": ConstellationPublicResponse,
    "/api/constellations/{slug}/architecture-versions":
        ArchitectureVersionPublicResponse,
    "/api/constellations/{slug}/architecture-versions/{version_id}":
        ArchitectureVersionPublicResponse,
    "/api/constellations/{slug}/architecture-versions/{version_id}"
    "/shells": OrbitalShellPublicResponse,
    "/api/constellations/{slug}/architecture-versions/{version_id}"
    "/shells/{shell_id}/planes": OrbitalPlanePublicResponse,
    "/api/satellite-generations": SatelliteGenerationPublicResponse,
    "/api/satellite-generations/{generation_id}": SatelliteGenerationPublicResponse,
    "/api/satellites": SatellitePublicPageResponse,
    "/api/satellites/{satellite_id}": SatellitePublicResponse,
    "/api/satellites/{satellite_id}/assignments":
        SatelliteAssignmentPublicResponse,
    "/api/satellites/{satellite_id}/assignments/current":
        SatelliteAssignmentPublicResponse,
    "/api/organizations": OrganizationPublicResponse,
    "/api/organizations/{organization_id}": OrganizationPublicResponse,
    "/api/sources": SourcePublicResponse,
    "/api/sources/{source_id}": SourcePublicResponse,
    "/api/stats": StatsPublicResponse,
}

# Nested models embedded in public responses.
NESTED_PUBLIC_MODELS = {
    (ConstellationPublicResponse, "category"): ConstellationCategoryPublicResponse,
    (SatellitePublicResponse, "generation"): SatelliteGenerationPublicSummary,
    (SatellitePublicPageResponse, "items"): SatellitePublicResponse,
}


def _unwrap_model(annotation) -> type[BaseModel] | None:
    """Return the BaseModel inside list[...] / X | None, if any."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    for argument in typing.get_args(annotation):
        model = _unwrap_model(argument)
        if model is not None:
            return model
    return None


@pytest.mark.parametrize(
    "schema",
    list(PUBLIC_SCHEMA_FIELDS),
    ids=lambda schema: schema.__name__,
)
def test_public_schema_fields_are_pinned(schema) -> None:
    assert set(schema.model_fields) == PUBLIC_SCHEMA_FIELDS[schema]


def test_public_routes_use_pinned_response_models() -> None:
    public_routes = {
        route.path: _unwrap_model(route.response_model)
        for route in app.routes
        if isinstance(route, APIRoute)
        and "GET" in route.methods
        and not route.path.startswith("/api/auth")
        and not route.path.startswith(ADMIN_READ_PREFIX + "/")
    }

    assert public_routes == PUBLIC_ROUTE_MODELS


@pytest.mark.parametrize(
    ("parent", "field"),
    list(NESTED_PUBLIC_MODELS),
    ids=lambda value: getattr(value, "__name__", value),
)
def test_nested_public_models_are_pinned(parent, field) -> None:
    annotation = parent.model_fields[field].annotation

    assert _unwrap_model(annotation) is NESTED_PUBLIC_MODELS[(parent, field)]


def test_no_other_public_schema_embeds_a_model() -> None:
    nested = {
        (schema, name)
        for schema in PUBLIC_SCHEMA_FIELDS
        for name, field in schema.model_fields.items()
        if _unwrap_model(field.annotation) is not None
    }

    assert nested == set(NESTED_PUBLIC_MODELS)


def test_public_responses_carry_exactly_the_pinned_fields(anonymous) -> None:
    """The serialized JSON matches the pinned schema fields."""
    checks = {
        f"/api/constellations/{SLUG}": ConstellationPublicResponse,
        _version_url("operational"): ArchitectureVersionPublicResponse,
        f"{_assignments_url(SATELLITE_IDS['operational'])}/current":
            SatelliteAssignmentPublicResponse,
        f"/api/satellites/{SATELLITE_IDS['operational']}": SatellitePublicResponse,
    }
    for path, schema in checks.items():
        response = anonymous.get(path)
        assert response.status_code == 200, path
        assert set(response.json()) == PUBLIC_SCHEMA_FIELDS[schema], path

    constellation = anonymous.get(f"/api/constellations/{SLUG}").json()
    assert set(constellation["category"]) == PUBLIC_SCHEMA_FIELDS[
        ConstellationCategoryPublicResponse
    ]

    for path, schema in {
        _shells_url("operational"): OrbitalShellPublicResponse,
        _planes_url("operational"): OrbitalPlanePublicResponse,
    }.items():
        (item,) = anonymous.get(path).json()
        assert set(item) == PUBLIC_SCHEMA_FIELDS[schema], path
