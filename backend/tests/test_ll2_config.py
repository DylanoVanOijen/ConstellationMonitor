"""LL2 adapter: environment settings, typed configuration and parameters."""

from datetime import date, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.config import ConfigurationError
from app.ingestion.sources.launch_library_2.config import (
    DEVELOPMENT_SOURCE_KEY,
    PRODUCTION_SOURCE_KEY,
    LL2Settings,
)
from app.ingestion.sources.launch_library_2.schemas import (
    LaunchCore,
    LL2ResponseError,
    LL2RunParameters,
    LL2Scope,
    LL2SourceConfiguration,
    format_api_datetime,
    parse_page,
)

KEY = "0123456789abcdef0123456789abcdef01234567"


# --- Settings ------------------------------------------------------------------


def test_defaults_for_production_source() -> None:
    settings = LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {})
    assert settings.base_url == "https://ll.thespacedevs.com"
    assert settings.api_key is None
    assert settings.page_size == 100
    assert settings.commit_lag == timedelta(minutes=5)
    assert settings.overlap == timedelta(minutes=15)
    assert settings.checkpoint_stuck_threshold == 3
    assert settings.tie_window_max_passes == 3


def test_development_source_uses_lldev() -> None:
    settings = LL2Settings.for_source(DEVELOPMENT_SOURCE_KEY, {})
    assert settings.base_url == "https://lldev.thespacedevs.com"


def test_development_source_is_refused_in_production() -> None:
    with pytest.raises(ConfigurationError, match="development API"):
        LL2Settings.for_source(DEVELOPMENT_SOURCE_KEY, {"APP_ENV": "production"})
    assert LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {"APP_ENV": "production"})


def test_historical_development_source_uses_lldev_and_is_refused_in_production() -> None:
    settings = LL2Settings.for_source("launch_library_2_dev_historical", {})
    assert (settings.host, settings.base_url) == (
        "lldev.thespacedevs.com", "https://lldev.thespacedevs.com")
    with pytest.raises(ConfigurationError, match="development API"):
        LL2Settings.for_source("launch_library_2_dev_historical", {"APP_ENV": "production"})
    with pytest.raises(ConfigurationError):
        LL2Settings.for_source("launch_library_2_dev_historical",
                               {"LL2_BASE_URL": "https://ll.thespacedevs.com"})


def test_unknown_source_is_refused() -> None:
    with pytest.raises(ConfigurationError):
        LL2Settings.for_source("launch_library", {})


def test_api_key_comes_from_environment_and_is_not_in_repr() -> None:
    settings = LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {"LL2_API_KEY": f" {KEY} "})
    assert settings.api_key == KEY
    assert KEY not in repr(settings)
    assert LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {"LL2_API_KEY": "  "}).api_key is None


@pytest.mark.parametrize(
    "url",
    [
        "https://ll.thespacedevs.com",
        "https://LL.thespacedevs.com/",
        "https://ll.thespacedevs.com.",
    ],
)
def test_allowed_base_url_spellings(url: str) -> None:
    settings = LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {"LL2_BASE_URL": url})
    assert settings.base_url == "https://ll.thespacedevs.com"


@pytest.mark.parametrize(
    "url",
    [
        "http://ll.thespacedevs.com",
        "https://lldev.thespacedevs.com",
        "https://evil.example.org",
        "https://ll.thespacedevs.com.evil.example.org",
        "https://user:pw@ll.thespacedevs.com",
        "https://ll.thespacedevs.com:8443",
        "https://ll.thespacedevs.com/2.3.0/",
        "https://ll.thespacedevs.com/?x=1",
    ],
)
def test_other_base_urls_are_refused(url: str) -> None:
    with pytest.raises(ConfigurationError, match="LL2_BASE_URL"):
        LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {"LL2_BASE_URL": url})


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("LL2_PAGE_SIZE", "101"),
        ("LL2_PAGE_SIZE", "0"),
        ("LL2_OVERLAP_MINUTES", "-1"),
        ("LL2_CHECKPOINT_STUCK_THRESHOLD", "three"),
        ("LL2_READ_TIMEOUT_SECONDS", "0"),
        ("LL2_HTTP_DEADLINE_SECONDS", "0"),
        ("LL2_HTTP_DEADLINE_SECONDS", "-190"),
        ("LL2_HTTP_DEADLINE_SECONDS", "190.5"),
        ("LL2_HTTP_DEADLINE_SECONDS", "soon"),
    ],
)
def test_invalid_numbers_are_refused(name: str, value: str) -> None:
    with pytest.raises(ConfigurationError, match=name):
        LL2Settings.for_source(PRODUCTION_SOURCE_KEY, {name: value})


def test_numbers_are_configurable() -> None:
    settings = LL2Settings.for_source(
        PRODUCTION_SOURCE_KEY,
        {"LL2_PAGE_SIZE": "50", "LL2_CHECKPOINT_STUCK_THRESHOLD": "5"},
    )
    assert (settings.page_size, settings.checkpoint_stuck_threshold) == (50, 5)


@pytest.mark.parametrize(
    "environ",
    [{}, {"LL2_READ_TIMEOUT_SECONDS": " ", "LL2_HTTP_DEADLINE_SECONDS": " "}],
)
def test_timeout_and_deadline_defaults(environ: dict[str, str]) -> None:
    from_env = LL2Settings.for_source(PRODUCTION_SOURCE_KEY, environ)
    direct = LL2Settings(source_key=PRODUCTION_SOURCE_KEY,
                         base_url=from_env.base_url, host=from_env.host)
    for settings in (from_env, direct):
        assert (settings.connect_timeout_seconds, settings.read_timeout_seconds,
                settings.http_deadline_seconds) == (10.0, 30.0, 190.0)


