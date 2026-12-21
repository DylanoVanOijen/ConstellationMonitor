import logging
from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from argon2 import PasswordHasher
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.dependencies import (
    get_current_user,
    get_login_rate_limiter,
    verify_csrf,
)
from app.auth.rate_limit import LoginRateLimiter
from app.auth.sessions import (
    AuthenticatedUser,
    create_session,
    derive_csrf_token,
    hash_session_token,
    revoke_all_user_sessions,
    utc_now,
)
from app.auth.users import create_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.user import User, UserSession


ORIGIN = "http://localhost:3000"
EMAIL = "admin@example.com"
PASSWORD = "correct horse battery staple"
COOKIE_NAME = "cm_session"


def build_settings(**overrides: str) -> Settings:
    environ = {
        "APP_ENV": "test",
        "AUTH_LOGIN_MAX_ATTEMPTS_PER_ACCOUNT": "3",
        "AUTH_LOGIN_MAX_ATTEMPTS_PER_IP": "5",
        "AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS": "900",
    }
    environ.update(overrides)
    return Settings.from_env(environ)


def install_settings(settings: Settings) -> None:
    limiter = LoginRateLimiter(
        max_attempts_per_account=settings.login_max_attempts_per_account,
        max_attempts_per_ip=settings.login_max_attempts_per_ip,
        window_seconds=settings.login_rate_limit_window_seconds,
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_login_rate_limiter] = lambda: limiter


@pytest.fixture
def auth_client(client: TestClient) -> Iterator[TestClient]:
    install_settings(build_settings())
    yield client
    app.dependency_overrides.pop(get_settings, None)
    app.dependency_overrides.pop(get_login_rate_limiter, None)


@pytest.fixture
def admin(test_database: sessionmaker[Session]) -> int:
    with test_database() as db:
        user = create_user(db, email=EMAIL, password=PASSWORD)
        db.commit()
        return user.id


def login(
    client: TestClient,
    email: str = EMAIL,
    password: str = PASSWORD,
    origin: str | None = ORIGIN,
):
    headers = {"Origin": origin} if origin is not None else {}
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers=headers,
    )


def logout(client: TestClient, csrf_token: str | None, origin: str = ORIGIN):
    headers = {"Origin": origin}
    if csrf_token is not None:
        headers["X-CSRF-Token"] = csrf_token
    return client.post("/api/auth/logout", headers=headers)


def get_session_rows(
    test_database: sessionmaker[Session],
) -> list[UserSession]:
    with test_database() as db:
        return list(db.scalars(select(UserSession).order_by(UserSession.id)))


# --- Login ------------------------------------------------------------------


def test_login_with_correct_credentials_creates_session(
    auth_client: TestClient,
    admin: int,
) -> None:
    response = login(auth_client)

    assert response.status_code == 200
    body = response.json()
    assert body["user"] == {"id": admin, "email": EMAIL, "role": "admin"}
    assert body["csrf_token"]
    assert response.headers["cache-control"] == "no-store"
    assert auth_client.cookies.get(COOKIE_NAME)


def test_login_normalizes_email(
    auth_client: TestClient,
    admin: int,
) -> None:
    response = login(auth_client, email="  ADMIN@Example.com ")

    assert response.status_code == 200


