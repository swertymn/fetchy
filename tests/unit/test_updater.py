"""Tests for yt-dlp version checking and update results."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from fetchy.core.process_runner import ProcessResult
from fetchy.services.updater import (
    check_latest_versions,
    fetch_latest_fetchy_version,
    fetch_latest_version,
    is_newer_version,
    is_pipx_managed,
    update_fetchy,
    update_ytdlp,
)


def test_version_comparison() -> None:
    assert is_newer_version("2026.11.23", "2026.10.26")
    assert not is_newer_version("2026.10.26", "2026.10.26")
    assert not is_newer_version("2026.9.30", "2026.10.26")


async def test_latest_version_can_be_injected() -> None:
    async def fake() -> str:
        return "2026.11.23"

    assert await fetch_latest_version(fake) == "2026.11.23"
    assert await fetch_latest_fetchy_version(fake) == "2026.11.23"


async def test_check_latest_versions_reports_errors_independently() -> None:
    async def fake_fetchy() -> str:
        return "1.1.3"

    async def failing_ytdlp() -> str:
        raise RuntimeError("offline")

    check = await check_latest_versions(
        fetchy_fetcher=fake_fetchy,
        yt_dlp_fetcher=failing_ytdlp,
    )

    assert check.fetchy_latest == "1.1.3"
    assert check.fetchy_error is None
    assert check.yt_dlp_latest is None
    assert check.yt_dlp_error is not None
    assert "offline" in check.yt_dlp_error


async def test_fetchy_update_downloads_installer_and_runs_update(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []

    def fake_download(destination: Path, *, timeout: float = 30.0) -> None:
        destination.write_text("#!/bin/sh\n", encoding="utf-8")

    async def fake_run(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        calls.append(list(arguments))
        return ProcessResult(0, b"Fetchy updated.\n", b"", timed_out=False)

    monkeypatch.setattr("fetchy.services.updater._download_fetchy_installer", fake_download)
    monkeypatch.setattr("fetchy.services.updater.run_process", fake_run)

    result = await update_fetchy(version="1.1.4")

    assert result.returncode == 0
    assert "1.1.4" in result.summary
    assert "restart" in result.summary.lower()
    assert len(calls) == 1
    assert calls[0][0].endswith("sh")
    assert calls[0][1].endswith("fetchy.sh")
    assert calls[0][2:] == ["update", "--yes"]


async def test_fetchy_update_reports_download_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_download(destination: Path, *, timeout: float = 30.0) -> None:
        raise RuntimeError("offline")

    async def unexpected_run(*args: object, **kwargs: object) -> ProcessResult:
        raise AssertionError("installer must not run after a download error")

    monkeypatch.setattr("fetchy.services.updater._download_fetchy_installer", failing_download)
    monkeypatch.setattr("fetchy.services.updater.run_process", unexpected_run)

    result = await update_fetchy()

    assert result.returncode != 0
    assert "could not be updated" in result.summary.lower()
    assert "offline" in result.detail


async def test_fetchy_update_reports_installer_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_download(destination: Path, *, timeout: float = 30.0) -> None:
        destination.write_text("#!/bin/sh\n", encoding="utf-8")

    async def failing_run(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        return ProcessResult(1, b"", b"permission denied", timed_out=False)

    monkeypatch.setattr("fetchy.services.updater._download_fetchy_installer", fake_download)
    monkeypatch.setattr("fetchy.services.updater.run_process", failing_run)

    result = await update_fetchy()

    assert result.returncode == 1
    assert "could not be updated" in result.summary.lower()
    assert "permission denied" in result.detail


async def test_update_result_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_run(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        return ProcessResult(0, b"Updated yt-dlp\n", b"", timed_out=False)

    monkeypatch.setattr("fetchy.services.updater.run_process", fake_run)

    result = await update_ytdlp("/usr/bin/yt-dlp")

    assert result.returncode == 0
    assert "updated" in result.summary.lower()
    assert "Updated yt-dlp" in result.detail


async def test_update_failure_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_run(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        return ProcessResult(1, b"", b"update failed", timed_out=False)

    monkeypatch.setattr("fetchy.services.updater.run_process", fake_run)

    result = await update_ytdlp("/usr/bin/yt-dlp")

    assert result.returncode == 1
    assert "could not update" in result.summary.lower()
    assert "update failed" in result.detail


def test_pipx_managed_executable_is_detected(tmp_path: Path) -> None:
    real = tmp_path / "pipx" / "venvs" / "yt-dlp" / "bin" / "yt-dlp"
    real.parent.mkdir(parents=True)
    real.write_text("#!/bin/sh\n", encoding="utf-8")
    link = tmp_path / "bin" / "yt-dlp"
    link.parent.mkdir()
    link.symlink_to(real)

    assert is_pipx_managed(link)
    assert not is_pipx_managed("/usr/bin/yt-dlp")


async def test_pipx_managed_ytdlp_is_updated_with_pipx(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    async def fake_run(
        arguments: Sequence[str],
        *,
        timeout: float | None = None,
        max_output_bytes: int = 1_000_000,
    ) -> ProcessResult:
        calls.append(list(arguments))
        return ProcessResult(0, b"upgraded yt-dlp\n", b"", timed_out=False)

    monkeypatch.setattr("fetchy.services.updater.run_process", fake_run)
    monkeypatch.setattr("fetchy.services.updater.is_pipx_managed", lambda _: True)

    result = await update_ytdlp("/home/user/.local/bin/yt-dlp", pipx_executable="/usr/bin/pipx")

    assert calls == [["/usr/bin/pipx", "upgrade", "yt-dlp"]]
    assert result.returncode == 0
    assert "pipx" in result.summary.lower()
    assert "upgraded yt-dlp" in result.detail


async def test_pipx_managed_ytdlp_reports_missing_pipx(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("fetchy.services.updater.is_pipx_managed", lambda _: True)
    monkeypatch.setattr("fetchy.services.updater._find_pipx", lambda: None)

    result = await update_ytdlp("/home/user/.local/bin/yt-dlp")

    assert "pipx" in result.summary.lower()
    assert "not found" in result.summary.lower()
