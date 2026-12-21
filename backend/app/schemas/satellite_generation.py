from datetime import date, datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    PositiveInt,
    field_validator,
    model_validator,
)


NAME_MAX_LENGTH = 150
DESIGNATION_MAX_LENGTH = 100
MANUFACTURER_MAX_LENGTH = 200


def _validate_name(value) -> str:
    if value is None:
        raise ValueError("name cannot be null")
    if not isinstance(value, str):
        raise ValueError("name must be a string")

    value = value.strip()
    if not value:
        raise ValueError("name cannot be empty")
    if len(value) > NAME_MAX_LENGTH:
        raise ValueError(
            f"name cannot exceed {NAME_MAX_LENGTH} characters"
        )
    return value


def _normalize_optional_text(
    value,
    field_name: str,
    max_length: int | None,
):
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


def validate_generation_period(
    valid_from: date | None,
    valid_until: date | None,
) -> None:
    """Raise ValueError when valid_until is earlier than valid_from.

    Both dates are optional; an equal start and end date is allowed
    (``valid_until`` is "not earlier than" ``valid_from``).
    """
    if (
        valid_from is not None
        and valid_until is not None
        and valid_until < valid_from
    ):
        raise ValueError(
            "valid_until cannot be earlier than valid_from"
        )


class SatelliteGenerationBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    designation: str | None = None
    manufacturer: str | None = None
    description: str | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    source_id: PositiveInt | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value):
        return _validate_name(value)

    @field_validator("designation", mode="before")
    @classmethod
    def validate_designation(cls, value):
        return _normalize_optional_text(
            value, "designation", DESIGNATION_MAX_LENGTH
        )

    @field_validator("manufacturer", mode="before")
    @classmethod
    def validate_manufacturer(cls, value):
        return _normalize_optional_text(
            value, "manufacturer", MANUFACTURER_MAX_LENGTH
        )

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value):
        return _normalize_optional_text(value, "description", None)

    @model_validator(mode="after")
    def validate_period(self):
        validate_generation_period(self.valid_from, self.valid_until)
        return self


class SatelliteGenerationCreate(SatelliteGenerationBase):
    constellation_id: PositiveInt


class SatelliteGenerationUpdate(BaseModel):
    """Partial update.

    ``constellation_id`` is intentionally not updatable: moving a
    generation to another constellation would silently invalidate the
    constellation consistency of the satellites that reference it.
    """

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    designation: str | None = None
    manufacturer: str | None = None
    description: str | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    source_id: PositiveInt | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value):
        return _validate_name(value)

    @field_validator("designation", mode="before")
    @classmethod
    def validate_designation(cls, value):
        return _normalize_optional_text(
            value, "designation", DESIGNATION_MAX_LENGTH
        )

    @field_validator("manufacturer", mode="before")
    @classmethod
    def validate_manufacturer(cls, value):
        return _normalize_optional_text(
            value, "manufacturer", MANUFACTURER_MAX_LENGTH
        )

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value):
        return _normalize_optional_text(value, "description", None)

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        # Only checks the period when both dates are in this request; the
        # merged period (with stored values) is checked by the service.
        validate_generation_period(self.valid_from, self.valid_until)
        return self


class SatelliteGenerationRead(BaseModel):
    """Internal read model returned by SatelliteGenerationService.

    Not a response contract: routes serialize it through
    SatelliteGenerationPublicResponse or SatelliteGenerationAdminResponse,
    so a field added here is not exposed by itself.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    constellation_id: int
    name: str
    designation: str | None
    manufacturer: str | None
    description: str | None
    valid_from: date | None
    valid_until: date | None
    source_id: int | None
    created_at: datetime
    # Number of satellites that reference this generation.
    satellite_count: int = 0


# Public and admin responses are separate, explicit contracts that never
# inherit from each other: extending an admin response cannot extend a
# public one. See app/schemas/constellation.py.


class SatelliteGenerationPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    constellation_id: int
    name: str
    designation: str | None
    manufacturer: str | None
    description: str | None
    valid_from: date | None
    valid_until: date | None
    source_id: int | None
    created_at: datetime
    # Number of satellites that reference this generation.
    satellite_count: int = 0


class SatelliteGenerationAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    constellation_id: int
    name: str
    designation: str | None
    manufacturer: str | None
    description: str | None
    valid_from: date | None
    valid_until: date | None
    source_id: int | None
    created_at: datetime
    # Number of satellites that reference this generation.
    satellite_count: int = 0


class SatelliteGenerationPublicSummary(BaseModel):
    """Compact generation info embedded in public satellite responses.

    Contains no satellites, so serialization cannot become circular.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    constellation_id: int
    name: str
    designation: str | None


class SatelliteGenerationAdminSummary(BaseModel):
    """Compact generation info embedded in admin satellite responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    constellation_id: int
    name: str
    designation: str | None
