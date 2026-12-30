"""Build a portable, uncompressed archive and CycloneDX file inventory."""

import argparse
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = (
    "LICENSE",
    "SECURITY.md",
    "check.sh",
    "add.sh",
    "sums.sh",
    "try.sh",
    "rehearse.py",
    "example/install.sh",
    "example/install-without-check.sh",
    "example/from-list.sh",
    "example/release/tinycat-1.0.0",
    "example/release/tinycat-1.0.0.minisig2",
)


def build(dest):
    version = re.search(
        r"^# ---- paste-quantum (\d+\.\d+\.\d+) ",
        (ROOT / "check.sh").read_text(),
        re.MULTILINE,
    )[1]
    if (ROOT / "CHANGELOG.md").read_text().split("## ", 1)[1].split()[0] != version:
        raise SystemExit("Update the changelog before building.")
    name = f"paste-quantum-{version}"
    dest.mkdir(mode=0o700)
    components = []
    with tarfile.open(
        dest / f"{name}.tar", "x", format=tarfile.USTAR_FORMAT
    ) as archive:
        for path in sorted(FILES):
            data = (ROOT / path).read_bytes()
            info = tarfile.TarInfo(f"{name}/{path}")
            info.size = len(data)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))
            hashes = [{"alg": "SHA-256", "content": hashlib.sha256(data).hexdigest()}]
            components.append({"type": "file", "name": path, "hashes": hashes})
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": "paste-quantum",
                "version": version,
            }
        },
        "components": components,
    }
    (dest / f"{name}.cdx.json").write_text(
        json.dumps(bom, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n"
        for f in sorted(dest.iterdir())
    ]
    (dest / f"{name}.sha256").write_text("".join(lines), encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_folder", type=Path)
    build(parser.parse_args().new_folder)
