"""WP4 of phase 3.5.3: the request register on real PostgreSQL
(TEST_DATABASE_URL).

Proofs (docs/phase-3-5-3-implementation-design.md, sections 5.1-5.3,
5.5, 6.5, 6.6 and 12.2):

* RG-1 ... RG-5, RG-7 ... RG-15 (12.2.2; RG-6 is a unit test in
  ``test_request_decision.py``);
* PG-R12 ... PG-R14 (12.2) and PG-U1 ... PG-U8 (6.6).

No HTTP request, no importer: a test policy and test ``ScopeRequestPolicy``
entries are used where a hook or window is needed (D28 decision 109).
"""

import logging
import time
from datetime import timedelta

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from app.config import Settings
from app.ingestion.requests import register as register_module
from app.ingestion.requests.errors import (
    RequestGateRefused,
    RequestParameterError,
    RequestParameterInvalid,
    RequestParameterNotAllowed,
    RequestRegisterConfigurationError,
    RequestRegisterInvariantError,
    RequestRegisterLockTimeout,
    RequestRegisterUnavailable,
    SensitiveRequestParameter,
)
from app.ingestion.requests.policy import (
    AccountWindow,
    LL2RequestPolicy,
    ScopeRequestPolicy,
    refused,
)
from app.ingestion.requests.register import RequestHandle, RequestRegister
from app.services.errors import ServiceValidationError
from ingestion_support import pg  # noqa: F401  (fixture)
from request_register_support import (
    NO_WINDOW_SCOPES,
    SHORT_LOCK_TIMEOUT,
    STALE_AFTER,
    SpyPolicy,
    count_requests,
    count_statements,
    create_run,
    create_run_without_heartbeat,
    create_source,
    end_run,
    execute,
    hold_scope_lock,
    make_register,
    raw_completed,
    raw_not_sent,
    raw_sending,
    raw_transport_error,
    raw_unknown,
    request_row,
    run_row,
    scalar,
    source_and_run,
    window_scopes,
)

FALLBACK = "error_summary_redaction_failed"


def _updates(statements: list[str]) -> list[str]:
    return [s for s in statements if s.lstrip().upper().startswith("UPDATE EXTERNAL_API_REQUESTS")]


def _writes(statements: list[str]) -> list[str]:
    return [s for s in statements
            if s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))]


def _allowed(register: RequestRegister, request_type: str = "probe") -> RequestHandle:
    handle = register.plan(request_type, {})
    assert register.gate(handle).decision == "allow"
    return handle


# --- RG-1 -----------------------------------------------------------------------


def test_rg1_defer_reevaluates_the_same_row(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, scope_policies=window_scopes(1.5, 1))
    first = _allowed(register)
    register.finish_completed(first, http_status=200, body_status="complete")
    second = register.plan("probe", {})

    deferred = register.gate(second)
    assert deferred.decision == "defer"
    assert timedelta(0) < deferred.wait <= timedelta(seconds=1.5)
    assert deferred.until == request_row(pg, first.id)["sending_started_at"] + timedelta(seconds=1.5)
    assert request_row(pg, second.id)["status"] == "planned"

    time.sleep(deferred.wait.total_seconds() + 0.05)
    allowed = register.gate(second)
    assert allowed.decision == "allow"
    assert count_requests(pg, run) == 2
    row = request_row(pg, second.id)
    assert row["status"] == "sending"
    assert (row["retry_of_request_id"], row["retry_reason"]) == (None, None)


# --- RG-2 -----------------------------------------------------------------------


