"""Fetchy — a keyboard-first TUI for downloading YouTube media with yt-dlp."""

from importlib.metadata import PackageNotFoundError, version

__version__ = "1.0.2"


def installed_version() -> str:
    """Return the installed package version, or the source version when not installed."""
    try:
        return version("fetchy")
    except PackageNotFoundError:
        return __version__
