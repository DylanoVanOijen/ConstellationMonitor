"""WP6b.4: the approved measurement protocol of PG-G11 (implementation
design 6.11.9.18 (14), (15)), tested on synthetic data only: the three
outcomes, technical validity, the split of the uncertainty, and the register
of an acceptance series. No database, no delay, no measurement; nothing here
is evidence for PG-G11."""

import json
import math
import os
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.orm import sessionmaker

import pg_g11_series
import test_wp6b4_pg_g11_pilot as measurement
from pg_g11_series import COMBINATIONS, IntegrityLost, Series, SeriesError
from pg_g11_support import (
    BACKOFFS, BLOCKS, D_H, FAULTS, LEVELS, LIMIT_CONSERVATIVE, LIMIT_EXACT, OUTCOMES,
    SAMPLE_FIELDS, SCENARIOS, SLOW, CommitLog, Harness, RawData, Stream, UnsafeSchemaError,
    analyse, body_timing, check_run, classify, expected_delays, expected_transactions, fault,
    judge, monotonic_check, negative_control, raw_state, slow_commits)

# --- The three outcomes ---------------------------------------------------------------------

LIMIT = 25.5
BELOW, ABOVE = math.nextafter(LIMIT, 0), math.nextafter(LIMIT, math.inf)


@pytest.mark.parametrize("lower, upper, outcome", [
    (10.0, 10.1, "within_limit"),               # wholly below
    (10.0, BELOW, "within_limit"),              # the last value below the limit
    (10.0, LIMIT, "inconclusive"),              # upper bound exactly on the limit
    (BELOW, LIMIT, "inconclusive"),
    (25.0, 26.0, "inconclusive"),               # overlaps the limit
    (BELOW, ABOVE, "inconclusive"),
    (LIMIT, 26.0, "exceeded"),                  # lower bound exactly on the limit
    (LIMIT, LIMIT, "exceeded"),
    (ABOVE, 26.0, "exceeded"),
    (30.0, 31.0, "exceeded"),                   # wholly above
    (BELOW, BELOW, "within_limit"),
])
def test_the_outcome_of_an_interval(lower, upper, outcome) -> None:
    assert classify(lower, upper, LIMIT) == outcome


def test_every_interval_has_exactly_one_outcome() -> None:
    points = [0.0, 1.0, BELOW, LIMIT, ABOVE, 30.0]
    seen = set()
    for lower in points:
        for upper in (u for u in points if u >= lower):
            low, high, limit = map(Fraction, (lower, upper, LIMIT))
            conditions = {"within_limit": high < limit, "exceeded": low >= limit,
                          "inconclusive": low < limit <= high}
            assert [name for name, true in conditions.items() if true] == [
                classify(lower, upper, LIMIT)]
            seen.add(classify(lower, upper, LIMIT))
    assert seen == set(OUTCOMES)


@pytest.mark.parametrize("lower, upper, limit", [
    (2.0, 1.0, LIMIT), (math.nan, 1.0, LIMIT), (1.0, math.nan, LIMIT), (1.0, 2.0, math.nan),
    (1.0, math.inf, LIMIT), (-math.inf, 1.0, LIMIT), (1.0, 2.0, math.inf), (None, 1.0, LIMIT),
    (1.0, None, LIMIT), (1.0, 2.0, None), ("1", 2.0, LIMIT), (True, 2.0, LIMIT),
    (1.0, 2.0, 0.0), (1.0, 2.0, -1.0),
])
def test_what_is_no_interval_gets_no_outcome(lower, upper, limit) -> None:
    with pytest.raises(ValueError):
        classify(lower, upper, limit)


# --- A synthetic run ----------------------------------------------------------------------------

OFFSET = 1000.0                                 # database clock minus monotonic clock
RTT = 0.001
_HTTP = {"never": D_H, "slow_headers": SLOW, "slow_body": BLOCKS[-1]}


def synthetic(key: str, level: int, *, slow_commit: tuple[int, float] | None = None,
              stretch: float = 0.0, rtt: float = RTT) -> dict:
    """What a run of the scenario records when everything goes as planned.
    ``slow_commit``: (transaction, seconds) between its heartbeat value and
    the end of its commit; ``stretch``: extra time in the first request."""
    scenario = SCENARIOS[key]
    ops, delayed = expected_transactions(scenario), expected_delays(scenario)
    now, transactions, delays, events, log, blocks = 0.05, [], [], [], [], []
    beat, request, planned, terminal = None, -1, {}, len(ops) - 2
    kinds = ["launch_window_list"] * scenario.first.count("plan") + [
        "launch_count"] * 3 + ["launch_id_lookup", "launch_detail", "launch_scope_check"]
    http_began = 0.0
    for i, op in enumerate(ops):
        register = op in ("plan", "gate", "finish")
        if op == "plan":
            request += 1
            kind = kinds[request]
            planned[kind] = planned.get(kind, 0) + 1
            path = scenario.paths.get((kind, planned[kind]))
            if request and ops[i - 1] == "finish":              # N: no heartbeat between
                events.append({"at": now, "event": "sleep", "seconds": BACKOFFS[request - 1]})
                now += BACKOFFS[request - 1]
                events.append({"at": now, "event": "heartbeat_suppressed",
                               "attempt": request + 1})
            now += 0.0005                                       # after the previous commit
            events.append({"at": now, "event": "plan"})
        elif op == "body":
            block = 3 if ops[i - 1] == "gate" else 6
            blocks = [(offset, http_began + offset) for offset in BLOCKS]
            now = http_began + BLOCKS[block]
        elif op == "finish":
            now = http_began + _HTTP.get(path.mode if path else "", 0.05)
            now += stretch if request == 0 else 0
        elif op == "before_attempt" and scenario.key == "B" and request < 2:
            events.append({"at": now, "event": "sleep", "seconds": BACKOFFS[request]})
            now += BACKOFFS[request]
        elif op == "wait" and ops[i - 1] == "wait":
            now += 1.0
        now += 0.001
        record = {"session": "register" if register else "importer", "op": op, "begin": now,
                  "end": None, "outcome": None, "heartbeat": None}
        transactions.append(record)
        if i in delayed:
            pause = LEVELS[level]
            delays.append({"transaction": i, "op": op, "planned_sleep": pause.sleep,
                           "real_sleep": pause.sleep, "planned_pause": pause.pause,
                           "real_pause": pause.pause})
            now += pause.total
        if i == len(ops) - 1:
            break
        now += 0.004
        writes = not register and i != 2
        if writes:
            beat = beat if i == terminal else now + OFFSET
            log.append({"xid": str(i), "row_xmin": str(i), "outcome": "committed",
                        "heartbeat_at": beat, "written_at": now + OFFSET,
                        "status": "completed" if i == terminal else "running"})
            completed = now + OFFSET
            record["written"] = now
            now += slow_commit[1] if slow_commit and slow_commit[0] == i else 0.003
            record["heartbeat"] = beat
        record["end"], record["outcome"] = now, "committed"
        if op == "gate":
            http_began = now
        if op == "finish":
            events.append({"at": now, "event": "finish"})
    commits = [(t["end"], row) for t, row in zip(
        [t for t in transactions if t["heartbeat"]], log)]
    samples, at = [], commits[0][0] + 0.02
    while not samples or samples[-1]["status"] == "running":
        row = [row for end, row in commits if end <= at][-1]
        ended = row["status"] != "running"
        samples.append({"m0": at, "m1": at + rtt, "statement": at + OFFSET + rtt / 4,
                        "clock": at + OFFSET + rtt / 2, "status": row["status"],
                        "heartbeat": row["heartbeat_at"], "xmin": row["row_xmin"],
                        "completed": completed if ended else None})
        at += 0.1
    return {"scenario": key, "level": level, "samples": samples, "transactions": transactions,
            "delays": delays, "events": events, "blocks": blocks, "commit_log": log}


def judged(raw: dict) -> dict:
    """The record of ``_measure``, from synthetic raw data."""
    scenario = SCENARIOS[raw["scenario"]]
    result = analyse(raw["samples"], raw["transactions"], raw["events"], raw["commit_log"])
    faults = check_run(scenario, result, raw["samples"], raw["transactions"], raw["delays"],
                       raw["events"], raw["blocks"], raw["commit_log"])
    return {**raw, "result": result, "faults": faults, "judgement": judge(scenario, result),
            "monotonic": monotonic_check(scenario, raw["transactions"], raw["events"],
                                         raw["samples"], raw.get("suspended_s", 0.0)),
            "slow_commits": slow_commits(result)}


