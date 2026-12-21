"""Ingestion foundation (phase 3.4.2): unit tests without PostgreSQL.

Payload hashing, input validation, the adapter registry, the status
transition table and the model metadata (foreign keys, cascades, lazy
loading, Source untouched). ORM guards are exercised on an in-memory
SQLite database. Database behaviour (constraints, triggers, services)
is covered by tests/test_ingestion_postgres.py; credential handling by
tests/test_ingestion_security.py.
"""

import hashlib
from datetime import datetime, timezone

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.ingestion.registry import (
    AdapterRegistry,
    SourceAdapterSpec,
    validate_entity_type,
)
from app.models.ingestion import (
    IMPORT_RUN_STATUS_TRANSITIONS,
    IMPORT_RUN_STATUSES,
    IMPORT_RUN_TERMINAL_STATUSES,
    ExternalDataSource,
    ExternalRecord,
    ExternalRecordObservation,
    ExternalRecordPayload,
    ImmutableIngestionDataError,
    ImportRun,
)
from app.schemas.ingestion import (
    ExternalDataSourceCreate,
    ImportRunCompletion,
    ImportRunCreate,
    ImportRunFailure,
    PayloadRegistration,
)
from app.services.errors import ServiceValidationError
from app.services.ingestion_service import (
    canonical_payload_json,
    compute_payload_hash,
)


INGESTION_TABLES = (
    "external_data_sources",
    "import_runs",
    "external_records",
    "external_record_payloads",
    "external_record_observations",
)

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


# --- Payload hashing --------------------------------------------------------


def test_canonical_json_sorts_keys_and_drops_whitespace() -> None:
    assert (
        canonical_payload_json({"b": 1, "a": {"d": [1, 2], "c": None}})
        == '{"a":{"c":null,"d":[1,2]},"b":1}'
    )


def test_hash_is_sha256_of_utf8_canonical_json() -> None:
    payload = {"name": "Galileo-É", "norad": 12345, "ok": True}
    expected = hashlib.sha256(
        '{"name":"Galileo-É","norad":12345,"ok":true}'.encode("utf-8")
    ).hexdigest()

    assert compute_payload_hash(payload) == expected
    assert len(expected) == 64 and expected == expected.lower()


def test_hash_ignores_key_order() -> None:
    assert compute_payload_hash({"a": 1, "b": 2}) == compute_payload_hash(
        {"b": 2, "a": 1}
    )


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ({"a": 1}, {"a": 2}),
        ({"a": 1}, {"a": 1.0}),
        ({"a": 1}, {"a": True}),
        ({"a": "1"}, {"a": 1}),
        ({"a": [1, 2]}, {"a": [2, 1]}),
        ({"a": None}, {}),
    ],
)
def test_hash_changes_with_content(first, second) -> None:
    assert compute_payload_hash(first) != compute_payload_hash(second)


@pytest.mark.parametrize(
    "payload",
    [
        {"a": float("nan")},
        {"a": float("inf")},
        {1: "non-string key"},
        {"a": "nul\x00char"},
        {"nul\x00key": 1},
        {"a": {1, 2}},
        {"a": datetime(2026, 1, 1)},
        [1, 2, 3],
        "not an object",
    ],
)
def test_invalid_payloads_are_rejected(payload) -> None:
    with pytest.raises(ServiceValidationError):
        compute_payload_hash(payload)


# --- Input validation -------------------------------------------------------


@pytest.mark.parametrize(
    "key", ["spacetrack", "launch_library_2", "a", "x9_y"]
)
def test_valid_data_source_keys(key: str) -> None:
    assert ExternalDataSourceCreate(key=key, name="N").key == key


@pytest.mark.parametrize(
    "key",
    ["", "SpaceTrack", "space track", "2ll", "_x", "space-track", " x", 5],
)
def test_invalid_data_source_keys(key) -> None:
    with pytest.raises(ValidationError):
        ExternalDataSourceCreate(key=key, name="N")


def test_data_source_name_is_trimmed_and_required() -> None:
    assert ExternalDataSourceCreate(key="k", name="  N  ").name == "N"
    with pytest.raises(ValidationError):
        ExternalDataSourceCreate(key="k", name="   ")


