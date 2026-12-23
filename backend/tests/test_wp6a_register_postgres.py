"""WP6a.1 on real PostgreSQL (TEST_DATABASE_URL): ``FinishOutcome``
(N3-1 ... N3-6; D33, decision 136; D34, decision 144), the hook refusal
of ``interrupted`` inside a gate (HK-1; D34, decision 145), sealing of
the register (CG-9, register part; D33, decision 131) and the session
check used by control B (decision 146).

Implementation design 6.12.2, 6.12.7, 6.12.9, 6.12.11, 6.12.12.
"""

import logging

import pytest
from sqlalchemy import event, text

from app.ingestion.requests import FinishOutcome
from app.ingestion.requests import register as register_module
from app.ingestion.requests.decision import GateDecision
from app.ingestion.requests.errors import (
    RequestParameterInvalid,
    RequestPolicyInvariantError,
    RequestRegisterInvariantError,
    RequestRegisterSealed,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.policy import HookResult
from app.ingestion.requests.register import RequestHandle, RequestRegister
from ingestion_support import pg  # noqa: F401  (fixture)
from request_register_support import (
    SpyPolicy,
    count_requests,
    count_statements,
    make_register,
    raw_completed,
    raw_not_sent,
    raw_unknown,
    request_row,
    source_and_run,
)


def _allowed(register: RequestRegister) -> RequestHandle:
    handle = register.plan("probe", {})
    assert register.gate(handle).decision == "allow"
    return handle


def _writes(statements: list[str]) -> list[str]:
    return [s for s in statements
            if s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))]


FINISHERS = {
    "finish_completed": lambda r, h: r.finish_completed(h, http_status=200,
                                                        body_status="complete"),
    "finish_transport_error": lambda r, h: r.finish_transport_error(
        h, possibly_delivered=False, category="internal_error",
        summary="transport_not_started"),
    "finish_unknown": lambda r, h: r.finish_unknown(h, summary="RuntimeError"),
    "mark_not_sent": lambda r, h: r.mark_not_sent(h, category="internal_error"),
}


def _handle_for(register: RequestRegister, method: str) -> RequestHandle:
    return register.plan("probe", {}) if method == "mark_not_sent" else _allowed(register)


# --- N3-1: FINISHED ---------------------------------------------------------------


@pytest.mark.parametrize("method", sorted(FINISHERS))
def test_n3_1_normal_finish_returns_finished(pg, method) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _handle_for(register, method)
    outcome = FINISHERS[method](register, handle)
    assert outcome is FinishOutcome.FINISHED
    row = request_row(pg, handle.id)
    assert row["status"] == {"finish_completed": "completed",
                             "finish_transport_error": "transport_error",
                             "finish_unknown": "unknown",
                             "mark_not_sent": "not_sent"}[method]
    assert row["error_category"] != "interrupted"
    assert not register.unreliable and not register.in_transaction()


def test_n3_1_control_b_row_does_not_count(pg) -> None:  # noqa: F811
    """HY-4 at register level: the D19 row of a failed control B."""
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)
    FINISHERS["finish_transport_error"](register, handle)
    row = request_row(pg, handle.id)
    assert (row["status"], row["possibly_delivered"], row["error_category"],
            row["error_summary"]) == ("transport_error", False, "internal_error",
                                      "transport_not_started")
    with pg() as db:
        counted = db.execute(text(
            "SELECT count(*) FROM external_api_requests WHERE id = :id AND ("
            "status IN ('sending','completed','unknown') OR (status = 'transport_error' "
            "AND possibly_delivered))"), {"id": handle.id}).scalar_one()
    assert counted == 0


# --- N3-2: ALREADY_RECOVERED -------------------------------------------------------


@pytest.mark.parametrize("method", sorted(FINISHERS))
def test_n3_2_finish_after_recovery(pg, caplog, method) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _handle_for(register, method)
    (raw_not_sent if method == "mark_not_sent" else raw_unknown)(pg, handle.id, "interrupted")
    before = request_row(pg, handle.id)
    with caplog.at_level(logging.WARNING, logger="app.ingestion.requests"):
        outcome = FINISHERS[method](register, handle)
    assert outcome is FinishOutcome.ALREADY_RECOVERED
    assert request_row(pg, handle.id) == before
    assert any("already finalised by recovery" in r.getMessage() for r in caplog.records)
    assert not register.unreliable
    register.plan("probe", {})  # still usable


