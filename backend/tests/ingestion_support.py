"""Shared fixtures for the ingestion PostgreSQL tests.

The database comes exclusively from ``postgres_test_database`` (the
validated ``TEST_DATABASE_URL``): skipped without it, refused when it
does not demonstrably point to an isolated test database. Each test gets
its own schema, dropped afterwards.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base
from postgres_test_database import temporary_postgres_schema

# Kept as an alias for the ingestion test modules.
temporary_schema = temporary_postgres_schema


@pytest.fixture
def pg() -> Iterator[sessionmaker[Session]]:
    """A session factory on a fresh schema built from the models."""
    with temporary_postgres_schema("ingestion_test") as engine:
        Base.metadata.create_all(bind=engine)
        yield sessionmaker(bind=engine, autoflush=False)
