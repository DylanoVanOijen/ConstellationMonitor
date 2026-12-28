"""WP6b.4: what a trial of the PG-G11 measurement adds (``pg_g11_trial`` and
the mode ``trial`` of ``pg_g11_series``), on synthetic data only: the
separation from an acceptance series, the statistics of the raw data's
writer, the comparison with and without it, the overlap of both clocks, and
the checks of files, environment and interruptions. No database, no
measurement; nothing here is evidence for PG-G11."""

import copy
import hashlib
import itertools
import json
import os
import shutil
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import psycopg as psycopg_dialect

import pg_g11_series
import pg_g11_support
import pg_g11_trial as trial_tools
import test_wp6b4_pg_g11_pilot as measurement
from pg_g11_series import ACCEPTANCE, COMBINATIONS, TRIAL, IntegrityLost, Series, SeriesError
from pg_g11_support import (
    ARCHIVES, MAX_DRIFT, SAMPLE_FIELDS, ArchiveError, RawData, clock_overlap, outside_archives,
    raw_state)
from pg_g11_trial import (
    COUNTED, WARM_UP, WRITER_BLOCKS, RawSwitch, check_interruptions, check_manifest,
    compare_directories, compare_raw, compare_writer, copy_series, environment,
    note_interruption, writer_result)
from test_wp6b4_pg_g11_protocol import (
    CASES, CHECKSUMS, CONFIGURATION, FAULT, GOOD, _python, collect, judged, new_series,
    record_for, synthetic)


@pytest.fixture(autouse=True)
def synthetic_settings(monkeypatch):
    monkeypatch.setattr(measurement, "checksums", lambda: CHECKSUMS)
    monkeypatch.setattr(measurement, "configuration", lambda: CONFIGURATION)


@pytest.fixture
def trial(tmp_path):
    made = new_series(tmp_path / "trial-1", mode=TRIAL)
    yield made
    made.release()


def files(directory: Path) -> dict[str, bytes]:
    return {path.relative_to(directory).as_posix(): path.read_bytes()
            for path in directory.rglob("*") if path.is_file()}


def make_trial(series, special=None, limit=99) -> list[dict]:
    """The runs of a trial, through ``trial_run``."""
    made = []

    def measured(key, level, raw):
        collect(raw)
        run = series.plan["runs"][len(made)]
        return record_for(run, **(special or {}).get(run["number"], {}))

    while len(made) < limit and (run := measurement.trial_run(series, measured)) is not None:
        made.append(run)
    return made


# --- A trial is no acceptance series ----------------------------------------------------------


def test_a_trial_plan_has_every_combination_once_and_says_what_it_is(trial) -> None:
    plan = trial.plan
    assert (plan["mode"], plan["counts_for_acceptance"], plan["follows"]) == (TRIAL, False, None)
    assert [run["combination"] for run in plan["runs"]] == list(COMBINATIONS)
    assert len(plan["runs"]) == 11 and {run["repetition"] for run in plan["runs"]} == {1}
    assert plan["parameters"] == {"valid_runs_per_combination": 1,
                                  "max_replacements_per_combination": 0, "max_replacements": 0}
    for path in (trial.directory / "journal.jsonl", trial.checkpoint):
        assert json.loads(path.read_text().splitlines()[0])["mode"] == TRIAL
    (run,) = make_trial(trial, limit=1)
    runs = trial.directory / "runs"
    assert json.loads((runs / f"{run['run_id']}.json").read_text())["mode"] == TRIAL
    header = json.loads((runs / f"{run['run_id']}.raw.jsonl").read_text().splitlines()[0])
    assert header["value"]["mode"] == TRIAL and run["run_id"].startswith("trial-")


def test_an_acceptance_plan_keeps_its_runs_and_parameters(tmp_path) -> None:
    plan = new_series(tmp_path / "s1").plan
    assert (plan["mode"], plan["counts_for_acceptance"], len(plan["runs"])) == (
        ACCEPTANCE, True, 55)
    assert plan["parameters"] == {"valid_runs_per_combination": 5,
                                  "max_replacements_per_combination": 1, "max_replacements": 3}


def test_a_trial_without_any_problem_never_meets_the_criteria(trial) -> None:
    assert len(make_trial(trial)) == 11
    state = trial.state()
    assert state["status"] == "complete" and state["signals"] == []
    assert state["criteria_met"] is False and state["counts_for_acceptance"] is False
    assert "never true" in trial.summary()["note"]
    # Also if every other condition of an acceptance series would hold.
    events = trial._events()  # noqa: SLF001
    for mode in (TRIAL, None, "other"):
        assert not pg_g11_series.evaluate({**trial.plan, "mode": mode}, events)["criteria_met"]


@pytest.mark.parametrize("options, status, signal", [
    ({"unexpected": "exceeded"}, "stopped", "exceeded"),
    ({"unexpected": "inconclusive"}, "needs_new_series", "inconclusive"),
    ({"faults": FAULT}, "stopped", None),                           # nothing is replaced
    ({"faults": FAULT, "unexpected": "exceeded"}, "blocked", "exceeded"),
    ({"faults": [{"code": "unexpected_path", "detail": ""}]}, "blocked", None),
])
def test_a_trial_keeps_every_signal_and_replaces_nothing(trial, options, status, signal) -> None:
    make_trial(trial, {2: options})
    state = trial.state()
    assert state["status"] == status and state["criteria_met"] is False
    assert [s["signal"] for s in state["signals"]] == ([signal] if signal else [])
    assert state["numbers"]["replacements"] == 0 and state["numbers"]["started"] <= 11
    if status == "stopped" and signal is None:
        assert state["stops"][0]["reason"] == "replacement_limit"


