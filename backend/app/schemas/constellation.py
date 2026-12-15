from datetime import datetime
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    PositiveInt,
    field_validator,
    model_validator,
)


class ConstellationCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class ConstellationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    category_id: PositiveInt
    operator: str | None = None
    description: str | None = None
    website: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be empty")
        if len(value) > 150:
            raise ValueError("name cannot exceed 150 characters")
        return value


class ConstellationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    operator: str | None = None
    description: str | None = None
    website: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value):
        if value is None:
            raise ValueError("name cannot be null")

        value = value.strip()
        if not value:
            raise ValueError("name cannot be empty")
        if len(value) > 150:
            raise ValueError("name cannot exceed 150 characters")
        return value

    @model_validator(mode="after")
    def validate_non_empty_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class ConstellationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    operator: str | None
    description: str | None
    website: str | None
    category: ConstellationCategoryResponse


class ArchitectureVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: str
    valid_from: datetime | None
    valid_until: datetime | None
    notes: str | None


class ArchitectureVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    valid_from: AwareDatetime | None = None
    valid_until: AwareDatetime | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be empty")
        if len(value) > 150:
            raise ValueError("name cannot exceed 150 characters")
        return value

    @model_validator(mode="after")
    def validate_period(self):
        if (
            self.valid_until is not None
            and self.valid_from is None
        ):
            raise ValueError(
                "valid_until requires valid_from"
            )

        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until <= self.valid_from
        ):
            raise ValueError(
                "valid_until must be later than valid_from"
            )

        return self


class ArchitectureVersionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    valid_from: AwareDatetime | None = None
    valid_until: AwareDatetime | None = None
    notes: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value):
        if value is None:
            raise ValueError("name cannot be null")
        if not isinstance(value, str):
            raise ValueError("name must be a string")

        value = value.strip()
        if not value:
            raise ValueError("name cannot be empty")
        if len(value) > 150:
            raise ValueError("name cannot exceed 150 characters")
        return value

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        if (
            "valid_until" in self.model_fields_set
            and self.valid_until is not None
            and "valid_from" not in self.model_fields_set
        ):
            raise ValueError(
                "valid_until requires valid_from"
            )

        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until <= self.valid_from
        ):
            raise ValueError(
                "valid_until must be later than valid_from"
            )

        return self


ArchitectureVersionStatus = Literal[
    "draft",
    "announced",
    "planned",
    "operational",
    "superseded",
]


class ArchitectureVersionStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ArchitectureVersionStatus


class OrbitalShellResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    architecture_version_id: int
    name: str
    altitude_km: float | None
    inclination_deg: float | None
    eccentricity: float | None
    orbit_type: str | None
    plane_count: int | None
    satellites_per_plane: int | None
    planned_satellite_count: int | None
    raan_spacing_deg: float | None
    mean_anomaly_spacing_deg: float | None
    notes: str | None


class OrbitalPlaneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shell_id: int
    plane_number: int
    raan_deg: float | None
    inclination_deg: float | None
    argument_of_perigee_deg: float | None
    mean_anomaly_offset_deg: float | None
    planned_satellite_count: int | None
    notes: str | None
