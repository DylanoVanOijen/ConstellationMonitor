"""Typed configuration, run parameters and tolerant response models.

* ``LL2SourceConfiguration`` is the data source's stored configuration
  (non-secret import scope).
* ``LL2RunParameters`` are stored on every import run and copied as-is
  by a retry.
* The response models validate only the fields the importer relies on
  (``extra="ignore"``, so fields LL2 adds without a version bump are
  accepted). The stored content is always the received object itself,
  never a model dump.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time, timezone
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from app.ingestion.sources.launch_library_2.config import MAX_PAGE_SIZE

_FORBID = ConfigDict(extra="forbid", hide_input_in_errors=True)
_TOLERANT = ConfigDict(extra="ignore", hide_input_in_errors=True)

DEFAULT_NET_FROM = date(2019, 1, 1)
RunKind = Literal["initial", "incremental", "reconciliation"]


class LL2Scope(BaseModel):
    """Which launches are imported: by NET date, optionally without
    suborbital launches. A different scope has its own checkpoint."""

    model_config = _FORBID

    net_from: date = DEFAULT_NET_FROM
    net_to: date | None = None
    include_suborbital: bool = False

    @model_validator(mode="after")
    def _check_range(self) -> LL2Scope:
        if self.net_to is not None and self.net_to < self.net_from:
            raise ValueError("net_to cannot be earlier than net_from")
        return self

    def query_params(self) -> dict[str, str]:
        params = {
            "net__gte": format_api_datetime(
                datetime.combine(self.net_from, time.min, tzinfo=timezone.utc)
            ),
            "include_suborbital": "true" if self.include_suborbital else "false",
        }
        if self.net_to is not None:
            params["net__lte"] = format_api_datetime(
                datetime.combine(self.net_to, time(23, 59, 59), tzinfo=timezone.utc)
            )
        return params

    def contains_net(self, net: datetime | None) -> bool | None:
        """Whether a NET falls in the scope; None when the NET is unknown."""
        if net is None:
            return None
        day = net.astimezone(timezone.utc).date()
        if day < self.net_from:
            return False
        return self.net_to is None or day <= self.net_to

    def fingerprint(self) -> str:
        """Short, stable identifier of the scope (used in run keys)."""
        canonical = json.dumps(
            self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode()).hexdigest()[:12]


class LL2SourceConfiguration(BaseModel):
    """Stored configuration of an LL2 data source (no credentials)."""

    model_config = _FORBID

    scope: LL2Scope = Field(default_factory=LL2Scope)


class LL2RunParameters(BaseModel):
    """Stored on each import run; a retry reuses them unchanged."""

    model_config = _FORBID

    kind: RunKind
    scope: LL2Scope
    window_from: AwareDatetime
    window_to: AwareDatetime
    page_size: int = Field(ge=1, le=MAX_PAGE_SIZE)
    fingerprint_version: int = Field(ge=1)
    adapter_version: int = Field(ge=1)

    @field_validator("window_from", "window_to")
    @classmethod
    def _whole_seconds_utc(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc).replace(microsecond=0)

    @model_validator(mode="after")
    def _check_window(self) -> LL2RunParameters:
        if self.window_from >= self.window_to:
            raise ValueError("window_from must be earlier than window_to")
        return self


def format_api_datetime(value: datetime) -> str:
    """ISO-8601 in UTC with whole seconds and ``Z`` (assumption A4)."""
    return (
        value.astimezone(timezone.utc)
        .replace(microsecond=0)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


# --- Responses ---------------------------------------------------------------


class LL2ResponseError(ValueError):
    """A response that does not have the documented shape."""


class LL2Page(BaseModel):
    """The paginated envelope (``count``, ``next``, ``previous``,
    ``results``); results stay raw dictionaries."""

    model_config = _TOLERANT

    count: int = Field(ge=0)
    next: str | None = None
    previous: str | None = None
    results: list[dict[str, Any]]


class LaunchCore(BaseModel):
    """The launch fields the importer relies on."""

    model_config = _TOLERANT

    id: UUID
    last_updated: AwareDatetime | None = None
    net: AwareDatetime | None = None

    @property
    def external_id(self) -> str:
        return str(self.id)


class PayloadFlightCore(BaseModel):
    model_config = _TOLERANT

    id: int = Field(strict=True)


def parse_page(data: Any) -> LL2Page:
    try:
        page = LL2Page.model_validate(data)
    except ValidationError as exc:
        raise LL2ResponseError(
            "Unexpected Launch Library 2 response shape: "
            + "; ".join(
                f"{'.'.join(str(p) for p in error['loc']) or '$'}: {error['msg']}"
                for error in exc.errors(include_input=False, include_context=False)
            )
        ) from None
    if len(page.results) > page.count:
        raise LL2ResponseError(
            "Unexpected Launch Library 2 response: more results than count"
        )
    return page