@pytest.mark.parametrize(
    "base_url",
    [
        "https://user:pass@example.org",
        "https://token@example.org",
        "https://example.org/api?key=abc",
        "https://example.org/#frag",
        "ftp://example.org",
        "example.org",
    ],
)
def test_invalid_base_urls(base_url: str) -> None:
    with pytest.raises(ValidationError):
        ExternalDataSourceCreate(key="k", name="N", base_url=base_url)


def test_valid_base_url_and_blank_is_null() -> None:
    assert (
        ExternalDataSourceCreate(
            key="k", name="N", base_url="https://ll.thespacedevs.com/2.3.0"
        ).base_url
        == "https://ll.thespacedevs.com/2.3.0"
    )
    assert ExternalDataSourceCreate(key="k", name="N", base_url=" ").base_url is None


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        ExternalDataSourceCreate(key="k", name="N", password="x")
    with pytest.raises(ValidationError):
        ImportRunCreate(trigger_type="manual", status="completed")


@pytest.mark.parametrize("trigger_type", ["manual", "historical", "scheduled"])
def test_valid_trigger_types(trigger_type: str) -> None:
    assert ImportRunCreate(trigger_type=trigger_type).trigger_type == trigger_type


def test_invalid_trigger_type_and_error_category() -> None:
    with pytest.raises(ValidationError):
        ImportRunCreate(trigger_type="cron")
    with pytest.raises(ValidationError):
        ImportRunFailure(error_category="oops", error_summary="x")
    with pytest.raises(ValidationError):
        ImportRunFailure(error_category="network", error_summary="  ")
    with pytest.raises(ValidationError):
        ImportRunCompletion(status="failed")
    assert (
        ImportRunFailure(error_category="interrupted", error_summary="x")
        .error_category
        == "interrupted"
    )


def _registration(**values) -> PayloadRegistration:
    return PayloadRegistration(
        **({"entity_type": "gp", "external_id": "1", "payload": {}} | values)
    )


def test_payload_registration_identifiers_become_text() -> None:
    registration = _registration(external_id=231234567, subject_external_id=25544)
    assert registration.external_id == "231234567"
    assert registration.subject_external_id == "25544"
    assert _registration().subject_external_id is None

    for bad in (True, "", "   ", None):
        with pytest.raises(ValidationError):
            _registration(external_id=bad)
    for bad in (True, "", "  "):
        with pytest.raises(ValidationError):
            _registration(subject_external_id=bad)


def test_payload_registration_has_no_retrieved_at() -> None:
    # The retrieval time is set by the service, never by an adapter.
    with pytest.raises(ValidationError):
        _registration(retrieved_at=T0)


def test_source_times_are_optional_and_must_be_aware() -> None:
    registration = _registration(
        source_effective_at=T0, source_updated_at=T0
    )
    assert registration.source_effective_at == T0
    with pytest.raises(ValidationError):
        _registration(source_effective_at=datetime(2026, 1, 1))
    with pytest.raises(ValidationError):
        _registration(source_updated_at=datetime(2026, 1, 1))


# --- Entity types and adapter registry --------------------------------------


@pytest.mark.parametrize(
    "entity_type", ["gp", "satcat", "launch", "gp_history", "a" * 50, "x1"]
)
def test_valid_entity_types(entity_type: str) -> None:
    assert validate_entity_type(entity_type) == entity_type
    assert _registration(entity_type=entity_type).entity_type == entity_type


@pytest.mark.parametrize(
    "entity_type",
    ["", "GP", "gp history", "gp-history", "1gp", "_gp", "a" * 51, " gp", 5],
)
def test_invalid_entity_types(entity_type) -> None:
    with pytest.raises(ValueError):
        validate_entity_type(entity_type)
    with pytest.raises(ValidationError):
        _registration(entity_type=entity_type)


class _Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page_size: int = 100


