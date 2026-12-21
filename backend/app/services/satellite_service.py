from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.satellite import Satellite
from app.schemas.satellite import SatelliteUpdate
from app.services.errors import (
    ServiceConflictError,
    ServiceNotFoundError,
)
from app.services.satellite_generation_service import (
    SatelliteGenerationService,
)


class SatelliteService:
    """Changes the generation of an existing satellite. Transactions are
    owned by the caller; this service only flushes.

    Satellites are not created or otherwise edited here. Constellation
    membership and orbital placement stay in
    SatelliteConstellationMembership and SatelliteAssignment.
    """

    def __init__(self, db: Session):
        self.db = db
        self.generations = SatelliteGenerationService(db)

    def update_satellite(
        self,
        satellite_id: int,
        data: SatelliteUpdate,
    ) -> Satellite:
        satellite = self.db.scalar(
            select(Satellite)
            .where(Satellite.id == satellite_id)
            .with_for_update()
        )
        if satellite is None:
            raise ServiceNotFoundError("Satellite not found")

        if data.generation_id is not None:
            self.generations.resolve_for_satellite(
                data.generation_id,
                satellite.id,
            )

        satellite.generation_id = data.generation_id
        try:
            self.db.flush()
        except IntegrityError as exc:
            raise ServiceConflictError(
                "Satellite conflicts with database constraints"
            ) from exc
        self.db.refresh(satellite)

        return satellite
