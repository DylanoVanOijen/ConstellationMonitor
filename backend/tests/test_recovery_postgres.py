"""WP5 of phase 3.5.3: stale-run recovery and the request backstop on
real PostgreSQL (TEST_DATABASE_URL), sequential cases.

Proofs (docs/phase-3-5-3-implementation-design.md; D32, decisions
122-129):

* PG-K2, PG-K3 (gate and ``fail-stale`` agree on one threshold and one
  clock), PG-K4 (missing heartbeat, no ``started_at`` fallback);
* PG-C1 ... PG-C5 (recovery rows, backstop, forced failure);
* PG-G1b, PG-G4b (backstop after a register lock timeout);
* FS-1 (``find_stale_import_runs`` with the shared query builder);
* RG-16 (the reserved category ``interrupted``, decision 129).

No HTTP request is made; the gate is called only by the tests.
"""

from datetime import timedelta

import pytest
from sqlalchemy import text

from app.ingestion.requests import recovery as recovery_module
from app.ingestion.requests.errors import (
    RequestGateRefused,
    RequestParameterInvalid,
    RequestRegisterLockTimeout,
)
from app.ingestion.requests.vocabulary import COUNTING_PREDICATE_SQL
from app.services import ingestion_service
from app.services.errors import ServiceValidationError
from app.services.ingestion_service import ImportRunService
from ingestion_support import db_clock, pg  # noqa: F401  (fixture)
from recovery_support import (
    FRESH_AGE,
    RUN_SUMMARY_TAIL,
    STALE_AGE,
    Counter,
    fail_stale,
    plan_row,
    sending_row,
    stale_source_run,
)
from request_register_support import (
    SHORT_LOCK_TIMEOUT,
    STALE_AFTER,
    count_statements,
    create_run,
    create_run_without_heartbeat,
    create_source,
    end_run,
    hold_scope_lock,
    make_register,
    raw_completed,
    raw_not_sent,
    raw_sending,
    raw_transport_error,
    request_row,
    run_row,
    scalar,
)


def _stale_summary(run_id: int) -> str:
    return f"Recovered by fail-stale: import run {run_id} was stale"


def _backstop_summary(run_id: int) -> str:
    return f"Recovered by the backstop: import run {run_id} had already ended"


def _counts(pg, request_id: int) -> bool:
    return scalar(pg, "SELECT count(*) FROM external_api_requests WHERE id = :id "
                      f"AND ({COUNTING_PREDICATE_SQL})", id=request_id) == 1


# --- PG-K2, PG-K3 --------------------------------------------------------------


def test_pg_k2_gate_and_recovery_agree_on_a_stale_run(pg) -> None:  # noqa: F811
    source_a = create_source(pg, "source_a")
    source_b = create_source(pg, "source_b")
    run_a = create_run(pg, source_a, STALE_AGE)
    register_a = make_register(pg, source_a, run_a)
    qa = register_a.plan("test_request", {})
    assert register_a.gate(qa).decision == "allow"  # the gate does not judge its own run
    run_b = create_run(pg, source_b)
    register_b = make_register(pg, source_b, run_b)
    qb = register_b.plan("test_request", {})

    # Step 1: the gate of RB treats RA's sending row as unresolved.
    with pytest.raises(RequestGateRefused) as refused:
        register_b.gate(qb)
    assert refused.value.reason == "unresolved_request"
    assert request_row(pg, qa.id)["status"] == "sending"
    row_b = request_row(pg, qb.id)
    assert (row_b["status"], row_b["error_category"]) == (
        "not_sent", refused.value.error_category)

    # Step 2: fail-stale treats RA as stale, too.
    code, report = fail_stale(pg)
    assert code == 0
    assert (f"#{run_a} (source_a): failed (interrupted); requests not_sent=0 "
            "unknown=1") in report
    assert f"#{run_b} " not in report
    row_a = request_row(pg, qa.id)
    assert (row_a["status"], row_a["error_category"], row_a["error_summary"]) == (
        "unknown", "interrupted", _stale_summary(run_a))
    assert run_row(pg, run_a)["status"] == "failed"
    assert run_row(pg, run_a)["error_category"] == "interrupted"
    assert run_row(pg, run_b)["status"] == "running"

    # Step 3: the recovered row no longer blocks the scope.
    qb2 = register_b.plan("test_request", {})
    assert register_b.gate(qb2).decision == "allow"
    assert request_row(pg, qb2.id)["status"] == "sending"
    assert request_row(pg, qa.id)["status"] == "unknown"


