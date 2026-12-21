"""The central public visibility policy (phase 3.3E.9.4).

These tests pin the policy in app.visibility and make sure every read
query that touches architecture versions, shells, planes or satellite
assignments must be told explicitly whom it runs for.
"""

import inspect
import re
import typing
from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql

from app import read_queries
from app.models.constellation import ArchitectureVersion
from app.schemas.constellation import ArchitectureVersionStatus
from app.visibility import (
    PUBLIC_ARCHITECTURE_VERSION_STATUSES,
    ReadScope,
    architecture_version_visible,
)


APP_DIR = Path(__file__).resolve().parents[1] / "app"

SCOPED_QUERIES = (
    read_queries.list_architecture_versions,
    read_queries.get_architecture_version,
    read_queries.list_orbital_shells,
    read_queries.list_orbital_planes,
    read_queries.list_satellite_assignments,
    read_queries.get_current_satellite_assignment,
)


def test_public_statuses_are_every_status_except_draft() -> None:
    all_statuses = set(typing.get_args(ArchitectureVersionStatus))

    assert PUBLIC_ARCHITECTURE_VERSION_STATUSES == all_statuses - {"draft"}
    assert "superseded" in PUBLIC_ARCHITECTURE_VERSION_STATUSES


def test_policy_covers_exactly_the_statuses_the_database_allows() -> None:
    (check,) = [
        constraint
        for constraint in ArchitectureVersion.__table__.constraints
        if constraint.name == "ck_architecture_version_status"
    ]
    db_statuses = set(re.findall(r"'(\w+)'", str(check.sqltext)))

    assert db_statuses == set(typing.get_args(ArchitectureVersionStatus))


def _sql(clause) -> str:
    return str(
        clause.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )


def test_public_condition_is_a_status_allowlist() -> None:
    sql = _sql(architecture_version_visible(ReadScope.PUBLIC))

    assert sql.startswith("architecture_versions.status IN (")
    for status in PUBLIC_ARCHITECTURE_VERSION_STATUSES:
        assert f"'{status}'" in sql
    assert "'draft'" not in sql


def test_admin_condition_does_not_filter() -> None:
    assert _sql(architecture_version_visible(ReadScope.ADMIN)) == "true"


def test_unknown_scope_is_rejected() -> None:
    with pytest.raises(TypeError):
        architecture_version_visible("public")  # type: ignore[arg-type]


def test_public_assignment_query_joins_up_to_the_version() -> None:
    sql = _sql(read_queries._visible_assignments(ReadScope.PUBLIC))

    assert "JOIN orbital_shells" in sql
    assert "JOIN architecture_versions" in sql
    assert "architecture_versions.status IN (" in sql


@pytest.mark.parametrize(
    "query",
    SCOPED_QUERIES,
    ids=lambda query: query.__name__,
)
def test_scope_is_mandatory_and_keyword_only(query) -> None:
    parameter = inspect.signature(query).parameters["scope"]

    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty
    assert parameter.annotation in (ReadScope, "ReadScope")


def _scopes_used(path: Path) -> set[str]:
    return set(re.findall(r"ReadScope\.(\w+)", path.read_text()))


def test_public_routes_only_use_the_public_scope() -> None:
    assert _scopes_used(APP_DIR / "main.py") == {"PUBLIC"}


def test_admin_routes_only_use_the_admin_scope() -> None:
    assert _scopes_used(APP_DIR / "admin_read_router.py") == {"ADMIN"}


@pytest.mark.parametrize(
    ("path", "scope", "count"),
    [
        ("main.py", "PUBLIC", len(SCOPED_QUERIES)),
        ("admin_read_router.py", "ADMIN", len(SCOPED_QUERIES)),
    ],
)
def test_every_scoped_query_call_passes_its_scope(path, scope, count) -> None:
    source = (APP_DIR / path).read_text()
    calls = {
        query.__name__
        for query in SCOPED_QUERIES
        if f"read_queries.{query.__name__}(" in source
    }

    assert len(calls) == count
    assert source.count(f"scope=ReadScope.{scope}") == count


def test_frontend_allowlist_matches_the_backend_policy() -> None:
    """The public pages' defensive filter uses the same allowlist."""
    source = (
        Path(__file__).resolve().parents[2]
        / "frontend" / "src" / "lib" / "visibility.ts"
    ).read_text()
    declaration = re.search(
        r"PUBLIC_ARCHITECTURE_VERSION_STATUSES[^=]*=\s*\[([^\]]*)\]",
        source,
    )

    assert declaration is not None
    assert set(re.findall(r'"(\w+)"', declaration.group(1))) == (
        PUBLIC_ARCHITECTURE_VERSION_STATUSES
    )
