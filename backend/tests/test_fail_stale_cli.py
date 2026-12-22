"""WP5 of phase 3.5.3: ``ingestion fail-stale`` reporting, exit codes and
error handling (docs/phase-3-5-3-implementation-design.md, 7.3 and 12.6;
D32, decisions 123, 125, 128).

* CLI-4: the two report sections, counts and run ids, capped lists;
* CLI-5: exit code 4 through ``cli.main`` after a scope lock timeout;
* CLI-6a: a database error (not ``55P03``) stops the command;
* CLI-6b: an uncertain commit (the commit really succeeds, then the
  test session raises), and the safe rerun;
* CLI-7: a stale run of a source without an account-scope link.

Everything runs in the disposable test schema (TEST_DATABASE_URL). The
CLI-6b session class and the CLI-7 trigger switch exist only in this
test module; production code and migrations are unchanged.
"""

import re
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.config import get_settings
from app.ingestion.requests import recovery as recovery_module
from app.ingestion.requests.recovery import FailStaleReport, StaleCandidate
from app.ingestion.sources.launch_library_2 import commands
from ingestion_support import insert_running_run, pg  # noqa: F401  (fixture)
from recovery_support import (
    STALE_AGE,
    STALE_MINUTES,
    Counter,
    fail_stale,
    plan_row,
    sending_row,
    shift_request_ids,
    stale_source_run,
)
from request_register_support import (
    create_run,
    end_run,
    hold_scope_lock,
    request_row,
    run_row,
    scalar,
)

LINK_TRIGGER = "trg_external_data_sources_require_account_scope"


def _cli(pg, monkeypatch, capsys, *, lock_timeout_seconds: int = 10):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("INGESTION_STALE_AFTER_MINUTES", str(STALE_MINUTES))
    monkeypatch.setenv("INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS", str(lock_timeout_seconds))
    get_settings.cache_clear()
    try:
        code = cli.main(["ingestion", "fail-stale"], session_factory=pg)
    finally:
        get_settings.cache_clear()
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# --- CLI-4 ---------------------------------------------------------------------------


def test_cli_4_report_sections_counts_and_run_ids(pg, monkeypatch, capsys) -> None:  # noqa: F811
    shift_request_ids(pg)
    source_1, run_1 = stale_source_run(pg, "source_a")
    planned = plan_row(pg, source_1, run_1)
    sending = sending_row(pg, source_1, run_1)
    source_2, run_2 = stale_source_run(pg, "source_b")
    ended = create_run(pg, source_2)
    backstop_row = sending_row(pg, source_2, ended)
    end_run(pg, ended, "completed")
    holder = pg()
    holder.execute(text("SELECT id FROM import_runs WHERE id = :id FOR NO KEY UPDATE"),
                   {"id": run_2})
    try:
        code, out, err = _cli(pg, monkeypatch, capsys)
    finally:
        holder.rollback()
        holder.close()

    assert code == 0 and err == ""  # a locked run does not change the exit code
    lines = out.splitlines()
    assert lines[0] == f"Stale threshold: {STALE_MINUTES} min (INGESTION_STALE_AFTER_MINUTES)"
    assert lines[1] == ("Stale runs: recovered 1, skipped (locked) 1, no longer stale 0, "
                        "not running 0, skipped (scope lock timeout) 0, integrity findings 0")
    assert lines[2] == (f"  #{run_1} (source_a): failed (interrupted); "
                        "requests not_sent=1 unknown=1")
    assert lines[3] == f"  locked: #{run_2}"
    assert lines[4] == (f"Backstop (ended runs): requests not_sent=0 unknown=1 in 1 scope; "
                        f"runs #{ended}")
    assert len(lines) == 5
    # Run ids only, never request ids (request ids start at 1001 here).
    request_ids = {planned, sending, backstop_row}
    assert min(request_ids) > 1000
    assert {int(n) for n in re.findall(r"#(\d+)", out)} == {run_1, run_2, ended}
    assert all(str(i) not in out for i in request_ids)


