"""add external API register

Adds the external API register of phase 3.5.3 (schema only):

* external_api_account_scopes: external accounts whose limits requests
  count against; seeded with three scopes;
* external_data_source_account_scopes: the one, immutable scope of each
  data source; existing sources are linked by an explicit mapping;
* external_api_requests: every HTTP attempt and its lifecycle;
* external_api_auth_events: authentication history;
* external_catalog_import_outcomes: outcomes of full catalog imports;
* external_catalog_rejected_records: rows rejected by a catalog import;

plus guard and immutability triggers on the new tables and one deferred
constraint trigger on the existing external_data_sources table
(trg_external_data_sources_require_account_scope): from now on every
data source needs an account-scope link at commit.

Safe for existing data: existing tables are only read (backfill). No
existing column, constraint, index or trigger changes; the only object
added to an existing table is that constraint trigger. The upgrade
refuses (and rolls back completely) when an existing source has no
mapping: there is no default scope.

Downgrade locks the new tables, refuses while they hold anything but
the three seed scopes, removes exactly those seed rows and drops only
the objects of this revision. ingestion_prevent_modification() and
import_runs_guard_update() belong to d9a4f2c6b8e1 and stay.

Revision ID: e3b8d1f5a7c2
Revises: d9a4f2c6b8e1
Create Date: 2026-12-22 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "e3b8d1f5a7c2"
down_revision: Union[str, Sequence[str], None] = "d9a4f2c6b8e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Frozen copies of app/models/external_api.py (do not import app code).

SEED_SCOPES = (
    ("spacetrack", "Space-Track"),
    ("launch_library_2_production", "Launch Library 2 (production)"),
    ("launch_library_2_development", "Launch Library 2 (development)"),
)
SEED_SCOPE_KEYS = tuple(key for key, _ in SEED_SCOPES)

# Explicit source -> scope mapping (decision 48). No default scope.
SOURCE_SCOPE_MAPPING = (
    ("launch_library_2", "launch_library_2_production"),
    ("launch_library_2_dev", "launch_library_2_development"),
    ("launch_library_2_dev_historical", "launch_library_2_development"),
    ("spacetrack", "spacetrack"),
)

# Operational tables (every row is data); scopes are checked separately.
OPERATIONAL_TABLES = (
    "external_data_source_account_scopes",
    "external_api_requests",
    "external_api_auth_events",
    "external_catalog_import_outcomes",
    "external_catalog_rejected_records",
)

# Referencing tables before the tables they reference (downgrade order).
NEW_TABLES_DROP_ORDER = (
    "external_catalog_rejected_records",
    "external_catalog_import_outcomes",
    "external_api_auth_events",
    "external_api_requests",
    "external_data_source_account_scopes",
    "external_api_account_scopes",
)

APPEND_ONLY_TABLES = (
    "external_api_account_scopes",
    "external_data_source_account_scopes",
    "external_api_auth_events",
    "external_catalog_import_outcomes",
    "external_catalog_rejected_records",
)

COUNTING_PREDICATE = (
    "status IN ('sending', 'completed', 'unknown') "
    "OR (status = 'transport_error' AND possibly_delivered)"
)

_REQUIRE_ACCOUNT_SCOPE_FUNCTION = """
CREATE OR REPLACE FUNCTION external_data_sources_require_account_scope()
RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- A source inserted and removed again in the same transaction needs no link.
    IF EXISTS (SELECT 1 FROM external_data_sources WHERE id = NEW.id)
       AND NOT EXISTS (SELECT 1 FROM external_data_source_account_scopes
                       WHERE external_data_source_id = NEW.id) THEN
        RAISE EXCEPTION 'external data source % (%) has no account scope at commit',
            NEW.id, NEW.key
            USING ERRCODE = 'integrity_constraint_violation',
                  CONSTRAINT = 'trg_external_data_sources_require_account_scope';
    END IF;
    RETURN NULL;
