"""Credential protection in the ingestion layer and safe 422 responses.

No database is needed except for the 422 test against the real app,
which uses the SQLite ``client`` fixture from conftest.py.
"""

import logging

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.ingestion.redaction import (
    REDACTED,
    RedactingFilter,
    find_sensitive_keys,
    find_sensitive_values,
    get_ingestion_logger,
    is_sensitive_key,
    redact_headers,
    redact_mapping,
    redact_sensitive_text,
    redact_url,
)
from app.main import app as real_app
from app.schemas.ingestion import ExternalDataSourceCreate, ImportRunCreate
from app.validation_errors import (
    request_validation_error_handler,
    safe_validation_error_details,
)


SECRET = "S3cr3tValue42"


# --- Text redaction ---------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        # Authorization header, every scheme, whole value
        f"Authorization: Token {SECRET}",
        f"Authorization: Bearer {SECRET}",
        f"authorization: Basic {SECRET}==",
        f"Proxy-Authorization: Digest username=x, response={SECRET}",
        f"request failed\nAuthorization: Token {SECRET}\nAccept: */*",
        # Cookie headers, every cookie
        f"Cookie: a=1; chocolatechip={SECRET}; b=2",
        f"Set-Cookie: spacetrack_csrf_cookie={SECRET}; Path=/; HttpOnly",
        # Other header names
        f"X-API-Key: {SECRET}",
        f"x-csrf-token: {SECRET}",
        # Quoted JSON / Python dict keys
        f'{{"password": "{SECRET}"}}',
        f"{{'token': '{SECRET}'}}",
        f'{{"identity": "alice", "password": "{SECRET}"}}',
        f'{{"api_key":"{SECRET}"}}',
        # Compound key names
        f"spacetrack_password={SECRET}",
        f"secret_key={SECRET}",
        f"sessionid={SECRET}",
        f"csrftoken={SECRET}",
        f"client_secret: {SECRET}",
        f"X_ACCESS_KEY={SECRET}",
        # Query strings and form bodies
        f"POST /ajaxauth/login identity=alice&password={SECRET}",
        f"GET https://example.org/x?api_key={SECRET}&page=2",
        # URL user info
        f"https://alice:{SECRET}@example.org/api",
        f"connect to postgresql://user:{SECRET}@db:5432/x failed",
        # Bare tokens
        f"got Bearer {SECRET}abcdef from cache",
        "token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NSJ9.c2lnbmF0dXJlMTIz",
    ],
)
def test_text_redaction_removes_credentials(text: str) -> None:
    redacted = redact_sensitive_text(text)
    assert SECRET not in redacted
    assert "eyJzdWIiOiIxMjM0NSJ9" not in redacted
    assert REDACTED in redacted


def test_text_redaction_keeps_identity_out_of_login_errors() -> None:
    redacted = redact_sensitive_text("identity=alice&password=x")
    assert "alice" not in redacted


@pytest.mark.parametrize(
    "text",
    [
        "HTTP 503 from upstream",
        "Import run 7 cannot change from status 'failed' to 'running'",
        "payload contains a non-finite number at MEAN_MOTION",
        "GET https://ll.thespacedevs.com/2.3.0/launches/?limit=100 returned 429",
        "error_category=rate_limit records_received=10",
    ],
)
def test_text_redaction_keeps_ordinary_text(text: str) -> None:
    assert redact_sensitive_text(text) == text


def test_text_redaction_is_idempotent_and_caps_length() -> None:
    once = redact_sensitive_text(f"Authorization: Token {SECRET}")
    assert redact_sensitive_text(once) == once
    assert once == "Authorization: [REDACTED]"
    assert len(redact_sensitive_text("x" * 5000)) == 2000


# --- Structured redaction ---------------------------------------------------


@pytest.mark.parametrize(
    "key",
    [
        "password", "spacetrack_password", "secret_key", "access_key",
        "passphrase", "session", "sessionid", "csrf", "x-csrf-token",
        "bearer", "Authorization", "Cookie", "api_key", "apiKey", "key",
        "identity", "username", "client_secret", "refresh-token",
    ],
)
def test_sensitive_keys(key: str) -> None:
    assert is_sensitive_key(key)


@pytest.mark.parametrize(
    "key",
    ["page_size", "rate_limit_per_hour", "author", "endpoint", "norad_cat_id",
     "keyword", "monkey"],
)
def test_ordinary_keys(key: str) -> None:
    assert not is_sensitive_key(key)


def test_redact_mapping_replaces_sensitive_values_at_any_depth() -> None:
    data = {
        "detail": "login failed",
        "request": {
            "headers": {"Authorization": f"Token {SECRET}", "Accept": "json"},
            "url": f"https://alice:{SECRET}@example.org/x?password={SECRET}&q=1",
            "body": [{"identity": "alice", "password": SECRET}],
        },
    }
    redacted = redact_mapping(data)
    assert SECRET not in repr(redacted)
    assert "alice" not in repr(redacted)
    assert redacted["request"]["headers"]["Accept"] == "json"
    assert redacted["detail"] == "login failed"
    assert data["request"]["body"][0]["password"] == SECRET  # input untouched


