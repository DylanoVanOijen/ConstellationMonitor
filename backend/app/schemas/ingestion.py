"""Input models for the ingestion foundation (phase 3.4.2).

These are service inputs only: there are no ingestion API endpoints yet,
so there are no public or admin response contracts here.

Credentials are never stored:

* ``configuration`` is only accepted through the typed configuration
  model of the source's adapter (validated in the service, see
  app/ingestion/registry.py). The key/value checks here are an extra
  safety net, not the validation itself.
* ``parameters`` reject keys that look like credentials and values that
  contain them (URLs with user info, bearer tokens, ...).
* ``base_url`` may not contain user info, a query string or a fragment.

Every model sets ``hide_input_in_errors`` so a rejected value does not
reappear in the text of a ValidationError. ``ValidationError.errors()``
still contains the input: never return or log it unfiltered (the API
uses app/validation_errors.py).
"""

import re
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    field_validator,
)

from app.ingestion.redaction import find_sensitive_keys, find_sensitive_values
from app.ingestion.registry import validate_entity_type
from app.models.ingestion import (
    IMPORT_RUN_ERROR_CATEGORIES,
    IMPORT_RUN_TRIGGER_TYPES,
)


KEY_MAX_LENGTH = 100
NAME_MAX_LENGTH = 150
BASE_URL_MAX_LENGTH = 1000
RUN_KEY_MAX_LENGTH = 200
EXTERNAL_ID_MAX_LENGTH = 200

_KEY_PATTERN = re.compile(r"[a-z][a-z0-9_]*")

ImportTriggerType = Literal[IMPORT_RUN_TRIGGER_TYPES]  # type: ignore[valid-type]
ImportErrorCategory = Literal[IMPORT_RUN_ERROR_CATEGORIES]  # type: ignore[valid-type]
ImportCompletionStatus = Literal["completed", "completed_with_warnings"]

_SAFE_CONFIG = ConfigDict(extra="forbid", hide_input_in_errors=True)


