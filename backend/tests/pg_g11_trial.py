"""PG-G11 (WP6b.4): what a trial of the measurement needs beside the register
(``pg_g11_series``, mode ``trial``). Test code only.

Nothing here opens a database connection, starts a run or interrupts one.
``database_facts`` reads from a connection that its caller already has; only
``test_the_environment_of_a_trial`` (opt-in) calls it. The archives of the
pilots are never written to (``outside_archives``); reading them, as
``check_manifest`` does, changes nothing.

* ``compare_writer``: heartbeat transactions in alternating blocks with and
  without the writer of the raw data;
* ``environment``: judges the facts of a machine and a database;
* ``changes``: compares checksums or settings by name;
* ``note_interruption`` and ``check_interruptions``: what was interrupted on
  purpose, against what the register says about it;
* ``compare_raw`` and ``compare_directories``: files against each other;
* ``check_manifest`` and ``write_manifest``.

A check has the state ``ok``, ``deviates`` or ``missing``. ``missing`` is
never read as good, and a value of zero is not missing.

Use, from ``backend/`` with ``PYTHONPATH=.``; none of these uses a database,
and the exit status is 2 unless everything is ``ok``:

    python tests/pg_g11_trial.py new DIRECTORY
    python tests/pg_g11_trial.py environment FACTS_FILE
    python tests/pg_g11_trial.py code SERIES_DIRECTORY
    python tests/pg_g11_trial.py raw SERIES_DIRECTORY
    python tests/pg_g11_trial.py interruptions SERIES_DIRECTORY NOTES_FILE
    python tests/pg_g11_trial.py directories ORIGINAL COPY
    python tests/pg_g11_trial.py manifest DIRECTORY
    python tests/pg_g11_trial.py write-manifest DIRECTORY
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import re
import shutil
import statistics
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from sqlalchemy import text

from pg_g11_support import (
    RAW_COMPLETE, SAMPLE_FIELDS, RawData, outside_archives, raw_state, suspend_clock)

OK, DEVIATES, ABSENT = "ok", "deviates", "missing"


def _check(state: str, detail="") -> dict:
    return {"state": state, "detail": detail}


def overall(checks: dict[str, dict]) -> str:
    """``ok`` only if there is a check and every one is ``ok``."""
    states = {check["state"] for check in checks.values()}
    return DEVIATES if DEVIATES in states else OK if states == {OK} else ABSENT


# --- The writer of the raw data, on and off ---------------------------------------------------

# On, off, off, on: a slow change of the machine reaches both kinds alike.
WRITER_BLOCKS = tuple(n % 4 in (0, 3) for n in range(20))
COUNTED, WARM_UP = 30, 5                # per block; the first ones rebuild caches
# For diagnosis only, no criterion of PG-G11 (the values of the trigger test).
REFERENCE_MEDIAN, REFERENCE_P95 = 0.005, 0.020


class RawSwitch:
    """Stands between the harness and the raw data: passes everything on to
    ``raw``, or drops it. The harness does the same work in both cases."""

    def __init__(self):
        self.raw: RawData | None = None
        self.passed = 0

    def put(self, stream: str, value) -> None:
        if self.raw is not None:
            self.passed += 1
            self.raw.put(stream, value)


def compare_writer(transaction: Callable[[], None], switch: RawSwitch, directory: Path,
                   clock: Callable[[], float] = time.monotonic) -> dict:
    """300 transactions with and 300 without the writer. Every block with the
    writer has a file of its own, closed before the next block begins, so no
    write of one block falls into another. The transactions follow each other
    without a pause, which is far more for the writer than a real run."""
    outside_archives(directory)
    blocks = []
    for number, on in enumerate(WRITER_BLOCKS):
        times: list[float] = []
        block = {"block": number, "writer": on, "times_s": times, "passed": None,
                 "statistics": None, "raw_data": None}
        raw = RawData(directory / f"block-{number:02d}.raw.jsonl", block=number) if on else None
        switch.raw, switch.passed = raw, 0
        try:
            for n in range(WARM_UP + COUNTED):
                begun = clock()
                transaction()
                took = clock() - begun
                if n >= WARM_UP:
                    times.append(took)
            if raw is not None:
                raw.measured()
        finally:
            switch.raw = None
            if raw is not None:
                raw.close()
        if raw is not None:
            block.update(passed=switch.passed, statistics=raw.statistics(),
                         raw_data=raw_state(directory / f"block-{number:02d}.raw.jsonl"))
        blocks.append(block)
    return writer_result(blocks)


def _number(value) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _spread(values: list[float]) -> dict:
    ordered = sorted(values)
    return {"n": len(ordered), "median_s": statistics.median(ordered),
            "p95_s": ordered[int(0.95 * len(ordered))], "max_s": ordered[-1]}


def writer_result(blocks: list[dict]) -> dict:
    """The comparison, computed again from the blocks alone. With any problem
    it is not usable and has no figures, instead of figures of a part."""
    problems = []
    if [(b["block"], b["writer"]) for b in blocks] != list(enumerate(WRITER_BLOCKS)):
        problems.append("not the planned blocks in their order")
    for b in blocks:
        name = f"block {b['block']}"
        if len(b["times_s"]) != COUNTED or not all(_number(t) and t >= 0 for t in b["times_s"]):
            problems.append(f"{name}: not {COUNTED} durations")
        if not b["writer"]:
            if b["statistics"] is not None or b["raw_data"] is not None:
                problems.append(f"{name}: raw data in a block without the writer")
            continue
        counted, stored = b["statistics"], b["raw_data"]
        if counted is None or stored is None:
            problems.append(f"{name}: the writer was not measured")
        elif not b["passed"]:
            problems.append(f"{name}: the writer had nothing to do")
        elif counted["failed_writes"] or counted["items_not_stored"] or (
                stored["state"] != RAW_COMPLETE or sum(stored["items"].values()) != b["passed"]):
            problems.append(f"{name}: the raw data is not complete")
    result = {"usable": not problems, "problems": problems, "blocks": blocks,
              "order": list(WRITER_BLOCKS), "counted": COUNTED, "warm_up": WARM_UP,
              "references": {"extra_median_s": REFERENCE_MEDIAN, "extra_p95_s": REFERENCE_P95,
                             "use": "diagnosis only, no criterion"},
              "with_writer": None, "without_writer": None, "extra_median_s": None,
              "extra_p95_s": None, "above_reference": None}
    if problems:
        return result
    on, off = (_spread([t for b in blocks if b["writer"] is kind for t in b["times_s"]])
               for kind in (True, False))
    median, p95 = on["median_s"] - off["median_s"], on["p95_s"] - off["p95_s"]
    return {**result, "with_writer": on, "without_writer": off, "extra_median_s": median,
            "extra_p95_s": p95, "above_reference": {
                "extra_median_s": median > REFERENCE_MEDIAN, "extra_p95_s": p95 > REFERENCE_P95}}


# --- The environment ----------------------------------------------------------------------------

REQUIREMENTS = tuple(Path(__file__).resolve().parents[1] / name
                     for name in ("requirements.txt", "requirements-dev.txt"))


def pinned() -> dict[str, str]:
    found = {}
    for path in REQUIREMENTS:
        for line in path.read_text(encoding="utf-8").splitlines():
            if match := re.fullmatch(r"([A-Za-z0-9_.-]+)==(\S+)", line.strip()):
                found[match[1]] = match[2]
    return found


def local_facts() -> dict:
    """The interpreter and the machine; no name of the machine or the user."""
    installed = {}
    for name in pinned():
        try:
            installed[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed[name] = None
    return {"at": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
            "optimize": sys.flags.optimize, "packages": installed,
            "openssl": shutil.which("openssl") is not None, "cpus": os.cpu_count(),
            "load_average": list(os.getloadavg()), "suspended_s": suspend_clock(),
            "wall_minus_monotonic_s": time.time() - time.monotonic()}


_SETTINGS = ("server_version_num", "fsync", "synchronous_commit", "full_page_writes",
             "wal_sync_method", "TimeZone")
_FACTS_SQL = (
    "SELECT current_database() LIKE '%\\_test' AS test_database, "
    "current_schema() LIKE 'ingestion\\_test\\_%' AS disposable_schema, "
    "pg_has_role(current_user, 'pg_read_all_stats', 'USAGE') AS may_see_all_sessions, "
    "(SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
    "AND backend_type = 'client backend' AND pid <> pg_backend_pid()) AS other_sessions, "
    "(SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
    "AND backend_type IS NULL) AS hidden_sessions, "
    "(SELECT count(*) FROM pg_namespace WHERE nspname LIKE 'ingestion\\_test\\_%') "
    "AS test_schemas")


def database_facts(connection, looks: int = 50) -> dict:
    """Read only, on the connection of the caller. No name, address or user
    is kept. The clock: the look with the shortest round trip."""
    settings = dict(connection.execute(
        text("SELECT name, setting FROM pg_settings WHERE name = ANY(:names)"),
        {"names": list(_SETTINGS)}).tuples().all())
    row = dict(connection.execute(text(_FACTS_SQL)).mappings().one())
    seen = []
    for _ in range(looks):
        w0, m0 = time.time(), time.monotonic()
        clock = connection.scalar(text("SELECT extract(epoch FROM clock_timestamp())::float8"))
        m1 = time.monotonic()
        seen.append((m1 - m0, clock - (w0 + (m1 - m0) / 2), clock - (m0 + m1) / 2))
    trip, wall, monotonic = min(seen) if seen else (None, None, None)
    return {"settings": {name: settings.get(name) for name in _SETTINGS}, **row,
            "clock": {"looks": len(seen), "round_trip_s": trip,
                      "database_minus_wall_s": wall, "database_minus_monotonic_s": monotonic}}


def environment(facts: dict) -> dict:
    """The checks of stored facts. ``deviates`` names something to look at
    before a trial; it is no criterion of PG-G11. Values without a requirement
    (load, sync method, clock difference) only have to be known."""
    local, database = facts.get("local") or {}, facts.get("database") or {}
    settings, clock = database.get("settings") or {}, database.get("clock") or {}

    def equal(value, wanted) -> dict:
        if value is None:
            return _check(ABSENT)
        return _check(OK if value == wanted else DEVIATES, value)

    def number(value) -> dict:
        return _check(OK, value) if _number(value) else _check(ABSENT)

    packages, wanted = local.get("packages"), pinned()
    version = str(settings.get("server_version_num") or "")
    checks = {
        "asserts_are_on": equal(local.get("optimize"), 0),
        "openssl": equal(local.get("openssl"), True),
        "packages": _check(ABSENT) if not packages else _check(
            OK if packages == wanted else DEVIATES,
            sorted(n for n in {*packages, *wanted} if packages.get(n) != wanted.get(n))),
        "load_average": number((local.get("load_average") or [None])[0]),
        "suspended_s": number(local.get("suspended_s")),
        "postgresql_16": _check(ABSENT) if not version.isdigit() else _check(
            OK if 160000 <= int(version) < 170000 else DEVIATES, version),
        "test_database": equal(database.get("test_database"), True),
        "disposable_schema": equal(database.get("disposable_schema"), True),
        # Without the right to see them, zero other sessions says nothing.
        "all_sessions_visible": equal(database.get("hidden_sessions"), 0)
        if database.get("may_see_all_sessions") is not True else _check(OK, "by role"),
        "fsync": equal(settings.get("fsync"), "on"),
        "synchronous_commit": equal(settings.get("synchronous_commit"), "on"),
        **{f"known_{name}": _check(OK if settings.get(name) else ABSENT, settings.get(name))
           for name in ("full_page_writes", "wal_sync_method", "TimeZone")},
        **{name: number(clock.get(name)) for name in (
            "round_trip_s", "database_minus_wall_s", "database_minus_monotonic_s")}}
    # Not judged here: the test process has sessions of its own.
    checks["other_sessions_known"] = number(database.get("other_sessions"))
    return {"state": overall(checks), "checks": checks}


def changes(expected: dict | None, actual: dict | None) -> dict:
    """Two sets of checksums or settings, by name."""
    if not expected or not actual:
        return _check(ABSENT, "nothing to compare")
    found = {"added": sorted(set(actual) - set(expected)),
             "removed": sorted(set(expected) - set(actual)),
             "changed": sorted(n for n in set(expected) & set(actual)
                               if expected[n] != actual[n])}
    return _check(DEVIATES if any(found.values()) else OK, found)


# --- Interruptions --------------------------------------------------------------------------------

INTERRUPTIONS = ("ctrl_c", "kill", "importer_connection", "observer_connection")


def note_interruption(path: Path | str, series_id: str, run_id: str, kind: str,
                      detail: str = "") -> dict:
    """Add one line about an interruption that somebody made on purpose. To
    be kept outside the directory of the series."""
    if kind not in INTERRUPTIONS:
        raise ValueError(f"kind: one of {INTERRUPTIONS}")
    path = outside_archives(path)
    if (path.parent / "plan.json").exists():
        raise ValueError("not in the directory of a series")
    note = {"at": datetime.now(timezone.utc).isoformat(), "monotonic": time.monotonic(),
            "series_id": series_id, "run_id": run_id, "kind": kind, "detail": detail}
    with open(path, "ab") as file:
        file.write(json.dumps(note).encode() + b"\n")
        file.flush()
        os.fsync(file.fileno())
    return note


def check_interruptions(state: dict, notes: list[dict]) -> dict:
    """The notes against the register. A disturbed run must be there and be
    invalid; one that counts is the worst that a trial can find. The other
    way round, an invalid or open run needs a note."""
    runs = {run["run_id"]: run for run in state["runs"]}
    noted = {n["run_id"]: n["kind"] for n in notes if n["series_id"] == state["series_id"]}
    checks = {}
    for run_id, kind in noted.items():
        run = runs.get(run_id)
        if run is None:
            checks[run_id] = _check(ABSENT, f"{kind}: not in the register")
        elif not run["finished"]:
            checks[run_id] = _check(ABSENT, f"{kind}: still open; the next start registers it")
        else:
            checks[run_id] = _check(DEVIATES if run["valid"] else OK, {
                "kind": kind, "valid": run["valid"], "signal": run["signal"],
                "faults": [f["code"] for f in run["faults"]],
                "raw_data": run["raw_data"]["state"]})
    for run_id, run in runs.items():
        if run_id not in noted and not (run["finished"] and run["valid"]):
            checks[run_id] = _check(DEVIATES, "invalid or open, and no interruption was noted")
    return {"state": overall(checks), "checks": checks}


# --- Files --------------------------------------------------------------------------------------


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def new_directory(path: Path | str) -> Path:
    """A new directory for the output of a trial, never one that exists."""
    path = outside_archives(path)
    path.mkdir(parents=True, exist_ok=False)
    return path


def compare_raw(raw_path: Path | str, record_path: Path | str) -> dict:
    """The raw data that was written during a run against the record that was
    written after it: number, order and value of every item. A transaction is
    compared when it ended; one that never ended only by its begin."""
    raw_path, record_path = Path(raw_path), Path(record_path)
    stored = raw_state(raw_path)
    if stored["sha256"] is None or not record_path.exists():
        return {"state": ABSENT, "checks": {"files": _check(ABSENT, "a file is missing")}}
    checks = {"raw_file": _check(OK if stored["state"] == RAW_COMPLETE else DEVIATES,
                                 stored["state"])}
    if stored["damaged"]:
        return {"state": DEVIATES, "checks": checks}
    streams: dict[str, list] = {}
    for line in raw_path.read_bytes().splitlines():
        entry = json.loads(line)
        streams.setdefault(entry["stream"], []).append(entry["value"])
    try:
        record = json.loads(record_path.read_bytes())
    except ValueError:
        return {"state": DEVIATES, "checks": {**checks, "record": _check(DEVIATES, "damaged")}}

    def same(name: str, left: list, right) -> None:
        if right is None:
            checks[name] = _check(ABSENT if left else OK, "not in the record")
            return
        first = next((n for n, (a, b) in enumerate(zip(left, right)) if a != b),
                     None if len(left) == len(right) else min(len(left), len(right)))
        checks[name] = _check(OK if first is None else DEVIATES, {
            "raw": len(left), "record": len(right), "first_difference": first})

    transactions = record.get("transactions")
    begun = [(t["session"], t["begin"]) for t in streams.get("transaction_begun", [])]
    ended = sorted(streams.get("transaction_ended", []), key=lambda t: t["begin"])
    same("transactions_begun", begun, transactions and [
        (t["session"], t["begin"]) for t in transactions])
    same("transactions_ended", ended, transactions and [
        t for t in transactions if t["end"] is not None])
    for stream, key in (("sample", "samples"), ("delay", "delays"), ("event", "events"),
                        ("block", "blocks"), ("commit_log", "commit_log")):
        same(key, streams.get(stream, []), record.get(key))
    same("suspended_s", streams.get("suspended_s", []),
         [record["suspended_s"]] if "suspended_s" in record else None)
    if record.get("samples") and record.get("sample_fields") != list(SAMPLE_FIELDS):
        checks["sample_fields"] = _check(DEVIATES, record.get("sample_fields"))
    return {"state": overall(checks), "checks": checks}


def _tree(directory: Path) -> dict[str, str]:
    """Every file with its checksum; a link is named, never followed."""
    return {path.relative_to(directory).as_posix():
            f"link:{os.readlink(path)}" if path.is_symlink() else _checksum(path)
            for path in sorted(directory.rglob("*")) if path.is_symlink() or path.is_file()}


def compare_directories(original: Path | str, copy: Path | str) -> dict:
    original, copy = Path(original), Path(copy)
    if not original.is_dir() or not copy.is_dir():
        return _check(ABSENT, "a directory is missing")
    return changes(_tree(original), _tree(copy))


def copy_series(directory: Path | str, parent: Path | str) -> Path:
    """A series with its checkpoint in another, new directory, to damage
    there. The original is only read."""
    directory, parent = Path(directory).resolve(), outside_archives(parent)
    if parent == directory.parent or parent.is_relative_to(directory):
        raise ValueError("a copy belongs in another directory")
    checkpoint = directory.parent / f"{directory.name}.checkpoint.jsonl"
    new_directory(parent)
    shutil.copytree(directory, parent / directory.name)
    shutil.copy2(checkpoint, parent / checkpoint.name)
    return parent / directory.name


MANIFEST = "MANIFEST.sha256"


def check_manifest(directory: Path | str) -> dict:
    """The files of a directory against its manifest; only reads. A file that
    the manifest does not name is reported (``not_listed``) and no deviation:
    the oldest archive has some."""
    directory = Path(directory).resolve()
    try:
        lines = (directory / MANIFEST).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return _check(ABSENT, "no manifest")
    found = {"intact": 0, "absent": [], "changed": [], "unusable_lines": [], "not_listed": []}
    listed = set()
    for n, line in enumerate(lines, start=1):
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
        path = (directory / match[2]).resolve() if match else None
        if path is None or not path.is_relative_to(directory) or path in listed:
            found["unusable_lines"].append(n)       # also a name outside, or named twice
            continue
        listed.add(path)
        name = path.relative_to(directory).as_posix()
        if not path.is_file():
            found["absent"].append(name)
        elif _checksum(path) != match[1]:
            found["changed"].append(name)
        else:
            found["intact"] += 1
    found["not_listed"] = sorted(
        path.relative_to(directory).as_posix() for path in directory.rglob("*")
        if path.is_file() and path.resolve() not in listed and path.name not in (
            MANIFEST, ".lock"))
    if not listed and not found["unusable_lines"]:
        return _check(ABSENT, "an empty manifest")
    return _check(DEVIATES if found["absent"] or found["changed"] or found["unusable_lines"]
                  else OK, found)


def write_manifest(directory: Path | str) -> Path:
    """The manifest of a finished trial; never replaces one."""
    directory = outside_archives(directory)
    lines = [f"{checksum}  {name}\n" for name, checksum in _tree(directory).items()
             if Path(name).name != ".lock" and not checksum.startswith("link:")]
    with open(directory / MANIFEST, "x", encoding="utf-8") as file:
        file.writelines(lines)
    return directory / MANIFEST


# --- The command line ---------------------------------------------------------------------------


def main(arguments: list[str]) -> int:
    from pg_g11_series import Series

    match arguments:
        case ["new", directory]:
            result = _check(OK, str(new_directory(directory)))
        case ["environment", path]:
            result = environment(json.loads(Path(path).read_bytes()))
        case ["code", directory]:
            from test_wp6b4_pg_g11_pilot import checksums, configuration

            plan = Series(directory).plan
            checks = {"code": changes(plan["file_sha256"], checksums()),
                      "configuration": changes(plan["configuration"], configuration())}
            result = {"state": overall(checks), "checks": checks}
        case ["raw", directory]:
            series = Series(directory)
            checks = {run["run_id"]: compare_raw(
                series.directory / "runs" / f"{run['run_id']}.raw.jsonl",
                series.directory / "runs" / f"{run['run_id']}.json")
                for run in series.state()["runs"]}
            result = {"state": overall(checks), "checks": checks}
        case ["interruptions", directory, notes]:
            lines = Path(notes).read_text(encoding="utf-8").splitlines()
            result = check_interruptions(Series(directory).state(), list(map(json.loads, lines)))
        case ["directories", original, copy]:
            result = compare_directories(original, copy)
        case ["manifest", directory]:
            result = check_manifest(directory)
        case ["write-manifest", directory]:
            result = _check(OK, str(write_manifest(directory)))
        case _:
            raise SystemExit(__doc__)
    print(json.dumps(result, indent=1))
    return 0 if result["state"] == OK else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
