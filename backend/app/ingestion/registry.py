"""Adapter specifications per external data source.

The database only checks the *format* of ``entity_type`` (lowercase,
no spaces, at most 50 characters). Which entity types a data source may
produce, and what its configuration looks like, is declared by the
adapter for that source; there is deliberately no global list that has
to know every future provider.

Naming convention for entity types: name the provider's own resource,
never an interpreted domain concept. The data source is already part of
the record identity, so names do not repeat the provider. For example
Space-Track ``gp`` / ``satcat`` and Launch Library 2 ``launch`` /
``agency``; never a generic ``satellite``, which would blur a catalog
entry with a launch payload.

Configuration is typed: an adapter that needs configuration supplies a
Pydantic model (``extra="forbid"``). A data source without such a model
cannot store configuration at all. Configuration models must not
declare credential fields; registration refuses them. Credentials live
in environment variables only.

Fingerprints (optional): an adapter can declare versioned fingerprint
functions. When the fingerprint of newly received content equals that of
the record's *current* payload, the service reuses that payload instead
of storing an equivalent copy (see ExternalRecordService.register_payload
and docs/ll2-ingestion-design.md, section 5). A fingerprint version is
frozen once used: a change is a new version, and old versions stay
registered so that runs (and their retries) keep using the version they
recorded.

Adapters are registered explicitly (app.ingestion.sources).
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from pydantic import BaseModel

from app.ingestion.redaction import is_sensitive_key


ENTITY_TYPE_MAX_LENGTH = 50
_ENTITY_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9_]*")
_DATA_SOURCE_KEY_PATTERN = re.compile(r"[a-z][a-z0-9_]*")


def validate_entity_type(value) -> str:
    if not isinstance(value, str):
        raise ValueError("entity_type must be a string")
    if len(value) > ENTITY_TYPE_MAX_LENGTH:
        raise ValueError(
            f"entity_type cannot exceed {ENTITY_TYPE_MAX_LENGTH} characters"
        )
    if not _ENTITY_TYPE_PATTERN.fullmatch(value):
        raise ValueError(
            "entity_type must start with a lowercase letter and contain "
            "only lowercase letters, digits and underscores"
        )
    return value


def _model_field_names(model: type[BaseModel]) -> list[str]:
    names: list[str] = []
    for name, info in model.model_fields.items():
        names.append(name)
        if info.alias:
            names.append(info.alias)
        annotation = info.annotation
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            names.extend(f"{name}.{sub}" for sub in _model_field_names(annotation))
    return names


@dataclass(frozen=True)
class SourceAdapterSpec:
    key: str
    entity_types: frozenset[str]
    configuration_model: type[BaseModel] | None = None
    parameters_model: type[BaseModel] | None = None
    # Versioned fingerprint functions ((entity_type, content) -> hex
    # digest) and the version used by default for new runs.
    fingerprints: Mapping[int, Callable[[str, dict[str, Any]], str]] = field(
        default_factory=dict
    )
    fingerprint_version: int | None = None

    def __post_init__(self) -> None:
        if not _DATA_SOURCE_KEY_PATTERN.fullmatch(self.key):
            raise ValueError(f"Invalid data source key: {self.key!r}")
        if not self.entity_types:
            raise ValueError("An adapter must declare at least one entity type")
        for entity_type in self.entity_types:
            validate_entity_type(entity_type)
        for model in (self.configuration_model, self.parameters_model):
            if model is None:
                continue
            if model.model_config.get("extra") != "forbid":
                raise ValueError(
                    f"{model.__name__} must use extra='forbid'"
                )
            sensitive = [
                name
                for name in _model_field_names(model)
                if is_sensitive_key(name.rsplit(".", 1)[-1])
            ]
            if sensitive:
                raise ValueError(
                    f"{model.__name__} declares credential fields "
                    f"({', '.join(sensitive)}); credentials belong in "
                    "environment variables"
                )
        if self.fingerprints or self.fingerprint_version is not None:
            if any(
                not isinstance(version, int) or version < 1
                for version in self.fingerprints
            ):
                raise ValueError("Fingerprint versions must be integers >= 1")
            if self.fingerprint_version not in self.fingerprints:
                raise ValueError(
                    "fingerprint_version must be one of the declared "
                    "fingerprint versions"
                )
        # Read-only view: a registered version cannot be replaced later.
        object.__setattr__(
            self, "fingerprints", MappingProxyType(dict(self.fingerprints))
        )

    def fingerprint_for(
        self, version: int | None
    ) -> Callable[[str, dict[str, Any]], str] | None:
        """The fingerprint function of ``version`` (default: the
        adapter's current version); None when the adapter has none."""
        if not self.fingerprints:
            if version is not None:
                raise ValueError(
                    f"Adapter '{self.key}' declares no fingerprint versions"
                )
            return None
        chosen = self.fingerprint_version if version is None else version
        if chosen not in self.fingerprints:
            raise ValueError(
                f"Adapter '{self.key}' has no fingerprint version {chosen}"
            )
        return self.fingerprints[chosen]


@dataclass
class AdapterRegistry:
    _specs: dict[str, SourceAdapterSpec] = field(default_factory=dict)

    def register(self, spec: SourceAdapterSpec) -> None:
        if spec.key in self._specs:
            raise ValueError(f"Adapter '{spec.key}' is already registered")
        self._specs[spec.key] = spec

    def get(self, key: str) -> SourceAdapterSpec | None:
        return self._specs.get(key)


# The application-wide registry. Services accept another instance, which
# keeps tests independent of global state.
adapter_registry = AdapterRegistry()
