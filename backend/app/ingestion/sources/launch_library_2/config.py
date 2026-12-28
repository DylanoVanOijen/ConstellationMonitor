"""Environment settings for the Launch Library 2 adapter.

Secrets and machine-specific values come from environment variables
only; nothing here is stored in the database. The API key is optional
(anonymous access is rate limited to 15 requests per hour).

The base URL is not free-form: each data source key has exactly one
allowed host, and the development host (stale, limited data) is refused
when ``APP_ENV=production``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import urlsplit

from app.config import ConfigurationError

# Every LL2 data source key has exactly one allowed host. A data source's
# scope is part of its stored configuration and is never changed after
# registration: a different scope is a separate data source (own runs and
# checkpoint), such as the historical development source below.
PRODUCTION_SOURCE_KEY = "launch_library_2"
DEVELOPMENT_SOURCE_KEY = "launch_library_2_dev"
DEVELOPMENT_HISTORICAL_SOURCE_KEY = "launch_library_2_dev_historical"
PRODUCTION_HOST = "ll.thespacedevs.com"
DEVELOPMENT_HOST = "lldev.thespacedevs.com"
SOURCE_HOSTS: dict[str, str] = {
    PRODUCTION_SOURCE_KEY: PRODUCTION_HOST,
    DEVELOPMENT_SOURCE_KEY: DEVELOPMENT_HOST,
    DEVELOPMENT_HISTORICAL_SOURCE_KEY: DEVELOPMENT_HOST,
}
SOURCE_NAMES: dict[str, str] = {
    PRODUCTION_SOURCE_KEY: "Launch Library 2",
    DEVELOPMENT_SOURCE_KEY: "Launch Library 2 (development API)",
    DEVELOPMENT_HISTORICAL_SOURCE_KEY: (
        "Launch Library 2 (development API, historical scope)"
    ),
}
# Refused when APP_ENV=production.
DEVELOPMENT_SOURCE_KEYS = frozenset(
    key for key, host in SOURCE_HOSTS.items() if host == DEVELOPMENT_HOST
)
SOURCE_KEYS = tuple(SOURCE_HOSTS)
# The external API account scope of each data source (phase 3.5.3,
# decision 48, section 4.6): production and development use separate
# LL2 accounts; both development sources share one.
ACCOUNT_SCOPE_KEYS: dict[str, str] = {
    PRODUCTION_SOURCE_KEY: "launch_library_2_production",
    DEVELOPMENT_SOURCE_KEY: "launch_library_2_development",
    DEVELOPMENT_HISTORICAL_SOURCE_KEY: "launch_library_2_development",
}
assert set(ACCOUNT_SCOPE_KEYS) == set(SOURCE_KEYS), (
    "ACCOUNT_SCOPE_KEYS must cover exactly the LL2 SOURCE_KEYS"
)
API_VERSION = "2.3.0"
LAUNCHES_PATH = f"/{API_VERSION}/launches/"
THROTTLE_PATH = f"/{API_VERSION}/api-throttle/"
MAX_PAGE_SIZE = 100
# The largest ``offset`` an LL2 request may carry (implementation design
# 9.3.1 (3); D34, decision 149).
MAX_OFFSET = 20_000
# Bumped when the adapter's behaviour changes in a way that matters for
# interpreting stored runs; recorded in every run's parameters.
ADAPTER_VERSION = 1
USER_AGENT = f"ConstellationMonitor-LL2/{ADAPTER_VERSION}"


@dataclass(frozen=True)
class LL2Settings:
    source_key: str
    base_url: str
    host: str
    api_key: str | None = field(default=None, repr=False)
    page_size: int = MAX_PAGE_SIZE
    connect_timeout_seconds: float = 10.0
    read_timeout_seconds: float = 30.0
    # Total deadline of one HTTP attempt, enforced by the client (WP6b.3).
    http_deadline_seconds: float = 190.0
    commit_lag: timedelta = timedelta(minutes=5)
    overlap: timedelta = timedelta(minutes=15)
    max_clock_skew: timedelta = timedelta(minutes=5)
    max_rate_limit_wait_seconds: int = 3600
    max_requests_per_run: int = 200
    tie_window_max_passes: int = 3
    checkpoint_stuck_threshold: int = 3
    user_agent: str = USER_AGENT

    @classmethod
    def for_source(
        cls,
        source_key: str,
        environ: Mapping[str, str],
    ) -> LL2Settings:
        if source_key not in SOURCE_HOSTS:
            raise ConfigurationError(
                f"Unknown Launch Library 2 data source '{source_key}'"
            )
        environment = (environ.get("APP_ENV") or "development").strip().lower()
        if environment == "production" and source_key in DEVELOPMENT_SOURCE_KEYS:
            raise ConfigurationError(
                "The Launch Library 2 development API is for development and "
                "testing only and cannot be used when APP_ENV=production"
            )

        host = SOURCE_HOSTS[source_key]
        base_url = _validate_base_url(
            environ.get("LL2_BASE_URL"), expected_host=host
        )
        api_key = (environ.get("LL2_API_KEY") or "").strip() or None

        page_size = _positive_int(environ, "LL2_PAGE_SIZE", MAX_PAGE_SIZE)
        if page_size > MAX_PAGE_SIZE:
            raise ConfigurationError(
                f"LL2_PAGE_SIZE cannot exceed {MAX_PAGE_SIZE}"
            )
        return cls(
            source_key=source_key,
            base_url=base_url,
            host=host,
            api_key=api_key,
            page_size=page_size,
            connect_timeout_seconds=float(
                _positive_int(environ, "LL2_CONNECT_TIMEOUT_SECONDS", 10)
            ),
            read_timeout_seconds=float(
                _positive_int(environ, "LL2_READ_TIMEOUT_SECONDS", 30)
            ),
            http_deadline_seconds=float(
                _positive_int(environ, "LL2_HTTP_DEADLINE_SECONDS", 190)
            ),
            commit_lag=timedelta(
                minutes=_positive_int(environ, "LL2_COMMIT_LAG_MINUTES", 5)
            ),
            overlap=timedelta(
                minutes=_positive_int(environ, "LL2_OVERLAP_MINUTES", 15)
            ),
            max_clock_skew=timedelta(
                minutes=_positive_int(environ, "LL2_MAX_CLOCK_SKEW_MINUTES", 5)
            ),
            max_rate_limit_wait_seconds=_positive_int(
                environ, "LL2_MAX_RATE_LIMIT_WAIT_SECONDS", 3600
            ),
            max_requests_per_run=_positive_int(
                environ, "LL2_MAX_REQUESTS_PER_RUN", 200
            ),
            tie_window_max_passes=_positive_int(
                environ, "LL2_TIE_WINDOW_MAX_PASSES", 3
            ),
            checkpoint_stuck_threshold=_positive_int(
                environ, "LL2_CHECKPOINT_STUCK_THRESHOLD", 3
            ),
        )


def _validate_base_url(raw: str | None, *, expected_host: str) -> str:
    default = f"https://{expected_host}"
    if raw is None or not raw.strip():
        return default
    parts = urlsplit(raw.strip())
    host = (parts.hostname or "").rstrip(".").lower()
    if (
        parts.scheme != "https"
        or host != expected_host
        or parts.username is not None
        or parts.password is not None
        or parts.port is not None
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise ConfigurationError(
            f"LL2_BASE_URL must be https://{expected_host} for this data "
            "source (no credentials, port, path or query)"
        )
    return default


def _positive_int(environ: Mapping[str, str], name: str, default: int) -> int:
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


def check_paging_bounds(settings: LL2Settings) -> None:
    """The paging start-up check of 9.3.1 (7) (D34, decision 149): the
    LL2 importer refuses to start unless
    ``(LL2_MAX_REQUESTS_PER_RUN - 1) * LL2_PAGE_SIZE <= 20,000``.

    Every page costs one counted request and a pass starts at offset 0,
    so with this budget no legitimate ``next`` page can carry an offset
    above the fixed policy bound. Separate from the WP6b start-up refusal
    of decision 139. Raises ``ConfigurationError`` (fail-closed)."""
    page_size = settings.page_size
    budget = settings.max_requests_per_run
    for name, value in (("LL2_PAGE_SIZE", page_size),
                        ("LL2_MAX_REQUESTS_PER_RUN", budget)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ConfigurationError(f"{name} must be a positive integer")
    if page_size > MAX_PAGE_SIZE:
        raise ConfigurationError(f"LL2_PAGE_SIZE cannot exceed {MAX_PAGE_SIZE}")
    if (budget - 1) * page_size > MAX_OFFSET:
        raise ConfigurationError(
            "LL2 paging bound exceeded: (LL2_MAX_REQUESTS_PER_RUN - 1) x "
            f"LL2_PAGE_SIZE = {(budget - 1) * page_size} is more than "
            f"{MAX_OFFSET}, the largest offset an LL2 request may carry; "
            "lower LL2_MAX_REQUESTS_PER_RUN or LL2_PAGE_SIZE"
        )
