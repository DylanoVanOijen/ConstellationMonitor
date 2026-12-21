from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import func, select
from sqlalchemy.orm import Session


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

from app.database import SessionLocal
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)
from app.models.organization import Organization
from app.models.satellite import Satellite
from app.models.satellite_generation import SatelliteGeneration
from app.models.source import Source


DEMO_CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _get_or_create(
    session: Session,
    model,
    lookup: dict,
    values: dict,
):
    statement = select(model)

    for field, value in lookup.items():
        statement = statement.where(getattr(model, field) == value)

    existing = session.scalar(statement)

    if existing is not None:
        return existing

    record = model(**lookup, **values)
    session.add(record)
    session.flush()

    return record


def _seed_categories(session: Session) -> dict[str, ConstellationCategory]:
    category_data = {
        "navigation": "Navigation",
        "communication": "Communication",
        "earth-observation": "Earth Observation",
        "hybrid": "Hybrid",
    }
    categories = {}

    for slug, name in category_data.items():
        categories[slug] = _get_or_create(
            session,
            ConstellationCategory,
            {"slug": slug},
            {"name": name},
        )

    return categories


def _seed_constellations(
    session: Session,
    categories: dict[str, ConstellationCategory],
) -> dict[str, Constellation]:
    constellation_data = [
        {
            "name": "GPS",
            "slug": "gps",
            "operator": "United States Space Force",
            "category": "navigation",
            "description": (
                "Global Navigation Satellite System operated by the "
                "United States."
            ),
        },
        {
            "name": "Galileo",
            "slug": "galileo",
            "operator": "European Union",
            "category": "navigation",
            "description": "European Global Navigation Satellite System.",
        },
        {
            "name": "Starlink",
            "slug": "starlink",
            "operator": "SpaceX",
            "category": "communication",
            "description": (
                "Satellite broadband internet constellation."
            ),
        },
        {
            "name": "ICEYE",
            "slug": "iceye",
            "operator": "ICEYE",
            "category": "earth-observation",
            "description": (
                "Earth observation constellation using synthetic "
                "aperture radar (SAR)."
            ),
        },
        {
            "name": "IRIS²",
            "slug": "iris2",
            "operator": "European Union",
            "category": "communication",
            "description": (
                "European secure satellite communications constellation."
            ),
        },
        {
            "name": "PWSA",
            "slug": "pwsa",
            "operator": "Space Development Agency",
            "category": "hybrid",
            "description": (
                "Proliferated Warfighter Space Architecture."
            ),
        },
    ]
    constellations = {}

    for data in constellation_data:
        constellations[data["slug"]] = _get_or_create(
            session,
            Constellation,
            {"slug": data["slug"]},
            {
                "name": data["name"],
                "operator": data["operator"],
                "category_id": categories[data["category"]].id,
                "description": data["description"],
                "created_at": datetime.now(timezone.utc),
            },
        )

    demo_constellation_data = [
        {
            "name": "Demo Aether Relay",
            "slug": "demo-aether-relay",
            "operator": "Fictional Demo Operator",
            "category": "communication",
            "description": (
                "Fictional demonstration constellation for API and "
                "frontend testing."
            ),
        },
        {
            "name": "Demo Borealis Survey",
            "slug": "demo-borealis-survey",
            "operator": "Fictional Demo Operator",
            "category": "earth-observation",
            "description": (
                "Fictional demonstration earth-observation architecture."
            ),
        },
        {
            "name": "Demo Cirrus Navigation",
            "slug": "demo-cirrus-navigation",
            "operator": "Fictional Demo Operator",
            "category": "navigation",
            "description": (
                "Fictional demonstration constellation without "
                "architecture versions."
            ),
        },
    ]

    for data in demo_constellation_data:
        constellations[data["slug"]] = _get_or_create(
            session,
            Constellation,
            {"slug": data["slug"]},
            {
                "name": data["name"],
                "operator": data["operator"],
                "category_id": categories[data["category"]].id,
                "description": data["description"],
                "created_at": DEMO_CREATED_AT,
            },
        )

    return constellations


