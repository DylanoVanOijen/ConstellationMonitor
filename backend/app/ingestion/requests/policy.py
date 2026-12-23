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
  ``reason``, ``error_category``). The reserved category
  ``interrupted`` is refused at construction (D34, decision 145): only
  ``recovery.py`` writes it.
* ``LL2RequestPolicy``: the concrete LL2 policy: the closed allowlist of
  the seven request types with required and optional keys, fixed
  values, combination rules and value bounds of section 9.3.1 (D34,
  decisions 147-150); none of the hooks applies.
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
from app.ingestion.requests.vocabulary import ERROR_CATEGORIES, RECOVERY_ERROR_CATEGORY
from app.models.external_api import REQUEST_IDENTIFIER_PATTERN

_IDENTIFIER = re.compile(REQUEST_IDENTIFIER_PATTERN)


# --- Hook result ---------------------------------------------------------------


@dataclass(frozen=True)
class HookResult:
    """Structured result of a policy hook (D29, decision 112).

    ``allowed``: ``reason`` and ``error_category`` are empty.
    ``refused``: a stable ``reason`` code and an ``error_category`` from
    the request error categories, never ``interrupted`` (D34, decision
    145: reserved for recovery; refused here, at construction, before
    the gate writes anything).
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
            if self.error_category == RECOVERY_ERROR_CATEGORY:
                raise ValueError(
                    "a hook result cannot use the error category reserved for recovery"
                )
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

LL2_MAX_IDS = 50  # the LL2 importer derives LOOKUP_BATCH_SIZE from this (9.3.1 (3))
LL2_MAX_LIMIT = 100  # MAX_PAGE_SIZE of the LL2 adapter (9.3.1 (3))
LL2_MAX_OFFSET = 20_000  # D34, decision 149


@dataclass(frozen=True)
class LL2TypeSpec:
    """The closed parameter rules of one LL2 request type (9.3.1 (2))."""

    request_class: str
    required: frozenset[str]
    optional: frozenset[str] = frozenset()
    fixed: Mapping[str, str] = field(default_factory=dict)

    @property
    def allowed(self) -> frozenset[str]:
        return self.required | self.optional


_SCOPE_REQUIRED = frozenset({"net__gte", "include_suborbital"})
_LISTING_OPTIONAL = frozenset({"net__lte", "last_updated__gte", "last_updated__lte"})

# Section 9.3.1 (1), (2) [Decided, D34, decision 147; decision 57 unchanged].
LL2_TYPE_SPECS: Mapping[str, LL2TypeSpec] = {
    "launch_window_list": LL2TypeSpec(
        LL2_CLASS_API, frozenset({"mode", "limit"}) | _SCOPE_REQUIRED,
        _LISTING_OPTIONAL, {"mode": "detailed"},
    ),
    "launch_count": LL2TypeSpec(
        LL2_CLASS_API, frozenset({"mode", "limit"}) | _SCOPE_REQUIRED,
        _LISTING_OPTIONAL, {"mode": "list", "limit": "1"},
    ),
    "launch_next_page": LL2TypeSpec(
        LL2_CLASS_API, frozenset({"mode", "limit", "offset"}) | _SCOPE_REQUIRED,
        _LISTING_OPTIONAL, {"mode": "detailed"},
    ),
    "launch_id_lookup": LL2TypeSpec(
        LL2_CLASS_API, frozenset({"mode", "limit", "ids"}), frozenset(),
        {"mode": "detailed"},
    ),
    "launch_scope_check": LL2TypeSpec(
        LL2_CLASS_API, frozenset({"mode", "limit", "ids"}) | _SCOPE_REQUIRED,
        frozenset({"net__lte"}), {"mode": "list"},
    ),
    "launch_detail": LL2TypeSpec(
        LL2_CLASS_API, frozenset({"launch_id", "mode"}), frozenset(),
        {"mode": "detailed"},
    ),
    "throttle_status": LL2TypeSpec(LL2_CLASS_THROTTLE_STATUS, frozenset()),
}

# Request type -> (class, allowed keys); kept for callers of the WP4 name.
LL2_REQUEST_TYPES: dict[str, tuple[str, frozenset[str]]] = {
    name: (spec.request_class, spec.allowed) for name, spec in LL2_TYPE_SPECS.items()
}

# Canonical decimal integers: no sign, no leading zero (``0`` itself allowed).
_CANONICAL_INT = re.compile(r"^(0|[1-9][0-9]*)$")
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


def is_canonical_uuid(value: object) -> bool:
    """The canonical lowercase hyphenated form (9.3.1 (5), decision 148)."""
    return isinstance(value, str) and bool(_UUID.fullmatch(value))


def canonical_int(value: object, minimum: int, maximum: int) -> bool:
    """A canonical decimal integer string within ``[minimum, maximum]``."""
    if not isinstance(value, str) or len(value) > 6 or not _CANONICAL_INT.fullmatch(value):
        return False
    return minimum <= int(value) <= maximum


_LL2_VALUE_RULES = {
    "mode": lambda v: v in ("list", "detailed"),
    "limit": lambda v: canonical_int(v, 1, LL2_MAX_LIMIT),
    "offset": lambda v: canonical_int(v, 0, LL2_MAX_OFFSET),
    "net__gte": _is_api_datetime,
    "net__lte": _is_api_datetime,
    "last_updated__gte": _is_api_datetime,
    "last_updated__lte": _is_api_datetime,
    "include_suborbital": lambda v: v in ("true", "false"),
    "launch_id": is_canonical_uuid,
    "ids": lambda v: (
        isinstance(v, list) and 0 < len(v) <= LL2_MAX_IDS
        and all(is_canonical_uuid(item) for item in v)
        and len(set(v)) == len(v)
    ),
}


class LL2RequestPolicy(RequestPolicy):
    """Launch Library 2 (section 9.3.1; D34, decisions 147-150). No
    windows, slots, schedules or authentication rules: every hook keeps
    its neutral behaviour.

    Checks, in this order, each raising before anything is written: the
    request type; the parameters are an object; every key is allowed for
    the type (``RequestParameterNotAllowed``); every value meets its
    value rule; fixed values; required keys; the combination rules (all
    ``RequestParameterInvalid``). Messages name the type and the key,
    never a value.
    """

    def request_class_for(self, request_type: str) -> str:
        return self._spec(request_type).request_class

    @staticmethod
    def _spec(request_type: object) -> LL2TypeSpec:
        spec = LL2_TYPE_SPECS.get(request_type) if isinstance(request_type, str) else None
        if spec is None:
            raise RequestParameterNotAllowed(
                None, f"Unknown LL2 request type {describe_type(request_type)}"
            )
        return spec

    def validate_parameters(self, request_type: str, parameters: Mapping[str, Any]) -> None:
        spec = self._spec(request_type)
        if not isinstance(parameters, Mapping):
            raise RequestParameterInvalid(
                request_type,
                f"Parameters of LL2 request type '{request_type}' must be an object",
            )

        def invalid(message: str) -> RequestParameterInvalid:
            return RequestParameterInvalid(
                request_type, f"LL2 request type '{request_type}': {message}"
            )

        for key in sorted(parameters, key=str):
            if not isinstance(key, str) or key not in spec.allowed:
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
        for key, value in spec.fixed.items():
            if key in parameters and parameters[key] != value:
                raise invalid(f"parameter '{key}' must have its fixed value")
        missing = sorted(spec.required - set(parameters))
        if missing:
            raise invalid("missing required parameter(s) " + ", ".join(
                f"'{key}'" for key in missing))
        self._combinations(request_type, parameters, invalid)

    @staticmethod
    def _combinations(request_type: str, parameters: Mapping[str, Any], invalid) -> None:
        has_gte = "last_updated__gte" in parameters
        has_lte = "last_updated__lte" in parameters
        if request_type == "launch_count":
            if has_lte and not has_gte:
                raise invalid("'last_updated__lte' needs 'last_updated__gte'")
        elif has_gte != has_lte:
            raise invalid("'last_updated__gte' and 'last_updated__lte' go together")
        if request_type in ("launch_id_lookup", "launch_scope_check"):
            if parameters["limit"] != str(len(parameters["ids"])):
                raise invalid("'limit' must equal the number of ids")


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
