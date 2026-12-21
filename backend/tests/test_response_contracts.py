"""Public and admin response contracts are separate (Phase 3.3E.9.2).

* Every public/admin pair is two independent classes: neither inherits
  from the other and both derive directly from pydantic.BaseModel, so a
  field added to an admin response can never appear in a public one.
* Public responses only embed public models; admin responses only embed
  admin models.
* Public GET routes use public contracts; /api/admin routes and every
  admin mutation use admin contracts.
* Admin responses contain every field the admin interface reads
  (frontend/src/types/api.ts).

The exact public field allowlists are pinned in
tests/test_public_visibility_contract.py (PUBLIC_SCHEMA_FIELDS).
"""

from pathlib import Path
import re
import typing

import pytest
from fastapi.routing import APIRoute
from pydantic import BaseModel, create_model

from app.auth.authorization import ADMIN_READ_PREFIX, iter_routes
from app.main import app
from app.schemas.constellation import (
    ArchitectureVersionAdminResponse,
    ArchitectureVersionPublicResponse,
    ConstellationAdminResponse,
    ConstellationCategoryAdminResponse,
    ConstellationCategoryPublicResponse,
    ConstellationPublicResponse,
    OrbitalPlaneAdminResponse,
    OrbitalPlanePublicResponse,
    OrbitalShellAdminResponse,
    OrbitalShellPublicResponse,
)
from app.schemas.organization import (
    OrganizationAdminResponse,
    OrganizationPublicResponse,
)
from app.schemas.satellite import (
    SatelliteAdminPageResponse,
    SatelliteAdminResponse,
    SatellitePublicPageResponse,
    SatellitePublicResponse,
)
from app.schemas.satellite_assignment import (
    SatelliteAssignmentAdminResponse,
    SatelliteAssignmentPublicResponse,
)
from app.schemas.satellite_generation import (
    SatelliteGenerationAdminResponse,
    SatelliteGenerationAdminSummary,
    SatelliteGenerationPublicResponse,
    SatelliteGenerationPublicSummary,
)
from app.schemas.source import SourceAdminResponse, SourcePublicResponse
from app.schemas.stats import StatsPublicResponse
from test_public_visibility_contract import PUBLIC_SCHEMA_FIELDS


CONTRACT_PAIRS: list[tuple[type[BaseModel], type[BaseModel]]] = [
    (ConstellationCategoryPublicResponse, ConstellationCategoryAdminResponse),
    (ConstellationPublicResponse, ConstellationAdminResponse),
    (ArchitectureVersionPublicResponse, ArchitectureVersionAdminResponse),
    (OrbitalShellPublicResponse, OrbitalShellAdminResponse),
    (OrbitalPlanePublicResponse, OrbitalPlaneAdminResponse),
    (SatellitePublicResponse, SatelliteAdminResponse),
    (SatellitePublicPageResponse, SatelliteAdminPageResponse),
    (SatelliteGenerationPublicSummary, SatelliteGenerationAdminSummary),
    (SatelliteGenerationPublicResponse, SatelliteGenerationAdminResponse),
    (SatelliteAssignmentPublicResponse, SatelliteAssignmentAdminResponse),
    (OrganizationPublicResponse, OrganizationAdminResponse),
    (SourcePublicResponse, SourceAdminResponse),
]
PUBLIC_MODELS = {public for public, _ in CONTRACT_PAIRS}
ADMIN_MODELS = {admin for _, admin in CONTRACT_PAIRS}

# Public aggregates without an admin twin (Phase 3.3E.9.6): they expose no
# record, only counts of publicly listed records. No admin route uses them.
PUBLIC_ONLY_MODELS: set[type[BaseModel]] = {StatsPublicResponse}
ALL_PUBLIC_MODELS = PUBLIC_MODELS | PUBLIC_ONLY_MODELS