def codes(record: dict) -> set[str]:
    return {f["code"] for f in record["faults"]}


CASES = [(s.key, level) for s in SCENARIOS.values() for level in s.levels]


@pytest.mark.parametrize("key, level", CASES)
def test_a_run_as_planned_is_valid(key, level) -> None:
    record = judged(synthetic(key, level))
    assert record["faults"] == [] and record["judgement"]["unexpected"] == "within_limit"
    assert record["judgement"]["outcome"] == ("exceeded" if key == "N" else "within_limit")
    assert {s["evidence"] for s in record["result"]["segments"]} <= {
        "observed apart", "registered"}


# --- Uncertainty of the clocks and duration of the commit -------------------------------------


def test_the_width_of_a_segment_is_the_clock_part_plus_both_commits() -> None:
    raw = synthetic("C", 2, slow_commit=(6, 0.4))
    segments = judged(raw)["result"]["segments"]
    for s in segments:
        assert s["uncertainty_s"] == pytest.approx(s["upper_s"] - s["lower_s"], abs=1e-9)
        assert s["uncertainty_s"] == pytest.approx(
            s["clock_uncertainty_s"] + s["commit_from_s"] + s["commit_to_s"], abs=1e-9)
        assert s["clock_uncertainty_s"] == pytest.approx(2 * RTT)
    # The slow commit is the end of one segment and the start of the next.
    slow = [n for n, s in enumerate(segments) if s["commit_to_s"] > 0.3]
    assert len(slow) == 1
    ending, starting = segments[slow[0]], segments[slow[0] + 1]
    assert ending["commit_to_s"] == pytest.approx(starting["commit_from_s"])
    assert ending["commit_to_s"] == pytest.approx(0.4, abs=2 * RTT)


def test_a_slow_commit_stays_in_the_bounds_and_is_no_fault() -> None:
    normal, slow = (judged(synthetic("C", 2, slow_commit=(6, t))) for t in (0.003, 0.4))
    assert slow["faults"] == [] and slow["judgement"]["outcome"] == "within_limit"
    pick = [next(s for s in r["result"]["segments"] if s["kind"] == "attempt_data")
            for r in (normal, slow)]
    assert pick[1]["upper_s"] - pick[0]["upper_s"] == pytest.approx(0.397, abs=3 * RTT)
    assert pick[1]["lower_s"] == pytest.approx(pick[0]["lower_s"], abs=3 * RTT)
    assert pick[1]["uncertainty_s"] > 0.05 > pick[1]["clock_uncertainty_s"]
    assert normal["slow_commits"] == []
    assert [entry["segment"] for entry in slow["slow_commits"]] == ["attempt_data", "database"]


def test_a_very_slow_commit_can_exceed_or_be_inconclusive_but_is_not_invalid() -> None:
    record = judged(synthetic("C", 2, slow_commit=(6, 13.0)))
    assert record["faults"] == [] and record["judgement"]["outcome"] == "inconclusive"


def test_only_the_clock_part_has_a_maximum() -> None:
    record = judged(synthetic("C", 1, rtt=0.03))        # two conversions of 0.03 s
    assert codes(record) == {"clock_uncertainty"}
    assert codes(judged(synthetic("C", 1, rtt=0.02))) == set()


# --- Technical validity -------------------------------------------------------------------------


@pytest.mark.parametrize("stretch, outcome", [
    (0.0, "within_limit"), (11.55, "inconclusive"), (13.0, "exceeded")])
def test_an_unfavourable_outcome_never_makes_a_run_invalid(stretch, outcome) -> None:
    raw = synthetic("C", 2, stretch=stretch)
    if outcome == "inconclusive":
        raw = synthetic("C", 2, stretch=11.45, slow_commit=(6, 0.3))
    record = judged(raw)
    assert record["faults"] == [] and record["judgement"]["unexpected"] == outcome


def _step(raw):
    for s in raw["samples"][20:]:
        s["clock"] += 0.5
        s["statement"] += 0.5


def _drift(raw):
    for n, s in enumerate(raw["samples"]):
        s["clock"] += 0.0002 * n
        s["statement"] += 0.0002 * n


def _missing_row(raw):
    del raw["commit_log"][3]


def _aborted_row(raw):
    raw["commit_log"][3]["outcome"] = "aborted"


def _moved_delay(raw):
    raw["delays"][1]["transaction"] += 1


def _short_delay(raw):
    raw["delays"][1]["real_sleep"] -= 0.2


def _lost_transaction(raw):
    del raw["transactions"][-1]


@pytest.mark.parametrize("damage, expected", [
    (_step, "clock_step"), (_drift, "clock_drift"), (_missing_row, "records_disagree"),
    (_aborted_row, "records_disagree"), (_moved_delay, "delay_not_as_planned"),
    (_short_delay, "delay_not_as_planned"), (_lost_transaction, "unexpected_path")])
def test_a_failed_measurement_is_a_technical_fault(damage, expected) -> None:
    raw = synthetic("C", 1)
    damage(raw)
    assert expected in codes(judged(raw))


def test_an_observer_that_was_away_too_long_is_a_fault() -> None:
    raw = synthetic("B", 1)
    beats = {t["heartbeat"] for t in raw["transactions"]}
    change = next(n for n, s in enumerate(raw["samples"])       # the end of a long gap
                  if n and s["heartbeat"] != raw["samples"][n - 1]["heartbeat"] and n > 50)
    assert raw["samples"][change]["heartbeat"] in beats
    del raw["samples"][change - 3:change]
    assert codes(judged(raw)) == {"observer_uncertainty"}


def test_a_slow_heartbeat_in_the_body_is_a_remark_and_no_fault() -> None:
    raw = synthetic("E1", 0)
    assert body_timing(raw["transactions"], raw["blocks"])["remarks"] == []
    second = [t for t in raw["transactions"] if t["op"] == "body"][1]
    second["begin"] = raw["blocks"][7][1] + 0.001
    assert body_timing(raw["transactions"], raw["blocks"])["remarks"]


def test_an_unknown_fault_is_refused() -> None:
    with pytest.raises(ValueError):
        fault("slow_transaction")
    assert not any("slow" in code or "limit" in code for code in FAULTS)


# --- The negative control and the trigger --------------------------------------------------------


def test_the_negative_control_exceeds_and_is_valid() -> None:
    record = judged(synthetic("N", 2))
    assert record["faults"] == []
    assert record["judgement"] == {
        "outcome": "exceeded", "unexpected": "within_limit", "control_shown": True}
    suppressed = [s for s in record["result"]["segments"] if s["kind"] == "suppressed"]
    assert len(suppressed) == 1 and suppressed[0]["lower_s"] > LIMIT_CONSERVATIVE
    assert max(g["lower_s"] for g in record["result"]["gaps"]) > LIMIT_CONSERVATIVE
    assert [e["attempt"] for e in record["events"]
            if e["event"] == "heartbeat_suppressed"] == [2, 3]


def test_the_negative_control_needs_the_observer_and_the_segment() -> None:
    result = judged(synthetic("N", 2))["result"]
    for part, bound in (("gaps", LIMIT_EXACT), ("segments", LIMIT_EXACT)):
        weaker = json.loads(json.dumps(result))
        for item in weaker[part]:
            item["lower_s"] = min(item["lower_s"], bound)       # above 25.5, not above 26
        assert not negative_control(weaker)


def test_a_heartbeat_that_was_not_suppressed_is_a_fault() -> None:
    raw = synthetic("N", 2)
    raw["events"] = [e for e in raw["events"] if e.get("attempt") != 3]
    assert "suppression_not_as_planned" in codes(judged(raw))


def test_an_exceedance_elsewhere_in_the_control_is_unexpected() -> None:
    raw = synthetic("N", 2, slow_commit=(len(expected_transactions(SCENARIOS["N"])) - 2, 11.0))
    assert judged(raw)["judgement"]["unexpected"] == "inconclusive"


@pytest.mark.parametrize("schema", ["public", "ingestion", "test"])
def test_the_trigger_refuses_every_other_schema(schema) -> None:
    class Database:
        statements = []

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return None

        def scalar(self, statement):
            self.statements.append(str(statement))
            return schema

    with pytest.raises(UnsafeSchemaError, match="disposable"):
        CommitLog(Database)
    assert Database.statements[-1] == "SELECT current_schema()"


