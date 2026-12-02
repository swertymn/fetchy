"""Tests for the ffmpeg progress parser."""

from __future__ import annotations

from fetchy.core.ffmpeg_progress import FFmpegProgressParser


def test_progress_block_reports_percent_and_speed() -> None:
    parser = FFmpegProgressParser(total_seconds=100)

    assert parser.feed("out_time_us=25000000\n") is None
    assert parser.feed("speed=1.50x\n") is None
    progress = parser.feed("progress=continue\n")

    assert progress is not None
    assert progress.percent == 25.0
    assert progress.processed_seconds == 25.0
    assert progress.speed_ratio == 1.5


def test_timestamp_is_used_when_microseconds_are_absent() -> None:
    parser = FFmpegProgressParser(total_seconds=60)

    parser.feed("out_time=00:00:30.000000\n")
    progress = parser.feed("progress=end\n")

    assert progress is not None
    assert progress.processed_seconds == 30.0
    assert progress.percent == 50.0


def test_unknown_values_stay_unknown() -> None:
    parser = FFmpegProgressParser(total_seconds=None)

    parser.feed("out_time_us=N/A\n")
    parser.feed("speed=N/A\n")
    progress = parser.feed("progress=continue\n")

    assert progress is not None
    assert progress.processed_seconds is None
    assert progress.speed_ratio is None
    assert progress.percent is None


def test_ignores_unrelated_lines() -> None:
    parser = FFmpegProgressParser(total_seconds=10)

    assert parser.feed("not a progress line\n") is None
    assert parser.feed("frame=42\n") is None
