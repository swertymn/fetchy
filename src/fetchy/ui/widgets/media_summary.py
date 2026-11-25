"""Reusable media details panel for the Dashboard."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Static

from fetchy.domain.enums import ContentKind
from fetchy.domain.models import MediaInfo
from fetchy.ui.formatting import (
    format_content_kind,
    format_duration,
    format_upload_date,
)


class MediaSummaryView(Vertical):
    """Displays inspected metadata and keeps its state inside the Dashboard tab."""

    def __init__(self) -> None:
        super().__init__(id="summary-view")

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

        yield Static(
            "",
            id="media-playlist-note",
            classes="playlist-note",
            markup=False,
        )
        yield Static(
            "Download setup is not available in this build yet.",
            classes="muted download-note",
        )
        with Horizontal(id="summary-actions"):
            yield Button("Back", id="back-button")

    def show_media(self, media: MediaInfo) -> None:
        """Populate the panel with inspected metadata."""
        is_video = media.content_kind is ContentKind.VIDEO
        is_playlist = media.content_kind is ContentKind.PLAYLIST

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
        note = self.query_one("#media-playlist-note", Static)
        note.display = is_playlist
        if is_playlist:
            note.update(
                "Playlist detected. Fetchy will not download all items automatically; "
                "you will choose what to download in the next step."
            )