def test_pg_k3_neither_treats_a_fresh_run_as_stale(pg) -> None:  # noqa: F811
    source_a = create_source(pg, "source_a")
    source_b = create_source(pg, "source_b")
    run_a = create_run(pg, source_a, FRESH_AGE)
    register_a = make_register(pg, source_a, run_a)
    qa = register_a.plan("test_request", {})
    assert register_a.gate(qa).decision == "allow"
    run_b = create_run(pg, source_b)
    register_b = make_register(pg, source_b, run_b)
    qb = register_b.plan("test_request", {})

    assert register_b.gate(qb).decision == "allow"
    code, report = fail_stale(pg)
    assert code == 0
    assert "Stale runs: recovered 0, skipped (locked) 0, no longer stale 0, " \
           "not running 0" in report
    assert request_row(pg, qa.id)["status"] == "sending"
    assert request_row(pg, qb.id)["status"] == "sending"
    assert run_row(pg, run_a)["status"] == "running"
    assert run_row(pg, run_b)["status"] == "running"


# --- PG-K4 -------------------------------------------------------------------------


def test_pg_k4_a_run_without_heartbeat_is_recovered(pg) -> None:  # noqa: F811
    source = create_source(pg)
    run = create_run_without_heartbeat(pg, source)  # started_at = now: recent
    planned = plan_row(pg, source, run)
    sending = sending_row(pg, source, run)
    before = run_row(pg, run)

    code, report = fail_stale(pg)

    assert code == 0
    assert f"#{run} (source_a): failed (interrupted); requests not_sent=1 unknown=1" in report
    after = run_row(pg, run)
    assert (after["status"], after["error_category"]) == ("failed", "interrupted")
    assert after["error_summary"] == f"No heartbeat recorded {RUN_SUMMARY_TAIL}"
    assert after["heartbeat_at"] is None
    assert after["completed_at"] >= before["started_at"]
    for request_id, status in ((planned, "not_sent"), (sending, "unknown")):
        row = request_row(pg, request_id)
        assert (row["status"], row["error_category"], row["error_summary"]) == (
            status, "interrupted", _stale_summary(run))
        assert row["finished_at"] is not None


# --- PG-C1 ... PG-C5 ------------------------------------------------------------------


