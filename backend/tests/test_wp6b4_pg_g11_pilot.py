"""WP6b.4: the measurement of PG-G11 (implementation design 6.11.9.18 (6),
(13)-(15)). Three opt-in tests share one measurement:

* ``test_pg_g11_pilot``, with ``CM_PG_G11_PILOT_OUTPUT`` naming the directory
  of the raw data. A pilot is never acceptance evidence, so an exceedance is
  recorded and does not fail the test; a technically invalid run does.
* ``test_pg_g11_acceptance``, with ``CM_PG_G11_ACCEPTANCE_SERIES`` naming a
  series that already has a plan (``pg_g11_series``). It makes the runs of
  that plan and nothing else, and needs the owner's separate permission.
* ``test_pg_g11_trial``, with ``CM_PG_G11_TRIAL_SERIES`` naming a series of
  mode ``trial``: every combination once, through the same register. It never
  counts for the acceptance, and each of these two refuses the other's plan.

The computation is checked without a database, here and in
``test_wp6b4_pg_g11_protocol.py``.

LL2 is never contacted: a local HTTPS server answers. The database is only
the isolated one of ``TEST_DATABASE_URL``.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import statistics
import subprocess
import time
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
import sqlalchemy
from sqlalchemy import event, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import Pool

from app.config import Settings
from app.ingestion.budget import sqlstate_of
from app.ingestion.sources.launch_library_2 import client as client_module
from app.ingestion.sources.launch_library_2 import importer as importer_module
from app.services.ingestion_service import commit_heartbeat as production_heartbeat
from ingestion_support import pg  # noqa: F401  (fixture)
from ll2_fake import NOW, FakeLL2, launch_id, make_launch
from ll2_https_server import HOST
from pg_g11_support import (
    B_CONSERVATIVE, B_EXACT, BLOCKS, C, D_H, I, I_IDLE, JITTER, L, L_IMP, LEVELS,
    LIMIT_CONSERVATIVE, LIMIT_EXACT, MAX_CLOCK_UNCERTAINTY, MAX_DRIFT, MAX_POLL_UNCERTAINTY,
    PILOT, PILOT_ENV, POLL, R, SAMPLE_FIELDS, SCENARIOS, T, W, W_STMT, CommitLog, Harness,
    Observer, RawData, SessionWatch, analyse, b_bounded, body_timing, check_log, check_run,
    clock_overlap, expected_delays, expected_transactions, fault, judge, monotonic_check,
    outside_archives, slow_commits, suspend_clock)
from pg_g11_series import ACCEPTANCE, COMBINATIONS, MAX_REPLACEMENTS, REPETITIONS, TRIAL, Series
from pg_g11_trial import RawSwitch, compare_writer, database_facts, local_facts
from request_register_support import run_row, scalar, source_and_run
from test_ll2_http_transport import certificate, make, serve  # noqa: F401  (fixtures)
from test_wp6b2_transaction_budget import (  # noqa: F401  (registry: fixture)
    create_ll2_source, ll2_config, registry, small_importer)
from transaction_budget_support import (  # noqa: F401  (no_real_client: autouse fixture)
    budget_engine, no_real_client)

OUTPUT_VARIABLE = "CM_PG_G11_PILOT_OUTPUT"
RUNS_VARIABLE = "CM_PG_G11_PILOT_RUNS"          # which runs, default 1 to 5
SERIES_VARIABLE = "CM_PG_G11_ACCEPTANCE_SERIES"
TRIAL_VARIABLE = "CM_PG_G11_TRIAL_SERIES"
TRIGGER_VARIABLE = "CM_PG_G11_PILOT_TRIGGER"    # 0: control runs without the trigger
opt_in = pytest.mark.skipif(
    not os.environ.get(OUTPUT_VARIABLE),
    reason=f"opt-in PG-G11 pilot: set {OUTPUT_VARIABLE} (6.11.9.18 (6))")
RUNS = tuple(int(n) for n in os.environ.get(RUNS_VARIABLE, "1,2,3,4,5").split(","))
WITH_TRIGGER = os.environ.get(TRIGGER_VARIABLE, "1") != "0"
CASES = [pytest.param(s.key, level, run, id=f"{s.key}-L{level}-{run}")
         for run in RUNS for s in SCENARIOS.values() for level in s.levels]

REPOSITORY = Path(__file__).resolve().parents[2]
# Everything of the project that takes part in a measurement: the tests'
# modules and their data, the requirements, and the whole application
# (``checksums``), because the fixtures import and create all of it. The
# synthetic tests check that no loaded module is left out.
RELEVANT_FILES = (
    "backend/requirements.txt", "backend/requirements-dev.txt",
    *(f"backend/tests/{name}" for name in (
        "auth_support.py", "conftest.py", "fixtures/ll2/api_throttle.json",
        "fixtures/ll2/launch_without_payloads.json", "ingestion_support.py", "ll2_fake.py",
        "ll2_https_server.py", "pg_g11_series.py", "pg_g11_support.py",
        "pg_g11_trial.py", "postgres_test_database.py", "request_register_support.py",
        "test_ll2_http_transport.py", "test_wp6b2_transaction_budget.py",
        "test_wp6b4_pg_g11_pilot.py", "transaction_budget_support.py")))


OWN_BACKENDS: set[int] = set()


@pytest.fixture(scope="session", autouse=True)
def own_backends():
    """Every database session this process opens, from before the first
    engine of a test, so that no other session is taken for an own one."""
    def remember(dbapi_connection, record):
        info = getattr(dbapi_connection, "info", None)
        if hasattr(info, "backend_pid"):
            OWN_BACKENDS.add(info.backend_pid)

    event.listen(Pool, "connect", remember)
    yield
    event.remove(Pool, "connect", remember)


# --- The computation, without a database -----------------------------------------------------


def _sample(at, heartbeat, status="running", offset=1000.0):
    return {"m0": at, "m1": at + 0.002, "status": status, "heartbeat": heartbeat,
            "completed": None if status == "running" else heartbeat + 0.01,
            "statement": at + 0.0005 + offset, "clock": at + 0.001 + offset}


def _beat(value, end, op="before_attempt"):
    return {"session": "importer", "op": op, "begin": end - 0.1, "end": end,
            "outcome": "committed", "heartbeat": value}


def test_limits_and_settings_of_the_pilot() -> None:
    assert (W, W_STMT, I_IDLE, L_IMP, L, T) == (5, 3, 2, 2, 1, 60)
    assert (LIMIT_EXACT, LIMIT_CONSERVATIVE) == (25.5, 26.0)
    assert b_bounded(B_CONSERVATIVE, interval=60) == 66       # without the override of I
    assert W_STMT + I_IDLE <= W and L < L_IMP <= W_STMT and max(C, R) <= D_H
    assert 2 * LIMIT_CONSERVATIVE <= T
    for level in (1, 2):
        assert LEVELS[level].total < W_STMT and LEVELS[level].pause < I_IDLE
        assert not {LEVELS[level].sleep, LEVELS[level].pause, LEVELS[level].total} & {
            W, W_STMT, I_IDLE, L_IMP, L}


def _terminal(value, end):
    return _beat(value, end, "importer")


def test_upper_and_lower_bound_of_a_gap() -> None:
    samples = [_sample(0.1, 1000.0), _sample(5.0, 1000.0), _sample(5.1, 1005.05),
               _sample(6.0, 1005.05, "completed")]
    result = analyse(samples, [_beat(1000.0, 0.05), _beat(1005.05, 5.08),
                               _terminal(1005.05, 5.97)], [])
    gap = result["gaps"][0]
    assert gap["upper_s"] == pytest.approx(5.101) and gap["lower_s"] == pytest.approx(5.0005)
    assert gap["clock_correction_s"] == pytest.approx(0.002)      # both sample widths
    assert gap["kind"] == "database" and gap["limit_s"] == 10
    assert result["gaps"][1]["kind"] == "terminal" and result["heartbeats_missed"] == 0
    segment, last = result["segments"]
    # Commits: a in [1000.0, 1000.05], b in [1005.05, 1005.08], widened by the clocks.
    assert segment["lower_s"] == pytest.approx(4.999) and segment["upper_s"] == pytest.approx(5.081)
    assert segment["evidence"] == "harness only" and last["kind"] == "terminal"


def test_a_merged_gap_gets_no_outcome_of_its_own() -> None:
    samples = [_sample(0.1, 1000.0), _sample(12.0, 1011.8, "completed")]
    beats = [_beat(1000.0, 0.05), _beat(1011.0, 11.0), _beat(1011.8, 11.9),
             _terminal(1011.8, 11.95)]
    log = [{"heartbeat_at": value} for value in (1000.0, 1011.0, 1011.8)]
    result = analyse(samples, beats, [], log)
    gap = result["gaps"][0]
    assert (gap["kind"], gap["missed"], gap["outcome"]) == ("merged", 2, None)
    assert gap["upper_s"] == pytest.approx(12.001)                # the maximum stays valid
    assert result["heartbeats_missed"] == 1
    # The segment above its own limit (2W) is found, although B_bounded is not reached.
    assert [s["outcome"] for s in result["segments"]] == [
        "exceeded", "within_limit", "within_limit"]
    assert [s["evidence"] for s in result["segments"]] == ["registered"] * 2 + ["observed apart"]
    assert result["outcome"] == "within_limit"
    missing = analyse(samples, beats, [], log[:1])
    assert missing["segments"][0]["evidence"] == "not confirmed"


def test_a_clock_step_is_found_and_a_backward_shift_is_added() -> None:
    samples = [_sample(0.0, 1000.0), _sample(1.0, 1000.0), _sample(2.0, 1001.0, offset=999.5),
               _sample(3.0, 1001.0, "completed", offset=999.5)]
    result = analyse(samples, [_beat(1000.0, 0.0), _beat(1001.0, 1.9),
                               _terminal(1001.0, 2.9)], [])
    assert result["clock"]["steps"] == [2]
    assert result["gaps"][0]["clock_correction_s"] == pytest.approx(0.502)


def _row(xid, value, at, status="running", outcome="committed"):
    return {"xid": xid, "heartbeat_at": value, "written_at": at, "status": status,
            "row_xmin": xid, "outcome": outcome}


def test_the_trigger_log_is_compared_with_the_harness_and_the_samples() -> None:
    samples = [{**_sample(0.1, 1000.0), "xmin": "7"},
               {**_sample(6.0, 1005.0, "completed"), "xmin": "9"}]
    writes = [_beat(1000.0, 0.05), _beat(1005.0, 5.01), _terminal(1005.0, 5.5)]
    log = [_row("7", 999.9, 999.9), _row("7", 1000.0, 1000.0), _row("8", 1005.0, 1005.0),
           _row("9", 1005.0, 1005.4, "completed")]
    assert check_log(log, samples, writes) == []
    assert check_log(log[:2] + log[3:], samples, writes)          # one commit missing
    assert check_log([log[2], *log[:2], log[3]], samples, writes)               # another order
    assert check_log([log[0], log[2], log[1], log[3]], samples, writes)         # interleaved
    assert check_log([*log[:3], {**log[3], "written_at": 1006.0}], samples, writes)
    assert check_log(log, [samples[0], {**samples[1], "xmin": "8"}], writes)
    assert check_log([*log[:3], {**log[3], "outcome": "aborted"}], samples, writes)


def test_expected_order_and_delays_of_the_scenarios() -> None:
    for scenario in SCENARIOS.values():
        assert len(expected_delays(scenario)) == scenario.delays
    n = SCENARIOS["N"]
    ops = [expected_transactions(n)[i] for i in expected_delays(n)]
    assert ops == ["plan", "gate", "finish"] * 3 + ["importer"]
    assert expected_transactions(SCENARIOS["E1"]).count("body") == 2


def test_the_block_moments_of_e1_leave_room_around_every_threshold() -> None:
    def beats(lag: float, commit: float) -> list[float]:
        last, now, found = lag, 0.0, []
        for block in BLOCKS:
            now = max(now, block)
            if now - last >= I:
                found.append(block)
                last = now = now + commit
        return found

    for lag in (0.0, 0.05, 0.15):
        for commit in (0.005, 0.05, 0.15):
            assert beats(lag, commit) == [1.2, 2.4]
    assert BLOCKS[-1] < D_H - 0.2 and max(b - a for a, b in zip(BLOCKS, BLOCKS[1:])) < R


# --- The delay levels against W_stmt and I_idle ------------------------------------------------


def _save(name: str, data: dict) -> None:
    directory = outside_archives(os.environ[OUTPUT_VARIABLE])
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    assert not path.exists(), f"{path} exists: a run is never overwritten"
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


def _delayed(engine, sleep: float, pause: float) -> dict:
    """One budgeted transaction with a delay, then what is left of it."""
    result: dict = {"sleep": sleep, "pause": pause}
    try:
        with engine.connect() as connection:
            result["settings"] = dict(connection.execute(text(
                "SELECT name, setting FROM pg_settings WHERE name IN ('statement_timeout', "
                "'lock_timeout', 'idle_in_transaction_session_timeout')")).all())
            connection.rollback()
            connection.execute(text("SELECT pg_sleep(:s)"), {"s": sleep})
            time.sleep(pause)
            used, left = connection.execute(text(
                "SELECT extract(epoch FROM clock_timestamp() - now())::float8, "
                "current_setting('statement_timeout')")).one()
            connection.commit()
        result.update(outcome="committed", used_s=used, statement_timeout_left=left)
    except sqlalchemy.exc.DBAPIError as exc:
        result.update(outcome=sqlstate_of(exc))
    return result


@opt_in
def test_the_delay_levels_reach_no_timeout(pg) -> None:  # noqa: F811
    cases = [("level 1", 1.5, 0.0), ("level 2", 1.5, 0.75)] * 3
    # Control: the first version of level 2 used exactly W_stmt.
    cases.append(("withdrawn level 2", 2.0, 1.0))
    results = []
    with budget_engine(pg, PILOT) as engine:
        for name, sleep, pause in cases:
            results.append({"name": name, **_delayed(engine, sleep, pause)})
    _save("budget-check", {"cases": results, "W_stmt": W_STMT, "I_idle": I_IDLE})
    for case in results[:-1]:
        assert case["outcome"] == "committed", case
        assert case["used_s"] < W_STMT - 0.5
    assert results[-1]["outcome"] == "57014"


# --- The trigger: what it records, and what it costs --------------------------------------------


def _values(log) -> list:
    return [(row["operation"], row["status"]) for row in log]


@opt_in
def test_the_trigger_records_committed_changes_only(pg) -> None:  # noqa: F811
    log = CommitLog(pg)
    log.install()
    _, run_id = source_and_run(pg)
    before = log.rows(run_id)
    beat = text("UPDATE import_runs SET heartbeat_at = clock_timestamp() WHERE id = :id")
    count = text("SELECT count(*) FROM pg_g11_commit_log")
    result = {"schema_is_disposable": log.schema.startswith("ingestion_test_"),
              "rows_of_the_run_creation": _values(before)}
    with pg() as db, pg() as other:
        start = other.scalar(count)
        db.execute(beat, {"id": run_id})
        inside, outside = db.scalar(count), other.scalar(count)     # ran, not committed
        other.rollback()
        db.rollback()
        result["ran_but_rolled_back"] = [
            inside - start, outside - start, other.scalar(count) - start]
        other.rollback()
        point = db.begin_nested()
        db.execute(beat, {"id": run_id})
        point.rollback()
        db.execute(beat, {"id": run_id})
        result["top_level_xid"] = db.scalar(text("SELECT pg_current_xact_id()::text"))
        db.commit()
        db.execute(text("UPDATE import_runs SET records_received = records_received "
                        "WHERE id = :id"), {"id": run_id})
        db.commit()
    rows = log.rows(run_id)[len(before):]
    result["rows_after"] = _values(rows)
    result["seq_gap_of_the_two_rollbacks"] = rows[0]["seq"] - before[-1]["seq"] - 1
    with pg() as db:
        result["triggers"] = [tuple(row) for row in db.execute(text(
            "SELECT n.nspname = current_schema(), t.tgname FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE t.tgname LIKE 'pg_g11%' ORDER BY t.tgname"))]
    _save("trigger-check", result)
    assert result["ran_but_rolled_back"] == [1, 0, 0]
    assert len(rows) == 1 and rows[0]["outcome"] == "committed"
    assert rows[0]["written_at"] >= rows[0]["heartbeat_at"]
    # After ROLLBACK TO SAVEPOINT the row carries a subtransaction id; the log
    # keeps both, because an observer sees only that one as xmin.
    assert rows[0]["row_xmin"] != rows[0]["xid"] == result["top_level_xid"]
    assert result["seq_gap_of_the_two_rollbacks"] == 2
    assert [own for own, _ in result["triggers"]] == [True, True]


OVERHEAD_MEDIAN, OVERHEAD_P95 = 0.005, 0.020     # chosen before the measurement


@opt_in
def test_the_cost_of_the_trigger(pg) -> None:  # noqa: F811
    """Heartbeat transactions on the budget engine, in alternating blocks
    with and without the trigger; then three level-2 transactions of each."""
    _, run_id = source_and_run(pg)
    log = CommitLog(pg)
    log.install()
    times: dict[bool, list[float]] = {True: [], False: []}
    delayed: list[dict] = []
    level = LEVELS[2]
    with budget_engine(pg, PILOT) as engine, Session(engine) as db:
        for block in range(20):
            on = block % 4 in (0, 3)                # on, off, off, on
            log.enable(on)
            for n in range(35):
                started = time.monotonic()
                production_heartbeat(db, run_id)
                if n >= 5:                          # the first ones rebuild caches
                    times[on].append(time.monotonic() - started)
        for on in (True, False) * 3:
            log.enable(on)
            started = time.monotonic()
            db.execute(text("SELECT pg_sleep(:s)"), {"s": level.sleep})
            time.sleep(level.pause)
            production_heartbeat(db, run_id)        # commits: no timeout
            duration = time.monotonic() - started
            delayed.append({"trigger": on, "duration_s": duration,
                            "left_of_W_stmt_s": W_STMT - duration})

    def summary(values):
        ordered = sorted(values)
        return {"n": len(ordered), "median_s": statistics.median(ordered),
                "p95_s": ordered[int(0.95 * len(ordered))], "max_s": ordered[-1]}

    on, off = summary(times[True]), summary(times[False])
    result = {"with_trigger": on, "without_trigger": off,
              "extra_median_s": on["median_s"] - off["median_s"],
              "extra_p95_s": on["p95_s"] - off["p95_s"], "level_2": delayed,
              "criteria": {"extra_median_s": OVERHEAD_MEDIAN, "extra_p95_s": OVERHEAD_P95},
              "raw_with_s": times[True], "raw_without_s": times[False]}
    _save("trigger-overhead", result)
    assert result["extra_median_s"] <= OVERHEAD_MEDIAN
    assert result["extra_p95_s"] <= OVERHEAD_P95


@opt_in
def test_the_cost_of_the_writer(pg) -> None:  # noqa: F811
    """The same for the writer of the raw data (``compare_writer``). The
    harness records every transaction in both kinds of blocks; only with the
    writer does the record go to disk. No reference value decides here: the
    test fails only if the comparison itself cannot be used."""
    _, run_id = source_and_run(pg)
    directory = outside_archives(os.environ[OUTPUT_VARIABLE]) / "writer-blocks"
    directory.mkdir(parents=True)                       # new: never mixed with another
    switch = RawSwitch()
    harness = Harness(SCENARIOS["A"], LEVELS[0], None, switch)
    with budget_engine(pg, PILOT) as engine, Session(engine) as db:
        harness.attach(SimpleNamespace(session_factory=db))
        result = compare_writer(lambda: production_heartbeat(db, run_id), switch, directory)
    _save("writer-overhead", result)
    assert result["usable"], result["problems"]


@opt_in
def test_the_environment_of_a_trial(pg) -> None:  # noqa: F811
    """What ``pg_g11_trial.environment`` judges; may be repeated."""
    with pg() as db:
        facts = {"local": local_facts(), "database": database_facts(db.connection())}
        db.rollback()
    _save(f"environment-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%f}", facts)


# --- The measurement ----------------------------------------------------------------------------


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPOSITORY, capture_output=True, text=True,
                          timeout=30, check=True).stdout


def configuration() -> dict:
    """The settings of a measurement, fixed in the plan of a series."""
    return json.loads(json.dumps({
        "env": PILOT_ENV, "D_h": D_H, "r": R, "c": C, "I_override": I, "jitter": JITTER,
        "b_exact": B_EXACT, "b_conservative": B_CONSERVATIVE, "poll_s": POLL,
        "limit_exact_s": LIMIT_EXACT, "limit_conservative_s": LIMIT_CONSERVATIVE,
        "levels": {n: [level.sleep, level.pause] for n, level in LEVELS.items()},
        "E1_blocks_s": BLOCKS, "trigger": WITH_TRIGGER, "maxima": {
            "drift_s": MAX_DRIFT, "observer_uncertainty_s": MAX_POLL_UNCERTAINTY,
            "clock_uncertainty_s": MAX_CLOCK_UNCERTAINTY}}))


def checksums() -> dict:
    """A new, changed or removed file of the application changes the result."""
    application = (path.relative_to(REPOSITORY).as_posix()
                   for path in (REPOSITORY / "backend/app").rglob("*.py"))
    return {name: hashlib.sha256((REPOSITORY / name).read_bytes()).hexdigest()
            for name in sorted({*RELEVANT_FILES, *application})}


def git_state() -> dict:
    return {"head": _git("rev-parse", "HEAD").strip(),
            "working_tree_changes": _git("status", "--porcelain=v1").splitlines()}


def _meta(pg) -> dict:  # noqa: F811
    return {
        "git": git_state(), "file_sha256": checksums(), "configuration": configuration(),
        "python": platform.python_version(), "sqlalchemy": sqlalchemy.__version__,
        "psycopg": psycopg.__version__, "server_version": scalar(pg, "SHOW server_version")}


def _launches() -> list[dict]:
    return [make_launch(n, NOW - timedelta(days=n), flights=(n * 10, n * 10 + 1))
            for n in range(1, 5)]


@pytest.fixture
def measure(pg, registry, serve, make, monkeypatch):  # noqa: F811
    return lambda key, level, raw: _measure(
        pg, registry, serve, make, monkeypatch, key, level, raw)


def _measure(pg, registry, serve, make, monkeypatch, key, level, raw) -> dict:  # noqa: F811
    """One run: the raw data, its technical faults and its outcome. ``raw``
    (``RawData``) stores what is collected while the run is going on."""
    scenario = SCENARIOS[key]
    assert 160000 <= int(scalar(pg, "SHOW server_version_num")) < 170000
    general = pg.kw["bind"]
    create_ll2_source(pg, registry)
    fake = FakeLL2(_launches(), host=HOST)

    # The explicit override of I, for this test only.
    assert client_module.HEARTBEAT_INTERVAL_SECONDS == 60
    monkeypatch.setattr(client_module, "HEARTBEAT_INTERVAL_SECONDS", I)

    harness = Harness(scenario, LEVELS[level], fake, raw)
    original = importer_module.commit_heartbeat

    def commit_heartbeat(*args):
        # Names the completion's heartbeat, which uses no client hook.
        previous = harness._op  # noqa: SLF001
        if previous == "importer":
            harness._op = "importer_heartbeat"  # noqa: SLF001
        try:
            original(*args)
        finally:
            harness._op = previous  # noqa: SLF001

    monkeypatch.setattr(importer_module, "commit_heartbeat", commit_heartbeat)
    server = serve(harness.serve)
    config = dict(base_url=f"https://{HOST}:{server.port}", host=HOST,
                  http_deadline_seconds=D_H, read_timeout_seconds=R, connect_timeout_seconds=C)

    with budget_engine(pg, PILOT) as engine:
        # Preparation, not measured: the launches a reconciliation finds.
        first = small_importer(engine, registry, fake, settings=PILOT, host=HOST,
                               base_url=f"https://{HOST}").run("initial")
        assert first.status == "completed"
        fake.hidden_from_listing.update({launch_id(3), launch_id(4)})
        fake.hidden_from_id_filter.add(launch_id(3))        # needs the detail request
        commit_log = CommitLog(pg) if WITH_TRIGGER else None
        if commit_log is not None:
            commit_log.install()                            # sees the measured run only
        importer = small_importer(engine, registry, fake, settings=PILOT,
                                  client_factory=harness.client(ll2_config(**config), make()),
                                  **config)
        harness.attach(importer)
        load = os.getloadavg()
        started = datetime.now(timezone.utc).isoformat()
        faults, report, log = [], None, None
        watch, observer = SessionWatch(general), Observer(general, first.import_run_id, raw)
        awake = suspend_clock()
        try:
            with watch, observer:
                time.sleep(2 * POLL)
                begun = time.monotonic()
                try:
                    report = importer.run("reconciliation")
                except Exception as exc:  # noqa: BLE001 - an invalid run is kept as well
                    faults.append(fault("unexpected_status", f"raised {type(exc).__name__}"))
                ended = time.monotonic()
                time.sleep(2 * POLL)
        finally:
            # Also when the run is broken off: the schema is dropped after it.
            suspended = suspend_clock() - awake
            raw.put("suspended_s", suspended)
            try:
                if commit_log is not None and observer.samples:
                    log = commit_log.rows(observer.samples[-1][SAMPLE_FIELDS.index("run_id")])
            except Exception as exc:  # noqa: BLE001 - reported; the run does not count
                faults.append(fault("analysis_failed", f"commit log: {type(exc).__name__}"))
            for row in log or ():
                raw.put("commit_log", row)
        raw.measured()                          # what follows completes the run
    samples = [dict(zip(SAMPLE_FIELDS, sample)) for sample in observer.samples]
    foreign = watch.seen - OWN_BACKENDS

    if observer.error or observer.before_run == 0 or not samples or (
            samples[-1]["status"] == "running"):
        faults.append(fault("observer_failed",
                            f"error={observer.error} before={observer.before_run}"))
    if harness.server_failures:
        faults.append(fault("server_failed", f"{harness.server_failures}"))
    if watch.error or watch.looks < 2 or foreign:
        faults.append(fault("other_session",
                            f"error={watch.error} looks={watch.looks} other={len(foreign)}"))
    stored = run_row(pg, samples[-1]["run_id"]) if samples else {"status": None}
    if stored["status"] != "completed_with_warnings" or (
            report is None or report.status != stored["status"]):
        faults.append(fault("unexpected_status", f"{stored['status']}"))
    # Apart from the analysis, which a clock fault can make fail.
    monotonic = monotonic_check(
        scenario, harness.transactions, harness.events, samples, suspended)
    result = judgement = None
    try:
        result = analyse(samples, harness.transactions, harness.events, log)
        judgement = judge(scenario, result)
        faults += check_run(scenario, result, samples, harness.transactions, harness.delays,
                            harness.events, harness.blocks, log)
    except Exception as exc:  # noqa: BLE001 - the raw data is saved with the reason
        faults.append(fault("analysis_failed", f"{type(exc).__name__}: {exc}"))

    assert Settings.from_env(PILOT_ENV) == PILOT
    return {
        "scenario": key, "title": scenario.title, "level": level,
        "valid": not faults, "faults": faults, "judgement": judgement,
        "monotonic": monotonic, "suspended_s": suspended,
        "clock_overlap": clock_overlap(result, monotonic),
        "slow_commits": slow_commits(result) if result else None, "started_utc": started,
        "duration_s": ended - begun, "load_average": load, "late_polls": observer.late,
        "session_looks": watch.looks, "other_sessions": len(foreign),
        "meta": _meta(pg), "result": result,
        "body": body_timing(harness.transactions, harness.blocks)
        if key == "E1" and result and harness.blocks else None,
        "run_status": stored["status"], "delays": harness.delays, "events": harness.events,
        "blocks": harness.blocks, "transactions": harness.transactions, "commit_log": log,
        "sample_fields": SAMPLE_FIELDS, "samples": observer.samples}


@opt_in
@pytest.mark.parametrize("key, level, run", CASES)
def test_pg_g11_pilot(measure, key, level, run) -> None:
    name = f"{key}-L{level}-run{run}"
    directory = outside_archives(os.environ[OUTPUT_VARIABLE])
    directory.mkdir(parents=True, exist_ok=True)
    with RawData(directory / f"{name}.raw.jsonl", name=name) as raw:
        record = measure(key, level, raw)
    _save(name, {
        "pilot": "no acceptance evidence (6.11.9.18 (6))", "run": run, **record})
    assert not record["faults"], record["faults"]


def acceptance_run(series: Series, measure_run) -> dict | None:
    """The next run of an acceptance series; a trial is refused."""
    return _planned_run(series, measure_run, ACCEPTANCE)


def trial_run(series: Series, measure_run) -> dict | None:
    """The next run of a trial; an acceptance series is refused."""
    return _planned_run(series, measure_run, TRIAL)


def _planned_run(series: Series, measure_run, mode: str) -> dict | None:
    """Make the next run of the plan. Its start is recorded before it begins,
    its raw data while it is collected, and its end in every case; ``None``
    when the series may not go on."""
    run = series.start(configuration(), checksums(), mode=mode)
    if run is None:
        return None
    raw = None
    record: dict = {"scenario": run["scenario"], "level": run["level"], "faults": [
        fault("interrupted", "the measurement gave no record")]}
    try:
        with series.raw_data(run["run_id"]) as raw:
            record = measure_run(run["scenario"], run["level"], raw)
    except BaseException as exc:
        record["faults"] = [fault("interrupted", type(exc).__name__)]
        raise
    finally:
        writer = None                       # not measured: no writer, or it did not end
        if raw is not None:
            with suppress(RuntimeError):    # never at the cost of the registration
                writer = raw.statistics()
        state = series.finish(run["run_id"], {**record, "writer": writer})
    return next(r for r in state["runs"] if r["run_id"] == run["run_id"])


# As many places as a series can have runs; one, skipped, without a series.
SLOTS = range(len(COMBINATIONS) * REPETITIONS + MAX_REPLACEMENTS
              if os.environ.get(SERIES_VARIABLE) else 1)


def _series(variable: str, mode: str):
    series = Series(os.environ[variable])
    series.require(mode)
    return series


@pytest.fixture
def acceptance_series():
    """Named before ``measure`` in a test, so that a trial is refused before
    there is a database connection."""
    series = _series(SERIES_VARIABLE, ACCEPTANCE)
    yield series
    series.release()


@pytest.fixture
def trial_series():
    series = _series(TRIAL_VARIABLE, TRIAL)
    yield series
    series.release()


def _next(run_next, series: Series, measure) -> None:
    run = run_next(series, measure)
    if run is None:
        pytest.skip(f"no further run: the series is {series.state()['status']}")
    assert run["valid"] and run["follow_up"] is None, (run["faults"], run["follow_up"])


@pytest.mark.skipif(not os.environ.get(SERIES_VARIABLE), reason=(
    f"opt-in formal PG-G11 series: needs permission and a plan in {SERIES_VARIABLE}"))
@pytest.mark.parametrize("slot", SLOTS)
def test_pg_g11_acceptance(acceptance_series, measure, slot) -> None:
    assert WITH_TRIGGER, "an acceptance run needs the trigger"
    _next(acceptance_run, acceptance_series, measure)


@pytest.mark.skipif(not os.environ.get(TRIAL_VARIABLE), reason=(
    f"opt-in PG-G11 trial: needs permission and a trial plan in {TRIAL_VARIABLE}"))
@pytest.mark.parametrize(
    "slot", range(len(COMBINATIONS) if os.environ.get(TRIAL_VARIABLE) else 1))
def test_pg_g11_trial(trial_series, measure, slot) -> None:
    assert WITH_TRIGGER, "a trial tries out the measurement with its trigger"
    _next(trial_run, trial_series, measure)
