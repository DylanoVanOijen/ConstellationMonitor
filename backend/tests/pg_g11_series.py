"""PG-G11 (WP6b.4, implementation design 6.11.9.18 (14), (15)): the plan and
the register of a formal acceptance series, and of a trial that never
counts. Test code only; no database.

A series is a directory:

* ``plan.json``: written once, before the first run. Every run with its
  number, id, combination and repetition, in the order in which they are
  made; the parameters, the test configuration, the checksums of the code,
  and every other series beside it.
* ``journal.jsonl``: only ever appended to. Each line holds the checksum of
  the line before it. The events are ``plan``, ``start`` (before a run
  begins), ``result`` and ``assessment``.
* ``runs/<run id>.raw.jsonl``: the raw data, written while the run is going
  on (``RawData``), so it is kept when the run or its completion breaks off.
* ``runs/<run id>.json``: the raw data with the result of a run. Neither
  file is ever overwritten; the journal holds both checksums.
* ``SUMMARY.json`` and ``MANIFEST.sha256``: derived, by ``write_summary``.

Beside the directory, never in it, is the checkpoint
``<series id>.checkpoint.jsonl``: one line for every line of the journal,
with its checksum, added directly after it. A chain alone does not show that
its last lines are gone; the checkpoint does, also when the whole directory
is gone or was made again. It is written by ``create`` and by a new journal
line only, and never derived from the directory again.

``IntegrityLost`` is raised by every use of a series whose checkpoint,
journal, plan and run files do not agree. Nothing is started, added or
repaired then: what to do is a separate decision. A process that is killed
between the two writes also causes it. What stays undetected: a directory
and a checkpoint that were changed together. Only a copy elsewhere, such as
a commit or a note of ``journal_head``, shows that.

The state of a series is computed from the journal alone (``evaluate``), so
no result can be left out without breaking the chain or the numbers.

What follows a run:

* technically valid, scenarios A-E: ``within_limit`` counts; ``exceeded``
  stops the series; ``inconclusive`` closes the combination, which then
  needs a new, complete series of its own (``follows``);
* technically valid, N: counts when the exceedance was shown, otherwise the
  series stops; its other segments are judged as in A-E;
* technically invalid by a fault of the measurement: replaced by one extra
  run, at most once per combination and three times in the series;
* technically invalid with a possible exceedance, with bounds that cannot
  be computed, or by a fault that can be a defect of the application: the
  series is blocked until ``assess``. The assessment names the technical
  cause and changes no signal. After it ``exceeded`` stops the series;
  ``inconclusive`` and ``unknown`` close the combination, as for a valid run;
  only a run without a signal can be replaced.

Every unfavourable signal, of a valid or an invalid run, stays in
``signals``, also in the plan of a later series. A series that has one never
gets ``criteria_met``, whatever its status, its replacements or its
assessments say.

Three things are kept apart: whether the run is technically ``valid``, its
``outcome``, and the ``signal`` of an invalid run, which decides whether it
blocks. After a clock fault the wall clock cannot say that a run was within
its limits, so the monotonic times are judged as well: the signal is ``none``
only if both say so, and ``unknown`` if one of them has no outcome.

``criteria_met`` is no acceptance: that is the owner's decision.

The ``mode`` of a series is fixed when it is made, and stands in its plan,
its journal, its checkpoint, its raw files and its records:

* ``acceptance``: five valid runs of every combination;
* ``trial``: one run of every combination, to try out the measurement. Its
  name begins with ``trial-``. Nothing is replaced, and it never gets
  ``criteria_met``. The signals, the integrity checks and every limit are
  those of an acceptance series.

``start`` asks for the mode and refuses the other one before anything is
written, so an acceptance run cannot go on in a trial, nor the reverse. No
series follows a trial, and a trial follows none. ``check_plan`` refuses a
plan that does not have exactly the runs and parameters of its mode.

Use, from ``backend/`` with ``PYTHONPATH=.`` (creating a plan starts no run):

    python tests/pg_g11_series.py plan DIRECTORY [--follows DIRECTORY COMBINATION]
    python tests/pg_g11_series.py trial DIRECTORY
    python tests/pg_g11_series.py status DIRECTORY
    python tests/pg_g11_series.py assess DIRECTORY RUN_ID FINDING ASSESSOR TEXT
    python tests/pg_g11_series.py summary DIRECTORY

The runs themselves: ``test_pg_g11_acceptance`` in
``test_wp6b4_pg_g11_pilot.py``, with ``CM_PG_G11_ACCEPTANCE_SERIES`` naming
the directory; those of a trial: ``test_pg_g11_trial``, with
``CM_PG_G11_TRIAL_SERIES``. Both need the owner's separate permission.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

from pg_g11_support import (
    CLOCK_FAULTS, EXCEEDED, FAULTS, INCONCLUSIVE, OUTCOMES, RAW_COMPLETE, SCENARIOS, WITHIN,
    RawData, fault, outside_archives, raw_state)

REPETITIONS = 5
MAX_REPLACEMENTS_PER_COMBINATION, MAX_REPLACEMENTS = 1, 3
ACCEPTANCE, TRIAL = "acceptance", "trial"
TRIAL_PREFIX = "trial-"
COMBINATIONS = tuple(f"{s.key}-L{level}" for s in SCENARIOS.values() for level in s.levels)
# Findings of an assessment. Only the first makes a replacement run possible.
MEASUREMENT_FAULT, CONFIRMED = "measurement_fault", "confirmed"
FINDINGS = (MEASUREMENT_FAULT, CONFIRMED)


class SeriesError(RuntimeError):
    """The series cannot be used as asked; nothing was started or changed."""


class IntegrityLost(SeriesError):
    """Checkpoint, journal, plan and run files do not agree. The series is
    blocked, and nothing here can lift that."""


def _parameters(mode: str) -> dict:
    """What the mode fixes. A trial replaces nothing: a run that fails is
    what a trial has to show."""
    if mode == ACCEPTANCE:
        return {"valid_runs_per_combination": REPETITIONS,
                "max_replacements_per_combination": MAX_REPLACEMENTS_PER_COMBINATION,
                "max_replacements": MAX_REPLACEMENTS}
    if mode == TRIAL:
        return {"valid_runs_per_combination": 1, "max_replacements_per_combination": 0,
                "max_replacements": 0}
    raise SeriesError(f"mode: {ACCEPTANCE} or {TRIAL}, not {mode!r}")


def _runs(series_id: str, combinations: list[str], repetitions: int) -> list[dict]:
    order = [(c, n) for n in range(1, repetitions + 1) for c in combinations]
    return [{"number": i, "run_id": f"{series_id}-{i:03d}", "combination": c,
             "scenario": c.split("-L")[0], "level": int(c.split("-L")[1]),
             "repetition": n, "replaces": None, "replacement_reason": None}
            for i, (c, n) in enumerate(order, start=1)]


def check_plan(plan: dict) -> None:
    """Raise ``SeriesError`` unless the plan is exactly one of its mode."""
    mode, name, follows = plan.get("mode"), plan.get("series_id"), plan.get("follows")
    parameters = _parameters(mode)                      # refuses a missing mode
    if not isinstance(name, str) or name.startswith(TRIAL_PREFIX) != (mode == TRIAL):
        raise SeriesError(f"the name of a trial, and of nothing else, begins with {TRIAL_PREFIX}")
    if plan.get("counts_for_acceptance") is not (mode == ACCEPTANCE):
        raise SeriesError("the plan does not say what its mode counts for")
    if mode == TRIAL and follows is not None:
        raise SeriesError("a trial follows no series")
    combinations = [follows["combination"]] if follows else list(COMBINATIONS)
    if plan.get("parameters") != parameters or plan.get("combinations") != combinations or (
            plan.get("runs") != _runs(name, combinations,
                                      parameters["valid_runs_per_combination"])):
        raise SeriesError(f"these are not the runs and parameters of mode {mode}")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _create(path: Path, data: bytes) -> None:
    """Write a new file and never replace one."""
    try:
        with open(path, "xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
    except FileExistsError:
        raise SeriesError(f"{path.name} exists and is never overwritten") from None
    _sync_directory(path.parent)


def _sync_directory(path: Path) -> None:
    """Make the names of new files durable too."""
    handle = os.open(path, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def _add_line(path: Path, line: bytes) -> None:
    """Append to a file that exists; a missing one is never made again."""
    with open(os.open(path, os.O_WRONLY | os.O_APPEND), "ab") as file:
        file.write(line)
        file.flush()
        os.fsync(file.fileno())


def _checkpoint(series_id: str, event: dict) -> bytes:
    """The checkpoint's line for one line of the journal."""
    result = event.get("result") or {}
    return _canonical({
        "series_id": series_id, "n": event["n"], "at": event["at"], "event": event["event"],
        "run_id": event.get("run_id"), "sha256": event["sha256"],
        **({"mode": event["mode"]} if "mode" in event else {}),
        **{key: result[key] for key in ("valid", "outcome", "signal") if key in result}}) + b"\n"


