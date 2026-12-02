"""Load, validate, and save Fetchy's TOML configuration.

Unknown keys are ignored when loading. Saving writes the known schema and does
not preserve unknown keys; this is documented in ``docs/CONFIGURATION.md``.
"""

from __future__ import annotations

import os
import re
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from fetchy.config.defaults import (
    AUDIO_FORMATS,
    CONFIG_VERSION,
    COOKIE_BROWSERS,
    DEFAULT_FILENAME_TEMPLATE,
    DEFAULT_SUBTITLE_LANGUAGE,
    EXISTING_FILE_POLICIES,
    INTERFACE_LANGUAGES,
    MAX_CONCURRENT_DOWNLOADS,
    MIN_CONCURRENT_DOWNLOADS,
    THEMES,
    VIDEO_CONTAINERS,
    VIDEO_QUALITIES,
    default_settings,
)
from fetchy.domain.enums import ExistingFilePolicy
from fetchy.domain.errors import ConfigError
from fetchy.domain.models import AppSettings, SettingsLoadResult

_TOML_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
}

_UNSAFE_FILENAME_CHARACTERS = frozenset({"/", "\\"})
_SUBTITLE_LANGUAGES = re.compile(r"^[A-Za-z0-9_.*,-]+$")


def load_settings(path: Path) -> SettingsLoadResult:
    """Read settings, falling back to safe defaults when the file is unusable."""
    defaults = default_settings()
    if not path.exists():
        return SettingsLoadResult(path=path, settings=defaults)

    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        return SettingsLoadResult(
            path=path,
            settings=defaults,
            error=f"Configuration is not valid TOML ({exc}). Using defaults.",
        )
    except OSError as exc:
        return SettingsLoadResult(
            path=path,
            settings=defaults,
            error=f"Could not read configuration: {exc.strerror or exc}. Using defaults.",
        )

    return _settings_from_data(path, data, defaults)


