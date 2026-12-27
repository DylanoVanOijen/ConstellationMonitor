"""BG-9 re-measurement harness (outside the repository; WP6b.2 closure, step 1).

Normative reference: ``tests/test_wp6b2_transaction_budget.py::test_bg9_measure_epsilon``.
Every helper, constant and fixture is imported unchanged from that module
(same SQL, same ``MEASURE_ENV`` budgets, same marked ingestion engine with the
budget listeners, same temporary schema on the isolated PostgreSQL 16 test
database). The steps (a)-(d), their order and their nesting are those of the
test. Differences, all required by the owner's conditions:

1. ``N`` repetitions per part instead of 40 / 4 / 3 / 3 / 1.
2. Every individual value is recorded (raw JSON), not only a summary.
3. Each sample is classified valid / failed / invalid instead of aborting the
   whole test on the first unexpected outcome (the test's own asserts and
   ``raised`` would fail the run). Nothing is retried, nothing is dropped.
"""

from __future__ import annotations

import json
import os
import platform
import time
from datetime import datetime, timezone

import psycopg
import sqlalchemy
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.ingestion.budget import WB4_CLOCK_TOLERANCE_MS, sqlstate_of
from ingestion_support import pg  # noqa: F401  (fixture)
from request_register_support import execute, scalar
from test_wp6b2_transaction_budget import (  # noqa: F401  (no_real_client: autouse fixture)
    MEASURE_ENV,
    _deferred_trigger,
    backend_pid,
    budget_engine,
    create_scratch,
    held,
    no_real_client,
)

N = int(os.environ.get("BG9_N", "100"))
OUT = os.environ["BG9_OUT"]


def _stats(values: list[float]) -> dict[str, float] | None:
    """min / median / p95 / p99 / max in ms. Percentiles with the index rule
    of the test's ``_summary`` (``ordered[max(0, int(n*q) - 1)]``), which for
    n = 100 is the nearest-rank percentile."""
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    median = ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    pick = lambda q: ordered[max(0, int(n * q) - 1)]  # noqa: E731
    ms = lambda v: round(v * 1000, 3)  # noqa: E731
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


def _save(raw: dict, meta: dict) -> None:
    summary = {name: _part(samples) for name, samples in raw.items()}
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump({"meta": meta, "summary": summary, "raw": raw}, handle, indent=1)


