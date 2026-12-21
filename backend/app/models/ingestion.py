"""Ingestion foundation (phase 3.4.2).

Raw data received from external API providers, kept strictly apart from
the verified domain model (satellites, constellations, memberships):

* ``ExternalDataSource``: an external provider/integration, identified
  by a stable technical ``key``. Not the same as ``Source``, which stays
  the provenance reference of existing domain records.
* ``ImportRun``: one execution (attempt) of an import against one data
  source. A retry is a new run that points to the failed run it retries.
* ``ExternalRecord``: the stable identity of one external object
  (source + entity type + external id). It has no foreign key to
  ``Satellite`` or ``Constellation``: an external object can be stored
  before the system knows what it corresponds to.
* ``ExternalRecordPayload``: one distinct payload content of a record,
  stored once per (record, payload hash). The hash identifies content,
  never time.
* ``ExternalRecordObservation``: one sighting of a payload during an
  import run, with our retrieval time and the source's own times.

Time fields of an observation:

* ``retrieved_at``: when this application fetched the data. Set by the
  service, never by an adapter.
* ``source_effective_at``: the moment the data is *about* (e.g. the
  ``EPOCH`` of a GP element set). Nullable.
* ``source_updated_at``: when the source created or last updated the
  data (e.g. GP ``CREATION_DATE``, LL2 ``last_updated``). Nullable.

The current observation of a record is the first in this order (see
``CURRENT_OBSERVATION_ORDER`` in the service):

1. ``source_updated_at`` descending, missing values last;
2. observations from non-historical runs before historical ones;
3. ``retrieved_at`` descending;
4. ``id`` descending.

So data the source marks as older never replaces newer data, and when
the source gives no time a historical import never replaces data from a
regular import.

Nothing here is ever deleted through the ORM: every foreign key is
``ON DELETE RESTRICT`` and every one-to-many relationship uses
``passive_deletes="all"`` and ``lazy="raise"`` (collections can be large;
query them explicitly). Payloads and observations are immutable (ORM
events and PostgreSQL triggers, TRUNCATE included). Finished import runs
are immutable and status transitions are enforced by a trigger too.
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    DDL,
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# JSONB in PostgreSQL. The generic JSON variant only exists so that the
# SQLite test database (tests/conftest.py) can still create every table.
JSONB_TYPE = JSON().with_variant(JSONB(), "postgresql")


# Fixed system vocabularies, mirrored by CHECK constraints (widening one
# requires a migration, as with ``ck_users_role``). Entity types are not
# fixed here: see app/ingestion/registry.py.
IMPORT_RUN_STATUSES = (
    "pending",
    "running",
    "completed",
    "completed_with_warnings",
    "failed",
)
IMPORT_RUN_TERMINAL_STATUSES = (
    "completed",
    "completed_with_warnings",
    "failed",
)
IMPORT_RUN_STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"running", "failed"}),
    "running": frozenset({
        "completed",
        "completed_with_warnings",
        "failed",
    }),
    "completed": frozenset(),
    "completed_with_warnings": frozenset(),
    "failed": frozenset(),
}
IMPORT_RUN_TRIGGER_TYPES = (
    "manual",
    "historical",
    "scheduled",
)
IMPORT_RUN_ERROR_CATEGORIES = (
    "configuration",
    "authentication",
    "network",
    "rate_limit",
    "source_error",
    "parse_error",
    "validation_error",
    "database_error",
    "interrupted",
    "internal_error",
)

ENTITY_TYPE_MAX_LENGTH = 50
PAYLOAD_HASH_LENGTH = 64  # SHA-256, lowercase hex


def _in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


_COUNTS_SUM = (
    "records_created + records_updated + records_unchanged "
    "+ records_failed"
)


class ExternalDataSource(Base):
    __tablename__ = "external_data_sources"

    __table_args__ = (
        UniqueConstraint("key", name="uq_external_data_sources_key"),
        CheckConstraint(
            "key = lower(trim(key)) AND key <> '' AND key NOT LIKE '% %'",
            name="ck_external_data_sources_key_normalized",
        ),
        CheckConstraint(
            "name = trim(name) AND trim(name) <> ''",
            name="ck_external_data_sources_name_not_blank_and_trimmed",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Stable technical identifier (e.g. "spacetrack"), independent of
    # the display name.
    key: Mapped[str] = mapped_column(String(100), nullable=False)

    name: Mapped[str] = mapped_column(String(150), nullable=False)

    base_url: Mapped[str | None] = mapped_column(String(1000))

    description: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    # Typed, non-sensitive configuration validated by the adapter's
    # configuration model; never credentials.
    configuration: Mapped[dict[str, Any] | None] = mapped_column(JSONB_TYPE)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
    )

    import_runs: Mapped[list["ImportRun"]] = relationship(
        back_populates="data_source",
        passive_deletes="all",
        lazy="raise",
    )

    external_records: Mapped[list["ExternalRecord"]] = relationship(
        back_populates="data_source",
        passive_deletes="all",
        lazy="raise",
    )


class ImportRun(Base):
    __tablename__ = "import_runs"

    __table_args__ = (
        # Target of the composite foreign keys that keep observations
        # and retries within one data source.
        UniqueConstraint(
            "id",
            "external_data_source_id",
            name="uq_import_runs_id_external_data_source_id",
        ),
        # One logical run (run_key) has numbered attempts per data
        # source. NULL run keys are distinct.
        UniqueConstraint(
            "external_data_source_id",
            "run_key",
            "attempt",
            name="uq_import_runs_source_run_key_attempt",
        ),
        # A run is retried at most once; retries form a chain.
        UniqueConstraint(
            "retry_of_import_run_id",
            name="uq_import_runs_retry_of_import_run_id",
        ),
        ForeignKeyConstraint(
            ["retry_of_import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_import_runs_retry_of_same_source",
        ),
        CheckConstraint(
            _in_list("status", IMPORT_RUN_STATUSES),
            name="ck_import_runs_status",
        ),
        CheckConstraint(
            _in_list("trigger_type", IMPORT_RUN_TRIGGER_TYPES),
            name="ck_import_runs_trigger_type",
        ),
        CheckConstraint(
            "error_category IS NULL OR "
            + _in_list("error_category", IMPORT_RUN_ERROR_CATEGORIES),
            name="ck_import_runs_error_category",
        ),
        CheckConstraint(
            "run_key IS NULL OR (run_key = trim(run_key) AND run_key <> '')",
            name="ck_import_runs_run_key_not_blank_and_trimmed",
        ),
        CheckConstraint(
            "(retry_of_import_run_id IS NULL AND attempt = 1) OR "
            "(retry_of_import_run_id IS NOT NULL AND attempt > 1 "
            "AND retry_of_import_run_id <> id)",
            name="ck_import_runs_attempt",
        ),
        CheckConstraint(
            "records_received >= 0 AND records_created >= 0 "
            "AND records_updated >= 0 AND records_unchanged >= 0 "
            "AND records_failed >= 0",
            name="ck_import_runs_counts_non_negative",
        ),
        CheckConstraint(
            f"{_COUNTS_SUM} <= records_received",
            name="ck_import_runs_counts_within_received",
        ),
        CheckConstraint(
            "status NOT IN ('completed', 'completed_with_warnings') "
            f"OR {_COUNTS_SUM} = records_received",
            name="ck_import_runs_completed_counts_balanced",
        ),
        CheckConstraint(
            "(status = 'pending' AND started_at IS NULL "
            "AND completed_at IS NULL) "
            "OR (status = 'running' AND started_at IS NOT NULL "
            "AND completed_at IS NULL) "
            "OR (status IN ('completed', 'completed_with_warnings') "
            "AND started_at IS NOT NULL AND completed_at IS NOT NULL) "
            "OR (status = 'failed' AND completed_at IS NOT NULL)",
            name="ck_import_runs_lifecycle_timestamps",
        ),
        CheckConstraint(
            "started_at IS NULL OR completed_at IS NULL "
            "OR completed_at >= started_at",
            name="ck_import_runs_period",
        ),
        CheckConstraint(
            "heartbeat_at IS NULL OR "
            "(started_at IS NOT NULL AND heartbeat_at >= started_at)",
            name="ck_import_runs_heartbeat",
        ),
        CheckConstraint(
            "status <> 'failed' OR "
            "(error_category IS NOT NULL AND error_summary IS NOT NULL)",
            name="ck_import_runs_failed_has_error",
        ),
        CheckConstraint(
            "error_category IS NULL OR "
            "status IN ('failed', 'completed_with_warnings')",
            name="ck_import_runs_error_category_only_when_reported",
        ),
        # Stale-run detection: running runs by heartbeat.
        Index(
            "ix_import_runs_running_heartbeat",
            "heartbeat_at",
            postgresql_where=text("status = 'running'"),
            sqlite_where=text("status = 'running'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    external_data_source_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_data_sources.id",
            ondelete="RESTRICT",
            name="fk_import_runs_external_data_source_id",
        ),
        nullable=False,
    )

    # Optional caller-chosen identifier of one logical run, shared by
    # its retry attempts.
    run_key: Mapped[str | None] = mapped_column(String(200))

    # The failed run this run retries; NULL for a first attempt.
    retry_of_import_run_id: Mapped[int | None] = mapped_column(Integer)

    attempt: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    trigger_type: Mapped[str] = mapped_column(String(30), nullable=False)

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    # Last sign of life of the process executing a running run.
    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    records_received: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    records_created: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    records_updated: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    records_unchanged: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    records_failed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    error_category: Mapped[str | None] = mapped_column(String(50))

    # Human-readable and redacted; never credentials or headers.
    error_summary: Mapped[str | None] = mapped_column(Text)

    # Non-sensitive import parameters only.
    parameters: Mapped[dict[str, Any] | None] = mapped_column(JSONB_TYPE)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    data_source: Mapped["ExternalDataSource"] = relationship(
        back_populates="import_runs"
    )

    retry_of: Mapped["ImportRun | None"] = relationship(
        primaryjoin=(
            "foreign(ImportRun.retry_of_import_run_id) == remote(ImportRun.id)"
        ),
    )

    observations: Mapped[list["ExternalRecordObservation"]] = relationship(
        back_populates="import_run",
        primaryjoin=(
            "ImportRun.id == "
            "foreign(ExternalRecordObservation.import_run_id)"
        ),
        passive_deletes="all",
        lazy="raise",
    )


class ExternalRecord(Base):
    __tablename__ = "external_records"

    __table_args__ = (
        UniqueConstraint(
            "external_data_source_id",
            "entity_type",
            "external_id",
            name="uq_external_records_source_entity_type_external_id",
        ),
        # Target of the composite foreign keys on payloads/observations.
        UniqueConstraint(
            "id",
            "external_data_source_id",
            name="uq_external_records_id_external_data_source_id",
        ),
        CheckConstraint(
            "entity_type = lower(trim(entity_type)) AND entity_type <> '' "
            "AND entity_type NOT LIKE '% %' "
            f"AND length(entity_type) <= {ENTITY_TYPE_MAX_LENGTH}",
            name="ck_external_records_entity_type_format",
        ),
        CheckConstraint(
            "external_id = trim(external_id) AND external_id <> ''",
            name="ck_external_records_external_id_not_blank_and_trimmed",
        ),
        CheckConstraint(
            "subject_external_id IS NULL OR "
            "(subject_external_id = trim(subject_external_id) "
            "AND subject_external_id <> '')",
            name="ck_external_records_subject_external_id_not_blank",
        ),
        CheckConstraint(
            "last_seen_at >= first_seen_at",
            name="ck_external_records_seen_period",
        ),
        Index(
            "ix_external_records_subject",
            "external_data_source_id",
            "entity_type",
            "subject_external_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    external_data_source_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_data_sources.id",
            ondelete="RESTRICT",
            name="fk_external_records_external_data_source_id",
        ),
        nullable=False,
    )

    # The provider's own resource type (format-checked; the allowed
    # values are declared per adapter).
    entity_type: Mapped[str] = mapped_column(
        String(ENTITY_TYPE_MAX_LENGTH), nullable=False
    )

    # The provider's identifier of this record, as text (GP_ID, LL2
    # UUID, ...).
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)

    # Optional identifier, in the same source, of the subject this
    # record describes. Groups records about one external object: e.g.
    # every GP element set (external_id = GP_ID) of one object carries
    # subject_external_id = NORAD_CAT_ID. Set once; never a link to an
    # internal Satellite.
    subject_external_id: Mapped[str | None] = mapped_column(String(200))

    # Our own retrieval times (min/max of the observations).
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
    )

    data_source: Mapped["ExternalDataSource"] = relationship(
        back_populates="external_records"
    )

    payloads: Mapped[list["ExternalRecordPayload"]] = relationship(
        back_populates="external_record",
        primaryjoin=(
            "ExternalRecord.id == "
            "foreign(ExternalRecordPayload.external_record_id)"
        ),
        passive_deletes="all",
        lazy="raise",
    )

    observations: Mapped[list["ExternalRecordObservation"]] = relationship(
        back_populates="external_record",
        primaryjoin=(
            "ExternalRecord.id == "
            "foreign(ExternalRecordObservation.external_record_id)"
        ),
        passive_deletes="all",
        lazy="raise",
    )


class ExternalRecordPayload(Base):
    """One distinct payload content of a record, stored once."""

    __tablename__ = "external_record_payloads"

    __table_args__ = (
        ForeignKeyConstraint(
            ["external_record_id", "external_data_source_id"],
            [
                "external_records.id",
                "external_records.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_record_payloads_record_source",
        ),
        # Content is stored once per record. Its leading column also
        # serves lookups by record.
        UniqueConstraint(
            "external_record_id",
            "payload_hash",
            name="uq_external_record_payloads_record_hash",
        ),
        # Target of the composite foreign key on observations.
        UniqueConstraint(
            "id",
            "external_record_id",
            name="uq_external_record_payloads_id_record",
        ),
        CheckConstraint(
            f"length(payload_hash) = {PAYLOAD_HASH_LENGTH} "
            "AND payload_hash = lower(payload_hash)",
            name="ck_external_record_payloads_payload_hash",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    external_data_source_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_data_sources.id",
            ondelete="RESTRICT",
            name="fk_external_record_payloads_external_data_source_id",
        ),
        nullable=False,
    )

    external_record_id: Mapped[int] = mapped_column(Integer, nullable=False)

    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB_TYPE, nullable=False
    )

    # SHA-256 of the canonical JSON form (see compute_payload_hash).
    payload_hash: Mapped[str] = mapped_column(
        String(PAYLOAD_HASH_LENGTH), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    external_record: Mapped["ExternalRecord"] = relationship(
        back_populates="payloads",
        primaryjoin=(
            "ExternalRecord.id == "
            "foreign(ExternalRecordPayload.external_record_id)"
        ),
    )

    observations: Mapped[list["ExternalRecordObservation"]] = relationship(
        back_populates="payload",
        primaryjoin=(
            "ExternalRecordPayload.id == "
            "foreign(ExternalRecordObservation.external_record_payload_id)"
        ),
        passive_deletes="all",
        lazy="raise",
    )


class ExternalRecordObservation(Base):
    """One sighting of a payload during an import run."""

    __tablename__ = "external_record_observations"

    __table_args__ = (
        # Record, run and payload of an observation always belong
        # together: same data source, and the payload of this record.
        ForeignKeyConstraint(
            ["external_record_id", "external_data_source_id"],
            [
                "external_records.id",
                "external_records.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_record_observations_record_source",
        ),
        ForeignKeyConstraint(
            ["import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_external_record_observations_import_run_source",
        ),
        ForeignKeyConstraint(
            ["external_record_payload_id", "external_record_id"],
            [
                "external_record_payloads.id",
                "external_record_payloads.external_record_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_record_observations_payload_record",
        ),
        # The same content of a record is observed at most once per run.
        UniqueConstraint(
            "external_record_id",
            "import_run_id",
            "external_record_payload_id",
            name="uq_external_record_observations_record_run_payload",
        ),
        Index(
            "ix_external_record_observations_import_run_id",
            "import_run_id",
        ),
        Index(
            "ix_external_record_observations_payload_id",
            "external_record_payload_id",
        ),
        # Current-observation lookup per record (ordering steps 1, 3, 4;
        # step 2 needs the run and is resolved after this index scan).
        # PostgreSQL only: SQLite (used by tests/conftest.py) does not
        # support NULLS LAST in an index.
        Index(
            "ix_external_record_observations_current",
            "external_record_id",
            text("source_updated_at DESC NULLS LAST"),
            text("retrieved_at DESC"),
            text("id DESC"),
        ).ddl_if(dialect="postgresql"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    external_data_source_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_data_sources.id",
            ondelete="RESTRICT",
            name="fk_external_record_observations_external_data_source_id",
        ),
        nullable=False,
    )

    external_record_id: Mapped[int] = mapped_column(Integer, nullable=False)

    external_record_payload_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    import_run_id: Mapped[int] = mapped_column(Integer, nullable=False)

    # When this application fetched the data (set by the service).
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # The moment the data is about (e.g. GP EPOCH). Unknown -> NULL.
    source_effective_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    # When the source created/updated the data (GP CREATION_DATE, LL2
    # last_updated). Unknown -> NULL.
    source_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    external_record: Mapped["ExternalRecord"] = relationship(
        back_populates="observations",
        primaryjoin=(
            "ExternalRecord.id == "
            "foreign(ExternalRecordObservation.external_record_id)"
        ),
    )

    payload: Mapped["ExternalRecordPayload"] = relationship(
        back_populates="observations",
        primaryjoin=(
            "ExternalRecordPayload.id == "
            "foreign(ExternalRecordObservation.external_record_payload_id)"
        ),
    )

    import_run: Mapped["ImportRun"] = relationship(
        back_populates="observations",
        primaryjoin=(
            "ImportRun.id == "
            "foreign(ExternalRecordObservation.import_run_id)"
        ),
    )


# --- Immutability ------------------------------------------------------------


class ImmutableIngestionDataError(RuntimeError):
    """Raised when code tries to change or delete stored raw data."""


def _prevent_update(mapper, connection, target) -> None:
    raise ImmutableIngestionDataError(
        f"{type(target).__name__} rows are immutable"
    )


def _prevent_delete(mapper, connection, target) -> None:
    raise ImmutableIngestionDataError(
        f"{type(target).__name__} rows cannot be deleted"
    )


for _immutable_model in (ExternalRecordPayload, ExternalRecordObservation):
    event.listen(_immutable_model, "before_update", _prevent_update)
    event.listen(_immutable_model, "before_delete", _prevent_delete)


# PostgreSQL triggers. The migration creates the same functions and
# triggers (frozen copies of this SQL); these DDL events make
# ``Base.metadata.create_all`` (used by the PostgreSQL tests) do so too.

PREVENT_MODIFICATION_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION ingestion_prevent_modification()
RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are immutable (% blocked)', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'restrict_violation';
END;
$$
"""

