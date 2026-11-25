"""Built-in Fetchy themes."""

from __future__ import annotations

from textual.theme import Theme

FETCHY_DARK = Theme(
    name="fetchy",
    primary="#7aa2f7",
    secondary="#5b6b8c",
    accent="#73daca",
    warning="#e0af68",
    error="#f7768e",
    success="#9ece6a",
    foreground="#c8d0e0",
    background="#0f1117",
    surface="#151923",
    panel="#1c2230",
    boost="#2a3245",
    dark=True,
)

FETCHY_LIGHT = Theme(
    name="fetchy-light",
    primary="#2f6fed",
    secondary="#6b7a99",
    accent="#0f8b8d",
    warning="#a35d00",
    error="#b42336",
    success="#287a3c",
    foreground="#1c2430",
    background="#f7f9fc",
    surface="#eef2f8",
    panel="#e2e8f2",
    boost="#d4dded",
    dark=False,
)

NORD = Theme(
    name="nord",
    primary="#88c0d0",
    secondary="#81a1c1",
    accent="#b48ead",
    warning="#ebcb8b",
    error="#bf616a",
    success="#a3be8c",
    foreground="#d8dee9",
    background="#2e3440",
    surface="#3b4252",
    panel="#434c5e",
    boost="#4c566a",
    dark=True,
)

THEMES = {theme.name: theme for theme in (FETCHY_DARK, FETCHY_LIGHT, NORD)}
