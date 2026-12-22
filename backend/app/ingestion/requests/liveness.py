"""The one definition of "run is stale" (implementation design 6.5).

Introduced in WP4 for the gate (D28, decision 108). Since WP5 (D32,
decision 122) the same predicate is used by stale-run recovery
(``ingestion fail-stale``, ``recovery.py``) and by the read-only
diagnostic ``ImportRunService.find_stale_import_runs``; both build their
query with ``stale_running_runs_query``. There is no
``coalesce(heartbeat_at, started_at)`` fallback anywhere: a run without
a heartbeat is stale (decision 68).
"""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import DateTime, Select, func, literal, or_, select

from app.models.external_api import ExternalDataSourceAccountScope
from app.models.ingestion import ImportRun


def database_clock():
    """``clock_timestamp()`` typed as ``timestamptz`` (decision 69)."""
    return func.clock_timestamp(type_=DateTime(timezone=True))


def stale_run_predicate(now: Any, stale_after: timedelta):
    """SQL expression: the run has no heartbeat, or its heartbeat is older
    than ``now - stale_after``. The comparison is strict: a heartbeat
    exactly at the cutoff is not stale.

    ``now`` is a ``clock_timestamp()`` read after the locks (the gate: after
    the scope lock; recovery: after the scope and run locks), given as a
    ``datetime`` (bound value) or as a SQL expression.
    """
    if stale_after <= timedelta(0):
        raise ValueError("stale_after must be positive")
    if isinstance(now, datetime):
        cutoff = literal(now - stale_after, DateTime(timezone=True))
    else:
        cutoff = now - stale_after
    return or_(ImportRun.heartbeat_at.is_(None), ImportRun.heartbeat_at < cutoff)


def stale_running_runs_query(stale_after: timedelta, *columns: Any) -> Select:
    """The shared query builder of decision 122: ``running`` runs that are
    stale on the database clock, ordered by id, without any lock.

    ``columns`` defaults to ``ImportRun.id`` and the account scope of the
    run's source (``LEFT JOIN`` on the link table, never an inner join:
    a missing link must surface as an integrity finding, decision 128).
    The link's primary key is the source id, so the join never
    duplicates a run.
    """
    if not columns:
        columns = (ImportRun.id, ExternalDataSourceAccountScope.account_scope_id)
    return (
        select(*columns)
        .select_from(ImportRun)
        .outerjoin(
            ExternalDataSourceAccountScope,
            ExternalDataSourceAccountScope.external_data_source_id
            == ImportRun.external_data_source_id,
        )
        .where(
            ImportRun.status == "running",
            stale_run_predicate(database_clock(), stale_after),
        )
        .order_by(ImportRun.id)
    )
