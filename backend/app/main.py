from datetime import datetime, timezone
from pathlib import Path
import re
import unicodedata
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)
from app.models.organization import Organization
from app.models.satellite import Satellite, SatelliteAssignment
from app.models.source import Source
from app.schemas.constellation import (
    ArchitectureVersionCreate,
    ArchitectureVersionResponse,
    ArchitectureVersionStatusUpdate,
    ArchitectureVersionUpdate,
    ConstellationCategoryResponse,
    ConstellationCreate,
    ConstellationResponse,
    ConstellationUpdate,
    OrbitalPlaneCreate,
    OrbitalPlaneResponse,
    OrbitalPlaneUpdate,
    OrbitalShellCreate,
    OrbitalShellResponse,
    OrbitalShellUpdate,
)
from app.schemas.organization import OrganizationResponse
from app.schemas.satellite import SatelliteResponse
from app.schemas.satellite_assignment import (
    SatelliteAssignmentCreate,
    SatelliteAssignmentResponse,
)
from app.schemas.source import SourceResponse
from app.services.satellite_assignment_service import (
    AssignmentConflictError,
    AssignmentNotFoundError,
    AssignmentValidationError,
    SatelliteAssignmentService,
)

app = FastAPI(
    title="Constellation Monitor API",
    description="API for satellite constellation monitoring",
    version="0.1.0"
)

ARCHITECTURE_VERSION_STATUS_TRANSITIONS = {
    "draft": {"announced", "planned"},
    "announced": {"planned", "superseded"},
    "planned": {"operational", "superseded"},
    "operational": {"superseded"},
    "superseded": set(),
}

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {
        "message": "Welcome to Constellation Monitor API",
        "status": "online"
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy"
    }


def _get_constellation_by_slug(
    db: Session,
    slug: str,
    *options,
) -> Constellation | None:
    statement = (
        select(Constellation)
        .where(Constellation.slug == slug)
        .options(*options)
    )

    return db.scalar(statement)


def _generate_constellation_slug(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(
        r"[^a-z0-9]+",
        "-",
        ascii_name.casefold(),
    ).strip("-")

    return slug


@app.get(
    "/api/constellation-categories",
    response_model=list[ConstellationCategoryResponse],
)
def get_constellation_categories(
    db: Session = Depends(get_db),
):
    statement = (
        select(ConstellationCategory)
        .order_by(
            ConstellationCategory.name,
            ConstellationCategory.id,
        )
    )

    return db.scalars(statement).all()


@app.get(
    "/api/constellations",
    response_model=list[ConstellationResponse]
)
def get_constellations(db: Session = Depends(get_db)):
    statement = (
        select(Constellation)
        .options(selectinload(Constellation.category))
        .order_by(Constellation.id)
    )

    return db.scalars(statement).all()


@app.get(
    "/api/constellations/{slug}",
    response_model=ConstellationResponse
)
def get_constellation(slug: str, db: Session = Depends(get_db)):
    constellation = _get_constellation_by_slug(
        db,
        slug,
        selectinload(Constellation.category),
    )

    if constellation is None:
        raise HTTPException(
            status_code=404,
            detail="Constellation not found",
        )

    return constellation


@app.post(
    "/api/constellations",
    response_model=ConstellationResponse,
    status_code=201,
)
def create_constellation(
    data: ConstellationCreate,
    db: Session = Depends(get_db),
):
    slug = _generate_constellation_slug(data.name)
    if not slug:
        raise HTTPException(
            status_code=422,
            detail="Generated constellation slug is invalid",
        )

    try:
        with db.begin():
            category = db.get(
                ConstellationCategory,
                data.category_id,
            )
            if category is None:
                raise HTTPException(
                    status_code=404,
                    detail="Constellation category not found",
                )

            existing_slug = db.scalar(
                select(Constellation.id).where(
                    Constellation.slug == slug
                )
            )
            if existing_slug is not None:
                raise HTTPException(
                    status_code=409,
                    detail="Constellation slug already exists",
                )

            constellation = Constellation(
                name=data.name,
                slug=slug,
                operator=data.operator,
                description=data.description,
                website=data.website,
                category=category,
            )
            db.add(constellation)
            db.flush()
            response = ConstellationResponse.model_validate(
                constellation
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Constellation conflicts with database constraints",
        ) from exc

    return response


@app.patch(
    "/api/constellations/{slug}",
    response_model=ConstellationResponse,
)
def update_constellation(
    slug: str,
    data: ConstellationUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = _get_constellation_by_slug(
                db,
                slug,
                selectinload(Constellation.category),
            )
            if constellation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Constellation not found",
                )

            for field, value in data.model_dump(
                exclude_unset=True
            ).items():
                setattr(constellation, field, value)

            db.flush()
            response = ConstellationResponse.model_validate(
                constellation
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Constellation conflicts with database constraints",
        ) from exc

    return response


@app.get(
    "/api/constellations/{slug}/architecture-versions",
    response_model=list[ArchitectureVersionResponse]
)
def get_architecture_versions(
    slug: str,
    db: Session = Depends(get_db),
):
    constellation = _get_constellation_by_slug(
        db,
        slug,
        selectinload(Constellation.architecture_versions),
    )

    if constellation is None:
        raise HTTPException(
            status_code=404,
            detail="Constellation not found",
        )

    return sorted(
        constellation.architecture_versions,
        key=lambda version: (
            version.valid_from is None,
            version.valid_from,
            version.id,
        ),
    )


@app.post(
    "/api/constellations/{slug}/architecture-versions",
    response_model=ArchitectureVersionResponse,
    status_code=201,
)
def create_architecture_version(
    slug: str,
    data: ArchitectureVersionCreate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = _get_constellation_by_slug(db, slug)
            if constellation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Constellation not found",
                )

            architecture_version = ArchitectureVersion(
                constellation=constellation,
                name=data.name,
                status="draft",
                valid_from=data.valid_from,
                valid_until=data.valid_until,
                notes=data.notes,
            )
            db.add(architecture_version)
            db.flush()
            response = ArchitectureVersionResponse.model_validate(
                architecture_version
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "Architecture version conflicts with "
                "database constraints"
            ),
        ) from exc

    return response


