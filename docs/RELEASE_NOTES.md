# Fetchy 1.1.2 — Release Notes

Fetchy is a keyboard-first terminal UI for YouTube downloads through the installed
`yt-dlp` and `ffmpeg` executables. Version 1.1.2 fixes tool installation and updates so
a fresh system works out of the box: `yt-dlp` is installed and updated through **pipx**,
and **Deno** is installed automatically when no JavaScript runtime is present.

## Highlights

- **pipx-based yt-dlp:** the release installer installs `yt-dlp` into its own pipx
  environment and detects existing pipx installations. It no longer installs a distro
  `yt-dlp` package that cannot update itself.
- **Working yt-dlp update:** on the About screen, **Update yt-dlp** runs
  `pipx upgrade yt-dlp` when the resolved executable is managed by pipx, and falls
  back to `yt-dlp --update` for other installations.
- **Automatic Deno installation:** when no supported JavaScript runtime is found, the
  installer tries the distribution package and, if needed, downloads the official Deno
  binary for x86_64 or aarch64 Linux into `~/.local/bin/deno`. No manual Deno setup is
  required for a normal install.
- **Better PATH handling:** the installer prepends `~/.local/bin` for its own checks
  and continues to add it to POSIX shells, bash, zsh, and fish, so pipx's `yt-dlp` and
  the Deno fallback are available after installation.

Also included from 1.1.1:

- Source-driven audio-language and subtitle menus, including automatic captions.
- Fixed audio-language track selection for video and audio downloads.
- Bounded network retries with an actionable connection error when YouTube's video
  CDN is unreachable.
- Per-download subtitle choices in history options JSON v6, with older snapshots
  decoded safely.

Existing features include local FFmpeg tools, download trimming, playlists, queue
management, history search/CSV export, Settings, keyboard help, English/Russian
interfaces, ten themes, and the self-contained Linux installer.

## Requirements

- Python 3.12+
- `yt-dlp` **2025.11.12+** for YouTube (installed via pipx by the installer)
- `ffmpeg` for merging, local conversion, compression, audio extraction, trimming, and
  metadata/thumbnail embedding
- `ffprobe` (usually installed with ffmpeg) is optional; it enables percentage and
  duration display for local FFmpeg jobs
- **Deno 2.3+** (recommended), Node 22+, QuickJS, or Bun for YouTube JS challenges;
  the installer installs Deno automatically when no runtime is present
- A terminal of at least 50 x 12 for the normal layout

Dependencies are not bundled. The installer can install missing system packages, pipx,
yt-dlp, and Deno after consent; Fetchy itself never updates tools silently.

## Known limitations

- Playlist range selection is not implemented; individual entries can be selected.
  Playlist subtitle selection uses the Settings default because per-item tracks are not
  inspected.
- There is no pause/resume.
- Video and audio codec selection is not exposed; Fetchy selects streams and shows
  resolutions, FPS, container, and audio language.
- The preferred audio language is not saved in Settings; it is chosen per download
  from the detected language menu.
- The FFmpeg tab is not a video editor: it has no filters, subtitle editing, or codec
  workbench. It runs one local job at a time and keeps job history in memory for the
  session.
- Trimming in copy mode cuts near keyframes; re-encoding gives a more precise cut.
- YouTube may require an updated yt-dlp and working JavaScript runtime support. Fetchy
  enables remote EJS scripts automatically when supported but does not bypass YouTube
  checks. Some networks block YouTube's video CDN; Fetchy reports that error instead
  of hanging.
- The installer's clean-system behavior has dry-run coverage in the test suite, but
  should still be verified manually on real distribution hosts.
- Python 3.12+ is required. Linux Mint 21 and other older Debian/Ubuntu releases that
  ship Python 3.10 need a newer distribution or a separate Python 3.12+ installation.
- The application is focused on YouTube. Other yt-dlp sources are not officially
  supported.

## Upgrade notes

- Update with `./fetchy-1.1.2.sh update` (or install normally). Existing settings,
  history, and downloaded media are preserved.
- Existing pipx-managed `yt-dlp` installations are kept. Systems with a distro
  `yt-dlp` and no pipx installation get a pipx-managed `yt-dlp` after the next install
  or update.
- If you installed yt-dlp with pipx, **Update yt-dlp** on About now uses
  `pipx upgrade yt-dlp`.
- Existing TOML configuration remains version 1. History databases at schema version 1
  are migrated automatically to version 2. Option snapshots at versions 1–5 decode
  with automatic subtitles disabled and no trim section when absent; new snapshots use
  JSON version 6.
- If a previous installer created `~/.local/share/fetchy/venv` without `pip`, run the
  1.1.2 installer again. It detects the broken environment and recreates it.
- Language defaults to `auto`; set `interface.language` to `en` or `ru` to override.
