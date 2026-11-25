"""Dry-run tests for the Linux installer and uninstaller scripts."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT / "scripts" / "install.sh"
UNINSTALL = ROOT / "scripts" / "uninstall.sh"
BASH = shutil.which("bash") or "/bin/bash"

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
        "basename",
        "grep",
        "head",
        "cut",
        "tr",
        "mkdir",
        "chmod",
        "rm",
        "rmdir",
        "ln",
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


@pytest.mark.parametrize(("distro_id", "expected"), _DISTROS.values())
def test_installer_dry_run_uses_distro_package_manager(
    tmp_path: Path, distro_id: str, expected: str
) -> None:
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

    result = subprocess.run(
        [
            BASH,
            str(INSTALL),
            "--dry-run",
            "--yes",
            "--os-release",
            str(_os_release(tmp_path, distro_id)),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert expected in output
    assert "[dry-run]" in output
    assert "Downloaded media files" not in output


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

    result = subprocess.run(
        [
            BASH,
            str(INSTALL),
            "--dry-run",
            "--yes",
            "--os-release",
            str(_os_release(tmp_path, distro_id, like)),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert expected in output


def test_installer_rejects_unsupported_distro(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["PATH"] = str(_fake_tools(tmp_path))

    result = subprocess.run(
        [
            BASH,
            str(INSTALL),
            "--dry-run",
            "--yes",
            "--os-release",
            str(_os_release(tmp_path, "plan9")),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )

    assert result.returncode != 0
    assert "Unsupported distribution" in (result.stdout + result.stderr)


def test_uninstaller_purge_never_touches_media(tmp_path: Path) -> None:
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(tmp_path / "home"),
            "XDG_DATA_HOME": str(tmp_path / "data"),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_CONFIG_HOME": str(tmp_path / "config"),
        }
    )

    result = subprocess.run(
        [BASH, str(UNINSTALL), "--dry-run", "--purge"],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert str(tmp_path / "config" / "fetchy") in output
    assert str(tmp_path / "data" / "fetchy") in output
    assert "Downloaded media files were not touched." in output
