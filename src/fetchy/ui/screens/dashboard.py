"""The Dashboard screen: inspect a URL and start the download flow."""

from __future__ import annotations

from typing import ClassVar

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, ContentSwitcher, Input, Static

from fetchy.core.urls import validate_url
from fetchy.domain.errors import ClipboardError, InspectionError, InvalidUrlError
from fetchy.domain.models import MediaInfo
from fetchy.services.clipboard import read_clipboard_text
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.dependency_summary import DependencySummary
from fetchy.ui.widgets.media_summary import MediaSummaryView

IDLE_HINT = "Tab to the URL field, paste a link, then press Enter."
PASTED_HINT = "Pasted from clipboard. Press Enter to inspect."


class DashboardScreen(FetchyScreen):
    """Inspect a YouTube link without downloading media."""

    NAV_ID = "dashboard"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "show_inspector", "Back", key_display="Esc"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._summary_visible = False

    def compose_contents(self) -> ComposeResult:
        with ContentSwitcher(initial="inspect-view", id="dashboard-views"):
            with Vertical(id="inspect-view"):
                yield Static("Inspect a YouTube link", classes="screen-title")
                with Vertical(id="url-form"):
                    yield Input(
                        placeholder="https://www.youtube.com/watch?v=...",
                        id="url-input",
                    )
                with Horizontal(id="inspect-actions"):
                    yield Button("Paste", id="paste-button")
                    yield Button("Inspect", id="inspect-button", variant="primary")
                yield Static(
                    IDLE_HINT,
                    id="inspect-status",
                    classes="muted",
                    markup=False,
                )
                yield DependencySummary()
            yield MediaSummaryView()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "show_inspector":
            return self._summary_visible
        return True

    def action_show_inspector(self) -> None:
        """Return from the media details view to the URL form."""
        if not self._summary_visible:
            return
        self._summary_visible = False
        self.query_one(ContentSwitcher).current = "inspect-view"
        self.refresh_bindings()
        self.query_one("#url-input", Input).focus()

    def on_mount(self) -> None:
        self._refresh_dependencies()

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._refresh_dependencies()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._begin_inspection()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "inspect-button":
            self._begin_inspection()
        elif event.button.id == "paste-button":
            self._paste_from_clipboard()
        elif event.button.id == "back-button":
            self.action_show_inspector()

    def _begin_inspection(self) -> None:
        raw_url = self.query_one("#url-input", Input).value
        try:
            url = validate_url(raw_url)
        except InvalidUrlError as exc:
            self._show_error(exc)
            return

        self._set_busy(True)
        self.run_worker(
            self._inspect(url),
            group="inspect-url",
            exclusive=True,
            exit_on_error=False,
        )

    async def _inspect(self, url: str) -> None:
        try:
            media = await self.fetchy_app.inspect_media(url)
        except InspectionError as exc:
            self._show_error(exc)
        except Exception as exc:
            self.log(f"URL inspection failed: {type(exc).__name__}: {exc}")
            self._show_error(
                InspectionError(
                    "Could not inspect this URL.",
                    suggestion="Try again or check that yt-dlp is up to date.",
                )
            )
        else:
            self._set_status(Text(IDLE_HINT, style="dim"), error=False)
            self._show_summary(media)
        finally:
            self._set_busy(False)

    def _show_summary(self, media: MediaInfo) -> None:
        self.query_one(MediaSummaryView).show_media(media)
        self.query_one(ContentSwitcher).current = "summary-view"
        self._summary_visible = True
        self.refresh_bindings()
        if self.is_mounted and self.app.screen is self:
            self.query_one("#back-button", Button).focus()

    def _paste_from_clipboard(self) -> None:
        self.query_one("#paste-button", Button).disabled = True
        self._set_status(Text("Reading clipboard...", style="dim"), error=False)
        self.run_worker(
            self._read_clipboard(),
            group="clipboard",
            exclusive=True,
            exit_on_error=False,
        )

    async def _read_clipboard(self) -> None:
        try:
            text = await read_clipboard_text()
        except ClipboardError as exc:
            self._show_error(exc)
        except Exception as exc:
            self.log(f"Clipboard read failed: {type(exc).__name__}: {exc}")
            self._show_error(
                ClipboardError(
                    "Could not read the clipboard.",
                    suggestion="Use Ctrl+Shift+V to paste into the URL field.",
                )
            )
        else:
            input_widget = self.query_one("#url-input", Input)
            input_widget.value = text
            input_widget.focus()
            self._set_status(Text(PASTED_HINT, style="dim"), error=False)
        finally:
            if self.is_mounted:
                self.query_one("#paste-button", Button).disabled = False

    def _set_busy(self, busy: bool) -> None:
        if not self.is_mounted:
            return
        self.query_one("#url-input", Input).disabled = busy
        self.query_one("#inspect-button", Button).disabled = busy
        self.query_one("#paste-button", Button).disabled = busy
        if busy:
            self._set_status(Text("Inspecting URL...", style="dim"), error=False)
        elif self.app.screen is self:
            self.query_one("#url-input", Input).focus()

    def _show_error(self, error: InspectionError | ClipboardError) -> None:
        theme = self.app.current_theme
        text = Text(
            error.summary,
            style=Style(color=theme.error or "red", bold=True),
        )
        if error.suggestion:
            text.append(f"\n{error.suggestion}", style="dim")
        self._set_status(text, error=True)
        if self.is_mounted:
            self.query_one("#url-input", Input).focus()

    def _set_status(self, content: Text, *, error: bool) -> None:
        status = self.query_one("#inspect-status", Static)
        status.update(content)
        status.set_class(error, "inspect-error")

    def _refresh_dependencies(self) -> None:
        self.run_worker(
            self._load_dependencies(),
            group=f"dependencies-{self.NAV_ID}",
            exit_on_error=False,
        )

    async def _load_dependencies(self) -> None:
        report = await self.fetchy_app.ensure_dependency_report()
        self.query_one(DependencySummary).show_report(report)
