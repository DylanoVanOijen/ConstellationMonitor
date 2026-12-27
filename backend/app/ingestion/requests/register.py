"""The request register and account request gate (implementation design
5.1-5.3; D28 decisions 97-111, D29 decisions 112-116, D30 decisions
117-120).

``RequestRegister`` is bound to one run. It resolves the account scope
once (link row, no lock), looks up the scope's ``ScopeRequestPolicy`` in
the in-code registry, and owns **one dedicated session**, separate from
the importer's session. Every operation is one short transaction that
first sets the transaction-local lock timeout::

    SELECT set_config('lock_timeout', :lock_timeout_ms, true)

(``SET LOCAL lock_timeout = :param`` is not usable: PostgreSQL accepts no
bind parameter in ``SET`` and psycopg 3 binds on the server.)

Fail closed (5.2.1): HTTP may be sent only after ``gate`` returned
``allow`` without an exception, which happens only after the commit of
``planned -> sending``. Every ``RequestRegisterUnavailable`` (including a
lock timeout, an uncertain commit and an invariant violation) makes the
register unreliable: every further call is refused without database
access (decision 115). Nothing is retried automatically; a gate call
after ``DEFER`` is a regular re-evaluation of the same row (decision 98).

The register writes with Core statements only and sends no HTTP request.

WP6a (D33, decisions 131, 136; D34, decision 144): the four
finalisations return a ``FinishOutcome`` (``FINISHED`` or
``ALREADY_RECOVERED``); errors stay exceptions. ``seal()`` refuses every
later ``plan`` in-process, before any database access (6.12.2), and
``in_transaction()`` tells control B of 6.12.9 whether the register's
own session holds a transaction.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Literal

from sqlalchemy import (
    DateTime,
    and_,
    exists,
    func,
    insert,
    literal,
    select,
    text,
    update,
)
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.ingestion.budget import SQLSTATE_QUERY_CANCELED, is_budget_cancel
from app.ingestion.redaction import (
    find_sensitive_keys,
    find_sensitive_values,
    get_ingestion_logger,
    redact_sensitive_text,
)
from app.ingestion.requests.decision import (
    CountedRow,
    GateDecision,
    GateFacts,
    WindowFact,
    decide,
    defer_wait,
)
from app.ingestion.requests.errors import (
    RequestGateRefused,
    RequestParameterInvalid,
    RequestRegisterBudgetExceeded,
    RequestRegisterConfigurationError,
    RequestRegisterInvariantError,
    RequestRegisterLockTimeout,
    RequestPolicyInvariantError,
    RequestRegisterSealed,
    RequestRegisterUnavailable,
    SensitiveRequestParameter,
)
from app.ingestion.requests.liveness import stale_run_predicate
from app.ingestion.requests.policy import (
    ALLOWED,
    SCOPE_REQUEST_POLICIES,
    HookResult,
    RequestPolicy,
    RequestView,
    ScopeRequestPolicy,
    describe_type,
    refused,
)
from app.ingestion.requests.vocabulary import (
    COUNTING_PREDICATE_SQL,
    FINAL_STATUSES,
    RETRY_REASONS,
    REASON_CLASS_SLOT,
    REASON_IMPORT_RUN_NOT_RUNNING,
    REASON_UNRESOLVED_REQUEST,
    RECOVERY_ERROR_CATEGORY,
    REDACTION_FAILED_SUMMARY,
    SUMMARY_ALREADY_RECOVERED,
    SUMMARY_INVARIANT,
    SUMMARY_LOCK_TIMEOUT,
    SUMMARY_TRANSACTION_BUDGET_EXCEEDED,
    SUMMARY_UNRELIABLE,
)
from app.models.external_api import (
    ExternalApiAccountScope,
    ExternalApiRequest,
    ExternalDataSourceAccountScope,
)
from app.models.ingestion import ImportRun

logger = get_ingestion_logger("app.ingestion.requests")

_REQUESTS = ExternalApiRequest.__table__
_SET_LOCK_TIMEOUT = text("SELECT set_config('lock_timeout', :lock_timeout_ms, true)")
_LOCK_NOT_AVAILABLE = "55P03"
_UNIQUE_VIOLATION = "23505"
_CLASS_SLOT_INDEX = "ux_external_api_requests_class_slot"
_RETRY_OF_UNIQUE = "uq_external_api_requests_retry_of"
_SAFE_PATH = re.compile(r"^[A-Za-z0-9_.\[\]]{1,100}$")

StepHook = Callable[[str, Session], None]


class FinishOutcome(str, Enum):
    """Result of a finalisation (D34, decision 144; 6.12.7).

    ``FINISHED``: the update changed exactly one row.
    ``ALREADY_RECOVERED``: the update changed no row and the row, re-read
    in the same transaction under the scope lock, has the recovery status
    of the method with ``error_category = 'interrupted'`` (decision 113:
    a warning is logged, no second attempt). Every other outcome is an
    exception; an unreliable register is never reported through a
    return value (decision 115).
    """

    FINISHED = "finished"
    ALREADY_RECOVERED = "already_recovered"


@dataclass(frozen=True)
class RequestHandle:
    """A planned request of this register's run."""

    id: int
    request_class: str
    request_type: str


