from sqlalchemy.orm import sessionmaker

from app.models.constellation import Constellation, ConstellationCategory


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
