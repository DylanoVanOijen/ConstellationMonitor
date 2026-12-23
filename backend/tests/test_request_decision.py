"""WP4 of phase 3.5.3: unit tests without a database.

* D-1 ... D-12: the pure decision function ``decide()`` (implementation
  design 12.2.1; D28 decision 111, D29 decision 112). Every precedence
  test sets both conditions of its pair, so the higher check must win.
* RG-6: ``INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`` (decision 97).
* The hook-result contract, the LL2 request policy (section 9.3), the
  scope registry and the error classes of 5.1.2 (D29 decision 114, D30
  decisions 117-119), without a database.
"""

import socket
from datetime import UTC, datetime, timedelta

import pytest

from app.config import ConfigurationError, Settings
from app.ingestion.requests import decision as decision_module
from app.ingestion.requests.decision import (
    CountedRow,
    FactNotEvaluated,
    GateFacts,
    WindowFact,
    decide,
    defer_wait,
    window_until,
)
from app.ingestion.requests.errors import (
    RequestGateRefused,
    RequestParameterError,
    RequestParameterInvalid,
    RequestParameterNotAllowed,
    RequestRegisterConfigurationError,
    RequestRegisterInvariantError,
    RequestRegisterLockTimeout,
    RequestRegisterUnavailable,
    SensitiveRequestParameter,
)
from app.ingestion.requests.policy import (
    ALLOWED,
    LL2_REQUEST_TYPES,
    SCOPE_REQUEST_POLICIES,
    AccountWindow,
    HookResult,
    LL2RequestPolicy,
    RequestPolicy,
    ScopeRequestPolicy,
    refused,
)
from app.services.errors import ServiceValidationError

NOW = datetime(2026, 12, 22, 10, 0, 55, tzinfo=UTC)
US = timedelta(microseconds=1)
W60 = AccountWindow(timedelta(seconds=60), 2)

AUTH = refused("auth_blocked", "authentication")
SCHEDULE = refused("schedule", "rate_limit")
SLOT = refused("class_slot", "rate_limit")


def rows(*starts: datetime, request_class: str = "general") -> tuple[CountedRow, ...]:
    return tuple(CountedRow(start, request_class) for start in starts)


FULL_WINDOW = (WindowFact(W60, rows(NOW - timedelta(seconds=10),
                                    NOW - timedelta(seconds=5))),)


def facts(**overrides) -> GateFacts:
    """All checks pass, windows empty; ``overrides`` sets conditions."""
    base = dict(request_status="planned", run_status="running", unresolved=False,
                extra_refusal=ALLOWED, schedule=ALLOWED, class_slot=ALLOWED,
                windows=())
    base.update(overrides)
    return GateFacts(**base)


LATER_CONDITIONS = {
    "run_not_running": dict(run_status="failed"),
    "unresolved": dict(unresolved=True),
    "extra_refusal": dict(extra_refusal=AUTH),
    "schedule": dict(schedule=SCHEDULE),
    "class_slot": dict(class_slot=SLOT),
    "full_window": dict(windows=FULL_WINDOW),
}


# --- D-1 ----------------------------------------------------------------------


@pytest.mark.parametrize("condition", sorted(LATER_CONDITIONS))
@pytest.mark.parametrize("status, category, kind", [
    ("not_sent", "interrupted", "recovered"),
    ("unknown", "interrupted", "recovered"),
    ("sending", None, "invariant"),
    ("completed", None, "invariant"),
    ("transport_error", "network", "invariant"),
    ("not_sent", "rate_limit", "invariant"),
    ("unknown", "unknown_error", "invariant"),
    ("missing", None, "invariant"),
])
def test_d1_own_row_not_planned_wins(condition, status, category, kind) -> None:
    result = decide(NOW, facts(request_status=status, request_error_category=category,
                               **LATER_CONDITIONS[condition]))
    assert result.kind == kind
    assert result.kind != "allow"


# --- D-2, D-3 -----------------------------------------------------------------


@pytest.mark.parametrize("condition", sorted(set(LATER_CONDITIONS) - {"run_not_running"}))
@pytest.mark.parametrize("run_status", ["failed", "completed", "completed_with_warnings",
                                        "pending"])
def test_d2_run_not_running_wins(condition, run_status) -> None:
    result = decide(NOW, facts(run_status=run_status, **LATER_CONDITIONS[condition]))
    assert (result.kind, result.reason, result.error_category) == (
        "refuse", "import_run_not_running", "internal_error")


@pytest.mark.parametrize("condition", ["extra_refusal", "schedule", "class_slot",
                                       "full_window"])
def test_d3_unresolved_wins(condition) -> None:
    result = decide(NOW, facts(unresolved=True, **LATER_CONDITIONS[condition]))
    assert (result.kind, result.reason, result.error_category) == (
        "refuse", "unresolved_request", "rate_limit")


