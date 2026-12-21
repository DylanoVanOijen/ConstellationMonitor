"""Keyset pagination of the satellite collections (phase 3.3E.9.7.1).

GET /api/satellites and GET /api/admin/satellites return
``{"items": [...], "next_cursor": str | null}`` pages, ordered by id,
with ``limit`` (1..200, default 50) and an opaque ``cursor``.

Runs on PostgreSQL, in throw-away schemas: a shared read-only schema
with 230 satellites (sparse ids) and fresh schemas for tests that add
or delete records.
"""

import base64
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, delete, event, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.auth.dependencies import get_current_user
from app.auth.sessions import AuthenticatedUser, utc_now
from app.config import get_settings
from app.database import DATABASE_URL, Base, get_db
from app.main import app
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalShell,
)
from app.models.satellite import Satellite, SatelliteAssignment
from app.models.satellite_generation import SatelliteGeneration
from app.models.user import UserSession
from app.pagination import (
    DEFAULT_PAGE_LIMIT,
    MAX_CURSOR_ID,
    MAX_PAGE_LIMIT,
    InvalidCursorError,
    decode_cursor,
    encode_cursor,
)
from app.schemas.satellite import (
    SatelliteAdminPageResponse,
    SatelliteAdminResponse,
    SatellitePublicPageResponse,
    SatellitePublicResponse,
)
from app.schemas.satellite_generation import (
    SatelliteGenerationAdminSummary,
    SatelliteGenerationPublicSummary,
)
from auth_support import TEST_SETTINGS, create_test_session
from test_cache_policy import assert_no_store


PUBLIC = "/api/satellites"
ADMIN = "/api/admin/satellites"

# Sparse, ascending ids: pagination must not assume contiguous ids.
SATELLITE_IDS = [5 + 3 * index for index in range(230)]
DRAFT_ONLY_ID = SATELLITE_IDS[17]     # only assignment is in a draft
GENERATION_SATELLITE_ID = SATELLITE_IDS[0]


def _b64(payload: str | bytes) -> str:
    raw = payload.encode() if isinstance(payload, str) else payload
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


# --- Schemas and seed --------------------------------------------------------


@contextmanager
def _schema() -> Iterator[sessionmaker[Session]]:
    schema_name = f"satellite_pages_{uuid4().hex}"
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


def _seed(db: Session, satellite_ids: list[int]) -> None:
    category = ConstellationCategory(id=1, name="Pages", slug="pages")
    constellation = Constellation(
        id=1, name="Pages", slug="pages", category=category,
    )
    draft = ArchitectureVersion(
        id=1, constellation=constellation, name="Draft", status="draft",
    )
    draft_shell = OrbitalShell(id=1, architecture_version=draft, name="Draft")
    generation = SatelliteGeneration(
        id=1, constellation=constellation, name="Block 1", designation="B1",
    )
    db.add_all([category, constellation, draft, draft_shell, generation])
    satellites = {
        satellite_id: Satellite(
            id=satellite_id,
            name=f"Page sat {satellite_id}",
            generation=generation
            if satellite_id == GENERATION_SATELLITE_ID else None,
        )
        for satellite_id in satellite_ids
    }
    db.add_all(satellites.values())
    if DRAFT_ONLY_ID in satellites:
        db.add(SatelliteAssignment(
            satellite=satellites[DRAFT_ONLY_ID],
            shell=draft_shell,
            status="active",
            valid_from=datetime(2020, 1, 1, tzinfo=timezone.utc),
            certainty="confirmed",
            assignment_method="manual",
        ))
    db.commit()


@pytest.fixture(scope="module")
def seeded_database() -> Iterator[sessionmaker[Session]]:
    with _schema() as session_factory:
        with session_factory() as db:
            _seed(db, SATELLITE_IDS)
        yield session_factory


@pytest.fixture
def fresh_database() -> Iterator[sessionmaker[Session]]:
    with _schema() as session_factory:
        yield session_factory


@pytest.fixture
def client_for() -> Iterator[Callable[..., TestClient]]:
    clients: list[TestClient] = []

    def make(
        session_factory: sessionmaker[Session],
        token: str | None = None,
    ) -> TestClient:
        def override_get_db() -> Iterator[Session]:
            with session_factory() as db:
                yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
        cookies = (
            {TEST_SETTINGS.session_cookie_name: token} if token else None
        )
        client = TestClient(app, cookies=cookies)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture(scope="module")