def test_an_acceptance_run_refuses_a_trial_and_leaves_it_as_it_is(trial) -> None:
    make_trial(trial, limit=2)
    trial.release()
    before = files(trial.directory.parent)

    def never(*args):
        raise AssertionError("a run was made")

    for use in (lambda s: measurement.acceptance_run(s, never),
                lambda s: s.start(CONFIGURATION, CHECKSUMS),           # the default mode
                lambda s: s.start(CONFIGURATION, CHECKSUMS, mode="other")):
        with pytest.raises(SeriesError, match="mode trial"):
            use(Series(trial.directory))
    assert files(trial.directory.parent) == before
    assert Series(trial.directory).state()["numbers"]["started"] == 2


def test_an_interrupted_trial_is_not_taken_up_by_an_acceptance_run(trial) -> None:
    trial.start(CONFIGURATION, CHECKSUMS, mode=TRIAL)                  # never finished
    trial.release()
    with pytest.raises(SeriesError, match="mode trial"):
        measurement.acceptance_run(Series(trial.directory), None)
    assert Series(trial.directory).state()["status"] == "run_open"     # not even registered


def test_a_trial_run_refuses_an_acceptance_series(tmp_path) -> None:
    series = new_series(tmp_path / "s1")
    before = files(tmp_path)
    with pytest.raises(SeriesError, match="mode acceptance"):
        measurement.trial_run(series, None)
    assert files(tmp_path) == before


@pytest.mark.parametrize("mode, variable, test", [
    (TRIAL, "CM_PG_G11_ACCEPTANCE_SERIES", "test_pg_g11_acceptance"),
    (ACCEPTANCE, "CM_PG_G11_TRIAL_SERIES", "test_pg_g11_trial")])
def test_the_opt_in_tests_themselves_refuse_the_other_plan(
        tmp_path, mode, variable, test) -> None:
    """The real tests in another process, without a database: the refusal
    comes before the fixture that would ask for one."""
    directory = tmp_path / ("trial-1" if mode == TRIAL else "s1")
    new_series(directory, mode=mode)
    before = files(tmp_path)
    done = _python("-c", "import os, sys, pytest\nos.environ[sys.argv[1]] = sys.argv[2]\n"
                   "raise SystemExit(pytest.main(['-q', '-x', '-p', 'no:cacheprovider', "
                   "'tests/test_wp6b4_pg_g11_pilot.py', '-k', sys.argv[3]]))",
                   variable, str(directory), test)
    assert done.returncode == 1 and f"is a series of mode {mode}" in done.stdout, done.stdout
    assert "1 error" in done.stdout and "passed" not in done.stdout
    assert files(tmp_path) == before


def test_no_series_follows_a_trial_and_a_trial_follows_none(trial, tmp_path) -> None:
    make_trial(trial, {2: {"unexpected": "inconclusive"}})
    (closed,) = trial.state()["closed"]
    with pytest.raises(SeriesError, match="no series follows it"):
        new_series(tmp_path / "s2", follows=(trial.directory, closed["combination"]))
    with pytest.raises(SeriesError, match="follows no series"):
        new_series(tmp_path / "trial-2", follows=(trial.directory, closed["combination"]),
                   mode=TRIAL)
    assert not (tmp_path / "s2").exists() and not (tmp_path / "trial-2").exists()
    # It stays visible in the plan of the acceptance series, with its signal.
    (other,) = new_series(tmp_path / "s3").plan["other_series"]
    assert (other["series_id"], other["mode"]) == ("trial-1", TRIAL)
    assert [s["signal"] for s in other["signals"]] == ["inconclusive"]


@pytest.mark.parametrize("name, mode", [
    ("trial-2", ACCEPTANCE), ("s2", TRIAL), ("s2", "other"), ("s2", None)])
def test_the_name_must_fit_the_mode(tmp_path, name, mode) -> None:
    with pytest.raises(SeriesError):
        new_series(tmp_path / name, mode=mode)
    assert not (tmp_path / name).exists()


def _forge(series, change) -> None:
    """Plan, journal and checkpoint written again around another plan: only
    ``check_plan`` is left to see it."""
    plan = json.loads((series.directory / "plan.json").read_text())
    change(plan)
    raw = json.dumps(plan).encode()
    (series.directory / "plan.json").write_bytes(raw)
    line = Series._line([], "plan", plan_sha256=hashlib.sha256(raw).hexdigest(),  # noqa: SLF001
                        mode=plan.get("mode"))
    (series.directory / "journal.jsonl").write_bytes(line)
    series.checkpoint.write_bytes(pg_g11_series._checkpoint(  # noqa: SLF001
        series.directory.name, json.loads(line)))


@pytest.mark.parametrize("change", [
    lambda p: p.pop("mode"), lambda p: p.update(mode="other"),
    lambda p: p.update(mode=ACCEPTANCE),
    lambda p: p.update(mode=ACCEPTANCE, counts_for_acceptance=True),
    lambda p: p.update(mode=ACCEPTANCE, counts_for_acceptance=True, series_id="s1"),
    lambda p: p.update(counts_for_acceptance=True),
    lambda p: p.update(series_id="trial-9"),
    lambda p: p["parameters"].update(max_replacements=3),
    lambda p: p["runs"].pop(), lambda p: p["combinations"].pop(),
])
def test_a_plan_that_does_not_fit_its_mode_is_refused(trial, change) -> None:
    trial.release()
    _forge(trial, lambda plan: None)
    assert Series(trial.directory).plan["mode"] == TRIAL                # the forgery itself works
    _forge(trial, change)
    with pytest.raises(IntegrityLost):
        Series(trial.directory)


