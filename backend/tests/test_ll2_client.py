"""LL2 HTTP client: only httpx.MockTransport, never a real request.

WP6a (D34, decisions 147-150): every request is built by the central
builder and registered with a register (here the in-memory
``MemoryRegister`` of ``ll2_fake``); the behavioural assertions of LL2-1
are unchanged."""

import json
import logging
from pathlib import Path

import httpx
import pytest

from app.ingestion.sources.launch_library_2.client import (
    LL2AuthenticationError,
    LL2Client,
    LL2ConfigurationError,
    LL2NetworkError,
    LL2ParseError,
    LL2RateLimitError,
    LL2SourceError,
    UnsafeNextUrlError,
    validate_next_url,
)
from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.config import LL2Settings
from ll2_fake import MemoryRegister

FIXTURES = Path(__file__).parent / "fixtures" / "ll2"
KEY = "sekrit-ll2-key-0123456789"
# WP6a: built by the builder (the earlier raw dict carried ``ordering``,
# which the closed allowlist of D34 refuses).
REQUEST = build.window_list(
    limit=100, scope={"net__gte": "2019-01-01T00:00:00Z", "include_suborbital": "false"},
    window={"last_updated__gte": "2026-01-01T00:00:00Z",
            "last_updated__lte": "2026-01-31T00:00:00Z"})
PARAMS = REQUEST.query_params()


def settings(**overrides) -> LL2Settings:
    values = dict(source_key="launch_library_2", base_url="https://ll.thespacedevs.com",
                  host="ll.thespacedevs.com", api_key=KEY)
    values.update(overrides)
    return LL2Settings(**values)


def page(results=(), count=None, next_url=None) -> dict:
    results = list(results)
    return {"count": len(results) if count is None else count, "next": next_url,
            "previous": None, "results": results}


class Recorder:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        response = self.responses.pop(0)
        return response(request) if callable(response) else response


def client(recorder, *, sleeps=None, waits=None, register=None, **overrides) -> LL2Client:
    return LL2Client(
        settings(**overrides),
        register=register if register is not None else MemoryRegister(),
        transport=httpx.MockTransport(recorder),
        sleep=(sleeps.append if sleeps is not None else lambda s: None),
        on_wait=(lambda: waits.append(1)) if waits is not None else None,
        jitter=lambda: 0.0,
    )


def test_request_headers_timeouts_and_params() -> None:
    recorder = Recorder(httpx.Response(200, json=page(), headers={"Date": "Mon, 21 Dec 2026 10:00:00 GMT"}))
    with client(recorder) as c:
        result = c.list_launches(REQUEST)
        # WB-7: read/write/pool/connect = 30/30/30/10.
        assert c._http.timeout == httpx.Timeout(
            read=30.0, write=30.0, pool=30.0, connect=10.0)
        assert c._http.follow_redirects is False
    request = recorder.requests[0]
    assert request.method == "GET"
    assert request.url.host == "ll.thespacedevs.com" and request.url.path == "/2.3.0/launches/"
    assert dict(request.url.params) == PARAMS
    assert request.headers["Authorization"] == f"Token {KEY}"
    assert request.headers["User-Agent"] == "ConstellationMonitor-LL2/1"
    assert result.page.count == 0
    assert result.server_date.isoformat() == "2026-12-21T10:00:00+00:00"


def test_anonymous_client_sends_no_authorization() -> None:
    recorder = Recorder(httpx.Response(200, json=page()))
    with client(recorder, api_key=None) as c:
        c.list_launches(REQUEST)
    assert "Authorization" not in recorder.requests[0].headers


def test_key_not_in_settings_repr() -> None:
    assert KEY not in repr(settings())


@pytest.mark.parametrize(
    ("status", "error"),
    [(400, LL2ConfigurationError), (401, LL2AuthenticationError),
     (403, LL2AuthenticationError), (404, LL2SourceError), (418, LL2SourceError),
     (301, LL2SourceError)],
)
def test_no_retry_on_client_errors(status, error) -> None:
    recorder = Recorder(httpx.Response(status, headers={"Location": "https://evil.example/"}))
    with client(recorder) as c, pytest.raises(error) as exc_info:
        c.list_launches(REQUEST)
    assert len(recorder.requests) == 1
    assert exc_info.value.category == error.category
    assert KEY not in str(exc_info.value)


def test_502_503_504_retry_three_attempts_with_backoff() -> None:
    sleeps: list[float] = []
    recorder = Recorder(httpx.Response(502), httpx.Response(503), httpx.Response(200, json=page()))
    with client(recorder, sleeps=sleeps) as c:
        c.list_launches(REQUEST)
    assert len(recorder.requests) == 3 and sleeps == [1.0, 2.0]

    recorder = Recorder(httpx.Response(504), httpx.Response(504), httpx.Response(504))
    with client(recorder) as c, pytest.raises(LL2SourceError):
        c.list_launches(REQUEST)
    assert len(recorder.requests) == 3


def test_500_retried_once() -> None:
    recorder = Recorder(httpx.Response(500), httpx.Response(500))
    with client(recorder) as c, pytest.raises(LL2SourceError):
        c.list_launches(REQUEST)
    assert len(recorder.requests) == 2


def test_network_errors_retry_then_fail_as_network() -> None:
    def boom(request):
        raise httpx.ConnectTimeout("timed out", request=request)

    recorder = Recorder(boom, boom, boom)
    with client(recorder) as c, pytest.raises(LL2NetworkError) as exc_info:
        c.list_launches(REQUEST)
    assert len(recorder.requests) == 3
    assert exc_info.value.category == "network"


