from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ConstellationCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class ConstellationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    operator: str | None
    description: str | None
    category: ConstellationCategoryResponse


class ArchitectureVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: str
    valid_from: datetime | None
    valid_until: datetime | None
    notes: str | None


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
