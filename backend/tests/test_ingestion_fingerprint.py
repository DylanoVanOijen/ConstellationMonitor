"""Opt-in fingerprint equivalence in the generic ingestion service.

Adapters without fingerprints behave exactly as before; with them,
content equivalent to the record's current payload reuses that payload.
PostgreSQL tests use the isolated test database (ingestion_support.pg).
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.ingestion.registry import AdapterRegistry, SourceAdapterSpec
from app.models.ingestion import ExternalRecordPayload
from app.schemas.ingestion import (
    ExternalDataSourceCreate,
    ImportRunCreate,
    PayloadRegistration,
)
from app.services.errors import ServiceValidationError
from app.services.ingestion_service import (
    ExternalDataSourceService,
    ExternalRecordService,
    ImportRunService,
    RecordOutcome,
    compute_payload_hash,
)
from ingestion_support import pg  # noqa: F401  (fixture)

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


def _without(content, ignored: set[str]):
    if isinstance(content, dict):
        return {k: _without(v, ignored) for k, v in content.items() if k not in ignored}
    if isinstance(content, list):
        return [_without(v, ignored) for v in content]
    return content


def _fingerprint(ignored: set[str]):
    def fingerprint(entity_type: str, content: dict) -> str:
        canonical = json.dumps(_without(content, ignored), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()
    return fingerprint


FP_V1 = _fingerprint({"total_launch_count"})
FP_V2 = _fingerprint({"total_launch_count", "image"})


def _registry(with_fingerprint: bool = True) -> AdapterRegistry:
    registry = AdapterRegistry()
    registry.register(
        SourceAdapterSpec(
            key="source_fp",
            entity_types=frozenset({"launch"}),
            fingerprints={1: FP_V1, 2: FP_V2} if with_fingerprint else {},
            fingerprint_version=1 if with_fingerprint else None,
        )
    )
    return registry


def _content(status: str = "Go", count: int = 10, image: str = "a.png") -> dict:
    return {
        "id": "launch-1",
        "status": {"name": status},
        "launch_service_provider": {"id": 121, "total_launch_count": count},
        "image": image,
    }


@pytest.fixture
def setup(pg):
    registry = _registry()

    def make(registry=registry):
        with pg() as db, db.begin():
            ExternalDataSourceService(db, registry).create_data_source(
                ExternalDataSourceCreate(key="source_fp", name="Source"),
                account_scope_key="test_scope",
            )
        return registry
    return make


def _run(pg, registry, started_at: datetime) -> int:
    with pg() as db, db.begin():
        service = ImportRunService(db, registry)
        run = service.create_import_run("source_fp", ImportRunCreate(trigger_type="manual"))
        service.start_import_run(run.id, now=started_at)
        return run.id


def _register(pg, registry, run_id, content, now, version=None):
    with pg() as db, db.begin():
        result = ExternalRecordService(db, registry).register_payload(
            run_id,
            PayloadRegistration(entity_type="launch", external_id="launch-1", payload=content),
            now=now,
            fingerprint_version=version,
        )
        return result.outcome, result.payload.id, result.payload_created


def _payloads(pg) -> list[ExternalRecordPayload]:
    with pg() as db:
        rows = list(db.scalars(select(ExternalRecordPayload).order_by(ExternalRecordPayload.id)))
        for row in rows:
            db.expunge(row)
        return rows


# --- Adapter spec -------------------------------------------------------------


def test_spec_requires_a_declared_default_version() -> None:
    with pytest.raises(ValueError, match="fingerprint_version"):
        SourceAdapterSpec(key="x", entity_types=frozenset({"a"}), fingerprints={1: FP_V1})
    with pytest.raises(ValueError, match="fingerprint_version"):
        SourceAdapterSpec(key="x", entity_types=frozenset({"a"}), fingerprint_version=1)
    with pytest.raises(ValueError, match=">= 1"):
        SourceAdapterSpec(key="x", entity_types=frozenset({"a"}), fingerprints={0: FP_V1}, fingerprint_version=0)


def test_registered_versions_cannot_be_replaced() -> None:
    spec = _registry().get("source_fp")
    with pytest.raises(TypeError):
        spec.fingerprints[1] = FP_V2  # type: ignore[index]
    assert spec.fingerprint_for(None) is FP_V1
    assert spec.fingerprint_for(2) is FP_V2
    with pytest.raises(ValueError, match="no fingerprint version 3"):
        spec.fingerprint_for(3)


def test_spec_without_fingerprints() -> None:
    spec = _registry(with_fingerprint=False).get("source_fp")
    assert spec.fingerprint_for(None) is None
    with pytest.raises(ValueError):
        spec.fingerprint_for(1)


# --- Service behaviour (PostgreSQL) -------------------------------------------


def test_without_fingerprint_behaviour_is_unchanged(pg, setup) -> None:
    registry = setup(_registry(with_fingerprint=False))
    run_1 = _run(pg, registry, T0)
    first = _register(pg, registry, run_1, _content(count=10), at(1))
    run_2 = _run(pg, registry, at(10))
    second = _register(pg, registry, run_2, _content(count=11), at(11))

    assert first[0] is RecordOutcome.CREATED
    assert second[0] is RecordOutcome.UPDATED
    assert second[1] != first[1]
    assert len(_payloads(pg)) == 2


def test_equivalent_content_reuses_the_current_payload(pg, setup) -> None:
    registry = setup()
    run_1 = _run(pg, registry, T0)
    first = _register(pg, registry, run_1, _content(count=10), at(1))
    run_2 = _run(pg, registry, at(10))
    second = _register(pg, registry, run_2, _content(count=11), at(11))

    assert second == (RecordOutcome.UNCHANGED, first[1], False)
    payloads = _payloads(pg)
    assert len(payloads) == 1
    # The stored original is untouched and its hash still matches it.
    assert payloads[0].payload == _content(count=10)
    assert payloads[0].payload_hash == compute_payload_hash(payloads[0].payload)
    with pg() as db:
        observations = ExternalRecordService(db, registry).list_observations(
            db.scalar(select(ExternalRecordPayload.external_record_id))
        )
        assert [o.external_record_payload_id for o in observations] == [first[1], first[1]]


def test_real_change_stores_the_full_new_content(pg, setup) -> None:
    registry = setup()
    run_1 = _run(pg, registry, T0)
    first = _register(pg, registry, run_1, _content(), at(1))
    run_2 = _run(pg, registry, at(10))
    second = _register(pg, registry, run_2, _content(status="Success", count=11), at(11))

    assert second[0] is RecordOutcome.UPDATED and second[2] is True
    stored = _payloads(pg)[-1]
    assert stored.payload == _content(status="Success", count=11)  # nothing removed
    assert stored.payload_hash == compute_payload_hash(stored.payload)
    assert second[1] != first[1]


def test_only_the_current_payload_is_compared(pg, setup) -> None:
    registry = setup()
    contents = [
        _content(status="Go", count=10),       # A
        _content(status="Success", count=11),  # B: real change, now current
        _content(status="Go", count=12),       # A': equivalent to A, not to B
    ]
    results = []
    for index, content in enumerate(contents):
        run_id = _run(pg, registry, at(index * 10))
        results.append(_register(pg, registry, run_id, content, at(index * 10 + 1)))

    assert [r[0] for r in results] == [
        RecordOutcome.CREATED, RecordOutcome.UPDATED, RecordOutcome.UPDATED,
    ]
    assert results[2][2] is True  # A' stored in full, A is not searched for
    assert len(_payloads(pg)) == 3


def test_exact_content_of_an_older_version_is_still_reused(pg, setup) -> None:
    registry = setup()
    results = []
    for index, content in enumerate([_content(status="Go"), _content(status="Success"), _content(status="Go")]):
        run_id = _run(pg, registry, at(index * 10))
        results.append(_register(pg, registry, run_id, content, at(index * 10 + 1)))
    assert results[2][1] == results[0][1]  # exact hash match, unchanged behaviour
    assert len(_payloads(pg)) == 2


def test_equivalent_content_in_the_same_run_is_a_duplicate(pg, setup) -> None:
    registry = setup()
    run_id = _run(pg, registry, T0)
    _register(pg, registry, run_id, _content(count=10), at(1))
    outcome = _register(pg, registry, run_id, _content(count=11), at(2))[0]
    assert outcome is RecordOutcome.DUPLICATE
    with pg() as db:
        assert db.scalar(select(func.count()).select_from(ExternalRecordPayload)) == 1


def test_explicit_fingerprint_version(pg, setup) -> None:
    registry = setup()
    run_1 = _run(pg, registry, T0)
    _register(pg, registry, run_1, _content(image="a.png"), at(1))

    run_2 = _run(pg, registry, at(10))
    # Version 1 does not ignore the image: a real change.
    assert _register(pg, registry, run_2, _content(image="b.png"), at(11), version=1)[0] is RecordOutcome.UPDATED
    run_3 = _run(pg, registry, at(20))
    # Version 2 ignores it: equivalent to the current payload (b.png).
    assert _register(pg, registry, run_3, _content(image="c.png", count=99), at(21), version=2)[0] is RecordOutcome.UNCHANGED

    run_4 = _run(pg, registry, at(30))
    with pytest.raises(ServiceValidationError, match="no fingerprint version 7"):
        _register(pg, registry, run_4, _content(), at(31), version=7)


def test_fingerprint_version_without_adapter_is_refused(pg) -> None:
    registry = AdapterRegistry()
    with pg() as db, db.begin():
        ExternalDataSourceService(db, registry).create_data_source(
            ExternalDataSourceCreate(key="source_fp", name="Source"),
            account_scope_key="test_scope",
        )
    run_id = _run(pg, registry, T0)
    with pytest.raises(ServiceValidationError, match="no adapter"):
        _register(pg, registry, run_id, _content(), at(1), version=1)
    # Without a version the generic behaviour applies.
    assert _register(pg, registry, run_id, _content(), at(2))[0] is RecordOutcome.CREATED
