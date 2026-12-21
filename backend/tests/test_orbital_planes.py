import importlib.util
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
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


PLANE_CHECK_NAMES = (
    "ck_orbital_planes_plane_number",
    "ck_orbital_planes_raan_deg",
    "ck_orbital_planes_inclination_deg",
    "ck_orbital_planes_argument_of_perigee_deg",
    "ck_orbital_planes_mean_anomaly_offset_deg",
    "ck_orbital_planes_planned_satellite_count",
)


def _add_constellation_and_version(
    db,
    *,
    status: str = "announced",
    version_id: int = 1,
) -> ArchitectureVersion:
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
        id=version_id,
        constellation=constellation,
        name="Initial architecture",
        status=status,
        valid_from=datetime(2020, 1, 1),
        valid_until=None,
        notes=None,
    )
    db.add_all([category, constellation, version])

    return version


def _planes_url(
    *,
    version_id: int = 1,
    shell_id: int = 1,
) -> str:
    return (
        "/api/constellations/starlink/"
        f"architecture-versions/{version_id}/"
        f"shells/{shell_id}/planes"
    )


def _plane_url(
    plane_id: int,
    *,
    version_id: int = 1,
    shell_id: int = 1,
) -> str:
    return f"{_planes_url(version_id=version_id, shell_id=shell_id)}/{plane_id}"