def test_pg_c1_crash_after_planned(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    request_id = plan_row(pg, source, run)
    heartbeat = run_row(pg, run)["heartbeat_at"]
    before = db_clock(pg)

    code, report = fail_stale(pg)

    after = db_clock(pg)
    assert code == 0
    assert "Stale runs: recovered 1, skipped (locked) 0, no longer stale 0, not running 0, " \
           "skipped (scope lock timeout) 0, integrity findings 0" in report
    assert f"#{run} (source_a): failed (interrupted); requests not_sent=1 unknown=0" in report
    row = request_row(pg, request_id)
    assert (row["status"], row["error_category"], row["error_summary"]) == (
        "not_sent", "interrupted", _stale_summary(run))
    assert before <= row["finished_at"] <= after
    stored = run_row(pg, run)
    assert (stored["status"], stored["error_category"]) == ("failed", "interrupted")
    assert stored["error_summary"] == (
        f"No heartbeat since {heartbeat.isoformat()} {RUN_SUMMARY_TAIL}")
    assert before <= stored["completed_at"] <= after
    assert stored["heartbeat_at"] == heartbeat


def test_pg_c2_crash_after_sending(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    request_id = sending_row(pg, source, run)

    code, report = fail_stale(pg)

    assert code == 0
    assert f"#{run} (source_a): failed (interrupted); requests not_sent=0 unknown=1" in report
    row = request_row(pg, request_id)
    assert (row["status"], row["error_category"], row["error_summary"]) == (
        "unknown", "interrupted", _stale_summary(run))
    assert _counts(pg, request_id)  # an unknown row keeps counting
    assert run_row(pg, run)["status"] == "failed"


def test_pg_c3_backstop_closes_open_rows_of_an_ended_run(pg) -> None:  # noqa: F811
    source = create_source(pg)
    run = create_run(pg, source)
    open_row = sending_row(pg, source, run)
    final_completed = sending_row(pg, source, run)
    raw_completed(pg, final_completed)
    final_not_sent = plan_row(pg, source, run)
    raw_not_sent(pg, final_not_sent, "internal_error")
    end_run(pg, run, "completed")
    finals_before = {i: request_row(pg, i) for i in (final_completed, final_not_sent)}
    run_before = run_row(pg, run)

    code, report = fail_stale(pg)

    assert code == 0
    assert (f"Backstop (ended runs): requests not_sent=0 unknown=1 in 1 scope; "
            f"runs #{run}") in report
    row = request_row(pg, open_row)
    assert (row["status"], row["error_category"], row["error_summary"]) == (
        "unknown", "interrupted", _backstop_summary(run))
    assert _counts(pg, open_row)
    assert {i: request_row(pg, i) for i in finals_before} == finals_before
    assert run_row(pg, run) == run_before  # the backstop never changes a run


def test_pg_c4_backstop_twice_changes_nothing_the_second_time(pg) -> None:  # noqa: F811
    source = create_source(pg)
    run = create_run(pg, source)
    planned = plan_row(pg, source, run)
    sending = sending_row(pg, source, run)
    end_run(pg, run, "failed")

    code, report = fail_stale(pg)
    assert code == 0
    assert "Backstop (ended runs): requests not_sent=1 unknown=1 in 1 scope" in report
    rows = {i: request_row(pg, i) for i in (planned, sending)}
    assert rows[planned]["status"] == "not_sent"
    assert rows[sending]["status"] == "unknown"
    run_before = run_row(pg, run)

    code, report = fail_stale(pg)
    assert code == 0
    assert "Stale runs: recovered 0," in report
    assert report.splitlines()[-1] == (
        "Backstop (ended runs): requests not_sent=0 unknown=0 in 0 scopes")
    assert {i: request_row(pg, i) for i in rows} == rows
    assert run_row(pg, run) == run_before


def test_pg_c5_forced_failure_inside_a_recovery_transaction(pg) -> None:  # noqa: F811
    source_1, run_1 = stale_source_run(pg, "source_a")
    row_1 = sending_row(pg, source_1, run_1)
    source_2, run_2 = stale_source_run(pg, "source_b")
    row_2 = sending_row(pg, source_2, run_2)
    ended = create_run(pg, source_1)
    backstop_row = plan_row(pg, source_1, ended)
    end_run(pg, ended, "failed")

    def boom(db) -> None:
        raise RuntimeError("secret text that must not be printed")

    hook = Counter(recovery_module.STEP_BEFORE_COMMIT, 2, boom)
    code, report = fail_stale(pg, step_hook=hook)

    assert code == 1
    assert "Stopped: RuntimeError during the stale-run loop" in report
    assert f"  committed: #{run_1}" in report
    assert f"  not executed: run #{run_2} (rolled back)" in report
    assert "  not processed: the backstop was not run" in report
    assert "Backstop (ended runs): not run (command stopped)" in report
    assert "secret text" not in report and "Traceback" not in report
    assert run_row(pg, run_1)["status"] == "failed"
    assert request_row(pg, row_1)["status"] == "unknown"
    assert run_row(pg, run_2)["status"] == "running"  # nothing of run 2 changed
    assert request_row(pg, row_2)["status"] == "sending"
    assert request_row(pg, backstop_row)["status"] == "planned"  # backstop not run

    code, report = fail_stale(pg)  # a rerun without the hook
    assert code == 0
    assert f"#{run_2} (source_b): failed (interrupted); requests not_sent=0 unknown=1" in report
    assert run_row(pg, run_2)["status"] == "failed"
    assert request_row(pg, row_2)["status"] == "unknown"
    assert request_row(pg, backstop_row)["status"] == "not_sent"


# --- PG-G1b, PG-G4b ---------------------------------------------------------------


def test_pg_g1b_backstop_after_a_gate_lock_timeout(pg) -> None:  # noqa: F811
    source = create_source(pg)
    run = create_run(pg, source)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle = register.plan("test_request", {})
    holder = hold_scope_lock(pg)
    try:
        with pytest.raises(RequestRegisterLockTimeout):
            register.gate(handle)
    finally:
        holder.rollback()
        holder.close()
    assert request_row(pg, handle.id)["status"] == "planned"
    end_run(pg, run, "failed")
    run_before = run_row(pg, run)

    code, report = fail_stale(pg)

    assert code == 0
    assert (f"Backstop (ended runs): requests not_sent=1 unknown=0 in 1 scope; "
            f"runs #{run}") in report
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"], row["error_summary"]) == (
        "not_sent", "interrupted", _backstop_summary(run))
    assert run_row(pg, run) == run_before


def test_pg_g4b_backstop_after_a_finalisation_lock_timeout(pg) -> None:  # noqa: F811
    source = create_source(pg)
    run = create_run(pg, source)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle = register.plan("test_request", {})
    assert register.gate(handle).decision == "allow"
    holder = hold_scope_lock(pg)
    try:
        with pytest.raises(RequestRegisterLockTimeout):
            register.finish_completed(handle, http_status=200, body_status="complete")
    finally:
        holder.rollback()
        holder.close()
    assert request_row(pg, handle.id)["status"] == "sending"
    end_run(pg, run, "failed")

    code, report = fail_stale(pg)

    assert code == 0
    assert (f"Backstop (ended runs): requests not_sent=0 unknown=1 in 1 scope; "
            f"runs #{run}") in report
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"], row["error_summary"]) == (
        "unknown", "interrupted", _backstop_summary(run))
    assert _counts(pg, handle.id)


