"""WP6a.1: the LL2 request policy, the central builder and the paging
start-up check (implementation design 9.3.1; D34, decisions 147-150),
the hook-result refusal of ``interrupted`` (decision 145) and the
``FinishOutcome`` contract (decision 144). No database, no HTTP.

Test ids AL-1 ... AL-13 and HK-1 (unit part) of 6.12.12; the parts that
need a client with a spy transport are in
``test_ll2_client_governance.py``.
"""

from __future__ import annotations

import pytest

from app.config import ConfigurationError
from app.ingestion.requests import FinishOutcome
from app.ingestion.requests.errors import (
    RequestParameterError,
    RequestParameterInvalid,
    RequestParameterNotAllowed,
)
from app.ingestion.requests.policy import (
    LL2_MAX_LIMIT,
    LL2_MAX_OFFSET,
    LL2_REQUEST_TYPES,
    LL2_TYPE_SPECS,
    HookResult,
    LL2RequestPolicy,
    refused,
)
from app.ingestion.requests.vocabulary import ERROR_CATEGORIES
from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.config import (
    LAUNCHES_PATH,
    MAX_OFFSET,
    MAX_PAGE_SIZE,
    THROTTLE_PATH,
    LL2Settings,
    check_paging_bounds,
)
from app.ingestion.sources.launch_library_2.errors import (
    LL2NextPageLimitError,
    UnsafeNextUrlError,
)
from app.ingestion.sources.launch_library_2.schemas import LaunchCore

LL2 = LL2RequestPolicy()
A = "e3df2ecd-c239-472f-95e4-2b89b4f75800"
B = "e3df2ecd-c239-472f-95e4-2b89b4f75801"
SCOPE = {"net__gte": "2019-01-01T00:00:00Z", "include_suborbital": "false"}
WINDOW = {"last_updated__gte": "2026-01-01T00:00:00Z",
          "last_updated__lte": "2026-01-02T00:00:00Z"}
HOST = "ll.thespacedevs.com"

# One complete, valid example per type (9.3.1 (2)).
VALID = {
    "launch_window_list": {"mode": "detailed", "limit": "100", **SCOPE, **WINDOW},
    "launch_count": {"mode": "list", "limit": "1", **SCOPE},
    "launch_next_page": {"mode": "detailed", "limit": "100", "offset": "100", **SCOPE},
    "launch_id_lookup": {"mode": "detailed", "limit": "2", "ids": [A, B]},
    "launch_scope_check": {"mode": "list", "limit": "1", "ids": [A], **SCOPE},
    "launch_detail": {"launch_id": A, "mode": "detailed"},
    "throttle_status": {},
}


# --- AL-1: classes and the seven types ------------------------------------------


def test_al1_exactly_seven_types_and_two_classes() -> None:
    assert set(LL2_TYPE_SPECS) == set(VALID)
    assert {name: spec.request_class for name, spec in LL2_TYPE_SPECS.items()} == {
        **{name: "ll2_api" for name in VALID if name != "throttle_status"},
        "throttle_status": "ll2_throttle_status",
    }
    assert set(LL2_REQUEST_TYPES) == set(VALID)
    with pytest.raises(RequestParameterNotAllowed):
        LL2.request_class_for("launch_search")


@pytest.mark.parametrize("request_type", sorted(VALID))
def test_al1_valid_example_per_type(request_type) -> None:
    LL2.validate_parameters(request_type, VALID[request_type])


# --- AL-2: required keys -----------------------------------------------------------


@pytest.mark.parametrize("request_type, key", [
    (name, key) for name, spec in LL2_TYPE_SPECS.items() for key in sorted(spec.required)
])
def test_al2_missing_required_key_is_invalid(request_type, key) -> None:
    parameters = {k: v for k, v in VALID[request_type].items() if k != key}
    if request_type in ("launch_id_lookup", "launch_scope_check") and key == "ids":
        parameters.pop("limit", None)
        parameters["limit"] = "1"
    with pytest.raises(RequestParameterInvalid):
        LL2.validate_parameters(request_type, parameters)


# --- AL-3: optional keys and combination rules ------------------------------------


@pytest.mark.parametrize("request_type, extra", [
    ("launch_window_list", {"net__lte": "2030-01-01T23:59:59Z"}),
    ("launch_window_list", {}),  # the reconciliation scope pass: no last_updated keys
    ("launch_count", {"last_updated__gte": "2026-01-01T00:00:00Z"}),  # "after" count
    ("launch_count", dict(WINDOW)),
    ("launch_next_page", dict(WINDOW)),
    ("launch_scope_check", {"net__lte": "2030-01-01T23:59:59Z"}),
])
def test_al3_optional_keys(request_type, extra) -> None:
    base = dict(VALID[request_type])
    if request_type == "launch_window_list" and not extra:
        base = {k: v for k, v in base.items() if not k.startswith("last_updated")}
    LL2.validate_parameters(request_type, {**base, **extra})