def _add_shell(
    db,
    version: ArchitectureVersion,
    *,
    shell_id: int,
    name: str,
) -> OrbitalShell:
    shell = OrbitalShell(
        id=shell_id,
        architecture_version=version,
        name=name,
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
    db.add(shell)
    db.flush()
    return shell


def _add_plane(
    db,
    shell: OrbitalShell,
    *,
    plane_id: int,
    plane_number: int,
) -> OrbitalPlane:
    plane = OrbitalPlane(
        id=plane_id,
        shell=shell,
        plane_number=plane_number,
        raan_deg=None,
        inclination_deg=None,
        argument_of_perigee_deg=None,
        mean_anomaly_offset_deg=None,
        planned_satellite_count=None,
        notes=None,
    )
    db.add(plane)
    db.flush()
    return plane


def test_get_orbital_planes_returns_multiple_planes(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db)
        shell = OrbitalShell(
            id=1,
            architecture_version=version,
            name="Primary",
            altitude_km=550.0,
            inclination_deg=53.0,
            eccentricity=None,
            orbit_type="circular",
            plane_count=2,
            satellites_per_plane=None,
            planned_satellite_count=None,
            raan_spacing_deg=None,
            mean_anomaly_spacing_deg=None,
            notes=None,
        )
        db.add_all([
            shell,
            OrbitalPlane(
                id=2,
                shell=shell,
                plane_number=2,
                raan_deg=180.0,
                inclination_deg=53.0,
                argument_of_perigee_deg=None,
                mean_anomaly_offset_deg=None,
                planned_satellite_count=20,
                notes="Second plane.",
            ),
            OrbitalPlane(
                id=1,
                shell=shell,
                plane_number=1,
                raan_deg=None,
                inclination_deg=None,
                argument_of_perigee_deg=None,
                mean_anomaly_offset_deg=None,
                planned_satellite_count=None,
                notes=None,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/1/planes"
    )

    assert response.status_code == 200
    assert response.json() == read_client.expect([
        {
            "id": 1,
            "shell_id": 1,
            "plane_number": 1,
            "raan_deg": None,
            "inclination_deg": None,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": None,
            "notes": None,
        },
        {
            "id": 2,
            "shell_id": 1,
            "plane_number": 2,
            "raan_deg": 180.0,
            "inclination_deg": 53.0,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": 20,
            "notes": "Second plane.",
        },
    ])


def test_get_orbital_planes_returns_empty_array(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db)
        db.add(
            OrbitalShell(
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
        )
        db.commit()

    response = read_client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/1/planes"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_orbital_planes_excludes_other_shells(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db)
        requested_shell = OrbitalShell(
            id=1,
            architecture_version=version,
            name="Requested",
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
        other_shell = OrbitalShell(
            id=2,
            architecture_version=version,
            name="Other",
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
        db.add_all([
            requested_shell,
            other_shell,
            OrbitalPlane(
                id=1,
                shell=requested_shell,
                plane_number=1,
                raan_deg=None,
                inclination_deg=None,
                argument_of_perigee_deg=None,
                mean_anomaly_offset_deg=None,
                planned_satellite_count=None,
                notes=None,
            ),
            OrbitalPlane(
                id=2,
                shell=other_shell,
                plane_number=1,
                raan_deg=90.0,
                inclination_deg=None,
                argument_of_perigee_deg=None,
                mean_anomaly_offset_deg=None,
                planned_satellite_count=None,
                notes=None,
            ),
        ])
        db.commit()

    response = read_client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/1/planes"
    )

    assert response.status_code == 200
    assert [plane["id"] for plane in response.json()] == [1]


def test_get_orbital_planes_returns_404_for_invalid_combinations(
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
        starlink = Constellation(
            id=1,
            name="Starlink",
            slug="starlink",
            operator="SpaceX",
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
        starlink_version = ArchitectureVersion(
            id=1,
            constellation=starlink,
            name="Starlink architecture",
            status="announced",
            valid_from=None,
            valid_until=None,
            notes=None,
        )
        galileo_version = ArchitectureVersion(
            id=2,
            constellation=galileo,
            name="Galileo architecture",
            status="operational",
            valid_from=None,
            valid_until=None,
            notes=None,
        )
        db.add_all([
            category,
            starlink,
            galileo,
            starlink_version,
            galileo_version,
            OrbitalShell(
                id=1,
                architecture_version=starlink_version,
                name="Starlink shell",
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
            ),
            OrbitalShell(
                id=2,
                architecture_version=galileo_version,
                name="Galileo shell",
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
            ),
        ])
        db.commit()

    invalid_urls = [
        "/api/constellations/unknown/"
        "architecture-versions/1/shells/1/planes",
        "/api/constellations/starlink/"
        "architecture-versions/999/shells/1/planes",
        "/api/constellations/starlink/"
        "architecture-versions/2/shells/1/planes",
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/999/planes",
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/2/planes",
    ]

    for url in invalid_urls:
        response = read_client.get(url)
        assert response.status_code == 404
        assert response.json() == {"detail": "Orbital shell not found"}


INVALID_PLANE_NUMERIC_VALUES = [
    ("plane_number", 0),
    ("plane_number", -1),
    ("plane_number", 1.5),
    ("raan_deg", -0.1),
    ("raan_deg", 360),
    ("inclination_deg", -0.1),
    ("inclination_deg", 180.1),
    ("argument_of_perigee_deg", -0.1),
    ("argument_of_perigee_deg", 360),
    ("mean_anomaly_offset_deg", -0.1),
    ("mean_anomaly_offset_deg", 360),
    ("planned_satellite_count", -1),
    ("planned_satellite_count", 1.5),
]


def test_create_orbital_plane_with_required_field_only(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(
        _planes_url(),
        json={"plane_number": 1},
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "shell_id": 1,
        "plane_number": 1,
        "raan_deg": None,
        "inclination_deg": None,
        "argument_of_perigee_deg": None,
        "mean_anomaly_offset_deg": None,
        "planned_satellite_count": None,
        "notes": None,
    }


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"unknown": "value"},
    ],
)
def test_create_orbital_plane_rejects_missing_or_extra_field(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(_planes_url(), json=payload)

    assert response.status_code == 422


def test_create_orbital_plane_with_all_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(
        _planes_url(),
        json={
            "plane_number": 7,
            "raan_deg": 120.0,
            "inclination_deg": 53.0,
            "argument_of_perigee_deg": 45.0,
            "mean_anomaly_offset_deg": 30.0,
            "planned_satellite_count": 10,
            "notes": "Plane seven.",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "shell_id": 1,
        "plane_number": 7,
        "raan_deg": 120.0,
        "inclination_deg": 53.0,
        "argument_of_perigee_deg": 45.0,
        "mean_anomaly_offset_deg": 30.0,
        "planned_satellite_count": 10,
        "notes": "Plane seven.",
    }


def test_create_orbital_plane_accepts_numeric_boundaries(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(
        _planes_url(),
        json={
            "plane_number": 1,
            "raan_deg": 0,
            "inclination_deg": 180,
            "argument_of_perigee_deg": 0,
            "mean_anomaly_offset_deg": 0,
            "planned_satellite_count": 0,
        },
    )

    assert response.status_code == 201
    assert response.json()["raan_deg"] == 0
    assert response.json()["inclination_deg"] == 180
    assert response.json()["argument_of_perigee_deg"] == 0
    assert response.json()["mean_anomaly_offset_deg"] == 0
    assert response.json()["planned_satellite_count"] == 0


def test_create_orbital_plane_accepts_optional_nulls(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(
        _planes_url(),
        json={
            "plane_number": 1,
            "raan_deg": None,
            "inclination_deg": None,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": None,
            "notes": None,
        },
    )

    assert response.status_code == 201
    assert response.json()["raan_deg"] is None
    assert response.json()["inclination_deg"] is None
    assert response.json()["argument_of_perigee_deg"] is None
    assert response.json()["mean_anomaly_offset_deg"] is None
    assert response.json()["planned_satellite_count"] is None
    assert response.json()["notes"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    INVALID_PLANE_NUMERIC_VALUES,
)
def test_create_orbital_plane_rejects_invalid_numeric_values(
    client,
    test_database: sessionmaker,
    field: str,
    value,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    payload = {"plane_number": 1}
    if field != "plane_number":
        payload[field] = value
    else:
        payload["plane_number"] = value

    response = client.post(_planes_url(), json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field",
    [
        "raan_deg",
        "inclination_deg",
        "argument_of_perigee_deg",
        "mean_anomaly_offset_deg",
    ],
)
@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_create_orbital_plane_rejects_non_finite_floats(
    client,
    test_database: sessionmaker,
    field: str,
    value: str,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    with TestClient(
        app,
        raise_server_exceptions=False,
        headers=client.headers,
    ) as no_raise_client:
        response = no_raise_client.post(
            _planes_url(),
            content=(
                '{"plane_number":1,"'
                f'{field}":{value}'
                '}'
            ),
            headers={"content-type": "application/json"},
        )

    assert response.status_code == 422


def test_update_orbital_plane_changes_only_sent_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.patch(
        _plane_url(1),
        json={"raan_deg": 90.0},
    )

    assert response.status_code == 200
    assert response.json()["raan_deg"] == 90.0
    assert response.json()["plane_number"] == 1
    assert response.json()["inclination_deg"] is None
    assert response.json()["notes"] is None


def test_update_orbital_plane_can_set_optional_fields_to_null(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        plane = _add_plane(db, shell, plane_id=1, plane_number=1)
        plane.raan_deg = 90.0
        plane.inclination_deg = 53.0
        plane.argument_of_perigee_deg = 45.0
        plane.mean_anomaly_offset_deg = 30.0
        plane.planned_satellite_count = 10
        plane.notes = "Existing"
        db.commit()

    response = client.patch(
        _plane_url(1),
        json={
            "raan_deg": None,
            "inclination_deg": None,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": None,
            "notes": None,
        },
    )

    assert response.status_code == 200
    assert response.json()["raan_deg"] is None
    assert response.json()["inclination_deg"] is None
    assert response.json()["argument_of_perigee_deg"] is None
    assert response.json()["mean_anomaly_offset_deg"] is None
    assert response.json()["planned_satellite_count"] is None
    assert response.json()["notes"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"unknown": "value"},
        {"plane_number": None},
        {"plane_number": 0},
    ],
)
def test_update_orbital_plane_rejects_invalid_patch(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.patch(_plane_url(1), json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [
        item
        for item in INVALID_PLANE_NUMERIC_VALUES
        if item[0] != "plane_number"
    ],
)
def test_update_orbital_plane_rejects_invalid_numeric_values(
    client,
    test_database: sessionmaker,
    field: str,
    value,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.patch(
        _plane_url(1),
        json={field: value},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field",
    [
        "raan_deg",
        "inclination_deg",
        "argument_of_perigee_deg",
        "mean_anomaly_offset_deg",
    ],
)
@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_update_orbital_plane_rejects_non_finite_floats(
    client,
    test_database: sessionmaker,
    field: str,
    value: str,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    with TestClient(
        app,
        raise_server_exceptions=False,
        headers=client.headers,
    ) as no_raise_client:
        response = no_raise_client.patch(
            _plane_url(1),
            content=(
                '{"'
                f'{field}":{value}'
                '}'
            ),
            headers={"content-type": "application/json"},
        )

    assert response.status_code == 422


def test_plane_number_is_unique_within_shell(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.post(
        _planes_url(),
        json={"plane_number": 1},
    )

    assert response.status_code == 409


def test_create_orbital_plane_integrity_conflict_returns_409(
    client,
    test_database: sessionmaker,
    monkeypatch,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise IntegrityError(
            "forced uniqueness conflict",
            {},
            Exception("forced uniqueness conflict"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = client.post(
        _planes_url(),
        json={"plane_number": 1},
    )

    assert response.status_code == 409

    monkeypatch.setattr(Session, "flush", original_flush)


def test_same_plane_number_is_allowed_in_different_shells(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        _add_shell(db, version, shell_id=2, name="Secondary")
        db.commit()

    first = client.post(
        _planes_url(shell_id=1),
        json={"plane_number": 1},
    )
    second = client.post(
        _planes_url(shell_id=2),
        json={"plane_number": 1},
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_non_consecutive_plane_numbers_are_allowed(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.post(
        _planes_url(),
        json={"plane_number": 7},
    )

    assert response.status_code == 201
    assert response.json()["plane_number"] == 7


def test_update_orbital_plane_changes_plane_number(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.patch(
        _plane_url(1),
        json={"plane_number": 7},
    )

    assert response.status_code == 200
    assert response.json()["plane_number"] == 7


def test_update_orbital_plane_rejects_duplicate_number(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        _add_plane(db, shell, plane_id=2, plane_number=2)
        db.commit()

    response = client.patch(
        _plane_url(2),
        json={"plane_number": 1},
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "status",
    ["announced", "planned", "operational", "superseded"],
)
def test_create_orbital_plane_rejects_non_draft_version(
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status=status)
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(
        _planes_url(),
        json={"plane_number": 1},
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "status",
    ["announced", "planned", "operational", "superseded"],
)
def test_update_orbital_plane_rejects_non_draft_version(
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status=status)
        shell = _add_shell(db, version, shell_id=1, name="Primary")
        _add_plane(db, shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.patch(
        _plane_url(1),
        json={"notes": "Changed"},
    )

    assert response.status_code == 409


def test_update_orbital_plane_from_another_shell_returns_404(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        other_shell = _add_shell(
            db,
            version,
            shell_id=2,
            name="Secondary",
        )
        _add_plane(db, other_shell, plane_id=1, plane_number=1)
        db.commit()

    response = client.patch(
        _plane_url(1, shell_id=1),
        json={"notes": "Changed"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Orbital plane not found"}


def test_update_orbital_plane_returns_404_for_unknown_plane(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.patch(
        _plane_url(999),
        json={"notes": "Changed"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Orbital plane not found"}


def test_create_orbital_plane_returns_404_for_unknown_constellation(
    client,
) -> None:
    response = client.post(
        "/api/constellations/unknown/"
        "architecture-versions/1/shells/1/planes",
        json={"plane_number": 1},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_create_orbital_plane_returns_404_for_unknown_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

    response = client.post(
        _planes_url(version_id=999),
        json={"plane_number": 1},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_create_orbital_plane_returns_404_for_unknown_shell(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_constellation_and_version(db, status="draft")
        db.commit()

    response = client.post(
        _planes_url(shell_id=999),
        json={"plane_number": 1},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Orbital shell not found"}


def test_get_orbital_planes_of_draft_are_admin_only_and_of_non_draft_public(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        draft_version = _add_constellation_and_version(
            db,
            status="draft",
        )
        draft_shell = _add_shell(
            db,
            draft_version,
            shell_id=1,
            name="Draft",
        )
        _add_plane(
            db,
            draft_shell,
            plane_id=1,
            plane_number=1,
        )
        db.commit()

    draft_response = read_client.get(_planes_url())
    if read_client.api == "public":
        # Planes of a draft version are admin-only (Phase 3.3E.9.4) and
        # answer exactly like a shell that does not exist.
        assert draft_response.status_code == 404
        assert draft_response.json() == {"detail": "Orbital shell not found"}
    else:
        assert draft_response.status_code == 200
        assert draft_response.json()[0]["plane_number"] == 1

    with test_database() as db:
        version = db.get(ArchitectureVersion, 1)
        assert version is not None
        version.status = "planned"
        db.commit()

    non_draft_response = read_client.get(_planes_url())
    assert non_draft_response.status_code == 200
    assert non_draft_response.json()[0]["plane_number"] == 1


def _load_migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "f1a2b3c4d5e6_add_unique_orbital_plane_number.py"
    )
    spec = importlib.util.spec_from_file_location(
        "orbital_plane_migration",
        migration_path,
    )
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_migration_stops_for_duplicate_plane_numbers() -> None:
    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE orbital_planes "
                "(shell_id INTEGER, plane_number INTEGER)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO orbital_planes "
                "(shell_id, plane_number) VALUES "
                "(1, 1), (1, 1)"
            )
        )

        migration = _load_migration()
        with pytest.raises(
            RuntimeError,
            match="duplicate plane number group",
        ):
            migration._ensure_plane_numbers_are_unique(connection)

    engine.dispose()


def test_migration_upgrade_and_downgrade_call_unique_constraint(
    monkeypatch,
) -> None:
    migration = _load_migration()
    calls = []
    bind = object()

    monkeypatch.setattr(
        migration,
        "_ensure_plane_numbers_are_unique",
        lambda _: None,
    )
    monkeypatch.setattr(
        migration,
        "op",
        SimpleNamespace(
            get_bind=lambda: bind,
            create_unique_constraint=lambda *args: calls.append(
                ("upgrade", args)
            ),
            drop_constraint=lambda *args, **kwargs: calls.append(
                ("downgrade", args, kwargs)
            ),
        ),
    )

    migration.upgrade()
    migration.downgrade()

    assert calls[0] == (
        "upgrade",
        (
            "uq_orbital_planes_shell_id_plane_number",
            "orbital_planes",
            ["shell_id", "plane_number"],
        ),
    )
    assert calls[1][0] == "downgrade"
    assert calls[1][1][0] == (
        "uq_orbital_planes_shell_id_plane_number"
    )


def _load_check_migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "a4b5c6d7e8f9_add_orbital_shell_plane_checks.py"
    )
    spec = importlib.util.spec_from_file_location(
        "orbital_check_migration",
        migration_path,
    )
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def _insert_plane_with_value(
    db,
    *,
    column: str,
    value,
    sql_type: str,
) -> None:
    if column == "plane_number":
        statement = (
            "INSERT INTO orbital_planes "
            "(shell_id, plane_number) VALUES "
            "(1, CAST(:value AS "
            f"{sql_type}))"
        )
    else:
        statement = (
            "INSERT INTO orbital_planes "
            "(shell_id, plane_number, "
            f"{column}) VALUES "
            "(1, 1, CAST(:value AS "
            f"{sql_type}))"
        )

    db.execute(
        text(statement),
        {"value": value},
    )


def test_postgres_plane_constraints_accept_valid_boundaries_and_nulls(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()
        db.execute(
            text(
                "INSERT INTO orbital_planes "
                "(shell_id, plane_number, raan_deg, inclination_deg, "
                "argument_of_perigee_deg, mean_anomaly_offset_deg, "
                "planned_satellite_count) "
                "VALUES (1, 1, 0, 180, 0, 0, 0)"
            )
        )
        db.execute(
            text(
                "INSERT INTO orbital_planes "
                "(shell_id, plane_number, raan_deg, inclination_deg, "
                "argument_of_perigee_deg, mean_anomaly_offset_deg, "
                "planned_satellite_count) "
                "VALUES (1, 2, NULL, NULL, NULL, NULL, NULL)"
            )
        )
        db.execute(
            text(
                "INSERT INTO orbital_planes "
                "(shell_id, plane_number, raan_deg, inclination_deg, "
                "argument_of_perigee_deg, mean_anomaly_offset_deg, "
                "planned_satellite_count) "
                "VALUES (1, 3, 359.999, 0, 359.999, 359.999, 0)"
            )
        )
        db.commit()

        assert db.query(OrbitalPlane).count() == 3


@pytest.mark.parametrize(
    ("column", "value", "sql_type"),
    [
        ("plane_number", "0", "integer"),
        ("plane_number", "-1", "integer"),
        ("raan_deg", "-0.1", "double precision"),
        ("raan_deg", "360", "double precision"),
        ("raan_deg", "NaN", "double precision"),
        ("raan_deg", "Infinity", "double precision"),
        ("raan_deg", "-Infinity", "double precision"),
        ("inclination_deg", "-0.1", "double precision"),
        ("inclination_deg", "180.1", "double precision"),
        ("inclination_deg", "NaN", "double precision"),
        ("inclination_deg", "Infinity", "double precision"),
        ("inclination_deg", "-Infinity", "double precision"),
        ("argument_of_perigee_deg", "-0.1", "double precision"),
        ("argument_of_perigee_deg", "360", "double precision"),
        ("argument_of_perigee_deg", "NaN", "double precision"),
        ("argument_of_perigee_deg", "Infinity", "double precision"),
        ("argument_of_perigee_deg", "-Infinity", "double precision"),
        ("mean_anomaly_offset_deg", "-0.1", "double precision"),
        ("mean_anomaly_offset_deg", "360", "double precision"),
        ("mean_anomaly_offset_deg", "NaN", "double precision"),
        ("mean_anomaly_offset_deg", "Infinity", "double precision"),
        ("mean_anomaly_offset_deg", "-Infinity", "double precision"),
        ("planned_satellite_count", "-1", "integer"),
    ],
)
def test_postgres_plane_constraints_reject_invalid_numeric_values(
    postgres_constraint_database,
    column: str,
    value: str,
    sql_type: str,
) -> None:
    with postgres_constraint_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()
        with pytest.raises(IntegrityError):
            _insert_plane_with_value(
                db,
                column=column,
                value=value,
                sql_type=sql_type,
            )
        db.rollback()


def test_postgres_plane_number_uniqueness_is_database_enforced(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        _add_shell(db, version, shell_id=2, name="Secondary")
        db.commit()
        db.execute(
            text(
                "INSERT INTO orbital_planes "
                "(shell_id, plane_number) "
                "VALUES (1, 1), (2, 1)"
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    "INSERT INTO orbital_planes "
                    "(shell_id, plane_number) "
                    "VALUES (1, 1)"
                )
            )
        db.rollback()


def test_check_migration_stops_for_invalid_existing_plane(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

        for constraint_name in PLANE_CHECK_NAMES:
            db.execute(
                text(
                    "ALTER TABLE orbital_planes "
                    f'DROP CONSTRAINT IF EXISTS "{constraint_name}"'
                )
            )
        db.commit()

        _insert_plane_with_value(
            db,
            column="plane_number",
            value="0",
            sql_type="integer",
        )
        db.commit()

        migration = _load_check_migration()
        with pytest.raises(
            RuntimeError,
            match="Cannot add ck_orbital_planes_plane_number",
        ):
            migration._ensure_existing_data_is_valid(db.connection())


def test_check_migration_stops_for_non_finite_existing_plane(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        version = _add_constellation_and_version(db, status="draft")
        _add_shell(db, version, shell_id=1, name="Primary")
        db.commit()

        for constraint_name in PLANE_CHECK_NAMES:
            db.execute(
                text(
                    "ALTER TABLE orbital_planes "
                    f'DROP CONSTRAINT IF EXISTS "{constraint_name}"'
                )
            )
        db.commit()

        _insert_plane_with_value(
            db,
            column="raan_deg",
            value="NaN",
            sql_type="double precision",
        )
        db.commit()

        migration = _load_check_migration()
        with pytest.raises(
            RuntimeError,
            match="Cannot add ck_orbital_planes_raan_deg",
        ):
            migration._ensure_existing_data_is_valid(db.connection())
