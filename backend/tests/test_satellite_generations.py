from collections.abc import Callable, Iterator
from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.database import get_db
from app.main import app
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalShell,
)
from app.models.satellite import (
    Satellite,
    SatelliteAssignment,
    SatelliteConstellationMembership,
)
from app.models.satellite_generation import SatelliteGeneration
from app.models.source import Source


GENERATIONS_URL = "/api/satellite-generations"
SATELLITES_URL = "/api/satellites"
T0 = datetime(2020, 1, 1, tzinfo=timezone.utc)
T1 = datetime(2023, 1, 1, tzinfo=timezone.utc)


# --- Fixtures and helpers ----------------------------------------------------


def _seed_constellations(db: Session) -> None:
    category = ConstellationCategory(
        id=1, name="Navigation", slug="navigation"
    )
    db.add_all([
        category,
        Constellation(id=1, name="Alpha", slug="alpha", category=category),
        Constellation(id=2, name="Beta", slug="beta", category=category),
        Source(id=1, name="Demo source", source_type="fictional-demo"),
    ])
    db.flush()


@pytest.fixture
def seeded(test_database: sessionmaker[Session]) -> sessionmaker[Session]:
    with test_database() as db:
        _seed_constellations(db)
        db.commit()
    return test_database


@pytest.fixture
def pg_database(postgres_constraint_database) -> sessionmaker[Session]:
    with postgres_constraint_database() as db:
        _seed_constellations(db)
        db.commit()
    return postgres_constraint_database


@pytest.fixture
def pg_admin_client(
    pg_database: sessionmaker[Session],
    authenticate_admin: Callable[[sessionmaker[Session]], dict[str, str]],
) -> Iterator[TestClient]:
    """Admin client on PostgreSQL: memberships and assignments use
    PostgreSQL-only constraints and are absent from the SQLite fixture."""

    def override_get_db() -> Iterator[Session]:
        with pg_database() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    headers = authenticate_admin(pg_database)

    with TestClient(app, headers=headers) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_db, None)


def _without_created_at(body: dict) -> dict:
    # SQLite does not keep the timezone of stored timestamps.
    return {key: value for key, value in body.items() if key != "created_at"}


