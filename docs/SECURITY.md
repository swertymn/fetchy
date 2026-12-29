# Fetchy — Security and Privacy

**Scope:** security boundaries and privacy behavior implemented at v1.2.0. This is not a
formal audit or a sandbox guarantee. Fetchy is a local desktop TUI that orchestrates
external tools with the user's privileges.

## 1. Trust model

Trusted:

- the Fetchy source and its installed Python dependencies;
- the user's configured `yt-dlp` and `ffmpeg` executables;
- the local configuration and database files, subject to normal filesystem permissions.

Untrusted:

- URLs and metadata returned by YouTube/yt-dlp, including downloaded thumbnails;
- titles, uploader names, thumbnails, error output, and any text rendered in the UI;
- downloaded media;
- remote EJS challenge scripts fetched by yt-dlp;
- the network.

The user explicitly chooses external tools and cookie sources. Fetchy does not
sandbox them.

## 2. Subprocess safety

- Commands are argument lists passed to `asyncio.create_subprocess_exec`.
- No `shell=True`, no `eval`, no shell interpolation, no command strings assembled from
  user input.
- URLs are passed as a single argument after validation.
- Local ffmpeg arguments are built only in `core/ffmpeg_command_builder.py`; input and
  output paths are individual arguments.
- Filename templates are validated as flat filenames; `/`, `\`, NUL, and line breaks are
  rejected, so a template cannot introduce path separators. Local output names use the
  same rule and the source path is rejected as an output.
- Metadata/helper commands have timeouts and bounded output.
- Download and local ffmpeg stderr is retained up to 64 KiB; helper output is capped by
  `process_runner`.
- On POSIX, downloads and ffmpeg jobs start in a new session. Cancellation sends
  `SIGTERM` to the process group, waits up to 3 seconds, then sends `SIGKILL`.
- On application shutdown, active and queued tasks/jobs are cancelled and waited for; no
  detached processes are intentionally left behind.

Fetchy invokes the configured executable path directly. A malicious executable
configured by the user is outside Fetchy's protection.

## 3. URL handling

`validate_url()` enforces:

- non-empty input;
- no whitespace or control characters;
- `http` or `https` scheme only;
- a hostname;
- a valid port;
- no embedded username/password.

This validation proves the shape of the URL, **not** that the destination is safe or
that the site is supported. Fetchy's product scope is YouTube, but any HTTP(S) URL can
be passed to yt-dlp. yt-dlp decides whether it supports the site and may make network
requests to it. Users should only inspect links they trust.

## 4. Filesystem behavior

- The default existing-file policy is `skip`; overwrite requires an explicit setting.
- Filename templates are flat; subdirectories are rejected.
- Local ffmpeg output names are flat; overwriting a source path is rejected, and an
  existing output is refused unless the per-job overwrite checkbox is selected.
- The destination must be an absolute path (or start with `~` when entered in
  configuration) and is created on demand.
- Task deletion, history clearing, and uninstall never delete downloaded or partial
  media. Local ffmpeg jobs are not deleted either; users manage their output files.
- History stores the output path but does not move, rename, or remove files.
- Uninstall removes only the launcher, desktop entry, virtual environment, PATH blocks,
  and—with `--purge`—Fetchy config/data/cache.
- Fetchy does not follow a policy of cleaning partial files; users remove them
  manually.

Filesystem permissions are inherited from the user's umask and existing directories.
Fetchy does not attempt to sandbox paths, prevent symlink races, or protect against a
malicious filesystem owner.

Clipboard writes happen only on an explicit action (`y`/`u` or a button) and use
`wl-copy`, `xclip`, or `xsel` with an argument list. Fetchy does not log the copied
text; the desktop clipboard manager may retain it independently.

History CSV exports contain titles, URLs, output paths, states, and error summaries.
They are written under `$XDG_DATA_HOME/fetchy/` with the user's normal umask. Treat
exported files as sensitive local data.

## 5. Cookies and authentication

Fetchy supports passing cookies to yt-dlp in two mutually exclusive ways:

- a cookies file path;
- a browser name for `--cookies-from-browser`.

Guarantees:

- Fetchy never parses, imports, or stores cookie contents.
- Cookie contents are not written to configuration, history, or logs by Fetchy.- The cookies file path or browser name may appear in configuration, the options
  snapshot, history, and logged command lines.
- The cookies file is validated for existence and absolute path before use.
- Browser cookies are read only when the user selects a browser; Fetchy does not import
  them on startup. The configured cookies source is passed to every yt-dlp command,
  including metadata inspection, downloads, and retries.
- Authentication inside Fetchy (sign-in, accounts, tokens) is not implemented.

A cookies file is sensitive. Store it with appropriate permissions and do not share
logs if you consider cookie paths sensitive.

## 6. Logging and redaction

`DebugLog` stores up to 500 entries in memory and writes a rotating file:

- 1 MB per file, 3 backups;
- mode `0600` where the platform permits;
- ANSI escapes stripped;
- every message passed through `redact_secrets()`.

Redaction removes:

- URL userinfo (`https://user:password@host`);
- common signed-query parameters: `token`, `sig`, `signature`, `expire`, `expires`,
  `auth`, `key`, `password`, `secret`, `hdnts`, `lsig`;
