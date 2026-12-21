from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm import sessionmaker

from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)


@pytest.fixture
def client(admin_client: TestClient) -> TestClient:
    """Tests in this module exercise admin mutations as an authenticated admin.

    Anonymous and non-admin access is covered in tests/test_authorization.py.
    """
    return admin_client


def _add_constellation_for_architecture_test(
    db,
    *,
    constellation_id: int = 1,
    slug: str = "test-constellation",
) -> Constellation:
    category = db.get(ConstellationCategory, 1)
    if category is None:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add(category)

    constellation = Constellation(
        id=constellation_id,
        name="Test constellation",
        slug=slug,
        operator=None,
        description=None,
        category=category,
    )
    db.add(constellation)
    db.flush()
    return constellation


def _add_architecture_version(
    db,
    constellation: Constellation,
    *,
    status: str,
    version_id: int = 1,
) -> ArchitectureVersion:
    version = ArchitectureVersion(
        id=version_id,
        constellation=constellation,
        name="Existing architecture",
        status=status,
        valid_from=datetime(2026, 1, 1),
        valid_until=datetime(2027, 1, 1),
        notes="Existing notes",
    )
    db.add(version)
    db.flush()
    return version


@pytest.mark.parametrize(
    "status",
    [
        "draft",
        "announced",
        "planned",
        "operational",
        "superseded",
    ],
)
def test_architecture_version_status_constraint_accepts_supported_values(
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Test architecture",
                status=status,
                valid_from=None,
                valid_until=None,
                notes=None,
            )
        )
        db.commit()

        assert db.query(ArchitectureVersion).one().status == status


def test_architecture_version_status_constraint_rejects_unknown_status(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Test architecture",
                status="unknown",
                valid_from=None,
                valid_until=None,
                notes=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_architecture_version_status_constraint_rejects_null_status(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Test architecture",
                status=None,
                valid_from=None,
                valid_until=None,
                notes=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.parametrize(
    ("valid_from", "valid_until"),
    [
        (None, None),
        (datetime(2026, 1, 1), None),
        (
            datetime(2026, 1, 1),
            datetime(2027, 1, 1),
        ),
    ],
)
def test_architecture_version_valid_period_constraint_accepts_valid_periods(
    client,
    test_database: sessionmaker,
    valid_from,
    valid_until,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Test architecture",
                status="draft",
                valid_from=valid_from,
                valid_until=valid_until,
                notes=None,
            )
        )
        db.commit()

        version = db.query(ArchitectureVersion).one()
        assert version.valid_from == valid_from
        assert version.valid_until == valid_until


@pytest.mark.parametrize(
    ("valid_from", "valid_until"),
    [
        (None, datetime(2027, 1, 1)),
        (
            datetime(2026, 1, 1),
            datetime(2026, 1, 1),
        ),
        (
            datetime(2027, 1, 1),
            datetime(2026, 1, 1),
        ),
    ],
)
def test_architecture_version_valid_period_constraint_rejects_invalid_periods(
    client,
    test_database: sessionmaker,
    valid_from,
    valid_until,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Test architecture",
                status="draft",
                valid_from=valid_from,
                valid_until=valid_until,
                notes=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_get_constellations_returns_expected_fields_and_categories(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="GPS",
                slug="gps",
                operator="United States Space Force",
                description="Global navigation satellite system.",
                category=category,
            ),
            Constellation(
                id=2,
                name="Galileo",
                slug="galileo",
                operator="European Union",
                description=None,
                category=category,
            ),
        ])
        db.commit()

    response = read_client.get("/api/constellations")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "GPS",
            "slug": "gps",
            "operator": "United States Space Force",
            "description": "Global navigation satellite system.",
            "website": None,
            "category": {
                "id": 1,
                "name": "Navigation",
                "slug": "navigation",
            },
        },
        {
            "id": 2,
            "name": "Galileo",
            "slug": "galileo",
            "operator": "European Union",
            "description": None,
            "website": None,
            "category": {
                "id": 1,
                "name": "Navigation",
                "slug": "navigation",
            },
        },
    ]


def test_get_constellations_returns_empty_list(
    read_client,
    client,
) -> None:
    response = read_client.get("/api/constellations")

    assert response.status_code == 200
    assert response.json() == []


def test_get_constellation_returns_expected_fields_and_category(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="GPS",
                slug="gps",
                operator="United States Space Force",
                description="Global navigation satellite system.",
                category=category,
            ),
        ])
        db.commit()

    response = read_client.get("/api/constellations/gps")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "GPS",
        "slug": "gps",
        "operator": "United States Space Force",
        "description": "Global navigation satellite system.",
        "website": None,
        "category": {
            "id": 1,
            "name": "Navigation",
            "slug": "navigation",
        },
    }


