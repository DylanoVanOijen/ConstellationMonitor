"""The pure decision function of the gate (implementation design 5.3).

``decide(now, facts)`` performs no database action. The register reads
the facts inside the gate transaction, after the scope lock, and runs the
read-only policy hooks; this function only applies the fixed order
(D28 decision 111, D29 decision 112). The first applicable check decides
and a refusal always takes precedence over a deferral:

1. own request still ``planned`` (otherwise rule 7 of 5.2.1);
2. own ``ImportRun`` ``running``, else ``import_run_not_running``;
3. no unresolved request in the scope, else ``unresolved_request``;
4. hard refusals: (a) ``extra_refusal``, (b) ``schedule_allows``,
   (c) ``class_slot``;
5. account-wide windows: ``DEFER``.

The register may stop reading facts once a check applies; a later fact
is then ``None`` (not evaluated). ``decide`` reaches a fact only when all
earlier checks passed, and refuses to decide on a fact that was not
evaluated.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from app.ingestion.requests.policy import AccountWindow, HookResult
from app.ingestion.requests.vocabulary import (
    REASON_IMPORT_RUN_NOT_RUNNING,
    REASON_UNRESOLVED_REQUEST,
    RECOVERY_ERROR_CATEGORY,
)

DecisionKind = Literal["allow", "refuse", "defer", "recovered", "invariant"]


@dataclass(frozen=True)
class CountedRow:
    """A row of the scope that meets the counting predicate (5.3): its
    start of sending and its request class."""

    sending_started_at: datetime
    request_class: str


@dataclass(frozen=True)
class WindowFact:
    """The candidate rows of one account window, ascending by
    ``(sending_started_at, id)``. ``decide`` applies the strict bound and
    the non-counting classes itself."""

    window: AccountWindow
    rows: tuple[CountedRow, ...]


@dataclass(frozen=True)
class GateFacts:
    request_status: str
    request_error_category: str | None = None
    run_status: str | None = None
    unresolved: bool | None = None
    extra_refusal: HookResult | None = None
    schedule: HookResult | None = None
    class_slot: HookResult | None = None
    windows: tuple[WindowFact, ...] | None = None
    non_counting_classes: frozenset[str] = frozenset()


@dataclass(frozen=True)
class GateDecision:
    kind: DecisionKind
    reason: str | None = None
    error_category: str | None = None
    until: datetime | None = None
    now: datetime | None = None


class FactNotEvaluated(RuntimeError):
    """``decide`` reached a check whose fact was not read (a defect of the
    caller)."""


def _required(value, name: str):
    if value is None:
        raise FactNotEvaluated(f"gate fact '{name}' was not evaluated")
    return value


def window_until(now: datetime, window: AccountWindow,
                 rows: tuple[CountedRow, ...],
                 non_counting_classes: frozenset[str] = frozenset()) -> datetime | None:
    """``None`` when the window allows; otherwise the next permitted time.

    The count ``c`` covers the rows of a counting class with
    ``sending_started_at > now - w`` (strict bound). ``c >= N`` defers
    until ``t_(c-N+1) + w`` with the counted starts ordered ascending; at
    exactly that time the row ``t_(c-N+1)`` is outside the window and the
    gate may allow.
    """
    lower = now - window.window
    counted = sorted(
        row.sending_started_at
        for row in rows
        if row.sending_started_at > lower
        and row.request_class not in non_counting_classes
    )
    count = len(counted)
    if count < window.limit:
        return None
    return counted[count - window.limit] + window.window


def decide(now: datetime, facts: GateFacts) -> GateDecision:
    # 1. Own request status (rule 7 of 5.2.1 when not planned).
    if facts.request_status != "planned":
        if (facts.request_status in ("not_sent", "unknown")
                and facts.request_error_category == RECOVERY_ERROR_CATEGORY):
            return GateDecision("recovered", now=now)
        return GateDecision("invariant", now=now)

    # 2. Own run.
    if _required(facts.run_status, "run_status") != "running":
        return GateDecision("refuse", REASON_IMPORT_RUN_NOT_RUNNING,
                            "internal_error", now=now)

    # 3. Unresolved requests in the scope (D13).
    if _required(facts.unresolved, "unresolved"):
        return GateDecision("refuse", REASON_UNRESOLVED_REQUEST, "rate_limit", now=now)

    # 4. Hard refusals, in the order of decision 112.
    for name in ("extra_refusal", "schedule", "class_slot"):
        result: HookResult = _required(getattr(facts, name), name)
        if result.refused:
            return GateDecision("refuse", result.reason, result.error_category, now=now)

    # 5. Account windows: the maximum `until` over the deferring windows.
    untils = [
        until
        for fact in _required(facts.windows, "windows")
        if (until := window_until(now, fact.window, fact.rows,
                                  facts.non_counting_classes)) is not None
    ]
    if untils:
        return GateDecision("defer", until=max(untils), now=now)
    return GateDecision("allow", now=now)


def defer_wait(now: datetime, until: datetime) -> timedelta:
    """The wait after ``DEFER``: ``until - now``, both database times of
    the same gate transaction, never compared with an application clock."""
    return until - now
