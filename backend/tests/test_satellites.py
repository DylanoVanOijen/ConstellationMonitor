from datetime import datetime

from sqlalchemy.orm import sessionmaker

from app.models.satellite import Satellite


def test_get_satellites_returns_multiple_satellites(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add_all([
            Satellite(
                id=2,
                norad_catalog_id=25544,
                name="ISS",
                international_designator="1998-067A",
                object_type="payload",
                launch_date=datetime(1998, 11, 20),
                decay_date=None,
            ),
            Satellite(
                id=1,
                norad_catalog_id=None,
                name="Uncatalogued object",
                international_designator=None,
                object_type=None,
                launch_date=None,
                decay_date=None,
            ),
        ])
        db.commit()

    response = read_client.get("/api/satellites")

    assert response.status_code == 200
    assert response.json()["next_cursor"] is None
    assert response.json()["items"] == [
        {
            "id": 1,
            "norad_catalog_id": None,
            "name": "Uncatalogued object",
            "international_designator": None,
            "object_type": None,
            "launch_date": None,
            "decay_date": None,
            "generation_id": None,
            "generation": None,
        },
        {
            "id": 2,
            "norad_catalog_id": 25544,
            "name": "ISS",
            "international_designator": "1998-067A",
            "object_type": "payload",
            "launch_date": "1998-11-20T00:00:00",
            "decay_date": None,
            "generation_id": None,
            "generation": None,
        },
    ]


def test_get_satellites_returns_empty_array(
    read_client,
    client,
) -> None:
    response = read_client.get("/api/satellites")

    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}


def test_get_satellite_returns_one_satellite(
    read_client,
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add(
            Satellite(
                id=1,
                norad_catalog_id=43013,
                name="OBJECT A",
                international_designator="2017-036A",
                object_type="payload",
                launch_date=datetime(2017, 6, 23),
                decay_date=datetime(2025, 1, 1),
            )
        )
        db.commit()

    response = read_client.get("/api/satellites/1")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "norad_catalog_id": 43013,
        "name": "OBJECT A",
        "international_designator": "2017-036A",
        "object_type": "payload",
        "launch_date": "2017-06-23T00:00:00",
        "decay_date": "2025-01-01T00:00:00",
        "generation_id": None,
        "generation": None,
    }


def test_get_satellite_returns_404_for_unknown_id(
    read_client,
    client,
) -> None:
    response = read_client.get("/api/satellites/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Satellite not found"}
