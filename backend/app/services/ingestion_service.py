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
``find_stale_import_runs`` / ``fail_stale_import_runs`` find such runs
and mark them failed (category ``interrupted``); an operator can then
start a retry.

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
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.ingestion.redaction import (
    get_ingestion_logger,
    redact_sensitive_text,
)
from app.ingestion.registry import (
    AdapterRegistry,
    SourceAdapterSpec,
    adapter_registry,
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
    """Lock the run row (``SELECT ... FOR UPDATE``) and return it with
    the values of the locked row.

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
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if run is None:
        raise ServiceNotFoundError("Import run not found")
    return run


def _touch(run: ImportRun, now: datetime) -> None:
    """Record a sign of life; heartbeats never go back."""
    if run.heartbeat_at is None or now > run.heartbeat_at:
        run.heartbeat_at = now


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
    ) -> ExternalDataSource:
        existing = self.db.scalar(
            select(ExternalDataSource.id).where(
                ExternalDataSource.key == data.key
            )
        )
        if existing is not None:
            raise ServiceConflictError(
                "An external data source with this key already exists"
            )

        values = data.model_dump()
        values["configuration"] = self._validate_configuration(
            data.key, data.configuration
        )
        source = ExternalDataSource(**values)
        self.db.add(source)
        _flush(self.db, "External data source")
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
        current = _resolve_now(now)
        run = self._lock(import_run_id)
        self._assert_transition(run, "running")
        # The source may have been deactivated after registration.
        _assert_active(run.data_source)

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
        ``duplicate`` and not counted again."""
        current = _resolve_now(now)
        run = self._lock(import_run_id)
        self._assert_running(run)
        _touch(run, current)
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
        current = _resolve_now(now)
        run = self._lock(import_run_id)
        self._assert_running(run)
        _touch(run, current)
        _flush(self.db, "Import run")
        return run

    def register_failed_record(
        self,
        import_run_id: int,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> ImportRun:
        """Count one received record that could not be processed."""
        current = _resolve_now(now)
        run = self._lock(import_run_id)
        self._assert_running(run)
        run.records_received += 1
        run.records_failed += 1
        _touch(run, current)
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
        data = data or ImportRunCompletion()
        current = _resolve_now(now)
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
        transaction after rolling back the failed work.
        """
        current = _resolve_now(now)
        run = self._lock(import_run_id)
        self._mark_failed(
            run, data.error_category, data.error_summary, current
        )
        return run

    def find_stale_import_runs(
        self,
        stale_after: timedelta,
        now: datetime | None = None,
    ) -> list[ImportRun]:
        """Running runs without a heartbeat for longer than
        ``stale_after``. Read-only."""
        cutoff = self._stale_cutoff(stale_after, now)
        return list(
            self.db.scalars(
                select(ImportRun)
                .where(
                    ImportRun.status == "running",
                    func.coalesce(ImportRun.heartbeat_at, ImportRun.started_at)
                    < cutoff,
                )
                .order_by(ImportRun.id)
            )
        )

    def fail_stale_import_runs(
        self,
        stale_after: timedelta,
        now: datetime | None = None,
    ) -> list[ImportRun]:
        """Mark stale running runs as failed (category ``interrupted``).

        Runs whose row is locked by a live process are skipped, and
        staleness is re-checked after locking, so a run that sent a
        heartbeat in the meantime is left alone.
        """
        current = _resolve_now(now)
        cutoff = self._stale_cutoff(stale_after, current)
        candidates = self.db.scalars(
            select(ImportRun)
            .where(
                ImportRun.status == "running",
                func.coalesce(ImportRun.heartbeat_at, ImportRun.started_at)
                < cutoff,
            )
            .order_by(ImportRun.id)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        ).all()

        failed: list[ImportRun] = []
        for run in candidates:
            last_sign = run.heartbeat_at or run.started_at
            if run.status != "running" or last_sign >= cutoff:
                continue
            self._mark_failed(
                run,
                "interrupted",
                f"No heartbeat since {last_sign.isoformat()} "
                f"(stale after {int(stale_after.total_seconds())} s); "
                "the process was presumably interrupted",
                current,
            )
            failed.append(run)
        return failed

    # --- helpers -----------------------------------------------------------

    def _mark_failed(
        self,
        run: ImportRun,
        category: str,
        summary: str,
        now: datetime,
    ) -> None:
        self._assert_transition(run, "failed")
        self._assert_not_before_start(run, now)

        run.status = "failed"
        run.completed_at = now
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

    @staticmethod
    def _stale_cutoff(stale_after: timedelta, now: datetime | None) -> datetime:
        if stale_after <= timedelta(0):
            raise ServiceValidationError("stale_after must be positive")
        return _resolve_now(now) - stale_after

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
        clock), never supplied by the adapter.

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
        if retrieved_at < run.started_at:
            raise ServiceValidationError(
                "retrieved_at cannot be earlier than the start of the run"
            )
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
                _touch(run, retrieved_at)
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
        _touch(run, retrieved_at)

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
