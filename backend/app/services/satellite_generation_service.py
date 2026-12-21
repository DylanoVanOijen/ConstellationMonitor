from sqlalchemy import func, select, union
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    OrbitalShell,
)
from app.models.satellite import (
    Satellite,
    SatelliteAssignment,
    SatelliteConstellationMembership,
)
from app.models.satellite_generation import SatelliteGeneration
from app.models.source import Source
from app.schemas.satellite_generation import (
    SatelliteGenerationCreate,
    SatelliteGenerationRead,
    SatelliteGenerationUpdate,
    validate_generation_period,
)
from app.services.errors import (
    ServiceConflictError,
    ServiceNotFoundError,
    ServiceValidationError,
)


DUPLICATE_NAME_MESSAGE = (
    "A satellite generation with this name already exists in this "
    "constellation"
)


def satellite_constellation_ids(
    db: Session,
    satellite_id: int,
) -> set[int]:
    """Constellations a satellite is or was linked to.

    Satellites have no constellation_id column: membership is derived
    from SatelliteConstellationMembership and from SatelliteAssignment
    (assignment -> shell -> architecture version -> constellation).
    Current and historical links are both included.
    """
    membership_constellations = select(
        SatelliteConstellationMembership.constellation_id
    ).where(
        SatelliteConstellationMembership.satellite_id == satellite_id
    )
    assignment_constellations = (
        select(ArchitectureVersion.constellation_id)
        .join(
            OrbitalShell,
            OrbitalShell.architecture_version_id
            == ArchitectureVersion.id,
        )
        .join(
            SatelliteAssignment,
            SatelliteAssignment.shell_id == OrbitalShell.id,
        )
        .where(SatelliteAssignment.satellite_id == satellite_id)
    )

    return set(
        db.scalars(
            union(membership_constellations, assignment_constellations)
        )
    )


class SatelliteGenerationService:
    """Satellite generation CRUD.

    Transactions are owned by the caller; this service only flushes.
    """

    def __init__(self, db: Session):
        self.db = db

    # --- Queries ------------------------------------------------------------

    def _with_counts(self):
        satellite_count = (
            select(func.count(Satellite.id))
            .where(Satellite.generation_id == SatelliteGeneration.id)
            .correlate(SatelliteGeneration)
            .scalar_subquery()
        )
        return select(SatelliteGeneration, satellite_count)

    @staticmethod
    def _to_read(
        generation: SatelliteGeneration,
        satellite_count: int,
    ) -> SatelliteGenerationRead:
        return SatelliteGenerationRead.model_validate(
            generation
        ).model_copy(update={"satellite_count": satellite_count})

    def list_generations(
        self,
        constellation_id: int | None = None,
    ) -> list[SatelliteGenerationRead]:
        statement = self._with_counts().order_by(
            SatelliteGeneration.constellation_id,
            SatelliteGeneration.valid_from.is_(None),
            SatelliteGeneration.valid_from,
            SatelliteGeneration.name,
            SatelliteGeneration.id,
        )

        if constellation_id is not None:
            if self.db.get(Constellation, constellation_id) is None:
                raise ServiceNotFoundError("Constellation not found")
            statement = statement.where(
                SatelliteGeneration.constellation_id == constellation_id
            )

        return [
            self._to_read(generation, count)
            for generation, count in self.db.execute(statement)
        ]

    def get_generation(self, generation_id: int) -> SatelliteGenerationRead:
        row = self.db.execute(
            self._with_counts().where(
                SatelliteGeneration.id == generation_id
            )
        ).first()

        if row is None:
            raise ServiceNotFoundError("Satellite generation not found")

        return self._to_read(row[0], row[1])

    # --- Mutations ----------------------------------------------------------

    def _assert_source_exists(self, source_id: int | None) -> None:
        if source_id is not None and self.db.get(Source, source_id) is None:
            raise ServiceNotFoundError("Source not found")

    def _assert_name_available(
        self,
        constellation_id: int,
        name: str,
        *,
        excluding_id: int | None = None,
    ) -> None:
        statement = select(SatelliteGeneration.id).where(
            SatelliteGeneration.constellation_id == constellation_id,
            SatelliteGeneration.name == name,
        )
        if excluding_id is not None:
            statement = statement.where(
                SatelliteGeneration.id != excluding_id
            )

        if self.db.scalar(statement) is not None:
            raise ServiceConflictError(DUPLICATE_NAME_MESSAGE)

    def _flush(self) -> None:
        try:
            self.db.flush()
        except IntegrityError as exc:
            raise ServiceConflictError(
                "Satellite generation conflicts with database constraints"
            ) from exc

    def create_generation(
        self,
        data: SatelliteGenerationCreate,
    ) -> SatelliteGenerationRead:
        if self.db.get(Constellation, data.constellation_id) is None:
            raise ServiceNotFoundError("Constellation not found")
        self._assert_source_exists(data.source_id)
        self._assert_name_available(data.constellation_id, data.name)

        generation = SatelliteGeneration(**data.model_dump())
        self.db.add(generation)
        self._flush()

        return self._to_read(generation, 0)

    def update_generation(
        self,
        generation_id: int,
        data: SatelliteGenerationUpdate,
    ) -> SatelliteGenerationRead:
        generation = self.db.scalar(
            select(SatelliteGeneration)
            .where(SatelliteGeneration.id == generation_id)
            .with_for_update()
        )
        if generation is None:
            raise ServiceNotFoundError("Satellite generation not found")

        updates = data.model_dump(exclude_unset=True)

        if "source_id" in updates:
            self._assert_source_exists(updates["source_id"])
        if "name" in updates:
            self._assert_name_available(
                generation.constellation_id,
                updates["name"],
                excluding_id=generation.id,
            )

        try:
            validate_generation_period(
                updates.get("valid_from", generation.valid_from),
                updates.get("valid_until", generation.valid_until),
            )
        except ValueError as exc:
            raise ServiceValidationError(str(exc)) from exc

        for field, value in updates.items():
            setattr(generation, field, value)
        self._flush()

        return self.get_generation(generation.id)

    # --- Satellite consistency ----------------------------------------------

    def resolve_for_satellite(
        self,
        generation_id: int,
        satellite_id: int,
    ) -> SatelliteGeneration:
        """Return the generation if the satellite may reference it.

        Rule: when the satellite is linked to one or more constellations
        (membership or assignment, current or historical), the
        generation must belong to one of them. When the satellite has no
        such link, its constellation cannot be determined and only
        existence is checked.
        """
        generation = self.db.get(SatelliteGeneration, generation_id)
        if generation is None:
            raise ServiceNotFoundError("Satellite generation not found")

        linked = satellite_constellation_ids(self.db, satellite_id)
        if linked and generation.constellation_id not in linked:
            raise ServiceValidationError(
                "Satellite generation belongs to a constellation the "
                "satellite is not linked to"
            )

        return generation