IMPORT_RUN_GUARD_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION import_runs_guard_update()
RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status IN ('completed', 'completed_with_warnings', 'failed') THEN
        RAISE EXCEPTION 'import run % is finished and cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.id <> OLD.id
        OR NEW.external_data_source_id <> OLD.external_data_source_id
        OR NEW.trigger_type <> OLD.trigger_type
        OR NEW.attempt <> OLD.attempt
        OR NEW.retry_of_import_run_id IS DISTINCT FROM OLD.retry_of_import_run_id
        OR NEW.run_key IS DISTINCT FROM OLD.run_key
        OR NEW.parameters IS DISTINCT FROM OLD.parameters
        OR NEW.created_at <> OLD.created_at THEN
        RAISE EXCEPTION 'identity of import run % cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.status <> OLD.status AND NOT (
        (OLD.status = 'pending' AND NEW.status IN ('running', 'failed'))
        OR (OLD.status = 'running'
            AND NEW.status IN ('completed', 'completed_with_warnings', 'failed'))
    ) THEN
        RAISE EXCEPTION 'import run % cannot change from % to %',
            OLD.id, OLD.status, NEW.status
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.started_at IS NOT NULL
        AND NEW.started_at IS DISTINCT FROM OLD.started_at THEN
        RAISE EXCEPTION 'started_at of import run % cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.records_received < OLD.records_received
        OR NEW.records_created < OLD.records_created
        OR NEW.records_updated < OLD.records_updated
        OR NEW.records_unchanged < OLD.records_unchanged
        OR NEW.records_failed < OLD.records_failed THEN
        RAISE EXCEPTION 'counts of import run % cannot decrease', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.heartbeat_at IS NOT NULL AND (NEW.heartbeat_at IS NULL
        OR NEW.heartbeat_at < OLD.heartbeat_at) THEN
        RAISE EXCEPTION 'heartbeat of import run % cannot go back', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$
