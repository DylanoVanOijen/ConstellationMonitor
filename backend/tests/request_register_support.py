"""Shared helpers for the WP4 request-register tests (phase 3.5.3,
implementation design 5.1-5.3, 6.6, 6.11.7, 12.2).

Sources, runs and request rows are prepared through the services or with
raw SQL relative to the database clock (F7, decision 69). Raw status
changes pass the real update guard; nothing here bypasses a trigger.
"""

import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session, sessionmaker

from app.ingestion.requests.policy import (
    ALLOWED,
    AccountWindow,
    HookResult,
    RequestPolicy,
    RequestView,
    ScopeRequestPolicy,
)
from app.ingestion.requests.register import RequestRegister
from app.schemas.ingestion import ExternalDataSourceCreate
from app.services.ingestion_service import ExternalDataSourceService
from ingestion_support import insert_running_run

STALE_AFTER = timedelta(minutes=15)
LOCK_TIMEOUT = timedelta(seconds=10)
SHORT_LOCK_TIMEOUT = timedelta(seconds=1)
WAIT_DEADLINE = 15.0
PAUSE_LIMIT = 15.0

# Every scope of the pg fixture gets an entry (no windows) unless a test
# passes its own registry.
NO_WINDOW_SCOPES = {
    "test_scope": ScopeRequestPolicy(),
    "spacetrack": ScopeRequestPolicy(),
    "launch_library_2_production": ScopeRequestPolicy(
        non_counting_classes=frozenset({"ll2_throttle_status"})),
    "launch_library_2_development": ScopeRequestPolicy(
        non_counting_classes=frozenset({"ll2_throttle_status"})),
}


def window_scopes(seconds: float, limit: int, scope: str = "test_scope",
                  non_counting: frozenset[str] = frozenset()) -> dict:
    return {**NO_WINDOW_SCOPES, scope: ScopeRequestPolicy(
        windows=(AccountWindow(timedelta(seconds=seconds), limit),),
        non_counting_classes=non_counting,
    )}


class SpyPolicy(RequestPolicy):
    """A test policy: any identifier type maps to ``request_class`` (or to
    the type itself when ``class_from_type``), parameters are accepted as
    long as they are an object; hooks are configurable and recorded."""

    def __init__(self, *, request_class: str = "general",
                 class_from_type: bool = False,
                 extra: HookResult = ALLOWED, schedule: HookResult = ALLOWED,
                 slot: str | None = None,
                 on_hook: Callable[[str, object], None] | None = None):
        self.request_class = request_class
        self.class_from_type = class_from_type
        self.extra = extra
        self.schedule = schedule
        self.slot = slot
        self.on_hook = on_hook
        self.calls: list[tuple[str, object]] = []

    def request_class_for(self, request_type: str) -> str:
        return request_type if self.class_from_type else self.request_class

    def validate_parameters(self, request_type, parameters) -> None:
        return None

    def _record(self, name: str, now: object, db: Session | None = None) -> None:
        self.calls.append((name, now))
        if self.on_hook is not None:
            self.on_hook(name, db)

    def extra_refusal(self, db: Session, request: RequestView, now: datetime) -> HookResult:
        self._record("extra_refusal", now, db)
        return self.extra

    def schedule_allows(self, request_class: str, now: datetime) -> HookResult:
        self._record("schedule_allows", now)
        return self.schedule

    def class_slot(self, request_class: str, now: datetime) -> str | None:
        self._record("class_slot", now)
        return self.slot


def create_source(pg: sessionmaker[Session], key: str = "source_a",
                  scope: str = "test_scope") -> int:
    with pg() as db, db.begin():
        return ExternalDataSourceService(db).create_data_source(
            ExternalDataSourceCreate(key=key, name=key.replace("_", " ").title()),
            account_scope_key=scope,
        ).id


def create_run(pg: sessionmaker[Session], source_id: int,
               heartbeat_age: timedelta = timedelta(0)) -> int:
    with pg() as db, db.begin():
        return insert_running_run(db, source_id, heartbeat_age)


def source_and_run(pg, key: str = "source_a", scope: str = "test_scope",
                   heartbeat_age: timedelta = timedelta(0)) -> tuple[int, int]:
    source_id = create_source(pg, key, scope)
    return source_id, create_run(pg, source_id, heartbeat_age)


def make_register(pg, source_id: int, run_id: int, policy: RequestPolicy | None = None,
                  *, scope_policies=None, lock_timeout: timedelta = LOCK_TIMEOUT,
                  stale_after: timedelta = STALE_AFTER) -> RequestRegister:
    return RequestRegister(
        pg, source_id, run_id, policy if policy is not None else SpyPolicy(),
        stale_after=stale_after, lock_timeout=lock_timeout,
        scope_policies=NO_WINDOW_SCOPES if scope_policies is None else scope_policies,
    )


def execute(pg, sql: str, **params) -> None:
    with pg() as db, db.begin():
        db.execute(text(sql), params)


def scalar(pg, sql: str, **params):
    with pg() as db:
        value = db.execute(text(sql), params).scalar()
        db.rollback()
    return value


def request_row(pg, request_id: int) -> dict | None:
    with pg() as db:
        row = db.execute(
            text("SELECT * FROM external_api_requests WHERE id = :id"),
            {"id": request_id},
        ).mappings().one_or_none()
        db.rollback()
    return None if row is None else dict(row)


def run_row(pg, run_id: int) -> dict:
    with pg() as db:
        row = db.execute(text("SELECT * FROM import_runs WHERE id = :id"),
                         {"id": run_id}).mappings().one()
        db.rollback()
    return dict(row)


