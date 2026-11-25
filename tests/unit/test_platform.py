"""Tests for XDG-aware application paths."""

from __future__ import annotations

from pathlib import Path

from fetchy.services.platform import AppPaths


def test_xdg_environment_is_honored() -> None:
    paths = AppPaths.from_environment(
        {
            "HOME": "/home/tester",
            "XDG_CONFIG_HOME": "/custom/config",
            "XDG_DATA_HOME": "/custom/data",
            "XDG_CACHE_HOME": "/custom/cache",
        }
    )

    assert paths.config_file == Path("/custom/config/fetchy/config.toml")
    assert paths.data_dir == Path("/custom/data/fetchy")
    assert paths.cache_dir == Path("/custom/cache/fetchy")
    assert paths.history_db == Path("/custom/data/fetchy/history.sqlite3")
    assert paths.log_file == Path("/custom/cache/fetchy/fetchy.log")


def test_defaults_follow_xdg_conventions() -> None:
    paths = AppPaths.from_environment({"HOME": "/home/tester"})

    assert paths.config_file == Path("/home/tester/.config/fetchy/config.toml")
    assert paths.data_dir == Path("/home/tester/.local/share/fetchy")
    assert paths.cache_dir == Path("/home/tester/.cache/fetchy")


def test_relative_xdg_paths_are_ignored() -> None:
    paths = AppPaths.from_environment(
        {
            "HOME": "/home/tester",
            "XDG_CONFIG_HOME": "relative/config",
            "XDG_DATA_HOME": "relative/data",
            "XDG_CACHE_HOME": "relative/cache",
        }
    )

    assert paths.config_file == Path("/home/tester/.config/fetchy/config.toml")
    assert paths.data_dir == Path("/home/tester/.local/share/fetchy")
    assert paths.cache_dir == Path("/home/tester/.cache/fetchy")


def test_tilde_xdg_paths_are_not_expanded() -> None:
    paths = AppPaths.from_environment(
        {"HOME": "/home/tester", "XDG_CONFIG_HOME": "~/custom-config"}
    )

    assert paths.config_file == Path("/home/tester/.config/fetchy/config.toml")
