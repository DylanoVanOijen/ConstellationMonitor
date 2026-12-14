from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SatelliteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    norad_catalog_id: int | None
    name: str
    international_designator: str | None
    object_type: str | None
    launch_date: datetime | None
    decay_date: datetime | None
