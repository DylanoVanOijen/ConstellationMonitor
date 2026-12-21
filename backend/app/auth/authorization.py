"""Authorization for mutating API requests.

Every route that accepts an unsafe HTTP method (anything other than GET
or HEAD) must either:

* depend on ``require_admin_mutation`` (session + active user + admin
  role + Origin + CSRF), or
* be explicitly marked with ``@exempt_from_admin_mutation_policy`` and
  still depend on ``verify_origin`` (only login and logout qualify).

``assert_mutation_routes_protected`` enforces this centrally. It is
called once at application start-up (end of ``app/main.py``): if any
unsafe route violates the policy, the application refuses to start
(fail-closed). The route-inventory tests call the same check.

Known limitation: FastAPI parses a JSON request body before it resolves
dependencies. A syntactically invalid JSON body is therefore answered
with a generic 422 (``json_invalid``) before authorization runs. That
response contains no resource or business information. All other
validation (path parameters, schemas, business rules) happens only
after authorization.
"""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, TypeVar

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute, Mount, WebSocketRoute

from app.auth.dependencies import (
    check_csrf,
    get_current_user,
    get_session_token,
    verify_origin,
)
from app.auth.sessions import AuthenticatedUser
from app.config import Settings, get_settings
from app.models.user import UserRole


SAFE_METHODS = frozenset({"GET", "HEAD"})

_EXEMPTION_ATTRIBUTE = "__admin_mutation_policy_exemption__"

EndpointT = TypeVar("EndpointT", bound=Callable[..., Any])


