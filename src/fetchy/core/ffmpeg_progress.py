"""Parse machine-readable ffmpeg ``-progress`` output."""

from __future__ import annotations

from fetchy.domain.models import MediaProgress


class FFmpegProgressParser:
    """Accumulate one ffmpeg progress block and emit truthful snapshots."""

    def __init__(self, total_seconds: float | None = None) -> None:
        self.total_seconds = total_seconds
        self.processed_seconds: float | None = None
        self.speed_ratio: float | None = None

    def feed(self, line: str) -> MediaProgress | None:
        key, separator, raw_value = line.strip().partition("=")
        if not separator:
            return None
        value = raw_value.strip()
        if key in {"out_time_us", "out_time_ms"}:
            self.processed_seconds = _microseconds(value)
        elif key == "out_time":
            self.processed_seconds = _timestamp(value)
        elif key == "speed":
            self.speed_ratio = _speed(value)
        elif key == "progress":
            return MediaProgress(
                processed_seconds=self.processed_seconds,
                total_seconds=self.total_seconds,
                speed_ratio=self.speed_ratio,
            )
        return None


def _microseconds(value: str) -> float | None:
    if value in {"", "N/A", "NA"}:
        return None
    try:
        return max(0.0, int(value) / 1_000_000)
    except ValueError:
        return None


def _timestamp(value: str) -> float | None:
    if value in {"", "N/A", "NA"}:
        return None
    parts = value.split(":")
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        return None
    if len(numbers) == 3:
        hours, minutes, seconds = numbers
        return max(0.0, hours * 3600 + minutes * 60 + seconds)
    if len(numbers) == 2:
        minutes, seconds = numbers
        return max(0.0, minutes * 60 + seconds)
    if len(numbers) == 1:
        return max(0.0, numbers[0])
    return None


def _speed(value: str) -> float | None:
    if value in {"", "N/A", "NA"}:
        return None
    try:
        return max(0.0, float(value.removesuffix("x")))
    except ValueError:
        return None
