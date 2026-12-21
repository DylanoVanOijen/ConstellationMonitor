import importlib.util
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, delete, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.database import DATABASE_URL, Base
from app.database import get_db
from app.main import app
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
from app.models.satellite import SatelliteConstellationMembership
from app.models.source import Source
from app.schemas.satellite_assignment import (
    SatelliteAssignmentCreate,
    SatelliteAssignmentAdminResponse,
    SatelliteAssignmentPublicResponse,
)
from app.services.satellite_assignment_service import (
    AssignmentConflictError,
    AssignmentNotFoundError,
    AssignmentValidationError,
    SatelliteAssignmentService,
)

TEST_NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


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
        session_factory = sessionmaker(
            bind=schema_engine,
            expire_on_commit=False,
        )
        yield session_factory
    finally:
        schema_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(
                text(f'DROP SCHEMA "{schema_name}" CASCADE')
            )
        admin_engine.dispose()


@pytest.fixture
def assignment_api_client(postgres_assignment_database, authenticate_admin):
    def override_get_db():
        with postgres_assignment_database() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    headers = authenticate_admin(postgres_assignment_database)

    with TestClient(app, headers=headers) as client:
        yield client

    app.dependency_overrides.pop(get_db, None)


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
        2030,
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


def _create_data(
    *,
    shell_id: int,
    plane_id: int | None = None,
    status: str = "historical",
    valid_from: datetime = datetime(
        2026,
        1,
        1,
        tzinfo=timezone.utc,
    ),
    valid_until: datetime | None = None,
    certainty: str = "unknown",
    source_id: int | None = None,
    assignment_method: str = "manual",
    notes: str | None = None,
) -> SatelliteAssignmentCreate:
    return SatelliteAssignmentCreate(
        shell_id=shell_id,
        plane_id=plane_id,
        status=status,
        valid_from=valid_from,
        valid_until=valid_until,
        certainty=certainty,
        source_id=source_id,
        assignment_method=assignment_method,
        notes=notes,
    )


def test_create_schema_validates_period_and_external_import_source(
) -> None:
    with pytest.raises(ValidationError):
        _create_data(
            shell_id=1,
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

    with pytest.raises(ValidationError):
        _create_data(
            shell_id=1,
            assignment_method="external_import",
        )


def test_service_registers_first_shell_only_assignment(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        service = SatelliteAssignmentService(db)
        assignment = service.register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                certainty="confirmed",
                assignment_method="manual",
            ),
            now=TEST_NOW,
        )

        assert assignment.plane_id is None
        assert assignment.certainty == "confirmed"
        assert assignment.status == "historical"
        SatelliteAssignmentPublicResponse.model_validate(assignment)
        SatelliteAssignmentAdminResponse.model_validate(assignment)


def test_service_registers_assignment_with_valid_plane(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        plane = _add_plane(db, shell, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        assignment = SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                plane_id=plane.id,
                certainty="confirmed",
            ),
            now=TEST_NOW,
        )

        assert assignment.plane_id == plane.id


