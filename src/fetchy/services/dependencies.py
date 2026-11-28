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
_JS_VERSION = re.compile(r"(\d+\.\d+(?:\.\d+)*)")
_YTDLP_EJS_MIN_VERSION = (2025, 11, 12)

VersionParser = Callable[[str], str | None]

_GUIDANCE = {
    "yt-dlp": "Install yt-dlp or set tools.yt_dlp_path in config.toml.",
    "ffmpeg": "Install ffmpeg or set tools.ffmpeg_path in config.toml.",
}
_JS_GUIDANCE = (
    "Install Deno >=2.3 for YouTube support (recommended), or Node >=22, QuickJS, or Bun."
)
_JS_RUNTIMES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("deno", "deno", ("--version",)),
    ("node", "node", ("--version",)),
    ("quickjs", "qjs", ("--version",)),
    ("bun", "bun", ("--version",)),
)
_JS_MINIMUM_VERSIONS = {
    "deno": (2, 3),
    "node": (22, 0),
}


async def detect_dependencies(
    settings: AppSettings, *, timeout: float = PROBE_TIMEOUT_SECONDS
) -> DependencyReport:
    """Probe external tools concurrently. Missing or broken tools are reported, not raised."""
    yt_dlp, ffmpeg, js_runtime = await asyncio.gather(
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
        _detect_js_runtime(timeout),
    )
    return DependencyReport(yt_dlp=yt_dlp, ffmpeg=ffmpeg, js_runtime=js_runtime)


async def _detect_js_runtime(timeout: float) -> DependencyStatus:
    failures: list[str] = []
    for runtime, executable_name, arguments in _JS_RUNTIMES:
        found = shutil.which(executable_name)
        if found is None:
            continue
        status = await _probe_path(
            runtime,
            Path(found),
            arguments,
            parse_js_runtime_version,
            timeout,
            _JS_GUIDANCE,
        )
        if status.available and _js_version_supported(runtime, status.version):
            return status
        if status.available:
            failures.append(
                f"{runtime} {status.version} is too old; minimum is {_format_minimum(runtime)}"
            )
        else:
            failures.append(f"{runtime}: {status.detail}")
    detail = _JS_GUIDANCE
    if failures:
        detail = f"{_JS_GUIDANCE} {'; '.join(failures)}"
    return DependencyStatus(name="JavaScript runtime", available=False, detail=detail)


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
    return await _probe_path(
        name,
        executable,
        arguments,
        parse_version,
        timeout,
        _GUIDANCE[name],
    )


async def _probe_path(
    name: str,
    executable: Path,
    arguments: tuple[str, ...],
    parse_version: VersionParser,
    timeout: float,
    guidance: str,
) -> DependencyStatus:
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
            detail=f"Could not start {name}: {detail}. {guidance}",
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


def parse_js_runtime_version(output: str) -> str | None:
    """Extract a version from Deno, Node, QuickJS, or Bun output."""
    match = _JS_VERSION.search(output)
    if match is None:
        return None
    return match.group(1)


def ytdlp_supports_ejs(version: str | None) -> bool:
    """Whether yt-dlp supports external JS runtimes and remote EJS components."""
    if not version:
        return False
    match = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", version)
    if match is None:
        return False
    return tuple(int(part) for part in match.groups()) >= _YTDLP_EJS_MIN_VERSION


def _js_version_supported(runtime: str, version: str | None) -> bool:
    minimum = _JS_MINIMUM_VERSIONS.get(runtime)
    if minimum is None:
        return True
    if version is None:
        return False
    parts = tuple(int(part) for part in re.findall(r"\d+", version))
    return parts[: len(minimum)] >= minimum


def _format_minimum(runtime: str) -> str:
    return ".".join(str(part) for part in _JS_MINIMUM_VERSIONS[runtime])


def _first_line(output: bytes) -> str:
    text = output.decode("utf-8", errors="replace").strip()
    if not text:
        return ""
    return text.splitlines()[0][:200]