END;
$$
"""

_REQUEST_GUARD_INSERT_FUNCTION = """
CREATE OR REPLACE FUNCTION external_api_requests_guard_insert()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    prev external_api_requests%ROWTYPE;
BEGIN
    IF NEW.status <> 'planned' THEN
        RAISE EXCEPTION 'external API requests are registered as planned, not %', NEW.status
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.retry_of_request_id IS NOT NULL THEN
        SELECT * INTO prev FROM external_api_requests
         WHERE id = NEW.retry_of_request_id;       -- exists and same source: FK
        IF prev.status NOT IN ('completed', 'transport_error', 'unknown', 'not_sent') THEN
            RAISE EXCEPTION 'request % is not final and cannot be retried', prev.id
                USING ERRCODE = 'check_violation';
        END IF;
        IF NEW.retry_reason <> 'administrator' AND (
               prev.import_run_id <> NEW.import_run_id
            OR (NEW.retry_reason = 'network_error' AND NOT (
                    prev.status = 'transport_error'
                 OR (prev.status = 'completed' AND prev.response_body_status = 'read_error')))
            OR (NEW.retry_reason = 'http_5xx' AND NOT (
                    prev.status = 'completed' AND prev.http_status BETWEEN 500 AND 599))
            OR (NEW.retry_reason = 'after_rate_limit_wait' AND NOT (
                    prev.status = 'completed' AND prev.http_status = 429))) THEN
            RAISE EXCEPTION 'retry reason % is not allowed after request % (status %)',
                NEW.retry_reason, prev.id, prev.status
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    NEW.planned_at := clock_timestamp();   -- database clock, never the caller's
    RETURN NEW;
END;
$$
"""

_REQUEST_GUARD_UPDATE_FUNCTION = """
CREATE OR REPLACE FUNCTION external_api_requests_guard_update()
RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status IN ('completed', 'transport_error', 'unknown', 'not_sent') THEN
        RAISE EXCEPTION 'external API request % is final and cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.id <> OLD.id
        OR NEW.external_data_source_id <> OLD.external_data_source_id
        OR NEW.import_run_id <> OLD.import_run_id
        OR NEW.account_scope_id <> OLD.account_scope_id
        OR NEW.request_class <> OLD.request_class
        OR NEW.request_type <> OLD.request_type
        OR NEW.parameters IS DISTINCT FROM OLD.parameters
        OR NEW.planned_at <> OLD.planned_at
        OR NEW.retry_of_request_id IS DISTINCT FROM OLD.retry_of_request_id
        OR NEW.retry_reason IS DISTINCT FROM OLD.retry_reason THEN
        RAISE EXCEPTION 'identity of external API request % cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NOT ((OLD.status = 'planned' AND NEW.status IN ('sending', 'not_sent'))
         OR (OLD.status = 'sending'
             AND NEW.status IN ('completed', 'transport_error', 'unknown'))) THEN
        RAISE EXCEPTION 'external API request % cannot change from % to %',
            OLD.id, OLD.status, NEW.status
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.status = 'sending'
        AND (NEW.sending_started_at IS DISTINCT FROM OLD.sending_started_at
             OR NEW.class_slot IS DISTINCT FROM OLD.class_slot) THEN
        RAISE EXCEPTION 'start of sending of external API request % cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$
"""

_OUTCOME_CHECK_RUN_FUNCTION = """
CREATE OR REPLACE FUNCTION external_catalog_import_outcomes_check_run()
RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    run_status     text;
    request_status text;
BEGIN
    SELECT status INTO run_status FROM import_runs WHERE id = NEW.import_run_id;
    SELECT status INTO request_status FROM external_api_requests
        WHERE id = NEW.external_api_request_id;
    IF request_status IS DISTINCT FROM 'completed' THEN
        RAISE EXCEPTION 'catalog import outcome % needs a completed request', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.baseline_status = 'validated'
        AND run_status NOT IN ('completed', 'completed_with_warnings') THEN
        RAISE EXCEPTION 'validated catalog import outcome % needs a completed run at commit', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.baseline_status = 'not_validated' AND run_status <> 'failed' THEN
        RAISE EXCEPTION 'not validated catalog import outcome % needs a failed run at commit', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$
