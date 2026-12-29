"""Reusable media details panel for the Dashboard."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Static

from fetchy.domain.enums import ContentKind
from fetchy.domain.models import AppSettings, MediaInfo
from fetchy.services.i18n import Translator
from fetchy.ui.formatting import (
    format_content_kind,
    format_duration,
    format_upload_date,
)
from fetchy.ui.widgets.download_setup import DownloadSetup
from fetchy.ui.widgets.playlist_selection import PlaylistSelection
from fetchy.ui.widgets.thumbnail_preview import KittyThumbnailPreview


class MediaSummaryView(Vertical):
    """Displays inspected metadata and the download setup for the Dashboard."""

    def __init__(self, settings: AppSettings, translator: Translator) -> None:
        super().__init__(id="summary-view")
        self._translator = translator
        self._setup = DownloadSetup(settings, translator)
        self._playlist = PlaylistSelection(translator)
        self._playlist.display = False
        self._preview = KittyThumbnailPreview()

    def compose(self) -> ComposeResult:
        t = self._translator.t
        yield Static(t("Media details"), classes="screen-title")
        yield Static("", id="media-title", classes="media-title", markup=False)

        with Horizontal(classes="info-row"):
            yield Static(t("Uploader"), classes="info-label")
            yield Static(t("Unknown"), id="media-uploader", classes="info-value", markup=False)

        with Horizontal(classes="info-row"):
            yield Static(t("Type"), classes="info-label")
            yield Static(t("Video"), id="media-type", classes="info-value")

        with Horizontal(id="media-formats-row", classes="info-row"):
            yield Static(t("Formats"), classes="info-label")
            yield Static("", id="media-formats", classes="info-value", markup=False)

        with Horizontal(id="media-duration-row", classes="info-row"):
            yield Static(t("Duration"), classes="info-label")
            yield Static(t("Unknown"), id="media-duration", classes="info-value")

        with Horizontal(id="media-uploaded-row", classes="info-row"):
            yield Static(t("Uploaded"), classes="info-label")
            yield Static(t("Unknown"), id="media-uploaded", classes="info-value")

        with Horizontal(classes="info-row"):
            yield Static(t("Link"), classes="info-label")
            yield Static("", id="media-link", classes="info-value", markup=False)

        with Horizontal(id="media-thumbnail-row", classes="info-row"):
            yield Static(t("Thumbnail"), classes="info-label")
            yield Static("", id="media-thumbnail", classes="info-value", markup=False)

        yield self._preview

        with Horizontal(id="summary-actions"):
            yield Button(t("Back"), id="back-button")

        yield self._playlist
        yield self._setup

    def show_media(self, media: MediaInfo, settings: AppSettings) -> None:
        """Populate the panel with inspected metadata."""
        t = self._translator.t
        is_video = media.content_kind is ContentKind.VIDEO
        self._setup.apply_settings(settings)

        self.query_one("#media-title", Static).update(media.title or t("Untitled"))
        self.query_one("#media-uploader", Static).update(media.uploader or t("Unknown"))
        self.query_one("#media-type", Static).update(t(format_content_kind(media)))
        self.query_one("#media-duration", Static).update(format_duration(media.duration_seconds))
        self.query_one("#media-uploaded", Static).update(format_upload_date(media.upload_date))
        self.query_one("#media-link", Static).update(media.webpage_url or media.url)
        self.query_one("#media-thumbnail", Static).update(media.thumbnail_url or "")
        self._preview.show_thumbnail(media.thumbnail_url)

        formats_row = self.query_one("#media-formats-row")
        if is_video:
            video_count = sum(1 for item in media.formats if item.has_video)
            audio_count = sum(1 for item in media.formats if item.has_audio)
            if media.formats:
                formats_text = t(
                    "{count} formats ({video} video, {audio} audio)",
                    count=len(media.formats),
                    video=video_count,
                    audio=audio_count,
                )
            else:
                formats_text = t("No format details reported")
            self.query_one("#media-formats", Static).update(formats_text)
            formats_row.display = True
        else:
            formats_row.display = False

        self.query_one("#media-duration-row").display = is_video
        self.query_one("#media-uploaded-row").display = is_video
        self.query_one("#media-thumbnail-row").display = media.thumbnail_url is not None
        if media.content_kind is ContentKind.PLAYLIST:
            entries = media.playlist.entries if media.playlist is not None else ()
            self._playlist.set_entries(entries)
            self._playlist.display = True
        else:
            self._playlist.display = False
        self._setup.set_media(media)
