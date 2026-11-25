"""Smoke tests for the application scaffold."""

from importlib.metadata import entry_points

from fetchy.app import FetchyApp


async def test_app_starts_and_exits_cleanly() -> None:
    app = FetchyApp()

    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.is_running
        assert app.query_one("#welcome")


def test_console_entry_point_is_registered() -> None:
    scripts = {entry.name: entry.value for entry in entry_points(group="console_scripts")}
    assert scripts.get("fetchy") == "fetchy.app:main"