# Admin fields are pinned as well: a change to an admin contract must be
# deliberate too (and is checked against the admin interface below).
ADMIN_SCHEMA_FIELDS: dict[type[BaseModel], set[str]] = {
    ConstellationCategoryAdminResponse: {"id", "name", "slug"},
    ConstellationAdminResponse: {
        "id", "name", "slug", "operator", "description", "website",
        "category",
    },
    ArchitectureVersionAdminResponse: {
        "id", "name", "status", "valid_from", "valid_until", "notes",
    },
    OrbitalShellAdminResponse: {
        "id", "architecture_version_id", "name", "altitude_km",
        "inclination_deg", "eccentricity", "orbit_type", "plane_count",
        "satellites_per_plane", "planned_satellite_count",
        "raan_spacing_deg", "mean_anomaly_spacing_deg", "notes",
    },
    OrbitalPlaneAdminResponse: {
        "id", "shell_id", "plane_number", "raan_deg", "inclination_deg",
        "argument_of_perigee_deg", "mean_anomaly_offset_deg",
        "planned_satellite_count", "notes",
    },
    SatelliteAdminResponse: {
        "id", "norad_catalog_id", "name", "international_designator",
        "object_type", "launch_date", "decay_date", "generation_id",
        "generation",
    },
    # Keyset page envelope (Phase 3.3E.9.7.1); no total count.
    SatelliteAdminPageResponse: {"items", "next_cursor"},
    SatelliteGenerationAdminSummary: {
        "id", "constellation_id", "name", "designation",
    },
    SatelliteGenerationAdminResponse: {
        "id", "constellation_id", "name", "designation", "manufacturer",
        "description", "valid_from", "valid_until", "source_id",
        "created_at", "satellite_count",
    },
    SatelliteAssignmentAdminResponse: {
        "id", "satellite_id", "shell_id", "plane_id", "status",
        "valid_from", "valid_until", "notes", "certainty", "source_id",
        "assignment_method", "created_at",
    },
    OrganizationAdminResponse: {
        "id", "name", "organization_type", "country_code", "website",
        "description",
    },
    SourceAdminResponse: {
        "id", "name", "source_type", "url", "description", "created_at",
    },
}

# Frontend interface (frontend/src/types/api.ts) -> admin contract.
ADMIN_UI_TYPES: dict[str, type[BaseModel]] = {
    "ConstellationCategory": ConstellationCategoryAdminResponse,
    "Constellation": ConstellationAdminResponse,
    "AdminArchitectureVersion": ArchitectureVersionAdminResponse,
    "AdminOrbitalShell": OrbitalShellAdminResponse,
    "AdminOrbitalPlane": OrbitalPlaneAdminResponse,
    "Satellite": SatelliteAdminResponse,
    "SatelliteGenerationSummary": SatelliteGenerationAdminSummary,
    "SatelliteGeneration": SatelliteGenerationAdminResponse,
    "AdminSatelliteAssignment": SatelliteAssignmentAdminResponse,
    "Organization": OrganizationAdminResponse,
    "Source": SourceAdminResponse,
}

# Public frontend interfaces (frontend/src/types/api.ts) -> public contract.
# They may only use fields the public contract has (Phase 3.3E.9.3).
PUBLIC_UI_TYPES: dict[str, type[BaseModel]] = {
    "PublicArchitectureVersion": ArchitectureVersionPublicResponse,
    "PublicOrbitalShell": OrbitalShellPublicResponse,
    "PublicOrbitalPlane": OrbitalPlanePublicResponse,
    "PublicSatelliteAssignment": SatelliteAssignmentPublicResponse,
    "PublicStats": StatsPublicResponse,
}

FRONTEND_TYPES = (
    Path(__file__).resolve().parents[2] / "frontend" / "src" / "types" / "api.ts"
)


def _ids(value) -> str:
    return getattr(value, "__name__", str(value))


