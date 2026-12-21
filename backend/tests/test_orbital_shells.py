import importlib.util
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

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


INVALID_NUMERIC_VALUES = [
    ("altitude_km", 0),
    ("altitude_km", -1),
    ("inclination_deg", -0.1),
    ("inclination_deg", 180.1),
    ("eccentricity", -0.1),
    ("eccentricity", 1),
    ("orbit_type", "A" * 51),
    ("plane_count", 0),
    ("plane_count", -1),
    ("plane_count", 1.5),
    ("satellites_per_plane", -1),
    ("satellites_per_plane", 1.5),
    ("planned_satellite_count", -1),
    ("planned_satellite_count", 1.5),
    ("raan_spacing_deg", -0.1),
    ("raan_spacing_deg", 360),
    ("mean_anomaly_spacing_deg", -0.1),
    ("mean_anomaly_spacing_deg", 360),
]

SHELL_CHECK_NAMES = (
    "ck_orbital_shells_altitude_km",
    "ck_orbital_shells_inclination_deg",
    "ck_orbital_shells_eccentricity",
    "ck_orbital_shells_plane_count",
    "ck_orbital_shells_satellites_per_plane",
    "ck_orbital_shells_planned_satellite_count",
    "ck_orbital_shells_raan_spacing_deg",
    "ck_orbital_shells_mean_anomaly_spacing_deg",
    "ck_orbital_shells_name_not_blank_and_trimmed",
)

PLANE_CHECK_NAMES = (
    "ck_orbital_planes_plane_number",
    "ck_orbital_planes_raan_deg",
    "ck_orbital_planes_inclination_deg",
    "ck_orbital_planes_argument_of_perigee_deg",
    "ck_orbital_planes_mean_anomaly_offset_deg",
    "ck_orbital_planes_planned_satellite_count",
)


def _add_version(
    db,
    *,
    status: str = "draft",
    version_id: int = 1,
) -> ArchitectureVersion:
    category = db.get(ConstellationCategory, 1)
    if category is None:
        category = ConstellationCategory(
            id=1,
            name="Communication",
            slug="communication",
        )
        db.add(category)

    constellation = db.get(Constellation, 1)
    if constellation is None:
        constellation = Constellation(
            id=1,
            name="Test constellation",
            slug="test-constellation",
            operator=None,
            description=None,
            category=category,
        )
        db.add(constellation)

    version = ArchitectureVersion(
        id=version_id,
        constellation=constellation,
        name=f"Architecture {version_id}",
        status=status,
        valid_from=datetime(2026, 1, 1),
        valid_until=datetime(2027, 1, 1),
        notes=None,
    )
    db.add(version)
    db.flush()
    return version


def _shells_url(version_id: int = 1) -> str:
    return (
        "/api/constellations/test-constellation/"
        f"architecture-versions/{version_id}/shells"
    )


def _shell_url(
    shell_id: int,
    *,
    version_id: int = 1,
) -> str:
    return f"{_shells_url(version_id)}/{shell_id}"


def _add_shell(db, version: ArchitectureVersion) -> OrbitalShell:
    shell = OrbitalShell(
        id=1,
        architecture_version=version,
        name="Existing",
        altitude_km=550.0,
        inclination_deg=53.0,
        eccentricity=0.0,
        orbit_type="circular",
        plane_count=2,
        satellites_per_plane=10,
        planned_satellite_count=20,
        raan_spacing_deg=180.0,
        mean_anomaly_spacing_deg=36.0,
        notes="Existing notes",
    )
    db.add(shell)
    db.flush()
    return shell