def test_a_changed_mode_in_the_plan_alone_breaks_the_chain(trial) -> None:
    path = trial.directory / "plan.json"
    path.write_text(path.read_text().replace('"trial"', '"acceptance"'))
    with pytest.raises(IntegrityLost, match="journal began with"):
        Series(trial.directory)


# --- The statistics of the writer --------------------------------------------------------------


def _hold_first_write(raw, monkeypatch):
    """The first write waits until ``go``; ``busy`` says that it began."""
    write, busy, go = raw._write, threading.Event(), threading.Event()  # noqa: SLF001

    def held(items):
        busy.set()
        assert go.wait(10)
        write(items)

    monkeypatch.setattr(raw, "_write", held)
    return busy, go


def test_the_statistics_of_normal_writing(tmp_path) -> None:
    with RawData(tmp_path / "a") as raw:
        with pytest.raises(RuntimeError, match="still being written"):
            raw.statistics()
        collect(raw, 5)                                         # 10 items and the mark
    found = raw.statistics()
    assert found["items_accepted"] == found["items_stored"] == 11
    assert 1 <= found["writes"] <= 11 and 1 <= found["longest_queue"] <= 11
    assert 0 < found["longest_s"] <= found["total_s"] <= found["writes"] * found["longest_s"]
    assert (found["failed_writes"], found["error"], found["items_not_stored"],
            found["items_too_late"]) == (0, None, 0, 0)
    assert len((tmp_path / "a").read_bytes().splitlines()) == 1 + found["items_stored"]


