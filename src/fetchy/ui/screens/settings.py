"""Editable application settings."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Checkbox, Input, Select, Static

from fetchy.config.defaults import (
    COOKIE_BROWSERS,
    MAX_CONCURRENT_DOWNLOADS,
    MIN_CONCURRENT_DOWNLOADS,
    default_settings,
)
from fetchy.config.manager import save_settings
from fetchy.core.options import (
    validate_destination,
    validate_filename_template,
    validate_subtitle_languages,
)
from fetchy.domain.enums import (
    AudioFormat,
    ExistingFilePolicy,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import ConfigError, DownloadError
from fetchy.domain.models import AppSettings
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.screens.confirm import ConfirmScreen
from fetchy.ui.widgets.filename_builder import FilenameBuilder

_LANGUAGE_OPTIONS = [
    ("Auto (system)", "auto"),
    ("English", "en"),
    ("Русский", "ru"),
]
_THEME_OPTIONS = [
    ("Fetchy Dark", "fetchy"),
    ("Fetchy Light", "fetchy-light"),
    ("Nord", "nord"),
    ("Dracula", "dracula"),
    ("Gruvbox Dark", "gruvbox"),
    ("Solarized Dark", "solarized-dark"),
    ("Solarized Light", "solarized-light"),
    ("Catppuccin Mocha", "catppuccin-mocha"),
    ("Tokyo Night", "tokyo-night"),
    ("Monokai", "monokai"),
]
_QUALITY_OPTIONS = [
    ("Best available", "best"),
    ("2160p (4K)", "2160p"),
    ("1440p", "1440p"),
    ("1080p", "1080p"),
    ("720p", "720p"),
    ("480p", "480p"),
    ("Lowest available", "worst"),
]
_CONTAINER_OPTIONS = [
    ("MP4 (preferred)", "mp4"),
    ("MKV", "mkv"),
    ("Automatic", "auto"),
]
_AUDIO_OPTIONS = [
    ("Best available (no re-encode)", "best"),
    ("MP3", "mp3"),
    ("M4A", "m4a"),
    ("Opus", "opus"),
    ("FLAC", "flac"),
    ("WAV", "wav"),
]
_POLICY_OPTIONS = [
    ("Skip existing files", "skip"),
    ("Overwrite existing files", "overwrite"),
]
_BROWSER_LABELS = {
    "": "No browser cookies",
    "chrome": "Chrome",
    "chromium": "Chromium",
    "firefox": "Firefox",
    "brave": "Brave",
    "edge": "Edge",
    "opera": "Opera",
    "safari": "Safari",
    "vivaldi": "Vivaldi",
}


def _select_value(select: Select[str]) -> str:
    value = select.value
    if not isinstance(value, str):
        raise DownloadError("Choose every setting value.")
    return value


class SettingsScreen(FetchyScreen):
    """Form for interface, download, cookie, and tool settings."""

    NAV_ID = "settings"

    def compose_contents(self) -> ComposeResult:
        t = self.t
        settings = self.fetchy_app.settings

        yield Static(t("Interface"), classes="section-title")
        yield Static(t("Language"), classes="field-label")
        yield Select(
            [(t(label), value) for label, value in _LANGUAGE_OPTIONS],
            allow_blank=False,
            value=settings.interface_language,
            id="language-select",
            compact=True,
        )
        yield Static(t("Theme"), classes="field-label")
        yield Select(
            [(t(label), value) for label, value in _THEME_OPTIONS],
            allow_blank=False,
            value=settings.theme,
            id="theme-select",
            compact=True,
        )

        yield Static(t("Downloads"), classes="section-title")
        yield Static(t("Save to"), classes="field-label")
        yield Input(
            value=str(settings.download_directory),
            id="settings-destination",
            compact=True,
        )
        yield Static(t("Maximum concurrent downloads"), classes="field-label")
        yield Select(
            [(str(value), str(value)) for value in range(1, MAX_CONCURRENT_DOWNLOADS + 1)],
            allow_blank=False,
            value=str(settings.max_concurrent_downloads),
            id="max-downloads-select",
            compact=True,
        )
        yield Static(t("Quality"), classes="field-label")
        yield Select(
            [(t(label), value) for label, value in _QUALITY_OPTIONS],
            allow_blank=False,
            value=settings.video_quality,
            id="settings-quality",
            compact=True,
        )
        yield Static(t("Container"), classes="field-label")
        yield Select(
            [(t(label), value) for label, value in _CONTAINER_OPTIONS],
            allow_blank=False,
            value=settings.video_container,
            id="settings-container",
            compact=True,
        )
        yield Static(t("Audio format"), classes="field-label")
        yield Select(
            [(t(label), value) for label, value in _AUDIO_OPTIONS],
            allow_blank=False,
            value=settings.audio_format,
            id="settings-audio",
            compact=True,
        )
        yield Static(t("Existing files"), classes="field-label")
        yield Select(
            [(t(label), value) for label, value in _POLICY_OPTIONS],
            allow_blank=False,
            value=settings.existing_file_policy.value,
            id="existing-files-select",
            compact=True,
        )

        yield Static(t("Metadata"), classes="section-title")
        yield Checkbox(
            t("Embed metadata"),
            value=settings.embed_metadata,
            id="settings-embed-metadata",
        )
        yield Checkbox(
            t("Embed thumbnail"),
            value=settings.embed_thumbnail,
            id="settings-embed-thumbnail",
        )
        yield Checkbox(
            t("Download subtitles"),
            value=settings.download_subtitles,
            id="settings-download-subtitles",
        )
        yield Static(t("Default subtitle languages"), classes="field-label")
        yield Input(
            value=settings.subtitle_language,
            placeholder=t("Subtitle languages, e.g. en,de"),
            id="settings-subtitle-language",
            disabled=not settings.download_subtitles,
            compact=True,
        )

        yield Static(t("File naming"), classes="section-title")
        yield Static(
            t("Build the filename from fields or edit the template manually."),
            classes="muted",
        )
        yield FilenameBuilder(settings.filename_template, self.fetchy_app.translator)

        yield Static(t("Cookies"), classes="section-title")
        yield Static(t("Cookies file"), classes="field-label")
        yield Input(
            value=settings.cookies_file or "",
            placeholder="~/.config/fetchy/cookies.txt",
            id="cookies-file",
            compact=True,
        )
        yield Static(t("Cookies from browser"), classes="field-label")
        yield Select(
            [
                (t(_BROWSER_LABELS[value]) if value == "" else _BROWSER_LABELS[value], value)
                for value in COOKIE_BROWSERS
            ],
            allow_blank=False,
            value=settings.cookies_browser or "",
            id="cookies-browser",
            compact=True,
        )

        yield Static(t("External tools"), classes="section-title")
        yield Static(
            t(
                "Fetchy uses your installed yt-dlp and ffmpeg. "
                "Leave a path empty to detect the executable automatically."
            ),
            classes="muted",
        )
        yield Static(t("yt-dlp executable"), classes="field-label")
        yield Input(
            value=settings.yt_dlp_path or "",
            placeholder=t("Auto-detect"),
            id="yt-dlp-path",
            compact=True,
        )
        yield Static(t("ffmpeg executable"), classes="field-label")
        yield Input(
            value=settings.ffmpeg_path or "",
            placeholder=t("Auto-detect"),
            id="ffmpeg-path",
            compact=True,
        )

        with Horizontal(id="settings-actions"):
            yield Button(t("Save settings"), id="save-settings", variant="primary")
            yield Button(t("Reset to defaults"), id="reset-settings", variant="warning")
        yield Static("", id="settings-status", classes="muted", markup=False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save-settings":
            self._save()
        elif event.button.id == "reset-settings":
            self._confirm_reset()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "settings-download-subtitles":
            self.query_one("#settings-subtitle-language", Input).disabled = not event.value

    def _confirm_reset(self) -> None:
        self.app.push_screen(
            ConfirmScreen(
                self.t("Reset settings to defaults?"),
                self.t(
                    "This resets preferences only. History and downloaded media are not removed."
                ),
                confirm_label=self.t("Reset to defaults"),
                translator=self.fetchy_app.translator,
            ),
            self._on_reset_confirmed,
        )

    def _on_reset_confirmed(self, confirmed: bool | None) -> None:
        if not confirmed:
            return
        defaults = default_settings()
        self._populate_form(defaults)
        self._save()

    def _populate_form(self, settings: AppSettings) -> None:
        self.query_one("#language-select", Select).value = settings.interface_language
        self.query_one("#theme-select", Select).value = settings.theme
        self.query_one("#settings-destination", Input).value = str(settings.download_directory)
        self.query_one("#max-downloads-select", Select).value = str(
            settings.max_concurrent_downloads
        )
        self.query_one("#settings-quality", Select).value = settings.video_quality
        self.query_one("#settings-container", Select).value = settings.video_container
        self.query_one("#settings-audio", Select).value = settings.audio_format
        self.query_one("#existing-files-select", Select).value = settings.existing_file_policy.value
        self.query_one(FilenameBuilder).set_template(settings.filename_template)
        self.query_one("#cookies-file", Input).value = settings.cookies_file or ""
        self.query_one("#cookies-browser", Select).value = settings.cookies_browser or ""
        self.query_one("#yt-dlp-path", Input).value = settings.yt_dlp_path or ""
        self.query_one("#ffmpeg-path", Input).value = settings.ffmpeg_path or ""
        self.query_one("#settings-embed-metadata", Checkbox).value = settings.embed_metadata
        self.query_one("#settings-embed-thumbnail", Checkbox).value = settings.embed_thumbnail
        subtitles = self.query_one("#settings-download-subtitles", Checkbox)
        subtitles.value = settings.download_subtitles
        language = self.query_one("#settings-subtitle-language", Input)
        language.value = settings.subtitle_language
        language.disabled = not settings.download_subtitles

    def _save(self) -> None:
        try:
            settings = self._build_settings()
        except DownloadError as exc:
            self._set_status(exc.summary, error=True)
            return
        self.run_worker(
            self._persist(settings),
            group="settings-save",
            exclusive=True,
            exit_on_error=False,
        )

    def _build_settings(self) -> AppSettings:
        t = self.t
        destination = validate_destination(self.query_one("#settings-destination", Input).value)
        template = validate_filename_template(self.query_one(FilenameBuilder).value())
        max_downloads = int(_select_value(self.query_one("#max-downloads-select", Select)))
        if not MIN_CONCURRENT_DOWNLOADS <= max_downloads <= MAX_CONCURRENT_DOWNLOADS:
            raise DownloadError("The concurrent download limit is out of range.")
        quality = VideoQuality(_select_value(self.query_one("#settings-quality", Select)))
        container = VideoContainer(_select_value(self.query_one("#settings-container", Select)))
        audio = AudioFormat(_select_value(self.query_one("#settings-audio", Select)))
        policy = ExistingFilePolicy(_select_value(self.query_one("#existing-files-select", Select)))
        language = _select_value(self.query_one("#language-select", Select))
        theme = _select_value(self.query_one("#theme-select", Select))
        subtitles_enabled = self.query_one("#settings-download-subtitles", Checkbox).value
        subtitle_value = (
            self.query_one("#settings-subtitle-language", Input).value.strip()
            or self.fetchy_app.settings.subtitle_language
            or "en"
        )
        subtitle_language = validate_subtitle_languages(subtitle_value)

        cookie_file_raw = self.query_one("#cookies-file", Input).value.strip()
        cookie_browser = _select_value(self.query_one("#cookies-browser", Select)) or None
        cookie_file: str | None = None
        if cookie_file_raw:
            try:
                cookie_path = Path(cookie_file_raw).expanduser()
            except (OSError, RuntimeError) as exc:
                raise DownloadError("The cookies file path could not be expanded.") from exc
            if not cookie_path.is_absolute():
                raise DownloadError("The cookies file path must be absolute.")
            if not cookie_path.is_file():
                raise DownloadError(
                    t("The cookies file does not exist."),
                    suggestion=t("Choose an existing cookies file or disable cookies."),
                )
            cookie_file = str(cookie_path)
        if cookie_file and cookie_browser:
            raise DownloadError("Choose either a cookies file or browser cookies, not both.")

        return replace(
            self.fetchy_app.settings,
            download_directory=destination,
            filename_template=template,
            max_concurrent_downloads=max_downloads,
            video_quality=quality.value,
            video_container=container.value,
            audio_format=audio.value,
            embed_metadata=self.query_one("#settings-embed-metadata", Checkbox).value,
            embed_thumbnail=self.query_one("#settings-embed-thumbnail", Checkbox).value,
            download_subtitles=subtitles_enabled,
            subtitle_language=subtitle_language,
            existing_file_policy=policy,
            interface_language=language,
            theme=theme,
            cookies_file=cookie_file,
            cookies_browser=cookie_browser,
            yt_dlp_path=self.query_one("#yt-dlp-path", Input).value.strip() or None,
            ffmpeg_path=self.query_one("#ffmpeg-path", Input).value.strip() or None,
        )

    async def _persist(self, settings: AppSettings) -> None:
        try:
            await asyncio.to_thread(save_settings, self.fetchy_app.config_path, settings)
        except ConfigError as exc:
            self._set_status(str(exc), error=True)
            return
        self.fetchy_app.apply_settings(settings)
        self._set_status(
            self.t("Settings saved. Theme applies now; language changes after restart.")
        )
        self.fetchy_app.debug_log.fetchy.info("settings saved")

    def _set_status(self, message: str, *, error: bool = False) -> None:
        status = self.query_one("#settings-status", Static)
        status.update(message)
        status.set_class(error, "inspect-error")
