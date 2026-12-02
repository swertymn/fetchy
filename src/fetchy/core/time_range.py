"""Parse and format optional time ranges for trimming media."""

from __future__ import annotations

import re
from dataclasses import dataclass

_TIME = re.compile(r"^(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2}(?:\.\d{1,3})?)$")


class TimeRangeError(ValueError):
    """A user-facing time-range validation error."""

    def __init__(self, summary: str, *, suggestion: str = "") -> None:
        super().__init__(summary)
        self.summary = summary
        self.suggestion = suggestion


@dataclass(frozen=True, slots=True)
class TimeRange:
    """Optional start and end offsets in seconds."""

    start_seconds: float | None
    end_seconds: float | None

    @property
    def duration_seconds(self) -> float | None:
        if self.end_seconds is None:
            return None
        return max(0.0, self.end_seconds - (self.start_seconds or 0.0))

    def ytdlp_section(self) -> str:
        start = format_time(self.start_seconds or 0.0)
        end = format_time(self.end_seconds) if self.end_seconds is not None else "inf"
        return f"{start}-{end}"


def parse_time_range(start_raw: str, end_raw: str) -> TimeRange | None:
    """Parse optional ``mm:ss``/``hh:mm:ss`` boundaries."""
    start = _parse_time(start_raw, "start")
    end = _parse_time(end_raw, "end")
    if start is None and end is None:
        return None
    start_seconds = start[1] if start is not None else 0.0
    end_seconds = end[1] if end is not None else None
    if end_seconds is not None and start_seconds >= end_seconds:
        raise TimeRangeError(
            "The trim start must be before the trim end.",
            suggestion="Enter a later end time or leave it empty.",
        )
    return TimeRange(
        start_seconds=None if start is None else start_seconds,
        end_seconds=end_seconds,
    )


def format_time(seconds: float) -> str:
    """Format seconds as ``HH:MM:SS`` with optional milliseconds."""
    total = max(0.0, seconds)
    hours, remainder = divmod(total, 3600)
    minutes, whole_seconds = divmod(remainder, 60)
    value = f"{int(hours):02d}:{int(minutes):02d}:{whole_seconds:06.3f}"
    return value.rstrip("0").rstrip(".")


def _parse_time(raw: str, edge: str) -> tuple[str, float] | None:
    value = raw.strip()
    if not value:
        return None
    match = _TIME.fullmatch(value)
    if match is None:
        raise TimeRangeError(
            _time_error(edge),
            suggestion="Use a time such as 00:30 or 01:02:03.",
        )
    hours_text, minutes_text, seconds_text = match.groups()
    minutes = int(minutes_text)
    seconds = float(seconds_text)
    if seconds >= 60 or (hours_text is not None and minutes >= 60):
        raise TimeRangeError(
            _time_error(edge),
            suggestion="Seconds and minutes must be below 60.",
        )
    hours = int(hours_text) if hours_text is not None else 0
    if hours_text is None:
        extra_hours, minutes = divmod(minutes, 60)
        hours += extra_hours
    total_seconds = hours * 3600 + minutes * 60 + seconds
    return format_time(total_seconds), total_seconds


def _time_error(edge: str) -> str:
    if edge == "start":
        return "Enter the trim start as mm:ss or hh:mm:ss."
    return "Enter the trim end as mm:ss or hh:mm:ss."