def test_bg9_remeasure(pg) -> None:  # noqa: F811
    settings = Settings.from_env(MEASURE_ENV)
    w_stmt = settings.ingestion_statement_budget_seconds
    i_idle = settings.ingestion_idle_in_transaction_timeout_seconds
    meta = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "n_target": N,
        "python": platform.python_version(),
        "sqlalchemy": sqlalchemy.__version__,
        "psycopg": psycopg.__version__,
        "libpq": psycopg.pq.version(),
        "measure_env": MEASURE_ENV,
        "w_stmt_s": w_stmt, "i_idle_s": i_idle,
        "l_imp_s": settings.ingestion_importer_lock_timeout_seconds,
        "w_s": settings.ingestion_transaction_budget_seconds,
        "wb4_clock_tolerance_ms": WB4_CLOCK_TOLERANCE_MS,
    }
    raw: dict[str, list[dict]] = {}
    create_scratch(pg)
    execute(pg, "INSERT INTO bg_rows (id, v) VALUES (1, 'a')")
    _deferred_trigger(pg, "bg_fast_commit", "")
    _deferred_trigger(pg, "bg_slow_commit2", "PERFORM pg_sleep(10);")
    with budget_engine(pg, settings) as engine:
        meta["server_version_num"] = int(scalar(pg, "SHOW server_version_num"))
        meta["server_version"] = scalar(pg, "SHOW server_version")
        # (a) COMMIT round trips (test: 40 per variant).
        for label, table in (("a_commit_plain", None),
                             ("a_commit_deferred_trigger", "bg_fast_commit")):
            samples = raw.setdefault(label, [])
            for number in range(N):
                with Session(engine) as db:
                    if table:
                        db.execute(text(f"INSERT INTO {table} VALUES (:n)"), {"n": number})
                    else:
                        db.execute(text("SELECT 1"))
                    started = time.monotonic()
                    try:
                        db.commit()
                        samples.append({"status": "valid",
                                        "value_s": time.monotonic() - started})
                    except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                        samples.append({"status": "failed", "value_s": None,
                                        "error": type(exc).__name__,
                                        "sqlstate": sqlstate_of(exc)})
            _save(raw, meta)
        # (b) Overshoot of 57014 beyond the remainder: statement (test: 4).
        samples = raw.setdefault("b_overshoot_57014_statement", [])
        for _ in range(N):
            with engine.connect() as connection:
                started = time.monotonic()
                try:
                    connection.execute(text("SELECT pg_sleep(10)"))
                    exc = None
                except BaseException as error:  # noqa: BLE001
                    exc = error
                value = time.monotonic() - started - w_stmt
                state = sqlstate_of(exc) if exc is not None else None
                samples.append({
                    "status": ("failed" if exc is None
                               else "valid" if state == "57014" else "invalid"),
                    "value_s": value, "sqlstate": state})
                connection.rollback()
        _save(raw, meta)
        # (b) lock wait (test: 3, all inside one held lock).
        samples = raw.setdefault("b_overshoot_57014_lock_wait", [])
        with held(pg, "SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE"):
            for _ in range(N):
                with engine.connect() as connection:
                    connection.execute(text("SELECT pg_sleep(0.5)"))
                    started = time.monotonic()
                    try:
                        connection.execute(
                            text("SELECT * FROM bg_rows WHERE id = 1 FOR UPDATE"))
                        exc = None
                    except BaseException as error:  # noqa: BLE001
                        exc = error
                    value = time.monotonic() - started - (w_stmt - 0.5)
                    state = sqlstate_of(exc) if exc is not None else None
                    samples.append({
                        "status": ("failed" if exc is None
                                   else "valid" if state == "57014" else "invalid"),
                        "value_s": value, "sqlstate": state})
                    connection.rollback()
        _save(raw, meta)
        # (b) COMMIT with a slow deferred trigger (test: 3).
        samples = raw.setdefault("b_overshoot_57014_commit_deferred_trigger", [])
        for number in range(N):
            with Session(engine) as db:
                db.execute(text("INSERT INTO bg_slow_commit2 VALUES (:n)"), {"n": number})
                started_tx = db.scalar(text("SELECT extract(epoch FROM clock_timestamp() "
                                            "- now())"))
                started = time.monotonic()
                try:
                    db.commit()
                    outcome = "committed"
                except SQLAlchemyError as exc:
                    outcome = sqlstate_of(exc)
                value = time.monotonic() - started - (w_stmt - float(started_tx))
                samples.append({"status": "valid" if outcome == "57014" else "invalid",
                                "value_s": value, "outcome": outcome})
        _save(raw, meta)
        # (c) Overshoot of 25P03 beyond I_idle (test: 3).
        samples = raw.setdefault("c_overshoot_25P03", [])
        for _ in range(N):
            with engine.connect() as connection:
                pid = backend_pid(connection)
                connection.execute(text("SELECT 1"))
                started = time.monotonic()
                timed_out = False
                while scalar(pg, "SELECT count(*) FROM pg_stat_activity WHERE pid = :p",
                             p=pid):
                    time.sleep(0.01)
                    if time.monotonic() - started >= i_idle + 10:
                        timed_out = True
                        break
                value = time.monotonic() - started - i_idle
                try:
                    connection.execute(text("SELECT 1"))
                    follow_up = None
                except BaseException as error:  # noqa: BLE001
                    follow_up = type(error).__name__
                samples.append({
                    "status": ("failed" if timed_out
                               else "invalid" if follow_up is None else "valid"),
                    "value_s": None if timed_out else value, "follow_up_error": follow_up})
        _save(raw, meta)

        # (d) Listener overhead per statement (test: one pair of 200-statement means).
        def per_statement(factory) -> float:
            with factory() as db:
                started = time.monotonic()
                for _ in range(200):
                    db.execute(text("SELECT 1"))
                elapsed = time.monotonic() - started
                db.rollback()
            return elapsed / 200

        overhead = raw.setdefault("d_listener_overhead_per_statement", [])
        ingestion = raw.setdefault("d_statement_ingestion_engine", [])
        general = raw.setdefault("d_statement_general_engine", [])
        for _ in range(N):
            try:
                budgeted = per_statement(sessionmaker(bind=engine))
                plain = per_statement(pg)
            except Exception as exc:  # noqa: BLE001
                for target in (overhead, ingestion, general):
                    target.append({"status": "failed", "value_s": None,
                                   "error": type(exc).__name__})
                continue
            overhead.append({"status": "valid", "value_s": budgeted - plain})
            ingestion.append({"status": "valid", "value_s": budgeted})
            general.append({"status": "valid", "value_s": plain})
    meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
    _save(raw, meta)
