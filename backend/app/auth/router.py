import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.authorization import exempt_from_admin_mutation_policy
from app.auth.dependencies import (
    check_csrf,
    get_client_ip,
    get_current_session,
    get_login_rate_limiter,
    get_optional_session,
    get_session_token,
    verify_origin,
)
from app.auth.passwords import (
    password_needs_rehash,
    rehash_password,
    verify_dummy_password,
    verify_password,
)
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import (
    AuthenticatedSession,
    build_authenticated_session,
    create_session,
    revoke_session,
    revoke_session_by_token,
    utc_now,
)
from app.auth.users import get_user_by_email, normalize_email
from app.auth.validation import RedactedValidationErrorRoute
from app.config import Settings, get_settings
from app.database import get_db
from app.schemas.auth import (
    AuthenticatedUserResponse,
    LoginRequest,
    SessionResponse,
)


logger = logging.getLogger("app.auth")

router = APIRouter(
    prefix="/api/auth",
    tags=["auth"],
    route_class=RedactedValidationErrorRoute,
)

INVALID_CREDENTIALS_DETAIL = "Invalid email or password"


def _session_response(session: AuthenticatedSession) -> SessionResponse:
    return SessionResponse(
        user=AuthenticatedUserResponse(
            id=session.user.id,
            email=session.user.email,
            role=session.user.role,
        ),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
        idle_expires_at=session.idle_expires_at,
    )


def set_session_cookie(
    response: Response,
    token: str,
    settings: Settings,
) -> None:
    # No Max-Age: the cookie ends with the browser session. The server
    # enforces idle and absolute expiry independently of the cookie.
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite=settings.session_cookie_samesite,
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite=settings.session_cookie_samesite,
    )


@router.post(
    "/login",
    response_model=SessionResponse,
    dependencies=[Depends(verify_origin)],
)
@exempt_from_admin_mutation_policy(
    "Login creates the session; there is no session or CSRF token yet. "
    "Protected by Origin validation and login rate limiting."
)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    limiter: LoginRateLimiter = Depends(get_login_rate_limiter),
    existing_token: str | None = Depends(get_session_token),
):
    response.headers["Cache-Control"] = "no-store"

    email = normalize_email(data.email)
    client_ip = get_client_ip(request)

    retry_after = limiter.retry_after(account=email, ip=client_ip)
    if retry_after is not None:
        logger.warning("Login rate limit exceeded")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    user = get_user_by_email(db, email)
    if user is None:
        verify_dummy_password(data.password)
        authenticated = False
    else:
        authenticated = (
            verify_password(user.password_hash, data.password)
            and user.is_active
        )

    if not authenticated:
        db.rollback()
        limiter.register_failure(account=email, ip=client_ip)
        logger.info("Login failed")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS_DETAIL,
        )

    now = utc_now()

    # Session fixation defence: a session presented with the login
    # request is never reused; it is revoked and a new token is issued.
    if existing_token:
        revoke_session_by_token(db, existing_token, now=now)

    if password_needs_rehash(user.password_hash):
        user.password_hash = rehash_password(data.password)

    user.last_login_at = now
    token, session_row = create_session(db, user, settings, now=now)
    authenticated_session = build_authenticated_session(
        session_row, token, settings
    )
    db.commit()

    limiter.reset_account(email)
    set_session_cookie(response, token, settings)
    logger.info("Login succeeded for user_id=%s", user.id)

    return _session_response(authenticated_session)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_origin)],
)
@exempt_from_admin_mutation_policy(
    "Any user must be able to end their own session. Protected by Origin "
    "validation and, when a session exists, CSRF validation."
)
def logout(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    session: AuthenticatedSession | None = Depends(get_optional_session),
    token: str | None = Depends(get_session_token),
):
    if session is not None:
        check_csrf(request, token)
        revoke_session(db, session.session_id)
        db.commit()
        logger.info("Logout for user_id=%s", session.user.id)

    result = Response(status_code=status.HTTP_204_NO_CONTENT)
    result.headers["Cache-Control"] = "no-store"
    clear_session_cookie(result, settings)
    return result


@router.get("/me", response_model=SessionResponse)
def get_me(
    response: Response,
    session: AuthenticatedSession = Depends(get_current_session),
):
    response.headers["Cache-Control"] = "no-store"
    return _session_response(session)
