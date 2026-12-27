"""Application settings read from environment variables.

Settings are validated once at startup. Invalid or insecure combinations
(for example non-Secure session cookies in production) raise
``ConfigurationError`` instead of silently falling back to a default.
"""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit


class ConfigurationError(RuntimeError):
    """Raised when the environment configuration is invalid or insecure."""


VALID_ENVIRONMENTS = ("development", "test", "production")
VALID_SAMESITE_VALUES = ("lax", "strict")
VALID_DB_SSLMODES = (
    "disable",
    "allow",
    "prefer",
    "require",
    "verify-ca",
    "verify-full",
)
DEFAULT_PRODUCTION_HSTS_MAX_AGE = 31_536_000  # one year

DEFAULT_DEVELOPMENT_ORIGINS = ("http://localhost:3000",)
DEFAULT_SECURE_COOKIE_NAME = "__Host-cm_session"
DEFAULT_INSECURE_COOKIE_NAME = "cm_session"

# RFC 6265 cookie-name token characters.
_COOKIE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9!#$%&'*+\-.^_`|~]+$")
_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off"}


@dataclass(frozen=True)
class Settings:
    environment: str
    allowed_origins: tuple[str, ...]
    session_cookie_name: str
    session_cookie_secure: bool
    session_cookie_samesite: str
    session_idle_timeout_minutes: int
    session_absolute_timeout_hours: int
    session_touch_interval_seconds: int
    login_max_attempts_per_account: int
    login_max_attempts_per_ip: int
    login_rate_limit_window_seconds: int
    api_docs_enabled: bool
    hsts_max_age_seconds: int
    # Database connection (the password is read separately from
    # DB_PASSWORD and is deliberately not part of this object).
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_sslmode: str | None
    # Ingestion: the one stale threshold for import runs (decision 67),
    # used by `ingestion fail-stale` (and, later, the request gate).
    ingestion_stale_after_minutes: int
    # Request governance (phase 3.5.3, WP4; D28, decision 97): the lock
    # timeout per lock acquisition of every register, gate, recovery,
    # backstop and unblock transaction. Seconds, strictly positive
    # integer (zero would disable the PostgreSQL lock timeout).
    ingestion_register_lock_timeout_seconds: int = 10
    # The separate ingestion engine (phase 3.5.3, WP6b.1; implementation
    # design 6.11.9.5, WB-8): libpq connect timeout, SQLAlchemy pool
    # checkout timeout and libpq ``tcp_user_timeout`` (Linux only).
    # Strictly positive integers.
    ingestion_db_connect_timeout_seconds: int = 10
    ingestion_db_pool_timeout_seconds: int = 30
    ingestion_db_tcp_user_timeout_ms: int = 20_000
    # The transaction budget of the ingestion engine (phase 3.5.3,
    # WP6b.2; implementation design 6.11.9.2, 6.11.9.4, 6.11.9.5; WB-1,
    # WB-5): ``W`` (decision 103), ``W_stmt`` (statement and commit
    # listener), ``I_idle`` (``idle_in_transaction_session_timeout``) and
    # ``L_imp`` (the importer lock timeout, decision 101). Seconds,
    # strictly positive integers. Their relations (``W_stmt + I_idle <=
    # W``, ``L < L_imp <= W_stmt``) are start-up checks of WP6b.5
    # (6.11.9.12), not of this parser.
    ingestion_transaction_budget_seconds: int = 150
    ingestion_statement_budget_seconds: int = 140
    ingestion_idle_in_transaction_timeout_seconds: int = 10
    ingestion_importer_lock_timeout_seconds: int = 30

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "Settings":
        environment = _read(environ, "APP_ENV", "development").lower()
        if environment not in VALID_ENVIRONMENTS:
            raise ConfigurationError(
                "APP_ENV must be one of: "
                + ", ".join(VALID_ENVIRONMENTS)
            )
        is_production = environment == "production"

        allowed_origins = _parse_origins(
            environ.get("ALLOWED_ORIGINS"),
            is_production=is_production,
        )

        cookie_secure = _parse_bool(
            environ,
            "AUTH_COOKIE_SECURE",
            default=is_production,
        )
        if is_production and not cookie_secure:
            raise ConfigurationError(
                "AUTH_COOKIE_SECURE cannot be disabled when "
                "APP_ENV=production"
            )

        cookie_name = _read(
            environ,
            "AUTH_COOKIE_NAME",
            DEFAULT_SECURE_COOKIE_NAME
            if cookie_secure
            else DEFAULT_INSECURE_COOKIE_NAME,
        )
        if not _COOKIE_NAME_PATTERN.fullmatch(cookie_name):
            raise ConfigurationError(
                "AUTH_COOKIE_NAME contains invalid characters"
            )
        if (
            cookie_name.startswith(("__Host-", "__Secure-"))
            and not cookie_secure
        ):
            raise ConfigurationError(
                "Cookie names with the __Host- or __Secure- prefix "
                "require AUTH_COOKIE_SECURE=true"
            )

        samesite = _read(environ, "AUTH_COOKIE_SAMESITE", "lax").lower()
        if samesite not in VALID_SAMESITE_VALUES:
            raise ConfigurationError(
                "AUTH_COOKIE_SAMESITE must be one of: "
                + ", ".join(VALID_SAMESITE_VALUES)
            )

        idle_minutes = _parse_positive_int(
            environ, "AUTH_SESSION_IDLE_TIMEOUT_MINUTES", 30
        )
        absolute_hours = _parse_positive_int(
            environ, "AUTH_SESSION_ABSOLUTE_TIMEOUT_HOURS", 12
        )
        if idle_minutes > absolute_hours * 60:
            raise ConfigurationError(
                "AUTH_SESSION_IDLE_TIMEOUT_MINUTES cannot exceed the "
                "absolute session lifetime"
            )

        db_sslmode = environ.get("DB_SSLMODE", "").strip().lower() or None
        if db_sslmode is not None and db_sslmode not in VALID_DB_SSLMODES:
            raise ConfigurationError(
                "DB_SSLMODE must be one of: " + ", ".join(VALID_DB_SSLMODES)
            )

        hsts_max_age = _parse_non_negative_int(
            environ,
            "SECURITY_HSTS_MAX_AGE_SECONDS",
            DEFAULT_PRODUCTION_HSTS_MAX_AGE if is_production else 0,
        )

        return cls(
            environment=environment,
            allowed_origins=allowed_origins,
            session_cookie_name=cookie_name,
            session_cookie_secure=cookie_secure,
            session_cookie_samesite=samesite,
            session_idle_timeout_minutes=idle_minutes,
            session_absolute_timeout_hours=absolute_hours,
            session_touch_interval_seconds=60,
            login_max_attempts_per_account=_parse_positive_int(
                environ, "AUTH_LOGIN_MAX_ATTEMPTS_PER_ACCOUNT", 5
            ),
            login_max_attempts_per_ip=_parse_positive_int(
                environ, "AUTH_LOGIN_MAX_ATTEMPTS_PER_IP", 20
            ),
            login_rate_limit_window_seconds=_parse_positive_int(
                environ, "AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS", 900
            ),
            api_docs_enabled=_parse_bool(
                environ,
                "API_DOCS_ENABLED",
                default=not is_production,
            ),
            hsts_max_age_seconds=hsts_max_age,
            db_host=_read(environ, "DB_HOST", "localhost"),
            db_port=_parse_positive_int(environ, "DB_PORT", 5432),
            db_name=_read(environ, "DB_NAME", "constellation_monitor"),
            db_user=_read(environ, "DB_USER", "constellation"),
            db_sslmode=db_sslmode,
            ingestion_stale_after_minutes=_parse_positive_int(
                environ, "INGESTION_STALE_AFTER_MINUTES", 30
            ),
            ingestion_register_lock_timeout_seconds=_parse_positive_int(
                environ, "INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS", 10
            ),
            ingestion_db_connect_timeout_seconds=_parse_positive_int(
                environ, "INGESTION_DB_CONNECT_TIMEOUT_SECONDS", 10
            ),
            ingestion_db_pool_timeout_seconds=_parse_positive_int(
                environ, "INGESTION_DB_POOL_TIMEOUT_SECONDS", 30
            ),
            ingestion_db_tcp_user_timeout_ms=_parse_positive_int(
                environ, "INGESTION_DB_TCP_USER_TIMEOUT_MS", 20_000
            ),
            ingestion_transaction_budget_seconds=_parse_positive_int(
                environ, "INGESTION_TRANSACTION_BUDGET_SECONDS", 150
            ),
            ingestion_statement_budget_seconds=_parse_positive_int(
                environ, "INGESTION_STATEMENT_BUDGET_SECONDS", 140
            ),
            ingestion_idle_in_transaction_timeout_seconds=_parse_positive_int(
                environ, "INGESTION_IDLE_IN_TRANSACTION_TIMEOUT_SECONDS", 10
            ),
            ingestion_importer_lock_timeout_seconds=_parse_positive_int(
                environ, "INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS", 30
            ),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env(os.environ)


def _read(environ: Mapping[str, str], name: str, default: str) -> str:
    value = environ.get(name)
    if value is None or not value.strip():
        return default
    return value.strip()


def _parse_bool(
    environ: Mapping[str, str],
    name: str,
    *,
    default: bool,
) -> bool:
    value = environ.get(name)
    if value is None or not value.strip():
        return default

    normalized = value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise ConfigurationError(f"{name} must be a boolean value")


def _parse_positive_int(
    environ: Mapping[str, str],
    name: str,
    default: int,
) -> int:
    value = environ.get(name)
    if value is None or not value.strip():
        return default

    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc

    if parsed <= 0:
        raise ConfigurationError(f"{name} must be greater than zero")
    return parsed


def _parse_non_negative_int(
    environ: Mapping[str, str],
    name: str,
    default: int,
) -> int:
    value = environ.get(name)
    if value is None or not value.strip():
        return default

    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc

    if parsed < 0:
        raise ConfigurationError(f"{name} cannot be negative")
    return parsed


def _parse_origins(
    value: str | None,
    *,
    is_production: bool,
) -> tuple[str, ...]:
    if value is None or not value.strip():
        if is_production:
            raise ConfigurationError(
                "ALLOWED_ORIGINS must be set when APP_ENV=production"
            )
        return DEFAULT_DEVELOPMENT_ORIGINS

    origins: list[str] = []
    for raw_origin in value.split(","):
        origin = raw_origin.strip().rstrip("/")
        if not origin:
            continue
        origins.append(_validate_origin(origin, is_production=is_production))

    if not origins:
        raise ConfigurationError("ALLOWED_ORIGINS contains no origins")

    return tuple(dict.fromkeys(origins))


def _validate_origin(origin: str, *, is_production: bool) -> str:
    if origin in {"*", "null"}:
        raise ConfigurationError(
            "ALLOWED_ORIGINS must list explicit origins, not '*' or 'null'"
        )

    parts = urlsplit(origin)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.netloc
        or parts.path
        or parts.query
        or parts.fragment
        or "@" in parts.netloc
    ):
        raise ConfigurationError(
            f"Invalid origin in ALLOWED_ORIGINS: {origin!r}. "
            "Use scheme://host[:port] without a path."
        )

    if is_production and parts.scheme != "https":
        raise ConfigurationError(
            "ALLOWED_ORIGINS must use https when APP_ENV=production"
        )

    return f"{parts.scheme}://{parts.netloc.lower()}"
