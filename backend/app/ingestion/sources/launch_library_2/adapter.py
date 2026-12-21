"""Adapter specifications for the two Launch Library 2 data sources."""

from __future__ import annotations

from app.ingestion.registry import AdapterRegistry, SourceAdapterSpec
from app.ingestion.sources.launch_library_2.config import SOURCE_KEYS
from app.ingestion.sources.launch_library_2.fingerprint import (
    CURRENT_FINGERPRINT_VERSION,
    FINGERPRINTS,
    LAUNCH,
    PAYLOAD_FLIGHT,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LL2RunParameters,
    LL2SourceConfiguration,
)

ENTITY_TYPES = frozenset({LAUNCH, PAYLOAD_FLIGHT})


def adapter_spec(source_key: str) -> SourceAdapterSpec:
    return SourceAdapterSpec(
        key=source_key,
        entity_types=ENTITY_TYPES,
        configuration_model=LL2SourceConfiguration,
        parameters_model=LL2RunParameters,
        fingerprints=FINGERPRINTS,
        fingerprint_version=CURRENT_FINGERPRINT_VERSION,
    )


def register_launch_library_2(registry: AdapterRegistry) -> None:
    """Register every LL2 data source key: one adapter, one parser and
    one fingerprint for all of them (idempotent)."""
    for key in SOURCE_KEYS:
        if registry.get(key) is None:
            registry.register(adapter_spec(key))