# --- D-4, D-5, D-6 ------------------------------------------------------------


def test_d4_extra_refusal_wins() -> None:
    result = decide(NOW, facts(extra_refusal=AUTH, schedule=SCHEDULE, class_slot=SLOT))
    assert (result.kind, result.reason, result.error_category) == (
        "refuse", "auth_blocked", "authentication")


def test_d5_schedule_wins_over_slot() -> None:
    result = decide(NOW, facts(schedule=SCHEDULE, class_slot=SLOT))
    assert (result.kind, result.reason, result.error_category) == (
        "refuse", "schedule", "rate_limit")


@pytest.mark.parametrize("name, hook", [("extra_refusal", AUTH),
                                        ("schedule", SCHEDULE),
                                        ("class_slot", SLOT)])
def test_d6_hard_refusal_wins_over_full_window(name, hook) -> None:
    result = decide(NOW, facts(windows=FULL_WINDOW, **{name: hook}))
    assert result.kind == "refuse"
    assert (result.reason, result.error_category) == (hook.reason, hook.error_category)
    assert result.until is None


# --- D-7 ... D-10: windows ------------------------------------------------------


def test_d7_strict_lower_bound() -> None:
    window = AccountWindow(timedelta(seconds=60), 1)
    at_bound = rows(NOW - timedelta(seconds=60))
    inside = rows(NOW - timedelta(seconds=60) + US)
    assert window_until(NOW, window, at_bound) is None
    assert window_until(NOW, window, inside) == NOW + US
    assert decide(NOW, facts(windows=(WindowFact(window, at_bound),))).kind == "allow"
    assert decide(NOW, facts(windows=(WindowFact(window, inside),))).kind == "defer"


def _starts(count: int) -> list[datetime]:
    return [NOW - timedelta(seconds=50) + timedelta(seconds=5 * i) for i in range(count)]


def test_d8_count_below_at_and_above_limit() -> None:
    n = 3
    window = AccountWindow(timedelta(seconds=60), n)
    for count, expected_index in ((n - 1, None), (n, 1), (n + 2, 3)):
        starts = _starts(count)
        result = decide(NOW, facts(windows=(WindowFact(window, rows(*starts)),)))
        if expected_index is None:
            assert result.kind == "allow"
        else:
            assert result.kind == "defer"
            assert result.until == starts[expected_index - 1] + window.window


def test_d8_ties_give_the_same_until() -> None:
    window = AccountWindow(timedelta(seconds=60), 2)
    t = NOW - timedelta(seconds=30)
    # c = 3, N = 2: t_(c-N+1) = t_2; t_1 == t_2 == t
    result = decide(NOW, facts(windows=(WindowFact(window, rows(t, t, NOW - US)),)))
    assert result.until == t + window.window
    result_unsorted = decide(NOW, facts(windows=(WindowFact(window, rows(NOW - US, t, t)),)))
    assert result_unsorted.until == result.until


def test_design_example() -> None:
    """The illustration of 5.3: N = 2, w = 60 s, four rows, now 10:00:55."""
    base = datetime(2026, 12, 22, 10, 0, 0, tzinfo=UTC)
    starts = rows(*(base + timedelta(seconds=s) for s in (5, 20, 30, 50)))
    window = AccountWindow(timedelta(seconds=60), 2)
    until = window_until(base + timedelta(seconds=55), window, starts)
    assert until == base + timedelta(minutes=1, seconds=30)
    assert window_until(until, window, starts) is None


def test_d9_now_at_and_just_before_until() -> None:
    n = 3
    window = AccountWindow(timedelta(seconds=60), n)
    starts = rows(*_starts(n))
    until = decide(NOW, facts(windows=(WindowFact(window, starts),))).until
    assert decide(until, facts(windows=(WindowFact(window, starts),))).kind == "allow"
    before = decide(until - US, facts(windows=(WindowFact(window, starts),)))
    assert before.kind == "defer" and before.until == until


def test_d10_several_windows() -> None:
    short = AccountWindow(timedelta(seconds=60), 1)
    long = AccountWindow(timedelta(seconds=3600), 2)
    recent = NOW - timedelta(seconds=10)
    old = NOW - timedelta(seconds=1800)
    both = (WindowFact(short, rows(recent)), WindowFact(long, rows(old, recent)))
    result = decide(NOW, facts(windows=both))
    assert result.kind == "defer"
    assert result.until == max(recent + short.window, old + long.window)
    # one deferring, one not: the non-deferring window does not change until
    one = (WindowFact(short, rows(recent)), WindowFact(long, rows(recent)))
    result = decide(NOW, facts(windows=one))
    assert result.until == recent + short.window


