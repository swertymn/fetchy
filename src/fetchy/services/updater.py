"""yt-dlp version checking and explicit manual updates."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

from fetchy.core.process_runner import run_process
from fetchy.domain.errors import DownloadError

LATEST_RELEASE_URL = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"


@dataclass(frozen=True, slots=True)
class UpdateResult:
    returncode: int
    summary: str
    detail: str = ""


async def fetch_latest_version(
    fetcher: Callable[[], Awaitable[str]] | None = None,
    *,
    timeout: float = 10.0,
) -> str:
    """Fetch the latest yt-dlp release tag."""
    if fetcher is not None:
        return await fetcher()

    def _fetch() -> str:
        request = Request(
            LATEST_RELEASE_URL,
            headers={"User-Agent": "Fetchy", "Accept": "application/vnd.github+json"},
        )
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        tag = payload.get("tag_name")
        if not isinstance(tag, str) or not tag.strip():
            raise DownloadError("The latest yt-dlp version could not be determined.")
        return tag.strip().lstrip("v")

    return await asyncio.to_thread(_fetch)


def is_newer_version(latest: str, current: str) -> bool:
    """Compare date-like yt-dlp versions without assuming semver."""

    def parts(value: str) -> tuple[int, ...]:
        normalized = value.strip().lstrip("v").replace("-", ".")
        numbers: list[int] = []
        for part in normalized.split("."):
            digits = "".join(character for character in part if character.isdigit())
            if digits:
                numbers.append(int(digits))
        return tuple(numbers)

    return parts(latest) > parts(current)


def is_pipx_managed(executable: str | Path) -> bool:
    """Whether a yt-dlp executable resolves inside a pipx environment."""
    try:
        resolved = Path(executable).expanduser().resolve()
    except (OSError, RuntimeError):
        return False
    parts = resolved.parts
    return any(
        parts[index] == "pipx" and parts[index + 1] == "venvs" and parts[index + 2] == "yt-dlp"
        for index in range(max(0, len(parts) - 2))
    )


def _find_pipx() -> str | None:
    found = shutil.which("pipx")
    if found is not None:
        return found
    fallback = Path.home() / ".local" / "bin" / "pipx"
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return str(fallback)
    return None


async def update_ytdlp(
    executable: str,
    *,
    timeout: float = 120.0,
    pipx_executable: str | None = None,
) -> UpdateResult:
    """Update yt-dlp, using pipx when it manages the executable."""
    if is_pipx_managed(executable):
        pipx = pipx_executable if pipx_executable is not None else _find_pipx()
        if not pipx:
            return UpdateResult(
                0,
                "yt-dlp is managed by pipx, but pipx was not found.",
                "Install pipx or update yt-dlp manually with: pipx upgrade yt-dlp",
            )
        return await _run_update_command(
            [pipx, "upgrade", "yt-dlp"],
            timeout=timeout,
            success_summary="yt-dlp was updated with pipx.",
            failure_summary="yt-dlp could not be updated with pipx.",
        )
    return await _run_update_command(
        [executable, "--update"],
        timeout=timeout,
        success_summary="yt-dlp was updated.",
        failure_summary="yt-dlp could not update itself.",
    )


async def _run_update_command(
    arguments: list[str],
    *,
    timeout: float,
    success_summary: str,
    failure_summary: str,
) -> UpdateResult:
    try:
        result = await run_process(
            arguments,
            timeout=timeout,
            max_output_bytes=256 * 1024,
        )
    except OSError as exc:
        return UpdateResult(0, "yt-dlp could not be started.", str(exc))
    except ValueError as exc:
        return UpdateResult(0, "The update command is not valid.", str(exc))

    output = (result.stdout + b"\n" + result.stderr).decode("utf-8", errors="replace").strip()
    if result.timed_out:
        return UpdateResult(0, "The yt-dlp update timed out.", output)
    if result.returncode != 0:
        return UpdateResult(result.returncode, failure_summary, output)
    return UpdateResult(0, success_summary, output)
