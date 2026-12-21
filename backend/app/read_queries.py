"""Read queries shared by the public and the admin GET endpoints.

The public routes (app/main.py) and the admin routes
(app/admin_read_router.py) run exactly the same queries and differ only
in their response contract and authorization. A missing record raises
HTTPException(404) with the same detail on both.

Since phase 3.3E.9.4 the queries for architecture versions, shells,
planes and satellite assignments take a mandatory ``scope``
(app.visibility.ReadScope) and apply the public visibility policy in
SQL. Public and admin routes therefore share the query code; only the
scope they pass differs. Hidden records produce the same 404 as missing
ones.
"""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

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
from app.schemas.satellite_generation import SatelliteGenerationRead
from app.services.errors import (
    ServiceConflictError,
    ServiceNotFoundError,
    ServiceValidationError,
)
from app.services.satellite_generation_service import (
    SatelliteGenerationService,
)
from app.pagination import PageRequest, encode_cursor
from app.visibility import ReadScope, architecture_version_visible


SERVICE_ERRORS = (
    ServiceNotFoundError,
    ServiceValidationError,
    ServiceConflictError,
)


def service_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ServiceNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ServiceValidationError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


def get_constellation_by_slug(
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


# --- Constellations ----------------------------------------------------------


def list_constellation_categories(db: Session) -> list[ConstellationCategory]:
    statement = (
        select(ConstellationCategory)
        .order_by(
            ConstellationCategory.name,
            ConstellationCategory.id,
        )
    )

    return list(db.scalars(statement).all())


def list_constellations(db: Session) -> list[Constellation]:
    statement = (
        select(Constellation)
        .options(selectinload(Constellation.category))
        .order_by(Constellation.id)
    )

    return list(db.scalars(statement).all())


def get_constellation(db: Session, slug: str) -> Constellation:
    constellation = get_constellation_by_slug(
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


# --- Architecture versions, shells, planes -----------------------------------
#
# Every query below takes a mandatory ``scope``. For ReadScope.PUBLIC the
# visibility policy (app.visibility) is part of the SQL statement, so a
# draft version, its shells and its planes are never loaded; a hidden
# record yields exactly the same 404 as a record that does not exist.


def list_architecture_versions(
    db: Session,
    slug: str,
    *,
    scope: ReadScope,
) -> list[ArchitectureVersion]:
    constellation = get_constellation_by_slug(db, slug)

    if constellation is None:
        raise HTTPException(
            status_code=404,
            detail="Constellation not found",
        )

    statement = (
        select(ArchitectureVersion)
        .where(
            ArchitectureVersion.constellation_id == constellation.id,
            architecture_version_visible(scope),
        )
        .order_by(
            ArchitectureVersion.valid_from.is_(None),
            ArchitectureVersion.valid_from,
            ArchitectureVersion.id,
        )
    )

    return list(db.scalars(statement).all())


def get_architecture_version(
    db: Session,
    slug: str,
    version_id: int,
    *,
    scope: ReadScope,
) -> ArchitectureVersion:
    constellation = get_constellation_by_slug(db, slug)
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
            architecture_version_visible(scope),
        )
    )
    architecture_version = db.scalar(statement)

    if architecture_version is None:
        raise HTTPException(
            status_code=404,
            detail="Architecture version not found",
        )

    return architecture_version


