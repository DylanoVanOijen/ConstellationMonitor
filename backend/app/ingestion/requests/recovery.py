"""Stale-run recovery and the request backstop (phase 3.5.3, WP5).

Designed in docs/phase-3-5-3-implementation-design.md, sections 7.1 to
7.3, and decided in D32 (decisions 122-129):

* one transaction per stale-run candidate: lock timeout, account scope
  ``FOR UPDATE`` (L-scope), run ``FOR NO KEY UPDATE SKIP LOCKED``,
  ``clock_timestamp()`` after both locks, status and stale re-check in
  SQL, request rows ``planned -> not_sent`` and ``sending -> unknown``
  (category ``interrupted``), run ``failed`` (``interrupted``), commit;
* afterwards the backstop: one transaction per account scope that still
  has open rows of ended runs;
* a lock timeout (``55P03``) rolls back that transaction and skips the
  scope for the rest of the invocation (``timed_out_scopes``, decision
  124); any other error or an uncertain commit stops at once (decision
  123); a candidate without an account-scope link is an integrity
  finding and is left unchanged (decision 128).

This module is the only writer of the reserved error category
``interrupted`` on request rows (decision 129). It never sends HTTP
requests, never creates a retry and never calls the request gate.

``StaleRunRecovery`` owns the transactions of one invocation; the
``ImportRunService`` methods it calls only handle the run row and flush.
The optional ``step_hook`` exists only for deterministic tests; it is
``None`` in production and then has no effect.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from sqlalchemy import Text, case, cast, func, literal, select, update
from sqlalchemy.orm import Session

from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.requests.liveness import stale_running_runs_query
from app.ingestion.requests.register import (
    _LOCK_NOT_AVAILABLE,
    _SET_LOCK_TIMEOUT,
    _lock_timeout_ms,
    _sqlstate,
)
from app.ingestion.requests.vocabulary import RECOVERY_ERROR_CATEGORY
from app.models.external_api import (
    ExternalApiAccountScope,
    ExternalApiRequest,
    ExternalDataSourceAccountScope,
)
from app.models.ingestion import ExternalDataSource, ImportRun
from app.services.ingestion_service import ImportRunService

logger = get_ingestion_logger("app.ingestion.requests.recovery")

StepHook = Callable[[str, Session], None]

# Test-only pause points (implementation design 5.1, WP5). Without a hook
# nothing happens at these points.
STEP_AFTER_CANDIDATES = "recovery:after_candidates"
STEP_AFTER_SCOPE_LOCK = "recovery:after_scope_lock"
STEP_AFTER_RUN_LOCK = "recovery:after_run_lock"
STEP_BEFORE_COMMIT = "recovery:before_commit"
STEP_BACKSTOP_AFTER_SCOPE_LOCK = "backstop:after_scope_lock"
STEP_BACKSTOP_BEFORE_COMMIT = "backstop:before_commit"

# The integrity finding of decision 128.
FINDING_MISSING_ACCOUNT_SCOPE_LINK = "missing_account_scope_link"

ENDED_RUN_STATUSES = ("completed", "completed_with_warnings", "failed")
OPEN_REQUEST_STATUSES = ("planned", "sending")

_REQUESTS = ExternalApiRequest.__table__
_RUNS = ImportRun.__table__


def stale_request_summary(run_id: int) -> str:
    """Summary of request rows recovered on the stale path (decision 126)."""
    return f"Recovered by fail-stale: import run {run_id} was stale"


# --- Results ---------------------------------------------------------------


@dataclass(frozen=True)
class StaleCandidate:
    run_id: int
    source_key: str
    scope_id: int | None
    scope_key: str | None


@dataclass(frozen=True)
class RecoveredRun:
    run_id: int
    source_key: str
    not_sent: int
    unknown: int


@dataclass(frozen=True)
class BackstopScope:
    scope_id: int
    scope_key: str


@dataclass(frozen=True)
class BackstopResult:
    scope_id: int
    scope_key: str
    not_sent: int
    unknown: int
    run_ids: tuple[int, ...]


@dataclass(frozen=True)
class RecoveryStop:
    """Why and where the invocation stopped (decision 123).

    ``outcome`` is ``"not_executed"`` (rolled back before the commit) or
    ``"uncertain"`` (the commit failed or its result is unknown). The
    item is a run id (``phase == "stale_runs"``), a scope
    (``phase == "backstop"``) or nothing (``phase == "candidates"``:
    the candidate or scope query itself failed).
    """

    phase: str
    outcome: str
    error_type: str
    run_id: int | None = None
    scope: BackstopScope | None = None


@dataclass
class FailStaleReport:
    stale_after: timedelta
    recovered: list[RecoveredRun] = field(default_factory=list)
    locked: list[StaleCandidate] = field(default_factory=list)
    no_longer_stale: list[StaleCandidate] = field(default_factory=list)
    not_running: list[StaleCandidate] = field(default_factory=list)
    skipped_scope_timeout: list[StaleCandidate] = field(default_factory=list)
    integrity_findings: list[tuple[StaleCandidate, str]] = field(default_factory=list)
    # Scopes with a lock timeout, in order of occurrence, with the phase
    # in which the timeout occurred ("stale_runs" or "backstop").
    timed_out_scopes: list[tuple[BackstopScope, str]] = field(default_factory=list)
    backstop_ran: bool = False
    backstop: list[BackstopResult] = field(default_factory=list)
    backstop_skipped: list[BackstopScope] = field(default_factory=list)
    stop: RecoveryStop | None = None
    not_processed_runs: list[StaleCandidate] = field(default_factory=list)
    not_processed_scopes: list[BackstopScope] = field(default_factory=list)

    @property
    def stopped(self) -> bool:
        return self.stop is not None

    @property
    def incomplete(self) -> bool:
        """At least one scope was skipped because of a lock timeout."""
        return bool(self.timed_out_scopes)


class _ScopeLockTimeout(Exception):
    pass


class _Stop(Exception):
    def __init__(self, stop: RecoveryStop):
        self.stop = stop


# --- Recovery --------------------------------------------------------------


class StaleRunRecovery:
    """One ``ingestion fail-stale`` invocation on ``db``.

    ``stale_after`` is the stale threshold T (decision 67) and
    ``lock_timeout`` the transaction-local lock timeout L of every
    transaction (decision 97). ``step_hook`` is for deterministic tests
    only (default ``None``: no effect).
    """

    def __init__(
        self,
        db: Session,
        *,
        stale_after: timedelta,
        lock_timeout: timedelta,
        step_hook: StepHook | None = None,
    ):
        if not isinstance(stale_after, timedelta) or stale_after <= timedelta(0):
            raise ValueError("stale_after must be positive")
        self._db = db
        self._stale_after = stale_after
        self._lock_timeout_ms = str(_lock_timeout_ms(lock_timeout))
        self._step_hook = step_hook
        self._runs = ImportRunService(db)

    def run(self) -> FailStaleReport:
        """(1) the stale-run loop, (2) the backstop, unless the loop
        stopped (decision 127); the caller formats the report."""
        report = FailStaleReport(self._stale_after)
        timed_out: set[int] = set()
        try:
            self._stale_runs(report, timed_out)
            report.backstop_ran = True
            self._backstop(report, timed_out)
        except _Stop as stop:
            report.stop = stop.stop
        return report

    # --- (1) stale runs -----------------------------------------------------

    def _stale_runs(self, report: FailStaleReport, timed_out: set[int]) -> None:
        candidates = self._read(self._candidates, "candidates")
        self._step(STEP_AFTER_CANDIDATES)
        for index, candidate in enumerate(candidates):
            if candidate.scope_id is None:
                report.integrity_findings.append(
                    (candidate, FINDING_MISSING_ACCOUNT_SCOPE_LINK))
                logger.warning(
                    "fail-stale integrity finding %s: import_run_id=%s source=%s",
                    FINDING_MISSING_ACCOUNT_SCOPE_LINK, candidate.run_id,
                    candidate.source_key,
                )
                continue
            if candidate.scope_id in timed_out:
                report.skipped_scope_timeout.append(candidate)
                continue
            try:
                self._recover_candidate(candidate, report)
            except _ScopeLockTimeout:
                timed_out.add(candidate.scope_id)
                report.timed_out_scopes.append(
                    (BackstopScope(candidate.scope_id, candidate.scope_key or ""),
                     "stale_runs"))
                report.skipped_scope_timeout.append(candidate)
                logger.warning(
                    "fail-stale: account scope lock timeout; scope skipped for "
                    "this invocation: scope=%s import_run_id=%s",
                    candidate.scope_key, candidate.run_id,
                )
            except _Stop:
                report.not_processed_runs.extend(candidates[index + 1:])
                raise

    def _candidates(self) -> list[StaleCandidate]:
        query = stale_running_runs_query(
            self._stale_after,
            ImportRun.id,
            ExternalDataSource.key,
            ExternalDataSourceAccountScope.account_scope_id,
            ExternalApiAccountScope.key,
        )
        query = query.join(
            ExternalDataSource,
            ExternalDataSource.id == ImportRun.external_data_source_id,
        ).outerjoin(
            ExternalApiAccountScope,
            ExternalApiAccountScope.id == ExternalDataSourceAccountScope.account_scope_id,
        )
        return [
            StaleCandidate(run_id, source_key, scope_id, scope_key)
            for run_id, source_key, scope_id, scope_key in self._db.execute(query)
        ]

    def _recover_candidate(self, candidate: StaleCandidate,
                           report: FailStaleReport) -> None:
        db = self._db
        run_id = candidate.run_id
        try:
            db.execute(_SET_LOCK_TIMEOUT, {"lock_timeout_ms": self._lock_timeout_ms})  # (1)
            self._lock_scope(candidate.scope_id)                                        # (2)
            self._step(STEP_AFTER_SCOPE_LOCK)
            run = self._runs.lock_import_run_skip_locked(run_id)                         # (3) (4)
            if run is None:
                self._rollback()
                report.locked.append(candidate)
                return
            self._step(STEP_AFTER_RUN_LOCK)
            outcome, now = self._runs.stale_recheck(run, self._stale_after)             # (5)-(7)
            if outcome != "stale":
                self._rollback()
                (report.not_running if outcome == "not_running"
                 else report.no_longer_stale).append(candidate)
                return
            summary = stale_request_summary(run_id)
            not_sent = self._finish_open_rows(run_id, "planned", "not_sent", summary)   # (8)
            unknown = self._finish_open_rows(run_id, "sending", "unknown", summary)
            self._runs.fail_stale_import_run(run, self._stale_after, now)               # (9) (10)
            self._step(STEP_BEFORE_COMMIT)
        except Exception as exc:  # noqa: BLE001 - classified, never re-raised raw
            self._rollback()
            if _sqlstate(exc) == _LOCK_NOT_AVAILABLE:
                raise _ScopeLockTimeout() from None
            raise self._stop("stale_runs", "not_executed", exc, run_id=run_id) from None
        self._commit("stale_runs", run_id=run_id)                                       # (11)
        report.recovered.append(
            RecoveredRun(run_id, candidate.source_key, not_sent, unknown))
        logger.info(
            "fail-stale recovered import run %s (source=%s): requests not_sent=%s "
            "unknown=%s", run_id, candidate.source_key, not_sent, unknown,
        )

    def _finish_open_rows(self, run_id: int, status: str, new_status: str,
                          summary: str) -> int:
        result = self._db.execute(
            update(_REQUESTS)
            .where(_REQUESTS.c.import_run_id == run_id, _REQUESTS.c.status == status)
            .values(
                status=new_status,
                finished_at=func.clock_timestamp(),
                error_category=RECOVERY_ERROR_CATEGORY,
                error_summary=summary,
            )
        )
        return result.rowcount

    # --- (2) backstop -------------------------------------------------------

    def _backstop(self, report: FailStaleReport, timed_out: set[int]) -> None:
        scopes = self._read(self._backstop_scopes, "backstop")
        for index, scope in enumerate(scopes):
            if scope.scope_id in timed_out:
                report.backstop_skipped.append(scope)
                continue
            try:
                result = self._backstop_scope(scope)
            except _ScopeLockTimeout:
                timed_out.add(scope.scope_id)
                report.timed_out_scopes.append((scope, "backstop"))
                report.backstop_skipped.append(scope)
                logger.warning(
                    "fail-stale backstop: account scope lock timeout; scope "
                    "skipped for this invocation: scope=%s", scope.scope_key,
                )
                continue
            except _Stop:
                report.not_processed_scopes.extend(scopes[index + 1:])
                raise
            if result.not_sent or result.unknown:
                report.backstop.append(result)

    def _backstop_scopes(self) -> list[BackstopScope]:
        """Scopes from the open rows themselves (decision 128), not from
        the source link."""
        rows = self._db.execute(
            select(ExternalApiAccountScope.id, ExternalApiAccountScope.key)
            .where(ExternalApiAccountScope.id.in_(
                select(_REQUESTS.c.account_scope_id)
                .join(_RUNS, _RUNS.c.id == _REQUESTS.c.import_run_id)
                .where(_REQUESTS.c.status.in_(OPEN_REQUEST_STATUSES),
                       _RUNS.c.status.in_(ENDED_RUN_STATUSES))
            ))
            .order_by(ExternalApiAccountScope.id)
        )
        return [BackstopScope(scope_id, key) for scope_id, key in rows]

    def _backstop_scope(self, scope: BackstopScope) -> BackstopResult:
        db = self._db
        try:
            db.execute(_SET_LOCK_TIMEOUT, {"lock_timeout_ms": self._lock_timeout_ms})
            self._lock_scope(scope.scope_id)
            self._step(STEP_BACKSTOP_AFTER_SCOPE_LOCK)
            # A separate statement after the scope lock: it reads the run
            # status committed at this moment (READ COMMITTED).
            rows = db.execute(
                update(_REQUESTS)
                .where(
                    _RUNS.c.id == _REQUESTS.c.import_run_id,
                    _REQUESTS.c.account_scope_id == scope.scope_id,
                    _REQUESTS.c.status.in_(OPEN_REQUEST_STATUSES),
                    _RUNS.c.status.in_(ENDED_RUN_STATUSES),
                )
                .values(
                    status=case((_REQUESTS.c.status == "planned", literal("not_sent")),
                                else_=literal("unknown")),
                    finished_at=func.clock_timestamp(),
                    error_category=RECOVERY_ERROR_CATEGORY,
                    error_summary=(
                        literal("Recovered by the backstop: import run ")
                        + cast(_REQUESTS.c.import_run_id, Text)
                        + literal(" had already ended")
                    ),
                )
                .returning(_REQUESTS.c.import_run_id, _REQUESTS.c.status)
            ).all()
            self._step(STEP_BACKSTOP_BEFORE_COMMIT)
        except Exception as exc:  # noqa: BLE001 - classified, never re-raised raw
            self._rollback()
            if _sqlstate(exc) == _LOCK_NOT_AVAILABLE:
                raise _ScopeLockTimeout() from None
            raise self._stop("backstop", "not_executed", exc, scope=scope) from None
        self._commit("backstop", scope=scope)
        result = BackstopResult(
            scope.scope_id, scope.scope_key,
            not_sent=sum(1 for _, status in rows if status == "not_sent"),
            unknown=sum(1 for _, status in rows if status == "unknown"),
            run_ids=tuple(sorted({run_id for run_id, _ in rows})),
        )
        if rows:
            logger.warning(
                "fail-stale backstop: scope=%s requests not_sent=%s unknown=%s "
                "runs=%s", scope.scope_key, result.not_sent, result.unknown,
                list(result.run_ids),
            )
        return result

    # --- Transactions --------------------------------------------------------

    def _lock_scope(self, scope_id: int) -> None:
        self._db.execute(
            select(ExternalApiAccountScope.id)
            .where(ExternalApiAccountScope.id == scope_id)
            .with_for_update()
        ).scalar_one()

    def _read(self, query: Callable[[], Any], phase: str) -> Any:
        """A read-only query in its own short transaction, without locks."""
        try:
            rows = query()
        except Exception as exc:  # noqa: BLE001 - classified, never re-raised raw
            self._rollback()
            raise self._stop(phase, "not_executed", exc) from None
        self._rollback()
        return rows

    def _commit(self, phase: str, *, run_id: int | None = None,
                scope: BackstopScope | None = None) -> None:
        """Commit; a failing commit leaves the outcome uncertain: never
        reported as failed or as succeeded, and never retried
        (decision 123)."""
        try:
            self._db.commit()
        except Exception as exc:  # noqa: BLE001 - classified, never re-raised raw
            self._rollback()
            raise self._stop(phase, "uncertain", exc, run_id=run_id, scope=scope) from None

    def _rollback(self) -> None:
        try:
            self._db.rollback()
        except Exception:  # noqa: BLE001 - must not mask the classified error
            pass

    @staticmethod
    def _stop(phase: str, outcome: str, exc: BaseException, *,
              run_id: int | None = None, scope: BackstopScope | None = None) -> _Stop:
        error_type = type(exc).__name__
        logger.error(
            "fail-stale stopped: phase=%s outcome=%s error_type=%s "
            "import_run_id=%s scope=%s",
            phase, outcome, error_type, run_id, scope.scope_key if scope else None,
        )
        return _Stop(RecoveryStop(phase, outcome, error_type, run_id, scope))

    def _step(self, name: str) -> None:
        if self._step_hook is not None:
            self._step_hook(name, self._db)

