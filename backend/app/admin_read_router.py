"""Read-only admin API under /api/admin.

The admin interface reads through these endpoints instead of the public
GET endpoints, so public and admin reads can diverge (the public API
will hide drafts in a later phase; admins keep seeing every record).

* Every route requires an admin session (``require_admin``): no session,
  or an invalid, expired or revoked session gives 401; a user without the
  admin role gives 403. ``assert_admin_read_routes_protected`` (called at
  start-up in app/main.py) refuses to start if a route under /api/admin
  lacks this dependency.
* Responses use the admin response contracts. Like every API response,
  including 401/403/404 errors, they carry ``Cache-Control: no-store``
  (``NoStoreMiddleware`` in app/cache_control.py).
* Mutations stay on their existing routes, protected by
  ``require_admin_mutation``; this router is read-only.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import read_queries
from app.pagination import PageRequest, page_request
from app.visibility import ReadScope
from app.auth.authorization import ADMIN_READ_PREFIX, require_admin
from app.database import get_db
from app.schemas.constellation import (
    ArchitectureVersionAdminResponse,
    ConstellationAdminResponse,
    ConstellationCategoryAdminResponse,
    OrbitalPlaneAdminResponse,
    OrbitalShellAdminResponse,
)
from app.schemas.organization import OrganizationAdminResponse
from app.schemas.satellite import (
    SatelliteAdminPageResponse,
    SatelliteAdminResponse,
)
from app.schemas.satellite_assignment import SatelliteAssignmentAdminResponse
from app.schemas.satellite_generation import SatelliteGenerationAdminResponse
from app.schemas.source import SourceAdminResponse


router = APIRouter(
    prefix=ADMIN_READ_PREFIX,
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


# --- Constellations ----------------------------------------------------------


@router.get(
    "/constellation-categories",
    response_model=list[ConstellationCategoryAdminResponse],
)
def admin_get_constellation_categories(db: Session = Depends(get_db)):
    return read_queries.list_constellation_categories(db)


@router.get(
    "/constellations",
    response_model=list[ConstellationAdminResponse],
)
def admin_get_constellations(db: Session = Depends(get_db)):
    return read_queries.list_constellations(db)


@router.get(
    "/constellations/{slug}",
    response_model=ConstellationAdminResponse,
)
def admin_get_constellation(slug: str, db: Session = Depends(get_db)):
    return read_queries.get_constellation(db, slug)


# --- Architecture versions, shells, planes -----------------------------------


@router.get(
    "/constellations/{slug}/architecture-versions",
    response_model=list[ArchitectureVersionAdminResponse],
)
def admin_get_architecture_versions(
    slug: str,
    db: Session = Depends(get_db),
):
    return read_queries.list_architecture_versions(
        db, slug, scope=ReadScope.ADMIN
    )


@router.get(
    "/constellations/{slug}/architecture-versions/{version_id}",
    response_model=ArchitectureVersionAdminResponse,
)
def admin_get_architecture_version(
    slug: str,
    version_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_architecture_version(
        db, slug, version_id, scope=ReadScope.ADMIN
    )


@router.get(
    "/constellations/{slug}/architecture-versions/{version_id}/shells",
    response_model=list[OrbitalShellAdminResponse],
)
def admin_get_orbital_shells(
    slug: str,
    version_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.list_orbital_shells(
        db, slug, version_id, scope=ReadScope.ADMIN
    )


@router.get(
    "/constellations/{slug}/architecture-versions/{version_id}"
    "/shells/{shell_id}/planes",
    response_model=list[OrbitalPlaneAdminResponse],
)
def admin_get_orbital_planes(
    slug: str,
    version_id: int,
    shell_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.list_orbital_planes(
        db, slug, version_id, shell_id, scope=ReadScope.ADMIN
    )


# --- Satellite generations ---------------------------------------------------


@router.get(
    "/satellite-generations",
    response_model=list[SatelliteGenerationAdminResponse],
)
def admin_get_satellite_generations(
    constellation_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    return read_queries.list_satellite_generations(db, constellation_id)


@router.get(
    "/satellite-generations/{generation_id}",
    response_model=SatelliteGenerationAdminResponse,
)
def admin_get_satellite_generation(
    generation_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_satellite_generation(db, generation_id)


# --- Satellites and assignments ----------------------------------------------


@router.get(
    "/satellites",
    response_model=SatelliteAdminPageResponse,
)
def admin_get_satellites(
    page: PageRequest = Depends(page_request),
    db: Session = Depends(get_db),
):
    return read_queries.list_satellites_page(db, page)


@router.get(
    "/satellites/{satellite_id}",
    response_model=SatelliteAdminResponse,
)
def admin_get_satellite(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_satellite(db, satellite_id)


@router.get(
    "/satellites/{satellite_id}/assignments",
    response_model=list[SatelliteAssignmentAdminResponse],
)
def admin_get_satellite_assignments(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.list_satellite_assignments(
        db, satellite_id, scope=ReadScope.ADMIN
    )


@router.get(
    "/satellites/{satellite_id}/assignments/current",
    response_model=SatelliteAssignmentAdminResponse,
)
def admin_get_current_satellite_assignment(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_current_satellite_assignment(
        db, satellite_id, scope=ReadScope.ADMIN
    )


# --- Organizations and sources -----------------------------------------------


@router.get(
    "/organizations",
    response_model=list[OrganizationAdminResponse],
)
def admin_get_organizations(db: Session = Depends(get_db)):
    return read_queries.list_organizations(db)


@router.get(
    "/organizations/{organization_id}",
    response_model=OrganizationAdminResponse,
)
def admin_get_organization(
    organization_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_organization(db, organization_id)


@router.get(
    "/sources",
    response_model=list[SourceAdminResponse],
)
def admin_get_sources(db: Session = Depends(get_db)):
    return read_queries.list_sources(db)


@router.get(
    "/sources/{source_id}",
    response_model=SourceAdminResponse,
)
def admin_get_source(
    source_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_source(db, source_id)