@app.get(
    "/api/constellations/{slug}/architecture-versions/{version_id}",
    response_model=ArchitectureVersionResponse,
)
def get_architecture_version(
    slug: str,
    version_id: int,
    db: Session = Depends(get_db),
):
    constellation = _get_constellation_by_slug(db, slug)
    if constellation is None:
        raise HTTPException(
            status_code=404,
            detail="Constellation not found",
        )

    statement = (
        select(ArchitectureVersion)
        .where(
            ArchitectureVersion.id == version_id,
            ArchitectureVersion.constellation_id
            == constellation.id,
        )
    )
    architecture_version = db.scalar(statement)

    if architecture_version is None:
        raise HTTPException(
            status_code=404,
            detail="Architecture version not found",
        )

    return architecture_version


@app.patch(
    "/api/constellations/{slug}/architecture-versions/{version_id}",
    response_model=ArchitectureVersionResponse,
)
def update_architecture_version(
    slug: str,
    version_id: int,
    data: ArchitectureVersionUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = _get_constellation_by_slug(db, slug)
            if constellation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Constellation not found",
                )

            statement = (
                select(ArchitectureVersion)
                .where(
                    ArchitectureVersion.id == version_id,
                    ArchitectureVersion.constellation_id
                    == constellation.id,
                )
            )
            architecture_version = db.scalar(statement)

            if architecture_version is None:
                raise HTTPException(
                    status_code=404,
                    detail="Architecture version not found",
                )

            if architecture_version.status != "draft":
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Only draft architecture versions can "
                        "be updated"
                    ),
                )

            updates = data.model_dump(exclude_unset=True)
            for field, value in updates.items():
                setattr(architecture_version, field, value)

            valid_from = architecture_version.valid_from
            valid_until = architecture_version.valid_until
            if valid_until is not None and valid_from is None:
                raise HTTPException(
                    status_code=422,
                    detail="valid_until requires valid_from",
                )
            if (
                valid_from is not None
                and valid_until is not None
                and valid_until <= valid_from
            ):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "valid_until must be later than valid_from"
                    ),
                )

            db.flush()
            response = ArchitectureVersionResponse.model_validate(
                architecture_version
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "Architecture version conflicts with "
                "database constraints"
            ),
        ) from exc

    return response