@pytest.mark.parametrize("category", ["unknown_error", "network", "internal_error"])
def test_n3_2_only_interrupted_proves_recovery(pg, category) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)
    raw_unknown(pg, handle.id, category)
    with pytest.raises(RequestRegisterInvariantError):
        register.finish_unknown(handle)
    assert register.unreliable


# --- N3-3: unexpected zero-row ------------------------------------------------------


@pytest.mark.parametrize("case", ["completed_row", "planned_row", "missing"])
def test_n3_3_unexpected_zero_row_is_an_invariant_error(pg, case) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    if case == "completed_row":
        handle = _allowed(register)
        raw_completed(pg, handle.id)
    elif case == "planned_row":
        handle = register.plan("probe", {})
    else:
        handle = RequestHandle(987654, "general", "probe")
    with pytest.raises(RequestRegisterInvariantError):
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert register.unreliable
    with count_statements(pg) as statements, pytest.raises(RequestRegisterUnavailable):
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert statements == []  # decision 115: no database access afterwards


# --- N3-4: database error ---------------------------------------------------------


def test_n3_4_database_error_is_an_exception(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)

    def broken(step, db):
        if step == "finish_completed:before_update":
            db.execute(text("SELECT * FROM table_that_does_not_exist"))

    register._step_hook = broken
    with pytest.raises(RequestRegisterUnavailable) as raised:
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert not isinstance(raised.value, RequestRegisterInvariantError)
    assert register.unreliable
    assert request_row(pg, handle.id)["status"] == "sending"  # rolled back


# --- N3-5: uncertain commit -----------------------------------------------------------


def test_n3_5_uncertain_commit_is_unavailable(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)

    def raise_after_commit(session):
        event.remove(register._session, "after_commit", raise_after_commit)
        raise ConnectionError("commit acknowledgement lost")

    event.listen(register._session, "after_commit", raise_after_commit)
    with pytest.raises(RequestRegisterUnavailable, match="uncertain"):
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert register.unreliable
    with pytest.raises(RequestRegisterUnavailable):
        register.finish_unknown(handle)


# --- N3-6: RG-10, RG-11 unchanged (they live in test_request_register_postgres.py) --


def test_n3_6_reserved_category_still_refused_before_database(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)
    with count_statements(pg) as statements:
        for call in (
            lambda: register.finish_completed(handle, http_status=200,
                                              body_status="complete", category="interrupted"),
            lambda: register.finish_transport_error(handle, possibly_delivered=True,
                                                    category="interrupted"),
            lambda: register.mark_not_sent(handle, category="interrupted"),
        ):
            with pytest.raises(RequestParameterInvalid):
                call()
    assert statements == []
    assert not register.unreliable


# --- HK-1: a hook cannot produce interrupted (decision 145) -----------------------------


class InterruptedHook(SpyPolicy):
    def extra_refusal(self, db, request, now):
        self._record("extra_refusal", now, db)
        return HookResult("refused", "auth_blocked", "interrupted")


def test_hk1_gate_with_an_interrupted_hook_writes_nothing(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, InterruptedHook())
    handle = register.plan("probe", {})
    with count_statements(pg) as statements, pytest.raises(ValueError, match="recovery"):
        register.gate(handle)
    assert _writes(statements) == []  # refused before any write of the gate
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("planned", None)
    assert not register.unreliable and not register.in_transaction()
    # The register stays usable: the planned row can be closed normally.
    assert register.mark_not_sent(handle, category="internal_error") is FinishOutcome.FINISHED


