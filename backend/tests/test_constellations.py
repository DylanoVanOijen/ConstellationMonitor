from datetime import datetime

from sqlalchemy.orm import sessionmaker

from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalShell,
)


def test_get_constellations_returns_expected_fields_and_categories(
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

    response = client.get("/api/constellations")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "GPS",
            "slug": "gps",
            "operator": "United States Space Force",
            "description": "Global navigation satellite system.",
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
            "category": {
                "id": 1,
                "name": "Navigation",
                "slug": "navigation",
            },
        },
    ]


def test_get_constellations_returns_empty_list(
    client,
) -> None:
    response = client.get("/api/constellations")

    assert response.status_code == 200
    assert response.json() == []


def test_get_constellation_returns_expected_fields_and_category(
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

    response = client.get("/api/constellations/gps")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "GPS",
        "slug": "gps",
        "operator": "United States Space Force",
        "description": "Global navigation satellite system.",
        "category": {
            "id": 1,
            "name": "Navigation",
            "slug": "navigation",
        },
    }


def test_get_constellation_returns_404_for_unknown_slug(
    client,
) -> None:
    response = client.get("/api/constellations/unknown")

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_get_constellation_returns_404_for_invalid_slug(
    client,
) -> None:
    response = client.get("/api/constellations/invalid%20slug")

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

    response = client.get(
        "/api/constellations/starlink/architecture-versions"
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "Initial architecture",
            "status": "announced",
            "valid_from": "2020-01-01T00:00:00",
            "valid_until": None,
            "notes": "Initial announced architecture.",
        }
    ]


def test_get_architecture_versions_returns_only_requested_constellation(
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

    response = client.get(
        "/api/constellations/gps/architecture-versions"
    )

    assert response.status_code == 200
    assert response.json() == [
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


def test_get_architecture_versions_returns_empty_array(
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

    response = client.get(
        "/api/constellations/gps/architecture-versions"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_architecture_versions_returns_404_for_unknown_slug(
    client,
) -> None:
    response = client.get(
        "/api/constellations/unknown/architecture-versions"
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_get_orbital_shells_returns_all_shells_for_requested_version(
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

    response = client.get(
        "/api/constellations/starlink/"
        "architecture-versions/1/shells"
    )

    assert response.status_code == 200
    assert response.json() == [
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
    ]


def test_get_orbital_shells_returns_empty_array(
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

    response = client.get(
        "/api/constellations/gps/architecture-versions/1/shells"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_orbital_shells_returns_404_for_unknown_constellation(
    client,
) -> None:
    response = client.get(
        "/api/constellations/unknown/"
        "architecture-versions/1/shells"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_get_orbital_shells_returns_404_for_unknown_version(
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

    response = client.get(
        "/api/constellations/gps/architecture-versions/999/shells"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }


def test_get_orbital_shells_returns_404_for_wrong_constellation(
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

    response = client.get(
        "/api/constellations/gps/architecture-versions/1/shells"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Architecture version not found"
    }
