import logging
from pathlib import Path
import re
import unicodedata
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import read_queries
from app.pagination import PageRequest, page_request
from app.visibility import ReadScope
from app.admin_read_router import (
    router as admin_read_router,
)
from app.auth.authorization import (
    assert_admin_read_routes_protected,
    assert_mutation_routes_protected,
    require_admin_mutation,
)
from app.auth.router import router as auth_router
from app.config import get_settings
from app.security_headers import SecurityHeadersMiddleware
from app.validation_errors import request_validation_error_handler
from app.cache_control import NoStoreMiddleware, UnhandledErrorMiddleware
from app.database import get_db
from app.models.constellation import (
    ArchitectureVersion,
    Constellation,
    ConstellationCategory,
    OrbitalPlane,
    OrbitalShell,
)
from app.schemas.constellation import (
    ArchitectureVersionAdminResponse,
    ArchitectureVersionCreate,
    ArchitectureVersionPublicResponse,
    ArchitectureVersionStatusUpdate,
    ArchitectureVersionUpdate,
    ConstellationAdminResponse,
    ConstellationCategoryPublicResponse,
    ConstellationCreate,
    ConstellationPublicResponse,
    ConstellationUpdate,
    OrbitalPlaneAdminResponse,
    OrbitalPlaneCreate,
    OrbitalPlanePublicResponse,
    OrbitalPlaneUpdate,
    OrbitalShellAdminResponse,
    OrbitalShellCreate,
    OrbitalShellPublicResponse,
    OrbitalShellUpdate,
)
from app.schemas.organization import OrganizationPublicResponse
from app.schemas.satellite import (
    SatelliteAdminResponse,
    SatellitePublicPageResponse,
    SatellitePublicResponse,
    SatelliteUpdate,
)
from app.schemas.satellite_assignment import (
    SatelliteAssignmentAdminResponse,
    SatelliteAssignmentCreate,
    SatelliteAssignmentPublicResponse,
)
from app.schemas.satellite_generation import (
    SatelliteGenerationAdminResponse,
    SatelliteGenerationCreate,
    SatelliteGenerationPublicResponse,
    SatelliteGenerationUpdate,
)
from app.schemas.source import SourcePublicResponse
from app.schemas.stats import StatsPublicResponse
from app.services.satellite_assignment_service import (
    AssignmentConflictError,
    AssignmentNotFoundError,
    AssignmentValidationError,
    SatelliteAssignmentService,
)
from app.services.satellite_generation_service import (
    SatelliteGenerationService,
)
from app.services.satellite_service import SatelliteService

settings = get_settings()

# Interactive API documentation is disabled in production unless
# API_DOCS_ENABLED=true is set explicitly.
app = FastAPI(
    title="Constellation Monitor API",
    description="API for satellite constellation monitoring",
    version="0.1.0",
    docs_url="/docs" if settings.api_docs_enabled else None,
    redoc_url="/redoc" if settings.api_docs_enabled else None,
    openapi_url="/openapi.json" if settings.api_docs_enabled else None,
)

if settings.is_production and settings.api_docs_enabled:
    logging.getLogger("app").warning(
        "API_DOCS_ENABLED=true in production: /docs, /redoc and "
        "/openapi.json are publicly reachable."
    )

CORS_ALLOWED_METHODS = ("GET", "POST", "PATCH")
CORS_ALLOWED_HEADERS = ("Content-Type", "X-CSRF-Token")

ARCHITECTURE_VERSION_STATUS_TRANSITIONS = {
    "draft": {"announced", "planned"},
    "announced": {"planned", "superseded"},
    "planned": {"operational", "superseded"},
    "operational": {"superseded"},
    "superseded": set(),
}

from fastapi.middleware.cors import CORSMiddleware

# Middleware order (Starlette: the middleware added last is outermost):
#   SecurityHeaders -> NoStore -> CORS -> UnhandledError -> routes
# UnhandledError is innermost so that the 500 for an unexpected exception
# also passes CORS, the cache policy and the security headers.
app.add_middleware(UnhandledErrorMiddleware)

# Only explicitly configured origins may make credentialed requests, and
# only with the methods and headers the frontend actually uses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=list(CORS_ALLOWED_METHODS),
    allow_headers=list(CORS_ALLOWED_HEADERS),
    max_age=600,
)

# Every API response, including errors and CORS preflight responses, is
# Cache-Control: no-store (app/cache_control.py).
app.add_middleware(NoStoreMiddleware)