@app.patch(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/status",
    response_model=ArchitectureVersionResponse,
)
def update_architecture_version_status(
    slug: str,
    version_id: int,
    data: ArchitectureVersionStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = _get_constellation_by_slug(db, slug)
            if constellation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Constellation not found",
                )

            statement = (
                select(ArchitectureVersion)
                .where(
                    ArchitectureVersion.id == version_id,
                    ArchitectureVersion.constellation_id
                    == constellation.id,
                )
                .with_for_update()
            )
            architecture_version = db.scalar(statement)

            if architecture_version is None:
                raise HTTPException(
                    status_code=404,
                    detail="Architecture version not found",
                )

            allowed_statuses = (
                ARCHITECTURE_VERSION_STATUS_TRANSITIONS.get(
                    architecture_version.status,
                    set(),
                )
            )
            if data.status not in allowed_statuses:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Invalid architecture version status "
                        "transition"
                    ),
                )

            architecture_version.status = data.status
            db.flush()
            response = ArchitectureVersionResponse.model_validate(
                architecture_version
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "Architecture version conflicts with "
                "database constraints"
            ),
        ) from exc

    return response


@app.get(
    "/api/constellations/{slug}/architecture-versions/{version_id}/shells",
    response_model=list[OrbitalShellResponse]
)
def get_orbital_shells(
    slug: str,
    version_id: int,
    db: Session = Depends(get_db),
):
    statement = (
        select(ArchitectureVersion)
        .join(
            Constellation,
            ArchitectureVersion.constellation_id == Constellation.id,
        )
        .where(
            Constellation.slug == slug,
            ArchitectureVersion.id == version_id,
        )
        .options(selectinload(ArchitectureVersion.shells))
    )

    architecture_version = db.scalar(statement)

    if architecture_version is None:
        raise HTTPException(
            status_code=404,
            detail="Architecture version not found",
        )

    return sorted(
        architecture_version.shells,
        key=lambda shell: (shell.name, shell.id),
    )


def _get_draft_architecture_version_for_mutation(
    db: Session,
    slug: str,
    version_id: int,
) -> ArchitectureVersion:
    constellation = _get_constellation_by_slug(db, slug)
    if constellation is None:
        raise HTTPException(
            status_code=404,
            detail="Constellation not found",
        )

    statement = (
        select(ArchitectureVersion)
        .where(
            ArchitectureVersion.id == version_id,
            ArchitectureVersion.constellation_id
            == constellation.id,
        )
        .with_for_update()
    )
    architecture_version = db.scalar(statement)

    if architecture_version is None:
        raise HTTPException(
            status_code=404,
            detail="Architecture version not found",
        )

    if architecture_version.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Only draft architecture versions can be updated",
        )

    return architecture_version


def _shell_name_exists(
    db: Session,
    architecture_version_id: int,
    name: str,
    *,
    excluding_shell_id: int | None = None,
) -> bool:
    statement = (
        select(OrbitalShell.id)
        .where(
            OrbitalShell.architecture_version_id
            == architecture_version_id,
            OrbitalShell.name == name,
        )
    )
    if excluding_shell_id is not None:
        statement = statement.where(
            OrbitalShell.id != excluding_shell_id
        )

    return db.scalar(statement) is not None


def _get_shell_for_plane_mutation(
    db: Session,
    architecture_version_id: int,
    shell_id: int,
) -> OrbitalShell:
    statement = (
        select(OrbitalShell)
        .where(
            OrbitalShell.id == shell_id,
            OrbitalShell.architecture_version_id
            == architecture_version_id,
        )
        .with_for_update()
    )
    shell = db.scalar(statement)

    if shell is None:
        raise HTTPException(
            status_code=404,
            detail="Orbital shell not found",
        )

    return shell


def _plane_number_exists(
    db: Session,
    shell_id: int,
    plane_number: int,
    *,
    excluding_plane_id: int | None = None,
) -> bool:
    statement = (
        select(OrbitalPlane.id)
        .where(
            OrbitalPlane.shell_id == shell_id,
            OrbitalPlane.plane_number == plane_number,
        )
    )
    if excluding_plane_id is not None:
        statement = statement.where(
            OrbitalPlane.id != excluding_plane_id
        )

    return db.scalar(statement) is not None