def test_the_durations_are_those_of_the_writes(tmp_path, monkeypatch) -> None:
    raw = RawData(tmp_path / "a")
    busy, go = _hold_first_write(raw, monkeypatch)
    ticks = iter([10.0, 10.25, 20.0, 20.01])
    monkeypatch.setattr(pg_g11_support, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    raw.put("sample", {})
    assert busy.wait(10)
    raw.put("sample", {})
    go.set()
    raw.close()
    found = raw.statistics()
    assert found["writes"] == 2 and found["longest_s"] == pytest.approx(0.25)
    assert found["total_s"] == pytest.approx(0.26)
    assert (found["reference_s"], found["writes_above_reference"]) == (0.1, 1)


def test_the_longest_queue(tmp_path, monkeypatch) -> None:
    raw = RawData(tmp_path / "a")
    busy, go = _hold_first_write(raw, monkeypatch)
    raw.put("sample", {"n": 0})
    assert busy.wait(10)
    for n in range(1, 8):                                       # these wait together
        raw.put("sample", {"n": n})
    go.set()
    raw.close()
    found = raw.statistics()
    assert (found["longest_queue"], found["writes"], found["items_stored"]) == (7, 2, 8)
    lines = [json.loads(line) for line in (tmp_path / "a").read_text().splitlines()]
    assert [line["value"]["n"] for line in lines[1:]] == list(range(8))


def test_without_items_zero_is_measured_and_the_longest_write_does_not_exist(tmp_path) -> None:
    with RawData(tmp_path / "a") as raw:
        pass
    found = raw.statistics()
    assert (found["writes"], found["total_s"], found["longest_queue"]) == (0, 0.0, 0)
    assert found["longest_s"] is None and found["items_not_stored"] == 0


def test_failed_writes_and_what_follows_them_are_counted(tmp_path, monkeypatch) -> None:
    raw = RawData(tmp_path / "a")

    def full(items):
        raise OSError

    raw.put("sample", {"n": 0})
    while raw._written == 0:  # noqa: SLF001
        pass
    monkeypatch.setattr(raw, "_write", full)
    for n in range(4):
        raw.put("sample", {"n": n})
    raw.measured()
    raw.close()
    found = raw.statistics()
    assert (found["writes"], found["failed_writes"], found["error"]) == (2, 1, "OSError")
    assert (found["items_accepted"], found["items_stored"], found["items_not_stored"]) == (6, 1, 5)
    assert raw_state(tmp_path / "a")["state"] == "incomplete"


def test_an_item_that_comes_during_the_close_is_counted_and_does_not_hang(
        tmp_path, monkeypatch) -> None:
    raw = RawData(tmp_path / "a")
    busy, go = _hold_first_write(raw, monkeypatch)
    raw.put("sample", {})
    assert busy.wait(10)
    raw._queue.put(None)  # noqa: SLF001 - what ``close`` does first
    raw.put("event", {})
    go.set()
    raw._thread.join(10)  # noqa: SLF001
    assert not raw._thread.is_alive()  # noqa: SLF001
    raw.close()
    found = raw.statistics()
    assert (found["items_stored"], found["items_too_late"], found["items_not_stored"]) == (1, 1, 1)


def test_the_statistics_are_in_the_record_and_absent_when_there_was_no_writer(
        trial, monkeypatch) -> None:
    make_trial(trial, limit=1)

    def record(number: int) -> dict:
        return json.loads((trial.directory / f"runs/trial-1-{number:03d}.json").read_text())

    assert record(1)["writer"]["items_stored"] == 3
    monkeypatch.setattr(Series, "raw_data", lambda *a: (_ for _ in ()).throw(OSError()))
    with pytest.raises(OSError):
        measurement.trial_run(trial, None)
    assert record(2)["writer"] is None and record(2)["registered"]["valid"] is False


def test_a_slow_write_changes_nothing_about_a_run(trial, monkeypatch) -> None:
    monkeypatch.setattr(pg_g11_support, "WRITE_REFERENCE", 0.0)
    (run,) = make_trial(trial, limit=1)
    record = json.loads((trial.directory / "runs/trial-1-001.json").read_text())
    assert record["writer"]["writes_above_reference"] == record["writer"]["writes"] > 0
    assert run["valid"] and run["faults"] == [] and run["signal"] == "none"


# --- With and without the writer ----------------------------------------------------------------


def _compared(tmp_path, cost=lambda on: 0.004 if on else 0.003) -> tuple[dict, list]:
    """``compare_writer`` with a clock of its own; nothing waits."""
    switch, now, seen = RawSwitch(), [0.0], []

    def transaction():
        seen.append(switch.raw is not None)
        switch.put("transaction_begun", {"n": len(seen)})
        switch.put("transaction_ended", {"n": len(seen)})
        now[0] += cost(switch.raw is not None)

    return compare_writer(transaction, switch, tmp_path, lambda: now[0]), seen


@pytest.fixture(scope="module")
def compared(tmp_path_factory):
    directory = tmp_path_factory.mktemp("writer")
    return directory, *_compared(directory)


def test_the_blocks_alternate_and_give_three_hundred_of_each(compared) -> None:
    directory, result, seen = compared
    assert WRITER_BLOCKS[:4] == (True, False, False, True) and len(WRITER_BLOCKS) == 20
    # A steady trend over the blocks weighs the same on both kinds.
    places = [[n for n, on in enumerate(WRITER_BLOCKS) if on is kind] for kind in (True, False)]
    assert sum(places[0]) == sum(places[1]) and len(places[0]) == len(places[1]) == 10
    assert seen == [on for on in WRITER_BLOCKS for _ in range(WARM_UP + COUNTED)]
    assert result["usable"] and result["problems"] == []
    assert result["with_writer"]["n"] == result["without_writer"]["n"] == 300
    assert result["extra_median_s"] == pytest.approx(0.001)
    assert len(list(directory.iterdir())) == 10                 # one file per block with it
    for block in result["blocks"]:
        if block["writer"]:
            assert block["raw_data"]["state"] == "complete"
            assert block["statistics"]["items_stored"] == block["passed"] + 1 == 71
        else:
            assert block["statistics"] is None and block["raw_data"] is None


def test_the_comparison_can_be_computed_again_from_its_file(compared) -> None:
    _, result, _ = compared
    assert writer_result(json.loads(json.dumps(result))["blocks"]) == json.loads(
        json.dumps(result))


def test_a_reference_value_is_shown_and_decides_nothing(tmp_path) -> None:
    result, _ = _compared(tmp_path, lambda on: 0.050 if on else 0.003)
    assert result["above_reference"] == {"extra_median_s": True, "extra_p95_s": True}
    assert result["usable"] is True and "no criterion" in result["references"]["use"]


@pytest.mark.parametrize("damage, problem", [
    (lambda b: b.pop(), "planned blocks"),
    (lambda b: b.insert(0, b.pop(1)), "planned blocks"),
    (lambda b: b[1].update(writer=True), "planned blocks"),
    (lambda b: b[1]["times_s"].pop(), "block 1: not 30"),
    (lambda b: b[1]["times_s"].__setitem__(0, None), "block 1: not 30"),
    (lambda b: b[0].update(statistics=None), "block 0: the writer was not measured"),
    (lambda b: b[0].update(passed=0), "block 0: the writer had nothing to do"),
    (lambda b: b[0]["statistics"].update(failed_writes=1), "block 0: the raw data"),
    (lambda b: b[0]["statistics"].update(items_not_stored=1), "block 0: the raw data"),
    (lambda b: b[0]["raw_data"].update(state="incomplete"), "block 0: the raw data"),
    (lambda b: b[1].update(raw_data=b[0]["raw_data"]), "block 1: raw data in a block without"),
])
def test_an_incomplete_comparison_has_no_figures(compared, damage, problem) -> None:
    blocks = copy.deepcopy(compared[1]["blocks"])
    damage(blocks)
    result = writer_result(blocks)
    assert result["usable"] is False and any(problem in p for p in result["problems"])
    assert result["extra_median_s"] is None and result["with_writer"] is None


def test_a_transaction_that_fails_ends_the_comparison_and_closes_its_file(tmp_path) -> None:
    switch, calls = RawSwitch(), itertools.count()

    def transaction():
        switch.put("sample", {})
        if next(calls) == 3:
            raise ValueError

    with pytest.raises(ValueError):
        compare_writer(transaction, switch, tmp_path)
    assert switch.raw is None and raw_state(tmp_path / "block-00.raw.jsonl")["state"] == (
        "incomplete")
    with pytest.raises(FileExistsError):                        # never written over
        compare_writer(transaction, switch, tmp_path)


# --- The database clock and the monotonic clock ------------------------------------------------


@pytest.mark.parametrize("key, level", CASES)
def test_both_clocks_overlap_in_every_segment(key, level) -> None:
    record = GOOD[key, level]
    found = clock_overlap(record["result"], record["monotonic"])
    assert found["state"] == "overlap"
    assert found["counts"] == {"overlap": len(record["result"]["segments"]),
                               "within_uncertainty": 0, "contradiction": 0, "missing": 0}
    assert all(s["apart_s"] <= 0 < s["unseen_shift_s"] for s in found["segments"])


def _pair(wall, real, drift=(0.001, 0.0005), **changes) -> dict:
    """One segment with these bounds on the two clocks."""
    result = {"segments": [{"kind": "x", "from_value": 1.0, "lower_s": wall[0],
                            "upper_s": wall[1]}],
              "clock": {"drift_s": drift[0], "drift_error_s": drift[1]}}
    other = {"reliable": True, "reason": None, "segments": [
        {"kind": "x", "from_value": 1.0, "lower_s": real[0], "upper_s": real[1]}]}
    return clock_overlap({**result, **changes.get("result", {})},
                         {**other, **changes.get("monotonic", {})})


@pytest.mark.parametrize("wall, monotonic, apart, state", [
    ((10.0, 11.0), (10.25, 10.5), -0.25, "overlap"),            # one inside the other
    ((10.0, 11.0), (10.5, 12.0), -0.5, "overlap"),
    ((10.0, 11.0), (11.0, 12.0), 0.0, "overlap"),               # they touch
    ((11.0, 12.0), (10.0, 11.0), 0.0, "overlap"),
    ((10.0, 10.0), (10.0, 10.0), 0.0, "overlap"),
    ((10.0, 11.0), (11.001, 12.0), 0.001, "within_uncertainty"),
    ((11.001, 12.0), (10.0, 11.0), 0.001, "within_uncertainty"),
    ((10.0, 11.0), (11.0016, 12.0), 0.0016, "contradiction"),   # above 0.0015
    ((10.0, 11.0), (12.0, 13.0), 1.0, "contradiction"),
    ((12.0, 13.0), (10.0, 11.0), 1.0, "contradiction"),
])
def test_the_distance_of_the_two_clocks(wall, monotonic, apart, state) -> None:
    found = _pair(wall, monotonic)
    assert found["state"] == state and found["allowed_s"] == pytest.approx(0.0015)
    assert found["segments"][0]["apart_s"] == pytest.approx(apart)


def test_a_large_measured_drift_does_not_excuse_a_contradiction() -> None:
    found = _pair((10.0, 11.0), (11.0 + 2 * MAX_DRIFT, 12.0), drift=(0.5, 0.001))
    assert found["allowed_s"] == MAX_DRIFT and found["state"] == "contradiction"


def test_the_shift_that_stays_unseen() -> None:
    (segment,) = _pair((10.0, 11.0), (10.2, 10.6))["segments"]
    assert segment["unseen_shift_s"] == pytest.approx(0.8)      # 11.0 - 10.2
    for shift, state in ((0.79, "overlap"), (0.81, "contradiction")):
        assert _pair((10.0 - shift, 11.0 - shift), (10.2, 10.6))["state"] == state


@pytest.mark.parametrize("options, reason", [
    ({"result": {"segments": []}}, "database"),
    ({"result": {"segments": [{"kind": "x", "from_value": 1.0, "lower_s": None,
                               "upper_s": 1.0}]}}, "database"),
    ({"result": {"segments": [{"kind": "x", "from_value": 1.0, "lower_s": 2.0,
                               "upper_s": 1.0}]}}, "database"),
    ({"monotonic": {"reliable": False, "reason": "no time", "segments": []}}, "monotonic"),
    ({"monotonic": {"segments": [{"kind": "x", "from_value": 1.0, "lower_s": 10.0}]}},
     "monotonic"),
])
def test_missing_times_are_missing_and_no_agreement(options, reason) -> None:
    found = _pair((10.0, 11.0), (10.0, 11.0), **options)
    assert found["state"] == "missing" and found["counts"]["overlap"] == 0
    assert found["segments"][0]["apart_s"] is None and reason in found["segments"][0]["reason"]


def test_without_any_data_or_a_known_drift_nothing_is_said() -> None:
    assert clock_overlap(None, None)["state"] == "missing"
    assert clock_overlap(None, {"reliable": False, "reason": "x", "segments": []})[
        "monotonic_reason"] == "x"
    no_drift = {"result": {"clock": {}}}
    assert _pair((10.0, 11.0), (11.0001, 12.0), **no_drift)["state"] == "missing"
    assert _pair((10.0, 11.0), (10.5, 12.0), **no_drift)["state"] == "overlap"


def test_a_missing_time_in_the_raw_data_of_a_run() -> None:
    raw = synthetic("C", 2)
    del raw["transactions"][6]["end"]
    monotonic = pg_g11_support.monotonic_check(
        pg_g11_support.SCENARIOS["C"], raw["transactions"], raw["events"], raw["samples"], 0.0)
    found = clock_overlap(GOOD["C", 2]["result"], monotonic)
    assert found["state"] == "missing" and "missing" in found["monotonic_reason"]
    # Without the moment of the update the bounds are wider, and say so.
    raw = synthetic("C", 2)
    for transaction in raw["transactions"]:
        transaction.pop("written", None)
    record = judged(raw)
    assert clock_overlap(record["result"], record["monotonic"])["state"] == "overlap"
    assert not any(s["exact_start"] or s["exact_end"] for s in record["monotonic"]["segments"])


@pytest.mark.parametrize("by", [0.5, -0.5])
def test_a_step_of_the_database_clock_is_a_contradiction(by) -> None:
    raw = synthetic("C", 2)
    segments = GOOD["C", 2]["result"]["segments"]
    n = next(i for i, s in enumerate(segments) if s["kind"] == "attempt_data")
    after = segments[n]["from_value"] + 1.0                     # inside this segment
    for row in raw["samples"]:
        moved = row["clock"] > after
        for name in ("statement", "clock", "heartbeat", "completed"):
            if row[name] is not None and (moved if name in ("statement", "clock")
                                          else row[name] > after):
                row[name] += by
    for row in [*raw["transactions"], *raw["commit_log"]]:
        for name in ("heartbeat", "heartbeat_at", "written_at"):
            if row.get(name) is not None and row[name] > after:
                row[name] += by
    record = judged(raw)
    found = clock_overlap(record["result"], record["monotonic"])
    assert found["state"] == "contradiction" and found["counts"]["contradiction"] == 1
    assert found["segments"][n]["state"] == "contradiction"
    assert found["segments"][n]["apart_s"] == pytest.approx(0.5, abs=0.02)


def test_a_contradiction_is_no_fault_and_no_signal(trial, monkeypatch) -> None:
    wrong = _pair((10.0, 11.0), (12.0, 13.0))
    run = trial.start(CONFIGURATION, CHECKSUMS, mode=TRIAL)
    with trial.raw_data(run["run_id"]) as raw:
        collect(raw)
    trial.finish(run["run_id"], {**record_for(run), "clock_overlap": wrong})
    (entry,) = trial.state()["runs"]
    assert entry["valid"] and entry["signal"] == "none" and entry["follow_up"] is None
    assert not any("overlap" in code for code in pg_g11_support.FAULTS)


# --- Files -----------------------------------------------------------------------------------------


@pytest.fixture
def stored(tmp_path):
    """The raw file and the record of one synthetic run, as ``_measure`` and
    the register write them."""
    source, raw_path = GOOD["E1", 0], tmp_path / "a.raw.jsonl"
    samples = [[{**s, "run_id": 2}[name] for name in SAMPLE_FIELDS] for s in source["samples"]]
    with RawData(raw_path) as raw:
        for transaction in source["transactions"]:
            raw.put("transaction_begun", {**transaction, "end": None, "outcome": None})
        for transaction in source["transactions"]:
            if transaction["end"] is not None:
                raw.put("transaction_ended", transaction)
        for stream, items in (("sample", samples), ("delay", source["delays"]),
                              ("event", source["events"]), ("block", source["blocks"])):
            for item in items:
                raw.put(stream, item)
        raw.put("suspended_s", 0.0)
        for row in source["commit_log"]:
            raw.put("commit_log", row)
        raw.measured()
    record_path = tmp_path / "a.json"
    record_path.write_text(json.dumps({
        **{key: source[key] for key in ("transactions", "delays", "events", "blocks",
                                        "commit_log")},
        "samples": samples, "sample_fields": SAMPLE_FIELDS, "suspended_s": 0.0}))
    return raw_path, record_path


def _change_record(path: Path, change) -> None:
    record = json.loads(path.read_text())
    change(record)
    path.write_text(json.dumps(record))


def test_the_raw_file_and_the_record_are_the_same(stored) -> None:
    result = compare_raw(*stored)
    assert result["state"] == "ok", result
    assert result["checks"]["samples"]["detail"]["raw"] == len(GOOD["E1", 0]["samples"])


@pytest.mark.parametrize("name, change, state", [
    ("samples", lambda r: r["samples"].pop(), "deviates"),
    ("samples", lambda r: r["samples"].reverse(), "deviates"),
    ("samples", lambda r: r["samples"][3].__setitem__(0, 0.0), "deviates"),
    ("commit_log", lambda r: r["commit_log"][2].update(xid="x"), "deviates"),
    ("commit_log", lambda r: r.update(commit_log=None), "missing"),
    ("transactions_ended", lambda r: r["transactions"][4].update(end=1.0), "deviates"),
    ("transactions_begun", lambda r: r["transactions"].pop(), "deviates"),
    ("suspended_s", lambda r: r.pop("suspended_s"), "missing"),
])
def test_a_difference_between_raw_file_and_record_is_named(stored, name, change, state) -> None:
    _change_record(stored[1], change)
    result = compare_raw(*stored)
    assert result["state"] == state and result["checks"][name]["state"] == state


def test_a_damaged_or_missing_raw_file_is_not_the_same(stored) -> None:
    data = stored[0].read_bytes()
    stored[0].write_bytes(data[:-20])
    assert compare_raw(*stored)["state"] == "deviates"
    lines = data.splitlines(keepends=True)
    stored[0].write_bytes(b"".join(lines[:4] + lines[5:]))
    assert compare_raw(*stored)["state"] == "deviates"
    stored[0].unlink()
    assert compare_raw(*stored)["state"] == "missing"


def test_directories_are_compared_file_by_file(tmp_path) -> None:
    original, other = tmp_path / "a", tmp_path / "b"
    (original / "runs").mkdir(parents=True)
    for name in ("one", "two", "runs/three"):
        (original / name).write_text(name)
    shutil.copytree(original, other)
    assert compare_directories(original, other)["state"] == "ok"
    (other / "one").write_text("One")
    (other / "two").unlink()
    (other / "four").symlink_to(original / "two")
    found = compare_directories(original, other)
    assert found["state"] == "deviates" and found["detail"] == {
        "added": ["four"], "removed": ["two"], "changed": ["one"]}
    assert compare_directories(original, tmp_path / "none")["state"] == "missing"


def _flip(path: Path) -> None:
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 1
    path.write_bytes(data)


def _drop_last(path: Path) -> None:
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))


