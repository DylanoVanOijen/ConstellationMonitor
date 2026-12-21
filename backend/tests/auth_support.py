"""Shared authentication helpers for the test suite."""

from sqlalchemy.orm import Session, sessionmaker

from app.auth.sessions import create_session, derive_csrf_token
from app.config import Settings
from app.models.user import User, UserRole


TEST_ORIGIN = "http://localhost:3000"
TEST_SETTINGS = Settings.from_env({"APP_ENV": "test"})
TEST_ADMIN_EMAIL = "fixture-admin@example.com"


def create_test_session(
    session_factory: sessionmaker[Session],
    *,
    email: str = TEST_ADMIN_EMAIL,
    role: str = UserRole.ADMIN.value,
    is_active: bool = True,
) -> tuple[int, str]:
    """Create a user with a server-side session; return (user_id, token).

    The password hash is deliberately not a valid hash: these users can
    only be used through the session, never through the login endpoint.
    """
    with session_factory() as db:
        user = User(
            email=email,
            password_hash="!unusable-test-password-hash",
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.flush()
        token, _ = create_session(db, user, TEST_SETTINGS)
        db.commit()
        return user.id, token


def auth_headers(token: str, *, origin: str = TEST_ORIGIN) -> dict[str, str]:
    """Headers a browser would send for an authenticated mutation."""
    return {
        "Cookie": f"{TEST_SETTINGS.session_cookie_name}={token}",
        "Origin": origin,
        "X-CSRF-Token": derive_csrf_token(token),
    }