@pytest.mark.parametrize("request_type, change", [
    ("launch_window_list", {"last_updated__lte": None}),
    ("launch_window_list", {"last_updated__gte": None}),
    ("launch_next_page", {"last_updated__gte": "2026-01-01T00:00:00Z"}),
    ("launch_count", {"last_updated__lte": "2026-01-01T00:00:00Z"}),
    ("launch_id_lookup", {"limit": "1"}),           # limit must equal the number of ids
    ("launch_scope_check", {"limit": "2"}),
    ("launch_id_lookup", {"ids": [A, A], "limit": "2"}),  # duplicate ids
])
def test_al3_combination_rules(request_type, change) -> None:
    parameters = dict(VALID[request_type])
    for key, value in change.items():
        if value is None:
            parameters.pop(key)
        else:
            parameters[key] = value
    with pytest.raises(RequestParameterInvalid):
        LL2.validate_parameters(request_type, parameters)


# --- AL-4: forbidden keys ------------------------------------------------------------


@pytest.mark.parametrize("request_type, key, value", [
    ("launch_window_list", "search", "x"),
    ("launch_window_list", "ordering", "last_updated"),
    ("launch_window_list", "format", "json"),
    ("launch_window_list", "offset", "100"),         # offset only on launch_next_page
    ("launch_count", "offset", "1"),
    ("launch_id_lookup", "id", A),                    # stored as ids, never as id
    ("launch_id_lookup", "net__gte", SCOPE["net__gte"]),
    ("launch_scope_check", "last_updated__gte", "2026-01-01T00:00:00Z"),
    ("launch_detail", "offset", "1"),
    ("throttle_status", "mode", "list"),
    ("launch_window_list", "api_key", "secret"),
    ("launch_window_list", "url", "https://ll.thespacedevs.com/"),
])
def test_al4_forbidden_keys_are_not_allowed(request_type, key, value) -> None:
    with pytest.raises(RequestParameterNotAllowed):
        LL2.validate_parameters(request_type, {**VALID[request_type], key: value})


# --- AL-5: fixed values --------------------------------------------------------------


@pytest.mark.parametrize("request_type, key, value", [
    ("launch_window_list", "mode", "list"),
    ("launch_count", "mode", "detailed"),
    ("launch_count", "limit", "2"),
    ("launch_next_page", "mode", "list"),
    ("launch_id_lookup", "mode", "list"),
    ("launch_scope_check", "mode", "detailed"),
    ("launch_detail", "mode", "list"),
    ("launch_window_list", "include_suborbital", "True"),
    ("launch_window_list", "net__gte", "2026-01-01T00:00:00+00:00"),
])
def test_al5_fixed_values_and_formats(request_type, key, value) -> None:
    with pytest.raises(RequestParameterInvalid):
        LL2.validate_parameters(request_type, {**VALID[request_type], key: value})


# --- AL-6: UUID normalisation in the parser, canonical-only builder ----------------


def test_al6_parser_normalises_uuid_notations() -> None:
    upper = A.upper()
    assert str(LaunchCore.model_validate({"id": upper, "name": "x", "net": None}).id) == A


@pytest.mark.parametrize("value", [A.upper(), A.replace("-", ""), "{" + A + "}",
                                   "not-a-uuid", "", None, 7])
def test_al6_builder_accepts_only_canonical_uuids(value) -> None:
    with pytest.raises(RequestParameterInvalid):
        build.detail(value)
    with pytest.raises(RequestParameterInvalid):
        build.id_lookup([value])
    with pytest.raises(RequestParameterInvalid):
        build.scope_check([value], scope=SCOPE)


def test_al6_canonical_uuid_is_accepted() -> None:
    assert build.detail(A).path == f"{LAUNCHES_PATH}{A}/"
    assert build.id_lookup([A, B]).query_params()["id"] == f"{A},{B}"


# --- AL-7: offset bounds ----------------------------------------------------------


@pytest.mark.parametrize("offset", ["0", "1", "100", "19900", "20000"])
def test_al7_offset_within_bounds(offset) -> None:
    LL2.validate_parameters("launch_next_page", {**VALID["launch_next_page"], "offset": offset})


@pytest.mark.parametrize("offset", ["20001", "100000", "-1", "+1", "01", "00", "1.0", " 1",
                                    "1 ", "1e3", "", "0x10", "١", 1, 0, None, True])
def test_al7_offset_outside_bounds_or_not_canonical(offset) -> None:
    with pytest.raises(RequestParameterInvalid):
        LL2.validate_parameters("launch_next_page",
                                {**VALID["launch_next_page"], "offset": offset})