def admin_token(seeded_database) -> str:
    _, token = create_test_session(
        seeded_database, email=f"pages-{uuid4().hex[:8]}@example.com",
    )
    return token


@pytest.fixture
def anonymous(client_for, seeded_database) -> TestClient:
    return client_for(seeded_database)


@pytest.fixture
def admin(client_for, seeded_database, admin_token) -> TestClient:
    return client_for(seeded_database, admin_token)


def _walk(client: TestClient, path: str, limit: int | None = None):
    """Follow next_cursor to the end; return (pages of ids, request count)."""
    pages: list[list[int]] = []
    cursor = None
    while True:
        params = {}
        if limit is not None:
            params["limit"] = limit
        if cursor is not None:
            params["cursor"] = cursor
        response = client.get(path, params=params)
        assert response.status_code == 200, response.text
        body = response.json()
        pages.append([item["id"] for item in body["items"]])
        cursor = body["next_cursor"]
        if cursor is None:
            return pages
        assert len(pages) < 1000, "pagination does not terminate"


# --- Response contract -------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "page_schema", "item_schema", "summary_schema"),
    [
        (PUBLIC, SatellitePublicPageResponse, SatellitePublicResponse,
         SatelliteGenerationPublicSummary),
        (ADMIN, SatelliteAdminPageResponse, SatelliteAdminResponse,
         SatelliteGenerationAdminSummary),
    ],
    ids=["public", "admin"],
)
def test_page_envelope_and_item_contracts(
    admin, path, page_schema, item_schema, summary_schema,
) -> None:
    body = admin.get(path).json()

    assert set(body) == set(page_schema.model_fields) == {
        "items", "next_cursor",
    }
    assert isinstance(body["next_cursor"], str)
    for item in body["items"]:
        assert set(item) == set(item_schema.model_fields)
    (with_generation,) = [
        item for item in body["items"]
        if item["id"] == GENERATION_SATELLITE_ID
    ]
    assert set(with_generation["generation"]) == set(
        summary_schema.model_fields
    )


def test_page_schemas_are_separate_contracts() -> None:
    for schema in (SatellitePublicPageResponse, SatelliteAdminPageResponse):
        assert schema.__bases__ == (BaseModel,)
    assert SatellitePublicPageResponse.model_fields[
        "items"
    ].annotation == list[SatellitePublicResponse]
    assert SatelliteAdminPageResponse.model_fields[
        "items"
    ].annotation == list[SatelliteAdminResponse]
    for schema in (SatellitePublicPageResponse, SatelliteAdminPageResponse):
        assert schema.model_fields["next_cursor"].annotation == str | None
        assert "total" not in schema.model_fields


def test_last_page_has_null_cursor(anonymous) -> None:
    body = anonymous.get(PUBLIC, params={"limit": 200}).json()
    last = anonymous.get(
        PUBLIC, params={"limit": 200, "cursor": body["next_cursor"]},
    ).json()

    assert len(last["items"]) == 30
    assert last["next_cursor"] is None


# --- Limit -------------------------------------------------------------------


@pytest.mark.parametrize("path", [PUBLIC, ADMIN])
@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({}, DEFAULT_PAGE_LIMIT),
        ({"limit": 1}, 1),
        ({"limit": 50}, 50),
        ({"limit": 200}, MAX_PAGE_LIMIT),
    ],
)
def test_limit(admin, path, params, expected) -> None:
    body = admin.get(path, params=params).json()

    assert DEFAULT_PAGE_LIMIT == 50 and MAX_PAGE_LIMIT == 200
    assert [item["id"] for item in body["items"]] == SATELLITE_IDS[:expected]
    assert body["next_cursor"] is not None


@pytest.mark.parametrize("path", [PUBLIC, ADMIN])
@pytest.mark.parametrize("limit", ["0", "201", "-1", "abc", "1.5", "", "1e2"])
def test_invalid_limit_is_422(admin, path, limit) -> None:
    response = admin.get(path, params={"limit": limit})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "limit"]
    assert_no_store(response)


# --- Cursor ------------------------------------------------------------------


def test_cursor_round_trip() -> None:
    for satellite_id in (1, 2, 42, 999, 123_456, MAX_CURSOR_ID):
        cursor = encode_cursor(satellite_id)
        assert decode_cursor(cursor) == satellite_id
        assert set(cursor) <= set(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
            "0123456789-_"
        )
    assert encode_cursor(42) == _b64("v1:42")
    for invalid in (0, -1, MAX_CURSOR_ID + 1):
        with pytest.raises(ValueError):
            encode_cursor(invalid)


INVALID_CURSORS = {
    "empty": "",
    "garbage": "!!!",
    "not base64": "@@@@",
    "bad base64 length": "a",
    "padding": _b64("v1:42") + "=",
    "non canonical": "djE6NDJ",  # decodes, but is not how v1:42 encodes
    "plain id": "42",
    "unknown version": _b64("v2:42"),
    "version zero": _b64("v0:42"),
    "leading zero version": _b64("v01:42"),
    "no version": _b64("42"),
    "zero id": _b64("v1:0"),
    "negative id": _b64("v1:-5"),
    "non numeric id": _b64("v1:abc"),
    "leading zero id": _b64("v1:042"),
    "id too large": _b64(f"v1:{MAX_CURSOR_ID + 1}"),
    "very large id": _b64("v1:99999999999999"),
    "float id": _b64("v1:4.2"),
    "extra field": _b64("v1:42:7"),
    "trailing space": _b64("v1:42 "),
    "json": _b64('{"v":1,"id":42}'),
    "non ascii": _b64("v1:４２".encode()),
    "binary": _b64(b"\xff\xfe\x00"),
    "too long": "A" * 33,
}


@pytest.mark.parametrize("path", [PUBLIC, ADMIN])
@pytest.mark.parametrize(
    "cursor", list(INVALID_CURSORS.values()), ids=list(INVALID_CURSORS),
)
def test_invalid_cursor_is_422(admin, path, cursor) -> None:
    response = admin.get(path, params={"cursor": cursor})

    assert response.status_code == 422, response.text
    (error,) = response.json()["detail"]
    assert error["loc"] == ["query", "cursor"]
    assert_no_store(response)