def _seed_organizations(session: Session) -> None:
    organizations = [
        {
            "name": "Demo Aether Operations",
            "organization_type": "fictional-demo",
            "country_code": "ZZ",
            "website": None,
            "description": "Fictional demo organization.",
        },
        {
            "name": "Demo Borealis Research",
            "organization_type": "fictional-demo",
            "country_code": "ZZ",
            "website": None,
            "description": "Fictional demo organization.",
        },
        {
            "name": "Demo Cirrus Navigation Lab",
            "organization_type": "fictional-demo",
            "country_code": "ZZ",
            "website": None,
            "description": "Fictional demo organization.",
        },
    ]

    next_id = (
        session.scalar(select(func.max(Organization.id))) or 0
    ) + 1

    for data in organizations:
        _get_or_create(
            session,
            Organization,
            {"name": data["name"]},
            {
                "id": next_id,
                "organization_type": data["organization_type"],
                "country_code": data["country_code"],
                "website": data["website"],
                "description": data["description"],
            },
        )
        next_id += 1


def _seed_architectures(
    session: Session,
    constellations: dict[str, Constellation],
) -> dict[str, ArchitectureVersion]:
    version_data = [
        {
            "key": "aether_initial",
            "constellation": "demo-aether-relay",
            "name": "Demo Aether - Initial",
            "status": "announced",
            "valid_from": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "valid_until": None,
            "notes": "Fictional demo architecture.",
        },
        {
            "key": "aether_expanded",
            "constellation": "demo-aether-relay",
            "name": "Demo Aether - Expanded",
            "status": "planned",
            "valid_from": datetime(2027, 1, 1, tzinfo=timezone.utc),
            "valid_until": None,
            "notes": "Fictional planned demo architecture.",
        },
        {
            "key": "borealis_single",
            "constellation": "demo-borealis-survey",
            "name": "Demo Borealis - Survey",
            "status": "planned",
            "valid_from": datetime(2026, 6, 1, tzinfo=timezone.utc),
            "valid_until": None,
            "notes": "Fictional demo survey architecture.",
        },
    ]
    versions = {}

    for data in version_data:
        constellation = constellations[data["constellation"]]
        versions[data["key"]] = _get_or_create(
            session,
            ArchitectureVersion,
            {
                "constellation_id": constellation.id,
                "name": data["name"],
            },
            {
                "status": data["status"],
                "valid_from": data["valid_from"],
                "valid_until": data["valid_until"],
                "notes": data["notes"],
            },
        )

    return versions


def _seed_shells(
    session: Session,
    versions: dict[str, ArchitectureVersion],
) -> dict[str, OrbitalShell]:
    shell_data = [
        {
            "key": "aether_primary",
            "version": "aether_initial",
            "name": "Demo Aether - Primary",
            "altitude_km": 550.0,
            "inclination_deg": 53.0,
            "eccentricity": 0.0,
            "orbit_type": "circular",
            "plane_count": 3,
            "satellites_per_plane": 10,
            "planned_satellite_count": 30,
            "raan_spacing_deg": 120.0,
            "mean_anomaly_spacing_deg": 36.0,
            "notes": "Fictional planned shell.",
        },
        {
            "key": "aether_inclined",
            "version": "aether_initial",
            "name": "Demo Aether - Inclined",
            "altitude_km": None,
            "inclination_deg": 97.4,
            "eccentricity": None,
            "orbit_type": None,
            "plane_count": None,
            "satellites_per_plane": None,
            "planned_satellite_count": None,
            "raan_spacing_deg": None,
            "mean_anomaly_spacing_deg": None,
            "notes": "Fictional shell with unknown parameters.",
        },
        {
            "key": "aether_expanded",
            "version": "aether_expanded",
            "name": "Demo Aether - Expanded Primary",
            "altitude_km": 600.0,
            "inclination_deg": 55.0,
            "eccentricity": 0.0,
            "orbit_type": "circular",
            "plane_count": 2,
            "satellites_per_plane": 12,
            "planned_satellite_count": 24,
            "raan_spacing_deg": 180.0,
            "mean_anomaly_spacing_deg": 30.0,
            "notes": "Fictional expanded demo shell.",
        },
        {
            "key": "borealis_survey",
            "version": "borealis_single",
            "name": "Demo Borealis - Survey",
            "altitude_km": 475.0,
            "inclination_deg": 97.8,
            "eccentricity": None,
            "orbit_type": "sun-synchronous",
            "plane_count": 2,
            "satellites_per_plane": 4,
            "planned_satellite_count": 8,
            "raan_spacing_deg": 180.0,
            "mean_anomaly_spacing_deg": None,
            "notes": "Fictional survey shell.",
        },
        {
            "key": "borealis_sparse",
            "version": "borealis_single",
            "name": "Demo Borealis - Sparse",
            "altitude_km": 820.0,
            "inclination_deg": None,
            "eccentricity": None,
            "orbit_type": None,
            "plane_count": None,
            "satellites_per_plane": None,
            "planned_satellite_count": None,
            "raan_spacing_deg": None,
            "mean_anomaly_spacing_deg": None,
            "notes": "Fictional shell without orbital planes.",
        },
    ]
    shells = {}

    for data in shell_data:
        version = versions[data["version"]]
        shells[data["key"]] = _get_or_create(
            session,
            OrbitalShell,
            {
                "architecture_version_id": version.id,
                "name": data["name"],
            },
            {
                "altitude_km": data["altitude_km"],
                "inclination_deg": data["inclination_deg"],
                "eccentricity": data["eccentricity"],
                "orbit_type": data["orbit_type"],
                "plane_count": data["plane_count"],
                "satellites_per_plane": data["satellites_per_plane"],
                "planned_satellite_count": data[
                    "planned_satellite_count"
                ],
                "raan_spacing_deg": data["raan_spacing_deg"],
                "mean_anomaly_spacing_deg": data[
                    "mean_anomaly_spacing_deg"
                ],
                "notes": data["notes"],
            },
        )

    return shells


