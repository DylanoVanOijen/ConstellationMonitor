from datetime import datetime

from sqlalchemy.orm import sessionmaker

from app.models.source import Source


def test_get_sources_returns_multiple_sources(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add_all([
            Source(
                id=2,
                name="Operator publication",
                source_type="official",
                url="https://example.com/operator",
                description="Official operator publication.",
                created_at=datetime(2025, 2, 1),
            ),
            Source(
                id=1,
                name="Launch record",
                source_type="launch_record",
                url=None,
                description=None,
                created_at=datetime(2025, 1, 1),
            ),
        ])
        db.commit()

    response = client.get("/api/sources")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "Launch record",
            "source_type": "launch_record",
            "url": None,
            "description": None,
            "created_at": "2025-01-01T00:00:00",
        },
        {
            "id": 2,
            "name": "Operator publication",
            "source_type": "official",
            "url": "https://example.com/operator",
            "description": "Official operator publication.",
            "created_at": "2025-02-01T00:00:00",
        },
    ]


def test_get_sources_returns_empty_array(client) -> None:
    response = client.get("/api/sources")

    assert response.status_code == 200
    assert response.json() == []


def test_get_source_returns_one_source(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add(
            Source(
                id=1,
                name="Launch record",
                source_type="launch_record",
                url="https://example.com/launch",
                description="Launch record.",
                created_at=datetime(2025, 1, 1),
            )
        )
        db.commit()

    response = client.get("/api/sources/1")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Launch record",
        "source_type": "launch_record",
        "url": "https://example.com/launch",
        "description": "Launch record.",
        "created_at": "2025-01-01T00:00:00",
    }


def test_get_source_returns_404_for_unknown_id(client) -> None:
    response = client.get("/api/sources/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Source not found"}
