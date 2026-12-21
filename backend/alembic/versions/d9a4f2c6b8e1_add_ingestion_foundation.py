"""add ingestion foundation

Adds the ingestion foundation (phase 3.4.2):

* external_data_sources: external API providers/integrations;
* import_runs: import executions, with retry attempts and heartbeats;
* external_records: stable identities of external objects;
* external_record_payloads: each distinct payload content once;
* external_record_observations: each sighting of a payload in a run;

plus triggers that make payloads and observations immutable (UPDATE,
DELETE and TRUNCATE) and that guard import run status transitions.

Safe for existing data: only new tables, constraints, indexes, trigger
functions and triggers are added. The existing ``sources`` table and
every foreign key that references it are not touched; no existing table
is altered.

Downgrade refuses to run while any of the new tables contains rows, so
it can never silently delete imported history. Removing ingestion data
is a deliberate manual action (the immutability triggers must be
dropped explicitly first).

Revision ID: d9a4f2c6b8e1
Revises: c8d2e4f6a1b3
Create Date: 2026-12-21 19:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d9a4f2c6b8e1"
down_revision: Union[str, Sequence[str], None] = "c8d2e4f6a1b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


INGESTION_TABLES = (
    "external_record_observations",
    "external_record_payloads",
    "external_records",
    "import_runs",
    "external_data_sources",
)

_COUNTS_SUM = (
    "records_created + records_updated + records_unchanged "
    "+ records_failed"
)

# Frozen copies of the SQL in app/models/ingestion.py.
_PREVENT_MODIFICATION_FUNCTION = """
CREATE OR REPLACE FUNCTION ingestion_prevent_modification()
RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are immutable (% blocked)', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'restrict_violation';
END;
$$
"""

_IMPORT_RUN_GUARD_FUNCTION = """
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


def _immutable_triggers(table: str) -> tuple[str, str]:
    return (
        f"CREATE TRIGGER trg_{table}_immutable "
        f"BEFORE UPDATE OR DELETE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification()",
        f"CREATE TRIGGER trg_{table}_no_truncate "
        f"BEFORE TRUNCATE ON {table} "
        "FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification()",
    )


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def _count(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), server_default="0", nullable=False)


