"""Versioned fingerprints of Launch Library 2 content (design section 5).

The fingerprint is a SHA-256 over a *projection* of the content: a deep
copy with aggregate counters and time-dependent values of related
objects removed. It is only used to decide whether newly received
content is equivalent to the record's current payload; the stored
content itself is never changed.

Version rules:

* A version is frozen once used: its key sets and algorithm never
  change. A change is a new version; old versions stay in
  ``FINGERPRINTS``. ``tests/test_ll2_fingerprint.py`` pins every version
  with a golden digest.
* Unknown or new fields are part of the fingerprint, so they count as a
  change.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

LAUNCH = "launch"
PAYLOAD_FLIGHT = "payload_flight"

# --- Projection v1 (approved, frozen) ----------------------------------------

# A. Removed inside any nested object or array element (depth >= 1),
#    never at the top level of the stored object.
NESTED_EXCLUDED_KEYS_V1 = frozenset(
    {
        # Launch and landing counters of agencies, pads, locations,
        # launcher / spacecraft configurations and families, boosters,
        # celestial bodies and landing locations.
        "total_launch_count",
        "consecutive_successful_launches",
        "successful_launches",
        "failed_launches",
        "pending_launches",
        "consecutive_successful_landings",
        "successful_landings",
        "failed_landings",
        "attempted_landings",
        "successful_landings_spacecraft",
        "failed_landings_spacecraft",
        "attempted_landings_spacecraft",
        "successful_landings_payload",
        "failed_landings_payload",
        "attempted_landings_payload",
        "total_landing_count",
        "total_attempted_launches",
        "total_attempted_landings",
        "fastest_turnaround",
        # Pad counter and the ordinal counters of nested launches.
        "orbital_launch_attempt_count",
        "location_launch_attempt_count",
        "pad_launch_attempt_count",
        "agency_launch_attempt_count",
        "orbital_launch_attempt_count_year",
        "location_launch_attempt_count_year",
        "pad_launch_attempt_count_year",
        "agency_launch_attempt_count_year",
        # Booster (LauncherNormal).
        "flights",
        "last_launch_date",
        # Spacecraft.
        "flights_count",
        "mission_ends_count",
        "in_space",
        "time_in_space",
        "time_docked",
        # Astronauts.
        "age",
        "eva_time",
        "last_flight",
        # Spacecraft flight still under way.
        "duration",
    }
)

# B + C. Removed at the top level of a launch object only: computed from
# other launches (pad turnaround and the launch's own ordinal counters).
LAUNCH_TOP_LEVEL_EXCLUDED_KEYS_V1 = frozenset(
    {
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
)


def _project_nested(value: Any, excluded: frozenset[str]) -> Any:
    if isinstance(value, dict):
        return {
            key: _project_nested(item, excluded)
            for key, item in value.items()
            if key not in excluded
        }
    if isinstance(value, list):
        return [_project_nested(item, excluded) for item in value]
    return value


def project_v1(entity_type: str, content: dict[str, Any]) -> dict[str, Any]:
    """The v1 projection of one stored object (a deep copy)."""
    top_level_excluded = (
        LAUNCH_TOP_LEVEL_EXCLUDED_KEYS_V1 if entity_type == LAUNCH else frozenset()
    )
    return {
        key: _project_nested(value, NESTED_EXCLUDED_KEYS_V1)
        for key, value in content.items()
        if key not in top_level_excluded
    }


def fingerprint_v1(entity_type: str, content: dict[str, Any]) -> str:
    projection = project_v1(entity_type, content)
    canonical = json.dumps(
        projection,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(f"ll2-fp-v1:{canonical}".encode()).hexdigest()


FINGERPRINTS = {1: fingerprint_v1}
CURRENT_FINGERPRINT_VERSION = 1