def test_service_rejects_unknown_satellite(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        db.commit()

        with pytest.raises(AssignmentNotFoundError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                999,
                _create_data(shell_id=shell.id),
                now=TEST_NOW,
            )


def test_service_rejects_unknown_shell(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        satellite = _add_satellite(db, 1)
        db.commit()

        with pytest.raises(AssignmentNotFoundError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(shell_id=999),
                now=TEST_NOW,
            )


def test_service_rejects_unknown_plane(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        with pytest.raises(AssignmentNotFoundError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    plane_id=999,
                ),
                now=TEST_NOW,
            )


def test_service_rejects_unknown_source(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        with pytest.raises(AssignmentNotFoundError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    source_id=999,
                    assignment_method="external_import",
                ),
                now=TEST_NOW,
            )


def test_service_rejects_plane_from_another_shell(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        other_shell = _add_shell(db, version, 2)
        plane = _add_plane(db, other_shell, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        with pytest.raises(AssignmentValidationError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    plane_id=plane.id,
                ),
                now=TEST_NOW,
            )


def test_service_current_transition_closes_existing_assignment(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        old_assignment = _assignment(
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
        db.add(old_assignment)
        db.commit()

        new_assignment = SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                valid_from=datetime(
                    2026,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                certainty="confirmed",
            ),
            now=TEST_NOW,
        )

        db.refresh(old_assignment)
        assert old_assignment.valid_until == datetime(
            2026,
            1,
            1,
            tzinfo=timezone.utc,
        )
        assert new_assignment.valid_from == datetime(
            2026,
            1,
            1,
            tzinfo=timezone.utc,
        )
        assert db.query(SatelliteAssignment).count() == 2


def test_service_rejects_past_valid_from(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        with pytest.raises(AssignmentValidationError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2025,
                        1,
                        1,
                        tzinfo=timezone.utc,
                    ),
                ),
                now=TEST_NOW,
            )

        assert db.query(SatelliteAssignment).count() == 0


def test_service_rejects_historical_period_before_existing(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        existing = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                2025,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=datetime(
                2025,
                6,
                1,
                tzinfo=timezone.utc,
            ),
        )
        db.add(existing)
        db.commit()

        with pytest.raises(AssignmentValidationError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2024,
                        1,
                        1,
                        tzinfo=timezone.utc,
                    ),
                    valid_until=datetime(
                        2024,
                        12,
                        31,
                        tzinfo=timezone.utc,
                    ),
                ),
                now=TEST_NOW,
            )

        db.refresh(existing)
        assert existing.valid_until == datetime(
            2025,
            6,
            1,
            tzinfo=timezone.utc,
        )
        assert db.query(SatelliteAssignment).count() == 1


def test_service_rejects_historical_period_between_existing(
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
                    2025,
                    6,
                    1,
                    tzinfo=timezone.utc,
                ),
            ),
            _assignment(
                satellite=satellite,
                shell=shell,
                valid_from=datetime(
                    2025,
                    7,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=datetime(
                    2025,
                    8,
                    1,
                    tzinfo=timezone.utc,
                ),
            ),
        ])
        db.commit()

        with pytest.raises(AssignmentValidationError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2025,
                        6,
                        1,
                        tzinfo=timezone.utc,
                    ),
                    valid_until=datetime(
                        2025,
                        7,
                        1,
                        tzinfo=timezone.utc,
                    ),
                ),
                now=TEST_NOW,
            )

        assert db.query(SatelliteAssignment).count() == 2


def test_service_does_not_modify_existing_historical_assignment(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        historical = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                2025,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=datetime(
                2025,
                6,
                1,
                tzinfo=timezone.utc,
            ),
        )
        db.add(historical)
        db.commit()

        SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                valid_from=TEST_NOW,
                certainty="confirmed",
            ),
            now=TEST_NOW,
        )

        db.refresh(historical)
        assert historical.valid_until == datetime(
            2025,
            6,
            1,
            tzinfo=timezone.utc,
        )
        assert db.query(SatelliteAssignment).count() == 2


def test_service_future_assignment_closes_current_at_future_start(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        current_assignment = _assignment(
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
        db.add(current_assignment)
        db.commit()

        future_start = datetime(
            2030,
            1,
            1,
            tzinfo=timezone.utc,
        )
        SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                valid_from=future_start,
                certainty="confirmed",
            ),
            now=TEST_NOW,
        )

        db.refresh(current_assignment)
        assert current_assignment.valid_until == future_start


def test_service_rejects_overlapping_future_assignment(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        existing = _assignment(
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
        db.add(existing)
        db.commit()

        with pytest.raises(AssignmentConflictError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2031,
                        1,
                        1,
                        tzinfo=timezone.utc,
                    ),
                    certainty="confirmed",
                ),
                now=TEST_NOW,
            )

        db.refresh(existing)
        assert existing.valid_until is None


