from datetime import datetime

from pydantic import BaseModel, ConfigDict, PositiveInt

from app.schemas.satellite_generation import (
    SatelliteGenerationAdminSummary,
    SatelliteGenerationPublicSummary,
)


# Public and admin responses are separate, explicit contracts that never
# inherit from each other: extending an admin response cannot extend a
# public one. See app/schemas/constellation.py.


class SatellitePublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    norad_catalog_id: int | None
    name: str
    international_designator: str | None
    object_type: str | None
    launch_date: datetime | None
    decay_date: datetime | None
    generation_id: int | None
    generation: SatelliteGenerationPublicSummary | None


class SatelliteAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    norad_catalog_id: int | None
    name: str
    international_designator: str | None
    object_type: str | None
    launch_date: datetime | None
    decay_date: datetime | None
    generation_id: int | None
    generation: SatelliteGenerationAdminSummary | None


# Page envelopes for GET /api/satellites and GET /api/admin/satellites
# (phase 3.3E.9.7.1, see app/pagination.py). Separate classes as well:
# each wraps its own item contract. No total count.


class SatellitePublicPageResponse(BaseModel):
    items: list[SatellitePublicResponse]
    next_cursor: str | None


class SatelliteAdminPageResponse(BaseModel):
    items: list[SatelliteAdminResponse]
    next_cursor: str | None


class SatelliteUpdate(BaseModel):
    """Only the generation of a satellite can be changed.

    ``generation_id`` is required; ``null`` removes the generation. Any
    other field (name, NORAD ID, dates, ...) is rejected: catalog data
    is not edited manually through this endpoint.
    """

    model_config = ConfigDict(extra="forbid")

    generation_id: PositiveInt | None