@dataclass(frozen=True)
class GateResult:
    """``allow``: the commit of ``sending`` is confirmed, HTTP may be sent.
    ``defer``: nothing changed; wait ``wait`` (``until - now``, both from
    the gate's database clock) and call ``gate`` again for the same row."""

    decision: Literal["allow", "defer"]
    now: datetime
    until: datetime | None = None
    class_slot: str | None = None

    @property
    def wait(self) -> timedelta | None:
        return None if self.until is None else defer_wait(self.now, self.until)


class _ClassSlotTaken(Exception):
    """The class-slot backstop index refused the ``sending`` update."""


def _sqlstate(exc: BaseException) -> str | None:
    return getattr(getattr(exc, "orig", None), "sqlstate", None)


def _constraint_name(exc: BaseException) -> str | None:
    diag = getattr(getattr(exc, "orig", None), "diag", None)
    return getattr(diag, "constraint_name", None)


def _lock_timeout_ms(lock_timeout: timedelta) -> int:
    if not isinstance(lock_timeout, timedelta) or lock_timeout <= timedelta(0):
        raise RequestRegisterConfigurationError(
            "The request-governance lock timeout must be positive"
        )
    milliseconds = int(lock_timeout.total_seconds() * 1000)
    if milliseconds < 1:
        raise RequestRegisterConfigurationError(
            "The request-governance lock timeout must be at least 1 ms"
        )
    return milliseconds


def _safe_paths(paths: list[str]) -> str:
    return ", ".join(
        sorted({path if _SAFE_PATH.fullmatch(path) else "(path)" for path in paths})
    )


def previous_request_read(previous_id: int):
    """Step 3 of 5.4.1: the unlocked first read of the previous request."""
    return select(
        _REQUESTS.c.external_data_source_id,
        _REQUESTS.c.import_run_id,
        _REQUESTS.c.status,
        _REQUESTS.c.http_status,
        _REQUESTS.c.response_body_status,
    ).where(_REQUESTS.c.id == previous_id)


def previous_request_lock(previous_id: int):
    """Step 4 of 5.4.1 (L-prev): ``FOR NO KEY UPDATE`` on the previous
    request row. ``key_share=True`` without ``read=True`` renders
    ``FOR NO KEY UPDATE`` on PostgreSQL; a plain ``with_for_update()``
    would be ``FOR UPDATE`` and block the ``FOR KEY SHARE`` of foreign-key
    checks (D31, decision 121a)."""
    return (
        select(_REQUESTS.c.id)
        .where(_REQUESTS.c.id == previous_id)
        .with_for_update(key_share=True)
    )


def follow_up_exists(previous_id: int):
    """Step 5 of 5.4.1 (R6), run only after L-prev is held."""
    return select(exists().where(_REQUESTS.c.retry_of_request_id == previous_id))


def retry_rule_violation(previous, *, source_id: int, import_run_id: int,
                         retry_reason: str) -> str | None:
    """R1, R2, R4 and R5 of 5.4.1 against the first read; the violated
    rule, or None. ``previous`` is None when the row does not exist."""
    if previous is None or previous.external_data_source_id != source_id:
        return "R1"
    if previous.status not in FINAL_STATUSES:
        return "R2"
    if retry_reason == "administrator":
        return None  # any final status, also in another run (3.4)
    if previous.import_run_id != import_run_id:
        return "R4"
    status, http_status = previous.status, previous.http_status
    if retry_reason == "network_error":
        matches = status == "transport_error" or (
            status == "completed" and previous.response_body_status == "read_error")
    elif retry_reason == "http_5xx":
        matches = status == "completed" and http_status is not None and 500 <= http_status <= 599
    else:  # after_rate_limit_wait
        matches = status == "completed" and http_status == 429
    return None if matches else "R5"