@app.post(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells",
    response_model=OrbitalShellResponse,
    status_code=201,
)
def create_orbital_shell(
    slug: str,
    version_id: int,
    data: OrbitalShellCreate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            architecture_version = (
                _get_draft_architecture_version_for_mutation(
                    db,
                    slug,
                    version_id,
                )
            )

            if _shell_name_exists(
                db,
                architecture_version.id,
                data.name,
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Orbital shell name already exists in this "
                        "architecture version"
                    ),
                )

            shell = OrbitalShell(
                architecture_version=architecture_version,
                **data.model_dump(),
            )
            db.add(shell)
            db.flush()
            response = OrbitalShellResponse.model_validate(shell)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital shell conflicts with database constraints",
        ) from exc

    return response


@app.patch(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}",
    response_model=OrbitalShellResponse,
)
def update_orbital_shell(
    slug: str,
    version_id: int,
    shell_id: int,
    data: OrbitalShellUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            architecture_version = (
                _get_draft_architecture_version_for_mutation(
                    db,
                    slug,
                    version_id,
                )
            )

            statement = (
                select(OrbitalShell)
                .where(
                    OrbitalShell.id == shell_id,
                    OrbitalShell.architecture_version_id
                    == architecture_version.id,
                )
            )
            shell = db.scalar(statement)

            if shell is None:
                raise HTTPException(
                    status_code=404,
                    detail="Orbital shell not found",
                )

            updates = data.model_dump(exclude_unset=True)
            if (
                "name" in updates
                and _shell_name_exists(
                    db,
                    architecture_version.id,
                    updates["name"],
                    excluding_shell_id=shell.id,
                )
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Orbital shell name already exists in this "
                        "architecture version"
                    ),
                )

            for field, value in updates.items():
                setattr(shell, field, value)

            db.flush()
            response = OrbitalShellResponse.model_validate(shell)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital shell conflicts with database constraints",
        ) from exc

    return response


@app.get(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}/planes",
    response_model=list[OrbitalPlaneResponse]
)
def get_orbital_planes(
    slug: str,
    version_id: int,
    shell_id: int,
    db: Session = Depends(get_db),
):
    statement = (
        select(OrbitalShell)
        .join(
            ArchitectureVersion,
            OrbitalShell.architecture_version_id == ArchitectureVersion.id,
        )
        .join(
            Constellation,
            ArchitectureVersion.constellation_id == Constellation.id,
        )
        .where(
            Constellation.slug == slug,
            ArchitectureVersion.id == version_id,
            OrbitalShell.id == shell_id,
        )
        .options(selectinload(OrbitalShell.planes))
    )

    shell = db.scalar(statement)

    if shell is None:
        raise HTTPException(
            status_code=404,
            detail="Orbital shell not found",
        )

    return sorted(
        shell.planes,
        key=lambda plane: (plane.plane_number, plane.id),
    )


@app.post(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}/planes",
    response_model=OrbitalPlaneResponse,
    status_code=201,
)
def create_orbital_plane(
    slug: str,
    version_id: int,
    shell_id: int,
    data: OrbitalPlaneCreate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            architecture_version = (
                _get_draft_architecture_version_for_mutation(
                    db,
                    slug,
                    version_id,
                )
            )
            shell = _get_shell_for_plane_mutation(
                db,
                architecture_version.id,
                shell_id,
            )

            if _plane_number_exists(
                db,
                shell.id,
                data.plane_number,
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Orbital plane number already exists in this "
                        "shell"
                    ),
                )

            plane = OrbitalPlane(
                shell=shell,
                **data.model_dump(),
            )
            db.add(plane)
            db.flush()
            response = OrbitalPlaneResponse.model_validate(plane)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital plane conflicts with database constraints",
        ) from exc

    return response


