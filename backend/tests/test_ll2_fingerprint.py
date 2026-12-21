"""LL2 fingerprint projection v1 (design section 5.2): frozen and pinned."""

import copy
import json
from pathlib import Path

import pytest

from app.ingestion.registry import AdapterRegistry
from app.ingestion.sources.launch_library_2.adapter import (
    ENTITY_TYPES,
    register_launch_library_2,
)
from app.ingestion.sources.launch_library_2.fingerprint import (
    CURRENT_FINGERPRINT_VERSION,
    FINGERPRINTS,
    LAUNCH_TOP_LEVEL_EXCLUDED_KEYS_V1,
    NESTED_EXCLUDED_KEYS_V1,
    fingerprint_v1,
    project_v1,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ll2"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


# Golden digests: changing projection v1 in any way breaks these. A new
# projection must be a new version, never an edit of v1.
GOLDEN_V1 = {
    ("launch", "launch_detailed.json"): "cb48ae39c8e306a8b52a5d8fe0e7ca206215a9bd1060fc1821db697b74b24eac",
    ("payload_flight", "launch_detailed.json#payloads[0]"): "749b894720cd6feec5679922ea92d8b5107e3378079c66cb63e801668cc7054c",
    ("launch", "launch_without_payloads.json"): "c0eefd60fe516988ab725a48a2eb0358231e8c73efce805dafd5914ec550ae27",
}


def _content(source: str) -> dict:
    name, _, part = source.partition("#")
    content = load(name)
    return content["rocket"]["payloads"][0] if part else content


@pytest.mark.parametrize(("entity_type", "source"), list(GOLDEN_V1))
def test_v1_golden_digests(entity_type: str, source: str) -> None:
    assert fingerprint_v1(entity_type, _content(source)) == GOLDEN_V1[(entity_type, source)]


def test_v1_key_sets_are_frozen() -> None:
    assert len(NESTED_EXCLUDED_KEYS_V1) == 38
    assert LAUNCH_TOP_LEVEL_EXCLUDED_KEYS_V1 == {
        "pad_turnaround",
        "orbital_launch_attempt_count",
        "location_launch_attempt_count",
        "pad_launch_attempt_count",
        "agency_launch_attempt_count",
        "orbital_launch_attempt_count_year",
        "location_launch_attempt_count_year",
        "pad_launch_attempt_count_year",
        "agency_launch_attempt_count_year",
    }
    assert isinstance(NESTED_EXCLUDED_KEYS_V1, frozenset)
    assert FINGERPRINTS == {1: fingerprint_v1}
    assert CURRENT_FINGERPRINT_VERSION == 1


def test_projection_does_not_change_the_content() -> None:
    launch = load("launch_detailed.json")
    original = copy.deepcopy(launch)
    project_v1("launch", launch)
    fingerprint_v1("launch", launch)
    assert launch == original


def test_projection_removes_only_the_approved_keys() -> None:
    launch = load("launch_detailed.json")
    projection = project_v1("launch", launch)

    for key in LAUNCH_TOP_LEVEL_EXCLUDED_KEYS_V1:
        assert key not in projection
    provider = projection["launch_service_provider"]
    assert "total_launch_count" not in provider and "successful_landings_payload" not in provider
    assert provider["name"] == "Example Space Corporation"
    booster = projection["rocket"]["launcher_stage"][0]["launcher"]
    assert "flights" not in booster and "last_launch_date" not in booster
    assert booster["serial_number"] == "B9999" and booster["status"] == {"id": 1, "name": "Active"}
    stage = projection["rocket"]["launcher_stage"][0]
    assert stage["launcher_flight_number"] == 7 and stage["turn_around_time"] == "P59DT13H14M30S"
    pad = projection["pad"]
    assert "orbital_launch_attempt_count" not in pad and "total_launch_count" not in pad
    assert "total_landing_count" not in pad["location"]
    assert "total_attempted_launches" not in pad["location"]["celestial_body"]
    # Launch-own fields stay.
    for key in ("last_updated", "status", "net", "net_precision", "window_start",
                "window_end", "probability", "weather_concerns", "updates", "mission",
                "launch_designator", "image", "url"):
        assert projection[key] == launch[key]
    # Payload flights inside the launch: identity and content stay.
    flight = projection["rocket"]["payloads"][0]
    assert (flight["id"], flight["amount"], flight["payload"]["mass"]) == (31001, 22, 800.0)
    assert "total_launch_count" not in flight["payload"]["operator"]


def test_aggregate_changes_keep_the_fingerprint() -> None:
    launch = load("launch_detailed.json")
    before = fingerprint_v1("launch", launch)
    changed = copy.deepcopy(launch)
    changed["launch_service_provider"]["total_launch_count"] += 1
    changed["rocket"]["configuration"]["successful_launches"] += 1
    changed["rocket"]["launcher_stage"][0]["launcher"]["flights"] = 8
    changed["pad"]["total_launch_count"] += 1
    changed["pad"]["location"]["celestial_body"]["successful_launches"] += 1
    changed["orbital_launch_attempt_count"] += 1
    changed["pad_turnaround"] = "P1D"
    assert fingerprint_v1("launch", changed) == before


@pytest.mark.parametrize(
    "mutate",
    [
        lambda l: l.update(last_updated="2026-12-01T00:00:00Z"),
        lambda l: l["status"].update(name="Launch Failure"),
        lambda l: l.update(net="2026-11-30T21:14:30Z"),
        lambda l: l["rocket"]["payloads"][0].update(amount=21),
        lambda l: l["rocket"]["payloads"].pop(),
        lambda l: l["updates"].append({"id": 4002, "comment": "x"}),
        lambda l: l.update(brand_new_field=1),
        lambda l: l["pad"].update(brand_new_counter=1),
        lambda l: l["rocket"]["launcher_stage"][0]["launcher"]["status"].update(name="Retired"),
    ],
)
def test_real_or_unknown_changes_change_the_fingerprint(mutate) -> None:
    launch = load("launch_detailed.json")
    changed = copy.deepcopy(launch)
    mutate(changed)
    assert fingerprint_v1("launch", changed) != fingerprint_v1("launch", launch)


def test_top_level_rule_applies_to_launches_only() -> None:
    flight = load("launch_detailed.json")["rocket"]["payloads"][0]
    with_key = dict(flight, pad_turnaround="P1D")
    assert fingerprint_v1("payload_flight", with_key) != fingerprint_v1("payload_flight", flight)
    # Nested rule A applies to payload flights too.
    changed = copy.deepcopy(flight)
    changed["payload"]["operator"]["total_launch_count"] = 1
    changed["landing"]["landing_location"]["attempted_landings"] = 99
    assert fingerprint_v1("payload_flight", changed) == fingerprint_v1("payload_flight", flight)


def test_adapter_registration() -> None:
    registry = AdapterRegistry()
    register_launch_library_2(registry)
    register_launch_library_2(registry)  # idempotent
    for key in ("launch_library_2", "launch_library_2_dev", "launch_library_2_dev_historical"):
        spec = registry.get(key)
        assert spec.entity_types == ENTITY_TYPES == {"launch", "payload_flight"}
        assert spec.fingerprint_for(None) is fingerprint_v1