@pytest.mark.parametrize("damage", [
    lambda d: _flip(d / "plan.json"), lambda d: _flip(d / "journal.jsonl"),
    lambda d: _drop_last(d / "journal.jsonl"), lambda d: _flip(d / "runs/trial-1-002.json"),
    lambda d: _flip(d / "runs/trial-1-001.raw.jsonl"),
    lambda d: (d / "runs/trial-1-001.json").unlink(),
    lambda d: _drop_last(d.parent / "trial-1.checkpoint.jsonl"),
    lambda d: (d.parent / "trial-1.checkpoint.jsonl").unlink(),
    lambda d: shutil.rmtree(d),
], ids=["plan", "journal", "last journal line", "record", "raw data", "no record",
        "last checkpoint line", "no checkpoint", "no directory"])
def test_a_damaged_copy_of_a_trial_is_recognised(trial, tmp_path, damage) -> None:
    make_trial(trial, limit=2)
    before = files(trial.directory)
    made = copy_series(trial.directory, tmp_path / "copy")
    assert compare_directories(trial.directory, made)["state"] == "ok"
    assert Series(made).state() == trial.state()
    damage(made)
    with pytest.raises(IntegrityLost):
        Series(made).state()
    assert files(trial.directory) == before and trial.state()["status"] == "ready"


