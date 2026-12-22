"""WP4 of phase 3.5.3: locks, waits and lock timeouts of the request
register on real PostgreSQL (TEST_DATABASE_URL).

Proofs (docs/phase-3-5-3-implementation-design.md, sections 6.6 and
6.11.7):

* PG-L3, PG-L3n, PG-L4 (with the gate variant), PG-L4n, PG-L5 (with the
  timeout variant), PG-L6, PG-L7 (with its precondition), PG-L8, PG-L9,
  PG-L9r;
* PG-G1a, PG-G2 (with its timeout variant), PG-G3a, PG-G4a, PG-G12.

"Waits" is proven through ``pg_stat_activity`` (``wait_event_type =
'Lock'``); "does not wait" through a short register lock timeout that
would raise ``RequestRegisterLockTimeout`` on any wait. Every holder is
a separate connection. No HTTP request is made.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.ingestion.requests.errors import (
    RequestRegisterLockTimeout,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.policy import LL2RequestPolicy
from app.schemas.ingestion import ExternalDataSourceCreate
from app.services.ingestion_service import ExternalDataSourceService, ImportRunService
from ingestion_support import pg  # noqa: F401  (fixture)
from request_register_support import (
    SHORT_LOCK_TIMEOUT,
    Pause,
    SpyPolicy,
    count_statements,
    hold_scope_lock,
    make_register,
    request_row,
    scalar,
    source_and_run,
    wait_until_lock_waiter,
    window_scopes,
)

LOCK_NOT_AVAILABLE = "55P03"
SCOPE_LOCK_SQL = "external_api_account_scopes"


def _expect_55p03(pg, sql: str, **params) -> None:  # noqa: F811
    with pg() as db:
        try:
            db.execute(text("SET LOCAL lock_timeout = '2s'"))
            with pytest.raises(DBAPIError) as raised:
                db.execute(text(sql), params)
            assert raised.value.orig.sqlstate == LOCK_NOT_AVAILABLE
        finally:
            db.rollback()


def _insert_rejected_row(db, source: int, run: int, request_id: int) -> None:
    db.execute(text(
        "INSERT INTO external_catalog_rejected_records (external_data_source_id, "
        "import_run_id, external_api_request_id, row_position, rejection_category, "
        "description, row_excerpt) VALUES (:source, :run, :request, 0, "
        "'row_not_object', 'test row', CAST('{}' AS jsonb))"),
        {"source": source, "run": run, "request": request_id})


# --- PG-L3, PG-L3n -----------------------------------------------------------


def test_pg_l3_register_does_not_wait_for_the_run_lock(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    importer = pg()
    try:
        ImportRunService(importer).register_failed_record(run, reason="bad row")
        # importer holds L-run (FOR NO KEY UPDATE) in an open transaction
        register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
        started = time.monotonic()
        handle = register.plan("probe", {})
        assert register.gate(handle).decision == "allow"
        register.finish_completed(handle, http_status=200, body_status="complete")
        assert time.monotonic() - started < SHORT_LOCK_TIMEOUT.total_seconds()
    finally:
        importer.rollback()
        importer.close()
    assert request_row(pg, handle.id)["status"] == "completed"


def test_pg_l3n_run_for_update_blocks_only_plan(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    setup = make_register(pg, source, run)
    sending = setup.plan("probe", {})
    assert setup.gate(sending).decision == "allow"
    planned = setup.plan("probe", {})
    holder = pg()
    holder.execute(text("SELECT id FROM import_runs WHERE id = :id FOR UPDATE"), {"id": run})
    try:
        # (1) plan inserts a row referencing the run: KS-run vs FOR UPDATE
        first = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
        started = time.monotonic()
        with pytest.raises(RequestRegisterLockTimeout) as raised:
            first.plan("probe", {})
        assert time.monotonic() - started >= SHORT_LOCK_TIMEOUT.total_seconds() * 0.9
        assert raised.value.__cause__.orig.sqlstate == LOCK_NOT_AVAILABLE
        assert scalar(pg, "SELECT count(*) FROM external_api_requests") == 2
        # (2) gate and (3) finish take no run lock and change no FK column
        second = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
        assert second.gate(planned).decision == "allow"
        third = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
        third.finish_completed(sending, http_status=200, body_status="complete")
    finally:
        holder.rollback()
        holder.close()
    assert request_row(pg, planned.id)["status"] == "sending"
    assert request_row(pg, sending.id)["status"] == "completed"


# --- PG-L4, PG-L4n --------------------------------------------------------------


def _assert_open_transaction(pg, pid: int) -> None:  # noqa: F811
    with pg() as monitor:
        state, xid = monitor.execute(text(
            "SELECT state, backend_xid FROM pg_stat_activity WHERE pid = :pid"),
            {"pid": pid}).one()
        monitor.rollback()
    assert state == "idle in transaction" and xid is not None


@pytest.mark.parametrize("variant", ["finish", "gate_with_slot"])
def test_pg_l4_register_update_does_not_block_fk_inserts(pg, variant) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    policy = SpyPolicy(slot="slot_l4") if variant == "gate_with_slot" else SpyPolicy()
    register = make_register(pg, source, run, policy)
    handle = register.plan("probe", {})
    if variant == "finish":
        assert register.gate(handle).decision == "allow"
        pause = Pause("finish_completed:after_update")
        operation = lambda: register.finish_completed(  # noqa: E731
            handle, http_status=200, body_status="complete")
        final = "completed"
    else:
        pause = Pause("gate:after_update")
        operation = lambda: register.gate(handle)  # noqa: E731
        final = "sending"
    register._step_hook = pause
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(operation)
        pause.wait_reached(future)
        try:
            _assert_open_transaction(pg, pause.pid)
            # B (1): the real FK path succeeds while A is open
            with pg() as b:
                b.execute(text("SET LOCAL lock_timeout = '2s'"))
                _insert_rejected_row(b, source, run, handle.id)
                b.rollback()
            # B (2): A really locks the row
            _expect_55p03(pg, "SELECT id FROM external_api_requests WHERE id = :id "
                              "FOR SHARE", id=handle.id)
        finally:
            pause.release.set()
        future.result()
    assert request_row(pg, handle.id)["status"] == final
    assert scalar(pg, "SELECT count(*) FROM external_catalog_rejected_records") == 0


def test_pg_l4n_for_update_blocks_fk_insert(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    assert register.gate(handle).decision == "allow"
    holder = pg()
    holder.execute(text("SELECT id FROM external_api_requests WHERE id = :id FOR UPDATE"),
                   {"id": handle.id})
    try:
        _expect_55p03(pg, "INSERT INTO external_catalog_rejected_records "
                          "(external_data_source_id, import_run_id, external_api_request_id, "
                          "row_position, rejection_category, description, row_excerpt) "
                          "VALUES (:s, :r, :q, 0, 'row_not_object', 'x', CAST('{}' AS jsonb))",
                      s=source, r=run, q=handle.id)
    finally:
        holder.rollback()
        holder.close()


# --- PG-L5 / PG-G2, PG-L6 ----------------------------------------------------------


def test_pg_l5_pg_g2_same_scope_gates_serialise(pg) -> None:  # noqa: F811
    scopes = window_scopes(600, 1)
    source_a, run_a = source_and_run(pg, key="source_a")
    source_b, run_b = source_and_run(pg, key="source_b")
    reg_a = make_register(pg, source_a, run_a, scope_policies=scopes)
    reg_b = make_register(pg, source_b, run_b, scope_policies=scopes)
    handle_a = reg_a.plan("probe", {})
    handle_b = reg_b.plan("probe", {})
    pause = Pause("gate:after_update")
    reg_a._step_hook = pause
    with ThreadPoolExecutor(2) as pool:
        future_a = pool.submit(reg_a.gate, handle_a)
        pause.wait_reached(future_a)
        future_b = pool.submit(reg_b.gate, handle_b)
        try:
            wait_until_lock_waiter(pg, SCOPE_LOCK_SQL, future_b)
        finally:
            pause.release.set()
        result_a = future_a.result()
        result_b = future_b.result()
    assert result_a.decision == "allow"
    started_a = request_row(pg, handle_a.id)["sending_started_at"]
    assert result_b.now > started_a
    assert result_b.now > pause.clock
    # the first request is counted
    assert result_b.decision == "defer"
    assert result_b.until == started_a + timedelta(seconds=600)


def test_pg_l5_pg_g2_timeout_variant(pg) -> None:  # noqa: F811
    source_a, run_a = source_and_run(pg, key="source_a")
    source_b, run_b = source_and_run(pg, key="source_b")
    reg_a = make_register(pg, source_a, run_a)
    reg_b = make_register(pg, source_b, run_b, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle_a = reg_a.plan("probe", {})
    handle_b = reg_b.plan("probe", {})
    pause = Pause("gate:after_update")
    reg_a._step_hook = pause
    with ThreadPoolExecutor(1) as pool:
        future_a = pool.submit(reg_a.gate, handle_a)
        pause.wait_reached(future_a)
        try:
            with count_statements(pg) as statements:
                with pytest.raises(RequestRegisterLockTimeout):
                    reg_b.gate(handle_b)
        finally:
            pause.release.set()
        assert future_a.result().decision == "allow"
    assert request_row(pg, handle_b.id)["status"] == "planned"
    assert not [s for s in statements if s.lstrip().upper().startswith("UPDATE")
                and "external_api_requests" in s and str(handle_b.id) in s]
    assert reg_b.unreliable


def test_pg_l6_different_scopes_do_not_wait(pg) -> None:  # noqa: F811
    source_a, run_a = source_and_run(pg, key="source_a", scope="test_scope")
    source_b, run_b = source_and_run(pg, key="source_b", scope="spacetrack")
    reg_a = make_register(pg, source_a, run_a)
    reg_b = make_register(pg, source_b, run_b, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle_a = reg_a.plan("probe", {})
    handle_b = reg_b.plan("probe", {})
    pause = Pause("gate:after_update")
    reg_a._step_hook = pause
    with ThreadPoolExecutor(1) as pool:
        future_a = pool.submit(reg_a.gate, handle_a)
        pause.wait_reached(future_a)
        try:
            started = time.monotonic()
            assert reg_b.gate(handle_b).decision == "allow"
            assert time.monotonic() - started < SHORT_LOCK_TIMEOUT.total_seconds()
        finally:
            pause.release.set()
        assert future_a.result().decision == "allow"


# --- PG-L7 ------------------------------------------------------------------------


def test_pg_l7_clock_read_after_the_lock(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    holder = hold_scope_lock(pg)
    try:
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(register.gate, handle)
            pid = wait_until_lock_waiter(pg, SCOPE_LOCK_SQL, future)
            b_xact_start = scalar(pg, "SELECT xact_start FROM pg_stat_activity "
                                      "WHERE pid = :pid", pid=pid)
            time.sleep(0.05)
            a_last_clock = holder.execute(text("SELECT clock_timestamp()")).scalar_one()
            holder.commit()
            result = future.result()
    finally:
        holder.close()
    # precondition (the former L7n): a now()-based gate would fail
    assert b_xact_start < a_last_clock
    assert result.decision == "allow"
    assert request_row(pg, handle.id)["sending_started_at"] >= a_last_clock


# --- PG-L8 ------------------------------------------------------------------------


def test_pg_l8_concurrent_gates_respect_the_window(pg) -> None:  # noqa: F811
    scopes = window_scopes(60, 2)
    registers = []
    for key in ("source_a", "source_b", "source_c"):
        source, run = source_and_run(pg, key=key)
        register = make_register(pg, source, run, scope_policies=scopes)
        registers.append((register, register.plan("probe", {})))
    barrier = threading.Barrier(3)

    def gate(pair):
        register, handle = pair
        barrier.wait()
        return register.gate(handle).decision

    with ThreadPoolExecutor(3) as pool:
        decisions = sorted(pool.map(gate, registers))
    assert decisions == ["allow", "allow", "defer"]
    assert scalar(pg, "SELECT count(*) FROM external_api_requests "
                      "WHERE status = 'sending'") == 2


# --- PG-L9, PG-L9r ----------------------------------------------------------------


def _register_source(pg, key: str):  # noqa: F811
    with pg() as db, db.begin():
        return ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key=key, name=key), account_scope_key="test_scope").id


def test_pg_l9_source_registration_waits_for_the_gate(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})
    pause = Pause("gate:after_update")
    register._step_hook = pause
    with ThreadPoolExecutor(2) as pool:
        future_gate = pool.submit(register.gate, handle)
        pause.wait_reached(future_gate)
        future_source = pool.submit(_register_source, pg, "source_new")
        try:
            wait_until_lock_waiter(pg, "external_data_source_account_scopes", future_source)
        finally:
            pause.release.set()
        assert future_gate.result().decision == "allow"
        assert future_source.result() > 0


def test_pg_l9r_gate_times_out_behind_source_registration(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle = register.plan("probe", {})
    creator = pg()
    try:
        ExternalDataSourceService(creator).create_data_source(
            ExternalDataSourceCreate(key="source_new", name="New"),
            account_scope_key="test_scope")  # link flushed: KS-scope held
        started = time.monotonic()
        with pytest.raises(RequestRegisterLockTimeout):
            register.gate(handle)
        assert time.monotonic() - started >= SHORT_LOCK_TIMEOUT.total_seconds() * 0.9
    finally:
        creator.rollback()
        creator.close()
    assert request_row(pg, handle.id)["status"] == "planned"


# --- PG-G1a, PG-G3a, PG-G4a ----------------------------------------------------------


def test_pg_g1a_gate_lock_timeout(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg, scope="launch_library_2_production")
    register = make_register(pg, source, run, LL2RequestPolicy(),
                             lock_timeout=SHORT_LOCK_TIMEOUT)
    handle = register.plan("throttle_status", {})
    holder = hold_scope_lock(pg, "launch_library_2_production")
    try:
        started = time.monotonic()
        with pytest.raises(RequestRegisterLockTimeout) as raised:
            register.gate(handle)
        elapsed = time.monotonic() - started
    finally:
        holder.rollback()
        holder.close()
    assert elapsed >= SHORT_LOCK_TIMEOUT.total_seconds() * 0.9
    assert raised.value.__cause__.orig.sqlstate == LOCK_NOT_AVAILABLE
    assert raised.value.summary == "account_scope_lock_timeout"
    assert request_row(pg, handle.id)["status"] == "planned"
    assert register.unreliable
    with count_statements(pg) as statements:
        with pytest.raises(RequestRegisterUnavailable) as again:
            register.gate(handle)
    assert not isinstance(again.value, RequestRegisterLockTimeout)
    assert statements == []


def test_pg_g3a_broken_connection(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run)
    handle = register.plan("probe", {})

    def terminate(step, db):
        if step == "gate:before_update":
            pid = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
            with pg() as other:
                other.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
                other.commit()

    register._step_hook = terminate
    with pytest.raises(RequestRegisterUnavailable) as raised:
        register.gate(handle)
    assert type(raised.value) is RequestRegisterUnavailable
    assert raised.value.summary == "gate failed (OperationalError)"
    assert register.unreliable
    assert request_row(pg, handle.id)["status"] == "planned"


def test_pg_g3a_lock_timeout_mapping(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle = register.plan("probe", {})
    holder = hold_scope_lock(pg)
    try:
        with pytest.raises(RequestRegisterLockTimeout):
            register.gate(handle)
    finally:
        holder.rollback()
        holder.close()
    assert register.unreliable
    assert request_row(pg, handle.id)["status"] == "planned"


def test_pg_g4a_finish_lock_timeout(pg) -> None:  # noqa: F811
    source, run = source_and_run(pg)
    register = make_register(pg, source, run, lock_timeout=SHORT_LOCK_TIMEOUT)
    handle = register.plan("probe", {})
    assert register.gate(handle).decision == "allow"
    holder = hold_scope_lock(pg)
    try:
        with count_statements(pg) as statements:
            with pytest.raises(RequestRegisterLockTimeout):
                register.finish_completed(handle, http_status=200, body_status="complete")
    finally:
        holder.rollback()
        holder.close()
    updates = [s for s in statements if s.lstrip().upper().startswith("UPDATE")]
    assert len(updates) <= 1
    row = request_row(pg, handle.id)
    assert row["status"] == "sending"
    assert scalar(pg, "SELECT count(*) FROM external_api_requests WHERE id = :id AND "
                      "(status IN ('sending', 'completed', 'unknown') OR "
                      "(status = 'transport_error' AND possibly_delivered))",
                  id=handle.id) == 1
    assert register.unreliable
    with count_statements(pg) as again, pytest.raises(RequestRegisterUnavailable):
        register.finish_completed(handle, http_status=200, body_status="complete")
    assert again == []


# --- PG-G12 -------------------------------------------------------------------------


def test_pg_g12_lock_timeout_per_acquisition(pg) -> None:  # noqa: F811
    """A statement that waits for two row locks one after the other, each
    held shorter than L, succeeds after waiting longer than L."""
    limit = 1.0
    ids = scalar(pg, "SELECT array_agg(id ORDER BY id) FROM external_api_account_scopes")
    first, second = ids[0], ids[1]
    holder_1 = pg()
    holder_2 = pg()
    holder_1.execute(text("SELECT id FROM external_api_account_scopes WHERE id = :id "
                          "FOR UPDATE"), {"id": first})
    holder_2.execute(text("SELECT id FROM external_api_account_scopes WHERE id = :id "
                          "FOR UPDATE"), {"id": second})

    def statement():
        with pg() as db:
            db.execute(text("SELECT set_config('lock_timeout', :ms, true)"),
                       {"ms": str(int(limit * 1000))})
            started = time.monotonic()
            db.execute(text("SELECT id FROM external_api_account_scopes WHERE id IN "
                            "(:a, :b) ORDER BY id FOR UPDATE"), {"a": first, "b": second})
            elapsed = time.monotonic() - started
            db.rollback()
            return elapsed

    try:
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(statement)
            time.sleep(limit * 0.7)
            holder_1.rollback()
            time.sleep(limit * 0.7)
            holder_2.rollback()
            elapsed = future.result()
    finally:
        holder_1.close()
        holder_2.close()
    assert elapsed > limit
    assert elapsed < 2 * limit