def require_admin(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Require an authenticated, active user with the admin role.

    ``get_current_user`` already rejects missing, invalid, expired and
    revoked sessions and inactive users with 401.
    """
    if user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return user


def require_admin_mutation(
    request: Request,
    user: AuthenticatedUser = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    token: str | None = Depends(get_session_token),
) -> AuthenticatedUser:
    """Authorize a mutating request by an admin.

    Order: authentication (401), role (403), Origin (403), CSRF (403).
    Runs as a route dependency, so before request body validation and
    before any business logic.
    """
    verify_origin(request, settings)
    check_csrf(request, token)
    return user


def exempt_from_admin_mutation_policy(
    reason: str,
) -> Callable[[EndpointT], EndpointT]:
    """Explicitly exempt an unsafe endpoint from the admin policy.

    Exempt endpoints must still depend on ``verify_origin``; the route
    guard checks this.
    """
    if not reason.strip():
        raise ValueError("An exemption requires a reason")

    def mark(endpoint: EndpointT) -> EndpointT:
        setattr(endpoint, _EXEMPTION_ATTRIBUTE, reason)
        return endpoint

    return mark


def get_exemption_reason(endpoint: Callable[..., Any]) -> str | None:
    return getattr(endpoint, _EXEMPTION_ATTRIBUTE, None)


@dataclass(frozen=True)
class RouteEntry:
    route: BaseRoute
    path: str
    methods: frozenset[str]
    extra_dependencies: tuple[Callable[..., Any], ...]

    @property
    def is_mutating(self) -> bool:
        return not self.methods <= SAFE_METHODS


@dataclass(frozen=True)
class PolicyViolation:
    path: str
    methods: tuple[str, ...]
    reason: str

    def __str__(self) -> str:
        return f"{','.join(self.methods)} {self.path}: {self.reason}"


def iter_routes(
    routes: Sequence[BaseRoute],
    *,
    prefix: str = "",
    extra_dependencies: tuple[Callable[..., Any], ...] = (),
) -> Iterator[RouteEntry]:
    """Yield every route, descending into included routers and mounts."""
    for route in routes:
        original_router = getattr(route, "original_router", None)
        if original_router is not None:
            # FastAPI >= 0.16x includes routers lazily.
            context = getattr(route, "include_context", None)
            include_prefix = getattr(context, "prefix", "") or ""
            include_dependencies = tuple(
                dependency.dependency
                for dependency in getattr(context, "dependencies", None) or ()
                if dependency.dependency is not None
            )
            yield from iter_routes(
                original_router.routes,
                prefix=prefix + include_prefix,
                extra_dependencies=extra_dependencies + include_dependencies,
            )
            continue

        if isinstance(route, WebSocketRoute):
            yield RouteEntry(
                route=route,
                path=prefix + route.path,
                methods=frozenset({"WEBSOCKET"}),
                extra_dependencies=extra_dependencies,
            )
            continue

        if isinstance(route, Mount):
            yield RouteEntry(
                route=route,
                path=prefix + route.path,
                methods=frozenset({"MOUNT"}),
                extra_dependencies=extra_dependencies,
            )
            continue

        methods = getattr(route, "methods", None) or set()
        yield RouteEntry(
            route=route,
            path=prefix + getattr(route, "path", "?"),
            methods=frozenset(method.upper() for method in methods),
            extra_dependencies=extra_dependencies,
        )


def route_dependency_calls(route: APIRoute) -> set[Callable[..., Any]]:
    calls: set[Callable[..., Any]] = set()
    stack = list(route.dependant.dependencies)
    while stack:
        dependant = stack.pop()
        if dependant.call is not None:
            calls.add(dependant.call)
        stack.extend(dependant.dependencies)
    return calls


def check_route_policy(entry: RouteEntry) -> PolicyViolation | None:
    if not entry.is_mutating:
        return None

    methods = tuple(sorted(entry.methods))

    if not isinstance(entry.route, APIRoute):
        return PolicyViolation(
            entry.path,
            methods,
            f"{type(entry.route).__name__} cannot be authorized by the "
            "admin mutation policy; use a FastAPI APIRoute",
        )

    calls = route_dependency_calls(entry.route) | set(entry.extra_dependencies)

    if require_admin_mutation in calls:
        return None

    if get_exemption_reason(entry.route.endpoint) is not None:
        if verify_origin in calls:
            return None
        return PolicyViolation(
            entry.path,
            methods,
            "exempt endpoint must still depend on verify_origin",
        )

    return PolicyViolation(
        entry.path,
        methods,
        "mutating endpoint does not depend on require_admin_mutation",
    )


def find_policy_violations(app: FastAPI) -> list[PolicyViolation]:
    violations = []
    for entry in iter_routes(app.routes):
        violation = check_route_policy(entry)
        if violation is not None:
            violations.append(violation)
    return violations


def assert_mutation_routes_protected(app: FastAPI) -> None:
    violations = find_policy_violations(app)
    if violations:
        raise RuntimeError(
            "Unprotected mutating routes found (deny-by-default): "
            + "; ".join(str(violation) for violation in violations)
        )


# --- Admin read routes -------------------------------------------------------
#
# Read-only admin endpoints live under ADMIN_READ_PREFIX. Every route there
# must depend on require_admin (session + active user + admin role). Reads
# do not need Origin or CSRF checks: they change nothing, and the browser's
# same-origin policy plus CORS keep other sites from reading the responses.

ADMIN_READ_PREFIX = "/api/admin"


def check_admin_read_route_policy(entry: RouteEntry) -> PolicyViolation | None:
    if not (
        entry.path == ADMIN_READ_PREFIX
        or entry.path.startswith(ADMIN_READ_PREFIX + "/")
    ):
        return None

    methods = tuple(sorted(entry.methods))

    if not isinstance(entry.route, APIRoute):
        return PolicyViolation(
            entry.path,
            methods,
            f"{type(entry.route).__name__} under {ADMIN_READ_PREFIX} cannot "
            "be authorized; use a FastAPI APIRoute",
        )

    if entry.is_mutating:
        return PolicyViolation(
            entry.path,
            methods,
            f"{ADMIN_READ_PREFIX} is reserved for read-only routes",
        )

    calls = route_dependency_calls(entry.route) | set(entry.extra_dependencies)
    if require_admin not in calls:
        return PolicyViolation(
            entry.path,
            methods,
            "admin read endpoint does not depend on require_admin",
        )

    return None


def find_admin_read_violations(app: FastAPI) -> list[PolicyViolation]:
    violations = []
    for entry in iter_routes(app.routes):
        violation = check_admin_read_route_policy(entry)
        if violation is not None:
            violations.append(violation)
    return violations


def assert_admin_read_routes_protected(app: FastAPI) -> None:
    violations = find_admin_read_violations(app)
    if violations:
        raise RuntimeError(
            "Unprotected admin read routes found (deny-by-default): "
            + "; ".join(str(violation) for violation in violations)
        )


__all__ = [
    "ADMIN_READ_PREFIX",
    "PolicyViolation",
    "RouteEntry",
    "SAFE_METHODS",
    "assert_admin_read_routes_protected",
    "assert_mutation_routes_protected",
    "check_admin_read_route_policy",
    "check_route_policy",
    "exempt_from_admin_mutation_policy",
    "find_admin_read_violations",
    "find_policy_violations",
    "get_exemption_reason",
    "iter_routes",
    "require_admin",
    "require_admin_mutation",
    "route_dependency_calls",
]
