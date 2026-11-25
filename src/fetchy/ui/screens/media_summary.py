"""Media details shown after a successful URL inspection."""

from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.widgets import Static

from fetchy.domain.enums import ContentKind
from fetchy.domain.models import MediaInfo
from fetchy.ui.formatting import (
    format_content_kind,
    format_duration,
    format_upload_date,
)
from fetchy.ui.screens.base import FetchyScreen


class MediaSummaryScreen(FetchyScreen):
    """A read-only summary of inspected media. Download setup arrives in M4."""

    NAV_ID = "dashboard"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "back", "Back", key_display="Esc"),
    ]

    def __init__(self, media: MediaInfo) -> None:
        super().__init__()
        self.media = media

    def compose_contents(self) -> ComposeResult:
        media = self.media
        yield Static("Media details", classes="screen-title")
        yield Static(media.title or "Untitled", classes="media-title", markup=False)

        with Horizontal(classes="info-row"):
            yield Static("Uploader", classes="info-label")
            yield Static(media.uploader or "Unknown", classes="info-value", markup=False)

        with Horizontal(classes="info-row"):
            yield Static("Type", classes="info-label")
            yield Static(format_content_kind(media), classes="info-value")

        if media.content_kind is ContentKind.VIDEO:
            with Horizontal(classes="info-row"):
                yield Static("Duration", classes="info-label")
                yield Static(format_duration(media.duration_seconds), classes="info-value")

            with Horizontal(classes="info-row"):
                yield Static("Uploaded", classes="info-label")
                yield Static(format_upload_date(media.upload_date), classes="info-value")

        with Horizontal(classes="info-row"):
            yield Static("Link", classes="info-label")
            yield Static(
                media.webpage_url or media.url,
                classes="info-value",
                markup=False,
            )

        if media.thumbnail_url:
            with Horizontal(classes="info-row"):
                yield Static("Thumbnail", classes="info-label")
                yield Static(
                    media.thumbnail_url,
                    classes="info-value",
                    markup=False,
                )

        if media.content_kind is ContentKind.PLAYLIST:
            yield Static(
                "Playlist detected. Fetchy will not download all items automatically; "
                "you will choose what to download in the next step.",
                classes="playlist-note",
                markup=False,
            )

        yield Static(
            "Download setup is not available in this build yet.",
            classes="muted download-note",
        )

    def action_back(self) -> None:
        self.app.pop_screen()