def test_rg2_safe_stop_without_database_access(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    sending = _allowed(register)
    planned = register.plan("probe", {})
    holder = hold_scope_lock(pg)
    try:
        with pytest.raises(RequestRegisterLockTimeout):
            register.gate(planned)
    finally:
        holder.rollback()
        holder.close()
    assert register.unreliable

    with count_statements(pg) as statements:
        calls = [
            lambda: register.plan("probe", {}),
            lambda: register.gate(planned),
            lambda: register.finish_completed(sending, http_status=200,
                                              body_status="complete"),
            lambda: register.finish_transport_error(sending, possibly_delivered=False),
            lambda: register.finish_unknown(sending),
            lambda: register.mark_not_sent(planned, category="internal_error"),
        ]
        for call in calls:
            with pytest.raises(RequestRegisterUnavailable) as raised:
                call()
            assert raised.value.summary == "request_register_unreliable"
    assert statements == []


# --- RG-3, RG-4 -----------------------------------------------------------------


def _fail_after_commit(register: RequestRegister) -> None:
    def raise_after_commit(session):
        event.remove(register._session, "after_commit", raise_after_commit)
        raise ConnectionError("commit acknowledgement lost")
    event.listen(register._session, "after_commit", raise_after_commit)


def test_rg3_uncertain_gate_commit(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, scope_policies=window_scopes(600, 5))
    handle = register.plan("probe", {})
    _fail_after_commit(register)
    with pytest.raises(RequestRegisterUnavailable) as raised:
        register.gate(handle)
    assert type(raised.value) is RequestRegisterUnavailable
    assert register.unreliable
    assert request_row(pg, handle.id)["status"] == "sending"
    # the row counts (PG-R12 predicate)
    assert scalar(pg, "SELECT count(*) FROM external_api_requests WHERE id = :id AND "
                      f"({register_module.COUNTING_PREDICATE_SQL})", id=handle.id) == 1


def test_rg4_uncertain_plan_commit(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    _fail_after_commit(register)
    with pytest.raises(RequestRegisterUnavailable):
        register.plan("probe", {})
    assert register.unreliable
    assert scalar(pg, "SELECT array_agg(status) FROM external_api_requests") == ["planned"]
    with count_statements(pg) as statements, pytest.raises(RequestRegisterUnavailable):
        register.gate(RequestHandle(1, "general", "probe"))
    assert statements == []


# --- RG-5 -----------------------------------------------------------------------


def _setting_on_backend(pg, pid: int) -> tuple[str, str]:  # noqa: F811
    """(setting, reset_val) of lock_timeout on the pooled connection whose
    backend is ``pid``."""
    engine = pg.kw["bind"]
    held = []
    try:
        for _ in range(engine.pool.checkedin()):
            connection = engine.connect()
            held.append(connection)
            if connection.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid:
                row = connection.execute(text(
                    "SELECT setting, reset_val FROM pg_settings WHERE name = 'lock_timeout'"
                )).one()
                connection.rollback()
                return row.setting, row.reset_val
            connection.rollback()
    finally:
        for connection in held:
            connection.close()
    pytest.fail(f"pooled connection of backend {pid} not found")


def test_rg5_lock_timeout_is_transaction_local(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, lock_timeout=timedelta(seconds=7))
    seen: list[tuple[int, str]] = []

    def record(step, db):
        if step == "plan:after_insert":
            seen.append(db.execute(text(
                "SELECT pg_backend_pid(), (SELECT setting FROM pg_settings "
                "WHERE name = 'lock_timeout')")).one())

    register._step_hook = record
    register.plan("probe", {})
    pid, inside = seen[-1]
    assert inside == "7000"
    setting, default = _setting_on_backend(pg, pid)
    assert setting == default and setting != "7000"

    # after a known rollback (an exception inside the transaction)
    def fail(step, db):
        record(step, db)
        raise RuntimeError("injected failure inside the transaction")

    register._step_hook = fail
    with pytest.raises(RuntimeError):
        register.plan("probe", {})
    assert not register.unreliable
    pid, inside = seen[-1]
    assert inside == "7000"
    setting, default = _setting_on_backend(pg, pid)
    assert setting == default and setting != "7000"
    assert count_requests(pg, run) == 1


# --- RG-7 -----------------------------------------------------------------------


@pytest.mark.parametrize("scope, registry", [
    ("test_scope", None),          # no entry in the real registry
    ("spacetrack", None),          # WP8 entry not present yet
    ("test_scope", {"other_scope": ScopeRequestPolicy()}),
    ("test_scope", {"test_scope": ScopeRequestPolicy(
        windows=(AccountWindow(timedelta(seconds=60), 0),))}),
    ("test_scope", {"test_scope": ScopeRequestPolicy(
        windows=(AccountWindow(timedelta(0), 1),))}),
])
def test_rg7_registry_configuration_error(pg, scope, registry) -> None:  # noqa: F811
    source, run = source_and_run(pg, scope=scope)
    kwargs = {} if registry is None else {"scope_policies": registry}
    with count_statements(pg) as statements:
        with pytest.raises(RequestRegisterConfigurationError) as raised:
            RequestRegister(pg, source, run, SpyPolicy(), stale_after=STALE_AFTER,
                            lock_timeout=timedelta(seconds=10), **kwargs)
    assert not isinstance(raised.value, RequestRegisterUnavailable)
    assert raised.value.error_category == "configuration"
    assert _writes(statements) == []
    assert count_requests(pg) == 0


def test_rg7_ll2_scope_is_registered(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg, scope="launch_library_2_production")
    register = RequestRegister.from_settings(
        pg, source, run, LL2RequestPolicy(),
        settings=Settings.from_env({"APP_ENV": "test"}))
    assert register.account_scope_key == "launch_library_2_production"
    assert register._lock_timeout_ms == 10_000
    register.close()


# --- RG-8, RG-9 -----------------------------------------------------------------


@pytest.mark.parametrize("final", ["not_sent", "unknown"])
def test_rg8_gate_after_recovery(pg, final) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    if final == "not_sent":
        raw_not_sent(pg, handle.id, "interrupted")
    else:
        raw_sending(pg, handle.id)
        raw_unknown(pg, handle.id, "interrupted")
    before = request_row(pg, handle.id)
    with pytest.raises(RequestRegisterUnavailable) as raised:
        register.gate(handle)
    assert not isinstance(raised.value, RequestRegisterInvariantError)
    assert raised.value.summary == "request_already_recovered"
    assert request_row(pg, handle.id) == before
    assert register.unreliable


@pytest.mark.parametrize("state", ["sending", "completed", "not_sent", "missing",
                                   "other_run"])
def test_rg9_gate_invariant(pg, state) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    if state == "sending":
        raw_sending(pg, handle.id)
    elif state == "completed":
        raw_sending(pg, handle.id)
        raw_completed(pg, handle.id)
    elif state == "not_sent":
        raw_not_sent(pg, handle.id, "rate_limit")
    elif state == "missing":
        handle = RequestHandle(handle.id + 1000, handle.request_class, handle.request_type)
    else:
        other_run = create_run(pg, source)
        handle = make_register(pg, source, other_run).plan("probe", {})
    before = request_row(pg, handle.id)
    with pytest.raises(RequestRegisterInvariantError) as raised:
        register.gate(handle)
    assert isinstance(raised.value, RequestRegisterUnavailable)
    assert raised.value.summary == "register_invariant_violation"
    assert request_row(pg, handle.id) == before
    assert register.unreliable


@pytest.mark.parametrize("refuse", [False, True])
def test_rg9_zero_row_gate_update(pg, refuse) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    policy = SpyPolicy(extra=refused("auth_blocked", "authentication")) if refuse else SpyPolicy()
    register = make_register(pg, source, run, policy)
    handle = register.plan("probe", {})

    def change_row(step, db):
        if step == "gate:before_update":
            db.execute(text("UPDATE external_api_requests SET status = 'not_sent', "
                            "finished_at = clock_timestamp(), error_category = 'internal_error', "
                            "error_summary = 'changed by test hook' WHERE id = :id"),
                       {"id": handle.id})

    register._step_hook = change_row
    with pytest.raises(RequestRegisterInvariantError):
        register.gate(handle)
    assert register.unreliable
    assert request_row(pg, handle.id)["status"] == "planned"  # rolled back


# --- RG-10, RG-11 ---------------------------------------------------------------


def test_rg10_finish_after_recovery(pg, caplog) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)
    raw_unknown(pg, handle.id, "interrupted")
    before = request_row(pg, handle.id)
    with caplog.at_level(logging.WARNING, logger="app.ingestion.requests"), \
            count_statements(pg) as statements:
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert len(_updates(statements)) == 1
    assert request_row(pg, handle.id) == before
    assert any("already finalised by recovery" in r.getMessage() for r in caplog.records)
    assert not register.unreliable


def test_rg10_mark_not_sent_after_recovery(pg, caplog) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    raw_not_sent(pg, handle.id, "interrupted")
    before = request_row(pg, handle.id)
    with caplog.at_level(logging.WARNING, logger="app.ingestion.requests"), \
            count_statements(pg) as statements:
        register.mark_not_sent(handle, category="internal_error", summary="stopping")
    assert len(_updates(statements)) == 1
    assert request_row(pg, handle.id) == before
    assert any("already finalised by recovery" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("case", ["finish_planned", "finish_completed_row",
                                  "finish_missing", "mark_not_sent_sending",
                                  "finish_transport_error_not_sent"])
def test_rg11_finish_invariant(pg, case) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    if case == "finish_planned":
        handle = register.plan("probe", {})
        call = lambda: register.finish_completed(handle, http_status=200,  # noqa: E731
                                                 body_status="complete")
    elif case == "finish_completed_row":
        handle = _allowed(register)
        raw_completed(pg, handle.id)
        call = lambda: register.finish_completed(handle, http_status=200,  # noqa: E731
                                                 body_status="complete")
    elif case == "finish_missing":
        handle = RequestHandle(987654, "general", "probe")
        call = lambda: register.finish_unknown(handle)  # noqa: E731
    elif case == "mark_not_sent_sending":
        handle = _allowed(register)
        call = lambda: register.mark_not_sent(handle, category="internal_error")  # noqa: E731
    else:
        handle = register.plan("probe", {})
        raw_not_sent(pg, handle.id, "rate_limit")
        call = lambda: register.finish_transport_error(handle,  # noqa: E731
                                                       possibly_delivered=True)
    before = request_row(pg, handle.id)
    with pytest.raises(RequestRegisterInvariantError):
        call()
    assert request_row(pg, handle.id) == before
    assert register.unreliable


# --- RG-12 ----------------------------------------------------------------------


MARKER = "Mk7Q2zMARKER"


@pytest.mark.parametrize("policy_kind, request_type, parameters, error, path", [
    ("ll2", "launch_search", {}, RequestParameterNotAllowed, None),
    ("ll2", "launch_window_list", {"mode": "list", "search": MARKER},
     RequestParameterNotAllowed, "search"),
    ("ll2", "launch_window_list", {"mode": MARKER}, RequestParameterInvalid, "mode"),
    ("spy", "probe", {"api_key": MARKER}, SensitiveRequestParameter, "api_key"),
    ("spy", "probe", {"note": f"https://user:{MARKER}@example.invalid/"},
     SensitiveRequestParameter, "note"),
])
def test_rg12_parameter_errors(pg, caplog, policy_kind, request_type, parameters,  # noqa: F811
                               error, path) -> None:
    scope = "launch_library_2_production" if policy_kind == "ll2" else "test_scope"
    source, run = source_and_run(pg, scope=scope)
    policy = LL2RequestPolicy() if policy_kind == "ll2" else SpyPolicy()
    register = make_register(pg, source, run, policy)
    with caplog.at_level(logging.DEBUG), count_statements(pg) as statements:
        with pytest.raises(error) as raised:
            register.plan(request_type, parameters)
    assert statements == []
    assert type(raised.value) is error
    assert not isinstance(raised.value, ValueError)
    assert not isinstance(raised.value, ServiceValidationError)
    assert not issubclass(RequestParameterError, ValueError)
    message = str(raised.value)
    assert MARKER not in message
    if path is not None:
        assert f"{path}" in message
    assert MARKER not in caplog.text
    assert count_requests(pg) == 0
    assert not register.unreliable
    # D34 (decision 147): a complete, valid launch_window_list.
    valid = (("launch_window_list", {"mode": "detailed", "limit": "100",
                                     "net__gte": "2019-01-01T00:00:00Z",
                                     "include_suborbital": "false"})
             if policy_kind == "ll2" else ("probe", {}))
    register.plan(*valid)
    assert count_requests(pg) == 1


# --- RG-13 ----------------------------------------------------------------------


def test_rg13_hook_calls(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    locked_during_hook: list[bool] = []

    def check_scope_locked(name, db):
        with pg() as other:
            try:
                other.execute(text("SELECT id FROM external_api_account_scopes "
                                   "WHERE key = 'test_scope' FOR UPDATE NOWAIT"))
                locked_during_hook.append(False)
            except DBAPIError as exc:
                locked_during_hook.append(exc.orig.sqlstate == "55P03")
            finally:
                other.rollback()

    policy = SpyPolicy(on_hook=check_scope_locked)
    register = make_register(pg, source, run, policy)
    result = register.gate(register.plan("probe", {}))
    assert result.decision == "allow"
    assert [name for name, _ in policy.calls] == ["extra_refusal", "schedule_allows",
                                                 "class_slot"]
    assert all(now == result.now for _, now in policy.calls)
    assert locked_during_hook == [True, True, True]

    # first refusal decides; at most one call per hook
    policy.calls.clear()
    policy.schedule = refused("schedule", "rate_limit")
    with pytest.raises(RequestGateRefused) as raised:
        register.gate(register.plan("probe", {}))
    assert (raised.value.reason, raised.value.error_category) == ("schedule", "rate_limit")
    names = [name for name, _ in policy.calls]
    assert names[:2] == ["extra_refusal", "schedule_allows"]
    assert len(names) == len(set(names))


def test_rg13_class_slot_read_and_stored(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    policy = SpyPolicy(slot="2026-12-22")
    register = make_register(pg, source, run, policy)
    first = _allowed(register)
    assert request_row(pg, first.id)["class_slot"] == "2026-12-22"
    second = register.plan("probe", {})
    with count_statements(pg) as statements, pytest.raises(RequestGateRefused) as raised:
        register.gate(second)
    assert (raised.value.reason, raised.value.error_category) == ("class_slot", "rate_limit")
    assert any("class_slot" in s and s.lstrip().upper().startswith("SELECT")
               for s in statements)
    row = request_row(pg, second.id)
    assert (row["status"], row["class_slot"]) == ("not_sent", None)
    # a slot freed by an undelivered transport error may be taken again
    register.finish_transport_error(first, possibly_delivered=False)
    assert _allowed(register) is not None


def test_rg13_ll2_policy_hooks_neutral(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg, scope="launch_library_2_production")
    register = make_register(pg, source, run, LL2RequestPolicy())
    handle = register.plan("throttle_status", {})
    result = register.gate(handle)
    assert (result.decision, result.class_slot) == ("allow", None)


def test_class_slot_backstop_refuses_in_new_transaction(pg) -> None:  # noqa: F811
    """5.3: a unique violation of the slot index on the gate UPDATE (only
    possible if the gate logic were wrong) refuses with class_slot."""
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, SpyPolicy(slot="slot_a"))
    first = _allowed(register)
    second = register.plan("probe", {})
    # make the slot look free to the gate's read, so only the index refuses
    original = register._hard_refusals

    def blind(db, handle, row, now, facts):
        original(db, handle, row, now, facts)
        facts["class_slot"] = register_module.ALLOWED
        return "slot_a"

    register._hard_refusals = blind
    with pytest.raises(RequestGateRefused) as raised:
        register.gate(second)
    assert raised.value.reason == "class_slot"
    assert request_row(pg, second.id)["status"] == "not_sent"
    assert request_row(pg, first.id)["status"] == "sending"
    assert not register.unreliable


# --- RG-14 ----------------------------------------------------------------------


REDACTION_MARKER = "RedactionMarkerX91"
SUMMARY_MARKER = "SummaryMarkerY52"


def _break_redaction(monkeypatch) -> None:
    def broken(text, *args, **kwargs):
        raise RuntimeError(f"redaction exploded {REDACTION_MARKER}")
    monkeypatch.setattr(register_module, "redact_sensitive_text", broken)


def _no_marker_anywhere(caplog, *texts: str) -> None:
    for record in caplog.records:
        assert record.exc_info is None and record.exc_text is None
        assert record.stack_info is None
    blob = caplog.text + " ".join(texts)
    assert REDACTION_MARKER not in blob and SUMMARY_MARKER not in blob


def test_rg14_redaction_fallback(pg, caplog, monkeypatch) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)
    _break_redaction(monkeypatch)
    with caplog.at_level(logging.DEBUG), count_statements(pg) as statements:
        register.finish_transport_error(handle, possibly_delivered=True,
                                        summary=f"read failed {SUMMARY_MARKER}")
    row = request_row(pg, handle.id)
    assert row["error_summary"] == FALLBACK
    assert row["status"] == "transport_error" and row["possibly_delivered"] is True
    assert len(_updates(statements)) == 1
    assert any(FALLBACK in r.getMessage() for r in caplog.records)
    _no_marker_anywhere(caplog, repr(row))


def test_rg14_redaction_fallback_write_fails(pg, caplog, monkeypatch) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = _allowed(register)
    execute(pg, """
        CREATE FUNCTION rg14_refuse_fallback() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.error_summary = 'error_summary_redaction_failed' THEN
                RAISE EXCEPTION 'rg14 test refusal';
            END IF;
            RETURN NEW;
        END $$""")
    execute(pg, "CREATE TRIGGER rg14_refuse_fallback BEFORE UPDATE ON "
                "external_api_requests FOR EACH ROW EXECUTE FUNCTION rg14_refuse_fallback()")
    _break_redaction(monkeypatch)
    with caplog.at_level(logging.DEBUG), count_statements(pg) as statements:
        with pytest.raises(RequestRegisterUnavailable) as raised:
            register.finish_transport_error(handle, possibly_delivered=True,
                                            summary=f"read failed {SUMMARY_MARKER}")
    assert len(_updates(statements)) == 1
    assert register.unreliable
    assert request_row(pg, handle.id)["status"] == "sending"
    messages = [str(raised.value)]
    cause = raised.value.__cause__
    while cause is not None:
        messages.append(str(cause))
        cause = cause.__cause__
    _no_marker_anywhere(caplog, *messages)


# --- RG-15 ----------------------------------------------------------------------


def test_rg15_hook_configuration_refusal(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    policy = SpyPolicy(extra=refused("configuration", "configuration"))
    register = make_register(pg, source, run, policy)
    handle = register.plan("probe", {})
    with pytest.raises(RequestGateRefused) as raised:
        register.gate(handle)
    assert (raised.value.reason, raised.value.error_category) == (
        "configuration", "configuration")
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "configuration")
    assert not register.unreliable
    policy.extra = register_module.ALLOWED
    assert register.gate(register.plan("probe", {})).decision == "allow"


def test_rg15_missing_policy_is_configuration_error(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    with count_statements(pg) as statements:
        with pytest.raises(RequestRegisterConfigurationError) as raised:
            RequestRegister(pg, source, run, SpyPolicy(), stale_after=STALE_AFTER,
                            lock_timeout=timedelta(seconds=10))
    assert not isinstance(raised.value, RequestRegisterUnavailable | RequestGateRefused)
    assert _writes(statements) == []
    assert not any("FOR UPDATE" in s for s in statements)  # no gate transaction
    assert count_requests(pg) == 0


# --- PG-R12 ---------------------------------------------------------------------


COUNTING_CASES = {
    "planned": False, "not_sent": False, "transport_error_undelivered": False,
    "sending": True, "completed": True, "unknown": True,
    "transport_error_possibly_delivered": True,
}


@pytest.mark.parametrize("state", sorted(COUNTING_CASES))
def test_pg_r12_window_counting(pg, state) -> None:  # noqa: F811
    other_source, other_run = source_and_run(pg, key="source_b")
    other = make_register(pg, other_source, other_run).plan("probe", {})
    if state == "not_sent":
        raw_not_sent(pg, other.id, "rate_limit")
    elif state != "planned":
        raw_sending(pg, other.id)
        if state == "completed":
            raw_completed(pg, other.id)
        elif state == "unknown":
            raw_unknown(pg, other.id, "unknown_error")
        elif state.startswith("transport_error"):
            raw_transport_error(pg, other.id, state.endswith("possibly_delivered"))
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, scope_policies=window_scopes(600, 1))
    result = register.gate(register.plan("probe", {}))
    assert result.decision == ("defer" if COUNTING_CASES[state] else "allow")


# --- PG-R13, PG-R14 ---------------------------------------------------------------


def test_pg_r13_own_run_not_running(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    end_run(pg, run)
    run_before = run_row(pg, run)
    with pytest.raises(RequestGateRefused) as raised:
        register.gate(handle)
    assert (raised.value.reason, raised.value.error_category) == (
        "import_run_not_running", "internal_error")
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "internal_error")
    assert row["error_summary"].startswith("import_run_not_running")
    assert run_row(pg, run) == run_before
    assert not register.unreliable


def test_pg_r14_own_run_wins_over_unresolved(pg) -> None:  # noqa: F811
    other_source, other_run = source_and_run(pg, key="source_b")
    other = make_register(pg, other_source, other_run).plan("probe", {})
    raw_sending(pg, other.id)
    end_run(pg, other_run)
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    end_run(pg, run)
    with pytest.raises(RequestGateRefused) as raised:
        register.gate(handle)
    assert raised.value.reason == "import_run_not_running"


# --- PG-U1 ... PG-U8 ----------------------------------------------------------------


def _sending_row_of(pg, key: str, scope: str = "test_scope",  # noqa: F811
                    heartbeat_age: timedelta = timedelta(0), *, run_status: str = "running",
                    no_heartbeat: bool = False, planned_only: bool = False) -> int:
    source = create_source(pg, key, scope)
    run = (create_run_without_heartbeat(pg, source) if no_heartbeat
           else create_run(pg, source, heartbeat_age))
    handle = make_register(pg, source, run).plan("probe", {})
    if not planned_only:
        raw_sending(pg, handle.id)
    if run_status != "running":
        end_run(pg, run, run_status)
    return handle.id


def _gate_new(pg, key: str = "source_a", scope: str = "test_scope"):  # noqa: F811
    source, run = source_and_run(pg, key=key, scope=scope)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    try:
        return register.gate(handle).decision, handle
    except RequestGateRefused as refusal:
        return refusal.reason, handle


def test_pg_u1_fresh_running_sending_row_allows(pg) -> None:  # noqa: F811
    _sending_row_of(pg, "source_b")
    assert _gate_new(pg)[0] == "allow"


def test_pg_u2_stale_heartbeat_refuses(pg) -> None:  # noqa: F811
    _sending_row_of(pg, "source_b", heartbeat_age=STALE_AFTER + timedelta(minutes=5))
    decision, handle = _gate_new(pg)
    assert decision == "unresolved_request"
    row = request_row(pg, handle.id)
    assert (row["status"], row["error_category"]) == ("not_sent", "rate_limit")


@pytest.mark.parametrize("run_status, test_id", [("failed", "PG-U3"),
                                                 ("completed", "PG-U4")])
def test_pg_u3_u4_ended_run_refuses(pg, run_status, test_id) -> None:  # noqa: F811
    _sending_row_of(pg, "source_b", run_status=run_status)
    assert _gate_new(pg)[0] == "unresolved_request"


def test_pg_u5_missing_heartbeat_refuses(pg) -> None:  # noqa: F811
    _sending_row_of(pg, "source_b", no_heartbeat=True)
    assert _gate_new(pg)[0] == "unresolved_request"


def test_pg_u6_planned_row_of_dead_run_never_blocks(pg) -> None:  # noqa: F811
    _sending_row_of(pg, "source_b", run_status="failed", planned_only=True)
    assert _gate_new(pg)[0] == "allow"


@pytest.mark.parametrize("offset, expected", [(timedelta(minutes=-1), "allow"),
                                              (timedelta(minutes=1), "unresolved_request")])
def test_pg_u7_threshold_boundary(pg, offset, expected) -> None:  # noqa: F811
    _sending_row_of(pg, "source_b", heartbeat_age=STALE_AFTER + offset)
    assert _gate_new(pg)[0] == expected


def test_pg_u8_unresolved_rows_are_per_scope(pg) -> None:  # noqa: F811
    _sending_row_of(pg, "source_x", scope="test_scope", run_status="failed")
    assert _gate_new(pg, key="source_y", scope="spacetrack")[0] == "allow"
    assert _gate_new(pg, key="source_x2", scope="test_scope")[0] == "unresolved_request"


def test_default_registry_has_no_test_scope() -> None:
    assert "test_scope" not in register_module.SCOPE_REQUEST_POLICIES
    assert set(NO_WINDOW_SCOPES) >= set(register_module.SCOPE_REQUEST_POLICIES)