def _signal(valid: bool, faults: list[dict], wall: str | None, monotonic: str | None) -> str:
    """What an invalid run may hide: ``none``, ``inconclusive``, ``exceeded``
    or ``unknown``. Everything but ``none`` blocks the series."""
    if valid:
        return "none"
    seen = [wall]
    if wall is None or CLOCK_FAULTS & {item["code"] for item in faults}:
        seen.append(monotonic)
    if EXCEEDED in seen:
        return EXCEEDED
    if None in seen:
        return "unknown"
    return INCONCLUSIVE if INCONCLUSIVE in seen else "none"


# --- The state, from plan and journal (pure) -------------------------------------------------


def _follow_up(run: dict) -> dict | None:
    """What a finished run asks for: ``None``, or ``action`` (``stop``,
    ``close``, ``block``, ``replace``) with the reason."""
    if run["valid"]:
        if run["unexpected"] == EXCEEDED:
            return {"action": "stop", "reason": "exceedance"}
        if SCENARIOS[run["scenario"]].suppress and run["control_shown"] is not True:
            return {"action": "stop", "reason": "negative_control_not_shown"}
        if run["unexpected"] == INCONCLUSIVE:
            return {"action": "close", "reason": "inconclusive"}
        return None
    if run["assessment"] is not None:
        if run["assessment"]["finding"] != MEASUREMENT_FAULT:
            return {"action": "stop", "reason": "assessment_confirmed_the_signal"}
        # The cause was a fault of the measurement; the signal stays.
        if run["signal"] == EXCEEDED:
            return {"action": "stop", "reason": "exceedance_in_invalid_run"}
        if run["signal"] != "none":
            return {"action": "close", "reason": f"signal_in_invalid_run:{run['signal']}"}
        return {"action": "replace", "reason": "assessed_as_measurement_fault"}
    if run["signal"] != "none":
        return {"action": "block", "reason": f"signal_in_invalid_run:{run['signal']}"}
    if not all(FAULTS[f["code"]] for f in run["faults"]):
        return {"action": "block", "reason": "fault_is_not_a_measurement_fault"}
    return {"action": "replace", "reason": ",".join(sorted({f["code"] for f in run["faults"]}))}


