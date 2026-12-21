import hashlib

import pytest
from argon2 import PasswordHasher

from app.auth.passwords import (
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    PasswordPolicyError,
    hash_password,
    password_needs_rehash,
    validate_new_password,
    verify_password,
)
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import (
    csrf_token_matches,
    derive_csrf_token,
    generate_session_token,
    hash_session_token,
)
from app.config import ConfigurationError, Settings


STRONG_PASSWORD = "correct horse battery staple"


# --- Password hashing -------------------------------------------------------


def test_hash_password_uses_argon2id() -> None:
    password_hash = hash_password(STRONG_PASSWORD)

    assert password_hash.startswith("$argon2id$")
    assert STRONG_PASSWORD not in password_hash


def test_verify_password_accepts_correct_password() -> None:
    password_hash = hash_password(STRONG_PASSWORD)

    assert verify_password(password_hash, STRONG_PASSWORD) is True


def test_verify_password_rejects_wrong_password() -> None:
    password_hash = hash_password(STRONG_PASSWORD)

    assert verify_password(password_hash, STRONG_PASSWORD + "!") is False


def test_hashes_are_salted() -> None:
    assert hash_password(STRONG_PASSWORD) != hash_password(STRONG_PASSWORD)


def test_verify_password_handles_malformed_hash() -> None:
    assert verify_password("not-a-hash", STRONG_PASSWORD) is False


@pytest.mark.parametrize(
    "password",
    [
        "a" * (MIN_PASSWORD_LENGTH - 1),
        "a" * (MAX_PASSWORD_LENGTH + 1),
        " " * MIN_PASSWORD_LENGTH,
    ],
)
def test_password_policy_rejects_invalid_passwords(password: str) -> None:
    with pytest.raises(PasswordPolicyError):
        validate_new_password(password)

    with pytest.raises(PasswordPolicyError):
        hash_password(password)


def test_password_policy_accepts_minimum_length() -> None:
    validate_new_password("a" * MIN_PASSWORD_LENGTH)


def test_password_needs_rehash_detects_outdated_parameters() -> None:
    weak_hash = PasswordHasher(time_cost=1, memory_cost=8192).hash(
        STRONG_PASSWORD
    )

    assert password_needs_rehash(weak_hash) is True
    assert password_needs_rehash(hash_password(STRONG_PASSWORD)) is False


# --- Session tokens and CSRF ------------------------------------------------


def test_session_tokens_are_random_and_long() -> None:
    tokens = {generate_session_token() for _ in range(100)}

    assert len(tokens) == 100
    assert all(len(token) >= 43 for token in tokens)


def test_session_token_hash_is_sha256_hex() -> None:
    token = generate_session_token()

    token_hash = hash_session_token(token)

    assert token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert len(token_hash) == 64
    assert token not in token_hash


def test_csrf_token_is_bound_to_session_and_not_the_stored_hash() -> None:
    token = generate_session_token()
    other_token = generate_session_token()

    csrf_token = derive_csrf_token(token)

    assert csrf_token == derive_csrf_token(token)
    assert csrf_token != derive_csrf_token(other_token)
    assert csrf_token != token
    assert csrf_token != hash_session_token(token)


@pytest.mark.parametrize("candidate", [None, "", "wrong", "é" * 64])
def test_csrf_token_matches_rejects_invalid_candidates(
    candidate: str | None,
) -> None:
    assert csrf_token_matches(generate_session_token(), candidate) is False


def test_csrf_token_matches_accepts_derived_token() -> None:
    token = generate_session_token()

    assert csrf_token_matches(token, derive_csrf_token(token)) is True


# --- Rate limiter -----------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make_limiter(clock: FakeClock) -> LoginRateLimiter:
    return LoginRateLimiter(
        max_attempts_per_account=3,
        max_attempts_per_ip=5,
        window_seconds=60,
        clock=clock,
    )


def test_rate_limiter_blocks_account_after_max_failures() -> None:
    clock = FakeClock()
    limiter = make_limiter(clock)

    for _ in range(2):
        limiter.register_failure(account="a@example.com", ip="1.1.1.1")
    assert limiter.retry_after(account="a@example.com", ip="1.1.1.1") is None

    limiter.register_failure(account="a@example.com", ip="1.1.1.1")

    assert limiter.retry_after(account="a@example.com", ip="2.2.2.2") == 60
    assert limiter.retry_after(account="b@example.com", ip="2.2.2.2") is None


