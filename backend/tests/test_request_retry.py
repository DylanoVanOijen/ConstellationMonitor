"""WP4 follow-up of phase 3.5.3: retry validation R1-R6 in
``RequestRegister.plan`` and its protection against concurrent retries
(D31, decisions 121, 121a and 121b).

Proofs (docs/phase-3-5-3-implementation-design.md, sections 5.4.1, 6.6
and 12.2.3):

* RT-1 ... RT-12;
* PG-L16 (A commits; A paused at ``plan:after_lock`` and at
  ``plan:after_insert``), PG-L16r (A rolls back), PG-L16t (lock
  timeout), PG-L17, PG-L18, PG-L19.

Waits are proven through ``pg_stat_activity`` (``wait_event_type =
'Lock'`` together with the statement the waiting backend runs);
"no wait" through a short register lock timeout. No HTTP request is
made: an autouse fixture makes every HTTP client call fail (RT-12).
"""

import ast
import http.client
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError

import app.ingestion.requests as requests_package
from app.ingestion.requests import register as register_module
from app.ingestion.requests.errors import (
    RequestParameterInvalid,
    RequestRegisterInvariantError,
    RequestRegisterLockTimeout,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.register import RequestHandle, RequestRegister
from app.services.ingestion_service import _lock_import_run
from ingestion_support import pg  # noqa: F401  (fixture)
from request_register_support import (
    SHORT_LOCK_TIMEOUT,
    Pause,
    count_statements,
    create_run,
    make_register,
    request_row,
    scalar,
    source_and_run,
    wait_until_lock_waiter,
)

LOCK_NOT_AVAILABLE = "55P03"
RETRY_UNIQUE = "uq_external_api_requests_retry_of"
LOCK_SQL = "FOR NO KEY UPDATE"


@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    """RT-12: any HTTP client call during these tests fails loudly."""
    calls: list[str] = []

    def refuse(*args, **kwargs):
        calls.append("http")
        raise AssertionError("HTTP request attempted during retry validation")

    monkeypatch.setattr(httpx.Client, "send", refuse)
    monkeypatch.setattr(httpx.AsyncClient, "send", refuse)
    monkeypatch.setattr(http.client.HTTPConnection, "request", refuse)
    yield calls
    assert calls == []


# --- Helpers -----------------------------------------------------------------


def _final(register: RequestRegister, state: str) -> RequestHandle:
    """A request of ``register``'s run brought to a final ``state``
    through the register."""
    handle = register.plan("probe", {})
    if state == "not_sent":
        register.mark_not_sent(handle, category="rate_limit")
        return handle
    assert register.gate(handle).decision == "allow"
    if state == "sending":
        return handle
    if state.startswith("transport_error"):
        register.finish_transport_error(
            handle, possibly_delivered=state.endswith("possibly_delivered"))
    elif state == "unknown":
        register.finish_unknown(handle)
    else:  # completed_<http>_<body>
        _, http_status, body = state.split("_", 2)
        register.finish_completed(handle, http_status=int(http_status), body_status=body)
    return handle


def _follow_ups(pg, previous_id: int) -> list[tuple[int, str]]:  # noqa: F811
    with pg() as db:
        rows = db.execute(text(
            "SELECT id, retry_reason FROM external_api_requests "
            "WHERE retry_of_request_id = :id ORDER BY id"), {"id": previous_id}).all()
        db.rollback()
    return [tuple(r) for r in rows]


def _rule(exc: RequestParameterInvalid) -> str:
    return str(exc).split(" violates ")[1].split(" ")[0]


def _assert_usable(register: RequestRegister) -> None:
    assert not register.unreliable
    register.plan("probe", {})


def _locks_of(pg, pid: int) -> tuple[str, int, str]:  # noqa: F811
    """(state, held relation/tuple/transaction locks, lock_timeout) of the
    pooled connection of backend ``pid``. The connection is checked out
    and held (idle) so the measurement runs on a different connection."""
    engine = pg.kw["bind"]
    held = []
    try:
        for _ in range(engine.pool.checkedin()):
            connection = engine.connect()
            held.append(connection)
            if connection.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid:
                default = connection.execute(text(
                    "SELECT setting = reset_val FROM pg_settings "
                    "WHERE name = 'lock_timeout'")).scalar_one()
                connection.rollback()
                with engine.connect() as monitor:
                    state = monitor.execute(text(
                        "SELECT state FROM pg_stat_activity WHERE pid = :pid"),
                        {"pid": pid}).scalar()
                    locks = monitor.execute(text(
                        "SELECT count(*) FROM pg_locks WHERE pid = :pid AND locktype IN "
                        "('relation', 'tuple', 'transactionid')"), {"pid": pid}).scalar_one()
                    monitor.rollback()
                return state, locks, "default" if default else "changed"
            connection.rollback()
    finally:
        for connection in held:
            connection.close()
    pytest.fail(f"pooled connection of backend {pid} not found")


# --- RT-1 ----------------------------------------------------------------------


@pytest.mark.parametrize("retry_of, reason", [
    (RequestHandle(1, "general", "probe"), None),
    (None, "network_error"),
    (RequestHandle(1, "general", "probe"), "because"),
    (RequestHandle(1, "general", "probe"), "NETWORK_ERROR"),
])
def test_rt1_r3_incomplete_pair_without_database(pg, retry_of, reason) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    with count_statements(pg) as statements:
        with pytest.raises(RequestParameterInvalid) as raised:
            register.plan("probe", {}, retry_of=retry_of, retry_reason=reason)
    assert statements == []
    assert _rule(raised.value) == "R3"
    assert "because" not in str(raised.value) and "NETWORK_ERROR" not in str(raised.value)
    _assert_usable(register)


# --- RT-2 ... RT-5 ---------------------------------------------------------------


def test_rt2_r1_missing_previous(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    with count_statements(pg) as statements:
        with pytest.raises(RequestParameterInvalid) as raised:
            register.plan("probe", {}, retry_of=RequestHandle(424242, "general", "probe"),
                          retry_reason="network_error")
    assert _rule(raised.value) == "R1"
    assert not any(LOCK_SQL in s for s in statements)
    assert scalar(pg, "SELECT count(*) FROM external_api_requests") == 0
    _assert_usable(register)


def test_rt2_r1_previous_of_another_source(pg) -> None:  # noqa: F811
    other_source, other_run = source_and_run(pg, key="source_b")
    previous = _final(make_register(pg, other_source, other_run), "transport_error")
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    for reason in ("network_error", "administrator"):
        with count_statements(pg) as statements:
            with pytest.raises(RequestParameterInvalid) as raised:
                register.plan("probe", {}, retry_of=previous, retry_reason=reason)
        assert _rule(raised.value) == "R1"
        assert not any(LOCK_SQL in s for s in statements)
    assert _follow_ups(pg, previous.id) == []
    _assert_usable(register)


@pytest.mark.parametrize("state", ["planned", "sending"])
def test_rt3_r2_previous_not_final(pg, state) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    previous = register.plan("probe", {}) if state == "planned" else _final(register, "sending")
    before = request_row(pg, previous.id)
    for reason in ("network_error", "administrator"):
        with count_statements(pg) as statements:
            with pytest.raises(RequestParameterInvalid) as raised:
                register.plan("probe", {}, retry_of=previous, retry_reason=reason)
        assert _rule(raised.value) == "R2"
        assert not any(LOCK_SQL in s for s in statements)  # never locked
    assert request_row(pg, previous.id) == before
    _assert_usable(register)


@pytest.mark.parametrize("reason, state", [
    ("network_error", "transport_error"),
    ("http_5xx", "completed_503_complete"),
    ("after_rate_limit_wait", "completed_429_complete"),
])
def test_rt4_r4_previous_of_another_run(pg, reason, state) -> None:  # noqa: F811
    source, run_1 = source_and_run(pg)
    previous = _final(make_register(pg, source, run_1), state)
    register = make_register(pg, source, create_run(pg, source))
    with pytest.raises(RequestParameterInvalid) as raised:
        register.plan("probe", {}, retry_of=previous, retry_reason=reason)
    assert _rule(raised.value) == "R4"
    assert _follow_ups(pg, previous.id) == []
    _assert_usable(register)


@pytest.mark.parametrize("reason, state", [
    ("network_error", "completed_200_complete"),
    ("network_error", "completed_200_decode_error"),
    ("network_error", "unknown"),
    ("network_error", "not_sent"),
    ("http_5xx", "completed_200_complete"),
    ("http_5xx", "completed_429_complete"),
    ("http_5xx", "completed_499_complete"),
    ("http_5xx", "transport_error"),
    ("http_5xx", "unknown"),
    ("after_rate_limit_wait", "completed_503_complete"),
    ("after_rate_limit_wait", "transport_error"),
    ("after_rate_limit_wait", "not_sent"),
])
def test_rt5_r5_invalid_combinations(pg, reason, state) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    previous = _final(register, state)
    with pytest.raises(RequestParameterInvalid) as raised:
        register.plan("probe", {}, retry_of=previous, retry_reason=reason)
    assert _rule(raised.value) == "R5"
    assert _follow_ups(pg, previous.id) == []
    _assert_usable(register)


# --- RT-6, RT-7 -------------------------------------------------------------------


@pytest.mark.parametrize("reason, state, other_run", [
    ("network_error", "transport_error_possibly_delivered", False),
    ("network_error", "transport_error_undelivered", False),
    ("network_error", "completed_200_read_error", False),
    ("http_5xx", "completed_500_complete", False),
    ("http_5xx", "completed_503_read_error", False),
    ("http_5xx", "completed_599_complete", False),
    ("after_rate_limit_wait", "completed_429_complete", False),
    ("administrator", "completed_200_complete", False),
    ("administrator", "transport_error_possibly_delivered", False),
    ("administrator", "unknown", False),
    ("administrator", "not_sent", False),
    ("administrator", "completed_200_complete", True),
    ("administrator", "transport_error_undelivered", True),
    ("administrator", "unknown", True),
    ("administrator", "not_sent", True),
])
def test_rt6_valid_combinations(pg, reason, state, other_run) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    previous = _final(make_register(pg, source, run), state)
    target_run = create_run(pg, source) if other_run else run
    register = make_register(pg, source, target_run)
    handle = register.plan("probe", {}, retry_of=previous, retry_reason=reason)
    row = request_row(pg, handle.id)
    assert (row["status"], row["retry_of_request_id"], row["retry_reason"]) == (
        "planned", previous.id, reason)
    assert row["import_run_id"] == target_run


@pytest.mark.parametrize("second_reason", ["network_error", "administrator"])
def test_rt7_r6_second_follow_up(pg, second_reason) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    previous = _final(register, "transport_error")
    first = register.plan("probe", {}, retry_of=previous, retry_reason="network_error")
    with count_statements(pg) as statements:
        with pytest.raises(RequestParameterInvalid) as raised:
            register.plan("probe", {}, retry_of=previous, retry_reason=second_reason)
    assert _rule(raised.value) == "R6"
    assert any(LOCK_SQL in s for s in statements)  # R6 is decided after the lock
    assert _follow_ups(pg, previous.id) == [(first.id, "network_error")]
    _assert_usable(register)


# --- RT-8 -----------------------------------------------------------------------


def test_rt8_rendered_lock_sql() -> None:
    dialect = postgresql.dialect()
    lock = str(register_module.previous_request_lock(1).compile(dialect=dialect))
    assert lock.rstrip().endswith("FOR NO KEY UPDATE")
    assert "FOR UPDATE" not in lock.replace("FOR NO KEY UPDATE", "")
    assert "FOR KEY SHARE" not in lock and "FOR SHARE" not in lock
    for builder in (register_module.previous_request_read, register_module.follow_up_exists):
        assert " FOR " not in str(builder(1).compile(dialect=dialect))


def test_rt8_order_and_transaction_boundaries(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    previous = _final(register, "transport_error")
    engine = pg.kw["bind"]
    events: list[str] = []
    probes: dict[str, bool] = {}

    def on_commit(conn):
        events.append("COMMIT")

    def on_rollback(conn):
        events.append("ROLLBACK")

    def probe(step, db):
        if step != "plan:after_lock":
            return
        for mode in ("FOR SHARE NOWAIT", "FOR KEY SHARE NOWAIT"):
            with pg() as other:
                try:
                    other.execute(text(f"SELECT id FROM external_api_requests "
                                       f"WHERE id = :id {mode}"), {"id": previous.id})
                    probes[mode] = True
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == LOCK_NOT_AVAILABLE
                    probes[mode] = False
                finally:
                    other.rollback()

    register._step_hook = probe
    with count_statements(pg) as statements:
        event.listen(engine, "commit", on_commit)
        event.listen(engine, "rollback", on_rollback)
        try:
            register.plan("probe", {}, retry_of=previous, retry_reason="network_error")
        finally:
            event.remove(engine, "commit", on_commit)
            event.remove(engine, "rollback", on_rollback)
    # the probe sessions add their own statements; keep the register's
    mine = [s for s in statements if "pg_backend_pid" not in s and "NOWAIT" not in s]
    kinds = []
    for s in mine:
        if "set_config" in s:
            kinds.append("set_config")
        elif LOCK_SQL in s:
            kinds.append("lock")
        elif "EXISTS" in s and "retry_of_request_id" in s:
            kinds.append("r6")
        elif s.lstrip().startswith("INSERT INTO external_api_requests"):
            kinds.append("insert")
        elif s.lstrip().startswith("SELECT") and "response_body_status" in s:
            kinds.append("read")
    assert kinds == ["set_config", "read", "lock", "r6", "insert"]
    assert probes == {"FOR SHARE NOWAIT": False, "FOR KEY SHARE NOWAIT": True}
    # one transaction: the register committed once, after the insert; the
    # probe sessions only rolled back
    assert events.count("COMMIT") == 1


# --- RT-9 -----------------------------------------------------------------------


@pytest.mark.parametrize("failing_step", ["step3_r2", "step5_r6"])
def test_rt9_no_lock_or_setting_leak(pg, failing_step) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    if failing_step == "step3_r2":
        previous = register.plan("probe", {})
    else:
        previous = _final(register, "transport_error")
        register.plan("probe", {}, retry_of=previous, retry_reason="network_error")
    pids: list[int] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if "set_config" in statement:
            pids.append(conn.connection.dbapi_connection.info.backend_pid)

    engine = pg.kw["bind"]
    event.listen(engine, "before_cursor_execute", record)
    try:
        with pytest.raises(RequestParameterInvalid):
            register.plan("probe", {}, retry_of=previous, retry_reason="network_error")
    finally:
        event.remove(engine, "before_cursor_execute", record)
    state, locks, setting = _locks_of(pg, pids[-1])
    assert state == "idle" and locks == 0 and setting == "default"
    # the previous row is free: another session locks it at once
    with pg() as other:
        other.execute(text("SELECT id FROM external_api_requests WHERE id = :id "
                           "FOR UPDATE NOWAIT"), {"id": previous.id})
        other.rollback()
    _assert_usable(register)


# --- RT-10, RT-11 -------------------------------------------------------------------


def test_rt10_real_database_error_is_not_a_parameter_error(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    previous = _final(register, "transport_error")

    def terminate(step, db):
        if step == "plan:after_lock":
            pid = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
            with pg() as other:
                other.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
                other.commit()

    register._step_hook = terminate
    with pytest.raises(RequestRegisterUnavailable) as raised:
        register.plan("probe", {}, retry_of=previous, retry_reason="network_error")
    assert type(raised.value) is RequestRegisterUnavailable
    assert not isinstance(raised.value, RequestParameterInvalid)
    assert register.unreliable
    assert _follow_ups(pg, previous.id) == []


@pytest.mark.parametrize("case, sqlstate", [("guard_r5", "23514"), ("fk_r1", "23503")])
def test_rt11_validation_drift_is_not_a_parameter_error(pg, monkeypatch, case,  # noqa: F811
                                                        sqlstate) -> None:
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    if case == "guard_r5":
        previous = _final(register, "transport_error")
        reason = "http_5xx"  # invalid after transport_error (R5)
    else:
        other_source, other_run = source_and_run(pg, key="source_b")
        previous = _final(make_register(pg, other_source, other_run), "transport_error")
        reason = "administrator"  # R1 only
    monkeypatch.setattr(register_module, "retry_rule_violation", lambda *a, **k: None)
    with pytest.raises(RequestRegisterUnavailable) as raised:
        register.plan("probe", {}, retry_of=previous, retry_reason=reason)
    assert type(raised.value) is RequestRegisterUnavailable
    assert raised.value.__cause__.orig.sqlstate == sqlstate
    assert register.unreliable
    assert _follow_ups(pg, previous.id) == []


# --- RT-12 -----------------------------------------------------------------------


def test_rt12_request_package_imports_no_http_client() -> None:
    forbidden = {"httpx", "requests", "urllib", "urllib3", "http", "aiohttp", "socket"}
    for path in Path(requests_package.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert not {n.split(".")[0] for n in names} & forbidden, (path.name, names)


# --- PG-L16, PG-L16r, PG-L16t -----------------------------------------------------


def _two_registers(pg, *, b_lock_timeout=None):  # noqa: F811
    source, run = source_and_run(pg)
    reg_a = make_register(pg, source, run)
    previous = _final(reg_a, "transport_error")
    kwargs = {} if b_lock_timeout is None else {"lock_timeout": b_lock_timeout}
    reg_b = make_register(pg, source, run, **kwargs)
    return source, run, previous, reg_a, reg_b


def _retry(register, previous):
    return register.plan("probe", {}, retry_of=previous, retry_reason="network_error")


@pytest.mark.parametrize("pause_at", ["plan:after_lock", "plan:after_insert"])
def test_pg_l16_a_commits_b_gets_r6(pg, pause_at) -> None:  # noqa: F811
    _, _, previous, reg_a, reg_b = _two_registers(pg)
    pause = Pause(pause_at)
    reg_a._step_hook = pause
    with ThreadPoolExecutor(2) as pool:
        future_a = pool.submit(_retry, reg_a, previous)
        pause.wait_reached(future_a)
        future_b = pool.submit(_retry, reg_b, previous)
        try:
            waiter = wait_until_lock_waiter(pg, LOCK_SQL, future_b)
            # B waits on L-prev (its current statement is the lock), not on
            # the unique index
            query = scalar(pg, "SELECT query FROM pg_stat_activity WHERE pid = :pid",
                           pid=waiter)
            assert LOCK_SQL in query and "INSERT" not in query
        finally:
            pause.release.set()
        handle_a = future_a.result()
        with pytest.raises(RequestParameterInvalid) as raised:
            future_b.result()
    assert _rule(raised.value) == "R6"
    assert _follow_ups(pg, previous.id) == [(handle_a.id, "network_error")]
    _assert_usable(reg_b)


def test_pg_l16r_a_rolls_back_b_succeeds(pg) -> None:  # noqa: F811
    _, _, previous, reg_a, reg_b = _two_registers(pg)
    pause = Pause("plan:after_insert", abort_after_release=True)
    reg_a._step_hook = pause
    with ThreadPoolExecutor(2) as pool:
        future_a = pool.submit(_retry, reg_a, previous)
        pause.wait_reached(future_a)
        future_b = pool.submit(_retry, reg_b, previous)
        try:
            wait_until_lock_waiter(pg, LOCK_SQL, future_b)
            assert not future_b.done()
        finally:
            pause.release.set()
        with pytest.raises(RuntimeError):
            future_a.result()  # A's transaction was rolled back
        handle_b = future_b.result()
    assert _follow_ups(pg, previous.id) == [(handle_b.id, "network_error")]
    assert request_row(pg, handle_b.id)["status"] == "planned"
    assert not reg_a.unreliable and not reg_b.unreliable
    _assert_usable(reg_b)


def test_pg_l16t_lock_timeout_on_l_prev(pg) -> None:  # noqa: F811
    _, _, previous, reg_a, reg_b = _two_registers(pg, b_lock_timeout=SHORT_LOCK_TIMEOUT)
    pause = Pause("plan:after_lock")
    reg_a._step_hook = pause
    with ThreadPoolExecutor(1) as pool:
        future_a = pool.submit(_retry, reg_a, previous)
        pause.wait_reached(future_a)
        try:
            started = time.monotonic()
            with pytest.raises(RequestRegisterLockTimeout) as raised:
                _retry(reg_b, previous)
            elapsed = time.monotonic() - started
        finally:
            pause.release.set()
        handle_a = future_a.result()
    assert elapsed >= SHORT_LOCK_TIMEOUT.total_seconds() * 0.9
    assert raised.value.__cause__.orig.sqlstate == LOCK_NOT_AVAILABLE
    assert reg_b.unreliable
    assert _follow_ups(pg, previous.id) == [(handle_a.id, "network_error")]


# --- PG-L17 ---------------------------------------------------------------------


def test_pg_l17_different_previous_requests_do_not_wait(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    reg_a = make_register(pg, source, run)
    previous_1 = _final(reg_a, "transport_error")
    previous_2 = _final(reg_a, "transport_error")
    reg_b = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    pause = Pause("plan:after_insert")
    reg_a._step_hook = pause
    with ThreadPoolExecutor(1) as pool:
        future_a = pool.submit(_retry, reg_a, previous_1)
        pause.wait_reached(future_a)
        try:
            started = time.monotonic()
            handle_b = _retry(reg_b, previous_2)
            elapsed = time.monotonic() - started
        finally:
            pause.release.set()
        handle_a = future_a.result()
    assert elapsed < SHORT_LOCK_TIMEOUT.total_seconds() / 2
    assert _follow_ups(pg, previous_1.id) == [(handle_a.id, "network_error")]
    assert _follow_ups(pg, previous_2.id) == [(handle_b.id, "network_error")]


# --- PG-L18 ---------------------------------------------------------------------


def test_pg_l18_bypassing_writer_is_an_invariant_error(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    previous = _final(register, "transport_error")
    scope = register.account_scope_id
    bypass = pg()
    try:
        bypass.execute(text(
            "INSERT INTO external_api_requests (external_data_source_id, import_run_id, "
            "account_scope_id, request_class, request_type, parameters, "
            "retry_of_request_id, retry_reason) VALUES (:s, :r, :c, 'general', 'probe', "
            "CAST('{}' AS jsonb), :p, 'network_error')"),
            {"s": source, "r": run, "c": scope, "p": previous.id})
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(_retry, register, previous)
            # the register passed L-prev and R6 and waits in its insert on
            # the unique index entry of the uncommitted bypassing row
            waiter = wait_until_lock_waiter(pg, "INSERT INTO external_api_requests", future)
            wait_type = scalar(pg, "SELECT wait_event FROM pg_stat_activity WHERE pid = :p",
                               p=waiter)
            assert wait_type == "transactionid"
            bypass.commit()
            with pytest.raises(RequestRegisterInvariantError) as raised:
                future.result()
    finally:
        bypass.rollback()
        bypass.close()
    assert not isinstance(raised.value, RequestParameterInvalid)
    cause = raised.value.__cause__
    assert cause.orig.sqlstate == "23505"
    assert cause.orig.diag.constraint_name == RETRY_UNIQUE
    assert raised.value.summary == "register_invariant_violation"
    assert register.unreliable
    follow_ups = _follow_ups(pg, previous.id)
    assert len(follow_ups) == 1


# --- PG-L19 ---------------------------------------------------------------------


def test_pg_l19_l_prev_blocks_neither_fk_inserts_nor_the_run_lock(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    reg_a = make_register(pg, source, run)
    previous = _final(reg_a, "transport_error")
    pause = Pause("plan:after_insert")
    reg_a._step_hook = pause
    with ThreadPoolExecutor(1) as pool:
        future_a = pool.submit(_retry, reg_a, previous)
        pause.wait_reached(future_a)
        try:
            # (1) importer FK path: a rejected row referencing the previous
            # request (FOR KEY SHARE on it) does not wait
            with pg() as b:
                b.execute(text("SET LOCAL lock_timeout = '2s'"))
                b.execute(text(
                    "INSERT INTO external_catalog_rejected_records (external_data_source_id, "
                    "import_run_id, external_api_request_id, row_position, "
                    "rejection_category, description, row_excerpt) VALUES (:s, :r, :q, 0, "
                    "'row_not_object', 'test row', CAST('{}' AS jsonb))"),
                    {"s": source, "r": run, "q": previous.id})
                b.rollback()
            # (2) the importer's run lock does not wait
            with pg() as c:
                c.execute(text("SET LOCAL lock_timeout = '2s'"))
                _lock_import_run(c, run)
                c.rollback()
            # control: A really holds a lock on the previous row
            with pg() as d:
                d.execute(text("SET LOCAL lock_timeout = '2s'"))
                with pytest.raises(DBAPIError) as raised:
                    d.execute(text("SELECT id FROM external_api_requests WHERE id = :id "
                                   "FOR UPDATE"), {"id": previous.id})
                assert raised.value.orig.sqlstate == LOCK_NOT_AVAILABLE
                d.rollback()
        finally:
            pause.release.set()
        future_a.result()
    assert scalar(pg, "SELECT count(*) FROM external_catalog_rejected_records") == 0
    assert len(_follow_ups(pg, previous.id)) == 1
