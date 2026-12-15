"""Dry-run tests for the single-file Fetchy installer hub."""

from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from fetchy import __version__

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "fetchy.sh"
RELEASE = ROOT / "release" / f"fetchy-{__version__}.sh"
SH = shutil.which("sh") or "/bin/sh"

_DISTROS = {
    "arch": ("arch", "sudo pacman -S --needed --noconfirm"),
    "debian": ("debian", "sudo apt-get install -y"),
    "fedora": ("fedora", "sudo dnf install -y"),
    "opensuse": ("opensuse", "sudo zypper --non-interactive install"),
    "alpine": ("alpine", "sudo apk add"),
}


def _fake_tools(tmp_path: Path) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for utility in (
        "dirname",
        "grep",
        "head",
        "cut",
        "tr",
        "mkdir",
        "chmod",
        "rm",
        "rmdir",
        "ln",
        "awk",
        "tail",
        "base64",
        "mktemp",
        "sha256sum",
        "cat",
    ):
        source = shutil.which(utility)
        assert source is not None
        (bin_dir / utility).symlink_to(source)
    python = bin_dir / "python3"
    python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    python.chmod(0o755)
    return bin_dir


def _os_release(tmp_path: Path, distro_id: str, like: str | None = None) -> Path:
    path = tmp_path / f"{distro_id}.os-release"
    lines = f'ID="{distro_id}"\n'
    if like is not None:
        lines += f'ID_LIKE="{like}"\n'
    path.write_text(lines, encoding="utf-8")
    return path


def _environment(tmp_path: Path) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(tmp_path / "home"),
            "XDG_DATA_HOME": str(tmp_path / "data"),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_CONFIG_HOME": str(tmp_path / "config"),
            "PATH": str(_fake_tools(tmp_path)),
        }
    )
    (tmp_path / "home").mkdir(exist_ok=True)
    return env


def _run(env: dict[str, str], *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [SH, str(SCRIPT), *arguments],
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
        check=False,
    )


@pytest.mark.parametrize(("distro_id", "expected"), _DISTROS.values())
def test_installer_dry_run_uses_distro_package_manager(
    tmp_path: Path, distro_id: str, expected: str
) -> None:
    result = _run(
        _environment(tmp_path),
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, distro_id)),
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert expected in output
    assert "[dry-run]" in output
    assert "create or repair the Python virtual environment" in output
    assert "fetchy.desktop" in output


@pytest.mark.parametrize(
    ("distro_id", "like", "expected"),
    [
        ("arch", None, "sudo pacman -S --needed --noconfirm"),
        ("ubuntu", "debian", "sudo apt-get install -y"),
        ("opensuse-tumbleweed", "opensuse suse", "sudo zypper --non-interactive install"),
    ],
)
def test_installer_handles_real_os_release_variants(
    tmp_path: Path, distro_id: str, like: str | None, expected: str
) -> None:
    result = _run(
        _environment(tmp_path),
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, distro_id, like)),
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert expected in output


def test_installer_dry_run_uses_pipx_for_ytdlp_and_installs_deno(tmp_path: Path) -> None:
    result = _run(
        _environment(tmp_path),
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, "ubuntu", "debian")),
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "apt-get install -y python3 python3-pip pipx ffmpeg" in output
    assert "install or upgrade yt-dlp with pipx" in output
    assert "install Deno automatically" in output


def test_installer_dry_run_skips_tools_already_present(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    bin_dir = Path(env["PATH"])
    pipx = bin_dir / "pipx"
    pipx.write_text(
        '#!/bin/sh\nif [ "$1" = "list" ]; then printf "yt-dlp 2026.12.12\\n"; fi\n',
        encoding="utf-8",
    )
    pipx.chmod(0o755)
    for name in ("yt-dlp", "ffmpeg", "deno"):
        executable = bin_dir / name
        executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        executable.chmod(0o755)

    result = _run(
        env,
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, "ubuntu", "debian")),
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Missing dependencies:" not in output
    assert "install or upgrade yt-dlp with pipx" not in output
    assert "install Deno automatically" not in output


def test_installer_rejects_unsupported_distro(tmp_path: Path) -> None:
    result = _run(
        _environment(tmp_path),
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, "plan9")),
    )

    assert result.returncode != 0
    assert "Unsupported distribution" in (result.stdout + result.stderr)


def test_installer_installs_venv_support_when_pip_cannot_be_bootstrapped(
    tmp_path: Path,
) -> None:
    env = _environment(tmp_path)
    python = Path(env["PATH"]) / "python3"
    python.write_text(
        '#!/bin/sh\ncase "$*" in\n    *ensurepip*) exit 1 ;;\n    *) exit 0 ;;\nesac\n',
        encoding="utf-8",
    )

    result = _run(
        env,
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, "linuxmint", "ubuntu debian")),
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "python3-venv" in output
    assert "apt-get install -y python3-venv" in output


def test_installer_adds_path_entries_for_available_shells(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    home = Path(env["HOME"])
    (home / ".bashrc").write_text("# existing bashrc\n", encoding="utf-8")
    (home / ".zshrc").write_text("# existing zshrc\n", encoding="utf-8")

    result = _run(
        env,
        "install",
        "--dry-run",
        "--yes",
        "--source",
        str(ROOT),
        "--os-release",
        str(_os_release(tmp_path, "arch")),
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert f"add {home / '.local' / 'bin'} to PATH in {home / '.profile'}" in output
    assert f"add {home / '.local' / 'bin'} to PATH in {home / '.bashrc'}" in output
    assert f"add {home / '.local' / 'bin'} to PATH in {home / '.zshrc'}" in output


def test_uninstaller_purge_never_touches_media(tmp_path: Path) -> None:
    env = _environment(tmp_path)
    result = _run(env, "uninstall", "--dry-run", "--purge")

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert str(tmp_path / "config" / "fetchy") in output
    assert str(tmp_path / "data" / "fetchy") in output
    assert str(tmp_path / "cache" / "fetchy") in output
    assert "Downloaded media files were not touched." in output


def test_installer_help_lists_all_commands(tmp_path: Path) -> None:
    result = _run(_environment(tmp_path), "--help")

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "install|update|uninstall|status" in output
    assert "interactive menu" in output


def test_release_installer_embeds_the_current_wheel() -> None:
    assert RELEASE.is_file()
    text = RELEASE.read_text(encoding="utf-8")
    assert f'FETCHY_EMBEDDED_VERSION="{__version__}"' in text
    checksum = re.search(r'FETCHY_PAYLOAD_SHA256="([0-9a-f]{64})"', text)
    assert checksum is not None
    payload = text.split("\n__FETCHY_PAYLOAD_BELOW__\n", 1)[1].strip()
    wheel = base64.b64decode(payload)
    assert hashlib.sha256(wheel).hexdigest() == checksum.group(1)
    with zipfile.ZipFile(io.BytesIO(wheel)) as archive:
        metadata_name = next(
            name for name in archive.namelist() if name.endswith(".dist-info/METADATA")
        )
        metadata = archive.read(metadata_name).decode("utf-8")
    assert f"Version: {__version__}" in metadata
    assert RELEASE.stat().st_mode & 0o111
