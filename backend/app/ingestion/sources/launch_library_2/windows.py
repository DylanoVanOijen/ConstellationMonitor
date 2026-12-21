"""Time-window planning for LL2 listings (design section 3). No I/O.

A window ``[lo, hi]`` is inclusive, in whole UTC seconds, and requested
with ``last_updated__gte=lo`` / ``last_updated__lte=hi``. A window whose
first response has a ``next`` URL is too large and is split into
``k = max(2, ceil(count / (0.8 * page_size)))`` sub-windows that share
their boundary seconds (so fractional ``last_updated`` values on a
boundary are never lost). Windows are processed depth-first in
ascending order.

A window of at most one second cannot be split further (a *tie window*);
it is paged with ``next`` and accepted only after a stable pass
(``TiePass``).
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.ingestion.sources.launch_library_2.schemas import format_api_datetime

FLOOR = datetime(1970, 1, 1, tzinfo=timezone.utc)
ONE_SECOND = timedelta(seconds=1)
SPLIT_FILL = 0.8


def whole_seconds(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        raise ValueError("A window boundary must be timezone-aware")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


@dataclass(frozen=True, order=True)
class Window:
    lo: datetime
    hi: datetime

    def __post_init__(self) -> None:
        for moment in (self.lo, self.hi):
            if moment.tzinfo is None or moment.microsecond:
                raise ValueError("Window boundaries must be aware whole seconds")
        if self.hi < self.lo:
            raise ValueError("Window end before its start")

    @property
    def width_seconds(self) -> int:
        return int((self.hi - self.lo).total_seconds())

    @property
    def is_tie(self) -> bool:
        """At most one second wide: cannot be split further."""
        return self.width_seconds <= 1

    def query_params(self) -> dict[str, str]:
        return {
            "last_updated__gte": format_api_datetime(self.lo),
            "last_updated__lte": format_api_datetime(self.hi),
        }

    def __str__(self) -> str:
        return f"[{format_api_datetime(self.lo)}, {format_api_datetime(self.hi)}]"


def window_to_for(run_start: datetime, commit_lag: timedelta) -> datetime:
    """``window_to`` = run start minus the commit lag, whole seconds."""
    return whole_seconds(run_start - commit_lag)


def incremental_window_from(checkpoint: datetime, overlap: timedelta) -> datetime:
    return max(FLOOR, whole_seconds(checkpoint - overlap))


def split_factor(count: int, page_size: int) -> int:
    if page_size < 1:
        raise ValueError("page_size must be positive")
    return max(2, math.ceil(count / (SPLIT_FILL * page_size)))


def split_window(window: Window, count: int, page_size: int) -> list[Window]:
    """Equal sub-windows in ascending order; adjacent ones share their
    boundary second. A tie window cannot be split."""
    if window.is_tie:
        raise ValueError(f"Window {window} cannot be split")
    width = window.width_seconds
    parts = min(split_factor(count, page_size), width)
    bounds = [
        window.lo + timedelta(seconds=(i * width) // parts)
        for i in range(parts + 1)
    ]
    return [Window(bounds[i], bounds[i + 1]) for i in range(parts)]


class WindowPlanner:
    """Depth-first, ascending queue of windows to request."""

    def __init__(self, root: Window):
        self._pending: deque[Window] = deque([root])

    def __bool__(self) -> bool:
        return bool(self._pending)

    def next_window(self) -> Window | None:
        return self._pending.popleft() if self._pending else None

    def split(self, window: Window, count: int, page_size: int) -> list[Window]:
        children = split_window(window, count, page_size)
        self._pending.extendleft(reversed(children))
        return children


@dataclass
class TiePass:
    """One pass over a tie window (section 3.2).

    Because the window lies in the past its set can only shrink, so a
    pass is accepted only when ``count`` at the start and at the end of
    the pass are equal and the distinct ids seen equal that count.
    """

    start_count: int
    end_count: int | None = None
    ids: set[str] = field(default_factory=set)

    def add_page(self, count: int, ids: list[str]) -> None:
        self.end_count = count
        self.ids.update(ids)

    @property
    def accepted(self) -> bool:
        return (
            self.end_count is not None
            and self.start_count == self.end_count == len(self.ids)
        )


def scope_has_unwindowed_records(c_scope: int, c_after: int, c_window: int) -> bool:
    """Completeness check (section 3.3): scope records that no
    ``last_updated`` window can contain."""
    return c_scope - c_after > c_window
