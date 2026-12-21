"""LL2 / ingestion CLI commands on the isolated PostgreSQL test database.
LL2 itself is simulated (httpx.MockTransport); no real request is made."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app import cli
from app.ingestion.registry import AdapterRegistry
from app.ingestion.sources.launch_library_2 import commands
from app.ingestion.sources.launch_library_2.adapter import register_launch_library_2
from app.ingestion.sources.launch_library_2.client import LL2Client
from app.models.ingestion import ExternalDataSource, ImportRun
from app.schemas.ingestion import ImportRunCreate
from app.services.ingestion_service import ImportRunService
from ingestion_support import pg  # noqa: F401  (fixture)
from ll2_fake import NOW, FakeLL2, make_launch

KEY = "launch_library_2"
ENV = {"APP_ENV": "test"}
T = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def no_real_client(monkeypatch):
    """Any LL2Client created without a mock transport fails the test."""
    original = LL2Client.__init__

    def guarded(self, settings, *, transport=None, **kwargs):
        assert transport is not None, "a test tried to create a real LL2 client"
        original(self, settings, transport=transport, **kwargs)

    monkeypatch.setattr(LL2Client, "__init__", guarded)


@pytest.fixture
def registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    register_launch_library_2(registry)
    return registry


def run_import(pg, registry, fake, action, clock=lambda: NOW, **kw):  # noqa: F811
    fake.server_time = clock
    return commands.import_command(
        pg, KEY, action, environ=dict(ENV, LL2_PAGE_SIZE="5"), registry=registry,
        client_factory=lambda on_wait: fake.client(
            commands._settings(KEY, dict(ENV, LL2_PAGE_SIZE="5")), on_wait),
        clock=clock, **kw,
    )


def test_register_source(pg, registry, capsys) -> None:  # noqa: F811
    with pg() as db:
        code, text = commands.register_source_command(
            db, KEY, net_from=datetime(2020, 1, 1).date(), registry=registry)
    assert code == 0 and "Registered data source 'launch_library_2'" in text
    with pg() as db:
        source = db.scalar(select(ExternalDataSource))
        assert source.configuration == {"scope": {
            "net_from": "2020-01-01", "net_to": None, "include_suborbital": False}}
        assert source.base_url == "https://ll.thespacedevs.com"
        code, text = commands.register_source_command(db, KEY, registry=registry)
    assert code == 1 and "already registered with scope" in text
    with pg() as db:
        code, text = commands.register_source_command(
            db, "launch_library_2_dev", net_from=datetime(2020, 1, 2).date(),
            net_to=datetime(2020, 1, 1).date(), registry=registry)
    assert code == 1 and "net_to" in text


def test_cli_main_register_and_status(pg, capsys) -> None:  # noqa: F811
    code = cli.main(["ll2-register-source", "--source", "launch_library_2_dev"],
                    session_factory=pg, environ=ENV)
    assert code == 0
    code = cli.main(["ll2-import", "status", "--source", "launch_library_2_dev"],
                    session_factory=pg, environ=ENV)
    out = capsys.readouterr().out
    assert code == 0 and "Checkpoint: none" in out


def test_cli_main_dev_source_refused_in_production(pg, capsys) -> None:  # noqa: F811
    cli.main(["ll2-register-source", "--source", "launch_library_2_dev"],
             session_factory=pg, environ=ENV)
    code = cli.main(["ll2-import", "initial", "--source", "launch_library_2_dev"],
                    session_factory=pg, environ={"APP_ENV": "production"})
    assert code == 1 and "development API" in capsys.readouterr().err
    with pg() as db:
        assert db.scalar(select(ImportRun)) is None


def test_cli_main_import_of_unregistered_source_makes_no_request(pg, capsys) -> None:  # noqa: F811
    code = cli.main(["ll2-import", "initial", "--source", KEY],
                    session_factory=pg, environ=ENV)
    assert code == 1 and "not registered" in capsys.readouterr().err


def test_import_and_status_with_stuck_checkpoint(pg, registry) -> None:  # noqa: F811
    with pg() as db:
        commands.register_source_command(db, KEY, registry=registry)
    fake = FakeLL2([make_launch(1, T, flights=(31001,))])
    code, text = run_import(pg, registry, fake, "initial")
    assert code == 0 and "completed" in text and "received=2" in text

    with pg() as db:
        code, text = commands.status_command(db, KEY, environ=ENV,
                                             now=NOW + timedelta(hours=2))
    assert code == 0
    assert "Checkpoint: 2026-12-21T11:55:00Z (age 0d 2h 5m)" in text

    # A structural anomaly (payload flight moved to another launch) keeps
    # every incremental run on warnings.
    now = NOW
    for _ in range(3):
        now += timedelta(hours=1)
        moved = make_launch(2, now - timedelta(minutes=10), flights=(31001,))
        fake.put(moved)
        code, text = run_import(pg, registry, fake, "incremental", clock=lambda n=now: n)
        assert code == 0 and "completed_with_warnings" in text
        assert "payload_flight 31001 subject_conflict" in text

    with pg() as db:
        code, text = commands.status_command(db, KEY, environ=ENV, now=now)
    assert code == commands.EXIT_STUCK
    assert "WARNING: checkpoint stuck since" in text
    assert "categories: subject_conflict:1" in text
    assert "- payload_flight 31001 subject_conflict" in text

    with pg() as db:
        code, _ = commands.status_command(
            db, KEY, environ=dict(ENV, LL2_CHECKPOINT_STUCK_THRESHOLD="4"), now=now)
    assert code == 0


def test_failed_import_exit_code_and_retry(pg, registry) -> None:  # noqa: F811
    with pg() as db:
        commands.register_source_command(db, KEY, registry=registry)
    fake = FakeLL2([make_launch(1, T)])
    fake.server_time = NOW + timedelta(hours=1)
    code, text = commands.import_command(
        pg, KEY, "initial", environ=ENV, registry=registry,
        client_factory=lambda on_wait: fake.client(commands._settings(KEY, ENV), on_wait),
        clock=lambda: NOW,
    )
    assert code == 1 and "failed" in text and "configuration" in text
    with pg() as db:
        run_id = db.scalar(select(ImportRun.id))
        code, text = commands.status_command(db, KEY, environ=ENV, now=NOW)
    assert "Failed runs" in text and f"#{run_id}" in text
    code, text = run_import(pg, registry, fake, "retry", run_id=run_id)
    assert code == 0 and "attempt 2): completed" in text


def test_fail_stale(pg, registry) -> None:  # noqa: F811
    with pg() as db:
        commands.register_source_command(db, KEY, registry=registry)
        service = ImportRunService(db, registry)
        run = service.create_import_run(KEY, ImportRunCreate(trigger_type="manual"))
        service.start_import_run(run.id, now=NOW - timedelta(hours=2))
        db.commit()
        code, text = commands.fail_stale_command(db, timedelta(minutes=30), now=NOW)
    assert code == 0 and f"#{run.id} (launch_library_2)" in text
    with pg() as db:
        stored = db.get(ImportRun, run.id)
        assert (stored.status, stored.error_category) == ("failed", "interrupted")
        code, text = commands.fail_stale_command(db, timedelta(minutes=30), now=NOW)
    assert text == "No stale import runs"
