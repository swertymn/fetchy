#!/usr/bin/env python3
"""Build a self-contained Fetchy installer with an embedded wheel."""

from __future__ import annotations

import base64
import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "scripts" / "fetchy.sh"
INIT = ROOT / "src" / "fetchy" / "__init__.py"
DIST = ROOT / "dist"
RELEASE = ROOT / "release"
PAYLOAD_MARKER = "__FETCHY_PAYLOAD_BELOW__"


def current_version() -> str:
    match = re.search(r'__version__ = "([^"]+)"', INIT.read_text(encoding="utf-8"))
    if match is None:
        raise SystemExit("could not find __version__")
    return match.group(1)


def main() -> None:
    version = current_version()
    subprocess.run(["uv", "build", "--wheel"], cwd=ROOT, check=True)
    wheels = sorted(DIST.glob(f"fetchy-{version}-*.whl"), key=lambda path: path.stat().st_mtime)
    if not wheels:
        raise SystemExit(f"no wheel found for {version}")
    wheel = wheels[-1]

    template = TEMPLATE.read_text(encoding="utf-8")
    checksum = hashlib.sha256(wheel.read_bytes()).hexdigest()
    script = template.replace(
        'FETCHY_EMBEDDED_VERSION=""', f'FETCHY_EMBEDDED_VERSION="{version}"'
    ).replace('FETCHY_PAYLOAD_SHA256=""', f'FETCHY_PAYLOAD_SHA256="{checksum}"')
    if checksum not in script:
        raise SystemExit("could not inject the payload checksum")

    encoded = base64.b64encode(wheel.read_bytes()).decode("ascii")
    RELEASE.mkdir(parents=True, exist_ok=True)
    output = RELEASE / f"fetchy-{version}.sh"
    output.write_text(
        script.rstrip() + f"\n\n{PAYLOAD_MARKER}\n" + encoded + "\n",
        encoding="utf-8",
    )
    output.chmod(0o755)
    print(output)


if __name__ == "__main__":
    main()
