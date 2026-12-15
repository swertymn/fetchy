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
from fetchy.domain.models import (
    AppSettings,
    DownloadOptions,
    MediaFormat,
    MediaInfo,
    MediaLanguage,
)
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

        with Vertical(id="subtitle-row"):
            yield Static(t("Subtitles"), classes="field-label")
            yield Select(
                [(t("Off"), "")],
                allow_blank=False,
                value="",
                id="subtitles-select",
                compact=True,
            )
        yield Static(
            "",
            id="subtitle-availability",
            classes="muted",
            markup=False,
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

    def apply_settings(self, settings: AppSettings) -> None:
        """Refresh form defaults from the current application settings."""
        self.settings = settings
        self.query_one("#destination-input", Input).value = str(settings.download_directory)
        self.query_one("#filename-input", Input).value = settings.filename_template
        self.query_one("#video-container", Select).value = settings.video_container
        self.query_one("#audio-format", Select).value = settings.audio_format
        self.query_one("#embed-metadata", Checkbox).value = settings.embed_metadata
        self.query_one("#embed-thumbnail", Checkbox).value = settings.embed_thumbnail

    def set_media(self, media: MediaInfo) -> None:
        """Populate quality and language choices from the source."""
        self._populate_quality(media)
        self._populate_audio_languages(media.audio_languages)
        self._populate_subtitles(media)
        playlist = media.content_kind is ContentKind.PLAYLIST
        start = self.query_one("#start-button", Button)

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

    def build_options(self) -> DownloadOptions:
        """Validate the form and return typed options."""
        mode = (
            MediaMode.VIDEO if self.query_one("#mode-video", RadioButton).value else MediaMode.AUDIO
        )
        quality = self._select_value("#video-quality")
        container = self._select_value("#video-container")
        audio_format = self._select_value("#audio-format")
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
        download_subtitles = False
        download_auto_subtitles = False
        subtitle_languages = "en"
        subtitle_value = self.query_one("#subtitles-select", Select).value
        if isinstance(subtitle_value, str) and ":" in subtitle_value:
            source, subtitle_languages = subtitle_value.split(":", 1)
            download_subtitles = source == "manual"
            download_auto_subtitles = source == "auto"

        return build_download_options(
            mode=mode.value,
            destination=self.query_one("#destination-input", Input).value,
            filename_template=self.query_one("#filename-input", Input).value,
            video_quality=quality,
            video_container=container,
            audio_format=audio_format,
            embed_metadata=self.query_one("#embed-metadata", Checkbox).value,
            embed_thumbnail=self.query_one("#embed-thumbnail", Checkbox).value,
            download_subtitles=download_subtitles,
            subtitle_languages=subtitle_languages,
            download_auto_subtitles=download_auto_subtitles,
            existing_file_policy=self.settings.existing_file_policy.value,
            cookies_file=self.settings.cookies_file or "",
            cookies_browser=self.settings.cookies_browser or "",
            format_id=(format_id or "") if mode is MediaMode.VIDEO else "",
            format_has_audio=format_has_audio,
            audio_language=audio_language,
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

    def _populate_audio_languages(self, languages: tuple[MediaLanguage, ...]) -> None:
        t = self._translator.t
        ordered = sorted(
            _unique_languages(languages),
            key=lambda item: ((item.name or item.code).casefold(), item.code),
        )
        select = self.query_one("#audio-language", Select)
        select.set_options(
            [(t("Automatic"), "")]
            + [(self._language_label(track), track.code) for track in ordered]
        )
        select.value = ""
        self.query_one("#audio-language-row").display = bool(ordered)

    def _populate_subtitles(self, media: MediaInfo) -> None:
        t = self._translator.t
        select = self.query_one("#subtitles-select", Select)
        availability = self.query_one("#subtitle-availability", Static)
        tracks = _unique_languages(media.subtitle_languages)
        if tracks:
            ordered = sorted(
                tracks,
                key=lambda item: (
                    (item.name or item.code).casefold(),
                    item.code,
                    item.automatic,
                ),
            )
            options = [(t("Off"), "")] + [
                (self._language_label(track), _subtitle_option_value(track)) for track in ordered
            ]
            select.set_options(options)
            select.disabled = False
            select.value = self._default_subtitle_value(tuple(ordered))
            availability.update("")
            availability.display = False
            return

        if media.content_kind is ContentKind.PLAYLIST:
            languages = self.settings.subtitle_language
            select.set_options(
                [
                    (t("Off"), ""),
                    (
                        t("Use Settings default ({languages})", languages=languages),
                        f"manual:{languages}",
                    ),
                    (
                        t("Auto captions from Settings ({languages})", languages=languages),
                        f"auto:{languages}",
                    ),
                ]
            )
            select.disabled = False
            select.value = f"manual:{languages}" if self.settings.download_subtitles else ""
            availability.update(
                t("Subtitle availability is checked for each playlist item when downloading.")
            )
            availability.display = True
            return

        select.set_options([(t("Off"), "")])
        select.value = ""
        select.disabled = True
        availability.update(t("No subtitles available for this video."))
        availability.display = True

    def _default_subtitle_value(self, tracks: tuple[MediaLanguage, ...]) -> str:
        if not self.settings.download_subtitles:
            return ""
        preferred = [
            part.strip() for part in self.settings.subtitle_language.split(",") if part.strip()
        ]
        for code in preferred:
            for automatic in (False, True):
                for track in tracks:
                    if track.code == code and track.automatic is automatic:
                        return _subtitle_option_value(track)
        for automatic in (False, True):
            for track in tracks:
                if track.automatic is automatic:
                    return _subtitle_option_value(track)
        return ""

    def _language_label(self, track: MediaLanguage) -> str:
        t = self._translator.t
        name = track.name or track.code
        if name.casefold() == track.code.casefold():
            return t("{code} (auto)", code=track.code) if track.automatic else track.code
        if track.automatic:
            return t("{name} ({code}, auto)", name=name, code=track.code)
        return t("{name} ({code})", name=name, code=track.code)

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


def _subtitle_option_value(track: MediaLanguage) -> str:
    return f"{'auto' if track.automatic else 'manual'}:{track.code}"


def _unique_languages(languages: tuple[MediaLanguage, ...]) -> tuple[MediaLanguage, ...]:
    unique: dict[tuple[str, bool], MediaLanguage] = {}
    for track in languages:
        key = (track.code, track.automatic)
        current = unique.get(key)
        if current is None or (current.name is None and track.name is not None):
            unique[key] = track
    return tuple(unique.values())


def _format_rank(media_format: MediaFormat) -> tuple[float, int, int]:
    """Rank variants of one resolution, preferring higher FPS and larger streams."""
    return (
        media_format.fps or 0,
        media_format.filesize or 0,
        1 if media_format.has_audio else 0,
    )
