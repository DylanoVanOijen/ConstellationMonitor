"""LL2 window planner (no I/O)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.ingestion.sources.launch_library_2.windows import (
    FLOOR,
    TiePass,
    Window,
    WindowPlanner,
    incremental_window_from,
    scope_has_unwindowed_records,
    split_factor,
    split_window,
    window_to_for,
)

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def w(lo_s: int, hi_s: int) -> Window:
    return Window(T0 + timedelta(seconds=lo_s), T0 + timedelta(seconds=hi_s))


def test_window_validation() -> None:
    with pytest.raises(ValueError):
        Window(T0.replace(tzinfo=None), T0.replace(tzinfo=None))
    with pytest.raises(ValueError):
        Window(T0 + timedelta(microseconds=5), T0 + timedelta(seconds=5))
    with pytest.raises(ValueError):
        w(5, 4)


def test_query_params_are_inclusive_whole_seconds() -> None:
    assert w(0, 61).query_params() == {
        "last_updated__gte": "2026-01-01T00:00:00Z",
        "last_updated__lte": "2026-01-01T00:01:01Z",
    }


@pytest.mark.parametrize(
    ("count", "page", "k"),
    [(0, 100, 2), (101, 100, 2), (160, 100, 2), (161, 100, 3), (1000, 100, 13), (9, 5, 3)],
)
def test_split_factor(count, page, k) -> None:
    assert split_factor(count, page) == k


def test_split_shares_boundaries_and_covers_window() -> None:
    parts = split_window(w(0, 100), count=1000, page_size=100)
    assert len(parts) == 13
    assert parts[0].lo == w(0, 0).lo and parts[-1].hi == w(0, 100).hi
    for left, right in zip(parts, parts[1:]):
        assert left.hi == right.lo  # shared boundary second
        assert left.width_seconds >= 1
    assert parts == sorted(parts)


def test_split_never_produces_more_parts_than_seconds() -> None:
    parts = split_window(w(0, 3), count=10_000, page_size=100)
    assert [(p.width_seconds) for p in parts] == [1, 1, 1]
    assert all(p.is_tie for p in parts)


@pytest.mark.parametrize(("lo", "hi"), [(0, 0), (0, 1)])
def test_tie_windows_cannot_be_split(lo, hi) -> None:
    assert w(lo, hi).is_tie
    with pytest.raises(ValueError):
        split_window(w(lo, hi), 500, 100)
    assert not w(0, 2).is_tie


def test_planner_is_depth_first_ascending() -> None:
    planner = WindowPlanner(w(0, 100))
    root = planner.next_window()
    first, second = planner.split(root, count=150, page_size=100)
    assert planner.next_window() == first
    a, b = planner.split(first, count=150, page_size=100)
    assert [planner.next_window() for _ in range(3)] == [a, b, second]
    assert planner.next_window() is None and not planner


def test_tie_pass_stability() -> None:
    stable = TiePass(3)
    stable.add_page(3, ["a", "b"])
    stable.add_page(3, ["c"])
    assert stable.accepted
    shrunk = TiePass(3)
    shrunk.add_page(2, ["a", "b"])
    assert not shrunk.accepted
    shifted = TiePass(3)  # a record moved forward during paging: one id seen twice
    shifted.add_page(3, ["a", "b"])
    shifted.add_page(3, ["b"])
    assert not shifted.accepted
    assert not TiePass(0).accepted  # no page seen


def test_boundaries() -> None:
    start = datetime(2026, 12, 21, 12, 0, 30, 999_999, tzinfo=timezone.utc)
    assert window_to_for(start, timedelta(minutes=5)) == datetime(
        2026, 12, 21, 11, 55, 30, tzinfo=timezone.utc)
    assert incremental_window_from(T0, timedelta(minutes=15)) == T0 - timedelta(minutes=15)
    assert incremental_window_from(FLOOR, timedelta(minutes=15)) == FLOOR
    with pytest.raises(ValueError):
        window_to_for(start.replace(tzinfo=None), timedelta(0))


def test_completeness_rule() -> None:
    assert not scope_has_unwindowed_records(c_scope=10, c_after=2, c_window=8)
    assert scope_has_unwindowed_records(c_scope=10, c_after=2, c_window=7)