def _seed_planes(
    session: Session,
    shells: dict[str, OrbitalShell],
) -> None:
    plane_data = [
        {
            "shell": "aether_primary",
            "plane_number": 1,
            "raan_deg": 0.0,
            "inclination_deg": 53.0,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": 0.0,
            "planned_satellite_count": 10,
            "notes": "Fictional demo plane.",
        },
        {
            "shell": "aether_primary",
            "plane_number": 2,
            "raan_deg": 120.0,
            "inclination_deg": 53.0,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": 12.0,
            "planned_satellite_count": 10,
            "notes": "Fictional demo plane.",
        },
        {
            "shell": "aether_primary",
            "plane_number": 3,
            "raan_deg": 240.0,
            "inclination_deg": None,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": 10,
            "notes": "Fictional plane with nullable parameters.",
        },
        {
            "shell": "aether_expanded",
            "plane_number": 1,
            "raan_deg": 0.0,
            "inclination_deg": 55.0,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": 0.0,
            "planned_satellite_count": 12,
            "notes": "Fictional demo plane.",
        },
        {
            "shell": "aether_expanded",
            "plane_number": 2,
            "raan_deg": 180.0,
            "inclination_deg": 55.0,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": 15.0,
            "planned_satellite_count": 12,
            "notes": "Fictional demo plane.",
        },
        {
            "shell": "borealis_survey",
            "plane_number": 1,
            "raan_deg": 0.0,
            "inclination_deg": 97.8,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": 4,
            "notes": "Fictional survey plane.",
        },
        {
            "shell": "borealis_survey",
            "plane_number": 2,
            "raan_deg": 180.0,
            "inclination_deg": None,
            "argument_of_perigee_deg": None,
            "mean_anomaly_offset_deg": None,
            "planned_satellite_count": 4,
            "notes": "Fictional survey plane.",
        },
    ]

    for data in plane_data:
        shell = shells[data["shell"]]
        _get_or_create(
            session,
            OrbitalPlane,
            {
                "shell_id": shell.id,
                "plane_number": data["plane_number"],
            },
            {
                "raan_deg": data["raan_deg"],
                "inclination_deg": data["inclination_deg"],
                "argument_of_perigee_deg": data[
                    "argument_of_perigee_deg"
                ],
                "mean_anomaly_offset_deg": data[
                    "mean_anomaly_offset_deg"
                ],
                "planned_satellite_count": data[
                    "planned_satellite_count"
                ],
                "notes": data["notes"],
            },
        )