def list_orbital_shells(
    db: Session,
    slug: str,
    version_id: int,
    *,
    scope: ReadScope,
) -> list[OrbitalShell]:
    statement = (
        select(ArchitectureVersion)
        .join(
            Constellation,
            ArchitectureVersion.constellation_id == Constellation.id,
        )
        .where(
            Constellation.slug == slug,
            ArchitectureVersion.id == version_id,
            architecture_version_visible(scope),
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


def list_orbital_planes(
    db: Session,
    slug: str,
    version_id: int,
    shell_id: int,
    *,
    scope: ReadScope,
) -> list[OrbitalPlane]:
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
            architecture_version_visible(scope),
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


# --- Satellite generations ---------------------------------------------------


def list_satellite_generations(
    db: Session,
    constellation_id: int | None,
) -> list[SatelliteGenerationRead]:
    try:
        return SatelliteGenerationService(db).list_generations(
            constellation_id
        )
    except SERVICE_ERRORS as exc:
        raise service_http_error(exc) from exc


def get_satellite_generation(
    db: Session,
    generation_id: int,
) -> SatelliteGenerationRead:
    try:
        return SatelliteGenerationService(db).get_generation(generation_id)
    except SERVICE_ERRORS as exc:
        raise service_http_error(exc) from exc


# --- Satellites and assignments ----------------------------------------------


def list_satellites_page(
    db: Session,
    page: PageRequest,
) -> dict[str, object]:
    """One keyset page of satellites, ordered by id (app/pagination.py).

    Satellites have no visibility restriction: the public and the admin
    API list the same records (a satellite stays public even if its only
    assignment is in a draft version). The database returns at most
    ``limit + 1`` rows; the extra row only signals a next page. The
    generations of the page are loaded with one extra ``IN`` query.
    """
    statement = (
        select(Satellite)
        .options(selectinload(Satellite.generation))
        .order_by(Satellite.id.asc())
        .limit(page.limit + 1)
    )
    if page.after_id is not None:
        statement = statement.where(Satellite.id > page.after_id)

    rows = list(db.scalars(statement).all())
    items = rows[:page.limit]
    has_next_page = len(rows) > page.limit

    return {
        "items": items,
        "next_cursor": encode_cursor(items[-1].id) if has_next_page else None,
    }


def get_satellite(db: Session, satellite_id: int) -> Satellite:
    satellite = db.get(Satellite, satellite_id)

    if satellite is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite not found",
        )

    return satellite


def _visible_assignments(scope: ReadScope):
    """SatelliteAssignment rows whose shell's version is visible.

    The join runs inside the database: an assignment that references a
    shell of a hidden version is never loaded for a public request. Only
    that assignment is dropped; the satellite and its other assignments
    are unaffected.
    """
    return (
        select(SatelliteAssignment)
        .join(
            OrbitalShell,
            SatelliteAssignment.shell_id == OrbitalShell.id,
        )
        .join(
            ArchitectureVersion,
            OrbitalShell.architecture_version_id == ArchitectureVersion.id,
        )
        .where(architecture_version_visible(scope))
    )


def list_satellite_assignments(
    db: Session,
    satellite_id: int,
    *,
    scope: ReadScope,
) -> list[SatelliteAssignment]:
    if db.get(Satellite, satellite_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite not found",
        )

    statement = (
        _visible_assignments(scope)
        .where(
            SatelliteAssignment.satellite_id == satellite_id
        )
        .order_by(
            SatelliteAssignment.valid_from,
            SatelliteAssignment.id,
        )
    )

    return list(db.scalars(statement).all())


def get_current_satellite_assignment(
    db: Session,
    satellite_id: int,
    *,
    scope: ReadScope,
) -> SatelliteAssignment:
    if db.get(Satellite, satellite_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite not found",
        )

    at = datetime.now(timezone.utc)
    statement = (
        _visible_assignments(scope)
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

    # A current assignment in a hidden version gives the same response
    # as a satellite without a current assignment.
    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Current assignment not found",
        )

    return assignment


# --- Organizations and sources -----------------------------------------------


def list_organizations(db: Session) -> list[Organization]:
    statement = select(Organization).order_by(Organization.id)

    return list(db.scalars(statement).all())


def get_organization(db: Session, organization_id: int) -> Organization:
    organization = db.get(Organization, organization_id)

    if organization is None:
        raise HTTPException(
            status_code=404,
            detail="Organization not found",
        )

    return organization


def list_sources(db: Session) -> list[Source]:
    statement = select(Source).order_by(Source.id)

    return list(db.scalars(statement).all())


def get_source(db: Session, source_id: int) -> Source:
    source = db.get(Source, source_id)

    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Source not found",
        )

    return source


# --- Public statistics -------------------------------------------------------


def _count_all(model) -> object:
    return select(func.count()).select_from(model).scalar_subquery()


def get_public_stats(db: Session) -> dict[str, int]:
    """Record counts for the public dashboard, in one statement.

    Each count is a ``SELECT count(*)`` on a single table: no rows are
    loaded and no join can count a record twice. The counts follow the
    public visibility of the matching collection endpoints, which return
    every constellation, satellite, organization and source (satellites
    stay public even when their only assignment is in a draft version).
    """
    row = db.execute(
        select(
            _count_all(Constellation).label("constellations"),
            _count_all(Satellite).label("satellites"),
            _count_all(Organization).label("organizations"),
            _count_all(Source).label("sources"),
        )
    ).one()

    return dict(row._mapping)
