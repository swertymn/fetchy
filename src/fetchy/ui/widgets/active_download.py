"""Bottom bar that shows the current download on non-Downloads screens."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

from fetchy.domain.enums import TaskState
from fetchy.domain.models import DownloadTask
from fetchy.services.i18n import Translator
from fetchy.ui.formatting import format_eta, format_speed


class ActiveDownloadBar(Static):
    """A compact one-line summary of the first active task."""

    def __init__(self, translator: Translator) -> None:
        super().__init__("", id="active-download", markup=False)
        self._translator = translator
        self.display = False

    def on_mount(self) -> None:
        self.watch(
            self.app,
            "tasks_snapshot",
            self._on_tasks_changed,
            init=False,
        )
        self._render_tasks(getattr(self.app, "tasks_snapshot", ()))

    def _on_tasks_changed(
        self, old: tuple[DownloadTask, ...], new: tuple[DownloadTask, ...]
    ) -> None:
        self._render_tasks(new)

    def _render_tasks(self, tasks: tuple[DownloadTask, ...]) -> None:
        active = next(
            (task for task in tasks if task.state is TaskState.DOWNLOADING),
            None,
        )
        if active is None:
            self.display = False
            return
        t = self._translator.t
        title = active.title or active.url
        line = Text()
        line.append(t("Downloading: {title}", title=title), style="bold")
        progress = active.progress
        if progress is not None:
            percent = progress.percent
            if percent is not None:
                line.append(f"  {percent:5.1f}%", style="default")
            if progress.speed_bytes_per_second is not None:
                line.append(
                    "  " + format_speed(progress.speed_bytes_per_second),
                    style="dim",
                )
            if progress.eta_seconds is not None:
                line.append(
                    "  " + t("ETA {eta}", eta=format_eta(progress.eta_seconds)),
                    style="dim",
                )
        self.update(line)
        self.display = True
