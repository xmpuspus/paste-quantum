"""Check the release tools with local files and temporary Minisign keys."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .test_add import REPO
from .test_minisign import MINISIGN


@unittest.skipUnless(MINISIGN or os.environ.get("PQ_NEED_ALL"), "needs minisign 2")
class Release(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.call(MINISIGN, "-G", "-W", "-p", "key.pub", "-s", "key.sec")
        self.key = (self.root / "key.pub").read_text().splitlines()[1]
        (self.root / "app").write_bytes(b"hello")
        self.entry = hashlib.sha256(b"hello").hexdigest() + "  app\n"

    def call(self, *args, code=0):
        env = dict(os.environ, MINISIGN=MINISIGN)
        done = subprocess.run(args, cwd=self.root, env=env, check=False, capture_output=True, text=True, timeout=90)
        self.assertEqual(done.returncode, code, done.stderr + done.stdout)
        return done

    def sign(self, text):
        (self.root / "SHA256SUMS-1").write_text(text)
        self.call(MINISIGN, "-S", "-W", "-s", "key.sec", "-m", "SHA256SUMS-1")

    def test_helper_syntax(self):
        script = self.root / "install.sh"
        original = "#!/bin/sh\necho hi\n"
        script.write_text(original)
        for tool in ("add.sh", "check.sh"):
            shutil.copy(REPO / tool, self.root)
        helper = (REPO / "sums.sh").read_text().replace("\n)\n# ---- end", "\n# ---- end")
        (self.root / "sums.sh").write_text(helper)
        self.call("sh", "add.sh", "--sums", script, self.key, code=2)
        self.assertEqual(script.read_text(), original)

        helper = (REPO / "sums.sh").read_text().replace("\n# ---- end", "\ncat <<MISSING\n# ---- end")
        (self.root / "sums.sh").write_text(helper)
        self.call("sh", "add.sh", "--sums", script, self.key, code=2)
        self.assertEqual(script.read_text(), original)

        helper = (REPO / "sums.sh").read_text().replace("$(mktemp -d)", "$(if)")
        (self.root / "sums.sh").write_text(helper)
        self.assertIn("same release", self.call("sh", "add.sh", "--sums", script, self.key, code=2).stderr)
        self.assertEqual(script.read_text(), original)

    def test_owner_line(self):
        from rehearse import replace_owner

        for line in (b'  PQ_OWNER="abc"  # release', b"\tPQ_OWNER=abc", b"PQ_OWNER='abc'"):
            self.assertEqual(replace_owner(line, "DEF").strip(), b'PQ_OWNER="DEF"')
        for line in (b'PQ_OWNER="abc"#tail', b"PQ_OWNER=abc\n  PQ_OWNER=other", b"PQ_OWNER=abc OTHER=2"):
            with self.assertRaises(SystemExit):
                replace_owner(line, "DEF")

    def test_changed_archive_still_opens(self):
        import gzip

        from rehearse import changed_download

        data = gzip.compress(b"payload")
        other = changed_download(data)
        self.assertNotEqual(data, other)
        self.assertEqual(gzip.decompress(other), b"payload")
        self.assertNotEqual(changed_download(b"plain"), b"plain")
        flagged = data[:3] + b"\x02" + data[4:]
        self.assertEqual(changed_download(flagged), flagged + b"changed")

    def test_rehearsal_errors(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from rehearse import exercise, read_fixture

        with self.assertRaisesRegex(SystemExit, "cannot read"):
            read_fixture(self.root)
        (self.root / "web").mkdir()
        args = SimpleNamespace(
            expected=None, changed=None, file=self.root / "app", output="app", url_var="URL", bin_var="BIN", direct=False
        )
        timeout = patch("rehearse.subprocess.run", side_effect=subprocess.TimeoutExpired("sh", 60))
        with timeout, self.assertRaisesRegex(SystemExit, "FAIL: signed release .* timed out"):
            exercise(args, self.root, "local", [("signed release", {})])

    def test_draft(self):
        check = ["sh", REPO / "sums.sh", self.key, "SHA256SUMS-1"]
        self.sign(self.entry)
        self.call(*check, "SHA256SUMS-1", "app")
        (self.root / "other").write_bytes(b"hello")
        self.sign(self.entry + self.entry.replace("app", "other"))
        self.call(*check, "SHA256SUMS-1", "app", "other")
        (self.root / "other").write_bytes(b"changed")
        self.call(*check, "SHA256SUMS-1", "app", "other", code=1)
        self.sign(self.entry.replace("  app\n", " *app\r\n"))
        self.call(*check, "SHA256SUMS-1", "app")
        self.call(*check, "SHA256SUMS-2", "app", code=1)
        self.sign(self.entry + self.entry.replace("app", "missing"))
        self.assertIn("missing file missing", self.call(*check, "SHA256SUMS-1", "app", "missing", code=1).stderr)
        self.call(*check, "SHA256SUMS-1", code=2)
        for text in (self.entry * 2, self.entry.replace("app", "app2"), self.entry.replace("  ", " ?"), "0" * 64 + "  app\n"):
            self.sign(text)
            self.call(*check, "SHA256SUMS-1", "app", code=1)
        self.sign(self.entry)
        blocked = self.root / "blocked"
        blocked.mkdir()
        (self.root / "alias").symlink_to(blocked / "inner")
        (self.root / "linked").mkdir()
        (self.root / "linked/app").symlink_to(blocked / "app")
        blocked.chmod(0)
        try:
            if not os.access(blocked, os.X_OK):
                for path in ("blocked/app", "linked/app", "alias/app"):
                    self.assertIn("cannot access", self.call(*check, "SHA256SUMS-1", path, code=2).stderr)
        finally:
            blocked.chmod(0o700)
        (self.root / "app").write_bytes(b"changed")
        self.call(*check, "SHA256SUMS-1", "app", code=1)
        (self.root / "SHA256SUMS-1.minisig2").unlink()
        self.call(*check, "SHA256SUMS-1", "app", code=2)

    def test_installer_keeps_helper(self):
        self.sign(self.entry)
        script = self.root / "install.sh"
        script.write_text('pq_sums "$PQ_OWNER" SHA256SUMS-1 SHA256SUMS-1 app || exit 1\n')
        add = ["sh", REPO / "add.sh"]
        self.assertIn("--sums", self.call(*add, "--help").stdout)
        self.assertIn('pq_sums "$PQ_OWNER"', self.call(*add, "--sums", script, self.key).stdout)
        self.call(*add, script)
        self.call(*add, "--same", script)
        self.call("sh", script)
        self.call(*add, "--sums", code=2)
        original = script.read_text()
        for tool in ("add.sh", "check.sh"):
            shutil.copy(REPO / tool, self.root)
        (self.root / "sums.sh").write_text("# ---- signed list ----\n# ---- end signed list ----\n")
        self.call("sh", "add.sh", script, code=2)
        self.assertEqual(script.read_text(), original)
        script.write_text(original.replace("app || exit 1", "app"))
        self.assertIn("Does your script stop", self.call(*add, script).stderr)
        damaged = original.replace("# ---- signed list ----", "").replace("# ---- end signed list ----", "")
        script.write_text(damaged)
        self.call(*add, script, code=2)
        self.assertEqual(script.read_text(), damaged)
        for part in ("# ---- signed list ----", "# ---- end signed list ----"):
            damaged = original.replace(part, "# missing")
            script.write_text(damaged)
            self.call(*add, script, code=2)
            self.assertEqual(script.read_text(), damaged)
        script.write_text(original.replace("pq_sums()", "edited()"))
        self.call(*add, "--same", script, code=1)

    def test_archive_and_signed_list(self):
        self.call("tar", "-czf", "app.tar.gz", "app")
        script = self.root / "install.sh"
        script.write_text((REPO / "example/from-list.sh").read_text())
        self.call("sh", REPO / "add.sh", "--sums", script, self.key)
        command = [
            sys.executable,
            REPO / "rehearse.py",
            script,
            "app.tar.gz",
            "APP_URL",
            "APP_BIN",
            "app",
            "--list",
            "SHA256SUMS-1",
            "--expected",
            "app",
        ]
        self.call(*command)
        other = self.root / "other"
        other.mkdir()
        (other / "app").write_bytes(b"another build")
        self.call("tar", "-czf", "other.tar.gz", "-C", other, "app")
        self.assertEqual(self.call("tar", "-xOzf", "other.tar.gz", "app").stdout, "another build")
        self.assertIn("--changed-expected", self.call(*command, "--changed", "other.tar.gz", code=2).stderr)
        self.assertEqual(self.call(*command, "--changed", "other.tar.gz", "--changed-expected", "other/app").stdout.count("PASS"), 10)
        mismatch = self.call(*command, "--changed", "other.tar.gz", "--changed-expected", "app", code=1)
        self.assertIn("wrong installed bytes", mismatch.stderr)
        self.call("tar", "-czf", "wrong.tar.gz", "other/app")
        self.assertIn(
            "signed alternate", self.call(*command, "--changed", "wrong.tar.gz", "--changed-expected", "other/app", code=1).stderr
        )

    def test_archive_needs_regular_file(self):
        script = self.root / "install.sh"
        shutil.copy(REPO / "example/from-list.sh", script)
        self.call("sh", REPO / "add.sh", "--sums", script, self.key)
        folder = self.root / "bin"
        folder.mkdir()
        command = ["env", f"APP_URL={self.root.as_uri()}", f"APP_BIN={folder}", "sh", script]
        for kind in ("destination", "directory", "link"):
            with self.subTest(kind=kind):
                app = self.root / "app"
                if kind == "destination":
                    (folder / "app").mkdir()
                elif kind == "directory":
                    (folder / "app").rmdir()
                    app.unlink()
                    app.mkdir()
                else:
                    app.rmdir()
                    app.symlink_to(script)
                self.call("tar", "-czf", "app.tar.gz", "app")
                digest = hashlib.sha256((self.root / "app.tar.gz").read_bytes()).hexdigest()
                self.sign(f"{digest}  app.tar.gz\n")
                self.call(*command, code=1)
                if kind == "destination":
                    self.assertEqual(list((folder / "app").iterdir()), [])
                else:
                    self.assertEqual(list(folder.iterdir()), [])

    def test_rehearsal(self):
        script = self.root / "install.sh"
        shutil.copy(REPO / "example/install.sh", script)
        before = script.read_bytes()
        command = [
            sys.executable,
            REPO / "rehearse.py",
            script,
            REPO / "example/release/tinycat-1.0.0",
            "TINYCAT_URL",
            "TINYCAT_BIN",
            "tinycat",
        ]
        self.assertEqual(self.call(*command).stdout.count("PASS"), 8)
        self.assertEqual(script.read_bytes(), before)
        os.mkfifo(self.root / "pipe")
        for option in ("--changed", "--expected"):
            self.assertIn("regular file", self.call(*command, option, "pipe", code=2).stderr)
        script.write_bytes(before.replace(b"#!/bin/sh", b"#!/no/such/interpreter", 1))
        error = self.call(*command, "--direct", code=1).stderr
        self.assertIn("/no/such/interpreter", error)
        self.assertNotIn("Traceback", error)
        alternate = self.root / "alternate"
        alternate.write_bytes(b"another build")
        script.write_text(before.decode().replace("#!/bin/sh", "#!/bin/sh -e\nfalse", 1))
        self.assertIn("FAIL", self.call(*command, "--direct", code=1).stderr)
        script.write_bytes(before)
        marker = self.root / "seen"
        download = 'curl -fsSL "$url" -o "$file"'
        probe = f'{download}\n  if cmp -s "$file" "{alternate}"; then echo received >> "{marker}"; fi'
        script.write_text(before.decode().replace(download, probe))
        self.call(*command, "--changed", alternate, "--direct")
        self.assertEqual(marker.read_text().splitlines(), ["received"] * 4)
        stale = f'cp "{command[3]}" "$file"\n  chmod +x "$file"'
        script.write_text(before.decode().replace('chmod +x "$file"', stale))
        error = self.call(*command, "--changed", alternate, code=1).stderr
        self.assertIn("signed alternate (upgrade) wrong installed bytes", error)
        script.write_bytes(before)
        self.assertIn("different download", self.call(*command, "--changed", command[3], code=1).stderr)
        probe = '[ ! -x "$bin/tinycat" ] || "$bin/tinycat" --version >/dev/null'
        script.write_text(before.decode().replace('echo "Downloading $name"', probe))
        self.call(*command)
        script.write_text(before.decode().replace('echo "tinycat was not installed."', "no_such_cleanup"))
        self.assertIn("127", self.call(*command, code=1).stderr)
        script.write_text(before.decode().replace("PQ_OWNER=", "PQ_OWNER=old RELEASE=1 #"))
        self.assertIn("PQ_OWNER", self.call(*command, code=1).stderr)
        for bad, reason in [
            ('[ -d "$bin" ] || exit 1', "new install"),
            ('[ ! -f "$bin/tinycat" ] || chmod -x "$bin/tinycat"', "previous"),
            ('mkdir -p "$bin"; touch "$bin/tinycat"', "left a file"),
        ]:
            script.write_text(before.decode().replace('echo "Downloading $name"', bad))
            self.assertIn(reason, self.call(*command, code=1).stderr)
        script.write_text(before.decode().replace('chmod +x "$file"', ":"))
        self.assertIn("executable", self.call(*command, code=1).stderr)
        script.write_text(before.decode().replace('"${url##*/}"', '"v1/${url##*/}"'))
        self.call(*command, "--signed-name", "v1/tinycat-1.0.0")
        script.write_bytes(before)
        script.write_text(script.read_text().replace('echo "Downloading $name"', 'rm -f "$bin/tinycat"'))
        self.assertIn("previous", self.call(*command, code=1).stderr)
        script.write_text(before.decode().replace('echo "Downloading $name"', '[ ! -f "$bin/tinycat" ] || exit 1'))
        self.assertIn("upgrade", self.call(*command, code=1).stderr)
        shutil.copy(REPO / "example/install-without-check.sh", script)
        self.call("sh", REPO / "add.sh", script, self.key)
        self.call(*command, code=1)
