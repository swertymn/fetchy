"""Integration tests for dependency probing and subprocess lifecycle."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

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


async def test_probes_javascript_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tool = _write_executable(tmp_path / "fake-tool", GOOD_TOOL)
    deno = _write_executable(
        tmp_path / "deno",
        """
import sys
print("deno 2.5.5 (stable, release)")
""",
    )
    monkeypatch.setenv("PATH", str(tmp_path))
    settings = replace(default_settings(), yt_dlp_path=str(tool), ffmpeg_path=str(tool))

    report = await detect_dependencies(settings, timeout=5.0)

    assert report.js_runtime is not None
    assert report.js_runtime.available
    assert report.js_runtime.name == "deno"
    assert report.js_runtime.version == "2.5.5"
    assert report.js_runtime.path == deno


async def test_missing_javascript_runtime_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _write_executable(tmp_path / "fake-tool", GOOD_TOOL)
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    monkeypatch.setenv("PATH", str(empty_bin))
    settings = replace(default_settings(), yt_dlp_path=str(tool), ffmpeg_path=str(tool))

    report = await detect_dependencies(settings, timeout=5.0)

    assert report.js_runtime is not None
    assert not report.js_runtime.available
    assert "Deno" in report.js_runtime.detail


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
