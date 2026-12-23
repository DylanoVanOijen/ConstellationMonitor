"""The one central builder of LL2 requests (implementation design 9.3.1
(6); D34, decisions 147-150).

Every LL2 HTTP request is an ``LL2Request``: one validated
representation from which the stored request parameters
(``ExternalApiRequest.parameters``), the HTTP path and the HTTP query are
all derived. ``from_stored`` validates with ``LL2RequestPolicy`` (the
closed allowlist) **before** the request can be planned, and the client
sends exactly ``path`` and ``query``, so what is registered cannot differ
from what is sent. The only differences between stored and sent are
fixed and reversible: ``ids`` (array) <-> ``id`` (comma-joined) and
``launch_id`` -> path segment (``to_stored`` is the inverse, used by the
round-trip tests).

Pagination never follows a received ``next`` URL: ``next_page``
validates it, takes its ``offset`` and rebuilds the next page from the
original validated parameters. A ``next`` URL with another ``limit`` is
refused fail-closed (decision 150: that LL2 keeps the ``limit`` is an
external contract point to verify). Retries reuse the same
``LL2Request``.

Builds nothing from credentials: the API key travels only in the
``Authorization`` header of the client and is never a parameter.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from app.ingestion.requests.errors import RequestParameterInvalid
from app.ingestion.requests.policy import (
    LL2_TYPE_SPECS,
    LL2RequestPolicy,
    is_canonical_uuid,
)
from app.ingestion.sources.launch_library_2.config import LAUNCHES_PATH, THROTTLE_PATH
from app.ingestion.sources.launch_library_2.errors import (
    LL2NextPageLimitError,
    UnsafeNextUrlError,
)

_POLICY = LL2RequestPolicy()
LISTING_TYPES = ("launch_window_list", "launch_next_page")


@dataclass(frozen=True)
class LL2Request:
    """A validated LL2 request. Build it only through this module."""

    request_type: str
    _parameters: tuple[tuple[str, Any], ...]
    path: str
    query: tuple[tuple[str, str], ...]

    def stored(self) -> dict[str, Any]:
        """The parameters to store (a fresh copy)."""
        return {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in self._parameters
        }

    def query_params(self) -> dict[str, str]:
        return dict(self.query)


def _freeze(parameters: Mapping[str, Any]) -> tuple[tuple[str, Any], ...]:
    return tuple(
        (key, tuple(value) if isinstance(value, list) else value)
        for key, value in parameters.items()
    )


def from_stored(request_type: str, parameters: Mapping[str, Any]) -> LL2Request:
    """Validate ``parameters`` for ``request_type`` (closed allowlist,
    9.3.1 (2)-(5)) and derive the HTTP path and query from them.

    Raises ``RequestParameterNotAllowed`` / ``RequestParameterInvalid``
    before anything is planned (no row, no HTTP)."""
    _POLICY.validate_parameters(request_type, parameters)
    values = {
        key: list(value) if isinstance(value, (list, tuple)) else value
        for key, value in parameters.items()
    }
    if request_type == "throttle_status":
        return LL2Request(request_type, (), THROTTLE_PATH, ())
    if request_type == "launch_detail":
        path = f"{LAUNCHES_PATH}{values['launch_id']}/"
        query = tuple((key, value) for key, value in values.items() if key != "launch_id")
    else:
        path = LAUNCHES_PATH
        query = tuple(
            ("id", ",".join(value)) if key == "ids" else (key, value)
            for key, value in values.items()
        )
    return LL2Request(request_type, _freeze(values), path, query)


def to_stored(request_type: str, path: str, query: Mapping[str, str]) -> dict[str, Any]:
    """The inverse mapping (HTTP -> stored), for the round-trip tests."""
    stored: dict[str, Any] = {}
    if request_type == "launch_detail":
        stored["launch_id"] = path[len(LAUNCHES_PATH):].strip("/")
    for key, value in query.items():
        if key == "id":
            stored["ids"] = value.split(",")
        else:
            stored[key] = value
    return stored


# --- Builders per request type ---------------------------------------------


def window_list(*, limit: int, scope: Mapping[str, str],
                window: Mapping[str, str] | None = None) -> LL2Request:
    """``launch_window_list``: a window pass (with both ``last_updated``
    keys) or the reconciliation scope pass (without them)."""
    return from_stored("launch_window_list", {
        "mode": "detailed", "limit": str(limit), **scope, **(window or {}),
    })


def count(*, scope: Mapping[str, str], filters: Mapping[str, str]) -> LL2Request:
    """``launch_count``: ``limit`` 1, ``mode`` list."""
    return from_stored("launch_count", {"mode": "list", "limit": "1", **scope, **filters})


def id_lookup(ids: list[str]) -> LL2Request:
    return from_stored("launch_id_lookup", {
        "mode": "detailed", "limit": str(len(ids)), "ids": list(ids),
    })


def scope_check(ids: list[str], *, scope: Mapping[str, str]) -> LL2Request:
    return from_stored("launch_scope_check", {
        "mode": "list", "limit": str(len(ids)), "ids": list(ids), **scope,
    })


def detail(launch_id: str) -> LL2Request:
    if not is_canonical_uuid(launch_id):
        raise RequestParameterInvalid(
            "launch_detail", "LL2 request type 'launch_detail': the launch id is "
            "not a canonical UUID")
    return from_stored("launch_detail", {"launch_id": launch_id, "mode": "detailed"})


def throttle_status() -> LL2Request:
    return from_stored("throttle_status", {})


# --- Next page (9.3.1 (6); decision 150) --------------------------------------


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


def next_page(original: LL2Request, next_url: str, *, host: str) -> LL2Request:
    """The next page of a listing, rebuilt from ``original`` (a
    ``launch_window_list`` or an earlier ``launch_next_page``) plus the
    validated ``offset`` of ``next_url``; the URL itself is never sent."""
    if original.request_type not in LISTING_TYPES:
        raise RequestParameterInvalid(
            "launch_next_page", "LL2 request type 'launch_next_page' needs a listing "
            "request as its original")
    base = {key: value for key, value in original.stored().items() if key != "offset"}
    validate_next_url(next_url, host=host, path=LAUNCHES_PATH, original_params=base)
    received = dict(parse_qsl(urlsplit(next_url).query, keep_blank_values=True))
    if "offset" not in received:
        raise UnsafeNextUrlError("next URL refused: no offset")
    if received.get("limit", base["limit"]) != base["limit"]:
        raise LL2NextPageLimitError(
            "next URL refused: its limit differs from the original request "
            "(the LL2 next-page limit contract is not verified; fail-closed)"
        )
    # The offset is checked against 9.3.1 (3) by the policy (canonical,
    # 0..20,000): outside it RequestParameterInvalid, before ``plan``.
    return from_stored("launch_next_page", {**base, "offset": received["offset"]})


assert set(LL2_TYPE_SPECS) == {
    "launch_window_list", "launch_count", "launch_next_page", "launch_id_lookup",
    "launch_scope_check", "launch_detail", "throttle_status",
}
