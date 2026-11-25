"""Integration tests for dependency probing and subprocess lifecycle."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

from fetchy.config.defaults import default_settings
from fetchy.services.dependencies import detect_dependencies

GOOD_TOOL = """
import sys

if "--version" in sys.argv:
    print("2026.11.25")
elif "-version" in sys.argv:
    print("ffmpeg version 7.1.1 Copyright (c) test")
else:
    print("unexpected arguments", file=sys.stderr)
    raise SystemExit(2)
"""

FAILING_TOOL = """
import sys

print("boom: tool failed", file=sys.stderr)
raise SystemExit(3)
"""

SLEEPING_TOOL = """
import time

time.sleep(10)
"""


def _write_executable(path: Path, body: str) -> Path:
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(0o755)
    return path


async def test_probes_versions_from_executables(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "fake-tool", GOOD_TOOL)
    settings = replace(default_settings(), yt_dlp_path=str(tool), ffmpeg_path=str(tool))

    report = await detect_dependencies(settings, timeout=5.0)

    assert report.yt_dlp.available
    assert report.yt_dlp.version == "2026.11.25"
    assert report.ffmpeg.available
    assert report.ffmpeg.version == "7.1.1"
    assert report.all_available


async def test_missing_executables_are_reported(tmp_path: Path) -> None:
    settings = replace(
        default_settings(),
        yt_dlp_path=str(tmp_path / "missing-yt-dlp"),
        ffmpeg_path=str(tmp_path / "missing-ffmpeg"),
    )

    report = await detect_dependencies(settings, timeout=2.0)

    assert not report.yt_dlp.available
    assert not report.ffmpeg.available
    assert "does not exist" in report.yt_dlp.detail
    assert "does not exist" in report.ffmpeg.detail


async def test_nonzero_exit_is_reported(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "failing-tool", FAILING_TOOL)
    settings = replace(default_settings(), yt_dlp_path=str(tool), ffmpeg_path=str(tool))

    report = await detect_dependencies(settings, timeout=5.0)

    assert not report.yt_dlp.available
    assert "boom" in report.yt_dlp.detail
    assert not report.ffmpeg.available
    assert "boom" in report.ffmpeg.detail


async def test_timeout_is_reported_when_tool_hangs(tmp_path: Path) -> None:
    tool = _write_executable(tmp_path / "sleeping-tool", SLEEPING_TOOL)
    settings = replace(default_settings(), yt_dlp_path=str(tool), ffmpeg_path=str(tool))

    report = await detect_dependencies(settings, timeout=0.2)

    assert not report.yt_dlp.available
    assert "did not respond" in report.yt_dlp.detail
    assert not report.ffmpeg.available
    assert "did not respond" in report.ffmpeg.detail
