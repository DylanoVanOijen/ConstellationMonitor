from datetime import datetime
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    model_validator,
)


AssignmentCertainty = Literal["confirmed", "inferred", "unknown"]
AssignmentMethod = Literal[
    "manual",
    "external_import",
    "automated_inference",
]


class SatelliteAssignmentCreate(BaseModel):
    shell_id: int
    plane_id: int | None = None
    status: str
    valid_from: AwareDatetime
    valid_until: AwareDatetime | None = None
    certainty: AssignmentCertainty
    source_id: int | None = None
    assignment_method: AssignmentMethod
    notes: str | None = None

    @model_validator(mode="after")
    def validate_period_and_source(self):
        if (
            self.valid_until is not None
            and self.valid_until <= self.valid_from
        ):
            raise ValueError(
                "valid_until must be later than valid_from"
            )

        if (
            self.assignment_method == "external_import"
            and self.source_id is None
        ):
            raise ValueError(
                "external_import assignments require source_id"
            )

        return self


# Public and admin responses are separate, explicit contracts that never
# inherit from each other: extending an admin response cannot extend a
# public one. See app/schemas/constellation.py. ``notes`` is an internal
# admin note and therefore only part of the admin contract.


class SatelliteAssignmentPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    satellite_id: int
    shell_id: int
    plane_id: int | None
    status: str
    valid_from: datetime
    valid_until: datetime | None
    certainty: AssignmentCertainty
    source_id: int | None
    assignment_method: AssignmentMethod | None
    created_at: datetime | None


class SatelliteAssignmentAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    satellite_id: int
    shell_id: int
    plane_id: int | None
    status: str
    valid_from: datetime
    valid_until: datetime | None
    notes: str | None
    certainty: AssignmentCertainty
    source_id: int | None
    assignment_method: AssignmentMethod | None
    created_at: datetime | None