def test_redact_headers() -> None:
    headers = {
        "Authorization": f"Token {SECRET}",
        "Cookie": f"session={SECRET}",
        "X-Api-Key": SECRET,
        "User-Agent": "constellation-monitor",
    }
    redacted = redact_headers(headers)
    assert SECRET not in repr(redacted)
    assert redacted["User-Agent"] == "constellation-monitor"


def test_redact_url() -> None:
    assert (
        redact_url(f"https://alice:{SECRET}@example.org/a?token={SECRET}&q=1")
        == "https://[REDACTED]@example.org/a?token=[REDACTED]&q=1"
    )
    harmless = "https://example.org/a?q=a%20b&page=2"
    assert redact_url(harmless) == harmless


def test_value_scanning_finds_embedded_credentials() -> None:
    assert find_sensitive_values({"endpoint": f"https://u:{SECRET}@h/x"}) == [
        "endpoint"
    ]
    assert find_sensitive_values({"note": f"Bearer {SECRET}abc"}) == ["note"]
    assert find_sensitive_values({"url": "https://h/x?q=a%20b"}) == []
    assert find_sensitive_keys({"a": {"sessionid": 1}}) == ["a.sessionid"]


@pytest.mark.parametrize(
    "parameters",
    [
        {"spacetrack_password": "x"},
        {"secret_key": "x"},
        {"session": "x"},
        {"nested": [{"csrf": "x"}]},
        {"endpoint": f"https://alice:{SECRET}@example.org"},
        {"header": f"Bearer {SECRET}abc"},
    ],
)
def test_parameters_with_credentials_are_rejected(parameters) -> None:
    with pytest.raises(ValidationError) as exc_info:
        ImportRunCreate(trigger_type="manual", parameters=parameters)
    assert SECRET not in str(exc_info.value)


def test_validation_error_text_hides_input() -> None:
    with pytest.raises(ValidationError) as exc_info:
        ExternalDataSourceCreate(
            key="k", name="N", configuration={"password": SECRET}
        )
    assert SECRET not in str(exc_info.value)
    # The structured errors only lose the input when asked explicitly:
    # that is what the API handler and the services do.
    assert SECRET not in repr(exc_info.value.errors(include_input=False))


# --- Logging ----------------------------------------------------------------


def test_ingestion_logger_has_a_single_redacting_filter() -> None:
    logger = get_ingestion_logger()
    get_ingestion_logger()
    assert sum(isinstance(f, RedactingFilter) for f in logger.filters) == 1


def test_log_messages_and_arguments_are_redacted(caplog) -> None:
    logger = get_ingestion_logger()
    caplog.set_level(logging.INFO, logger="app.ingestion")

    logger.warning("Login failed: %s", f"password={SECRET}")
    logger.info("Headers: %s", {"Authorization": f"Token {SECRET}"})

    text = "\n".join(record.getMessage() for record in caplog.records)
    assert SECRET not in text
    assert text.count(REDACTED) == 2


def test_logged_exceptions_are_redacted(caplog) -> None:
    logger = get_ingestion_logger()
    caplog.set_level(logging.INFO, logger="app.ingestion")
    try:
        raise RuntimeError(
            f"401 for https://alice:{SECRET}@x.org with Authorization: "
            f"Token {SECRET}"
        )
    except RuntimeError:
        logger.exception("Request failed")

    formatted = logging.Formatter("%(message)s").format(caplog.records[-1])
    assert "Request failed" in formatted
    assert "RuntimeError" in formatted
    assert SECRET not in formatted
    assert SECRET not in caplog.text


# --- Safe 422 responses -----------------------------------------------------


def test_safe_details_keep_only_type_loc_and_msg() -> None:
    details = safe_validation_error_details(
        [
            {
                "type": "value_error",
                "loc": ("body", "configuration"),
                "msg": "Value error, bad",
                "input": {"password": SECRET},
                "ctx": {"error": ValueError(SECRET)},
                "url": "https://errors.pydantic.dev",
            }
        ]
    )
    assert details == [
        {
            "type": "value_error",
            "loc": ["body", "configuration"],
            "msg": "Value error, bad",
        }
    ]


def test_real_app_uses_the_safe_handler() -> None:
    assert (
        real_app.exception_handlers[RequestValidationError]
        is request_validation_error_handler
    )


def test_real_app_422_has_no_input(client) -> None:
    response = client.get(
        "/api/satellite-generations", params={"constellation_id": SECRET}
    )
    assert response.status_code == 422
    assert SECRET not in response.text
    (error,) = response.json()["detail"]
    assert set(error) == {"type", "loc", "msg"}
    assert error["loc"] == ["query", "constellation_id"]


def test_body_with_credentials_is_not_echoed() -> None:
    app = FastAPI()
    app.add_exception_handler(
        RequestValidationError, request_validation_error_handler
    )

    @app.post("/sources")
    def create(data: ExternalDataSourceCreate) -> dict:
        return {}

    with TestClient(app) as test_client:
        for body in (
            {"key": "k", "name": "N", "configuration": {"password": SECRET}},
            # Another field fails; the secret must not be echoed either.
            {"key": "BAD KEY", "name": "N", "configuration": {"x": SECRET}},
            {"key": "k", "name": "N", "base_url": f"https://u:{SECRET}@h"},
        ):
            response = test_client.post("/sources", json=body)
            assert response.status_code == 422
            assert SECRET not in response.text
