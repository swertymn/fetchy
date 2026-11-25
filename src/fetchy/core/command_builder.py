"""Build external command arguments in one place."""

from __future__ import annotations

INSPECT_TIMEOUT_SECONDS = 20.0
MAX_METADATA_BYTES = 2_000_000


def build_inspect_command(executable: str, url: str) -> list[str]:
    """Build a metadata-only yt-dlp invocation as an argument list."""
    return [
        executable,
        "--ignore-config",
        "--dump-single-json",
        "--flat-playlist",
        "--skip-download",
        "--no-warnings",
        "--socket-timeout",
        "15",
        url,
    ]