def _create_generation(client: TestClient, **overrides) -> dict:
    payload = {"constellation_id": 1, "name": "Block 1", **overrides}
    response = client.post(GENERATIONS_URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _add_satellite(
    session_factory: sessionmaker[Session],
    name: str = "Demo Sat",
    generation_id: int | None = None,
) -> int:
    """Insert a satellite directly: the API does not create satellites."""
    with session_factory() as db:
        satellite = Satellite(name=name, generation_id=generation_id)
        db.add(satellite)
        db.commit()
        return satellite.id


def _add_shell(
    db: Session,
    *,
    version_id: int,
    shell_id: int,
    constellation_id: int,
    version_name: str,
) -> OrbitalShell:
    version = ArchitectureVersion(
        id=version_id,
        constellation_id=constellation_id,
        name=version_name,
        status="operational",
    )
    shell = OrbitalShell(
        id=shell_id,
        architecture_version=version,
        name=f"Shell {shell_id}",
    )
    db.add_all([version, shell])
    db.flush()
    return shell


# --- Create ------------------------------------------------------------------


def test_create_generation_returns_all_fields(seeded, admin_client) -> None:
    response = admin_client.post(GENERATIONS_URL, json={
        "constellation_id": 1,
        "name": "  Block 1  ",
        "designation": "B1",
        "manufacturer": "Demo Spacecraft Works",
        "description": "Fictional test generation.",
        "valid_from": "2020-01-01",
        "valid_until": "2024-12-31",
        "source_id": 1,
    })

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["created_at"]
    assert {key: value for key, value in body.items()
            if key not in {"id", "created_at"}} == {
        "constellation_id": 1,
        "name": "Block 1",
        "designation": "B1",
        "manufacturer": "Demo Spacecraft Works",
        "description": "Fictional test generation.",
        "valid_from": "2020-01-01",
        "valid_until": "2024-12-31",
        "source_id": 1,
        "satellite_count": 0,
    }


def test_create_generation_with_only_required_fields(
    seeded, admin_client
) -> None:
    body = _create_generation(admin_client)

    assert body["designation"] is None
    assert body["valid_from"] is None
    assert body["valid_until"] is None
    assert body["source_id"] is None


@pytest.mark.parametrize("name", ["", "   ", None])
def test_create_generation_rejects_empty_name(
    seeded, admin_client, name
) -> None:
    response = admin_client.post(
        GENERATIONS_URL, json={"constellation_id": 1, "name": name}
    )

    assert response.status_code == 422


def test_create_generation_rejects_invalid_date_range(
    seeded, admin_client
) -> None:
    response = admin_client.post(GENERATIONS_URL, json={
        "constellation_id": 1,
        "name": "Block 1",
        "valid_from": "2024-01-02",
        "valid_until": "2024-01-01",
    })

    assert response.status_code == 422
    assert "valid_until cannot be earlier than valid_from" in response.text


def test_create_generation_allows_equal_dates(seeded, admin_client) -> None:
    body = _create_generation(
        admin_client, valid_from="2024-01-01", valid_until="2024-01-01"
    )

    assert body["valid_from"] == body["valid_until"] == "2024-01-01"


def test_create_generation_rejects_nonexistent_constellation(
    seeded, admin_client
) -> None:
    response = admin_client.post(
        GENERATIONS_URL, json={"constellation_id": 999, "name": "Block 1"}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Constellation not found"}


def test_create_generation_rejects_nonexistent_source(
    seeded, admin_client
) -> None:
    response = admin_client.post(GENERATIONS_URL, json={
        "constellation_id": 1, "name": "Block 1", "source_id": 999,
    })

    assert response.status_code == 404
    assert response.json() == {"detail": "Source not found"}


def test_create_generation_rejects_duplicate_name_in_constellation(
    seeded, admin_client
) -> None:
    _create_generation(admin_client)

    duplicate = admin_client.post(
        GENERATIONS_URL, json={"constellation_id": 1, "name": "Block 1"}
    )
    other_constellation = admin_client.post(
        GENERATIONS_URL, json={"constellation_id": 2, "name": "Block 1"}
    )

    assert duplicate.status_code == 409
    assert other_constellation.status_code == 201


def test_create_generation_rejects_unknown_fields(
    seeded, admin_client
) -> None:
    response = admin_client.post(GENERATIONS_URL, json={
        "constellation_id": 1,
        "name": "Block 1",
        "architecture_version_id": 1,
    })

    assert response.status_code == 422


def test_create_generation_requires_authentication(seeded, client) -> None:
    response = client.post(
        GENERATIONS_URL, json={"constellation_id": 1, "name": "Block 1"}
    )

    assert response.status_code == 401
    with seeded() as db:
        assert db.scalar(select(func.count(SatelliteGeneration.id))) == 0


# --- Read --------------------------------------------------------------------


def test_list_generations_is_public_and_ordered(seeded, admin_client) -> None:
    _create_generation(admin_client, constellation_id=2, name="Beta Gen")
    _create_generation(admin_client, name="Undated")
    _create_generation(admin_client, name="Second", valid_from="2020-01-01")
    _create_generation(admin_client, name="First", valid_from="2010-01-01")

    response = TestClient(app).get(GENERATIONS_URL)

    assert response.status_code == 200
    assert [
        (item["constellation_id"], item["name"]) for item in response.json()
    ] == [
        (1, "First"),
        (1, "Second"),
        (1, "Undated"),
        (2, "Beta Gen"),
    ]


def test_list_generations_filters_by_constellation(
    read_client,
    seeded, admin_client
) -> None:
    _create_generation(admin_client, name="Alpha Gen")
    _create_generation(admin_client, constellation_id=2, name="Beta Gen")

    response = read_client.get(GENERATIONS_URL, params={"constellation_id": 2})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Beta Gen"]


def test_list_generations_filter_unknown_constellation_is_404(
    read_client,
    seeded, admin_client
) -> None:
    response = read_client.get(
        GENERATIONS_URL, params={"constellation_id": 999}
    )

    assert response.status_code == 404


def test_list_generations_returns_empty_array(read_client, seeded, client) -> None:
    response = read_client.get(GENERATIONS_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_get_generation_by_id(read_client, seeded, admin_client) -> None:
    created = _create_generation(admin_client)

    response = read_client.get(f"{GENERATIONS_URL}/{created['id']}")

    assert response.status_code == 200
    assert _without_created_at(response.json()) == _without_created_at(
        created
    )


def test_get_unknown_generation_is_404(read_client, seeded, client) -> None:
    response = read_client.get(f"{GENERATIONS_URL}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Satellite generation not found"}


def test_generation_reports_satellite_count(read_client, seeded, admin_client) -> None:
    used = _create_generation(admin_client, name="Used")
    unused = _create_generation(admin_client, name="Unused")
    _add_satellite(seeded, "Sat 1", used["id"])
    _add_satellite(seeded, "Sat 2", used["id"])
    _add_satellite(seeded, "No generation")

    counts = {
        item["name"]: item["satellite_count"]
        for item in read_client.get(GENERATIONS_URL).json()
    }

    assert counts == {"Used": 2, "Unused": 0}
    assert read_client.get(
        f"{GENERATIONS_URL}/{unused['id']}"
    ).json()["satellite_count"] == 0


# --- Update ------------------------------------------------------------------


def test_update_generation(seeded, admin_client) -> None:
    created = _create_generation(admin_client, designation="B1")

    response = admin_client.patch(f"{GENERATIONS_URL}/{created['id']}", json={
        "name": "Block 1A",
        "designation": None,
        "manufacturer": "Demo Works",
        "valid_from": "2021-06-01",
    })

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Block 1A"
    assert body["designation"] is None
    assert body["manufacturer"] == "Demo Works"
    assert body["valid_from"] == "2021-06-01"
    assert body["constellation_id"] == 1


def test_update_generation_rejects_invalid_merged_date_range(
    read_client,
    seeded, admin_client
) -> None:
    created = _create_generation(admin_client, valid_from="2020-01-01")

    response = admin_client.patch(
        f"{GENERATIONS_URL}/{created['id']}",
        json={"valid_until": "2019-12-31"},
    )

    assert response.status_code == 422
    assert read_client.get(
        f"{GENERATIONS_URL}/{created['id']}"
    ).json()["valid_until"] is None


def test_update_generation_rejects_invalid_date_range_in_request(
    seeded, admin_client
) -> None:
    created = _create_generation(admin_client)

    response = admin_client.patch(f"{GENERATIONS_URL}/{created['id']}", json={
        "valid_from": "2020-01-02", "valid_until": "2020-01-01",
    })

    assert response.status_code == 422


def test_update_generation_rejects_duplicate_name(
    seeded, admin_client
) -> None:
    _create_generation(admin_client, name="Block 1")
    second = _create_generation(admin_client, name="Block 2")

    response = admin_client.patch(
        f"{GENERATIONS_URL}/{second['id']}", json={"name": "Block 1"}
    )

    assert response.status_code == 409


def test_update_generation_cannot_change_constellation(
    seeded, admin_client
) -> None:
    created = _create_generation(admin_client)

    response = admin_client.patch(
        f"{GENERATIONS_URL}/{created['id']}", json={"constellation_id": 2}
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload", [{}, {"name": None}, {"name": " "}, {"source_id": 999}]
)
def test_update_generation_rejects_invalid_payloads(
    read_client,
    seeded, admin_client, payload
) -> None:
    created = _create_generation(admin_client)

    response = admin_client.patch(
        f"{GENERATIONS_URL}/{created['id']}", json=payload
    )

    assert response.status_code in {404, 422}
    assert _without_created_at(read_client.get(
        f"{GENERATIONS_URL}/{created['id']}"
    ).json()) == _without_created_at(created)


def test_update_unknown_generation_is_404(seeded, admin_client) -> None:
    response = admin_client.patch(
        f"{GENERATIONS_URL}/999", json={"name": "Anything"}
    )

    assert response.status_code == 404


# --- Deletion ----------------------------------------------------------------


def test_no_delete_endpoint_for_generations(read_client, seeded, admin_client) -> None:
    """The API has no DELETE endpoints (see test_authorization)."""
    created = _create_generation(admin_client)

    response = admin_client.delete(f"{GENERATIONS_URL}/{created['id']}")

    assert response.status_code == 405
    assert read_client.get(
        f"{GENERATIONS_URL}/{created['id']}"
    ).status_code == 200


def test_database_restricts_deleting_referenced_generation(
    pg_database,
) -> None:
    with pg_database() as db:
        generation = SatelliteGeneration(constellation_id=1, name="Used")
        db.add(generation)
        db.flush()
        db.add(Satellite(name="Sat", generation_id=generation.id))
        db.commit()
        generation_id = generation.id

    with pg_database() as db:
        with pytest.raises(IntegrityError):
            db.execute(
                delete(SatelliteGeneration).where(
                    SatelliteGeneration.id == generation_id
                )
            )
            db.flush()
        db.rollback()

    with pg_database() as db:
        assert db.get(SatelliteGeneration, generation_id) is not None


def test_orm_delete_of_referenced_generation_is_blocked(
    pg_database,
) -> None:
    """session.delete() must not null out satellites.generation_id first
    (passive_deletes="all"); the database then blocks the delete."""
    with pg_database() as db:
        generation = SatelliteGeneration(constellation_id=1, name="Used")
        satellite = Satellite(name="Sat", generation=generation)
        db.add_all([generation, satellite])
        db.commit()
        generation_id = generation.id
        satellite_id = satellite.id

    with pg_database() as db:
        generation = db.get(SatelliteGeneration, generation_id)
        # Load the collection so the ORM knows about the satellite.
        assert [item.id for item in generation.satellites] == [satellite_id]
        db.delete(generation)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

    with pg_database() as db:
        assert db.get(SatelliteGeneration, generation_id) is not None
        assert db.get(Satellite, satellite_id).generation_id == generation_id


def test_orm_delete_of_constellation_with_generation_is_blocked(
    pg_database,
) -> None:
    with pg_database() as db:
        db.add(SatelliteGeneration(constellation_id=2, name="Beta Gen"))
        db.commit()

    with pg_database() as db:
        constellation = db.get(Constellation, 2)
        assert len(constellation.satellite_generations) == 1
        db.delete(constellation)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

    with pg_database() as db:
        generation = db.scalar(select(SatelliteGeneration))
        assert generation.constellation_id == 2
        assert db.get(Constellation, 2) is not None


def test_database_allows_deleting_unreferenced_generation(
    pg_database,
) -> None:
    with pg_database() as db:
        generation = SatelliteGeneration(constellation_id=1, name="Unused")
        db.add(generation)
        db.commit()
        db.delete(generation)
        db.commit()
        assert db.scalar(select(func.count(SatelliteGeneration.id))) == 0


# --- Database constraints ----------------------------------------------------


@pytest.mark.parametrize(
    "values",
    [
        {"name": "Bad", "valid_from": date(2024, 1, 2),
         "valid_until": date(2024, 1, 1)},
        {"name": "   "},
        {"name": " untrimmed"},
        {"name": "Ok", "constellation_id": 999},
    ],
)
def test_database_rejects_invalid_generation(pg_database, values) -> None:
    with pg_database() as db:
        db.add(SatelliteGeneration(**{"constellation_id": 1, **values}))
        with pytest.raises(IntegrityError):
            db.flush()


def test_database_enforces_unique_name_per_constellation(pg_database) -> None:
    with pg_database() as db:
        db.add_all([
            SatelliteGeneration(constellation_id=1, name="Block 1"),
            SatelliteGeneration(constellation_id=2, name="Block 1"),
        ])
        db.commit()
        db.add(SatelliteGeneration(constellation_id=1, name="Block 1"))
        with pytest.raises(IntegrityError):
            db.flush()


# --- Satellites and generations ----------------------------------------------


def test_post_satellites_endpoint_does_not_exist(
    read_client,
    seeded, admin_client
) -> None:
    """Creating satellites is outside the scope of generations."""
    response = admin_client.post(SATELLITES_URL, json={"name": "Demo Sat"})

    assert response.status_code == 405
    assert read_client.get(SATELLITES_URL).json() == {
        "items": [],
        "next_cursor": None,
    }


def test_existing_satellite_without_generation_is_returned(
    read_client,
    seeded, client
) -> None:
    satellite_id = _add_satellite(seeded)

    body = read_client.get(f"{SATELLITES_URL}/{satellite_id}").json()

    assert body["generation_id"] is None
    assert body["generation"] is None


def test_satellite_responses_include_generation_summary(
    read_client,
    seeded, admin_client
) -> None:
    generation = _create_generation(admin_client, designation="B1")
    satellite_id = _add_satellite(seeded, generation_id=generation["id"])
    expected = {
        "id": generation["id"],
        "constellation_id": 1,
        "name": "Block 1",
        "designation": "B1",
    }

    listed = read_client.get(SATELLITES_URL).json()["items"]
    single = read_client.get(f"{SATELLITES_URL}/{satellite_id}").json()

    assert listed[0]["generation"] == expected
    assert single["generation_id"] == generation["id"]
    assert single["generation"] == expected


def test_update_satellite_generation(pg_database, pg_admin_client) -> None:
    first = _create_generation(pg_admin_client, name="Block 1")
    second = _create_generation(pg_admin_client, name="Block 2")
    url = f"{SATELLITES_URL}/{_add_satellite(pg_database)}"

    set_response = pg_admin_client.patch(
        url, json={"generation_id": first["id"]}
    )
    change_response = pg_admin_client.patch(
        url, json={"generation_id": second["id"]}
    )
    clear_response = pg_admin_client.patch(url, json={"generation_id": None})

    assert set_response.status_code == 200
    assert set_response.json()["generation"]["name"] == "Block 1"
    assert change_response.status_code == 200
    assert change_response.json()["generation_id"] == second["id"]
    assert clear_response.status_code == 200
    assert clear_response.json()["generation_id"] is None
    assert clear_response.json()["generation"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Renamed"},
        {"norad_catalog_id": 90001},
        {"international_designator": "2024-001A"},
        {"object_type": "payload"},
        {"launch_date": "2024-01-01T00:00:00Z"},
        {"decay_date": "2025-01-01T00:00:00Z"},
        {"generation_id": None, "name": "Renamed"},
        {},
    ],
)
def test_update_satellite_rejects_fields_other_than_generation(
    read_client,
    seeded, admin_client, payload
) -> None:
    generation = _create_generation(admin_client)
    satellite_id = _add_satellite(
        seeded, "Original", generation_id=generation["id"]
    )
    url = f"{SATELLITES_URL}/{satellite_id}"
    before = read_client.get(url).json()

    response = admin_client.patch(url, json=payload)

    assert response.status_code == 422
    assert read_client.get(url).json() == before


def test_update_satellite_requires_authentication(seeded, client) -> None:
    satellite_id = _add_satellite(seeded)

    response = client.patch(
        f"{SATELLITES_URL}/{satellite_id}", json={"generation_id": None}
    )

    assert response.status_code == 401


def test_update_satellite_with_unknown_generation_is_404(
    pg_database, pg_admin_client
) -> None:
    satellite_id = _add_satellite(pg_database)

    response = pg_admin_client.patch(
        f"{SATELLITES_URL}/{satellite_id}", json={"generation_id": 999}
    )

    assert response.status_code == 404


def test_update_unknown_satellite_is_404(pg_admin_client) -> None:
    response = pg_admin_client.patch(
        f"{SATELLITES_URL}/999", json={"generation_id": None}
    )

    assert response.status_code == 404


def test_satellite_generation_must_match_membership_constellation(
    pg_database, pg_admin_client
) -> None:
    alpha = _create_generation(pg_admin_client, constellation_id=1)
    beta = _create_generation(pg_admin_client, constellation_id=2)
    satellite = {"id": _add_satellite(pg_database)}
    with pg_database() as db:
        db.add(SatelliteConstellationMembership(
            satellite_id=satellite["id"],
            constellation_id=1,
            certainty="confirmed",
            valid_from=T0,
            registration_method="manual",
        ))
        db.commit()
    url = f"{SATELLITES_URL}/{satellite['id']}"

    rejected = pg_admin_client.patch(url, json={"generation_id": beta["id"]})
    accepted = pg_admin_client.patch(url, json={"generation_id": alpha["id"]})

    assert rejected.status_code == 422
    assert "not linked to" in rejected.json()["detail"]
    assert accepted.status_code == 200


def test_satellite_generation_must_match_assignment_constellation(
    pg_database, pg_admin_client
) -> None:
    alpha = _create_generation(pg_admin_client, constellation_id=1)
    beta = _create_generation(pg_admin_client, constellation_id=2)
    satellite = {"id": _add_satellite(pg_database)}
    with pg_database() as db:
        shell = _add_shell(
            db, version_id=10, shell_id=10,
            constellation_id=2, version_name="Beta v1",
        )
        db.add(SatelliteAssignment(
            satellite_id=satellite["id"],
            shell_id=shell.id,
            status="active",
            valid_from=T0,
            certainty="confirmed",
        ))
        db.commit()
    url = f"{SATELLITES_URL}/{satellite['id']}"

    rejected = pg_admin_client.patch(url, json={"generation_id": alpha["id"]})
    accepted = pg_admin_client.patch(url, json={"generation_id": beta["id"]})

    assert rejected.status_code == 422
    assert accepted.status_code == 200


def test_satellite_without_constellation_link_accepts_any_generation(
    pg_database, pg_admin_client
) -> None:
    beta = _create_generation(pg_admin_client, constellation_id=2)
    satellite = {"id": _add_satellite(pg_database, "Unlinked")}

    response = pg_admin_client.patch(
        f"{SATELLITES_URL}/{satellite['id']}",
        json={"generation_id": beta["id"]},
    )

    assert response.status_code == 200


# --- Independence from architecture versions ---------------------------------


def test_generation_and_architecture_version_are_independent(
    pg_database, pg_admin_client
) -> None:
    """One generation spans two architecture versions, and two
    generations share one architecture version; neither model
    references the other."""
    block_1 = _create_generation(pg_admin_client, name="Block 1")
    block_2 = _create_generation(pg_admin_client, name="Block 2")
    with pg_database() as db:
        initial_shell = _add_shell(
            db, version_id=20, shell_id=20,
            constellation_id=1, version_name="Initial",
        )
        expanded_shell = _add_shell(
            db, version_id=21, shell_id=21,
            constellation_id=1, version_name="Expanded",
        )
        old_sat = Satellite(name="Old", generation_id=block_1["id"])
        new_sat = Satellite(name="New", generation_id=block_2["id"])
        db.add_all([old_sat, new_sat])
        db.flush()
        db.add_all([
            # Block 1 satellite moved from the initial to the expanded
            # architecture: its generation does not change.
            SatelliteAssignment(
                satellite_id=old_sat.id, shell_id=initial_shell.id,
                status="historical", valid_from=T0, valid_until=T1,
                certainty="confirmed",
            ),
            SatelliteAssignment(
                satellite_id=old_sat.id, shell_id=expanded_shell.id,
                status="active", valid_from=T1, certainty="confirmed",
            ),
            # A Block 2 satellite in the same expanded architecture.
            SatelliteAssignment(
                satellite_id=new_sat.id, shell_id=expanded_shell.id,
                status="active", valid_from=T1, certainty="confirmed",
            ),
        ])
        db.commit()
        old_sat_id = old_sat.id

    # Updating the generation does not touch architecture or assignments.
    pg_admin_client.patch(
        f"{GENERATIONS_URL}/{block_1['id']}", json={"name": "Block 1 Rev"}
    )
    with pg_database() as db:
        assert db.scalar(select(func.count(ArchitectureVersion.id))) == 2
        assert [
            assignment.shell_id
            for assignment in db.scalars(
                select(SatelliteAssignment)
                .where(SatelliteAssignment.satellite_id == old_sat_id)
                .order_by(SatelliteAssignment.valid_from)
            )
        ] == [20, 21]

    assert pg_admin_client.get(
        f"{SATELLITES_URL}/{old_sat_id}"
    ).json()["generation"]["name"] == "Block 1 Rev"

    version = pg_admin_client.get(
        "/api/constellations/alpha/architecture-versions/21"
    ).json()
    generation = pg_admin_client.get(
        f"{GENERATIONS_URL}/{block_2['id']}"
    ).json()
    assert not any("generation" in key for key in version)
    assert not any(
        "architecture" in key or "shell" in key for key in generation
    )
    assert "generation_id" not in SatelliteAssignment.__table__.columns
    assert "architecture_version_id" not in (
        SatelliteGeneration.__table__.columns
    )
