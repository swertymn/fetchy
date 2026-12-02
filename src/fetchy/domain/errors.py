"""Domain errors with safe, user-facing messages."""

from __future__ import annotations


class FetchyError(Exception):
    """Base class for expected application errors."""


class ConfigError(FetchyError):
    """Reading or writing the configuration failed."""


class InspectionError(FetchyError):
    """A URL inspection failed with a safe explanation and actionable suggestion."""

    def __init__(self, summary: str, *, suggestion: str = "", detail: str = "") -> None:
        super().__init__(summary)
        self.summary = summary
        self.suggestion = suggestion
        self.detail = detail


class InvalidUrlError(InspectionError):
    """The supplied URL is empty or not a supported HTTP(S) URL."""


class ClipboardError(FetchyError):
    """Reading the system clipboard failed."""

    def __init__(self, summary: str, *, suggestion: str = "", detail: str = "") -> None:
        super().__init__(summary)
        self.summary = summary
        self.suggestion = suggestion
        self.detail = detail


class DownloadError(FetchyError):
    """A download could not be started or completed."""

    def __init__(self, summary: str, *, suggestion: str = "", detail: str = "") -> None:
        super().__init__(summary)
        self.summary = summary
        self.suggestion = suggestion
        self.detail = detail


class StorageError(FetchyError):
    """Local storage could not be read or written."""

    def __init__(self, summary: str, *, suggestion: str = "", detail: str = "") -> None:
        super().__init__(summary)
        self.summary = summary
        self.suggestion = suggestion
        self.detail = detail


class FFmpegError(FetchyError):
    """A local ffmpeg operation could not be started or completed."""

    def __init__(self, summary: str, *, suggestion: str = "", detail: str = "") -> None:
        super().__init__(summary)
        self.summary = summary
        self.suggestion = suggestion
        self.detail = detail