# Added last, so it is the outermost middleware: CORS preflight and error
# responses also carry the security headers.
app.add_middleware(
    SecurityHeadersMiddleware,
    hsts_max_age_seconds=settings.hsts_max_age_seconds,
)

# 422 responses never echo the submitted input (app/validation_errors.py).
app.add_exception_handler(
    RequestValidationError,
    request_validation_error_handler,
)

app.include_router(auth_router)
app.include_router(admin_read_router)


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
    response_model=list[ConstellationCategoryPublicResponse],
)
def get_constellation_categories(
    db: Session = Depends(get_db),
):
    return read_queries.list_constellation_categories(db)


@app.get(
    "/api/constellations",
    response_model=list[ConstellationPublicResponse]
)
def get_constellations(db: Session = Depends(get_db)):
    return read_queries.list_constellations(db)


@app.get(
    "/api/constellations/{slug}",
    response_model=ConstellationPublicResponse
)
def get_constellation(slug: str, db: Session = Depends(get_db)):
    return read_queries.get_constellation(db, slug)


@app.post(
    "/api/constellations",
    response_model=ConstellationAdminResponse,
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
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
            response = ConstellationAdminResponse.model_validate(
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
    response_model=ConstellationAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
)
def update_constellation(
    slug: str,
    data: ConstellationUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = read_queries.get_constellation_by_slug(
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
            response = ConstellationAdminResponse.model_validate(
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
    response_model=list[ArchitectureVersionPublicResponse]
)
def get_architecture_versions(
    slug: str,
    db: Session = Depends(get_db),
):
    return read_queries.list_architecture_versions(
        db, slug, scope=ReadScope.PUBLIC
    )


@app.post(
    "/api/constellations/{slug}/architecture-versions",
    response_model=ArchitectureVersionAdminResponse,
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
)
def create_architecture_version(
    slug: str,
    data: ArchitectureVersionCreate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = read_queries.get_constellation_by_slug(db, slug)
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
            response = ArchitectureVersionAdminResponse.model_validate(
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
    response_model=ArchitectureVersionPublicResponse,
)
def get_architecture_version(
    slug: str,
    version_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_architecture_version(
        db, slug, version_id, scope=ReadScope.PUBLIC
    )


@app.patch(
    "/api/constellations/{slug}/architecture-versions/{version_id}",
    response_model=ArchitectureVersionAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
)
def update_architecture_version(
    slug: str,
    version_id: int,
    data: ArchitectureVersionUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = read_queries.get_constellation_by_slug(db, slug)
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
            response = ArchitectureVersionAdminResponse.model_validate(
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
    response_model=ArchitectureVersionAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
)
def update_architecture_version_status(
    slug: str,
    version_id: int,
    data: ArchitectureVersionStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            constellation = read_queries.get_constellation_by_slug(db, slug)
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
            response = ArchitectureVersionAdminResponse.model_validate(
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
    response_model=list[OrbitalShellPublicResponse]
)
def get_orbital_shells(
    slug: str,
    version_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.list_orbital_shells(
        db, slug, version_id, scope=ReadScope.PUBLIC
    )


def _get_draft_architecture_version_for_mutation(
    db: Session,
    slug: str,
    version_id: int,
) -> ArchitectureVersion:
    constellation = read_queries.get_constellation_by_slug(db, slug)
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
    response_model=OrbitalShellAdminResponse,
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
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
            response = OrbitalShellAdminResponse.model_validate(shell)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital shell conflicts with database constraints",
        ) from exc

    return response


@app.patch(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}",
    response_model=OrbitalShellAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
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
            response = OrbitalShellAdminResponse.model_validate(shell)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital shell conflicts with database constraints",
        ) from exc

    return response


@app.get(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}/planes",
    response_model=list[OrbitalPlanePublicResponse]
)
def get_orbital_planes(
    slug: str,
    version_id: int,
    shell_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.list_orbital_planes(
        db, slug, version_id, shell_id, scope=ReadScope.PUBLIC
    )


@app.post(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}/planes",
    response_model=OrbitalPlaneAdminResponse,
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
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
            response = OrbitalPlaneAdminResponse.model_validate(plane)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital plane conflicts with database constraints",
        ) from exc

    return response


@app.patch(
    "/api/constellations/{slug}/architecture-versions/"
    "{version_id}/shells/{shell_id}/planes/{plane_id}",
    response_model=OrbitalPlaneAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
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
            response = OrbitalPlaneAdminResponse.model_validate(plane)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Orbital plane conflicts with database constraints",
        ) from exc

    return response


# --- Satellite generations ---------------------------------------------------
#
# A satellite generation is a spacecraft series of one constellation. It
# is independent of architecture versions (orbital design): neither
# references the other. There is deliberately no DELETE endpoint, in
# line with the rest of the API; the database restricts deleting a
# generation that satellites still reference.


@app.get(
    "/api/satellite-generations",
    response_model=list[SatelliteGenerationPublicResponse],
)
def get_satellite_generations(
    constellation_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    return read_queries.list_satellite_generations(db, constellation_id)


@app.get(
    "/api/satellite-generations/{generation_id}",
    response_model=SatelliteGenerationPublicResponse,
)
def get_satellite_generation(
    generation_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_satellite_generation(db, generation_id)


@app.post(
    "/api/satellite-generations",
    response_model=SatelliteGenerationAdminResponse,
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
)
def create_satellite_generation(
    data: SatelliteGenerationCreate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            response = SatelliteGenerationService(db).create_generation(
                data
            )
    except read_queries.SERVICE_ERRORS as exc:
        raise read_queries.service_http_error(exc) from exc

    return response


@app.patch(
    "/api/satellite-generations/{generation_id}",
    response_model=SatelliteGenerationAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
)
def update_satellite_generation(
    generation_id: int,
    data: SatelliteGenerationUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            response = SatelliteGenerationService(db).update_generation(
                generation_id,
                data,
            )
    except read_queries.SERVICE_ERRORS as exc:
        raise read_queries.service_http_error(exc) from exc

    return response


# --- Satellites --------------------------------------------------------------


@app.get(
    "/api/satellites",
    response_model=SatellitePublicPageResponse,
)
def get_satellites(
    page: PageRequest = Depends(page_request),
    db: Session = Depends(get_db),
):
    return read_queries.list_satellites_page(db, page)


@app.patch(
    "/api/satellites/{satellite_id}",
    response_model=SatelliteAdminResponse,
    dependencies=[Depends(require_admin_mutation)],
)
def update_satellite(
    satellite_id: int,
    data: SatelliteUpdate,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            satellite = SatelliteService(db).update_satellite(
                satellite_id,
                data,
            )
            response = SatelliteAdminResponse.model_validate(satellite)
    except read_queries.SERVICE_ERRORS as exc:
        raise read_queries.service_http_error(exc) from exc

    return response


@app.get(
    "/api/satellites/{satellite_id}",
    response_model=SatellitePublicResponse
)
def get_satellite(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_satellite(db, satellite_id)


@app.post(
    "/api/satellites/{satellite_id}/assignments",
    response_model=SatelliteAssignmentAdminResponse,
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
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
            response = SatelliteAssignmentAdminResponse.model_validate(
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
    response_model=list[SatelliteAssignmentPublicResponse],
)
def get_satellite_assignments(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.list_satellite_assignments(
        db, satellite_id, scope=ReadScope.PUBLIC
    )


@app.get(
    "/api/satellites/{satellite_id}/assignments/current",
    response_model=SatelliteAssignmentPublicResponse,
)
def get_current_satellite_assignment(
    satellite_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_current_satellite_assignment(
        db, satellite_id, scope=ReadScope.PUBLIC
    )


@app.get(
    "/api/organizations",
    response_model=list[OrganizationPublicResponse]
)
def get_organizations(db: Session = Depends(get_db)):
    return read_queries.list_organizations(db)


@app.get(
    "/api/organizations/{organization_id}",
    response_model=OrganizationPublicResponse
)
def get_organization(
    organization_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_organization(db, organization_id)


@app.get(
    "/api/stats",
    response_model=StatsPublicResponse,
)
def get_stats(db: Session = Depends(get_db)):
    """Public dashboard counts, computed with COUNT(*) in the database."""
    return read_queries.get_public_stats(db)


@app.get(
    "/api/sources",
    response_model=list[SourcePublicResponse]
)
def get_sources(db: Session = Depends(get_db)):
    return read_queries.list_sources(db)


@app.get(
    "/api/sources/{source_id}",
    response_model=SourcePublicResponse
)
def get_source(
    source_id: int,
    db: Session = Depends(get_db),
):
    return read_queries.get_source(db, source_id)


# Deny-by-default: refuse to start if any mutating route is not protected
# by require_admin_mutation or explicitly exempted (see app/auth/authorization.py).
assert_mutation_routes_protected(app)
# Every /api/admin read route must require an admin session.
assert_admin_read_routes_protected(app)
