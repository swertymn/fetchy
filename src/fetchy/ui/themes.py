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

DRACULA = Theme(
    name="dracula",
    primary="#bd93f9",
    secondary="#6272a4",
    accent="#8be9fd",
    warning="#f1fa8c",
    error="#ff5555",
    success="#50fa7b",
    foreground="#f8f8f2",
    background="#282a36",
    surface="#343746",
    panel="#44475a",
    boost="#4b4f66",
    dark=True,
)

GRUVBOX = Theme(
    name="gruvbox",
    primary="#83a598",
    secondary="#928374",
    accent="#fabd2f",
    warning="#fabd2f",
    error="#fb4934",
    success="#b8bb26",
    foreground="#ebdbb2",
    background="#282828",
    surface="#32302f",
    panel="#3c3836",
    boost="#504945",
    dark=True,
)

SOLARIZED_DARK = Theme(
    name="solarized-dark",
    primary="#268bd2",
    secondary="#586e75",
    accent="#2aa198",
    warning="#b58900",
    error="#dc322f",
    success="#859900",
    foreground="#93a1a1",
    background="#002b36",
    surface="#073642",
    panel="#0b4450",
    boost="#0e4a57",
    dark=True,
)

SOLARIZED_LIGHT = Theme(
    name="solarized-light",
    primary="#268bd2",
    secondary="#93a1a1",
    accent="#2aa198",
    warning="#b58900",
    error="#dc322f",
    success="#859900",
    foreground="#586e75",
    background="#fdf6e3",
    surface="#eee8d5",
    panel="#e4ddc8",
    boost="#ded8c5",
    dark=False,
)

CATPPUCCIN_MOCHA = Theme(
    name="catppuccin-mocha",
    primary="#cba6f7",
    secondary="#89b4fa",
    accent="#94e2d5",
    warning="#f9e2af",
    error="#f38ba8",
    success="#a6e3a1",
    foreground="#cdd6f4",
    background="#1e1e2e",
    surface="#313244",
    panel="#45475a",
    boost="#585b70",
    dark=True,
)

TOKYO_NIGHT = Theme(
    name="tokyo-night",
    primary="#7aa2f7",
    secondary="#565f89",
    accent="#7dcfff",
    warning="#e0af68",
    error="#f7768e",
    success="#9ece6a",
    foreground="#c0caf5",
    background="#1a1b26",
    surface="#24283b",
    panel="#292e42",
    boost="#3b4261",
    dark=True,
)

MONOKAI = Theme(
    name="monokai",
    primary="#66d9ef",
    secondary="#75715e",
    accent="#a6e22e",
    warning="#e6db74",
    error="#f92672",
    success="#a6e22e",
    foreground="#f8f8f2",
    background="#272822",
    surface="#1e1f1c",
    panel="#3e3d32",
    boost="#49483e",
    dark=True,
)

THEMES = {
    theme.name: theme
    for theme in (
        FETCHY_DARK,
        FETCHY_LIGHT,
        NORD,
        DRACULA,
        GRUVBOX,
        SOLARIZED_DARK,
        SOLARIZED_LIGHT,
        CATPPUCCIN_MOCHA,
        TOKYO_NIGHT,
        MONOKAI,
    )
}

# Textual reverses button text on focus by default, which looks like a selection.
for _theme in THEMES.values():
    _theme.variables.setdefault("button-focus-text-style", "none")
