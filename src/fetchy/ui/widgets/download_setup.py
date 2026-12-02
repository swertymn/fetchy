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
_SETTING_HEIGHTS = {
    VideoQuality.UHD_2160.value: 2160,
    VideoQuality.QHD_1440.value: 1440,
    VideoQuality.FHD_1080.value: 1080,
    VideoQuality.HD_720.value: 720,
    VideoQuality.SD_480.value: 480,
}
_QUALITY_BY_HEIGHT = {
    2160: VideoQuality.UHD_2160,
    1440: VideoQuality.QHD_1440,
    1080: VideoQuality.FHD_1080,
    720: VideoQuality.HD_720,
    480: VideoQuality.SD_480,
}

_PLAYLIST_UNAVAILABLE_TEXT = (
    "Playlist entries could not be loaded. Inspect the playlist again or use a direct video link."
)


class DownloadSetup(Vertical):
    """Typed download choices with sensible defaults from settings."""

    def __init__(self, settings: AppSettings, translator: Translator) -> None:
        super().__init__(id="download-setup")
        self.settings = settings
        self._translator = translator
        self._quality_formats: dict[str, MediaFormat] = {}

    def compose(self) -> ComposeResult:
        t = self._translator.t
        container_options = [(t(label), value) for label, value in _CONTAINER_OPTIONS]
        audio_options = [(t(label), value) for label, value in _AUDIO_OPTIONS]

        yield Static(t("Mode"), classes="field-label")
        yield RadioSet(
            RadioButton(t("Video"), value=True, id="mode-video"),
            RadioButton(t("Audio"), id="mode-audio"),
            id="mode-select",
        )

        with Vertical(id="video-options"), Horizontal(id="video-primary-row"):
            with Vertical(classes="field-column"):
                yield Static(t("Quality"), classes="field-label")
                yield Select(
                    [(t("Best available"), VideoQuality.BEST.value)],
                    allow_blank=False,
                    value=VideoQuality.BEST.value,
                    id="video-quality",
                    compact=True,
                )
            with Vertical(classes="field-column"):
                yield Static(t("Container"), classes="field-label")
                yield Select(
                    container_options,
                    allow_blank=False,
                    value=self.settings.video_container,
                    id="video-container",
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
        with Horizontal(id="extras-row"):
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
            value=self.settings.subtitle_language,
            placeholder=t("Subtitle languages, e.g. en,de"),
            id="subtitle-languages",
            compact=True,
        )

        yield Static(t("Trim (optional)"), classes="field-label")
        with Horizontal(id="trim-row"):
            yield Input(
                placeholder=t("Start, e.g. 00:30"),
                id="trim-start",
                compact=True,
            )
            yield Input(
                placeholder=t("End, e.g. 01:45"),
                id="trim-end",
                compact=True,
            )
        yield Static(
            t("Use mm:ss or hh:mm:ss. Leave a field empty for the start or end."),
            classes="muted",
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
        self.query_one("#audio-language-row").display = False
        subtitles = self.query_one("#subtitles", Checkbox).value
        self.query_one("#subtitle-languages", Input).disabled = not subtitles

    def apply_settings(self, settings: AppSettings) -> None:
        """Refresh form defaults from the current application settings."""
        self.settings = settings
        self.query_one("#destination-input", Input).value = str(settings.download_directory)
        self.query_one("#filename-input", Input).value = settings.filename_template
        self.query_one("#video-container", Select).value = settings.video_container
        self.query_one("#audio-format", Select).value = settings.audio_format
        self.query_one("#embed-metadata", Checkbox).value = settings.embed_metadata
        self.query_one("#embed-thumbnail", Checkbox).value = settings.embed_thumbnail
        self.query_one("#subtitles", Checkbox).value = settings.download_subtitles
        self.query_one("#subtitle-languages", Input).value = settings.subtitle_language

    def set_media(self, media: MediaInfo) -> None:
        """Populate quality choices from the source and prepare the form."""
        self._populate_quality(media)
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
        format_id: str | None = None
        format_has_audio = True
        if quality.startswith("format:"):
            media_format = self._quality_formats.get(quality)
            if media_format is None:
                raise DownloadError("The selected quality is no longer available.")
            format_id = media_format.id
            format_has_audio = media_format.has_audio
            quality = _QUALITY_BY_HEIGHT.get(media_format.height or 0, VideoQuality.BEST).value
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
            format_id=(format_id or "") if mode is MediaMode.VIDEO else "",
            format_has_audio=format_has_audio,
            audio_language=audio_language if mode is MediaMode.AUDIO else "",
            trim_start=self.query_one("#trim-start", Input).value,
            trim_end=self.query_one("#trim-end", Input).value,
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

    def _populate_quality(self, media: MediaInfo) -> None:
        t = self._translator.t
        self._quality_formats = {}
        best_by_height: dict[int, MediaFormat] = {}
        for media_format in media.formats:
            if not media_format.has_video or not media_format.height:
                continue
            current = best_by_height.get(media_format.height)
            if current is None or _format_rank(media_format) > _format_rank(current):
                best_by_height[media_format.height] = media_format

        options: list[tuple[str, str]] = [(t("Best available"), VideoQuality.BEST.value)]
        for height in sorted(best_by_height, reverse=True):
            media_format = best_by_height[height]
            value = f"format:{media_format.id}"
            self._quality_formats[value] = media_format
            options.append((self._quality_label(media_format), value))
        options.append((t("Lowest available"), VideoQuality.LOWEST.value))

        select = self.query_one("#video-quality", Select)
        select.set_options(options)
        select.value = self._default_quality(best_by_height)

    def _default_quality(self, best_by_height: dict[int, MediaFormat]) -> str:
        preferred = self.settings.video_quality
        if preferred in (VideoQuality.BEST.value, VideoQuality.LOWEST.value):
            return preferred
        desired = _SETTING_HEIGHTS.get(preferred)
        if desired is None:
            return VideoQuality.BEST.value
        if desired in best_by_height:
            return f"format:{best_by_height[desired].id}"
        lower = [height for height in best_by_height if height <= desired]
        if lower:
            chosen = max(lower)
            return f"format:{best_by_height[chosen].id}"
        return VideoQuality.BEST.value

    def _quality_label(self, media_format: MediaFormat) -> str:
        height = media_format.height or 0
        fps = media_format.fps
        suffix = f"{fps:g}" if fps is not None and fps > 30 else ""
        return f"{height}p{suffix}"


def _format_rank(media_format: MediaFormat) -> tuple[float, int, int]:
    """Rank variants of one resolution, preferring higher FPS and larger streams."""
    return (
        media_format.fps or 0,
        media_format.filesize or 0,
        1 if media_format.has_audio else 0,
    )
