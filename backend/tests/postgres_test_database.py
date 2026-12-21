"""The single entry point for PostgreSQL in the backend tests.

Every test that needs PostgreSQL gets its database from here, and only
from the isolated test database in ``TEST_DATABASE_URL``. There is no
fallback to ``DB_*`` / ``DATABASE_URL`` (the development configuration).

Checks, all done BEFORE any schema, extension or table is created or
dropped:

1. ``TEST_DATABASE_URL`` missing or empty -> the test is skipped.
2. The URL is parsed and normalised (SQLAlchemy ``make_url``): it must be
   a PostgreSQL URL with an explicit host and database, and it may not
   override host, port or database through query parameters (libpq
   ``host=``, ``hostaddr=``, ``port=``, ``dbname=``, ``service=``).
3. The database name must end in ``_test``.
4. The host must be a loopback address (``localhost``, ``127.0.0.0/8``,
   ``::1``) unless it is listed explicitly in
   ``TEST_DATABASE_ALLOWED_HOSTS`` (comma separated).
5. The target may not be the development database: refused when the
   normalised (host, port, database) equals the ``DB_*`` configuration or
   ``DATABASE_URL``, and when the database name equals the development
   database name on any host.
6. After connecting, ``SELECT current_database()`` must return exactly
   the expected name.

Any failure of 2-6 fails the test loudly instead of skipping it.
"""

from __future__ import annotations

import ipaddress
import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

TEST_DATABASE_URL_ENV = "TEST_DATABASE_URL"
ALLOWED_HOSTS_ENV = "TEST_DATABASE_ALLOWED_HOSTS"
REQUIRED_NAME_SUFFIX = "_test"
DEFAULT_PORT = 5432

# Mirrors the defaults of app.config.Settings (DB_HOST, DB_PORT, DB_NAME).
_DEV_DEFAULTS = {"DB_HOST": "localhost", "DB_PORT": "5432",
                 "DB_NAME": "constellation_monitor"}
# libpq connection parameters that would silently change the target.
_TARGET_OVERRIDING_QUERY_KEYS = frozenset(
    {"host", "hostaddr", "port", "dbname", "service", "servicefile"}
)
_LOOPBACK = "loopback"


class MissingTestDatabaseError(Exception):
    """TEST_DATABASE_URL is not configured: PostgreSQL tests are skipped."""


class UnsafeTestDatabaseError(Exception):
    """TEST_DATABASE_URL does not demonstrably point to a test database."""


@dataclass(frozen=True)
class DatabaseTarget:
    host: str  # canonical: "loopback" for any loopback address
    port: int
    database: str  # case-folded for comparison

    def describe(self) -> str:
        return f"{self.host}:{self.port}/{self.database}"


def canonical_host(host: str) -> str:
    """Normalise spellings of the same host (case, brackets, loopback)."""
    value = host.strip().strip("[]").rstrip(".").lower()
    if value == "localhost" or value.endswith(".localhost"):
        return _LOOPBACK
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return value
    if address.is_loopback:
        return _LOOPBACK
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        mapped = address.ipv4_mapped
        return _LOOPBACK if mapped.is_loopback else str(mapped)
    return str(address)


def _target(host: str, port: int | None, database: str) -> DatabaseTarget:
    return DatabaseTarget(
        canonical_host(host), port or DEFAULT_PORT, database.strip().casefold()
    )


def development_targets(environ: Mapping[str, str]) -> list[DatabaseTarget]:
    """The database targets of the development configuration."""
    def read(name: str) -> str:
        return (environ.get(name) or "").strip() or _DEV_DEFAULTS[name]

    try:
        port = int(read("DB_PORT"))
    except ValueError:
        port = DEFAULT_PORT
    targets = [_target(read("DB_HOST"), port, read("DB_NAME"))]

    raw = (environ.get("DATABASE_URL") or "").strip()
    if raw:
        try:
            url = make_url(raw)
        except ArgumentError:
            url = None
        if url is not None and url.database:
            targets.append(
                _target(url.host or "localhost", url.port, url.database)
            )
    return targets


