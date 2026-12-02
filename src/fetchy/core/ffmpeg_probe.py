"""Probe media duration through ffprobe without blocking the UI."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from fetchy.core.process_runner import run_process

PROBE_TIMEOUT_SECONDS = 20.0


def resolve_ffprobe(ffmpeg_executable: str) -> str | None:
    """Find ffprobe next to the configured ffmpeg or on ``PATH``."""
    resolved = shutil.which(ffmpeg_executable) or ffmpeg_executable
    path = Path(resolved)
    suffix = path.suffix if path.suffix.lower() in {".exe", ".cmd", ".bat"} else ""
    candidate = path.with_name(f"ffprobe{suffix}")
    if candidate.is_file():
        return str(candidate)
    return shutil.which("ffprobe")


async def probe_duration(
    ffprobe_executable: str | None,
    input_path: Path,
    *,
    logger: logging.Logger | None = None,
) -> float | None:
    """Return the media duration in seconds when ffprobe knows it."""
    if not ffprobe_executable:
        return None
    arguments = [
        ffprobe_executable,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(input_path),
    ]
    try:
        result = await run_process(arguments, timeout=PROBE_TIMEOUT_SECONDS)
    except (OSError, ValueError) as exc:
        if logger is not None:
            logger.warning("ffprobe could not run: %s", exc)
        return None
    if result.returncode != 0 or result.timed_out:
        if logger is not None:
            logger.warning("ffprobe could not read the duration of %s", input_path)
        return None
    try:
        duration = float(result.stdout.decode("utf-8", errors="replace").strip())
    except ValueError:
        return None
    return duration if duration > 0 else None