def upgrade() -> None:
    op.create_table(
        "external_data_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("base_url", sa.String(length=1000), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.true(), nullable=False
        ),
        sa.Column(
            "configuration",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        _created_at(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "key = lower(trim(key)) AND key <> '' AND key NOT LIKE '% %'",
            name="ck_external_data_sources_key_normalized",
        ),
        sa.CheckConstraint(
            "name = trim(name) AND trim(name) <> ''",
            name="ck_external_data_sources_name_not_blank_and_trimmed",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_external_data_sources_key"),
    )

    op.create_table(
        "import_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("run_key", sa.String(length=200), nullable=True),
        sa.Column("retry_of_import_run_id", sa.Integer(), nullable=True),
        sa.Column(
            "attempt", sa.Integer(), server_default="1", nullable=False
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("trigger_type", sa.String(length=30), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        _count("records_received"),
        _count("records_created"),
        _count("records_updated"),
        _count("records_unchanged"),
        _count("records_failed"),
        sa.Column("error_category", sa.String(length=50), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column(
            "parameters",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        _created_at(),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', "
            "'completed_with_warnings', 'failed')",
            name="ck_import_runs_status",
        ),
        sa.CheckConstraint(
            "trigger_type IN ('manual', 'historical', 'scheduled')",
            name="ck_import_runs_trigger_type",
        ),
        sa.CheckConstraint(
            "error_category IS NULL OR error_category IN ("
            "'configuration', 'authentication', 'network', 'rate_limit', "
            "'source_error', 'parse_error', 'validation_error', "
            "'database_error', 'interrupted', 'internal_error')",
            name="ck_import_runs_error_category",
        ),
        sa.CheckConstraint(
            "run_key IS NULL OR (run_key = trim(run_key) AND run_key <> '')",
            name="ck_import_runs_run_key_not_blank_and_trimmed",
        ),
        sa.CheckConstraint(
            "(retry_of_import_run_id IS NULL AND attempt = 1) OR "
            "(retry_of_import_run_id IS NOT NULL AND attempt > 1 "
            "AND retry_of_import_run_id <> id)",
            name="ck_import_runs_attempt",
        ),
        sa.CheckConstraint(
            "records_received >= 0 AND records_created >= 0 "
            "AND records_updated >= 0 AND records_unchanged >= 0 "
            "AND records_failed >= 0",
            name="ck_import_runs_counts_non_negative",
        ),
        sa.CheckConstraint(
            f"{_COUNTS_SUM} <= records_received",
            name="ck_import_runs_counts_within_received",
        ),
        sa.CheckConstraint(
            "status NOT IN ('completed', 'completed_with_warnings') "
            f"OR {_COUNTS_SUM} = records_received",
            name="ck_import_runs_completed_counts_balanced",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND started_at IS NULL "
            "AND completed_at IS NULL) "
            "OR (status = 'running' AND started_at IS NOT NULL "
            "AND completed_at IS NULL) "
            "OR (status IN ('completed', 'completed_with_warnings') "
            "AND started_at IS NOT NULL AND completed_at IS NOT NULL) "
            "OR (status = 'failed' AND completed_at IS NOT NULL)",
            name="ck_import_runs_lifecycle_timestamps",
        ),
        sa.CheckConstraint(
            "started_at IS NULL OR completed_at IS NULL "
            "OR completed_at >= started_at",
            name="ck_import_runs_period",
        ),
        sa.CheckConstraint(
            "heartbeat_at IS NULL OR "
            "(started_at IS NOT NULL AND heartbeat_at >= started_at)",
            name="ck_import_runs_heartbeat",
        ),
        sa.CheckConstraint(
            "status <> 'failed' OR "
            "(error_category IS NOT NULL AND error_summary IS NOT NULL)",
            name="ck_import_runs_failed_has_error",
        ),
        sa.CheckConstraint(
            "error_category IS NULL OR "
            "status IN ('failed', 'completed_with_warnings')",
            name="ck_import_runs_error_category_only_when_reported",
        ),
        sa.ForeignKeyConstraint(
            ["external_data_source_id"],
            ["external_data_sources.id"],
            ondelete="RESTRICT",
            name="fk_import_runs_external_data_source_id",
        ),
        sa.ForeignKeyConstraint(
            ["retry_of_import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_import_runs_retry_of_same_source",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id",
            "external_data_source_id",
            name="uq_import_runs_id_external_data_source_id",
        ),
        # Its leading column also serves external_data_source_id lookups.
        sa.UniqueConstraint(
            "external_data_source_id",
            "run_key",
            "attempt",
            name="uq_import_runs_source_run_key_attempt",
        ),
        sa.UniqueConstraint(
            "retry_of_import_run_id",
            name="uq_import_runs_retry_of_import_run_id",
        ),
    )
    op.create_index(
        "ix_import_runs_running_heartbeat",
        "import_runs",
        ["heartbeat_at"],
        unique=False,
        postgresql_where=sa.text("status = 'running'"),
    )

    op.create_table(
        "external_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column(
            "subject_external_id", sa.String(length=200), nullable=True
        ),
        sa.Column(
            "first_seen_at", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column(
            "last_seen_at", sa.DateTime(timezone=True), nullable=False
        ),
        _created_at(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entity_type = lower(trim(entity_type)) AND entity_type <> '' "
            "AND entity_type NOT LIKE '% %' "
            "AND length(entity_type) <= 50",
            name="ck_external_records_entity_type_format",
        ),
        sa.CheckConstraint(
            "external_id = trim(external_id) AND external_id <> ''",
            name="ck_external_records_external_id_not_blank_and_trimmed",
        ),
        sa.CheckConstraint(
            "subject_external_id IS NULL OR "
            "(subject_external_id = trim(subject_external_id) "
            "AND subject_external_id <> '')",
            name="ck_external_records_subject_external_id_not_blank",
        ),
        sa.CheckConstraint(
            "last_seen_at >= first_seen_at",
            name="ck_external_records_seen_period",
        ),
        sa.ForeignKeyConstraint(
            ["external_data_source_id"],
            ["external_data_sources.id"],
            ondelete="RESTRICT",
            name="fk_external_records_external_data_source_id",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "external_data_source_id",
            "entity_type",
            "external_id",
            name="uq_external_records_source_entity_type_external_id",
        ),
        sa.UniqueConstraint(
            "id",
            "external_data_source_id",
            name="uq_external_records_id_external_data_source_id",
        ),
    )
    op.create_index(
        "ix_external_records_subject",
        "external_records",
        ["external_data_source_id", "entity_type", "subject_external_id"],
        unique=False,
    )

    op.create_table(
        "external_record_payloads",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("external_record_id", sa.Integer(), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "length(payload_hash) = 64 "
            "AND payload_hash = lower(payload_hash)",
            name="ck_external_record_payloads_payload_hash",
        ),
        sa.ForeignKeyConstraint(
            ["external_data_source_id"],
            ["external_data_sources.id"],
            ondelete="RESTRICT",
            name="fk_external_record_payloads_external_data_source_id",
        ),
        sa.ForeignKeyConstraint(
            ["external_record_id", "external_data_source_id"],
            [
                "external_records.id",
                "external_records.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_record_payloads_record_source",
        ),
        sa.PrimaryKeyConstraint("id"),
        # Its leading column also serves lookups by record.
        sa.UniqueConstraint(
            "external_record_id",
            "payload_hash",
            name="uq_external_record_payloads_record_hash",
        ),
        sa.UniqueConstraint(
            "id",
            "external_record_id",
            name="uq_external_record_payloads_id_record",
        ),
    )

    op.create_table(
        "external_record_observations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("external_record_id", sa.Integer(), nullable=False),
        sa.Column(
            "external_record_payload_id", sa.Integer(), nullable=False
        ),
        sa.Column("import_run_id", sa.Integer(), nullable=False),
        sa.Column(
            "retrieved_at", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column(
            "source_effective_at", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column(
            "source_updated_at", sa.DateTime(timezone=True), nullable=True
        ),
        _created_at(),
        sa.ForeignKeyConstraint(
            ["external_data_source_id"],
            ["external_data_sources.id"],
            ondelete="RESTRICT",
            name="fk_external_record_observations_external_data_source_id",
        ),
        sa.ForeignKeyConstraint(
            ["external_record_id", "external_data_source_id"],
            [
                "external_records.id",
                "external_records.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_record_observations_record_source",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_external_record_observations_import_run_source",
        ),
        sa.ForeignKeyConstraint(
            ["external_record_payload_id", "external_record_id"],
            [
                "external_record_payloads.id",
                "external_record_payloads.external_record_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_record_observations_payload_record",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "external_record_id",
            "import_run_id",
            "external_record_payload_id",
            name="uq_external_record_observations_record_run_payload",
        ),
    )
    op.create_index(
        "ix_external_record_observations_import_run_id",
        "external_record_observations",
        ["import_run_id"],
        unique=False,
    )
    op.create_index(
        "ix_external_record_observations_payload_id",
        "external_record_observations",
        ["external_record_payload_id"],
        unique=False,
    )
    op.create_index(
        "ix_external_record_observations_current",
        "external_record_observations",
        [
            "external_record_id",
            sa.text("source_updated_at DESC NULLS LAST"),
            sa.text("retrieved_at DESC"),
            sa.text("id DESC"),
        ],
        unique=False,
    )

    op.execute(_PREVENT_MODIFICATION_FUNCTION)
    op.execute(_IMPORT_RUN_GUARD_FUNCTION)
    op.execute(
        "CREATE TRIGGER trg_import_runs_guard_update "
        "BEFORE UPDATE ON import_runs "
        "FOR EACH ROW EXECUTE FUNCTION import_runs_guard_update()"
    )
    for table in ("external_record_payloads", "external_record_observations"):
        for statement in _immutable_triggers(table):
            op.execute(statement)


def _ensure_ingestion_tables_are_empty(bind) -> None:
    counts = {
        table: bind.execute(
            sa.text(f"SELECT count(*) FROM {table}")
        ).scalar_one()
        for table in INGESTION_TABLES
    }
    non_empty = {table: count for table, count in counts.items() if count}
    if non_empty:
        details = ", ".join(
            f"{table}={count}" for table, count in non_empty.items()
        )
        raise RuntimeError(
            "Refusing to downgrade d9a4f2c6b8e1: the ingestion tables "
            f"contain data that would be lost ({details}). Export or "
            "deliberately remove that data first; nothing was changed."
        )


def downgrade() -> None:
    _ensure_ingestion_tables_are_empty(op.get_bind())

    for table in ("external_record_observations", "external_record_payloads"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_truncate ON {table}")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_import_runs_guard_update ON import_runs"
    )
    op.execute("DROP FUNCTION IF EXISTS import_runs_guard_update()")
    op.execute("DROP FUNCTION IF EXISTS ingestion_prevent_modification()")

    op.drop_index(
        "ix_external_record_observations_current",
        table_name="external_record_observations",
    )
    op.drop_index(
        "ix_external_record_observations_payload_id",
        table_name="external_record_observations",
    )
    op.drop_index(
        "ix_external_record_observations_import_run_id",
        table_name="external_record_observations",
    )
    op.drop_table("external_record_observations")
    op.drop_table("external_record_payloads")
    op.drop_index("ix_external_records_subject", table_name="external_records")
    op.drop_table("external_records")
    op.drop_index(
        "ix_import_runs_running_heartbeat", table_name="import_runs"
    )
    op.drop_table("import_runs")
    op.drop_table("external_data_sources")