def _allowed_hosts(environ: Mapping[str, str]) -> set[str]:
    raw = environ.get(ALLOWED_HOSTS_ENV, "")
    return {canonical_host(part) for part in raw.split(",") if part.strip()}


def validate_test_database_url(
    raw: str | None,
    environ: Mapping[str, str] | None = None,
) -> URL:
    """Return the parsed URL, or raise when it is missing or unsafe.

    Pure function (no connection), so every rule is unit-testable.
    """
    environ = os.environ if environ is None else environ
    if raw is None or not raw.strip():
        raise MissingTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} is not set: PostgreSQL tests only run "
            "against an isolated test database"
        )
    try:
        url = make_url(raw.strip())
    except ArgumentError as exc:
        raise UnsafeTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} is not a valid database URL"
        ) from exc

    if url.get_backend_name() != "postgresql":
        raise UnsafeTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} must be a PostgreSQL URL, "
            f"got '{url.get_backend_name()}'"
        )
    overriding = sorted(
        key for key in url.query if key.lower() in _TARGET_OVERRIDING_QUERY_KEYS
    )
    if overriding:
        raise UnsafeTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} may not set {', '.join(overriding)} "
            "as query parameters; put host, port and database in the URL"
        )
    if not url.host or not url.host.strip():
        raise UnsafeTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} must name its host explicitly "
            "(no socket or PGHOST fallback)"
        )

    database = url.database or ""
    if (
        database != database.strip()
        or not database.endswith(REQUIRED_NAME_SUFFIX)
        or len(database) == len(REQUIRED_NAME_SUFFIX)
    ):
        raise UnsafeTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} must point to a dedicated test "
            f"database whose name ends in '{REQUIRED_NAME_SUFFIX}', "
            f"got '{database}'"
        )

    target = _target(url.host, url.port, database)
    if target.host != _LOOPBACK and target.host not in _allowed_hosts(environ):
        raise UnsafeTestDatabaseError(
            f"{TEST_DATABASE_URL_ENV} host '{url.host}' is not a loopback "
            f"address; list it in {ALLOWED_HOSTS_ENV} to allow it"
        )

    for development in development_targets(environ):
        if target == development or target.database == development.database:
            raise UnsafeTestDatabaseError(
                f"{TEST_DATABASE_URL_ENV} points to the development database "
                f"({development.describe()}); use a separate test database"
            )
    return url


def verify_connected_database(connection: Connection, url: URL) -> None:
    """After connecting: the server must report the expected database."""
    actual = connection.execute(text("SELECT current_database()")).scalar_one()
    if actual != url.database:
        raise UnsafeTestDatabaseError(
            f"Connected to database '{actual}', expected '{url.database}'"
        )


def isolated_test_database_url() -> URL:
    """The validated test URL; skips without it, fails when unsafe."""
    try:
        return validate_test_database_url(
            os.environ.get(TEST_DATABASE_URL_ENV)
        )
    except MissingTestDatabaseError as exc:
        pytest.skip(str(exc))
    except UnsafeTestDatabaseError as exc:
        pytest.fail(str(exc), pytrace=False)


def verified_engine(url: URL, **kwargs) -> Engine:
    """An engine on ``url`` whose connected database has been verified."""
    engine = create_engine(url, **kwargs)
    try:
        with engine.connect() as connection:
            verify_connected_database(connection, url)
    except UnsafeTestDatabaseError as exc:
        engine.dispose()
        pytest.fail(str(exc), pytrace=False)
    except BaseException:
        engine.dispose()
        raise
    return engine


@contextmanager
def temporary_postgres_schema(prefix: str) -> Iterator[Engine]:
    """An engine whose search_path is a fresh schema in the verified test
    database; the schema is dropped on exit."""
    url = isolated_test_database_url()
    admin_engine = verified_engine(url)
    schema = f"{prefix}_{uuid4().hex}"
    engine: Engine | None = None
    try:
        with admin_engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        try:
            engine = verified_engine(
                url, connect_args={"options": f"-csearch_path={schema}"}
            )
            yield engine
        finally:
            if engine is not None:
                engine.dispose()
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    finally:
        admin_engine.dispose()
