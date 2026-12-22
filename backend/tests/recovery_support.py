"""Shared helpers for the WP5 recovery tests (phase 3.5.3, D32,
decisions 122-129; implementation design 6.6, 6.11.7, 7.1-7.3, 12.3,
12.6).

Everything runs in the disposable per-test schema of the ``pg`` fixture
(``TEST_DATABASE_URL``). Stale runs are inserted with raw SQL relative
to the database clock (``insert_running_run``); request rows are planned
through a test register and moved on through the real update guard.
"""

from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.ingestion.requests.recovery import FailStaleReport, StaleRunRecovery
from app.ingestion.sources.launch_library_2 import commands
from request_register_support import (
    STALE_AFTER,
    create_run,
    create_source,
    make_register,
    raw_sending,
)

STALE_MINUTES = int(STALE_AFTER.total_seconds() // 60)
STALE_AGE = STALE_AFTER + timedelta(minutes=1)
FRESH_AGE = STALE_AFTER - timedelta(minutes=1)
RUN_SUMMARY_TAIL = (
    f"(stale after {int(STALE_AFTER.total_seconds())} s); the process was "
    "presumably interrupted"
)


def recovery_settings(lock_timeout_seconds: int = 10) -> Settings:
    return Settings.from_env({
        "APP_ENV": "test",
        "INGESTION_STALE_AFTER_MINUTES": str(STALE_MINUTES),
        "INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS": str(lock_timeout_seconds),
    })


def fail_stale(pg: sessionmaker[Session], *, lock_timeout_seconds: int = 10,
               step_hook=None, session: Session | None = None) -> tuple[int, str]:
    """``ingestion fail-stale`` (the command function) in its own session."""
    with (session if session is not None else pg()) as db:
        return commands.fail_stale_command(
            db, settings=recovery_settings(lock_timeout_seconds), step_hook=step_hook,
        )


def recover(pg: sessionmaker[Session], *, lock_timeout: timedelta = timedelta(seconds=10),
            step_hook=None, recovery_class=StaleRunRecovery) -> FailStaleReport:
    with pg() as db:
        return recovery_class(
            db, stale_after=STALE_AFTER, lock_timeout=lock_timeout, step_hook=step_hook,
        ).run()


def stale_source_run(pg, key: str = "source_a", scope: str = "test_scope",
                     age: timedelta = STALE_AGE) -> tuple[int, int]:
    source_id = create_source(pg, key, scope)
    return source_id, create_run(pg, source_id, age)


def plan_row(pg, source_id: int, run_id: int, request_type: str = "test_request") -> int:
    return make_register(pg, source_id, run_id).plan(request_type, {}).id


def sending_row(pg, source_id: int, run_id: int, request_type: str = "test_request") -> int:
    request_id = plan_row(pg, source_id, run_id, request_type)
    raw_sending(pg, request_id)
    return request_id


def shift_request_ids(pg, start: int = 1000) -> None:
    """Move the request id sequence of the disposable schema far away from
    the run ids, so that a report line can be checked for request ids."""
    with pg() as db, db.begin():
        db.execute(text(
            "SELECT setval(pg_get_serial_sequence('external_api_requests', 'id'), :v)"),
            {"v": start})


class Counter:
    """A step hook that calls ``action(db)`` when ``step`` is reached for
    the ``nth`` time (1-based)."""

    def __init__(self, step: str, nth: int, action):
        self.step = step
        self.nth = nth
        self.action = action
        self.seen = 0

    def __call__(self, name, db) -> None:
        if name != self.step:
            return
        self.seen += 1
        if self.seen == self.nth:
            self.action(db)