def test_adapter_spec_validates_its_declarations() -> None:
    spec = SourceAdapterSpec(
        key="spacetrack",
        entity_types=frozenset({"gp", "satcat"}),
        configuration_model=_Config,
    )
    registry = AdapterRegistry()
    registry.register(spec)
    assert registry.get("spacetrack") is spec
    assert registry.get("launch_library_2") is None
    with pytest.raises(ValueError):
        registry.register(spec)

    with pytest.raises(ValueError):
        SourceAdapterSpec(key="Space Track", entity_types=frozenset({"gp"}))
    with pytest.raises(ValueError):
        SourceAdapterSpec(key="x", entity_types=frozenset())
    with pytest.raises(ValueError):
        SourceAdapterSpec(key="x", entity_types=frozenset({"Bad Type"}))


def test_configuration_models_must_forbid_extra_fields() -> None:
    class Loose(BaseModel):
        page_size: int = 1

    with pytest.raises(ValueError, match="extra='forbid'"):
        SourceAdapterSpec(
            key="x", entity_types=frozenset({"a"}), configuration_model=Loose
        )


@pytest.mark.parametrize(
    "field_name", ["password", "api_key", "access_token", "client_secret"]
)
def test_configuration_models_cannot_declare_credentials(field_name) -> None:
    model = type(
        "WithSecret",
        (BaseModel,),
        {
            "__annotations__": {field_name: str},
            "model_config": ConfigDict(extra="forbid"),
        },
    )
    with pytest.raises(ValueError, match="credential"):
        SourceAdapterSpec(
            key="x", entity_types=frozenset({"a"}), configuration_model=model
        )


def test_nested_credential_fields_are_refused_too() -> None:
    class Auth(BaseModel):
        model_config = ConfigDict(extra="forbid")
        username: str

    class Outer(BaseModel):
        model_config = ConfigDict(extra="forbid")
        auth_settings: Auth

    with pytest.raises(ValueError, match="credential"):
        SourceAdapterSpec(
            key="x", entity_types=frozenset({"a"}), parameters_model=Outer
        )


# --- Status transitions -----------------------------------------------------


def test_transition_table_covers_every_status() -> None:
    assert set(IMPORT_RUN_STATUS_TRANSITIONS) == set(IMPORT_RUN_STATUSES)
    for targets in IMPORT_RUN_STATUS_TRANSITIONS.values():
        assert targets <= set(IMPORT_RUN_STATUSES)


def test_terminal_statuses_have_no_transitions() -> None:
    for status in IMPORT_RUN_TERMINAL_STATUSES:
        assert IMPORT_RUN_STATUS_TRANSITIONS[status] == frozenset()


def test_pending_cannot_complete_directly() -> None:
    assert IMPORT_RUN_STATUS_TRANSITIONS["pending"] == {"running", "failed"}


# --- Model metadata ---------------------------------------------------------


def test_ingestion_tables_are_registered() -> None:
    for name in INGESTION_TABLES:
        assert name in Base.metadata.tables
    assert "external_record_versions" not in Base.metadata.tables


def test_all_ingestion_foreign_keys_restrict_deletes() -> None:
    for name in INGESTION_TABLES:
        for fk in Base.metadata.tables[name].foreign_keys:
            assert fk.ondelete == "RESTRICT", (name, fk.target_fullname)


def test_ingestion_tables_do_not_reference_domain_tables() -> None:
    for name in INGESTION_TABLES:
        targets = {
            fk.column.table.name
            for fk in Base.metadata.tables[name].foreign_keys
        }
        assert targets <= set(INGESTION_TABLES), name


def test_entity_type_has_no_fixed_list_in_the_database() -> None:
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in Base.metadata.tables["external_records"].constraints
        if constraint.name and constraint.name.startswith("ck_")
    }
    assert "ck_external_records_entity_type_format" in checks
    assert " IN (" not in checks["ck_external_records_entity_type_format"]


LARGE_COLLECTIONS = [
    ExternalDataSource.import_runs,
    ExternalDataSource.external_records,
    ImportRun.observations,
    ExternalRecord.payloads,
    ExternalRecord.observations,
    ExternalRecordPayload.observations,
]


