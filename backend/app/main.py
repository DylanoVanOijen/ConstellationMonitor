from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    OrbitalShell,
)
from app.models.organization import Organization
from app.models.satellite import Satellite, SatelliteAssignment
from app.models.source import Source
from app.schemas.constellation import (
    ArchitectureVersionResponse,
    ConstellationResponse,
    OrbitalPlaneResponse,
    OrbitalShellResponse,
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
    
    