# --- D-11, D-12 -------------------------------------------------------------------


def test_d11_non_counting_classes() -> None:
    window = AccountWindow(timedelta(seconds=60), 1)
    throttle = rows(NOW - timedelta(seconds=5), request_class="ll2_throttle_status")
    fact = (WindowFact(window, throttle),)
    excluded = decide(NOW, facts(windows=fact,
                                 non_counting_classes=frozenset({"ll2_throttle_status"})))
    assert excluded.kind == "allow"
    counted = decide(NOW, facts(windows=fact, non_counting_classes=frozenset()))
    assert counted.kind == "defer"


def test_d12_hook_results_and_defer_payload(monkeypatch) -> None:
    assert (ALLOWED.reason, ALLOWED.error_category) == (None, None)
    custom = refused("login_already_attempted", "authentication")
    result = decide(NOW, facts(extra_refusal=custom))
    assert (result.reason, result.error_category) == (
        "login_already_attempted", "authentication")
    # no database access during decide(): any socket use would fail
    def no_socket(*args, **kwargs):
        raise AssertionError("decide() opened a socket")
    monkeypatch.setattr(socket, "socket", no_socket)
    deferred = decide(NOW, facts(windows=FULL_WINDOW))
    assert deferred.kind == "defer"
    assert deferred.now == NOW
    assert deferred.until == NOW - timedelta(seconds=10) + W60.window
    assert defer_wait(deferred.now, deferred.until) == timedelta(seconds=50)
    assert not hasattr(decision_module, "Session")


@pytest.mark.parametrize("missing", ["run_status", "unresolved", "extra_refusal",
                                     "schedule", "class_slot", "windows"])
def test_decide_refuses_unevaluated_fact(missing) -> None:
    with pytest.raises(FactNotEvaluated):
        decide(NOW, facts(**{missing: None}))


# --- Hook result contract ----------------------------------------------------------


@pytest.mark.parametrize("args", [
    ("allowed", "auth_blocked", None),
    ("allowed", None, "authentication"),
    ("refused", None, "authentication"),
    ("refused", "Auth Blocked", "authentication"),
    ("refused", "auth_blocked", None),
    ("refused", "auth_blocked", "not_a_category"),
    ("maybe", None, None),
])
def test_hook_result_validation(args) -> None:
    with pytest.raises(ValueError):
        HookResult(*args)


def test_base_policy_hooks_are_neutral() -> None:
    policy = RequestPolicy()
    assert policy.extra_refusal(None, None, NOW) is ALLOWED
    assert policy.schedule_allows("general", NOW) is ALLOWED
    assert policy.class_slot("general", NOW) is None


# --- Scope registry ----------------------------------------------------------------


def test_registry_has_exactly_the_ll2_scopes() -> None:
    assert set(SCOPE_REQUEST_POLICIES) == {"launch_library_2_production",
                                           "launch_library_2_development"}
    for entry in SCOPE_REQUEST_POLICIES.values():
        assert entry.windows == ()
        assert entry.non_counting_classes == frozenset({"ll2_throttle_status"})
        assert entry.configuration_problems() == []


@pytest.mark.parametrize("window", [AccountWindow(timedelta(seconds=60), 0),
                                    AccountWindow(timedelta(0), 1),
                                    AccountWindow(timedelta(seconds=-1), 1)])
def test_scope_policy_configuration_problems(window) -> None:
    assert ScopeRequestPolicy(windows=(window,)).configuration_problems()


# --- LL2 policy (section 9.3) ---------------------------------------------------------


LL2 = LL2RequestPolicy()
UUID_A = "e3df2ecd-c239-472f-95e4-2b89b4f75800"


def test_ll2_classes() -> None:
    assert {t: LL2.request_class_for(t) for t in LL2_REQUEST_TYPES} == {
        "launch_window_list": "ll2_api", "launch_count": "ll2_api",
        "launch_next_page": "ll2_api", "launch_id_lookup": "ll2_api",
        "launch_scope_check": "ll2_api", "launch_detail": "ll2_api",
        "throttle_status": "ll2_throttle_status",
    }


# D34 (decision 147; 9.3.1 (2)) replaced the provisional WP4 mapping: the
# valid examples carry the required keys and fixed values of 9.3.1.
UUID_B = "e3df2ecd-c239-472f-95e4-2b89b4f75801"


