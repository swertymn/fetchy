# Fetchy — Release Process

This checklist produces a tested, self-contained Linux installer and a matching Git
tag. It assumes a source checkout with `uv` available and a working network connection
for Python dependencies.

## 1. Version sources

The version exists in two hand-edited places:

| File | What to change |
|---|---|
| `src/fetchy/__init__.py` | `__version__ = "x.y.z"` |
| `scripts/fetchy.sh` | `FETCHY_VERSION="x.y.z"` |

`pyproject.toml` reads the package version dynamically from
`src/fetchy/__init__.py`. `scripts/build_installer.py` injects the same version and the
wheel checksum into the generated release script.

Keep both values identical. `tests/unit/test_app_smoke.py` and the installer tests
compare the installed package and release artifact versions.

## 2. Prepare the release

1. Update [`docs/CHANGELOG.md`](CHANGELOG.md) with the version, date, and user-visible
   changes.
2. Update [`docs/RELEASE_NOTES.md`](RELEASE_NOTES.md) for the current release.
3. Update [`docs/INDEX.md`](INDEX.md) snapshot if the version, test count, or artifacts
   changed.
4. Update `ROADMAP.md` / `docs/UPDATE.md` if a milestone or limitation changed.
5. Update `README.md` if installation, requirements, behavior, or troubleshooting
   changed.
6. Bump the two version locations above.
7. Run `uv sync --reinstall-package fetchy` so local metadata reports the new version.

## 3. Build the installer

```bash
uv sync --reinstall-package fetchy
uv run python scripts/build_installer.py
```

Expected output:

```text
Building wheel...
Successfully built dist/fetchy-<version>-py3-none-any.whl
/home/<user>/projects/fetchy/release/fetchy-<version>.sh
```

The builder:

- builds the wheel;
- computes its SHA-256;
- substitutes the embedded version and checksum;
- appends the base64 wheel after `__FETCHY_PAYLOAD_BELOW__`;
- chmods the result executable.

Compute the installer checksum:

```bash
sha256sum release/fetchy-<version>.sh
```

Put that digest into `release/README.txt`.

## 4. Build the Linux archive

Remove the previous version's artifacts first:

```bash
git rm release/fetchy-<old-version>.sh release/fetchy-<old-version>-linux.zip
rm -f release/fetchy-<version>-linux.zip
zip -j release/fetchy-<version>-linux.zip \
    release/fetchy-<version>.sh release/README.txt
unzip -Z -l release/fetchy-<version>-linux.zip
sha256sum release/fetchy-<version>-linux.zip
```

The archive must contain exactly:

```text
fetchy-<version>.sh
README.txt
```

`release/README.txt` is the Russian quick-start. Keep its version references, commands,
and installer SHA-256 in sync.

## 5. Verify before tagging

Run the static and test gates:

```bash
sh -n scripts/fetchy.sh
sh -n release/fetchy-<version>.sh
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -q
```

Verify the embedded payload independently:

```bash
uv run pytest tests/integration/test_installer_scripts.py -q
```

Run an isolated install:

```bash
rm -rf /tmp/fetchy-release-test
mkdir -p /tmp/fetchy-release-test

HOME=/tmp/fetchy-release-test \
XDG_DATA_HOME=/tmp/fetchy-release-test/data \
XDG_CACHE_HOME=/tmp/fetchy-release-test/cache \
XDG_CONFIG_HOME=/tmp/fetchy-release-test/config \
sh release/fetchy-<version>.sh install --yes

HOME=/tmp/fetchy-release-test \
XDG_DATA_HOME=/tmp/fetchy-release-test/data \
XDG_CACHE_HOME=/tmp/fetchy-release-test/cache \
XDG_CONFIG_HOME=/tmp/fetchy-release-test/config \
sh release/fetchy-<version>.sh status
```

Confirm:

- the installed version matches the tag;
- `status` finds the launcher and reports dependency state;
- `update` keeps config/history;
- `uninstall` removes the launcher/desktop entry;
- `uninstall --purge` removes config/data/cache but no media;
- a venv created with `python3 -m venv --without-pip` is repaired on install.

See [`INSTALLER.md`](INSTALLER.md) for the exact repair scenario.

## 6. Commit and tag

Review the diff and ensure no generated caches, databases, media, or secrets are staged:

```bash
git status --short
git diff --stat
git diff
```

Stage the release files, docs, source, and tests together:

```bash
git add README.md ROADMAP.md PROJECT.md docs release scripts src tests
git commit -m "Release Fetchy <version>"
git tag -a v<version> -m "Fetchy <version>: <short summary>"
git log --oneline -3
git tag --list | tail
git status --short
```

Do not rewrite existing tags or force-push. If a release is wrong, publish a new patch
release and document the correction.

### Publish the GitHub release

Push the release commit and tag, then create the GitHub release with the versioned
installer, Linux archive, and a stable `fetchy.sh` alias used by the README quick-install
command:

```bash
git push origin main
git push origin v<version>
gh release create "v<version>" \
    "release/fetchy-<version>.sh" \
    "release/fetchy-<version>-linux.zip" \
    --title "Fetchy <version>" \
    --notes-file docs/RELEASE_NOTES.md
cp "release/fetchy-<version>.sh" /tmp/fetchy.sh
gh release upload "v<version>" /tmp/fetchy.sh#fetchy.sh
```

Verify the release page lists the script, archive, and `fetchy.sh` asset.

## 7. Current artifact checksums (v1.1.3)

```text
release/fetchy-1.1.3.sh
427ae49fca569536d439b27fe399481eec7d75038990ca7d24b1cf2cfbece58e

release/fetchy-1.1.3-linux.zip
3fedb27e9d0b314ab333e37096864f371b5c29c33aec3faa0dafe4ab7de8c591
```

Checksums change whenever the installer is rebuilt. Always recompute them; do not copy
these values into a new release without verification.

## 8. Post-release checklist

- [ ] Tag points at the release commit.
- [ ] `release/fetchy-<version>.sh` is executable and has the right embedded version.
- [ ] `release/README.txt` contains the installer SHA-256.
- [ ] ZIP contains only the installer and README.
- [ ] Full test suite passes on the release commit.
- [ ] Install/update/status/uninstall were smoke-tested with a temporary `HOME`.
- [ ] `docs/CHANGELOG.md` and `docs/RELEASE_NOTES.md` describe the release.
- [ ] `README.md` installation commands use the new filenames.
- [ ] No old release artifacts remain unless intentionally retained.
- [ ] Working tree is clean after the commit.

## 9. Versioning policy

Fetchy uses `MAJOR.MINOR.PATCH`:

- **Patch:** bug fixes, installer fixes, documentation-only releases if they accompany
  a rebuilt artifact.
- **Minor:** new user-facing features that preserve settings/history compatibility.
- **Major:** incompatible config, database, or workflow changes.

History and option schemas are versioned independently. A release that changes either
must include migration or rejection behavior and a release-note upgrade section.