def test_create_orbital_shell_with_name_only(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(
        _shells_url(),
        json={"name": "Primary"},
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "architecture_version_id": 1,
        "name": "Primary",
        "altitude_km": None,
        "inclination_deg": None,
        "eccentricity": None,
        "orbit_type": None,
        "plane_count": None,
        "satellites_per_plane": None,
        "planned_satellite_count": None,
        "raan_spacing_deg": None,
        "mean_anomaly_spacing_deg": None,
        "notes": None,
    }


def test_create_orbital_shell_with_all_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(
        _shells_url(),
        json={
            "name": "Primary",
            "altitude_km": 550.0,
            "inclination_deg": 53.0,
            "eccentricity": 0.0,
            "orbit_type": "circular",
            "plane_count": 2,
            "satellites_per_plane": 10,
            "planned_satellite_count": 20,
            "raan_spacing_deg": 180.0,
            "mean_anomaly_spacing_deg": 36.0,
            "notes": "Primary shell.",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "architecture_version_id": 1,
        "name": "Primary",
        "altitude_km": 550.0,
        "inclination_deg": 53.0,
        "eccentricity": 0.0,
        "orbit_type": "circular",
        "plane_count": 2,
        "satellites_per_plane": 10,
        "planned_satellite_count": 20,
        "raan_spacing_deg": 180.0,
        "mean_anomaly_spacing_deg": 36.0,
        "notes": "Primary shell.",
    }


def test_create_orbital_shell_accepts_inclusive_boundaries_and_zero_counts(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(
        _shells_url(),
        json={
            "name": "Boundary",
            "altitude_km": 0.1,
            "inclination_deg": 180,
            "eccentricity": 0,
            "plane_count": 1,
            "satellites_per_plane": 0,
            "planned_satellite_count": 0,
            "raan_spacing_deg": 0,
            "mean_anomaly_spacing_deg": 0,
        },
    )

    assert response.status_code == 201
    assert response.json()["inclination_deg"] == 180
    assert response.json()["satellites_per_plane"] == 0
    assert response.json()["planned_satellite_count"] == 0
    assert response.json()["raan_spacing_deg"] == 0
    assert response.json()["mean_anomaly_spacing_deg"] == 0


def test_create_orbital_shell_trims_name(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(
        _shells_url(),
        json={"name": "  Primary  "},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Primary"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": "A" * 151},
        {"name": "Primary", "unknown": "value"},
    ],
)
def test_create_orbital_shell_rejects_invalid_name_or_extra_field(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(_shells_url(), json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    INVALID_NUMERIC_VALUES,
)
def test_create_orbital_shell_rejects_invalid_numeric_values(
    client,
    test_database: sessionmaker,
    field: str,
    value,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(
        _shells_url(),
        json={"name": "Primary", field: value},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field",
    [
        "altitude_km",
        "inclination_deg",
        "eccentricity",
        "raan_spacing_deg",
        "mean_anomaly_spacing_deg",
    ],
)
@pytest.mark.parametrize(
    "value",
    ["NaN", "Infinity", "-Infinity"],
)
def test_create_orbital_shell_rejects_non_finite_floats(
    client,
    test_database: sessionmaker,
    field: str,
    value: str,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    with TestClient(
        app,
        raise_server_exceptions=False,
        headers=client.headers,
    ) as no_raise_client:
        response = no_raise_client.post(
            _shells_url(),
            content=(
                '{"name":"Primary","'
                f'{field}":{value}'
                '}'
            ),
            headers={"content-type": "application/json"},
        )

    assert response.status_code == 422


def test_update_orbital_shell_changes_only_sent_fields(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_version(db)
        _add_shell(db, version)
        db.commit()

    response = client.patch(
        _shell_url(1),
        json={"altitude_km": 600.0},
    )

    assert response.status_code == 200
    assert response.json()["altitude_km"] == 600.0
    assert response.json()["name"] == "Existing"
    assert response.json()["inclination_deg"] == 53.0
    assert response.json()["plane_count"] == 2
    assert response.json()["notes"] == "Existing notes"


def test_update_orbital_shell_trims_name(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_version(db)
        _add_shell(db, version)
        db.commit()

    response = client.patch(
        _shell_url(1),
        json={"name": "  Updated  "},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated"


def test_update_orbital_shell_can_set_optional_fields_to_null(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_version(db)
        _add_shell(db, version)
        db.commit()

    response = client.patch(
        _shell_url(1),
        json={
            "altitude_km": None,
            "inclination_deg": None,
            "eccentricity": None,
            "orbit_type": None,
            "plane_count": None,
            "satellites_per_plane": None,
            "planned_satellite_count": None,
            "raan_spacing_deg": None,
            "mean_anomaly_spacing_deg": None,
            "notes": None,
        },
    )

    assert response.status_code == 200
    assert response.json()["altitude_km"] is None
    assert response.json()["inclination_deg"] is None
    assert response.json()["eccentricity"] is None
    assert response.json()["orbit_type"] is None
    assert response.json()["plane_count"] is None
    assert response.json()["satellites_per_plane"] is None
    assert response.json()["planned_satellite_count"] is None
    assert response.json()["raan_spacing_deg"] is None
    assert response.json()["mean_anomaly_spacing_deg"] is None
    assert response.json()["notes"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"unknown": "value"},
        {"name": None},
        {"name": "   "},
    ],
)
def test_update_orbital_shell_rejects_invalid_patch(
    client,
    test_database: sessionmaker,
    payload,
) -> None:
    with test_database() as db:
        version = _add_version(db)
        _add_shell(db, version)
        db.commit()

    response = client.patch(_shell_url(1), json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    INVALID_NUMERIC_VALUES,
)
def test_update_orbital_shell_rejects_invalid_numeric_values(
    client,
    test_database: sessionmaker,
    field: str,
    value,
) -> None:
    with test_database() as db:
        version = _add_version(db)
        _add_shell(db, version)
        db.commit()

    response = client.patch(
        _shell_url(1),
        json={field: value},
    )

    assert response.status_code == 422


def test_shell_name_is_unique_within_architecture_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    first = client.post(_shells_url(), json={"name": "Primary"})
    duplicate = client.post(_shells_url(), json={"name": " Primary "})

    assert first.status_code == 201
    assert duplicate.status_code == 409


def test_update_orbital_shell_rejects_duplicate_name(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_version(db)
        first = _add_shell(db, version)
        second = OrbitalShell(
            id=2,
            architecture_version=version,
            name="Second",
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
        db.add(second)
        duplicate_name = first.name
        second_shell_id = second.id
        db.commit()

    response = client.patch(
        _shell_url(second_shell_id),
        json={"name": duplicate_name},
    )

    assert response.status_code == 409


def test_same_shell_name_is_allowed_in_another_architecture_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db, version_id=1)
        _add_version(db, version_id=2)
        db.commit()

    first = client.post(_shells_url(1), json={"name": "Primary"})
    second = client.post(_shells_url(2), json={"name": "Primary"})

    assert first.status_code == 201
    assert second.status_code == 201


@pytest.mark.parametrize(
    "status",
    ["announced", "planned", "operational", "superseded"],
)
def test_create_orbital_shell_rejects_non_draft_version(
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        _add_version(db, status=status)
        db.commit()

    response = client.post(
        _shells_url(),
        json={"name": "Primary"},
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "status",
    ["announced", "planned", "operational", "superseded"],
)
def test_update_orbital_shell_rejects_non_draft_version(
    client,
    test_database: sessionmaker,
    status: str,
) -> None:
    with test_database() as db:
        version = _add_version(db, status=status)
        _add_shell(db, version)
        db.commit()

    response = client.patch(
        _shell_url(1),
        json={"notes": "Changed"},
    )

    assert response.status_code == 409


def test_update_orbital_shell_from_another_version_returns_404(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version_one = _add_version(db, version_id=1)
        version_two = _add_version(db, version_id=2)
        shell = _add_shell(db, version_two)
        shell.id = 1
        version_id = version_one.id
        db.commit()

    response = client.patch(
        _shell_url(1, version_id=version_id),
        json={"notes": "Changed"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Orbital shell not found"}


def test_create_orbital_shell_returns_404_for_unknown_constellation(
    client,
) -> None:
    response = client.post(
        "/api/constellations/unknown/"
        "architecture-versions/1/shells",
        json={"name": "Primary"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_create_orbital_shell_returns_404_for_unknown_version(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        _add_version(db)
        db.commit()

    response = client.post(
        _shells_url(999),
        json={"name": "Primary"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_get_orbital_shells_still_returns_non_draft_version(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        version = _add_version(db, status="planned")
        _add_shell(db, version)
        db.commit()

    response = read_client.get(_shells_url())

    assert response.status_code == 200
    assert response.json()[0]["name"] == "Existing"


def _load_migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "e7f3a9b2c1d4_add_unique_orbital_shell_name.py"
    )
    spec = importlib.util.spec_from_file_location(
        "orbital_shell_migration",
        migration_path,
    )
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_migration_stops_for_duplicate_shell_names() -> None:
    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE orbital_shells "
                "(architecture_version_id INTEGER, name TEXT)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO orbital_shells "
                "(architecture_version_id, name) VALUES "
                "(1, 'Primary'), (1, 'Primary')"
            )
        )

        migration = _load_migration()
        with pytest.raises(
            RuntimeError,
            match="duplicate shell name group",
        ):
            migration._ensure_shell_names_are_unique(connection)

    engine.dispose()


def test_migration_upgrade_and_downgrade_call_unique_constraint(
    monkeypatch,
) -> None:
    migration = _load_migration()
    calls = []
    bind = object()

    monkeypatch.setattr(
        migration,
        "_ensure_shell_names_are_unique",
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
            "uq_orbital_shells_architecture_version_id_name",
            "orbital_shells",
            ["architecture_version_id", "name"],
        ),
    )
    assert calls[1][0] == "downgrade"
    assert calls[1][1][0] == (
        "uq_orbital_shells_architecture_version_id_name"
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


def _drop_orbital_check_constraints(db) -> None:
    for constraint_name in SHELL_CHECK_NAMES:
        db.execute(
            text(
                "ALTER TABLE orbital_shells "
                f'DROP CONSTRAINT IF EXISTS "{constraint_name}"'
            )
        )
    for constraint_name in PLANE_CHECK_NAMES:
        db.execute(
            text(
                "ALTER TABLE orbital_planes "
                f'DROP CONSTRAINT IF EXISTS "{constraint_name}"'
            )
        )
    db.commit()


def _insert_shell_with_value(
    db,
    *,
    column: str,
    value,
    sql_type: str,
    name: str = "Valid",
) -> None:
    db.execute(
        text(
            "INSERT INTO orbital_shells "
            "(architecture_version_id, name, "
            f"{column}) VALUES "
            "(1, :name, CAST(:value AS "
            f"{sql_type}))"
        ),
        {"name": name, "value": value},
    )


def test_postgres_shell_constraints_accept_valid_boundaries_and_nulls(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        _add_version(db)
        db.commit()
        db.execute(
            text(
                "INSERT INTO orbital_shells "
                "(architecture_version_id, name, altitude_km, "
                "inclination_deg, eccentricity, plane_count, "
                "satellites_per_plane, planned_satellite_count, "
                "raan_spacing_deg, mean_anomaly_spacing_deg) "
                "VALUES (1, 'Valid', 0.1, 180, 0, 1, 0, 0, 0, 0)"
            )
        )
        db.execute(
            text(
                "INSERT INTO orbital_shells "
                "(architecture_version_id, name, altitude_km, "
                "inclination_deg, eccentricity, plane_count, "
                "satellites_per_plane, planned_satellite_count, "
                "raan_spacing_deg, mean_anomaly_spacing_deg) "
                "VALUES (1, 'Nulls', NULL, NULL, NULL, NULL, "
                "NULL, NULL, NULL, NULL)"
            )
        )
        db.execute(
            text(
                "INSERT INTO orbital_shells "
                "(architecture_version_id, name, altitude_km, "
                "inclination_deg, eccentricity, plane_count, "
                "satellites_per_plane, planned_satellite_count, "
                "raan_spacing_deg, mean_anomaly_spacing_deg) "
                "VALUES (1, 'Upper', 0.1, 0, 0.999, 1, 0, 0, "
                "359.999, 359.999)"
            )
        )
        db.commit()

        assert db.query(OrbitalShell).count() == 3


@pytest.mark.parametrize(
    ("column", "value", "sql_type"),
    [
        ("altitude_km", "0", "double precision"),
        ("altitude_km", "-1", "double precision"),
        ("altitude_km", "NaN", "double precision"),
        ("altitude_km", "Infinity", "double precision"),
        ("altitude_km", "-Infinity", "double precision"),
        ("inclination_deg", "-0.1", "double precision"),
        ("inclination_deg", "180.1", "double precision"),
        ("inclination_deg", "NaN", "double precision"),
        ("inclination_deg", "Infinity", "double precision"),
        ("inclination_deg", "-Infinity", "double precision"),
        ("eccentricity", "-0.1", "double precision"),
        ("eccentricity", "1", "double precision"),
        ("eccentricity", "NaN", "double precision"),
        ("eccentricity", "Infinity", "double precision"),
        ("eccentricity", "-Infinity", "double precision"),
        ("plane_count", "0", "integer"),
        ("plane_count", "-1", "integer"),
        ("satellites_per_plane", "-1", "integer"),
        ("planned_satellite_count", "-1", "integer"),
        ("raan_spacing_deg", "-0.1", "double precision"),
        ("raan_spacing_deg", "360", "double precision"),
        ("raan_spacing_deg", "NaN", "double precision"),
        ("raan_spacing_deg", "Infinity", "double precision"),
        ("raan_spacing_deg", "-Infinity", "double precision"),
        ("mean_anomaly_spacing_deg", "-0.1", "double precision"),
        ("mean_anomaly_spacing_deg", "360", "double precision"),
        ("mean_anomaly_spacing_deg", "NaN", "double precision"),
        ("mean_anomaly_spacing_deg", "Infinity", "double precision"),
        ("mean_anomaly_spacing_deg", "-Infinity", "double precision"),
    ],
)
def test_postgres_shell_constraints_reject_invalid_numeric_values(
    postgres_constraint_database,
    column: str,
    value: str,
    sql_type: str,
) -> None:
    with postgres_constraint_database() as db:
        _add_version(db)
        db.commit()
        with pytest.raises(IntegrityError):
            _insert_shell_with_value(
                db,
                column=column,
                value=value,
                sql_type=sql_type,
            )
        db.rollback()


@pytest.mark.parametrize("name", ["", "   ", " Primary "])
def test_postgres_shell_name_constraint_rejects_blank_or_untrimmed(
    postgres_constraint_database,
    name: str,
) -> None:
    with postgres_constraint_database() as db:
        _add_version(db)
        db.commit()
        with pytest.raises(IntegrityError):
            _insert_shell_with_value(
                db,
                column="altitude_km",
                value="550",
                sql_type="double precision",
                name=name,
            )
        db.rollback()


def test_postgres_shell_name_uniqueness_is_database_enforced(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        _add_version(db, version_id=1)
        _add_version(db, version_id=2)
        db.commit()
        db.execute(
            text(
                "INSERT INTO orbital_shells "
                "(architecture_version_id, name) "
                "VALUES (1, 'Primary'), (2, 'Primary')"
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    "INSERT INTO orbital_shells "
                    "(architecture_version_id, name) "
                    "VALUES (1, 'Primary')"
                )
            )
        db.rollback()


def test_check_migration_upgrade_downgrade_preserves_shell_and_plane(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        version = _add_version(db)
        shell = _add_shell(db, version)
        db.add(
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
            )
        )
        db.commit()

        _drop_orbital_check_constraints(db)
        migration = _load_check_migration()
        migration.op = Operations(
            MigrationContext.configure(db.connection())
        )
        migration.upgrade()

        constraint_names = {
            row[0]
            for row in db.execute(
                text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conname LIKE 'ck_orbital_%' "
                    "AND connamespace = current_schema()::regnamespace"
                )
            )
        }
        assert set(SHELL_CHECK_NAMES).issubset(constraint_names)
        assert set(PLANE_CHECK_NAMES).issubset(constraint_names)
        assert db.query(OrbitalShell).count() == 1
        assert db.query(OrbitalPlane).count() == 1

        migration.downgrade()
        remaining = db.execute(
            text(
                "SELECT conname FROM pg_constraint "
                "WHERE conname LIKE 'ck_orbital_%' "
                "AND connamespace = current_schema()::regnamespace"
            )
        ).fetchall()
        assert remaining == []


def test_check_migration_stops_for_invalid_existing_shell(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        _add_version(db)
        db.commit()
        _drop_orbital_check_constraints(db)
        _insert_shell_with_value(
            db,
            column="altitude_km",
            value="-1",
            sql_type="double precision",
        )
        db.commit()

        migration = _load_check_migration()
        with pytest.raises(
            RuntimeError,
            match="Cannot add ck_orbital_shells_altitude_km",
        ):
            migration._ensure_existing_data_is_valid(db.connection())


def test_check_migration_stops_for_untrimmed_existing_shell_name(
    postgres_constraint_database,
) -> None:
    with postgres_constraint_database() as db:
        _add_version(db)
        db.commit()
        _drop_orbital_check_constraints(db)
        db.execute(
            text(
                "INSERT INTO orbital_shells "
                "(architecture_version_id, name) "
                "VALUES (1, ' Primary ')"
            )
        )
        db.commit()

        migration = _load_check_migration()
        with pytest.raises(
            RuntimeError,
            match="ck_orbital_shells_name_not_blank_and_trimmed",
        ):
            migration._ensure_existing_data_is_valid(db.connection())
