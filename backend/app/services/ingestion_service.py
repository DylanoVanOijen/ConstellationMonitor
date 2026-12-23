"""Services for the ingestion foundation (phase 3.4.2).

Transactions are owned by the caller (as in SatelliteGenerationService):
these services only flush. A typical import, once adapters exist::

    with db.begin():
        run = ImportRunService(db).create_import_run("spacetrack", ...)
    with db.begin():
        ImportRunService(db).start_import_run(run.id)
    for item in received:
        with db.begin():
            ExternalRecordService(db).register_payload(run.id, item)
    with db.begin():
        ImportRunService(db).complete_import_run(run.id, ...)

When processing fails and the caller's transaction is rolled back, the
failure must be recorded in a *new* transaction (``fail_import_run``),
so that the failed run stays visible.

New run, resume and retry are different operations:

* ``create_import_run``: a new logical import (attempt 1). A ``run_key``
  that is already registered is a conflict.
* ``resume_import_run``: the same process (or its restarted successor)
  continues a run that is still ``running``; already registered content
  is recognised as ``duplicate`` and not counted again.
* ``retry_import_run``: a ``failed`` run is attempted again as a *new*
  run (``attempt`` + 1, ``retry_of_import_run_id`` = the failed run,
  same run_key and parameters). The failed run stays as it was.

A crashed process leaves its run ``running`` without heartbeats.
``find_stale_import_runs`` lists such runs (read-only); ``ingestion
fail-stale`` (``app/ingestion/requests/recovery.py``, D32) recovers them
one run per transaction with ``lock_import_run_skip_locked``,
``stale_recheck`` and ``fail_stale_import_run`` (category
``interrupted``); an operator can then start a retry.

Errors are the shared service errors (``app/services/errors.py``):
NotFound -> 404, Validation -> 422, Conflict -> 409.

Nothing here performs network I/O, and nothing here writes to the
domain tables (satellites, memberships, assignments): external data is
not verified domain data.
"""

import hashlib
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.ingestion.redaction import (
    get_ingestion_logger,
    redact_sensitive_text,
)
from app.ingestion.requests.liveness import (
    stale_run_predicate,
    stale_running_runs_query,
)
from app.ingestion.registry import (
    AdapterRegistry,
    SourceAdapterSpec,
    adapter_registry,
)
from app.models.external_api import (
    ExternalApiAccountScope,
    ExternalDataSourceAccountScope,
)
from app.models.ingestion import (
    IMPORT_RUN_STATUS_TRANSITIONS,
    ExternalDataSource,
    ExternalRecord,
    ExternalRecordObservation,
    ExternalRecordPayload,
    ImportRun,
)
from app.schemas.ingestion import (
    ExternalDataSourceCreate,
    ImportRunCompletion,
    ImportRunCreate,
    ImportRunFailure,
    PayloadRegistration,
    validate_data_source_key,
)
from app.services.errors import (
    ServiceConflictError,
    ServiceNotFoundError,
    ServiceValidationError,
    SubjectConflictError,
)


logger = get_ingestion_logger()


# The definition of "current" for the observations of one record, most
# current first (documented in app/models/ingestion.py and
# docs/data-model.md). Requires a join to ImportRun.
CURRENT_OBSERVATION_ORDER = (
    ExternalRecordObservation.source_updated_at.desc().nulls_last(),
    (ImportRun.trigger_type == "historical").asc(),
    ExternalRecordObservation.retrieved_at.desc(),
    ExternalRecordObservation.id.desc(),
)


def _current_key(
    observation: ExternalRecordObservation,
    trigger_type: str,
) -> tuple:
    """Python mirror of CURRENT_OBSERVATION_ORDER: larger is more
    current."""
    updated = observation.source_updated_at
    return (
        updated is not None,
        updated or datetime.min.replace(tzinfo=timezone.utc),
        trigger_type != "historical",
        observation.retrieved_at,
        observation.id,
    )


# --- Payload canonicalization and hashing ----------------------------------


