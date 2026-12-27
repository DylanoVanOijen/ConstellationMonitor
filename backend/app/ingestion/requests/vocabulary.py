"""Vocabulary of the request register (implementation design 5.1).

The statuses, categories and the counting predicate are defined once in
``app.models.external_api`` (WP2) and reused here, never redefined.
"""

from app.models.external_api import (
    COUNTING_PREDICATE,
    EXTERNAL_API_REQUEST_ERROR_CATEGORIES,
    EXTERNAL_API_REQUEST_FINAL_STATUSES,
    EXTERNAL_API_REQUEST_STATUSES,
    RESPONSE_BODY_STATUSES,
    RETRY_REASONS,
)

__all__ = [
    "COUNTING_PREDICATE_SQL",
    "COUNTING_STATUSES",
    "ERROR_CATEGORIES",
    "FINAL_STATUSES",
    "RECOVERY_ERROR_CATEGORY",
    "REDACTION_FAILED_SUMMARY",
    "RESPONSE_BODY_STATUSES",
    "RETRY_REASONS",
    "STATUSES",
]

STATUSES = EXTERNAL_API_REQUEST_STATUSES
FINAL_STATUSES = EXTERNAL_API_REQUEST_FINAL_STATUSES
ERROR_CATEGORIES = EXTERNAL_API_REQUEST_ERROR_CATEGORIES

# The counting predicate of section 3.1 (the same text as the partial
# indexes of WP2).
COUNTING_PREDICATE_SQL = COUNTING_PREDICATE
# Statuses that always count; ``transport_error`` counts only when
# ``possibly_delivered`` (see COUNTING_PREDICATE_SQL).
COUNTING_STATUSES = ("sending", "completed", "unknown")

# A row finalised by stale-run recovery or the backstop carries this
# category (sections 7.1, 7.2); rule 7 of 5.2.1 treats such a row as a
# proven recovery.
RECOVERY_ERROR_CATEGORY = "interrupted"

# The only text stored or logged when the redaction of an error summary
# fails (D30, decision 120).
REDACTION_FAILED_SUMMARY = "error_summary_redaction_failed"

# Gate refusal reasons of the register itself (5.3); hook reasons are in
# policy.py.
REASON_UNRESOLVED_REQUEST = "unresolved_request"
REASON_IMPORT_RUN_NOT_RUNNING = "import_run_not_running"
REASON_CLASS_SLOT = "class_slot"
REASON_SCHEDULE = "schedule"
REASON_CONFIGURATION = "configuration"
REASON_AUTH_BLOCKED = "auth_blocked"
REASON_LOGIN_ALREADY_ATTEMPTED = "login_already_attempted"

# Summaries of the register's own failures (5.2.1, 6.11.2).
SUMMARY_LOCK_TIMEOUT = "account_scope_lock_timeout"
# WP6b.2 (6.11.9.8, WB-12): a register statement cancelled by the
# transaction budget of the ingestion engine.
SUMMARY_TRANSACTION_BUDGET_EXCEEDED = "transaction_budget_exceeded"
SUMMARY_ALREADY_RECOVERED = "request_already_recovered"
SUMMARY_INVARIANT = "register_invariant_violation"
SUMMARY_UNRELIABLE = "request_register_unreliable"