def test_hk1_no_path_of_the_register_writes_interrupted(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    for method in sorted(FINISHERS):
        FINISHERS[method](register, _handle_for(register, method))
    with pg() as db:
        assert db.execute(text(
            "SELECT count(*) FROM external_api_requests WHERE error_category = "
            "'interrupted'")).scalar_one() == 0


# --- F-04: interrupted is refused at processing time too (decisions 129, 145) -----------


class _UncheckedResult(HookResult):
    """A subclass that skips the construction-time validation."""

    def __post_init__(self) -> None:
        pass


def _manipulated_result() -> HookResult:
    result = HookResult("refused", "auth_blocked", "network")
    object.__setattr__(result, "error_category", "interrupted")  # after construction
    return result


class _BadResultPolicy(SpyPolicy):
    def __init__(self, make_result):
        super().__init__()
        self._make_result = make_result

    def extra_refusal(self, db, request, now):
        self._record("extra_refusal", now, db)
        return self._make_result()


def _assert_nothing_written_and_usable(pg, register, handle, statements) -> None:  # noqa: F811
    assert _writes(statements) == []                    # the gate wrote nothing
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("planned", None)
    assert not register.unreliable and not register.in_transaction()  # known rollback
    with pg() as db:
        assert db.execute(text(
            "SELECT count(*) FROM external_api_requests WHERE error_category = "
            "'interrupted'")).scalar_one() == 0
    # Still usable: the planned row is closed normally.
    assert register.mark_not_sent(handle, category="internal_error") is FinishOutcome.FINISHED


@pytest.mark.parametrize("make_result", [
    lambda: _UncheckedResult("refused", "auth_blocked", "interrupted"),
    lambda: _UncheckedResult("allowed"),
    _manipulated_result,
], ids=["subclass_interrupted", "subclass_allowed", "manipulated_after_construction"])
def test_f04_hook_result_is_rechecked_when_processed(pg, make_result) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, _BadResultPolicy(make_result))
    handle = register.plan("probe", {})
    with count_statements(pg) as statements, pytest.raises(RequestPolicyInvariantError):
        register.gate(handle)
    _assert_nothing_written_and_usable(pg, register, handle, statements)


def test_f04_refusal_write_never_writes_interrupted(pg, monkeypatch) -> None:  # noqa: F811
    """Whatever produced the decision, ``_write_refusal`` refuses the
    recovery category before its update."""
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    monkeypatch.setattr(register_module, "decide", lambda now, facts: GateDecision(
        "refuse", "auth_blocked", "interrupted", now=now))
    with count_statements(pg) as statements, pytest.raises(RequestPolicyInvariantError):
        register.gate(handle)
    monkeypatch.undo()
    _assert_nothing_written_and_usable(pg, register, handle, statements)


def test_f04_a_valid_hook_refusal_is_still_written(pg) -> None:  # noqa: F811
    """Regression: an ordinary refused ``HookResult`` keeps working."""
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, _BadResultPolicy(
        lambda: HookResult("refused", "auth_blocked", "authentication")))
    handle = register.plan("probe", {})
    with pytest.raises(register_module.RequestGateRefused):
        register.gate(handle)
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "authentication")


# --- CG-9 (register part) and the control-B session check ---------------------------


def test_cg9_plan_after_seal_is_refused_in_process(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    planned = register.plan("probe", {})
    sending = _allowed(register)
    register.seal()
    assert register.sealed
    with count_statements(pg) as statements, pytest.raises(RequestRegisterSealed):
        register.plan("probe", {})
    assert statements == []
    assert count_requests(pg, run) == 2
    assert not register.unreliable
    # Handles planned before the seal can still be finalised.
    assert register.finish_completed(sending, http_status=200,
                                     body_status="complete") is FinishOutcome.FINISHED
    assert register.mark_not_sent(planned, category="internal_error") is FinishOutcome.FINISHED


def test_register_session_is_outside_a_transaction_after_each_operation(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    assert not register.in_transaction()
    handle = register.plan("probe", {})
    assert not register.in_transaction()
    register.gate(handle)
    assert not register.in_transaction()
    register.finish_completed(handle, http_status=200, body_status="complete")
    assert not register.in_transaction()
    register._session.execute(text("SELECT 1"))  # an autobegun transaction is seen
    assert register.in_transaction()
    register._session.rollback()
