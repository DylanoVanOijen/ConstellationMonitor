"""WP6a.2 on real PostgreSQL (TEST_DATABASE_URL): the terminal transition
guard for completion and failure (implementation design 6.12.1-6.12.6,
6.12.12; D33, decisions 131-135; D34, decisions 141-143).

Setup as in 6.12.12: scope S without windows (``test_scope``), sources
in S, a ``running`` run with a fresh heartbeat, a short lock timeout,
the step hooks of 6.12.3 and waits proven with ``wait_until_lock_waiter``
(``pg_stat_activity``). No HTTP: the gate stands for the request that
would be sent, and a ``sending`` commit is what the invariant forbids.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.ingestion.requests.errors import RequestGateRefused
from app.ingestion.requests.policy import ScopeRequestPolicy
from app.ingestion.requests.recovery import STEP_BEFORE_COMMIT
from app.ingestion.requests.run_termination import (
    COMPLETED,
    FAILED,
    LOCK_TIMEOUT,
    NOT_RUNNING,
    OPEN_REQUESTS,
    STEP_COMPLETION_AFTER_CHECK,
    STEP_FAILURE_AFTER_SCOPE_LOCK,
    STEP_FAILURE_BEFORE_COMMIT,
    TerminalTransitionGuard,
)
from app.schemas.ingestion import ImportRunCompletion, ImportRunFailure
from app.services.ingestion_service import ImportRunService
from ingestion_support import pg  # noqa: F401  (fixture)
from recovery_support import STALE_AGE, recover
from request_register_support import (
    Pause,
    count_statements,
    create_run,
    create_source,
    end_run,
    hold_scope_lock,
    make_register,
    request_row,
    execute,
    run_row,
    source_and_run,
    wait_until_lock_waiter,
)

L = timedelta(seconds=2)
SCOPE_LOCK = "FROM external_api_account_scopes"
COMPLETION = ImportRunCompletion(status="completed")
DEADLOCK = "40P01"


def guard(pg, run_id, *, step_hook=None, lock_timeout=L, session=None):  # noqa: F811
    return TerminalTransitionGuard(session if session is not None else pg(), run_id,
                                   lock_timeout=lock_timeout, step_hook=step_hook)


def complete(pg, run_id, **kw):  # noqa: F811
    g = guard(pg, run_id, **kw)
    try:
        return g.complete(COMPLETION)
    finally:
        g._db.close()


def fail(pg, run_id, category="source_error", summary="Launch Library 2 answered HTTP 503",  # noqa: F811
         **kw):
    g = guard(pg, run_id, **kw)
    try:
        return g.fail(category, summary)
    finally:
        g._db.close()


def gate_outcome(register, handle) -> str:
    try:
        register.gate(handle)
    except RequestGateRefused as refusal:
        return f"refused:{refusal.reason}:{refusal.error_category}"
    return "allow"


@pytest.fixture
def pool():
    with ThreadPoolExecutor(max_workers=4) as executor:
        yield executor


# --- CG-1, CG-1n: gate versus completion -------------------------------------------------


def test_cg1_gate_after_the_guard_refuses(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    pause = Pause(STEP_COMPLETION_AFTER_CHECK)
    completion = pool.submit(complete, pg, run, step_hook=pause)
    pause.wait_reached(completion)
    # Planned after the check (the accepted window of 6.12.1, CG-1b-ii): a
    # row planned before it would be an open request (CG-1b-i).
    handle = register.plan("probe", {})
    gate = pool.submit(gate_outcome, register, handle)
    wait_until_lock_waiter(pg, SCOPE_LOCK, gate)        # the gate waits for L-scope
    pause.release.set()
    assert completion.result(10).outcome == COMPLETED
    assert gate.result(10) == "refused:import_run_not_running:internal_error"
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "internal_error")
    assert row["sending_started_at"] is None              # never sending: no HTTP possible
    assert run_row(pg, run)["status"] == "completed"


def test_cg1n_raw_completion_without_scope_lock_lets_the_gate_send(pg, pool) -> None:  # noqa: F811
    """Negative control: a completion that takes only the run row (raw
    SQL) does not wait for the gate's L-scope; the gate then commits
    ``sending`` for a completed run."""
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    pause = Pause("gate:before_update")
    register._step_hook = pause
    gate = pool.submit(gate_outcome, register, handle)
    pause.wait_reached(gate)
    end_run(pg, run, "completed")                         # returns: it did not wait
    pause.release.set()
    assert gate.result(10) == "allow"
    assert request_row(pg, handle.id)["status"] == "sending"
    assert run_row(pg, run)["status"] == "completed"


# --- CG-1b: rows planned before and after the check -----------------------------------------


def test_cg1b_i_planned_row_before_the_check_fails_the_run(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    register.plan("probe", {})
    result = complete(pg, run)
    assert (result.outcome, result.planned, result.sending) == (OPEN_REQUESTS, 1, 0)
    stored = run_row(pg, run)
    assert (stored["status"], stored["error_category"], stored["error_summary"]) == (
        "failed", "internal_error", "open_requests_at_completion: planned=1 sending=0")


def test_cg1b_ii_row_planned_after_the_check_is_the_accepted_window(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    pause = Pause(STEP_COMPLETION_AFTER_CHECK)
    completion = pool.submit(complete, pg, run, step_hook=pause)
    pause.wait_reached(completion)
    handle = register.plan("probe", {})                   # plan takes no scope lock
    pause.release.set()
    assert completion.result(10).outcome == COMPLETED
    assert request_row(pg, handle.id)["status"] == "planned"
    # It never becomes sending: the gate refuses for the completed run.
    assert gate_outcome(register, handle) == "refused:import_run_not_running:internal_error"


# --- CG-2, CG-3, CG-4 -------------------------------------------------------------------


def test_cg2_gate_commits_sending_before_the_guard(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    pause = Pause("gate:after_update")
    register._step_hook = pause
    gate = pool.submit(gate_outcome, register, handle)
    pause.wait_reached(gate)
    completion = pool.submit(complete, pg, run)
    wait_until_lock_waiter(pg, SCOPE_LOCK, completion)
    pause.release.set()
    assert gate.result(10) == "allow"
    result = completion.result(10)
    assert (result.outcome, result.sending) == (OPEN_REQUESTS, 1)
    assert run_row(pg, run)["error_summary"] == (
        "open_requests_at_completion: planned=0 sending=1")
    assert request_row(pg, handle.id)["status"] == "sending"  # never not_sent


def test_cg3a_finalisation_before_the_guard(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    register.gate(handle)
    pause = Pause("finish_completed:before_update")
    register._step_hook = pause
    finish = pool.submit(register.finish_completed, handle, http_status=200,
                         body_status="complete")
    pause.wait_reached(finish)
    completion = pool.submit(complete, pg, run)
    wait_until_lock_waiter(pg, SCOPE_LOCK, completion)
    pause.release.set()
    assert finish.result(10).value == "finished"
    assert completion.result(10).outcome == COMPLETED


def test_cg3b_guard_before_the_finalisation(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    register.gate(handle)
    pause = Pause(STEP_COMPLETION_AFTER_CHECK)
    completion = pool.submit(complete, pg, run, step_hook=pause)
    pause.wait_reached(completion)
    finish = pool.submit(register.finish_completed, handle, http_status=200,
                         body_status="complete")
    wait_until_lock_waiter(pg, SCOPE_LOCK, finish)
    pause.release.set()
    assert completion.result(10).outcome == OPEN_REQUESTS  # the row was still sending
    assert finish.result(10).value == "finished"           # the finalisation still lands
    assert request_row(pg, handle.id)["status"] == "completed"


def test_cg4_two_guards_of_one_run(pg, pool) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    pause = Pause(STEP_COMPLETION_AFTER_CHECK)
    first = pool.submit(complete, pg, run, step_hook=pause)
    pause.wait_reached(first)
    second = pool.submit(complete, pg, run)
    wait_until_lock_waiter(pg, SCOPE_LOCK, second)
    pause.release.set()
    assert first.result(10).outcome == COMPLETED
    result = second.result(10)
    assert (result.outcome, result.run_status) == (NOT_RUNNING, "completed")


# --- CG-5, TT-4: guard versus fail-stale, both orders -------------------------------------


def _stale_run(pg):  # noqa: F811
    source = create_source(pg)
    return source, create_run(pg, source, STALE_AGE)


@pytest.mark.parametrize("transition", ["completion", "failure"])
def test_cg5a_tt4a_guard_first_then_fail_stale(pg, pool, transition) -> None:  # noqa: F811
    _, run = _stale_run(pg)
    step = STEP_COMPLETION_AFTER_CHECK if transition == "completion" else STEP_FAILURE_BEFORE_COMMIT
    pause = Pause(step)
    call = complete if transition == "completion" else fail
    first = pool.submit(call, pg, run, step_hook=pause)
    pause.wait_reached(first)
    recovery = pool.submit(recover, pg)
    wait_until_lock_waiter(pg, SCOPE_LOCK, recovery)
    pause.release.set()
    assert first.result(10).outcome == (COMPLETED if transition == "completion" else FAILED)
    report = recovery.result(10)
    assert [c.run_id for c in report.not_running] == [run] and report.recovered == []
    stored = run_row(pg, run)
    if transition == "failure":
        assert (stored["status"], stored["error_category"]) == ("failed", "source_error")


@pytest.mark.parametrize("transition", ["completion", "failure"])
def test_cg5b_tt4b_fail_stale_first_then_guard(pg, pool, transition) -> None:  # noqa: F811
    _, run = _stale_run(pg)
    pause = Pause(STEP_BEFORE_COMMIT)
    recovery = pool.submit(recover, pg, step_hook=pause)
    pause.wait_reached(recovery)
    call = complete if transition == "completion" else fail
    second = pool.submit(call, pg, run)
    wait_until_lock_waiter(pg, SCOPE_LOCK, second)
    pause.release.set()
    assert [r.run_id for r in recovery.result(10).recovered] == [run]
    result = second.result(10)
    assert (result.outcome, result.run_status) == (NOT_RUNNING, "failed")
    assert run_row(pg, run)["error_category"] == "interrupted"


# --- CG-7, TT-5: lock timeout ------------------------------------------------------------


@pytest.mark.parametrize("transition", ["completion", "failure"])
def test_cg7_tt5_lock_timeout_rolls_back_and_leaves_the_run_running(pg, transition) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    before = run_row(pg, run)
    holder = hold_scope_lock(pg)
    session = pg()
    try:
        g = guard(pg, run, lock_timeout=timedelta(seconds=1), session=session)
        with count_statements(pg) as statements:        # opened after the holder's lock
            started = time.monotonic()
            result = (g.complete(COMPLETION) if transition == "completion"
                      else g.fail("source_error", "original"))
            elapsed = time.monotonic() - started
        assert not session.in_transaction()                # fully rolled back
    finally:
        holder.rollback()
        holder.close()
        session.close()
    assert result.outcome == LOCK_TIMEOUT
    # F-03: exactly one attempt. One lock timeout set, one scope-lock
    # statement (the one that timed out), never the run lock, never a
    # write: no retry and no run-only fallback transaction.
    upper = [stmt.upper() for stmt in statements]
    assert sum("SET_CONFIG('LOCK_TIMEOUT'" in stmt for stmt in upper) == 1
    assert sum("EXTERNAL_API_ACCOUNT_SCOPES" in stmt and "FOR UPDATE" in stmt
               for stmt in upper) == 1
    assert not any("FROM IMPORT_RUNS" in stmt and "FOR NO KEY UPDATE" in stmt
                   for stmt in upper)
    assert not any(stmt.lstrip().startswith(("UPDATE", "INSERT", "DELETE")) for stmt in upper)
    # Secondary, generous bound: one wait of L (1 s), not two.
    assert 0.9 <= elapsed < 1.9
    after = run_row(pg, run)
    assert after == before                                  # nothing written, still running
    assert after["status"] == "running"


# --- CG-8: lock modes -----------------------------------------------------------------


def _nowait(pg, sql: str, **params) -> str:  # noqa: F811
    with pg() as db:
        try:
            db.execute(text(sql), params)
            return "ok"
        except DBAPIError as exc:
            return exc.orig.sqlstate
        finally:
            db.rollback()


@pytest.mark.parametrize("step", [STEP_COMPLETION_AFTER_CHECK, STEP_FAILURE_BEFORE_COMMIT])
def test_cg8_lock_modes_of_the_guard(pg, pool, step) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    pause = Pause(step)
    call = complete if step == STEP_COMPLETION_AFTER_CHECK else fail
    future = pool.submit(call, pg, run, step_hook=pause)
    pause.wait_reached(future)
    try:
        scope = "SELECT id FROM external_api_account_scopes WHERE key = 'test_scope'"
        assert _nowait(pg, scope + " FOR KEY SHARE NOWAIT") == "55P03"   # FOR UPDATE held
        row = "SELECT id FROM import_runs WHERE id = :id"
        assert _nowait(pg, row + " FOR KEY SHARE NOWAIT", id=run) == "ok"   # NO KEY UPDATE
        assert _nowait(pg, row + " FOR SHARE NOWAIT", id=run) == "55P03"
    finally:
        pause.release.set()
    future.result(10)


# --- TT-1, TT-1n, TT-2: gate versus failure ----------------------------------------------


def test_tt1_gate_wins_failure_waits_and_backstop_recovers(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    pause = Pause("gate:after_update")
    register._step_hook = pause
    gate = pool.submit(gate_outcome, register, handle)
    pause.wait_reached(gate)
    failure = pool.submit(fail, pg, run)
    wait_until_lock_waiter(pg, SCOPE_LOCK, failure)          # the failure waits for L-scope
    pause.release.set()
    assert gate.result(10) == "allow"
    assert failure.result(10).outcome == FAILED
    stored = run_row(pg, run)
    assert (stored["status"], stored["error_category"]) == ("failed", "source_error")
    assert request_row(pg, handle.id)["status"] == "sending"  # stays conservative
    report = recover(pg)                                       # the backstop
    assert sum(result.unknown for result in report.backstop) == 1
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("unknown", "interrupted")


def test_tt1n_run_only_failure_does_not_wait_for_the_gate(pg, pool) -> None:  # noqa: F811
    """Negative control (O-46): a failure with the run row only (raw
    SQL) does not wait for the gate's L-scope, and the gate commits
    ``sending`` after ``failed``."""
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    pause = Pause("gate:after_update")
    register._step_hook = pause
    gate = pool.submit(gate_outcome, register, handle)
    pause.wait_reached(gate)
    end_run(pg, run, "failed")                                 # returns without waiting
    assert run_row(pg, run)["status"] == "failed"
    pause.release.set()
    assert gate.result(10) == "allow"
    assert request_row(pg, handle.id)["status"] == "sending"


def test_tt2_failure_wins_gate_waits_and_refuses(pg, pool) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    pause = Pause(STEP_FAILURE_BEFORE_COMMIT)
    failure = pool.submit(fail, pg, run, step_hook=pause)
    pause.wait_reached(failure)
    gate = pool.submit(gate_outcome, register, handle)
    wait_until_lock_waiter(pg, SCOPE_LOCK, gate)
    pause.release.set()
    assert failure.result(10).outcome == FAILED
    assert gate.result(10) == "refused:import_run_not_running:internal_error"
    assert request_row(pg, handle.id)["sending_started_at"] is None


# --- TT-3: completion versus failure of one run -----------------------------------------


@pytest.mark.parametrize("first_kind", ["completion", "failure"])
def test_tt3_one_terminal_transition(pg, pool, first_kind) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    step = STEP_COMPLETION_AFTER_CHECK if first_kind == "completion" else STEP_FAILURE_BEFORE_COMMIT
    pause = Pause(step)
    first_call, second_call = (complete, fail) if first_kind == "completion" else (fail, complete)
    first = pool.submit(first_call, pg, run, step_hook=pause)
    pause.wait_reached(first)
    second = pool.submit(second_call, pg, run)
    wait_until_lock_waiter(pg, SCOPE_LOCK, second)
    pause.release.set()
    assert first.result(10).outcome == (COMPLETED if first_kind == "completion" else FAILED)
    result = second.result(10)
    expected_status = "completed" if first_kind == "completion" else "failed"
    assert (result.outcome, result.run_status) == (NOT_RUNNING, expected_status)
    assert run_row(pg, run)["status"] == expected_status


# --- TT-6 / CG-6: two sources of one scope, a gate and recovery together ------------------


def test_tt6_cg6_concurrent_transitions_in_one_scope_without_deadlock(pg, pool) -> None:  # noqa: F811
    x, run_x = source_and_run(pg, key="source_x")
    y, run_y = source_and_run(pg, key="source_y")
    z, run_z = source_and_run(pg, key="source_z")
    stale_source = create_source(pg, "source_stale")
    stale_run = create_run(pg, stale_source, STALE_AGE)
    register_z = make_register(pg, z, run_z)
    handle_z = register_z.plan("probe", {})
    start = threading.Barrier(4)

    def together(call):
        start.wait(10)
        return call()

    futures = [
        pool.submit(together, lambda: complete(pg, run_x)),
        pool.submit(together, lambda: fail(pg, run_y)),
        pool.submit(together, lambda: gate_outcome(register_z, handle_z)),
        pool.submit(together, lambda: recover(pg)),
    ]
    results = [future.result(30) for future in futures]
    assert results[0].outcome == COMPLETED and results[1].outcome == FAILED
    assert results[2] == "allow"
    assert [r.run_id for r in results[3].recovered] == [stale_run]
    for result in results[:2]:
        assert result.error_type is None  # no 40P01 or other error
    assert run_row(pg, run_z)["status"] == "running"


def test_tt6_repeated(pg, pool) -> None:  # noqa: F811
    """The same race, repeated: never a deadlock or an error. Each round has
    its own scope (x and y share it): a gate that won a round leaves a
    ``sending`` row of a failed run, which rightly makes every later gate
    of that scope refuse with ``unresolved_request`` (D13) until recovery."""
    for round_ in range(5):
        scope = f"tt6_scope_{round_}"     # test data in the isolated schema only
        execute(pg, "INSERT INTO external_api_account_scopes (key, name) "
                    "VALUES (:key, :key)", key=scope)
        x, run_x = source_and_run(pg, key=f"rx_{round_}", scope=scope)
        y, run_y = source_and_run(pg, key=f"ry_{round_}", scope=scope)
        register_y = make_register(pg, y, run_y,
                                   scope_policies={scope: ScopeRequestPolicy()})
        handle = register_y.plan("probe", {})
        start = threading.Barrier(3)

        def together(call, start=start):
            start.wait(10)
            return call()

        outcomes = [f.result(30) for f in (
            pool.submit(together, lambda run_x=run_x: complete(pg, run_x)),
            pool.submit(together, lambda run_y=run_y: fail(pg, run_y)),
            pool.submit(together, lambda r=register_y, h=handle: gate_outcome(r, h)),
        )]
        assert outcomes[0].outcome == COMPLETED and outcomes[1].outcome == FAILED
        # The gate either won (row sending, run then failed) or lost (refused).
        assert outcomes[2] in ("allow", "refused:import_run_not_running:internal_error")
        status = request_row(pg, handle.id)["status"]
        assert status == ("sending" if outcomes[2] == "allow" else "not_sent")


# --- TT-7: original category and safe summary ---------------------------------------------


def test_tt7_failure_keeps_category_and_safe_summary(pg) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    secret = "token=abcdef0123456789abcdef"
    result = fail(pg, run, "authentication",
                  f"Launch Library 2 refused the credentials (HTTP 401) {secret}")
    assert result.outcome == FAILED
    stored = run_row(pg, run)
    assert stored["error_category"] == "authentication"
    assert "Launch Library 2 refused the credentials (HTTP 401)" in stored["error_summary"]
    assert "abcdef0123456789abcdef" not in stored["error_summary"]   # redacted


def test_tt7_failure_writes_no_request_row(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    planned = register.plan("probe", {})
    sending = register.plan("probe", {})
    register.gate(sending)
    assert fail(pg, run).outcome == FAILED
    assert request_row(pg, planned.id)["status"] == "planned"
    assert request_row(pg, sending.id)["status"] == "sending"


def test_tt7_failure_of_an_ended_run_writes_nothing(pg) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    end_run(pg, run, "completed")
    before = run_row(pg, run)
    result = fail(pg, run)
    assert (result.outcome, result.run_status) == (NOT_RUNNING, "completed")
    assert run_row(pg, run) == before


# --- TT-8: pending -> failed stays allowed (limited exception) ----------------------------


def test_tt8_pending_to_failed_remains_allowed(pg) -> None:  # noqa: F811
    source = create_source(pg)
    with pg() as db, db.begin():
        run = db.execute(text(
            "INSERT INTO import_runs (external_data_source_id, attempt, status, "
            "trigger_type) VALUES (:s, 1, 'pending', 'manual') RETURNING id"),
            {"s": source}).scalar_one()
    with pg() as db, db.begin():
        ImportRunService(db).fail_import_run(run, ImportRunFailure(
            error_category="internal_error", error_summary="never started"))
    assert run_row(pg, run)["status"] == "failed"
    # The gate admits only running runs (decision 99): a pending run's
    # request is refused.
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    assert gate_outcome(register, handle).startswith("refused:import_run_not_running")


def test_failure_after_scope_lock_step_exists(pg, pool) -> None:  # noqa: F811
    _, run = source_and_run(pg)
    pause = Pause(STEP_FAILURE_AFTER_SCOPE_LOCK)
    future = pool.submit(fail, pg, run, step_hook=pause)
    pause.wait_reached(future)
    pause.release.set()
    assert future.result(10).outcome == FAILED