def _check_json_value(value: Any, path: str) -> None:
    """Reject anything that is not plain JSON or cannot be stored in
    JSONB (non-string keys, NaN/Infinity, NUL characters)."""
    if value is None or isinstance(value, bool | int):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ServiceValidationError(
                f"payload contains a non-finite number at {path or '$'}"
            )
        return
    if isinstance(value, str):
        if "\x00" in value:
            raise ServiceValidationError(
                f"payload contains a NUL character at {path or '$'}"
            )
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _check_json_value(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ServiceValidationError(
                    f"payload has a non-string key at {path or '$'}"
                )
            if "\x00" in key:
                raise ServiceValidationError(
                    f"payload key contains a NUL character at {path or '$'}"
                )
            _check_json_value(item, f"{path}.{key}" if path else key)
        return
    raise ServiceValidationError(
        f"payload contains a non-JSON value at {path or '$'}"
    )


def canonical_payload_json(payload: dict[str, Any]) -> str:
    """The canonical JSON text of a payload.

    Keys sorted, no insignificant whitespace, non-ASCII kept as UTF-8,
    NaN/Infinity rejected. Two payloads that differ only in key order or
    formatting have the same canonical form, and therefore the same
    hash. The hash identifies content only, never a point in time.
    """
    if not isinstance(payload, dict):
        raise ServiceValidationError("payload must be a JSON object")
    _check_json_value(payload, "")
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def compute_payload_hash(payload: dict[str, Any]) -> str:
    """SHA-256 (lowercase hex) of the UTF-8 canonical JSON text."""
    return hashlib.sha256(
        canonical_payload_json(payload).encode("utf-8")
    ).hexdigest()


# --- Helpers ----------------------------------------------------------------


def _resolve_now(now: datetime | None) -> datetime:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ServiceValidationError("current time must be timezone-aware")
    return current.astimezone(timezone.utc)


def _flush(db: Session, what: str) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        raise ServiceConflictError(
            f"{what} conflicts with database constraints"
        ) from exc


def _safe_validation_message(exc: ValidationError) -> str:
    """Field locations and messages only, never the input."""
    return "; ".join(
        f"{'.'.join(str(part) for part in error['loc']) or '$'}: {error['msg']}"
        for error in exc.errors(include_input=False, include_context=False)
    )


def _validate_typed(
    model: type[BaseModel],
    value: dict[str, Any],
    what: str,
) -> dict[str, Any]:
    try:
        return model.model_validate(value).model_dump(mode="json")
    except ValidationError as exc:
        raise ServiceValidationError(
            f"Invalid {what}: {_safe_validation_message(exc)}"
        ) from None


def _lock_import_run(db: Session, import_run_id: int) -> ImportRun:
    """Lock the run row (``SELECT ... FOR NO KEY UPDATE``) and return it
    with the values of the locked row.

    ``FOR NO KEY UPDATE`` (D16, decision 59) still serialises every
    writer of the run (they all take this lock), but unlike ``FOR
    UPDATE`` it does not conflict with the ``FOR KEY SHARE`` lock that a
    foreign-key check of a row referencing the run takes. The run's key
    columns are never changed here.

    ``populate_existing`` matters: without it SQLAlchemy keeps the
    attribute values of a ``ImportRun`` that was already loaded earlier
    in this session (identity map), even though the database returned
    the newer, locked row. Status checks and counter increments would
    then work on stale values and could overwrite a concurrent change
    (lost update). With it, the object is refreshed from the locked row,
    and because the lock is held until the caller's transaction ends,
    every read-modify-write on the run below is safe.
    """
    run = db.scalar(
        select(ImportRun)
        .where(ImportRun.id == import_run_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if run is None:
        raise ServiceNotFoundError("Import run not found")
    return run


def _db_now(db: Session) -> datetime:
    """The database clock (``clock_timestamp()``) in the caller's
    transaction (decisions 69, 78).

    Called after the run lock in every method that writes a run
    timestamp, so serialised writers of one run cannot interleave their
    clocks. ``clock_timestamp()`` (not ``now()``) is the time of the
    call, not of the start of the transaction.
    """
    current = db.scalar(select(func.clock_timestamp()))
    return current.astimezone(timezone.utc)


def _touch(run: ImportRun, now: datetime) -> None:
    """Record a sign of life; heartbeats never go back."""
    if run.heartbeat_at is None or now > run.heartbeat_at:
        run.heartbeat_at = now


def _completion_time(run: ImportRun, current: datetime) -> datetime:
    """``completed_at = max(current, started_at, heartbeat_at)`` (decision
    78): keeps ``ck_import_runs_period`` valid even when the database
    clock stepped back after the run started."""
    candidates = [current]
    if run.started_at is not None:
        candidates.append(run.started_at)
    if run.heartbeat_at is not None:
        candidates.append(run.heartbeat_at)
    return max(candidates)


# --- External data sources --------------------------------------------------


class ExternalDataSourceService:
    def __init__(self, db: Session, registry: AdapterRegistry | None = None):
        self.db = db
        self.registry = registry if registry is not None else adapter_registry

    def adapter_spec(self, key: str) -> SourceAdapterSpec | None:
        return self.registry.get(key)

    def create_data_source(
        self,
        data: ExternalDataSourceCreate,
        *,
        account_scope_key: str,
    ) -> ExternalDataSource:
        """Insert a data source and its account-scope link (phase 3.5.3,
        section 4.6, decision 50).

        ``account_scope_key`` is keyword-only without a default: every
        data source belongs to exactly one account scope, and the
        deferred trigger refuses a source without a link at commit. The
        scope is looked up before anything is inserted, so an unknown
        key leaves nothing behind. No lock is taken on the scope row; the
        link's foreign-key check takes ``FOR KEY SHARE`` on it.
        """
        # 1. Duplicate key.
        existing = self.db.scalar(
            select(ExternalDataSource.id).where(
                ExternalDataSource.key == data.key
            )
        )
        if existing is not None:
            raise ServiceConflictError(
                "An external data source with this key already exists"
            )

        # 2. Account scope, before any insert.
        scope_id = self.db.scalar(
            select(ExternalApiAccountScope.id).where(
                ExternalApiAccountScope.key == account_scope_key
            )
        )
        if scope_id is None:
            raise ServiceValidationError(
                f"Unknown account scope '{account_scope_key}'"
            )

        # 3. Configuration, source.
        values = data.model_dump()
        values["configuration"] = self._validate_configuration(
            data.key, data.configuration
        )
        source = ExternalDataSource(**values)
        self.db.add(source)
        _flush(self.db, "External data source")

        # 4. Account-scope link.
        self.db.add(
            ExternalDataSourceAccountScope(
                external_data_source_id=source.id, account_scope_id=scope_id
            )
        )
        _flush(self.db, "External data source account scope")
        return source

    def _validate_configuration(
        self,
        key: str,
        configuration: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        if configuration is None:
            return None
        spec = self.registry.get(key)
        if spec is None or spec.configuration_model is None:
            raise ServiceValidationError(
                f"Data source '{key}' has no typed configuration model; "
                "configuration cannot be stored"
            )
        return _validate_typed(
            spec.configuration_model, configuration, "configuration"
        )

    def get_by_key(self, key: str) -> ExternalDataSource:
        try:
            key = validate_data_source_key(key)
        except ValueError as exc:
            raise ServiceNotFoundError("External data source not found") from exc

        source = self.db.scalar(
            select(ExternalDataSource).where(ExternalDataSource.key == key)
        )
        if source is None:
            raise ServiceNotFoundError("External data source not found")
        return source

    def get_active_by_key(self, key: str) -> ExternalDataSource:
        source = self.get_by_key(key)
        _assert_active(source)
        return source


def _assert_active(source: ExternalDataSource) -> None:
    if not source.is_active:
        raise ServiceConflictError(
            f"External data source '{source.key}' is inactive"
        )


# --- Import runs ------------------------------------------------------------


class ImportRunService:
    def __init__(self, db: Session, registry: AdapterRegistry | None = None):
        self.db = db
        self.sources = ExternalDataSourceService(db, registry)

    def create_import_run(
        self,
        source_key: str,
        data: ImportRunCreate,
    ) -> ImportRun:
        """Register a new logical run (status ``pending``, attempt 1).

        A ``run_key`` that is already registered for this source is a
        conflict: resume the running attempt or retry the failed one
        instead of silently registering it a second time.
        """
        source = self.sources.get_active_by_key(source_key)

        if data.run_key is not None:
            existing = self._latest_attempt(source.id, data.run_key)
            if existing is not None:
                raise ServiceConflictError(
                    f"Import run with run_key '{data.run_key}' is already "
                    f"registered (import run {existing.id}, status "
                    f"'{existing.status}'); resume or retry it instead"
                )

        run = ImportRun(
            external_data_source_id=source.id,
            status="pending",
            trigger_type=data.trigger_type,
            run_key=data.run_key,
            attempt=1,
            parameters=self._validate_parameters(source.key, data.parameters),
        )
        self.db.add(run)
        _flush(self.db, "Import run")

        logger.info(
            "Import run registered: source=%s import_run_id=%s "
            "trigger_type=%s attempt=1",
            source.key,
            run.id,
            run.trigger_type,
        )
        return run

    def retry_import_run(self, import_run_id: int) -> ImportRun:
        """Create a new attempt for a failed run.

        Only a ``failed`` run can be retried, and only once (retries form
        a chain: retry the latest failed attempt). The failed run is not
        changed.
        """
        failed = self._lock(import_run_id)
        if failed.status != "failed":
            raise ServiceConflictError(
                f"Only a failed import run can be retried; import run "
                f"{failed.id} has status '{failed.status}'"
            )
        existing_retry = self.db.scalar(
            select(ImportRun.id).where(
                ImportRun.retry_of_import_run_id == failed.id
            )
        )
        if existing_retry is not None:
            raise ServiceConflictError(
                f"Import run {failed.id} was already retried "
                f"(import run {existing_retry})"
            )
        _assert_active(failed.data_source)

        retry = ImportRun(
            external_data_source_id=failed.external_data_source_id,
            status="pending",
            trigger_type=failed.trigger_type,
            run_key=failed.run_key,
            parameters=failed.parameters,
            retry_of_import_run_id=failed.id,
            attempt=failed.attempt + 1,
        )
        self.db.add(retry)
        _flush(self.db, "Import run")

        logger.info(
            "Import run retry registered: source=%s import_run_id=%s "
            "retry_of_import_run_id=%s attempt=%s",
            failed.data_source.key,
            retry.id,
            failed.id,
            retry.attempt,
        )
        return retry

    def get_import_run(self, import_run_id: int) -> ImportRun:
        run = self.db.get(ImportRun, import_run_id)
        if run is None:
            raise ServiceNotFoundError("Import run not found")
        return run

    def get_import_run_by_key(self, source_key: str, run_key: str) -> ImportRun:
        """The latest attempt of a logical run."""
        source = self.sources.get_by_key(source_key)
        run = self._latest_attempt(source.id, run_key.strip())
        if run is None:
            raise ServiceNotFoundError("Import run not found")
        return run

    def start_import_run(
        self,
        import_run_id: int,
        now: datetime | None = None,
    ) -> ImportRun:
        """Start a pending run. ``started_at`` and the first heartbeat
        come from the database clock (decision 78); ``now`` is accepted
        for compatibility but no longer influences any run timestamp."""
        run = self._lock(import_run_id)
        self._assert_transition(run, "running")
        # The source may have been deactivated after registration.
        _assert_active(run.data_source)

        current = _db_now(self.db)
        run.status = "running"
        run.started_at = current
        run.heartbeat_at = current
        _flush(self.db, "Import run")

        logger.info(
            "Import run started: source=%s import_run_id=%s attempt=%s",
            run.data_source.key,
            run.id,
            run.attempt,
        )
        return run

    def resume_import_run(
        self,
        import_run_id: int,
        now: datetime | None = None,
    ) -> ImportRun:
        """Continue a run that is still ``running`` (e.g. after a worker
        restart). Content already registered in this run is reported as
        ``duplicate`` and not counted again. The heartbeat comes from
        the database clock; ``now`` no longer influences it."""
        run = self._lock(import_run_id)
        self._assert_running(run)
        _touch(run, _db_now(self.db))
        _flush(self.db, "Import run")

        logger.info(
            "Import run resumed: source=%s import_run_id=%s received=%s",
            run.data_source.key,
            run.id,
            run.records_received,
        )
        return run

    def heartbeat_import_run(
        self,
        import_run_id: int,
        now: datetime | None = None,
    ) -> ImportRun:
        """Move the heartbeat forward to the database clock (only
        forward); ``now`` no longer influences it."""
        run = self._lock(import_run_id)
        self._assert_running(run)
        _touch(run, _db_now(self.db))
        _flush(self.db, "Import run")
        return run

    def register_failed_record(
        self,
        import_run_id: int,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> ImportRun:
        """Count one received record that could not be processed. The
        heartbeat comes from the database clock; ``now`` no longer
        influences it."""
        run = self._lock(import_run_id)
        self._assert_running(run)
        run.records_received += 1
        run.records_failed += 1
        _touch(run, _db_now(self.db))
        _flush(self.db, "Import run")

        logger.warning(
            "Import record failed: source=%s import_run_id=%s reason=%s",
            run.data_source.key,
            run.id,
            redact_sensitive_text(reason) if reason else "unspecified",
        )
        return run

    def complete_import_run(
        self,
        import_run_id: int,
        data: ImportRunCompletion | None = None,
        now: datetime | None = None,
    ) -> ImportRun:
        """Complete a running run. ``completed_at`` comes from the
        database clock (``max(clock, started_at, heartbeat_at)``, decision
        78); ``now`` no longer influences it."""
        data = data or ImportRunCompletion()
        run = self._lock(import_run_id)
        self._assert_transition(run, data.status)

        if data.status == "completed":
            if data.error_category or data.warning_summary:
                raise ServiceValidationError(
                    "A completed run without warnings cannot have an "
                    "error category or warning summary"
                )
            if run.records_failed:
                raise ServiceValidationError(
                    "A run with failed records must be completed with "
                    "status completed_with_warnings"
                )

        current = _completion_time(run, _db_now(self.db))
        self._assert_not_before_start(run, current)

        run.status = data.status
        run.completed_at = current
        run.error_category = data.error_category
        run.error_summary = (
            redact_sensitive_text(data.warning_summary)
            if data.warning_summary
            else None
        )
        _flush(self.db, "Import run")

        logger.info(
            "Import run %s: source=%s import_run_id=%s attempt=%s "
            "started_at=%s completed_at=%s received=%s created=%s "
            "updated=%s unchanged=%s failed=%s",
            run.status,
            run.data_source.key,
            run.id,
            run.attempt,
            run.started_at.isoformat() if run.started_at else None,
            run.completed_at.isoformat(),
            run.records_received,
            run.records_created,
            run.records_updated,
            run.records_unchanged,
            run.records_failed,
        )
        return run

    def fail_import_run(
        self,
        import_run_id: int,
        data: ImportRunFailure,
        now: datetime | None = None,
    ) -> ImportRun:
        """Mark a pending or running run as failed.

        Counts registered so far are kept. Call this in a fresh
        transaction after rolling back the failed work. ``completed_at``
        comes from the database clock; ``now`` no longer influences it.
        """
        run = self._lock(import_run_id)
        self._mark_failed(run, data.error_category, data.error_summary)
        return run

    def find_stale_import_runs(
        self,
        stale_after: timedelta,
    ) -> list[ImportRun]:
        """Running runs that are stale on the database clock: no heartbeat
        at all, or a heartbeat older than ``clock_timestamp() -
        stale_after`` (strict). Read-only diagnostic; no lock.

        Uses the shared query builder of stale-run recovery (D32,
        decision 122), so the diagnostic and ``ingestion fail-stale``
        select the same runs; there is no ``started_at`` fallback
        (decision 68).
        """
        if stale_after <= timedelta(0):
            raise ServiceValidationError("stale_after must be positive")
        return list(
            self.db.scalars(stale_running_runs_query(stale_after, ImportRun))
        )

    # --- Stale-run recovery, one run per transaction (D32, 7.1) -------------
    #
    # The caller (``app/ingestion/requests/recovery.py``) owns the
    # transaction, takes the account-scope lock first and writes the
    # request rows; these methods only handle the run row.

    def lock_import_run_skip_locked(self, import_run_id: int) -> ImportRun | None:
        """Steps (3) and (4) of 7.1: lock the run ``FOR NO KEY UPDATE SKIP
        LOCKED`` and return it with the values of the locked row
        (``populate_existing``); ``None`` when a live writer holds the
        lock or the run does not exist. Never waits for a run lock."""
        return self.db.scalar(
            select(ImportRun)
            .where(ImportRun.id == import_run_id)
            .with_for_update(key_share=True, skip_locked=True)
            .execution_options(populate_existing=True)
        )

    def stale_recheck(
        self,
        run: ImportRun,
        stale_after: timedelta,
    ) -> tuple[str, datetime]:
        """Steps (5) to (7) of 7.1 for a run locked by
        ``lock_import_run_skip_locked``: ``now := clock_timestamp()`` after
        both locks, then the status check and the stale predicate of the
        gate, evaluated in SQL on the locked row with that ``now``.

        Returns ``("stale" | "not_running" | "no_longer_stale", now)``.
        """
        now = _db_now(self.db)
        if run.status != "running":
            return "not_running", now
        stale = self.db.scalar(
            select(stale_run_predicate(now, stale_after))
            .select_from(ImportRun)
            .where(ImportRun.id == run.id)
        )
        return ("stale" if stale else "no_longer_stale"), now

    def fail_stale_import_run(
        self,
        run: ImportRun,
        stale_after: timedelta,
        now: datetime,
    ) -> ImportRun:
        """Steps (9) and (10) of 7.1: fail a locked, re-checked stale run
        with category ``interrupted`` and the summary of decision 126;
        ``completed_at = max(now, started_at, heartbeat_at)`` from the
        ``now`` of the re-check (decision 78)."""
        seconds = int(stale_after.total_seconds())
        if run.heartbeat_at is not None:
            summary = (
                f"No heartbeat since {run.heartbeat_at.isoformat()} "
                f"(stale after {seconds} s); the process was presumably "
                "interrupted"
            )
        else:
            summary = (
                f"No heartbeat recorded (stale after {seconds} s); the "
                "process was presumably interrupted"
            )
        self._mark_failed(run, "interrupted", summary, current=now)
        return run

    # --- helpers -----------------------------------------------------------

    def _mark_failed(
        self,
        run: ImportRun,
        category: str,
        summary: str,
        *,
        current: datetime | None = None,
    ) -> None:
        """Fail a locked run; ``completed_at`` from the database clock,
        read after the run lock (decision 78). ``current`` is a database
        clock value the caller already read after its locks (stale-run
        recovery, D32); the monotone rule applies to it as well."""
        self._assert_transition(run, "failed")
        clock = current if current is not None else _db_now(self.db)
        current = _completion_time(run, clock)
        self._assert_not_before_start(run, current)

        run.status = "failed"
        run.completed_at = current
        run.error_category = category
        run.error_summary = redact_sensitive_text(summary)
        _flush(self.db, "Import run")

        logger.warning(
            "Import run failed: source=%s import_run_id=%s attempt=%s "
            "error_category=%s error=%s received=%s failed=%s",
            run.data_source.key,
            run.id,
            run.attempt,
            run.error_category,
            run.error_summary,
            run.records_received,
            run.records_failed,
        )

    def _validate_parameters(
        self,
        source_key: str,
        parameters: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        if parameters is None:
            return None
        spec = self.sources.adapter_spec(source_key)
        if spec is not None and spec.parameters_model is not None:
            return _validate_typed(
                spec.parameters_model, parameters, "parameters"
            )
        return parameters

    def _latest_attempt(self, source_id: int, run_key: str) -> ImportRun | None:
        return self.db.scalar(
            select(ImportRun)
            .where(
                ImportRun.external_data_source_id == source_id,
                ImportRun.run_key == run_key,
            )
            .order_by(ImportRun.attempt.desc())
            .limit(1)
        )

    def _lock(self, import_run_id: int) -> ImportRun:
        return _lock_import_run(self.db, import_run_id)

    @staticmethod
    def _assert_transition(run: ImportRun, target: str) -> None:
        if target not in IMPORT_RUN_STATUS_TRANSITIONS[run.status]:
            raise ServiceConflictError(
                f"Import run {run.id} cannot change from status "
                f"'{run.status}' to '{target}'"
            )

    @staticmethod
    def _assert_running(run: ImportRun) -> None:
        if run.status != "running":
            raise ServiceConflictError(
                f"Import run {run.id} is not running "
                f"(status '{run.status}')"
            )

    @staticmethod
    def _assert_not_before_start(run: ImportRun, current: datetime) -> None:
        if run.started_at is not None and current < run.started_at:
            raise ServiceValidationError(
                "completed_at cannot be earlier than started_at"
            )


# --- Committed heartbeats at safe transaction boundaries --------------------


class HeartbeatBoundaryError(RuntimeError):
    """A heartbeat commit was refused: the importer's transaction is not
    at a safe boundary (decisions 79, 89).

    Run category ``internal_error``: nothing was committed; the caller
    rolls back its transaction and fails the run.
    """

    def __init__(self, import_run_id: int):
        super().__init__(
            f"Heartbeat for import run {import_run_id} refused: the "
            "transaction has been assigned a transaction id (a row write "
            "or row lock happened in it), so committing it now could "
            "commit unfinished work"
        )
        self.import_run_id = import_run_id


def commit_heartbeat(
    db: Session,
    run_id: int,
    registry: AdapterRegistry | None = None,
) -> None:
    """Commit a heartbeat of ``run_id`` in the importer's own session.

    Only allowed at a safe transaction boundary: the transaction must
    contain no uncommitted write and hold no row lock (decision 79). The
    sentinel ``pg_current_xact_id_if_assigned()`` is a conservative,
    fail-closed guard, not an exact detector (decision 89): ``NULL``
    means no transaction id has been assigned (no row written, no row
    lock taken) and the heartbeat may be committed; any other value
    refuses with ``HeartbeatBoundaryError`` and commits nothing, even
    when the work in question was rolled back to a savepoint.

    Unlike the services, which only flush, this function commits on
    purpose. It is meant to be called by an importer at a safe boundary
    in its own session, never by a service method. The LL2 importer
    calls it before every HTTP attempt, during a long response body and
    while waiting (WP6a; D34, decision 146), and before the completion
    of the terminal transition guard. Requires PostgreSQL 13 or later.
    """
    xid = db.scalar(text("SELECT pg_current_xact_id_if_assigned()"))
    if xid is not None:
        raise HeartbeatBoundaryError(run_id)
    ImportRunService(db, registry).heartbeat_import_run(run_id)
    db.commit()


# --- External records, payloads and observations ---------------------------


class RecordOutcome(StrEnum):
    """What registering one payload meant for the run's counts.

    Defined relative to the record's *current* observation (see
    CURRENT_OBSERVATION_ORDER) just before the registration:
    """

    # First observation of a new identity.
    CREATED = "created"
    # The new observation became current and its content differs from
    # the previous current content.
    UPDATED = "updated"
    # The current content did not change: the same content was observed
    # again, or older (e.g. historical) content was observed that does
    # not supersede the current content. Content new to the record is
    # still stored once as a payload.
    UNCHANGED = "unchanged"
    # The same content of this record was already observed in this run:
    # nothing is stored or counted (resume/reprocessing is idempotent).
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class PayloadRegistrationResult:
    outcome: RecordOutcome
    external_record: ExternalRecord
    payload: ExternalRecordPayload
    # For DUPLICATE: the observation registered earlier in this run.
    observation: ExternalRecordObservation
    # Whether this observation is now the record's current observation.
    is_current: bool
    # Whether the payload content was stored by this registration.
    payload_created: bool


_OUTCOME_COUNTER = {
    RecordOutcome.CREATED: "records_created",
    RecordOutcome.UPDATED: "records_updated",
    RecordOutcome.UNCHANGED: "records_unchanged",
}


class ExternalRecordService:
    def __init__(self, db: Session, registry: AdapterRegistry | None = None):
        self.db = db
        self.registry = registry if registry is not None else adapter_registry

    def get_or_create_record(
        self,
        external_data_source_id: int,
        entity_type: str,
        external_id: str,
        seen_at: datetime,
        subject_external_id: str | None = None,
    ) -> tuple[ExternalRecord, bool]:
        """Return the record for this identity, creating it when needed.

        Idempotent: the identity (source, entity type, external id) is
        unique; a concurrent insert is resolved inside a savepoint. The
        subject id is set once: filling in a missing one is allowed, a
        different one is a validation error.
        """
        record = self._find_record(
            external_data_source_id, entity_type, external_id
        )
        if record is not None:
            self._reconcile_subject(record, subject_external_id)
            return record, False

        record = ExternalRecord(
            external_data_source_id=external_data_source_id,
            entity_type=entity_type,
            external_id=external_id,
            subject_external_id=subject_external_id,
            first_seen_at=seen_at,
            last_seen_at=seen_at,
        )
        try:
            with self.db.begin_nested():
                self.db.add(record)
                self.db.flush()
        except IntegrityError as exc:
            existing = self._find_record(
                external_data_source_id, entity_type, external_id
            )
            if existing is None:
                raise ServiceConflictError(
                    "External record conflicts with database constraints"
                ) from exc
            self._reconcile_subject(existing, subject_external_id)
            return existing, False

        return record, True

    def register_payload(
        self,
        import_run_id: int,
        data: PayloadRegistration,
        now: datetime | None = None,
        fingerprint_version: int | None = None,
    ) -> PayloadRegistrationResult:
        """Register one received payload as an observation in a run.

        The content is stored once per (record, hash); every successful
        observation is kept. The retrieval time is ``now`` (the service
        clock), never supplied by the adapter. It is a provenance time
        and is not compared with the run's ``started_at``, which comes
        from the database clock (D27, decision 96); the run's heartbeat
        is moved forward to the database clock.

        Opt-in equivalence: when the source's adapter declares
        fingerprints, content whose fingerprint (``fingerprint_version``,
        default the adapter's current version) equals that of the
        record's *current* payload reuses that payload instead of storing
        an equivalent copy. Stored payloads are never changed, and
        ``payload_hash`` always matches the stored content. Only the
        current payload is compared.
        """
        retrieved_at = _resolve_now(now)
        # Serialises all registrations (and status changes) of this run.
        run = _lock_import_run(self.db, import_run_id)
        if run.status != "running":
            raise ServiceConflictError(
                f"Import run {run.id} is not running "
                f"(status '{run.status}')"
            )
        # D27 (decision 96): no comparison of retrieved_at (caller's
        # clock) with started_at (database clock).
        heartbeat = _db_now(self.db)
        self._assert_entity_type_allowed(run.data_source.key, data.entity_type)
        fingerprint = self._fingerprint_function(
            run.data_source.key, fingerprint_version
        )

        canonical = canonical_payload_json(data.payload)
        payload_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        # Store exactly what was hashed.
        normalized_payload = json.loads(canonical)

        record, record_created = self.get_or_create_record(
            run.external_data_source_id,
            data.entity_type,
            data.external_id,
            retrieved_at,
            data.subject_external_id,
        )
        # The current observation before this registration (existing
        # ordering); also the only candidate for fingerprint equivalence.
        previous = (
            None if record_created else self.get_current_observation(record.id)
        )
        payload, payload_created = self._get_or_create_payload(
            record,
            payload_hash,
            normalized_payload,
            equivalent=self._equivalent_current_payload(
                fingerprint, data.entity_type, previous, normalized_payload
            ),
        )

        if not payload_created:
            existing = self.db.scalar(
                select(ExternalRecordObservation)
                .where(
                    ExternalRecordObservation.external_record_id == record.id,
                    ExternalRecordObservation.import_run_id == run.id,
                    ExternalRecordObservation.external_record_payload_id
                    == payload.id,
                )
                .options(joinedload(ExternalRecordObservation.import_run))
            )
            if existing is not None:
                _touch(run, heartbeat)
                _flush(self.db, "Import run")
                current = self.get_current_observation(record.id)
                return PayloadRegistrationResult(
                    RecordOutcome.DUPLICATE,
                    record,
                    payload,
                    existing,
                    current is not None and current.id == existing.id,
                    False,
                )

        observation = ExternalRecordObservation(
            external_data_source_id=run.external_data_source_id,
            external_record_id=record.id,
            external_record_payload_id=payload.id,
            import_run_id=run.id,
            retrieved_at=retrieved_at,
            source_effective_at=data.source_effective_at,
            source_updated_at=data.source_updated_at,
        )
        self.db.add(observation)
        _flush(self.db, "External record observation")

        if previous is None:
            outcome = RecordOutcome.CREATED
            is_current = True
        else:
            is_current = _current_key(
                observation, run.trigger_type
            ) > _current_key(previous, previous.import_run.trigger_type)
            if is_current and payload.id != previous.external_record_payload_id:
                outcome = RecordOutcome.UPDATED
            else:
                outcome = RecordOutcome.UNCHANGED

        if retrieved_at < record.first_seen_at:
            record.first_seen_at = retrieved_at
        if retrieved_at > record.last_seen_at:
            record.last_seen_at = retrieved_at

        run.records_received += 1
        counter = _OUTCOME_COUNTER[outcome]
        setattr(run, counter, getattr(run, counter) + 1)
        _touch(run, heartbeat)

        _flush(self.db, "External record observation")
        return PayloadRegistrationResult(
            outcome, record, payload, observation, is_current, payload_created
        )

    # --- Queries -----------------------------------------------------------

    def get_current_observation(
        self,
        external_record_id: int,
    ) -> ExternalRecordObservation | None:
        """The record's current observation (CURRENT_OBSERVATION_ORDER),
        with its payload and run loaded."""
        return self.db.scalar(
            select(ExternalRecordObservation)
            .join(
                ImportRun,
                ImportRun.id == ExternalRecordObservation.import_run_id,
            )
            .where(
                ExternalRecordObservation.external_record_id
                == external_record_id
            )
            .order_by(*CURRENT_OBSERVATION_ORDER)
            .limit(1)
            .options(
                joinedload(ExternalRecordObservation.payload),
                joinedload(ExternalRecordObservation.import_run),
            )
        )

    def list_observations(
        self,
        external_record_id: int,
    ) -> list[ExternalRecordObservation]:
        """All observations of a record in retrieval order."""
        return list(
            self.db.scalars(
                select(ExternalRecordObservation)
                .where(
                    ExternalRecordObservation.external_record_id
                    == external_record_id
                )
                .order_by(
                    ExternalRecordObservation.retrieved_at,
                    ExternalRecordObservation.id,
                )
                .options(joinedload(ExternalRecordObservation.payload))
            )
        )

    def list_payloads(
        self,
        external_record_id: int,
    ) -> list[ExternalRecordPayload]:
        """The distinct contents of a record, in storage order."""
        return list(
            self.db.scalars(
                select(ExternalRecordPayload)
                .where(
                    ExternalRecordPayload.external_record_id
                    == external_record_id
                )
                .order_by(ExternalRecordPayload.id)
            )
        )

    def list_subject_observations(
        self,
        external_data_source_id: int,
        entity_type: str,
        subject_external_id: str,
        limit: int | None = None,
    ) -> list[ExternalRecordObservation]:
        """The current observation of every record about one subject,
        newest data first.

        For Space-Track GP: all element sets (one record per GP_ID) of
        one NORAD_CAT_ID, ordered by EPOCH (``source_effective_at``),
        then CREATION_DATE (``source_updated_at``); element sets without
        those times come last.
        """
        ranked = (
            select(
                ExternalRecordObservation.id.label("observation_id"),
                func.row_number()
                .over(
                    partition_by=ExternalRecordObservation.external_record_id,
                    order_by=CURRENT_OBSERVATION_ORDER,
                )
                .label("rank"),
            )
            .join(
                ImportRun,
                ImportRun.id == ExternalRecordObservation.import_run_id,
            )
            .join(
                ExternalRecord,
                ExternalRecord.id == ExternalRecordObservation.external_record_id,
            )
            .where(
                ExternalRecord.external_data_source_id
                == external_data_source_id,
                ExternalRecord.entity_type == entity_type,
                ExternalRecord.subject_external_id == subject_external_id,
            )
            .subquery()
        )
        statement = (
            select(ExternalRecordObservation)
            .join(ranked, ranked.c.observation_id == ExternalRecordObservation.id)
            .where(ranked.c.rank == 1)
            .order_by(
                ExternalRecordObservation.source_effective_at.desc().nulls_last(),
                ExternalRecordObservation.source_updated_at.desc().nulls_last(),
                ExternalRecordObservation.retrieved_at.desc(),
                ExternalRecordObservation.external_record_id.desc(),
            )
            .options(
                joinedload(ExternalRecordObservation.external_record),
                joinedload(ExternalRecordObservation.payload),
            )
        )
        if limit is not None:
            statement = statement.limit(limit)
        return list(self.db.scalars(statement))

    # --- helpers -----------------------------------------------------------

    def _assert_entity_type_allowed(self, source_key: str, entity_type: str) -> None:
        spec = self.registry.get(source_key)
        if spec is not None and entity_type not in spec.entity_types:
            raise ServiceValidationError(
                f"Entity type '{entity_type}' is not declared by the "
                f"'{source_key}' adapter"
            )

    @staticmethod
    def _reconcile_subject(
        record: ExternalRecord,
        subject_external_id: str | None,
    ) -> None:
        if subject_external_id is None:
            return
        if record.subject_external_id is None:
            record.subject_external_id = subject_external_id
        elif record.subject_external_id != subject_external_id:
            raise SubjectConflictError(
                f"External record {record.id} belongs to subject "
                f"'{record.subject_external_id}', not "
                f"'{subject_external_id}'"
            )

    def _fingerprint_function(
        self,
        source_key: str,
        version: int | None,
    ) -> Callable[[str, dict[str, Any]], str] | None:
        spec = self.registry.get(source_key)
        if spec is None:
            if version is not None:
                raise ServiceValidationError(
                    f"Data source '{source_key}' has no adapter with "
                    "fingerprint versions"
                )
            return None
        try:
            return spec.fingerprint_for(version)
        except ValueError as exc:
            raise ServiceValidationError(str(exc)) from None

    @staticmethod
    def _equivalent_current_payload(
        fingerprint: Callable[[str, dict[str, Any]], str] | None,
        entity_type: str,
        previous: ExternalRecordObservation | None,
        payload: dict[str, Any],
    ) -> Callable[[], ExternalRecordPayload | None]:
        """A lazy check (only evaluated when no payload with the exact
        hash exists): the current payload when its fingerprint equals the
        new content's, else None."""
        def check() -> ExternalRecordPayload | None:
            if fingerprint is None or previous is None:
                return None
            current = previous.payload
            if fingerprint(entity_type, current.payload) == fingerprint(
                entity_type, payload
            ):
                return current
            return None
        return check

    def _get_or_create_payload(
        self,
        record: ExternalRecord,
        payload_hash: str,
        payload: dict[str, Any],
        equivalent: Callable[[], ExternalRecordPayload | None] | None = None,
    ) -> tuple[ExternalRecordPayload, bool]:
        existing = self._find_payload(record.id, payload_hash)
        if existing is not None:
            return existing, False
        if equivalent is not None:
            current = equivalent()
            if current is not None:
                return current, False

        content = ExternalRecordPayload(
            external_data_source_id=record.external_data_source_id,
            external_record_id=record.id,
            payload=payload,
            payload_hash=payload_hash,
        )
        try:
            with self.db.begin_nested():
                self.db.add(content)
                self.db.flush()
        except IntegrityError as exc:
            existing = self._find_payload(record.id, payload_hash)
            if existing is None:
                raise ServiceConflictError(
                    "External record payload conflicts with database "
                    "constraints"
                ) from exc
            return existing, False
        return content, True

    def _find_payload(
        self,
        external_record_id: int,
        payload_hash: str,
    ) -> ExternalRecordPayload | None:
        return self.db.scalar(
            select(ExternalRecordPayload).where(
                ExternalRecordPayload.external_record_id == external_record_id,
                ExternalRecordPayload.payload_hash == payload_hash,
            )
        )

    def _find_record(
        self,
        external_data_source_id: int,
        entity_type: str,
        external_id: str,
    ) -> ExternalRecord | None:
        return self.db.scalar(
            select(ExternalRecord).where(
                ExternalRecord.external_data_source_id
                == external_data_source_id,
                ExternalRecord.entity_type == entity_type,
                ExternalRecord.external_id == external_id,
            )
        )


__all__ = [
    "CURRENT_OBSERVATION_ORDER",
    "ExternalDataSourceService",
    "ExternalRecordService",
    "ImportRunService",
    "PayloadRegistrationResult",
    "RecordOutcome",
    "canonical_payload_json",
    "compute_payload_hash",
    "redact_sensitive_text",
]
