"""Several LL2 data sources side by side: the historical development
source ``launch_library_2_dev_historical`` has its own scope, runs and
checkpoint, uses the same adapter, and leaves ``launch_library_2_dev``
untouched. Registration is idempotent and never changes a scope.

PostgreSQL: isolated test database only (ingestion_support.pg). LL2 is
simulated with httpx.MockTransport; no real request is made.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app import cli
from app.ingestion.registry import AdapterRegistry
from app.ingestion.sources.launch_library_2 import commands
from app.ingestion.sources.launch_library_2.adapter import (
    ENTITY_TYPES,
    register_launch_library_2,
)
from app.ingestion.sources.launch_library_2.client import LL2Client
from app.ingestion.sources.launch_library_2.config import LL2Settings
from app.ingestion.sources.launch_library_2.fingerprint import fingerprint_v1
from app.ingestion.sources.launch_library_2.importer import (
    LL2Importer,
    find_checkpoint,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LL2RunParameters,
    LL2Scope,
    LL2SourceConfiguration,
)
from app.models.ingestion import ExternalDataSource, ExternalRecord, ImportRun
from ingestion_support import ingestion_pg, pg  # noqa: F401  (fixture)
from ll2_fake import NOW, FakeLL2, launch_id, make_launch

DEV = "launch_library_2_dev"
HIST = "launch_library_2_dev_historical"
LLDEV = "lldev.thespacedevs.com"
ENV = {"APP_ENV": "development"}
HIST_ARGS = ["ll2-register-source", "--source", HIST,
             "--net-from", "2026-11-01", "--net-to", "2026-11-14"]
DEV_ARGS = ["ll2-register-source", "--source", DEV,
            "--net-from", "2026-12-21", "--net-to", "2026-12-23"]
HIST_SCOPE = {"net_from": "2026-11-01", "net_to": "2026-11-14", "include_suborbital": False}
DEV_SCOPE = {"net_from": "2026-12-21", "net_to": "2026-12-23", "include_suborbital": False}


@pytest.fixture(autouse=True)
def no_real_client(monkeypatch):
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


def register(pg, args) -> int:  # noqa: F811
    return cli.main(args, session_factory=pg, environ=ENV)


def source_state(pg, key):  # noqa: F811
    """Everything stored for one data source, for before/after comparison."""
    with pg() as db:
        source = db.scalar(select(ExternalDataSource).where(ExternalDataSource.key == key))
        if source is None:
            return None
        runs = db.execute(
            select(ImportRun.id, ImportRun.status, ImportRun.run_key, ImportRun.parameters,
                   ImportRun.records_received)
            .where(ImportRun.external_data_source_id == source.id).order_by(ImportRun.id)
        ).all()
        records = db.execute(
            select(ExternalRecord.entity_type, ExternalRecord.external_id)
            .where(ExternalRecord.external_data_source_id == source.id)
            .order_by(ExternalRecord.id)
        ).all()
        return (source.id, source.key, source.name, source.base_url, source.is_active,
                source.configuration, source.updated_at, runs, records,
                find_checkpoint(db, source.id, LL2SourceConfiguration.model_validate(
                    source.configuration).scope))


def run_import(pg, registry, key, fake, kind="initial", now=NOW):  # noqa: F811
    settings = LL2Settings.for_source(key, dict(ENV, LL2_PAGE_SIZE="5"))
    fake.server_time = now
    importer = LL2Importer(pg, settings, registry=registry, clock=lambda: now,
                           client_factory=lambda on_wait: fake.client(settings, on_wait))
    return importer.run(kind)


# --- Registration -----------------------------------------------------------------


def test_register_historical_source_stores_its_scope(pg, capsys) -> None:  # noqa: F811
    assert register(pg, HIST_ARGS) == 0
    assert f"Registered data source '{HIST}'" in capsys.readouterr().out
    with pg() as db:
        source = db.scalar(select(ExternalDataSource).where(ExternalDataSource.key == HIST))
        assert source.configuration == {"scope": HIST_SCOPE}
        assert source.base_url == f"https://{LLDEV}"
        assert source.name == "Launch Library 2 (development API, historical scope)"
        assert source.is_active


def test_same_adapter_for_every_ll2_source(registry) -> None:
    specs = [registry.get(key) for key in ("launch_library_2", DEV, HIST)]
    for spec in specs:
        assert spec.entity_types == ENTITY_TYPES
        assert spec.configuration_model is LL2SourceConfiguration
        assert spec.parameters_model is LL2RunParameters
        assert spec.fingerprint_for(None) is fingerprint_v1
    assert LL2Settings.for_source(HIST, ENV).host == LL2Settings.for_source(DEV, ENV).host


def test_registration_is_idempotent(pg, capsys) -> None:  # noqa: F811
    assert register(pg, HIST_ARGS) == 0
    before = source_state(pg, HIST)
    capsys.readouterr()
    assert register(pg, HIST_ARGS) == 0
    assert "already registered with this scope" in capsys.readouterr().out
    assert source_state(pg, HIST) == before
    with pg() as db:
        assert db.scalar(select(func.count()).select_from(ExternalDataSource)) == 1


@pytest.mark.parametrize(
    "args",
    [
        ["ll2-register-source", "--source", HIST, "--net-from", "2026-11-01"],
        ["ll2-register-source", "--source", HIST, "--net-from", "2026-11-01",
         "--net-to", "2026-11-15"],
        HIST_ARGS + ["--include-suborbital"],
        ["ll2-register-source", "--source", HIST],
    ],
)
def test_different_scope_is_refused_and_nothing_changes(pg, capsys, args) -> None:  # noqa: F811
    assert register(pg, HIST_ARGS) == 0
    before = source_state(pg, HIST)
    capsys.readouterr()
    assert register(pg, args) == 1
    err = capsys.readouterr().err
    assert "cannot be changed" in err and "Nothing changed" in err
    assert source_state(pg, HIST) == before


def test_existing_dev_source_cannot_be_overwritten_with_historical_scope(pg, capsys) -> None:  # noqa: F811
    assert register(pg, DEV_ARGS) == 0
    before = source_state(pg, DEV)
    assert register(pg, ["ll2-register-source", "--source", DEV,
                         "--net-from", "2026-11-01", "--net-to", "2026-11-14"]) == 1
    assert source_state(pg, DEV) == before
    assert source_state(pg, DEV)[5] == {"scope": DEV_SCOPE}


def test_historical_source_refused_in_production(pg, capsys) -> None:  # noqa: F811
    register(pg, HIST_ARGS)
    code = cli.main(["ll2-import", "initial", "--source", HIST],
                    session_factory=pg, environ={"APP_ENV": "production"})
    assert code == 1 and "development API" in capsys.readouterr().err
    with pg() as db:
        assert db.scalar(select(ImportRun)) is None


# --- Independent runs and checkpoints ------------------------------------------------


def lldev(*launches) -> FakeLL2:
    return FakeLL2(list(launches), host=LLDEV)


def test_independent_runs_and_checkpoints(ingestion_pg, registry) -> None:  # noqa: F811
    register(ingestion_pg, DEV_ARGS)
    register(ingestion_pg, HIST_ARGS)
    dev_launch = make_launch(1, datetime(2026, 12, 20, tzinfo=timezone.utc),
                             net=datetime(2026, 12, 22, tzinfo=timezone.utc))
    hist_launch = make_launch(2, datetime(2026, 11, 20, tzinfo=timezone.utc),
                              net=datetime(2026, 11, 5, tzinfo=timezone.utc),
                              flights=(41001, 41002))

    # Only the historical source is imported.
    fake = lldev(dev_launch, hist_launch)
    report = run_import(ingestion_pg, registry, HIST, fake)
    assert report.status == "completed"
    assert report.counts["received"] == 3  # 1 launch + 2 payload flights
    # The listing used the historical scope.
    first = fake.list_requests()[0]
    assert (first["net__gte"], first["net__lte"]) == (
        "2026-11-01T00:00:00Z", "2026-11-14T23:59:59Z")

    with ingestion_pg() as db:
        ids = dict(db.execute(select(ExternalDataSource.key, ExternalDataSource.id)).all())
        hist_scope, dev_scope = LL2Scope(**HIST_SCOPE), LL2Scope(**DEV_SCOPE)
        assert find_checkpoint(db, ids[HIST], hist_scope) == NOW - timedelta(minutes=5)
        assert find_checkpoint(db, ids[DEV], dev_scope) is None
        # Not even the historical scope's checkpoint is visible to the dev source.
        assert find_checkpoint(db, ids[DEV], hist_scope) is None
        records = db.execute(select(ExternalRecord.external_data_source_id,
                                    ExternalRecord.external_id)).all()
        assert {r[0] for r in records} == {ids[HIST]}
        assert set(r[1] for r in records) == {launch_id(2), "41001", "41002"}

    # The dev source has no checkpoint: incremental is refused for it.
    with pytest.raises(Exception, match="checkpoint"):
        run_import(ingestion_pg, registry, DEV, fake, kind="incremental")

    # Importing the dev source later starts its own history.
    later = NOW + timedelta(hours=1)
    dev_report = run_import(ingestion_pg, registry, DEV, lldev(dev_launch, hist_launch), now=later)
    assert dev_report.status == "completed" and dev_report.counts["received"] == 1
    with ingestion_pg() as db:
        assert find_checkpoint(db, ids[DEV], dev_scope) == later - timedelta(minutes=5)
        assert find_checkpoint(db, ids[HIST], hist_scope) == NOW - timedelta(minutes=5)
        runs = db.execute(select(ImportRun.external_data_source_id, ImportRun.run_key)
                          .order_by(ImportRun.id)).all()
    assert [r[0] for r in runs] == [ids[HIST], ids[DEV]]
    assert runs[0][1].startswith(f"ll2:initial:{hist_scope.fingerprint()}:")
    assert runs[1][1].startswith(f"ll2:initial:{dev_scope.fingerprint()}:")


def test_same_external_ids_stay_separate_per_source(ingestion_pg, registry) -> None:  # noqa: F811
    """A launch in both scopes is a separate record per data source."""
    register(ingestion_pg, ["ll2-register-source", "--source", DEV, "--net-from", "2026-11-01"])
    register(ingestion_pg, HIST_ARGS)
    launch = make_launch(3, datetime(2026, 11, 20, tzinfo=timezone.utc),
                         net=datetime(2026, 11, 5, tzinfo=timezone.utc), flights=(41003,))
    run_import(ingestion_pg, registry, HIST, lldev(launch))
    run_import(ingestion_pg, registry, DEV, lldev(launch), now=NOW + timedelta(hours=1))
    with ingestion_pg() as db:
        rows = db.execute(select(ExternalRecord.external_data_source_id,
                                 ExternalRecord.entity_type, ExternalRecord.external_id)).all()
    assert len(rows) == 4 and len({r[0] for r in rows}) == 2


def test_dev_source_untouched_by_historical_registration_and_import(ingestion_pg, registry) -> None:  # noqa: F811
    register(ingestion_pg, DEV_ARGS)
    dev_launch = make_launch(1, datetime(2026, 12, 20, tzinfo=timezone.utc),
                             net=datetime(2026, 12, 22, tzinfo=timezone.utc))
    run_import(ingestion_pg, registry, DEV, lldev(dev_launch))
    before = source_state(ingestion_pg, DEV)
    assert before[9] is not None  # dev has a checkpoint

    register(ingestion_pg, HIST_ARGS)
    hist_launch = make_launch(2, datetime(2026, 11, 20, tzinfo=timezone.utc),
                              net=datetime(2026, 11, 5, tzinfo=timezone.utc))
    run_import(ingestion_pg, registry, HIST, lldev(dev_launch, hist_launch),
               now=NOW + timedelta(hours=2))
    assert source_state(ingestion_pg, DEV) == before


def test_unknown_source_key_is_refused(pg, registry) -> None:  # noqa: F811
    with pg() as db:
        code, text = commands.register_source_command(
            db, "launch_library_2_dev_other", net_from=date(2026, 11, 1), registry=registry)
    assert code == 1 and "Unknown LL2 data source" in text
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["ll2-register-source", "--source", "launch_library_2_other"])