def test_a_copy_never_lands_in_or_beside_its_original(trial, tmp_path) -> None:
    for parent in (tmp_path, trial.directory, trial.directory / "copy"):
        with pytest.raises(ValueError):
            copy_series(trial.directory, parent)
    (tmp_path / "there").mkdir()
    with pytest.raises(FileExistsError):
        copy_series(trial.directory, tmp_path / "there")


def test_a_manifest_is_written_once_and_shows_every_change(tmp_path) -> None:
    directory = trial_tools.new_directory(tmp_path / "out")
    (directory / "runs").mkdir()
    for name in ("a", "b", "runs/c"):
        (directory / name).write_text(name)
    assert check_manifest(directory)["state"] == "missing"
    trial_tools.write_manifest(directory)
    assert check_manifest(directory) == {"state": "ok", "detail": {
        "intact": 3, "absent": [], "changed": [], "unusable_lines": [], "not_listed": []}}
    with pytest.raises(FileExistsError):
        trial_tools.write_manifest(directory)
    (directory / "a").write_text("A")
    (directory / "b").unlink()
    (directory / "d").write_text("d")
    with open(directory / "MANIFEST.sha256", "a") as file:
        file.write(f"{'0' * 64}  ../outside\nno checksum\n")
    found = check_manifest(directory)
    assert found["state"] == "deviates" and found["detail"] == {
        "intact": 1, "absent": ["b"], "changed": ["a"], "unusable_lines": [4, 5],
        "not_listed": ["d"]}
    with pytest.raises(FileExistsError):
        trial_tools.new_directory(directory)


