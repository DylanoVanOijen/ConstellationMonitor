import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.models.user import User, UserRole


MAX_EMAIL_LENGTH = 254

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InvalidEmailError(ValueError):
    pass


class UserAlreadyExistsError(ValueError):
    pass


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_email_address(email: str) -> str:
    """Return the normalized email or raise ``InvalidEmailError``."""
    normalized = normalize_email(email)
    if (
        len(normalized) > MAX_EMAIL_LENGTH
        or not _EMAIL_PATTERN.fullmatch(normalized)
    ):
        raise InvalidEmailError("Invalid email address")
    return normalized


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(
        select(User).where(User.email == normalize_email(email))
    )


def create_user(
    db: Session,
    *,
    email: str,
    password: str,
    role: UserRole = UserRole.ADMIN,
) -> User:
    """Create a user. The caller is responsible for committing."""
    normalized = validate_email_address(email)

    if get_user_by_email(db, normalized) is not None:
        raise UserAlreadyExistsError(
            "A user with this email address already exists"
        )

    now = datetime.now(timezone.utc)
    user = User(
        email=normalized,
        password_hash=hash_password(password),
        role=role.value,
        is_active=True,
        password_changed_at=now,
    )
    db.add(user)
    db.flush()
    return user


def set_user_password(db: Session, user: User, password: str) -> None:
    """Replace a user's password. The caller must revoke sessions."""
    user.password_hash = hash_password(password)
    user.password_changed_at = datetime.now(timezone.utc)
    db.flush()