def test_service_rolls_back_when_new_assignment_insert_fails(
    postgres_assignment_database,
    monkeypatch,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        existing = _assignment(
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
        db.add(existing)
        db.commit()

        original_flush = db.flush

        def fail_flush() -> None:
            if any(
                isinstance(obj, SatelliteAssignment)
                for obj in db.new
            ):
                raise RuntimeError("forced insert failure")
            original_flush()

        monkeypatch.setattr(db, "flush", fail_flush)

        with pytest.raises(RuntimeError, match="forced insert failure"):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2026,
                        1,
                        1,
                        tzinfo=timezone.utc,
                    ),
                ),
                now=TEST_NOW,
            )

        monkeypatch.setattr(db, "flush", original_flush)
        assert not db.in_transaction()

        with postgres_assignment_database() as check_db:
            persisted_existing = check_db.get(
                SatelliteAssignment,
                existing.id,
            )
            assert persisted_existing is not None
            assert persisted_existing.valid_until is None
            assert check_db.query(SatelliteAssignment).count() == 1


def test_service_success_with_caller_transaction_can_be_rolled_back(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        outer_transaction = db.begin()
        assignment = SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                valid_from=TEST_NOW,
            ),
            now=TEST_NOW,
        )
        assert db.in_transaction()
        assert db.query(SatelliteAssignment).count() == 1
        assignment_id = assignment.id

        outer_transaction.rollback()
        assert not db.in_transaction()

    with postgres_assignment_database() as check_db:
        assert check_db.get(
            SatelliteAssignment,
            assignment_id,
        ) is None


def test_service_error_keeps_caller_transaction_usable(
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

        outer_transaction = db.begin()

        with pytest.raises(AssignmentConflictError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2031,
                        1,
                        1,
                        tzinfo=timezone.utc,
                    ),
                ),
                now=TEST_NOW,
            )

        assert db.in_transaction()
        assert db.query(SatelliteAssignment).count() == 1

        outer_transaction.rollback()
        assert not db.in_transaction()


@pytest.mark.parametrize(
    "pending_kind",
    ["new", "dirty", "deleted"],
)
def test_service_rejects_pending_caller_state(
    postgres_assignment_database,
    pending_kind: str,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        outer_transaction = db.begin()

        if pending_kind == "new":
            pending = Satellite(
                id=2,
                name="Pending satellite",
            )
            db.add(pending)
            pending_state = db.new
        elif pending_kind == "dirty":
            satellite.name = "Changed satellite"
            pending_state = db.dirty
        else:
            db.delete(satellite)
            pending_state = db.deleted

        assert pending_state

        with pytest.raises(
            AssignmentValidationError,
            match="Caller session has pending changes",
        ):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=TEST_NOW,
                ),
                now=TEST_NOW,
            )

        assert db.in_transaction()
        assert pending_state
        db.connection().exec_driver_sql("SELECT 1")
        outer_transaction.rollback()
        assert not db.in_transaction()


def test_service_normal_session_commits(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as setup_db:
        version = _add_constellation_and_version(setup_db)
        shell = _add_shell(setup_db, version, 1)
        satellite = _add_satellite(setup_db, 1)
        setup_db.commit()

        with postgres_assignment_database() as db:
            assert not db.in_transaction()
            assignment = SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=TEST_NOW,
                ),
                now=TEST_NOW,
            )
            assignment_id = assignment.id
            assert not db.in_transaction()

    with postgres_assignment_database() as check_db:
        assert check_db.get(
            SatelliteAssignment,
            assignment_id,
        ) is not None


