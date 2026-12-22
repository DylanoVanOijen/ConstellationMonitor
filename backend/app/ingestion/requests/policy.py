"""Policies of the request register (implementation design 5.1.1).

* ``RequestPolicy``: the generic, source-specific contract. Required:
  ``request_class_for`` and ``validate_parameters``. Three hooks with
  neutral behaviour: ``extra_refusal`` (allowed), ``schedule_allows``
  (allowed), ``class_slot`` (no slot). The register runs the hooks inside
  the gate transaction, after the scope lock, in the order
  ``extra_refusal`` -> ``schedule_allows`` -> ``class_slot`` (D29,
  decision 112). Hooks **only read**: no INSERT, UPDATE, DELETE, no
  explicit lock, no HTTP.
* ``HookResult``: the structured result of a hook (``outcome``,
  ``reason``, ``error_category``).
* ``LL2RequestPolicy``: the concrete LL2 policy (types, classes and the
  parameter allowlist of section 9.3; none of the hooks applies).
* ``ScopeRequestPolicy`` and ``SCOPE_REQUEST_POLICIES``: the account
  windows and non-counting classes, once per account scope, in an
  explicit in-code registry keyed by the scope key (D28 decision 111;
  D29 decision 116). The ``spacetrack`` entry belongs to WP8; until then
  a register for that scope is refused with a configuration error.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.ingestion.requests.errors import (
    RequestParameterInvalid,
    RequestParameterNotAllowed,
)
from app.ingestion.requests.vocabulary import ERROR_CATEGORIES
from app.models.external_api import REQUEST_IDENTIFIER_PATTERN

_IDENTIFIER = re.compile(REQUEST_IDENTIFIER_PATTERN)


# --- Hook result ---------------------------------------------------------------


@dataclass(frozen=True)
class HookResult:
    """Structured result of a policy hook (D29, decision 112).

    ``allowed``: ``reason`` and ``error_category`` are empty.
    ``refused``: a stable ``reason`` code and an ``error_category`` from
    the request error categories.
    """

    outcome: Literal["allowed", "refused"]
    reason: str | None = None
    error_category: str | None = None

    def __post_init__(self) -> None:
        if self.outcome == "allowed":
            if self.reason is not None or self.error_category is not None:
                raise ValueError("an allowed hook result has no reason or category")
        elif self.outcome == "refused":
            if not self.reason or not _IDENTIFIER.fullmatch(self.reason):
                raise ValueError("a refused hook result needs a stable reason code")
            if self.error_category not in ERROR_CATEGORIES:
                raise ValueError("a refused hook result needs a request error category")
        else:
            raise ValueError("hook outcome must be 'allowed' or 'refused'")

    @property
    def refused(self) -> bool:
        return self.outcome == "refused"


ALLOWED = HookResult("allowed")


def refused(reason: str, error_category: str) -> HookResult:
    return HookResult("refused", reason, error_category)


@dataclass(frozen=True)
class RequestView:
    """Read-only view of the request being gated, passed to
    ``extra_refusal``."""

    id: int
    external_data_source_id: int
    import_run_id: int
    account_scope_id: int
    request_class: str
    request_type: str


# --- Source policy contract ------------------------------------------------------


class RequestPolicy:
    """Generic, source-specific request policy. Subclasses implement the
    two required members and override a hook only when the source uses
    it."""

    def request_class_for(self, request_type: str) -> str:
        raise NotImplementedError

    def validate_parameters(self, request_type: str, parameters: Mapping[str, Any]) -> None:
        """Raise ``RequestParameterNotAllowed`` or ``RequestParameterInvalid``."""
        raise NotImplementedError

    # Hooks (neutral behaviour). They only read.

    def extra_refusal(self, db: Session, request: RequestView, now: datetime) -> HookResult:
        return ALLOWED

    def schedule_allows(self, request_class: str, now: datetime) -> HookResult:
        return ALLOWED

    def class_slot(self, request_class: str, now: datetime) -> str | None:
        """The slot key of a class with a "once per slot" rule, or None.
        The register reads under the scope lock whether the slot is taken."""
        return None


def describe_type(request_type: object) -> str:
    """The request type for a message, only when it is a plain identifier."""
    if isinstance(request_type, str) and _IDENTIFIER.fullmatch(request_type):
        return f"'{request_type}'"
    return "(not an identifier)"


# --- LL2 ---------------------------------------------------------------------


LL2_CLASS_API = "ll2_api"
LL2_CLASS_THROTTLE_STATUS = "ll2_throttle_status"

_LL2_FILTER_KEYS = frozenset({
    "net__gte", "net__lte", "include_suborbital",
    "last_updated__gte", "last_updated__lte",
})
_LL2_LISTING_KEYS = frozenset({"mode", "limit"}) | _LL2_FILTER_KEYS

# Section 9.3 [Approved, decision 57; mapping Proposal].
LL2_REQUEST_TYPES: dict[str, tuple[str, frozenset[str]]] = {
    "launch_window_list": (LL2_CLASS_API, _LL2_LISTING_KEYS),
    "launch_count": (LL2_CLASS_API, _LL2_LISTING_KEYS),
    "launch_next_page": (
        LL2_CLASS_API, frozenset({"limit", "offset"}) | _LL2_LISTING_KEYS,
    ),
    "launch_id_lookup": (LL2_CLASS_API, frozenset({"mode", "limit", "ids"})),
    "launch_scope_check": (
        LL2_CLASS_API,
        frozenset({"mode", "limit", "net__gte", "net__lte",
                   "include_suborbital", "ids"}),
    ),
    "launch_detail": (LL2_CLASS_API, frozenset({"launch_id", "mode"})),
    "throttle_status": (LL2_CLASS_THROTTLE_STATUS, frozenset()),
}
LL2_MAX_IDS = 50  # LOOKUP_BATCH_SIZE of the LL2 importer

_DIGITS = re.compile(r"^[0-9]+$")
_API_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def _is_api_datetime(value: object) -> bool:
    if not isinstance(value, str) or not _API_DATETIME.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def _is_uuid(value: object) -> bool:
    return isinstance(value, str) and bool(_UUID.fullmatch(value))


_LL2_VALUE_RULES = {
    "mode": lambda v: v in ("list", "detailed"),
    "limit": lambda v: isinstance(v, str) and bool(_DIGITS.fullmatch(v)),
    "offset": lambda v: isinstance(v, str) and bool(_DIGITS.fullmatch(v)),
    "net__gte": _is_api_datetime,
    "net__lte": _is_api_datetime,
    "last_updated__gte": _is_api_datetime,
    "last_updated__lte": _is_api_datetime,
    "include_suborbital": lambda v: v in ("true", "false"),
    "launch_id": _is_uuid,
    "ids": lambda v: (
        isinstance(v, list) and 0 < len(v) <= LL2_MAX_IDS
        and all(_is_uuid(item) for item in v)
    ),
}


class LL2RequestPolicy(RequestPolicy):
    """Launch Library 2 (section 9.3). No windows, slots, schedules or
    authentication rules: every hook keeps its neutral behaviour."""

    def request_class_for(self, request_type: str) -> str:
        entry = LL2_REQUEST_TYPES.get(request_type) if isinstance(request_type, str) else None
        if entry is None:
            raise RequestParameterNotAllowed(
                None, f"Unknown LL2 request type {describe_type(request_type)}"
            )
        return entry[0]

    def validate_parameters(self, request_type: str, parameters: Mapping[str, Any]) -> None:
        self.request_class_for(request_type)
        _, allowed = LL2_REQUEST_TYPES[request_type]
        if not isinstance(parameters, Mapping):
            raise RequestParameterInvalid(
                request_type,
                f"Parameters of LL2 request type '{request_type}' must be an object",
            )
        for key in sorted(parameters, key=str):
            if not isinstance(key, str) or key not in allowed:
                path = key if isinstance(key, str) and _IDENTIFIER.fullmatch(key) else "(key)"
                raise RequestParameterNotAllowed(
                    request_type,
                    f"Parameter '{path}' is not allowed for LL2 request type "
                    f"'{request_type}'",
                )
            if not _LL2_VALUE_RULES[key](parameters[key]):
                raise RequestParameterInvalid(
                    request_type,
                    f"Parameter '{key}' of LL2 request type '{request_type}' "
                    "has an invalid value",
                )


# --- Scope-wide policy ---------------------------------------------------------


@dataclass(frozen=True)
class AccountWindow:
    """A sliding account window: at most ``limit`` counting requests whose
    start of sending lies within ``window`` (strict lower bound)."""

    window: timedelta
    limit: int


@dataclass(frozen=True)
class ScopeRequestPolicy:
    """Account windows and non-counting classes of one account scope."""

    windows: tuple[AccountWindow, ...] = ()
    non_counting_classes: frozenset[str] = field(default_factory=frozenset)

    def configuration_problems(self) -> list[str]:
        """Violations of ``N >= 1`` and ``w > 0`` (5.1.1)."""
        problems = []
        for window in self.windows:
            if not isinstance(window.limit, int) or window.limit < 1:
                problems.append("window limit must be at least 1")
            if not isinstance(window.window, timedelta) or window.window <= timedelta(0):
                problems.append("window length must be positive")
        return problems


# The explicit in-code registry (D29, decision 116). LL2 scopes: no
# windows; ll2_throttle_status does not count (decision 58). The
# spacetrack entry (20/60 s, 200/3,600 s) is added in WP8.
SCOPE_REQUEST_POLICIES: Mapping[str, ScopeRequestPolicy] = {
    "launch_library_2_production": ScopeRequestPolicy(
        non_counting_classes=frozenset({LL2_CLASS_THROTTLE_STATUS}),
    ),
    "launch_library_2_development": ScopeRequestPolicy(
        non_counting_classes=frozenset({LL2_CLASS_THROTTLE_STATUS}),
    ),
}
