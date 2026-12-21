"""Tests for production hardening: CORS, security headers, API docs, config."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app.config import ConfigurationError, Settings
from app.database import build_database_url
from app.main import CORS_ALLOWED_HEADERS, CORS_ALLOWED_METHODS, app
from app.security_headers import API_CONTENT_SECURITY_POLICY

ALLOWED_ORIGIN = "http://localhost:3000"
EVIL_ORIGIN = "https://evil.example"
BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def plain_client():
    return TestClient(app)


def preflight(client, *, origin=ALLOWED_ORIGIN, method="POST", headers=None):
    request_headers = {
        "Origin": origin,
        "Access-Control-Request-Method": method,
    }
    if headers:
        request_headers["Access-Control-Request-Headers"] = headers
    return client.options("/api/constellations", headers=request_headers)


# --- CORS -------------------------------------------------------------------


def test_cors_configuration_is_explicit():
    assert set(CORS_ALLOWED_METHODS) == {"GET", "POST", "PATCH"}
    assert set(CORS_ALLOWED_HEADERS) == {"Content-Type", "X-CSRF-Token"}
    assert "*" not in CORS_ALLOWED_METHODS
    assert "*" not in CORS_ALLOWED_HEADERS


@pytest.mark.parametrize("method", ["POST", "PATCH", "GET"])
def test_preflight_from_allowed_origin_succeeds(plain_client, method):
    response = preflight(
        plain_client, method=method, headers="content-type,x-csrf-token"
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "x-csrf-token" in allowed_headers
    assert "content-type" in allowed_headers


@pytest.mark.parametrize("method", ["DELETE", "PUT"])
def test_preflight_rejects_unused_methods(plain_client, method):
    response = preflight(plain_client, method=method)

    assert response.status_code == 400
    allowed_methods = response.headers["access-control-allow-methods"]
    assert method not in allowed_methods


def test_preflight_rejects_unlisted_header(plain_client):
    response = preflight(plain_client, headers="content-type,x-evil-header")

    assert response.status_code == 400


def test_preflight_rejects_unknown_origin(plain_client):
    response = preflight(
        plain_client, origin=EVIL_ORIGIN, headers="content-type,x-csrf-token"
    )

    assert response.status_code == 400
    # Without a matching Access-Control-Allow-Origin the browser blocks the
    # request. (Starlette always adds Allow-Credentials; harmless on its own.)
    assert "access-control-allow-origin" not in response.headers


def test_simple_get_echoes_only_allowed_origin(plain_client):
    allowed = plain_client.get("/", headers={"Origin": ALLOWED_ORIGIN})
    evil = plain_client.get("/", headers={"Origin": EVIL_ORIGIN})

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert evil.status_code == 200  # public GET remains reachable
    assert "access-control-allow-origin" not in evil.headers


# --- Security headers -------------------------------------------------------

BASELINE_HEADERS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "x-frame-options": "DENY",
    "cross-origin-opener-policy": "same-origin",
}


def assert_security_headers(response):
    for name, value in BASELINE_HEADERS.items():
        assert response.headers.get(name) == value, name
    assert response.headers["content-security-policy"] == API_CONTENT_SECURITY_POLICY


def test_api_csp_is_strict():
    assert "default-src 'none'" in API_CONTENT_SECURITY_POLICY
    assert "frame-ancestors 'none'" in API_CONTENT_SECURITY_POLICY
    assert "unsafe-inline" not in API_CONTENT_SECURITY_POLICY
    assert "unsafe-eval" not in API_CONTENT_SECURITY_POLICY


@pytest.mark.parametrize(
    "request_args",
    [
        ("GET", "/", {}),
        ("GET", "/does-not-exist", {}),
        ("POST", "/api/constellations", {"json": {}}),
        ("GET", "/api/auth/me", {}),
        (
            "OPTIONS",
            "/api/constellations",
            {
                "headers": {
                    "Origin": ALLOWED_ORIGIN,
                    "Access-Control-Request-Method": "POST",
                }
            },
        ),
        (
            "OPTIONS",
            "/api/constellations",
            {
                "headers": {
                    "Origin": EVIL_ORIGIN,
                    "Access-Control-Request-Method": "POST",
                }
            },
        ),
    ],
    ids=["root", "404", "401-mutation", "401-me", "preflight-ok", "preflight-denied"],
)
def test_security_headers_on_every_response(plain_client, request_args):
    method, path, kwargs = request_args
    response = plain_client.request(method, path, **kwargs)

    assert_security_headers(response)


def test_no_hsts_outside_production(plain_client):
    response = plain_client.get("/")

    assert "strict-transport-security" not in response.headers


def test_docs_available_in_development_without_strict_csp(plain_client):
    for path in ("/docs", "/redoc"):
        response = plain_client.get(path)
        assert response.status_code == 200
        # Swagger UI / ReDoc load inline scripts; the strict API CSP would
        # break them, so docs only get the baseline headers.
        assert "content-security-policy" not in response.headers
        assert response.headers["x-content-type-options"] == "nosniff"

    openapi = plain_client.get("/openapi.json")
    assert openapi.status_code == 200
    assert openapi.headers["content-security-policy"] == API_CONTENT_SECURITY_POLICY


# --- Production app (subprocess: settings are read at import time) ----------

PRODUCTION_PROBE = r"""
import json, logging
logging.disable(logging.CRITICAL)
from fastapi.testclient import TestClient
from app.database import engine
from app.main import app
client = TestClient(app, base_url="https://testserver")
result = {
    "docs": [client.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")],
    "root": client.get("/").status_code,
    "hsts": client.get("/").headers.get("strict-transport-security"),
    "hide_parameters": engine.hide_parameters,
    "preflight_evil": client.options(
        "/api/constellations",
        headers={"Origin": "http://localhost:3000",
                 "Access-Control-Request-Method": "POST"},
    ).status_code,
}
print("RESULT=" + json.dumps(result))
"""


def run_app_probe(extra_env, code=PRODUCTION_PROBE):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("APP_", "ALLOWED_", "AUTH_", "API_DOCS", "SECURITY_"))
    }
    env.setdefault("DB_PASSWORD", "probe-password-not-used-for-connections")
    env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def parse_probe(completed):
    assert completed.returncode == 0, completed.stderr[-2000:]
    line = next(
        line for line in completed.stdout.splitlines() if line.startswith("RESULT=")
    )
    return json.loads(line.removeprefix("RESULT="))


def test_production_app_disables_docs_and_enables_hsts():
    result = parse_probe(
        run_app_probe(
            {
                "APP_ENV": "production",
                "ALLOWED_ORIGINS": "https://monitor.example.com",
            }
        )
    )

    assert result["docs"] == [404, 404, 404]
    assert result["root"] == 200
    assert result["hsts"] == "max-age=31536000"
    assert result["hide_parameters"] is True
    # The development origin is not trusted in production.
    assert result["preflight_evil"] == 400


def test_production_docs_can_be_enabled_explicitly():
    result = parse_probe(
        run_app_probe(
            {
                "APP_ENV": "production",
                "ALLOWED_ORIGINS": "https://monitor.example.com",
                "API_DOCS_ENABLED": "true",
            }
        )
    )

    assert result["docs"] == [200, 200, 200]


def test_production_app_refuses_to_start_without_allowed_origins():
    completed = run_app_probe({"APP_ENV": "production"})

    assert completed.returncode != 0
    assert "ConfigurationError" in completed.stderr
    assert "ALLOWED_ORIGINS" in completed.stderr


def test_app_refuses_to_start_without_database_password():
    # app.database itself (app.main would load the local .env file).
    env_code = "import app.database"
    completed = subprocess.run(
        [sys.executable, "-c", env_code],
        cwd=BACKEND_DIR,
        env={k: v for k, v in os.environ.items() if k != "DB_PASSWORD"},
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert completed.returncode != 0
    assert "DB_PASSWORD" in completed.stderr


# --- Settings units ---------------------------------------------------------


def test_development_defaults():
    settings = Settings.from_env({})

    assert settings.api_docs_enabled is True
    assert settings.hsts_max_age_seconds == 0
    assert (settings.db_host, settings.db_port) == ("localhost", 5432)
    assert settings.db_name == "constellation_monitor"
    assert settings.db_user == "constellation"
    assert settings.db_sslmode is None


def test_production_defaults():
    settings = Settings.from_env(
        {"APP_ENV": "production", "ALLOWED_ORIGINS": "https://monitor.example.com"}
    )

    assert settings.api_docs_enabled is False
    assert settings.hsts_max_age_seconds == 31_536_000
    assert settings.session_cookie_secure is True


def test_hsts_can_be_configured_and_disabled():
    base = {"APP_ENV": "production", "ALLOWED_ORIGINS": "https://monitor.example.com"}

    assert Settings.from_env(
        {**base, "SECURITY_HSTS_MAX_AGE_SECONDS": "300"}
    ).hsts_max_age_seconds == 300
    assert Settings.from_env(
        {**base, "SECURITY_HSTS_MAX_AGE_SECONDS": "0"}
    ).hsts_max_age_seconds == 0


@pytest.mark.parametrize(
    "environ",
    [
        {"SECURITY_HSTS_MAX_AGE_SECONDS": "-1"},
        {"SECURITY_HSTS_MAX_AGE_SECONDS": "a year"},
        {"API_DOCS_ENABLED": "perhaps"},
        {"DB_PORT": "0"},
        {"DB_PORT": "postgres"},
        {"DB_SSLMODE": "sometimes"},
    ],
)
def test_invalid_hardening_settings_are_rejected(environ):
    with pytest.raises(ConfigurationError):
        Settings.from_env(environ)


@pytest.mark.parametrize("sslmode", ["require", "verify-full", "VERIFY-CA"])
def test_valid_sslmodes_are_accepted(sslmode):
    assert Settings.from_env({"DB_SSLMODE": sslmode}).db_sslmode == sslmode.lower()


def test_database_url_escapes_password_and_adds_sslmode():
    settings = Settings.from_env(
        {
            "DB_HOST": "db.internal",
            "DB_PORT": "6543",
            "DB_NAME": "monitor",
            "DB_USER": "app_user",
            "DB_SSLMODE": "verify-full",
        }
    )
    password = "p@ss:w/rd#?%&"

    url = build_database_url(settings, password)
    reparsed = make_url(url.render_as_string(hide_password=False))

    assert reparsed.password == password
    assert reparsed.host == "db.internal"
    assert reparsed.port == 6543
    assert reparsed.database == "monitor"
    assert reparsed.username == "app_user"
    assert reparsed.query == {"sslmode": "verify-full"}
    assert password not in str(url)  # repr/str masks the password


def test_database_url_without_sslmode_has_no_query():
    url = build_database_url(Settings.from_env({}), "secret")

    assert dict(url.query) == {}
