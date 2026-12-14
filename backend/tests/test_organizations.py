from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.models.organization import Organization


def test_organization_name_is_required_and_unique(
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add(
            Organization(
                id=1,
                name="NASA",
                organization_type=None,
                country_code=None,
                website=None,
                description=None,
            )
        )
        db.commit()

        db.add(
            Organization(
                id=2,
                name="NASA",
                organization_type="government",
                country_code="US",
                website=None,
                description=None,
            )
        )

        try:
            db.commit()
            raise AssertionError("Duplicate organization name was accepted")
        except IntegrityError:
            db.rollback()

        db.add(
            Organization(
                id=3,
                name=None,
                organization_type=None,
                country_code=None,
                website=None,
                description=None,
            )
        )

        try:
            db.commit()
            raise AssertionError("Missing organization name was accepted")
        except IntegrityError:
            db.rollback()


def test_get_organizations_returns_multiple_organizations(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add_all([
            Organization(
                id=2,
                name="ESA",
                organization_type="government",
                country_code="EU",
                website="https://www.esa.int",
                description="European space agency.",
            ),
            Organization(
                id=1,
                name="NASA",
                organization_type=None,
                country_code=None,
                website=None,
                description=None,
            ),
        ])
        db.commit()

    response = client.get("/api/organizations")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "NASA",
            "organization_type": None,
            "country_code": None,
            "website": None,
            "description": None,
        },
        {
            "id": 2,
            "name": "ESA",
            "organization_type": "government",
            "country_code": "EU",
            "website": "https://www.esa.int",
            "description": "European space agency.",
        },
    ]


def test_get_organizations_returns_empty_array(client) -> None:
    response = client.get("/api/organizations")

    assert response.status_code == 200
    assert response.json() == []


def test_get_organization_returns_one_organization(
    client,
    test_database: sessionmaker,
) -> None:
    with test_database() as db:
        db.add(
            Organization(
                id=1,
                name="NASA",
                organization_type="government",
                country_code="US",
                website="https://www.nasa.gov",
                description="United States space agency.",
            )
        )
        db.commit()

    response = client.get("/api/organizations/1")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "NASA",
        "organization_type": "government",
        "country_code": "US",
        "website": "https://www.nasa.gov",
        "description": "United States space agency.",
    }


def test_get_organization_returns_404_for_unknown_id(client) -> None:
    response = client.get("/api/organizations/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Organization not found"}