def _seed_satellites(session: Session) -> None:
    satellite_data = [
        {
            "name": "Demo Satellite A-001",
            "object_type": "payload",
            "launch_date": datetime(2026, 1, 15, tzinfo=timezone.utc),
            "decay_date": None,
        },
        {
            "name": "Demo Satellite A-002",
            "object_type": "payload",
            "launch_date": datetime(2026, 2, 15, tzinfo=timezone.utc),
            "decay_date": None,
        },
        {
            "name": "Demo Satellite B-001",
            "object_type": "calibration",
            "launch_date": None,
            "decay_date": None,
        },
        {
            "name": "Demo Satellite C-001",
            "object_type": "rocket body",
            "launch_date": datetime(2025, 12, 1, tzinfo=timezone.utc),
            "decay_date": datetime(2026, 1, 1, tzinfo=timezone.utc),
        },
        {
            "name": "Demo Satellite C-002",
            "object_type": "debris",
            "launch_date": None,
            "decay_date": None,
        },
        {
            "name": "Demo Satellite Unknown",
            "object_type": "unknown",
            "launch_date": None,
            "decay_date": None,
        },
    ]

    for data in satellite_data:
        _get_or_create(
            session,
            Satellite,
            {"name": data["name"]},
            {
                "norad_catalog_id": None,
                "international_designator": None,
                "object_type": data["object_type"],
                "launch_date": data["launch_date"],
                "decay_date": data["decay_date"],
            },
        )


def _seed_satellite_generations(
    session: Session,
    constellations: dict[str, Constellation],
) -> None:
    """Fictional demo generations only; no real-world generation data.

    Satellites are deliberately not linked to these generations.
    """
    generation_data = [
        {
            # Shared by both Demo Aether architecture versions: a
            # generation is independent of the orbital architecture.
            "constellation": "demo-aether-relay",
            "name": "Demo Aether Block 1",
            "designation": "DA-B1",
            "valid_from": date(2026, 1, 1),
            "valid_until": None,
        },
        {
            "constellation": "demo-aether-relay",
            "name": "Demo Aether Block 2",
            "designation": "DA-B2",
            "valid_from": date(2028, 1, 1),
            "valid_until": None,
        },
        {
            "constellation": "demo-borealis-survey",
            "name": "Demo Borealis Series A",
            "designation": "DB-A",
            "valid_from": None,
            "valid_until": None,
        },
    ]

    for data in generation_data:
        _get_or_create(
            session,
            SatelliteGeneration,
            {
                "constellation_id": constellations[data["constellation"]].id,
                "name": data["name"],
            },
            {
                "designation": data["designation"],
                "manufacturer": "Fictional Demo Manufacturer",
                "description": "Fictional demo satellite generation.",
                "valid_from": data["valid_from"],
                "valid_until": data["valid_until"],
                "created_at": DEMO_CREATED_AT,
            },
        )


def _seed_sources(session: Session) -> None:
    source_data = [
        {
            "name": "Demo Source - Architecture Notes",
            "source_type": "fictional-demo",
            "url": None,
            "description": (
                "Fictional demo source for architecture notes."
            ),
        },
        {
            "name": "Demo Source - Launch Manifest",
            "source_type": "fictional-demo",
            "url": None,
            "description": (
                "Fictional demo source for satellite launch records."
            ),
        },
        {
            "name": "Demo Source - Orbital Parameters",
            "source_type": "fictional-demo",
            "url": None,
            "description": (
                "Fictional demo source for orbital parameters."
            ),
        },
    ]

    for data in source_data:
        _get_or_create(
            session,
            Source,
            {
                "name": data["name"],
                "source_type": data["source_type"],
            },
            {
                "url": data["url"],
                "description": data["description"],
                "created_at": DEMO_CREATED_AT,
            },
        )


def seed_database(
    session_factory: Callable[[], Session] = SessionLocal,
) -> None:
    with session_factory() as session:
        categories = _seed_categories(session)
        constellations = _seed_constellations(session, categories)
        _seed_organizations(session)
        versions = _seed_architectures(session, constellations)
        shells = _seed_shells(session, versions)
        _seed_planes(session, shells)
        _seed_satellites(session)
        _seed_satellite_generations(session, constellations)
        _seed_sources(session)
        session.commit()

    print("Database successfully seeded!")


if __name__ == "__main__":
    seed_database()