# --- The series -----------------------------------------------------------------------------------

CONFIGURATION, CHECKSUMS = {"poll_s": 0.1}, {"code.py": "0" * 64}
GOOD = {key: judged(synthetic(*key)) for key in CASES}
FAULT = [{"code": "clock_step", "detail": ""}]


def new_series(path, **options) -> Series:
    return Series.create(path, configuration=CONFIGURATION, checksums=CHECKSUMS,
                         git={"head": "x", "working_tree_changes": []}, **options)


@pytest.fixture
def series(tmp_path):
    made = new_series(tmp_path / "s1")
    yield made
    made.release()


def collect(raw, items: int = 1, measured: bool = True) -> None:
    """Synthetic raw data: the first samples and transactions of a run."""
    source = GOOD["B", 1]
    for n in range(items):
        raw.put("sample", source["samples"][n])
        raw.put("transaction_ended", source["transactions"][n])
    if measured:
        raw.measured()


def raw_lines(series, run_id: str) -> list[dict]:
    path = series.directory / "runs" / f"{run_id}.raw.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()]


def record_for(run, *, faults=(), unexpected=None, control_shown=None, monotonic=None) -> dict:
    """A small record of the run's combination."""
    good = GOOD[run["scenario"], run["level"]]
    judgement = dict(good["judgement"])
    if unexpected is not None:
        judgement.update(unexpected=unexpected, outcome=max(
            unexpected, judgement["outcome"], key=OUTCOMES.index))
    if control_shown is not None:
        judgement["control_shown"] = control_shown
    return {"scenario": run["scenario"], "level": run["level"], "judgement": judgement,
            "faults": [dict(f) for f in faults], "slow_commits": [],
            "monotonic": monotonic or good["monotonic"],
            "result": {"largest": good["result"]["largest"]}}


def make_runs(series, special=None, limit=99) -> list[dict]:
    """Runs until the series does not go on; ``special``: number -> options."""
    made = []
    while len(made) < limit and (run := series.start(CONFIGURATION, CHECKSUMS)) is not None:
        made.append(run)
        with series.raw_data(run["run_id"]) as raw:
            collect(raw)
        series.finish(run["run_id"], record_for(run, **(special or {}).get(run["number"], {})))
    return made


def test_the_plan_is_fixed_and_reproducible(series, tmp_path) -> None:
    runs = series.plan["runs"]
    assert len(COMBINATIONS) == 11 and len(runs) == 55
    assert [r["number"] for r in runs] == list(range(1, 56))
    assert [r["combination"] for r in runs[:11]] == list(COMBINATIONS)
    assert all(sum(r["combination"] == c for r in runs) == 5 for c in COMBINATIONS)
    again = new_series(tmp_path / "s2").plan
    assert [(r["number"], r["combination"], r["repetition"]) for r in again["runs"]] == [
        (r["number"], r["combination"], r["repetition"]) for r in runs]
    with pytest.raises(SeriesError):
        new_series(tmp_path / "s1")                             # never replaced
    with pytest.raises(SeriesError, match="needs one"):
        Series(tmp_path / "none")


def test_a_series_without_problems_is_complete_but_not_accepted(series) -> None:
    assert len(make_runs(series)) == 55
    state = series.state()
    assert state["status"] == "complete" and state["criteria_met"] is True
    assert set(state["valid_per_combination"].values()) == {5}
    assert "no acceptance" in series.summary()["note"]
    assert series.start(CONFIGURATION, CHECKSUMS) is None


def test_the_register_of_a_run(series) -> None:
    (run,) = make_runs(series, limit=1)
    stored = json.loads((series.directory / "runs/s1-001.json").read_text())
    entry = series.state()["runs"][0]
    assert stored["planned"] == run and stored["series_id"] == "s1"
    for key in ("run_id", "number", "combination", "scenario", "level", "repetition", "replaces",
                "replacement_reason", "started_utc", "valid", "faults", "outcome", "signal",
                "largest_gap", "slow_commits", "file_sha256"):
        assert key in entry
    assert entry["largest_gap"]["lower_s"] < entry["largest_gap"]["upper_s"]
    assert series.plan["configuration"] == CONFIGURATION


def test_a_technical_fault_is_replaced_and_both_runs_stay(series) -> None:
    runs = make_runs(series, {2: {"faults": FAULT}})
    assert len(runs) == 56
    replacement = runs[2]                                       # made at once
    assert (replacement["number"], replacement["replaces"]) == (56, "s1-002")
    assert replacement["replacement_reason"] == "clock_step"
    assert replacement["combination"] == runs[1]["combination"]
    state = series.state()
    assert state["status"] == "complete" and state["criteria_met"]
    assert state["numbers"] == {"planned": 55, "started": 56, "valid": 55, "invalid": 1,
                                "open": 0, "replacements": 1}
    assert (series.directory / "runs/s1-002.json").exists()
    table = series.summary()["largest_gap_per_combination"][runs[1]["combination"]]
    assert (table["valid_runs"]["upper_s"]["n"], table["all_runs"]["upper_s"]["n"]) == (5, 6)


def test_one_replacement_per_combination(series) -> None:
    make_runs(series, {2: {"faults": FAULT}, 13: {"faults": FAULT}})     # both the second one
    state = series.state()
    assert state["status"] == "stopped" and not state["criteria_met"]
    assert [(s["run_id"], s["reason"]) for s in state["stops"]] == [
        ("s1-013", "replacement_limit")]


def test_an_invalid_replacement_is_not_replaced(series) -> None:
    make_runs(series, {2: {"faults": FAULT}, 56: {"faults": FAULT}})
    assert [s["run_id"] for s in series.state()["stops"]] == ["s1-056"]


def test_three_replacements_in_a_series(series, tmp_path) -> None:
    three = {n: {"faults": FAULT} for n in (1, 2, 3)}
    make_runs(series, three)
    assert series.state()["status"] == "complete"
    assert series.state()["numbers"]["replacements"] == 3
    other = new_series(tmp_path / "s2")
    make_runs(other, {**three, 4: {"faults": FAULT}})
    state = other.state()
    assert state["status"] == "stopped" and state["numbers"]["replacements"] == 3
    assert state["stops"][0]["reason"] == "replacement_limit"


def test_an_exceedance_stops_the_series_and_is_not_replaced(series) -> None:
    assert len(make_runs(series, {4: {"unexpected": "exceeded"}})) == 4
    state = series.state()
    assert state["status"] == "stopped" and state["next"] is None
    assert state["stops"][0]["reason"] == "exceedance"
    with pytest.raises(SeriesError):
        series.assess("s1-004", "measurement_fault", "owner", "try again")


def test_an_inconclusive_run_needs_a_new_series_for_its_combination(series, tmp_path) -> None:
    runs = make_runs(series, {2: {"unexpected": "inconclusive"}})
    combination = series.plan["runs"][1]["combination"]
    assert sum(r["combination"] == combination for r in runs) == 1      # closed at once
    assert len(runs) == 51 and all(r["replaces"] is None for r in runs)
    state = series.state()
    assert state["status"] == "needs_new_series" and not state["criteria_met"]
    assert [e["run_id"] for e in state["closed"]] == ["s1-002"]

    with pytest.raises(SeriesError, match="not closed"):
        new_series(tmp_path / "s2", follows=(series.directory, "A-L0"))
    following = new_series(tmp_path / "s3", follows=(series.directory, combination))
    assert [r["combination"] for r in following.plan["runs"]] == [combination] * 5
    assert following.plan["follows"]["series_id"] == "s1"
    make_runs(following)
    assert following.state()["criteria_met"]
    # The first series stays as it is, and every later plan names it.
    assert series.state()["status"] == "needs_new_series"
    assert [(o["series_id"], o["status"]) for o in new_series(tmp_path / "s4").plan[
        "other_series"]] == [("s1", "needs_new_series"), ("s3", "complete")]


