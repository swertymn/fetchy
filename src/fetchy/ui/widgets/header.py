"""A minimal application header without Textual's interactive chrome."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

from fetchy import installed_version


class AppHeader(Static):
    """A non-interactive title bar: no icon and no click-to-expand behavior."""

    def __init__(self) -> None:
        super().__init__(
            Text.assemble(("Fetchy", "bold"), "  ", (f"v{installed_version()}", "dim")),
            id="app-header",
        )
