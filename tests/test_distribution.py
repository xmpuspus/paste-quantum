"""Offline checks of the actual archive and first-run instructions."""

import hashlib
import json
import os
import shutil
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
            expected = {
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
            }
            self.assertEqual({c["name"] for c in bom["components"]}, expected)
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
            subprocess.run([sys.executable, ROOT / "release.py", root / "dist"], check=True)
            version = (ROOT / "CHANGELOG.md").read_text().split("## ", 1)[1].split()[0]
            repo = "xmpuspus/paste-quantum"
            archive = f"paste-quantum-{version}.tar"
            sha = "b" * 40
            expected = [
                f"release download v{version} --repo {repo} --pattern {archive}",
                f"release verify-asset v{version} {archive} --repo {repo}",
                f"api repos/{repo}/commits/v{version} --jq .sha",
                (
                    f"attestation verify {archive} --repo {repo} --source-digest {sha} --source-ref refs/heads/main "
                    f"--limit 1000 --signer-workflow {repo}/.github/workflows/test.yml"
                ),
            ]
            stub = root / "gh"
            stub.write_text("""#!/bin/sh
set -eu
echo "$*" >>"$LOG"
[ "$1" != "$FAIL" ] && [ "$2" != "$FAIL" ] || exit 1
case "$1 $2" in
  "release download") cp "$SOURCE/$7" .;;
  "api "*) echo "$SHA";;
esac
""")
            stub.chmod(0o755)
            tar = root / "tar"
            tar.write_text('#!/bin/sh\necho tar >>"$LOG"\nexec "$REAL_TAR" "$@"\n')
            tar.chmod(0o755)
            for fail, count in (("verify-asset", 2), ("verify", 4), ("download", 1), ("api", 3), ("ok", 4), ("temp", 0)):
                log = root / fail
                log.touch()
                env = dict(
                    os.environ,
                    PATH=f"{tmp}:{os.environ['PATH']}",
                    LOG=str(log),
                    FAIL=fail,
                    TMPDIR=tmp,
                    SOURCE=str(root / "dist"),
                    SHA=sha,
                    REAL_TAR=shutil.which("tar"),
                    CDPATH=tmp,
                )
                if not count:
                    stub = root / "mktemp"
                    stub.write_text("#!/bin/sh\nexit 1\n")
                    stub.chmod(0o755)
                done = subprocess.run(
                    ["sh", "-c", f"if {commands}then exit 0; else exit 1; fi"],
                    env=env,
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(done.returncode == 0, fail == "ok", done.stderr)
                self.assertEqual(log.read_text().splitlines(), expected[:count] + (["tar"] if fail == "ok" else []))
                self.assertEqual("GOOD:" in done.stdout, fail == "ok")
                self.assertEqual("BAD:" in done.stdout, fail == "ok")

    def test_release_number(self):
        from .compat import exercise

        with tempfile.TemporaryDirectory() as tmp:
            release = Path(tmp) / "0.5.2"
            release.mkdir()
            with self.assertRaisesRegex(ValueError, "one versioned release list"):
                exercise(ROOT, ROOT, release)
            (release / "peek-quantum-0.5.1.sha256").touch()
            with self.assertRaisesRegex(ValueError, "intended release"):
                exercise(ROOT, ROOT, release)