# --- The archives of the pilots -------------------------------------------------------------------


@pytest.fixture
def archive(tmp_path, monkeypatch):
    """A substitute, so that a failing test cannot touch a real one."""
    path = tmp_path / "archive"
    path.mkdir()
    (path / "run.json").write_text("{}")
    monkeypatch.setattr(pg_g11_support, "ARCHIVES", (path,))
    return path


def test_the_real_archives_are_the_protected_ones() -> None:
    assert [path.relative_to(measurement.REPOSITORY).as_posix() for path in ARCHIVES] == [
        "docs/measurements/pg-g11", "docs/measurements/pg-g11-pilot-2"]
    for path in ARCHIVES:
        for inside in (path, path / "new", path / "valid/../new"):
            with pytest.raises(ArchiveError):
                outside_archives(inside)
        outside_archives(path.parent / "pg-g11-trial-1")        # beside them is allowed


def test_nothing_writes_into_an_archive(archive, tmp_path, monkeypatch, trial) -> None:
    before = files(archive)
    (tmp_path / "link").symlink_to(archive)
    for target in (archive, archive / "sub", tmp_path / "link", tmp_path / "link/sub"):
        monkeypatch.setenv(measurement.OUTPUT_VARIABLE, str(target))
        for write in (
                lambda t: RawData(t / "a"), lambda t: new_series(t / "s1"),
                lambda t: new_series(t / "trial-2", mode=TRIAL),
                lambda t: trial_tools.new_directory(t / "x"),
                lambda t: trial_tools.write_manifest(t),
                lambda t: copy_series(trial.directory, t / "x"),
                lambda t: compare_writer(lambda: None, RawSwitch(), t),
                lambda t: note_interruption(t / "n", "trial-1", "x", "kill"),
                lambda t: measurement._save("x", {})):  # noqa: SLF001
            with pytest.raises(ArchiveError):
                write(target)
    assert files(archive) == before
    # Reading is allowed and leaves nothing behind.
    check_manifest(archive)
    assert files(archive) == before


# --- Environment, code and interruptions ------------------------------------------------------------


def _facts() -> dict:
    return {
        "local": {"optimize": 0, "openssl": True, "packages": trial_tools.pinned(),
                  "load_average": [0.0, 0.0, 0.0], "suspended_s": 0.0},
        "database": {
            "settings": {"server_version_num": "160004", "fsync": "on",
                         "synchronous_commit": "on", "full_page_writes": "on",
                         "wal_sync_method": "fdatasync", "TimeZone": "UTC"},
            "test_database": True, "disposable_schema": True, "may_see_all_sessions": False,
            "other_sessions": 0, "hidden_sessions": 0, "test_schemas": 1,
            "clock": {"looks": 50, "round_trip_s": 0.0003, "database_minus_wall_s": 0.0,
                      "database_minus_monotonic_s": 1e9}}}


def test_a_good_environment_and_measured_zeros() -> None:
    result = environment(_facts())
    assert result["state"] == "ok", result
    assert result["checks"]["database_minus_wall_s"] == {"state": "ok", "detail": 0.0}
    facts = _facts()                        # hidden sessions do not matter with the right
    facts["database"].update(may_see_all_sessions=True, hidden_sessions=None)
    assert environment(facts)["state"] == "ok"


@pytest.mark.parametrize("change, name, state", [
    (lambda f: f["local"].update(optimize=1), "asserts_are_on", "deviates"),
    (lambda f: f["local"].update(openssl=False), "openssl", "deviates"),
    (lambda f: f["local"]["packages"].update(pytest="0"), "packages", "deviates"),
    (lambda f: f["local"].pop("load_average"), "load_average", "missing"),
    (lambda f: f["database"]["settings"].update(server_version_num="170001"),
     "postgresql_16", "deviates"),
    (lambda f: f["database"]["settings"].pop("server_version_num"), "postgresql_16", "missing"),
    (lambda f: f["database"]["settings"].update(fsync="off"), "fsync", "deviates"),
    (lambda f: f["database"]["settings"].update(wal_sync_method=None),
     "known_wal_sync_method", "missing"),
    (lambda f: f["database"].update(test_database=False), "test_database", "deviates"),
    (lambda f: f["database"].update(hidden_sessions=1), "all_sessions_visible", "deviates"),
    (lambda f: f["database"].pop("hidden_sessions"), "all_sessions_visible", "missing"),
    (lambda f: f["database"]["clock"].update(database_minus_wall_s=None),
     "database_minus_wall_s", "missing"),
    (lambda f: f["database"]["clock"].update(round_trip_s=float("nan")),
     "round_trip_s", "missing"),
    (lambda f: f.pop("database"), "test_database", "missing"),
])
def test_an_environment_that_differs_or_is_not_known(change, name, state) -> None:
    facts = _facts()
    change(facts)
    result = environment(facts)
    assert result["state"] == state and result["checks"][name]["state"] == state


