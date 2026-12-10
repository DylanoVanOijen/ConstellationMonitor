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
