"""Tests for the in-memory and file debug log."""

from __future__ import annotations

from pathlib import Path

from fetchy.services.debug_log import DebugLog


def test_logs_are_kept_in_memory_and_on_disk(tmp_path: Path) -> None:
    debug = DebugLog(tmp_path / "logs" / "fetchy.log")
    try:
        debug.yt_dlp.info("metadata command: yt-dlp --version")
        debug.yt_dlp.warning("first line\nsecond line")
        debug.ffmpeg.warning("\x1b[31mffmpeg merge failed\x1b[0m")
        debug.yt_dlp.info("signed url https://cdn.example/video?token=supersecret&id=ok")

        entries = debug.entries()

        assert any(
            entry.source == "yt-dlp" and "metadata command" in entry.message for entry in entries
        )
        assert any(entry.source == "yt-dlp" and entry.message == "second line" for entry in entries)
        assert any(
            entry.source == "ffmpeg" and entry.message == "ffmpeg merge failed" for entry in entries
        )

        log_text = debug.path.read_text(encoding="utf-8")
        assert "metadata command" in log_text
        assert "ffmpeg merge failed" in log_text
        assert "supersecret" not in log_text
        assert "token=[REDACTED]" in log_text
        assert all("supersecret" not in entry.message for entry in entries)
    finally:
        debug.close()
