"""Offline checks of the actual archive and first-run instructions."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Distribution(unittest.TestCase):
    def test_two_builds_and_clean_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp)
            for n in ("one", "two"):
                dest = build / n
                subprocess.run([sys.executable, ROOT / "release.py", dest], cwd=build, check=True)
            for original in (build / "one").iterdir():
                self.assertEqual(original.read_bytes(), (build / "two" / original.name).read_bytes())
            (archive,) = (build / "one").glob("*.tar")
            package = archive.stem
            names = [f"{package}.{suffix}" for suffix in ("cdx.json", "tar")]
            for folder in (build / "one", build / "two"):
                self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted([*names, f"{package}.sha256"]))
                lines = "".join(f"{hashlib.sha256((folder / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
                self.assertEqual((folder / f"{package}.sha256").read_bytes(), lines.encode())
            self.assertIn(package, (ROOT / "README.md").read_text())
            bom = json.loads((build / "one" / f"{package}.cdx.json").read_text())
            with tarfile.open(archive) as tar:
                self.assertEqual(sorted(tar.getnames()), sorted(f"{package}/{c['name']}" for c in bom["components"]))
                for info in tar:
                    name = Path(info.name)
                    self.assertTrue(info.isfile() and name.parts[0] == package and ".." not in name.parts)
                    target = build / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(tar.extractfile(info).read())
            for c in bom["components"]:
                digest = hashlib.sha256((build / package / c["name"]).read_bytes()).hexdigest()
                self.assertEqual(c["hashes"], [{"alg": "SHA-256", "content": digest}])
            done = subprocess.run(["sh", build / package / "try.sh"], cwd=build, capture_output=True, text=True, check=True)
            self.assertIn("GOOD:", done.stdout)
            self.assertIn("BAD:", done.stdout)
            self.assertEqual(
                subprocess.run(
                    ["sh", build / package / "add.sh", "--same", build / package / "example/install.sh"], check=False
                ).returncode,
                0,
            )

    def test_readme_stops_before_opening_a_failed_download(self):
        readme = (ROOT / "README.md").read_text()
        commands = readme.split("## Try Paste", 1)[1].split("```sh\n", 1)[1].split("```", 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for command in ("gh", "tar"):
                stub = root / command
                stub.write_text('#!/bin/sh\necho "$@" >>"$LOG"\n[ "$2" != "$FAIL" ]\n')
                stub.chmod(0o755)
            expected = [["release", "download"], ["release", "verify-asset"], ["attestation", "verify"]]
            for fail, count in (("verify-asset", 2), ("verify", 3), ("download", 1), ("temp", 0)):
                log = root / fail
                log.touch()
                env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", LOG=str(log), FAIL=fail, TMPDIR=tmp)
                if not count:
                    stub = root / "mktemp"
                    stub.write_text("#!/bin/sh\nexit 1\n")
                    stub.chmod(0o755)
                done = subprocess.run(["sh", "-c", commands], env=env, cwd=tmp, check=False)
                self.assertNotEqual(done.returncode, 0)
                self.assertEqual([c.split()[:2] for c in log.read_text().splitlines()], expected[:count])

    def test_release_number(self):
        from .compat import exercise

        with tempfile.TemporaryDirectory() as tmp:
            release = Path(tmp) / "0.5.2"
            release.mkdir()
            (release / "peek-quantum-0.5.1.sha256").touch()
            with self.assertRaisesRegex(ValueError, "intended release"):
                exercise(ROOT, ROOT, release)
