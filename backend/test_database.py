"""Read-only connectivity check, against the isolated test database only.

Uses the validated TEST_DATABASE_URL (tests/postgres_test_database.py);
skipped without it. It never connects to the DB_* (development) database.
"""

import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))

from postgres_test_database import (  # noqa: E402
    isolated_test_database_url,
    verified_engine,
)


def test_database_connection():
    engine = verified_engine(isolated_test_database_url())
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar() == 1
    finally:
        engine.dispose()
