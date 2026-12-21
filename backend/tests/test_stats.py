"""Public dashboard statistics: GET /api/stats (phase 3.3E.9.6).

Runs on PostgreSQL, one throw-away schema per fixture, because the
seeded satellite assignments need the GiST exclusion constraint and the
composite foreign key that SQLite does not create.

The endpoint counts what the public collection endpoints list, with one
SQL statement of four ``count(*)`` subqueries: no rows are loaded and no
join can count a record twice.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.auth.authorization import ADMIN_READ_PREFIX, iter_routes
from app.config import get_settings
from app.database import DATABASE_URL, Base, get_db
from app.main import app
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)
from app.models.organization import Organization
from app.models.satellite import Satellite, SatelliteAssignment
from app.models.source import Source
from auth_support import TEST_SETTINGS, create_test_session
from test_cache_policy import assert_no_store


SLUG = "stats-public"
STATS_FIELDS = {"constellations", "satellites", "organizations", "sources"}

# Satellites of the seeded schema.
PUBLIC_ONLY = 1          # assignment in an operational version
DRAFT_ONLY = 2           # only assignment in the draft version
TWO_ASSIGNMENTS = 3      # historical public + current public (2 rows)
MIXED = 4                # historical public + current draft
UNASSIGNED = 5           # no assignment at all

SEEDED = {
    "constellations": 3,
    "satellites": 5,
    "organizations": 2,
    "sources": 4,
}


# --- Fixtures ----------------------------------------------------------------


@contextmanager
def _schema() -> Iterator[sessionmaker[Session]]:
    schema_name = f"stats_{uuid4().hex}"
    admin_engine = create_engine(DATABASE_URL)
    with admin_engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        connection.execute(text(f'CREATE SCHEMA "{schema_name}"'))

    schema_engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-csearch_path={schema_name}"},
    )
    try:
        Base.metadata.create_all(bind=schema_engine)
        yield sessionmaker(bind=schema_engine, expire_on_commit=False)
    finally:
        schema_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema_name}" CASCADE'))
        admin_engine.dispose()


def _seed(db: Session) -> None:
    category = ConstellationCategory(id=1, name="Stats", slug="stats")
    other = ConstellationCategory(id=2, name="Other", slug="other")
    constellation = Constellation(
        id=1, name="Stats public", slug=SLUG, category=category,
    )
    db.add_all([
        category,
        other,
        constellation,
        Constellation(id=2, name="Stats two", slug="stats-two", category=other),
        Constellation(
            id=3, name="Stats three", slug="stats-three", category=category,
        ),
    ])

    shells = {}
    for index, status in enumerate(("operational", "draft", "superseded")):
        version = ArchitectureVersion(
            id=10 + index,
            constellation=constellation,
            name=f"Stats {status}",
            status=status,
        )
        shell = OrbitalShell(
            id=20 + index,
            architecture_version=version,
            name=f"Shell {status}",
        )
        db.add_all([
            version,
            shell,
            OrbitalPlane(id=30 + index, shell=shell, plane_number=1),
        ])
        shells[status] = shell

    satellites = {
        satellite_id: Satellite(id=satellite_id, name=f"Stats sat {satellite_id}")
        for satellite_id in (
            PUBLIC_ONLY, DRAFT_ONLY, TWO_ASSIGNMENTS, MIXED, UNASSIGNED,
        )
    }
    db.add_all(satellites.values())

    first = datetime(2020, 1, 1, tzinfo=timezone.utc)
    switch = datetime(2023, 1, 1, tzinfo=timezone.utc)

    def assignment(satellite_id, status, valid_from, valid_until):
        return SatelliteAssignment(
            satellite=satellites[satellite_id],
            shell=shells[status],
            status="historical" if valid_until else "active",
            valid_from=valid_from,
            valid_until=valid_until,
            certainty="confirmed",
            assignment_method="manual",
        )

    db.add_all([
        assignment(PUBLIC_ONLY, "operational", first, None),
        assignment(DRAFT_ONLY, "draft", first, None),
        assignment(TWO_ASSIGNMENTS, "superseded", first, switch),
        assignment(TWO_ASSIGNMENTS, "operational", switch, None),
        assignment(MIXED, "operational", first, switch),
        assignment(MIXED, "draft", switch, None),
    ])

    db.add_all([
        Organization(id=1, name="Org one", organization_type="operator"),
        Organization(id=2, name="Org two", organization_type="agency"),
    ])
    db.add_all([
        Source(id=index, name=f"Source {index}", source_type="official")
        for index in range(1, 5)
    ])
    db.commit()


@pytest.fixture(scope="module")
def seeded_database() -> Iterator[sessionmaker[Session]]:
    with _schema() as session_factory:
        with session_factory() as db:
            _seed(db)
        yield session_factory


@pytest.fixture(scope="module")
def empty_database() -> Iterator[sessionmaker[Session]]:
    with _schema() as session_factory:
        yield session_factory


@pytest.fixture
def fresh_database() -> Iterator[sessionmaker[Session]]:
    with _schema() as session_factory:
        yield session_factory


@pytest.fixture
def client_for() -> Iterator[Callable[[sessionmaker[Session]], TestClient]]:
    """An anonymous client on the given schema."""
    clients: list[TestClient] = []

    def make(session_factory: sessionmaker[Session]) -> TestClient:
        def override_get_db() -> Iterator[Session]:
            with session_factory() as db:
                yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
        client = TestClient(app)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def seeded(client_for, seeded_database) -> TestClient:
    return client_for(seeded_database)


# --- Counts ------------------------------------------------------------------


def test_counts_every_statistic(seeded) -> None:
    response = seeded.get("/api/stats")

    assert response.status_code == 200
    assert response.json() == SEEDED


def test_empty_database_counts_zero(client_for, empty_database) -> None:
    response = client_for(empty_database).get("/api/stats")

    assert response.status_code == 200
    assert response.json() == {field: 0 for field in STATS_FIELDS}


def test_counts_follow_new_records(client_for, fresh_database) -> None:
    client = client_for(fresh_database)
    assert client.get("/api/stats").json() == {f: 0 for f in STATS_FIELDS}

    with fresh_database() as db:
        category = ConstellationCategory(name="Grow", slug="grow")
        db.add_all([
            category,
            *(
                Constellation(name=f"Grow {i}", slug=f"grow-{i}",
                              category=category)
                for i in range(2)
            ),
            *(Satellite(name=f"Grow sat {i}") for i in range(7)),
            Organization(name="Grow org", organization_type="operator"),
            *(Source(name=f"Grow src {i}", source_type="official")
              for i in range(3)),
        ])
        db.commit()

    assert client.get("/api/stats").json() == {
        "constellations": 2,
        "satellites": 7,
        "organizations": 1,
        "sources": 3,
    }


@pytest.mark.parametrize(
    ("field", "collection"),
    [
        ("constellations", "/api/constellations"),
        ("satellites", "/api/satellites"),
        ("organizations", "/api/organizations"),
        ("sources", "/api/sources"),
    ],
)
def test_counts_match_the_public_collections(seeded, field, collection) -> None:
    listed = seeded.get(collection)

    assert listed.status_code == 200
    body = listed.json()
    if field == "satellites":
        # Paginated since Phase 3.3E.9.7.1; the fixture fits one page.
        assert body["next_cursor"] is None
        body = body["items"]
    assert seeded.get("/api/stats").json()[field] == len(body)


def test_satellites_count_regardless_of_assignments(seeded) -> None:
    """Draft-only, multi-assignment and unassigned satellites count once."""
    listed = {
        s["id"] for s in seeded.get("/api/satellites").json()["items"]
    }

    assert {PUBLIC_ONLY, DRAFT_ONLY, TWO_ASSIGNMENTS, MIXED, UNASSIGNED} == (
        listed
    )
    assert seeded.get("/api/stats").json()["satellites"] == 5
    # The draft-only satellite stays public, its assignment does not.
    assert seeded.get(f"/api/satellites/{DRAFT_ONLY}").status_code == 200
    assert seeded.get(f"/api/satellites/{DRAFT_ONLY}/assignments").json() == []


def test_draft_visibility_is_unchanged(seeded) -> None:
    versions = seeded.get(f"/api/constellations/{SLUG}/architecture-versions")

    assert sorted(v["status"] for v in versions.json()) == [
        "operational",
        "superseded",
    ]
    assert seeded.get(
        f"/api/constellations/{SLUG}/architecture-versions/11"
    ).status_code == 404
    assert seeded.get(f"/api/satellites/{MIXED}/assignments/current").json() == {
        "detail": "Current assignment not found"
    }


# --- Contract ----------------------------------------------------------------


def test_response_has_exactly_the_four_integer_fields(seeded) -> None:
    body = seeded.get("/api/stats").json()

    assert set(body) == STATS_FIELDS
    assert all(type(value) is int for value in body.values())
    assert not any("version" in key for key in body)


def test_is_public_without_authentication(seeded) -> None:
    anonymous = seeded.get("/api/stats")
    invalid_cookie = seeded.get(
        "/api/stats",
        headers={"Cookie": f"{TEST_SETTINGS.session_cookie_name}=garbage"},
    )

    assert anonymous.status_code == invalid_cookie.status_code == 200
    assert anonymous.json() == invalid_cookie.json() == SEEDED


def test_admin_session_sees_the_same_counts(seeded, seeded_database) -> None:
    _, token = create_test_session(
        seeded_database,
        email=f"stats-{uuid4().hex[:8]}@example.com",
    )

    response = seeded.get(
        "/api/stats",
        headers={"Cookie": f"{TEST_SETTINGS.session_cookie_name}={token}"},
    )

    assert response.json() == SEEDED


def test_is_no_store_with_security_headers(seeded) -> None:
    response = seeded.get("/api/stats")

    assert_no_store(response)


def test_is_read_only(seeded) -> None:
    for method in ("post", "patch", "put", "delete"):
        response = getattr(seeded, method)("/api/stats")
        assert response.status_code == 405, method
        assert_no_store(response)


def test_there_is_no_admin_stats_route() -> None:
    paths = {entry.path for entry in iter_routes(app.routes)}

    assert "/api/stats" in paths
    assert ADMIN_READ_PREFIX + "/stats" not in paths


# --- Efficiency --------------------------------------------------------------


def test_uses_one_count_statement_without_loading_rows(
    seeded,
    seeded_database,
) -> None:
    engine = seeded_database.kw["bind"]
    statements: list[str] = []
    rows: list[int] = []

    def before(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    def after(conn, cursor, statement, parameters, context, executemany):
        rows.append(cursor.rowcount)

    event.listen(engine, "before_cursor_execute", before)
    event.listen(engine, "after_cursor_execute", after)
    try:
        response = seeded.get("/api/stats")
    finally:
        event.remove(engine, "before_cursor_execute", before)
        event.remove(engine, "after_cursor_execute", after)

    assert response.status_code == 200
    (statement,) = statements
    normalized = " ".join(statement.split()).lower()
    assert normalized.count("count(*)") == 4
    for table in ("constellations", "satellites", "organizations", "sources"):
        assert f"from {table}" in normalized
    assert " join " not in normalized
    assert "architecture_versions" not in normalized
    # One result row with the four counts; no record rows are fetched.
    assert rows == [1]
