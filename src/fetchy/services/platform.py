"""XDG-aware configuration, data, cache, and log locations."""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "fetchy"


def _xdg_directory(environment: Mapping[str, str], variable: str, fallback: Path) -> Path:
    value = environment.get(variable)
    if value:
        candidate = Path(value)
        if candidate.is_absolute():
            return candidate
    return fallback


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Filesystem locations used by Fetchy."""

    config_file: Path
    data_dir: Path
    cache_dir: Path
    history_db: Path
    log_file: Path

    @classmethod
    def from_environment(cls, environment: Mapping[str, str] | None = None) -> AppPaths:
        """Build paths from XDG environment variables, with portable defaults."""
        env = os.environ if environment is None else environment
        home = Path(env.get("HOME") or Path.home())
        config_home = _xdg_directory(env, "XDG_CONFIG_HOME", home / ".config")
        data_home = _xdg_directory(env, "XDG_DATA_HOME", home / ".local" / "share")
        cache_home = _xdg_directory(env, "XDG_CACHE_HOME", home / ".cache")

        config_dir = config_home / APP_NAME
        data_dir = data_home / APP_NAME
        cache_dir = cache_home / APP_NAME

        return cls(
            config_file=config_dir / "config.toml",
            data_dir=data_dir,
            cache_dir=cache_dir,
            history_db=data_dir / "history.sqlite3",
            log_file=cache_dir / "fetchy.log",
        )


async def open_path(path: Path) -> bool:
    """Open a file or folder with the platform handler, without a shell."""
    if sys.platform.startswith("linux"):
        executable = shutil.which("xdg-open")
    elif sys.platform == "darwin":
        executable = shutil.which("open")
    elif sys.platform.startswith("win"):
        executable = shutil.which("explorer")
    else:
        executable = None
    if executable is None:
        return False
    try:
        process = await asyncio.create_subprocess_exec(
            executable,
            str(path),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return False
    reaper = asyncio.create_task(process.wait())
    reaper.add_done_callback(lambda finished: finished.result())
    return True
