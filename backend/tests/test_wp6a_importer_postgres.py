"""WP6a.2: the LL2 importer with the real request register on PostgreSQL
(TEST_DATABASE_URL) and the simulated LL2 (``httpx.MockTransport``; no
real request): registration around every attempt, transaction hygiene
(HY-1 ... HY-8; D34, decision 146), the failure and completion through
the terminal transition guard with N4 (N4-1; decisions 137, 142),
decision 81 reports, the completion lock timeout (CG-7, importer part)
and the WP6b start-up refusal (SU-1; decision 139).

Implementation design 6.12, 9.4-9.6, 12.6.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

from app import cli
from app.config import Settings, get_settings
from app.ingestion.registry import AdapterRegistry
from app.ingestion.requests.run_termination import STEP_FAILURE_BEFORE_COMMIT
from app.ingestion.requests.register import RequestRegister
from app.ingestion.sources.launch_library_2 import commands
from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.adapter import register_launch_library_2
from app.ingestion.sources.launch_library_2.client import LL2RequestGovernanceError
from app.ingestion.sources.launch_library_2.config import ACCOUNT_SCOPE_KEYS, LL2Settings
from app.ingestion.sources.launch_library_2.importer import LL2Importer
from app.models.ingestion import ImportRun
from app.schemas.ingestion import ExternalDataSourceCreate
from app.services.ingestion_service import ExternalDataSourceService
from ingestion_support import ingestion_pg, pg  # noqa: F401  (fixture)
from ll2_fake import HOST, NOW, FakeLL2, launch_id, make_launch
from request_register_support import end_run, hold_scope_lock, run_row

KEY = "launch_library_2"
SCOPE_KEY = ACCOUNT_SCOPE_KEYS[KEY]
T = datetime(2026, 1, 1, tzinfo=timezone.utc)
DAY = timedelta(days=1)


def app_settings(lock_timeout_seconds: int = 10) -> Settings:
    return Settings.from_env({
        "APP_ENV": "test",
        "INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS": str(lock_timeout_seconds),
    })


class Clock:
    def __init__(self, now: datetime = NOW, on_call=None):
        self.now = now
        self.calls = 0
        self.on_call = on_call

    def __call__(self) -> datetime:
        self.calls += 1
        if self.on_call is not None:
            self.on_call(self.calls)
        return self.now


@pytest.fixture
def registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    register_launch_library_2(registry)
    return registry


@pytest.fixture
def source(ingestion_pg, registry):  # noqa: F811
    with ingestion_pg() as db:
        ExternalDataSourceService(db, registry).create_data_source(
            ExternalDataSourceCreate(key=KEY, name="Launch Library 2",
                                     base_url=f"https://{HOST}",
                                     configuration={"scope": {}}),
            account_scope_key=SCOPE_KEY)
        db.commit()
    return ingestion_pg


class Capture:
    """A client factory that keeps the importer's hooks, so a test can
    look at both sessions and wrap the register or the heartbeat."""

    def __init__(self, fake: FakeLL2, config: LL2Settings, wrap=None):
        self.fake = fake
        self.config = config
        self.wrap = wrap
        self.hooks = None
        self.heartbeats = 0

    def __call__(self, hooks):
        original = hooks.heartbeat

        def counted():
            self.heartbeats += 1
            original()

        hooks = type(hooks)(hooks.register, counted, hooks.importer_in_transaction)
        if self.wrap is not None:
            hooks = self.wrap(hooks)
        self.hooks = hooks
        return self.fake.client(self.config, hooks)

    @property
    def importer_session(self):
        return self.hooks.importer_in_transaction.__self__


def make_importer(pg, registry, fake, clock=None, *, lock_timeout_seconds=10,  # noqa: F811
                  wrap=None, **settings):
    values = dict(source_key=KEY, base_url=f"https://{HOST}", host=HOST, page_size=5)
    values.update(settings)
    config = LL2Settings(**values)
    clock = clock or Clock()
    fake.server_time = lambda: clock.now
    capture = Capture(fake, config, wrap)
    importer = LL2Importer(pg, config, client_factory=capture, clock=clock,
                           registry=registry,
                           app_settings=app_settings(lock_timeout_seconds))
    return importer, capture


def request_rows(pg, run_id=None):  # noqa: F811
    with pg() as db:
        sql = "SELECT * FROM external_api_requests"
        params = {}
        if run_id is not None:
            sql += " WHERE import_run_id = :run"
            params["run"] = run_id
        rows = [dict(r) for r in db.execute(text(sql + " ORDER BY id"), params).mappings()]
        db.rollback()
    return rows


def import_runs(pg):  # noqa: F811
    """The stored runs, read in a closed session (no transaction left
    open: an open one would block the schema teardown)."""
    with pg() as db:
        return list(db.scalars(select(ImportRun).order_by(ImportRun.id)))


def spread(n, start=T, step=timedelta(hours=1), first_id=1, **kw):
    return [make_launch(first_id + i, start + i * step, **kw) for i in range(n)]


# --- One row per HTTP attempt; stored equals sent (AL-11, LL2-I flows) -----------------


def test_every_attempt_is_one_final_row_and_stored_equals_sent(source, registry) -> None:
    fake = FakeLL2([make_launch(i, T) for i in range(1, 8)] + spread(3, start=T + DAY, first_id=8))
    importer, capture = make_importer(source, registry, fake)
    report = importer.run("initial")
    assert report.status == "completed"
    rows = request_rows(source, report.import_run_id)
    assert len(rows) == len(fake.requests) == report.requests
    assert {r["status"] for r in rows} == {"completed"}
    assert all(r["response_body_status"] == "complete" and r["http_status"] == 200 for r in rows)
    types = {r["request_type"] for r in rows}
    assert {"launch_window_list", "launch_next_page", "launch_count"} <= types
    for row, sent in zip(rows, fake.requests):
        assert build.to_stored(row["request_type"], sent.url.path,
                               dict(sent.url.params)) == row["parameters"]
        assert row["account_scope_id"] is not None and row["retry_of_request_id"] is None
    assert capture.heartbeats >= len(rows)  # a committed heartbeat before every attempt


def test_reconciliation_uses_lookup_detail_and_scope_check_rows(source, registry) -> None:
    launches = [make_launch(1, T), make_launch(2, T + DAY), make_launch(3, T + 2 * DAY)]
    fake = FakeLL2(launches)
    clock = Clock()
    assert make_importer(source, registry, fake, clock)[0].run("initial").status == "completed"
    fake.remove(launch_id(2))
    fake.hidden_from_listing.add(launch_id(3))
    clock.now += 7 * DAY
    report = make_importer(source, registry, fake, clock)[0].run("reconciliation")
    rows = request_rows(source, report.import_run_id)
    types = [r["request_type"] for r in rows]
    assert {"launch_id_lookup", "launch_detail", "launch_scope_check"} <= set(types)
    lookup = next(r for r in rows if r["request_type"] == "launch_id_lookup")
    assert set(lookup["parameters"]["ids"]) == {launch_id(2), launch_id(3)}
    assert lookup["parameters"]["limit"] == "2"
    assert {(f.category, f.external_id) for f in report.findings} >= {
        ("not_found_at_source", launch_id(2))}
    assert {r["status"] for r in rows} == {"completed"}
    assert any(r["http_status"] == 404 for r in rows)   # the detail miss, an answer


def test_retries_are_new_rows_with_retry_references(source, registry) -> None:
    fake = FakeLL2(spread(2))
    state = {"left": 2}

    def flaky(fake, request):
        if state["left"]:
            state["left"] -= 1
            return httpx.Response(503) if state["left"] else httpx.Response(
                429, headers={"Retry-After": "1"})
        return None

    fake.before = flaky
    importer, capture = make_importer(source, registry, fake)
    report = importer.run("initial")
    assert report.status == "completed"
    rows = request_rows(source, report.import_run_id)
    first, second, third = rows[:3]
    assert (first["http_status"], second["http_status"]) == (503, 429)
    assert (second["retry_of_request_id"], second["retry_reason"]) == (first["id"], "http_5xx")
    assert (third["retry_of_request_id"], third["retry_reason"]) == (
        second["id"], "after_rate_limit_wait")
    assert first["parameters"] == second["parameters"] == third["parameters"]
    # HY-6: a heartbeat before every attempt (and on the 429 wait).
    assert capture.heartbeats >= len(rows) + 1


# --- HY-1 ... HY-5: no transaction around HTTP ----------------------------------------


def test_hy5_no_open_transaction_during_http(source, registry) -> None:
    fake = FakeLL2([make_launch(i, T) for i in range(1, 8)] + spread(4, start=T + DAY, first_id=8))
    seen: list[tuple[bool, bool]] = []
    importer, capture = make_importer(source, registry, fake)

    def check(fake, request):
        seen.append((capture.importer_session.in_transaction(),
                     capture.hooks.register.in_transaction()))
        return None

    fake.before = check
    assert importer.run("reconciliation").status in ("completed", "completed_with_warnings")
    assert seen and set(seen) == {(False, False)}


def test_hy2_control_a_failure_plans_nothing(source, registry) -> None:
    fake = FakeLL2(spread(2))

    def wrap(hooks):
        original = hooks.heartbeat
        session = hooks.importer_in_transaction.__self__

        def heartbeat_then_read():
            original()
            session.execute(text("SELECT 1"))   # leaves a read transaction open

        return type(hooks)(hooks.register, heartbeat_then_read, hooks.importer_in_transaction)

    importer, _ = make_importer(source, registry, fake, wrap=wrap)
    with pytest.raises(LL2RequestGovernanceError, match="control A"):
        importer.run("initial")
    (run,) = import_runs(source)
    assert (run.status, run.error_category) == ("failed", "internal_error")
    assert request_rows(source) == [] and fake.requests == []


def test_hy4_hy7_lazy_load_after_the_gate_is_caught_by_control_b(source, registry) -> None:
    fake = FakeLL2(spread(2))

    def wrap(hooks):
        session = hooks.importer_in_transaction.__self__
        register = hooks.register
        original_gate = register.gate

        def gate_then_lazy_load(handle):
            result = original_gate(handle)
            run = session.get(ImportRun, register._run_id)
            _ = run.status   # expired by the heartbeat commit: a lazy load autobegins
            return result

        register.gate = gate_then_lazy_load
        return hooks

    importer, _ = make_importer(source, registry, fake, wrap=wrap)
    with pytest.raises(LL2RequestGovernanceError, match="control B"):
        importer.run("initial")
    (row,) = request_rows(source)
    assert (row["status"], row["possibly_delivered"], row["error_category"],
            row["error_summary"]) == ("transport_error", False, "internal_error",
                                      "transport_not_started")
    assert fake.requests == []
    (run,) = import_runs(source)
    assert (run.status, run.error_category) == ("failed", "internal_error")


# --- HY-8 and decision 81: the own run ended ------------------------------------------


def test_hy8_heartbeat_refused_for_an_ended_run_is_a_decision_81_report(source, registry) -> None:
    fake = FakeLL2(spread(12, step=DAY))
    state = {"ended": False}
    run_ids: list[int] = []

    def end_after_first(fake, request):
        if not state["ended"]:
            state["ended"] = True
            with source() as db:
                run_ids.append(db.scalar(select(ImportRun.id)))
        return None

    def end_run_after_first_response(call_number):
        # Clock call 2 is the clock check of the first response: end the
        # run from outside (raw, as fail-stale would).
        if call_number == 2 and run_ids:
            end_run(source, run_ids[0], "failed")

    fake.before = end_after_first
    importer, _ = make_importer(source, registry, fake,
                                Clock(on_call=end_run_after_first_response))
    report = importer.run("initial")
    assert (report.status, report.error_category) == ("failed", "internal_error")
    assert report.stored_run_status == "failed"
    assert report.error_summary.startswith(
        f"import_run_not_running: import run {run_ids[0]} is no longer running "
        "(stored status 'failed')")
    stored = run_row(source, run_ids[0])
    assert (stored["status"], stored["error_category"]) == ("failed", "interrupted")  # unchanged
    assert len(request_rows(source)) == 1  # nothing planned after the run ended


# --- Failure through the guard; N4-1 ---------------------------------------------------


def test_failure_goes_through_the_guard_with_the_original_category(source, registry) -> None:
    fake = FakeLL2(spread(2))
    clock = Clock()
    fake_server = NOW + timedelta(minutes=10)
    importer, _ = make_importer(source, registry, fake, clock)
    fake.server_time = lambda: fake_server   # clock skew -> configuration
    report = importer.run("initial")
    assert (report.status, report.error_category, report.transition) == (
        "failed", "configuration", "failed")
    (run,) = import_runs(source)
    assert (run.status, run.error_category) == ("failed", "configuration")
    assert report.notes == []


def test_n4_1_failure_lock_timeout_keeps_the_original_error(source, registry) -> None:
    fake = FakeLL2(spread(2))
    holder = {}

    def grab_scope(call_number):
        if call_number == 2:   # _check_clock: just before the failure transition
            holder["db"] = hold_scope_lock(source, SCOPE_KEY)

    clock = Clock(on_call=grab_scope)
    importer, _ = make_importer(source, registry, fake, clock, lock_timeout_seconds=1)
    fake.server_time = lambda: NOW + timedelta(minutes=10)
    try:
        report = importer.run("initial")
    finally:
        if "db" in holder:
            holder["db"].rollback()
            holder["db"].close()
    assert (report.status, report.error_category) == ("failed", "configuration")
    assert "Clock differs" in report.error_summary          # the original error stays primary
    assert report.transition == "lock_timeout"
    assert any("could not be recorded" in note and "still running" in note
               for note in report.notes)
    assert "interrupted" not in (report.error_category or "")
    (run,) = import_runs(source)
    assert run.status == "running"                           # no run-only fallback
    assert "could not be recorded" in commands.format_report(report)


def test_n4_1_failure_of_a_run_ended_elsewhere_is_reported(source, registry) -> None:
    fake = FakeLL2(spread(2))
    run_ids: list[int] = []

    def end_it(call_number):
        if call_number == 2:
            with source() as db:
                run_ids.append(db.scalar(select(ImportRun.id)))
            end_run(source, run_ids[0], "failed")

    importer, _ = make_importer(source, registry, fake, Clock(on_call=end_it))
    fake.server_time = lambda: NOW + timedelta(minutes=10)
    report = importer.run("initial")
    assert (report.status, report.error_category) == ("failed", "configuration")
    assert report.transition == "not_running" and report.stored_run_status == "failed"
    assert any("decided by another transaction" in note for note in report.notes)
    assert run_row(source, run_ids[0])["error_category"] == "interrupted"


# --- F-02: NOT_EXECUTED and UNCERTAIN failure transitions (N4, decisions 137, 142) -------


def _http_404(fake, request):
    # The listing answers 404: LL2SourceError, category source_error, no retry.
    return httpx.Response(404, json={"detail": "Not found."})


def _assert_original_error_primary(report, text_) -> None:
    assert (report.status, report.error_category) == ("failed", "source_error")
    assert report.error_summary == "Launch Library 2 answered HTTP 404"
    assert "error: source_error: Launch Library 2 answered HTTP 404" in text_


def test_f02_failure_transition_not_executed(source, registry) -> None:
    fake = FakeLL2(spread(2))
    fake.before = _http_404
    importer, _ = make_importer(source, registry, fake)

    def break_before_commit(step, db):
        if step == STEP_FAILURE_BEFORE_COMMIT:
            raise RuntimeError("injected failure after the failure update, before commit")

    importer.guard_step_hook = break_before_commit
    report = importer.run("initial")
    text_ = commands.format_report(report)
    _assert_original_error_primary(report, text_)
    assert report.transition == "not_executed"
    (note,) = [n for n in report.notes if "could not be recorded" in n]
    assert "(RuntimeError)" in note and "still running" in note
    assert "remains the primary error" in note and note in text_
    # No partial terminal transition: the run is untouched and running.
    (run,) = import_runs(source)
    assert (run.status, run.completed_at, run.error_category) == ("running", None, None)
    # Register consistent: the one attempt is final, nothing open or interrupted.
    rows = request_rows(source, run.id)
    assert [(r["status"], r["http_status"], r["error_category"]) for r in rows] == [
        ("completed", 404, None)]                         # 404 is an answer (9.4)
    # Recovery: the run has a fresh heartbeat, so fail-stale leaves it alone.
    assert run.heartbeat_at is not None


@pytest.mark.parametrize("committed", [True, False], ids=["committed", "not_committed"])
def test_f02_failure_transition_uncertain(source, registry, committed) -> None:
    fake = FakeLL2(spread(2))
    fake.before = _http_404
    importer, _ = make_importer(source, registry, fake)
    commits: list[int] = []

    def fail_commit(step, db):
        if step != STEP_FAILURE_BEFORE_COMMIT:
            return
        real_commit = db.commit

        def commit():
            commits.append(1)
            if committed:
                real_commit()          # stored, but the confirmation is lost
            del db.commit              # restore the session's own method
            raise OperationalError("COMMIT", {}, Exception("server closed the connection"))

        db.commit = commit

    importer.guard_step_hook = fail_commit
    report = importer.run("initial")
    text_ = commands.format_report(report)
    _assert_original_error_primary(report, text_)
    assert report.transition == "uncertain"
    assert commits == [1]                                  # no second attempt
    (note,) = [n for n in report.notes if "uncertain outcome" in n]
    assert "(the commit was not confirmed: OperationalError)" in note
    assert "could not be confirmed" in note and "remains the primary error" in note
    assert "still running" not in note                     # no assumed rollback
    assert note in text_
    (run,) = import_runs(source)
    # Either outcome is possible; the report claims neither.
    assert run.status == ("failed" if committed else "running")
    if committed:
        assert run.error_category == "source_error"


# --- F-05: secondary reporting never masks the original error (N4) ----------------------


def test_f05_count_read_failure_keeps_the_original_error(source, registry) -> None:
    fake = FakeLL2(spread(2))
    fake.before = _http_404

    def break_refresh(hooks):
        session = hooks.importer_in_transaction.__self__

        def refresh(*args, **kwargs):
            raise OperationalError("SELECT import_runs", {}, Exception("connection lost"))

        session.refresh = refresh
        return hooks

    importer, _ = make_importer(source, registry, fake, wrap=break_refresh)
    report = importer.run("initial")                       # not replaced by OperationalError
    text_ = commands.format_report(report)
    _assert_original_error_primary(report, text_)
    assert report.transition == "failed"
    assert report.counts == {}
    (note,) = [n for n in report.notes if "record counts" in n]
    assert "(OperationalError)" in note and "incomplete" in note and note in text_
    assert "connection lost" not in text_                  # exception type only
    (run,) = import_runs(source)
    assert (run.status, run.error_category) == ("failed", "source_error")


# --- Completion: open requests and lock timeout (CG-7) ---------------------------------


def test_cg7_completion_lock_timeout_exit_1_and_message(source, registry, monkeypatch) -> None:
    fake = FakeLL2(spread(2))
    holder = {}
    original_seal = RequestRegister.seal

    def seal_and_block(self):
        original_seal(self)
        holder["db"] = hold_scope_lock(source, SCOPE_KEY)

    monkeypatch.setattr(RequestRegister, "seal", seal_and_block)
    monkeypatch.setenv("INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS", "1")
    get_settings.cache_clear()
    try:
        environ = {"APP_ENV": "test", "LL2_PAGE_SIZE": "5"}
        fake.server_time = lambda: NOW
        code, text_ = commands.import_command(
            source, KEY, "initial", environ=environ, registry=registry,
            client_factory=lambda hooks: fake.client(commands._settings(KEY, environ), hooks),
            clock=lambda: NOW)
    finally:
        get_settings.cache_clear()
        if "db" in holder:
            holder["db"].rollback()
            holder["db"].close()
    assert code == commands.EXIT_ERROR
    assert "Completion lock timeout" in text_ and "is still running" in text_
    assert "status is not final" in text_ and "fail-stale" in text_
    (run,) = import_runs(source)
    assert run.status == "running"


def test_completion_with_an_open_request_fails_the_run(source, registry) -> None:
    fake = FakeLL2(spread(2))

    def wrap(hooks):
        register = hooks.register
        original_seal = register.seal

        def plan_then_seal():
            register.plan("throttle_status", {})   # an open row the importer left behind
            original_seal()

        register.seal = plan_then_seal
        return hooks

    importer, _ = make_importer(source, registry, fake, wrap=wrap)
    report = importer.run("initial")
    assert (report.status, report.error_category, report.error_summary) == (
        "failed", "internal_error", "open_requests_at_completion: planned=1 sending=0")
    assert any("fail-stale" in note for note in report.notes)


# --- SU-1: the WP6b start-up refusal (decision 139) -------------------------------------


@pytest.mark.parametrize("argv", [["initial"], ["incremental"], ["reconcile"],
                                  ["retry", "--run-id", "1"]])
def test_su1_run_commands_are_refused(source, capsys, argv) -> None:
    fake = FakeLL2(spread(1))
    code = cli.main(["ll2-import", argv[0], "--source", KEY, *argv[1:]],
                    session_factory=source, environ={"APP_ENV": "test"})
    err = capsys.readouterr().err
    assert code == 1
    assert "not enabled" in err and "decision 139" in err and "Missing:" in err
    assert "watchdog" in err and "budget" in err
    assert import_runs(source) == [] and fake.requests == []


def test_su1_status_is_not_refused(source, capsys) -> None:
    code = cli.main(["ll2-import", "status", "--source", KEY], session_factory=source,
                    environ={"APP_ENV": "test"})
    assert code == 0 and "Checkpoint: none" in capsys.readouterr().out


def test_su1_no_environment_switch_bypasses_the_refusal(source, capsys) -> None:
    environ = {"APP_ENV": "test", "LL2_WP6B_ENABLED": "true", "WP6B": "1",
               "INGESTION_WP6B_READY": "true"}
    code = cli.main(["ll2-import", "initial", "--source", KEY], session_factory=source,
                    environ=environ)
    assert code == 1 and "not enabled" in capsys.readouterr().err
