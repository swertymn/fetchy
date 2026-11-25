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
from fetchy.domain.models import AppSettings, DownloadOptions, MediaFormat, MediaInfo
from fetchy.services.i18n import Translator
from fetchy.ui.formatting import format_bytes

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

_PLAYLIST_UNAVAILABLE_TEXT = (
    "Playlist entries could not be loaded. Inspect the playlist again or use a direct video link."
)


class DownloadSetup(Vertical):
    """Typed download choices with sensible defaults from settings."""

    def __init__(self, settings: AppSettings, translator: Translator) -> None:
        super().__init__(id="download-setup")
        self.settings = settings
        self._translator = translator
        self._format_map: dict[str, bool] = {}

    def compose(self) -> ComposeResult:
        t = self._translator.t
        quality_options = [(t(label), value) for label, value in _QUALITY_OPTIONS]
        container_options = [(t(label), value) for label, value in _CONTAINER_OPTIONS]
        audio_options = [(t(label), value) for label, value in _AUDIO_OPTIONS]

        yield Static(t("Download"), classes="section-title")

        yield Static(t("Mode"), classes="field-label")
        yield RadioSet(
            RadioButton(t("Video"), value=True, id="mode-video"),
            RadioButton(t("Audio"), id="mode-audio"),
            id="mode-select",
        )

        with Vertical(id="video-options"):
            yield Static(t("Quality"), classes="field-label")
            yield Select(
                quality_options,
                allow_blank=False,
                value=self.settings.video_quality,
                id="video-quality",
                compact=True,
            )
            yield Static(t("Container"), classes="field-label")
            yield Select(
                container_options,
                allow_blank=False,
                value=self.settings.video_container,
                id="video-container",
                compact=True,
            )
            with Vertical(id="specific-format-row"):
                yield Static(t("Specific format"), classes="field-label")
                yield Select(
                    [(t("Use quality preset"), "")],
                    allow_blank=False,
                    value="",
                    id="specific-format",
                    compact=True,
                )

        with Vertical(id="audio-options"):
            yield Static(t("Audio format"), classes="field-label")
            yield Select(
                audio_options,
                allow_blank=False,
                value=self.settings.audio_format,
                id="audio-format",
                compact=True,
            )
            with Vertical(id="specific-audio-format-row"):
                yield Static(t("Specific audio format"), classes="field-label")
                yield Select(
                    [(t("Best available audio"), "")],
                    allow_blank=False,
                    value="",
                    id="specific-audio-format",
                    compact=True,
                )
            with Vertical(id="audio-language-row"):
                yield Static(t("Audio language"), classes="field-label")
                yield Select(
                    [(t("Automatic"), "")],
                    allow_blank=False,
                    value="",
                    id="audio-language",
                    compact=True,
                )

        yield Static(t("Save to"), classes="field-label")
        yield Input(
            value=str(self.settings.download_directory),
            id="destination-input",
            compact=True,
        )

        yield Static(t("Filename template"), classes="field-label")
        yield Input(
            value=self.settings.filename_template,
            id="filename-input",
            compact=True,
        )

        yield Static(t("Extras"), classes="field-label")
        yield Checkbox(
            t("Embed metadata"),
            value=self.settings.embed_metadata,
            id="embed-metadata",
        )
        yield Checkbox(
            t("Embed thumbnail"),
            value=self.settings.embed_thumbnail,
            id="embed-thumbnail",
        )
        yield Checkbox(
            t("Download subtitles"),
            value=self.settings.download_subtitles,
            id="subtitles",
        )
        yield Input(
            value="en",
            placeholder=t("Subtitle languages, e.g. en,de"),
            id="subtitle-languages",
            compact=True,
        )

        with Horizontal(id="download-actions"):
            yield Button(t("Start download"), id="start-button", variant="primary")

        yield Static(
            "",
            id="download-setup-status",
            classes="muted",
            markup=False,
        )

    def on_mount(self) -> None:
        self.query_one("#audio-options").display = False
        self.query_one("#specific-format-row").display = False
        self.query_one("#specific-audio-format-row").display = False
        self.query_one("#audio-language-row").display = False
        subtitles = self.query_one("#subtitles", Checkbox).value
        self.query_one("#subtitle-languages", Input).disabled = not subtitles

    def set_media(self, media: MediaInfo) -> None:
        """Populate format choices; playlists start from the selection widget."""
        self._populate_formats(media)
        playlist = media.content_kind is ContentKind.PLAYLIST
        start = self.query_one("#start-button", Button)
        languages = {
            format.language for format in media.formats if format.language and format.has_audio
        }
        language_row = self.query_one("#audio-language-row")
        language_select = self.query_one("#audio-language", Select)
        language_select.set_options(
            [(self._translator.t("Automatic"), "")]
            + [(language, language) for language in sorted(languages)]
        )
        language_row.display = bool(languages)

        if not playlist:
            start.display = True
            start.disabled = False
            start.label = self._translator.t("Start download")
            return

        entries = media.playlist.entries if media.playlist is not None else ()
        start.display = False
        start.disabled = True
        start.label = self._translator.t("Start playlist download")
        if not entries and media.playlist is not None:
            self.show_error(
                DownloadError(
                    self._translator.t(_PLAYLIST_UNAVAILABLE_TEXT),
                    suggestion=self._translator.t(
                        "Inspect the playlist again or use a direct video link."
                    ),
                )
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

    def build_options(self) -> DownloadOptions:
        """Validate the form and return typed options."""
        mode = (
            MediaMode.VIDEO if self.query_one("#mode-video", RadioButton).value else MediaMode.AUDIO
        )
        quality = self._select_value("#video-quality")
        container = self._select_value("#video-container")
        audio_format = self._select_value("#audio-format")
        subtitles = self.query_one("#subtitles", Checkbox).value
        specific_format = self.query_one("#specific-format", Select).value
        video_format_id = specific_format if isinstance(specific_format, str) else ""
        specific_audio = self.query_one("#specific-audio-format", Select).value
        audio_format_id = specific_audio if isinstance(specific_audio, str) else ""
        format_id = video_format_id if mode is MediaMode.VIDEO else audio_format_id
        audio_language_value = self.query_one("#audio-language", Select).value
        audio_language = audio_language_value if isinstance(audio_language_value, str) else ""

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
            existing_file_policy=self.settings.existing_file_policy.value,
            cookies_file=self.settings.cookies_file or "",
            cookies_browser=self.settings.cookies_browser or "",
            format_id=format_id,
            format_has_audio=self._format_map.get(format_id, True),
            audio_language=audio_language if mode is MediaMode.AUDIO else "",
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

    def _populate_formats(self, media: MediaInfo) -> None:
        t = self._translator.t
        self._format_map = {}
        video_options: list[tuple[str, str]] = [(t("Use quality preset"), "")]
        audio_options: list[tuple[str, str]] = [(t("Best available audio"), "")]
        for media_format in media.formats:
            if media_format.has_video:
                video_options.append((self._format_label(media_format), media_format.id))
                self._format_map[media_format.id] = media_format.has_audio
            if media_format.has_audio and not media_format.has_video:
                audio_options.append((self._audio_format_label(media_format), media_format.id))

        video_select = self.query_one("#specific-format", Select)
        video_select.set_options(video_options)
        video_select.value = ""
        self.query_one("#specific-format-row").display = len(video_options) > 1

        audio_select = self.query_one("#specific-audio-format", Select)
        audio_select.set_options(audio_options)
        audio_select.value = ""
        self.query_one("#specific-audio-format-row").display = len(audio_options) > 1

    def _format_label(self, media_format: MediaFormat) -> str:
        parts: list[str] = []
        if media_format.height:
            parts.append(f"{media_format.height}p")
        else:
            parts.append(media_format.format_note or media_format.ext)
        parts.append(media_format.ext)
        if media_format.vcodec and media_format.vcodec != "none":
            parts.append(media_format.vcodec.split(".")[0])
        if media_format.fps:
            parts.append(f"{media_format.fps:g}fps")
        if media_format.filesize:
            parts.append(f"~{format_bytes(media_format.filesize)}")
        return " · ".join(parts)

    def _audio_format_label(self, media_format: MediaFormat) -> str:
        parts: list[str] = []
        if media_format.language:
            parts.append(media_format.language)
        parts.append(media_format.ext)
        if media_format.acodec and media_format.acodec != "none":
            parts.append(media_format.acodec.split(".")[0])
        if media_format.format_note:
            parts.append(media_format.format_note)
        if media_format.filesize:
            parts.append(f"~{format_bytes(media_format.filesize)}")
        return " · ".join(parts)
