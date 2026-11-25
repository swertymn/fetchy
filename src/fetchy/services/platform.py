"""XDG-aware configuration, data, cache, and log locations."""

from __future__ import annotations

import os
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