@app.patch(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}/planes/{plane_id}",
    response_model=OrbitalPlaneResponse,
)
def update_orbital_plane(
    slug: str,
    version_id: int,
    shell_id: int,
    plane_id: int,
    data: OrbitalPlaneUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            architecture_version = (
                _get_draft_architecture_version_for_mutation(
                    db,
                    slug,
                    version_id,
                )
            )
            shell = _get_shell_for_plane_mutation(
                db,
                architecture_version.id,
                shell_id,
            )

            statement = (
                select(OrbitalPlane)
                .where(
                    OrbitalPlane.id == plane_id,
                    OrbitalPlane.shell_id == shell.id,
                )
                .with_for_update()
            )
            plane = db.scalar(statement)

            if plane is None:
                raise HTTPException(
                    status_code=404,
                    detail="Orbital plane not found",
                )

            updates = data.model_dump(exclude_unset=True)
            if (
                "plane_number" in updates
                and _plane_number_exists(
                    db,
                    shell.id,
                    updates["plane_number"],
                    excluding_plane_id=plane.id,
                )
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Orbital plane number already exists in this "
                        "shell"
                    ),
                )

            for field, value in updates.items():
                setattr(plane, field, value)

            db.flush()
            response = OrbitalPlaneResponse.model_validate(plane)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital plane conflicts with database constraints",
        ) from exc

    return response


@app.get(
    "/api/satellites",
    response_model=list[SatelliteResponse]
)
def get_satellites(db: Session = Depends(get_db)):
    statement = select(Satellite).order_by(Satellite.id)

    return db.scalars(statement).all()


@app.get(
    "/api/satellites/{satellite_id}",
    response_model=SatelliteResponse
)
def get_satellite(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    satellite = db.get(Satellite, satellite_id)

    if satellite is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite not found",
        )

    return satellite


@app.post(
    "/api/satellites/{satellite_id}/assignments",
    response_model=SatelliteAssignmentResponse,
    status_code=201,
)
def register_satellite_assignment(
    satellite_id: int,
    data: SatelliteAssignmentCreate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            assignment = SatelliteAssignmentService(
                db
            ).register_assignment(satellite_id, data)
            response = SatelliteAssignmentResponse.model_validate(
                assignment
            )
    except AssignmentNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except AssignmentValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except AssignmentConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return response


@app.get(
    "/api/satellites/{satellite_id}/assignments",
    response_model=list[SatelliteAssignmentResponse],
)
def get_satellite_assignments(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    if db.get(Satellite, satellite_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite not found",
        )

    statement = (
        select(SatelliteAssignment)
        .where(
            SatelliteAssignment.satellite_id == satellite_id
        )
        .order_by(
            SatelliteAssignment.valid_from,
            SatelliteAssignment.id,
        )
    )

    return db.scalars(statement).all()


@app.get(
    "/api/satellites/{satellite_id}/assignments/current",
    response_model=SatelliteAssignmentResponse,
)
def get_current_satellite_assignment(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    if db.get(Satellite, satellite_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite not found",
        )

    at = datetime.now(timezone.utc)
    statement = (
        select(SatelliteAssignment)
        .where(
            SatelliteAssignment.satellite_id == satellite_id,
            SatelliteAssignment.valid_from <= at,
            or_(
                SatelliteAssignment.valid_until.is_(None),
                at < SatelliteAssignment.valid_until,
            ),
        )
        .limit(1)
    )
    assignment = db.scalar(statement)

    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Current assignment not found",
        )

    return assignment


@app.get(
    "/api/organizations",
    response_model=list[OrganizationResponse]
)
def get_organizations(db: Session = Depends(get_db)):
    statement = select(Organization).order_by(Organization.id)

    return db.scalars(statement).all()


@app.get(
    "/api/organizations/{organization_id}",
    response_model=OrganizationResponse
)
def get_organization(
    organization_id: int,
    db: Session = Depends(get_db),
):
    organization = db.get(Organization, organization_id)

    if organization is None:
        raise HTTPException(
            status_code=404,
            detail="Organization not found",
        )

    return organization


@app.get(
    "/api/sources",
    response_model=list[SourceResponse]
)
def get_sources(db: Session = Depends(get_db)):
    statement = select(Source).order_by(Source.id)

    return db.scalars(statement).all()


@app.get(
    "/api/sources/{source_id}",
    response_model=SourceResponse
)
def get_source(
    source_id: int,
    db: Session = Depends(get_db),
):
    source = db.get(Source, source_id)

    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Source not found",
        )

    return source
    
    