@pytest.mark.parametrize("unexpected", ["exceeded", "inconclusive"])
def test_a_signal_in_an_invalid_run_blocks_until_assessed(series, unexpected) -> None:
    make_runs(series, {2: {"faults": FAULT, "unexpected": unexpected}})
    state = series.state()
    assert state["status"] == "blocked" and state["next"] is None and not state["stops"]
    assert state["blocks"][0]["reason"] == f"signal_in_invalid_run:{unexpected}"
    run = state["runs"][1]
    assert run["valid"] is False and run["outcome"] == unexpected       # shown, not counted
    assert series.start(CONFIGURATION, CHECKSUMS) is None

    for finding, assessor, why in (("fine", "owner", "x"), ("measurement_fault", " ", "x"),
                                   ("measurement_fault", "owner", "")):
        with pytest.raises(SeriesError):
            series.assess("s1-002", finding, assessor, why)
    assert series.state()["status"] == "blocked"


SIGNALS = [
    # options of the run, valid, its signal, the status after the finding "measurement_fault"
    ({"unexpected": "exceeded"}, True, "exceeded", "stopped"),
    ({"unexpected": "inconclusive"}, True, "inconclusive", "needs_new_series"),
    ({"faults": FAULT, "unexpected": "exceeded"}, False, "exceeded", "stopped"),
    ({"faults": FAULT, "monotonic": {"reliable": True, "unexpected": "exceeded"}},
     False, "exceeded", "stopped"),                             # the wall clock says "within"
    ({"faults": FAULT, "unexpected": "inconclusive"}, False, "inconclusive",
     "needs_new_series"),
    ({"faults": FAULT, "monotonic": {"reliable": False, "unexpected": None}},
     False, "unknown", "needs_new_series"),
]
SIGNAL_IDS = ["valid-exceeded", "valid-inconclusive", "invalid-exceeded",
              "invalid-exceeded-monotonic", "invalid-inconclusive", "invalid-unknown"]


@pytest.mark.parametrize("options, valid, signal, status", SIGNALS, ids=SIGNAL_IDS)
def test_an_unfavourable_signal_rules_out_the_criteria_for_good(
        series, tmp_path, options, valid, signal, status) -> None:
    make_runs(series, {2: options})
    before = series.state()
    files = {path.name: path.read_bytes() for path in (series.directory / "runs").iterdir()
             if path.name.startswith("s1-002")}
    assert not before["criteria_met"] and before["runs"][1]["valid"] is valid
    finding = None
    if not valid:
        assert before["status"] == "blocked"
        finding = "measurement_fault"
        series.assess("s1-002", finding, "owner", "the clock of the test machine stepped")
        make_runs(series)                                       # everything that is still allowed
    state = series.state()
    assert state["status"] == status and state["criteria_met"] is False
    combination = series.plan["runs"][1]["combination"]
    history = [{"run_id": "s1-002", "combination": combination, "valid": valid,
                "signal": signal, "finding": finding}]
    assert state["signals"] == history
    # Never replaced, and the run is as it was: outcome, signal, faults and files.
    assert state["numbers"]["replacements"] == 0
    assert {**state["runs"][1], "assessment": None, "follow_up": None} == {
        **before["runs"][1], "assessment": None, "follow_up": None}
    assert {name: (series.directory / "runs" / name).read_bytes() for name in files} == files
    # The history goes with the series: its summary and every later plan.
    assert series.summary()["signals"] == history
    (other,) = new_series(tmp_path / "s2").plan["other_series"]
    assert other["signals"] == history
    if status == "needs_new_series":
        following = new_series(tmp_path / "s3", follows=(series.directory, combination))
        assert following.plan["follows"]["signals"] == history
        make_runs(following)
        assert following.state()["criteria_met"] and not series.state()["criteria_met"]
    else:
        with pytest.raises(SeriesError, match="not closed"):
            new_series(tmp_path / "s3", follows=(series.directory, combination))


@pytest.mark.parametrize("options", [
    {"faults": FAULT},                                          # replaced without an assessment
    {"faults": [{"code": "unexpected_path", "detail": ""}]},    # blocks; then assessed
], ids=["measurement-fault", "assessed"])
def test_a_fault_without_a_signal_can_be_replaced_and_still_meet_the_criteria(
        series, options) -> None:
    make_runs(series, {2: options})
    if series.state()["status"] == "blocked":
        assert not series.state()["criteria_met"]
        series.assess("s1-002", "measurement_fault", "owner", "the harness lost an event")
        make_runs(series)
    state = series.state()
    assert state["status"] == "complete" and state["criteria_met"] and state["signals"] == []
    run, replacement = state["runs"][1], state["runs"][2]
    assert run["valid"] is False and run["signal"] == "none" and run["faults"]
    if replacement["replaces"] is None:                         # made after the assessment
        replacement = next(r for r in state["runs"] if r["replaces"])
    assert replacement["replaces"] == "s1-002" and replacement["valid"]


def test_a_replacement_in_the_register_cannot_make_up_for_an_exceedance(
        series, monkeypatch) -> None:
    """Two separate locks (``evaluate`` alone, on events that ``start`` never
    makes): what follows a run, and the signal itself. Even with a valid
    replacement, every other run and no follow-up at all, the signal decides."""
    make_runs(series, {2: {"faults": FAULT}})
    events = series._events()  # noqa: SLF001
    assert pg_g11_series.evaluate(series.plan, events)["criteria_met"]
    for signal in ("exceeded", "inconclusive", "unknown"):
        changed = json.loads(json.dumps(events))
        result = next(e["result"] for e in changed
                      if e["event"] == "result" and e["run_id"] == "s1-002")
        result["signal"] = signal
        changed.append({"event": "assessment", "run_id": "s1-002", "assessment": {
            "finding": "measurement_fault", "assessor": "owner", "explanation": "x"}})
        state = pg_g11_series.evaluate(series.plan, changed)
        assert state["criteria_met"] is False and state["status"] != "complete"
        with monkeypatch.context() as patch:
            patch.setattr(pg_g11_series, "_follow_up", lambda run: None)
            state = pg_g11_series.evaluate(series.plan, changed)
        assert state["status"] == "complete" and state["criteria_met"] is False
        assert [s["signal"] for s in state["signals"]] == [signal]


def test_a_confirmed_signal_ends_the_series(series) -> None:
    make_runs(series, {2: {"faults": FAULT, "unexpected": "exceeded"}})
    state = series.assess("s1-002", "confirmed", "owner", "the gap was real")
    assert state["status"] == "stopped" and state["next"] is None


@pytest.mark.parametrize("code", [code for code, own in FAULTS.items() if not own])
def test_a_possible_defect_of_the_application_blocks(series, code) -> None:
    make_runs(series, {2: {"faults": [{"code": code, "detail": ""}]}})
    assert series.state()["status"] == "blocked"


def test_a_control_that_shows_nothing_stops_the_series(series) -> None:
    number = COMBINATIONS.index("N-L2") + 1
    make_runs(series, {number: {"control_shown": False}})
    state = series.state()
    assert state["status"] == "stopped"
    assert state["stops"][0]["reason"] == "negative_control_not_shown"


def test_the_exceedance_of_the_control_counts_and_is_no_signal(series) -> None:
    number = COMBINATIONS.index("N-L2") + 1
    make_runs(series, {number: {"faults": FAULT}})
    runs = {r["run_id"]: r for r in series.state()["runs"]}
    assert runs[f"s1-{number:03d}"]["signal"] == "none"         # invalid, replaced
    assert runs["s1-056"]["valid"] and runs["s1-056"]["outcome"] == "exceeded"
    assert series.state()["criteria_met"]


def test_an_interrupted_run_stays_visible_and_blocks(series) -> None:
    first = series.start(CONFIGURATION, CHECKSUMS)              # the process ends here
    series.release()
    later = Series(series.directory)
    assert later.state()["status"] == "run_open"
    assert later.start(CONFIGURATION, CHECKSUMS) is None
    state = later.state()
    assert state["status"] == "blocked" and state["numbers"]["invalid"] == 1
    assert state["runs"][0]["run_id"] == first["run_id"]
    assert state["runs"][0]["faults"][0]["code"] == "interrupted"
    assert state["runs"][0]["signal"] == "unknown"
    later.release()


def test_incomplete_records_never_count(series) -> None:
    run = series.start(CONFIGURATION, CHECKSUMS)
    state = series.finish(run["run_id"], {"scenario": "A", "level": 0, "judgement": {
        "outcome": "fine", "unexpected": "fine"}})
    assert state["status"] == "blocked"
    assert state["runs"][0]["faults"][0]["code"] == "analysis_failed"
    assert (series.directory / "runs" / f"{run['run_id']}.json").exists()


