"""Tests for configuration loading, validation, and saving."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fetchy.config.defaults import CONFIG_VERSION, THEMES, default_settings
from fetchy.config.manager import load_settings, save_settings
from fetchy.domain.enums import ExistingFilePolicy
from fetchy.ui.themes import THEMES as BUILT_IN_THEMES


def test_missing_file_uses_defaults(tmp_path: Path) -> None:
    result = load_settings(tmp_path / "missing.toml")

    assert result.settings == default_settings()
    assert result.error is None
    assert result.warnings == ()


def test_every_configured_theme_is_registered() -> None:
    assert set(THEMES) == set(BUILT_IN_THEMES)
    assert len(THEMES) >= 10
    assert all(
        theme.variables.get("button-focus-text-style") == "none"
        for theme in BUILT_IN_THEMES.values()
    )


def test_settings_round_trip(tmp_path: Path) -> None:
    settings = replace(
        default_settings(),
        download_directory=tmp_path / "Media",
        max_concurrent_downloads=4,
        filename_template="%(title)s.%(ext)s",
        video_quality="1080p",
        video_container="mkv",
        audio_format="opus",
        embed_metadata=False,
        embed_thumbnail=False,
        download_subtitles=True,
        subtitle_language="ru,en",
        yt_dlp_path="/opt/yt-dlp",
        ffmpeg_path="~/bin/ffmpeg",
        interface_language="ru",
        theme="nord",
        existing_file_policy=ExistingFilePolicy.OVERWRITE,
        cookies_file=str(tmp_path / "cookies.txt"),
        cookies_browser=None,
    )
    (tmp_path / "cookies.txt").write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    path = tmp_path / "nested" / "config.toml"

    save_settings(path, settings)
    result = load_settings(path)

    assert result.error is None
    assert result.warnings == ()
    assert result.settings == settings


def test_saved_file_declares_current_version(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"

    save_settings(path, default_settings())

    assert f"config_version = {CONFIG_VERSION}" in path.read_text(encoding="utf-8")


def test_malformed_toml_falls_back_to_defaults(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("[general\nnot = valid", encoding="utf-8")

    result = load_settings(path)

    assert result.settings == default_settings()
    assert result.error is not None
    assert "TOML" in result.error


def test_invalid_values_fall_back_with_warnings(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """
config_version = 1

[general]
download_directory = "relative/media"
max_concurrent_downloads = 0
filename_template = ""

[video]
quality = "ultra"
container = "mkv"

[metadata]
embed_metadata = "yes"
subtitle_language = "en;rm"

[tools]
yt_dlp_path = 42
""",
        encoding="utf-8",
    )

    result = load_settings(path)
    defaults = default_settings()

    assert result.error is None
    assert result.settings.download_directory == defaults.download_directory
    assert result.settings.max_concurrent_downloads == defaults.max_concurrent_downloads
    assert result.settings.filename_template == defaults.filename_template
    assert result.settings.video_quality == defaults.video_quality
    assert result.settings.video_container == "mkv"
    assert result.settings.embed_metadata is defaults.embed_metadata
    assert result.settings.subtitle_language == defaults.subtitle_language
    assert result.settings.yt_dlp_path is None
    assert len(result.warnings) >= 5


def test_newer_config_version_uses_defaults(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        "config_version = 99\n\n[general]\nmax_concurrent_downloads = 4\n",
        encoding="utf-8",
    )

    result = load_settings(path)

    assert result.settings == default_settings()
    assert result.error is not None
    assert "newer" in result.error


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """
[general]
max_concurrent_downloads = 3

[future]
something = "unknown"
""",
        encoding="utf-8",
    )

    result = load_settings(path)

    assert result.error is None
    assert result.settings.max_concurrent_downloads == 3


def test_filename_template_with_folders_falls_back(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[general]\nfilename_template = "subdir/%(title)s.%(ext)s"\n',
        encoding="utf-8",
    )

    result = load_settings(path)

    assert result.settings.filename_template == default_settings().filename_template
    assert any("flat filename" in warning for warning in result.warnings)


def test_tilde_in_download_directory_is_expanded(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[general]\ndownload_directory = "~/Videos/Fetchy"\n',
        encoding="utf-8",
    )

    result = load_settings(path)

    assert result.settings.download_directory == Path.home() / "Videos" / "Fetchy"


def test_unexpandable_download_directory_falls_back(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[general]\ndownload_directory = "~fetchy-user-that-does-not-exist-12345/Videos"\n',
        encoding="utf-8",
    )

    result = load_settings(path)

    assert result.settings.download_directory == default_settings().download_directory
    assert any("could not be expanded" in warning for warning in result.warnings)


def test_interface_and_cookie_settings_are_validated(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """
[interface]
language = "de"
theme = "unknown"

[general]
existing_file_policy = "destroy"

[cookies]
file = "/missing/cookies.txt"
browser = "firefox"
""",
        encoding="utf-8",
    )

    result = load_settings(path)
    defaults = default_settings()

    assert result.settings.interface_language == defaults.interface_language
    assert result.settings.theme == defaults.theme
    assert result.settings.existing_file_policy is defaults.existing_file_policy
    assert result.settings.cookies_browser is None
    assert any("does not exist" in warning for warning in result.warnings)
    assert len(result.warnings) >= 5