def test_cli_4_id_lists_are_capped() -> None:
    candidates = [StaleCandidate(i, "s", 1, "test_scope") for i in range(1, 13)]
    report = FailStaleReport(timedelta(minutes=STALE_MINUTES), locked=candidates,
                             backstop_ran=True)
    lines = commands.format_fail_stale_report(report)
    assert lines[1] == ("  locked: #1, #2, #3, #4, #5, #6, #7, #8, #9, #10, "
                        "... and 2 more")
    assert commands.fail_stale_exit_code(report) == commands.EXIT_OK
    assert commands.EXIT_INCOMPLETE == 4


# --- CLI-5 ---------------------------------------------------------------------------


def test_cli_5_exit_code_4_through_cli_main(pg, monkeypatch, capsys) -> None:  # noqa: F811
    source_s1, rs1 = stale_source_run(pg, "source_s1", "test_scope")
    sending_row(pg, source_s1, rs1)
    source_s2, rs2 = stale_source_run(pg, "source_s2", "test_scope")
    sending_row(pg, source_s2, rs2)
    ended = create_run(pg, source_s1)
    plan_row(pg, source_s1, ended)
    end_run(pg, ended, "failed")
    source_t, rt = stale_source_run(pg, "source_t", "spacetrack")
    sending_row(pg, source_t, rt)
    holder = hold_scope_lock(pg, "test_scope")
    try:
        code, out, err = _cli(pg, monkeypatch, capsys, lock_timeout_seconds=1)
    finally:
        holder.rollback()
        holder.close()
    assert code == 4 and err == ""  # an incomplete run is a report, not an error
    assert out.count(f"#{rs1}") == 1 and out.count(f"#{rs2}") == 1
    assert f"  skipped (scope lock timeout): #{rs1}, #{rs2}" in out
    assert out.count("scope test_scope") == 1
    assert out.count("Incomplete: account scope lock timeout on test_scope (stale runs)") == 1
    assert f"#{rt} (source_t): failed (interrupted)" in out


# --- CLI-6a --------------------------------------------------------------------------


def test_cli_6a_a_database_error_stops_the_command(pg) -> None:  # noqa: F811
    runs, rows = [], []
    for key in ("source_a", "source_b", "source_c"):
        source, run = stale_source_run(pg, key)
        runs.append(run)
        rows.append(sending_row(pg, source, run))
    ended = create_run(pg, source)
    backstop_row = plan_row(pg, source, ended)
    end_run(pg, ended, "failed")

    def database_error(db) -> None:
        db.execute(text("SELECT 1 / 0"))  # a real error, SQLSTATE 22012, not 55P03

    hook = Counter(recovery_module.STEP_AFTER_RUN_LOCK, 2, database_error)
    code, report = fail_stale(pg, step_hook=hook)

    assert code == 1
    assert "Stopped: DataError during the stale-run loop" in report
    assert f"  committed: #{runs[0]}" in report
    assert f"  not executed: run #{runs[1]} (rolled back)" in report
    assert f"  not processed: runs #{runs[2]}; the backstop was not run" in report
    assert "Backstop (ended runs): not run (command stopped)" in report
    for forbidden in ("division", "SELECT", "Traceback", "22012", "1 / 0"):
        assert forbidden not in report
    assert [run_row(pg, r)["status"] for r in runs] == ["failed", "running", "running"]
    assert [request_row(pg, r)["status"] for r in rows] == ["unknown", "sending", "sending"]
    assert request_row(pg, backstop_row)["status"] == "planned"


# --- CLI-6b --------------------------------------------------------------------------


class _UncertainCommitSession(Session):
    """Test-only: the first commit really commits, then raises as if the
    confirmation had been lost."""

    commits = 0

    def commit(self) -> None:
        super().commit()
        type(self).commits += 1
        if type(self).commits == 1:
            raise OperationalError("COMMIT", {}, Exception("connection lost after commit"))


