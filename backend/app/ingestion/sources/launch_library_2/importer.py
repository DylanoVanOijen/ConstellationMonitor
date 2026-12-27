"""Launch Library 2 import runs (design sections 2, 3, 4 and 6).

The importer owns the transactions: one commit per completed window (or
per page of a tie window, or per lookup batch), a savepoint per launch
and a nested savepoint per payload flight; services only flush. A
run-level failure rolls back the current window and is recorded through
the terminal transition guard in a new transaction; windows committed
earlier stay.

Request governance (phase 3.5.3, WP6a; implementation design 6.12, 9):
every HTTP attempt is registered and gated by a ``RequestRegister`` of
the run (its own session), preceded by a committed heartbeat and the
transaction controls of decision 146. Completion and failure of the run
go through the terminal transition guard (``requests/run_termination``:
scope -> run, lock timeout ``L``; D33, D34, decisions 132-135, 141, 142).
A lookup batch is split into an HTTP phase A, a data phase B that
commits, and an HTTP phase C (decision 80), so no heartbeat ever falls
inside uncommitted writes.

At most one run per data source is active: creating, retrying and
starting lock the ``external_data_sources`` row and refuse while a
``pending`` or ``running`` run exists. Runs are created and started in
the same transaction.

The checkpoint is derived (section 6.1): the largest ``window_to`` of
``completed`` initial/incremental runs with the same scope.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import cast, func, literal, select
from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.ingestion.budget import (
    COMMIT_DBAPI,
    SQLSTATE_IDLE_IN_TRANSACTION_TIMEOUT,
    SQLSTATE_LOCK_NOT_AVAILABLE,
    SQLSTATE_QUERY_CANCELED,
    SUMMARY_COMMIT_OUTCOME_UNCERTAIN,
    IngestionCommitPreparationError,
    commit_phase_of,
    connection_lost,
    database_failure_summary,
    sqlstate_of,
)
from app.ingestion.engine import check_ingestion_session_factory
from app.ingestion.redaction import get_ingestion_logger, redact_sensitive_text
from app.ingestion.registry import AdapterRegistry, adapter_registry
from app.ingestion.requests.errors import RequestRegisterConfigurationError
from app.ingestion.requests.policy import LL2_MAX_IDS, LL2RequestPolicy
from app.ingestion.requests.register import RequestRegister
from app.ingestion.requests.run_termination import (
    COMPLETED,
    LOCK_TIMEOUT,
    NOT_EXECUTED,
    NOT_RUNNING,
    OPEN_REQUESTS,
    UNCERTAIN,
    StepHook,
    TerminalTransitionGuard,
    TransitionResult,
)
from app.ingestion.sources.launch_library_2 import parser as P
from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.client import (
    LL2BudgetExceededError,
    LL2Client,
    LL2ClientError,
    LL2ConfigurationError,
    LL2ImportRunNotRunningError,
    LL2PageResponse,
    LL2ParseError,
    LL2Request,
    LL2SourceError,
)
from app.ingestion.sources.launch_library_2.config import (
    ADAPTER_VERSION,
    LL2Settings,
    check_paging_bounds,
)
from app.ingestion.sources.launch_library_2.fingerprint import (
    CURRENT_FINGERPRINT_VERSION,
    LAUNCH,
    PAYLOAD_FLIGHT,
)
from app.ingestion.sources.launch_library_2.parser import (
    LaunchParseError,
    split_launch,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LL2RunParameters,
    LL2Scope,
    LL2SourceConfiguration,
    RunKind,
    format_api_datetime,
)
from app.ingestion.sources.launch_library_2.windows import (
    FLOOR,
    ONE_SECOND,
    TiePass,
    Window,
    WindowPlanner,
    incremental_window_from,
    scope_has_unwindowed_records,
    window_to_for,
)
from app.models.ingestion import (
    ExternalDataSource,
    ExternalRecord,
    ExternalRecordObservation,
    ExternalRecordPayload,
    ImportRun,
)
from app.schemas.ingestion import (
    ImportRunCompletion,
    ImportRunCreate,
    PayloadRegistration,
)
from app.services.errors import (
    ServiceConflictError,
    ServiceValidationError,
    SubjectConflictError,
)
from app.services.ingestion_service import (
    CURRENT_OBSERVATION_ORDER,
    ExternalRecordService,
    ImportRunService,
    commit_heartbeat,
)

logger = get_ingestion_logger("app.ingestion.ll2")

WARNINGS_FORMAT = "ll2-warnings v1"
MAX_WARNING_ITEMS = 20
# One id-lookup batch is one launch_id_lookup request, whose ``ids`` the
# policy bounds (9.3.1 (3)): one source for both (D34, decision 147).
LOOKUP_BATCH_SIZE = LL2_MAX_IDS
# PostgreSQL-only query (the importer runs on PostgreSQL).
FLIGHT_IDS_PATH = "$.rocket.payloads[*].id"
CHECKPOINT_KINDS = ("initial", "incremental")
ACTIVE_STATUSES = ("pending", "running")

# Informational reconciliation findings (section 4.1).
NOT_FOUND_AT_SOURCE = "not_found_at_source"
OUT_OF_SCOPE = "out_of_scope"
PAYLOAD_FLIGHT_NOT_LISTED = "payload_flight_not_listed"


# Importer step marked on a database error of the heartbeat (6.11.9.4:
# ``55P03`` there is ``import_run_lock_timeout``); the exception type is
# kept, only an attribute is added.
_STEP_ATTRIBUTE = "ingestion_step"
_STEP_HEARTBEAT = "heartbeat"


class ImporterCommitUncertain(SQLAlchemyError):
    """A commit of the importer's own session failed during the DBAPI
    ``COMMIT`` (commit phase (b), 6.11.9.7, WB-11): the outcome is
    uncertain, whatever the SQLSTATE and the connection state. Run
    category ``database_error``, summary ``commit_outcome_uncertain``."""

    summary = SUMMARY_COMMIT_OUTCOME_UNCERTAIN

    def __init__(self, original: BaseException):
        self.original = original
        super().__init__(
            f"Commit outcome uncertain ({type(original).__name__})")


class LL2ImportError(Exception):
    """The run cannot be created or started (nothing was registered)."""


@dataclass
class _RunCreation:
    """What run creation knows before its commit: the id of the run row
    it flushed (``None`` until then). Only used for the message of an
    uncertain commit (WB-6, 6.11.9.4); no extra statement is needed."""

    run_id: int | None = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- Warnings and findings ---------------------------------------------------


@dataclass(frozen=True)
class WarningItem:
    entity_type: str
    external_id: str
    category: str
    detail: str = ""

    def line(self) -> str:
        detail = f" {self.detail}" if self.detail else ""
        return f"- {self.entity_type} {self.external_id} {self.category}{detail}"


@dataclass(frozen=True)
class Finding:
    category: str
    entity_type: str
    external_id: str
    detail: str = ""


class WarningLog:
    """Deduplicated warnings of one run, in order of occurrence."""

    def __init__(self, run_id: int):
        self.run_id = run_id
        self.items: list[WarningItem] = []
        self._keys: set[tuple[str, str, str]] = set()

    def add(self, entity_type: str, external_id: str | None, category: str,
            detail: str = "") -> bool:
        external_id = external_id or "-"
        key = (entity_type, external_id, category)
        if key in self._keys:
            return False
        self._keys.add(key)
        item = WarningItem(entity_type, external_id, category, detail)
        self.items.append(item)
        logger.warning(
            "LL2 warning: import_run_id=%s entity_type=%s external_id=%s "
            "category=%s %s",
            self.run_id, entity_type, external_id, category, detail,
        )
        return True

    def __bool__(self) -> bool:
        return bool(self.items)

    @property
    def categories(self) -> Counter[str]:
        return Counter(item.category for item in self.items)

    def summary(self) -> str:
        return format_warning_summary(self.items)


def format_warning_summary(items: list[WarningItem]) -> str:
    """The fixed, parseable warning summary format (section 6.5)."""
    categories = Counter(item.category for item in items)
    header = (
        f"{WARNINGS_FORMAT}; total={len(items)}; categories="
        + ",".join(f"{name}:{categories[name]}" for name in sorted(categories))
    )
    lines = [header] + [item.line() for item in items[:MAX_WARNING_ITEMS]]
    if len(items) > MAX_WARNING_ITEMS:
        lines.append(f"... and {len(items) - MAX_WARNING_ITEMS} more")
    return "\n".join(lines)


def parse_warning_summary(text: str | None) -> tuple[dict[str, int], list[str]]:
    """Categories and item lines of a stored warning summary (for
    ``status``); empty when it is not in the v1 format."""
    if not text or not text.startswith(WARNINGS_FORMAT):
        return {}, []
    header, *lines = text.splitlines()
    categories: dict[str, int] = {}
    _, _, part = header.partition("categories=")
    for entry in filter(None, part.split(",")):
        name, _, number = entry.partition(":")
        if number.isdigit():
            categories[name] = int(number)
    return categories, [line for line in lines if line.startswith("- ")]


@dataclass
class ImportReport:
    import_run_id: int
    run_key: str
    kind: str
    attempt: int
    window_from: datetime
    window_to: datetime
    status: str = "running"
    error_category: str | None = None
    error_summary: str | None = None
    counts: dict[str, int] = field(default_factory=dict)
    warnings: list[WarningItem] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    requests: int = 0
    # The run status read by the terminal transition guard or after a
    # decision 81 detection, when the importer did not write it itself.
    stored_run_status: str | None = None
    # Outcome of the terminal transition (run_termination outcomes).
    transition: str | None = None
    # Separate, safe statements about the terminal transition (6.12.5,
    # 6.12.8); the primary error stays in error_category/error_summary.
    notes: list[str] = field(default_factory=list)


# --- Run state ---------------------------------------------------------------


@dataclass
class _RunState:
    run_id: int
    params: LL2RunParameters
    warnings: WarningLog
    seen_launch_ids: set[str] = field(default_factory=set)
    failure_keys: set[str] = field(default_factory=set)
    findings: list[Finding] = field(default_factory=list)
    clock_checked: bool = False


def _raw_key(raw: Any) -> str:
    """Identifies a received launch in a tie pass, also without id."""
    identifier = P._identifier(raw.get("id")) if isinstance(raw, dict) else None
    if identifier is not None:
        return identifier.lower()
    canonical = json.dumps(raw, sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


# --- Importer ---------------------------------------------------------------


@dataclass(frozen=True)
class ClientHooks:
    """What the importer hands to a client (9.2): the run's request
    register, the committed heartbeat for ``before_attempt``,
    ``on_body_progress`` and ``on_wait``, and the session check of the
    transaction controls (decision 146)."""

    register: RequestRegister
    heartbeat: Callable[[], None]
    importer_in_transaction: Callable[[], bool]

    def client_kwargs(self) -> dict[str, Any]:
        return {
            "register": self.register,
            "before_attempt": self.heartbeat,
            "on_body_progress": self.heartbeat,
            "on_wait": self.heartbeat,
            "importer_in_transaction": self.importer_in_transaction,
        }


ClientFactory = Callable[[ClientHooks], LL2Client]


class LL2Importer:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        settings: LL2Settings,
        *,
        client_factory: ClientFactory | None = None,
        clock: Callable[[], datetime] = utcnow,
        registry: AdapterRegistry | None = None,
        app_settings: Settings | None = None,
        guard_step_hook: StepHook | None = None,
    ):
        check_paging_bounds(settings)  # D34, decision 149: fail-closed
        self.session_factory = session_factory
        self.registry = registry if registry is not None else adapter_registry
        self.settings = settings
        self.source_key = settings.source_key
        self.client_factory = client_factory or (
            lambda hooks: LL2Client(settings, **hooks.client_kwargs())
        )
        self.clock = clock
        # Central stale threshold and request-governance lock timeout L
        # (decisions 67, 97, 134, 142).
        self.app_settings = app_settings if app_settings is not None else get_settings()
        self.lock_timeout = timedelta(
            seconds=self.app_settings.ingestion_register_lock_timeout_seconds)
        # Test seam only (never set in production code).
        self.guard_step_hook = guard_step_hook

    # --- Public entry points -------------------------------------------------

    def run(self, kind: RunKind) -> ImportReport:
        """Create, start and execute a new run of ``kind``."""
        self._require_ingestion_engine()
        with self.session_factory() as db:
            with self._run_creation(db) as creation:
                source = self._lock_source(db)
                self._refuse_active_run(db, source)
                scope = self._configured_scope(source)
                now = self.clock()
                window_to = window_to_for(now, self.settings.commit_lag)
                if kind == "incremental":
                    checkpoint = find_checkpoint(db, source.id, scope)
                    if checkpoint is None:
                        raise LL2ImportError(
                            "No checkpoint for this scope: run an initial import first"
                        )
                    window_from = incremental_window_from(
                        checkpoint, self.settings.overlap
                    )
                else:
                    window_from = FLOOR
                params = LL2RunParameters(
                    kind=kind,
                    scope=scope,
                    window_from=window_from,
                    window_to=window_to,
                    page_size=self.settings.page_size,
                    fingerprint_version=CURRENT_FINGERPRINT_VERSION,
                    adapter_version=ADAPTER_VERSION,
                )
                runs = ImportRunService(db, self.registry)
                try:
                    run = runs.create_import_run(
                        self.source_key,
                        ImportRunCreate(
                            trigger_type="manual",
                            run_key=run_key_for(params),
                            parameters=params.model_dump(mode="json"),
                        ),
                    )
                    creation.run_id = run.id
                    runs.start_import_run(run.id, now=now)
                except (ServiceConflictError, ServiceValidationError) as exc:
                    db.rollback()
                    raise LL2ImportError(str(exc)) from None
                self._commit(db)
            return self._execute(db, source.id, run.id, run.run_key, run.attempt,
                                 params)

    def retry(self, import_run_id: int) -> ImportReport:
        """Retry a failed run with identical parameters (section 6.2)."""
        self._require_ingestion_engine()
        with self.session_factory() as db:
            with self._run_creation(db) as creation:
                source = self._lock_source(db)
                self._refuse_active_run(db, source)
                failed = db.get(ImportRun, import_run_id)
                if failed is None or failed.external_data_source_id != source.id:
                    raise LL2ImportError(
                        f"Import run {import_run_id} is not a run of '{self.source_key}'"
                    )
                runs = ImportRunService(db, self.registry)
                try:
                    retry = runs.retry_import_run(import_run_id)
                    creation.run_id = retry.id
                    params = LL2RunParameters.model_validate(retry.parameters)
                    runs.start_import_run(retry.id, now=self.clock())
                except (ServiceConflictError, ServiceValidationError) as exc:
                    db.rollback()
                    raise LL2ImportError(str(exc)) from None
                except ValueError as exc:
                    db.rollback()
                    raise LL2ImportError(
                        f"Import run {import_run_id} has no valid LL2 parameters"
                    ) from exc
                self._commit(db)
            return self._execute(db, source.id, retry.id, retry.run_key, retry.attempt,
                                 params)

    def _require_ingestion_engine(self) -> None:
        """The importer boundary of WP6b.1 (implementation design
        6.11.9.6): before ``_lock_source``, before any run row or HTTP,
        the session factory must be bound to the marked ingestion engine
        built with the current settings; otherwise ``ConfigurationError``
        (fail-closed)."""
        check_ingestion_session_factory(self.session_factory, self.app_settings)

    # --- Database steps (WP6b.2; implementation design 6.11.9.4, 6.11.9.7) --

    @contextmanager
    def _run_creation(self, db: Session) -> Iterator[_RunCreation]:
        """Run creation before ``_execute`` (6.11.9.4, WB-6). ``55P03``,
        ``57014`` and a lost connection (statement path, or the commit
        listener's own statement) become ``LL2ImportError`` after a
        rollback: no run row, no attempt row, nothing planned or sent.
        A commit with an uncertain outcome (phase (b), WB-11) also becomes
        ``LL2ImportError``, which says so and never claims that no run
        was created; it names the id of the flushed run row (a row with
        that id exists only if the commit went through). Approved as design
        behaviour (owner, 2026-12-24). Every other database error keeps
        today's behaviour (it propagates unchanged)."""
        creation = _RunCreation()
        try:
            yield creation
        except ImporterCommitUncertain as exc:
            self._rollback(db)
            run = ("an import run" if creation.run_id is None
                   else f"an import run (id {creation.run_id})")
            raise LL2ImportError(
                "The commit of the run creation has an uncertain outcome "
                f"({SUMMARY_COMMIT_OUTCOME_UNCERTAIN}; {type(exc.original).__name__}): "
                f"{run} may have been created and started, but nothing was "
                "sent. Check `ll2-import status`; a run left running is recovered by "
                "`ingestion fail-stale` once it is stale.") from exc
        except (DBAPIError, IngestionCommitPreparationError) as exc:
            reason = self._creation_failure(exc)
            if reason is None:
                raise
            self._rollback(db)
            raise LL2ImportError(
                f"{reason}; no import run was created and nothing was sent. "
                "Try again later.") from exc

    def _creation_failure(self, exc: BaseException) -> str | None:
        state = sqlstate_of(exc)
        if state == SQLSTATE_LOCK_NOT_AVAILABLE:
            seconds = self.app_settings.ingestion_importer_lock_timeout_seconds
            return f"Source lock not obtained within {seconds} s"
        if state == SQLSTATE_QUERY_CANCELED:
            return (f"Run creation was cancelled ({database_failure_summary(exc)})")
        if state == SQLSTATE_IDLE_IN_TRANSACTION_TIMEOUT or connection_lost(exc):
            return (f"The database connection was lost during run creation "
                    f"({database_failure_summary(exc)})")
        return None

    @staticmethod
    def _commit(db: Session) -> None:
        """A commit of the importer's own session (pages, lookup phase B,
        run creation): phase (a) errors keep the statement classification;
        phase (b) becomes ``ImporterCommitUncertain`` (6.11.9.7, WB-11)."""
        try:
            db.commit()
        except SQLAlchemyError as exc:
            if commit_phase_of(exc) == COMMIT_DBAPI:
                raise ImporterCommitUncertain(exc) from exc
            raise

    def _heartbeat(self, db: Session, run_id: int) -> None:
        """``commit_heartbeat`` with the WP6b.2 classification: phase (b)
        of its commit is ``ImporterCommitUncertain``; any other database
        error is marked as a heartbeat error (``55P03`` there is
        ``import_run_lock_timeout``) and propagates unchanged."""
        try:
            commit_heartbeat(db, run_id, self.registry)
        except SQLAlchemyError as exc:
            if commit_phase_of(exc) == COMMIT_DBAPI:
                raise ImporterCommitUncertain(exc) from exc
            setattr(exc, _STEP_ATTRIBUTE, _STEP_HEARTBEAT)
            raise

    # --- Execution ---------------------------------------------------------

    def _execute(self, db: Session, source_id: int, run_id: int, run_key: str,
                 attempt: int, params: LL2RunParameters) -> ImportReport:
        state = _RunState(run_id, params, WarningLog(run_id))
        report = ImportReport(run_id, run_key, params.kind, attempt,
                              params.window_from, params.window_to)

        def heartbeat() -> None:
            # Committed heartbeat at a safe boundary (decisions 79, 89,
            # 146): before every attempt, during a body, while waiting.
            try:
                self._heartbeat(db, run_id)
            except ServiceConflictError:
                db.rollback()
                raise LL2ImportRunNotRunningError(
                    "No request was sent. This is not a rate limit and not an "
                    "HTTP 429.") from None

        register: RequestRegister | None = None
        client: LL2Client | None = None
        try:
            register = RequestRegister.from_settings(
                self.session_factory, source_id, run_id, LL2RequestPolicy(),
                settings=self.app_settings,
            )
            client = self.client_factory(ClientHooks(register, heartbeat, db.in_transaction))
            logger.info(
                "LL2 run started: source=%s import_run_id=%s kind=%s window=%s..%s",
                self.source_key, run_id, params.kind,
                format_api_datetime(params.window_from),
                format_api_datetime(params.window_to),
            )
            root = Window(params.window_from, params.window_to)
            self._walk(db, client, state, root)
            if params.kind == "incremental":
                self._recount_check(client, state, root)
            else:
                unverified = self._completeness_check(client, state, root)
                if unverified and params.kind == "reconciliation":
                    self._paged_pass(db, client, state, self._listing(params),
                                     label="scope")
            if params.kind == "reconciliation":
                self._reconcile(db, client, state)
            self._complete(db, client, register, heartbeat, state, report)
        except Exception as exc:  # noqa: BLE001 - recorded, then re-raised if unexpected
            self._rollback(db)
            category, summary = self._classify_failure(exc)
            report.status = "failed"
            report.error_category = category
            if isinstance(exc, LL2ImportRunNotRunningError):
                # Decision 81 (9.6): the run row is already final and stays
                # unchanged; the stored status is reported, nothing re-raised.
                stored = self._stored_status(run_id)
                report.stored_run_status = stored
                report.transition = NOT_RUNNING
                summary = (f"import_run_not_running: import run {run_id} is no longer "
                           f"running (stored status '{stored}'). {exc}")
                report.error_summary = redact_sensitive_text(summary)
                logger.warning("LL2 run stopped: import_run_id=%s %s", run_id,
                               report.error_summary)
            else:
                report.error_summary = redact_sensitive_text(summary)
                self._fail(db, run_id, category, summary, report)
                if category == "internal_error":
                    raise
        finally:
            if client is not None:
                report.requests = client.request_count
                client.close()
            if register is not None:
                register.close()
        self._read_counts(db, run_id, report)
        report.warnings = list(state.warnings.items)
        report.findings = list(state.findings)
        return report

    def _read_counts(self, db: Session, run_id: int, report: ImportReport) -> None:
        """Best-effort secondary reporting: the run's counts. A failure
        here never replaces the run's outcome or its original error (N4,
        decision 137): it is logged and noted safely (exception type
        only) and the report is returned as it is."""
        try:
            run = db.get(ImportRun, run_id)
            db.refresh(run)
            report.counts = {
                "received": run.records_received,
                "created": run.records_created,
                "updated": run.records_updated,
                "unchanged": run.records_unchanged,
                "failed": run.records_failed,
            }
        except Exception as exc:  # noqa: BLE001 - secondary; must not mask the outcome
            self._rollback(db)
            note = (f"The record counts of import run {run_id} could not be read "
                    f"({type(exc).__name__}); the counts in this report are "
                    "incomplete. The run status and error above are unaffected.")
            report.notes.append(note)
            logger.error("LL2 run %s: report incomplete: counts not read (%s)",
                         run_id, type(exc).__name__)

    @staticmethod
    def _rollback(db: Session) -> None:
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 - must not mask the original error
            pass

    def _stored_status(self, run_id: int) -> str | None:
        try:
            with self.session_factory() as other:
                return other.scalar(select(ImportRun.status).where(ImportRun.id == run_id))
        except Exception:  # noqa: BLE001 - diagnostics only
            return None

    def _guard(self, db: Session, run_id: int) -> TerminalTransitionGuard:
        return TerminalTransitionGuard(
            db, run_id, lock_timeout=self.lock_timeout, registry=self.registry,
            step_hook=self.guard_step_hook,
        )

    def _fail(self, db: Session, run_id: int, category: str, summary: str,
              report: ImportReport) -> None:
        """The failure transition of the terminal transition guard (D34,
        decisions 141, 142). The original error stays primary whatever
        the outcome (N4, decision 137); an incomplete or uncertain
        transition is stated separately in ``report.notes``."""
        result = self._guard(db, run_id).fail(category, summary)
        report.transition = result.outcome
        if result.outcome == NOT_RUNNING:
            report.stored_run_status = result.run_status
        note = self._failure_note(run_id, result)
        if note:
            report.notes.append(note)
            logger.error("LL2 run %s: original error_category=%s; %s",
                         run_id, category, note)

    def _failure_note(self, run_id: int, result: TransitionResult) -> str | None:
        seconds = int(self.lock_timeout.total_seconds())
        if result.outcome == LOCK_TIMEOUT:
            return (f"The failure of import run {run_id} could not be recorded: the "
                    f"account-scope lock was not obtained within {seconds} s; the run "
                    "is still running and will be recovered by `ingestion fail-stale` "
                    "once it is stale.")
        if result.outcome == NOT_RUNNING:
            return (f"The failure was not recorded: import run {run_id} had already "
                    f"ended (stored status '{result.run_status}'), decided by another "
                    "transaction.")
        if result.outcome == NOT_EXECUTED:
            return (f"The failure of import run {run_id} could not be recorded "
                    f"({result.error_type}); the run is still running and will be "
                    "recovered by `ingestion fail-stale` once it is stale. The "
                    "original error above remains the primary error.")
        if result.outcome == UNCERTAIN:
            return (f"The failure transition of import run {run_id} has an uncertain "
                    f"outcome (the commit was not confirmed: {result.error_type}); "
                    "the terminal status transition could not be confirmed, check the "
                    "run status. The original error above remains the primary error.")
        return None

    @staticmethod
    def _classify_failure(exc: Exception) -> tuple[str, str]:
        if isinstance(exc, LL2ClientError):
            return exc.category, str(exc) or type(exc).__name__
        if isinstance(exc, RequestRegisterConfigurationError):
            return "configuration", str(exc) or type(exc).__name__
        if isinstance(exc, ImporterCommitUncertain):
            # Commit phase (b) (6.11.9.7, row 2), before the general branch.
            return "database_error", (f"{SUMMARY_COMMIT_OUTCOME_UNCERTAIN}: Database "
                                      f"error ({type(exc.original).__name__})")
        if isinstance(exc, SQLAlchemyError):
            # WP6b.2 (6.11.9.7, WB-10): the category stays; the summary is
            # more precise where the matrix names one, else unchanged.
            reason = database_failure_summary(
                exc, heartbeat=getattr(exc, _STEP_ATTRIBUTE, None) == _STEP_HEARTBEAT)
            text = f"Database error ({type(exc).__name__})"
            return "database_error", f"{reason}: {text}" if reason else text
        return "internal_error", f"Unexpected error ({type(exc).__name__})"

    def _complete(self, db: Session, client: LL2Client, register: RequestRegister,
                  heartbeat: Callable[[], None], state: _RunState,
                  report: ImportReport) -> None:
        """Seal (6.12.2), committed heartbeat, then the completion of the
        terminal transition guard (6.12.3-6.12.5; D33, decisions 132-135)."""
        client.seal()
        register.seal()
        run = ImportRunService(db, self.registry).get_import_run(state.run_id)
        if state.warnings or run.records_failed:
            completion = ImportRunCompletion(
                status="completed_with_warnings",
                warning_summary=state.warnings.summary(),
            )
        else:
            completion = ImportRunCompletion(status="completed")
        heartbeat()  # commits the read above: the guard starts outside a transaction
        result = self._guard(db, state.run_id).complete(completion)
        report.transition = result.outcome
        seconds = int(self.lock_timeout.total_seconds())
        if result.outcome == COMPLETED:
            report.status = completion.status
            run = db.get(ImportRun, state.run_id)
            report.error_summary = run.error_summary
        elif result.outcome == OPEN_REQUESTS:
            report.status = "failed"
            report.error_category = "internal_error"
            report.error_summary = (f"open_requests_at_completion: planned={result.planned} "
                                    f"sending={result.sending}")
            report.notes.append(
                "Open requests at completion: a 'sending' request counts and can keep "
                "the account scope blocked until `ingestion fail-stale` has recovered "
                "it; run `ingestion fail-stale`.")
        elif result.outcome == NOT_RUNNING:
            report.status = "failed"
            report.error_category = "internal_error"
            report.stored_run_status = result.run_status
            report.error_summary = (
                f"import_run_not_running: import run {state.run_id} is no longer "
                f"running (stored status '{result.run_status}'). This is not a rate "
                "limit and not an HTTP 429.")
        elif result.outcome == LOCK_TIMEOUT:
            report.status = "running"
            report.notes.append(
                f"Completion lock timeout: the account-scope lock was not obtained "
                f"within {seconds} s; import run {state.run_id} is still running and "
                "its status is not final; `ingestion fail-stale` will recover it once "
                "it is stale.")
        else:  # UNCERTAIN
            report.status = "unknown"
            report.notes.append(
                f"The completion of import run {state.run_id} has an uncertain outcome "
                f"(the commit was not confirmed: {result.error_type}); check the run "
                "status.")
        for finding in state.findings:
            logger.info(
                "LL2 finding: import_run_id=%s category=%s entity_type=%s "
                "external_id=%s %s",
                state.run_id, finding.category, finding.entity_type,
                finding.external_id, finding.detail,
            )

    # --- Listing -------------------------------------------------------------

    @staticmethod
    def _listing(params: LL2RunParameters,
                 window: Window | None = None) -> LL2Request:
        """``launch_window_list`` of a window, or of the whole scope."""
        return build.window_list(
            limit=params.page_size, scope=params.scope.query_params(),
            window=window.query_params() if window is not None else None,
        )

    def _fetch(self, client: LL2Client, state: _RunState,
               request: LL2Request) -> LL2PageResponse:
        response = client.list_launches(request)
        self._check_clock(state, response)
        return response

    def _check_clock(self, state: _RunState, response: LL2PageResponse) -> None:
        if state.clock_checked:
            return
        state.clock_checked = True
        if response.server_date is None:
            logger.warning("LL2 response without Date header: clock not checked")
            return
        skew = abs(self.clock() - response.server_date)
        if skew > self.settings.max_clock_skew:
            raise LL2ConfigurationError(
                f"Clock differs {int(skew.total_seconds())} s from the "
                "Launch Library 2 server (more than the allowed skew)"
            )

    def _walk(self, db: Session, client: LL2Client, state: _RunState,
              root: Window) -> None:
        planner = WindowPlanner(root)
        while (window := planner.next_window()) is not None:
            query = self._listing(state.params, window)
            response = self._fetch(client, state, query)
            page = response.page
            if page.next is None:
                self._register_launches(db, state, page.results)
                self._commit(db)
            elif window.is_tie:
                self._paged_pass(db, client, state, query, label=str(window),
                                 first=response)
            else:
                children = planner.split(window, page.count, state.params.page_size)
                logger.info(
                    "LL2 window split: import_run_id=%s window=%s count=%s parts=%s",
                    state.run_id, window, page.count, len(children),
                )

    def _paged_pass(self, db: Session, client: LL2Client, state: _RunState,
                    query: LL2Request, *, label: str,
                    first: LL2PageResponse | None = None) -> bool:
        """Page a window that cannot be split until a pass is stable
        (section 3.2). Every next page is rebuilt from the original
        request and the validated offset of ``next`` (D34, decision 150);
        the ``next`` URL itself is never followed. Everything seen is
        stored."""
        for number in range(self.settings.tie_window_max_passes):
            response = first if number == 0 and first is not None else \
                self._fetch(client, state, query)
            current = query
            tie = TiePass(response.page.count)
            while True:
                self._register_launches(db, state, response.page.results)
                self._commit(db)
                tie.add_page(response.page.count,
                             [_raw_key(raw) for raw in response.page.results])
                if response.page.next is None:
                    break
                current, response = client.next_page(current, response.page.next)
            if tie.accepted:
                return True
            logger.info(
                "LL2 unstable pass: import_run_id=%s window=%s pass=%s "
                "start=%s end=%s distinct=%s",
                state.run_id, label, number + 1, tie.start_count,
                tie.end_count, len(tie.ids),
            )
        state.warnings.add("window", label.replace(" ", ""), P.WINDOW_INCOMPLETE)
        return False

    def _count(self, client: LL2Client, state: _RunState,
               filters: dict[str, str]) -> int:
        query = build.count(scope=state.params.scope.query_params(), filters=filters)
        return self._fetch(client, state, query).page.count

    def _completeness_check(self, client: LL2Client, state: _RunState,
                            root: Window) -> bool:
        """Section 3.3 for initial import and reconciliation; repeated
        once because the counts are not taken at the same instant."""
        after = {"last_updated__gte": format_api_datetime(root.hi + ONE_SECOND)}
        for _ in range(2):
            c_window = self._count(client, state, root.query_params())
            c_scope = self._count(client, state, {})
            c_after = self._count(client, state, after)
            if not scope_has_unwindowed_records(c_scope, c_after, c_window):
                return False
        state.warnings.add(
            "scope", state.params.scope.fingerprint(), P.COMPLETENESS_UNVERIFIED,
            f"scope={c_scope} after={c_after} window={c_window}",
        )
        return True

    def _recount_check(self, client: LL2Client, state: _RunState,
                       root: Window) -> None:
        """Section 3.3 for incremental runs: the window's count at the end
        must not exceed the distinct launches seen in it."""
        count_end = self._count(client, state, root.query_params())
        if count_end > len(state.seen_launch_ids):
            state.warnings.add(
                "window", str(root).replace(" ", ""), P.COMPLETENESS_UNVERIFIED,
                f"count={count_end} seen={len(state.seen_launch_ids)}",
            )

    # --- Registration --------------------------------------------------------

    def _fail_record(self, db: Session, state: _RunState, key: str,
                     entity_type: str, external_id: str | None, category: str,
                     detail: str, now: datetime) -> None:
        """A failed record, counted once per run."""
        if key in state.failure_keys:
            return
        state.failure_keys.add(key)
        ImportRunService(db, self.registry).register_failed_record(
            state.run_id, reason=f"{entity_type} {external_id or '-'} {category}",
            now=now,
        )
        state.warnings.add(entity_type, external_id, category, detail)

    def _register_launches(self, db: Session, state: _RunState,
                           results: Iterable[Any]) -> list[P.ParsedLaunch]:
        registered = []
        for raw in results:
            parsed = self._register_launch(db, state, raw)
            if parsed is not None:
                registered.append(parsed)
        return registered

    def _register_launch(self, db: Session, state: _RunState,
                         raw: Any) -> P.ParsedLaunch | None:
        now = self.clock()  # shared by the launch and its payload flights
        records = ExternalRecordService(db, self.registry)
        version = state.params.fingerprint_version
        try:
            parsed = split_launch(raw)
        except LaunchParseError as exc:
            self._fail_record(db, state, f"launch:{_raw_key(raw)}", LAUNCH,
                              exc.external_id, exc.category, "", now)
            return None

        launch_id = parsed.external_id
        state.seen_launch_ids.add(launch_id)
        flight_failures: list[tuple[str, str, str]] = []
        try:
            with db.begin_nested():
                records.register_payload(
                    state.run_id,
                    PayloadRegistration(
                        entity_type=LAUNCH,
                        external_id=launch_id,
                        payload=parsed.content,
                        source_updated_at=parsed.last_updated,
                    ),
                    now=now,
                    fingerprint_version=version,
                )
                for flight in parsed.payload_flights:
                    try:
                        with db.begin_nested():
                            records.register_payload(
                                state.run_id,
                                PayloadRegistration(
                                    entity_type=PAYLOAD_FLIGHT,
                                    external_id=flight.external_id,
                                    subject_external_id=launch_id,
                                    payload=flight.content,
                                ),
                                now=now,
                                fingerprint_version=version,
                            )
                    except SubjectConflictError:
                        flight_failures.append(
                            (flight.external_id, P.SUBJECT_CONFLICT, f"launch={launch_id}")
                        )
                    except ServiceValidationError:
                        flight_failures.append(
                            (flight.external_id, P.PARSE_ERROR, f"launch={launch_id}")
                        )
        except ServiceValidationError:
            self._fail_record(db, state, f"launch:{launch_id}", LAUNCH, launch_id,
                              P.PARSE_ERROR, "", now)
            return None

        for flight_id, category, detail in flight_failures:
            self._fail_record(db, state, f"payload_flight:{flight_id}:{launch_id}",
                              PAYLOAD_FLIGHT, flight_id, category, detail, now)
        for issue in parsed.issues:
            if issue.failed:
                self._fail_record(
                    db, state,
                    f"{issue.entity_type}:{issue.category}:{issue.detail}",
                    issue.entity_type, issue.external_id, issue.category,
                    issue.detail, now,
                )
            else:
                state.warnings.add(issue.entity_type, issue.external_id,
                                   issue.category, issue.detail)
        return parsed

    # --- Reconciliation ----------------------------------------------------

    def _reconcile(self, db: Session, client: LL2Client, state: _RunState) -> None:
        source_id = self._source_id(db)
        scope = state.params.scope
        current = current_launch_summaries(db, source_id)

        missing = [
            launch_id for launch_id, (net, _) in current.items()
            if launch_id not in state.seen_launch_ids
            and scope.contains_net(net) is not False
        ]
        for start in range(0, len(missing), LOOKUP_BATCH_SIZE):
            self._lookup_batch(db, client, state, missing[start:start + LOOKUP_BATCH_SIZE])

        # Payload flights no longer listed by their launch's current content.
        current = current_launch_summaries(db, source_id)
        for flight_id, launch_id in db.execute(
            select(ExternalRecord.external_id, ExternalRecord.subject_external_id)
            .where(
                ExternalRecord.external_data_source_id == source_id,
                ExternalRecord.entity_type == PAYLOAD_FLIGHT,
                ExternalRecord.subject_external_id.is_not(None),
            )
            .order_by(ExternalRecord.id)
        ):
            listed = current.get(launch_id)
            if listed is not None and flight_id not in listed[1]:
                state.findings.append(Finding(
                    PAYLOAD_FLIGHT_NOT_LISTED, PAYLOAD_FLIGHT, flight_id,
                    f"launch={launch_id}",
                ))

    def _lookup_batch(self, db: Session, client: LL2Client, state: _RunState,
                      ids: list[str]) -> None:
        """Id lookup with only ``id``/``mode``/``limit``; every miss is
        confirmed with the unfiltered detail endpoint (section 4.1).

        Restructured into three phases (decision 80; 6.8): **A** HTTP
        only (id lookup, detail requests), failures and findings kept in
        memory; **B** the data transaction in the original order (failed
        records, then the registrations), then **commit**; **C** HTTP only
        (the scope check). No heartbeat can fall inside phase B."""
        # Phase A: no writes.
        response = self._fetch(client, state, build.id_lookup(ids))
        returned: dict[str, Any] = {}
        for raw in response.page.results:
            key = _raw_key(raw)
            if key in ids:
                returned[key] = raw
        lookup_failures: list[tuple[str, str]] = []
        for launch_id in ids:
            if launch_id in returned:
                continue
            try:
                detail = client.get_launch(launch_id)
            except LL2BudgetExceededError:
                raise
            except (LL2SourceError, LL2ParseError) as exc:
                lookup_failures.append((launch_id, type(exc).__name__))
                continue
            if detail is None:
                state.findings.append(Finding(NOT_FOUND_AT_SOURCE, LAUNCH, launch_id))
            else:
                returned[launch_id] = detail

        # Phase B: one data transaction, committed before phase C.
        for launch_id, error_type in lookup_failures:
            self._fail_record(db, state, f"lookup:{launch_id}", LAUNCH, launch_id,
                              P.LOOKUP_ERROR, error_type, self.clock())
        candidates: list[str] = []
        for launch_id, raw in returned.items():
            parsed = self._register_launch(db, state, raw)
            if parsed is None:
                continue
            in_scope = state.params.scope.contains_net(parsed.net)
            if in_scope is False:
                state.findings.append(Finding(OUT_OF_SCOPE, LAUNCH, launch_id, "net"))
            elif (parsed.last_updated is not None
                  and parsed.last_updated > state.params.window_to):
                continue  # changed after the run's window: legitimately not listed
            else:
                candidates.append(launch_id)
        self._commit(db)
        if not candidates:
            return
        # Phase C: which candidates the listing filters select (assumption
        # A8); no writes.
        scoped = self._fetch(client, state, build.scope_check(
            candidates, scope=state.params.scope.query_params()))
        selected = {_raw_key(raw) for raw in scoped.page.results}
        for launch_id in candidates:
            if launch_id in selected:
                state.warnings.add(LAUNCH, launch_id, P.MISSED_BY_LISTING)
            else:
                state.findings.append(
                    Finding(OUT_OF_SCOPE, LAUNCH, launch_id, "listing_filter")
                )

    # --- Source and runs ---------------------------------------------------

    def _lock_source(self, db: Session) -> ExternalDataSource:
        source = db.scalar(
            select(ExternalDataSource)
            .where(ExternalDataSource.key == self.source_key)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if source is None:
            raise LL2ImportError(
                f"Data source '{self.source_key}' is not registered "
                "(run ll2-register-source first)"
            )
        if not source.is_active:
            raise LL2ImportError(f"Data source '{self.source_key}' is inactive")
        return source

    def _source_id(self, db: Session) -> int:
        return db.scalar(
            select(ExternalDataSource.id).where(ExternalDataSource.key == self.source_key)
        )

    @staticmethod
    def _refuse_active_run(db: Session, source: ExternalDataSource) -> None:
        active = db.scalar(
            select(ImportRun)
            .where(
                ImportRun.external_data_source_id == source.id,
                ImportRun.status.in_(ACTIVE_STATUSES),
            )
            .order_by(ImportRun.id)
            .limit(1)
        )
        if active is not None:
            raise LL2ImportError(
                f"Import run {active.id} of '{source.key}' is still "
                f"{active.status}; wait for it or mark it failed with "
                "'ingestion fail-stale'"
            )

    @staticmethod
    def _configured_scope(source: ExternalDataSource) -> LL2Scope:
        try:
            return LL2SourceConfiguration.model_validate(
                source.configuration or {}
            ).scope
        except ValueError:
            raise LL2ImportError(
                f"Data source '{source.key}' has an invalid LL2 configuration"
            ) from None


# --- Queries (also used by the CLI) --------------------------------------------


def run_key_for(params: LL2RunParameters) -> str:
    return (
        f"ll2:{params.kind}:{params.scope.fingerprint()}:"
        f"{format_api_datetime(params.window_to)}"
    )


def _parameters(run: ImportRun) -> LL2RunParameters | None:
    try:
        return LL2RunParameters.model_validate(run.parameters or {})
    except ValueError:
        return None


def find_checkpoint(db: Session, source_id: int, scope: LL2Scope) -> datetime | None:
    """Largest ``window_to`` of completed initial/incremental runs with
    exactly this scope (section 6.1)."""
    checkpoint = None
    for run in db.scalars(
        select(ImportRun).where(
            ImportRun.external_data_source_id == source_id,
            ImportRun.status == "completed",
        )
    ):
        params = _parameters(run)
        if params is None or params.kind not in CHECKPOINT_KINDS or params.scope != scope:
            continue
        if checkpoint is None or params.window_to > checkpoint:
            checkpoint = params.window_to
    return checkpoint


def latest_logical_runs(db: Session, source_id: int) -> list[ImportRun]:
    """The latest attempt of every run_key, newest first."""
    latest = (
        select(ImportRun.run_key, func.max(ImportRun.attempt).label("attempt"))
        .where(ImportRun.external_data_source_id == source_id,
               ImportRun.run_key.is_not(None))
        .group_by(ImportRun.run_key)
        .subquery()
    )
    return list(db.scalars(
        select(ImportRun)
        .join(latest, (ImportRun.run_key == latest.c.run_key)
              & (ImportRun.attempt == latest.c.attempt))
        .where(ImportRun.external_data_source_id == source_id)
        .order_by(ImportRun.created_at.desc(), ImportRun.id.desc())
    ))


@dataclass(frozen=True)
class StuckStatus:
    stuck: bool
    consecutive_warning_runs: int
    since: datetime | None


def checkpoint_stuck(runs: list[ImportRun], scope: LL2Scope,
                     threshold: int) -> StuckStatus:
    """Consecutive (newest first) logical initial/incremental runs of this
    scope that ended ``completed_with_warnings``; failed and active runs
    are skipped (listed separately), a ``completed`` run ends the streak."""
    streak: list[ImportRun] = []
    for run in runs:
        params = _parameters(run)
        if params is None or params.kind not in CHECKPOINT_KINDS or params.scope != scope:
            continue
        if run.status == "completed":
            break
        if run.status == "completed_with_warnings":
            streak.append(run)
    since = streak[-1].started_at if streak else None
    return StuckStatus(len(streak) >= threshold, len(streak), since)


def current_launch_summaries(
    db: Session, source_id: int
) -> dict[str, tuple[datetime | None, set[str]]]:
    """For every launch record of the source: the NET and the listed
    payload-flight ids of its current content."""
    ranked = (
        select(
            ExternalRecordObservation.external_record_id.label("record_id"),
            ExternalRecordObservation.external_record_payload_id.label("payload_id"),
            func.row_number().over(
                partition_by=ExternalRecordObservation.external_record_id,
                order_by=CURRENT_OBSERVATION_ORDER,
            ).label("rank"),
        )
        .join(ImportRun, ImportRun.id == ExternalRecordObservation.import_run_id)
        .join(ExternalRecord,
              ExternalRecord.id == ExternalRecordObservation.external_record_id)
        .where(
            ExternalRecord.external_data_source_id == source_id,
            ExternalRecord.entity_type == LAUNCH,
        )
        .subquery()
    )
    rows = db.execute(
        select(
            ExternalRecord.external_id,
            ExternalRecordPayload.payload["net"].as_string(),
            func.jsonb_path_query_array(
                ExternalRecordPayload.payload,
                cast(literal(FLIGHT_IDS_PATH), JSONPATH),
            ),
        )
        .join(ranked, ranked.c.record_id == ExternalRecord.id)
        .join(ExternalRecordPayload, ExternalRecordPayload.id == ranked.c.payload_id)
        .where(ranked.c.rank == 1)
    )
    result: dict[str, tuple[datetime | None, set[str]]] = {}
    for external_id, net_text, flight_ids in rows:
        result[external_id] = (_parse_net(net_text), {
            str(value) for value in (flight_ids or [])
            if isinstance(value, int) and not isinstance(value, bool)
        })
    return result


def _parse_net(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def checkpoint_age(checkpoint: datetime | None, now: datetime) -> timedelta | None:
    return None if checkpoint is None else now - checkpoint