def count_requests(pg, run_id: int | None = None) -> int:
    if run_id is None:
        return scalar(pg, "SELECT count(*) FROM external_api_requests")
    return scalar(pg, "SELECT count(*) FROM external_api_requests "
                      "WHERE import_run_id = :run", run=run_id)


# --- Raw status changes (through the real update guard) ----------------------


def raw_sending(pg, request_id: int, age: timedelta = timedelta(0)) -> None:
    execute(pg, "UPDATE external_api_requests SET status = 'sending', "
                "sending_started_at = clock_timestamp() - :age WHERE id = :id",
            id=request_id, age=age)


def raw_completed(pg, request_id: int) -> None:
    execute(pg, "UPDATE external_api_requests SET status = 'completed', "
                "finished_at = clock_timestamp(), http_status = 200, "
                "response_body_status = 'complete' WHERE id = :id", id=request_id)


def raw_not_sent(pg, request_id: int, category: str) -> None:
    execute(pg, "UPDATE external_api_requests SET status = 'not_sent', "
                "finished_at = clock_timestamp(), error_category = :category, "
                "error_summary = 'raw test change' WHERE id = :id",
            id=request_id, category=category)


def raw_unknown(pg, request_id: int, category: str) -> None:
    execute(pg, "UPDATE external_api_requests SET status = 'unknown', "
                "finished_at = clock_timestamp(), error_category = :category, "
                "error_summary = 'raw test change' WHERE id = :id",
            id=request_id, category=category)


def raw_transport_error(pg, request_id: int, possibly_delivered: bool) -> None:
    execute(pg, "UPDATE external_api_requests SET status = 'transport_error', "
                "finished_at = clock_timestamp(), possibly_delivered = :pd, "
                "error_category = 'network' WHERE id = :id",
            id=request_id, pd=possibly_delivered)


def end_run(pg, run_id: int, status: str = "failed") -> None:
    if status == "failed":
        execute(pg, "UPDATE import_runs SET status = 'failed', "
                    "completed_at = clock_timestamp(), error_category = 'interrupted', "
                    "error_summary = 'ended by test' WHERE id = :id", id=run_id)
    else:
        execute(pg, "UPDATE import_runs SET status = :status, "
                    "completed_at = clock_timestamp() WHERE id = :id",
                id=run_id, status=status)


def create_run_without_heartbeat(pg, source_id: int) -> int:
    """A ``running`` run with ``heartbeat_at = NULL`` (raw SQL)."""
    with pg() as db, db.begin():
        return db.execute(
            text("INSERT INTO import_runs (external_data_source_id, attempt, "
                 "status, trigger_type, started_at, heartbeat_at) VALUES "
                 "(:source, 1, 'running', 'manual', clock_timestamp(), NULL) "
                 "RETURNING id"), {"source": source_id},
        ).scalar_one()


# --- Statement counting and lock waits -----------------------------------------


@contextmanager
def count_statements(pg) -> Iterator[list[str]]:
    """Every statement sent on the engine of ``pg`` while open."""
    engine = pg.kw["bind"]
    statements: list[str] = []

    def listener(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", listener)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", listener)


def lock_waiters(pg, query_fragment: str) -> list[int]:
    with pg() as monitor:
        pids = monitor.execute(
            text("SELECT pid FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                 "AND datname = current_database() AND pid <> pg_backend_pid() "
                 "AND query LIKE :pattern"),
            {"pattern": f"%{query_fragment}%"},
        ).scalars().all()
        monitor.rollback()
    return list(pids)


def wait_until_lock_waiter(pg, query_fragment: str, future: Future | None = None) -> int:
    """Wait until a backend waits on a lock in a statement containing
    ``query_fragment`` (``pg_stat_activity``); fail when ``future``
    finishes first."""
    deadline = time.monotonic() + WAIT_DEADLINE
    while time.monotonic() < deadline:
        pids = lock_waiters(pg, query_fragment)
        if pids:
            return pids[0]
        if future is not None and future.done():
            future.result()
            pytest.fail("the concurrent operation did not wait")
        time.sleep(0.02)
    pytest.fail("timed out waiting for a lock waiter")


class Pause:
    """A register step hook that stops at ``step`` until released and
    records the backend pid of the paused transaction."""

    def __init__(self, step: str, *, abort_after_release: bool = False):
        self.step = step
        self.abort_after_release = abort_after_release
        self.reached = threading.Event()
        self.release = threading.Event()
        self.pid: int | None = None
        self.clock = None

    def __call__(self, name, db) -> None:
        if name != self.step or self.reached.is_set():
            return
        self.pid, self.clock = db.execute(
            text("SELECT pg_backend_pid(), clock_timestamp()")).one()
        self.reached.set()
        if not self.release.wait(PAUSE_LIMIT):
            raise RuntimeError("pause was never released")
        if self.abort_after_release:
            raise RuntimeError("transaction aborted by the test after its pause")

    def wait_reached(self, future=None) -> None:
        deadline = time.monotonic() + PAUSE_LIMIT
        while not self.reached.wait(0.02):
            if future is not None and future.done():
                future.result()
                pytest.fail("the paused operation finished before its pause")
            if time.monotonic() > deadline:
                pytest.fail("pause not reached")


def hold_scope_lock(pg, scope_key: str = "test_scope") -> Session:
    """A session holding the scope row ``FOR UPDATE`` (open transaction);
    the caller rolls it back and closes it."""
    db = pg()
    db.execute(text("SELECT id FROM external_api_account_scopes WHERE key = :k "
                    "FOR UPDATE"), {"k": scope_key})
    return db
