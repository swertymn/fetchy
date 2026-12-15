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

from fetchy import installed_version
from fetchy.core.urls import validate_url
from fetchy.domain.errors import ClipboardError, DownloadError, InspectionError, InvalidUrlError
from fetchy.domain.models import DependencyReport, MediaInfo
from fetchy.services.clipboard import read_clipboard_text
from fetchy.services.updater import StartupUpdateStatus, is_newer_version
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.dependency_summary import DependencySummary
from fetchy.ui.widgets.download_setup import DownloadSetup
from fetchy.ui.widgets.media_summary import MediaSummaryView
from fetchy.ui.widgets.playlist_selection import PlaylistSelection

IDLE_HINT = "Tab to the URL field, paste a link, then press Enter."


class DashboardScreen(FetchyScreen):
    """Inspect a YouTube link without downloading media."""

    NAV_ID = "dashboard"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "show_inspector", "Back", key_display="Esc"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._summary_visible = False
        self._media: MediaInfo | None = None

    def compose_contents(self) -> ComposeResult:
        with ContentSwitcher(initial="inspect-view", id="dashboard-views"):
            with Vertical(id="inspect-view"):
                yield Static(self.t("Inspect a YouTube link"), classes="screen-title")
                with Vertical(id="url-form"):
                    yield Input(
                        placeholder="https://www.youtube.com/watch?v=...",
                        id="url-input",
                    )
                with Horizontal(id="inspect-actions"):
                    yield Button(self.t("Paste"), id="paste-button")
                    yield Button(self.t("Inspect"), id="inspect-button", variant="primary")
                yield Static(
                    self.t(IDLE_HINT),
                    id="inspect-status",
                    classes="muted",
                    markup=False,
                )
                yield DependencySummary()
                yield Static("", id="update-notice", classes="update-notice", markup=False)
            yield MediaSummaryView(
                self.fetchy_app.settings,
                self.fetchy_app.translator,
            )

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
        self.show_update_status(self.fetchy_app.update_status)

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._refresh_dependencies()
        self.show_update_status(self.fetchy_app.update_status)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._begin_inspection()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "inspect-button":
            self._begin_inspection()
        elif event.button.id == "paste-button":
            self._paste_from_clipboard()
        elif event.button.id == "back-button":
            self.action_show_inspector()
        elif event.button.id == "start-button":
            self._start_download()
        elif event.button.id == "start-playlist-button":
            self._start_playlist_download()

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
            self._set_status(Text(self.t(IDLE_HINT), style="dim"), error=False)
            self._show_summary(media)
        finally:
            self._set_busy(False)

    def _show_summary(self, media: MediaInfo) -> None:
        self._media = media
        self.query_one(MediaSummaryView).show_media(media, self.fetchy_app.settings)
        self.query_one(ContentSwitcher).current = "summary-view"
        self._summary_visible = True
        self.refresh_bindings()
        if self.is_mounted and self.app.screen is self:
            self.query_one("#back-button", Button).focus()

    def _start_download(self) -> None:
        if self._media is None:
            return
        setup = self.query_one(DownloadSetup)
        setup.clear_error()
        try:
            options = setup.build_options()
            self.fetchy_app.start_download(self._media, options)
        except DownloadError as exc:
            setup.show_error(exc)
            return
        self.app.switch_screen("downloads")

    def _start_playlist_download(self) -> None:
        if self._media is None:
            return
        setup = self.query_one(DownloadSetup)
        setup.clear_error()
        entries = self.query_one(PlaylistSelection).selected_entries()
        if not entries:
            setup.show_error(
                DownloadError(
                    self.t("Select at least one playlist item."),
                    suggestion=self.t("Use the playlist list above to choose videos."),
                )
            )
            return
        try:
            options = setup.build_options()
            self.fetchy_app.start_playlist_download(
                self._media,
                options,
                entries=entries,
            )
        except DownloadError as exc:
            setup.show_error(exc)
            return
        self.app.switch_screen("downloads")

    def _paste_from_clipboard(self) -> None:
        self.query_one("#paste-button", Button).disabled = True
        self._set_status(Text(self.t("Reading clipboard..."), style="dim"), error=False)
        self.run_worker(
            self._read_clipboard(),
            group="clipboard",
            exclusive=True,
            exit_on_error=False,
        )

    async def _read_clipboard(self) -> None:
        pasted = False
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
            pasted = True
        finally:
            if self.is_mounted:
                self.query_one("#paste-button", Button).disabled = False

        if pasted and self.is_mounted:
            self._begin_inspection()

    def _set_busy(self, busy: bool) -> None:
        if not self.is_mounted:
            return
        self.query_one("#url-input", Input).disabled = busy
        self.query_one("#inspect-button", Button).disabled = busy
        self.query_one("#paste-button", Button).disabled = busy
        if busy:
            self._set_status(Text(self.t("Inspecting URL..."), style="dim"), error=False)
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

    def show_update_status(
        self,
        status: StartupUpdateStatus,
        *,
        report: DependencyReport | None = None,
    ) -> None:
        if not self.is_mounted:
            return
        if report is not None:
            self.query_one(DependencySummary).show_report(report)
        self.query_one("#update-notice", Static).update(self._format_update_status(status))

    def _format_update_status(self, status: StartupUpdateStatus) -> Text:
        theme = self.app.current_theme
        success = Style(color=theme.success or "green", bold=True)
        warning = Style(color=theme.warning or "yellow", bold=True)
        error = Style(color=theme.error or "red", bold=True)
        dim = Style(dim=True)

        if status.phase == "checking":
            return Text(self.t("Checking for updates..."), style=dim)

        check = status.check
        if status.phase == "updating":
            latest = check.yt_dlp_latest if check is not None else None
            return Text(
                self.t(
                    "Updating yt-dlp {current} → {latest}...",
                    current=status.yt_dlp_previous or self.t("Unknown"),
                    latest=latest or self.t("Unknown"),
                ),
                style=warning,
            )

        lines: list[tuple[str, Style]] = []
        if check is not None:
            if status.yt_dlp_previous is not None and check.yt_dlp_latest is not None:
                if status.yt_dlp_result is not None:
                    if status.yt_dlp_result.returncode == 0:
                        lines.append(
                            (
                                self.t(
                                    "yt-dlp updated: {old} → {new}.",
                                    old=status.yt_dlp_previous,
                                    new=status.yt_dlp_current or check.yt_dlp_latest,
                                ),
                                success,
                            )
                        )
                    else:
                        lines.append(
                            (
                                self.t(
                                    "yt-dlp update failed: {summary}",
                                    summary=status.yt_dlp_result.summary,
                                ),
                                error,
                            )
                        )
                else:
                    lines.append(
                        (
                            self.t(
                                "yt-dlp is up to date ({version}).",
                                version=status.yt_dlp_current or self.t("Unknown"),
                            ),
                            dim,
                        )
                    )
            elif check.yt_dlp_error is not None and status.yt_dlp_current is not None:
                lines.append((self.t("yt-dlp update check failed."), dim))

            if check.fetchy_latest is not None:
                current_fetchy = installed_version()
                if is_newer_version(check.fetchy_latest, current_fetchy):
                    lines.append(
                        (
                            self.t(
                                "Fetchy update available: {current} → {latest} — open About (5).",
                                current=current_fetchy,
                                latest=check.fetchy_latest,
                            ),
                            warning,
                        )
                    )
                else:
                    lines.append(
                        (
                            self.t(
                                "Fetchy is up to date ({version}).",
                                version=current_fetchy,
                            ),
                            dim,
                        )
                    )
            elif check.fetchy_error is not None:
                lines.append((self.t("Fetchy update check failed."), dim))

        if not lines:
            lines.append((self.t("Update check failed."), dim))

        text = Text()
        for index, (line, style) in enumerate(lines):
            if index:
                text.append("\n")
            text.append(line, style=style)
        return text
