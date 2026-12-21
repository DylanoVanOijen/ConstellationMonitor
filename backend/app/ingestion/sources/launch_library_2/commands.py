"""Command implementations behind ``python -m app.cli`` for LL2 and
generic ingestion maintenance (``ll2-register-source``, ``ll2-import``,
``ingestion fail-stale``).

Each function returns ``(exit_code, text)``; the CLI only prints. None of
them touches the domain tables (``Source`` and its relations).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import ConfigurationError
from app.ingestion.registry import AdapterRegistry, adapter_registry
from app.ingestion.sources import register_default_adapters
from app.ingestion.sources.launch_library_2.config import (
    SOURCE_HOSTS,
    SOURCE_NAMES,
    LL2Settings,
)
from app.ingestion.sources.launch_library_2.importer import (
    ClientFactory,
    ImportReport,
    LL2Importer,
    LL2ImportError,
    checkpoint_age,
    checkpoint_stuck,
    find_checkpoint,
    latest_logical_runs,
    parse_warning_summary,
    utcnow,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LL2Scope,
    LL2SourceConfiguration,
    format_api_datetime,
)
from app.models.ingestion import ExternalDataSource
from app.schemas.ingestion import ExternalDataSourceCreate
from app.services.errors import ServiceConflictError, ServiceValidationError
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ImportRunService,
)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_STUCK = 3
STATUS_RUN_LIMIT = 10

KIND_BY_COMMAND = {
    "initial": "initial",
    "incremental": "incremental",
    "reconcile": "reconciliation",
}


def _registry(registry: AdapterRegistry | None) -> AdapterRegistry:
    if registry is None:
        register_default_adapters()
        return adapter_registry
    return registry


def register_source_command(
    db: Session,
    source_key: str,
    *,
    net_from: date | None = None,
    net_to: date | None = None,
    include_suborbital: bool = False,
    registry: AdapterRegistry | None = None,
) -> tuple[int, str]:
    """Register an LL2 data source with its scope (idempotent).

    Registering a key that already exists with exactly the same scope
    changes nothing and succeeds. A different scope is refused: the scope
    of a registered data source is never changed, because its runs and
    checkpoint belong to that scope. Use another data source key instead.
    """
    if source_key not in SOURCE_HOSTS:
        return EXIT_ERROR, f"Unknown LL2 data source '{source_key}'"
    scope_values: dict[str, object] = {"include_suborbital": include_suborbital}
    if net_from is not None:
        scope_values["net_from"] = net_from
    if net_to is not None:
        scope_values["net_to"] = net_to
    try:
        scope = LL2Scope(**scope_values)
    except ValueError as exc:
        return EXIT_ERROR, f"Error: {exc}"

    existing = _existing_registration(db, source_key, scope)
    if existing is not None:
        return existing
    try:
        source = ExternalDataSourceService(db, _registry(registry)).create_data_source(
            ExternalDataSourceCreate(
                key=source_key,
                name=SOURCE_NAMES[source_key],
                base_url=f"https://{SOURCE_HOSTS[source_key]}",
                configuration=LL2SourceConfiguration(scope=scope).model_dump(mode="json"),
            )
        )
        db.commit()
    except ServiceConflictError:
        # Registered concurrently: compare with what was stored.
        db.rollback()
        existing = _existing_registration(db, source_key, scope)
        if existing is not None:
            return existing
        return EXIT_ERROR, f"Error: data source '{source_key}' could not be registered"
    except (ServiceValidationError, ValueError) as exc:
        db.rollback()
        return EXIT_ERROR, f"Error: {exc}"
    return EXIT_OK, (
        f"Registered data source '{source.key}' (id={source.id}) with scope "
        f"{scope.model_dump(mode='json')}"
    )


def _existing_registration(
    db: Session, source_key: str, scope: LL2Scope
) -> tuple[int, str] | None:
    """None when the key is not registered; otherwise the outcome of a
    re-registration (read-only: an existing data source is never changed)."""
    source = db.scalar(
        select(ExternalDataSource).where(ExternalDataSource.key == source_key)
    )
    if source is None:
        return None
    try:
        stored = LL2SourceConfiguration.model_validate(source.configuration or {}).scope
    except ValueError:
        return EXIT_ERROR, (
            f"Error: data source '{source_key}' is registered with an invalid "
            "LL2 configuration; nothing changed"
        )
    if stored == scope:
        return EXIT_OK, (
            f"Data source '{source_key}' (id={source.id}) is already registered "
            f"with this scope {stored.model_dump(mode='json')}; nothing changed"
        )
    return EXIT_ERROR, (
        f"Error: data source '{source_key}' is already registered with scope "
        f"{stored.model_dump(mode='json')}, not {scope.model_dump(mode='json')}. "
        "The scope of a registered data source cannot be changed (its runs and "
        "checkpoint belong to it); register a separate data source instead. "
        "Nothing changed."
    )


def _settings(source_key: str, environ: Mapping[str, str]) -> LL2Settings:
    return LL2Settings.for_source(source_key, environ)


def format_report(report: ImportReport) -> str:
    lines = [
        f"Import run {report.import_run_id} ({report.kind}, attempt "
        f"{report.attempt}): {report.status}",
        f"  run_key: {report.run_key}",
        f"  window: {format_api_datetime(report.window_from)} .. "
        f"{format_api_datetime(report.window_to)}",
        "  records: " + ", ".join(f"{k}={v}" for k, v in report.counts.items()),
        f"  requests: {report.requests}",
    ]
    if report.error_category:
        lines.append(f"  error: {report.error_category}: {report.error_summary}")
    if report.warnings:
        lines.append(f"  warnings ({len(report.warnings)}):")
        lines += [f"  {w.line()}" for w in report.warnings]
    if report.findings:
        lines.append(f"  findings ({len(report.findings)}):")
        lines += [
            f"  - {f.entity_type} {f.external_id} {f.category}"
            + (f" {f.detail}" if f.detail else "")
            for f in report.findings
        ]
    return "\n".join(lines)


def import_command(
    session_factory: sessionmaker[Session],
    source_key: str,
    action: str,
    *,
    run_id: int | None = None,
    environ: Mapping[str, str],
    registry: AdapterRegistry | None = None,
    client_factory: ClientFactory | None = None,
    clock: Callable[[], datetime] = utcnow,
) -> tuple[int, str]:
    """``ll2-import initial|incremental|reconcile|retry``."""
    try:
        settings = _settings(source_key, environ)
    except ConfigurationError as exc:
        return EXIT_ERROR, f"Configuration error: {exc}"
    importer = LL2Importer(
        session_factory, settings, client_factory=client_factory,
        clock=clock, registry=_registry(registry),
    )
    try:
        if action == "retry":
            if run_id is None:
                return EXIT_ERROR, "retry needs --run-id"
            report = importer.retry(run_id)
        else:
            report = importer.run(KIND_BY_COMMAND[action])
    except LL2ImportError as exc:
        return EXIT_ERROR, f"Error: {exc}"
    return (EXIT_ERROR if report.status == "failed" else EXIT_OK), format_report(report)


def status_command(
    db: Session,
    source_key: str,
    *,
    environ: Mapping[str, str],
    now: datetime | None = None,
) -> tuple[int, str]:
    """``ll2-import status``: checkpoint and its age, latest logical runs,
    failed runs, warning categories and the stuck-checkpoint warning
    (non-zero exit code when stuck)."""
    now = now or utcnow()
    try:
        settings = _settings(source_key, environ)
    except ConfigurationError as exc:
        return EXIT_ERROR, f"Configuration error: {exc}"
    source = db.scalar(
        select(ExternalDataSource).where(ExternalDataSource.key == source_key)
    )
    if source is None:
        return EXIT_ERROR, f"Data source '{source_key}' is not registered"
    try:
        scope = LL2SourceConfiguration.model_validate(source.configuration or {}).scope
    except ValueError:
        return EXIT_ERROR, f"Data source '{source_key}' has an invalid LL2 configuration"

    checkpoint = find_checkpoint(db, source.id, scope)
    age = checkpoint_age(checkpoint, now)
    runs = latest_logical_runs(db, source.id)
    stuck = checkpoint_stuck(runs, scope, settings.checkpoint_stuck_threshold)

    lines = [
        f"Data source: {source.key} ({'active' if source.is_active else 'inactive'})",
        f"Scope: {scope.model_dump(mode='json')} [{scope.fingerprint()}]",
        "Checkpoint: "
        + ("none (run an initial import)" if checkpoint is None else
           f"{format_api_datetime(checkpoint)} (age {_format_age(age)})"),
    ]
    if stuck.stuck:
        since = format_api_datetime(stuck.since) if stuck.since else "unknown"
        lines.append(
            f"WARNING: checkpoint stuck since {since}: "
            f"{stuck.consecutive_warning_runs} consecutive runs ended "
            "completed_with_warnings"
        )
    lines.append(f"Latest runs (latest attempt per run_key, newest first, "
                 f"at most {STATUS_RUN_LIMIT}):")
    for run in runs[:STATUS_RUN_LIMIT]:
        lines.append(
            f"  #{run.id} {run.run_key} attempt={run.attempt} {run.status}"
            + (f" error={run.error_category}" if run.error_category else "")
            + f" received={run.records_received} created={run.records_created}"
            f" updated={run.records_updated} unchanged={run.records_unchanged}"
            f" failed={run.records_failed}"
        )
        categories, items = parse_warning_summary(run.error_summary)
        if categories:
            lines.append("    categories: " + ",".join(
                f"{name}:{count}" for name, count in sorted(categories.items())))
            lines += [f"    {item}" for item in items]
    failed = [run for run in runs if run.status == "failed"]
    if failed:
        lines.append("Failed runs (retry with: ll2-import retry --run-id <id>):")
        lines += [
            f"  #{run.id} {run.run_key} attempt={run.attempt} "
            f"{run.error_category}: {run.error_summary}"
            for run in failed[:STATUS_RUN_LIMIT]
        ]
    return (EXIT_STUCK if stuck.stuck else EXIT_OK), "\n".join(lines)


def _format_age(age: timedelta | None) -> str:
    if age is None:
        return "-"
    hours, rest = divmod(int(age.total_seconds()), 3600)
    days, hours = divmod(hours, 24)
    return f"{days}d {hours}h {rest // 60}m"


def fail_stale_command(
    db: Session,
    stale_after: timedelta,
    *,
    now: datetime | None = None,
) -> tuple[int, str]:
    """``ingestion fail-stale``: mark running runs without a heartbeat as
    failed (``interrupted``)."""
    try:
        failed = ImportRunService(db).fail_stale_import_runs(
            stale_after, now=now or datetime.now(timezone.utc)
        )
        db.commit()
    except ServiceValidationError as exc:
        db.rollback()
        return EXIT_ERROR, f"Error: {exc}"
    if not failed:
        return EXIT_OK, "No stale import runs"
    return EXIT_OK, "Marked as failed (interrupted): " + ", ".join(
        f"#{run.id} ({run.data_source.key})" for run in failed
    )
