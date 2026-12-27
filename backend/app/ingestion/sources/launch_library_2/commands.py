"""Command implementations behind ``python -m app.cli`` for LL2 and
generic ingestion maintenance (``ll2-register-source``, ``ll2-import``,
``ingestion fail-stale``).

Each function returns ``(exit_code, text)``; the CLI only prints. None of
them touches the domain tables (``Source`` and its relations).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import ConfigurationError, Settings, get_settings
from app.ingestion.engine import check_ingestion_session_factory
from app.ingestion.redaction import get_ingestion_logger
from app.ingestion.requests.errors import RequestRegisterConfigurationError
from app.ingestion.requests.recovery import (
    FailStaleReport,
    StaleRunRecovery,
    StepHook,
)
from app.ingestion.registry import AdapterRegistry, adapter_registry
from app.ingestion.sources import register_default_adapters
from app.ingestion.sources.launch_library_2.config import (
    ACCOUNT_SCOPE_KEYS,
    SOURCE_HOSTS,
    SOURCE_NAMES,
    LL2Settings,
    check_paging_bounds,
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
from app.services.ingestion_service import ExternalDataSourceService

logger = get_ingestion_logger()

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_STUCK = 3
# ``ingestion fail-stale`` incomplete because of an account-scope lock
# timeout (D32, decision 123; checked free on 2026-12-22).
EXIT_INCOMPLETE = 4
STATUS_RUN_LIMIT = 10

# Run commands of ``ll2-import`` that start or resume a run (6.12.10).
RUN_ACTIONS = ("initial", "incremental", "reconcile", "retry")

# The WP6b conditions that must hold before WP6a may be used
# operationally (D33, decision 139; implementation design 6.12.10,
# 6.11.8). None of them exists in WP6a, so the refusal always applies;
# there is deliberately no environment switch to bypass it.
WP6B_START_CONDITIONS = (
    "HTTP watchdog active (decision 102, O-32i)",
    "importer lock timeout configured (decision 101, O-40)",
    "transaction budget W configured and its mechanism active (decisions 103, 107, O-41)",
    "heartbeat margin rule satisfied (decision 93)",
)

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
            ),
            account_scope_key=ACCOUNT_SCOPE_KEYS[source_key],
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
    except IntegrityError:
        # A deferred check failed at commit (O-13, section 4.5): with the
        # scope looked up before any insert this is a programming error,
        # never retried. The driver message is not echoed.
        db.rollback()
        logger.error(
            "ll2-register-source: commit of data source %r refused by a "
            "database integrity check; nothing registered",
            source_key,
        )
        return EXIT_ERROR, (
            f"Error: data source '{source_key}' could not be registered: the "
            "database refused the commit (integrity check); nothing changed"
        )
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


def wp6b_start_conditions_missing() -> list[str]:
    """The WP6b start conditions that are not met. In WP6a none of their
    mechanisms exists, so every condition is missing (decision 139)."""
    return list(WP6B_START_CONDITIONS)


def run_start_refusal() -> str | None:
    """The fail-closed start-up refusal of 6.12.10 (D33, decision 139)
    for ``ll2-import initial|incremental|reconcile|retry``; ``None`` only
    once every WP6b condition is met. ``status`` is never refused."""
    missing = wp6b_start_conditions_missing()
    if not missing:
        return None
    return (
        "Configuration error: LL2 import runs are not enabled. The request "
        "governance of phase 3.5.3 (WP6a) may not be used operationally before "
        "WP6b is implemented and validated (decision 139). Missing: "
        + "; ".join(missing)
    )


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
    if report.stored_run_status and report.stored_run_status != report.status:
        lines.append(f"  stored run status: {report.stored_run_status} (not changed by "
                     "this command)")
    for note in report.notes:
        lines.append(f"  note: {note}")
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
        check_paging_bounds(settings)  # D34, decision 149
        # The importer boundary of WP6b.1 (6.11.9.6): only the marked
        # ingestion engine, built with the current settings; checked again
        # by ``LL2Importer.run``/``retry`` for direct callers.
        check_ingestion_session_factory(session_factory, get_settings())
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
    # Only a final, successful run status exits 0: a failed run, a
    # completion lock timeout (still running) and an uncertain outcome
    # exit 1 (decisions 135, 137, 142).
    ok = report.status in ("completed", "completed_with_warnings")
    return (EXIT_OK if ok else EXIT_ERROR), format_report(report)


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
    *,
    settings: Settings | None = None,
    step_hook: StepHook | None = None,
) -> tuple[int, str]:
    """``ingestion fail-stale``: recover stale running runs and their open
    request rows, one run per transaction, then run the request backstop
    (D32, decisions 122-129; implementation design 7.1-7.3).

    The stale threshold is the one central setting
    ``INGESTION_STALE_AFTER_MINUTES`` (decision 67) and the lock timeout
    ``INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`` (decision 97), both read
    through ``get_settings()``; no threshold or clock is accepted from
    the caller. Staleness is decided on the database clock.

    Exit codes (decision 123): ``0`` completed (also when runs were
    skipped because a live writer held their lock), ``4`` incomplete
    because of an account-scope lock timeout, ``1`` stopped or an
    integrity finding; precedence ``1`` > ``4`` > ``0``.

    ``step_hook`` is for deterministic tests only (default ``None``: no
    effect).
    """
    settings = settings if settings is not None else get_settings()
    minutes = settings.ingestion_stale_after_minutes
    threshold = (
        f"Stale threshold: {minutes} min (INGESTION_STALE_AFTER_MINUTES)"
    )
    logger.info(
        "ingestion fail-stale: INGESTION_STALE_AFTER_MINUTES=%s", minutes
    )
    try:
        recovery = StaleRunRecovery(
            db,
            stale_after=timedelta(minutes=minutes),
            lock_timeout=timedelta(
                seconds=settings.ingestion_register_lock_timeout_seconds),
            step_hook=step_hook,
        )
    except (ValueError, RequestRegisterConfigurationError) as exc:
        return EXIT_ERROR, f"{threshold}\nError: {exc}"
    report = recovery.run()
    return fail_stale_exit_code(report), "\n".join(
        [threshold, *format_fail_stale_report(report)])


def fail_stale_exit_code(report: FailStaleReport) -> int:
    if report.stopped or report.integrity_findings:
        return EXIT_ERROR
    if report.incomplete:
        return EXIT_INCOMPLETE
    return EXIT_OK


def _capped(items: list, render: Callable[[object], str], separator: str = ", ") -> str:
    shown = separator.join(render(item) for item in items[:STATUS_RUN_LIMIT])
    rest = len(items) - STATUS_RUN_LIMIT
    return shown + (f"{separator}... and {rest} more" if rest > 0 else "")


def _run_ids(candidates: list) -> str:
    return _capped(candidates, lambda c: f"#{c.run_id}")


def format_fail_stale_report(report: FailStaleReport) -> list[str]:
    """The report of decision 125: run ids and request counts, never
    request ids; every id list capped at ``STATUS_RUN_LIMIT``."""
    lines = [
        f"Stale runs: recovered {len(report.recovered)}, "
        f"skipped (locked) {len(report.locked)}, "
        f"no longer stale {len(report.no_longer_stale)}, "
        f"not running {len(report.not_running)}, "
        f"skipped (scope lock timeout) {len(report.skipped_scope_timeout)}, "
        f"integrity findings {len(report.integrity_findings)}"
    ]
    for run in report.recovered[:STATUS_RUN_LIMIT]:
        lines.append(
            f"  #{run.run_id} ({run.source_key}): failed (interrupted); "
            f"requests not_sent={run.not_sent} unknown={run.unknown}"
        )
    if len(report.recovered) > STATUS_RUN_LIMIT:
        lines.append(f"  ... and {len(report.recovered) - STATUS_RUN_LIMIT} more recovered")
    if report.locked:
        lines.append(f"  locked: {_run_ids(report.locked)}")
    if report.skipped_scope_timeout:
        lines.append(
            "  skipped (scope lock timeout): "
            f"{_run_ids(report.skipped_scope_timeout)}"
        )
    for candidate, finding in report.integrity_findings[:STATUS_RUN_LIMIT]:
        lines.append(f"  integrity: #{candidate.run_id} ({candidate.source_key}): {finding}")
    if len(report.integrity_findings) > STATUS_RUN_LIMIT:
        lines.append(
            f"  ... and {len(report.integrity_findings) - STATUS_RUN_LIMIT} "
            "more integrity findings"
        )

    if not report.backstop_ran:
        lines.append("Backstop (ended runs): not run (command stopped)")
    else:
        not_sent = sum(result.not_sent for result in report.backstop)
        unknown = sum(result.unknown for result in report.backstop)
        run_ids = sorted({run_id for result in report.backstop for run_id in result.run_ids})
        line = (
            f"Backstop (ended runs): requests not_sent={not_sent} unknown={unknown} "
            f"in {len(report.backstop)} scope{'' if len(report.backstop) == 1 else 's'}"
        )
        if run_ids:
            line += "; runs " + _capped(run_ids, lambda run_id: f"#{run_id}")
        lines.append(line)
        if report.backstop_skipped:
            lines.append(
                "  skipped (scope lock timeout): scope "
                + _capped(report.backstop_skipped, lambda scope: scope.scope_key)
            )

    if report.timed_out_scopes:
        lines.append(
            "Incomplete: account scope lock timeout on "
            + _capped(
                report.timed_out_scopes,
                lambda item: f"{item[0].scope_key} "
                f"({'stale runs' if item[1] == 'stale_runs' else 'backstop'})",
            )
            + "; run `python -m app.cli ingestion fail-stale` again later"
        )
    if report.integrity_findings:
        lines.append(
            "Integrity: runs without an account-scope link were left unchanged; "
            "the link is not repaired automatically"
        )
    if report.stop is not None:
        lines.extend(_format_stop(report))
    return lines


def _format_stop(report: FailStaleReport) -> list[str]:
    stop = report.stop
    phase = {
        "candidates": "the candidate query",
        "stale_runs": "the stale-run loop",
        "backstop": "the backstop",
    }.get(stop.phase, stop.phase)
    item = (f"run #{stop.run_id}" if stop.run_id is not None
            else f"backstop scope {stop.scope.scope_key}" if stop.scope is not None
            else None)
    committed = [f"#{run.run_id}" for run in report.recovered]
    committed_scopes = [result.scope_key for result in report.backstop]
    lines = [f"Stopped: {stop.error_type} during {phase}"]
    lines.append(
        "  committed: "
        + (_capped(committed, str) if committed else "no runs")
        + ("; backstop scopes " + _capped(committed_scopes, str)
           if committed_scopes else "")
    )
    if item is not None and stop.outcome == "uncertain":
        lines.append(
            f"  outcome uncertain: {item} (the commit did not confirm; the "
            "change may or may not be stored); run "
            "`python -m app.cli ingestion fail-stale` again"
        )
    elif item is not None:
        lines.append(f"  not executed: {item} (rolled back)")
    not_processed = []
    if report.not_processed_runs:
        not_processed.append("runs " + _run_ids(report.not_processed_runs))
    if report.not_processed_scopes:
        not_processed.append(
            "backstop scopes "
            + _capped(report.not_processed_scopes, lambda scope: scope.scope_key)
        )
    if not report.backstop_ran:
        not_processed.append("the backstop was not run")
    lines.append("  not processed: " + ("; ".join(not_processed) or "nothing"))
    return lines
