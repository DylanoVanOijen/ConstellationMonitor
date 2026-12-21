from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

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
from scripts.seed_database import seed_database


def _count(
    db,
    model,
    *,
    condition=None,
) -> int:
    statement = select(func.count()).select_from(model)

    if condition is not None:
        statement = statement.where(condition)

    return db.scalar(statement)


def test_seed_database_is_idempotent_and_preserves_existing_data(
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        category = ConstellationCategory(
            id=99,
            name="User Data",
            slug="user-data",
        )
        db.add_all([
            category,
            Constellation(
                id=99,
                name="Existing user constellation",
                slug="user-data",
                operator=None,
                description="Must not be deleted.",
                category=category,
            ),
        ])
        db.commit()

    seed_database(test_database)
    seed_database(test_database)

    with test_database() as db:
        assert db.get(Constellation, 99) is not None
        assert _count(
            db,
            Constellation,
            condition=Constellation.slug.like("demo-%"),
        ) == 3
        assert _count(
            db,
            Organization,
            condition=Organization.name.like("Demo %"),
        ) == 3
        assert _count(
            db,
            Satellite,
            condition=Satellite.name.like("Demo %"),
        ) == 6
        assert _count(
            db,
            SatelliteGeneration,
            condition=SatelliteGeneration.name.like("Demo %"),
        ) == 3
        # Seeding never assigns generations to satellites.
        assert _count(
            db,
            Satellite,
            condition=Satellite.generation_id.is_not(None),
        ) == 0
        assert _count(
            db,
            Source,
            condition=Source.name.like("Demo %"),
        ) == 3

        architecture_count = db.scalar(
            select(func.count())
            .select_from(ArchitectureVersion)
            .join(Constellation)
            .where(Constellation.slug.like("demo-%"))
        )
        assert architecture_count == 3

        shell_count = db.scalar(
            select(func.count())
            .select_from(OrbitalShell)
            .join(ArchitectureVersion)
            .join(Constellation)
            .where(Constellation.slug.like("demo-%"))
        )
        assert shell_count == 5

        plane_count = db.scalar(
            select(func.count())
            .select_from(OrbitalPlane)
            .join(OrbitalShell)
            .join(ArchitectureVersion)
            .join(Constellation)
            .where(Constellation.slug.like("demo-%"))
        )
        assert plane_count == 7


def test_seed_database_demo_records_are_available_from_api(
    client,
    test_database: sessionmaker,
) -> None:
    seed_database(test_database)

    constellations_response = client.get("/api/constellations")
    organizations_response = client.get("/api/organizations")
    satellites_response = client.get("/api/satellites")
    sources_response = client.get("/api/sources")

    assert constellations_response.status_code == 200
    assert organizations_response.status_code == 200
    assert satellites_response.status_code == 200
    assert sources_response.status_code == 200

    assert len([
        item
        for item in constellations_response.json()
        if item["slug"].startswith("demo-")
    ]) == 3
    assert len([
        item
        for item in organizations_response.json()
        if item["name"].startswith("Demo ")
    ]) == 3
    assert len([
        item
        for item in satellites_response.json()["items"]
        if item["name"].startswith("Demo ")
    ]) == 6
    assert len([
        item
        for item in sources_response.json()
        if item["name"].startswith("Demo ")
    ]) == 3

    with test_database() as db:
        aether = db.scalar(
            select(Constellation).where(
                Constellation.slug == "demo-aether-relay"
            )
        )
        assert aether is not None

        initial_version = db.scalar(
            select(ArchitectureVersion).where(
                ArchitectureVersion.constellation_id == aether.id,
                ArchitectureVersion.name == "Demo Aether - Initial",
            )
        )
        assert initial_version is not None

        primary_shell = db.scalar(
            select(OrbitalShell).where(
                OrbitalShell.architecture_version_id == initial_version.id,
                OrbitalShell.name == "Demo Aether - Primary",
            )
        )
        assert primary_shell is not None

    versions_response = client.get(
        "/api/constellations/demo-aether-relay/"
        "architecture-versions"
    )
    shells_response = client.get(
        "/api/constellations/demo-aether-relay/"
        f"architecture-versions/{initial_version.id}/shells"
    )
    planes_response = client.get(
        "/api/constellations/demo-aether-relay/"
        f"architecture-versions/{initial_version.id}/"
        f"shells/{primary_shell.id}/planes"
    )

    assert versions_response.status_code == 200
    assert len(versions_response.json()) == 2
    assert shells_response.status_code == 200
    assert len(shells_response.json()) == 2
    assert planes_response.status_code == 200
    assert len(planes_response.json()) == 3
