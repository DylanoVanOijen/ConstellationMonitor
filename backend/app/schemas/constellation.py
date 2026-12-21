from datetime import datetime
from math import isfinite
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    field_validator,
    model_validator,
)


def _replace_non_finite_float(value):
    if isinstance(value, float) and not isfinite(value):
        return "not finite"
    return value


FiniteFloat = Annotated[
    float,
    BeforeValidator(_replace_non_finite_float),
]


# --- Response contracts -------------------------------------------------------
#
# Public and admin responses are separate, explicit contracts. They never
# inherit from each other (or from a shared base with fields), so adding a
# field to an admin response can never extend a public response.
#
# Internal admin notes (``notes`` of architecture versions, orbital shells,
# orbital planes and satellite assignments) are admin-only since phase
# 3.3E.9.3: they appear in the admin contracts only. Public descriptions
# stay public. tests/test_public_visibility_contract.py pins every public
# field and tests/test_response_contracts.py every admin field.


class ConstellationCategoryPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class ConstellationCategoryAdminResponse(BaseModel):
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


class ConstellationPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    operator: str | None
    description: str | None
    website: str | None
    category: ConstellationCategoryPublicResponse


class ConstellationAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    operator: str | None
    description: str | None
    website: str | None
    category: ConstellationCategoryAdminResponse


class ArchitectureVersionPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: str
    valid_from: datetime | None
    valid_until: datetime | None


class ArchitectureVersionAdminResponse(BaseModel):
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


class OrbitalShellPublicResponse(BaseModel):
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


class OrbitalShellAdminResponse(BaseModel):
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


class OrbitalShellCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    name: str
    altitude_km: FiniteFloat | None = Field(default=None, gt=0)
    inclination_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        le=180,
    )
    eccentricity: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=1,
    )
    orbit_type: str | None = Field(default=None, max_length=50)
    plane_count: PositiveInt | None = None
    satellites_per_plane: NonNegativeInt | None = None
    planned_satellite_count: NonNegativeInt | None = None
    raan_spacing_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    mean_anomaly_spacing_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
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


class OrbitalShellUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    name: str | None = None
    altitude_km: FiniteFloat | None = Field(default=None, gt=0)
    inclination_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        le=180,
    )
    eccentricity: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=1,
    )
    orbit_type: str | None = Field(default=None, max_length=50)
    plane_count: PositiveInt | None = None
    satellites_per_plane: NonNegativeInt | None = None
    planned_satellite_count: NonNegativeInt | None = None
    raan_spacing_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    mean_anomaly_spacing_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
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
    def validate_non_empty_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class OrbitalPlanePublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shell_id: int
    plane_number: int
    raan_deg: float | None
    inclination_deg: float | None
    argument_of_perigee_deg: float | None
    mean_anomaly_offset_deg: float | None
    planned_satellite_count: int | None


class OrbitalPlaneAdminResponse(BaseModel):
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


class OrbitalPlaneCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    plane_number: PositiveInt
    raan_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    inclination_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        le=180,
    )
    argument_of_perigee_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    mean_anomaly_offset_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    planned_satellite_count: NonNegativeInt | None = None
    notes: str | None = None


class OrbitalPlaneUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    plane_number: PositiveInt | None = None
    raan_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    inclination_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        le=180,
    )
    argument_of_perigee_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    mean_anomaly_offset_deg: FiniteFloat | None = Field(
        default=None,
        ge=0,
        lt=360,
    )
    planned_satellite_count: NonNegativeInt | None = None
    notes: str | None = None

    @field_validator("plane_number", mode="before")
    @classmethod
    def validate_plane_number(cls, value):
        if value is None:
            raise ValueError("plane_number cannot be null")
        return value

    @model_validator(mode="after")
    def validate_non_empty_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self