def _unfavourable(run: dict) -> dict | None:
    """The signal of a finished run that rules out ``criteria_met``: of a
    valid run its outcome, without what N must exceed; of an invalid run its
    signal. An assessment is shown beside it and changes nothing."""
    signal = run["signal"]
    if run["valid"]:
        signal = "none" if run["unexpected"] == WITHIN else run["unexpected"]
    if signal == "none":
        return None
    return {"run_id": run["run_id"], "combination": run["combination"],
            "valid": run["valid"], "signal": signal,
            "finding": run["assessment"] and run["assessment"]["finding"]}


def evaluate(plan: dict, events: list[dict]) -> dict:
    runs: dict[str, dict] = {}
    for item in events:
        if item["event"] == "start":
            runs[item["run_id"]] = {**item["run"], "started_utc": item["at"], "finished": False,
                                    "assessment": None}
        elif item["event"] == "result":
            runs[item["run_id"]].update(item["result"], finished=True)
        elif item["event"] == "assessment":
            runs[item["run_id"]]["assessment"] = item["assessment"]

    stops, blocks, closed, replacement = [], [], {}, None
    replaced = {run["replaces"]: run["run_id"] for run in runs.values() if run["replaces"]}
    per_combination = {c: 0 for c in plan["combinations"]}
    for run_id in replaced:
        per_combination[runs[run_id]["combination"]] += 1
    for run in runs.values():
        if not run["finished"]:
            continue
        after = _follow_up(run)
        run["follow_up"] = after
        if after is None:
            continue
        entry = {"run_id": run["run_id"], "combination": run["combination"],
                 "reason": after["reason"]}
        if after["action"] == "stop":
            stops.append(entry)
        elif after["action"] == "block":
            blocks.append(entry)
        elif after["action"] == "close":
            closed.setdefault(run["combination"], entry)
        elif run["run_id"] not in replaced and run["combination"] not in closed:
            allowed = plan["parameters"]                # ``check_plan``: those of the mode
            if per_combination[run["combination"]] >= (
                    allowed["max_replacements_per_combination"]) or (
                    len(replaced) >= allowed["max_replacements"]):
                stops.append({**entry, "reason": "replacement_limit"})
            elif replacement is None:
                number = len(plan["runs"]) + len(replaced) + 1
                replacement = {
                    "number": number, "run_id": f"{plan['series_id']}-{number:03d}",
                    "combination": run["combination"], "scenario": run["scenario"],
                    "level": run["level"], "repetition": run["repetition"],
                    "replaces": run["run_id"], "replacement_reason": after["reason"]}

    open_runs = [run["run_id"] for run in runs.values() if not run["finished"]]
    done = [run for run in runs.values() if run["finished"]]
    counted = {c: sum(run["valid"] and run["combination"] == c for run in done)
               for c in plan["combinations"]}
    upcoming = next((run for run in plan["runs"]
                     if run["run_id"] not in runs and run["combination"] not in closed), None)
    following = replacement or upcoming
    if stops:
        status = "stopped"
    elif blocks:
        status = "blocked"
    elif open_runs:
        status = "run_open"
    elif following is not None:
        status = "ready"
    elif closed:
        status = "needs_new_series"
    else:
        status = "complete"
    signals = [signal for run in done if (signal := _unfavourable(run))]
    accepting = plan.get("mode") == ACCEPTANCE          # a trial never counts
    complete = accepting and status == "complete" and not signals and all(
        n == plan["parameters"]["valid_runs_per_combination"] for n in counted.values())
    return {
        "series_id": plan["series_id"], "mode": plan.get("mode"),
        "counts_for_acceptance": accepting, "status": status,
        "next": following if status == "ready" else None,
        "stops": stops, "blocks": blocks, "closed": list(closed.values()),
        "signals": signals,
        "open_runs": open_runs, "valid_per_combination": counted,
        "numbers": {"planned": len(plan["runs"]), "started": len(runs),
                    "valid": sum(run["valid"] for run in done),
                    "invalid": sum(not run["valid"] for run in done), "open": len(open_runs),
                    "replacements": len(replaced)},
        # For the combinations of this plan only, and never an acceptance.
        "criteria_met": complete, "runs": list(runs.values())}


