"""The owner's side: sign.sh, the example, and what the README promises about them.

A known limit has no test here. If `pq_check ... || exit 1` is inside ( ), $( ) or a pipe, the shell ends only that
part and the script goes on. No function can change that, so the README warns about it.
"""

import functools
import http.server
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

from .helpers import ROOT, block
from .test_openssl import SSL

REPO = pathlib.Path(__file__).resolve().parent.parent
PASSWORD = "a long password"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Owner(unittest.TestCase):
    """One key for all tests, because a new key takes about two seconds."""

    @classmethod
    def setUpClass(cls):
        if not SSL:
            if os.environ.get("PQ_NEED_OPENSSL"):
                raise AssertionError("OpenSSL 3.5 or newer is missing")
            raise unittest.SkipTest("signing needs OpenSSL 3.5 or newer")
        cls.keys = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.keys.cleanup)
        cls.home = pathlib.Path(cls.keys.name) / "my keys"
        done = cls.sign("new")
        assert done.returncode == 0, done.stderr
        cls.public = (cls.home / "public.txt").read_text()

    @classmethod
    def sign(cls, *args, password=PASSWORD, home=None, shell="sh", cwd=None):
        env = {**os.environ, "OPENSSL": SSL, "PQ_HOME": str(home or cls.home), "PQ_PASSWORD": password}
        return subprocess.run([shell, REPO / "sign.sh", *args], env=env, cwd=cwd, capture_output=True, text=True, check=False, timeout=60)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def check(self, file):
        return subprocess.run(["sh", REPO / "check.sh", self.public, file, f"{file}.sig"], capture_output=True, text=True, check=False)

    def test_new_key_is_private_and_slow_to_guess(self):
        secret = self.home / "secret.pem"
        self.assertEqual(secret.stat().st_mode & 0o777, 0o600)
        self.assertRegex(self.public, r"^[0-9a-f]{64}$")
        shown = subprocess.run([SSL, "asn1parse", "-in", secret], capture_output=True, text=True, check=True).stdout
        self.assertIn(f":{600000:06X}", shown)
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["public.txt", "secret.pem"])

    def test_second_new_keeps_the_first_key(self):
        before = (self.home / "secret.pem").read_bytes()
        self.assertEqual(self.sign("new").returncode, 2)
        self.assertEqual((self.home / "secret.pem").read_bytes(), before)

    def test_short_password_makes_no_key(self):
        self.assertEqual(self.sign("new", password="short", home=self.dir / "k").returncode, 2)
        self.assertFalse((self.dir / "k" / "secret.pem").exists())

    def test_sign_a_name_with_spaces(self):
        file = self.dir / "my app-1.0.0"
        file.write_text("hello")
        self.assertEqual(self.sign(file).stdout, "Signed my app-1.0.0\n")
        self.assertEqual(self.check(file).returncode, 0)

    def test_sign_a_name_that_looks_like_an_option(self):
        (self.dir / "-app").write_text("hello")
        self.assertEqual(self.sign("-app", cwd=self.dir).returncode, 0)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["-app", "-app.sig"])

    def test_wrong_password_keeps_the_old_signature(self):
        file = self.dir / "app-1.0.0"
        file.write_text("hello")
        self.sign(file)
        before = (self.dir / "app-1.0.0.sig").read_bytes()
        self.assertEqual(self.sign(file, password="not the password").returncode, 2)
        self.assertEqual((self.dir / "app-1.0.0.sig").read_bytes(), before)
        self.assertEqual(len(list(self.dir.iterdir())), 2)

    def test_missing_file_signs_nothing(self):
        file = self.dir / "app-1.0.0"
        file.write_text("hello")
        self.assertEqual(self.sign(file, self.dir / "no such file").returncode, 2)
        self.assertFalse((self.dir / "app-1.0.0.sig").exists())

    def test_add_with_and_without_a_first_line(self):
        for first in "#!/bin/sh\n", "":
            with self.subTest(first=first):
                script = self.dir / "install.sh"
                script.write_text(f"{first}echo it runs\n")
                script.chmod(0o755)
                self.assertEqual(self.sign("add", script).returncode, 0)
                text = script.read_text()
                self.assertTrue(text.startswith(f"{first}PQ_OWNER={self.public}\n# ---- paste-quantum"))
                self.assertIn(block(), text)
                self.assertEqual(script.stat().st_mode & 0o777, 0o755)
                ran = subprocess.run(["sh", script], capture_output=True, text=True, check=False)
                self.assertEqual((ran.stdout, ran.returncode), ("it runs\n", 0))

    def test_add_twice_changes_nothing(self):
        script = self.dir / "install.sh"
        script.write_text("#!/bin/sh\necho it runs\n")
        self.sign("add", script)
        before = script.read_bytes()
        self.assertEqual(self.sign("add", script).returncode, 2)
        self.assertEqual(script.read_bytes(), before)

    @unittest.skipIf(ROOT, "root can write to a read-only file")
    def test_add_to_a_read_only_script(self):
        script = self.dir / "install.sh"
        script.write_text("#!/bin/sh\necho it runs\n")
        script.chmod(0o444)
        # dash, the sh of Debian and Ubuntu, ends a script at a failed write. Others go on.
        for shell in filter(shutil.which, ("sh", "dash", "bash")):
            with self.subTest(shell):
                done = self.sign("add", script, shell=shell)
                self.assertEqual(done.returncode, 2)
                self.assertIn("Your script is unchanged", done.stderr)
                self.assertEqual(script.read_text(), "#!/bin/sh\necho it runs\n")

    def test_the_printed_lines_work_as_printed(self):
        """A script that saves the download under another name, with exactly the two lines that add prints."""
        real, fake = self.dir / "real", self.dir / "fake"
        real.mkdir()
        (real / "app-1.0.0").write_text("the real one")
        self.sign(real / "app-1.0.0")
        shutil.copytree(real, fake)
        (fake / "app-1.0.0").write_text("a fake")
        script = self.dir / "install.sh"
        script.write_text("")
        lines = re.findall(r"^  (.*)$", self.sign("add", script).stdout, re.MULTILINE)
        self.assertEqual(len(lines), 2)
        script.write_text(
            script.read_text()
            + 'url=file://$1/app-1.0.0\nfile=$1.download\ncurl -fsSL "$url" -o "$file"\n'
            + "\n".join(lines)
            + '\ncp "$file" "$1.installed"\n'
        )
        # Both at the same time, because each one takes a second or two.
        runs = [subprocess.Popen(["sh", script, web], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for web in (real, fake)]
        self.assertEqual([run.wait(timeout=60) for run in runs], [0, 1])
        self.assertEqual((self.dir / "real.installed").read_text(), "the real one")
        self.assertFalse((self.dir / "fake.installed").exists())

    @unittest.skipUnless(shutil.which("gitleaks"), "gitleaks is not installed")
    def test_secret_scanners_stay_quiet(self):
        script = self.dir / "install.sh"
        script.write_text("#!/bin/sh\n")
        self.sign("add", script)
        self.assertEqual(subprocess.run(["gitleaks", "dir", self.dir], capture_output=True, check=False).returncode, 0)


class Example(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.web = self.dir / "web"
        shutil.copytree(REPO / "example/release", self.web)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.web)))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_port}"

    def install(self, script):
        env = {**os.environ, "TINYCAT_URL": self.url, "TINYCAT_BIN": str(self.dir / "bin")}
        return subprocess.run(["sh", script], env=env, capture_output=True, text=True, check=False, timeout=60)

    def installed(self):
        return (self.dir / "bin/tinycat").exists()

    def test_real_release_installs(self):
        self.assertEqual(self.install(REPO / "example/install.sh").returncode, 0)
        self.assertTrue(self.installed())

    def test_fake_release_does_not(self):
        shutil.copy(REPO / "example/fake/tinycat-1.0.0", self.web)
        done = self.install(REPO / "example/install.sh")
        self.assertIn("BAD", done.stdout)
        self.assertEqual((done.returncode, self.installed()), (1, False))
        self.assertEqual(self.install(REPO / "example/install-without-check.sh").returncode, 0)

    def test_the_readme_test(self):
        """Change one character of PQ_OWNER in a copy. The copy must not install."""
        text = (REPO / "example/install.sh").read_text()
        old = re.search(r"^PQ_OWNER=(.)", text, re.MULTILINE)
        new = "0" if old[1] != "0" else "1"
        copy = self.dir / "copy.sh"
        copy.write_text(text[: old.start(1)] + new + text[old.end(1) :])
        self.assertEqual((self.install(copy).returncode, self.installed()), (1, False))

    def test_example_has_the_current_check(self):
        self.assertIn(block(), (REPO / "example/install.sh").read_text(), "run: sh example/make.sh")

    def test_make_notices_a_new_download_line(self):
        copy = self.dir / "repo"
        shutil.copytree(REPO / "example", copy / "example")
        for f in "check.sh", "sign.sh":
            shutil.copy(REPO / f, copy)
        plain = copy / "example/install-without-check.sh"
        plain.write_text(plain.read_text().replace('curl -fsSL "$url" -o "$file"', 'wget -O "$file" "$url"'))
        done = subprocess.run(["sh", copy / "example/make.sh"], capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 1)
        self.assertIn("nobody calls the check", done.stderr)


class Readme(unittest.TestCase):
    def test_number_of_lines(self):
        real = block().count("\n") + 1
        said = {int(n) for n in re.findall(r"(\d+) lines", (REPO / "README.md").read_text())}
        self.assertEqual(said, {real})


if __name__ == "__main__":
    unittest.main()
