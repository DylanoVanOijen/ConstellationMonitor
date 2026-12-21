"""A small, testable HTTP client for the Launch Library 2 API (2.3.0).

* ``httpx`` with explicit timeouts, no redirects, and an injectable
  transport (tests use ``httpx.MockTransport``; no real requests).
* GET only. Retries: network errors and 502/503/504 up to 3 attempts,
  500 once more, exponential backoff with jitter. No retry on
  400/401/403/404.
* 429: ``Retry-After`` when present, otherwise ``/api-throttle/``
  (``next_use_secs``); waits up to ``max_rate_limit_wait_seconds`` while
  calling ``on_wait`` (heartbeats), beyond that ``LL2RateLimitError``.
* ``next`` URLs are external input: only followed after validation
  (same https host and path, no credentials or port, only the original
  query plus ``limit``/``offset``).
* The API key is sent as ``Authorization: Token <key>`` to the
  configured host only and never appears in logs or error messages.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import httpx

from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.sources.launch_library_2.config import (
    LAUNCHES_PATH,
    THROTTLE_PATH,
    LL2Settings,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LL2Page,
    LL2ResponseError,
    parse_page,
)

logger = get_ingestion_logger("app.ingestion.ll2")

NETWORK_RETRY_STATUSES = frozenset({502, 503, 504})
MAX_ATTEMPTS = 3
MAX_ATTEMPTS_ON_500 = 2
MAX_CONSECUTIVE_RATE_LIMITS = 5
DEFAULT_RATE_LIMIT_WAIT_SECONDS = 60
HEARTBEAT_INTERVAL_SECONDS = 60
BACKOFF_BASE_SECONDS = 1.0


class LL2ClientError(Exception):
    """A failure that ends the import run; ``category`` is an
    ImportRun error category."""

    category = "source_error"


class LL2NetworkError(LL2ClientError):
    category = "network"


class LL2AuthenticationError(LL2ClientError):
    category = "authentication"


class LL2RateLimitError(LL2ClientError):
    category = "rate_limit"


class LL2ConfigurationError(LL2ClientError):
    category = "configuration"


class LL2ParseError(LL2ClientError):
    category = "parse_error"


class LL2SourceError(LL2ClientError):
    category = "source_error"


class LL2BudgetExceededError(LL2SourceError):
    """The request budget per run is used up (always run-level)."""


class UnsafeNextUrlError(LL2ClientError):
    category = "source_error"


@dataclass(frozen=True)
class LL2PageResponse:
    page: LL2Page
    server_date: datetime | None


def validate_next_url(
    url: str,
    *,
    host: str,
    path: str,
    original_params: Mapping[str, str],
) -> None:
    """Refuse a ``next`` URL that leaves the configured host or changes
    the request beyond ``limit``/``offset``."""
    if not isinstance(url, str) or not url.isascii():
        raise UnsafeNextUrlError("next URL refused: not an ASCII URL")
    parts = urlsplit(url)
    hostname = (parts.hostname or "").rstrip(".").lower()
    try:
        port = parts.port
    except ValueError:
        raise UnsafeNextUrlError("next URL refused: invalid port") from None
    if (
        parts.scheme != "https"
        or hostname != host
        or parts.username is not None
        or parts.password is not None
        or port is not None
        or parts.path != path
        or parts.fragment
    ):
        raise UnsafeNextUrlError("next URL refused: other host, scheme or path")
    query = parse_qsl(parts.query, keep_blank_values=True)
    keys = [key for key, _ in query]
    if len(keys) != len(set(keys)):
        raise UnsafeNextUrlError("next URL refused: repeated query parameter")
    for key, value in query:
        if key in ("limit", "offset"):
            if not value.isdigit():
                raise UnsafeNextUrlError(f"next URL refused: invalid {key}")
            continue
        if key not in original_params or original_params[key] != value:
            raise UnsafeNextUrlError(
                f"next URL refused: unexpected query parameter '{key}'"
            )
    missing = set(original_params) - set(keys) - {"limit", "offset"}
    if missing:
        raise UnsafeNextUrlError("next URL refused: original filters missing")


def _retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        return None
    return max(0.0, (moment - datetime.now(timezone.utc)).total_seconds())


def _server_date(response: httpx.Response) -> datetime | None:
    value = response.headers.get("Date")
    if not value:
        return None
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


class LL2Client:
    def __init__(
        self,
        settings: LL2Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        on_wait: Callable[[], None] | None = None,
        jitter: Callable[[], float] = random.random,
    ):
        self.settings = settings
        headers = {"User-Agent": settings.user_agent, "Accept": "application/json"}
        if settings.api_key:
            headers["Authorization"] = f"Token {settings.api_key}"
        self._http = httpx.Client(
            base_url=settings.base_url,
            headers=headers,
            timeout=httpx.Timeout(
                settings.read_timeout_seconds,
                connect=settings.connect_timeout_seconds,
            ),
            follow_redirects=False,
            transport=transport,
        )
        self._sleep = sleep
        self._on_wait = on_wait
        self._jitter = jitter
        self.request_count = 0

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> LL2Client:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # --- Public API ------------------------------------------------------

    def list_launches(self, params: Mapping[str, str]) -> LL2PageResponse:
        response = self._request(LAUNCHES_PATH, dict(params))
        return LL2PageResponse(self._page(response), _server_date(response))

    def follow_next(
        self, url: str, original_params: Mapping[str, str]
    ) -> LL2PageResponse:
        validate_next_url(
            url,
            host=self.settings.host,
            path=LAUNCHES_PATH,
            original_params=original_params,
        )
        response = self._request(url, None)
        return LL2PageResponse(self._page(response), _server_date(response))

    def get_launch(self, launch_id: str) -> dict[str, Any] | None:
        """The detail endpoint (no filters); None when LL2 answers 404."""
        response = self._request(
            f"{LAUNCHES_PATH}{launch_id}/", {"mode": "detailed"}, allow_404=True
        )
        if response is None:
            return None
        data = self._json(response)
        if not isinstance(data, dict):
            raise LL2ParseError("Unexpected Launch Library 2 launch detail shape")
        return data

    def throttle_status(self) -> dict[str, Any] | None:
        """``/api-throttle/`` (does not count against the LL2 limit per
        the LL2 FAQ); None when unavailable."""
        try:
            response = self._http.get(THROTTLE_PATH)
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        try:
            data = response.json()
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    # --- Internals ---------------------------------------------------------

    def _page(self, response: httpx.Response) -> LL2Page:
        try:
            return parse_page(self._json(response))
        except LL2ResponseError as exc:
            raise LL2ParseError(str(exc)) from None

    @staticmethod
    def _json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            raise LL2ParseError(
                "Launch Library 2 returned invalid JSON"
            ) from None

    def _count_request(self) -> None:
        self.request_count += 1
        if self.request_count > self.settings.max_requests_per_run:
            raise LL2BudgetExceededError(
                "Request budget per run exceeded "
                f"({self.settings.max_requests_per_run})"
            )

    def _backoff(self, attempt: int) -> None:
        self._sleep(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)) + self._jitter())

    def _wait(self, seconds: float) -> None:
        remaining = seconds
        while remaining > 0:
            if self._on_wait is not None:
                self._on_wait()
            chunk = min(remaining, HEARTBEAT_INTERVAL_SECONDS)
            self._sleep(chunk)
            remaining -= chunk
        if self._on_wait is not None:
            self._on_wait()

    def _rate_limit_wait(self, response: httpx.Response) -> float:
        wait = _retry_after_seconds(response)
        if wait is None:
            status = self.throttle_status()
            next_use = status.get("next_use_secs") if status else None
            if isinstance(next_use, int | float) and not isinstance(next_use, bool):
                wait = float(max(next_use, 0))
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS if wait is None else wait

    def _request(
        self,
        url: str,
        params: dict[str, str] | None,
        *,
        allow_404: bool = False,
    ) -> httpx.Response | None:
        attempt = 0
        rate_limited = 0
        while True:
            attempt += 1
            self._count_request()
            started = time.monotonic()
            try:
                response = self._http.get(url, params=params)
            except httpx.TransportError as exc:
                logger.warning(
                    "LL2 request failed: path=%s error=%s attempt=%s",
                    urlsplit(url).path, type(exc).__name__, attempt,
                )
                if attempt >= MAX_ATTEMPTS:
                    raise LL2NetworkError(
                        f"Launch Library 2 unreachable ({type(exc).__name__})"
                    ) from None
                self._backoff(attempt)
                continue

            status = response.status_code
            logger.info(
                "LL2 request: GET %s status=%s duration_ms=%d",
                response.request.url.path, status,
                (time.monotonic() - started) * 1000,
            )
            if status == 200:
                return response
            if status == 404 and allow_404:
                return None
            if status == 429:
                rate_limited += 1
                wait = self._rate_limit_wait(response)
                if (
                    wait > self.settings.max_rate_limit_wait_seconds
                    or rate_limited > MAX_CONSECUTIVE_RATE_LIMITS
                ):
                    raise LL2RateLimitError(
                        f"Launch Library 2 rate limit reached; next request "
                        f"possible in {int(wait)} s"
                    )
                logger.warning("LL2 rate limited: waiting %d s", int(wait))
                self._wait(wait)
                attempt = 0
                continue
            if status in (401, 403):
                raise LL2AuthenticationError(
                    f"Launch Library 2 refused the credentials (HTTP {status})"
                )
            if status == 400:
                raise LL2ConfigurationError(
                    "Launch Library 2 refused the request parameters (HTTP 400)"
                )
            if status in NETWORK_RETRY_STATUSES and attempt < MAX_ATTEMPTS:
                self._backoff(attempt)
                continue
            if status == 500 and attempt < MAX_ATTEMPTS_ON_500:
                self._backoff(attempt)
                continue
            if 300 <= status < 400:
                raise LL2SourceError(
                    f"Launch Library 2 answered with a redirect (HTTP {status}); "
                    "redirects are not followed"
                )
            raise LL2SourceError(f"Launch Library 2 answered HTTP {status}")
