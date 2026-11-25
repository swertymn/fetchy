"""Reusable media details panel for the Dashboard."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Static

from fetchy.domain.enums import ContentKind
from fetchy.domain.models import AppSettings, MediaInfo
from fetchy.ui.formatting import (
    format_content_kind,
    format_duration,
    format_upload_date,
)
from fetchy.ui.widgets.download_setup import DownloadSetup


class MediaSummaryView(Vertical):
    """Displays inspected metadata and the download setup for the Dashboard."""

    def __init__(self, settings: AppSettings) -> None:
        super().__init__(id="summary-view")
        self._setup = DownloadSetup(settings)

    def compose(self) -> ComposeResult:
        yield Static("Media details", classes="screen-title")
        yield Static("", id="media-title", classes="media-title", markup=False)

        with Horizontal(classes="info-row"):
            yield Static("Uploader", classes="info-label")
            yield Static("Unknown", id="media-uploader", classes="info-value", markup=False)

        with Horizontal(classes="info-row"):
            yield Static("Type", classes="info-label")
            yield Static("Video", id="media-type", classes="info-value")

        with Horizontal(id="media-duration-row", classes="info-row"):
            yield Static("Duration", classes="info-label")
            yield Static("Unknown", id="media-duration", classes="info-value")

        with Horizontal(id="media-uploaded-row", classes="info-row"):
            yield Static("Uploaded", classes="info-label")
            yield Static("Unknown", id="media-uploaded", classes="info-value")

        with Horizontal(classes="info-row"):
            yield Static("Link", classes="info-label")
            yield Static("", id="media-link", classes="info-value", markup=False)

        with Horizontal(id="media-thumbnail-row", classes="info-row"):
            yield Static("Thumbnail", classes="info-label")
            yield Static("", id="media-thumbnail", classes="info-value", markup=False)

        with Horizontal(id="summary-actions"):
            yield Button("Back", id="back-button")

        yield self._setup

    def show_media(self, media: MediaInfo) -> None:
        """Populate the panel with inspected metadata."""
        is_video = media.content_kind is ContentKind.VIDEO

        self.query_one("#media-title", Static).update(media.title or "Untitled")
        self.query_one("#media-uploader", Static).update(media.uploader or "Unknown")
        self.query_one("#media-type", Static).update(format_content_kind(media))
        self.query_one("#media-duration", Static).update(format_duration(media.duration_seconds))
        self.query_one("#media-uploaded", Static).update(format_upload_date(media.upload_date))
        self.query_one("#media-link", Static).update(media.webpage_url or media.url)
        self.query_one("#media-thumbnail", Static).update(media.thumbnail_url or "")

        self.query_one("#media-duration-row").display = is_video
        self.query_one("#media-uploaded-row").display = is_video
        self.query_one("#media-thumbnail-row").display = media.thumbnail_url is not None
        self._setup.set_media(media)
