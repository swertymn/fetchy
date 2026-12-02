# Fetchy 1.0.3 — Release Notes

> The working tree also adds unreleased FFmpeg tools (conversion, compression, audio
> conversion, trimming, file picker and batches) and workflow polish (queue reordering,
> history search/stats/CSV export, clipboard actions, metadata Settings, reset, help).
> They are not part of the 1.0.3 release artifacts.

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. Version 1.0.3 repairs Python virtual-environment setup on Debian, Ubuntu, and
Linux Mint and includes the Russian playlist translations from 1.0.2.

## Highlights

- **Settings:** in-app editor for language, theme, downloads, filename template,
  quality, audio format, cookies, and tool paths. Changes are saved atomically to TOML.
  Metadata defaults remain TOML-only and prefill the download form.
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
- **Installation:** one self-contained `fetchy-1.0.3.sh` file with an interactive
  install/update/uninstall/status hub. It supports Arch, Debian/Ubuntu/Mint, Fedora,
  openSUSE, and Alpine, checks dependencies, creates an isolated virtual environment,
  installs a launcher, adds `~/.local/bin` to bash/zsh/fish/POSIX shell paths, and
  never removes downloaded media. On Debian-family systems it detects missing
  `ensurepip`/`pip` support, installs the versioned `python3.X-venv` package, and
  repairs an existing virtual environment that has no `pip`.

Existing features also include asynchronous queueing with configurable concurrency,
truthful progress, cancellation/retry, SQLite history, Debug logs with credential
redaction, clipboard paste, and XDG configuration.

## Requirements

- Python 3.12+
- `yt-dlp` **2025.11.12+** for YouTube (or configured in `config.toml`)
- `ffmpeg` for merging, conversion, and metadata/thumbnail embedding
- **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun for YouTube JS challenges
- A terminal of at least 50 x 12 for the normal layout

Dependencies are not bundled. The installer can install system packages with consent
and prints Deno guidance when no JavaScript runtime is found; Fetchy itself never
installs or updates tools silently. Fetchy enables yt-dlp remote EJS components when
the installed yt-dlp supports them.

## Known limitations

- Playlist range selection is not implemented; individual entries can be selected.
- There is no pause/resume.
- Subtitle language codes are entered per download and default to `en`; there is no
  subtitle-language setting, and automatic subtitles are deferred.
- Embed-metadata and embed-thumbnail defaults are edited in `[metadata]` in
  `config.toml`, not on the Settings screen.
- Video and audio codec selection is not exposed; Fetchy selects streams and shows
  resolutions, FPS, container, and audio language.
- YouTube may require an updated yt-dlp and working JavaScript runtime support. Fetchy
  enables remote EJS scripts automatically when supported but does not bypass YouTube
  checks.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- Python 3.12+ is required. Linux Mint 21 and other older Debian/Ubuntu releases that
  ship Python 3.10 need a newer distribution or a separate Python 3.12+ installation.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- If a previous installer created `~/.local/share/fetchy/venv` without `pip`, run the
  1.0.3 installer again. It detects the broken environment and recreates it.
- Existing TOML configuration remains version 1. New optional sections are
  `[interface]` and `[cookies]`; missing keys use defaults.
- History databases at schema version 1 are migrated automatically to version 2, which
  adds error detail, duration, and uploader fields.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