def test_service_maps_database_constraint_error(
    postgres_assignment_database,
    monkeypatch,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        existing = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                2030,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=datetime(
                2031,
                1,
                1,
                tzinfo=timezone.utc,
            ),
        )
        db.add(existing)
        db.commit()

        monkeypatch.setattr(
            SatelliteAssignmentService,
            "_intervals_overlap",
            staticmethod(lambda *args: False),
        )

        with pytest.raises(AssignmentConflictError):
            SatelliteAssignmentService(
                db
            ).register_assignment(
                satellite.id,
                _create_data(
                    shell_id=shell.id,
                    valid_from=datetime(
                        2030,
                        6,
                        1,
                        tzinfo=timezone.utc,
                    ),
                    valid_until=datetime(
                        2031,
                        6,
                        1,
                        tzinfo=timezone.utc,
                    ),
                ),
                now=TEST_NOW,
            )

        assert not db.in_transaction()

        with postgres_assignment_database() as check_db:
            persisted_existing = check_db.get(
                SatelliteAssignment,
                existing.id,
            )
            assert persisted_existing is not None
            assert persisted_existing.valid_until == datetime(
                2031,
                1,
                1,
                tzinfo=timezone.utc,
            )
            assert check_db.query(SatelliteAssignment).count() == 1


def test_service_allows_consecutive_half_open_intervals(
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
                valid_until=datetime(
                    2031,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
            )
        )
        db.commit()

        SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                valid_from=datetime(
                    2031,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=datetime(
                    2032,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
            ),
            now=TEST_NOW,
        )

        assert db.query(SatelliteAssignment).count() == 2


def test_concurrent_overlapping_registrations_are_safe(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

    barrier = Barrier(2)

    def register() -> str:
        with postgres_assignment_database() as db:
            barrier.wait(timeout=10)
            try:
                SatelliteAssignmentService(
                    db
                ).register_assignment(
                    satellite.id,
                    _create_data(
                        shell_id=shell.id,
                        valid_from=datetime(
                            2030,
                            1,
                            1,
                            tzinfo=timezone.utc,
                        ),
                        valid_until=datetime(
                            2031,
                            1,
                            1,
                            tzinfo=timezone.utc,
                        ),
                    ),
                    now=TEST_NOW,
                )
            except AssignmentConflictError:
                return "conflict"
            return "success"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(lambda _: register(), range(2))
        )

    assert sorted(results) == ["conflict", "success"]

    with postgres_assignment_database() as check_db:
        assert check_db.query(
            SatelliteAssignment
        ).count() == 1


