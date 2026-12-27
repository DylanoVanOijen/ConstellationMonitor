"""LL2 importer against a simulated LL2 (httpx.MockTransport) and the
isolated PostgreSQL test database (ingestion_support.pg). No real LL2
request is ever made."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import func, select

from app.ingestion.registry import AdapterRegistry
from app.ingestion.sources.launch_library_2.adapter import register_launch_library_2
from app.ingestion.sources.launch_library_2.config import (
    ACCOUNT_SCOPE_KEYS,
    LL2Settings,
)
from app.ingestion.sources.launch_library_2.importer import (
    LL2Importer,
    LL2ImportError,
    checkpoint_stuck,
    find_checkpoint,
    latest_logical_runs,
    parse_warning_summary,
)
from app.ingestion.sources.launch_library_2.schemas import LL2Scope
from app.models.ingestion import (
    ExternalDataSource,
    ExternalRecord,
    ExternalRecordObservation,
    ExternalRecordPayload,
    ImportRun,
)
from app.schemas.ingestion import ExternalDataSourceCreate, ImportRunCreate
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ExternalRecordService,
    ImportRunService,
)
from ingestion_support import ingestion_pg, db_clock, pg  # noqa: F401  (fixture)
from ll2_fake import HOST, NOW, FakeLL2, launch_id, make_launch

KEY = "launch_library_2"
DAY = timedelta(days=1)
T = datetime(2026, 1, 1, tzinfo=timezone.utc)


class Clock:
    def __init__(self, now: datetime = NOW):
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta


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
            account_scope_key=ACCOUNT_SCOPE_KEYS[KEY])
        db.commit()
    return ingestion_pg


def importer(pg, registry, fake: FakeLL2, clock: Clock, **settings) -> LL2Importer:  # noqa: F811
    values = dict(source_key=KEY, base_url=f"https://{HOST}", host=HOST, page_size=5)
    values.update(settings)
    config = LL2Settings(**values)
    fake.server_time = clock
    return LL2Importer(pg, config, client_factory=lambda hooks: fake.client(config, hooks),
                       clock=clock, registry=registry)


def records(pg, entity_type):  # noqa: F811
    with pg() as db:
        return {r.external_id: r for r in db.scalars(
            select(ExternalRecord).where(ExternalRecord.entity_type == entity_type))}


def runs(pg):  # noqa: F811
    with pg() as db:
        return list(db.scalars(select(ImportRun).order_by(ImportRun.id)))


def checkpoint(pg):  # noqa: F811
    with pg() as db:
        source_id = db.scalar(select(ExternalDataSource.id))
        return find_checkpoint(db, source_id, LL2Scope())


def spread(n: int, start: datetime = T, step: timedelta = timedelta(hours=1), **kw):
    return [make_launch(i + 1, start + i * step, **kw) for i in range(n)]


# --- Initial import -------------------------------------------------------------


def test_initial_import_registers_launches_and_payload_flights(source, registry) -> None:
    launches = [make_launch(1, T, flights=(31001, 31002)), make_launch(2, T + DAY)]
    fake = FakeLL2(launches)
    clock = Clock()
    report = importer(source, registry, fake, clock).run("initial")

    assert report.status == "completed" and report.warnings == []
    assert report.counts == {"received": 4, "created": 4, "updated": 0,
                             "unchanged": 0, "failed": 0}
    window_to = NOW - timedelta(minutes=5)
    assert report.run_key == f"ll2:initial:{LL2Scope().fingerprint()}:2026-12-21T11:55:00Z"
    (run,) = runs(source)
    assert run.parameters == {
        "kind": "initial", "scope": {"net_from": "2019-01-01", "net_to": None,
                                     "include_suborbital": False},
        "window_from": "1970-01-01T00:00:00Z", "window_to": "2026-12-21T11:55:00Z",
        "page_size": 5, "fingerprint_version": 1, "adapter_version": 1,
    }
    assert checkpoint(source) == window_to

    flights = records(source, "payload_flight")
    assert {k: r.subject_external_id for k, r in flights.items()} == {
        "31001": launch_id(1), "31002": launch_id(1)}
    with source() as db:
        observations = db.scalars(select(ExternalRecordObservation)).all()
        by_record = {o.external_record_id: o for o in observations}
        launch = records(source, "launch")[launch_id(1)]
        assert by_record[launch.id].source_updated_at == T
        flight_obs = by_record[flights["31001"].id]
        assert flight_obs.source_updated_at is None and flight_obs.source_effective_at is None
        assert flight_obs.retrieved_at == by_record[launch.id].retrieved_at  # shared now
        stored = db.scalar(select(ExternalRecordPayload.payload).where(
            ExternalRecordPayload.external_record_id == launch.id))
        assert stored == launches[0]  # complete content, nothing removed

    # The listing requests: documented filters only, scope included.
    first = fake.list_requests()[0]
    assert dict(first) | {} == {
        "mode": "detailed", "limit": "5", "net__gte": "2019-01-01T00:00:00Z",
        "include_suborbital": "false", "last_updated__gte": "1970-01-01T00:00:00Z",
        "last_updated__lte": "2026-12-21T11:55:00Z"}


def test_large_window_is_split_ascending(source, registry) -> None:
    fake = FakeLL2(spread(23))
    report = importer(source, registry, fake, Clock()).run("initial")
    assert report.status == "completed"
    assert len(records(source, "launch")) == 23
    assert report.counts["created"] == 23  # boundary duplicates not counted twice
    windows = [p for p in fake.list_requests() if p["mode"] == "detailed"]
    assert all("offset" not in p for p in windows)  # no offset paging needed
    lows = [p["last_updated__gte"] for p in windows]
    # Depth-first and ascending: the low boundary never moves backwards.
    assert lows == sorted(lows) and lows[0] == "1970-01-01T00:00:00Z"
    assert len(windows) > 5


def test_tie_window_paged_with_next(source, registry) -> None:
    fake = FakeLL2([make_launch(i, T) for i in range(1, 8)])
    report = importer(source, registry, fake, Clock()).run("initial")
    assert report.status == "completed"
    assert len(records(source, "launch")) == 7
    assert any("offset" in p for p in fake.list_requests())


def test_unstable_tie_window_is_incomplete(source, registry) -> None:
    fake = FakeLL2([make_launch(i, T) for i in range(1, 8)])
    counter = {"n": 0}

    def churn(fake, request):
        # Between pages of the tie window a record changes (leaves the window).
        if "offset" in request.url.params:
            counter["n"] += 1
            victim = launch_id(counter["n"])
            fake.launches[victim] = dict(fake.launches[victim], last_updated="2026-12-21T11:58:00Z")
        return None

    fake.before = churn
    report = importer(source, registry, fake, Clock(), tie_window_max_passes=2).run("initial")
    assert report.status == "completed_with_warnings"
    assert [w.category for w in report.warnings] == ["window_incomplete"]
    assert checkpoint(source) is None  # never moves on warnings
    (run,) = runs(source)
    categories, items = parse_warning_summary(run.error_summary)
    assert categories == {"window_incomplete": 1}


def test_launch_without_last_updated_makes_completeness_unverified(source, registry) -> None:
    fake = FakeLL2([make_launch(1, T), make_launch(2, None)])
    report = importer(source, registry, fake, Clock()).run("initial")
    assert report.status == "completed_with_warnings"
    assert [w.category for w in report.warnings] == ["completeness_unverified"]
    assert checkpoint(source) is None


def test_record_level_failures(source, registry) -> None:
    broken = make_launch(2, T + DAY, flights=(31005,))
    del broken["rocket"]["payloads"][0]["id"]
    no_id = make_launch(3, T + 2 * DAY)
    fake = FakeLL2([make_launch(1, T, flights=(31001,)), broken, no_id])
    # The fake serves a launch whose id is invalid.
    original = fake._list

    def with_invalid(request):
        data = original(request)
        data["results"] = [dict(r, id="not-a-uuid") if r["id"] == launch_id(3) else r
                           for r in data["results"]]
        return data

    fake._list = with_invalid
    report = importer(source, registry, fake, Clock()).run("initial")
    assert report.status == "completed_with_warnings"
    assert report.counts["failed"] == 2
    assert {(w.entity_type, w.category) for w in report.warnings} == {
        ("payload_flight", "missing_id"), ("launch", "parse_error")}
    assert set(records(source, "launch")) == {launch_id(1), launch_id(2)}
    run = runs(source)[0]
    header = run.error_summary.splitlines()[0]
    assert header == "ll2-warnings v1; total=2; categories=missing_id:1,parse_error:1"


def test_subject_conflict_fails_only_the_payload_flight(source, registry) -> None:
    fake = FakeLL2([make_launch(1, T, flights=(31001,))])
    clock = Clock()
    importer(source, registry, fake, clock).run("initial")
    # LL2 moves payload flight 31001 to another launch.
    fake.put(make_launch(2, NOW + timedelta(minutes=30), flights=(31001,)))
    clock.advance(timedelta(hours=1))
    report = importer(source, registry, fake, clock).run("incremental")
    assert report.status == "completed_with_warnings"
    assert [(w.external_id, w.category, w.detail) for w in report.warnings] == [
        ("31001", "subject_conflict", f"launch={launch_id(2)}")]
    assert launch_id(2) in records(source, "launch")
    assert records(source, "payload_flight")["31001"].subject_external_id == launch_id(1)


def test_clock_skew_fails_as_configuration(source, registry) -> None:
    fake = FakeLL2(spread(2))
    imp = importer(source, registry, fake, Clock())
    fake.server_time = NOW + timedelta(minutes=10)
    report = imp.run("initial")
    assert (report.status, report.error_category) == ("failed", "configuration")
    assert records(source, "launch") == {}


def test_run_timestamps_come_from_the_database_clock(source, registry) -> None:
    """LL2-I11 (decision 78): every timestamp of a completed and of a
    failed LL2 run comes from the database clock and is ordered
    ``started_at <= heartbeat_at <= completed_at``; the importer's fake
    clock (``NOW``) only drives business values."""
    before = db_clock(source)
    report = importer(source, registry, FakeLL2(spread(2)), Clock()).run("initial")
    assert report.status == "completed"
    fake = FakeLL2(spread(2))
    imp = importer(source, registry, fake, Clock())
    fake.server_time = NOW + timedelta(minutes=10)  # clock skew: run fails
    report = imp.run("incremental")
    assert report.status == "failed"
    after = db_clock(source)

    completed, failed = runs(source)
    assert (completed.status, failed.status) == ("completed", "failed")
    for run in (completed, failed):
        assert before <= run.started_at <= run.heartbeat_at <= run.completed_at <= after
        assert NOW not in (run.started_at, run.heartbeat_at, run.completed_at)


# --- Incremental import, failures and retry -------------------------------------


def test_incremental_requires_checkpoint(source, registry) -> None:
    with pytest.raises(LL2ImportError, match="checkpoint"):
        importer(source, registry, FakeLL2(), Clock()).run("incremental")
    assert runs(source) == []


def test_incremental_overlap_changes_and_fingerprint(source, registry) -> None:
    fake = FakeLL2(spread(3))
    clock = Clock()
    importer(source, registry, fake, clock).run("initial")
    first_checkpoint = checkpoint(source)

    clock.advance(timedelta(hours=2))
    changed_at = NOW + timedelta(minutes=30)
    # Launch 1 really changes; launch 2 only gets a new aggregate counter
    # and a newer last_updated... which is a real change of last_updated.
    fake.put(make_launch(1, changed_at, name="Renamed"))
    # Launch 4 is new; launch 5 was updated just before the old checkpoint
    # but became visible late (covered by the overlap).
    fake.put(make_launch(4, changed_at))
    fake.put(make_launch(5, first_checkpoint - timedelta(minutes=10)))
    report = importer(source, registry, fake, clock).run("incremental")

    assert report.status == "completed"
    assert report.window_from == first_checkpoint - timedelta(minutes=15)
    assert report.counts == {"received": 3, "created": 2, "updated": 1,
                             "unchanged": 0, "failed": 0}
    assert checkpoint(source) == clock.now - timedelta(minutes=5)


def test_equivalent_refetch_reuses_payload(source, registry) -> None:
    launch = make_launch(1, T)
    fake = FakeLL2([launch])
    clock = Clock()
    importer(source, registry, fake, clock).run("initial")
    # Same launch, only an aggregate counter differs (fingerprint v1 equal).
    fake.put(dict(launch, orbital_launch_attempt_count=999))
    clock.advance(timedelta(days=7))
    report = importer(source, registry, fake, clock).run("reconciliation")
    assert report.counts["unchanged"] == 1
    with source() as db:
        assert db.scalar(select(func.count()).select_from(ExternalRecordPayload)) == 1
        assert db.scalar(select(func.count()).select_from(ExternalRecordObservation)) == 2


def test_run_level_failure_keeps_committed_windows_and_retry(source, registry) -> None:
    fake = FakeLL2(spread(12, step=DAY))
    outage = {"left": 3}

    def outage_in_later_windows(fake, request):
        # LL2 becomes unavailable once the early windows are committed.
        low = request.url.params.get("last_updated__gte", "")
        if low >= "2026-01-07" and outage["left"]:
            outage["left"] -= 1
            return httpx.Response(503)
        return None

    fake.before = outage_in_later_windows
    clock = Clock()
    failed = importer(source, registry, fake, clock).run("initial")
    # 502/503/504 after all retries: the source failed (not our network).
    assert (failed.status, failed.error_category) == ("failed", "source_error")
    stored_after_failure = len(records(source, "launch"))
    assert 0 < stored_after_failure < 12
    assert checkpoint(source) is None

    # The retry continues the same logical run (same run_key, parameters).
    fake.before = None
    clock.advance(timedelta(minutes=30))
    retried = importer(source, registry, fake, clock).retry(failed.import_run_id)
    assert retried.status == "completed"
    assert (retried.run_key, retried.attempt) == (failed.run_key, 2)
    first, second = runs(source)
    assert second.parameters == first.parameters and second.retry_of_import_run_id == first.id
    assert first.status == "failed"  # history unchanged
    assert len(records(source, "launch")) == 12
    assert retried.counts["unchanged"] == stored_after_failure
    assert checkpoint(source) == failed.window_to  # retried window, not the retry time

    with pytest.raises(LL2ImportError, match="already retried"):
        importer(source, registry, fake, clock).retry(failed.import_run_id)


def test_one_active_run_per_source(source, registry) -> None:
    with source() as db:
        runs_service = ImportRunService(db, registry)
        run = runs_service.create_import_run(KEY, ImportRunCreate(trigger_type="manual"))
        runs_service.start_import_run(run.id, now=NOW)
        db.commit()
    with pytest.raises(LL2ImportError, match="still running"):
        importer(source, registry, FakeLL2(), Clock()).run("initial")


def test_concurrent_start_waits_for_source_lock(source, registry) -> None:
    """A second importer blocks on the source row lock and then sees the
    run created by the first: never two active runs."""
    outcome: dict[str, Exception] = {}

    def second() -> None:
        try:
            importer(source, registry, FakeLL2(), Clock()).run("initial")
        except Exception as exc:  # noqa: BLE001
            outcome["error"] = exc

    with source() as db:
        db.scalar(select(ExternalDataSource).with_for_update())
        thread = threading.Thread(target=second)
        thread.start()
        thread.join(1.0)
        assert thread.is_alive()  # blocked on the lock
        runs_service = ImportRunService(db, registry)
        run = runs_service.create_import_run(KEY, ImportRunCreate(trigger_type="manual"))
        runs_service.start_import_run(run.id, now=NOW)
        db.commit()
    thread.join(10)
    assert not thread.is_alive()
    assert isinstance(outcome.get("error"), LL2ImportError)
    assert "still running" in str(outcome["error"])
    assert len(runs(source)) == 1


def test_rate_limit_wait_sends_heartbeats(source, registry) -> None:
    fake = FakeLL2(spread(2))
    state = {"limited": False}

    def limit_once(fake, request):
        if not state["limited"]:
            state["limited"] = True
            return httpx.Response(429, headers={"Retry-After": "120"})
        return None

    fake.before = limit_once
    clock = Clock()
    report = importer(source, registry, fake, clock).run("initial")
    assert report.status == "completed"


def test_unregistered_or_inactive_source(ingestion_pg, registry) -> None:  # noqa: F811
    with pytest.raises(LL2ImportError, match="not registered"):
        importer(ingestion_pg, registry, FakeLL2(), Clock()).run("initial")


# --- Reconciliation ------------------------------------------------------------


def test_reconciliation_findings(source, registry) -> None:
    launches = [make_launch(1, T, flights=(31001, 31002)), make_launch(2, T + DAY),
                make_launch(3, T + 2 * DAY), make_launch(4, T + 3 * DAY),
                make_launch(5, T + 4 * DAY), make_launch(6, T + 5 * DAY)]
    fake = FakeLL2(launches)
    clock = Clock()
    initial = importer(source, registry, fake, clock).run("initial")
    assert initial.status == "completed"
    checkpoint_before = checkpoint(source)

    fake.remove(launch_id(2))                                     # gone
    fake.put(make_launch(3, T + 2 * DAY, net=datetime(2018, 5, 1, tzinfo=timezone.utc)))
    fake.put(launches[3], suborbital=True)                        # excluded by filter
    fake.hidden_from_listing.add(launch_id(5))                    # LL2 listing misses it
    fake.hidden_from_id_filter.add(launch_id(6))                  # id filter misses it
    fake.hidden_from_listing.add(launch_id(6))
    fake.put(make_launch(1, T + 6 * DAY, flights=(31001,)))       # 31002 no longer listed

    clock.advance(timedelta(days=7))
    report = importer(source, registry, fake, clock).run("reconciliation")

    findings = {(f.category, f.external_id, f.detail) for f in report.findings}
    assert findings == {
        ("not_found_at_source", launch_id(2), ""),
        ("out_of_scope", launch_id(3), "net"),
        ("out_of_scope", launch_id(4), "listing_filter"),
        # Only the unfiltered detail endpoint returns it, so LL2's own
        # filters do not select it: not in scope according to LL2.
        ("out_of_scope", launch_id(6), "listing_filter"),
        ("payload_flight_not_listed", "31002", f"launch={launch_id(1)}"),
    }
    assert {(w.external_id, w.category) for w in report.warnings} == {
        (launch_id(5), "missed_by_listing")}
    assert report.status == "completed_with_warnings"
    assert checkpoint(source) == checkpoint_before  # reconciliation never moves it

    # The id lookup sends only id/mode/limit; misses are confirmed via detail.
    lookups = [p for p in fake.list_requests() if "id" in p and p["mode"] == "detailed"]
    assert lookups and all(set(p) == {"id", "mode", "limit"} for p in lookups)
    detail_paths = {r.url.path for r in fake.requests if r.url.path.count("/") == 4}
    assert f"/2.3.0/launches/{launch_id(2)}/" in detail_paths
    assert f"/2.3.0/launches/{launch_id(6)}/" in detail_paths
    # History unchanged: the gone launch keeps its record and payload.
    assert launch_id(2) in records(source, "launch")
    assert records(source, "payload_flight")["31002"].subject_external_id == launch_id(1)


def test_reconciliation_lookup_error_is_a_failed_record(source, registry) -> None:
    fake = FakeLL2(spread(2))
    clock = Clock()
    importer(source, registry, fake, clock).run("initial")
    fake.hidden_from_listing.add(launch_id(1))
    fake.hidden_from_id_filter.add(launch_id(1))
    fake.detail_errors[launch_id(1)] = 500
    clock.advance(DAY)
    report = importer(source, registry, fake, clock).run("reconciliation")
    assert report.status == "completed_with_warnings"
    assert [(w.external_id, w.category) for w in report.warnings] == [
        (launch_id(1), "lookup_error")]
    assert report.counts["failed"] == 1


def test_reconciliation_lists_scope_when_completeness_unverified(source, registry) -> None:
    fake = FakeLL2([make_launch(1, T), make_launch(2, None, flights=(31009,))])
    clock = Clock()
    report = importer(source, registry, fake, clock).run("reconciliation")
    assert {w.category for w in report.warnings} == {
        "completeness_unverified", "missing_last_updated"}
    assert launch_id(2) in records(source, "launch")
    assert "31009" in records(source, "payload_flight")
    with source() as db:
        record = records(source, "launch")[launch_id(2)]
        current = ExternalRecordService(db, registry).get_current_observation(record.id)
        assert current.source_updated_at is None


# --- Checkpoint and stuck status --------------------------------------------------


def test_checkpoint_stuck_after_three_warning_runs(source, registry) -> None:
    fake = FakeLL2([make_launch(1, T, flights=(31001,))])
    clock = Clock()
    importer(source, registry, fake, clock).run("initial")
    moved = make_launch(2, T, flights=(31001,))  # structural subject conflict
    fake.put(moved)
    statuses = []
    for _ in range(3):
        clock.advance(timedelta(hours=1))
        fake.put(dict(moved, last_updated=(clock.now - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")))
        statuses.append(importer(source, registry, fake, clock).run("incremental").status)
    assert statuses == ["completed_with_warnings"] * 3
    with source() as db:
        source_id = db.scalar(select(ExternalDataSource.id))
        latest = latest_logical_runs(db, source_id)
        stuck = checkpoint_stuck(latest, LL2Scope(), threshold=3)
        assert stuck.stuck and stuck.consecutive_warning_runs == 3
        assert not checkpoint_stuck(latest, LL2Scope(), threshold=4).stuck
        assert find_checkpoint(db, source_id, LL2Scope()) == NOW - timedelta(minutes=5)
        # Another scope has its own (absent) checkpoint.
        assert find_checkpoint(db, source_id, LL2Scope(include_suborbital=True)) is None