# --- The directory -----------------------------------------------------------------------------


class Series:
    def __init__(self, directory: Path | str):
        self.directory = Path(directory).resolve()
        self.checkpoint = self._checkpoint_of(self.directory)
        self._lock = None
        try:
            raw = (self.directory / "plan.json").read_bytes()
        except FileNotFoundError:
            if self.checkpoint.exists():
                raise IntegrityLost(
                    f"the plan or the directory of {self.directory.name} is gone; its "
                    f"checkpoint is still there: {self.checkpoint.name}") from None
            raise SeriesError("no plan: a series needs one before its first run") from None
        events = self._events()
        if not events or events[0]["event"] != "plan" or events[0]["plan_sha256"] != _digest(raw):
            raise IntegrityLost("the plan is not the one the journal began with")
        self.plan = json.loads(raw)
        try:
            check_plan(self.plan)
        except SeriesError as exc:
            raise IntegrityLost(f"the plan is no plan of this protocol: {exc}") from None
        if (events[0].get("mode"), self.directory.name) != (
                self.plan["mode"], self.plan["series_id"]):
            raise IntegrityLost("plan, journal and directory name different series")

    @staticmethod
    def _checkpoint_of(directory: Path) -> Path:
        return directory.parent / f"{directory.name}.checkpoint.jsonl"

    @classmethod
    def create(cls, directory: Path | str, *, configuration: dict, checksums: dict,
               git: dict, follows: tuple[Path | str, str] | None = None,
               mode: str = ACCEPTANCE) -> Series:
        """Fix the plan. ``follows``: a new, complete series for one
        combination that was closed in another series."""
        directory = outside_archives(directory)
        parameters = _parameters(mode)
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", directory.name):
            raise SeriesError("the directory name is the series id: a-z, 0-9 and -")
        if directory.name.startswith(TRIAL_PREFIX) != (mode == TRIAL):
            raise SeriesError(
                f"the name of a trial, and of nothing else, begins with {TRIAL_PREFIX}")
        if mode == TRIAL and follows is not None:
            raise SeriesError("a trial follows no series")
        if cls._checkpoint_of(directory).exists():
            raise IntegrityLost(f"there was a series {directory.name}: its checkpoint exists, "
                                "and a series is never made again")
        combinations, link = list(COMBINATIONS), None
        if follows is not None:
            earlier, combination = cls(follows[0]), follows[1]
            if earlier.plan["mode"] != ACCEPTANCE:
                raise SeriesError("a trial never counts: no series follows it")
            state = earlier.state()
            if combination not in [entry["combination"] for entry in state["closed"]]:
                raise SeriesError(f"{combination} was not closed in {state['series_id']}")
            combinations = [combination]
            link = {"series_id": state["series_id"], "combination": combination,
                    "journal_head": state["journal_head"], "signals": state["signals"]}
        # Every series beside this one stays visible in its plan, also one
        # that lost its integrity or its directory.
        beside = {path.parent for path in directory.parent.glob("*/plan.json")} | {
            path.with_name(path.name.removesuffix(".checkpoint.jsonl"))
            for path in directory.parent.glob("*.checkpoint.jsonl")}
        others = []
        for path in sorted(beside - {directory}):
            try:
                state = cls(path).state()
                others.append({key: state[key] for key in (
                    "series_id", "mode", "status", "journal_head", "signals")})
            except IntegrityLost as exc:
                others.append({"series_id": path.name, "mode": None, "status": "integrity_lost",
                               "journal_head": None, "signals": None,
                               "reason": str(exc)})
        plan = {
            "series_id": directory.name, "mode": mode,
            "counts_for_acceptance": mode == ACCEPTANCE,
            "created_utc": _now(), "combinations": combinations, "parameters": parameters,
            "configuration": configuration, "file_sha256": checksums, "git": git,
            "follows": link, "other_series": others,
            "runs": _runs(directory.name, combinations,
                          parameters["valid_runs_per_combination"])}
        check_plan(plan)
        raw = json.dumps(plan, indent=1, sort_keys=True, allow_nan=False).encode()
        directory.mkdir(parents=True, exist_ok=True)
        if any(directory.iterdir()):
            raise SeriesError("the directory of a new series must be empty")
        (directory / "runs").mkdir()
        _create(directory / "plan.json", raw)
        line = cls._line([], "plan", plan_sha256=_digest(raw), mode=mode)
        _create(directory / "journal.jsonl", line)
        _create(cls._checkpoint_of(directory), _checkpoint(directory.name, json.loads(line)))
        return cls(directory)

    # The journal ----------------------------------------------------------------------------

    @staticmethod
    def _line(events: list[dict], name: str, **values) -> bytes:
        body = {"n": len(events) + 1, "at": _now(), "event": name,
                "previous": events[-1]["sha256"] if events else None, **values}
        return _canonical({**body, "sha256": _digest(_canonical(body))}) + b"\n"

    def _events(self) -> list[dict]:
        try:
            raw = (self.directory / "journal.jsonl").read_bytes()
        except FileNotFoundError:
            raise IntegrityLost("the journal is missing") from None
        if not raw.endswith(b"\n"):
            raise IntegrityLost("the journal is damaged: its last line is not complete")
        lines = raw.splitlines()
        events, previous = [], None
        for n, line in enumerate(lines, start=1):
            try:
                item = json.loads(line)
                body = {key: value for key, value in item.items() if key != "sha256"}
                intact = (item["n"] == n and item["previous"] == previous
                          and item["sha256"] == _digest(_canonical(body)))
            except (ValueError, KeyError, TypeError):
                intact = False
            if not intact:
                raise IntegrityLost(f"the journal is damaged or was changed at line {n}")
            previous = item["sha256"]
            events.append(item)
        self._compare(events)
        return events

    def _compare(self, events: list[dict]) -> None:
        """The journal against the checkpoint outside the directory."""
        try:
            held = self.checkpoint.read_bytes().splitlines(keepends=True)
        except FileNotFoundError:
            raise IntegrityLost("the checkpoint is missing; it is not made again "
                                "from the directory") from None
        for n, (line, event) in enumerate(zip(held, events), start=1):
            if line != _checkpoint(self.directory.name, event):
                raise IntegrityLost(f"journal and checkpoint differ at line {n}")
        if len(held) > len(events):
            raise IntegrityLost(f"the journal lost its last lines: the checkpoint knows "
                                f"{len(held)}, the journal has {len(events)}")
        if len(held) < len(events):
            raise IntegrityLost(f"the checkpoint is behind: it knows {len(held)} lines, the "
                                f"journal has {len(events)}")

    def _append(self, name: str, **values) -> None:
        line = self._line(self._events(), name, **values)
        _add_line(self.directory / "journal.jsonl", line)
        _add_line(self.checkpoint, _checkpoint(self.directory.name, json.loads(line)))

    def state(self) -> dict:
        """The state, after a check of everything it rests on."""
        events = self._events()
        state = evaluate(self.plan, events)
        known = {}
        for item in events:
            if item["event"] == "result":
                known[f"{item['run_id']}.json"] = item["result"]["file_sha256"]
                known[f"{item['run_id']}.raw.jsonl"] = item["result"]["raw_data"]["sha256"]
        known = {name: checksum for name, checksum in known.items() if checksum}
        open_files = {f"{run_id}{suffix}" for run_id in state["open_runs"]
                      for suffix in (".json", ".raw.jsonl")}
        try:
            present = {path.name: path for path in (self.directory / "runs").iterdir()}
        except FileNotFoundError:
            raise IntegrityLost("the directory runs is missing") from None
        for name, checksum in known.items():
            if name not in present:
                raise IntegrityLost(f"runs/{name} is missing")
            if _digest(present[name].read_bytes()) != checksum:
                raise IntegrityLost(f"runs/{name} was changed")
        if unknown := sorted(set(present) - set(known) - open_files):
            raise IntegrityLost(f"not in the journal: {unknown}")
        return {**state, "journal_head": events[-1]["sha256"]}

    def verify(self) -> None:
        """Raise ``IntegrityLost`` unless checkpoint, journal, plan and run
        files agree, and no file is there that the journal does not know."""
        self.state()

    # Runs --------------------------------------------------------------------------------------

    def _hold(self) -> None:
        """One process at a time; the system frees the lock when it ends."""
        if self._lock is None:
            if not self.directory.is_dir():
                raise IntegrityLost("the directory of the series is gone")
            handle = open(self.directory / ".lock", "w")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                handle.close()
                raise SeriesError("another process is using this series") from None
            self._lock = handle

    def release(self) -> None:
        if self._lock is not None:
            self._lock.close()
            self._lock = None

    def require(self, mode: str) -> None:
        """Refuse a series of another mode; nothing is written."""
        if self.plan["mode"] != mode:
            raise SeriesError(f"{self.plan['series_id']} is a series of mode "
                              f"{self.plan['mode']}, not {mode}")

    def start(self, configuration: dict, checksums: dict, *,
              mode: str = ACCEPTANCE) -> dict | None:
        """Record the start of the next run and return it; ``None`` when the
        series may not go on (see ``state``). A run that was started before
        and never finished is first recorded as interrupted."""
        self.require(mode)
        self._hold()
        self.verify()
        if _canonical(configuration) != _canonical(self.plan["configuration"]):
            raise SeriesError("the configuration is not the one of the plan")
        if checksums != self.plan["file_sha256"]:
            raise SeriesError("the code is not the one of the plan")
        for run_id in self.state()["open_runs"]:
            self._interrupted(run_id)
        run = self.state()["next"]
        if run is not None:
            self._append("start", run_id=run["run_id"], run=run)
        return run

    def raw_data(self, run_id: str) -> RawData:
        """The new raw file of the open run, written during the run."""
        if self.state()["open_runs"] != [run_id]:
            raise SeriesError(f"{run_id} is not the open run")
        try:
            raw = RawData(self._raw_path(run_id), series_id=self.plan["series_id"],
                          run_id=run_id, mode=self.plan["mode"])
        except FileExistsError:
            raise SeriesError(f"{run_id} has raw data, which is never overwritten") from None
        _sync_directory(self.directory / "runs")
        return raw

    def _raw_path(self, run_id: str) -> Path:
        return self.directory / "runs" / f"{run_id}.raw.jsonl"

    def _interrupted(self, run_id: str) -> None:
        """What the ended process stored is registered as it is."""
        path = self.directory / "runs" / f"{run_id}.json"
        self._append("result", run_id=run_id, result={
            "valid": False, "faults": [fault("interrupted", "started, never finished")],
            "outcome": None, "unexpected": None, "control_shown": None, "signal": "unknown",
            "monotonic": None, "largest_gap": None, "slow_commits": None,
            "raw_data": raw_state(self._raw_path(run_id)),
            "file_sha256": _digest(path.read_bytes()) if path.exists() else None})

    def finish(self, run_id: str, record: dict) -> dict:
        """Store the result of the open run and return the new state.
        ``record``: ``faults``, ``judgement`` (``judge``, or None),
        ``monotonic`` (``monotonic_check``, or None), ``result`` (``analyse``,
        or None) and whatever raw data there is. The raw file must be closed.
        A run counts only if that says that the measuring phase ended."""
        self._hold()
        if self.state()["open_runs"] != [run_id]:
            raise SeriesError(f"{run_id} is not the open run")
        run = next(item["run"] for item in self._events()
                   if item["event"] == "start" and item["run_id"] == run_id)
        faults = list(record.get("faults") or [])
        judgement = record.get("judgement") or {}
        if judgement.get("outcome") not in OUTCOMES or judgement.get("unexpected") not in OUTCOMES:
            judgement = {}
            if not faults:
                faults.append(fault("analysis_failed", "no outcome"))
        if (record.get("scenario"), record.get("level")) != (run["scenario"], run["level"]):
            faults.append(fault("analysis_failed", "not the combination of the plan"))
        for item in faults:
            if item.get("code") not in FAULTS:
                item.update(code="analysis_failed", detail=f"unknown fault {item.get('code')}")
        stored = raw_state(self._raw_path(run_id))
        if not faults and stored["state"] != RAW_COMPLETE:
            faults.append(fault("raw_data_not_stored", stored["state"]))
        valid = not faults
        monotonic = record.get("monotonic") or {}
        monotonic = monotonic.get("unexpected") if monotonic.get("reliable") is True else None
        monotonic = monotonic if monotonic in OUTCOMES else None
        largest = (record.get("result") or {}).get("largest")
        summary = {
            "valid": valid, "faults": faults, "outcome": judgement.get("outcome"),
            "unexpected": judgement.get("unexpected"),
            "control_shown": judgement.get("control_shown"),
            "signal": _signal(valid, faults, judgement.get("unexpected"), monotonic),
            "monotonic": monotonic, "raw_data": stored,
            "largest_gap": largest and {"lower_s": largest["lower_s"],
                                        "upper_s": largest["conservative_s"]},
            "slow_commits": record.get("slow_commits")}
        raw = json.dumps({**record, "series_id": self.plan["series_id"],
                          "mode": self.plan["mode"], "planned": run,
                          "registered": summary},
                         separators=(",", ":"), default=str).encode()
        _create(self.directory / "runs" / f"{run_id}.json", raw)
        self._append("result", run_id=run_id, result={**summary, "file_sha256": _digest(raw)})
        return self.state()

    def assess(self, run_id: str, finding: str, assessor: str, explanation: str) -> dict:
        """Record the separate assessment of a run that blocks the series.
        The run stays invalid and its data stays as it is."""
        self._hold()
        self.verify()
        if finding not in FINDINGS:
            raise SeriesError(f"finding: one of {FINDINGS}")
        if not assessor.strip() or not explanation.strip():
            raise SeriesError("an assessment needs an assessor and an explanation")
        if run_id not in [entry["run_id"] for entry in self.state()["blocks"]]:
            raise SeriesError(f"{run_id} does not block the series")
        self._append("assessment", run_id=run_id, assessment={
            "finding": finding, "assessor": assessor, "explanation": explanation})
        return self.state()

    # Archive -----------------------------------------------------------------------------------

    def summary(self) -> dict:
        """The state, and per combination the largest gap with and without
        the technically invalid runs."""
        state = self.state()
        if state["numbers"]["started"] != sum(
                state["numbers"][key] for key in ("valid", "invalid", "open")):
            raise SeriesError("the numbers of runs do not add up")

        def spread(runs: list[dict], bound: str) -> dict | None:
            values = [run["largest_gap"][bound] for run in runs if run.get("largest_gap")]
            return values and {"n": len(values), "min": min(values),
                               "median": statistics.median(values), "max": max(values)} or None

        table = {}
        for combination in self.plan["combinations"]:
            runs = [r for r in state["runs"] if r["combination"] == combination and r["finished"]]
            valid = [run for run in runs if run["valid"]]
            table[combination] = {
                name: {bound: spread(chosen, bound) for bound in ("lower_s", "upper_s")}
                for name, chosen in (("valid_runs", valid), ("all_runs", runs))}
        return {**state, "largest_gap_per_combination": table, "follows": self.plan["follows"],
                "other_series": self.plan["other_series"],
                "note": "criteria_met is no acceptance; the owner decides"
                if state["counts_for_acceptance"] else
                "a trial: no acceptance evidence, and criteria_met is never true"}

    def write_summary(self) -> None:
        summary = json.dumps(self.summary(), indent=1, default=str)
        (self.directory / "SUMMARY.json").write_text(summary + "\n", encoding="utf-8")
        files = sorted(path for path in self.directory.rglob("*") if path.is_file()
                       and path.name not in ("MANIFEST.sha256", ".lock"))
        (self.directory / "MANIFEST.sha256").write_text("".join(
            f"{_digest(path.read_bytes())}  {path.relative_to(self.directory)}\n"
            for path in files), encoding="utf-8")


