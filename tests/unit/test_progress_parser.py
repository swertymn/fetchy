"""Tests for machine-readable progress parsing."""

from __future__ import annotations

from pathlib import Path

from fetchy.core.progress_parser import (
    PROGRESS_PREFIX,
    parse_output_path,
    parse_progress_line,
)


def test_parses_progress_with_total_bytes() -> None:
    progress = parse_progress_line(f"{PROGRESS_PREFIX}downloading|512|1024|NA|2048.5|3")

    assert progress is not None
    assert progress.status == "downloading"
    assert progress.downloaded_bytes == 512
    assert progress.total_bytes == 1024
    assert not progress.total_is_estimate
    assert progress.speed_bytes_per_second == 2048.5
    assert progress.eta_seconds == 3
    assert progress.percent == 50.0


def test_uses_estimated_total_when_exact_size_is_unknown() -> None:
    progress = parse_progress_line(f"{PROGRESS_PREFIX}downloading|250|NA|1000|NA|NA")

    assert progress is not None
    assert progress.total_bytes == 1000
    assert progress.total_is_estimate
    assert progress.percent == 25.0
    assert progress.speed_bytes_per_second is None
    assert progress.eta_seconds is None


def test_ignores_unrelated_output() -> None:
    assert parse_progress_line("[download] 12% of 1.00MiB") is None
    assert parse_progress_line("fetchy-progress:too|few|fields") is None


def test_parses_final_output_path() -> None:
    assert parse_output_path("fetchy-path:/tmp/video.mp4") == Path("/tmp/video.mp4")
    assert parse_output_path("not a path") is None
    assert parse_output_path("fetchy-path:") is None