def test_login_stores_only_token_hash(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    response = login(auth_client)
    token = auth_client.cookies.get(COOKIE_NAME)

    rows = get_session_rows(test_database)
    assert len(rows) == 1
    assert rows[0].user_id == admin
    assert rows[0].token_hash == hash_session_token(token)
    assert rows[0].token_hash != token
    assert response.json()["csrf_token"] == derive_csrf_token(token)


def test_login_sets_absolute_and_idle_expiry(
    auth_client: TestClient,
    admin: int,
) -> None:
    response = login(auth_client)

    body = response.json()
    expires_at = datetime.fromisoformat(body["expires_at"])
    idle_expires_at = datetime.fromisoformat(body["idle_expires_at"])
    now = utc_now()
    assert timedelta(hours=11, minutes=59) < expires_at - now <= timedelta(
        hours=12
    )
    assert timedelta(minutes=29) < idle_expires_at - now <= timedelta(
        minutes=30
    )


def test_login_with_wrong_password_and_unknown_email_look_identical(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    wrong_password = login(auth_client, password="wrong password!!")
    unknown_email = login(auth_client, email="nobody@example.com")

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json() == {
        "detail": "Invalid email or password"
    }
    assert "set-cookie" not in wrong_password.headers
    assert get_session_rows(test_database) == []


def test_login_rejects_inactive_user(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    with test_database() as db:
        db.get(User, admin).is_active = False
        db.commit()

    response = login(auth_client)

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_login_rejects_unknown_fields(
    auth_client: TestClient,
    admin: int,
) -> None:
    response = auth_client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": PASSWORD, "role": "admin"},
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 422


def test_login_upgrades_outdated_password_hash(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    weak_hash = PasswordHasher(time_cost=1, memory_cost=8192).hash(PASSWORD)
    with test_database() as db:
        db.get(User, admin).password_hash = weak_hash
        db.commit()

    assert login(auth_client).status_code == 200

    with test_database() as db:
        new_hash = db.get(User, admin).password_hash
    assert new_hash != weak_hash
    assert new_hash.startswith("$argon2id$")


def test_login_revokes_previously_presented_session(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)
    first_token = auth_client.cookies.get(COOKIE_NAME)

    login(auth_client)
    second_token = auth_client.cookies.get(COOKIE_NAME)

    assert first_token != second_token
    rows = get_session_rows(test_database)
    assert len(rows) == 2
    assert rows[0].revoked_at is not None
    assert rows[1].revoked_at is None


def test_login_never_adopts_unknown_session_token(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    planted_token = "attacker-chosen-token"
    auth_client.cookies.set(COOKIE_NAME, planted_token)

    response = login(auth_client)

    issued_token = response.cookies.get(COOKIE_NAME)
    assert issued_token and issued_token != planted_token
    rows = get_session_rows(test_database)
    assert [row.token_hash for row in rows] == [
        hash_session_token(issued_token)
    ]


def test_login_does_not_log_secrets(
    auth_client: TestClient,
    admin: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        login(auth_client, password="wrong password!!")
        login(auth_client)

    token = auth_client.cookies.get(COOKIE_NAME)
    assert PASSWORD not in caplog.text
    assert "wrong password!!" not in caplog.text
    assert token not in caplog.text


# --- Origin validation ------------------------------------------------------


@pytest.mark.parametrize(
    "origin",
    [None, "https://evil.example.com", "null", "http://localhost:3001"],
)
def test_login_rejects_missing_or_foreign_origin(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
    origin: str | None,
) -> None:
    response = login(auth_client, origin=origin)

    assert response.status_code == 403
    assert response.json() == {"detail": "Origin not allowed"}
    assert get_session_rows(test_database) == []


def test_login_origin_check_runs_before_body_validation(
    auth_client: TestClient,
) -> None:
    response = auth_client.post(
        "/api/auth/login",
        json={"unexpected": True},
        headers={"Origin": "https://evil.example.com"},
    )

    assert response.status_code == 403


def test_logout_rejects_foreign_origin(
    auth_client: TestClient,
    admin: int,
) -> None:
    csrf_token = login(auth_client).json()["csrf_token"]

    response = logout(auth_client, csrf_token, origin="https://evil.example")

    assert response.status_code == 403
    assert auth_client.get("/api/auth/me").status_code == 200


# --- Session verification ---------------------------------------------------


def test_me_requires_session(auth_client: TestClient) -> None:
    response = auth_client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


def test_me_rejects_unknown_token(auth_client: TestClient) -> None:
    auth_client.cookies.set(COOKIE_NAME, "forged-token")

    assert auth_client.get("/api/auth/me").status_code == 401


def test_me_returns_current_user_and_csrf_token(
    auth_client: TestClient,
    admin: int,
) -> None:
    login_body = login(auth_client).json()

    response = auth_client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["user"] == login_body["user"]
    assert response.json()["csrf_token"] == login_body["csrf_token"]


def test_me_rejects_deactivated_user(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)
    with test_database() as db:
        db.get(User, admin).is_active = False
        db.commit()

    assert auth_client.get("/api/auth/me").status_code == 401


# --- Idle and absolute timeout ----------------------------------------------


def shift_session(
    test_database: sessionmaker[Session],
    *,
    last_seen_delta: timedelta = timedelta(0),
    created_delta: timedelta | None = None,
    expires_delta: timedelta | None = None,
) -> None:
    now = utc_now()
    with test_database() as db:
        row = db.scalars(select(UserSession)).one()
        row.last_seen_at = now - last_seen_delta
        if created_delta is not None:
            row.created_at = now - created_delta
        if expires_delta is not None:
            row.expires_at = now + expires_delta
        db.commit()


def test_idle_session_expires(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)
    shift_session(test_database, last_seen_delta=timedelta(minutes=31))

    assert auth_client.get("/api/auth/me").status_code == 401
    assert get_session_rows(test_database)[0].revoked_at is not None


def test_activity_slides_idle_timeout(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)
    shift_session(test_database, last_seen_delta=timedelta(minutes=29))

    assert auth_client.get("/api/auth/me").status_code == 200

    row = get_session_rows(test_database)[0]
    last_seen_at = row.last_seen_at.replace(tzinfo=None)
    assert utc_now().replace(tzinfo=None) - last_seen_at < timedelta(
        minutes=1
    )


def test_absolute_timeout_applies_despite_activity(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)
    shift_session(
        test_database,
        created_delta=timedelta(hours=13),
        expires_delta=-timedelta(seconds=1),
    )

    assert auth_client.get("/api/auth/me").status_code == 401


def test_timeouts_are_configurable(
    client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    install_settings(build_settings(AUTH_SESSION_IDLE_TIMEOUT_MINUTES="5"))
    try:
        login(client)
        shift_session(test_database, last_seen_delta=timedelta(minutes=6))

        assert client.get("/api/auth/me").status_code == 401
    finally:
        app.dependency_overrides.pop(get_settings, None)
        app.dependency_overrides.pop(get_login_rate_limiter, None)


# --- Logout, CSRF and revocation --------------------------------------------


def test_logout_requires_csrf_token(
    auth_client: TestClient,
    admin: int,
) -> None:
    login(auth_client)

    missing = logout(auth_client, None)
    wrong = logout(auth_client, "0" * 64)

    assert missing.status_code == 403
    assert wrong.status_code == 403
    assert missing.json() == {"detail": "Invalid CSRF token"}
    assert auth_client.get("/api/auth/me").status_code == 200


def test_csrf_token_of_other_session_is_rejected(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)
    with test_database() as db:
        other_token, _ = create_session(
            db, db.get(User, admin), build_settings()
        )
        db.commit()

    response = logout(auth_client, derive_csrf_token(other_token))

    assert response.status_code == 403


def test_logout_revokes_session_and_clears_cookie(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    csrf_token = login(auth_client).json()["csrf_token"]
    token = auth_client.cookies.get(COOKIE_NAME)

    response = logout(auth_client, csrf_token)

    assert response.status_code == 204
    set_cookie = response.headers["set-cookie"]
    assert set_cookie.startswith(f"{COOKIE_NAME}=")
    assert "Max-Age=0" in set_cookie
    assert get_session_rows(test_database)[0].revoked_at is not None

    # Replaying the old cookie must not work after logout.
    auth_client.cookies.set(COOKIE_NAME, token)
    assert auth_client.get("/api/auth/me").status_code == 401


def test_logout_without_session_only_clears_cookie(
    auth_client: TestClient,
) -> None:
    response = logout(auth_client, None)

    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]


def test_revoking_all_user_sessions_invalidates_them(
    auth_client: TestClient,
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    login(auth_client)

    with test_database() as db:
        assert revoke_all_user_sessions(db, admin) == 1
        db.commit()

    assert auth_client.get("/api/auth/me").status_code == 401


# --- Rate limiting ----------------------------------------------------------


def test_login_is_rate_limited_per_account(
    auth_client: TestClient,
    admin: int,
) -> None:
    for _ in range(3):
        assert login(auth_client, password="wrong password!!").status_code == 401

    response = login(auth_client)

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert "set-cookie" not in response.headers


def test_login_is_rate_limited_per_ip(
    auth_client: TestClient,
    admin: int,
) -> None:
    for index in range(5):
        login(auth_client, email=f"user{index}@example.com")

    assert login(auth_client).status_code == 429


def test_successful_login_resets_account_counter(
    auth_client: TestClient,
    admin: int,
) -> None:
    for _ in range(2):
        login(auth_client, password="wrong password!!")
    assert login(auth_client).status_code == 200

    for _ in range(2):
        login(auth_client, password="wrong password!!")

    assert login(auth_client).status_code == 200


def test_rejected_origin_does_not_count_towards_rate_limit(
    auth_client: TestClient,
    admin: int,
) -> None:
    for _ in range(5):
        login(auth_client, origin="https://evil.example.com")

    assert login(auth_client).status_code == 200


# --- Cookie attributes ------------------------------------------------------


def test_development_cookie_attributes(
    auth_client: TestClient,
    admin: int,
) -> None:
    set_cookie = login(auth_client).headers["set-cookie"]
    attributes = {part.strip().lower() for part in set_cookie.split(";")}

    assert set_cookie.startswith(f"{COOKIE_NAME}=")
    assert "httponly" in attributes
    assert "samesite=lax" in attributes
    assert "path=/" in attributes
    assert "secure" not in attributes
    assert not any(part.startswith("domain=") for part in attributes)
    assert not any(part.startswith("max-age=") for part in attributes)


def test_production_cookie_attributes(
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    install_settings(build_settings(
        APP_ENV="production",
        ALLOWED_ORIGINS="https://monitor.example.com",
        AUTH_COOKIE_SAMESITE="strict",
    ))
    try:
        with TestClient(app, base_url="https://testserver") as client:
            response = login(client, origin="https://monitor.example.com")
            me = client.get("/api/auth/me")
    finally:
        app.dependency_overrides.pop(get_settings, None)
        app.dependency_overrides.pop(get_login_rate_limiter, None)

    set_cookie = response.headers["set-cookie"]
    attributes = {part.strip().lower() for part in set_cookie.split(";")}

    assert response.status_code == 200
    assert set_cookie.startswith("__Host-cm_session=")
    assert {"httponly", "secure", "samesite=strict", "path=/"} <= attributes
    assert not any(part.startswith("domain=") for part in attributes)
    assert me.status_code == 200


# --- Compatibility with existing handlers -----------------------------------


def test_auth_dependencies_compose_with_transactional_handlers(
    test_database: sessionmaker[Session],
    admin: int,
) -> None:
    """Handlers that use ``with db.begin():`` must keep working.

    Phase 3.3E.3 adds these dependencies to the existing endpoints, which
    open their own transaction on the same request-scoped session.
    """
    settings = build_settings()
    probe_app = FastAPI()
    probe_app.dependency_overrides[get_db] = app.dependency_overrides[get_db]
    probe_app.dependency_overrides[get_settings] = lambda: settings

    @probe_app.post("/probe", dependencies=[Depends(verify_csrf)])
    def probe(
        user: AuthenticatedUser = Depends(get_current_user),
        db: Session = Depends(get_db),
    ):
        with db.begin():
            count = len(db.scalars(select(User.id)).all())
        return {"user_id": user.id, "users": count}

    with test_database() as db:
        token, _ = create_session(db, db.get(User, admin), settings)
        db.commit()

    with TestClient(probe_app) as client:
        client.cookies.set(COOKIE_NAME, token)
        ok = client.post(
            "/probe",
            headers={"X-CSRF-Token": derive_csrf_token(token)},
        )
        no_csrf = client.post("/probe")
        client.cookies.clear()
        anonymous = client.post("/probe")

    assert ok.status_code == 200
    assert ok.json() == {"user_id": admin, "users": 1}
    assert no_csrf.status_code == 403
    assert anonymous.status_code == 401


def test_public_endpoints_remain_anonymous(auth_client: TestClient) -> None:
    assert auth_client.get("/api/constellations").status_code == 200
    assert auth_client.get("/api/health").status_code == 200


# --- Redaction of sensitive input in errors and logs ------------------------


SECRET_MARKER = "Sup3rSecretMarker"


def _long_password() -> str:
    return SECRET_MARKER * 100  # > 1024 characters


@pytest.mark.parametrize(
    "request_kwargs",
    [
        pytest.param(
            {"json": {"email": EMAIL, "password": _long_password()}},
            id="password-too-long",
        ),
        pytest.param(
            {"json": {"email": EMAIL, "password": "", "x": SECRET_MARKER}},
            id="extra-field",
        ),
        pytest.param(
            {"json": {"password": SECRET_MARKER}},
            id="missing-email-echoes-body",
        ),
        pytest.param(
            {"json": {"email": SECRET_MARKER}},
            id="missing-password",
        ),
        pytest.param(
            {"json": [EMAIL, SECRET_MARKER]},
            id="body-not-an-object",
        ),
        pytest.param(
            {"data": {"email": EMAIL, "password": SECRET_MARKER}},
            id="form-encoded-body",
        ),
        pytest.param(
            {
                "content": f'{{"email": "{EMAIL}", "password": '
                f'"{SECRET_MARKER}"',
                "headers": {"Content-Type": "application/json"},
            },
            id="malformed-json",
        ),
    ],
)
def test_login_validation_errors_never_echo_input(
    auth_client: TestClient,
    admin: int,
    caplog: pytest.LogCaptureFixture,
    request_kwargs: dict,
) -> None:
    headers = {"Origin": ORIGIN, **request_kwargs.pop("headers", {})}

    with caplog.at_level(logging.DEBUG):
        response = auth_client.post(
            "/api/auth/login",
            headers=headers,
            **request_kwargs,
        )

    assert response.status_code == 422
    assert SECRET_MARKER not in response.text
    assert response.headers["cache-control"] == "no-store"
    errors = response.json()["detail"]
    assert errors
    for error in errors:
        assert set(error) == {"type", "loc", "msg"}
    assert SECRET_MARKER not in caplog.text


def test_password_too_long_reports_location_without_value(
    auth_client: TestClient,
) -> None:
    response = auth_client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": _long_password()},
        headers={"Origin": ORIGIN},
    )

    assert response.json() == {
        "detail": [
            {
                "type": "string_too_long",
                "loc": ["body", "password"],
                "msg": "String should have at most 1024 characters",
            }
        ]
    }


def test_auth_error_responses_never_contain_password(
    auth_client: TestClient,
    admin: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        responses = [
            login(auth_client, origin="https://evil.example.com",
                  password=SECRET_MARKER),
            *[
                login(auth_client, password=SECRET_MARKER)
                for _ in range(4)
            ],
        ]

    assert [r.status_code for r in responses] == [403, 401, 401, 401, 429]
    for response in responses:
        assert SECRET_MARKER not in response.text
        assert SECRET_MARKER not in str(response.headers)
    assert SECRET_MARKER not in caplog.text


def test_full_session_flow_does_not_log_secrets(
    auth_client: TestClient,
    admin: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        login_response = login(auth_client)
        token = auth_client.cookies.get(COOKIE_NAME)
        csrf_token = login_response.json()["csrf_token"]
        auth_client.get("/api/auth/me")
        logout(auth_client, "0" * 64)
        logout(auth_client, csrf_token)

    logged = caplog.text
    assert "Login succeeded" in logged
    for secret in (PASSWORD, token, csrf_token, hash_session_token(token)):
        assert secret not in logged


def test_in_memory_rate_limiter_warns_in_production(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.auth import dependencies

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://monitor.example.com")
    get_settings.cache_clear()
    dependencies._build_login_rate_limiter.cache_clear()
    try:
        with caplog.at_level(logging.WARNING, logger="app.auth"):
            dependencies.get_login_rate_limiter()
    finally:
        get_settings.cache_clear()
        dependencies._build_login_rate_limiter.cache_clear()

    assert "not shared between worker processes" in caplog.text