"""


def immutable_table_trigger_sql(table: str) -> tuple[str, str]:
    return (
        f"CREATE TRIGGER trg_{table}_immutable "
        f"BEFORE UPDATE OR DELETE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification()",
        f"CREATE TRIGGER trg_{table}_no_truncate "
        f"BEFORE TRUNCATE ON {table} "
        "FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification()",
    )


IMPORT_RUN_GUARD_TRIGGER_SQL = (
    "CREATE TRIGGER trg_import_runs_guard_update "
    "BEFORE UPDATE ON import_runs "
    "FOR EACH ROW EXECUTE FUNCTION import_runs_guard_update()"
)

DROP_FUNCTIONS_SQL = (
    "DROP FUNCTION IF EXISTS ingestion_prevent_modification() CASCADE",
    "DROP FUNCTION IF EXISTS import_runs_guard_update() CASCADE",
)


def _ddl(sql: str) -> DDL:
    # DDL statements are %-formatted by SQLAlchemy: escape the literal
    # "%" placeholders of RAISE EXCEPTION.
    return DDL(sql.replace("%", "%%")).execute_if(dialect="postgresql")


event.listen(
    ImportRun.__table__, "after_create", _ddl(IMPORT_RUN_GUARD_FUNCTION_SQL)
)
event.listen(
    ImportRun.__table__, "after_create", _ddl(IMPORT_RUN_GUARD_TRIGGER_SQL)
)
for _immutable_model in (ExternalRecordPayload, ExternalRecordObservation):
    _table = _immutable_model.__table__
    event.listen(_table, "after_create", _ddl(PREVENT_MODIFICATION_FUNCTION_SQL))
    for _statement in immutable_table_trigger_sql(_table.name):
        event.listen(_table, "after_create", _ddl(_statement))
for _statement in DROP_FUNCTIONS_SQL:
    event.listen(Base.metadata, "after_drop", _ddl(_statement))