def test_al7_bounds_match_the_adapter_constants() -> None:
    assert (LL2_MAX_OFFSET, LL2_MAX_LIMIT) == (MAX_OFFSET, MAX_PAGE_SIZE) == (20_000, 100)


# --- AL-8: limit bounds ----------------------------------------------------------


@pytest.mark.parametrize("limit", ["1", "5", "100"])
def test_al8_limit_within_bounds(limit) -> None:
    LL2.validate_parameters("launch_window_list", {**VALID["launch_window_list"], "limit": limit})


@pytest.mark.parametrize("limit", ["0", "101", "007", "-5", "10.0", 100, ""])
def test_al8_limit_outside_bounds(limit) -> None:
    with pytest.raises(RequestParameterInvalid):
        LL2.validate_parameters("launch_window_list",
                                {**VALID["launch_window_list"], "limit": limit})


# --- AL-9: paging start-up check (decision 149) ------------------------------------


def _settings(**values) -> LL2Settings:
    return LL2Settings(source_key="launch_library_2", base_url=f"https://{HOST}",
                       host=HOST, **values)


@pytest.mark.parametrize("budget, page_size", [(200, 100), (201, 100), (1, 100),
                                                (20_001, 1), (401, 50)])
def test_al9_paging_check_accepts(budget, page_size) -> None:
    check_paging_bounds(_settings(max_requests_per_run=budget, page_size=page_size))


@pytest.mark.parametrize("budget, page_size", [(202, 100), (20_002, 1), (403, 50),
                                                (1000, 100)])
def test_al9_paging_check_refuses(budget, page_size) -> None:
    with pytest.raises(ConfigurationError, match="paging bound"):
        check_paging_bounds(_settings(max_requests_per_run=budget, page_size=page_size))


@pytest.mark.parametrize("values", [{"page_size": 0}, {"page_size": 101},
                                    {"max_requests_per_run": 0},
                                    {"page_size": "100"}, {"max_requests_per_run": True}])
def test_al9_paging_check_refuses_invalid_values(values) -> None:
    with pytest.raises(ConfigurationError):
        check_paging_bounds(_settings(**values))


def test_al9_importer_refuses_to_start() -> None:
    from app.ingestion.sources.launch_library_2.importer import LL2Importer

    with pytest.raises(ConfigurationError, match="paging bound"):
        LL2Importer(None, _settings(max_requests_per_run=500))


def test_al9_import_command_refuses_with_a_configuration_error() -> None:
    from app.ingestion.sources.launch_library_2 import commands

    code, text = commands.import_command(
        None, "launch_library_2", "initial",
        environ={"APP_ENV": "test", "LL2_MAX_REQUESTS_PER_RUN": "500"})
    assert code == commands.EXIT_ERROR
    assert text.startswith("Configuration error:") and "paging bound" in text


# --- AL-10: builder round trip ---------------------------------------------------


@pytest.mark.parametrize("request_type", sorted(VALID))
def test_al10_round_trip_stored_http_stored(request_type) -> None:
    request = build.from_stored(request_type, VALID[request_type])
    assert request.stored() == VALID[request_type]
    again = build.to_stored(request_type, request.path, request.query_params())
    assert again == VALID[request_type]
    rebuilt = build.from_stored(request_type, again)
    assert (rebuilt.path, rebuilt.query) == (request.path, request.query)


def test_al10_http_mapping() -> None:
    lookup = build.from_stored("launch_id_lookup", VALID["launch_id_lookup"])
    assert lookup.path == LAUNCHES_PATH
    assert lookup.query_params() == {"mode": "detailed", "limit": "2", "id": f"{A},{B}"}
    detail = build.from_stored("launch_detail", VALID["launch_detail"])
    assert (detail.path, detail.query_params()) == (f"{LAUNCHES_PATH}{A}/", {"mode": "detailed"})
    throttle = build.throttle_status()
    assert (throttle.path, throttle.query, throttle.stored()) == (THROTTLE_PATH, (), {})


def test_al10_stored_parameters_are_a_copy() -> None:
    request = build.id_lookup([A, B])
    stored = request.stored()
    stored["ids"].append("x")
    assert request.stored()["ids"] == [A, B]


# --- AL-12, AL-13: next page rebuilt, never followed (decision 150) -----------------


def _next_url(**query) -> str:
    from urllib.parse import urlencode

    return f"https://{HOST}{LAUNCHES_PATH}?" + urlencode(query)