"""

FUNCTIONS = (
    _REQUIRE_ACCOUNT_SCOPE_FUNCTION,
    _REQUEST_GUARD_INSERT_FUNCTION,
    _REQUEST_GUARD_UPDATE_FUNCTION,
    _OUTCOME_CHECK_RUN_FUNCTION,
)
# Only this revision's functions, in drop order.
FUNCTION_NAMES = (
    "external_catalog_import_outcomes_check_run",
    "external_api_requests_guard_update",
    "external_api_requests_guard_insert",
    "external_data_sources_require_account_scope",
)

_REQUIRE_ACCOUNT_SCOPE_TRIGGER = (
    "CREATE CONSTRAINT TRIGGER trg_external_data_sources_require_account_scope "
    "AFTER INSERT ON external_data_sources "
    "DEFERRABLE INITIALLY DEFERRED "
    "FOR EACH ROW "
    "EXECUTE FUNCTION external_data_sources_require_account_scope()"
)
_REQUEST_TRIGGERS = (
    "CREATE TRIGGER trg_external_api_requests_guard_insert "
    "BEFORE INSERT ON external_api_requests "
    "FOR EACH ROW EXECUTE FUNCTION external_api_requests_guard_insert()",
    "CREATE TRIGGER trg_external_api_requests_guard_update "
    "BEFORE UPDATE ON external_api_requests "
    "FOR EACH ROW EXECUTE FUNCTION external_api_requests_guard_update()",
    "CREATE TRIGGER trg_external_api_requests_no_delete "
    "BEFORE DELETE ON external_api_requests "
    "FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification()",
    "CREATE TRIGGER trg_external_api_requests_no_truncate "
    "BEFORE TRUNCATE ON external_api_requests "
    "FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification()",
)
_OUTCOME_CHECK_RUN_TRIGGER = (
    "CREATE CONSTRAINT TRIGGER trg_external_catalog_import_outcomes_check_run "
    "AFTER INSERT ON external_catalog_import_outcomes "
    "DEFERRABLE INITIALLY DEFERRED "
    "FOR EACH ROW EXECUTE FUNCTION external_catalog_import_outcomes_check_run()"
)


def _immutable_triggers(table: str) -> tuple[str, str]:
    return (
        f"CREATE TRIGGER trg_{table}_immutable "
        f"BEFORE UPDATE OR DELETE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification()",
        f"CREATE TRIGGER trg_{table}_no_truncate "
        f"BEFORE TRUNCATE ON {table} "
        "FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification()",
    )


def _in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


def _timestamp(name: str, default: str) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.text(default),
        nullable=False,
    )


def _jsonb(name: str, default: str | None) -> sa.Column:
    return sa.Column(
        name,
        postgresql.JSONB(astext_type=sa.Text()),
        server_default=sa.text(default) if default else None,
        nullable=False,
    )


def _run_source_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["import_run_id", "external_data_source_id"],
        ["import_runs.id", "import_runs.external_data_source_id"],
        ondelete="RESTRICT",
        name=f"fk_{table}_import_run_source",
    )


def _request_run_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["external_api_request_id", "import_run_id"],
        ["external_api_requests.id", "external_api_requests.import_run_id"],
        ondelete="RESTRICT",
        name=f"fk_{table}_request_run",
    )


_RULES = tuple(f"rule_{n}" for n in range(1, 9))
_RULE_VALUES = ("passed", "failed", "not_evaluated")


def _create_tables() -> None:
    # 1. Account scopes.
    op.create_table(
        "external_api_account_scopes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        _timestamp("created_at", "now()"),
        sa.CheckConstraint(
            "key = lower(trim(key)) AND key <> '' AND key NOT LIKE '% %'",
            name="ck_external_api_account_scopes_key_normalized",
        ),
        sa.CheckConstraint(
            "name = trim(name) AND trim(name) <> ''",
            name="ck_external_api_account_scopes_name_not_blank_and_trimmed",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_external_api_account_scopes_key"),
    )

    # 2. Source -> scope links.
    op.create_table(
        "external_data_source_account_scopes",
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("account_scope_id", sa.Integer(), nullable=False),
        _timestamp("created_at", "now()"),
        sa.ForeignKeyConstraint(
            ["external_data_source_id"],
            ["external_data_sources.id"],
            ondelete="RESTRICT",
            name="fk_external_data_source_account_scopes_source",
        ),
        sa.ForeignKeyConstraint(
            ["account_scope_id"],
            ["external_api_account_scopes.id"],
            ondelete="RESTRICT",
            name="fk_external_data_source_account_scopes_scope",
        ),
        sa.PrimaryKeyConstraint("external_data_source_id"),
        sa.UniqueConstraint(
            "external_data_source_id",
            "account_scope_id",
            name="uq_external_data_source_account_scopes_source_scope",
        ),
    )
    op.create_index(
        "ix_external_data_source_account_scopes_scope",
        "external_data_source_account_scopes",
        ["account_scope_id"],
        unique=False,
    )

    # 3. Requests.
    identifier = "^[a-z][a-z0-9_]{0,49}$"
    op.create_table(
        "external_api_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("import_run_id", sa.Integer(), nullable=False),
        sa.Column("account_scope_id", sa.Integer(), nullable=False),
        sa.Column("request_class", sa.String(length=50), nullable=False),
        sa.Column("request_type", sa.String(length=50), nullable=False),
        _jsonb("parameters", "'{}'::jsonb"),
        sa.Column(
            "status", sa.String(length=20), server_default="planned",
            nullable=False,
        ),
        _timestamp("planned_at", "clock_timestamp()"),
        sa.Column("sending_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("class_slot", sa.String(length=50), nullable=True),
        sa.Column("http_status", sa.SmallInteger(), nullable=True),
        sa.Column("response_body_status", sa.String(length=20), nullable=True),
        sa.Column("possibly_delivered", sa.Boolean(), nullable=True),
        sa.Column("error_category", sa.String(length=50), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("records_received", sa.Integer(), nullable=True),
        sa.Column("retry_of_request_id", sa.Integer(), nullable=True),
        sa.Column("retry_reason", sa.String(length=30), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id", "external_data_source_id",
            name="uq_external_api_requests_id_source",
        ),
        sa.UniqueConstraint(
            "id", "import_run_id", name="uq_external_api_requests_id_import_run"
        ),
        sa.UniqueConstraint(
            "retry_of_request_id", name="uq_external_api_requests_retry_of"
        ),
        _run_source_fk("external_api_requests"),
        sa.ForeignKeyConstraint(
            ["external_data_source_id", "account_scope_id"],
            [
                "external_data_source_account_scopes.external_data_source_id",
                "external_data_source_account_scopes.account_scope_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_api_requests_source_account_scope",
        ),
        sa.ForeignKeyConstraint(
            ["retry_of_request_id", "external_data_source_id"],
            [
                "external_api_requests.id",
                "external_api_requests.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_api_requests_retry_of_same_source",
        ),
        sa.CheckConstraint(
            f"request_class ~ '{identifier}'",
            name="ck_external_api_requests_class_format",
        ),
        sa.CheckConstraint(
            f"request_type ~ '{identifier}'",
            name="ck_external_api_requests_type_format",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(parameters) = 'object'",
            name="ck_external_api_requests_parameters_object",
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'sending', 'completed', 'transport_error', "
            "'unknown', 'not_sent')",
            name="ck_external_api_requests_status",
        ),
        sa.CheckConstraint(
            "http_status IS NULL OR http_status BETWEEN 100 AND 599",
            name="ck_external_api_requests_http_status",
        ),
        sa.CheckConstraint(
            "response_body_status IS NULL OR response_body_status IN "
            "('complete', 'read_error', 'decode_error')",
            name="ck_external_api_requests_response_body_status",
        ),
        sa.CheckConstraint(
            "error_category IS NULL OR error_category IN ('configuration', "
            "'authentication', 'network', 'rate_limit', 'source_error', "
            "'parse_error', 'validation_error', 'database_error', "
            "'interrupted', 'internal_error', 'unknown_error')",
            name="ck_external_api_requests_error_category",
        ),
        sa.CheckConstraint(
            "records_received IS NULL OR records_received >= 0",
            name="ck_external_api_requests_records_received",
        ),
        sa.CheckConstraint(
            "(retry_of_request_id IS NULL AND retry_reason IS NULL) "
            "OR (retry_of_request_id IS NOT NULL AND retry_reason IS NOT NULL "
            "AND retry_of_request_id <> id)",
            name="ck_external_api_requests_retry_pair",
        ),
        sa.CheckConstraint(
            "retry_reason IS NULL OR retry_reason IN ('network_error', "
            "'http_5xx', 'after_rate_limit_wait', 'administrator')",
            name="ck_external_api_requests_retry_reason",
        ),
        sa.CheckConstraint(
            "(status = 'planned' AND response_body_status IS NULL "
            "AND sending_started_at IS NULL AND finished_at IS NULL "
            "AND class_slot IS NULL AND http_status IS NULL "
            "AND possibly_delivered IS NULL AND records_received IS NULL) "
            "OR (status = 'sending' AND response_body_status IS NULL "
            "AND sending_started_at IS NOT NULL AND finished_at IS NULL "
            "AND http_status IS NULL AND possibly_delivered IS NULL "
            "AND records_received IS NULL) "
            "OR (status = 'completed' "
            "AND sending_started_at IS NOT NULL AND finished_at IS NOT NULL "
            "AND http_status IS NOT NULL AND possibly_delivered IS NULL "
            "AND response_body_status IS NOT NULL "
            "AND (response_body_status = 'complete' OR records_received IS NULL)) "
            "OR (status = 'transport_error' AND response_body_status IS NULL "
            "AND sending_started_at IS NOT NULL AND finished_at IS NOT NULL "
            "AND http_status IS NULL AND possibly_delivered IS NOT NULL "
            "AND records_received IS NULL) "
            "OR (status = 'unknown' AND response_body_status IS NULL "
            "AND sending_started_at IS NOT NULL AND finished_at IS NOT NULL "
            "AND http_status IS NULL AND possibly_delivered IS NULL "
            "AND records_received IS NULL) "
            "OR (status = 'not_sent' AND response_body_status IS NULL "
            "AND sending_started_at IS NULL AND finished_at IS NOT NULL "
            "AND class_slot IS NULL AND http_status IS NULL "
            "AND possibly_delivered IS NULL AND records_received IS NULL)",
            name="ck_external_api_requests_lifecycle",
        ),
    )
    op.create_index(
        "ix_external_api_requests_scope_window",
        "external_api_requests",
        ["account_scope_id", "sending_started_at"],
        unique=False,
        postgresql_where=sa.text(COUNTING_PREDICATE),
    )
    op.create_index(
        "ix_external_api_requests_scope_open",
        "external_api_requests",
        ["account_scope_id", "status"],
        unique=False,
        postgresql_where=sa.text("status IN ('planned', 'sending')"),
    )
    op.create_index(
        "ix_external_api_requests_import_run_id",
        "external_api_requests",
        ["import_run_id"],
        unique=False,
    )
    op.create_index(
        "ux_external_api_requests_class_slot",
        "external_api_requests",
        ["account_scope_id", "request_class", "class_slot"],
        unique=True,
        postgresql_where=sa.text(
            f"class_slot IS NOT NULL AND ({COUNTING_PREDICATE})"
        ),
    )

    # 4a. Auth events.
    op.create_table(
        "external_api_auth_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("import_run_id", sa.Integer(), nullable=True),
        sa.Column("external_api_request_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("reason_category", sa.String(length=50), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("actor_type", sa.String(length=20), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        _timestamp("created_at", "clock_timestamp()"),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["external_data_source_id"],
            ["external_data_sources.id"],
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_source",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_actor_user",
        ),
        _run_source_fk("external_api_auth_events"),
        sa.ForeignKeyConstraint(
            ["external_api_request_id", "external_data_source_id"],
            [
                "external_api_requests.id",
                "external_api_requests.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_request_source",
        ),
        sa.CheckConstraint(
            "event_type IN ('auth_success', 'auth_failure_confirmed', "
            "'auth_failure_unknown', 'auth_block_activated', "
            "'auth_block_cleared')",
            name="ck_external_api_auth_events_event_type",
        ),
        sa.CheckConstraint(
            "(actor_type = 'system' AND actor_user_id IS NULL) "
            "OR (actor_type = 'administrator' AND actor_user_id IS NOT NULL)",
            name="ck_external_api_auth_events_actor",
        ),
        sa.CheckConstraint(
            "(event_type IN ('auth_success', 'auth_failure_confirmed', "
            "'auth_failure_unknown', 'auth_block_activated') "
            "AND actor_type = 'system' "
            "AND import_run_id IS NOT NULL AND external_api_request_id IS NOT NULL) "
            "OR (event_type = 'auth_block_cleared' "
            "AND actor_type = 'administrator' "
            "AND import_run_id IS NULL AND external_api_request_id IS NULL "
            "AND reason IS NOT NULL AND trim(reason) <> '')",
            name="ck_external_api_auth_events_shape",
        ),
        sa.CheckConstraint(
            "(event_type = 'auth_success' AND reason_category IN "
            "('whoami_logged_in_true')) "
            "OR (event_type = 'auth_failure_confirmed' AND reason_category IN "
            "('whoami_logged_in_false', 'whoami_http_401_403', "
            "'login_http_401_403')) "
            "OR (event_type = 'auth_failure_unknown' AND reason_category IN "
            "('login_unexpected_http_status', 'whoami_unexpected_http_status', "
            "'whoami_body_not_json_object', 'whoami_logged_in_not_boolean', "
            "'unrecognized_auth_outcome')) "
            "OR (event_type = 'auth_block_activated' AND reason_category IN "
            "('confirmed_failure', 'second_consecutive_unknown_outcome')) "
            "OR (event_type = 'auth_block_cleared' AND reason_category IN "
            "('administrator_unblock'))",
            name="ck_external_api_auth_events_reason_category",
        ),
        sa.CheckConstraint(
            "reason IS NULL OR char_length(reason) <= 1000",
            name="ck_external_api_auth_events_reason_length",
        ),
    )
    op.create_index(
        "ix_external_api_auth_events_source_type",
        "external_api_auth_events",
        ["external_data_source_id", "event_type", "id"],
        unique=False,
    )

    # 4b. Catalog import outcomes.
    op.create_table(
        "external_catalog_import_outcomes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("import_run_id", sa.Integer(), nullable=False),
        sa.Column("external_api_request_id", sa.Integer(), nullable=False),
        sa.Column("import_kind", sa.String(length=20), nullable=False),
        sa.Column("rule_set_version", sa.SmallInteger(), nullable=False),
        *(sa.Column(rule, sa.String(length=15), nullable=False) for rule in _RULES),
        sa.Column("outcome_case", sa.SmallInteger(), nullable=False),
        sa.Column("baseline_status", sa.String(length=15), nullable=False),
        sa.Column("records_received", sa.Integer(), nullable=True),
        sa.Column("records_validated", sa.Integer(), nullable=True),
        sa.Column("records_rejected", sa.Integer(), nullable=True),
        sa.Column("metadata_total", sa.BigInteger(), nullable=True),
        sa.Column("metadata_returned_rows", sa.BigInteger(), nullable=True),
        sa.Column("metadata_limit", sa.BigInteger(), nullable=True),
        sa.Column("metadata_limit_offset", sa.BigInteger(), nullable=True),
        sa.Column("data_length", sa.Integer(), nullable=True),
        _jsonb("extra_metadata_keys", "'[]'::jsonb"),
        _timestamp("created_at", "clock_timestamp()"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "external_api_request_id",
            name="uq_external_catalog_import_outcomes_request",
        ),
        _run_source_fk("external_catalog_import_outcomes"),
        _request_run_fk("external_catalog_import_outcomes"),
        sa.CheckConstraint(
            "import_kind IN ('first_baseline', 'control')",
            name="ck_external_catalog_import_outcomes_kind",
        ),
        sa.CheckConstraint(
            "rule_set_version >= 1",
            name="ck_external_catalog_import_outcomes_rule_set_version",
        ),
        sa.CheckConstraint(
            " AND ".join(_in_list(rule, _RULE_VALUES) for rule in _RULES),
            name="ck_external_catalog_import_outcomes_rule_values",
        ),
        sa.CheckConstraint(
            "(baseline_status = 'validated' AND outcome_case = 4 AND "
            + " AND ".join(f"{rule} = 'passed'" for rule in _RULES)
            + ") OR (baseline_status = 'not_validated' "
            "AND outcome_case IN (1, 2, 3))",
            name="ck_external_catalog_import_outcomes_baseline",
        ),
        sa.CheckConstraint(
            "outcome_case <> 1 OR ("
            "(rule_1 = 'failed' OR rule_2 = 'failed') "
            "AND rule_3 = 'not_evaluated' AND rule_4 = 'not_evaluated' "
            "AND rule_5 = 'not_evaluated' AND rule_6 = 'not_evaluated' "
            "AND rule_7 = 'not_evaluated' AND rule_8 = 'not_evaluated' "
            "AND records_received IS NULL AND records_validated IS NULL "
            "AND records_rejected IS NULL AND data_length IS NULL)",
            name="ck_external_catalog_import_outcomes_case_1",
        ),
        sa.CheckConstraint(
            "outcome_case <> 2 OR ("
            "rule_1 = 'passed' AND rule_2 = 'passed' "
            "AND 'failed' IN (rule_3, rule_4, rule_5, rule_6) "
            "AND rule_7 = 'passed' AND rule_8 = 'passed')",
            name="ck_external_catalog_import_outcomes_case_2",
        ),
        sa.CheckConstraint(
            "outcome_case <> 3 OR ("
            "rule_1 = 'passed' AND rule_2 = 'passed' "
            "AND (rule_7 = 'failed' OR rule_8 = 'failed'))",
            name="ck_external_catalog_import_outcomes_case_3",
        ),
        sa.CheckConstraint(
            "(rule_1 <> 'failed' OR rule_2 = 'not_evaluated') "
            "AND (rule_3 <> 'failed' OR (rule_4 = 'not_evaluated' "
            "AND rule_5 = 'not_evaluated' AND rule_6 = 'not_evaluated'))",
            name="ck_external_catalog_import_outcomes_rule_dependencies",
        ),
        sa.CheckConstraint(
            "outcome_case = 1 OR ("
            "records_received IS NOT NULL AND records_validated IS NOT NULL "
            "AND records_rejected IS NOT NULL AND data_length IS NOT NULL "
            "AND records_received >= 0 AND records_validated >= 0 "
            "AND records_rejected >= 0 "
            "AND records_validated + records_rejected = records_received "
            "AND records_received = data_length)",
            name="ck_external_catalog_import_outcomes_counts",
        ),
        sa.CheckConstraint(
            "(metadata_total IS NULL OR metadata_total >= 0) "
            "AND (metadata_returned_rows IS NULL OR metadata_returned_rows >= 0) "
            "AND (metadata_limit IS NULL OR metadata_limit >= 0) "
            "AND (metadata_limit_offset IS NULL OR metadata_limit_offset >= 0)",
            name="ck_external_catalog_import_outcomes_metadata_non_negative",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(extra_metadata_keys) = 'array'",
            name="ck_external_catalog_import_outcomes_extra_keys_array",
        ),
    )
    op.create_index(
        "ix_external_catalog_import_outcomes_validated",
        "external_catalog_import_outcomes",
        ["external_data_source_id", "id"],
        unique=False,
        postgresql_where=sa.text("baseline_status = 'validated'"),
    )
    op.create_index(
        "ix_external_catalog_import_outcomes_import_run_id",
        "external_catalog_import_outcomes",
        ["import_run_id"],
        unique=False,
    )

    # 4c. Rejected records.
    op.create_table(
        "external_catalog_rejected_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_data_source_id", sa.Integer(), nullable=False),
        sa.Column("import_run_id", sa.Integer(), nullable=False),
        sa.Column("external_api_request_id", sa.Integer(), nullable=False),
        sa.Column("row_position", sa.Integer(), nullable=False),
        sa.Column("norad_cat_id_raw", sa.String(length=50), nullable=True),
        sa.Column("rejection_category", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        _jsonb("row_excerpt", None),
        _timestamp("created_at", "clock_timestamp()"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "external_api_request_id",
            "row_position",
            name="uq_external_catalog_rejected_records_request_position",
        ),
        _run_source_fk("external_catalog_rejected_records"),
        _request_run_fk("external_catalog_rejected_records"),
        sa.CheckConstraint(
            "row_position >= 0",
            name="ck_external_catalog_rejected_records_position",
        ),
        sa.CheckConstraint(
            "rejection_category IN ('missing_norad_cat_id', "
            "'invalid_norad_cat_id', 'duplicate_norad_cat_id', "
            "'row_not_object')",
            name="ck_external_catalog_rejected_records_category",
        ),
        sa.CheckConstraint(
            "trim(description) <> ''",
            name="ck_external_catalog_rejected_records_description",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(row_excerpt) = 'object' "
            "AND octet_length(row_excerpt::text) <= 8192",
            name="ck_external_catalog_rejected_records_excerpt",
        ),
    )
    op.create_index(
        "ix_external_catalog_rejected_records_import_run_id",
        "external_catalog_rejected_records",
        ["import_run_id"],
        unique=False,
    )


def _ensure_every_source_has_a_scope(bind) -> None:
    missing = bind.execute(
        sa.text(
            "SELECT key FROM external_data_sources s WHERE NOT EXISTS ("
            "SELECT 1 FROM external_data_source_account_scopes l "
            "WHERE l.external_data_source_id = s.id) ORDER BY key"
        )
    ).scalars().all()
    if missing:
        raise RuntimeError(
            "Refusing to upgrade to e3b8d1f5a7c2: no account scope is "
            "mapped for the external data source(s) "
            + ", ".join(missing)
            + ". There is no default scope; nothing was changed."
        )


def upgrade() -> None:
    bind = op.get_bind()

    # Steps 1-4: tables, constraints, indexes.
    _create_tables()

    # Step 5: functions (ingestion_prevent_modification() is reused).
    for function in FUNCTIONS:
        op.execute(function)

    # Step 6: seed scopes, explicitly.
    for key, name in SEED_SCOPES:
        bind.execute(
            sa.text(
                "INSERT INTO external_api_account_scopes (key, name) "
                "VALUES (:key, :name)"
            ),
            {"key": key, "name": name},
        )

    # Step 7: backfill with the explicit mapping.
    mapping = ", ".join(
        f"('{source}', '{scope}')" for source, scope in SOURCE_SCOPE_MAPPING
    )
    op.execute(
        "INSERT INTO external_data_source_account_scopes "
        "(external_data_source_id, account_scope_id) "
        "SELECT s.id, sc.id FROM external_data_sources s "
        f"JOIN (VALUES {mapping}) AS m(source_key, scope_key) "
        "ON m.source_key = s.key "
        "JOIN external_api_account_scopes sc ON sc.key = m.scope_key"
    )

    # Step 8: completeness check; failure rolls the transaction back.
    _ensure_every_source_has_a_scope(bind)

    # Step 9: triggers, after the backfill.
    op.execute(_REQUIRE_ACCOUNT_SCOPE_TRIGGER)
    for table in APPEND_ONLY_TABLES:
        for statement in _immutable_triggers(table):
            op.execute(statement)
    for statement in _REQUEST_TRIGGERS:
        op.execute(statement)
    op.execute(_OUTCOME_CHECK_RUN_TRIGGER)


def _ensure_register_holds_only_seed_data(bind) -> None:
    counts = {
        table: bind.execute(
            sa.text(f"SELECT count(*) FROM {table}")
        ).scalar_one()
        for table in OPERATIONAL_TABLES
    }
    non_empty = {table: count for table, count in counts.items() if count}
    extra_keys = bind.execute(
        sa.text(
            "SELECT key FROM external_api_account_scopes "
            "WHERE key NOT IN :seed ORDER BY key"
        ).bindparams(sa.bindparam("seed", expanding=True)),
        {"seed": list(SEED_SCOPE_KEYS)},
    ).scalars().all()
    if non_empty or extra_keys:
        details = [f"{table}={count}" for table, count in non_empty.items()]
        if extra_keys:
            details.append(
                "external_api_account_scopes has non-seed keys: "
                + ", ".join(extra_keys)
            )
        raise RuntimeError(
            "Refusing to downgrade e3b8d1f5a7c2: the external API register "
            f"contains data that would be lost ({'; '.join(details)}). "
            "Export or deliberately remove that data first; nothing was "
            "changed."
        )


def downgrade() -> None:
    bind = op.get_bind()

    # Step 1: lock the new tables, referencing tables first.
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute(
        "LOCK TABLE " + ", ".join(NEW_TABLES_DROP_ORDER)
        + " IN ACCESS EXCLUSIVE MODE"
    )

    # Step 2: refuse unless only the seed scopes exist.
    _ensure_register_holds_only_seed_data(bind)

    # Step 3: the one trigger on an existing table.
    op.execute(
        "DROP TRIGGER IF EXISTS trg_external_data_sources_require_account_scope "
        "ON external_data_sources"
    )

    # Step 4: triggers on the new tables.
    op.execute(
        "DROP TRIGGER IF EXISTS trg_external_catalog_import_outcomes_check_run "
        "ON external_catalog_import_outcomes"
    )
    for trigger in ("no_truncate", "no_delete", "guard_update", "guard_insert"):
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_external_api_requests_{trigger} "
            "ON external_api_requests"
        )
    for table in APPEND_ONLY_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_truncate ON {table}")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")

    # Step 5: remove exactly the seed scopes, then verify.
    bind.execute(
        sa.text(
            "DELETE FROM external_api_account_scopes WHERE key IN :seed"
        ).bindparams(sa.bindparam("seed", expanding=True)),
        {"seed": list(SEED_SCOPE_KEYS)},
    )
    remaining = bind.execute(
        sa.text("SELECT count(*) FROM external_api_account_scopes")
    ).scalar_one()
    if remaining:
        raise RuntimeError(
            "Refusing to downgrade e3b8d1f5a7c2: external_api_account_scopes "
            f"still holds {remaining} row(s); nothing was changed."
        )

    # Step 6: indexes and tables in dependency order.
    op.drop_index(
        "ix_external_catalog_rejected_records_import_run_id",
        table_name="external_catalog_rejected_records",
    )
    op.drop_table("external_catalog_rejected_records")
    op.drop_index(
        "ix_external_catalog_import_outcomes_import_run_id",
        table_name="external_catalog_import_outcomes",
    )
    op.drop_index(
        "ix_external_catalog_import_outcomes_validated",
        table_name="external_catalog_import_outcomes",
    )
    op.drop_table("external_catalog_import_outcomes")
    op.drop_index(
        "ix_external_api_auth_events_source_type",
        table_name="external_api_auth_events",
    )
    op.drop_table("external_api_auth_events")
    for index in (
        "ux_external_api_requests_class_slot",
        "ix_external_api_requests_import_run_id",
        "ix_external_api_requests_scope_open",
        "ix_external_api_requests_scope_window",
    ):
        op.drop_index(index, table_name="external_api_requests")
    op.drop_table("external_api_requests")
    op.drop_index(
        "ix_external_data_source_account_scopes_scope",
        table_name="external_data_source_account_scopes",
    )
    op.drop_table("external_data_source_account_scopes")
    op.drop_table("external_api_account_scopes")

    # Step 7: only this revision's functions (their triggers are gone).
    for name in FUNCTION_NAMES:
        op.execute(f"DROP FUNCTION IF EXISTS {name}()")
