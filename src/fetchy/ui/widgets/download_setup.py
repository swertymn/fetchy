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
        self._playlist_mode = False
        self._playlist_entries_available = False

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

        yield Checkbox(
            "Download all items in this playlist",
            id="playlist-confirm",
        )
        yield Static(
            "",
            id="playlist-download-note",
            classes="playlist-note",
            markup=False,
        )

        with Horizontal(id="download-actions"):
            yield Button("Start download", id="start-button", variant="primary")

        yield Static(
            "",
            id="download-setup-status",
            classes="muted",
            markup=False,
        )

    def on_mount(self) -> None:
        self.query_one("#audio-options").display = False
        self.query_one("#playlist-confirm", Checkbox).display = False
        self.query_one("#playlist-download-note").display = False
        subtitles = self.query_one("#subtitles", Checkbox).value
        self.query_one("#subtitle-languages", Input).disabled = not subtitles

    def set_media(self, media: MediaInfo) -> None:
        """Enable single-video options or require explicit playlist confirmation."""
        playlist = media.content_kind is ContentKind.PLAYLIST
        self._playlist_mode = playlist
        start = self.query_one("#start-button", Button)
        confirm = self.query_one("#playlist-confirm", Checkbox)
        note = self.query_one("#playlist-download-note", Static)

        if not playlist:
            self._playlist_entries_available = False
            confirm.display = False
            confirm.value = False
            note.display = False
            start.disabled = False
            start.label = "Start download"
            return

        entries = media.playlist.entries if media.playlist is not None else ()
        count = len(entries)
        if not count and media.playlist is not None:
            count = media.playlist.entry_count or 0
        self._playlist_entries_available = bool(entries)
        confirm.value = False
        confirm.display = True
        confirm.disabled = not entries
        confirm.label = (
            f"Download all {count} items in this playlist"
            if count
            else "Download all items in this playlist"
        )
        note.display = True
        start.label = "Start playlist download"
        if entries:
            note.update(
                f"Playlist detected with {count} item(s). "
                "Confirm above to queue every item as a separate download."
            )
            start.disabled = True
        else:
            note.update(
                "Playlist entries could not be loaded. Inspect the playlist again "
                "or use a direct video link."
            )
            start.disabled = True

    def playlist_confirmed(self) -> bool:
        if not self._playlist_mode:
            return False
        return (
            self._playlist_entries_available and self.query_one("#playlist-confirm", Checkbox).value
        )

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        if event.radio_set.id != "mode-select":
            return
        is_video = event.pressed.id == "mode-video"
        self.query_one("#video-options").display = is_video
        self.query_one("#audio-options").display = not is_video

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "subtitles":
            self.query_one("#subtitle-languages", Input).disabled = not event.value
            return
        if event.checkbox.id == "playlist-confirm" and self._playlist_mode:
            self.query_one("#start-button", Button).disabled = not (
                self._playlist_entries_available and event.value
            )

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
