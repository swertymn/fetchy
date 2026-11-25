"""The Dashboard screen: inspect a URL and start the download flow."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Input, Static

from fetchy.core.urls import validate_url
from fetchy.domain.errors import InspectionError, InvalidUrlError
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.screens.media_summary import MediaSummaryScreen
from fetchy.ui.widgets.dependency_summary import DependencySummary

IDLE_HINT = "Tab to the URL field, paste a link, then press Enter."


class DashboardScreen(FetchyScreen):
    """Inspect a YouTube link without downloading media."""

    NAV_ID = "dashboard"

    def compose_contents(self) -> ComposeResult:
        yield Static("Inspect a YouTube link", classes="screen-title")
        with Horizontal(id="url-form"):
            yield Input(
                placeholder="https://www.youtube.com/watch?v=...",
                id="url-input",
            )
            yield Button("Inspect", id="inspect-button", variant="primary")
        yield Static(
            IDLE_HINT,
            id="inspect-status",
            classes="muted",
            markup=False,
        )
        yield DependencySummary()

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
            if self.is_mounted and self.app.screen is self:
                self.app.push_screen(MediaSummaryScreen(media))
        finally:
            self._set_busy(False)

    def _set_busy(self, busy: bool) -> None:
        if not self.is_mounted:
            return
        self.query_one("#url-input", Input).disabled = busy
        self.query_one("#inspect-button", Button).disabled = busy
        if busy:
            self._set_status(Text("Inspecting URL...", style="dim"), error=False)
        elif self.app.screen is self:
            self.query_one("#url-input", Input).focus()

    def _show_error(self, error: InspectionError) -> None:
        theme = self.app.current_theme
        text = Text(
            error.summary,
            style=Style(color=theme.error or "red", bold=True),
        )
        if error.suggestion:
            text.append(f"\n{error.suggestion}", style="dim")
        self._set_status(text, error=True)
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