- values of `Authorization`, `Cookie`, `Set-Cookie`, and `Proxy-Authorization` headers.

This is best-effort pattern matching, not a guarantee that every secret format is
removed. Diagnostics may still contain titles, paths, and ordinary URL query values.
Logs remain local; Fetchy does not upload them.

## 7. Network behavior

Fetchy itself contacts:

- GitHub's `repos/yt-dlp/yt-dlp/releases/latest` and
  `repos/swertymn/fetchy/releases/latest` APIs at startup and when the user presses
  **Check for updates**;
- `github.com/swertymn/fetchy/releases/latest/download/fetchy.sh` only when the user
  confirms **Update Fetchy** on the About screen;
- `pipx upgrade yt-dlp` or `yt-dlp --update` when a newer yt-dlp is fetched;
- the thumbnail URL returned by yt-dlp inspection, only when the terminal supports
  Kitty graphics previews and the media reports a thumbnail. The download uses a
  10-second timeout and an 8 MB size cap, sends no cookies, converts non-PNG images
  through ffmpeg when available, and writes temporary input only in a private temporary
  directory removed afterwards.

yt-dlp contacts YouTube and may contact GitHub to fetch remote EJS components when
`--remote-components ejs:github` is enabled. Fetchy enables that flag only when a
supported JS runtime and yt-dlp 2025.11.12+ are detected.

Downloaded EJS scripts run inside the selected JavaScript runtime under yt-dlp's
control. They are outside Fetchy's code and trust boundary. Users who do not want remote
components can remove the JS runtime or install matching EJS scripts locally; Fetchy
does not provide a separate toggle.

Fetchy has no telemetry, analytics, crash reporting, or cloud sync.

## 8. Tool and application updates

- Startup checks Fetchy and yt-dlp releases in the background.
- A newer yt-dlp is fetched automatically using `pipx upgrade yt-dlp` for pipx-managed
  installations or the configured executable's `--update` command otherwise. The
  Dashboard shows the result.
- About can update yt-dlp after confirmation as well.
- Fetchy self-update requires confirmation, downloads the release installer over HTTPS
  into a private temporary directory, limits its size, checks the shell-script header,
  and runs `sh fetchy.sh update --yes`; the installer verifies its embedded wheel by
  SHA-256 before installing.
- Fetchy does not update ffmpeg, system packages, or system JavaScript runtimes
  automatically.
- Update output is logged with redaction but may contain paths and versions.

## 9. Installer privileges

- The application installs under the user's home and does not need root.
- `sudo` is used only for system packages after consent (`--yes` or an interactive
  confirmation).
- Package names are fixed by the script; user input is not interpolated into package
  manager commands.
- The embedded wheel is verified against a SHA-256 digest before installation.
- The uninstaller preserves media and, by default, user configuration/history.

The installer trusts the release file it was distributed as. Verify the published
checksum if the file came from an untrusted channel.

## 10. Data at rest

| Data | Location | Sensitivity |
|---|---|---|
| Configuration | `~/.config/fetchy/config.toml` | Paths, preferences, cookie path/browser name |
| History | `~/.local/share/fetchy/history.sqlite3` | URLs, titles, paths, options snapshot, errors |
| Logs | `~/.cache/fetchy/fetchy.log*` | Commands, versions, process output, redacted errors |
| FFmpeg jobs | Memory only | Input/output paths, progress, errors; not persisted |
| Venv | `~/.local/share/fetchy/venv` | Installed Python packages |
| Media | User-selected destination | User content |

Saved configuration uses an atomic replace from a temporary file created with the
platform's default private temporary-file mode. SQLite and log permissions follow the
umask and platform defaults; the log file is additionally chmodded to `0600` on a
best-effort basis.

## 11. Known limitations

- No sandboxing, seccomp, container, or privilege separation.
- No code signing or update signature verification for Fetchy itself.
- No authentication/account management.
- No protection against a compromised yt-dlp, ffmpeg, JS runtime, EJS script, or
  malicious media.
- URL validation is syntactic, not a reputation or allow-list check.
- Redaction is pattern-based and best-effort.
- Local ffmpeg operations run with the user's privileges and are not sandboxed; a
  compromised ffmpeg build or malicious media is outside Fetchy's protection.
- Container conversion copies codecs as-is; incompatible streams fail instead of being
  silently re-encoded.
- The UI renders untrusted metadata as plain text where paths/titles/links are shown,
  but terminal escape sequences in downloaded files or external tools are outside the
  application's control.
- Clean-system installer behavior still requires manual verification on real hosts.

## 12. Reporting a problem

There is no formal security policy or private reporting address in this repository. If
you find a vulnerability, avoid publishing exploit details before the maintainer can
respond, and include the Fetchy version, affected component, reproduction steps, and
whether external tools are involved.
