"""Password hashing with Argon2id.

Uses argon2-cffi's ``PasswordHasher`` defaults (Argon2id, RFC 9106 low
memory profile). Plain passwords are never logged or stored.
"""

from functools import lru_cache
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 1024

_hasher = PasswordHasher()


class PasswordPolicyError(ValueError):
    """Raised when a new password does not satisfy the password policy."""


def validate_new_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at most {MAX_PASSWORD_LENGTH} characters"
        )
    if not password.strip():
        raise PasswordPolicyError("Password cannot consist of whitespace")


def hash_password(password: str) -> str:
    """Validate a new password against the policy and hash it."""
    validate_new_password(password)
    return _hasher.hash(password)


def rehash_password(password: str) -> str:
    """Hash an already verified password with current parameters.

    Skips the policy check so that a login never fails merely because
    the hashing parameters were upgraded.
    """
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(32))


def verify_dummy_password(password: str) -> None:
    """Spend the same verification cost when no account exists.

    Keeps response timing for unknown accounts close to that of known
    accounts, so login timing does not reveal which emails exist.
    """
    verify_password(_dummy_hash(), password)
