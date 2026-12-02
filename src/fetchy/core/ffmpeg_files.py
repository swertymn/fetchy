"""Discover local media files for the FFmpeg tools."""

from __future__ import annotations

import os
import re
from pathlib import Path

MAX_FILES = 2000
_EXTENSION_SEPARATORS = re.compile(r"[\s,;]+")


def parse_extension_filter(raw: str) -> frozenset[str] | None:
    """Parse ``mp4, mkv`` or ``*.mp4`` into a normalized extension set."""
    extensions: set[str] = set()
    for part in _EXTENSION_SEPARATORS.split(raw.strip().lower()):
        if not part:
            continue
        value = part.removeprefix("*").lstrip(".")
        if value:
            extensions.add(value)
    return frozenset(extensions) or None


def collect_files(
    directory: Path,
    extensions: frozenset[str] | None = None,
    *,
    recursive: bool = False,
    limit: int = MAX_FILES,
) -> list[Path]:
    """Return matching regular files, sorted by path, capped at ``limit``."""
    try:
        root = directory.expanduser()
    except (OSError, RuntimeError):
        return []
    if not root.is_dir():
        return []

    found: list[Path] = []
    if recursive:
        for current, directories, files in os.walk(root):
            directories.sort(key=str.casefold)
            files.sort(key=str.casefold)
            for name in files:
                path = Path(current) / name
                if _matches(path, extensions) and path.is_file():
                    found.append(path)
                    if len(found) >= limit:
                        return found
    else:
        try:
            entries = sorted(root.iterdir(), key=lambda path: path.name.casefold())
        except OSError:
            return []
        for path in entries:
            if _matches(path, extensions) and path.is_file():
                found.append(path)
                if len(found) >= limit:
                    break
    return found


def _matches(path: Path, extensions: frozenset[str] | None) -> bool:
    if extensions is None:
        return True
    return path.suffix.lower().lstrip(".") in extensions
