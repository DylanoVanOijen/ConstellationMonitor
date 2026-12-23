"""WP6a: request governance in the LL2 client with the in-memory
``MemoryRegister`` of ``ll2_fake`` and a spy ``httpx.MockTransport``;
never a real request and no database (implementation design 6.12.9,
9.4-9.6; D33, decisions 131, 136, 138; D34, decisions 144, 146, 147).

The PostgreSQL variants with the real register and the importer's
sessions are in ``test_wp6a_importer_postgres.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.ingestion.sources.launch_library_2 import request_builder as build
from app.ingestion.sources.launch_library_2.client import (
    SUMMARY_TRANSPORT_NOT_STARTED,
    LL2BudgetExceededError,
    LL2Client,
    LL2ImportRunNotRunningError,
    LL2NetworkError,
    LL2NextPageLimitError,
    LL2ParseError,
    LL2RequestGateRefusedError,
    LL2RequestGovernanceError,
    LL2SourceError,
)
from app.ingestion.sources.launch_library_2.config import LL2Settings
from ll2_fake import MemoryRegister

FIXTURES = Path(__file__).parent / "fixtures" / "ll2"
HOST = "ll.thespacedevs.com"
A = "e3df2ecd-c239-472f-95e4-2b89b4f75800"
B = "e3df2ecd-c239-472f-95e4-2b89b4f75801"
SCOPE = {"net__gte": "2019-01-01T00:00:00Z", "include_suborbital": "false"}
WINDOW = {"last_updated__gte": "2026-01-01T00:00:00Z",
          "last_updated__lte": "2026-01-02T00:00:00Z"}
LISTING = build.window_list(limit=100, scope=SCOPE, window=WINDOW)


def page(results=(), next_url=None, count=None) -> dict:
    results = list(results)
    return {"count": len(results) if count is None else count, "next": next_url,
            "previous": None, "results": results}


class Spy:
    """Records every request and the state of the governance at that
    moment (HY-5 style): the register row must already be ``sending``."""

    def __init__(self, register: MemoryRegister, *responses):
        self.register = register
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []
        self.row_status_at_send: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.row_status_at_send.append(self.register.rows[-1]["status"])
        response = self.responses.pop(0)
        return response(request) if callable(response) else response


class Events:
    def __init__(self):
        self.log: list[str] = []
        self.importer_open = False
        self.fail_heartbeat: Exception | None = None

    def heartbeat(self) -> None:
        self.log.append("heartbeat")
        if self.fail_heartbeat is not None:
            raise self.fail_heartbeat

    def in_transaction(self) -> bool:
        return self.importer_open


def make(register, spy, events=None, *, sleeps=None, monotonic=None, **settings):
    events = events or Events()
    original_plan = register.plan

    def plan(*args, **kwargs):
        events.log.append("plan")
        return original_plan(*args, **kwargs)

    register.plan = plan
    values = dict(source_key="launch_library_2", base_url=f"https://{HOST}", host=HOST)
    values.update(settings)
    extra = {"monotonic": monotonic} if monotonic is not None else {}
    return LL2Client(
        LL2Settings(**values), register=register, transport=httpx.MockTransport(spy),
        sleep=(sleeps.append if sleeps is not None else lambda s: None),
        jitter=lambda: 0.0, before_attempt=events.heartbeat,
        on_body_progress=events.heartbeat, on_wait=events.heartbeat,
        importer_in_transaction=events.in_transaction, **extra,
    ), events


def test_register_is_required() -> None:
    with pytest.raises(TypeError):
        LL2Client(LL2Settings(source_key="launch_library_2", base_url=f"https://{HOST}",
                              host=HOST))


# --- AL-11: stored parameters equal the sent request --------------------------------


@pytest.mark.parametrize("request_", [
    LISTING,
    build.window_list(limit=5, scope=SCOPE),
    build.count(scope=SCOPE, filters={"last_updated__gte": "2026-01-01T00:00:00Z"}),
    build.id_lookup([A, B]),
    build.scope_check([A], scope=SCOPE),
], ids=lambda r: r.request_type)
def test_al11_stored_equals_sent_for_listings(request_) -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, json=page()))
    client, _ = make(register, spy)
    client.list_launches(request_)
    (sent,) = spy.requests
    (row,) = register.rows
    assert row["type"] == request_.request_type
    assert build.to_stored(row["type"], sent.url.path, dict(sent.url.params)) == row["parameters"]
    assert sent.url.host == HOST and "Authorization" not in json.dumps(row["parameters"])


def test_al11_stored_equals_sent_for_detail_and_throttle() -> None:
    register = MemoryRegister()
    throttle = json.loads((FIXTURES / "api_throttle.json").read_text())
    spy = Spy(register, httpx.Response(200, json={"id": A}), httpx.Response(200, json=throttle))
    client, _ = make(register, spy)
    client.get_launch(A)
    assert client.throttle_status() == throttle
    detail, throttle_request = spy.requests
    assert register.rows[0]["parameters"] == {"launch_id": A, "mode": "detailed"}
    assert detail.url.path.endswith(f"/launches/{A}/") and dict(detail.url.params) == {
        "mode": "detailed"}
    assert register.rows[1]["parameters"] == {} and register.rows[1]["type"] == "throttle_status"
    assert throttle_request.url.path == "/2.3.0/api-throttle/" and not throttle_request.url.query
    assert client.request_count == 1  # the throttle request does not count


def test_al12_next_page_sends_the_rebuilt_request_not_the_url() -> None:
    register = MemoryRegister()
    # The received next URL lists its parameters in another order; the
    # sent request is the one rebuilt from the stored parameters.
    query = dict(reversed(list({**LISTING.query_params(), "offset": "100"}.items())))
    url = f"https://{HOST}/2.3.0/launches/?" + str(httpx.QueryParams(query))
    spy = Spy(register, httpx.Response(200, json=page()))
    client, _ = make(register, spy)
    rebuilt, _ = client.next_page(LISTING, url)
    (sent,) = spy.requests
    assert str(sent.url) != url
    assert rebuilt.query == tuple(sent.url.params.multi_items())
    assert register.rows[0]["type"] == "launch_next_page"
    assert register.rows[0]["parameters"] == {**LISTING.stored(), "offset": "100"}


def test_al13_deviating_limit_plans_nothing_and_sends_nothing() -> None:
    register = MemoryRegister()
    spy = Spy(register)
    client, events = make(register, spy)
    url = f"https://{HOST}/2.3.0/launches/?" + str(httpx.QueryParams(
        {**LISTING.query_params(), "limit": "50", "offset": "100"}))
    with pytest.raises(LL2NextPageLimitError):
        client.next_page(LISTING, url)
    assert register.rows == [] and spy.requests == [] and "plan" not in events.log


# --- HY-1, HY-2: control A ------------------------------------------------------------


def test_hy1_heartbeat_then_control_a_then_plan() -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, json=page()))
    client, events = make(register, spy)
    client.list_launches(LISTING)
    assert events.log == ["heartbeat", "plan"]
    assert spy.row_status_at_send == ["sending"]  # HTTP only after the gate commit


def test_hy2_control_a_fails_no_row_no_http() -> None:
    register = MemoryRegister()
    spy = Spy(register)
    client, events = make(register, spy)
    events.importer_open = True
    with pytest.raises(LL2RequestGovernanceError, match="control A") as raised:
        client.list_launches(LISTING)
    assert raised.value.category == "internal_error"
    assert register.rows == [] and spy.requests == []


# --- HY-3, HY-4: control B --------------------------------------------------------------


def test_hy4_control_b_fails_on_an_open_register_transaction() -> None:
    register = MemoryRegister()
    spy = Spy(register)
    client, _ = make(register, spy)
    register.open_transaction = True
    with pytest.raises(LL2RequestGovernanceError, match="control B") as raised:
        client.list_launches(LISTING)
    assert raised.value.category == "internal_error"
    (row,) = register.rows
    assert (row["status"], row["possibly_delivered"], row["error_category"], row["summary"]) == (
        "transport_error", False, "internal_error", SUMMARY_TRANSPORT_NOT_STARTED)
    assert spy.requests == []


def test_hy4_control_b_fails_on_an_importer_transaction_opened_after_plan() -> None:
    register = MemoryRegister()
    spy = Spy(register)
    client, events = make(register, spy)
    original_gate = register.gate

    def gate(handle):
        result = original_gate(handle)
        events.importer_open = True  # e.g. a lazy load between gate and transport
        return result

    register.gate = gate
    with pytest.raises(LL2RequestGovernanceError, match="control B"):
        client.list_launches(LISTING)
    assert register.statuses() == ["transport_error"] and spy.requests == []


# --- HY-6, HY-8: heartbeat before every attempt -----------------------------------------


def test_hy6_heartbeat_before_every_attempt_and_retry_rows() -> None:
    def boom(request):
        raise httpx.ConnectError("refused", request=request)

    register = MemoryRegister()
    spy = Spy(register, boom, httpx.Response(503), httpx.Response(429, headers={"Retry-After": "1"}),
              httpx.Response(200, json=page()))
    client, events = make(register, spy)
    client.list_launches(LISTING)
    assert events.log.count("plan") == 4
    # A heartbeat precedes each plan (the on_wait heartbeats of the 429
    # wait come in addition).
    for index, entry in enumerate(events.log):
        if entry == "plan":
            assert events.log[index - 1] == "heartbeat"
    assert [(r["status"], r["retry_reason"]) for r in register.rows] == [
        ("transport_error", None), ("completed", "network_error"),
        ("completed", "http_5xx"), ("completed", "after_rate_limit_wait")]
    assert [r["retry_of"] for r in register.rows] == [None, 1, 2, 3]
    assert all(r["parameters"] == LISTING.stored() for r in register.rows)
    assert register.rows[0]["possibly_delivered"] is True   # no type proven not sent
    assert [r["error_category"] for r in register.rows] == [
        "network", "source_error", "rate_limit", None]


def test_hy8_heartbeat_failure_stops_before_plan() -> None:
    register = MemoryRegister()
    spy = Spy(register)
    client, events = make(register, spy)
    events.fail_heartbeat = LL2ImportRunNotRunningError("No request was sent.")
    with pytest.raises(LL2ImportRunNotRunningError):
        client.list_launches(LISTING)
    assert register.rows == [] and spy.requests == [] and "plan" not in events.log


def test_budget_refusal_creates_no_row() -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, json=page()))
    client, _ = make(register, spy, max_requests_per_run=1)
    client.list_launches(LISTING)
    with pytest.raises(LL2BudgetExceededError):
        client.list_launches(LISTING)
    assert len(register.rows) == 1 and len(spy.requests) == 1


# --- Classification (9.4; decisions 71, 72, 82) ------------------------------------------


class BrokenBody(httpx.SyncByteStream):
    def __iter__(self):
        yield b'{"count": 0, '
        raise httpx.ReadError("connection reset")


class Chunks(httpx.SyncByteStream):
    def __init__(self, *chunks: bytes):
        self.chunks = chunks

    def __iter__(self):
        yield from self.chunks


def test_body_read_error_is_completed_read_error_and_retried() -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, stream=BrokenBody()),
              httpx.Response(200, json=page()))
    client, _ = make(register, spy)
    client.list_launches(LISTING)
    first, second = register.rows
    assert (first["status"], first["http_status"], first["body_status"],
            first["error_category"]) == ("completed", 200, "read_error", "network")
    assert (second["retry_of"], second["retry_reason"]) == (1, "network_error")


def test_decode_error_is_completed_decode_error_and_raised() -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, headers={"Content-Encoding": "gzip"},
                                       stream=Chunks(b"not gzip at all")))
    client, _ = make(register, spy)
    with pytest.raises(httpx.DecodingError):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert (row["status"], row["body_status"], row["error_category"]) == (
        "completed", "decode_error", "parse_error")


def test_unclassified_error_before_headers_is_unknown() -> None:
    def odd(request):
        raise RuntimeError("unexpected")

    register = MemoryRegister()
    spy = Spy(register, odd)
    client, _ = make(register, spy)
    with pytest.raises(RuntimeError):
        client.list_launches(LISTING)
    assert register.statuses() == ["unknown"]
    assert register.rows[0]["error_category"] == "unknown_error"


def test_transport_errors_exhaust_as_network_error() -> None:
    def boom(request):
        raise httpx.ReadTimeout("slow", request=request)

    register = MemoryRegister()
    spy = Spy(register, boom, boom, boom)
    client, _ = make(register, spy)
    with pytest.raises(LL2NetworkError):
        client.list_launches(LISTING)
    assert register.statuses() == ["transport_error"] * 3
    assert all(r["possibly_delivered"] for r in register.rows)


def test_invalid_json_after_a_complete_body_stays_completed() -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, content=b"<html>"))
    client, _ = make(register, spy)
    with pytest.raises(LL2ParseError):
        client.list_launches(LISTING)
    assert (register.rows[0]["status"], register.rows[0]["body_status"]) == (
        "completed", "complete")


def test_source_errors_are_finalised_with_their_category() -> None:
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(418))
    client, _ = make(register, spy)
    with pytest.raises(LL2SourceError):
        client.list_launches(LISTING)
    assert (register.rows[0]["http_status"], register.rows[0]["error_category"]) == (
        418, "source_error")


def test_body_progress_heartbeat_while_reading() -> None:
    clock = {"t": 0.0}

    def monotonic() -> float:
        clock["t"] += 31.0
        return clock["t"]

    body = json.dumps(page()).encode()
    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, stream=Chunks(*[body[i:i + 4]
                                                           for i in range(0, len(body), 4)])))
    client, events = make(register, spy, monotonic=monotonic)
    client.list_launches(LISTING)
    assert events.log.count("heartbeat") > 1  # before_attempt plus progress heartbeats


def test_run_ended_during_body_is_completed_read_error_internal() -> None:
    clock = {"t": 0.0}

    def monotonic() -> float:
        clock["t"] += 61.0
        return clock["t"]

    register = MemoryRegister()
    spy = Spy(register, httpx.Response(200, stream=Chunks(b'{"count"', b': 0}')))
    client, events = make(register, spy, monotonic=monotonic)
    original = events.heartbeat
    calls = {"n": 0}

    def heartbeat():
        calls["n"] += 1
        if calls["n"] > 1:
            raise LL2ImportRunNotRunningError("run ended")
        original()

    client._on_body_progress = heartbeat
    client._before_attempt = heartbeat
    with pytest.raises(LL2ImportRunNotRunningError):
        client.list_launches(LISTING)
    (row,) = register.rows
    assert (row["status"], row["body_status"], row["error_category"], row["summary"]) == (
        "completed", "read_error", "internal_error", "import_run_not_running")


# --- Gate refusals (9.5, 9.6; D13, D14, decisions 74, 81, 87) ------------------------------


def test_d13_unresolved_request_is_rate_limit() -> None:
    register = MemoryRegister()
    register.refuse = ("unresolved_request", "rate_limit")
    spy = Spy(register)
    client, _ = make(register, spy)
    with pytest.raises(LL2RequestGateRefusedError) as raised:
        client.list_launches(LISTING)
    assert raised.value.category == "rate_limit"
    assert "not an HTTP 429" in str(raised.value) and "fail-stale" in str(raised.value)
    assert register.statuses() == ["not_sent"] and spy.requests == []


def test_own_run_ended_at_the_gate_is_decision_81() -> None:
    register = MemoryRegister()
    register.refuse = ("import_run_not_running", "internal_error")
    spy = Spy(register)
    client, _ = make(register, spy)
    with pytest.raises(LL2ImportRunNotRunningError):
        client.list_launches(LISTING)
    assert spy.requests == []


def test_d14_throttle_refused_while_running_is_unavailable() -> None:
    register = MemoryRegister()
    register.refuse = ("unresolved_request", "rate_limit")
    spy = Spy(register)
    client, _ = make(register, spy)
    assert client.throttle_status() is None
    assert register.statuses() == ["not_sent"] and spy.requests == []


def test_decision_87_throttle_with_ended_run_raises() -> None:
    register = MemoryRegister()
    register.refuse = ("import_run_not_running", "internal_error")
    spy = Spy(register)
    client, _ = make(register, spy)
    with pytest.raises(LL2ImportRunNotRunningError):
        client.throttle_status()


def test_throttle_http_error_is_unavailable_and_finalised() -> None:
    def boom(request):
        raise httpx.ConnectError("refused", request=request)

    register = MemoryRegister()
    spy = Spy(register, boom)
    client, _ = make(register, spy)
    assert client.throttle_status() is None
    assert register.statuses() == ["transport_error"]


# --- N3 at client level (decisions 136, 144) ----------------------------------------------


def test_already_recovered_finalisation_stops_processing() -> None:
    register = MemoryRegister()
    register.recovered.add(1)
    spy = Spy(register, httpx.Response(200, json=page()))
    client, _ = make(register, spy)
    with pytest.raises(LL2ImportRunNotRunningError):
        client.list_launches(LISTING)
    assert len(spy.requests) == 1  # no second attempt, no second finalisation


# --- CG-9 (client part): sealing ---------------------------------------------------


def test_cg9_sealed_client_refuses_without_row_or_http() -> None:
    register = MemoryRegister()
    spy = Spy(register)
    client, events = make(register, spy)
    client.seal()
    with pytest.raises(LL2RequestGovernanceError, match="sealed"):
        client.list_launches(LISTING)
    with pytest.raises(LL2RequestGovernanceError, match="sealed"):
        client.throttle_status()
    assert register.rows == [] and spy.requests == [] and events.log == []
