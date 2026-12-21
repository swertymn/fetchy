"""Tests for centralized yt-dlp argument construction."""

from __future__ import annotations

from pathlib import Path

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


def test_inspect_command_uses_js_runtime_and_remote_ejs() -> None:
    arguments = build_inspect_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc123",
        js_runtime="node",
        remote_components=True,
    )

    assert arguments[arguments.index("--js-runtimes") + 1] == "node"
    assert arguments[arguments.index("--remote-components") + 1] == "ejs:github"


def test_deno_is_the_default_js_runtime() -> None:
    arguments = build_inspect_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc123",
        js_runtime="deno",
    )

    assert "--js-runtimes" not in arguments
    assert "--remote-components" not in arguments


def test_inspect_command_applies_cookies_file() -> None:
    cookies = Path("/home/user/.config/fetchy/cookies.txt")
    arguments = build_inspect_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc123",
        cookies_file=cookies,
    )

    assert arguments[arguments.index("--cookies") + 1] == str(cookies)
    assert "--cookies-from-browser" not in arguments


def test_inspect_command_applies_browser_cookies() -> None:
    arguments = build_inspect_command(
        "yt-dlp",
        "https://www.youtube.com/watch?v=abc123",
        cookies_browser="firefox",
    )

    assert arguments[arguments.index("--cookies-from-browser") + 1] == "firefox"
    assert "--cookies" not in arguments
