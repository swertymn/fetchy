"""The Dashboard screen: the starting point for a download."""

from __future__ import annotations

from textual import events
from textual.app import ComposeResult

from fetchy.ui.screens.base import FetchyScreen
from fetchy.ui.widgets.dependency_summary import DependencySummary
from fetchy.ui.widgets.empty_state import EmptyState


class DashboardScreen(FetchyScreen):
    """Entry screen. URL inspection and download setup arrive in later milestones."""

    NAV_ID = "dashboard"

    def compose_contents(self) -> ComposeResult:
        yield DependencySummary()
        yield EmptyState(
            "Start a download",
            "Paste a YouTube link to inspect the video or audio before downloading.",
            "Download setup is not available in this build yet.",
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
        self.query_one(DependencySummary).show_report(report)
