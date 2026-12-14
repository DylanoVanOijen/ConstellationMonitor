import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, delete, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import DATABASE_URL, Base
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)
from app.models.satellite import (
    Satellite,
    SatelliteAssignment,
)
from app.models.source import Source


@pytest.fixture
def postgres_assignment_database():
    schema_name = f"assignment_test_{uuid4().hex}"
    admin_engine = create_engine(DATABASE_URL)

    with admin_engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        connection.execute(
            text(f'CREATE SCHEMA "{schema_name}"')
        )

    schema_engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-csearch_path={schema_name}"},
    )

    try:
        Base.metadata.create_all(bind=schema_engine)
        session_factory = sessionmaker(bind=schema_engine)
        yield session_factory
    finally:
        schema_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(
                text(f'DROP SCHEMA "{schema_name}" CASCADE')
            )
        admin_engine.dispose()


def _add_constellation_and_version(db) -> ArchitectureVersion:
    category = ConstellationCategory(
        id=1,
        name="Communication",
        slug="communication",
    )
    constellation = Constellation(
        id=1,
        name="Test constellation",
        slug="test-constellation",
        operator=None,
        description=None,
        category=category,
    )
    version = ArchitectureVersion(
        id=1,
        constellation=constellation,
        name="Test architecture",
        status="planned",
        valid_from=None,
        valid_until=None,
        notes=None,
    )
    db.add_all([category, constellation, version])
    db.flush()
    return version


def _add_shell(db, version, shell_id: int) -> OrbitalShell:
    shell = OrbitalShell(
        id=shell_id,
        architecture_version=version,
        name=f"Shell {shell_id}",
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
    plane_id: int,
) -> OrbitalPlane:
    plane = OrbitalPlane(
        id=plane_id,
        shell=shell,
        plane_number=plane_id,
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


def _add_satellite(db, satellite_id: int) -> Satellite:
    satellite = Satellite(
        id=satellite_id,
        norad_catalog_id=None,
        name=f"Satellite {satellite_id}",
        international_designator=None,
        object_type=None,
        launch_date=None,
        decay_date=None,
    )
    db.add(satellite)
    db.flush()
    return satellite


def _add_source(db) -> Source:
    source = Source(
        name="Operator publication",
        source_type="official",
        url=None,
        description=None,
    )
    db.add(source)
    db.flush()
    return source


def _assignment(
    *,
    satellite: Satellite,
    shell: OrbitalShell,
    plane: OrbitalPlane | None = None,
    certainty: str = "unknown",
    status: str = "historical",
    valid_from: datetime = datetime(
        2025,
        1,
        1,
        tzinfo=timezone.utc,
    ),
    valid_until: datetime | None = None,
    source_id: int | None = None,
    assignment_method: str | None = None,
) -> SatelliteAssignment:
    return SatelliteAssignment(
        satellite=satellite,
        shell=shell,
        plane=plane,
        status=status,
        valid_from=valid_from,
        valid_until=valid_until,
        notes=None,
        certainty=certainty,
        source_id=source_id,
        assignment_method=assignment_method,
    )


def test_shell_only_assignment_is_allowed(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                certainty="confirmed",
                assignment_method="manual",
            )
        )
        db.commit()

        assignment = db.query(SatelliteAssignment).one()
        assert assignment.plane_id is None


def test_plane_from_same_shell_is_allowed(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        plane = _add_plane(db, shell, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                plane=plane,
                certainty="confirmed",
            )
        )
        db.commit()

        assert db.query(SatelliteAssignment).one().plane_id == 1


def test_plane_from_another_shell_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        other_shell = _add_shell(db, version, 2)
        other_plane = _add_plane(db, other_shell, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                plane=other_plane,
                certainty="confirmed",
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.parametrize(
    "certainty",
    ["confirmed", "inferred", "unknown"],
)
def test_supported_certainty_values_are_allowed(
    postgres_assignment_database,
    certainty: str,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                certainty=certainty,
            )
        )
        db.commit()

        assert db.query(SatelliteAssignment).one().certainty == certainty


