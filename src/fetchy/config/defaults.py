"""Default configuration values and validation limits."""

from __future__ import annotations

from pathlib import Path

from fetchy.domain.enums import ExistingFilePolicy
from fetchy.domain.models import AppSettings

CONFIG_VERSION = 1

DEFAULT_FILENAME_TEMPLATE = "%(title)s [%(id)s].%(ext)s"
DEFAULT_MAX_CONCURRENT_DOWNLOADS = 2
MAX_CONCURRENT_DOWNLOADS = 8
MIN_CONCURRENT_DOWNLOADS = 1
DEFAULT_SUBTITLE_LANGUAGE = "en"

VIDEO_QUALITIES = ("best", "2160p", "1440p", "1080p", "720p", "480p", "worst")
VIDEO_CONTAINERS = ("mp4", "mkv", "auto")
AUDIO_FORMATS = ("best", "mp3", "m4a", "opus", "flac", "wav")
INTERFACE_LANGUAGES = ("auto", "en", "ru")
THEMES = (
    "fetchy",
    "fetchy-light",
    "nord",
    "dracula",
    "gruvbox",
    "solarized-dark",
    "solarized-light",
    "catppuccin-mocha",
    "tokyo-night",
    "monokai",
)
COOKIE_BROWSERS = (
    "",
    "chrome",
    "chromium",
    "firefox",
    "brave",
    "edge",
    "opera",
    "safari",
    "vivaldi",
)
EXISTING_FILE_POLICIES = tuple(policy.value for policy in ExistingFilePolicy)


def default_download_directory() -> Path:
    """Return the default download destination."""
    return Path.home() / "Downloads" / "Fetchy"


def default_settings() -> AppSettings:
    """Return the built-in defaults used when no configuration is present."""
    return AppSettings(
        download_directory=default_download_directory(),
        max_concurrent_downloads=DEFAULT_MAX_CONCURRENT_DOWNLOADS,
        filename_template=DEFAULT_FILENAME_TEMPLATE,
        video_quality="best",
        video_container="mp4",
        audio_format="best",
        embed_metadata=True,
        embed_thumbnail=True,
        download_subtitles=False,
        subtitle_language=DEFAULT_SUBTITLE_LANGUAGE,
        interface_language="auto",
        theme="fetchy",
        existing_file_policy=ExistingFilePolicy.SKIP,
    )