def _models_in(annotation) -> set[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return {annotation}
    found: set[type[BaseModel]] = set()
    for argument in typing.get_args(annotation):
        found |= _models_in(argument)
    return found


def _response_model(route: APIRoute) -> type[BaseModel] | None:
    models = _models_in(route.response_model)
    assert len(models) <= 1, route.path
    return next(iter(models), None)


# --- Independent classes -----------------------------------------------------


def test_every_public_contract_has_an_admin_contract() -> None:
    assert ALL_PUBLIC_MODELS == set(PUBLIC_SCHEMA_FIELDS)
    assert ADMIN_MODELS == set(ADMIN_SCHEMA_FIELDS)
    assert PUBLIC_ONLY_MODELS.isdisjoint(PUBLIC_MODELS | ADMIN_MODELS)


@pytest.mark.parametrize("schema", sorted(PUBLIC_ONLY_MODELS, key=_ids), ids=_ids)
def test_public_only_contracts_are_plain_counts(schema) -> None:
    assert schema.__bases__ == (BaseModel,)
    assert all(
        field.annotation is int for field in schema.model_fields.values()
    )


def test_public_only_contracts_are_not_used_by_admin_routes() -> None:
    for route in _api_routes():
        if route.path.startswith(ADMIN_READ_PREFIX + "/") or (
            "GET" not in route.methods
        ):
            assert _response_model(route) not in PUBLIC_ONLY_MODELS, route.path


@pytest.mark.parametrize(("public", "admin"), CONTRACT_PAIRS, ids=_ids)
def test_public_and_admin_contracts_do_not_inherit(public, admin) -> None:
    assert public is not admin
    assert public.__bases__ == (BaseModel,)
    assert admin.__bases__ == (BaseModel,)
    assert admin not in public.__mro__
    assert public not in admin.__mro__


@pytest.mark.parametrize(("public", "admin"), CONTRACT_PAIRS, ids=_ids)
def test_an_added_admin_field_does_not_reach_the_public_contract(
    public,
    admin,
) -> None:
    """Simulate a later admin-only field: the public contract is untouched."""
    before = set(public.model_fields)
    extended = create_model(
        f"Extended{admin.__name__}",
        __base__=admin,
        internal_only=(str, "admin-only value"),
    )

    assert "internal_only" in extended.model_fields
    assert set(public.model_fields) == before
    assert "internal_only" not in public.model_fields


@pytest.mark.parametrize(("public", "admin"), CONTRACT_PAIRS, ids=_ids)
def test_admin_contract_covers_every_public_field(public, admin) -> None:
    assert set(public.model_fields) <= set(admin.model_fields)
    for name, field in public.model_fields.items():
        public_models = _models_in(field.annotation)
        admin_models = _models_in(admin.model_fields[name].annotation)
        if not public_models:
            assert field.annotation == admin.model_fields[name].annotation, (
                f"{public.__name__}.{name}"
            )
        else:
            assert len(public_models) == len(admin_models) == 1


@pytest.mark.parametrize("schema", sorted(ADMIN_SCHEMA_FIELDS, key=_ids), ids=_ids)
def test_admin_schema_fields_are_pinned(schema) -> None:
    assert set(schema.model_fields) == ADMIN_SCHEMA_FIELDS[schema]


@pytest.mark.parametrize(
    "schema",
    sorted(PUBLIC_MODELS | ADMIN_MODELS, key=_ids),
    ids=_ids,
)
def test_nested_models_stay_on_their_side(schema) -> None:
    own_side = PUBLIC_MODELS if schema in PUBLIC_MODELS else ADMIN_MODELS
    for name, field in schema.model_fields.items():
        for nested in _models_in(field.annotation):
            assert nested in own_side, f"{schema.__name__}.{name}"


# --- Routes use the right side -----------------------------------------------


def _api_routes() -> list[APIRoute]:
    return [
        entry.route
        for entry in iter_routes(app.routes)
        if isinstance(entry.route, APIRoute)
        and not entry.path.startswith("/api/auth")
    ]


def test_public_get_routes_use_public_contracts() -> None:
    checked = 0
    for route in _api_routes():
        if "GET" not in route.methods or route.path.startswith(
            ADMIN_READ_PREFIX + "/"
        ):
            continue
        model = _response_model(route)
        if model is None:
            assert route.path in {"/", "/api/health"}
            continue
        assert model in ALL_PUBLIC_MODELS, route.path
        checked += 1

    # 17 record routes and /api/stats (Phase 3.3E.9.6).
    assert checked == 18


def test_admin_read_routes_use_admin_contracts() -> None:
    checked = 0
    for route in _api_routes():
        if not route.path.startswith(ADMIN_READ_PREFIX + "/"):
            continue
        assert _response_model(route) in ADMIN_MODELS, route.path
        checked += 1

    assert checked == 17


def test_admin_mutations_respond_with_admin_contracts() -> None:
    checked = 0
    for route in _api_routes():
        if route.methods <= {"GET", "HEAD"}:
            continue
        assert _response_model(route) in ADMIN_MODELS, route.path
        checked += 1

    assert checked == 13


# --- Admin contracts serve the admin interface -------------------------------


def _frontend_interfaces() -> dict[str, set[str]]:
    source = FRONTEND_TYPES.read_text()
    interfaces = {}
    for match in re.finditer(
        r"^export interface (\w+) \{\n(.*?)^\}",
        source,
        flags=re.MULTILINE | re.DOTALL,
    ):
        interfaces[match.group(1)] = set(
            re.findall(r"^  (\w+)\??:", match.group(2), flags=re.MULTILINE)
        )
    return interfaces


@pytest.mark.parametrize("interface", sorted(ADMIN_UI_TYPES))
def test_admin_contract_contains_every_field_the_admin_ui_reads(
    interface,
) -> None:
    fields = _frontend_interfaces()[interface]

    assert fields, interface
    assert fields <= set(ADMIN_UI_TYPES[interface].model_fields), interface


# --- Internal notes are admin-only (Phase 3.3E.9.3) ---------------------------

NOTES_PAIRS = [
    (ArchitectureVersionPublicResponse, ArchitectureVersionAdminResponse),
    (OrbitalShellPublicResponse, OrbitalShellAdminResponse),
    (OrbitalPlanePublicResponse, OrbitalPlaneAdminResponse),
    (SatelliteAssignmentPublicResponse, SatelliteAssignmentAdminResponse),
]

PUBLIC_DESCRIPTIONS = [
    SatelliteGenerationPublicResponse,
    OrganizationPublicResponse,
    SourcePublicResponse,
]


def _reachable_models(schema: type[BaseModel]) -> set[type[BaseModel]]:
    """The schema and every model nested in it, at any depth."""
    seen: set[type[BaseModel]] = set()
    stack = [schema]
    while stack:
        model = stack.pop()
        if model in seen:
            continue
        seen.add(model)
        for field in model.model_fields.values():
            stack.extend(_models_in(field.annotation))
    return seen


@pytest.mark.parametrize(("public", "admin"), NOTES_PAIRS, ids=_ids)
def test_internal_notes_are_admin_only(public, admin) -> None:
    assert "notes" not in public.model_fields
    assert "notes" in admin.model_fields
    assert admin.model_fields["notes"].annotation == str | None


@pytest.mark.parametrize(
    "schema", sorted(ALL_PUBLIC_MODELS, key=_ids), ids=_ids
)
def test_no_public_contract_exposes_notes_at_any_depth(schema) -> None:
    for model in _reachable_models(schema):
        assert model in ALL_PUBLIC_MODELS, model.__name__
        assert not any(
            "note" in name.lower() for name in model.model_fields
        ), model.__name__


@pytest.mark.parametrize("schema", PUBLIC_DESCRIPTIONS, ids=_ids)
def test_public_descriptions_stay_public(schema) -> None:
    assert schema.model_fields["description"].annotation == str | None


def test_source_url_stays_public() -> None:
    assert SourcePublicResponse.model_fields["url"].annotation == str | None


def test_public_and_admin_differ_only_by_internal_notes() -> None:
    for public, admin in CONTRACT_PAIRS:
        difference = set(admin.model_fields) - set(public.model_fields)
        expected = {"notes"} if (public, admin) in NOTES_PAIRS else set()
        assert difference == expected, admin.__name__


@pytest.mark.parametrize("interface", sorted(PUBLIC_UI_TYPES))
def test_public_frontend_types_match_the_public_contract(interface) -> None:
    fields = _frontend_interfaces()[interface]

    assert "notes" not in fields
    assert fields == set(PUBLIC_UI_TYPES[interface].model_fields), interface


def test_frontend_has_no_shared_type_for_admin_only_notes() -> None:
    interfaces = _frontend_interfaces()
    for shared in (
        "ArchitectureVersion",
        "OrbitalShell",
        "OrbitalPlane",
        "SatelliteAssignment",
    ):
        assert shared not in interfaces

