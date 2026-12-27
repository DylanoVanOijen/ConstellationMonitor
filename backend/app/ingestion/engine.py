"""The separate, lazy ingestion engine (phase 3.5.3, WP6b.1).

Implementation design 6.11.9.6 (decision points WB-8, WB-9). Only the
four LL2 run actions (``ll2-import initial|incremental|reconcile|retry``)
use this engine; the API, ``ll2-import status``, ``ll2-register-source``
and ``ingestion fail-stale`` keep the general engine of ``app.database``,
which this module never changes.

The engine differs from the general one only in its connection and pool
settings (6.11.9.5):

* SQLAlchemy ``QueuePool``: ``pool_size`` 3, ``max_overflow`` 2 and an
  explicit ``pool_timeout`` (``INGESTION_DB_POOL_TIMEOUT_SECONDS``).
* libpq: ``connect_timeout`` (``INGESTION_DB_CONNECT_TIMEOUT_SECONDS``),
  TCP keepalives (``keepalives=1``, idle 10 s, interval 5 s, count 3) and,
  on Linux only, ``tcp_user_timeout``
  (``INGESTION_DB_TCP_USER_TIMEOUT_MS``). ``TCP_USER_TIMEOUT`` is a Linux
  socket option; elsewhere libpq would ignore it, so it is left out and
  the marker records ``None``.
* ``hide_parameters`` exactly as the general engine (production).

WP6b.2 (6.11.9.2, 6.11.9.4; WB-1, WB-5): the libpq ``options`` also
carry the session backstops ``statement_timeout = W_stmt``,
``lock_timeout = L_imp`` and ``idle_in_transaction_session_timeout =
I_idle`` (before any test ``extra_options``), and the transaction budget
listeners of ``app.ingestion.budget`` are installed before the marker.
The marker (version 2) records the budgets as well.

Fail-closed marker: ``engine.info["cm.wp6b.ingestion_engine"]`` holds an
immutable ``IngestionEngineMarker`` with the settings the engine was
built with. SQLAlchemy 2.1 has no ``Engine.info`` (unlike ``Connection``
and pool entries), so this module gives each ingestion engine its own
``info`` dictionary; an engine built elsewhere has none and can never
carry the marker. It is set as the very last step, after the engine's pool and
dialect were checked against those settings; if anything before it
fails, the engine is disposed and no marker exists.
``require_ingestion_engine`` refuses any engine without it, in particular
the general engine.

No connection is opened here: the engine connects on first use. Nothing
in this module logs the URL, the password or the connection arguments.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.config import ConfigurationError, Settings
from app.ingestion.budget import (
    IngestionBudgets,
    ingestion_budgets,
    install_transaction_budget,
    installed_budget,
)

MARKER_KEY = "cm.wp6b.ingestion_engine"
# Version 2 (WP6b.2): the marker also records the transaction budgets.
MARKER_VERSION = 2

# Fixed engine constants of 6.11.9.5 (WB-8); the timeouts are settings.
POOL_SIZE = 3
MAX_OVERFLOW = 2
KEEPALIVES = 1
KEEPALIVES_IDLE_SECONDS = 10
KEEPALIVES_INTERVAL_SECONDS = 5
KEEPALIVES_COUNT = 3

# Platforms on which libpq applies ``tcp_user_timeout`` (TCP_USER_TIMEOUT).
_TCP_USER_TIMEOUT_PLATFORMS = ("linux",)

IngestionEngineFactory = Callable[[Settings], Engine]


@dataclass(frozen=True)
class IngestionEngineOptions:
    """The connection and pool settings of one ingestion engine."""

    pool_size: int
    max_overflow: int
    pool_timeout_seconds: int
    connect_timeout_seconds: int
    keepalives: int
    keepalives_idle_seconds: int
    keepalives_interval_seconds: int
    keepalives_count: int
    tcp_user_timeout_ms: int | None
    hide_parameters: bool

    def connect_args(self) -> dict[str, Any]:
        """The libpq connection parameters (no credentials)."""
        args: dict[str, Any] = {
            "connect_timeout": self.connect_timeout_seconds,
            "keepalives": self.keepalives,
            "keepalives_idle": self.keepalives_idle_seconds,
            "keepalives_interval": self.keepalives_interval_seconds,
            "keepalives_count": self.keepalives_count,
        }
        if self.tcp_user_timeout_ms is not None:
            args["tcp_user_timeout"] = self.tcp_user_timeout_ms
        return args


@dataclass(frozen=True)
class IngestionEngineMarker:
    """The fail-closed marker of a completely configured ingestion engine."""

    version: int
    options: IngestionEngineOptions
    budgets: IngestionBudgets


def ingestion_engine_options(
    settings: Settings, *, platform: str | None = None
) -> IngestionEngineOptions:
    """The engine options for ``settings`` (pure; no I/O)."""
    platform = sys.platform if platform is None else platform
    tcp_user_timeout = (
        settings.ingestion_db_tcp_user_timeout_ms
        if platform.startswith(_TCP_USER_TIMEOUT_PLATFORMS)
        else None
    )
    return IngestionEngineOptions(
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout_seconds=settings.ingestion_db_pool_timeout_seconds,
        connect_timeout_seconds=settings.ingestion_db_connect_timeout_seconds,
        keepalives=KEEPALIVES,
        keepalives_idle_seconds=KEEPALIVES_IDLE_SECONDS,
        keepalives_interval_seconds=KEEPALIVES_INTERVAL_SECONDS,
        keepalives_count=KEEPALIVES_COUNT,
        tcp_user_timeout_ms=tcp_user_timeout,
        hide_parameters=settings.is_production,
    )


def database_url_from_environment(
    settings: Settings, environ: Mapping[str, str] | None = None
) -> URL:
    """The application database URL, built exactly as the general engine
    builds it (``app.database.build_database_url``) from ``DB_*`` and
    ``DB_PASSWORD``. The password is checked before ``app.database`` is
    imported, so a missing password is a ``ConfigurationError``."""
    environ = os.environ if environ is None else environ
    password = environ.get("DB_PASSWORD")
    if not password:
        raise ConfigurationError("DB_PASSWORD environment variable is not set")
    from app.database import build_database_url

    return build_database_url(settings, password)


def create_ingestion_engine(
    settings: Settings,
    *,
    url: URL | str | None = None,
    extra_options: Sequence[str] = (),
    platform: str | None = None,
) -> Engine:
    """Create a marked ingestion engine (lazy: no connection is opened).

    ``url`` defaults to the application database (``DB_*``); tests pass
    the isolated test database. ``extra_options`` are libpq ``options``
    items (``-c name=value``), used by the tests for the temporary
    schema's ``search_path``. Any failure disposes the engine and leaves
    no marker."""
    options = ingestion_engine_options(settings, platform=platform)
    budgets = ingestion_budgets(settings)
    target = database_url_from_environment(settings) if url is None else url
    connect_args = options.connect_args()
    connect_args["options"] = " ".join((*budgets.session_options(), *extra_options))
    engine = create_engine(
        target,
        hide_parameters=options.hide_parameters,
        poolclass=QueuePool,
        pool_size=options.pool_size,
        max_overflow=options.max_overflow,
        pool_timeout=options.pool_timeout_seconds,
        connect_args=connect_args,
    )
    try:
        _check_configured(engine, options)
        install_transaction_budget(engine, budgets)
        _check_budget(engine, budgets)
        info: dict[str, Any] = {}
        engine.info = info  # type: ignore[attr-defined]
        # The very last step (6.11.9.6): only a completely configured
        # engine carries the marker.
        info[MARKER_KEY] = IngestionEngineMarker(MARKER_VERSION, options, budgets)
    except BaseException:
        _engine_info(engine).pop(MARKER_KEY, None)
        engine.dispose()
        raise
    return engine


def _engine_info(engine: object) -> dict[str, Any]:
    """The ``info`` dictionary of an ingestion engine (empty otherwise)."""
    info = getattr(engine, "__dict__", {}).get("info")
    return info if isinstance(info, dict) else {}


def _check_configured(engine: Engine, options: IngestionEngineOptions) -> None:
    """Refuse an engine whose dialect or pool differs from ``options``."""
    if engine.dialect.name != "postgresql" or engine.dialect.driver != "psycopg":
        raise ConfigurationError(
            "The ingestion engine requires PostgreSQL with psycopg"
        )
    if _is_general_engine(engine):
        raise ConfigurationError("The general engine cannot be an ingestion engine")
    if MARKER_KEY in _engine_info(engine):
        raise ConfigurationError("The engine already carries an ingestion marker")
    pool = engine.pool
    if (
        not isinstance(pool, QueuePool)
        or pool.size() != options.pool_size
        or pool._max_overflow != options.max_overflow  # noqa: SLF001
        or pool.timeout() != options.pool_timeout_seconds
    ):
        raise ConfigurationError("The ingestion engine pool is not configured")
    if engine.hide_parameters is not options.hide_parameters:
        raise ConfigurationError("The ingestion engine parameter hiding is not configured")


def _check_budget(engine: Engine, budgets: IngestionBudgets) -> None:
    """Refuse an engine without the complete budget listeners or whose
    libpq ``options`` do not start with the budget backstops."""
    budget = installed_budget(engine)
    if budget is None or budget.budgets != budgets:
        raise ConfigurationError("The ingestion engine transaction budget is not installed")
    expected = " ".join(budgets.session_options())
    configured = _connect_options(engine)
    if configured != expected and not configured.startswith(expected + " "):
        raise ConfigurationError("The ingestion engine session timeouts are not configured")


def _connect_options(engine: Engine) -> str:
    """The libpq ``options`` the pool will connect with."""
    _, kwargs = engine.dialect.create_connect_args(engine.url)
    creator = getattr(engine.pool, "_creator", None)
    closure = getattr(creator, "__closure__", None) or ()
    for cell in closure:
        value = cell.cell_contents
        if isinstance(value, dict) and "options" in value:
            return str(value["options"])
    return str(kwargs.get("options", ""))


def _is_general_engine(engine: Engine) -> bool:
    module = sys.modules.get("app.database")
    return module is not None and getattr(module, "engine", None) is engine


def ingestion_marker(engine: object) -> IngestionEngineMarker | None:
    """The marker of ``engine``, or ``None``."""
    if not isinstance(engine, Engine):
        return None
    marker = _engine_info(engine).get(MARKER_KEY)
    return marker if isinstance(marker, IngestionEngineMarker) else None


def require_ingestion_engine(engine: object) -> IngestionEngineMarker:
    """Fail-closed check: ``engine`` must be a marked ingestion engine."""
    marker = ingestion_marker(engine)
    if marker is None or _is_general_engine(engine):  # type: ignore[arg-type]
        raise ConfigurationError(
            "LL2 import runs require the separate ingestion engine "
            "(implementation design 6.11.9.6); this engine is not one"
        )
    return marker


def require_ingestion_session_factory(
    session_factory: object,
) -> IngestionEngineMarker:
    """The check for an importer's session factory: it must be a
    ``sessionmaker`` bound to a marked ingestion engine."""
    bind = (
        session_factory.kw.get("bind")
        if isinstance(session_factory, sessionmaker)
        else None
    )
    return require_ingestion_engine(bind)


def check_ingestion_session_factory(
    session_factory: object, settings: Settings
) -> IngestionEngineMarker:
    """The importer boundary (6.11.9.6, "Importer check"): the session
    factory must be bound to a marked ingestion engine whose recorded
    settings equal the current ``settings``. Raises ``ConfigurationError``
    otherwise (fail-closed; no fallback to the general engine)."""
    marker = require_ingestion_session_factory(session_factory)
    if (marker.version != MARKER_VERSION
            or marker.options != ingestion_engine_options(settings)
            or marker.budgets != ingestion_budgets(settings)
            or installed_budget(session_factory.kw["bind"]) is None):  # type: ignore[attr-defined]
        raise ConfigurationError(
            "The ingestion engine was built with other settings than the "
            "current ones (implementation design 6.11.9.6); build it again"
        )
    return marker


def ingestion_session_factory(engine: Engine) -> sessionmaker[Session]:
    """The importer's session factory on a marked ingestion engine (the
    same session options as ``app.database.SessionLocal``)."""
    require_ingestion_engine(engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def default_ingestion_engine_factory(settings: Settings) -> Engine:
    """The CLI's factory: the application database from ``DB_*``."""
    return create_ingestion_engine(settings)