@pytest.mark.parametrize("relationship_property", LARGE_COLLECTIONS)
def test_collections_never_cascade_deletes_or_lazy_load(
    relationship_property,
) -> None:
    prop = relationship_property.property
    assert prop.passive_deletes == "all"
    assert not prop.cascade.delete
    assert not prop.cascade.delete_orphan
    assert prop.lazy == "raise"


def test_integer_primary_keys() -> None:
    for name in INGESTION_TABLES:
        (pk,) = Base.metadata.tables[name].primary_key.columns
        assert type(pk.type).__name__ == "Integer"


def test_source_table_is_unchanged() -> None:
    sources = Base.metadata.tables["sources"]
    assert [column.name for column in sources.columns] == [
        "id",
        "name",
        "source_type",
        "url",
        "description",
        "created_at",
    ]
    referencing = sorted(
        table.name
        for table in Base.metadata.tables.values()
        for fk in table.foreign_keys
        if fk.column.table.name == "sources"
    )
    assert referencing == [
        "satellite_assignments",
        "satellite_constellation_memberships",
        "satellite_generations",
        "tle_records",
    ]


# --- ORM guards (SQLite) ----------------------------------------------------


@pytest.fixture
def sqlite_session():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [Base.metadata.tables[name] for name in INGESTION_TABLES]
    Base.metadata.create_all(bind=engine, tables=tables)
    factory = sessionmaker(bind=engine)
    try:
        yield factory
    finally:
        engine.dispose()


def _add_observation(db) -> ExternalRecordObservation:
    source = ExternalDataSource(key="k", name="N")
    db.add(source)
    db.flush()
    run = ImportRun(
        external_data_source_id=source.id,
        trigger_type="manual",
        status="running",
        started_at=T0,
    )
    record = ExternalRecord(
        external_data_source_id=source.id,
        entity_type="gp",
        external_id="1",
        first_seen_at=T0,
        last_seen_at=T0,
    )
    db.add_all([run, record])
    db.flush()
    payload = ExternalRecordPayload(
        external_data_source_id=source.id,
        external_record_id=record.id,
        payload={"a": 1},
        payload_hash=compute_payload_hash({"a": 1}),
    )
    db.add(payload)
    db.flush()
    observation = ExternalRecordObservation(
        external_data_source_id=source.id,
        external_record_id=record.id,
        external_record_payload_id=payload.id,
        import_run_id=run.id,
        retrieved_at=T0,
    )
    db.add(observation)
    db.flush()
    return observation


def test_orm_refuses_to_update_payloads_and_observations(sqlite_session) -> None:
    with sqlite_session() as db:
        observation = _add_observation(db)
        observation.payload.payload = {"a": 2}
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()
    with sqlite_session() as db:
        observation = _add_observation(db)
        observation.source_updated_at = T0
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()


def test_orm_refuses_to_delete_payloads_and_observations(sqlite_session) -> None:
    with sqlite_session() as db:
        observation = _add_observation(db)
        db.delete(observation)
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()
    with sqlite_session() as db:
        observation = _add_observation(db)
        db.delete(observation.payload)
        with pytest.raises(ImmutableIngestionDataError):
            db.flush()


def test_large_collections_raise_instead_of_lazy_loading(sqlite_session) -> None:
    with sqlite_session() as db:
        observation = _add_observation(db)
        db.commit()
        db.expire_all()

        run = db.get(ImportRun, observation.import_run_id)
        record = db.get(ExternalRecord, observation.external_record_id)
        payload = db.get(ExternalRecordPayload, observation.external_record_payload_id)
        source = db.get(ExternalDataSource, observation.external_data_source_id)

        for access in (
            lambda: run.observations,
            lambda: record.payloads,
            lambda: record.observations,
            lambda: payload.observations,
            lambda: source.import_runs,
            lambda: source.external_records,
        ):
            with pytest.raises(InvalidRequestError, match="lazy='raise'"):
                access()

        # Single-row (many-to-one) relationships keep working.
        loaded = db.get(ExternalRecordObservation, observation.id)
        assert loaded.payload.payload == {"a": 1}
        assert loaded.import_run.id == run.id
        assert loaded.external_record.external_id == "1"
