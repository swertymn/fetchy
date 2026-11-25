"""Domain errors with safe, user-facing messages."""

from __future__ import annotations


class FetchyError(Exception):
    """Base class for expected application errors."""


class ConfigError(FetchyError):
    """Reading or writing the configuration failed."""
