"""External API register (phase 3.5.3, WP2): schema only.

Six tables, designed in docs/phase-3-5-3-implementation-design.md,
sections 3 and 4:

* ``external_api_account_scopes``: the external accounts whose limits a
  request counts against (append-only, seeded by the migration);
* ``external_data_source_account_scopes``: the one, immutable scope of
  each data source, required at commit by a deferred constraint trigger
  on ``external_data_sources`` (decisions 44, 45, 49);
* ``external_api_requests``: every HTTP attempt with its lifecycle
  (``planned`` -> ``sending`` -> final), guarded by database triggers;
* ``external_api_auth_events``: authentication history (append-only);
* ``external_catalog_import_outcomes``: the outcome of a full catalog
  import, one per request (append-only, deferred run check);
* ``external_catalog_rejected_records``: rows rejected during a catalog
  import, never a full response body (append-only).

Nothing here writes data: the register, the gate, recovery and the
importers come in later work packages. The tables use PostgreSQL-only
CHECK expressions and are excluded from the SQLite test database
(tests/conftest.py). The migration creates the same functions and
triggers from frozen copies of the SQL below; these DDL events make
``Base.metadata.create_all`` (used by the PostgreSQL tests) do so too.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.ingestion import (
    JSONB_TYPE,
    PREVENT_MODIFICATION_FUNCTION_SQL,
    ExternalDataSource,
    ImportRun,
    _ddl,
    _in_list,
    _prevent_delete,
    _prevent_update,
    immutable_table_trigger_sql,
)


# --- Vocabularies (mirrored by CHECK constraints) -----------------------------

ACCOUNT_SCOPE_KEY_MAX_LENGTH = 100

# Seed scopes of the migration (decisions 48, 49).
SEED_ACCOUNT_SCOPES: tuple[tuple[str, str], ...] = (
    ("spacetrack", "Space-Track"),
    ("launch_library_2_production", "Launch Library 2 (production)"),
    ("launch_library_2_development", "Launch Library 2 (development)"),
)

EXTERNAL_API_REQUEST_STATUSES = (
    "planned",
    "sending",
    "completed",
    "transport_error",
    "unknown",
    "not_sent",
)
EXTERNAL_API_REQUEST_FINAL_STATUSES = (
    "completed",
    "transport_error",
    "unknown",
    "not_sent",
)
# The only transitions; every update is exactly one of them.
EXTERNAL_API_REQUEST_TRANSITIONS: dict[str, frozenset[str]] = {
    "planned": frozenset({"sending", "not_sent"}),
    "sending": frozenset({"completed", "transport_error", "unknown"}),
    "completed": frozenset(),
    "transport_error": frozenset(),
    "unknown": frozenset(),
    "not_sent": frozenset(),
}
RESPONSE_BODY_STATUSES = ("complete", "read_error", "decode_error")
EXTERNAL_API_REQUEST_ERROR_CATEGORIES = (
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
    "unknown_error",
)
RETRY_REASONS = (
    "network_error",
    "http_5xx",
    "after_rate_limit_wait",
    "administrator",
)
# Request class and type: lowercase identifiers (checked by regex).
REQUEST_IDENTIFIER_PATTERN = "^[a-z][a-z0-9_]{0,49}$"

# Which requests count in account windows and class slots (section 3.1,
# state machine of the design document §7.1). Defined once.
COUNTING_PREDICATE = (
    "status IN ('sending', 'completed', 'unknown') "
    "OR (status = 'transport_error' AND possibly_delivered)"
)

AUTH_EVENT_TYPES = (
    "auth_success",
    "auth_failure_confirmed",
    "auth_failure_unknown",
    "auth_block_activated",
    "auth_block_cleared",
)
AUTH_ACTOR_TYPES = ("system", "administrator")
# Closed list of reason categories per event type (decisions 76, 85).
AUTH_REASON_CATEGORIES: dict[str, tuple[str, ...]] = {
    "auth_success": ("whoami_logged_in_true",),
    "auth_failure_confirmed": (
        "whoami_logged_in_false",
        "whoami_http_401_403",
        "login_http_401_403",
    ),
    "auth_failure_unknown": (
        "login_unexpected_http_status",
        "whoami_unexpected_http_status",
        "whoami_body_not_json_object",
        "whoami_logged_in_not_boolean",
        "unrecognized_auth_outcome",
    ),
    "auth_block_activated": (
        "confirmed_failure",
        "second_consecutive_unknown_outcome",
    ),
    "auth_block_cleared": ("administrator_unblock",),
}
AUTH_REASON_MAX_LENGTH = 1000

CATALOG_IMPORT_KINDS = ("first_baseline", "control")
CATALOG_RULE_VALUES = ("passed", "failed", "not_evaluated")
CATALOG_BASELINE_STATUSES = ("validated", "not_validated")
CATALOG_RULES = tuple(f"rule_{n}" for n in range(1, 9))

REJECTION_CATEGORIES = (
    "missing_norad_cat_id",
    "invalid_norad_cat_id",
    "duplicate_norad_cat_id",
    "row_not_object",
)
REJECTED_ROW_EXCERPT_MAX_BYTES = 8192
NORAD_CAT_ID_RAW_MAX_LENGTH = 50


def _clock_timestamp() -> Any:
    return text("clock_timestamp()")


# --- external_api_account_scopes ---------------------------------------------


class ExternalApiAccountScope(Base):
    """An external account whose limits requests count against.

    No credentials, account identity or window values are stored here.
    Append-only: rows can be locked ``FOR UPDATE`` (the gate does), but
    never updated, deleted or truncated.
    """

    __tablename__ = "external_api_account_scopes"

    __table_args__ = (
        UniqueConstraint("key", name="uq_external_api_account_scopes_key"),
        CheckConstraint(
            "key = lower(trim(key)) AND key <> '' AND key NOT LIKE '% %'",
            name="ck_external_api_account_scopes_key_normalized",
        ),
        CheckConstraint(
            "name = trim(name) AND trim(name) <> ''",
            name="ck_external_api_account_scopes_name_not_blank_and_trimmed",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(
        String(ACCOUNT_SCOPE_KEY_MAX_LENGTH), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


# --- external_data_source_account_scopes -------------------------------------


class ExternalDataSourceAccountScope(Base):
    """The one account scope of a data source (immutable)."""

    __tablename__ = "external_data_source_account_scopes"

    __table_args__ = (
        # Target of the composite foreign key from external_api_requests.
        UniqueConstraint(
            "external_data_source_id",
            "account_scope_id",
            name="uq_external_data_source_account_scopes_source_scope",
        ),
        Index(
            "ix_external_data_source_account_scopes_scope",
            "account_scope_id",
        ),
    )

    external_data_source_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_data_sources.id",
            ondelete="RESTRICT",
            name="fk_external_data_source_account_scopes_source",
        ),
        primary_key=True,
    )
    account_scope_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_api_account_scopes.id",
            ondelete="RESTRICT",
            name="fk_external_data_source_account_scopes_scope",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    data_source: Mapped[ExternalDataSource] = relationship(lazy="raise")
    account_scope: Mapped[ExternalApiAccountScope] = relationship()


# --- external_api_requests ---------------------------------------------------


class ExternalApiRequest(Base):
    """One HTTP attempt to an external API and its lifecycle.

    Written by the register with Core statements (later work packages),
    never through ORM attribute changes. The database guards every
    insert (only ``planned``, ``planned_at`` from ``clock_timestamp()``,
    retry rules) and every update (one approved transition, frozen
    identity, frozen final rows); rows are never deleted.
    """

    __tablename__ = "external_api_requests"

    __table_args__ = (
        UniqueConstraint(
            "id", "external_data_source_id",
            name="uq_external_api_requests_id_source",
        ),
        UniqueConstraint(
            "id", "import_run_id", name="uq_external_api_requests_id_import_run"
        ),
        # Linear retry chain (decision 73): at most one follow-up.
        UniqueConstraint(
            "retry_of_request_id", name="uq_external_api_requests_retry_of"
        ),
        ForeignKeyConstraint(
            ["import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_external_api_requests_import_run_source",
        ),
        ForeignKeyConstraint(
            ["external_data_source_id", "account_scope_id"],
            [
                "external_data_source_account_scopes.external_data_source_id",
                "external_data_source_account_scopes.account_scope_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_api_requests_source_account_scope",
        ),
        ForeignKeyConstraint(
            ["retry_of_request_id", "external_data_source_id"],
            [
                "external_api_requests.id",
                "external_api_requests.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_api_requests_retry_of_same_source",
        ),
        CheckConstraint(
            f"request_class ~ '{REQUEST_IDENTIFIER_PATTERN}'",
            name="ck_external_api_requests_class_format",
        ),
        CheckConstraint(
            f"request_type ~ '{REQUEST_IDENTIFIER_PATTERN}'",
            name="ck_external_api_requests_type_format",
        ),
        CheckConstraint(
            "jsonb_typeof(parameters) = 'object'",
            name="ck_external_api_requests_parameters_object",
        ),
        CheckConstraint(
            _in_list("status", EXTERNAL_API_REQUEST_STATUSES),
            name="ck_external_api_requests_status",
        ),
        CheckConstraint(
            "http_status IS NULL OR http_status BETWEEN 100 AND 599",
            name="ck_external_api_requests_http_status",
        ),
        CheckConstraint(
            "response_body_status IS NULL OR "
            + _in_list("response_body_status", RESPONSE_BODY_STATUSES),
            name="ck_external_api_requests_response_body_status",
        ),
        CheckConstraint(
            "error_category IS NULL OR "
            + _in_list("error_category", EXTERNAL_API_REQUEST_ERROR_CATEGORIES),
            name="ck_external_api_requests_error_category",
        ),
        CheckConstraint(
            "records_received IS NULL OR records_received >= 0",
            name="ck_external_api_requests_records_received",
        ),
        CheckConstraint(
            "(retry_of_request_id IS NULL AND retry_reason IS NULL) "
            "OR (retry_of_request_id IS NOT NULL AND retry_reason IS NOT NULL "
            "AND retry_of_request_id <> id)",
            name="ck_external_api_requests_retry_pair",
        ),
        CheckConstraint(
            "retry_reason IS NULL OR " + _in_list("retry_reason", RETRY_REASONS),
            name="ck_external_api_requests_retry_reason",
        ),
        CheckConstraint(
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
        # Sliding account windows (gate step 5).
        Index(
            "ix_external_api_requests_scope_window",
            "account_scope_id",
            "sending_started_at",
            postgresql_where=text(COUNTING_PREDICATE),
        ),
        # Unresolved check and recovery.
        Index(
            "ix_external_api_requests_scope_open",
            "account_scope_id",
            "status",
            postgresql_where=text("status IN ('planned', 'sending')"),
        ),
        Index("ix_external_api_requests_import_run_id", "import_run_id"),
        # Class-slot backstop (decision 56).
        Index(
            "ux_external_api_requests_class_slot",
            "account_scope_id",
            "request_class",
            "class_slot",
            unique=True,
            postgresql_where=text(
                f"class_slot IS NOT NULL AND ({COUNTING_PREDICATE})"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # No simple foreign key to external_data_sources (section 3.1): the
    # source is enforced through the composite keys to the run and link.
    external_data_source_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    import_run_id: Mapped[int] = mapped_column(Integer, nullable=False)
    account_scope_id: Mapped[int] = mapped_column(Integer, nullable=False)
    request_class: Mapped[str] = mapped_column(String(50), nullable=False)
    request_type: Mapped[str] = mapped_column(String(50), nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONB_TYPE, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="planned"
    )
    planned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=_clock_timestamp()
    )
    sending_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    class_slot: Mapped[str | None] = mapped_column(String(50))
    http_status: Mapped[int | None] = mapped_column(SmallInteger)
    response_body_status: Mapped[str | None] = mapped_column(String(20))
    possibly_delivered: Mapped[bool | None] = mapped_column(Boolean)
    error_category: Mapped[str | None] = mapped_column(String(50))
    error_summary: Mapped[str | None] = mapped_column(Text)
    records_received: Mapped[int | None] = mapped_column(Integer)
    retry_of_request_id: Mapped[int | None] = mapped_column(Integer)
    retry_reason: Mapped[str | None] = mapped_column(String(30))

    import_run: Mapped[ImportRun] = relationship(
        primaryjoin="ImportRun.id == foreign(ExternalApiRequest.import_run_id)",
        viewonly=True,
        lazy="raise",
    )
    retry_of: Mapped["ExternalApiRequest | None"] = relationship(
        primaryjoin=(
            "ExternalApiRequest.id == "
            "foreign(ExternalApiRequest.retry_of_request_id)"
        ),
        remote_side="ExternalApiRequest.id",
        viewonly=True,
        lazy="raise",
    )


# --- external_api_auth_events ------------------------------------------------


def _auth_reason_category_check() -> str:
    return " OR ".join(
        f"(event_type = '{event_type}' AND "
        + _in_list("reason_category", categories)
        + ")"
        for event_type, categories in AUTH_REASON_CATEGORIES.items()
    )


class ExternalApiAuthEvent(Base):
    """One authentication event (append-only history)."""

    __tablename__ = "external_api_auth_events"

    __table_args__ = (
        ForeignKeyConstraint(
            ["import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_import_run_source",
        ),
        ForeignKeyConstraint(
            ["external_api_request_id", "external_data_source_id"],
            [
                "external_api_requests.id",
                "external_api_requests.external_data_source_id",
            ],
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_request_source",
        ),
        CheckConstraint(
            _in_list("event_type", AUTH_EVENT_TYPES),
            name="ck_external_api_auth_events_event_type",
        ),
        CheckConstraint(
            "(actor_type = 'system' AND actor_user_id IS NULL) "
            "OR (actor_type = 'administrator' AND actor_user_id IS NOT NULL)",
            name="ck_external_api_auth_events_actor",
        ),
        CheckConstraint(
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
        CheckConstraint(
            _auth_reason_category_check(),
            name="ck_external_api_auth_events_reason_category",
        ),
        CheckConstraint(
            f"reason IS NULL OR char_length(reason) <= {AUTH_REASON_MAX_LENGTH}",
            name="ck_external_api_auth_events_reason_length",
        ),
        Index(
            "ix_external_api_auth_events_source_type",
            "external_data_source_id",
            "event_type",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_data_source_id: Mapped[int] = mapped_column(
        ForeignKey(
            "external_data_sources.id",
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_source",
        ),
        nullable=False,
    )
    import_run_id: Mapped[int | None] = mapped_column(Integer)
    external_api_request_id: Mapped[int | None] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    reason_category: Mapped[str] = mapped_column(String(50), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "users.id",
            ondelete="RESTRICT",
            name="fk_external_api_auth_events_actor_user",
        )
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=_clock_timestamp()
    )


# --- external_catalog_import_outcomes ----------------------------------------


def _all_rules(value: str) -> str:
    return " AND ".join(f"{rule} = '{value}'" for rule in CATALOG_RULES)


class ExternalCatalogImportOutcome(Base):
    """The outcome of one full catalog import (one per request)."""

    __tablename__ = "external_catalog_import_outcomes"

    __table_args__ = (
        # One outcome per request (design document §6.1 A.6).
        UniqueConstraint(
            "external_api_request_id",
            name="uq_external_catalog_import_outcomes_request",
        ),
        ForeignKeyConstraint(
            ["import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_external_catalog_import_outcomes_import_run_source",
        ),
        ForeignKeyConstraint(
            ["external_api_request_id", "import_run_id"],
            ["external_api_requests.id", "external_api_requests.import_run_id"],
            ondelete="RESTRICT",
            name="fk_external_catalog_import_outcomes_request_run",
        ),
        CheckConstraint(
            _in_list("import_kind", CATALOG_IMPORT_KINDS),
            name="ck_external_catalog_import_outcomes_kind",
        ),
        CheckConstraint(
            "rule_set_version >= 1",
            name="ck_external_catalog_import_outcomes_rule_set_version",
        ),
        CheckConstraint(
            " AND ".join(
                _in_list(rule, CATALOG_RULE_VALUES) for rule in CATALOG_RULES
            ),
            name="ck_external_catalog_import_outcomes_rule_values",
        ),
        CheckConstraint(
            f"(baseline_status = 'validated' AND outcome_case = 4 AND "
            f"{_all_rules('passed')}) "
            "OR (baseline_status = 'not_validated' AND outcome_case IN (1, 2, 3))",
            name="ck_external_catalog_import_outcomes_baseline",
        ),
        CheckConstraint(
            "outcome_case <> 1 OR ("
            "(rule_1 = 'failed' OR rule_2 = 'failed') "
            "AND rule_3 = 'not_evaluated' AND rule_4 = 'not_evaluated' "
            "AND rule_5 = 'not_evaluated' AND rule_6 = 'not_evaluated' "
            "AND rule_7 = 'not_evaluated' AND rule_8 = 'not_evaluated' "
            "AND records_received IS NULL AND records_validated IS NULL "
            "AND records_rejected IS NULL AND data_length IS NULL)",
            name="ck_external_catalog_import_outcomes_case_1",
        ),
        CheckConstraint(
            "outcome_case <> 2 OR ("
            "rule_1 = 'passed' AND rule_2 = 'passed' "
            "AND 'failed' IN (rule_3, rule_4, rule_5, rule_6) "
            "AND rule_7 = 'passed' AND rule_8 = 'passed')",
            name="ck_external_catalog_import_outcomes_case_2",
        ),
        CheckConstraint(
            "outcome_case <> 3 OR ("
            "rule_1 = 'passed' AND rule_2 = 'passed' "
            "AND (rule_7 = 'failed' OR rule_8 = 'failed'))",
            name="ck_external_catalog_import_outcomes_case_3",
        ),
        CheckConstraint(
            "(rule_1 <> 'failed' OR rule_2 = 'not_evaluated') "
            "AND (rule_3 <> 'failed' OR (rule_4 = 'not_evaluated' "
            "AND rule_5 = 'not_evaluated' AND rule_6 = 'not_evaluated'))",
            name="ck_external_catalog_import_outcomes_rule_dependencies",
        ),
        CheckConstraint(
            "outcome_case = 1 OR ("
            "records_received IS NOT NULL AND records_validated IS NOT NULL "
            "AND records_rejected IS NOT NULL AND data_length IS NOT NULL "
            "AND records_received >= 0 AND records_validated >= 0 "
            "AND records_rejected >= 0 "
            "AND records_validated + records_rejected = records_received "
            "AND records_received = data_length)",
            name="ck_external_catalog_import_outcomes_counts",
        ),
        CheckConstraint(
            "(metadata_total IS NULL OR metadata_total >= 0) "
            "AND (metadata_returned_rows IS NULL OR metadata_returned_rows >= 0) "
            "AND (metadata_limit IS NULL OR metadata_limit >= 0) "
            "AND (metadata_limit_offset IS NULL OR metadata_limit_offset >= 0)",
            name="ck_external_catalog_import_outcomes_metadata_non_negative",
        ),
        CheckConstraint(
            "jsonb_typeof(extra_metadata_keys) = 'array'",
            name="ck_external_catalog_import_outcomes_extra_keys_array",
        ),
        Index(
            "ix_external_catalog_import_outcomes_validated",
            "external_data_source_id",
            "id",
            postgresql_where=text("baseline_status = 'validated'"),
        ),
        Index(
            "ix_external_catalog_import_outcomes_import_run_id", "import_run_id"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_data_source_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    import_run_id: Mapped[int] = mapped_column(Integer, nullable=False)
    external_api_request_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    import_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    rule_set_version: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rule_1: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_2: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_3: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_4: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_5: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_6: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_7: Mapped[str] = mapped_column(String(15), nullable=False)
    rule_8: Mapped[str] = mapped_column(String(15), nullable=False)
    outcome_case: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    baseline_status: Mapped[str] = mapped_column(String(15), nullable=False)
    records_received: Mapped[int | None] = mapped_column(Integer)
    records_validated: Mapped[int | None] = mapped_column(Integer)
    records_rejected: Mapped[int | None] = mapped_column(Integer)
    metadata_total: Mapped[int | None] = mapped_column(BigInteger)
    metadata_returned_rows: Mapped[int | None] = mapped_column(BigInteger)
    metadata_limit: Mapped[int | None] = mapped_column(BigInteger)
    metadata_limit_offset: Mapped[int | None] = mapped_column(BigInteger)
    data_length: Mapped[int | None] = mapped_column(Integer)
    extra_metadata_keys: Mapped[list[Any]] = mapped_column(
        JSONB_TYPE, nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=_clock_timestamp()
    )


# --- external_catalog_rejected_records ---------------------------------------


class ExternalCatalogRejectedRecord(Base):
    """A row rejected during a catalog import: an excerpt, never the
    full response."""

    __tablename__ = "external_catalog_rejected_records"

    __table_args__ = (
        UniqueConstraint(
            "external_api_request_id",
            "row_position",
            name="uq_external_catalog_rejected_records_request_position",
        ),
        ForeignKeyConstraint(
            ["import_run_id", "external_data_source_id"],
            ["import_runs.id", "import_runs.external_data_source_id"],
            ondelete="RESTRICT",
            name="fk_external_catalog_rejected_records_import_run_source",
        ),
        ForeignKeyConstraint(
            ["external_api_request_id", "import_run_id"],
            ["external_api_requests.id", "external_api_requests.import_run_id"],
            ondelete="RESTRICT",
            name="fk_external_catalog_rejected_records_request_run",
        ),
        CheckConstraint(
            "row_position >= 0",
            name="ck_external_catalog_rejected_records_position",
        ),
        CheckConstraint(
            _in_list("rejection_category", REJECTION_CATEGORIES),
            name="ck_external_catalog_rejected_records_category",
        ),
        CheckConstraint(
            "trim(description) <> ''",
            name="ck_external_catalog_rejected_records_description",
        ),
        CheckConstraint(
            "jsonb_typeof(row_excerpt) = 'object' "
            f"AND octet_length(row_excerpt::text) <= {REJECTED_ROW_EXCERPT_MAX_BYTES}",
            name="ck_external_catalog_rejected_records_excerpt",
        ),
        Index(
            "ix_external_catalog_rejected_records_import_run_id",
            "import_run_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_data_source_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    import_run_id: Mapped[int] = mapped_column(Integer, nullable=False)
    external_api_request_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    row_position: Mapped[int] = mapped_column(Integer, nullable=False)
    norad_cat_id_raw: Mapped[str | None] = mapped_column(
        String(NORAD_CAT_ID_RAW_MAX_LENGTH)
    )
    rejection_category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    row_excerpt: Mapped[dict[str, Any]] = mapped_column(
        JSONB_TYPE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=_clock_timestamp()
    )


# --- ORM immutability ---------------------------------------------------------

APPEND_ONLY_MODELS = (
    ExternalApiAccountScope,
    ExternalDataSourceAccountScope,
    ExternalApiAuthEvent,
    ExternalCatalogImportOutcome,
    ExternalCatalogRejectedRecord,
)
for _model in APPEND_ONLY_MODELS:
    event.listen(_model, "before_update", _prevent_update)
    event.listen(_model, "before_delete", _prevent_delete)


# --- PostgreSQL functions and triggers ---------------------------------------
# Frozen copies live in the migration (alembic/versions/*_add_external_api_
# register.py). All functions raise with an SQLSTATE of class 23.

REQUIRE_ACCOUNT_SCOPE_FUNCTION_SQL = """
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

