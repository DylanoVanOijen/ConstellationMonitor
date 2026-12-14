from datetime import datetime

from sqlalchemy.orm import sessionmaker

from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)


def _add_constellation_and_version(db) -> ArchitectureVersion:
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
    db.add_all([category, constellation, version])

    return version


def test_get_orbital_planes_returns_multiple_planes(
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

    response = client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/1/planes"
    )

    assert response.status_code == 200
    assert response.json() == [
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
    ]


def test_get_orbital_planes_returns_empty_array(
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

    response = client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/1/planes"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_orbital_planes_excludes_other_shells(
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

    response = client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells/1/planes"
    )

    assert response.status_code == 200
    assert [plane["id"] for plane in response.json()] == [1]


def test_get_orbital_planes_returns_404_for_invalid_combinations(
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
        response = client.get(url)
        assert response.status_code == 404
        assert response.json() == {"detail": "Orbital shell not found"}
