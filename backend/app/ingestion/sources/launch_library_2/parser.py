"""Split LL2 launch objects into records, and derive read views.

``split_launch`` turns one received launch object into the launch record
and its payload-flight records. The stored content is the received
object itself (launch) and each element of ``rocket.payloads``
(payload flight); nothing is removed or filled in.

The views (``launch_view``, ``payload_flight_view``) are normalisation
for reading only: tolerant, derived from stored content, never stored.
Missing information stays missing (None).

Source semantics (design section 2):

* launch: ``source_updated_at`` = ``last_updated`` (None when absent,
  which is a warning, see section 6.4);
* payload flight: no ``last_updated`` of its own, so
  ``source_updated_at`` stays None; it is linked to its launch through
  ``subject_external_id`` = launch id.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from app.ingestion.sources.launch_library_2.schemas import (
    LaunchCore,
    PayloadFlightCore,
)

# Warning / failure category codes (design section 6.5).
MISSING_LAST_UPDATED = "missing_last_updated"
MISSING_ID = "missing_id"
PARSE_ERROR = "parse_error"
SUBJECT_CONFLICT = "subject_conflict"
WINDOW_INCOMPLETE = "window_incomplete"
COMPLETENESS_UNVERIFIED = "completeness_unverified"
MISSED_BY_LISTING = "missed_by_listing"
LOOKUP_ERROR = "lookup_error"


class LaunchParseError(ValueError):
    """A launch object that cannot be registered at all."""

    def __init__(self, category: str, message: str, external_id: str | None = None):
        super().__init__(message)
        self.category = category
        self.external_id = external_id


@dataclass(frozen=True)
class Issue:
    """A problem with one object; ``failed`` means it was not registered."""

    entity_type: str
    external_id: str | None
    category: str
    failed: bool
    detail: str = ""


@dataclass(frozen=True)
class ParsedPayloadFlight:
    external_id: str
    content: dict[str, Any]


@dataclass(frozen=True)
class ParsedLaunch:
    external_id: str
    last_updated: datetime | None
    net: datetime | None
    content: dict[str, Any]
    payload_flights: list[ParsedPayloadFlight] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def _identifier(value: Any) -> str | None:
    if isinstance(value, str):
        return value or None
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return None


def split_launch(raw: Any) -> ParsedLaunch:
    """Split one launch object; raises LaunchParseError when it has no
    usable id or invalid core fields."""
    if not isinstance(raw, dict):
        raise LaunchParseError(PARSE_ERROR, "Launch is not a JSON object")
    external_id = _identifier(raw.get("id"))
    if external_id is None:
        raise LaunchParseError(MISSING_ID, "Launch without id")
    try:
        core = LaunchCore.model_validate(raw)
    except ValidationError as exc:
        fields = sorted(
            {".".join(str(p) for p in e["loc"]) for e in exc.errors(include_input=False)}
        )
        raise LaunchParseError(
            PARSE_ERROR,
            f"Invalid launch fields: {', '.join(fields)}",
            external_id,
        ) from None

    launch_id = core.external_id
    issues: list[Issue] = []
    if core.last_updated is None:
        issues.append(
            Issue("launch", launch_id, MISSING_LAST_UPDATED, failed=False)
        )

    flights: list[ParsedPayloadFlight] = []
    rocket = raw.get("rocket")
    entries = rocket.get("payloads") if isinstance(rocket, dict) else None
    if entries is None:
        entries = []
    if not isinstance(entries, list):
        raise LaunchParseError(
            PARSE_ERROR, "rocket.payloads is not a list", launch_id
        )
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            issues.append(
                Issue("payload_flight", None, PARSE_ERROR, failed=True,
                      detail=f"launch={launch_id} index={index}")
            )
            continue
        try:
            flight = PayloadFlightCore.model_validate(entry)
        except ValidationError:
            issues.append(
                Issue("payload_flight", None, MISSING_ID, failed=True,
                      detail=f"launch={launch_id} index={index}")
            )
            continue
        flights.append(ParsedPayloadFlight(str(flight.id), entry))

    return ParsedLaunch(
        external_id=launch_id,
        last_updated=core.last_updated,
        net=core.net,
        content=raw,
        payload_flights=flights,
        issues=issues,
    )


# --- Read views (normalisation, not stored) -----------------------------------


def _get(value: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


@dataclass(frozen=True)
class LaunchView:
    external_id: str | None
    url: str | None
    name: str | None
    launch_designator: str | None
    status_name: str | None
    status_abbrev: str | None
    net: str | None
    net_precision: str | None
    window_start: str | None
    window_end: str | None
    last_updated: str | None
    mission_name: str | None
    mission_type: str | None
    mission_description: str | None
    orbit_name: str | None
    orbit_abbrev: str | None
    rocket_name: str | None
    rocket_full_name: str | None
    rocket_variant: str | None
    pad_name: str | None
    location_name: str | None
    provider_name: str | None
    provider_abbrev: str | None
    provider_type: str | None
    payload_flight_ids: tuple[str, ...]


def launch_view(content: dict[str, Any]) -> LaunchView:
    payloads = _get(content, "rocket", "payloads")
    flight_ids = tuple(
        identifier
        for identifier in (
            _identifier(_get(entry, "id")) for entry in (payloads or [])
            if isinstance(payloads, list)
        )
        if identifier is not None
    )
    return LaunchView(
        external_id=_identifier(content.get("id")),
        url=_get(content, "url"),
        name=_get(content, "name"),
        launch_designator=_get(content, "launch_designator"),
        status_name=_get(content, "status", "name"),
        status_abbrev=_get(content, "status", "abbrev"),
        net=_get(content, "net"),
        net_precision=_get(content, "net_precision", "name"),
        window_start=_get(content, "window_start"),
        window_end=_get(content, "window_end"),
        last_updated=_get(content, "last_updated"),
        mission_name=_get(content, "mission", "name"),
        mission_type=_get(content, "mission", "type"),
        mission_description=_get(content, "mission", "description"),
        orbit_name=_get(content, "mission", "orbit", "name"),
        orbit_abbrev=_get(content, "mission", "orbit", "abbrev"),
        rocket_name=_get(content, "rocket", "configuration", "name"),
        rocket_full_name=_get(content, "rocket", "configuration", "full_name"),
        rocket_variant=_get(content, "rocket", "configuration", "variant"),
        pad_name=_get(content, "pad", "name"),
        location_name=_get(content, "pad", "location", "name"),
        provider_name=_get(content, "launch_service_provider", "name"),
        provider_abbrev=_get(content, "launch_service_provider", "abbrev"),
        provider_type=_get(content, "launch_service_provider", "type", "name"),
        payload_flight_ids=flight_ids,
    )


@dataclass(frozen=True)
class PayloadFlightView:
    external_id: str | None
    url: str | None
    destination: str | None
    amount: int | None
    payload_id: str | None
    payload_name: str | None
    payload_description: str | None
    payload_type: str | None
    operator_name: str | None
    manufacturer_name: str | None
    mass_kg: float | None


def payload_flight_view(content: dict[str, Any]) -> PayloadFlightView:
    amount = content.get("amount")
    mass = _get(content, "payload", "mass")
    return PayloadFlightView(
        external_id=_identifier(content.get("id")),
        url=_get(content, "url"),
        destination=_get(content, "destination"),
        amount=amount if isinstance(amount, int) and not isinstance(amount, bool) else None,
        payload_id=_identifier(_get(content, "payload", "id")),
        payload_name=_get(content, "payload", "name"),
        payload_description=_get(content, "payload", "description"),
        payload_type=_get(content, "payload", "type", "name"),
        operator_name=_get(content, "payload", "operator", "name"),
        manufacturer_name=_get(content, "payload", "manufacturer", "name"),
        mass_kg=float(mass) if isinstance(mass, int | float) and not isinstance(mass, bool) else None,
    )