def test_service_does_not_create_membership_or_operational_status(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

        assignment = SatelliteAssignmentService(
            db
        ).register_assignment(
            satellite.id,
            _create_data(
                shell_id=shell.id,
                status="tentative",
                certainty="inferred",
            ),
            now=TEST_NOW,
        )

        assert assignment.status == "tentative"
        assert db.query(
            SatelliteConstellationMembership
        ).count() == 0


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


def _load_plane_number_migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "f1a2b3c4d5e6_add_unique_orbital_plane_number.py"
    )
    spec = importlib.util.spec_from_file_location(
        "plane_number_migration",
        migration_path,
    )
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_plane_number_migration_stops_for_duplicates(
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        _add_plane(db, shell, 1)
        db.commit()

        db.execute(
            text(
                "ALTER TABLE orbital_planes "
                "DROP CONSTRAINT "
                "uq_orbital_planes_shell_id_plane_number"
            )
        )
        db.commit()

        duplicate = _add_plane(db, shell, 2)
        duplicate.plane_number = 1
        db.commit()

        migration = _load_plane_number_migration()
        with pytest.raises(
            RuntimeError,
            match="duplicate plane number group",
        ):
            migration._ensure_plane_numbers_are_unique(
                db.connection()
            )


def test_plane_number_migration_preserves_assignment_data(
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

        db.execute(
            text(
                "ALTER TABLE orbital_planes "
                "DROP CONSTRAINT "
                "uq_orbital_planes_shell_id_plane_number"
            )
        )
        db.commit()

        migration = _load_plane_number_migration()
        migration.op = Operations(
            MigrationContext.configure(db.connection())
        )

        migration.upgrade()
        assert db.query(OrbitalPlane).count() == 1
        assert db.query(SatelliteAssignment).count() == 1
        assert db.query(SatelliteAssignment).one().plane_id == 1

        migration.downgrade()
        assert db.query(OrbitalPlane).count() == 1
        assert db.query(SatelliteAssignment).count() == 1
        assert db.query(SatelliteAssignment).one().plane_id == 1


def _load_orbital_check_migration():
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


def test_orbital_check_migration_preserves_assignment_data(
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

        constraint_names = (
            "ck_orbital_shells_altitude_km",
            "ck_orbital_shells_inclination_deg",
            "ck_orbital_shells_eccentricity",
            "ck_orbital_shells_plane_count",
            "ck_orbital_shells_satellites_per_plane",
            "ck_orbital_shells_planned_satellite_count",
            "ck_orbital_shells_raan_spacing_deg",
            "ck_orbital_shells_mean_anomaly_spacing_deg",
            "ck_orbital_shells_name_not_blank_and_trimmed",
            "ck_orbital_planes_plane_number",
            "ck_orbital_planes_raan_deg",
            "ck_orbital_planes_inclination_deg",
            "ck_orbital_planes_argument_of_perigee_deg",
            "ck_orbital_planes_mean_anomaly_offset_deg",
            "ck_orbital_planes_planned_satellite_count",
        )
        for constraint_name in constraint_names:
            table_name = (
                "orbital_shells"
                if constraint_name.startswith("ck_orbital_shells")
                else "orbital_planes"
            )
            db.execute(
                text(
                    f"ALTER TABLE {table_name} "
                    f'DROP CONSTRAINT IF EXISTS "{constraint_name}"'
                )
            )
        db.commit()

        migration = _load_orbital_check_migration()
        migration.op = Operations(
            MigrationContext.configure(db.connection())
        )
        migration.upgrade()

        assert db.query(OrbitalShell).count() == 1
        assert db.query(OrbitalPlane).count() == 1
        assert db.query(SatelliteAssignment).count() == 1
        assert db.query(SatelliteAssignment).one().plane_id == 1

        migration.downgrade()
        assert db.query(OrbitalShell).count() == 1
        assert db.query(OrbitalPlane).count() == 1
        assert db.query(SatelliteAssignment).count() == 1
        assert db.query(SatelliteAssignment).one().plane_id == 1


def test_api_post_registers_assignment(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        db.commit()

    response = assignment_api_client.post(
        "/api/satellites/1/assignments",
        json={
            "shell_id": shell.id,
            "plane_id": None,
            "status": "historical",
            "valid_from": "9999-01-01T00:00:00Z",
            "valid_until": None,
            "certainty": "confirmed",
            "source_id": None,
            "assignment_method": "manual",
            "notes": "API assignment",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["satellite_id"] == satellite.id
    assert body["shell_id"] == shell.id
    assert body["status"] == "historical"
    assert body["certainty"] == "confirmed"
    assert body["notes"] == "API assignment"

    with postgres_assignment_database() as check_db:
        assignment = check_db.get(
            SatelliteAssignment,
            body["id"],
        )
        assert assignment is not None
        assert assignment.valid_from == datetime(
            9999,
            1,
            1,
            tzinfo=timezone.utc,
        )
        assert check_db.query(
            SatelliteConstellationMembership
        ).count() == 0


def test_api_post_rejects_past_valid_from(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        _add_satellite(db, 1)
        db.commit()

    response = assignment_api_client.post(
        "/api/satellites/1/assignments",
        json={
            "shell_id": shell.id,
            "status": "historical",
            "valid_from": "2025-01-01T00:00:00Z",
            "valid_until": None,
            "certainty": "unknown",
            "assignment_method": "manual",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "valid_from cannot be in the past"
    }


def test_api_post_returns_404_for_unknown_satellite(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        db.commit()

    response = assignment_api_client.post(
        "/api/satellites/999/assignments",
        json={
            "shell_id": shell.id,
            "status": "historical",
            "valid_from": "9999-01-01T00:00:00Z",
            "valid_until": None,
            "certainty": "unknown",
            "assignment_method": "manual",
        },
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Satellite 999 not found"
    }


def test_api_post_returns_409_for_assignment_conflict(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        existing = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                9998,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=None,
        )
        db.add(existing)
        db.commit()

    response = assignment_api_client.post(
        "/api/satellites/1/assignments",
        json={
            "shell_id": shell.id,
            "status": "historical",
            "valid_from": "9999-01-01T00:00:00Z",
            "valid_until": None,
            "certainty": "unknown",
            "assignment_method": "manual",
        },
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "The new assignment overlaps an existing assignment"
    }

    with postgres_assignment_database() as check_db:
        persisted = check_db.get(
            SatelliteAssignment,
            existing.id,
        )
        assert persisted is not None
        assert persisted.valid_until is None
        assert check_db.query(SatelliteAssignment).count() == 1


def test_api_post_rolls_back_on_insert_failure(
    assignment_api_client,
    postgres_assignment_database,
    monkeypatch,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        existing = _assignment(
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
        db.add(existing)
        db.commit()

    original_flush = Session.flush

    def fail_flush(*args, **kwargs) -> None:
        raise RuntimeError("forced API insert failure")

    monkeypatch.setattr(Session, "flush", fail_flush)

    with pytest.raises(RuntimeError, match="forced API insert failure"):
        assignment_api_client.post(
            "/api/satellites/1/assignments",
            json={
                "shell_id": shell.id,
                "status": "historical",
                "valid_from": "9999-01-01T00:00:00Z",
                "valid_until": None,
                "certainty": "unknown",
                "assignment_method": "manual",
            },
        )

    monkeypatch.setattr(Session, "flush", original_flush)

    with postgres_assignment_database() as check_db:
        persisted = check_db.get(
            SatelliteAssignment,
            existing.id,
        )
        assert persisted is not None
        assert persisted.valid_until is None
        assert check_db.query(SatelliteAssignment).count() == 1


def test_api_get_assignment_history(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        older = _assignment(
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
        newer = _assignment(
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
        db.add_all([newer, older])
        db.commit()
        assignment_ids = [older.id, newer.id]

    response = assignment_api_client.get(
        "/api/satellites/1/assignments"
    )

    assert response.status_code == 200
    assert [
        item["id"] for item in response.json()
    ] == assignment_ids


def test_api_get_assignment_history_for_satellite_without_assignments(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        _add_satellite(db, 1)
        db.commit()

    response = assignment_api_client.get(
        "/api/satellites/1/assignments"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_api_get_assignment_history_for_unknown_satellite(
    assignment_api_client,
) -> None:
    response = assignment_api_client.get(
        "/api/satellites/999/assignments"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Satellite not found"
    }


def test_api_get_current_assignment(
    assignment_api_client,
    postgres_assignment_database,
) -> None:
    with postgres_assignment_database() as db:
        version = _add_constellation_and_version(db)
        shell = _add_shell(db, version, 1)
        satellite = _add_satellite(db, 1)
        expired = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                2020,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=datetime(
                2021,
                1,
                1,
                tzinfo=timezone.utc,
            ),
        )
        current = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                2025,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=datetime(
                9999,
                1,
                1,
                tzinfo=timezone.utc,
            ),
        )
        future = _assignment(
            satellite=satellite,
            shell=shell,
            valid_from=datetime(
                9999,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=None,
        )
        db.add_all([expired, current, future])
        db.commit()
        current_id = current.id

    response = assignment_api_client.get(
        "/api/satellites/1/assignments/current"
    )

    assert response.status_code == 200
    assert response.json()["id"] == current_id


def test_api_get_current_assignment_for_satellite_without_current(
    assignment_api_client,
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
                    9999,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )
        db.commit()

    response = assignment_api_client.get(
        "/api/satellites/1/assignments/current"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Current assignment not found"
    }


def test_api_get_current_assignment_for_unknown_satellite(
    assignment_api_client,
) -> None:
    response = assignment_api_client.get(
        "/api/satellites/999/assignments/current"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Satellite not found"
    }