def test_cli_6b_an_uncertain_commit_and_the_safe_rerun(pg) -> None:  # noqa: F811
    source, run = stale_source_run(pg)
    request_id = sending_row(pg, source, run)
    _UncertainCommitSession.commits = 0
    uncertain = sessionmaker(bind=pg.kw["bind"], class_=_UncertainCommitSession,
                             autoflush=False)

    code, report = fail_stale(pg, session=uncertain())

    assert code == 1
    assert "Stopped: OperationalError during the stale-run loop" in report
    assert (f"  outcome uncertain: run #{run} (the commit did not confirm; the change "
            "may or may not be stored); run `python -m app.cli ingestion fail-stale` "
            "again") in report
    assert f"#{run} (source_a): failed" not in report  # never reported as done
    assert "  committed: no runs" in report
    assert "Backstop (ended runs): not run (command stopped)" in report
    assert "connection lost" not in report
    # The commit really happened.
    stored = run_row(pg, run)
    assert (stored["status"], stored["error_category"]) == ("failed", "interrupted")
    assert request_row(pg, request_id)["status"] == "unknown"

    before = (run_row(pg, run), request_row(pg, request_id))
    code, report = fail_stale(pg)  # the advised rerun
    assert code == 0
    # Sequentially the run is no longer a candidate at all (its status is
    # failed); "not running" applies only to a concurrent invocation
    # (PG-L11). Either way nothing changes.
    assert "Stale runs: recovered 0, skipped (locked) 0, no longer stale 0, " \
           "not running 0" in report
    assert (run_row(pg, run), request_row(pg, request_id)) == before


# --- CLI-7 ---------------------------------------------------------------------------


def _unlinked_source(pg, key: str) -> int:
    """A source without an account-scope link, only in this disposable test
    schema: the deferred link trigger is disabled for this one insert and
    re-enabled in the same transaction, before the commit."""
    with pg() as db, db.begin():
        db.execute(text(f"ALTER TABLE external_data_sources DISABLE TRIGGER {LINK_TRIGGER}"))
        source_id = db.execute(text(
            "INSERT INTO external_data_sources (key, name) VALUES (:k, :k) RETURNING id"),
            {"k": key}).scalar_one()
        db.execute(text(f"ALTER TABLE external_data_sources ENABLE TRIGGER {LINK_TRIGGER}"))
    return source_id


def test_cli_7_a_candidate_without_account_scope_link(pg, monkeypatch, capsys) -> None:  # noqa: F811
    source_y = _unlinked_source(pg, "source_unlinked")
    assert scalar(pg, "SELECT tgenabled FROM pg_trigger WHERE tgname = :t AND tgrelid = "
                      "'external_data_sources'::regclass", t=LINK_TRIGGER) == "O"
    with pg() as db, db.begin():
        ry = insert_running_run(db, source_y, STALE_AGE)
    source_x, rx = stale_source_run(pg, "source_x")
    assert rx > ry
    row_x = sending_row(pg, source_x, rx)
    before_y = run_row(pg, ry)

    code, out, err = _cli(pg, monkeypatch, capsys)

    assert code == 1 and out == ""  # exit code 1: the report goes to stderr
    assert f"  integrity: #{ry} (source_unlinked): missing_account_scope_link" in err
    assert "integrity findings 1" in err
    assert f"#{rx} (source_x): failed (interrupted); requests not_sent=0 unknown=1" in err
    assert "Backstop (ended runs): requests not_sent=0 unknown=0 in 0 scopes" in err
    assert "Stopped" not in err
    assert run_row(pg, ry) == before_y  # running, heartbeat and completed_at unchanged
    assert scalar(pg, "SELECT count(*) FROM external_data_source_account_scopes "
                      "WHERE external_data_source_id = :s", s=source_y) == 0
    assert run_row(pg, rx)["status"] == "failed"
    assert request_row(pg, row_x)["status"] == "unknown"


def test_cli_7_the_link_trigger_still_refuses_an_unlinked_source(pg) -> None:  # noqa: F811
    """The CLI-7 technique does not weaken the invariant for later inserts."""
    _unlinked_source(pg, "source_unlinked")
    with pytest.raises(Exception) as raised:
        with pg() as db, db.begin():
            db.execute(text("INSERT INTO external_data_sources (key, name) "
                            "VALUES ('another', 'another')"))
    assert "account" in str(raised.value).lower()
