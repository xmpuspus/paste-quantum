"""Rehearse real Peek upgrades offline with a matrix of trusted checkouts."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

PEEK_KEY = Path(__file__).with_name("peek-quantum.pub").read_text().splitlines()[1]
FILES = ("peek.sh", "peek-quantum.mcpb")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exercise(paste, peek, release, key=PEEK_KEY):
    manifests = list(release.glob("peek-quantum-*.sha256"))
    if len(manifests) != 1:
        raise ValueError("Expected one versioned release list")
    manifest = manifests[0]
    match = re.fullmatch(r"peek-quantum-(\d+\.\d+\.\d+)\.sha256", manifest.name)
    if not match:
        raise ValueError("Expected one versioned release list")
    version = match[1]
    if version != release.name:
        raise ValueError("The folder must match the intended release number")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        curl = folder / "curl"
        curl.write_text(
            "#!/bin/sh\nset -eu\n"
            'test "$1" = -fsSL && test "$3" = -o || exit 2\n'
            'test "$2" = "https://github.com/xmpuspus/peek-quantum/releases/download/v$VERSION/${2##*/}"\n'
            'cp "$RELEASE/${2##*/}" "$4"\n'
        )
        curl.chmod(0o700)
        env = dict(os.environ, VERSION=version, RELEASE=str(release.resolve()), PATH=f"{folder}:{os.environ['PATH']}")
        target = folder / "upgrade"
        cmd = ["sh", peek / "upgrade.sh", paste, key, version, target]
        subprocess.run(cmd, env=env, check=True, timeout=90, stdout=subprocess.DEVNULL)
        if sorted(p.name for p in target.iterdir()) != sorted(FILES):
            raise ValueError("The upgrade must contain exactly two files")
        for name in FILES:
            if digest(target / name) != digest(release / name):
                raise ValueError(f"Output differs for {name}")
        return {
            "version": version,
            "checker": digest(paste / "check.sh"),
            "helper": digest(paste / "sums.sh"),
            "upgrade": digest(peek / "upgrade.sh"),
            "manifest": digest(manifest),
            "files": {name: digest(target / name) for name in FILES},
            "result": "GOOD",
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paste", type=Path, action="append", required=True)
    parser.add_argument("--peek", type=Path, required=True)
    parser.add_argument("releases", type=Path, nargs="+")
    args = parser.parse_args()
    if len({p.resolve() for p in args.paste}) != len(args.paste):
        parser.error("Use distinct Paste checkouts")
    if len({r.name for r in args.releases}) != len(args.releases):
        parser.error("Use distinct release versions")
    try:
        results = [exercise(p, args.peek, r) for p in args.paste for r in args.releases]
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2))