def validate_non_sensitive_mapping(value, field_name: str):
    """Reject a mapping with credential-like keys or values. Only the
    paths are reported, never the values."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError(f"{field_name} must be a JSON object")
    sensitive_keys = find_sensitive_keys(value)
    if sensitive_keys:
        raise ValueError(
            f"{field_name} must not contain credentials "
            f"(rejected keys: {', '.join(sorted(sensitive_keys))})"
        )
    sensitive_values = find_sensitive_values(value)
    if sensitive_values:
        raise ValueError(
            f"{field_name} must not contain credentials "
            f"(rejected values at: {', '.join(sorted(sensitive_values))})"
        )
    return value


def _validate_required_text(value, field_name: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    value = value.strip()
    if not value:
        raise ValueError(f"{field_name} cannot be empty")
    if len(value) > max_length:
        raise ValueError(
            f"{field_name} cannot exceed {max_length} characters"
        )
    return value


def _normalize_optional_text(value, field_name: str, max_length: int | None):
    """Trim optional text; an empty or blank value is stored as NULL."""
    if value is None or not isinstance(value, str):
        return value
    value = value.strip()
    if not value:
        return None
    if max_length is not None and len(value) > max_length:
        raise ValueError(
            f"{field_name} cannot exceed {max_length} characters"
        )
    return value


def _identifier_text(value, field_name: str, *, required: bool):
    # Providers use numeric ids too (NORAD catalog numbers, GP_IDs);
    # they are stored as text. Booleans are not ids.
    if value is None and not required:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    return _validate_required_text(value, field_name, EXTERNAL_ID_MAX_LENGTH)


def validate_data_source_key(value) -> str:
    if not isinstance(value, str):
        raise ValueError("key must be a string")
    if len(value) > KEY_MAX_LENGTH:
        raise ValueError(f"key cannot exceed {KEY_MAX_LENGTH} characters")
    if not _KEY_PATTERN.fullmatch(value):
        raise ValueError(
            "key must start with a lowercase letter and contain only "
            "lowercase letters, digits and underscores"
        )
    return value


def _validate_base_url(value):
    value = _normalize_optional_text(value, "base_url", BASE_URL_MAX_LENGTH)
    if value is None:
        return None
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError("base_url must be an absolute http(s) URL")
    if "@" in parts.netloc:
        raise ValueError("base_url must not contain credentials")
    if parts.query or parts.fragment:
        raise ValueError(
            "base_url must not contain a query string or fragment"
        )
    return value


class ExternalDataSourceCreate(BaseModel):
    model_config = _SAFE_CONFIG

    key: str
    name: str
    base_url: str | None = None
    description: str | None = None
    is_active: bool = True
    # Validated by the adapter's typed configuration model.
    configuration: dict[str, Any] | None = None

    @field_validator("key", mode="before")
    @classmethod
    def validate_key(cls, value):
        return validate_data_source_key(value)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value):
        return _validate_required_text(value, "name", NAME_MAX_LENGTH)

    @field_validator("base_url", mode="before")
    @classmethod
    def validate_base_url(cls, value):
        return _validate_base_url(value)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value):
        return _normalize_optional_text(value, "description", None)

    @field_validator("configuration", mode="before")
    @classmethod
    def validate_configuration(cls, value):
        return validate_non_sensitive_mapping(value, "configuration")


class ImportRunCreate(BaseModel):
    model_config = _SAFE_CONFIG

    trigger_type: ImportTriggerType
    run_key: str | None = None
    parameters: dict[str, Any] | None = None

    @field_validator("run_key", mode="before")
    @classmethod
    def validate_run_key(cls, value):
        return _normalize_optional_text(value, "run_key", RUN_KEY_MAX_LENGTH)

    @field_validator("parameters", mode="before")
    @classmethod
    def validate_parameters(cls, value):
        return validate_non_sensitive_mapping(value, "parameters")


class ImportRunCompletion(BaseModel):
    """Successful end of a run. Counts are maintained by the service
    while records are registered and are not passed in here."""

    model_config = _SAFE_CONFIG

    status: ImportCompletionStatus = "completed"
    # Only for completed_with_warnings: an optional category and summary.
    error_category: ImportErrorCategory | None = None
    warning_summary: str | None = None

    @field_validator("warning_summary", mode="before")
    @classmethod
    def validate_warning_summary(cls, value):
        return _normalize_optional_text(value, "warning_summary", None)


class ImportRunFailure(BaseModel):
    model_config = _SAFE_CONFIG

    error_category: ImportErrorCategory
    error_summary: str

    @field_validator("error_summary", mode="before")
    @classmethod
    def validate_error_summary(cls, value):
        # Length is capped (and the text redacted) by the service.
        if not isinstance(value, str) or not value.strip():
            raise ValueError("error_summary cannot be empty")
        return value.strip()


class PayloadRegistration(BaseModel):
    """One received external object.

    ``payload`` is the raw JSON object as received; its hash is computed
    by the service. There is deliberately no ``retrieved_at``: the
    service records the retrieval time itself. The adapter supplies the
    source's own times when the source provides them (otherwise NULL):

    * ``source_effective_at``: the moment the data is about (GP EPOCH);
    * ``source_updated_at``: when the source created or last updated the
      data (GP CREATION_DATE, LL2 last_updated).
    """

    model_config = _SAFE_CONFIG

    entity_type: str
    external_id: str
    subject_external_id: str | None = None
    payload: dict[str, Any]
    source_effective_at: AwareDatetime | None = None
    source_updated_at: AwareDatetime | None = None

    @field_validator("entity_type", mode="before")
    @classmethod
    def validate_entity_type(cls, value):
        return validate_entity_type(value)

    @field_validator("external_id", mode="before")
    @classmethod
    def validate_external_id(cls, value):
        return _identifier_text(value, "external_id", required=True)

    @field_validator("subject_external_id", mode="before")
    @classmethod
    def validate_subject_external_id(cls, value):
        return _identifier_text(value, "subject_external_id", required=False)