def test_429_with_retry_after_waits_with_heartbeats() -> None:
    sleeps, waits = [], []
    recorder = Recorder(httpx.Response(429, headers={"Retry-After": "150"}),
                        httpx.Response(200, json=page()))
    with client(recorder, sleeps=sleeps, waits=waits) as c:
        c.list_launches(REQUEST)
    assert sleeps == [60, 60, 30]
    assert len(waits) == 4  # before every chunk and after the wait


def test_429_without_retry_after_uses_throttle_endpoint() -> None:
    sleeps = []
    throttle = json.loads((FIXTURES / "api_throttle.json").read_text())
    recorder = Recorder(httpx.Response(429), httpx.Response(200, json=throttle),
                        httpx.Response(200, json=page()))
    with client(recorder, sleeps=sleeps) as c:
        c.list_launches(REQUEST)
    assert recorder.requests[1].url.path == "/2.3.0/api-throttle/"
    assert sum(sleeps) == 120


def test_429_beyond_maximum_wait_fails_as_rate_limit() -> None:
    recorder = Recorder(httpx.Response(429, headers={"Retry-After": "7200"}))
    with client(recorder) as c, pytest.raises(LL2RateLimitError) as exc_info:
        c.list_launches(REQUEST)
    assert exc_info.value.category == "rate_limit"


def test_request_budget() -> None:
    recorder = Recorder(*[httpx.Response(200, json=page()) for _ in range(3)])
    with client(recorder, max_requests_per_run=2) as c:
        c.list_launches(REQUEST)
        c.list_launches(REQUEST)
        with pytest.raises(LL2SourceError, match="budget"):
            c.list_launches(REQUEST)
    assert len(recorder.requests) == 2


@pytest.mark.parametrize(
    "body",
    [b"<html>", b'{"count": 1}', b'{"count": 0, "next": null, "previous": null, "results": [{}]}',
     b'{"count": -1, "next": null, "previous": null, "results": []}'],
)
def test_invalid_pages_are_parse_errors(body) -> None:
    recorder = Recorder(httpx.Response(200, content=body))
    with client(recorder) as c, pytest.raises(LL2ParseError) as exc_info:
        c.list_launches(REQUEST)
    assert exc_info.value.category == "parse_error"


def test_follow_valid_next() -> None:
    next_url = "https://ll.thespacedevs.com/2.3.0/launches/?" + str(
        httpx.QueryParams({**PARAMS, "offset": "100"}))
    recorder = Recorder(httpx.Response(200, json=page()))
    with client(recorder) as c:
        c.next_page(REQUEST, next_url)
    assert recorder.requests[0].url.params["offset"] == "100"
    assert recorder.requests[0].headers["Authorization"] == f"Token {KEY}"


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/2.3.0/launches/?limit=100&offset=100",
        "http://ll.thespacedevs.com/2.3.0/launches/?offset=100",
        "https://user:pw@ll.thespacedevs.com/2.3.0/launches/?offset=100",
        "https://ll.thespacedevs.com:8443/2.3.0/launches/?offset=100",
        "https://ll.thespacedevs.com/2.3.0/agencies/?offset=100",
        "https://ll.thespacedevs.com.evil.example/2.3.0/launches/?offset=100",
        "https://ll.thespacedevs.com/2.3.0/launches/?offset=100&search=x",
        "https://ll.thespacedevs.com/2.3.0/launches/?offset=-1",
        "https://ll.thespacedevs.com/2.3.0/launches/?offset=1&offset=2",
        "https://ll.thespacedevs.com/2.3.0/launches/?offset=100&mode=normal",
        "https://ll.thespacedevs.com/2.3.0/launches/?offset=100#x",
        "//evil.example/2.3.0/launches/",
    ],
)
def test_unsafe_next_urls_are_refused_without_request(url) -> None:
    recorder = Recorder()
    with client(recorder) as c, pytest.raises(UnsafeNextUrlError):
        c.next_page(REQUEST, url)
    assert recorder.requests == []


def test_next_must_keep_original_filters() -> None:
    with pytest.raises(UnsafeNextUrlError, match="filters"):
        validate_next_url(
            "https://ll.thespacedevs.com/2.3.0/launches/?offset=100",
            host="ll.thespacedevs.com", path="/2.3.0/launches/",
            original_params={"mode": "detailed"},
        )


def test_get_launch_and_404() -> None:
    launch = json.loads((FIXTURES / "launch_detailed.json").read_text())
    recorder = Recorder(httpx.Response(200, json=launch), httpx.Response(404))
    with client(recorder) as c:
        assert c.get_launch(launch["id"])["id"] == launch["id"]
        assert c.get_launch("00000000-0000-0000-0000-000000000000") is None
    assert recorder.requests[0].url.path == f"/2.3.0/launches/{launch['id']}/"
    assert dict(recorder.requests[0].url.params) == {"mode": "detailed"}


def test_key_never_logged(caplog) -> None:
    recorder = Recorder(httpx.Response(503), httpx.Response(401))
    caplog.set_level(logging.DEBUG)
    with client(recorder) as c, pytest.raises(LL2AuthenticationError):
        c.list_launches(REQUEST)
    assert caplog.records
    assert KEY not in caplog.text