def test_timeouts_and_deadline_are_configurable() -> None:
    settings = LL2Settings.for_source(
        PRODUCTION_SOURCE_KEY,
        {"LL2_CONNECT_TIMEOUT_SECONDS": "5", "LL2_READ_TIMEOUT_SECONDS": "20",
         "LL2_HTTP_DEADLINE_SECONDS": " 120 "},
    )
    assert (settings.connect_timeout_seconds, settings.read_timeout_seconds,
            settings.http_deadline_seconds) == (5.0, 20.0, 120.0)


# --- Scope, configuration and parameters ------------------------------------


def test_scope_defaults_and_query() -> None:
    scope = LL2Scope()
    assert scope.net_from == date(2019, 1, 1)
    assert scope.include_suborbital is False
    assert scope.query_params() == {
        "net__gte": "2019-01-01T00:00:00Z",
        "include_suborbital": "false",
    }
    bounded = LL2Scope(net_to=date(2026, 12, 31), include_suborbital=True)
    assert bounded.query_params()["net__lte"] == "2026-12-31T23:59:59Z"
    assert bounded.query_params()["include_suborbital"] == "true"


def test_scope_contains_net() -> None:
    scope = LL2Scope(net_to=date(2026, 12, 31))
    assert scope.contains_net(datetime(2018, 12, 31, 23, tzinfo=timezone.utc)) is False
    assert scope.contains_net(datetime(2019, 1, 1, tzinfo=timezone.utc)) is True
    assert scope.contains_net(datetime(2027, 1, 1, tzinfo=timezone.utc)) is False
    assert scope.contains_net(None) is None


def test_scope_validation_and_fingerprint() -> None:
    with pytest.raises(ValidationError):
        LL2Scope(net_from=date(2020, 1, 1), net_to=date(2019, 1, 1))
    with pytest.raises(ValidationError):
        LL2Scope(api_key="x")
    assert LL2Scope().fingerprint() == LL2Scope().fingerprint()
    assert LL2Scope().fingerprint() != LL2Scope(include_suborbital=True).fingerprint()


def test_source_configuration_is_typed() -> None:
    assert LL2SourceConfiguration().model_dump(mode="json") == {
        "scope": {"net_from": "2019-01-01", "net_to": None, "include_suborbital": False}
    }
    with pytest.raises(ValidationError):
        LL2SourceConfiguration(page_size=10)


def _parameters(**overrides) -> dict:
    values = {
        "kind": "initial",
        "scope": {},
        "window_from": "1970-01-01T00:00:00Z",
        "window_to": "2026-12-01T12:00:00.123456+01:00",
        "page_size": 100,
        "fingerprint_version": 1,
        "adapter_version": 1,
    }
    return values | overrides


def test_run_parameters_normalise_windows_to_whole_utc_seconds() -> None:
    parameters = LL2RunParameters.model_validate(_parameters())
    assert parameters.window_to == datetime(2026, 12, 1, 11, 0, tzinfo=timezone.utc)
    dumped = parameters.model_dump(mode="json")
    assert dumped["window_to"] == "2026-12-01T11:00:00Z"
    assert LL2RunParameters.model_validate(dumped) == parameters


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "full"},
        {"page_size": 101},
        {"window_from": "2027-01-01T00:00:00Z"},
        {"window_to": "2026-12-01T12:00:00"},  # naive
        {"extra": 1},
        {"fingerprint_version": 0},
    ],
)
def test_invalid_run_parameters(overrides) -> None:
    with pytest.raises(ValidationError):
        LL2RunParameters.model_validate(_parameters(**overrides))


def test_api_datetime_format() -> None:
    value = datetime(2026, 12, 1, 13, 5, 7, 999, tzinfo=timezone(timedelta(hours=1)))
    assert format_api_datetime(value) == "2026-12-01T12:05:07Z"


# --- Response envelope and core fields --------------------------------------


def test_page_envelope() -> None:
    page = parse_page({"count": 1, "next": None, "previous": None, "results": [{"id": "x"}], "new": 1})
    assert page.count == 1 and page.results == [{"id": "x"}]


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"results": []},
        {"count": 1},
        {"count": "many", "results": []},
        {"count": 0, "results": [{"id": "x"}]},
        {"count": 1, "results": ["not an object"]},
    ],
)
def test_unexpected_envelopes_are_refused(data) -> None:
    with pytest.raises(LL2ResponseError):
        parse_page(data)


def test_launch_core_is_tolerant() -> None:
    core = LaunchCore.model_validate(
        {"id": "F059A1E3-6B4E-4F1B-9A9B-1D2C3E4F5A6B", "last_updated": "2026-11-30T10:00:00Z",
         "net": None, "unknown_new_field": {"x": 1}}
    )
    assert core.external_id == "f059a1e3-6b4e-4f1b-9a9b-1d2c3e4f5a6b"
    assert core.last_updated == datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
    assert LaunchCore.model_validate({"id": "f059a1e3-6b4e-4f1b-9a9b-1d2c3e4f5a6b"}).last_updated is None
    with pytest.raises(ValidationError):
        LaunchCore.model_validate({"id": "not-a-uuid"})
    with pytest.raises(ValidationError):
        LaunchCore.model_validate({"id": "f059a1e3-6b4e-4f1b-9a9b-1d2c3e4f5a6b", "last_updated": "2026-11-30T10:00:00"})
