from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Public and admin responses are separate, explicit contracts that never
# inherit from each other: extending an admin response cannot extend a
# public one. See app/schemas/constellation.py.


class SourcePublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source_type: str
    url: str | None
    description: str | None
    created_at: datetime


class SourceAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source_type: str
    url: str | None
    description: str | None
    created_at: datetime
