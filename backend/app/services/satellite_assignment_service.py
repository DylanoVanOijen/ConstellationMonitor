from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.constellation import OrbitalPlane, OrbitalShell
from app.models.satellite import Satellite, SatelliteAssignment
from app.models.source import Source
from app.schemas.satellite_assignment import SatelliteAssignmentCreate


class AssignmentValidationError(ValueError):
    pass


class AssignmentNotFoundError(LookupError):
    pass


class AssignmentConflictError(RuntimeError):
    pass


class SatelliteAssignmentService:
    def __init__(self, db: Session):
        self.db = db

    def register_assignment(
        self,
        satellite_id: int,
        data: SatelliteAssignmentCreate,
        now: datetime | None = None,
    ) -> SatelliteAssignment:
        current_time = self._resolve_current_time(now)
        self._validate_input(data, current_time)

        try:
            if self.db.in_transaction():
                self._validate_caller_state()

            transaction = (
                self.db.begin_nested()
                if self.db.in_transaction()
                else self.db.begin()
            )
            with transaction:
                self._validate_targets(satellite_id, data)

                assignments = list(
                    self.db.scalars(
                        select(SatelliteAssignment)
                        .where(
                            SatelliteAssignment.satellite_id
                            == satellite_id
                        )
                        .order_by(
                            SatelliteAssignment.valid_from,
                            SatelliteAssignment.id,
                        )
                        .with_for_update()
                    )
                )

                assignment_to_close = (
                    self._find_assignment_to_close(
                        assignments,
                        data.valid_from,
                        current_time,
                    )
                )

                for assignment in assignments:
                    if assignment is assignment_to_close:
                        continue

                    if self._intervals_overlap(
                        assignment.valid_from,
                        assignment.valid_until,
                        data.valid_from,
                        data.valid_until,
                    ):
                        raise AssignmentConflictError(
                            "The new assignment overlaps an existing "
                            "assignment"
                        )

                if assignment_to_close is not None:
                    assignment_to_close.valid_until = data.valid_from

                assignment = SatelliteAssignment(
                    satellite_id=satellite_id,
                    shell_id=data.shell_id,
                    plane_id=data.plane_id,
                    status=data.status,
                    valid_from=data.valid_from,
                    valid_until=data.valid_until,
                    notes=data.notes,
                    certainty=data.certainty,
                    source_id=data.source_id,
                    assignment_method=data.assignment_method,
                )
                self.db.add(assignment)
                self.db.flush()
                self.db.refresh(assignment)

                return assignment
        except IntegrityError as exc:
            raise AssignmentConflictError(
                "The assignment conflicts with database constraints"
            ) from exc

    def _validate_caller_state(self) -> None:
        if self.db.new or self.db.dirty or self.db.deleted:
            raise AssignmentValidationError(
                "Caller session has pending changes; flush or rollback "
                "them before registering an assignment"
            )

    def _validate_targets(
        self,
        satellite_id: int,
        data: SatelliteAssignmentCreate,
    ) -> None:
        if self.db.get(Satellite, satellite_id) is None:
            raise AssignmentNotFoundError(
                f"Satellite {satellite_id} not found"
            )

        shell = self.db.get(OrbitalShell, data.shell_id)
        if shell is None:
            raise AssignmentNotFoundError(
                f"Orbital shell {data.shell_id} not found"
            )

        if data.plane_id is not None:
            plane = self.db.get(OrbitalPlane, data.plane_id)
            if plane is None:
                raise AssignmentNotFoundError(
                    f"Orbital plane {data.plane_id} not found"
                )

            if plane.shell_id != data.shell_id:
                raise AssignmentValidationError(
                    "The plane does not belong to the selected shell"
                )

        if (
            data.source_id is not None
            and self.db.get(Source, data.source_id) is None
        ):
            raise AssignmentNotFoundError(
                f"Source {data.source_id} not found"
            )

    def _validate_input(
        self,
        data: SatelliteAssignmentCreate,
        current_time: datetime,
    ) -> None:
        if data.certainty not in {
            "confirmed",
            "inferred",
            "unknown",
        }:
            raise AssignmentValidationError(
                "Invalid assignment certainty"
            )

        if data.assignment_method not in {
            "manual",
            "external_import",
            "automated_inference",
        }:
            raise AssignmentValidationError(
                "Invalid assignment method"
            )

        if (
            data.assignment_method == "external_import"
            and data.source_id is None
        ):
            raise AssignmentValidationError(
                "external_import assignments require source_id"
            )

        if (
            data.valid_until is not None
            and data.valid_until <= data.valid_from
        ):
            raise AssignmentValidationError(
                "valid_until must be later than valid_from"
            )

        if data.valid_from < current_time:
            raise AssignmentValidationError(
                "valid_from cannot be in the past"
            )

    @staticmethod
    def _resolve_current_time(now: datetime | None) -> datetime:
        current_time = now or datetime.now(timezone.utc)

        if current_time.tzinfo is None:
            raise AssignmentValidationError(
                "current time must be timezone-aware"
            )

        return current_time.astimezone(timezone.utc)

    def _find_assignment_to_close(
        self,
        assignments: list[SatelliteAssignment],
        valid_from: datetime,
        current_time: datetime,
    ) -> SatelliteAssignment | None:
        for assignment in assignments:
            if (
                assignment.valid_until is None
                and assignment.valid_from <= current_time
                and assignment.valid_from < valid_from
            ):
                return assignment

        return None

    @staticmethod
    def _intervals_overlap(
        first_from: datetime,
        first_until: datetime | None,
        second_from: datetime,
        second_until: datetime | None,
    ) -> bool:
        if first_until is not None and second_from >= first_until:
            return False

        if second_until is not None and first_from >= second_until:
            return False

        return True
