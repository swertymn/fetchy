"""Parse machine-readable yt-dlp progress lines."""

from __future__ import annotations

from pathlib import Path

from fetchy.domain.models import DownloadProgress

PROGRESS_PREFIX = "fetchy-progress:"
PATH_PREFIX = "fetchy-path:"

PROGRESS_TEMPLATE = (
    "download:"
    + PROGRESS_PREFIX
    + "%(progress.status)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|"
    "%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s"
)
PATH_TEMPLATE = f"after_move:{PATH_PREFIX}%(filepath)s"

_UNAVAILABLE = {"", "na", "none", "n/a"}


def parse_progress_line(line: str) -> DownloadProgress | None:
    """Return progress from a Fetchy-tagged line, or None for other output."""
    text = line.strip()
    if not text.startswith(PROGRESS_PREFIX):
        return None
    fields = text[len(PROGRESS_PREFIX) :].split("|")
    if len(fields) != 6:
        return None

    total = _as_int(fields[2])
    estimate = _as_int(fields[3])
    return DownloadProgress(
        status=_as_text(fields[0]),
        downloaded_bytes=_as_int(fields[1]),
        total_bytes=total if total is not None else estimate,
        total_is_estimate=total is None and estimate is not None,
        speed_bytes_per_second=_as_float(fields[4]),
        eta_seconds=_as_int(fields[5]),
    )


def parse_output_path(line: str) -> Path | None:
    """Return the final path from a Fetchy-tagged print line."""
    text = line.strip()
    if not text.startswith(PATH_PREFIX):
        return None
    value = text[len(PATH_PREFIX) :].strip()
    return Path(value) if value else None


def _as_text(value: str) -> str | None:
    text = value.strip()
    return None if text.lower() in _UNAVAILABLE else text


def _as_int(value: str) -> int | None:
    text = value.strip()
    if text.lower() in _UNAVAILABLE:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _as_float(value: str) -> float | None:
    text = value.strip()
    if text.lower() in _UNAVAILABLE:
        return None
    try:
        return float(text)
    except ValueError:
        return None
