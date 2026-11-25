"""Tests for centralized yt-dlp argument construction."""

from __future__ import annotations

from fetchy.core.command_builder import build_inspect_command


def test_inspect_command_is_metadata_only_and_shell_free() -> None:
    arguments = build_inspect_command("/usr/bin/yt-dlp", "https://www.youtube.com/watch?v=abc123")

    assert arguments[0] == "/usr/bin/yt-dlp"
    assert "--ignore-config" in arguments
    assert "--dump-single-json" in arguments
    assert "--flat-playlist" in arguments
    assert "--skip-download" in arguments
    assert "--no-warnings" in arguments
    assert arguments[-1] == "https://www.youtube.com/watch?v=abc123"
    assert all(isinstance(argument, str) for argument in arguments)


def test_url_is_kept_as_one_argument() -> None:
    url = "https://www.youtube.com/watch?v=abc123&list=PL123&index=4"
    arguments = build_inspect_command("yt-dlp", url)

    assert arguments[-1] == url
    assert arguments.count(url) == 1