@pytest.mark.parametrize("request_type, parameters", [
    ("launch_window_list", {"mode": "detailed", "limit": "100",
                            "net__gte": "2026-01-01T00:00:00Z",
                            "net__lte": "2026-02-01T00:00:00Z",
                            "include_suborbital": "true"}),
    ("launch_count", {"mode": "list", "limit": "1", "net__gte": "2026-01-01T00:00:00Z",
                      "include_suborbital": "false",
                      "last_updated__gte": "2026-01-01T00:00:00Z"}),
    ("launch_next_page", {"mode": "detailed", "limit": "100", "offset": "200",
                          "net__gte": "2026-01-01T00:00:00Z",
                          "include_suborbital": "false"}),
    ("launch_id_lookup", {"mode": "detailed", "limit": "1", "ids": [UUID_A]}),
    ("launch_scope_check", {"mode": "list", "limit": "2", "ids": [UUID_A, UUID_B],
                            "net__gte": "2026-01-01T00:00:00Z",
                            "include_suborbital": "false"}),
    ("launch_detail", {"launch_id": UUID_A, "mode": "detailed"}),
    ("throttle_status", {}),
])
def test_ll2_valid_parameters(request_type, parameters) -> None:
    LL2.validate_parameters(request_type, parameters)


@pytest.mark.parametrize("request_type, parameters, error", [
    ("launch_search", {}, RequestParameterNotAllowed),
    ("throttle_status", {"mode": "list"}, RequestParameterNotAllowed),
    ("launch_detail", {"launch_id": UUID_A, "offset": "1"}, RequestParameterNotAllowed),
    ("launch_window_list", {"mode": "normal"}, RequestParameterInvalid),
    ("launch_window_list", {"limit": 100}, RequestParameterInvalid),
    ("launch_window_list", {"limit": "-1"}, RequestParameterInvalid),
    ("launch_window_list", {"net__gte": "2026-01-01T00:00:00+00:00"}, RequestParameterInvalid),
    ("launch_window_list", {"net__gte": "2026-13-01T00:00:00Z"}, RequestParameterInvalid),
    ("launch_window_list", {"include_suborbital": True}, RequestParameterInvalid),
    ("launch_id_lookup", {"ids": []}, RequestParameterInvalid),
    ("launch_id_lookup", {"ids": [UUID_A] * 51}, RequestParameterInvalid),
    ("launch_id_lookup", {"ids": "e3df2ecd"}, RequestParameterInvalid),
    ("launch_detail", {"launch_id": UUID_A.upper()}, RequestParameterInvalid),
])
def test_ll2_invalid_parameters(request_type, parameters, error) -> None:
    with pytest.raises(error):
        LL2.validate_parameters(request_type, parameters)


def test_ll2_message_names_path_not_value() -> None:
    marker = "MARKER_VALUE_7731"
    with pytest.raises(RequestParameterInvalid) as invalid:
        LL2.validate_parameters("launch_window_list", {"mode": marker})
    assert "'mode'" in str(invalid.value) and marker not in str(invalid.value)
    with pytest.raises(RequestParameterNotAllowed) as unknown_key:
        LL2.validate_parameters("launch_window_list", {f"x {marker}": "1"})
    assert marker not in str(unknown_key.value)


# --- Error classes (5.1.2) ------------------------------------------------------------


def test_error_hierarchy() -> None:
    assert issubclass(RequestRegisterLockTimeout, RequestRegisterUnavailable)
    assert issubclass(RequestRegisterInvariantError, RequestRegisterUnavailable)
    assert not issubclass(RequestRegisterConfigurationError, RequestRegisterUnavailable)
    assert not issubclass(RequestRegisterConfigurationError, RequestGateRefused)
    assert RequestRegisterConfigurationError("x").error_category == "configuration"
    assert RequestParameterError.__bases__ == (Exception,)
    for cls in (RequestParameterError, RequestParameterNotAllowed,
                RequestParameterInvalid, SensitiveRequestParameter):
        assert issubclass(cls, RequestParameterError)
        assert not issubclass(cls, ValueError)
        assert not issubclass(cls, ServiceValidationError)
        assert not issubclass(cls, RequestRegisterUnavailable)
    assert not issubclass(RequestGateRefused, RequestRegisterUnavailable)
    refusal = RequestGateRefused("configuration", "configuration", 7)
    assert (refusal.reason, refusal.error_category, refusal.request_id) == (
        "configuration", "configuration", 7)


# --- RG-6 -------------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["0", "-5", "abc", "1.5"])
def test_rg6_invalid_lock_timeout(value) -> None:
    with pytest.raises(ConfigurationError):
        Settings.from_env({"APP_ENV": "test",
                           "INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS": value})


@pytest.mark.parametrize("environ", [{}, {"INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS": ""}])
def test_rg6_default_lock_timeout(environ) -> None:
    settings = Settings.from_env({"APP_ENV": "test", **environ})
    assert settings.ingestion_register_lock_timeout_seconds == 10


def test_rg6_explicit_lock_timeout() -> None:
    settings = Settings.from_env({"APP_ENV": "test",
                                  "INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS": "3"})
    assert settings.ingestion_register_lock_timeout_seconds == 3
