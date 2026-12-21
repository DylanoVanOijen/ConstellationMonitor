"""LL2 parser: splitting launches into records, and read views."""

import copy
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.ingestion.sources.launch_library_2.parser import (
    MISSING_ID,
    MISSING_LAST_UPDATED,
    PARSE_ERROR,
    LaunchParseError,
    launch_view,
    payload_flight_view,
    split_launch,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ll2"
LAUNCH_ID = "f059a1e3-6b4e-4f1b-9a9b-1d2c3e4f5a6b"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def test_split_launch_with_payload_flights() -> None:
    raw = load("launch_detailed.json")
    original = copy.deepcopy(raw)
    parsed = split_launch(raw)

    assert parsed.external_id == LAUNCH_ID
    assert parsed.last_updated == datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
    assert parsed.net == datetime(2026, 11, 29, 21, 14, 30, tzinfo=timezone.utc)
    assert parsed.issues == []
    # The stored content is the received object, unchanged.
    assert parsed.content is raw and raw == original
    assert [f.external_id for f in parsed.payload_flights] == ["31001", "31002"]
    assert parsed.payload_flights[0].content is raw["rocket"]["payloads"][0]


def test_launch_without_payloads() -> None:
    parsed = split_launch(load("launch_without_payloads.json"))
    assert parsed.payload_flights == [] and parsed.issues == []


@pytest.mark.parametrize("rocket", [None, {}, {"payloads": None}])
def test_launch_without_rocket_or_payload_list(rocket) -> None:
    raw = load("launch_without_payloads.json")
    raw["rocket"] = rocket
    assert split_launch(raw).payload_flights == []


def test_launch_without_last_updated_is_kept_with_a_warning() -> None:
    raw = load("launch_detailed.json")
    del raw["last_updated"]
    parsed = split_launch(raw)
    assert parsed.last_updated is None
    assert [(i.category, i.failed, i.external_id) for i in parsed.issues] == [
        (MISSING_LAST_UPDATED, False, LAUNCH_ID)
    ]
    raw["last_updated"] = None
    assert split_launch(raw).issues[0].category == MISSING_LAST_UPDATED


@pytest.mark.parametrize(
    ("mutate", "category"),
    [
        (lambda l: l.pop("id"), MISSING_ID),
        (lambda l: l.update(id=None), MISSING_ID),
        (lambda l: l.update(id="not-a-uuid"), PARSE_ERROR),
        (lambda l: l.update(last_updated="yesterday"), PARSE_ERROR),
        (lambda l: l.update(last_updated="2026-11-30T10:00:00"), PARSE_ERROR),  # naive
        (lambda l: l["rocket"].update(payloads={"id": 1}), PARSE_ERROR),
    ],
)
def test_unusable_launches(mutate, category) -> None:
    raw = load("launch_detailed.json")
    mutate(raw)
    with pytest.raises(LaunchParseError) as exc_info:
        split_launch(raw)
    assert exc_info.value.category == category


def test_launch_that_is_not_an_object() -> None:
    with pytest.raises(LaunchParseError):
        split_launch(["x"])


def test_payload_flight_without_id_fails_alone() -> None:
    raw = load("launch_detailed.json")
    del raw["rocket"]["payloads"][0]["id"]
    raw["rocket"]["payloads"].append("garbage")
    raw["rocket"]["payloads"].append({"id": "31009"})  # string id is not the schema's integer
    parsed = split_launch(raw)
    assert [f.external_id for f in parsed.payload_flights] == ["31002"]
    assert [(i.entity_type, i.category, i.failed) for i in parsed.issues] == [
        ("payload_flight", MISSING_ID, True),
        ("payload_flight", PARSE_ERROR, True),
        ("payload_flight", MISSING_ID, True),
    ]


def test_launch_view_maps_existing_fields_only() -> None:
    view = launch_view(load("launch_detailed.json"))
    assert view.external_id == LAUNCH_ID
    assert view.name == "Example Heavy | Broadband Group 12"
    assert view.launch_designator == "2026-245"
    assert (view.status_name, view.status_abbrev) == ("Launch Successful", "Success")
    assert view.net == "2026-11-29T21:14:30Z"
    assert (view.window_start, view.window_end) == ("2026-11-29T21:14:30Z", "2026-11-29T23:44:30Z")
    assert view.net_precision == "Second"
    assert (view.mission_name, view.mission_type, view.orbit_abbrev) == ("Broadband Group 12", "Communications", "LEO")
    assert (view.rocket_name, view.rocket_full_name) == ("Example Heavy", "Example Heavy Block 5")
    assert (view.pad_name, view.location_name) == ("Example Launch Complex 39", "Example Space Center")
    assert (view.provider_name, view.provider_type) == ("Example Space Corporation", "Commercial")
    assert view.last_updated == "2026-11-30T10:00:00Z"
    assert view.url.endswith(f"/launches/{LAUNCH_ID}/")
    assert view.payload_flight_ids == ("31001", "31002")


def test_launch_view_keeps_missing_information_missing() -> None:
    view = launch_view(load("launch_without_payloads.json"))
    assert view.launch_designator is None
    assert view.mission_name is None and view.orbit_name is None
    assert view.pad_name is None and view.location_name is None
    assert view.payload_flight_ids == ()
    assert launch_view({}).name is None


def test_payload_flight_view() -> None:
    raw = load("launch_detailed.json")
    group = payload_flight_view(raw["rocket"]["payloads"][0])
    assert (group.external_id, group.amount, group.payload_id) == ("31001", 22, "5501")
    assert (group.payload_name, group.payload_type) == ("Broadband Satellite v3", "Communications")
    assert (group.operator_name, group.manufacturer_name) == ("Example Space Corporation",) * 2
    assert group.mass_kg == 800.0
    assert group.destination == "Low Earth Orbit"
    assert group.url.endswith("/payload_flights/31001/")
    single = payload_flight_view(raw["rocket"]["payloads"][1])
    assert single.mass_kg is None and single.destination is None
    # No identification fields LL2 does not deliver.
    assert not hasattr(group, "norad_id") and not hasattr(group, "cospar_id")