def test_al12_next_page_is_rebuilt_from_the_original() -> None:
    original = build.window_list(limit=100, scope=SCOPE, window=WINDOW)
    url = _next_url(**original.query_params(), offset="100")
    page = build.next_page(original, url, host=HOST)
    assert page.request_type == "launch_next_page"
    assert page.stored() == {**original.stored(), "offset": "100"}
    assert page.path == LAUNCHES_PATH
    # The following page is rebuilt from that one: its offset is replaced.
    following = build.next_page(page, _next_url(**original.query_params(), offset="200"),
                                host=HOST)
    assert following.stored() == {**original.stored(), "offset": "200"}


@pytest.mark.parametrize("change", [
    {"search": "x"}, {"mode": "list"}, {"include_suborbital": "true"},
])
def test_al12_changed_next_urls_are_refused(change) -> None:
    original = build.window_list(limit=100, scope=SCOPE, window=WINDOW)
    with pytest.raises(UnsafeNextUrlError):
        build.next_page(original, _next_url(**{**original.query_params(), "offset": "100",
                                              **change}), host=HOST)


@pytest.mark.parametrize("offset", ["20001", "0100"])
def test_al12_next_offset_outside_bounds_is_invalid(offset) -> None:
    original = build.window_list(limit=100, scope=SCOPE, window=WINDOW)
    with pytest.raises(RequestParameterInvalid):
        build.next_page(original, _next_url(**original.query_params(), offset=offset),
                        host=HOST)


def test_al12_next_page_needs_a_listing_original() -> None:
    with pytest.raises(RequestParameterInvalid):
        build.next_page(build.id_lookup([A]), _next_url(offset="1"), host=HOST)


@pytest.mark.parametrize("limit", ["50", "99", "101", "1"])
def test_al13_deviating_next_page_limit_is_fail_closed(limit) -> None:
    original = build.window_list(limit=100, scope=SCOPE, window=WINDOW)
    url = _next_url(**{**original.query_params(), "limit": limit, "offset": "100"})
    with pytest.raises(LL2NextPageLimitError) as raised:
        build.next_page(original, url, host=HOST)
    assert raised.value.category == "internal_error"


def test_al13_next_without_limit_keeps_the_original_limit() -> None:
    original = build.window_list(limit=100, scope=SCOPE, window=WINDOW)
    query = {k: v for k, v in original.query_params().items() if k != "limit"}
    page = build.next_page(original, _next_url(**query, offset="100"), host=HOST)
    assert page.stored()["limit"] == "100"


# --- Parameter errors: never values, never record failures ------------------------


def test_parameter_errors_name_no_value_and_are_not_value_errors() -> None:
    marker = "MARKER_VALUE_7731"
    with pytest.raises(RequestParameterError) as raised:
        LL2.validate_parameters("launch_window_list", {**VALID["launch_window_list"],
                                                       "limit": marker})
    assert marker not in str(raised.value)
    assert not isinstance(raised.value, ValueError)


# --- HK-1 (unit part): HookResult refuses interrupted (decision 145) --------------


def test_hk1_hook_result_refuses_interrupted() -> None:
    assert "interrupted" in ERROR_CATEGORIES
    with pytest.raises(ValueError, match="reserved for recovery"):
        HookResult("refused", "auth_blocked", "interrupted")
    with pytest.raises(ValueError):
        refused("some_reason", "interrupted")


@pytest.mark.parametrize("category", sorted(set(ERROR_CATEGORIES) - {"interrupted"}))
def test_hk1_every_other_category_is_still_accepted(category) -> None:
    assert HookResult("refused", "some_reason", category).refused


# --- FinishOutcome (decision 144) ---------------------------------------------------


def test_finish_outcome_values() -> None:
    assert [member.value for member in FinishOutcome] == ["finished", "already_recovered"]
    assert issubclass(FinishOutcome, str)
    assert FinishOutcome("finished") is FinishOutcome.FINISHED


# --- F-04 / F-08 (WP6a completion round) ----------------------------------------------


def test_f04_policy_invariant_error_is_internal_and_not_a_register_failure() -> None:
    from app.ingestion.requests.errors import (
        RequestParameterError,
        RequestPolicyInvariantError,
        RequestRegisterUnavailable,
    )
    from app.ingestion.sources.launch_library_2.importer import LL2Importer

    error = RequestPolicyInvariantError("policy hook extra_refusal returned 'interrupted'")
    assert not isinstance(error, (RequestRegisterUnavailable, RequestParameterError))
    assert error.error_category == "internal_error"
    assert LL2Importer._classify_failure(error)[0] == "internal_error"


def test_f08_lookup_batch_size_is_the_policy_ids_bound() -> None:
    from app.ingestion.requests.policy import LL2_MAX_IDS
    from app.ingestion.sources.launch_library_2.importer import LOOKUP_BATCH_SIZE

    assert LOOKUP_BATCH_SIZE == LL2_MAX_IDS == 50
    build.id_lookup([f"00000000-0000-4000-8000-{i:012d}" for i in range(LOOKUP_BATCH_SIZE)])
