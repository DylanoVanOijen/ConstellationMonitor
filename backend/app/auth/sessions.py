"""Server-side session management.

A session token is 32 random bytes (URL-safe base64), sent to the
browser in an HttpOnly cookie. The database stores only its SHA-256
digest, so a database leak does not expose usable session tokens.

The CSRF token is derived from the session token with HMAC-SHA256.
It is therefore unique per session, needs no extra storage or server
secret, and cannot be computed from the stored token hash.
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.config import Settings
from app.models.user import User, UserSession


SESSION_TOKEN_BYTES = 32
MAX_SESSION_TOKEN_LENGTH = 128

_CSRF_DERIVATION_LABEL = b"constellation-monitor:csrf:v1"


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    email: str
    role: str


@dataclass(frozen=True)
class AuthenticatedSession:
    session_id: int
    user: AuthenticatedUser
    csrf_token: str
    expires_at: datetime
    idle_expires_at: datetime


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """Normalize database datetimes (SQLite returns naive values)."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def generate_session_token() -> str:
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def derive_csrf_token(token: str) -> str:
    return hmac.new(
        token.encode("utf-8"),
        _CSRF_DERIVATION_LABEL,
        hashlib.sha256,
    ).hexdigest()


def csrf_token_matches(session_token: str, candidate: str | None) -> bool:
    if not candidate:
        return False
    return hmac.compare_digest(
        derive_csrf_token(session_token).encode("ascii"),
        candidate.encode("utf-8", errors="replace"),
    )


def create_session(
    db: Session,
    user: User,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> tuple[str, UserSession]:
    """Create a session row and return the raw token with it.

    The caller is responsible for committing and for setting the cookie.
    """
    now = now or utc_now()
    token = generate_session_token()
    session_row = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(token),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(
            hours=settings.session_absolute_timeout_hours
        ),
    )
    db.add(session_row)
    db.flush()
    return token, session_row


def build_authenticated_session(
    session_row: UserSession,
    token: str,
    settings: Settings,
) -> AuthenticatedSession:
    expires_at = as_utc(session_row.expires_at)
    idle_expires_at = min(
        as_utc(session_row.last_seen_at)
        + timedelta(minutes=settings.session_idle_timeout_minutes),
        expires_at,
    )
    return AuthenticatedSession(
        session_id=session_row.id,
        user=AuthenticatedUser(
            id=session_row.user.id,
            email=session_row.user.email,
            role=session_row.user.role,
        ),
        csrf_token=derive_csrf_token(token),
        expires_at=expires_at,
        idle_expires_at=idle_expires_at,
    )


def resolve_session(
    db: Session,
    token: str | None,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> AuthenticatedSession | None:
    """Validate a session token and slide its idle expiry.

    Returns ``None`` for unknown, revoked, expired or idle sessions and
    for inactive users. The caller is responsible for committing.
    """
    if not token or len(token) > MAX_SESSION_TOKEN_LENGTH:
        return None

    now = now or utc_now()
    session_row = db.scalar(
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(UserSession.token_hash == hash_session_token(token))
    )

    if session_row is None or session_row.revoked_at is not None:
        return None

    if now >= as_utc(session_row.expires_at):
        return None

    last_seen_at = as_utc(session_row.last_seen_at)
    idle_timeout = timedelta(minutes=settings.session_idle_timeout_minutes)
    if now >= last_seen_at + idle_timeout:
        session_row.revoked_at = now
        return None

    if not session_row.user.is_active:
        return None

    touch_interval = timedelta(
        seconds=settings.session_touch_interval_seconds
    )
    if now - last_seen_at >= touch_interval:
        session_row.last_seen_at = now

    return build_authenticated_session(session_row, token, settings)


def revoke_session(
    db: Session,
    session_id: int,
    *,
    now: datetime | None = None,
) -> None:
    db.execute(
        update(UserSession)
        .where(
            UserSession.id == session_id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=now or utc_now())
    )


def revoke_session_by_token(
    db: Session,
    token: str,
    *,
    now: datetime | None = None,
) -> None:
    if not token or len(token) > MAX_SESSION_TOKEN_LENGTH:
        return
    db.execute(
        update(UserSession)
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=now or utc_now())
    )


def revoke_all_user_sessions(
    db: Session,
    user_id: int,
    *,
    now: datetime | None = None,
) -> int:
    result = db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=now or utc_now())
    )
    return result.rowcount or 0
