"""The About and diagnostics screen."""

from __future__ import annotations

import platform

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Static

from fetchy import installed_version
from fetchy.domain.models import DependencyReport
from fetchy.services.updater import (
    UpdateCheck,
    check_latest_versions,
    is_newer_version,
    update_fetchy,
    update_ytdlp,
)
from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.screens.confirm import ConfirmScreen

_UPDATE_MESSAGE = (
    "Fetchy will update yt-dlp using pipx when pipx manages it, otherwise with "
    "yt-dlp's own update command. This modifies the external tool."
)
_FETCHY_UPDATE_MESSAGE = (
    "Fetchy will download the latest release installer from GitHub and update the "
    "installed application. Restart Fetchy after the update."
)


class AboutScreen(FetchyScreen):
    """Build information, dependency diagnostics, and application paths."""

    NAV_ID = "about"
    _latest_fetchy_version: str | None = None

    def compose_contents(self) -> ComposeResult:
        t = self.t
        app = self.fetchy_app
        result = app.settings_result

        yield Static(t("About Fetchy"), classes="screen-title")

        with Horizontal(classes="info-row"):
            yield Static(t("Version"), classes="info-label")
            yield Static(installed_version(), classes="info-value", id="about-version")

        with Horizontal(classes="info-row"):
            yield Static(t("Python"), classes="info-label")
            yield Static(platform.python_version(), classes="info-value")

        with Horizontal(classes="info-row"):
            yield Static(t("Created by"), classes="info-label")
            yield Static("swertykk", classes="info-value", id="about-author")

        yield Static(t("Diagnostics"), classes="section-title")
        yield Static(
            t("Checking yt-dlp, ffmpeg, and JavaScript runtime..."),
            classes="muted",
            id="about-dependencies",
        )

        yield Static(t("Fetchy maintenance"), classes="section-title")
        yield Static("", id="fetchy-update-status", classes="muted", markup=False)
        with Horizontal(id="fetchy-update-actions"):
            yield Button(
                t("Update Fetchy"),
                id="update-fetchy-button",
                variant="primary",
                disabled=True,
            )

        yield Static(t("yt-dlp maintenance"), classes="section-title")
        yield Static("", id="update-status", classes="muted", markup=False)
        with Horizontal(id="update-actions"):
            yield Button(t("Check for updates"), id="check-update-button")
            yield Button(
                t("Update yt-dlp"),
                id="update-ytdlp-button",
                variant="warning",
                disabled=True,
            )

        yield Static(t("Locations"), classes="section-title")
        with Horizontal(classes="info-row"):
            yield Static(t("Config"), classes="info-label")
            yield Static(
                str(result.path), classes="info-value", id="about-config-path", markup=False
            )
        with Horizontal(classes="info-row"):
            yield Static(t("Data"), classes="info-label")
            yield Static(str(app.paths.data_dir), classes="info-value", markup=False)
        with Horizontal(classes="info-row"):
            yield Static(t("History DB"), classes="info-label")
            yield Static(str(app.paths.history_db), classes="info-value", markup=False)
        with Horizontal(classes="info-row"):
            yield Static(t("Cache"), classes="info-label")
            yield Static(str(app.paths.cache_dir), classes="info-value", markup=False)
        with Horizontal(classes="info-row"):
            yield Static(t("Log file"), classes="info-label")
            yield Static(str(app.paths.log_file), classes="info-value", markup=False)

        problem = result.error
        if problem is None and result.warnings:
            problem = "\n".join(result.warnings)
        if problem:
            yield Static(
                t("Configuration warning: {problem}", problem=problem),
                classes="warning",
                id="about-config-warning",
                markup=False,
            )

    def on_mount(self) -> None:
        self._refresh_dependencies()

    def on_screen_resume(self, event: events.ScreenResume) -> None:
        super().on_screen_resume(event)
        self._refresh_dependencies()

    def _refresh_dependencies(self) -> None:
        self.run_worker(
            self._load_dependencies(),
            group=f"dependencies-{self.NAV_ID}",
            exit_on_error=False,
        )

    async def _load_dependencies(self) -> None:
        report = await self.fetchy_app.ensure_dependency_report()
        self.query_one("#about-dependencies", Static).update(self._format_dependencies(report))
        latest = self.fetchy_app.latest_versions
        if latest is not None:
            self.apply_update_check(latest, report)
        else:
            self._update_version_status(report)
            self._update_fetchy_version_status()

    def apply_update_check(self, check: UpdateCheck, report: DependencyReport) -> None:
        if not self.is_mounted:
            return
        if check.yt_dlp_error is not None:
            self.query_one("#update-status", Static).update(
                self.t("Could not check for updates: {error}", error=check.yt_dlp_error)
            )
            self.query_one("#update-ytdlp-button", Button).disabled = True
        else:
            self._update_version_status(report, check.yt_dlp_latest)
        self._update_fetchy_version_status(check.fetchy_latest, error=check.fetchy_error)

    def _update_fetchy_version_status(
        self,
        latest: str | None = None,
        *,
        error: str | None = None,
    ) -> None:
        status = self.query_one("#fetchy-update-status", Static)
        update_button = self.query_one("#update-fetchy-button", Button)
        current = installed_version()
        self._latest_fetchy_version = latest
        if self.fetchy_app.fetchy_update_state == "running":
            update_button.disabled = True
            return
        if self.fetchy_app.fetchy_update_state == "done":
            version = self.fetchy_app.fetchy_updated_version
            if version:
                status.update(
                    self.t(
                        "Fetchy {version} was installed. Restart Fetchy to use it.",
                        version=version,
                    )
                )
            else:
                status.update(self.t("Fetchy was updated. Restart Fetchy to use the new version."))
            update_button.disabled = True
            return
        if error is not None:
            status.update(self.t("Could not check for Fetchy updates: {error}", error=error))
            update_button.disabled = True
            return
        if latest is None:
            status.update(self.t("Current version: {version}", version=current))
            update_button.disabled = True
            return
        if is_newer_version(latest, current):
            status.update(
                self.t(
                    "Update available: {current} → {latest}",
                    current=current,
                    latest=latest,
                )
            )
            update_button.disabled = False
        else:
            status.update(self.t("Fetchy is up to date ({version}).", version=current))
            update_button.disabled = True

    def _update_version_status(self, report: DependencyReport, latest: str | None = None) -> None:
        status = self.query_one("#update-status", Static)
        update_button = self.query_one("#update-ytdlp-button", Button)
        yt_dlp = report.yt_dlp
        if not yt_dlp.available:
            status.update(self.t("yt-dlp is not available; updates cannot be checked."))
            update_button.disabled = True
            return
        current = yt_dlp.version or self.t("Unknown")
        if latest is None:
            status.update(self.t("Current version: {version}", version=current))
            update_button.disabled = True
            return
        if is_newer_version(latest, current):
            status.update(
                self.t(
                    "Update available: {current} → {latest}",
                    current=current,
                    latest=latest,
                )
            )
            update_button.disabled = False
        else:
            status.update(self.t("yt-dlp is up to date ({version}).", version=current))
            update_button.disabled = True

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "check-update-button":
            self.run_worker(
                self._check_updates(),
                group="ytdlp-update-check",
                exclusive=True,
                exit_on_error=False,
            )
        elif event.button.id == "update-ytdlp-button":
            self.app.push_screen(
                ConfirmScreen(
                    self.t("Update yt-dlp?"),
                    self.t(_UPDATE_MESSAGE),
                    confirm_label=self.t("Update yt-dlp"),
                    translator=self.fetchy_app.translator,
                ),
                self._on_update_confirmed,
            )
        elif event.button.id == "update-fetchy-button":
            self.app.push_screen(
                ConfirmScreen(
                    self.t("Update Fetchy?"),
                    self.t(_FETCHY_UPDATE_MESSAGE),
                    confirm_label=self.t("Update Fetchy"),
                    translator=self.fetchy_app.translator,
                ),
                self._on_fetchy_update_confirmed,
            )

    async def _check_updates(self) -> None:
        report = await self.fetchy_app.ensure_dependency_report()
        self.query_one("#update-status", Static).update(self.t("Checking for updates..."))
        self.query_one("#fetchy-update-status", Static).update(self.t("Checking for updates..."))
        check = await check_latest_versions(yt_dlp_available=report.yt_dlp.available)
        self.fetchy_app.latest_versions = check
        if check.fetchy_error:
            self.fetchy_app.debug_log.fetchy.warning(
                "Fetchy update check failed: %s", check.fetchy_error
            )
        if check.yt_dlp_error:
            self.fetchy_app.debug_log.yt_dlp.warning(
                "yt-dlp update check failed: %s", check.yt_dlp_error
            )
        if not self.is_mounted:
            return
        self.apply_update_check(check, report)

    def _on_fetchy_update_confirmed(self, confirmed: bool | None) -> None:
        if confirmed:
            self.run_worker(
                self._apply_fetchy_update(),
                group="fetchy-update",
                exclusive=True,
                exit_on_error=False,
            )

    def _on_update_confirmed(self, confirmed: bool | None) -> None:
        if confirmed:
            self.run_worker(
                self._apply_update(),
                group="ytdlp-update",
                exclusive=True,
                exit_on_error=False,
            )

    async def _apply_fetchy_update(self) -> None:
        status = self.query_one("#fetchy-update-status", Static)
        update_button = self.query_one("#update-fetchy-button", Button)
        version = self._latest_fetchy_version
        self.fetchy_app.fetchy_update_state = "running"
        status.update(self.t("Updating Fetchy..."))
        update_button.disabled = True
        result = await update_fetchy(version=version)
        self.fetchy_app.debug_log.fetchy.info(
            "Fetchy update result: %s | %s", result.summary, result.detail[-1000:]
        )
        if result.returncode == 0:
            self.fetchy_app.fetchy_update_state = "done"
            self.fetchy_app.fetchy_updated_version = version
        else:
            self.fetchy_app.fetchy_update_state = None
        if not self.is_mounted:
            return
        if result.returncode == 0:
            if version:
                status.update(
                    self.t(
                        "Fetchy {version} was installed. Restart Fetchy to use it.",
                        version=version,
                    )
                )
            else:
                status.update(self.t("Fetchy was updated. Restart Fetchy to use the new version."))
            self._latest_fetchy_version = None
            update_button.disabled = True
        else:
            status.update(self.t("Fetchy could not be updated: {summary}", summary=result.summary))
            update_button.disabled = version is None

    async def _apply_update(self) -> None:
        report = await self.fetchy_app.ensure_dependency_report()
        executable = report.yt_dlp.path
        if executable is None:
            self.query_one("#update-status", Static).update(
                self.t("yt-dlp is not available; updates cannot be checked.")
            )
            return
        status = self.query_one("#update-status", Static)
        status.update(self.t("Updating yt-dlp..."))
        result = await update_ytdlp(str(executable))
        self.fetchy_app.debug_log.yt_dlp.info(
            "yt-dlp update result: %s | %s", result.summary, result.detail[-1000:]
        )
        refreshed = await self.fetchy_app.refresh_dependency_report()
        self.query_one("#about-dependencies", Static).update(self._format_dependencies(refreshed))
        status.update(
            self.t(
                "{summary} Current version: {version}",
                summary=result.summary,
                version=refreshed.yt_dlp.version or self.t("Unknown"),
            )
        )
        self.query_one("#update-ytdlp-button", Button).disabled = True

    def _format_dependencies(self, report: DependencyReport) -> Text:
        theme = self.app.current_theme
        available = Style(color=theme.success or "green", bold=True)
        missing = Style(color=theme.error or "red", bold=True)

        text = Text()
        for index, status in enumerate(report.statuses):
            if index:
                text.append("\n")
            text.append(status.name, style="bold")
            text.append("  ")
            if status.available:
                text.append(self.t("available"), style=available)
                if status.version:
                    text.append(f" ({status.version})", style="dim")
                if status.path:
                    text.append(f"\n  {status.path}", style="dim")
            else:
                text.append(self.t("not found"), style=missing)
                if status.detail:
                    text.append(f"\n  {status.detail}", style="dim")
        return text
