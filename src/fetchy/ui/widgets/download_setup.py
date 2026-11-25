"""Download setup form shown after URL inspection."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Checkbox, Input, RadioButton, RadioSet, Select, Static

from fetchy.core.options import build_download_options
from fetchy.domain.enums import (
    AudioFormat,
    ContentKind,
    MediaMode,
    VideoContainer,
    VideoQuality,
)
from fetchy.domain.errors import DownloadError
from fetchy.domain.models import AppSettings, DownloadOptions, MediaInfo

_QUALITY_OPTIONS = [
    ("Best available", VideoQuality.BEST.value),
    ("2160p (4K)", VideoQuality.UHD_2160.value),
    ("1440p", VideoQuality.QHD_1440.value),
    ("1080p", VideoQuality.FHD_1080.value),
    ("720p", VideoQuality.HD_720.value),
    ("480p", VideoQuality.SD_480.value),
    ("Lowest available", VideoQuality.LOWEST.value),
]
_CONTAINER_OPTIONS = [
    ("MP4 (preferred)", VideoContainer.MP4.value),
    ("MKV", VideoContainer.MKV.value),
    ("Automatic", VideoContainer.AUTO.value),
]
_AUDIO_OPTIONS = [
    ("Best available (no re-encode)", AudioFormat.BEST.value),
    ("MP3", AudioFormat.MP3.value),
    ("M4A", AudioFormat.M4A.value),
    ("Opus", AudioFormat.OPUS.value),
    ("FLAC", AudioFormat.FLAC.value),
    ("WAV", AudioFormat.WAV.value),
]


class DownloadSetup(Vertical):
    """Typed download choices with sensible defaults from settings."""

    def __init__(self, settings: AppSettings) -> None:
        super().__init__(id="download-setup")
        self.settings = settings

    def compose(self) -> ComposeResult:
        yield Static("Download", classes="section-title")

        yield Static("Mode", classes="field-label")
        yield RadioSet(
            RadioButton("Video", value=True, id="mode-video"),
            RadioButton("Audio", id="mode-audio"),
            id="mode-select",
        )

        with Vertical(id="video-options"):
            yield Static("Quality", classes="field-label")
            yield Select(
                _QUALITY_OPTIONS,
                allow_blank=False,
                value=self.settings.video_quality,
                id="video-quality",
                compact=True,
            )
            yield Static("Container", classes="field-label")
            yield Select(
                _CONTAINER_OPTIONS,
                allow_blank=False,
                value=self.settings.video_container,
                id="video-container",
                compact=True,
            )

        with Vertical(id="audio-options"):
            yield Static("Audio format", classes="field-label")
            yield Select(
                _AUDIO_OPTIONS,
                allow_blank=False,
                value=self.settings.audio_format,
                id="audio-format",
                compact=True,
            )

        yield Static("Save to", classes="field-label")
        yield Input(
            value=str(self.settings.download_directory),
            id="destination-input",
            compact=True,
        )

        yield Static("Filename template", classes="field-label")
        yield Input(
            value=self.settings.filename_template,
            id="filename-input",
            compact=True,
        )

        yield Static("Extras", classes="field-label")
        yield Checkbox(
            "Embed metadata",
            value=self.settings.embed_metadata,
            id="embed-metadata",
        )
        yield Checkbox(
            "Embed thumbnail",
            value=self.settings.embed_thumbnail,
            id="embed-thumbnail",
        )
        yield Checkbox(
            "Download subtitles",
            value=self.settings.download_subtitles,
            id="subtitles",
        )
        yield Input(
            value="en",
            placeholder="Subtitle languages, e.g. en,de",
            id="subtitle-languages",
            compact=True,
        )

        with Horizontal(id="download-actions"):
            yield Button("Start download", id="start-button", variant="primary")

        yield Static(
            "",
            id="download-setup-status",
            classes="muted",
            markup=False,
        )
        yield Static(
            "",
            id="playlist-download-note",
            classes="playlist-note",
            markup=False,
        )

    def on_mount(self) -> None:
        self.query_one("#audio-options").display = False
        self.query_one("#playlist-download-note").display = False
        subtitles = self.query_one("#subtitles", Checkbox).value
        self.query_one("#subtitle-languages", Input).disabled = not subtitles

    def set_media(self, media: MediaInfo) -> None:
        """Enable or block starting based on the inspected content kind."""
        playlist = media.content_kind is ContentKind.PLAYLIST
        self.query_one("#start-button", Button).disabled = playlist
        note = self.query_one("#playlist-download-note", Static)
        note.display = playlist
        if playlist:
            note.update(
                "Playlist detected. Downloading all playlist items is not available yet; "
                "inspect a single video link to download it."
            )

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        if event.radio_set.id != "mode-select":
            return
        is_video = event.pressed.id == "mode-video"
        self.query_one("#video-options").display = is_video
        self.query_one("#audio-options").display = not is_video

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id != "subtitles":
            return
        self.query_one("#subtitle-languages", Input).disabled = not event.value

    def build_options(self) -> DownloadOptions:
        """Validate the form and return typed options."""
        mode = (
            MediaMode.VIDEO if self.query_one("#mode-video", RadioButton).value else MediaMode.AUDIO
        )
        quality = self._select_value("#video-quality")
        container = self._select_value("#video-container")
        audio_format = self._select_value("#audio-format")
        subtitles = self.query_one("#subtitles", Checkbox).value

        return build_download_options(
            mode=mode.value,
            destination=self.query_one("#destination-input", Input).value,
            filename_template=self.query_one("#filename-input", Input).value,
            video_quality=quality,
            video_container=container,
            audio_format=audio_format,
            embed_metadata=self.query_one("#embed-metadata", Checkbox).value,
            embed_thumbnail=self.query_one("#embed-thumbnail", Checkbox).value,
            download_subtitles=subtitles,
            subtitle_languages=self.query_one("#subtitle-languages", Input).value,
        )

    def show_error(self, error: DownloadError) -> None:
        theme = self.app.current_theme
        text = Text(error.summary, style=Style(color=theme.error or "red", bold=True))
        if error.suggestion:
            text.append(f"\n{error.suggestion}", style="dim")
        status = self.query_one("#download-setup-status", Static)
        status.update(text)
        status.set_class(True, "inspect-error")

    def clear_error(self) -> None:
        status = self.query_one("#download-setup-status", Static)
        status.update("")
        status.set_class(False, "inspect-error")

    def _select_value(self, selector: str) -> str:
        value = self.query_one(selector, Select).value
        if not isinstance(value, str):
            raise DownloadError(
                "Choose every download option.",
                suggestion="Select a quality, container, and audio format.",
            )
        return value
