"""Tests for shared time-range parsing."""

from __future__ import annotations

import pytest

from fetchy.core.time_range import TimeRangeError, format_time, parse_time_range


def test_parse_both_boundaries() -> None:
    time_range = parse_time_range("00:30", "01:02:03")

    assert time_range is not None
    assert time_range.start_seconds == 30.0
    assert time_range.end_seconds == 3723.0
    assert time_range.duration_seconds == 3693.0
    assert time_range.ytdlp_section() == "00:00:30-01:02:03"


def test_parse_open_ended_ranges() -> None:
    start_only = parse_time_range("90:00", "")
    end_only = parse_time_range("", "00:45")

    assert start_only is not None
    assert start_only.ytdlp_section() == "01:30:00-inf"
    assert start_only.duration_seconds is None
    assert end_only is not None
    assert end_only.start_seconds is None
    assert end_only.end_seconds == 45.0
    assert end_only.duration_seconds == 45.0
    assert end_only.ytdlp_section() == "00:00:00-00:00:45"


def test_empty_range_is_none() -> None:
    assert parse_time_range("", "") is None


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("30", ""),
        ("00:99", ""),
        ("00:30:99", ""),
        ("00:30", "00:20"),
        ("00:30", "00:30"),
    ],
)
def test_invalid_ranges_raise(start: str, end: str) -> None:
    with pytest.raises(TimeRangeError):
        parse_time_range(start, end)


def test_format_time() -> None:
    assert format_time(0) == "00:00:00"
    assert format_time(30.5) == "00:00:30.5"
    assert format_time(3723.25) == "01:02:03.25"
