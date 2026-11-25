"""Tests for executable resolution and version parsing."""

from __future__ import annotations

from pathlib import Path

import pytest

from fetchy.services.dependencies import (
    parse_ffmpeg_version,
    parse_ytdlp_version,
    resolve_executable,
)


def test_parse_ytdlp_version() -> None:
    assert parse_ytdlp_version("2026.11.25\n") == "2026.11.25"
    assert parse_ytdlp_version("warning: something\n2026.11.25\n") == "2026.11.25"
    assert parse_ytdlp_version("yt-dlp 2026.11.25") == "2026.11.25"
    assert parse_ytdlp_version("") is None


def test_parse_ffmpeg_version() -> None:
    output = "ffmpeg version 7.1.1 Copyright (c) 2000-2025 the FFmpeg developers"
    assert parse_ffmpeg_version(output) == "7.1.1"
    assert parse_ffmpeg_version("ffmpeg version n7.0.2-static") == "n7.0.2-static"
    assert parse_ffmpeg_version("not ffmpeg output") is None


def test_configured_absolute_path_is_used(tmp_path: Path) -> None:
    executable = tmp_path / "yt-dlp"
    executable.write_text("#!/bin/sh\n", encoding="utf-8")
    executable.chmod(0o755)

    path, error = resolve_executable(str(executable), "yt-dlp")

    assert path == executable
    assert error == ""


def test_missing_configured_path_reports_guidance(tmp_path: Path) -> None:
    missing = tmp_path / "missing-yt-dlp"

    path, error = resolve_executable(str(missing), "yt-dlp")

    assert path is None
    assert "does not exist" in error
    assert "tools.yt_dlp_path" in error


def test_configured_bare_name_is_resolved_from_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "yt-dlp"
    executable.write_text("#!/bin/sh\n", encoding="utf-8")
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))

    path, error = resolve_executable("yt-dlp", "yt-dlp")

    assert path == executable
    assert error == ""


def test_relative_configured_path_is_rejected() -> None:
    path, error = resolve_executable("bin/yt-dlp", "yt-dlp")

    assert path is None
    assert "must be absolute" in error


def test_unexpandable_configured_path_is_rejected() -> None:
    path, error = resolve_executable("~fetchy-user-that-does-not-exist-12345/yt-dlp", "yt-dlp")

    assert path is None
    assert "could not be expanded" in error


def test_non_executable_file_is_rejected(tmp_path: Path) -> None:
    executable = tmp_path / "yt-dlp"
    executable.write_text("#!/bin/sh\n", encoding="utf-8")
    executable.chmod(0o644)

    path, error = resolve_executable(str(executable), "yt-dlp")

    assert path is None
    assert "not executable" in error