def test_get_constellation_returns_404_for_unknown_slug(
    read_client,
    client,
) -> None:
    response = read_client.get("/api/constellations/unknown")

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_get_constellation_returns_404_for_invalid_slug(
    read_client,
    client,
) -> None:
    response = read_client.get("/api/constellations/invalid%20slug")

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_get_constellation_empty_slug_redirects_to_collection(
    client,
) -> None:
    response = client.get(
        "/api/constellations/",
        follow_redirects=False,
    )

    assert response.status_code == 307
    assert response.headers["location"] == (
        "http://testserver/api/constellations"
    )


def test_get_architecture_versions_returns_one_version(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communications",
            slug="communications",
        )
        constellation = Constellation(
            id=1,
            name="Starlink",
            slug="starlink",
            operator="SpaceX",
            description="Satellite internet constellation.",
            category=category,
        )
        db.add_all([
            category,
            constellation,
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Initial architecture",
                status="announced",
                valid_from=datetime(2020, 1, 1),
                valid_until=None,
                notes="Initial announced architecture.",
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/starlink/architecture-versions"
    )

    assert response.status_code == 200
    assert response.json() == read_client.expect([
        {
            "id": 1,
            "name": "Initial architecture",
            "status": "announced",
            "valid_from": "2020-01-01T00:00:00",
            "valid_until": None,
            "notes": "Initial announced architecture.",
        }
    ])


def test_get_architecture_versions_returns_only_requested_constellation(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        gps = Constellation(
            id=1,
            name="GPS",
            slug="gps",
            operator="United States Space Force",
            description=None,
            category=category,
        )
        galileo = Constellation(
            id=2,
            name="Galileo",
            slug="galileo",
            operator="European Union",
            description=None,
            category=category,
        )
        db.add_all([
            category,
            gps,
            galileo,
            ArchitectureVersion(
                id=1,
                constellation=gps,
                name="GPS III",
                status="operational",
                valid_from=datetime(2018, 1, 1),
                valid_until=None,
                notes=None,
            ),
            ArchitectureVersion(
                id=2,
                constellation=gps,
                name="GPS modernization",
                status="planned",
                valid_from=datetime(2024, 1, 1),
                valid_until=datetime(2030, 1, 1),
                notes="Planned modernization.",
            ),
            ArchitectureVersion(
                id=3,
                constellation=gps,
                name="GPS draft",
                status="draft",
                valid_from=None,
                valid_until=None,
                notes=None,
            ),
            ArchitectureVersion(
                id=4,
                constellation=galileo,
                name="Galileo architecture",
                status="operational",
                valid_from=datetime(2016, 1, 1),
                valid_until=None,
                notes=None,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/gps/architecture-versions"
    )

    expected = [
        {
            "id": 1,
            "name": "GPS III",
            "status": "operational",
            "valid_from": "2018-01-01T00:00:00",
            "valid_until": None,
            "notes": None,
        },
        {
            "id": 2,
            "name": "GPS modernization",
            "status": "planned",
            "valid_from": "2024-01-01T00:00:00",
            "valid_until": "2030-01-01T00:00:00",
            "notes": "Planned modernization.",
        },
        {
            "id": 3,
            "name": "GPS draft",
            "status": "draft",
            "valid_from": None,
            "valid_until": None,
            "notes": None,
        },
    ]
    if read_client.api == "public":
        # Draft versions are admin-only (Phase 3.3E.9.4).
        expected = [v for v in expected if v["status"] != "draft"]

    assert response.status_code == 200
    assert response.json() == read_client.expect(expected)


def test_get_architecture_versions_returns_empty_array(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="GPS",
                slug="gps",
                operator="United States Space Force",
                description=None,
                category=category,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/gps/architecture-versions"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_architecture_versions_returns_404_for_unknown_slug(
    read_client,
    client,
) -> None:
    response = read_client.get(
        "/api/constellations/unknown/architecture-versions"
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_create_architecture_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.commit()
        constellation_id = constellation.id

        db.execute(
            text(
                "CREATE TABLE satellite_constellation_memberships "
                "(id INTEGER PRIMARY KEY, constellation_id INTEGER)"
            )
        )
        db.execute(
            text(
                "CREATE TABLE satellite_assignments "
                "(id INTEGER PRIMARY KEY, shell_id INTEGER)"
            )
        )
        db.commit()

    response = client.post(
        "/api/constellations/test-constellation/"
        "architecture-versions",
        json={
            "name": "  Initial architecture  ",
            "valid_from": "2026-01-01T00:00:00Z",
            "valid_until": "2027-01-01T00:00:00Z",
            "notes": "Initial notes",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Initial architecture"
    assert response.json()["status"] == "draft"
    assert response.json()["notes"] == "Initial notes"

    with test_database() as db:
        version = db.get(
            ArchitectureVersion,
            response.json()["id"],
        )
        assert version is not None
        assert version.constellation_id == constellation_id
        assert version.status == "draft"
        assert db.query(OrbitalShell).count() == 0
        assert db.query(OrbitalPlane).count() == 0
        assert db.scalar(
            text(
                "SELECT COUNT(*) FROM "
                "satellite_constellation_memberships"
            )
        ) == 0
        assert db.scalar(
            text("SELECT COUNT(*) FROM satellite_assignments")
        ) == 0


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "   "},
        {"name": "A" * 151},
        {"name": "Valid", "status": "planned"},
        {"name": "Valid", "id": 1},
        {"name": "Valid", "constellation_id": 1},
        {"name": "Valid", "unknown": "value"},
        {
            "name": "Valid",
            "valid_from": "2026-01-01T00:00:00",
        },
        {
            "name": "Valid",
            "valid_until": "2027-01-01T00:00:00Z",
        },
        {
            "name": "Valid",
            "valid_from": "2026-01-01T00:00:00Z",
            "valid_until": "2026-01-01T00:00:00Z",
        },
        {
            "name": "Valid",
            "valid_from": "2027-01-01T00:00:00Z",
            "valid_until": "2026-01-01T00:00:00Z",
        },
    ],
)
def test_create_architecture_version_rejects_invalid_request(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        _add_constellation_for_architecture_test(db)
        db.commit()

    response = client.post(
        "/api/constellations/test-constellation/"
        "architecture-versions",
        json=payload,
    )

    assert response.status_code == 422


def test_create_architecture_version_returns_404_for_unknown_constellation(
    client,
) -> None:
    response = client.post(
        "/api/constellations/unknown/architecture-versions",
        json={"name": "Initial architecture"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Constellation not found"
    }


def test_create_architecture_version_rolls_back_on_integrity_error(
    client,
    test_database: sessionmaker,
    monkeypatch,
) -> None:
    with test_database() as db:
        _add_constellation_for_architecture_test(db)
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise IntegrityError(
            "forced integrity error",
            {},
            Exception("forced integrity error"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = client.post(
        "/api/constellations/test-constellation/"
        "architecture-versions",
        json={"name": "Initial architecture"},
    )

    assert response.status_code == 409

    monkeypatch.setattr(Session, "flush", original_flush)

    with test_database() as db:
        assert db.query(ArchitectureVersion).count() == 0


@pytest.mark.parametrize(
    "status",
    ["draft", "announced", "planned", "operational", "superseded"],
)
def test_get_specific_architecture_version(
    read_client,
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        version = ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="Initial architecture",
            status=status,
            valid_from=None,
            valid_until=None,
            notes=None,
        )
        db.add(version)
        db.commit()

    response = read_client.get(
        "/api/constellations/test-constellation/"
        "architecture-versions/1"
    )

    if read_client.api == "public" and status == "draft":
        # A draft is admin-only and answers exactly like a missing
        # version (Phase 3.3E.9.4).
        missing = read_client.get(
            "/api/constellations/test-constellation/"
            "architecture-versions/999"
        )
        assert response.status_code == missing.status_code == 404
        assert response.json() == missing.json() == {
            "detail": "Architecture version not found"
        }
        return

    assert response.status_code == 200
    assert response.json() == read_client.expect({
        "id": 1,
        "name": "Initial architecture",
        "status": status,
        "valid_from": None,
        "valid_until": None,
        "notes": None,
    })


def test_get_specific_architecture_version_returns_404_for_unknown_constellation(
    read_client,
    client,
) -> None:
    response = read_client.get(
        "/api/constellations/unknown/"
        "architecture-versions/1"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Constellation not found"
    }


def test_get_specific_architecture_version_returns_404_for_unknown_version(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_constellation_for_architecture_test(db)
        db.commit()

    response = read_client.get(
        "/api/constellations/test-constellation/"
        "architecture-versions/999"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_get_specific_architecture_version_returns_404_for_other_constellation(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        other_constellation = Constellation(
            id=2,
            name="Other constellation",
            slug="other-constellation",
            operator=None,
            description=None,
            category=constellation.category,
        )
        db.add_all([
            other_constellation,
            ArchitectureVersion(
                id=1,
                constellation=other_constellation,
                name="Other version",
                status="draft",
                valid_from=None,
                valid_until=None,
                notes=None,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/test-constellation/"
        "architecture-versions/1"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_update_draft_architecture_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        version = ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="Old name",
            status="draft",
            valid_from=None,
            valid_until=None,
            notes="Old notes",
        )
        db.add(version)
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={
            "name": "  New name  ",
            "valid_from": "2026-01-01T00:00:00Z",
            "valid_until": "2027-01-01T00:00:00Z",
            "notes": None,
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New name"
    assert response.json()["status"] == "draft"
    assert response.json()["notes"] is None


def test_update_draft_architecture_version_preserves_unset_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Existing name",
                status="draft",
                valid_from=datetime(2026, 1, 1),
                valid_until=datetime(2027, 1, 1),
                notes="Existing notes",
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"notes": "Updated notes"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Existing name"
    assert response.json()["notes"] == "Updated notes"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "   "},
        {"name": "A" * 151},
        {"name": None},
        {"name": 123},
        {"status": "planned"},
        {"id": 2},
        {"constellation_id": 2},
        {"unknown": "value"},
        {
            "valid_until": "2027-01-01T00:00:00Z",
        },
        {
            "valid_from": "2026-01-01T00:00:00",
        },
        {
            "valid_from": "2026-01-01T00:00:00Z",
            "valid_until": "2026-01-01T00:00:00Z",
        },
        {
            "valid_from": "2027-01-01T00:00:00Z",
            "valid_until": "2026-01-01T00:00:00Z",
        },
    ],
)
def test_update_draft_architecture_version_rejects_invalid_request(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Existing",
                status="draft",
                valid_from=None,
                valid_until=None,
                notes=None,
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "status",
    ["announced", "planned", "operational", "superseded"],
)
def test_update_frozen_architecture_version_returns_409(
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Existing",
                status=status,
                valid_from=None,
                valid_until=None,
                notes=None,
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"notes": "Changed notes"},
    )

    assert response.status_code == 409


def test_update_architecture_version_returns_404_for_unknown_constellation(
    client,
) -> None:
    response = client.patch(
        "/api/constellations/unknown/"
        "architecture-versions/1",
        json={"notes": "Changed notes"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Constellation not found"
    }


def test_update_draft_architecture_version_can_clear_valid_until(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Existing",
                status="draft",
                valid_from=datetime(2026, 1, 1),
                valid_until=datetime(2027, 1, 1),
                notes=None,
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"valid_until": None},
    )

    assert response.status_code == 200
    assert response.json()["valid_until"] is None


def test_update_draft_architecture_version_rejects_invalid_final_period(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Existing",
                status="draft",
                valid_from=datetime(2026, 1, 1),
                valid_until=datetime(2027, 1, 1),
                notes=None,
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"valid_from": None},
    )

    assert response.status_code == 422


def test_update_architecture_version_returns_404_for_unknown_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_constellation_for_architecture_test(db)
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/999",
        json={"notes": "Changed notes"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_update_architecture_version_returns_404_for_other_constellation(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        other_constellation = Constellation(
            id=2,
            name="Other constellation",
            slug="other-constellation",
            operator=None,
            description=None,
            category=constellation.category,
        )
        db.add_all([
            other_constellation,
            ArchitectureVersion(
                id=1,
                constellation=other_constellation,
                name="Other version",
                status="draft",
                valid_from=None,
                valid_until=None,
                notes=None,
            ),
        ])
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"notes": "Changed notes"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_update_architecture_version_rolls_back_on_integrity_error(
    client,
    test_database: sessionmaker,
    monkeypatch,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        db.add(
            ArchitectureVersion(
                id=1,
                constellation=constellation,
                name="Existing",
                status="draft",
                valid_from=None,
                valid_until=None,
                notes="Old notes",
            )
        )
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise IntegrityError(
            "forced integrity error",
            {},
            Exception("forced integrity error"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"notes": "New notes"},
    )

    assert response.status_code == 409

    monkeypatch.setattr(Session, "flush", original_flush)

    with test_database() as db:
        version = db.get(ArchitectureVersion, 1)
        assert version is not None
        assert version.notes == "Old notes"


def test_update_draft_architecture_version_preserves_relations(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        version = ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="Existing",
            status="draft",
            valid_from=None,
            valid_until=None,
            notes=None,
        )
        shell = OrbitalShell(
            id=1,
            architecture_version=version,
            name="Primary",
            altitude_km=None,
            inclination_deg=None,
            eccentricity=None,
            orbit_type=None,
            plane_count=None,
            satellites_per_plane=None,
            planned_satellite_count=None,
            raan_spacing_deg=None,
            mean_anomaly_spacing_deg=None,
            notes=None,
        )
        plane = OrbitalPlane(
            id=1,
            shell=shell,
            plane_number=1,
            raan_deg=None,
            inclination_deg=None,
            argument_of_perigee_deg=None,
            mean_anomaly_offset_deg=None,
            planned_satellite_count=None,
            notes=None,
        )
        db.add_all([version, shell, plane])
        db.commit()

        db.execute(
            text(
                "CREATE TABLE satellite_constellation_memberships "
                "(id INTEGER PRIMARY KEY, constellation_id INTEGER)"
            )
        )
        db.execute(
            text(
                "CREATE TABLE satellite_assignments "
                "(id INTEGER PRIMARY KEY, shell_id INTEGER)"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_constellation_memberships "
                "(id, constellation_id) VALUES (1, 1)"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_assignments "
                "(id, shell_id) VALUES (1, 1)"
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1",
        json={"notes": "Updated notes"},
    )

    assert response.status_code == 200

    with test_database() as db:
        persisted_shell = db.get(OrbitalShell, 1)
        persisted_plane = db.get(OrbitalPlane, 1)
        assert persisted_shell is not None
        assert persisted_shell.name == "Primary"
        assert persisted_plane is not None
        assert persisted_plane.plane_number == 1
        assert db.scalar(
            text(
                "SELECT COUNT(*) FROM "
                "satellite_constellation_memberships"
            )
        ) == 1
        assert db.scalar(
            text("SELECT COUNT(*) FROM satellite_assignments")
        ) == 1


@pytest.mark.parametrize(
    ("current_status", "new_status"),
    [
        ("draft", "announced"),
        ("draft", "planned"),
        ("announced", "planned"),
        ("announced", "superseded"),
        ("planned", "operational"),
        ("planned", "superseded"),
        ("operational", "superseded"),
    ],
)
def test_update_architecture_version_status_valid_transition(
    client,
    test_database: sessionmaker,
    current_status: str,
    new_status: str,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        _add_architecture_version(
            db,
            constellation,
            status=current_status,
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1/status",
        json={"status": new_status},
    )

    assert response.status_code == 200
    assert response.json()["status"] == new_status
    assert response.json()["name"] == "Existing architecture"
    assert response.json()["valid_from"] == "2026-01-01T00:00:00"
    assert response.json()["valid_until"] == "2027-01-01T00:00:00"
    assert response.json()["notes"] == "Existing notes"


@pytest.mark.parametrize(
    ("current_status", "new_status"),
    [
        ("draft", "operational"),
        ("draft", "superseded"),
        ("announced", "draft"),
        ("planned", "announced"),
        ("operational", "planned"),
        ("superseded", "draft"),
        ("superseded", "announced"),
        ("superseded", "planned"),
        ("superseded", "operational"),
        ("superseded", "superseded"),
        ("draft", "draft"),
        ("announced", "announced"),
        ("planned", "planned"),
        ("operational", "operational"),
    ],
)
def test_update_architecture_version_status_invalid_transition(
    client,
    test_database: sessionmaker,
    current_status: str,
    new_status: str,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        _add_architecture_version(
            db,
            constellation,
            status=current_status,
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1/status",
        json={"status": new_status},
    )

    assert response.status_code == 409

    with test_database() as db:
        version = db.get(ArchitectureVersion, 1)
        assert version is not None
        assert version.status == current_status
        assert version.name == "Existing architecture"
        assert version.valid_from == datetime(2026, 1, 1)
        assert version.valid_until == datetime(2027, 1, 1)
        assert version.notes == "Existing notes"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"status": "unknown"},
        {"status": "draft", "extra": "value"},
        {"status": 1},
    ],
)
def test_update_architecture_version_status_rejects_invalid_request(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        _add_architecture_version(
            db,
            constellation,
            status="draft",
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1/status",
        json=payload,
    )

    assert response.status_code == 422


def test_update_architecture_version_status_returns_404_for_unknown_constellation(
    client,
) -> None:
    response = client.patch(
        "/api/constellations/unknown/"
        "architecture-versions/1/status",
        json={"status": "announced"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Constellation not found"
    }


def test_update_architecture_version_status_returns_404_for_unknown_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_constellation_for_architecture_test(db)
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/999/status",
        json={"status": "announced"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_update_architecture_version_status_returns_404_for_other_constellation(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        other_constellation = Constellation(
            id=2,
            name="Other constellation",
            slug="other-constellation",
            operator=None,
            description=None,
            category=constellation.category,
        )
        db.add(other_constellation)
        db.flush()
        _add_architecture_version(
            db,
            other_constellation,
            status="draft",
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1/status",
        json={"status": "announced"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_update_architecture_version_status_rolls_back_on_integrity_error(
    client,
    test_database: sessionmaker,
    monkeypatch,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        _add_architecture_version(
            db,
            constellation,
            status="draft",
        )
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise IntegrityError(
            "forced integrity error",
            {},
            Exception("forced integrity error"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1/status",
        json={"status": "announced"},
    )

    assert response.status_code == 409

    monkeypatch.setattr(Session, "flush", original_flush)

    with test_database() as db:
        version = db.get(ArchitectureVersion, 1)
        assert version is not None
        assert version.status == "draft"


def test_update_architecture_version_status_preserves_relations(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        constellation = _add_constellation_for_architecture_test(db)
        version = _add_architecture_version(
            db,
            constellation,
            status="draft",
        )
        shell = OrbitalShell(
            id=1,
            architecture_version=version,
            name="Primary",
            altitude_km=None,
            inclination_deg=None,
            eccentricity=None,
            orbit_type=None,
            plane_count=None,
            satellites_per_plane=None,
            planned_satellite_count=None,
            raan_spacing_deg=None,
            mean_anomaly_spacing_deg=None,
            notes=None,
        )
        plane = OrbitalPlane(
            id=1,
            shell=shell,
            plane_number=1,
            raan_deg=None,
            inclination_deg=None,
            argument_of_perigee_deg=None,
            mean_anomaly_offset_deg=None,
            planned_satellite_count=None,
            notes=None,
        )
        db.add_all([shell, plane])
        db.commit()

        db.execute(
            text(
                "CREATE TABLE satellite_constellation_memberships "
                "(id INTEGER PRIMARY KEY, constellation_id INTEGER)"
            )
        )
        db.execute(
            text(
                "CREATE TABLE satellite_assignments "
                "(id INTEGER PRIMARY KEY, shell_id INTEGER)"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_constellation_memberships "
                "(id, constellation_id) VALUES (1, 1)"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_assignments "
                "(id, shell_id) VALUES (1, 1)"
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/test-constellation/"
        "architecture-versions/1/status",
        json={"status": "announced"},
    )

    assert response.status_code == 200

    with test_database() as db:
        assert db.get(OrbitalShell, 1) is not None
        assert db.get(OrbitalPlane, 1) is not None
        assert db.scalar(
            text(
                "SELECT COUNT(*) FROM "
                "satellite_constellation_memberships"
            )
        ) == 1
        assert db.scalar(
            text("SELECT COUNT(*) FROM satellite_assignments")
        ) == 1


def test_get_orbital_shells_returns_all_shells_for_requested_version(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communications",
            slug="communications",
        )
        constellation = Constellation(
            id=1,
            name="Starlink",
            slug="starlink",
            operator="SpaceX",
            description=None,
            category=category,
        )
        version = ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="Initial architecture",
            status="announced",
            valid_from=datetime(2020, 1, 1),
            valid_until=None,
            notes=None,
        )
        other_version = ArchitectureVersion(
            id=2,
            constellation=constellation,
            name="Later architecture",
            status="planned",
            valid_from=datetime(2025, 1, 1),
            valid_until=None,
            notes=None,
        )
        db.add_all([
            category,
            constellation,
            version,
            other_version,
            OrbitalShell(
                id=2,
                architecture_version=version,
                name="Polar",
                altitude_km=550.0,
                inclination_deg=97.6,
                eccentricity=None,
                orbit_type="sun-synchronous",
                plane_count=12,
                satellites_per_plane=30,
                planned_satellite_count=360,
                raan_spacing_deg=30.0,
                mean_anomaly_spacing_deg=None,
                notes="Polar shell.",
            ),
            OrbitalShell(
                id=1,
                architecture_version=version,
                name="Equatorial",
                altitude_km=350.0,
                inclination_deg=0.0,
                eccentricity=0.0,
                orbit_type="circular",
                plane_count=None,
                satellites_per_plane=None,
                planned_satellite_count=None,
                raan_spacing_deg=None,
                mean_anomaly_spacing_deg=None,
                notes=None,
            ),
            OrbitalShell(
                id=3,
                architecture_version=other_version,
                name="Excluded shell",
                altitude_km=1200.0,
                inclination_deg=53.0,
                eccentricity=None,
                orbit_type="circular",
                plane_count=10,
                satellites_per_plane=20,
                planned_satellite_count=200,
                raan_spacing_deg=None,
                mean_anomaly_spacing_deg=None,
                notes=None,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells"
    )

    assert response.status_code == 200
    assert response.json() == read_client.expect([
        {
            "id": 1,
            "architecture_version_id": 1,
            "name": "Equatorial",
            "altitude_km": 350.0,
            "inclination_deg": 0.0,
            "eccentricity": 0.0,
            "orbit_type": "circular",
            "plane_count": None,
            "satellites_per_plane": None,
            "planned_satellite_count": None,
            "raan_spacing_deg": None,
            "mean_anomaly_spacing_deg": None,
            "notes": None,
        },
        {
            "id": 2,
            "architecture_version_id": 1,
            "name": "Polar",
            "altitude_km": 550.0,
            "inclination_deg": 97.6,
            "eccentricity": None,
            "orbit_type": "sun-synchronous",
            "plane_count": 12,
            "satellites_per_plane": 30,
            "planned_satellite_count": 360,
            "raan_spacing_deg": 30.0,
            "mean_anomaly_spacing_deg": None,
            "notes": "Polar shell.",
        },
    ])


def test_get_orbital_shells_returns_empty_array(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        constellation = Constellation(
            id=1,
            name="GPS",
            slug="gps",
            operator="United States Space Force",
            description=None,
            category=category,
        )
        version = ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="GPS III",
            status="operational",
            valid_from=datetime(2018, 1, 1),
            valid_until=None,
            notes=None,
        )
        db.add_all([category, constellation, version])
        db.commit()

    response = read_client.get(
        "/api/constellations/gps/architecture-versions/1/shells"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_orbital_shells_returns_404_for_unknown_constellation(
    read_client,
    client,
) -> None:
    response = read_client.get(
        "/api/constellations/unknown/"
        "architecture-versions/1/shells"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_get_constellation_categories_returns_sorted_categories(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add_all([
            ConstellationCategory(
                id=2,
                name="Navigation",
                slug="navigation",
            ),
            ConstellationCategory(
                id=1,
                name="Communication",
                slug="communication",
            ),
        ])
        db.commit()

    response = read_client.get("/api/constellation-categories")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "Communication",
            "slug": "communication",
        },
        {
            "id": 2,
            "name": "Navigation",
            "slug": "navigation",
        },
    ]


def test_get_constellation_categories_returns_empty_list(
    read_client,
    client,
) -> None:
    response = read_client.get("/api/constellation-categories")

    assert response.status_code == 200
    assert response.json() == []


def test_create_constellation(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add(category)
        db.commit()

    response = client.post(
        "/api/constellations",
        json={
            "name": "  IRIS²  ",
            "category_id": 1,
            "operator": "European Union",
            "description": "European secure communications.",
            "website": "https://example.com",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "IRIS²",
        "slug": "iris2",
        "operator": "European Union",
        "description": "European secure communications.",
        "website": "https://example.com",
        "category": {
            "id": 1,
            "name": "Communication",
            "slug": "communication",
        },
    }

    with test_database() as db:
        constellation = db.scalar(
            select(Constellation).where(
                Constellation.slug == "iris2"
            )
        )
        assert constellation is not None
        assert constellation.category_id == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"category_id": 1},
        {"name": "   ", "category_id": 1},
        {"name": "A" * 151, "category_id": 1},
        {"name": "Valid", "category_id": 0},
        {
            "name": "Valid",
            "category_id": 1,
            "slug": "client-slug",
        },
    ],
)
def test_create_constellation_rejects_invalid_request(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        db.add(
            ConstellationCategory(
                id=1,
                name="Communication",
                slug="communication",
            )
        )
        db.commit()

    response = client.post(
        "/api/constellations",
        json=payload,
    )

    assert response.status_code == 422


def test_create_constellation_rejects_unknown_category(
    client,
) -> None:
    response = client.post(
        "/api/constellations",
        json={
            "name": "New constellation",
            "category_id": 999,
        },
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Constellation category not found"
    }


def test_create_constellation_rejects_duplicate_slug(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="Existing",
                slug="existing",
                operator=None,
                description=None,
                website=None,
                category=category,
            ),
        ])
        db.commit()

    response = client.post(
        "/api/constellations",
        json={
            "name": "Existing",
            "category_id": 1,
        },
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Constellation slug already exists"
    }


def test_create_constellation_rejects_unusable_slug(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add(
            ConstellationCategory(
                id=1,
                name="Communication",
                slug="communication",
            )
        )
        db.commit()

    response = client.post(
        "/api/constellations",
        json={
            "name": "!!!",
            "category_id": 1,
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Generated constellation slug is invalid"
    }


def test_create_constellation_rolls_back_on_integrity_error(
    client,
    test_database: sessionmaker,
    monkeypatch,
) -> None:
    with test_database() as db:
        db.add(
            ConstellationCategory(
                id=1,
                name="Communication",
                slug="communication",
            )
        )
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise IntegrityError(
            "forced integrity error",
            {},
            Exception("forced integrity error"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = client.post(
        "/api/constellations",
        json={
            "name": "New constellation",
            "category_id": 1,
        },
    )

    assert response.status_code == 409

    monkeypatch.setattr(Session, "flush", original_flush)

    with test_database() as db:
        assert db.query(Constellation).count() == 0


def test_update_constellation_changes_allowed_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="Old name",
                slug="old-name",
                operator="Old operator",
                description="Old description",
                website="https://old.example.com",
                category=category,
            ),
        ])
        db.commit()

    response = client.patch(
        "/api/constellations/old-name",
        json={
            "name": "  New name  ",
            "operator": "New operator",
            "description": None,
            "website": "https://new.example.com",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "New name",
        "slug": "old-name",
        "operator": "New operator",
        "description": None,
        "website": "https://new.example.com",
        "category": {
            "id": 1,
            "name": "Communication",
            "slug": "communication",
        },
    }


def test_update_constellation_preserves_unset_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="Existing",
                slug="existing",
                operator="Existing operator",
                description="Existing description",
                website="https://existing.example.com",
                category=category,
            ),
        ])
        db.commit()

    response = client.patch(
        "/api/constellations/existing",
        json={"operator": None},
    )

    assert response.status_code == 200
    assert response.json()["operator"] is None
    assert response.json()["description"] == "Existing description"
    assert response.json()["website"] == (
        "https://existing.example.com"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "   "},
        {"name": "A" * 151},
        {"name": None},
        {"slug": "new-slug"},
        {"category_id": 1},
        {"unknown": "value"},
    ],
)
def test_update_constellation_rejects_invalid_request(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="Existing",
                slug="existing",
                operator=None,
                description=None,
                website=None,
                category=category,
            ),
        ])
        db.commit()

    response = client.patch(
        "/api/constellations/existing",
        json=payload,
    )

    assert response.status_code == 422


def test_update_constellation_returns_404_for_unknown_slug(
    client,
) -> None:
    response = client.patch(
        "/api/constellations/unknown",
        json={"operator": "New operator"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Constellation not found"
    }


def test_update_constellation_rolls_back_on_integrity_error(
    client,
    test_database: sessionmaker,
    monkeypatch,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="Existing",
                slug="existing",
                operator="Old operator",
                description=None,
                website=None,
                category=category,
            ),
        ])
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise IntegrityError(
            "forced integrity error",
            {},
            Exception("forced integrity error"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = client.patch(
        "/api/constellations/existing",
        json={"operator": "New operator"},
    )

    assert response.status_code == 409

    monkeypatch.setattr(Session, "flush", original_flush)

    with test_database() as db:
        constellation = db.get(Constellation, 1)
        assert constellation is not None
        assert constellation.operator == "Old operator"


def test_update_constellation_does_not_change_architecture(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        constellation = Constellation(
            id=1,
            name="Existing",
            slug="existing",
            operator=None,
            description=None,
            website=None,
            category=category,
        )
        version = ArchitectureVersion(
            id=1,
            constellation=constellation,
            name="Existing architecture",
            status="planned",
            valid_from=None,
            valid_until=None,
            notes=None,
        )
        db.add_all([category, constellation, version])
        db.execute(
            text(
                "CREATE TABLE satellite_constellation_memberships "
                "(id INTEGER PRIMARY KEY, constellation_id INTEGER)"
            )
        )
        db.execute(
            text(
                "CREATE TABLE satellite_assignments "
                "(id INTEGER PRIMARY KEY, shell_id INTEGER)"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_constellation_memberships "
                "(id, constellation_id) VALUES (1, 1)"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_assignments "
                "(id, shell_id) VALUES (1, 1)"
            )
        )
        db.commit()

    response = client.patch(
        "/api/constellations/existing",
        json={"operator": "New operator"},
    )

    assert response.status_code == 200

    with test_database() as db:
        persisted_version = db.get(
            ArchitectureVersion,
            1,
        )
        assert persisted_version is not None
        assert persisted_version.name == "Existing architecture"
        assert persisted_version.status == "planned"
        assert db.scalar(
            text(
                "SELECT COUNT(*) FROM "
                "satellite_constellation_memberships"
            )
        ) == 1
        assert db.scalar(
            text("SELECT COUNT(*) FROM satellite_assignments")
        ) == 1


def test_get_orbital_shells_returns_404_for_unknown_version(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        db.add_all([
            category,
            Constellation(
                id=1,
                name="GPS",
                slug="gps",
                operator="United States Space Force",
                description=None,
                category=category,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/gps/architecture-versions/999/shells"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_get_orbital_shells_returns_404_for_wrong_constellation(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=1,
            name="Navigation",
            slug="navigation",
        )
        gps = Constellation(
            id=1,
            name="GPS",
            slug="gps",
            operator="United States Space Force",
            description=None,
            category=category,
        )
        galileo = Constellation(
            id=2,
            name="Galileo",
            slug="galileo",
            operator="European Union",
            description=None,
            category=category,
        )
        db.add_all([
            category,
            gps,
            galileo,
            ArchitectureVersion(
                id=1,
                constellation=galileo,
                name="Galileo architecture",
                status="operational",
                valid_from=datetime(2016, 1, 1),
                valid_until=None,
                notes=None,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/gps/architecture-versions/1/shells"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }
