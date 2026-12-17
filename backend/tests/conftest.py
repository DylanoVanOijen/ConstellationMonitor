from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.database import DATABASE_URL
from app.main import app


@pytest.fixture
def test_database() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    excluded_tables = {
        "satellite_constellation_memberships",
        "satellite_assignments",
    }
    sqlite_tables = [
        table
        for table in Base.metadata.tables.values()
        if table.name not in excluded_tables
    ]

    Base.metadata.create_all(bind=engine, tables=sqlite_tables)

    def override_get_db() -> Iterator[Session]:
        with testing_session_local() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    yield testing_session_local

    app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(bind=engine, tables=sqlite_tables)
    engine.dispose()


@pytest.fixture
def client(test_database: sessionmaker[Session]) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def postgres_constraint_database():
    schema_name = f"constraint_test_{uuid4().hex}"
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
        yield sessionmaker(
            bind=schema_engine,
            expire_on_commit=False,
        )
    finally:
        schema_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(
                text(f'DROP SCHEMA "{schema_name}" CASCADE')
            )
        admin_engine.dispose()