def main(arguments: list[str]) -> None:
    from test_wp6b4_pg_g11_pilot import checksums, configuration, git_state

    match arguments:
        case ["plan", directory]:
            series = Series.create(directory, configuration=configuration(),
                                   checksums=checksums(), git=git_state())
        case ["trial", directory]:
            series = Series.create(directory, configuration=configuration(),
                                   checksums=checksums(), git=git_state(), mode=TRIAL)
        case ["plan", directory, "--follows", earlier, combination]:
            series = Series.create(directory, configuration=configuration(),
                                   checksums=checksums(), git=git_state(),
                                   follows=(earlier, combination))
        case ["status", directory]:
            series = Series(directory)
        case ["assess", directory, run_id, finding, assessor, explanation]:
            series = Series(directory)
            series.assess(run_id, finding, assessor, explanation)
        case ["summary", directory]:
            series = Series(directory)
            series.write_summary()
        case _:
            raise SystemExit(__doc__)
    state = series.state()                      # with ``journal_head``, to note elsewhere
    print(json.dumps({key: state[key] for key in state if key != "runs"}, indent=1))


if __name__ == "__main__":
    import sys

    try:
        main(sys.argv[1:])
    except IntegrityLost as lost:
        print(json.dumps({"status": "integrity_lost", "reason": str(lost)}, indent=1))
        raise SystemExit(2) from None