def _settings_from_data(
    path: Path, data: dict[str, Any], defaults: AppSettings
) -> SettingsLoadResult:
    warnings: list[str] = []

    version = data.get("config_version", CONFIG_VERSION)
    if isinstance(version, bool) or not isinstance(version, int):
        warnings.append("config_version must be an integer; assuming version 1.")
    elif version > CONFIG_VERSION:
        return SettingsLoadResult(
            path=path,
            settings=defaults,
            error=(
                f"Configuration version {version} is newer than this Fetchy supports "
                f"(version {CONFIG_VERSION}). Using defaults."
            ),
        )
    elif version < 1:
        warnings.append("config_version must be at least 1; assuming version 1.")

    general = _section(data, "general", warnings)
    video = _section(data, "video", warnings)
    audio = _section(data, "audio", warnings)
    metadata = _section(data, "metadata", warnings)
    tools = _section(data, "tools", warnings)
    interface = _section(data, "interface", warnings)
    cookies = _section(data, "cookies", warnings)

    download_directory = defaults.download_directory
    raw_directory = general.get("download_directory")
    if raw_directory is not None:
        if not isinstance(raw_directory, str) or not raw_directory.strip():
            warnings.append(
                "general.download_directory must be a non-empty path; using the default directory."
            )
        elif "\0" in raw_directory:
            warnings.append(
                "general.download_directory contains an invalid character; using the default."
            )
        else:
            try:
                candidate = Path(raw_directory).expanduser()
            except (RuntimeError, OSError):
                warnings.append(
                    "general.download_directory could not be expanded; using the default directory."
                )
            else:
                if not candidate.is_absolute():
                    warnings.append(
                        "general.download_directory must be absolute or start with ~; "
                        "using the default directory."
                    )
                else:
                    download_directory = candidate

    max_downloads = _int_setting(
        general,
        "max_concurrent_downloads",
        defaults.max_concurrent_downloads,
        warnings,
        minimum=MIN_CONCURRENT_DOWNLOADS,
        maximum=MAX_CONCURRENT_DOWNLOADS,
    )

    filename_template = _non_empty_string(
        general,
        "filename_template",
        default=DEFAULT_FILENAME_TEMPLATE,
        warnings=warnings,
        allow_newlines=False,
    )

    video_quality = _choice_setting(
        video, "quality", defaults.video_quality, VIDEO_QUALITIES, warnings
    )
    video_container = _choice_setting(
        video, "container", defaults.video_container, VIDEO_CONTAINERS, warnings
    )
    audio_format = _choice_setting(audio, "format", defaults.audio_format, AUDIO_FORMATS, warnings)

    embed_metadata = _bool_setting(metadata, "embed_metadata", defaults.embed_metadata, warnings)
    embed_thumbnail = _bool_setting(metadata, "embed_thumbnail", defaults.embed_thumbnail, warnings)
    download_subtitles = _bool_setting(
        metadata, "download_subtitles", defaults.download_subtitles, warnings
    )
    subtitle_language = _subtitle_language_setting(
        metadata, "subtitle_language", DEFAULT_SUBTITLE_LANGUAGE, warnings
    )

    yt_dlp_path = _optional_string(tools, "yt_dlp_path", warnings)
    ffmpeg_path = _optional_string(tools, "ffmpeg_path", warnings)

    interface_language = _choice_setting(
        interface,
        "language",
        defaults.interface_language,
        INTERFACE_LANGUAGES,
        warnings,
    )
    theme = _choice_setting(interface, "theme", defaults.theme, THEMES, warnings)

    policy_value = _choice_setting(
        general,
        "existing_file_policy",
        defaults.existing_file_policy.value,
        EXISTING_FILE_POLICIES,
        warnings,
    )
    existing_file_policy = ExistingFilePolicy(policy_value)

    cookies_file: str | None = None
    raw_cookies_file = cookies.get("file")
    if raw_cookies_file is not None:
        if not isinstance(raw_cookies_file, str):
            warnings.append("cookies.file must be a path string; ignoring it.")
        elif raw_cookies_file.strip():
            if "\0" in raw_cookies_file:
                warnings.append("cookies.file contains an invalid character; ignoring it.")
            else:
                try:
                    candidate = Path(raw_cookies_file).expanduser()
                except (RuntimeError, OSError):
                    warnings.append("cookies.file could not be expanded; ignoring it.")
                else:
                    if not candidate.is_absolute():
                        warnings.append(
                            "cookies.file must be absolute or start with ~; ignoring it."
                        )
                    else:
                        cookies_file = str(candidate)
                        if not candidate.is_file():
                            warnings.append(f"cookies.file does not exist: {candidate}")

    cookies_browser: str | None = _choice_setting(
        cookies,
        "browser",
        "",
        COOKIE_BROWSERS,
        warnings,
    )
    if not cookies_browser:
        cookies_browser = None
    if cookies_file is not None and cookies_browser is not None:
        warnings.append("cookies.file and cookies.browser cannot both be set; using the file.")
        cookies_browser = None

    settings = AppSettings(
        download_directory=download_directory,
        max_concurrent_downloads=max_downloads,
        filename_template=filename_template,
        video_quality=video_quality,
        video_container=video_container,
        audio_format=audio_format,
        embed_metadata=embed_metadata,
        embed_thumbnail=embed_thumbnail,
        download_subtitles=download_subtitles,
        subtitle_language=subtitle_language,
        yt_dlp_path=yt_dlp_path,
        ffmpeg_path=ffmpeg_path,
        interface_language=interface_language,
        theme=theme,
        existing_file_policy=existing_file_policy,
        cookies_file=cookies_file,
        cookies_browser=cookies_browser,
    )
    return SettingsLoadResult(path=path, settings=settings, warnings=tuple(warnings))


def _section(data: dict[str, Any], name: str, warnings: list[str]) -> dict[str, Any]:
    section = data.get(name, {})
    if not isinstance(section, dict):
        warnings.append(f"[{name}] must be a table; using defaults for that section.")
        return {}
    return section


def _int_setting(
    section: dict[str, Any],
    key: str,
    default: int,
    warnings: list[str],
    *,
    minimum: int,
    maximum: int,
) -> int:
    value = section.get(key)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        warnings.append(
            f"{key} must be an integer between {minimum} and {maximum}; using {default}."
        )
        return default
    return value


def _bool_setting(section: dict[str, Any], key: str, default: bool, warnings: list[str]) -> bool:
    value = section.get(key)
    if value is None:
        return default
    if not isinstance(value, bool):
        warnings.append(f"{key} must be true or false; using {str(default).lower()}.")
        return default
    return value


