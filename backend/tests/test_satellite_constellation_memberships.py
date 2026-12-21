from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, delete, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import DATABASE_URL, Base
from app.models.constellation import (
    Constellation,
    ConstellationCategory,
)
from app.models.satellite import (
    Satellite,
    SatelliteConstellationMembership,
)
from app.models.source import Source


@pytest.fixture
def postgres_membership_database():
    schema_name = f"membership_test_{uuid4().hex}"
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


def _add_constellation(db, constellation_id: int) -> Constellation:
    category = ConstellationCategory(
        id=constellation_id,
        name=f"Category {constellation_id}",
        slug=f"category-{constellation_id}",
    )
    constellation = Constellation(
        id=constellation_id,
        name=f"Constellation {constellation_id}",
        slug=f"constellation-{constellation_id}",
        operator=None,
        description=None,
        category=category,
    )
    db.add_all([category, constellation])
    db.flush()
    return constellation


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


def _membership(
    *,
    satellite: Satellite,
    constellation: Constellation,
    certainty: str,
    valid_from: datetime,
    valid_until: datetime | None,
    source_id: int | None = None,
) -> SatelliteConstellationMembership:
    return SatelliteConstellationMembership(
        satellite=satellite,
        constellation=constellation,
        certainty=certainty,
        valid_from=valid_from,
        valid_until=valid_until,
        source_id=source_id,
        registration_method="manual",
        notes=None,
    )


@pytest.mark.parametrize("certainty", ["confirmed", "inferred"])
def test_membership_can_be_created_with_supported_certainty(
    postgres_membership_database,
    certainty: str,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        membership = _membership(
            satellite=satellite,
            constellation=constellation,
            certainty=certainty,
            valid_from=datetime(
                2025,
                1,
                1,
                tzinfo=timezone.utc,
            ),
            valid_until=None,
        )
        db.add(membership)
        db.commit()

        assert membership.id is not None
        assert membership.certainty == certainty


def test_satellite_without_membership_has_no_record(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        satellite = _add_satellite(db, 1)
        db.commit()

        assert satellite.constellation_memberships == []


def test_consecutive_membership_periods_do_not_overlap(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add_all([
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="inferred",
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

        assert len(satellite.constellation_memberships) == 2


def test_overlapping_membership_periods_are_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="inferred",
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


def test_two_open_membership_periods_for_same_satellite_are_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="inferred",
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


def test_same_satellite_in_two_constellations_is_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation_one = _add_constellation(db, 1)
        constellation_two = _add_constellation(db, 2)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation_one,
                certainty="confirmed",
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
            _membership(
                satellite=satellite,
                constellation=constellation_two,
                certainty="inferred",
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_different_satellites_can_share_constellation(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite_one = _add_satellite(db, 1)
        satellite_two = _add_satellite(db, 2)
        valid_from = datetime(
            2025,
            1,
            1,
            tzinfo=timezone.utc,
        )
        db.add_all([
            _membership(
                satellite=satellite_one,
                constellation=constellation,
                certainty="confirmed",
                valid_from=valid_from,
                valid_until=None,
            ),
            _membership(
                satellite=satellite_two,
                constellation=constellation,
                certainty="confirmed",
                valid_from=valid_from,
                valid_until=None,
            ),
        ])
        db.commit()

        assert len(constellation.satellite_memberships) == 2


def test_future_period_does_not_overlap_current_period(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add_all([
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="inferred",
                valid_from=datetime(
                    2030,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            ),
        ])
        db.commit()

        assert len(satellite.constellation_memberships) == 2


def test_optional_source_reference_is_preserved(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        source = Source(
            name="Operator publication",
            source_type="official",
            url=None,
            description=None,
        )
        db.add(source)
        db.flush()

        satellite_with_source = _add_satellite(db, 1)
        satellite_without_source = _add_satellite(db, 2)
        db.add_all([
            _membership(
                satellite=satellite_with_source,
                constellation=constellation,
                certainty="confirmed",
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
                source_id=source.id,
            ),
            _membership(
                satellite=satellite_without_source,
                constellation=constellation,
                certainty="inferred",
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            ),
        ])
        db.commit()

        memberships = db.query(
            SatelliteConstellationMembership
        ).order_by(SatelliteConstellationMembership.satellite_id).all()
        assert memberships[0].source_id == source.id
        assert memberships[1].source_id is None


def test_deleting_linked_source_is_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        source = Source(
            name="Operator publication",
            source_type="official",
            url=None,
            description=None,
        )
        db.add(source)
        db.flush()
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
                source_id=source.id,
            )
        )
        db.commit()

        with pytest.raises(IntegrityError):
            db.execute(delete(Source).where(Source.id == source.id))


def test_deleting_linked_satellite_is_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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

        with pytest.raises(IntegrityError):
            db.execute(
                delete(Satellite).where(Satellite.id == satellite.id)
            )


def test_deleting_linked_constellation_is_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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

        with pytest.raises(IntegrityError):
            db.execute(
                delete(Constellation).where(
                    Constellation.id == constellation.id
                )
            )


def test_unknown_certainty_is_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="unknown",
                valid_from=datetime(
                    2025,
                    1,
                    1,
                    tzinfo=timezone.utc,
                ),
                valid_until=None,
            )
        )

        with pytest.raises(IntegrityError):
            db.commit()


def test_invalid_validity_period_is_rejected(
    postgres_membership_database,
) -> None:
    with postgres_membership_database() as db:
        constellation = _add_constellation(db, 1)
        satellite = _add_satellite(db, 1)
        db.add(
            _membership(
                satellite=satellite,
                constellation=constellation,
                certainty="confirmed",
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
