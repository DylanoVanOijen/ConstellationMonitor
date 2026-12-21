from pydantic import BaseModel, ConfigDict


# Public and admin responses are separate, explicit contracts that never
# inherit from each other: extending an admin response cannot extend a
# public one. See app/schemas/constellation.py.


class OrganizationPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    organization_type: str | None
    country_code: str | None
    website: str | None
    description: str | None


class OrganizationAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    organization_type: str | None
    country_code: str | None
    website: str | None
    description: str | None