def _subtitle_language_setting(
    section: dict[str, Any],
    key: str,
    default: str,
    warnings: list[str],
) -> str:
    value = section.get(key)
    if value is None:
        return default
    if not isinstance(value, str):
        warnings.append(f"{key} must be a subtitle language string; using {default}.")
        return default
    normalized = value.replace(" ", "")
    if not normalized or _SUBTITLE_LANGUAGES.fullmatch(normalized) is None:
        warnings.append(f"{key} contains unsupported characters; using {default}.")
        return default
    return normalized


def _non_empty_string(
    section: dict[str, Any],
    key: str,
    *,
    default: str,
    warnings: list[str],
    allow_newlines: bool,
) -> str:
    value = section.get(key)
    if value is None:
        return default
    if not isinstance(value, str) or not value.strip():
        warnings.append(f"{key} must be a non-empty string; using the default.")
        return default
    if any(character in _UNSAFE_FILENAME_CHARACTERS for character in value):
        warnings.append(f"{key} must be a flat filename without folders; using the default.")
        return default
    if "\0" in value:
        warnings.append(f"{key} must not contain NUL characters; using the default.")
        return default
    if not allow_newlines and any(char in value for char in "\r\n"):
        warnings.append(f"{key} must not contain line breaks; using the default.")
        return default
    return value


def _choice_setting(
    section: dict[str, Any],
    key: str,
    default: str,
    choices: tuple[str, ...],
    warnings: list[str],
) -> str:
    value = section.get(key)
    if value is None:
        return default
    if not isinstance(value, str) or value not in choices:
        warnings.append(f"{key} must be one of {', '.join(choices)}; using {default}.")
        return default
    return value


def _optional_string(section: dict[str, Any], key: str, warnings: list[str]) -> str | None:
    value = section.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        warnings.append(f"{key} must be a string; ignoring the configured value.")
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if "\0" in stripped:
        warnings.append(f"{key} contains an invalid character; ignoring the configured value.")
        return None
    return stripped


def save_settings(path: Path, settings: AppSettings) -> None:
    """Write settings atomically, creating parent directories when needed."""
    temporary: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
            newline="\n",
        ) as handle:
            temporary = Path(handle.name)
            handle.write(_serialize(settings))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except OSError as exc:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise ConfigError(f"Could not save configuration: {exc.strerror or exc}") from exc


def _serialize(settings: AppSettings) -> str:
    yes = "true"
    no = "false"
    lines = [
        f"config_version = {CONFIG_VERSION}",
        "",
        "[general]",
        f"download_directory = {_toml_string(str(settings.download_directory))}",
        f"max_concurrent_downloads = {settings.max_concurrent_downloads}",
        f"filename_template = {_toml_string(settings.filename_template)}",
        f"existing_file_policy = {_toml_string(settings.existing_file_policy.value)}",
        "",
        "[interface]",
        f"language = {_toml_string(settings.interface_language)}",
        f"theme = {_toml_string(settings.theme)}",
        "",
        "[video]",
        f"quality = {_toml_string(settings.video_quality)}",
        f"container = {_toml_string(settings.video_container)}",
        "",
        "[audio]",
        f"format = {_toml_string(settings.audio_format)}",
        "",
        "[metadata]",
        f"embed_metadata = {yes if settings.embed_metadata else no}",
        f"embed_thumbnail = {yes if settings.embed_thumbnail else no}",
        f"download_subtitles = {yes if settings.download_subtitles else no}",
        f"subtitle_language = {_toml_string(settings.subtitle_language)}",
        "",
        "[tools]",
        f"yt_dlp_path = {_toml_string(settings.yt_dlp_path or '')}",
        f"ffmpeg_path = {_toml_string(settings.ffmpeg_path or '')}",
        "",
        "[cookies]",
        f"file = {_toml_string(settings.cookies_file or '')}",
        f"browser = {_toml_string(settings.cookies_browser or '')}",
        "",
    ]
    return "\n".join(lines)


def _toml_string(value: str) -> str:
    characters: list[str] = []
    for character in value:
        escape = _TOML_ESCAPES.get(character)
        if escape is not None:
            characters.append(escape)
        elif ord(character) < 0x20 or ord(character) == 0x7F:
            characters.append(f"\\u{ord(character):04x}")
        else:
            characters.append(character)
    return '"' + "".join(characters) + '"'
