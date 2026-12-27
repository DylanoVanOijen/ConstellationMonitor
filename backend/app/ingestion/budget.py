"""The transaction budget of the ingestion engine (phase 3.5.3, WP6b.2).

Implementation design 6.11.9.2, 6.11.9.2.1, 6.11.9.4 and 6.11.9.7
(decision points WB-1, WB-3, WB-4, WB-5, WB-10, WB-11; approved
2026-12-23). Only the separate ingestion engine (``app.ingestion.engine``)
carries these listeners; the general engine of ``app.database`` never
does (the installer refuses it, BG-4).

**S2b, statement and commit listener.** Before every budgeted statement
the ``before_cursor_execute`` listener runs, on its own raw DBAPI cursor
(no SQLAlchemy event, so no recursion and invisible to statement spies),
one statement that computes the remaining statement time with the
PostgreSQL clock only and sets it transaction-locally::

    SELECT r, set_config('statement_timeout', greatest(1, r)::text, true)
      FROM (SELECT (W_stmt_ms - floor(extract(epoch FROM
                    clock_timestamp() - now()) * 1000))::bigint AS r) AS budget

``now()`` is the start of the transaction; psycopg sends ``BEGIN``
immediately before the first statement, which is the listener's own.
When the remainder is used up (``r <= 0``) the listener runs
``SELECT pg_sleep(0.005)`` under the 1 ms timeout, which ends with
``57014`` before the user statement is sent. A ``commit`` listener does
the same immediately before the DBAPI ``COMMIT`` and then, on the same
raw cursor and under that remainder, ``SET CONSTRAINTS ALL IMMEDIATE``:
PostgreSQL runs deferred constraint work inside ``COMMIT`` without
``statement_timeout`` (BG-6, measured on PostgreSQL 16), but inside this
statement under it. Only the commit record itself (WAL flush, a
synchronous-replication wait) stays outside the budget (part of ``ε``).

**Listener rule (6.11.9.2.1).** By the psycopg transaction status:
applied in ``IDLE`` and ``INTRANS``; skipped in ``INERROR`` (every
statement but ``ROLLBACK [TO SAVEPOINT]`` fails there with ``25P02``, so
a ``set_config`` would break the savepoint recovery of the ingestion
service) and in ``UNKNOWN`` (a broken connection). ``ROLLBACK TO
SAVEPOINT`` is always skipped (identified by its compiled construct,
never by text). A skipped statement runs under the last remainder set
and the session backstop. ``ACTIVE`` (a command in progress) cannot
precede a new statement with psycopg's client-side cursors; it is
treated as a skip, so the statement is still bounded by the last
remainder and the backstop.

**executemany refused (WB-3 fallback, approved 2026-12-23).** A DBAPI
``executemany`` fires the statement listener once for the whole call,
and PostgreSQL applies ``statement_timeout`` to each pipelined statement,
not to the call (BG-14, measured on PostgreSQL 16: 8 × 600 ms completed
under a remainder of 3 s). The ``do_executemany`` listener therefore
raises ``IngestionExecutemanyRefused`` before the dialect sends any
statement of the batch. ``execute`` and insertmanyvalues (one
``do_execute`` per batch, each with a fresh remainder) are not affected;
the listener is a dialect event of this engine's own dialect, so the
general engine is not affected either.

**S2c and the session backstops** are libpq ``options`` of the engine
(``IngestionBudgets.session_options``): ``statement_timeout = W_stmt``,
``lock_timeout = L_imp`` and ``idle_in_transaction_session_timeout =
I_idle``. The register and the terminal transition guard set ``L``
transaction-locally as their first statement, which overrides ``L_imp``
for that transaction only.

**Commit phases (6.11.9.7, WB-11).** The commit listener marks the
connection ``preparing`` before its ``set_config`` and ``dbapi_commit``
only after ``SET CONSTRAINTS ALL IMMEDIATE`` succeeded. An error of
either statement (the budget, a refused deferred constraint, a lost
connection) is raised as ``IngestionCommitPreparationError`` (phase (a):
the ``COMMIT`` was provably not sent), after the listener rolled the
server transaction back itself, so no aborted transaction reaches the
pool. An error of the DBAPI ``COMMIT`` itself is wrapped by
SQLAlchemy; the ``handle_error`` listener marks it with phase
``dbapi_commit`` (phase (b)): **always uncertain**, whatever its SQLSTATE
and the connection state.

**Attribution of 57014 (WB-4).** ``57014`` is also the code of an
operator's ``pg_cancel_backend``. The listener keeps, per connection, the
last remainder it set and the moment the budgeted statement started; the
``handle_error`` listener marks a ``57014`` as the budget when that
remainder was at most the elapsed time plus ``WB4_CLOCK_TOLERANCE_MS``
(50 ms, server clock against client clock; attribution only, no timeout
or budget changes), otherwise as ``statement_cancelled``.

Nothing here logs a statement, a parameter or a connection argument.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from psycopg import pq
from sqlalchemy import Engine, event
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.sql.expression import RollbackToSavepointClause

from app.config import ConfigurationError, Settings

# --- Vocabulary -------------------------------------------------------------

# Commit phases (6.11.9.7).
COMMIT_PREPARING = "preparing"
COMMIT_DBAPI = "dbapi_commit"

# Summaries of 6.11.9.7 and 6.11.9.4 (categories stay as they are).
SUMMARY_TRANSACTION_BUDGET_EXCEEDED = "transaction_budget_exceeded"
SUMMARY_STATEMENT_CANCELLED = "statement_cancelled"
SUMMARY_COMMIT_OUTCOME_UNCERTAIN = "commit_outcome_uncertain"
SUMMARY_IDLE_IN_TRANSACTION_TIMEOUT = "idle_in_transaction_timeout"
SUMMARY_DATABASE_CONNECTION_LOST = "database_connection_lost"
SUMMARY_IMPORT_RUN_LOCK_TIMEOUT = "import_run_lock_timeout"
SUMMARY_IMPORTER_LOCK_TIMEOUT = "importer_lock_timeout"

SQLSTATE_QUERY_CANCELED = "57014"
SQLSTATE_LOCK_NOT_AVAILABLE = "55P03"
SQLSTATE_IDLE_IN_TRANSACTION_TIMEOUT = "25P03"
# Class 08 (connection exception): ``database_connection_lost`` (row 8).
_CONNECTION_EXCEPTION_CLASS = "08"

# Keys in the per-DBAPI-connection ``info`` of the pool record.
_PHASE_KEY = "cm.wp6b.commit_phase"
# WB-4 attribution tolerance (approved 2026-12-23): the remainder is
# computed with the server clock, the elapsed time is measured with the
# client's monotonic clock; on PostgreSQL 16 in the test environment the
# two differ by about ±1 ms per statement (a real budget cancel was
# attributed to ``statement_cancelled`` about once in 15). Used only by
# ``_budget_cancel``; it is not execution time and changes no timeout.
WB4_CLOCK_TOLERANCE_MS = 50

_REMAINDER_KEY = "cm.wp6b.last_remainder_ms"
_STARTED_KEY = "cm.wp6b.statement_started"

# Exception attributes set by the listeners (no type change, so every
# existing ``except`` and type-name summary stays as it is).
_PHASE_ATTRIBUTE = "ingestion_commit_phase"
_BUDGET_ATTRIBUTE = "ingestion_budget_cancel"

_REMAINDER_SQL = (
    "SELECT budget.r, set_config('statement_timeout', greatest(1, budget.r)::text, true) "
    "FROM (SELECT (%s::bigint - floor(extract(epoch FROM clock_timestamp() - now()) "
    "* 1000))::bigint AS r) AS budget"
)
_EXHAUSTED_SQL = "SELECT pg_sleep(0.005)"
# BG-6 (approved 2026-12-23): the deferred constraint work (deferred
# constraint triggers, deferred foreign keys, deferrable unique and
# exclusion constraints) runs inside this statement, under the remainder,
# instead of inside COMMIT, where ``statement_timeout`` does not apply.
_ENFORCE_CONSTRAINTS_SQL = "SET CONSTRAINTS ALL IMMEDIATE"

_APPLY_STATUSES = (pq.TransactionStatus.IDLE, pq.TransactionStatus.INTRANS)

_EVENTS = ("before_cursor_execute", "do_executemany", "commit", "begin", "rollback",
           "handle_error")


# --- Budgets ----------------------------------------------------------------


@dataclass(frozen=True)
class IngestionBudgets:
    """The budget values of one ingestion engine (seconds)."""

    transaction_budget_seconds: int            # W (decision 103)
    statement_budget_seconds: int              # W_stmt
    idle_in_transaction_timeout_seconds: int   # I_idle
    importer_lock_timeout_seconds: int         # L_imp (decision 101)

    @property
    def statement_budget_ms(self) -> int:
        return self.statement_budget_seconds * 1000

    def session_options(self) -> tuple[str, ...]:
        """The libpq ``options`` items of S2c and the session backstops."""
        return (
            f"-c statement_timeout={self.statement_budget_seconds * 1000}",
            f"-c lock_timeout={self.importer_lock_timeout_seconds * 1000}",
            "-c idle_in_transaction_session_timeout="
            f"{self.idle_in_transaction_timeout_seconds * 1000}",
        )


def ingestion_budgets(settings: Settings) -> IngestionBudgets:
    """The budgets for ``settings`` (pure; no I/O)."""
    return IngestionBudgets(
        transaction_budget_seconds=settings.ingestion_transaction_budget_seconds,
        statement_budget_seconds=settings.ingestion_statement_budget_seconds,
        idle_in_transaction_timeout_seconds=(
            settings.ingestion_idle_in_transaction_timeout_seconds),
        importer_lock_timeout_seconds=settings.ingestion_importer_lock_timeout_seconds,
    )


# --- Errors -----------------------------------------------------------------


class IngestionCommitPreparationError(SQLAlchemyError):
    """The commit listener's own statement failed (commit phase (a)): the
    DBAPI ``COMMIT`` was provably not sent. Carries the original error;
    the ``commit`` event is outside SQLAlchemy's wrapping, so this class
    makes the failure a ``SQLAlchemyError`` on purpose (6.11.9.2.1)."""

    commit_phase = COMMIT_PREPARING

    def __init__(self, original: BaseException, *, budget_cancel: bool,
                 connection_lost: bool):
        self.original = original
        self.budget_cancel = budget_cancel
        self.connection_lost = connection_lost
        super().__init__(
            f"Commit preparation failed ({type(original).__name__}); "
            "the COMMIT was not sent"
        )


class IngestionExecutemanyRefused(RuntimeError):
    """A DBAPI ``executemany`` on the ingestion engine (WB-3 fallback,
    approved 2026-12-23 after BG-14): refused before the batch reaches the
    database, because ``statement_timeout`` bounds each pipelined statement
    and not the whole call, so the batch could outlast the remainder.

    Deliberately *not* a ``SQLAlchemyError``: it is a defect of the calling
    code, not a database failure (nothing of the batch was executed). The
    importer classifies it as ``internal_error`` ("Unexpected error
    (IngestionExecutemanyRefused)"); the request register propagates it
    unchanged after its rollback (6.11.9.7, WB-10). Never ``57014``."""

    def __init__(self, statement_kind: str, rows: int):
        self.statement_kind = statement_kind
        self.rows = rows
        super().__init__(
            f"executemany refused on the ingestion engine ({statement_kind}, "
            f"{rows} parameter sets); nothing of the batch was sent"
        )


# --- Listeners --------------------------------------------------------------


class TransactionBudget:
    """The S2b listeners of one ingestion engine."""

    def __init__(self, budgets: IngestionBudgets):
        self.budgets = budgets

    # Statement listener ----------------------------------------------------

    def before_cursor_execute(self, conn: Connection, cursor: Any, statement: str,
                              parameters: Any, context: Any, executemany: bool) -> None:
        info = conn.info
        if _is_rollback_to_savepoint(context):
            return                                   # the recovery step: never budgeted
        if _transaction_status(cursor.connection) not in _APPLY_STATUSES:
            return                                   # INERROR, UNKNOWN (ACTIVE): skip
        self._set_remainder(cursor.connection, info)

    # executemany listener (WB-3 fallback) ------------------------------------

    @staticmethod
    def do_executemany(cursor: Any, statement: str, parameters: Any, context: Any) -> bool:
        """Refuses every DBAPI ``executemany`` before the dialect sends it.
        Raising (never returning ``True``) means SQLAlchemy does not fall
        back to its own ``do_executemany``: no statement of the batch runs.
        ``execute`` and insertmanyvalues (one ``do_execute`` per batch) do
        not pass this hook."""
        words = statement.lstrip().split(None, 1)
        kind = words[0].upper() if words else "statement"
        raise IngestionExecutemanyRefused(kind, len(parameters))

    # Commit listener -------------------------------------------------------

    def commit(self, conn: Connection) -> None:
        info = _usable_info(conn)
        if info is None:
            return                  # invalidated: SQLAlchemy refuses the commit itself
        dbapi_connection = conn.connection.dbapi_connection
        if _transaction_status(dbapi_connection) != pq.TransactionStatus.INTRANS:
            # INERROR / UNKNOWN: skipped (6.11.9.2.1); IDLE: psycopg sends
            # no COMMIT without a transaction. Any error of the DBAPI
            # commit is phase (b).
            info[_PHASE_KEY] = COMMIT_DBAPI
            return
        info[_PHASE_KEY] = COMMIT_PREPARING
        try:
            # The remainder, then the deferred constraint work under it, on
            # the same raw cursor (BG-6, approved 2026-12-23): PostgreSQL
            # does not bound deferred work during COMMIT itself.
            self._set_remainder(dbapi_connection, info, then=_ENFORCE_CONSTRAINTS_SQL)
        except Exception as exc:
            error = IngestionCommitPreparationError(
                exc, budget_cancel=_budget_cancel(info, exc),
                connection_lost=bool(dbapi_connection.closed or dbapi_connection.broken),
            )
            _end_failed_commit(conn, dbapi_connection, exc)
            raise error from exc
        info[_PHASE_KEY] = COMMIT_DBAPI

    # Transaction boundaries ------------------------------------------------

    @staticmethod
    def begin(conn: Connection) -> None:
        _reset(_usable_info(conn))

    @staticmethod
    def rollback(conn: Connection) -> None:
        # Also after a lost connection: the rollback must never fail here.
        _reset(_usable_info(conn))

    # Error listener --------------------------------------------------------

    @staticmethod
    def handle_error(context: Any) -> None:
        """Marks the wrapped exception with the commit phase (b) and the
        WB-4 attribution of ``57014``; never replaces it."""
        wrapped = context.sqlalchemy_exception
        connection = context.connection
        if wrapped is None or connection is None:
            return
        info = _usable_info(connection)
        if info is None:
            return
        if context.statement is None and info.get(_PHASE_KEY) == COMMIT_DBAPI:
            setattr(wrapped, _PHASE_ATTRIBUTE, COMMIT_DBAPI)
        if sqlstate_of(wrapped) == SQLSTATE_QUERY_CANCELED:
            setattr(wrapped, _BUDGET_ATTRIBUTE, _budget_cancel(info, wrapped))

    # Internals ---------------------------------------------------------------

    def _set_remainder(self, dbapi_connection: Any, info: dict[str, Any], *,
                       then: str | None = None) -> None:
        """Set the remainder; with ``then``, run that statement under it on
        the same raw cursor (the commit listener's constraint enforcement)."""
        with dbapi_connection.cursor() as budget_cursor:
            budget_cursor.execute(_REMAINDER_SQL, (self.budgets.statement_budget_ms,))
            row = budget_cursor.fetchone()
            remainder = int(row[0])
            info[_REMAINDER_KEY] = max(1, remainder)
            info[_STARTED_KEY] = time.monotonic()
            if remainder <= 0:
                # Used up: a deterministic 57014 before the next statement.
                budget_cursor.execute(_EXHAUSTED_SQL)
            if then is not None:
                budget_cursor.execute(then)


def _end_failed_commit(conn: Connection, dbapi_connection: Any, cause: BaseException) -> None:
    """Phase (a): the ``COMMIT`` was not sent. SQLAlchemy treats a failing
    ``commit`` event as the end of the transaction and neither rolls back
    nor lets the pool reset the connection, so the server transaction
    would stay open (aborted) and reach the next checkout. The listener
    therefore rolls it back itself, which makes the rollback known
    (6.11.9.7); if that fails, the connection is invalidated, so the pool
    never hands it out again."""
    try:
        dbapi_connection.rollback()
    except Exception:  # noqa: BLE001 - a lost connection: discard it
        try:
            conn.invalidate(cause)
        except Exception:  # noqa: BLE001 - never mask the original error
            pass


def _usable_info(conn: Connection) -> dict[str, Any] | None:
    """The per-DBAPI-connection ``info``, or ``None`` for an invalidated or
    closed connection (reading it would make SQLAlchemy revalidate)."""
    if conn.invalidated or conn.closed:
        return None
    try:
        return conn.info
    except Exception:  # noqa: BLE001 - an unusable connection carries no marks
        return None


def _reset(info: dict[str, Any] | None) -> None:
    if info is None:
        return
    info.pop(_PHASE_KEY, None)
    info.pop(_REMAINDER_KEY, None)
    info.pop(_STARTED_KEY, None)


def _transaction_status(dbapi_connection: Any) -> pq.TransactionStatus:
    return dbapi_connection.info.transaction_status


def _is_rollback_to_savepoint(context: Any) -> bool:
    compiled = getattr(context, "compiled", None)
    return isinstance(getattr(compiled, "statement", None), RollbackToSavepointClause)


def _budget_cancel(info: dict[str, Any], exc: BaseException, *,
                   now: float | None = None) -> bool:
    """WB-4: the budget fired when the last remainder set was at most the
    time the cancelled statement ran, measured on the client, plus
    ``WB4_CLOCK_TOLERANCE_MS``. All signals are required: SQLSTATE
    ``57014``, a remainder and a start mark set by this listener for the
    cancelled statement (cleared at every transaction boundary), and the
    elapsed time within the tolerance of the remainder. A cancel that
    arrives earlier (an operator's ``pg_cancel_backend``, any other
    cancel) stays ``statement_cancelled``. The tolerance only attributes
    an error; no timeout and no budget is changed by it."""
    if _sqlstate(exc) != SQLSTATE_QUERY_CANCELED:
        return False
    remainder = info.get(_REMAINDER_KEY)
    started = info.get(_STARTED_KEY)
    if remainder is None or started is None:
        return False
    elapsed_ms = ((time.monotonic() if now is None else now) - started) * 1000
    return remainder <= elapsed_ms + WB4_CLOCK_TOLERANCE_MS


# --- Installation -----------------------------------------------------------


def install_transaction_budget(engine: Engine, budgets: IngestionBudgets) -> TransactionBudget:
    """Install the listeners on an ingestion engine under construction.
    Refuses the general engine and an engine that already carries the
    marker or the listeners (BG-4)."""
    from app.ingestion import engine as ingestion_engine

    if ingestion_engine._is_general_engine(engine):  # noqa: SLF001
        raise ConfigurationError("The transaction budget cannot be installed on the "
                                 "general engine")
    if ingestion_engine.MARKER_KEY in ingestion_engine._engine_info(engine):  # noqa: SLF001
        raise ConfigurationError("The engine already carries an ingestion marker")
    if installed_budget(engine) is not None:
        raise ConfigurationError("The engine already carries a transaction budget")
    budget = TransactionBudget(budgets)
    for name in _EVENTS:
        event.listen(engine, name, getattr(budget, name))
    engine.__dict__["_cm_transaction_budget"] = budget
    return budget


def installed_budget(engine: Engine) -> TransactionBudget | None:
    """The budget installed on ``engine`` if every listener is registered."""
    budget = getattr(engine, "__dict__", {}).get("_cm_transaction_budget")
    if not isinstance(budget, TransactionBudget):
        return None
    if not all(event.contains(engine, name, getattr(budget, name)) for name in _EVENTS):
        return None
    return budget


# --- Classification helpers (6.11.9.7) --------------------------------------


def _sqlstate(exc: BaseException) -> str | None:
    original = getattr(exc, "orig", exc)
    return getattr(original, "sqlstate", None)


def sqlstate_of(exc: BaseException) -> str | None:
    """The SQLSTATE of a wrapped (``DBAPIError.orig``), raw or
    commit-preparation error."""
    if isinstance(exc, IngestionCommitPreparationError):
        return _sqlstate(exc.original)
    return _sqlstate(exc)


def commit_phase_of(exc: BaseException) -> str | None:
    """``preparing`` (phase (a)), ``dbapi_commit`` (phase (b)) or ``None``
    (not a commit failure)."""
    if isinstance(exc, IngestionCommitPreparationError):
        return COMMIT_PREPARING
    return getattr(exc, _PHASE_ATTRIBUTE, None)


def is_budget_cancel(exc: BaseException) -> bool:
    """WB-4: a ``57014`` attributed to the transaction budget."""
    if isinstance(exc, IngestionCommitPreparationError):
        return exc.budget_cancel
    return bool(getattr(exc, _BUDGET_ATTRIBUTE, False))


def connection_lost(exc: BaseException) -> bool:
    """*Lost* in the sense of the matrix: SQLAlchemy invalidated the
    connection (psycopg ``closed``/``broken``), or a class-08 SQLSTATE."""
    if isinstance(exc, IngestionCommitPreparationError) and exc.connection_lost:
        return True
    if isinstance(exc, DBAPIError) and exc.connection_invalidated:
        return True
    return (sqlstate_of(exc) or "").startswith(_CONNECTION_EXCEPTION_CLASS)


def database_failure_summary(exc: BaseException, *, heartbeat: bool = False) -> str | None:
    """The summary of 6.11.9.7 for a database error in an importer
    transaction, or ``None`` when the summary stays as it is today
    (``Database error (<type>)``). Categories are never changed here."""
    if commit_phase_of(exc) == COMMIT_DBAPI:
        return SUMMARY_COMMIT_OUTCOME_UNCERTAIN                     # row 2
    state = sqlstate_of(exc)
    if state == SQLSTATE_IDLE_IN_TRANSACTION_TIMEOUT:
        return SUMMARY_IDLE_IN_TRANSACTION_TIMEOUT                  # row 5
    if state == SQLSTATE_QUERY_CANCELED:                            # row 3, WB-4
        return (SUMMARY_TRANSACTION_BUDGET_EXCEEDED if is_budget_cancel(exc)
                else SUMMARY_STATEMENT_CANCELLED)
    if state == SQLSTATE_LOCK_NOT_AVAILABLE:                        # row 4
        return SUMMARY_IMPORT_RUN_LOCK_TIMEOUT if heartbeat else SUMMARY_IMPORTER_LOCK_TIMEOUT
    if connection_lost(exc):                                        # rows 8, 9, 13
        return SUMMARY_DATABASE_CONNECTION_LOST
    return None                                                     # rows 6, 7, 9-12