def test_a_run_of_another_combination_does_not_count(series) -> None:
    run = series.start(CONFIGURATION, CHECKSUMS)
    other = {**record_for(run), "scenario": "B", "level": 1}
    assert series.finish(run["run_id"], other)["numbers"]["valid"] == 0


def test_results_cannot_be_changed_removed_or_added_unnoticed(series) -> None:
    make_runs(series, limit=3)
    runs, journal = series.directory / "runs", series.directory / "journal.jsonl"
    path, before = runs / "s1-002.json", journal.read_bytes()
    raw = path.read_bytes()
    with pytest.raises(SeriesError):
        series.finish("s1-002", {})                             # finished once only
    path.write_bytes(raw.replace(b"within_limit", b"exceeded_xyz", 1))
    with pytest.raises(SeriesError, match="was changed"):
        series.start(CONFIGURATION, CHECKSUMS)
    path.unlink()
    with pytest.raises(SeriesError, match="missing"):
        series.summary()
    path.write_bytes(raw)
    (runs / "s1-099.json").write_text("{}")
    with pytest.raises(SeriesError, match="not in the journal"):
        series.verify()
    (runs / "s1-099.json").unlink()
    series.verify()
    lines = before.splitlines(keepends=True)
    for changed in (b"".join(lines[:3] + lines[4:]), before.replace(b"s1-002", b"s1-009", 1)):
        journal.write_bytes(changed)
        with pytest.raises(SeriesError, match="journal"):
            series.state()
    journal.write_bytes(before)
    plan = series.directory / "plan.json"
    plan.write_text(plan.read_text().replace('"max_replacements": 3', '"max_replacements": 9'))
    with pytest.raises(SeriesError, match="plan"):
        Series(series.directory)


def test_nothing_starts_with_other_settings_code_or_a_second_process(series) -> None:
    with pytest.raises(SeriesError, match="configuration"):
        series.start({"poll_s": 0.05}, CHECKSUMS)
    with pytest.raises(SeriesError, match="code"):
        series.start(CONFIGURATION, {"code.py": "1" * 64})
    with pytest.raises(SeriesError, match="another process"):
        Series(series.directory).start(CONFIGURATION, CHECKSUMS)
    assert series.state()["numbers"]["started"] == 0


def test_the_archive_is_complete_and_can_be_checked(series) -> None:
    make_runs(series, {2: {"faults": FAULT}}, limit=4)
    series.write_summary()
    listed = {line.split("  ")[1]: line.split("  ")[0]
              for line in (series.directory / "MANIFEST.sha256").read_text().splitlines()}
    assert set(listed) == {"plan.json", "journal.jsonl", "SUMMARY.json", *(
        f"runs/s1-{n}{suffix}" for n in ("001", "002", "056", "003")
        for suffix in (".json", ".raw.jsonl"))}
    for name, checksum in listed.items():
        assert pg_g11_series._digest((series.directory / name).read_bytes()) == checksum  # noqa: SLF001
    assert json.loads((series.directory / "SUMMARY.json").read_text())["numbers"]["started"] == 4


# --- The connection with the measurement ------------------------------------------------------------


