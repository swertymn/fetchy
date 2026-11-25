"""Tests for yt-dlp version checking and update results."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from fetchy.core.process_runner import ProcessResult
from fetchy.services.updater import (
    fetch_latest_version,
    is_newer_version,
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