# --- FS-1 ---------------------------------------------------------------------------


def test_fs_1_find_stale_uses_the_shared_query_builder(pg, monkeypatch) -> None:  # noqa: F811
    source = create_source(pg)
    without_heartbeat = create_run_without_heartbeat(pg, source)
    fresh = create_run(pg, source)
    stale = create_run(pg, source, STALE_AFTER + timedelta(minutes=1))
    before = {run: run_row(pg, run) for run in (without_heartbeat, fresh, stale)}
    calls = []
    original = ingestion_service.stale_running_runs_query

    def spy(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(ingestion_service, "stale_running_runs_query", spy)
    with pg() as db:
        found = ImportRunService(db).find_stale_import_runs(STALE_AFTER)
        found_ids = [run.id for run in found]
        db.rollback()

    assert found_ids == [without_heartbeat, stale]
    assert calls and calls[0][0] == STALE_AFTER
    assert {run: run_row(pg, run) for run in before} == before  # read-only
    with pg() as db:
        with pytest.raises(ServiceValidationError):
            ImportRunService(db).find_stale_import_runs(timedelta(0))


# --- RG-16 --------------------------------------------------------------------------


def test_rg_16_interrupted_is_reserved_for_recovery(pg) -> None:  # noqa: F811
    source = create_source(pg)
    run = create_run(pg, source)
    register = make_register(pg, source, run)
    planned = register.plan("test_request", {})
    sending = register.plan("test_request", {})
    assert register.gate(sending).decision == "allow"

    refused_calls = (
        lambda: register.mark_not_sent(planned, category="interrupted"),
        lambda: register.finish_completed(
            sending, http_status=200, body_status="complete", category="interrupted"),
        lambda: register.finish_transport_error(
            sending, possibly_delivered=False, category="interrupted"),
    )
    rows_before = {h.id: request_row(pg, h.id) for h in (planned, sending)}
    for call in refused_calls:
        with count_statements(pg) as statements:
            with pytest.raises(RequestParameterInvalid) as raised:
                call()
        assert statements == []
        assert "interrupted" in str(raised.value)
        assert not register.unreliable
    assert {i: request_row(pg, i) for i in rows_before} == rows_before

    # Valid calls afterwards succeed on the same register.
    register.mark_not_sent(planned, category="internal_error")
    assert request_row(pg, planned.id)["status"] == "not_sent"
    register.finish_completed(sending, http_status=200, body_status="complete")
    assert request_row(pg, sending.id)["status"] == "completed"
    third = register.plan("test_request", {})
    assert register.gate(third).decision == "allow"
    register.finish_transport_error(third, possibly_delivered=False)
    assert request_row(pg, third.id)["status"] == "transport_error"


def test_recovery_leaves_final_rows_of_a_stale_run_untouched(pg) -> None:  # noqa: F811
    """Only open rows of the stale run are recovered (7.1, step 8)."""
    source, run = stale_source_run(pg)
    final = sending_row(pg, source, run)
    raw_transport_error(pg, final, True)
    other = create_run(pg, source)
    other_open = plan_row(pg, source, other)
    final_before = request_row(pg, final)

    code, _ = fail_stale(pg)

    assert code == 0
    assert request_row(pg, final) == final_before
    assert request_row(pg, other_open)["status"] == "planned"  # another (live) run
    with pg() as db:
        assert db.execute(text("SELECT count(*) FROM external_api_requests "
                               "WHERE error_category = 'interrupted'")).scalar() == 0
        db.rollback()
