"""Reusable FastAPI dependencies for authentication.

Authorization (role checks) and their application to the existing
mutating endpoints are intentionally left to Phase 3.3E.3.

The session dependencies commit (and thereby end) the transaction they
open, and return detached snapshots instead of ORM objects. Handlers
that use ``with db.begin():`` therefore keep working when these
dependencies are added to them.
"""

import logging
from functools import lru_cache

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import (
    AuthenticatedSession,
    AuthenticatedUser,
    csrf_token_matches,
    resolve_session,
)
from app.config import Settings, get_settings
from app.database import get_db


CSRF_HEADER_NAME = "X-CSRF-Token"

logger = logging.getLogger("app.auth")


@lru_cache
def _build_login_rate_limiter() -> LoginRateLimiter:
    settings = get_settings()
    if settings.is_production:
        logger.warning(
            "Login rate limiting uses an in-memory store that is not "
            "shared between worker processes or backend instances. Run "
            "a single worker or replace it with a shared (e.g. Redis) "
            "rate limiter before public production use."
        )
    return LoginRateLimiter(
        max_attempts_per_account=settings.login_max_attempts_per_account,
        max_attempts_per_ip=settings.login_max_attempts_per_ip,
        window_seconds=settings.login_rate_limit_window_seconds,
    )


def get_login_rate_limiter() -> LoginRateLimiter:
    return _build_login_rate_limiter()


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def get_session_token(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def verify_origin(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Reject unsafe requests whose Origin is missing or not allowed.

    Browsers send an Origin header on every cross-origin request and on
    same-origin POST/PATCH/PUT/DELETE requests.
    """
    origin = request.headers.get("origin")
    if origin is None or origin.rstrip("/") not in settings.allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not allowed",
        )


def get_optional_session(
    token: str | None = Depends(get_session_token),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedSession | None:
    if token is None:
        return None

    try:
        authenticated = resolve_session(db, token, settings)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return authenticated


def get_current_session(
    session: AuthenticatedSession | None = Depends(get_optional_session),
) -> AuthenticatedSession:
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return session


def get_current_user(
    session: AuthenticatedSession = Depends(get_current_session),
) -> AuthenticatedUser:
    return session.user


def check_csrf(request: Request, token: str | None) -> None:
    if token is None or not csrf_token_matches(
        token,
        request.headers.get(CSRF_HEADER_NAME),
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token",
        )


def verify_csrf(
    request: Request,
    _session: AuthenticatedSession = Depends(get_current_session),
    token: str | None = Depends(get_session_token),
) -> None:
    """Require a valid session and a matching X-CSRF-Token header."""
    check_csrf(request, token)
