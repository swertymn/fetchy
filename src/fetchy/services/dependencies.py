"""Detect external yt-dlp and ffmpeg executables without blocking the UI."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
from collections.abc import Callable
from pathlib import Path

from fetchy.domain.models import AppSettings, DependencyReport, DependencyStatus

PROBE_TIMEOUT_SECONDS = 5.0
_FFMPEG_VERSION = re.compile(r"ffmpeg version\s+(\S+)")

VersionParser = Callable[[str], str | None]

_GUIDANCE = {
    "yt-dlp": "Install yt-dlp or set tools.yt_dlp_path in config.toml.",
    "ffmpeg": "Install ffmpeg or set tools.ffmpeg_path in config.toml.",
}


async def detect_dependencies(
    settings: AppSettings, *, timeout: float = PROBE_TIMEOUT_SECONDS
) -> DependencyReport:
    """Probe both tools concurrently. Missing or broken tools are reported, not raised."""
    yt_dlp, ffmpeg = await asyncio.gather(
        _probe(
            "yt-dlp",
            settings.yt_dlp_path,
            ("--version",),
            parse_ytdlp_version,
            timeout,
        ),
        _probe(
            "ffmpeg",
            settings.ffmpeg_path,
            ("-version",),
            parse_ffmpeg_version,
            timeout,
        ),
    )
    return DependencyReport(yt_dlp=yt_dlp, ffmpeg=ffmpeg)


def resolve_executable(configured: str | None, name: str) -> tuple[Path | None, str]:
    """Resolve a configured or PATH executable and return a user-facing error."""
    if configured:
        if "\0" in configured:
            return None, (
                f"Configured {name} path contains an invalid character. {_GUIDANCE[name]}"
            )
        try:
            candidate = Path(configured).expanduser()
        except (RuntimeError, OSError):
            return None, (
                f"Configured {name} path could not be expanded: {configured}. {_GUIDANCE[name]}"
            )
        if candidate.parent == Path(".") and not candidate.is_absolute():
            found = shutil.which(configured)
            if found is None:
                return None, (
                    f"Configured {name} executable was not found: {configured}. {_GUIDANCE[name]}"
                )
            return Path(found), ""

        if not candidate.is_absolute():
            return None, (
                f"Configured {name} path must be absolute: {configured}. {_GUIDANCE[name]}"
            )
        if not candidate.is_file():
            return None, (f"Configured {name} path does not exist: {candidate}. {_GUIDANCE[name]}")
        if not os.access(candidate, os.X_OK):
            return None, (
                f"Configured {name} path is not executable: {candidate}. {_GUIDANCE[name]}"
            )
        return candidate, ""

    found = shutil.which(name)
    if found is None:
        return None, f"{name} was not found on PATH. {_GUIDANCE[name]}"
    return Path(found), ""


async def _probe(
    name: str,
    configured_path: str | None,
    arguments: tuple[str, ...],
    parse_version: VersionParser,
    timeout: float,
) -> DependencyStatus:
    executable, error = resolve_executable(configured_path, name)
    if executable is None:
        return DependencyStatus(name=name, available=False, detail=error)

    try:
        process = await asyncio.create_subprocess_exec(
            str(executable),
            *arguments,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except (OSError, ValueError) as exc:
        detail = getattr(exc, "strerror", None) or str(exc)
        return DependencyStatus(
            name=name,
            available=False,
            path=executable,
            detail=f"Could not start {name}: {detail}. {_GUIDANCE[name]}",
        )

    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except TimeoutError:
        process.kill()
        await process.wait()
        return DependencyStatus(
            name=name,
            available=False,
            path=executable,
            detail=f"{name} did not respond within {timeout:g} seconds.",
        )
    except asyncio.CancelledError:
        process.kill()
        await process.wait()
        raise

    if process.returncode != 0:
        detail = _first_line(stderr) or f"{name} exited with code {process.returncode}."
        return DependencyStatus(
            name=name,
            available=False,
            path=executable,
            detail=detail,
        )

    version = parse_version(stdout.decode("utf-8", errors="replace"))
    if version is None:
        return DependencyStatus(
            name=name,
            available=False,
            path=executable,
            detail=f"Could not determine the {name} version.",
        )
    return DependencyStatus(
        name=name,
        available=True,
        path=executable,
        version=version,
    )


def parse_ytdlp_version(output: str) -> str | None:
    """Extract a version from ``yt-dlp --version`` output."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines:
        return None
    version = lines[-1]
    if version.startswith("yt-dlp "):
        version = version.removeprefix("yt-dlp ").strip()
    return version or None


def parse_ffmpeg_version(output: str) -> str | None:
    """Extract a version from the first line of ``ffmpeg -version`` output."""
    match = _FFMPEG_VERSION.search(output)
    if match is None:
        return None
    return match.group(1)


def _first_line(output: bytes) -> str:
    text = output.decode("utf-8", errors="replace").strip()
    if not text:
        return ""
    return text.splitlines()[0][:200]