def test_invalid_certainty_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                certainty="uncertain",
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.parametrize(
    "status",
    ["active", "historical", "tentative"],
)
def test_existing_status_values_are_preserved(
    postgres_assignment_database,
    status: str,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                status=status,
            )
        )
        db.commit()

        assert db.query(SatelliteAssignment).one().status == status


def test_external_import_requires_source(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                assignment_method="external_import",
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_manual_assignment_without_source_is_allowed(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                assignment_method="manual",
            )
        )
        db.commit()

        assignment = db.query(SatelliteAssignment).one()
        assert assignment.source_id is None


def test_external_import_with_source_is_allowed(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        source = _add_source(db)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                assignment_method="external_import",
                source_id=source.id,
            )
        )
        db.commit()

        assert db.query(SatelliteAssignment).one().source_id == source.id


def test_invalid_assignment_method_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                assignment_method="unknown",
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_created_at_default_is_timezone_aware(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
            )
        )
        db.commit()

        created_at = db.query(SatelliteAssignment).one().created_at
        assert created_at is not None
        assert created_at.tzinfo is not None


def test_invalid_validity_period_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2026,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_overlapping_assignments_are_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=datetime(
                    2026,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
            )
        )
        db.commit()

        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2025,
                    6,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_consecutive_half_open_assignments_are_allowed(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add_all([
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=datetime(
                    2026,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
            ),
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2026,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            ),
        ])
        db.commit()

        assert db.query(SatelliteAssignment).count() == 2


def test_two_open_assignments_are_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )
        db.commit()

        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2026,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_future_assignment_is_allowed(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2030,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )
        db.commit()

        assert db.query(SatelliteAssignment).count() == 1


def test_different_satellites_can_have_assignments(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite_one = _add_satellite(db, 1)
        satellite_two = _add_satellite(db, 2)
        db.add_all([
            _assignment(
                satellite=satellite_one,
                shell=shell,
            ),
            _assignment(
                satellite=satellite_two,
                shell=shell,
            ),
        ])
        db.commit()

        assert db.query(SatelliteAssignment).count() == 2


def test_deleting_linked_source_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        source = _add_source(db)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                assignment_method="external_import",
                source_id=source.id,
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(
                delete(Source).where(Source.id == source.id)
            )


def test_deleting_linked_satellite_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(
                delete(Satellite).where(
                    Satellite.id == satellite.id
                )
            )

        db.rollback()
        assert db.query(SatelliteAssignment).count() == 1


def test_deleting_linked_shell_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(
                delete(OrbitalShell).where(
                    OrbitalShell.id == shell.id
                )
            )

        db.rollback()
        assert db.query(SatelliteAssignment).count() == 1


def test_deleting_linked_plane_is_rejected(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        plane = _add_plane(db, shell, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _assignment(
                satellite=satellite,
                shell=shell,
                plane=plane,
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(
                delete(OrbitalPlane).where(
                    OrbitalPlane.id == plane.id
                )
            )


def test_migration_stops_for_existing_null_valid_from(
    postgres_assignment_database,
) -> None:
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "c2e7a5d9b1f3_extend_satellite_assignments.py"
    )
    spec = importlib.util.spec_from_file_location(
        "assignment_migration",
        migration_path,
    )
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        db.execute(
            text(
                "ALTER TABLE satellite_assignments "
                "ALTER COLUMN valid_from DROP NOT NULL"
            )
        )
        db.execute(
            text(
                "INSERT INTO satellite_assignments "
                "(satellite_id, shell_id, status, valid_from, "
                "valid_until, notes, plane_id, certainty, source_id, "
                "assignment_method, created_at) "
                "VALUES (:satellite_id, :shell_id, 'historical', "
                "NULL, NULL, NULL, NULL, 'unknown', NULL, NULL, NULL)"
            ),
            {
                "satellite_id": satellite.id,
                "shell_id": shell.id,
            },
        )
        db.commit()

        with pytest.raises(
            RuntimeError,
            match="valid_from NULL",
        ):
            migration._ensure_valid_from_is_populated(
                db.connection()
            )
