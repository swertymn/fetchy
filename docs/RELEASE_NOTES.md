# Fetchy 0.1.0rc1 — Release Notes

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. This build includes the post-MVP milestones M9–M15
on top of the release candidate.

## Highlights

- **Settings:** in-app editor for language, theme, downloads, filename template,
  quality, audio format, metadata, cookies, and tool paths. Changes are saved
  atomically to TOML.
- **Personalization:** English and Russian interfaces with system-locale detection,
  plus ten themes: Fetchy Dark/Light, Nord, Dracula, Gruvbox, Solarized Dark/Light,
  Catppuccin Mocha, Tokyo Night, and Monokai.
- **Filename builder:** a list of available fields above an editable template input;
  click a field to append it, with a live preview.
- **Formats:** quality choices built from the real formats and resolutions reported by
  yt-dlp, such as `1080p60`, `720p`, or `480p`, plus audio-language preference.
- **Playlists:** searchable entry list, per-item selection, select all/clear, selected
  count, and download of only chosen entries as separate tasks.
- **Downloads and history:** cards with quality, duration, size, format, uploader, and
  state; a bottom bar with the current download on every other tab; short errors with
  the original error line and full detail in logs.
- **yt-dlp maintenance:** installed version, update check, and explicit manual update
  from About.
- **Installation:** guided Linux installer for Arch, Debian/Ubuntu/Mint, Fedora,
  openSUSE, and Alpine, with dependency checks, consent-based package installation,
  isolated virtual environment, launcher, desktop entry, and uninstaller.

Existing features also include asynchronous queueing with configurable concurrency,
truthful progress, cancellation/retry, SQLite history, Debug logs with credential
redaction, clipboard paste, and XDG configuration.

## Requirements

- Python 3.12+
- `yt-dlp` on `PATH` (or configured in `config.toml`)
- `ffmpeg` for merging, conversion, and metadata/thumbnail embedding
- A terminal of at least 50 x 12 for the normal layout

Dependencies are not bundled. The installer can install them with consent; Fetchy
itself never installs or updates tools silently.

## Known limitations

- Playlist range selection is not implemented; individual entries can be selected.
- There is no pause/resume.
- YouTube may require an updated yt-dlp and working JavaScript runtime support. Fetchy
  does not bypass YouTube checks.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- Existing TOML configuration remains version 1. New optional sections are
  `[interface]` and `[cookies]`; missing keys use defaults.
- History databases at schema version 1 are migrated automatically to version 2, which
  adds error detail, duration, and uploader fields.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
