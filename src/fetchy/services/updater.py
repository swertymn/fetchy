"""yt-dlp version checking and explicit manual updates."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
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


async def update_ytdlp(
    executable: str,
    *,
    timeout: float = 120.0,
) -> UpdateResult:
    """Run yt-dlp's own update command after explicit user consent."""
    try:
        result = await run_process(
            [executable, "--update"],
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
        return UpdateResult(
            result.returncode,
            "yt-dlp could not update itself.",
            output,
        )
    return UpdateResult(0, "yt-dlp was updated.", output)
