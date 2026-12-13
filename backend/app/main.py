from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.constellation import ArchitectureVersion, Constellation
from app.schemas.constellation import (
    ArchitectureVersionResponse,
    ConstellationResponse,
    OrbitalShellResponse,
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
    
    