def test_rate_limiter_blocks_ip_across_accounts() -> None:
    clock = FakeClock()
    limiter = make_limiter(clock)

    for index in range(5):
        limiter.register_failure(account=f"{index}@example.com", ip="1.1.1.1")

    assert limiter.retry_after(account="new@example.com", ip="1.1.1.1")
    assert limiter.retry_after(account="new@example.com", ip="9.9.9.9") is None


def test_rate_limiter_window_expires() -> None:
    clock = FakeClock()
    limiter = make_limiter(clock)
    for _ in range(3):
        limiter.register_failure(account="a@example.com", ip="1.1.1.1")

    clock.now += 30
    assert limiter.retry_after(account="a@example.com", ip="1.1.1.1") == 30

    clock.now += 30
    assert limiter.retry_after(account="a@example.com", ip="1.1.1.1") is None


def test_rate_limiter_reset_account_keeps_ip_counter() -> None:
    clock = FakeClock()
    limiter = make_limiter(clock)
    for index in range(5):
        limiter.register_failure(account="a@example.com", ip="1.1.1.1")

    limiter.reset_account("a@example.com")

    assert limiter.retry_after(account="a@example.com", ip="2.2.2.2") is None
    assert limiter.retry_after(account="a@example.com", ip="1.1.1.1")


# --- Configuration ----------------------------------------------------------


def test_development_defaults() -> None:
    settings = Settings.from_env({})

    assert settings.environment == "development"
    assert settings.allowed_origins == ("http://localhost:3000",)
    assert settings.session_cookie_secure is False
    assert settings.session_cookie_name == "cm_session"
    assert settings.session_cookie_samesite == "lax"
    assert settings.session_idle_timeout_minutes == 30
    assert settings.session_absolute_timeout_hours == 12
    assert settings.login_max_attempts_per_account == 5
    assert settings.login_max_attempts_per_ip == 20
    assert settings.login_rate_limit_window_seconds == 900


def test_production_defaults_are_secure() -> None:
    settings = Settings.from_env({
        "APP_ENV": "production",
        "ALLOWED_ORIGINS": "https://monitor.example.com",
    })

    assert settings.is_production
    assert settings.session_cookie_secure is True
    assert settings.session_cookie_name == "__Host-cm_session"


def test_origins_are_normalized_and_deduplicated() -> None:
    settings = Settings.from_env({
        "ALLOWED_ORIGINS": (
            "http://LOCALHOST:3000/, http://localhost:3000, "
            "https://a.example.com"
        ),
    })

    assert settings.allowed_origins == (
        "http://localhost:3000",
        "https://a.example.com",
    )


@pytest.mark.parametrize(
    "environ",
    [
        {"APP_ENV": "staging"},
        {"APP_ENV": "production"},
        {"APP_ENV": "production", "ALLOWED_ORIGINS": "http://x.example.com"},
        {
            "APP_ENV": "production",
            "ALLOWED_ORIGINS": "https://x.example.com",
            "AUTH_COOKIE_SECURE": "false",
        },
        {"ALLOWED_ORIGINS": "*"},
        {"ALLOWED_ORIGINS": "null"},
        {"ALLOWED_ORIGINS": "https://x.example.com/admin"},
        {"ALLOWED_ORIGINS": "ftp://x.example.com"},
        {"ALLOWED_ORIGINS": " , "},
        {"AUTH_COOKIE_SAMESITE": "none"},
        {"AUTH_COOKIE_SECURE": "maybe"},
        {"AUTH_COOKIE_NAME": "__Host-cm_session"},
        {"AUTH_COOKIE_NAME": "bad name;"},
        {"AUTH_SESSION_IDLE_TIMEOUT_MINUTES": "0"},
        {"AUTH_SESSION_IDLE_TIMEOUT_MINUTES": "abc"},
        {
            "AUTH_SESSION_IDLE_TIMEOUT_MINUTES": "121",
            "AUTH_SESSION_ABSOLUTE_TIMEOUT_HOURS": "2",
        },
        {"AUTH_LOGIN_MAX_ATTEMPTS_PER_ACCOUNT": "-1"},
    ],
)
def test_invalid_or_insecure_configuration_is_rejected(
    environ: dict[str, str],
) -> None:
    with pytest.raises(ConfigurationError):
        Settings.from_env(environ)


def test_strict_samesite_is_configurable() -> None:
    settings = Settings.from_env({"AUTH_COOKIE_SAMESITE": "Strict"})

    assert settings.session_cookie_samesite == "strict"