def test_a_measurement_is_registered_from_start_to_end(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(measurement, "checksums", lambda: CHECKSUMS)
    monkeypatch.setattr(measurement, "configuration", lambda: CONFIGURATION)
    series = new_series(tmp_path / "s1")

    def good(key, level, raw):
        collect(raw)
        return GOOD[key, level]

    def broken(key, level, raw):
        assert series.state()["status"] == "run_open"           # recorded before it began
        raise KeyboardInterrupt

    first = measurement.acceptance_run(series, good)
    assert first["valid"] and first["outcome"] == "within_limit"
    with pytest.raises(KeyboardInterrupt):
        measurement.acceptance_run(series, broken)
    state = series.state()
    assert state["status"] == "blocked"
    assert state["runs"][1]["faults"] == [{"code": "interrupted", "detail": "KeyboardInterrupt"}]
    assert measurement.acceptance_run(series, broken) is None   # nothing is started
    series.release()


def test_the_approved_parameters() -> None:
    settings = measurement.configuration()
    assert settings["poll_s"] == 0.1 and settings["maxima"] == {
        "drift_s": 0.005, "observer_uncertainty_s": 0.25, "clock_uncertainty_s": 0.05}
    assert (settings["limit_exact_s"], settings["limit_conservative_s"]) == (25.5, 26.0)
    assert (pg_g11_series.REPETITIONS, pg_g11_series.MAX_REPLACEMENTS_PER_COMBINATION,
            pg_g11_series.MAX_REPLACEMENTS) == (5, 1, 3)


# --- Integrity: checkpoint, journal, plan and run files --------------------------------------------


def _lines(path: Path) -> list[bytes]:
    return path.read_bytes().splitlines(keepends=True)


def _drop_last(path: Path, number: int = 1) -> None:
    path.write_bytes(b"".join(_lines(path)[:-number]))


def _last_files(series) -> list[Path]:
    return [series.directory / "runs" / f"s1-003{suffix}" for suffix in (".json", ".raw.jsonl")]


def _no_result_file(series):
    _last_files(series)[0].unlink()


def _no_raw_file(series):
    _last_files(series)[1].unlink()


def _changed_raw_file(series):
    with open(_last_files(series)[1], "ab") as file:
        file.write(b"{}\n")


def _no_result(series):                         # back to "started, never finished"
    _drop_last(series.directory / "journal.jsonl")
    _last_files(series)[0].unlink()


def _no_run(series):                            # as if the run was never started
    _drop_last(series.directory / "journal.jsonl", 2)
    for path in _last_files(series):
        path.unlink()


def _only_journal_lines(series):
    _drop_last(series.directory / "journal.jsonl", 2)


def _last_record_rewritten(series):
    """A favourable last result with a chain that is correct again."""
    path = series.directory / "journal.jsonl"
    *earlier, last = [json.loads(line) for line in _lines(path)]
    del last["sha256"]
    last["result"].update(valid=True, faults=[], signal="none", unexpected="within_limit")
    last["sha256"] = pg_g11_series._digest(pg_g11_series._canonical(last))  # noqa: SLF001
    path.write_bytes(b"".join(pg_g11_series._canonical(e) + b"\n"  # noqa: SLF001
                              for e in [*earlier, last]))


def _last_record_damaged(series):
    path = series.directory / "journal.jsonl"
    path.write_bytes(path.read_bytes()[:-10])


def _no_checkpoint(series):
    series.checkpoint.unlink()


def _empty_checkpoint(series):
    series.checkpoint.write_bytes(b"")


def _shorter_checkpoint(series):
    _drop_last(series.checkpoint)


def _changed_checkpoint(series):
    series.checkpoint.write_bytes(series.checkpoint.read_bytes().replace(
        b"exceeded", b"within_limit"))


def _no_directory(series):
    shutil.rmtree(series.directory)


def _empty_directory(series):
    shutil.rmtree(series.directory)
    series.directory.mkdir()


def _other_directory(series):
    """Another, untouched series under the name of this one."""
    held = series.checkpoint.read_bytes()
    shutil.rmtree(series.directory)
    series.checkpoint.unlink()
    new_series(series.directory).release()
    series.checkpoint.write_bytes(held)


@pytest.mark.parametrize("damage, reason", [
    (_no_result_file, "s1-003.json is missing"), (_no_raw_file, "raw.jsonl is missing"),
    (_changed_raw_file, "raw.jsonl was changed"),
    (_no_result, "lost its last lines"), (_no_run, "lost its last lines"),
    (_only_journal_lines, "lost its last lines"),
    (_last_record_rewritten, "differ at line 7"), (_last_record_damaged, "damaged"),
    (_no_checkpoint, "checkpoint is missing"), (_empty_checkpoint, "checkpoint is behind"),
    (_shorter_checkpoint, "checkpoint is behind"), (_changed_checkpoint, "differ at line 7"),
    (_no_directory, "is gone"), (_empty_directory, "is gone"),
    (_other_directory, "differ at line 1"),
])
def test_lost_integrity_is_named_and_nothing_goes_on(series, damage, reason) -> None:
    # The last run blocks the series: exactly what must not disappear.
    make_runs(series, {3: {"faults": FAULT, "unexpected": "exceeded"}})
    assert series.state()["status"] == "blocked"
    series.release()
    damage(series)

    def kept() -> dict:
        return {path: path.read_bytes() for path in series.directory.parent.rglob("*")
                if path.is_file() and path.name != ".lock"}

    before = kept()
    for use in (lambda: Series(series.directory).state(),
                lambda: Series(series.directory).start(CONFIGURATION, CHECKSUMS),
                lambda: Series(series.directory).summary(),
                lambda: Series(series.directory).assess(
                    "s1-003", "measurement_fault", "owner", "x"),
                lambda: series.start(CONFIGURATION, CHECKSUMS)):  # an object made before
        with pytest.raises(IntegrityLost):
            use()
    with pytest.raises(IntegrityLost, match=reason):
        Series(series.directory).state()
    with pytest.raises(SeriesError):
        new_series(series.directory)                            # never made again
    assert kept() == before                                     # nothing was repaired


def test_every_lost_line_of_the_journal_is_noticed(series) -> None:
    make_runs(series, limit=3)
    journal = series.directory / "journal.jsonl"
    lines = _lines(journal)
    for number in range(len(lines)):
        journal.write_bytes(b"".join(lines[:number]))
        with pytest.raises(IntegrityLost):
            Series(series.directory).state()
    journal.write_bytes(b"".join(lines))
    assert Series(series.directory).state()["status"] == "ready"


def test_an_intact_series_goes_on_in_a_new_process(series) -> None:
    make_runs(series, limit=2)
    series.release()
    later = Series(series.directory)
    assert later.state()["status"] == "ready"
    held = [json.loads(line) for line in _lines(later.checkpoint)]
    journal = [json.loads(line) for line in _lines(later.directory / "journal.jsonl")]
    assert later.checkpoint.parent == later.directory.parent    # outside the directory
    assert [h["sha256"] for h in held] == [j["sha256"] for j in journal]
    assert later.state()["journal_head"] == held[-1]["sha256"]
    assert len(make_runs(later)) == 53 and later.state()["criteria_met"]
    later.release()


def test_a_kill_between_journal_and_checkpoint_is_not_repaired(series, monkeypatch) -> None:
    add = pg_g11_series._add_line  # noqa: SLF001

    def killed(path, line):
        if path == series.checkpoint:
            raise KeyboardInterrupt
        add(path, line)

    monkeypatch.setattr(pg_g11_series, "_add_line", killed)
    with pytest.raises(KeyboardInterrupt):
        series.start(CONFIGURATION, CHECKSUMS)
    monkeypatch.undo()
    with pytest.raises(IntegrityLost, match="checkpoint is behind"):
        series.start(CONFIGURATION, CHECKSUMS)


def test_a_lost_series_stays_visible_in_the_next_plan(series, tmp_path) -> None:
    make_runs(series, {2: {"unexpected": "inconclusive"}}, limit=2)
    combination = series.plan["runs"][1]["combination"]
    _no_directory(series)
    (entry,) = new_series(tmp_path / "s2").plan["other_series"]
    assert (entry["series_id"], entry["status"]) == ("s1", "integrity_lost")
    with pytest.raises(IntegrityLost):
        new_series(tmp_path / "s3", follows=(series.directory, combination))


def test_the_command_line_shows_the_lost_integrity(series) -> None:
    make_runs(series, limit=1)
    _no_checkpoint(series)
    done = _python("tests/pg_g11_series.py", "status", str(series.directory))
    assert done.returncode == 2
    assert json.loads(done.stdout)["status"] == "integrity_lost"


# --- Raw data of a run that breaks off -------------------------------------------------------------


@pytest.fixture
def linked(series, monkeypatch):
    """The series with the settings and checksums of the synthetic plan."""
    monkeypatch.setattr(measurement, "checksums", lambda: CHECKSUMS)
    monkeypatch.setattr(measurement, "configuration", lambda: CONFIGURATION)
    return series


@pytest.mark.parametrize("items, measured, error, state", [
    (0, False, KeyboardInterrupt, "none"),              # never collected anything
    (1, False, KeyboardInterrupt, "incomplete"),        # after the first data
    (9, False, KeyboardInterrupt, "incomplete"),        # after more data
    (9, False, RuntimeError, "incomplete"),
    (9, True, StopIteration, "complete"),               # the completion failed
])
def test_a_broken_run_keeps_its_raw_data_and_blocks(
        linked, items, measured, error, state) -> None:
    def broken(key, level, raw):
        collect(raw, items, measured)
        raise error

    with pytest.raises(error):
        measurement.acceptance_run(linked, broken)
    after = linked.state()
    (run,) = after["runs"]
    assert after["status"] == "blocked" and after["next"] is None
    assert run["valid"] is False and run["signal"] == "unknown"
    assert run["faults"] == [{"code": "interrupted", "detail": error.__name__}]
    assert run["raw_data"]["state"] == state
    assert run["raw_data"]["items"] == (
        {"sample": items, "transaction_ended": items} if items else {})
    # Exactly what was collected, in its order; nothing added in between.
    kept = [line["value"] for line in raw_lines(linked, run["run_id"])
            if line["stream"] == "sample"]
    assert kept == GOOD["B", 1]["samples"][:items]
    assert measurement.acceptance_run(linked, broken) is None
    assert linked.state()["numbers"]["started"] == 1


@pytest.mark.parametrize("ends_in, error, state", [
    ("run", KeyboardInterrupt, "incomplete"), ("completion", RuntimeError, "complete")])
def test_the_measurement_itself_stores_its_data_before_it_can_fail(
        linked, monkeypatch, ends_in, error, state) -> None:
    """``_measure`` as it is, with substitutes for the database, the server
    and the importer; nothing is measured."""
    source, harnesses = GOOD["A", 0], []

    class Importer:
        session_factory = sessionmaker()

        def __init__(self, first):
            self.first = first

        def run(self, mode):
            if self.first:
                return SimpleNamespace(status="completed", import_run_id=1)
            harnesses[0]._event("plan", type="x")  # noqa: SLF001
            for sample in source["samples"][:3]:
                observers[0].samples.append(tuple(
                    {**sample, "run_id": 2}[name] for name in SAMPLE_FIELDS))
            if ends_in == "run":
                raise error
            return SimpleNamespace(status="completed_with_warnings", import_run_id=2)

    class Context:
        error, before_run, late, looks, seen = None, 1, 0, 9, frozenset()

        def __init__(self, engine=None, skip=None, raw=None):
            self.samples = Stream("sample", raw)
            observers.append(self) if raw is not None else None

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return None

    class Log:
        def __init__(self, factory):
            pass

        def install(self):
            pass

        def rows(self, run_id):
            assert run_id == 2
            return [dict(row) for row in source["commit_log"][:2]]

    class Recording(Harness):
        def __init__(self, *args):
            super().__init__(*args)
            harnesses.append(self)

    def fails(*args):
        raise error

    observers: list = []
    importers = iter((Importer(True), Importer(False)))
    for name, value in {
            "scalar": lambda *a: "160004", "create_ll2_source": lambda *a: None, "POLL": 0,
            "budget_engine": lambda *a: Context(), "small_importer": lambda *a, **k: next(
                importers), "CommitLog": Log, "SessionWatch": Context, "Observer": Context,
            "Harness": Recording, "run_row": fails}.items():
        monkeypatch.setattr(measurement, name, value)
    pg = SimpleNamespace(kw={"bind": None})

    with pytest.raises(error):
        measurement.acceptance_run(linked, lambda key, level, raw: measurement._measure(  # noqa: SLF001
            pg, None, lambda handler: SimpleNamespace(port=1), lambda: None, monkeypatch,
            key, level, raw))
    after = linked.state()
    (run,) = after["runs"]
    assert after["status"] == "blocked" and not run["valid"] and run["signal"] == "unknown"
    assert run["raw_data"]["state"] == state
    assert run["raw_data"]["items"] == {"event": 1, "sample": 3, "commit_log": 2}


def test_a_process_that_ends_during_the_run_leaves_its_data(series) -> None:
    run = series.start(CONFIGURATION, CHECKSUMS)
    raw = series.raw_data(run["run_id"])
    collect(raw, 3, measured=False)
    raw.close()                                         # the data is on disk; no result follows
    path = series.directory / "runs" / f"{run['run_id']}.raw.jsonl"
    with open(path, "ab") as file:
        file.write(b'{"n":8,"stream":"sam')             # the kill came while a line was written
    data = path.read_bytes()
    series.release()

    for _ in range(3):                                  # started again, and again
        later = Series(series.directory)
        assert later.start(CONFIGURATION, CHECKSUMS) is None
        state = later.state()
        later.release()
        assert state["status"] == "blocked" and state["numbers"]["started"] == 1
        assert state["runs"][0]["raw_data"]["state"] == "incomplete"
        assert state["runs"][0]["raw_data"]["damaged"] is True
        assert state["runs"][0]["raw_data"]["items"] == {"sample": 3, "transaction_ended": 3}
    results = [json.loads(line) for line in _lines(series.directory / "journal.jsonl")]
    assert [e["event"] for e in results] == ["plan", "start", "result"]     # registered once
    assert path.read_bytes() == data


def test_a_failed_registration_loses_no_data(linked, monkeypatch) -> None:
    """The completion fails while the result is written; the next process
    registers the run with the data that was stored during it."""
    def measured(key, level, raw):
        collect(raw, 4)
        return GOOD[key, level]

    def full(path, data):
        raise OSError("no space left")

    monkeypatch.setattr(pg_g11_series, "_create", full)
    with pytest.raises(OSError):
        measurement.acceptance_run(linked, measured)
    monkeypatch.undo()
    assert linked.state()["status"] == "run_open"
    assert linked.start(CONFIGURATION, CHECKSUMS) is None
    state = linked.state()
    assert state["status"] == "blocked" and not state["runs"][0]["valid"]
    assert state["runs"][0]["raw_data"]["state"] == "complete"
    assert state["runs"][0]["raw_data"]["items"]["sample"] == 4


def test_raw_data_is_never_overwritten(series) -> None:
    run = series.start(CONFIGURATION, CHECKSUMS)
    with series.raw_data(run["run_id"]) as raw:
        collect(raw)
    path = series.directory / "runs" / f"{run['run_id']}.raw.jsonl"
    data = path.read_bytes()
    with pytest.raises(SeriesError, match="never overwritten"):
        series.raw_data(run["run_id"])
    assert path.read_bytes() == data
    assert series.finish(run["run_id"], record_for(run))["runs"][0]["valid"]
    with pytest.raises(SeriesError, match="not the open run"):
        series.raw_data(run["run_id"])


@pytest.mark.parametrize("measured, state", [(None, "missing"), (False, "incomplete")])
def test_a_favourable_result_without_complete_raw_data_does_not_count(
        series, measured, state) -> None:
    run = series.start(CONFIGURATION, CHECKSUMS)
    if measured is not None:
        with series.raw_data(run["run_id"]) as raw:
            collect(raw, 2, measured)
    after = series.finish(run["run_id"], record_for(run))
    assert after["status"] == "blocked" and after["numbers"]["valid"] == 0
    assert after["runs"][0]["faults"] == [{"code": "raw_data_not_stored", "detail": state}]
    assert after["runs"][0]["outcome"] == "within_limit"        # shown, not counted


def test_a_hole_in_the_raw_data_is_never_complete(tmp_path, monkeypatch) -> None:
    path = tmp_path / "run.raw.jsonl"
    with RawData(path) as raw:
        collect(raw, 5)
    assert raw_state(path)["state"] == "complete"
    lines = _lines(path)
    path.write_bytes(b"".join(lines[:4] + lines[5:]))
    assert (raw_state(path)["state"], raw_state(path)["damaged"]) == ("incomplete", True)
    # The disk fails once: nothing is written after it, so also not the mark.
    other = tmp_path / "other.raw.jsonl"
    raw = RawData(other)

    def fails(items):
        raise OSError

    monkeypatch.setattr(raw, "_write", fails)
    raw.put("sample", {"m0": 1.0})
    raw.close()
    assert raw.error == "OSError" and raw_state(other)["state"] == "none"


def test_the_harness_passes_on_what_it_collects(tmp_path) -> None:
    path = tmp_path / "run.raw.jsonl"

    class Session:
        def in_nested_transaction(self):
            return False

    class Root:
        nested = False

    with RawData(path) as raw:
        harness = Harness(SCENARIOS["A"], LEVELS[0], None, raw)
        harness._event("plan", type="x")  # noqa: SLF001
        session = Session()
        harness._after_begin(session, Root(), None)  # noqa: SLF001
        harness._after_commit(session)  # noqa: SLF001
        harness._after_begin(session, Root(), None)  # noqa: SLF001
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    assert [line["stream"] for line in lines] == [
        "header", "event", "transaction_begun", "transaction_ended", "transaction_begun"]
    assert lines[2]["value"]["end"] is None                     # as it was at that moment
    assert lines[3]["value"] == harness.transactions[0]
    assert lines[4]["value"]["outcome"] is None                 # an open one stays open


# --- A clock fault and the monotonic times -----------------------------------------------------------


def _shift(raw: dict, after: float, by: float) -> dict:
    """The wall clock steps by ``by`` at ``after``. Only the values of the
    database clock change; every monotonic time stays."""
    moved = {t["heartbeat"]: t["heartbeat"] + by for t in raw["transactions"]
             if t["heartbeat"] and t["end"] > after}
    for t in raw["transactions"]:
        t["heartbeat"] = moved.get(t["heartbeat"], t["heartbeat"])
    for s in raw["samples"]:
        s["heartbeat"] = moved.get(s["heartbeat"], s["heartbeat"])
        if s["m0"] > after:
            s["clock"], s["statement"] = s["clock"] + by, s["statement"] + by
            s["completed"] = s["completed"] and s["completed"] + by
    for row in raw["commit_log"]:
        if row["heartbeat_at"] in moved:
            row["heartbeat_at"], row["written_at"] = (
                moved[row["heartbeat_at"]], row["written_at"] + by)
    return raw


def _registered(series, record: dict) -> dict:
    """The state after the runs up to this combination, with this record."""
    number = COMBINATIONS.index(f"{record['scenario']}-L{record['level']}") + 1
    make_runs(series, limit=number - 1)
    run = series.start(CONFIGURATION, CHECKSUMS)
    with series.raw_data(run["run_id"]) as raw:
        collect(raw)
    return series.finish(run["run_id"], record)


# In scenario C the first request with its data takes 11.3 s, against a limit
# of 23 s; ``stretch`` makes it 24.3 s. That stays below 25.5 s, so the
# observer's largest gap does not show it. The step falls inside the request.
LONG, INSIDE = 13.0, 8.0


def _data_segment(segments: list[dict]) -> dict:
    return next(s for s in segments if s["kind"] == "attempt_data")


def test_a_step_back_does_not_hide_an_exceedance(series) -> None:
    before = synthetic("C", 2, stretch=LONG)
    record = judged(_shift(synthetic("C", 2, stretch=LONG), INSIDE, -3.0))
    assert "clock_step" in codes(record)
    wall = _data_segment(record["result"]["segments"])
    real = _data_segment(record["monotonic"]["segments"])
    assert wall["outcome"] == "within_limit" and wall["upper_s"] < 22       # 3 s too short
    assert real["outcome"] == "exceeded" and real["lower_s"] > 24
    assert record["judgement"]["unexpected"] == "within_limit"
    assert record["monotonic"]["unexpected"] == "exceeded"
    for key in ("begin", "written", "end"):                     # no time was changed
        assert [t.get(key) for t in record["transactions"]] == [
            t.get(key) for t in before["transactions"]]

    state = _registered(series, record)
    run = state["runs"][-1]
    # Validity, outcome and signal are three separate statements.
    assert run["valid"] is False and run["outcome"] == "within_limit"
    assert (run["signal"], run["monotonic"]) == ("exceeded", "exceeded")
    assert state["status"] == "blocked" and state["next"] is None
    assert state["blocks"][0]["reason"] == "signal_in_invalid_run:exceeded"
    assert series.start(CONFIGURATION, CHECKSUMS) is None


def test_a_step_forward_without_an_exceedance_can_be_replaced(series) -> None:
    record = judged(_shift(synthetic("C", 2), INSIDE, 3.0))
    assert codes(record) == {"clock_step", "clock_drift"}
    assert record["judgement"]["unexpected"] == "within_limit"
    assert record["monotonic"]["unexpected"] == "within_limit"
    assert _data_segment(record["monotonic"]["segments"])["upper_s"] < 16
    state = _registered(series, record)
    assert state["runs"][-1]["valid"] is False and state["runs"][-1]["signal"] == "none"
    assert state["status"] == "ready"
    assert state["next"]["replaces"] == state["runs"][-1]["run_id"]


def test_a_step_forward_that_looks_like_an_exceedance_still_blocks(series) -> None:
    """The monotonic times lift no signal: a pause of the whole machine looks
    the same as this step. The assessment sees both."""
    record = judged(_shift(synthetic("C", 2), INSIDE, 20.0))
    assert record["judgement"]["unexpected"] == "exceeded"
    assert record["monotonic"]["unexpected"] == "within_limit"
    state = _registered(series, record)
    assert state["status"] == "blocked"
    assert (state["runs"][-1]["signal"], state["runs"][-1]["monotonic"]) == (
        "exceeded", "within_limit")


def _no_begin(raw):
    raw["transactions"][5]["begin"] = None


def _no_end(raw):
    raw["transactions"][5]["end"] = None


def _no_transactions(raw):
    raw["transactions"].clear()


def _no_samples(raw):
    raw["samples"].clear()


def _unknown_suspend(raw):
    raw["suspended_s"] = None


def _end_before_begin(raw):
    raw["transactions"][5]["end"] = raw["transactions"][5]["begin"] - 0.1


def _written_after_end(raw):
    write = next(t for t in raw["transactions"] if "written" in t)
    write["written"] = write["end"] + 0.1


def _begin_runs_back(raw):
    raw["transactions"][6]["begin"] = raw["transactions"][4]["begin"] - 1


def _not_a_number(raw):
    raw["transactions"][5]["end"] = math.nan


def _sample_runs_back(raw):
    raw["samples"][20]["m0"] -= 5


def _event_runs_back(raw):
    raw["events"][-1]["at"] = 0.0


def _suspended(raw):
    raw["suspended_s"] = 2.0


@pytest.mark.parametrize("damage", [
    _no_begin, _no_end, _no_transactions, _no_samples, _unknown_suspend,        # missing
    _end_before_begin, _written_after_end, _begin_runs_back, _not_a_number, _sample_runs_back,      # invalid
    _event_runs_back, _suspended])
def test_unusable_monotonic_times_give_an_unknown_signal(series, damage) -> None:
    raw = _shift(synthetic("C", 2), INSIDE, 3.0)
    record = judged(raw)                                        # the wall clock: within, faulty
    damage(raw)
    record["monotonic"] = monotonic_check(
        SCENARIOS["C"], raw["transactions"], raw["events"], raw["samples"],
        raw.get("suspended_s", 0.0))
    assert record["monotonic"]["reliable"] is False and record["monotonic"]["reason"]
    assert record["monotonic"]["unexpected"] is None and record["monotonic"]["segments"] == []
    state = _registered(series, record)
    assert state["runs"][-1]["signal"] == "unknown" and state["status"] == "blocked"
    assert series.start(CONFIGURATION, CHECKSUMS) is None


@pytest.mark.parametrize("monotonic, signal, status", [
    (None, "none", "ready"),                                    # that of the good run
    ({"reliable": True, "unexpected": "exceeded"}, "exceeded", "blocked"),
    ({"reliable": True, "unexpected": "inconclusive"}, "inconclusive", "blocked"),
    ({"reliable": False, "unexpected": None}, "unknown", "blocked"),
    ({"reliable": False, "unexpected": "within_limit"}, "unknown", "blocked"),
    ({"reliable": True, "unexpected": "fine"}, "unknown", "blocked"),
    ({"unexpected": "within_limit"}, "unknown", "blocked")])
@pytest.mark.parametrize("code", sorted(pg_g11_series.CLOCK_FAULTS))
def test_after_a_clock_fault_only_two_favourable_outcomes_allow_a_replacement(
        series, code, monotonic, signal, status) -> None:
    make_runs(series, {1: {"faults": [fault(code)], "monotonic": monotonic}}, limit=1)
    state = series.state()
    assert (state["runs"][0]["signal"], state["status"]) == (signal, status)


@pytest.mark.parametrize("key, level", CASES)
def test_without_a_clock_fault_both_clocks_agree(key, level) -> None:
    record = GOOD[key, level]
    assert record["faults"] == [] and record["monotonic"]["reliable"] is True
    assert record["monotonic"]["unexpected"] == "within_limit"
    walls, real = record["result"]["segments"], record["monotonic"]["segments"]
    assert [s["kind"] for s in real] == [s["kind"] for s in walls]
    for a, b in zip(real, walls):                               # wider, never contradicting
        assert a["lower_s"] <= b["upper_s"] and b["lower_s"] <= a["upper_s"]


def test_data_without_the_moment_of_the_update_only_gets_wider_bounds() -> None:
    raw = synthetic("C", 2, stretch=LONG)
    exact = judged(raw)["monotonic"]
    for t in raw["transactions"]:
        t.pop("written", None)
    wide = judged(raw)["monotonic"]
    assert (exact["unexpected"], wide["unexpected"]) == ("exceeded", "inconclusive")
    for a, b in zip(wide["segments"], exact["segments"]):
        assert a["lower_s"] <= b["lower_s"] and a["upper_s"] >= b["upper_s"]


def test_the_monotonic_times_never_change_a_valid_run(series) -> None:
    make_runs(series, {1: {"monotonic": {"reliable": False, "unexpected": None}}}, limit=1)
    run = series.state()["runs"][0]
    assert run["valid"] and run["outcome"] == "within_limit" and run["signal"] == "none"
    assert series.state()["status"] == "ready"


# --- The code itself --------------------------------------------------------------------------------


BACKEND = Path(__file__).resolve().parents[1]


def _python(*arguments: str) -> subprocess.CompletedProcess:
    """Another interpreter, without the address of any database."""
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith(("DB_", "DATABASE_", "TEST_DATABASE", "CM_PG_G11"))}
    environment.update(DB_PASSWORD="dummy", PYTHONDONTWRITEBYTECODE="1",
                       PYTHONPATH=os.pathsep.join((str(BACKEND), str(BACKEND / "tests"))))
    return subprocess.run([sys.executable, *arguments], cwd=BACKEND, env=environment,
                          capture_output=True, text=True, timeout=60)


