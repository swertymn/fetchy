"""Version checks and updates for Fetchy and yt-dlp."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

from fetchy.core.process_runner import run_process
from fetchy.domain.errors import DownloadError

LATEST_RELEASE_URL = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
FETCHY_LATEST_RELEASE_URL = "https://api.github.com/repos/swertymn/fetchy/releases/latest"
FETCHY_INSTALLER_URL = "https://github.com/swertymn/fetchy/releases/latest/download/fetchy.sh"
MAX_INSTALLER_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class UpdateResult:
    returncode: int
    summary: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class UpdateCheck:
    """Latest known versions and any check errors."""

    fetchy_latest: str | None = None
    fetchy_error: str | None = None
    yt_dlp_latest: str | None = None
    yt_dlp_error: str | None = None


@dataclass(frozen=True, slots=True)
class StartupUpdateStatus:
    """Progress and result of the automatic startup update routine."""

    phase: str = "checking"
    check: UpdateCheck | None = None
    yt_dlp_current: str | None = None
    yt_dlp_previous: str | None = None
    yt_dlp_result: UpdateResult | None = None


async def _fetch_github_release_tag(
    url: str,
    *,
    fetcher: Callable[[], Awaitable[str]] | None = None,
    timeout: float = 10.0,
    error_message: str = "The latest version could not be determined.",
) -> str:
    if fetcher is not None:
        return await fetcher()

    def _fetch() -> str:
        request = Request(
            url,
            headers={"User-Agent": "Fetchy", "Accept": "application/vnd.github+json"},
        )
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        tag = payload.get("tag_name")
        if not isinstance(tag, str) or not tag.strip():
            raise DownloadError(error_message)
        return tag.strip().lstrip("v")

    return await asyncio.to_thread(_fetch)


async def fetch_latest_version(
    fetcher: Callable[[], Awaitable[str]] | None = None,
    *,
    timeout: float = 10.0,
) -> str:
    """Fetch the latest yt-dlp release tag."""
    return await _fetch_github_release_tag(
        LATEST_RELEASE_URL,
        fetcher=fetcher,
        timeout=timeout,
        error_message="The latest yt-dlp version could not be determined.",
    )


async def fetch_latest_fetchy_version(
    fetcher: Callable[[], Awaitable[str]] | None = None,
    *,
    timeout: float = 10.0,
) -> str:
    """Fetch the latest Fetchy release tag."""
    return await _fetch_github_release_tag(
        FETCHY_LATEST_RELEASE_URL,
        fetcher=fetcher,
        timeout=timeout,
        error_message="The latest Fetchy version could not be determined.",
    )


async def _check_one(
    fetcher: Callable[[], Awaitable[str]],
) -> tuple[str | None, str | None]:
    try:
        return await fetcher(), None
    except Exception as exc:
        return None, str(exc) or type(exc).__name__


async def check_latest_versions(
    *,
    yt_dlp_available: bool = True,
    fetchy_fetcher: Callable[[], Awaitable[str]] | None = None,
    yt_dlp_fetcher: Callable[[], Awaitable[str]] | None = None,
    timeout: float = 10.0,
) -> UpdateCheck:
    """Check Fetchy and yt-dlp releases concurrently without raising."""
    fetchy_task = _check_one(lambda: fetch_latest_fetchy_version(fetchy_fetcher, timeout=timeout))
    tasks: list[Awaitable[tuple[str | None, str | None]]] = [fetchy_task]
    if yt_dlp_available:
        yt_dlp_task = _check_one(lambda: fetch_latest_version(yt_dlp_fetcher, timeout=timeout))
        tasks.append(yt_dlp_task)

    results = await asyncio.gather(*tasks)
    fetchy_latest, fetchy_error = results[0]
    if yt_dlp_available and len(results) > 1:
        yt_dlp_latest, yt_dlp_error = results[1]
    else:
        yt_dlp_latest, yt_dlp_error = None, None
    return UpdateCheck(
        fetchy_latest=fetchy_latest,
        fetchy_error=fetchy_error,
        yt_dlp_latest=yt_dlp_latest,
        yt_dlp_error=yt_dlp_error,
    )


def is_newer_version(latest: str, current: str) -> bool:
    """Compare date-like yt-dlp versions and semver-like Fetchy versions."""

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


def _download_fetchy_installer(destination: Path, *, timeout: float = 30.0) -> None:
    request = Request(FETCHY_INSTALLER_URL, headers={"User-Agent": "Fetchy"})
    total = 0
    with urlopen(request, timeout=timeout) as response, destination.open("wb") as target:
        while chunk := response.read(64 * 1024):
            total += len(chunk)
            if total > MAX_INSTALLER_BYTES:
                raise DownloadError("The Fetchy installer download is too large.")
            target.write(chunk)
    if total == 0:
        raise DownloadError("The Fetchy installer download was empty.")
    with destination.open("rb") as script:
        if script.read(9) != b"#!/bin/sh":
            raise DownloadError("The downloaded file is not a Fetchy installer.")


async def update_fetchy(
    *,
    version: str | None = None,
    timeout: float = 300.0,
    download_timeout: float = 30.0,
) -> UpdateResult:
    """Download the latest release installer and run its update command."""
    shell = shutil.which("sh")
    if shell is None:
        fallback = Path("/bin/sh")
        if fallback.is_file() and os.access(fallback, os.X_OK):
            shell = str(fallback)
    if shell is None:
        return UpdateResult(
            1,
            "Fetchy could not be updated.",
            "A POSIX shell (sh) is required to run the release installer.",
        )

    with tempfile.TemporaryDirectory(prefix="fetchy-update-") as directory:
        installer = Path(directory) / "fetchy.sh"
        try:
            await asyncio.to_thread(
                _download_fetchy_installer,
                installer,
                timeout=download_timeout,
            )
        except Exception as exc:
            return UpdateResult(1, "Fetchy could not be updated.", str(exc))

        try:
            result = await run_process(
                [shell, str(installer), "update", "--yes"],
                timeout=timeout,
                max_output_bytes=256 * 1024,
            )
        except OSError as exc:
            return UpdateResult(1, "Fetchy could not be updated.", str(exc))
        except ValueError as exc:
            return UpdateResult(1, "Fetchy could not be updated.", str(exc))

    output = (result.stdout + b"\n" + result.stderr).decode("utf-8", errors="replace").strip()
    if result.timed_out:
        return UpdateResult(1, "The Fetchy update timed out.", output)
    if result.returncode != 0:
        return UpdateResult(result.returncode, "Fetchy could not be updated.", output)
    if version:
        return UpdateResult(
            0,
            f"Fetchy {version} was installed. Restart Fetchy to use the new version.",
            output,
        )
    return UpdateResult(
        0,
        "Fetchy was updated. Restart Fetchy to use the new version.",
        output,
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