REQUIRE_ACCOUNT_SCOPE_TRIGGER_SQL = (
    "CREATE CONSTRAINT TRIGGER trg_external_data_sources_require_account_scope "
    "AFTER INSERT ON external_data_sources "
    "DEFERRABLE INITIALLY DEFERRED "
    "FOR EACH ROW "
    "EXECUTE FUNCTION external_data_sources_require_account_scope()"
)

REQUEST_GUARD_INSERT_FUNCTION_SQL = """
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

REQUEST_GUARD_UPDATE_FUNCTION_SQL = """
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

REQUEST_TRIGGER_SQL = (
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

OUTCOME_CHECK_RUN_FUNCTION_SQL = """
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

OUTCOME_CHECK_RUN_TRIGGER_SQL = (
    "CREATE CONSTRAINT TRIGGER trg_external_catalog_import_outcomes_check_run "
    "AFTER INSERT ON external_catalog_import_outcomes "
    "DEFERRABLE INITIALLY DEFERRED "
    "FOR EACH ROW EXECUTE FUNCTION external_catalog_import_outcomes_check_run()"
)

# Functions of this module, dropped by ``Base.metadata.drop_all`` (the
# shared ``ingestion_prevent_modification()`` belongs to the foundation).
EXTERNAL_API_DROP_FUNCTIONS_SQL = (
    "DROP FUNCTION IF EXISTS external_catalog_import_outcomes_check_run() CASCADE",
    "DROP FUNCTION IF EXISTS external_api_requests_guard_update() CASCADE",
    "DROP FUNCTION IF EXISTS external_api_requests_guard_insert() CASCADE",
    "DROP FUNCTION IF EXISTS external_data_sources_require_account_scope() CASCADE",
)


def _listen(table, *statements: str) -> None:
    for statement in statements:
        event.listen(table, "after_create", _ddl(statement))


# Append-only tables: the shared function (CREATE OR REPLACE, idempotent),
# then the immutability and TRUNCATE triggers.
for _model in APPEND_ONLY_MODELS:
    _listen(
        _model.__table__,
        PREVENT_MODIFICATION_FUNCTION_SQL,
        *immutable_table_trigger_sql(_model.__tablename__),
    )

# The deferred constraint trigger on the existing external_data_sources
# table (decision 45), registered on the link table, which is created
# after external_data_sources (section 4.5).
_listen(
    ExternalDataSourceAccountScope.__table__,
    REQUIRE_ACCOUNT_SCOPE_FUNCTION_SQL,
    REQUIRE_ACCOUNT_SCOPE_TRIGGER_SQL,
)
_listen(
    ExternalApiRequest.__table__,
    PREVENT_MODIFICATION_FUNCTION_SQL,
    REQUEST_GUARD_INSERT_FUNCTION_SQL,
    REQUEST_GUARD_UPDATE_FUNCTION_SQL,
    *REQUEST_TRIGGER_SQL,
)
_listen(
    ExternalCatalogImportOutcome.__table__,
    OUTCOME_CHECK_RUN_FUNCTION_SQL,
    OUTCOME_CHECK_RUN_TRIGGER_SQL,
)
for _statement in EXTERNAL_API_DROP_FUNCTIONS_SQL:
    event.listen(Base.metadata, "after_drop", _ddl(_statement))
