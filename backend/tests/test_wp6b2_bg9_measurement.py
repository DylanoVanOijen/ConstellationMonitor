"""BG-9: the opt-in measurement of ``ε`` with N repetitions (WP6b.2;
implementation design 6.11.9.2 point 7 and 6.11.9.17; owner decision D).

Skipped unless ``CM_BG9_REPETITIONS`` is set, so the regular suite never
runs it; the regular suite keeps the small measurement
``test_wp6b2_transaction_budget.py::test_bg9_measure_epsilon``. Both use
the same steps from ``transaction_budget_support`` (same SQL, same
``MEASURE_ENV`` budgets, same marked ingestion engine with the budget
listeners, same temporary schema on the isolated PostgreSQL 16 test
database, same overshoot formulas). This is the durable form of the
harness of runs 1 and 2 (archived unchanged in
``docs/measurements/bg9/``). Differences from the regular test, as
required by the owner for runs 1 and 2:

1. ``N`` repetitions per case instead of 40 / 4 / 3 / 3 / 1.
2. Every individual value is recorded (JSON), not only a summary.
3. Each sample is classified valid / failed / invalid instead of failing
   at the first unexpected outcome. Nothing is retried, nothing is
   dropped; the test itself passes whatever the classification.

Environment (see ``docs/measurements/bg9/README.md`` for the procedure):

``TEST_DATABASE_URL``    the isolated PostgreSQL 16 test database
                         (as for every PostgreSQL test).
``CM_BG9_REPETITIONS``   N, a positive integer (owner decision D: >= 100
                         for a comparable run).
``CM_BG9_OUTPUT``        path of the JSON result file (required).

``ε_max`` is not decided here (WB-2, WP6b.5).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import psycopg
import pytest
import sqlalchemy
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.ingestion.budget import WB4_CLOCK_TOLERANCE_MS, sqlstate_of
from ingestion_support import pg  # noqa: F401  (fixture)
from postgres_test_database import isolated_test_database_url
from request_register_support import scalar
from transaction_budget_support import (  # noqa: F401  (no_real_client: autouse fixture)
    BG9_FAST_TRIGGER_TABLE,
    BG9_LOCK_SQL,
    MEASURE_ENV,
    budget_engine,
    commit_round_trip,
    commit_trigger_overshoot,
    held,
    idle_overshoot,
    lock_wait_overshoot,
    no_real_client,
    per_statement,
    prepare_bg9,
    statement_overshoot,
)

REPETITIONS_VARIABLE = "CM_BG9_REPETITIONS"
OUTPUT_VARIABLE = "CM_BG9_OUTPUT"
FORMAT_VERSION = 2          # 1: the archived harness of runs 1 and 2

pytestmark = pytest.mark.skipif(
    not os.environ.get(REPETITIONS_VARIABLE),
    reason=f"opt-in BG-9 measurement: set {REPETITIONS_VARIABLE} and {OUTPUT_VARIABLE} "
           "(docs/measurements/bg9/README.md)")

BACKEND = Path(__file__).resolve().parents[1]
REPOSITORY = BACKEND.parent
# The files whose content defines the measurement (code under test and
# the measurement itself); their sha256 is recorded with every run.
RELEVANT_FILES = (
    "backend/tests/test_wp6b2_bg9_measurement.py",
    "backend/tests/transaction_budget_support.py",
    "backend/tests/test_wp6b2_transaction_budget.py",
    "backend/tests/conftest.py",
    "backend/tests/ingestion_support.py",
    "backend/tests/request_register_support.py",
    "backend/tests/postgres_test_database.py",
    "backend/app/ingestion/budget.py",
    "backend/app/ingestion/engine.py",
    "backend/app/ingestion/sources/launch_library_2/importer.py",
    "backend/app/config.py",
)


def _repetitions() -> int:
    raw = os.environ.get(REPETITIONS_VARIABLE, "")
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if value < 1:
        pytest.fail(f"{REPETITIONS_VARIABLE} must be a positive integer, not {raw!r}")
    return value


def _stats(values: list[float]) -> dict[str, float] | None:
    """min / median / p95 / p99 / max in ms. Percentiles with the index
    rule of the regular test's ``_summary``
    (``ordered[max(0, int(n*q) - 1)]``), the nearest-rank rule for
    n = 100."""
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    median = ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2

    def pick(q: float) -> float:
        return ordered[max(0, int(n * q) - 1)]

    def ms(value: float) -> float:
        return round(value * 1000, 3)

    return {"n": n, "min_ms": ms(ordered[0]), "median_ms": ms(median),
            "p95_ms": ms(pick(0.95)), "p99_ms": ms(pick(0.99)), "max_ms": ms(ordered[-1])}


def _part(samples: list[dict]) -> dict:
    valid = [s["value_s"] for s in samples if s["status"] == "valid"]
    every = [s["value_s"] for s in samples if s["value_s"] is not None]
    return {
        "attempted": len(samples),
        "valid": sum(s["status"] == "valid" for s in samples),
        "failed": sum(s["status"] == "failed" for s in samples),
        "invalid": sum(s["status"] == "invalid" for s in samples),
        "stats_valid": _stats(valid),
        "stats_all_with_value": _stats(every),
    }


def _git(*args: str) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=REPOSITORY, capture_output=True,
                                text=True, timeout=30, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout


def _checksums() -> dict[str, str | None]:
    sums: dict[str, str | None] = {}
    for name in RELEVANT_FILES:
        path = REPOSITORY / name
        sums[name] = (hashlib.sha256(path.read_bytes()).hexdigest()
                      if path.is_file() else None)
    return sums


def _database() -> dict[str, object]:
    """Where the measurement ran, without credentials."""
    url = make_url(isolated_test_database_url())
    return {"host": url.host, "port": url.port, "database": url.database}


def _save(path: str, raw: dict, meta: dict) -> None:
    summary = {name: _part(samples) for name, samples in raw.items()}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"meta": meta, "summary": summary, "raw": raw}, handle, indent=1)


def _failed(error: BaseException) -> dict:
    return {"status": "failed", "value_s": None, "error": type(error).__name__,
            "sqlstate": sqlstate_of(error)}


def test_bg9_measurement_with_n_repetitions(pg) -> None:  # noqa: F811
    repetitions = _repetitions()
    output = os.environ.get(OUTPUT_VARIABLE)
    if not output:
        pytest.fail(f"{OUTPUT_VARIABLE} (the JSON result file) is required with "
                    f"{REPETITIONS_VARIABLE}")
    settings = Settings.from_env(MEASURE_ENV)
    w_stmt = settings.ingestion_statement_budget_seconds
    i_idle = settings.ingestion_idle_in_transaction_timeout_seconds
    status = _git("status", "--porcelain=v1")
    meta: dict[str, object] = {
        "format_version": FORMAT_VERSION,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "n_target": repetitions,
        "git_head": (_git("rev-parse", "HEAD") or "").strip() or None,
        "git_working_tree_changes": None if status is None else status.splitlines(),
        "file_sha256": _checksums(),
        "database": _database(),
        "python": platform.python_version(),
        "sqlalchemy": sqlalchemy.__version__,
        "psycopg": psycopg.__version__,
        "libpq": psycopg.pq.version(),
        "measure_env": MEASURE_ENV,
        "w_stmt_s": w_stmt, "i_idle_s": i_idle,
        "l_imp_s": settings.ingestion_importer_lock_timeout_seconds,
        "w_s": settings.ingestion_transaction_budget_seconds,
        "wb4_clock_tolerance_ms": WB4_CLOCK_TOLERANCE_MS,
        "conditions_and_clock_checks": "not recorded by this test; recorded by the "
                                       "operator next to this file "
                                       "(docs/measurements/bg9/README.md)",
    }
    raw: dict[str, list[dict]] = {}
    prepare_bg9(pg)
    with budget_engine(pg, settings) as engine:
        meta["server_version_num"] = int(scalar(pg, "SHOW server_version_num"))
        meta["server_version"] = scalar(pg, "SHOW server_version")
        # (a) COMMIT round trips (regular test: 40 per variant).
        for label, table in (("a_commit_plain", None),
                             ("a_commit_deferred_trigger", BG9_FAST_TRIGGER_TABLE)):
            samples = raw.setdefault(label, [])
            for number in range(repetitions):
                try:
                    samples.append({"status": "valid",
                                    "value_s": commit_round_trip(engine, table, number)})
                except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                    samples.append(_failed(exc))
            _save(output, raw, meta)
        # (b) Overshoot of 57014 beyond the remainder: statement (regular test: 4).
        samples = raw.setdefault("b_overshoot_57014_statement", [])
        for _ in range(repetitions):
            value, exc = statement_overshoot(engine, w_stmt)
            state = sqlstate_of(exc) if exc is not None else None
            samples.append({
                "status": ("failed" if exc is None
                           else "valid" if state == "57014" else "invalid"),
                "value_s": value, "sqlstate": state})
        _save(output, raw, meta)
        # (b) Lock wait (regular test: 3, all inside one held lock).
        samples = raw.setdefault("b_overshoot_57014_lock_wait", [])
        with held(pg, BG9_LOCK_SQL):
            for _ in range(repetitions):
                value, exc = lock_wait_overshoot(engine, w_stmt)
                state = sqlstate_of(exc) if exc is not None else None
                samples.append({
                    "status": ("failed" if exc is None
                               else "valid" if state == "57014" else "invalid"),
                    "value_s": value, "sqlstate": state})
        _save(output, raw, meta)
        # (b) COMMIT with a slow deferred trigger (regular test: 3).
        samples = raw.setdefault("b_overshoot_57014_commit_deferred_trigger", [])
        for number in range(repetitions):
            value, outcome = commit_trigger_overshoot(engine, w_stmt, number)
            samples.append({"status": "valid" if outcome == "57014" else "invalid",
                            "value_s": value, "outcome": outcome})
        _save(output, raw, meta)
        # (c) Overshoot of 25P03 beyond I_idle (regular test: 3).
        samples = raw.setdefault("c_overshoot_25P03", [])
        for _ in range(repetitions):
            value, follow_up = idle_overshoot(pg, engine, i_idle)
            samples.append({
                "status": ("failed" if value is None
                           else "invalid" if follow_up is None else "valid"),
                "value_s": value,
                "follow_up_error": None if follow_up is None else type(follow_up).__name__})
        _save(output, raw, meta)
        # (d) Listener overhead per statement (regular test: one pair of means).
        overhead = raw.setdefault("d_listener_overhead_per_statement", [])
        ingestion = raw.setdefault("d_statement_ingestion_engine", [])
        general = raw.setdefault("d_statement_general_engine", [])
        for _ in range(repetitions):
            try:
                budgeted = per_statement(sessionmaker(bind=engine))
                plain = per_statement(pg)
            except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                for target in (overhead, ingestion, general):
                    target.append(_failed(exc))
                continue
            overhead.append({"status": "valid", "value_s": budgeted - plain})
            ingestion.append({"status": "valid", "value_s": budgeted})
            general.append({"status": "valid", "value_s": plain})
    meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
    _save(output, raw, meta)
