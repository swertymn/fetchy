# Fetchy — Configuration

Fetchy reads an optional TOML file on startup. When the file is missing, the built-in
defaults are used and nothing is written. Invalid TOML, invalid values, or a configuration
from a newer Fetchy version fall back to safe defaults; the problem is reported on the
About/Diagnostics screen.

## Location

On Linux, Fetchy follows the XDG Base Directory specification:

| Purpose | Path |
|---|---|
| Configuration | `$XDG_CONFIG_HOME/fetchy/config.toml` (default `~/.config/fetchy/config.toml`) |
| Data | `$XDG_DATA_HOME/fetchy/` (default `~/.local/share/fetchy/`) |
| History database | `$XDG_DATA_HOME/fetchy/history.sqlite3` |
| Cache and logs | `$XDG_CACHE_HOME/fetchy/` (default `~/.cache/fetchy/`) |

Custom executable paths and all user preferences come from the same configuration file.
The Settings screen edits interface, download, metadata, filename, cookie, and tool
settings and saves them atomically; the file can also be edited by hand. Theme changes
apply immediately, while language changes apply after restart.

`metadata.download_subtitles` controls whether the download form preselects a subtitle
track by default. `metadata.subtitle_language` is the preferred subtitle language list;
when inspection reports available subtitle tracks, the form preselects the first
matching track without changing the saved default. Per-download subtitle and audio
language choices are made from menus built from the inspected source.

## Example

```toml
config_version = 1

[general]
download_directory = "~/Downloads/Fetchy"
max_concurrent_downloads = 2
filename_template = "%(title)s [%(id)s].%(ext)s"
existing_file_policy = "skip"

[interface]
language = "auto"
theme = "fetchy"

[video]
quality = "best"
container = "mp4"

[audio]
format = "best"

[metadata]
embed_metadata = true
embed_thumbnail = true
download_subtitles = false
subtitle_language = "en"

[tools]
yt_dlp_path = ""
ffmpeg_path = ""

[cookies]
file = ""
browser = ""
```

## Validation

| Setting | Default | Rules |
|---|---|---|
| `general.download_directory` | `~/Downloads/Fetchy` | Absolute path or a path starting with `~` |
| `general.max_concurrent_downloads` | `2` | Integer from 1 to 8 |
| `general.filename_template` | `%(title)s [%(id)s].%(ext)s` | Non-empty, flat filename (no folders), no line breaks |
| `general.existing_file_policy` | `skip` | `skip`, `overwrite` |
| `interface.language` | `auto` | `auto`, `en`, `ru` |
| `interface.theme` | `fetchy` | `fetchy`, `fetchy-light`, `nord`, `dracula`, `gruvbox`, `solarized-dark`, `solarized-light`, `catppuccin-mocha`, `tokyo-night`, `monokai` |
| `video.quality` | `best` | `best`, `2160p`, `1440p`, `1080p`, `720p`, `480p`, `worst` |
| `video.container` | `mp4` | `mp4`, `mkv`, `auto` |
| `audio.format` | `best` | `best`, `mp3`, `m4a`, `opus`, `flac`, `wav` |
| `metadata.embed_metadata` | `true` | Boolean |
| `metadata.embed_thumbnail` | `true` | Boolean |
| `metadata.download_subtitles` | `false` | Boolean |
| `metadata.subtitle_language` | `en` | Comma-separated language codes; letters, digits, `_ . * , -` |
| `tools.yt_dlp_path` | empty (use `PATH`) | Absolute path, `~` path, or command name |
| `tools.ffmpeg_path` | empty (use `PATH`) | Absolute path, `~` path, or command name |
| `cookies.file` | empty | Absolute path or a path starting with `~`; the file is reported when missing |
| `cookies.browser` | empty | `chrome`, `chromium`, `firefox`, `brave`, `edge`, `opera`, `safari`, `vivaldi`, or empty |

`auto` language follows `LANG`/`LC_ALL` and falls back to English. `skip` is the safe
default for existing files; `overwrite` must be selected explicitly. `cookies.file` and
`cookies.browser` are mutually exclusive; when both are set, the file wins and a warning
is reported. The configured cookies source is applied to every yt-dlp command:
metadata inspection, new downloads, and retries use the current Settings value.
is shown. Cookie contents are passed to yt-dlp but never stored in Fetchy configuration,
history, or logs.

Invalid values are replaced individually with their defaults, and a warning is shown in
the application. Unknown keys are ignored when loading.

### Settings screen coverage

The current Settings screen edits:

- `[interface]` language and theme;
- destination, concurrency, quality, container, audio format, and existing-file policy;
- `[metadata]` embed-metadata, embed-thumbnail, download-subtitles, and
  subtitle-language defaults;
- filename template;
- cookies file/browser;
- yt-dlp and ffmpeg paths.

Subtitle languages are prefilled in the download form from
`metadata.subtitle_language` and matched against the available tracks reported by
inspection. Per-task audio language is chosen from detected audio tracks in Video and
Audio modes. If the inspected source reports no subtitle tracks, the download form
disables the subtitle menu; playlists fall back to the Settings default because flat
playlist inspection does not load per-item tracks.

The FFmpeg tab has no persistent settings of its own. Its output folder starts from
`general.download_directory` and the output name, format, compression level, and
overwrite choice are selected per job.

## Saving behavior

Saving settings is atomic: Fetchy writes a temporary file in the same directory, flushes
it, and replaces the configuration file in one step. Saved files use the current schema
and `config_version = 1`; unknown keys are not preserved. If a future release changes the
schema, the version number will be used to migrate or reject the file safely.

## Filename template

The Settings screen provides a list of available fields above an editable template
input and a live preview. Click a field to append its token. Supported fields map to
yt-dlp template tokens:

| Field | Token |
|---|---|
| Title | `%(title)s` |
| Uploader / channel | `%(uploader)s` |
| Upload date | `%(upload_date)s` |
| Video ID | `%(id)s` |
| Quality / resolution | `%(resolution)s` |
| File extension | `%(ext)s` |

The template must produce a flat filename: path separators and line breaks are rejected.
A literal extension may be used instead of `%(ext)s`, but yt-dlp may still adjust the
final container when merging or converting.
