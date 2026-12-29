"""Thumbnail image preview rendered with Kitty graphics Unicode placeholders."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from rich.style import Style
from rich.text import Text
from textual.widgets import Static

from fetchy.services.thumbnail_preview import (
    build_kitty_delete_sequence,
    build_kitty_placeholder_rows,
    build_kitty_transmit_sequence,
    fetch_thumbnail_png,
    supports_kitty_graphics,
)

if TYPE_CHECKING:
    from fetchy.app import FetchyApp

# 16 is the palette/truecolor index that survives both Textual color modes:
# #000010 maps to 38;2;0;0;16 in truecolor and 38;5;16 in 256-color mode.
PREVIEW_IMAGE_ID = 16
PREVIEW_COLUMNS = 36
PREVIEW_ROWS = 10


class KittyThumbnailPreview(Static):
    """Show an inspected media thumbnail when the terminal supports Kitty images."""

    def __init__(self) -> None:
        super().__init__(
            Text(""),
            id="media-preview",
            classes="thumbnail-preview",
            markup=False,
        )
        self.display = False
        self._request_token = 0
        self._image_id: int | None = None

    @property
    def fetchy_app(self) -> FetchyApp:
        return cast("FetchyApp", self.app)

    def show_thumbnail(self, url: str | None) -> None:
        """Load and display a thumbnail, replacing any previous preview."""
        self._request_token += 1
        token = self._request_token
        self._clear_image()
        if not url or not self._can_render():
            return
        self.run_worker(
            self._load_thumbnail(url, token),
            group="media-thumbnail",
            exclusive=True,
            exit_on_error=False,
        )

    def _can_render(self) -> bool:
        return not self.fetchy_app.is_headless and supports_kitty_graphics()

    async def _load_thumbnail(self, url: str, token: int) -> None:
        try:
            report = await self.fetchy_app.ensure_dependency_report()
        except Exception:
            report = None
        ffmpeg_path: str | None = None
        if report is not None and report.ffmpeg.available and report.ffmpeg.path is not None:
            ffmpeg_path = str(report.ffmpeg.path)
        png = await fetch_thumbnail_png(url, ffmpeg_executable=ffmpeg_path)
        if token != self._request_token or not self.is_mounted:
            return
        if png is None:
            self.fetchy_app.debug_log.fetchy.debug("thumbnail preview unavailable")
            return
        try:
            sequence = build_kitty_transmit_sequence(
                png,
                image_id=PREVIEW_IMAGE_ID,
                columns=PREVIEW_COLUMNS,
                rows=PREVIEW_ROWS,
            )
            rows = build_kitty_placeholder_rows(
                PREVIEW_IMAGE_ID,
                columns=PREVIEW_COLUMNS,
                rows=PREVIEW_ROWS,
            )
        except ValueError:
            return

        # Replace any stale image with this ID before sending new data.
        self._write_terminal(build_kitty_delete_sequence(PREVIEW_IMAGE_ID))
        self._write_terminal(sequence)
        self._image_id = PREVIEW_IMAGE_ID
        # Kitty reads the image ID from a truecolor foreground as 0xRRGGBB.
        style = Style(color=f"#{PREVIEW_IMAGE_ID:06x}")
        text = Text()
        for index, row in enumerate(rows):
            if index:
                text.append("\n")
            text.append(row, style=style)
        self.update(text)
        self.display = True

    def _clear_image(self) -> None:
        if self._image_id is not None:
            self._write_terminal(build_kitty_delete_sequence(self._image_id))
            self._image_id = None
        self.update(Text(""))
        self.display = False

    def _write_terminal(self, data: str) -> None:
        driver = getattr(self.app, "_driver", None)
        if driver is not None and not getattr(driver, "is_headless", False):
            driver.write(data)

    def on_unmount(self) -> None:
        self._request_token += 1
        if self._image_id is not None:
            self._write_terminal(build_kitty_delete_sequence(self._image_id))
            self._image_id = None
