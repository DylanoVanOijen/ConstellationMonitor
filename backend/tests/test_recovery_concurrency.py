"""WP5 of phase 3.5.3: locks, waits and lock timeouts of stale-run
recovery and the backstop on real PostgreSQL (TEST_DATABASE_URL).

Proofs (docs/phase-3-5-3-implementation-design.md, 6.4, 6.6, 6.11.7,
7.1-7.3; D32, decisions 122-129):

* PG-K8, PG-K9 (heartbeat before / during recovery);
* PG-L10, PG-L11, PG-L12 (live run, double recovery, cross-scope order);
* PG-L20 (``plan`` never waits for recovery's run lock);
* PG-L21a, PG-L21b, PG-L21c (gate and recovery serialised by L-scope);
* PG-G13 (recovery's own lock timeout, also in the backstop).

"Waits" is proven through ``pg_stat_activity`` (``wait_event_type =
'Lock'``), "does not wait" through a short lock timeout that would fail
on any wait. Pauses use the test-only step hooks; every holder is a
separate connection. No HTTP request is made.
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import text

from app.ingestion.requests import recovery as recovery_module
from app.ingestion.requests.errors import (
    RequestGateRefused,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.recovery import StaleRunRecovery
from app.services.errors import ServiceConflictError
from app.services.ingestion_service import ImportRunService
from ingestion_support import pg  # noqa: F401  (fixture)
from recovery_support import (
    fail_stale,
    plan_row,
    recover,
    sending_row,
    stale_source_run,
)
from request_register_support import (
    Pause,
    create_run,
    create_source,
    end_run,
    hold_scope_lock,
    make_register,
    raw_sending,
    raw_transport_error,
    request_row,
    run_row,
    wait_until_lock_waiter,
)

SCOPE_LOCK_SQL = "external_api_account_scopes"
RUN_LOCK_SQL = "FOR NO KEY UPDATE"


def _hold_run_lock(pg, run_id: int):
    """An importer-like session holding L-run (``FOR NO KEY UPDATE``)."""
    db = pg()
    db.execute(text("SELECT id FROM import_runs WHERE id = :id FOR NO KEY UPDATE"),
               {"id": run_id})
    return db


# --- PG-K8, PG-K9 ------------------------------------------------------------------


def test_pg_k8_heartbeat_after_the_candidate_query(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    request_id = sending_row(pg, source, run)
    pause = Pause(recovery_module.STEP_AFTER_CANDIDATES)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(fail_stale, pg, step_hook=pause)
        pause.wait_reached(future)
        try:
            with pg() as b, b.begin():
                ImportRunService(b).heartbeat_import_run(run)
            heartbeat = run_row(pg, run)["heartbeat_at"]
        finally:
            pause.release.set()
        code, report = future.result()
    assert code == 0
    assert "Stale runs: recovered 0, skipped (locked) 0, no longer stale 1, " \
           "not running 0" in report
    stored = run_row(pg, run)
    assert (stored["status"], stored["heartbeat_at"]) == ("running", heartbeat)
    assert request_row(pg, request_id)["status"] == "sending"


def test_pg_k9_heartbeat_during_recovery_waits_and_is_refused(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    heartbeat = run_row(pg, run)["heartbeat_at"]
    pause = Pause(recovery_module.STEP_BEFORE_COMMIT)

    def heartbeat_in_b() -> None:
        with pg() as b, b.begin():
            ImportRunService(b).heartbeat_import_run(run)

    with ThreadPoolExecutor(2) as pool:
        recovery = pool.submit(fail_stale, pg, step_hook=pause)
        pause.wait_reached(recovery)
        try:
            b = pool.submit(heartbeat_in_b)
            wait_until_lock_waiter(pg, RUN_LOCK_SQL, b)  # B waits for L-run
        finally:
            pause.release.set()
        code, report = recovery.result()
        with pytest.raises(ServiceConflictError, match="not running"):
            b.result()
    assert code == 0 and "recovered 1," in report
    stored = run_row(pg, run)
    assert (stored["status"], stored["error_category"]) == ("failed", "interrupted")
    assert stored["heartbeat_at"] == heartbeat


# --- PG-L10, PG-L11, PG-L12 --------------------------------------------------------


def test_pg_l10_a_live_run_is_skipped_without_waiting(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    request_id = sending_row(pg, source, run)
    holder = _hold_run_lock(pg, run)
    try:
        started = time.monotonic()
        code, report = fail_stale(pg, lock_timeout_seconds=1)
        elapsed = time.monotonic() - started
    finally:
        holder.rollback()
        holder.close()
    assert code == 0  # a locked run does not change the exit code
    assert "Stale runs: recovered 0, skipped (locked) 1," in report
    assert f"  locked: #{run}" in report
    assert elapsed < 1.0  # SKIP LOCKED: no wait (a wait would hit the 1 s timeout)
    assert run_row(pg, run)["status"] == "running"
    assert request_row(pg, request_id)["status"] == "sending"


def test_pg_l11_two_invocations_recover_a_run_once(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    request_id = sending_row(pg, source, run)
    pause = Pause(recovery_module.STEP_BEFORE_COMMIT)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(fail_stale, pg, step_hook=pause)
        pause.wait_reached(first)
        try:
            second = pool.submit(fail_stale, pg)
            wait_until_lock_waiter(pg, SCOPE_LOCK_SQL, second)  # serialised by L-scope
        finally:
            pause.release.set()
        code_1, report_1 = first.result()
        recovered = (run_row(pg, run), request_row(pg, request_id))
        code_2, report_2 = second.result()
    assert (code_1, code_2) == (0, 0)
    assert "recovered 1," in report_1
    assert "recovered 0, skipped (locked) 0, no longer stale 0, not running 1," in report_2
    assert (run_row(pg, run), request_row(pg, request_id)) == recovered  # changed once
    assert recovered[0]["status"] == "failed"
    assert recovered[1]["status"] == "unknown"


class _ReversedRecovery(StaleRunRecovery):
    """Test-only: the opposite candidate order (PG-L12)."""

    def _candidates(self):
        return list(reversed(super()._candidates()))


def test_pg_l12_opposite_orders_in_two_scopes_do_not_deadlock(pg) -> None:  # noqa: F811
    source_1, run_1 = stale_source_run(pg, "source_a", "test_scope")
    row_1 = sending_row(pg, source_1, run_1)
    source_2, run_2 = stale_source_run(pg, "source_b", "spacetrack")
    row_2 = sending_row(pg, source_2, run_2)
    pause_a = Pause(recovery_module.STEP_AFTER_SCOPE_LOCK)
    pause_b = Pause(recovery_module.STEP_AFTER_SCOPE_LOCK)
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(recover, pg, step_hook=pause_a)
        pause_a.wait_reached(a)  # A holds test_scope (run 1)
        b = pool.submit(recover, pg, step_hook=pause_b, recovery_class=_ReversedRecovery)
        pause_b.wait_reached(b)  # B holds spacetrack (run 2)
        started = time.monotonic()
        pause_a.release.set()
        pause_b.release.set()
        report_a, report_b = a.result(), b.result()
        elapsed = time.monotonic() - started
    assert report_a.stop is None and report_b.stop is None  # no deadlock error
    assert elapsed < 5.0
    assert [r.run_id for r in report_a.recovered] == [run_1]
    assert [c.run_id for c in report_a.not_running] == [run_2]
    assert [r.run_id for r in report_b.recovered] == [run_2]
    assert [c.run_id for c in report_b.not_running] == [run_1]
    assert run_row(pg, run_1)["status"] == run_row(pg, run_2)["status"] == "failed"
    assert request_row(pg, row_1)["status"] == request_row(pg, row_2)["status"] == "unknown"


# --- PG-L20 --------------------------------------------------------------------------


def test_pg_l20_plan_never_waits_for_the_run_lock_of_recovery(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    setup = make_register(pg, source, run)
    previous = setup.plan("test_request", {})
    raw_sending(pg, previous.id)
    raw_transport_error(pg, previous.id, True)
    pause = Pause(recovery_module.STEP_AFTER_RUN_LOCK)
    with ThreadPoolExecutor(1) as pool:
        recovery = pool.submit(fail_stale, pg, step_hook=pause)
        pause.wait_reached(recovery)
        try:
            b = make_register(pg, source, run, lock_timeout=timedelta(seconds=2))
            started = time.monotonic()
            first = b.plan("test_request", {})                       # (1) KS-run
            retry = b.plan("test_request", {}, retry_of=previous,    # (2) L-prev
                           retry_reason="administrator")
            elapsed = time.monotonic() - started
            assert request_row(pg, first.id)["status"] == "planned"
            assert request_row(pg, retry.id)["status"] == "planned"
            assert request_row(pg, retry.id)["retry_of_request_id"] == previous.id
        finally:
            pause.release.set()
        code, report = recovery.result()
    assert elapsed < 1.0  # no wait behind L-run
    # Recovery continued after its pause: the rows committed before its
    # request update (READ COMMITTED) are recovered with the run.
    assert code == 0
    assert f"#{run} (source_a): failed (interrupted); requests not_sent=2 unknown=0" in report
    for handle in (first, retry):
        row = request_row(pg, handle.id)
        assert (row["status"], row["error_category"]) == ("not_sent", "interrupted")
    assert request_row(pg, previous.id)["status"] == "transport_error"


# --- PG-L21a, PG-L21b, PG-L21c --------------------------------------------------------


def test_pg_l21a_gate_first_recovery_waits(pg, caplog) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("test_request", {})
    gate_pause = Pause("gate:after_update")
    register._step_hook = gate_pause
    with ThreadPoolExecutor(2) as pool:
        gate = pool.submit(register.gate, handle)
        gate_pause.wait_reached(gate)
        try:
            recovery = pool.submit(fail_stale, pg)
            wait_until_lock_waiter(pg, SCOPE_LOCK_SQL, recovery)
            assert request_row(pg, handle.id)["status"] == "planned"  # committed state
        finally:
            gate_pause.release.set()
        assert gate.result().decision == "allow"
        code, report = recovery.result()
    assert code == 0
    assert f"#{run} (source_a): failed (interrupted); requests not_sent=0 unknown=1" in report
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("unknown", "interrupted")
    assert run_row(pg, run)["status"] == "failed"

    register._step_hook = None
    with caplog.at_level(logging.WARNING, logger="app.ingestion.requests"):
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert any("already finalised by recovery" in r.getMessage() for r in caplog.records)
    assert request_row(pg, handle.id) == row


def _recovery_first(pg):
    source, run = stale_source_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("test_request", {})
    pause = Pause(recovery_module.STEP_BEFORE_COMMIT)
    with ThreadPoolExecutor(2) as pool:
        recovery = pool.submit(fail_stale, pg, step_hook=pause)
        pause.wait_reached(recovery)
        try:
            gate = pool.submit(register.gate, handle)
            wait_until_lock_waiter(pg, SCOPE_LOCK_SQL, gate)
            assert request_row(pg, handle.id)["status"] == "planned"
            assert run_row(pg, run)["status"] == "running"
        finally:
            pause.release.set()
        code, report = recovery.result()
        with pytest.raises(RequestRegisterUnavailable) as raised:
            gate.result()
    return source, run, register, handle, code, report, raised.value


def test_pg_l21b_recovery_first_gate_waits(pg) -> None:  # noqa: F811
    _, run, register, handle, code, report, error = _recovery_first(pg)
    assert code == 0
    assert f"#{run} (source_a): failed (interrupted); requests not_sent=1 unknown=0" in report
    assert error.summary == "request_already_recovered"
    assert register.unreliable
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "interrupted")
    assert row["sending_started_at"] is None  # never sent


def test_pg_l21c_a_request_planned_after_the_recovery_is_refused(pg) -> None:  # noqa: F811
    source, run, _, handle, _, _, _ = _recovery_first(pg)
    before = (request_row(pg, handle.id), run_row(pg, run))
    register = make_register(pg, source, run)
    second = register.plan("test_request", {})
    assert request_row(pg, second.id)["status"] == "planned"
    with pytest.raises(RequestGateRefused) as refused:
        register.gate(second)
    assert refused.value.reason == "import_run_not_running"
    row = request_row(pg, second.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "internal_error")
    assert row["error_summary"].startswith("import_run_not_running")
    assert (request_row(pg, handle.id), run_row(pg, run)) == before


# --- PG-G13 --------------------------------------------------------------------------


def _scope_s_and_t(pg):
    source_s1, rs1 = stale_source_run(pg, "source_s1", "test_scope")
    row_s1 = sending_row(pg, source_s1, rs1)
    source_s2, rs2 = stale_source_run(pg, "source_s2", "test_scope")
    row_s2 = sending_row(pg, source_s2, rs2)
    ended = create_run(pg, source_s1)
    backstop_row = plan_row(pg, source_s1, ended)
    end_run(pg, ended, "failed")
    source_t, rt = stale_source_run(pg, "source_t", "spacetrack")
    row_t = sending_row(pg, source_t, rt)
    return {"rs1": rs1, "rs2": rs2, "rt": rt, "ended": ended,
            "row_s1": row_s1, "row_s2": row_s2, "row_t": row_t,
            "backstop_row": backstop_row}


def test_pg_g13_scope_lock_timeout_skips_the_scope_for_the_invocation(pg) -> None:  # noqa: F811
    ids = _scope_s_and_t(pg)
    holder = hold_scope_lock(pg, "test_scope")
    try:
        started = time.monotonic()
        code, report = fail_stale(pg, lock_timeout_seconds=1)
        elapsed = time.monotonic() - started
    finally:
        holder.rollback()
        holder.close()
    assert code == 4
    assert 0.9 <= elapsed < 1.9  # exactly one wait of about L (on RS1)
    assert (f"  skipped (scope lock timeout): #{ids['rs1']}, #{ids['rs2']}") in report
    assert "skipped (scope lock timeout) 2," in report
    assert report.count("skipped (scope lock timeout): scope test_scope") == 1
    assert report.count("Incomplete: account scope lock timeout on test_scope "
                        "(stale runs)") == 1
    assert f"#{ids['rt']} (source_t): failed (interrupted); requests not_sent=0 " \
           "unknown=1" in report
    assert "Backstop (ended runs): requests not_sent=0 unknown=0 in 0 scopes" in report
    # Nothing written in S.
    assert run_row(pg, ids["rs1"])["status"] == run_row(pg, ids["rs2"])["status"] == "running"
    assert request_row(pg, ids["row_s1"])["status"] == "sending"
    assert request_row(pg, ids["row_s2"])["status"] == "sending"
    assert request_row(pg, ids["backstop_row"])["status"] == "planned"
    assert request_row(pg, ids["row_t"])["status"] == "unknown"

    code, report = fail_stale(pg, lock_timeout_seconds=1)  # S released
    assert code == 0
    assert "Incomplete" not in report
    assert run_row(pg, ids["rs1"])["status"] == run_row(pg, ids["rs2"])["status"] == "failed"
    assert request_row(pg, ids["row_s1"])["status"] == "unknown"
    assert request_row(pg, ids["row_s2"])["status"] == "unknown"
    assert request_row(pg, ids["backstop_row"])["status"] == "not_sent"
    assert (f"Backstop (ended runs): requests not_sent=1 unknown=0 in 1 scope; "
            f"runs #{ids['ended']}") in report


def test_pg_g13_variant_timeout_first_in_the_backstop(pg) -> None:  # noqa: F811
    source_s = create_source(pg, "source_s1", "test_scope")
    ended = create_run(pg, source_s)
    backstop_row = plan_row(pg, source_s, ended)
    end_run(pg, ended, "completed")
    source_t, rt = stale_source_run(pg, "source_t", "spacetrack")
    row_t = sending_row(pg, source_t, rt)
    holder = hold_scope_lock(pg, "test_scope")
    try:
        started = time.monotonic()
        code, report = fail_stale(pg, lock_timeout_seconds=1)
        elapsed = time.monotonic() - started
    finally:
        holder.rollback()
        holder.close()
    assert code == 4
    assert 0.9 <= elapsed < 1.9
    assert f"#{rt} (source_t): failed (interrupted); requests not_sent=0 unknown=1" in report
    assert report.count("skipped (scope lock timeout): scope test_scope") == 1
    assert report.count("Incomplete: account scope lock timeout on test_scope "
                        "(backstop)") == 1
    assert "skipped (scope lock timeout) 0," in report
    assert request_row(pg, backstop_row)["status"] == "planned"
    assert request_row(pg, row_t)["status"] == "unknown"