def test_the_local_facts_need_no_database_and_name_nobody() -> None:
    facts = trial_tools.local_facts()
    assert set(facts["packages"]) == set(trial_tools.pinned()) and facts["optimize"] == 0
    stored = json.dumps(facts)
    assert os.uname().nodename not in stored and str(Path.home()) not in stored


def test_the_database_facts_only_read_on_the_given_connection() -> None:
    statements = []

    class Connection:
        def execute(self, statement, values=None):
            statements.append(str(statement))
            rows = [("fsync", "on"), ("TimeZone", "UTC")]
            return SimpleNamespace(
                tuples=lambda: SimpleNamespace(all=lambda: rows),
                mappings=lambda: SimpleNamespace(one=lambda: {"test_database": True}))

        def scalar(self, statement):
            statements.append(str(statement))
            return 1000.0

    facts = trial_tools.database_facts(Connection(), looks=3)
    assert facts["settings"]["fsync"] == "on"
    assert facts["settings"]["synchronous_commit"] is None      # not there, so not known
    assert facts["clock"]["looks"] == 3 and facts["clock"]["round_trip_s"] >= 0
    assert len(statements) == 5 and all(s.startswith("SELECT ") for s in statements)
    # The dialect takes the percent signs and names no parameter.
    compiled = text(trial_tools._FACTS_SQL).compile(  # noqa: SLF001
        dialect=psycopg_dialect.dialect())
    assert compiled.params == {} and "'%%\\_test'" in str(compiled)


def test_changed_code_or_settings_are_named() -> None:
    before = {"a": "1", "b": "2", "c": "3"}
    assert trial_tools.changes(before, dict(before))["state"] == "ok"
    found = trial_tools.changes(before, {"a": "1", "b": "9", "d": "4"})
    assert found == {"state": "deviates", "detail": {
        "added": ["d"], "removed": ["c"], "changed": ["b"]}}
    assert trial_tools.changes(before, {})["state"] == "missing"


def test_an_interruption_is_noted_and_found_in_the_register(trial, tmp_path) -> None:
    make_trial(trial, limit=1)
    notes_file = tmp_path / "notes.jsonl"
    note_interruption(notes_file, "trial-1", "trial-1-002", "ctrl_c", "after 3 samples")

    def broken(key, level, raw):
        collect(raw, 3, measured=False)
        raise KeyboardInterrupt

    def check() -> dict:
        return check_interruptions(
            trial.state(), [json.loads(line) for line in notes_file.read_text().splitlines()])

    assert check()["checks"]["trial-1-002"]["state"] == "missing"       # not started yet
    with pytest.raises(KeyboardInterrupt):
        measurement.trial_run(trial, broken)
    found = check()
    assert found["state"] == "ok"
    assert found["checks"]["trial-1-002"]["detail"] == {
        "kind": "ctrl_c", "valid": False, "signal": "unknown", "faults": ["interrupted"],
        "raw_data": "incomplete"}
    note_interruption(notes_file, "trial-1", "trial-1-001", "observer_connection")
    assert check()["checks"]["trial-1-001"]["state"] == "deviates"      # it counts all the same
    assert check_interruptions(trial.state(), [])["state"] == "deviates"    # nobody noted it


def test_a_killed_run_is_open_until_the_next_start(trial, tmp_path) -> None:
    trial.start(CONFIGURATION, CHECKSUMS, mode=TRIAL)
    note = note_interruption(tmp_path / "n", "trial-1", "trial-1-001", "kill")
    found = check_interruptions(trial.state(), [note])
    assert found["state"] == "missing" and "still open" in found["checks"]["trial-1-001"]["detail"]
    assert measurement.trial_run(trial, None) is None
    assert check_interruptions(trial.state(), [note])["state"] == "ok"


def test_a_note_needs_a_known_kind_and_a_place_outside_the_series(trial, tmp_path) -> None:
    with pytest.raises(ValueError, match="kind"):
        note_interruption(tmp_path / "n", "trial-1", "x", "other")
    with pytest.raises(ValueError, match="directory of a series"):
        note_interruption(trial.directory / "n", "trial-1", "x", "kill")
    assert not (tmp_path / "n").exists()


def test_the_command_line(trial, tmp_path) -> None:
    make_trial(trial, limit=1)
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps(_facts()))
    made = tmp_path / "out"
    expected = [(("new", str(made)), 0), (("new", str(made)), 1),
                (("environment", str(facts)), 0), (("manifest", str(made)), 2),
                (("directories", str(trial.directory), str(made)), 2)]
    results = [(_python("tests/pg_g11_trial.py", *arguments).returncode, code)
               for arguments, code in expected]
    assert [found for found, _ in results] == [code for _, code in results]


def test_the_helpers_open_no_connection_of_their_own() -> None:
    source = Path(trial_tools.__file__).read_text(encoding="utf-8")
    for word in ("create_engine", "psycopg", "sessionmaker", "TEST_DATABASE_URL", ".connect(",
                 "postgres_test_database", "pg_terminate", "os.kill"):
        assert word not in source