_GUARD = """
import json
from pg_g11_support import CommitLog, UnsafeSchemaError
statements, found = [], {}
class Database:
    def __enter__(self): return self
    def __exit__(self, *exc): return None
    def scalar(self, statement): statements.append(str(statement)); return schema
for schema in ("public", "ingestion", "", None, "x_ingestion_test_1", "ingestion_test_1"):
    try:
        CommitLog(Database)
        found[str(schema)] = "accepted"
    except UnsafeSchemaError:
        found[str(schema)] = "refused"
print(json.dumps({"asserts": __debug__, "found": found, "statements": sorted(set(statements))}))
"""


@pytest.mark.parametrize("options, asserts", [((), True), (("-O",), False), (("-OO",), False)])
def test_the_schema_is_checked_also_without_asserts(options, asserts) -> None:
    done = _python(*options, "-c", _GUARD)
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    assert result["asserts"] is asserts
    assert result["found"] == {
        "public": "refused", "ingestion": "refused", "": "refused", "None": "refused",
        "x_ingestion_test_1": "refused", "ingestion_test_1": "accepted"}
    assert result["statements"] == ["SELECT current_schema()"]  # nothing was created


_LOADED = """
import json, os, sys
import conftest, test_wp6b4_pg_g11_pilot
names = (getattr(module, "__file__", None) for module in list(sys.modules.values()))
print(json.dumps([os.path.realpath(name) for name in names if name]))
"""


def test_the_checksums_cover_every_module_of_a_measurement() -> None:
    done = _python("-c", _LOADED)
    assert done.returncode == 0, done.stderr
    root = measurement.REPOSITORY
    loaded = {Path(name).relative_to(root).as_posix() for name in json.loads(done.stdout)
              if Path(name).is_relative_to(root) and ".venv" not in name}
    covered = set(measurement.checksums())
    assert "backend/tests/ingestion_support.py" in loaded and loaded <= covered
    assert covered == set(measurement.RELEVANT_FILES) | {
        path.relative_to(root).as_posix() for path in (root / "backend/app").rglob("*.py")}
