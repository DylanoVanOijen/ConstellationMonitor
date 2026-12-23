"""The terminal transition guard (implementation design 6.12.3-6.12.5;
D33, decisions 132-135; D34, decisions 141, 142).

Every production transition of a ``running`` run to a terminal status
that can compete with request governance goes through this module, in
one transaction of the importer's session (session A) with the order::

    set_config('lock_timeout', L)  ->  account scope FOR UPDATE
    ->  import run FOR NO KEY UPDATE  ->  status check  ->  transition

* ``complete``: completion (``completed`` / ``completed_with_warnings``)
  only when the run has no ``planned`` or ``sending`` request; otherwise
  ``failed`` with ``internal_error`` and
  ``open_requests_at_completion: planned=N sending=M`` (decision 133).
* ``fail``: the ordinary failure of the LL2 importer (including 6.11.3
  L7) with the original category and safe summary, only for a run that
  is still ``running``; an ended run is left unchanged (decision 81).

A lock timeout (``55P03``) rolls the whole transaction back: no run-only
fallback, no second attempt, the run stays ``running`` (decisions 135,
142); ``ingestion fail-stale`` recovers it later. An uncertain commit is
reported as uncertain and never retried (decision 137). The guard never
writes a request row and never writes ``interrupted``.

Stale-run recovery keeps its own implementation (``recovery.py``). The
service primitives ``complete_import_run`` and ``fail_import_run`` may
be called for a ``running`` run in production code **only** from here
(architecture test TT-9). ``pending -> failed`` is the limited exception
of decision 141 and has no production caller.

The optional ``step_hook`` exists only for deterministic tests.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.registry import AdapterRegistry
from app.ingestion.requests.register import (
    _LOCK_NOT_AVAILABLE,
    _SET_LOCK_TIMEOUT,
    _lock_timeout_ms,
    _sqlstate,
)
from app.models.external_api import (
    ExternalApiAccountScope,
    ExternalApiRequest,
    ExternalDataSourceAccountScope,
)
from app.models.ingestion import ImportRun
from app.schemas.ingestion import ImportRunCompletion, ImportRunFailure
from app.services.ingestion_service import ImportRunService, _lock_import_run

logger = get_ingestion_logger("app.ingestion.requests.run_termination")

StepHook = Callable[[str, Session], None]

STEP_COMPLETION_AFTER_SCOPE_LOCK = "completion:after_scope_lock"
STEP_COMPLETION_AFTER_CHECK = "completion:after_check"
STEP_COMPLETION_BEFORE_COMMIT = "completion:before_commit"
STEP_FAILURE_AFTER_SCOPE_LOCK = "failure:after_scope_lock"
STEP_FAILURE_BEFORE_COMMIT = "failure:before_commit"

OPEN_REQUEST_STATUSES = ("planned", "sending")
SUMMARY_OPEN_REQUESTS = "open_requests_at_completion"

# Outcomes of a guard transaction.
COMPLETED = "completed"            # completion committed
FAILED = "failed"                  # failure transition committed
OPEN_REQUESTS = "open_requests"    # completion found open requests: run failed (decision 133)
NOT_RUNNING = "not_running"        # run already ended: nothing written (decision 81)
LOCK_TIMEOUT = "lock_timeout"      # 55P03: rolled back, run still running (decisions 135, 142)
NOT_EXECUTED = "not_executed"      # another error before the commit: rolled back
UNCERTAIN = "uncertain"            # the commit failed: outcome unknown (decision 137)


@dataclass(frozen=True)
class TransitionResult:
    """What a guard transaction did. ``run_status`` is the status read
    under the locks (``None`` when it was not read); ``error_type`` names
    the exception class of a ``not_executed``/``uncertain`` outcome."""

    outcome: str
    run_status: str | None = None
    error_type: str | None = None
    planned: int = 0
    sending: int = 0

    @property
    def committed(self) -> bool:
        return self.outcome in (COMPLETED, FAILED, OPEN_REQUESTS)


class TerminalTransitionLockTimeout(Exception):
    """Internal: the scope or run lock was not obtained within ``L``."""


class TerminalTransitionGuard:
    """The guard for one run, in the importer's session ``db``.

    ``db`` must be outside a transaction when a method is called: for
    the completion directly after a committed heartbeat and the sealing
    (6.12.2), for the failure directly after the rollback of the failed
    work (6.12.3, step 0).
    """

    def __init__(
        self,
        db: Session,
        import_run_id: int,
        *,
        lock_timeout: timedelta,
        registry: AdapterRegistry | None = None,
        step_hook: StepHook | None = None,
    ):
        self._db = db
        self._run_id = import_run_id
        self._lock_timeout_ms = str(_lock_timeout_ms(lock_timeout))
        self._runs = ImportRunService(db, registry)
        self._step_hook = step_hook

    # --- Completion (D33, decisions 132, 133) ---------------------------------

    def complete(self, completion: ImportRunCompletion) -> TransitionResult:
        """Steps 1-9 of the completion flow. Raises, after a rollback,
        any error that is neither a lock timeout nor a commit failure
        (for example a ``ServiceValidationError`` of
        ``complete_import_run``): the importer then takes the failure
        transition with that error."""
        self._require_no_transaction()
        try:
            run = self._lock_scope_and_run(STEP_COMPLETION_AFTER_SCOPE_LOCK)
            if run.status != "running":
                self._rollback()
                return TransitionResult(NOT_RUNNING, run.status)
            planned, sending = self._open_requests()
            self._step(STEP_COMPLETION_AFTER_CHECK)
            if planned or sending:
                self._runs.fail_import_run(self._run_id, ImportRunFailure(
                    error_category="internal_error",
                    error_summary=(f"{SUMMARY_OPEN_REQUESTS}: planned={planned} "
                                   f"sending={sending}"),
                ))
                outcome = OPEN_REQUESTS
            else:
                self._runs.complete_import_run(self._run_id, completion)
                outcome = COMPLETED
            self._step(STEP_COMPLETION_BEFORE_COMMIT)
        except TerminalTransitionLockTimeout:
            return TransitionResult(LOCK_TIMEOUT)
        except BaseException:
            self._rollback()
            raise
        return self._commit(outcome, "failed" if outcome == OPEN_REQUESTS else completion.status,
                            planned, sending)

    # --- Failure (D34, decisions 141, 142) ----------------------------------

    def fail(self, error_category: str, error_summary: str) -> TransitionResult:
        """Steps 1-7 of the failure flow, with the original category and
        safe summary. Never raises for an ordinary error (N4, decision
        137): a lock timeout, a conflict, another error or an uncertain
        commit is returned as the outcome, so the original error stays
        the primary one. ``BaseException`` (for example
        ``KeyboardInterrupt``) is propagated after a rollback."""
        if self._db.in_transaction():
            self._rollback()  # step 0: the failed work is rolled back
        try:
            run = self._lock_scope_and_run(STEP_FAILURE_AFTER_SCOPE_LOCK)
            if run.status != "running":
                self._rollback()
                return TransitionResult(NOT_RUNNING, run.status)
            self._runs.fail_import_run(self._run_id, ImportRunFailure(
                error_category=error_category, error_summary=error_summary,
            ))
            self._step(STEP_FAILURE_BEFORE_COMMIT)
        except TerminalTransitionLockTimeout:
            return TransitionResult(LOCK_TIMEOUT)
        except Exception as exc:  # noqa: BLE001 - reported, never masks the original
            self._rollback()
            logger.error(
                "Failure transition not executed: import_run_id=%s error_type=%s",
                self._run_id, type(exc).__name__,
            )
            return TransitionResult(NOT_EXECUTED, error_type=type(exc).__name__)
        except BaseException:
            self._rollback()
            raise
        return self._commit(FAILED, "failed")

    # --- Internals ----------------------------------------------------------

    def _require_no_transaction(self) -> None:
        if self._db.in_transaction():
            raise RuntimeError(
                "terminal transition guard called with an open transaction in the "
                "importer's session")

    def _lock_scope_and_run(self, step: str) -> ImportRun:
        """Steps 1-4: autobegin, lock timeout ``L``, scope ``FOR UPDATE``
        (L-scope), run ``FOR NO KEY UPDATE`` (L-run, ``populate_existing``)."""
        db = self._db
        try:
            db.execute(_SET_LOCK_TIMEOUT, {"lock_timeout_ms": self._lock_timeout_ms})
            scope_id = db.scalar(
                select(ExternalDataSourceAccountScope.account_scope_id)
                .join(ImportRun, ImportRun.external_data_source_id
                      == ExternalDataSourceAccountScope.external_data_source_id)
                .where(ImportRun.id == self._run_id)
            )
            if scope_id is None:
                raise LookupError("missing_account_scope_link")
            db.execute(
                select(ExternalApiAccountScope.id)
                .where(ExternalApiAccountScope.id == scope_id)
                .with_for_update()
            ).scalar_one()
            self._step(step)
            return _lock_import_run(db, self._run_id)
        except DBAPIError as exc:
            if _sqlstate(exc) == _LOCK_NOT_AVAILABLE:
                self._rollback()
                raise TerminalTransitionLockTimeout() from None
            raise

    def _open_requests(self) -> tuple[int, int]:
        rows = dict(self._db.execute(
            select(ExternalApiRequest.status, func.count())
            .where(ExternalApiRequest.import_run_id == self._run_id,
                   ExternalApiRequest.status.in_(OPEN_REQUEST_STATUSES))
            .group_by(ExternalApiRequest.status)
        ).all())
        return rows.get("planned", 0), rows.get("sending", 0)

    def _commit(self, outcome: str, status: str, planned: int = 0,
                sending: int = 0) -> TransitionResult:
        try:
            self._db.commit()
        except Exception as exc:  # noqa: BLE001 - uncertain, never retried
            self._rollback()
            logger.error(
                "Terminal transition commit outcome uncertain: import_run_id=%s "
                "outcome=%s error_type=%s", self._run_id, outcome, type(exc).__name__,
            )
            return TransitionResult(UNCERTAIN, error_type=type(exc).__name__)
        return TransitionResult(outcome, status, planned=planned, sending=sending)

    def _rollback(self) -> None:
        try:
            self._db.rollback()
        except Exception:  # noqa: BLE001 - must not mask the classified outcome
            pass

    def _step(self, name: str) -> None:
        if self._step_hook is not None:
            self._step_hook(name, self._db)