def test_invalid_cursors_are_rejected_without_a_database_query(
    anonymous, seeded_database,
) -> None:
    engine = seeded_database.kw["bind"]
    statements: list[str] = []

    def before(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", before)
    try:
        for cursor in INVALID_CURSORS.values():
            assert anonymous.get(
                PUBLIC, params={"cursor": cursor},
            ).status_code == 422
    finally:
        event.remove(engine, "before_cursor_execute", before)

    assert statements == []


def test_decode_cursor_rejects_each_invalid_cursor() -> None:
    for name, cursor in INVALID_CURSORS.items():
        with pytest.raises(InvalidCursorError):
            decode_cursor(cursor)
            pytest.fail(name)


def test_cursor_reason_is_not_disclosed(anonymous) -> None:
    messages = {
        anonymous.get(
            PUBLIC, params={"cursor": cursor},
        ).json()["detail"][0]["msg"]
        for name, cursor in INVALID_CURSORS.items()
        if name not in {"empty", "too long"}  # rejected by Query limits
    }

    assert messages == {"Invalid cursor"}


def test_second_page_continues_after_the_cursor(anonymous) -> None:
    first = anonymous.get(PUBLIC, params={"limit": 10}).json()
    second = anonymous.get(
        PUBLIC, params={"limit": 10, "cursor": first["next_cursor"]},
    ).json()

    assert [i["id"] for i in first["items"]] == SATELLITE_IDS[:10]
    assert [i["id"] for i in second["items"]] == SATELLITE_IDS[10:20]
    assert decode_cursor(first["next_cursor"]) == SATELLITE_IDS[9]


@pytest.mark.parametrize("path", [PUBLIC, ADMIN])
@pytest.mark.parametrize("limit", [None, 1, 7, 115, 200])
def test_walking_all_pages_returns_every_record_once_in_order(
    admin, path, limit,
) -> None:
    pages = _walk(admin, path, limit)
    ids = [satellite_id for page in pages for satellite_id in page]
    page_size = limit or DEFAULT_PAGE_LIMIT

    assert ids == SATELLITE_IDS
    assert len(ids) == len(set(ids))
    assert all(len(page) == page_size for page in pages[:-1])
    assert 0 < len(pages[-1]) <= page_size
    # No trailing empty page when the data ends exactly on a page.
    assert len(pages) == -(-len(SATELLITE_IDS) // page_size)


def test_cursor_past_the_end_gives_an_empty_last_page(anonymous) -> None:
    for cursor_id in (SATELLITE_IDS[-1], MAX_CURSOR_ID):
        body = anonymous.get(
            PUBLIC, params={"cursor": encode_cursor(cursor_id)},
        ).json()
        assert body == {"items": [], "next_cursor": None}


def test_cursor_between_ids_continues_with_the_next_higher_id(
    anonymous,
) -> None:
    # 6 is not an id (5, 8, 11, ...): the page starts at 8.
    body = anonymous.get(
        PUBLIC, params={"limit": 2, "cursor": encode_cursor(6)},
    ).json()

    assert [item["id"] for item in body["items"]] == [8, 11]


def test_empty_dataset(client_for, fresh_database) -> None:
    client = client_for(fresh_database)

    assert client.get(PUBLIC).json() == {"items": [], "next_cursor": None}
    assert client.get(
        PUBLIC, params={"cursor": encode_cursor(1)},
    ).json() == {"items": [], "next_cursor": None}


# --- Stability under changes -------------------------------------------------


@pytest.fixture
def changing(client_for, fresh_database):
    with fresh_database() as db:
        _seed(db, [10, 20, 30, 40, 50, 60])
    return client_for(fresh_database), fresh_database


def test_new_higher_ids_appear_on_later_pages(changing) -> None:
    client, database = changing
    first = client.get(PUBLIC, params={"limit": 3}).json()

    with database() as db:
        db.add_all([Satellite(id=70, name="Late"), Satellite(id=15, name="Early")])
        db.commit()

    rest = _walk_from(client, first["next_cursor"], 3)

    assert [i["id"] for i in first["items"]] == [10, 20, 30]
    # 70 is after the cursor and shows up; 15 is before it and does not,
    # and nothing at or before the cursor is repeated.
    assert rest == [40, 50, 60, 70]


def test_deleting_records_before_or_at_the_cursor(changing) -> None:
    client, database = changing
    first = client.get(PUBLIC, params={"limit": 3}).json()

    with database() as db:
        db.execute(delete(Satellite).where(Satellite.id.in_([10, 30])))
        db.commit()

    # The cursor record (30) itself no longer exists: the next page still
    # starts right after it.
    assert _walk_from(client, first["next_cursor"], 3) == [40, 50, 60]


def test_deleting_records_after_the_cursor(changing) -> None:
    client, database = changing
    first = client.get(PUBLIC, params={"limit": 3}).json()

    with database() as db:
        db.execute(delete(Satellite).where(Satellite.id == 50))
        db.commit()

    assert _walk_from(client, first["next_cursor"], 3) == [40, 60]


def _walk_from(client: TestClient, cursor: str, limit: int) -> list[int]:
    ids: list[int] = []
    while cursor is not None:
        body = client.get(
            PUBLIC, params={"limit": limit, "cursor": cursor},
        ).json()
        ids += [item["id"] for item in body["items"]]
        cursor = body["next_cursor"]
    return ids


# --- Visibility and authorization --------------------------------------------


def test_public_endpoint_is_anonymous_and_ignores_invalid_cookies(
    anonymous, client_for, seeded_database,
) -> None:
    garbage = client_for(seeded_database, "not-a-session")

    plain = anonymous.get(PUBLIC)
    with_garbage = garbage.get(PUBLIC)

    assert plain.status_code == with_garbage.status_code == 200
    assert plain.json() == with_garbage.json()
    assert_no_store(plain)


def test_draft_only_assignment_does_not_hide_a_satellite(
    anonymous, admin,
) -> None:
    public_ids = [i for page in _walk(anonymous, PUBLIC, 200) for i in page]
    admin_ids = [i for page in _walk(admin, ADMIN, 200) for i in page]

    assert DRAFT_ONLY_ID in public_ids
    assert public_ids == admin_ids == SATELLITE_IDS
    # The draft assignment itself stays hidden.
    assert anonymous.get(f"{PUBLIC}/{DRAFT_ONLY_ID}/assignments").json() == []


def test_admin_gets_nothing_extra_from_the_public_endpoint(
    anonymous, admin,
) -> None:
    for params in ({}, {"limit": 200}):
        assert admin.get(PUBLIC, params=params).json() == anonymous.get(
            PUBLIC, params=params,
        ).json()


def test_public_and_admin_pages_list_the_same_records(anonymous, admin) -> None:
    public = anonymous.get(PUBLIC, params={"limit": 20}).json()
    private = admin.get(ADMIN, params={"limit": 20}).json()

    assert [i["id"] for i in public["items"]] == [
        i["id"] for i in private["items"]
    ]
    assert public["next_cursor"] == private["next_cursor"]


def test_admin_endpoint_requires_a_session(anonymous, client_for,
                                           seeded_database) -> None:
    for client in (anonymous, client_for(seeded_database, "not-a-session")):
        response = client.get(ADMIN)
        assert response.status_code == 401
        assert response.json() == {"detail": "Not authenticated"}
        assert_no_store(response)


def test_admin_endpoint_rejects_an_expired_session(
    client_for, fresh_database,
) -> None:
    _, token = create_test_session(fresh_database)
    now = utc_now()
    with fresh_database() as db:
        db.execute(update(UserSession).values(
            created_at=now - timedelta(hours=13),
            expires_at=now - timedelta(seconds=1),
        ))
        db.commit()

    response = client_for(fresh_database, token).get(ADMIN)

    assert response.status_code == 401
    assert_no_store(response)


def test_admin_endpoint_rejects_a_non_admin(anonymous) -> None:
    # Only the admin role exists; a non-admin is simulated as in
    # tests/test_authorization.py, without adding a role.
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=999, email="viewer@example.com", role="viewer",
    )
    try:
        response = anonymous.get(ADMIN)
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 403
    assert_no_store(response)


def test_admin_get_needs_no_csrf_token(admin) -> None:
    response = admin.get(ADMIN, params={"limit": 5})

    assert response.status_code == 200
    assert "X-CSRF-Token" not in response.request.headers
    assert_no_store(response)


# --- SQL ---------------------------------------------------------------------


@contextmanager
def _captured_sql(session_factory) -> Iterator[list[tuple[str, dict, int]]]:
    engine = session_factory.kw["bind"]
    pending: list[tuple[str, dict]] = []
    executed: list[tuple[str, dict, int]] = []

    def before(conn, cursor, statement, parameters, context, executemany):
        pending.append((statement, dict(parameters or {})))

    def after(conn, cursor, statement, parameters, context, executemany):
        sql, params = pending.pop()
        executed.append((" ".join(sql.split()), params, cursor.rowcount))

    event.listen(engine, "before_cursor_execute", before)
    event.listen(engine, "after_cursor_execute", after)
    try:
        yield executed
    finally:
        event.remove(engine, "before_cursor_execute", before)
        event.remove(engine, "after_cursor_execute", after)


def _satellite_selects(executed):
    return [
        (sql, params, rows) for sql, params, rows in executed
        if "FROM satellites" in sql
    ]


@pytest.mark.parametrize("path", [PUBLIC, ADMIN])
def test_page_query_is_keyset_with_limit_plus_one(
    admin, seeded_database, path,
) -> None:
    cursor_id = SATELLITE_IDS[9]

    with _captured_sql(seeded_database) as executed:
        response = admin.get(
            path, params={"limit": 10, "cursor": encode_cursor(cursor_id)},
        )

    assert response.status_code == 200
    ((sql, params, rows),) = _satellite_selects(executed)
    assert "OFFSET" not in sql.upper()
    assert "WHERE satellites.id > %(id_1)s" in sql
    assert "ORDER BY satellites.id ASC" in sql
    assert "LIMIT %(param_1)s" in sql
    assert params["id_1"] == cursor_id
    assert params["param_1"] == 11
    assert rows == 11  # limit + 1 rows from the database, 10 returned
    assert len(response.json()["items"]) == 10

    # Besides the admin session lookup, the only other statement loads
    # the page's generations by id.
    others = [
        sql for sql, _, _ in executed
        if "FROM satellites" not in sql and "user_sessions" not in sql
    ]
    # (None at all here: no satellite on this page has a generation.)
    assert others == [], others


def test_first_page_query_has_no_cursor_condition(
    anonymous, seeded_database,
) -> None:
    with _captured_sql(seeded_database) as executed:
        anonymous.get(PUBLIC)

    ((sql, params, rows),) = _satellite_selects(executed)
    # This page contains the satellite with a generation: exactly one
    # extra statement loads it by id, for this page only.
    (generations,) = [
        statement for statement, _, _ in executed
        if "FROM satellite_generations" in statement
    ]
    assert " IN " in generations
    assert len(executed) == 2
    assert "satellites.id >" not in sql
    assert "OFFSET" not in sql.upper()
    assert params["param_1"] == DEFAULT_PAGE_LIMIT + 1
    assert rows == DEFAULT_PAGE_LIMIT + 1


def test_last_page_fetches_only_what_is_left(anonymous, seeded_database) -> None:
    with _captured_sql(seeded_database) as executed:
        body = anonymous.get(
            PUBLIC,
            params={"limit": 50, "cursor": encode_cursor(SATELLITE_IDS[199])},
        ).json()

    ((_, _, rows),) = _satellite_selects(executed)
    assert rows == 30
    assert body["next_cursor"] is None