class RequestRegister:
    """Register and gate for the requests of one import run."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        source_id: int,
        import_run_id: int,
        policy: RequestPolicy,
        *,
        stale_after: timedelta,
        lock_timeout: timedelta,
        scope_policies: Mapping[str, ScopeRequestPolicy] = SCOPE_REQUEST_POLICIES,
    ):
        if not isinstance(stale_after, timedelta) or stale_after <= timedelta(0):
            raise RequestRegisterConfigurationError("The stale threshold must be positive")
        self._lock_timeout_ms = _lock_timeout_ms(lock_timeout)
        self._stale_after = stale_after
        self._source_id = source_id
        self._run_id = import_run_id
        self._policy = policy
        self._unreliable = False
        self._sealed = False
        # Test seam only (never set in production code): called at named
        # steps inside a register transaction.
        self._step_hook: StepHook | None = None
        self._session = session_factory()
        try:
            scope_id, scope_key = self._resolve_scope()
        except BaseException:
            self._session.close()
            raise
        scope_policy = scope_policies.get(scope_key)
        if scope_policy is None:
            self._session.close()
            raise RequestRegisterConfigurationError(
                f"No ScopeRequestPolicy is registered for account scope '{scope_key}'"
            )
        problems = scope_policy.configuration_problems()
        if problems:
            self._session.close()
            raise RequestRegisterConfigurationError(
                f"Invalid ScopeRequestPolicy for account scope '{scope_key}': "
                + "; ".join(problems)
            )
        self._scope_id = scope_id
        self._scope_key = scope_key
        self._scope_policy = scope_policy

    @classmethod
    def from_settings(
        cls,
        session_factory: Callable[[], Session],
        source_id: int,
        import_run_id: int,
        policy: RequestPolicy,
        settings: Settings | None = None,
        **kwargs: Any,
    ) -> "RequestRegister":
        """A register with the central stale threshold (decision 67) and
        request-governance lock timeout (decision 97)."""
        settings = settings if settings is not None else get_settings()
        return cls(
            session_factory,
            source_id,
            import_run_id,
            policy,
            stale_after=timedelta(minutes=settings.ingestion_stale_after_minutes),
            lock_timeout=timedelta(
                seconds=settings.ingestion_register_lock_timeout_seconds
            ),
            **kwargs,
        )

    # --- Properties ---------------------------------------------------------

    @property
    def account_scope_id(self) -> int:
        return self._scope_id

    @property
    def account_scope_key(self) -> str:
        return self._scope_key

    @property
    def unreliable(self) -> bool:
        return self._unreliable

    @property
    def sealed(self) -> bool:
        return self._sealed

    def seal(self) -> None:
        """Refuse every later ``plan`` in-process (6.12.2; D33, decision
        131). The finalisations of handles already planned stay
        possible."""
        self._sealed = True

    def in_transaction(self) -> bool:
        """Whether the register's own session holds a transaction
        (control B, 6.12.9). After every completed operation it does not;
        a closed session (unreliable register) holds none either."""
        return self._session.in_transaction()

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> "RequestRegister":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # --- Operations ---------------------------------------------------------

    def plan(
        self,
        request_type: str,
        parameters: Mapping[str, Any],
        *,
        retry_of: RequestHandle | None = None,
        retry_reason: str | None = None,
    ) -> RequestHandle:
        """Register a ``planned`` request (5.2). Parameter errors are raised
        before anything is written (5.5). ``plan`` does not check the run
        status (decision 99).

        A retry (``retry_of`` and ``retry_reason``) is validated as in 5.4.1
        (D31, decisions 121, 121a, 121b): R3 before the transaction; in the
        planning transaction an unlocked read of the previous request (R1,
        R2, R4, R5), then ``FOR NO KEY UPDATE`` on it (L-prev), then the R6
        check, then the insert. A violation raises ``RequestParameterInvalid``
        after a known rollback; the register stays usable. A unique
        violation of ``uq_external_api_requests_retry_of`` raises
        ``RequestRegisterInvariantError``; other database errors keep the
        fail-closed mapping."""
        self._ensure_usable()
        if self._sealed:
            raise RequestRegisterSealed(
                f"plan refused: the request register of import run {self._run_id} "
                "is sealed"
            )
        request_class = self._policy.request_class_for(request_type)
        if not isinstance(parameters, Mapping):
            raise RequestParameterInvalid(
                request_type,
                f"Parameters of request type {describe_type(request_type)} must be an object",
            )
        values = dict(parameters)
        self._policy.validate_parameters(request_type, values)
        sensitive = find_sensitive_keys(values) + find_sensitive_values(values)
        if sensitive:
            raise SensitiveRequestParameter(
                request_type,
                f"Parameters of request type {describe_type(request_type)} look like "
                f"credentials at: {_safe_paths(sensitive)}",
            )
        previous_id = self._check_retry_pair(request_type, retry_of, retry_reason)

        def work(db: Session) -> int:
            if previous_id is not None:
                self._validate_retry(db, request_type, previous_id, retry_reason)
            try:
                request_id = db.execute(
                    insert(_REQUESTS)
                    .values(
                        external_data_source_id=self._source_id,
                        import_run_id=self._run_id,
                        account_scope_id=self._scope_id,
                        request_class=request_class,
                        request_type=request_type,
                        parameters=values,
                        retry_of_request_id=previous_id,
                        retry_reason=retry_reason,
                    )
                    .returning(_REQUESTS.c.id)
                ).scalar_one()
            except IntegrityError as exc:
                # D31, decision 121b: only this exact conflict; every other
                # database error keeps the fail-closed mapping.
                if (_sqlstate(exc) == _UNIQUE_VIOLATION
                        and _constraint_name(exc) == _RETRY_OF_UNIQUE):
                    raise RequestRegisterInvariantError(SUMMARY_INVARIANT) from exc
                raise
            self._step("plan:after_insert", db)
            return request_id

        request_id = self._transaction("plan", work)
        return RequestHandle(request_id, request_class, request_type)

    def gate(self, handle: RequestHandle) -> GateResult:
        """The account request gate (5.3). Returns ``allow`` only after the
        confirmed commit of ``planned -> sending``; raises
        ``RequestGateRefused`` after committing ``not_sent``; returns
        ``defer`` without a change."""
        try:
            decision, now, slot = self._transaction(
                "gate", lambda db: self._gate_work(db, handle), handle.id
            )
        except _ClassSlotTaken:
            # The backstop index refused (only possible if the gate logic
            # were wrong): refuse in a new gate transaction (5.3).
            decision, now, slot = self._transaction(
                "gate",
                lambda db: self._refuse_after_slot_conflict(db, handle),
                handle.id,
            )
        if decision.kind == "refuse":
            raise RequestGateRefused(decision.reason, decision.error_category, handle.id)
        if decision.kind == "defer":
            return GateResult("defer", now, until=decision.until)
        return GateResult("allow", now, class_slot=slot)

    def finish_completed(
        self,
        handle: RequestHandle,
        *,
        http_status: int,
        body_status: str,
        category: str | None = None,
        summary: str | None = None,
        records_received: int | None = None,
    ) -> FinishOutcome:
        """``sending -> completed`` once response headers were received
        (decision 82)."""
        self._refuse_reserved_category(handle, category, "finish_completed")
        return self._finish(handle, "sending", "unknown", "finish_completed", {
            "status": "completed",
            "http_status": http_status,
            "response_body_status": body_status,
            "error_category": category,
            "error_summary": self._safe_summary(summary, handle.id),
            "records_received": records_received,
        })

    def finish_transport_error(
        self,
        handle: RequestHandle,
        *,
        possibly_delivered: bool,
        category: str = "network",
        summary: str | None = None,
    ) -> FinishOutcome:
        """``sending -> transport_error`` when no response headers were
        received (decision 72), or, with ``possibly_delivered=False``, a
        ``sending`` row whose request provably did not leave the client
        (D19; control B of 6.12.9)."""
        self._refuse_reserved_category(handle, category, "finish_transport_error")
        return self._finish(handle, "sending", "unknown", "finish_transport_error", {
            "status": "transport_error",
            "possibly_delivered": possibly_delivered,
            "error_category": category,
            "error_summary": self._safe_summary(summary, handle.id),
        })

    def finish_unknown(self, handle: RequestHandle, *,
                       summary: str | None = None) -> FinishOutcome:
        """``sending -> unknown`` for an error the client cannot classify
        (decision 71)."""
        return self._finish(handle, "sending", "unknown", "finish_unknown", {
            "status": "unknown",
            "error_category": "unknown_error",
            "error_summary": self._safe_summary(summary, handle.id),
        })

    def mark_not_sent(
        self, handle: RequestHandle, *, category: str, summary: str | None = None,
    ) -> FinishOutcome:
        """``planned -> not_sent`` for a request that will not be sent."""
        self._refuse_reserved_category(handle, category, "mark_not_sent")
        return self._finish(handle, "planned", "not_sent", "mark_not_sent", {
            "status": "not_sent",
            "error_category": category,
            "error_summary": self._safe_summary(summary, handle.id),
        })

    # --- Retry validation (D31, 5.4.1) ----------------------------------------

    @staticmethod
    def _retry_error(request_type: str, previous_id: object, rule: str,
                     retry_reason: object) -> RequestParameterInvalid:
        previous = previous_id if isinstance(previous_id, int) else "(not an id)"
        reason = f"'{retry_reason}'" if retry_reason in RETRY_REASONS else "(invalid)"
        return RequestParameterInvalid(
            request_type,
            f"Retry of request {previous} by request type {describe_type(request_type)} "
            f"violates {rule} (retry reason {reason})",
        )

    def _check_retry_pair(self, request_type: str, retry_of: RequestHandle | None,
                          retry_reason: str | None) -> int | None:
        """R3, before any database access: both or neither, a listed reason."""
        previous_id = None if retry_of is None else getattr(retry_of, "id", None)
        if (retry_of is None) != (retry_reason is None):
            raise self._retry_error(request_type, previous_id, "R3", retry_reason)
        if retry_of is None:
            return None
        if (retry_reason not in RETRY_REASONS or not isinstance(previous_id, int)
                or isinstance(previous_id, bool)):
            raise self._retry_error(request_type, previous_id, "R3", retry_reason)
        return previous_id

    def _validate_retry(self, db: Session, request_type: str, previous_id: int,
                        retry_reason: str) -> None:
        """Steps 3-5 of 5.4.1, inside the planning transaction."""
        # Step 3: unlocked first read; R1, R2, R4, R5.
        previous = db.execute(previous_request_read(previous_id)).one_or_none()
        rule = retry_rule_violation(previous, source_id=self._source_id,
                                    import_run_id=self._run_id, retry_reason=retry_reason)
        if rule is not None:
            raise self._retry_error(request_type, previous_id, rule, retry_reason)
        # Step 4: L-prev. The row is final, hence immutable: step 3 stays valid.
        if db.execute(previous_request_lock(previous_id)).scalar_one_or_none() is None:
            raise RequestRegisterInvariantError(SUMMARY_INVARIANT)
        self._step("plan:after_lock", db)
        # Step 5: R6, a new statement after the lock (READ COMMITTED: sees a
        # follow-up committed by a transaction we waited for).
        if db.execute(follow_up_exists(previous_id)).scalar_one():
            raise self._retry_error(request_type, previous_id, "R6", retry_reason)

    # --- Gate internals -----------------------------------------------------

    def _gate_work(
        self, db: Session, handle: RequestHandle,
    ) -> tuple[GateDecision, datetime, str | None]:
        now = self._lock_scope_and_read_clock(db)
        row = self._own_row(db, handle)
        facts: dict[str, Any] = {
            "request_status": row.status if row else "missing",
            "request_error_category": row.error_category if row else None,
        }
        slot: str | None = None
        if row is not None and row.status == "planned":
            facts["run_status"] = row.run_status
            if row.run_status == "running":
                facts["unresolved"] = self._unresolved_exists(db, now)
                if not facts["unresolved"]:
                    slot = self._hard_refusals(db, handle, row, now, facts)
                    if not any(facts[n].refused for n in
                               ("extra_refusal", "schedule", "class_slot") if n in facts):
                        facts["windows"] = self._window_facts(db, now)
                        facts["non_counting_classes"] = (
                            self._scope_policy.non_counting_classes)
        decision = decide(now, GateFacts(**facts))
        if decision.kind == "recovered":
            raise RequestRegisterUnavailable(SUMMARY_ALREADY_RECOVERED, handle.id)
        if decision.kind == "invariant":
            raise RequestRegisterInvariantError(SUMMARY_INVARIANT, handle.id)
        if decision.kind == "allow":
            self._step("gate:before_update", db)
            try:
                result = db.execute(
                    update(_REQUESTS)
                    .where(_REQUESTS.c.id == handle.id,
                           _REQUESTS.c.status == "planned")
                    .values(status="sending", sending_started_at=now, class_slot=slot)
                )
            except IntegrityError as exc:
                if (_sqlstate(exc) == _UNIQUE_VIOLATION
                        and _constraint_name(exc) == _CLASS_SLOT_INDEX):
                    raise _ClassSlotTaken() from None
                raise
            self._step("gate:after_update", db)
            if result.rowcount != 1:
                raise RequestRegisterInvariantError(SUMMARY_INVARIANT, handle.id)
        elif decision.kind == "refuse":
            self._write_refusal(db, handle, decision, row)
        return decision, now, slot

    def _refuse_after_slot_conflict(
        self, db: Session, handle: RequestHandle,
    ) -> tuple[GateDecision, datetime, None]:
        now = self._lock_scope_and_read_clock(db)
        row = self._own_row(db, handle)
        if row is None or row.status != "planned":
            decision = decide(now, GateFacts(
                request_status=row.status if row else "missing",
                request_error_category=row.error_category if row else None,
            ))
            if decision.kind == "recovered":
                raise RequestRegisterUnavailable(SUMMARY_ALREADY_RECOVERED, handle.id)
            raise RequestRegisterInvariantError(SUMMARY_INVARIANT, handle.id)
        decision = GateDecision("refuse", REASON_CLASS_SLOT, "rate_limit")
        self._write_refusal(db, handle, decision, row)
        return decision, now, None

    def _lock_scope_and_read_clock(self, db: Session) -> datetime:
        db.execute(
            select(ExternalApiAccountScope.id)
            .where(ExternalApiAccountScope.id == self._scope_id)
            .with_for_update()
        ).scalar_one()
        # The database clock, after the lock (decision 69).
        return db.execute(select(func.clock_timestamp())).scalar_one()

    def _own_row(self, db: Session, handle: RequestHandle):
        return db.execute(
            select(
                _REQUESTS.c.status,
                _REQUESTS.c.error_category,
                _REQUESTS.c.request_class,
                _REQUESTS.c.request_type,
                ImportRun.status.label("run_status"),
            )
            .join(ImportRun, ImportRun.id == _REQUESTS.c.import_run_id)
            .where(_REQUESTS.c.id == handle.id,
                   _REQUESTS.c.import_run_id == self._run_id)
        ).one_or_none()

    def _unresolved_exists(self, db: Session, now: datetime) -> bool:
        # Section 6.5: a `sending` row of the scope whose run ended or is
        # stale (missing heartbeat counts as stale).
        return db.execute(
            select(
                exists().where(
                    _REQUESTS.c.account_scope_id == self._scope_id,
                    _REQUESTS.c.status == "sending",
                    ImportRun.id == _REQUESTS.c.import_run_id,
                    (ImportRun.status != "running")
                    | stale_run_predicate(now, self._stale_after),
                )
            )
        ).scalar_one()

    def _hard_refusals(self, db: Session, handle: RequestHandle, row, now: datetime,
                       facts: dict[str, Any]) -> str | None:
        """Run the read-only hooks in the order of decision 112; stop at
        the first refusal. Returns the slot key to store on ``allow``."""
        view = RequestView(
            id=handle.id, external_data_source_id=self._source_id,
            import_run_id=self._run_id, account_scope_id=self._scope_id,
            request_class=row.request_class, request_type=row.request_type,
        )
        facts["extra_refusal"] = self._hook_result(
            self._policy.extra_refusal(db, view, now), "extra_refusal")
        if facts["extra_refusal"].refused:
            return None
        facts["schedule"] = self._hook_result(
            self._policy.schedule_allows(row.request_class, now), "schedule_allows")
        if facts["schedule"].refused:
            return None
        slot = self._policy.class_slot(row.request_class, now)
        if slot is None:
            facts["class_slot"] = ALLOWED
            return None
        if not isinstance(slot, str) or not slot:
            raise TypeError("class_slot must return a non-empty string or None")
        taken = db.execute(
            select(
                exists().where(
                    _REQUESTS.c.account_scope_id == self._scope_id,
                    _REQUESTS.c.request_class == row.request_class,
                    _REQUESTS.c.class_slot == slot,
                    text(f"({COUNTING_PREDICATE_SQL})"),
                )
            )
        ).scalar_one()
        facts["class_slot"] = refused(REASON_CLASS_SLOT, "rate_limit") if taken else ALLOWED
        return None if taken else slot

    @staticmethod
    def _hook_result(result: object, hook: str) -> HookResult:
        """Accept exactly a ``HookResult`` (no subclass, which could skip
        its validation) and re-check the reserved category at processing
        time (D34, decision 145): construction-time validation alone can
        be bypassed by a manipulated object."""
        if not isinstance(result, HookResult):
            raise TypeError(f"policy hook {hook} must return a HookResult")
        if type(result) is not HookResult:
            raise RequestPolicyInvariantError(
                f"policy hook {hook} must return exactly a HookResult, not a subclass")
        if result.error_category == RECOVERY_ERROR_CATEGORY:
            raise RequestPolicyInvariantError(
                f"policy hook {hook} returned the error category "
                f"'{RECOVERY_ERROR_CATEGORY}', which is reserved for recovery")
        return result

    def _window_facts(self, db: Session, now: datetime) -> tuple[WindowFact, ...]:
        """Per window the rows of the scope that meet the counting predicate
        and start inside the window (strict bound, decision 111). The
        non-counting classes are applied by ``decide``."""
        facts = []
        for window in self._scope_policy.windows:
            rows = db.execute(
                select(_REQUESTS.c.sending_started_at, _REQUESTS.c.request_class)
                .where(and_(
                    _REQUESTS.c.account_scope_id == self._scope_id,
                    text(f"({COUNTING_PREDICATE_SQL})"),
                    _REQUESTS.c.sending_started_at
                    > literal(now - window.window, DateTime(timezone=True)),
                ))
                .order_by(_REQUESTS.c.sending_started_at, _REQUESTS.c.id)
            ).all()
            facts.append(WindowFact(window, tuple(
                CountedRow(row.sending_started_at, row.request_class) for row in rows
            )))
        return tuple(facts)

    def _write_refusal(self, db: Session, handle: RequestHandle,
                       decision: GateDecision, row) -> None:
        if decision.error_category == RECOVERY_ERROR_CATEGORY:
            # Decision 129/145: the gate never writes ``interrupted``,
            # whatever produced the decision; raised before the update.
            raise RequestPolicyInvariantError(
                f"gate refusal with the error category '{RECOVERY_ERROR_CATEGORY}' "
                "is not allowed; only recovery writes it")
        if decision.reason == REASON_IMPORT_RUN_NOT_RUNNING:
            summary = (
                f"import_run_not_running: import run {self._run_id} is no longer "
                f"running (stored status '{row.run_status}'). No request was sent."
            )
        elif decision.reason == REASON_UNRESOLVED_REQUEST:
            summary = (
                f"unresolved_request: a request in account scope "
                f"'{self._scope_key}' is unresolved. No request was sent."
            )
        else:
            summary = f"{decision.reason}: refused by the request policy. No request was sent."
        self._step("gate:before_update", db)
        result = db.execute(
            update(_REQUESTS)
            .where(_REQUESTS.c.id == handle.id, _REQUESTS.c.status == "planned")
            .values(
                status="not_sent",
                finished_at=func.clock_timestamp(),
                error_category=decision.error_category,
                error_summary=self._safe_summary(summary, handle.id),
            )
        )
        self._step("gate:after_update", db)
        if result.rowcount != 1:
            raise RequestRegisterInvariantError(SUMMARY_INVARIANT, handle.id)

    # --- Finalisation internals ---------------------------------------------

    @staticmethod
    def _refuse_reserved_category(handle: RequestHandle, category: str | None,
                                  operation: str) -> None:
        """Decision 129 (D32): ``interrupted`` is reserved for stale-run
        recovery and the backstop (``recovery.py``), because rule 7 treats
        a row with that category as a proven recovery. Refused before any
        database access; the register stays usable."""
        if category == RECOVERY_ERROR_CATEGORY:
            raise RequestParameterInvalid(
                getattr(handle, "request_type", None),
                f"{operation}: error category '{RECOVERY_ERROR_CATEGORY}' is "
                "reserved for recovery",
            )

    def _finish(self, handle: RequestHandle, expected: str, recovered_status: str,
                operation: str, values: dict[str, Any]) -> FinishOutcome:
        def work(db: Session) -> bool:
            db.execute(
                select(ExternalApiAccountScope.id)
                .where(ExternalApiAccountScope.id == self._scope_id)
                .with_for_update()
            ).scalar_one()
            self._step(f"{operation}:before_update", db)
            result = db.execute(
                update(_REQUESTS)
                .where(_REQUESTS.c.id == handle.id,
                       _REQUESTS.c.import_run_id == self._run_id,
                       _REQUESTS.c.status == expected)
                .values(finished_at=func.clock_timestamp(), **values)
            )
            self._step(f"{operation}:after_update", db)
            if result.rowcount == 1:
                return False
            # Rule 7 of 5.2.1: re-read; a proven recovery is expected.
            current = db.execute(
                select(_REQUESTS.c.status, _REQUESTS.c.error_category)
                .where(_REQUESTS.c.id == handle.id,
                       _REQUESTS.c.import_run_id == self._run_id)
            ).one_or_none()
            if (current is not None and current.status == recovered_status
                    and current.error_category == RECOVERY_ERROR_CATEGORY):
                return True
            raise RequestRegisterInvariantError(SUMMARY_INVARIANT, handle.id)

        if self._transaction(operation, work, handle.id):
            logger.warning(
                "Request already finalised by recovery; %s left it unchanged: "
                "request_id=%s import_run_id=%s", operation, handle.id, self._run_id,
            )
            return FinishOutcome.ALREADY_RECOVERED
        return FinishOutcome.FINISHED

    # --- Transactions and safety --------------------------------------------

    def _ensure_usable(self) -> None:
        if self._unreliable:
            raise RequestRegisterUnavailable(SUMMARY_UNRELIABLE)

    def _mark_unreliable(self) -> None:
        self._unreliable = True
        try:
            self._session.close()
        except Exception:  # noqa: BLE001 - closing must not mask the cause
            pass

    def _step(self, name: str, db: Session) -> None:
        if self._step_hook is not None:
            self._step_hook(name, db)

    def _transaction(self, operation: str, work: Callable[[Session], Any],
                     request_id: int | None = None) -> Any:
        """Run ``work`` in one transaction with the lock timeout.

        * ``RequestRegisterUnavailable`` from ``work`` (invariant, recovered
          row) and every database error before the commit: rollback,
          register unreliable.
        * A failing ``COMMIT``: the outcome is uncertain ("may have been
          stored"); ``RequestRegisterUnavailable``, register unreliable.
        * Any other exception (a defect of a caller or hook, or the
          internal class-slot signal): rollback, propagated unchanged; the
          rollback is known, so the register stays usable (decision 115).
        """
        self._ensure_usable()
        db = self._session
        transaction = db.begin()
        try:
            db.execute(_SET_LOCK_TIMEOUT, {"lock_timeout_ms": str(self._lock_timeout_ms)})
            result = work(db)
        except RequestRegisterUnavailable:
            self._rollback_quietly(transaction)
            self._mark_unreliable()
            raise
        except DBAPIError as exc:
            self._rollback_quietly(transaction)
            self._mark_unreliable()
            if _sqlstate(exc) == _LOCK_NOT_AVAILABLE:
                raise RequestRegisterLockTimeout(SUMMARY_LOCK_TIMEOUT, request_id) from exc
            # WP6b.2 (6.11.9.8, WB-12): statement path only, after the
            # 55P03 check; WB-4 attribution (an operator's cancel stays an
            # ordinary register failure).
            if _sqlstate(exc) == SQLSTATE_QUERY_CANCELED and is_budget_cancel(exc):
                raise RequestRegisterBudgetExceeded(
                    SUMMARY_TRANSACTION_BUDGET_EXCEEDED, request_id) from exc
            raise RequestRegisterUnavailable(
                f"{operation} failed ({type(exc).__name__})", request_id
            ) from exc
        except SQLAlchemyError as exc:
            self._rollback_quietly(transaction)
            self._mark_unreliable()
            raise RequestRegisterUnavailable(
                f"{operation} failed ({type(exc).__name__})", request_id
            ) from exc
        except BaseException:
            self._rollback_quietly(transaction)
            raise
        try:
            transaction.commit()
        except Exception as exc:
            self._mark_unreliable()
            raise RequestRegisterUnavailable(
                f"{operation} commit outcome uncertain ({type(exc).__name__})", request_id
            ) from exc
        except BaseException:
            self._mark_unreliable()
            raise
        return result

    @staticmethod
    def _rollback_quietly(transaction) -> None:
        try:
            transaction.rollback()
        except Exception:  # noqa: BLE001 - e.g. a broken connection
            pass

    def _resolve_scope(self) -> tuple[int, str]:
        """The account scope of the source (link row, no lock; links are
        immutable)."""
        def work(db: Session):
            return db.execute(
                select(ExternalApiAccountScope.id, ExternalApiAccountScope.key)
                .join(ExternalDataSourceAccountScope,
                      ExternalDataSourceAccountScope.account_scope_id
                      == ExternalApiAccountScope.id)
                .where(ExternalDataSourceAccountScope.external_data_source_id
                       == self._source_id)
            ).one_or_none()

        row = self._transaction("resolve_scope", work)
        if row is None:
            raise RequestRegisterConfigurationError(
                f"Data source {self._source_id} has no known account scope"
            )
        return row.id, row.key

    def _safe_summary(self, summary: str | None, request_id: int) -> str | None:
        """Redacted summary; on a redaction failure only the fixed fallback
        is stored and logged (D30, decision 120)."""
        if summary is None:
            return None
        try:
            return redact_sensitive_text(str(summary))
        except Exception:  # noqa: BLE001 - never store or log the original
            logger.warning(
                "%s: request_id=%s import_run_id=%s",
                REDACTION_FAILED_SUMMARY, request_id, self._run_id,
            )
            return REDACTION_FAILED_SUMMARY
