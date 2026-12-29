"""The commands in docs/ must work just as people copy them: the real file installs, and a fake does not.

Each test takes a block of commands from the page, runs it against a small web server, and looks at what is there
at the end. This needs minisign 2, and is skipped without it. Set PQ_NEED_ALL=1 to fail instead of skip.
"""

import functools
import hashlib
import http.server
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import textwrap
import threading
import unittest

from .helpers import CHECK, block
from .test_add import REPO, Quiet
from .test_minisign import MINISIGN
from .test_openssl import SSL

START = """set -e
PQ_OWNER='%s'
%s
file=$PWD/download folder=$PWD/folder name=myapp-1.0.0-linux.tar.gz
site=$WEB url=$WEB/$name
mkdir folder
"""


def commands(page, heading, kind="sh"):
    """All blocks of shell commands under one heading."""
    text = (REPO / "docs" / page).read_text()
    part = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    return re.findall(rf"```{kind}\n(.*?)```", part, re.DOTALL)


@unittest.skipUnless(MINISIGN or os.environ.get("PQ_NEED_ALL"), "no minisign 2 here, so nobody can sign")
class Docs(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(MINISIGN, "PQ_NEED_ALL is set, but there is no minisign 2")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name).resolve()
        self.web = self.dir / "web"
        self.web.mkdir()
        self.runs = 0
        # The pages say `minisign`, so it must be on PATH. It finds its secret key in the home folder.
        (self.dir / "bin").mkdir()
        (self.dir / "bin/minisign").symlink_to(pathlib.Path(MINISIGN).resolve())
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.web)))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        path = f"{self.dir / 'bin'}:{os.environ['PATH']}"
        self.env = {**os.environ, "HOME": str(self.dir), "PATH": path, "WEB": f"http://127.0.0.1:{server.server_port}"}
        self.key = self.new_key()
        (self.web / "content").write_text("hello")
        subprocess.run(["tar", "-czf", "myapp-1.0.0-linux.tar.gz", "content"], cwd=self.web, check=True)
        shutil.copy(self.web / "myapp-1.0.0-linux.tar.gz", self.web / "myapp-1.0.0-mac.tar.gz")

    def new_key(self):
        self.owner("minisign -G -f -W")
        return (self.web / "minisign2.pub").read_text().splitlines()[1]

    def owner(self, text):
        """The owner types this in the folder with the release."""
        subprocess.run(["sh", "-ec", text], cwd=self.web, env=self.env, check=True, capture_output=True)

    def installs(self, text, key=None):
        """Does an install script with these commands get to its end?"""
        self.runs += 1
        folder = self.dir / f"user {self.runs}"
        folder.mkdir()
        script = folder / "install.sh"
        script.write_text(START % (key or self.key, block()) + text + "\necho installed\n")
        done = subprocess.run(["sh", script], cwd=folder, env=self.env, capture_output=True, text=True, check=False, timeout=60)
        self.said = done.stderr
        self.install_status = done.returncode
        self.download = folder / "download"
        installed = done.stdout.splitlines()[-1:] == ["installed"]
        self.assertEqual(done.returncode == 0, installed, done.stderr)
        return installed

    def swap(self, name="myapp-1.0.0-linux.tar.gz"):
        with open(self.web / name, "ab") as f:
            f.write(b"evil")

    def real_and_fake(self, text):
        self.assertTrue(self.installs(text), self.said)
        self.swap()
        self.assertFalse(self.installs(text))
        self.assertIn("BAD", self.said)

    def test_pipe_into_tar(self):
        self.owner("minisign -Sm myapp-1.0.0-linux.tar.gz")
        self.real_and_fake(commands("recipes.md", "Your script pipes the download into tar")[0])
        self.assertEqual((self.dir / "user 1/folder/content").read_text(), "hello")
        self.assertFalse((self.dir / "user 2/folder/content").exists())

    @unittest.skipUnless(shutil.which("wget"), "wget is not installed")
    def test_wget(self):
        self.owner("minisign -Sm myapp-1.0.0-linux.tar.gz")
        self.real_and_fake(commands("recipes.md", "Your script uses wget")[0])

    def test_address_with_more_words(self):
        self.owner("minisign -Sm myapp-1.0.0-linux.tar.gz")
        self.real_and_fake(commands("recipes.md", "Your address does not end in the file name")[0])

    def test_name_without_a_version(self):
        sign, check = commands("recipes.md", "Your file names do not show the version")
        get = 'curl -fsSL "$site/myapp-linux" -o "$file"; curl -fsSL "$site/myapp-linux.minisig2" -o "$file.minisig2"\n'
        (self.web / "myapp-linux").write_text("version 1")
        self.owner(sign)
        self.assertTrue(self.installs(get + "version=v1.0.0\n" + check), self.said)
        # The old file with its old signature must not pass as the next version.
        self.assertFalse(self.installs(get + "version=v1.1.0\n" + check))
        self.assertIn("BAD", self.said)

    def test_list_of_many_files(self):
        sign, check = commands("recipes.md", "You release many files")
        self.owner(sign)
        self.real_and_fake(check)
        # Some tools write a star in front of the name.
        self.owner(
            "shasum -b -a 256 myapp-1.0.0-*.gz > SHA256SUMS-1.0.0; grep -q ' \\*myapp' SHA256SUMS-1.0.0; minisign -Sm SHA256SUMS-1.0.0"
        )
        self.assertTrue(self.installs(check), self.said)
        # A file that is not in the list, and then a list that somebody changed.
        shutil.copy(self.web / "myapp-1.0.0-mac.tar.gz", self.web / "other")
        self.assertFalse(self.installs("name=other\n" + check))
        self.owner("shasum -a 256 myapp-1.0.0-*.gz > SHA256SUMS-1.0.0")
        self.assertFalse(self.installs(check))
        self.assertIn("BAD", self.said)

    def test_two_people(self):
        first, second, check = commands("companies.md", "Two people can sign the same file")
        self.owner(first)
        second_key = self.new_key()
        self.owner(second)
        self.assertEqual((check.count("THE_FIRST_KEY"), check.count("THE_SECOND_KEY")), (1, 1))
        text = 'curl -fsSL "$url" -o "$file"\n' + check.replace("THE_FIRST_KEY", self.key).replace("THE_SECOND_KEY", second_key)
        self.assertTrue(self.installs(text), self.said)
        # One person signs twice. That is not two people.
        for one, other in ("first", "second"), ("second", "first"):
            name = "myapp-1.0.0-linux.tar.gz"
            kept = (self.web / f"{name}.{other}").read_bytes()
            shutil.copy(self.web / f"{name}.{one}", self.web / f"{name}.{other}")
            self.assertFalse(self.installs(text), one)
            self.assertEqual(self.install_status, 1)
            self.assertFalse(self.download.exists())
            self.assertIn("BAD", self.said)
            (self.web / f"{name}.{other}").write_bytes(kept)
            signature = self.web / f"{name}.{one}"
            saved = signature.read_bytes()
            signature.unlink()
            self.assertFalse(self.installs(text), f"missing {one}")
            self.assertEqual(self.install_status, 1)
            self.assertFalse(self.download.exists())
            signature.write_bytes(saved)

    def test_change_the_key(self):
        setup = commands("companies.md", "You can change a key without breaking installs")[0]
        (self.web / "paste-quantum").symlink_to(REPO)
        script = self.web / "install.sh"
        shutil.copy(REPO / "example/install-without-check.sh", script)
        # -W makes a key without a password, because nobody can type one here.
        self.owner(setup.split("\n", 1)[0].replace("minisign -G", "minisign -G -W"))
        spare = (self.web / "spare.pub").read_text().splitlines()[1]
        self.owner(setup.split("\n", 1)[1].replace("THE_KEY", self.key).replace("THE_SPARE_KEY", spare))
        self.assertIn(f'PQ_OWNER="{self.key} {spare}"', script.read_text())
        # The page says how to sign with the spare key. An install script with both keys must take that.
        text = (REPO / "docs/companies.md").read_text()
        sign = re.search(r"`(minisign -S -s /path/to/spare\.key -m) FILE`", text)[1]
        self.owner(sign.replace("/path/to/spare.key", "~/.minisign/spare.key") + " myapp-1.0.0-linux.tar.gz")
        get = commands("recipes.md", "Your script pipes the download into tar")[0]
        self.assertTrue(self.installs(get, key=f"{self.key} {spare}"), self.said)
        self.assertFalse(self.installs(get, key=self.key))

    def test_find_and_compare_copies(self):
        (self.web / "paste-quantum").symlink_to(REPO)
        shutil.copy(REPO / "example/install.sh", self.web)
        same = commands("recipes.md", "You want CI to find an old copy of the check")[0]
        find = commands("companies.md", "You can find old copies in all your repos")[0]
        self.owner("git init -q . && git add install.sh")
        self.owner(same)
        done = subprocess.run(["sh", "-ec", find], cwd=self.web, env=self.env, capture_output=True, text=True, check=True)
        self.assertRegex(done.stdout, r"^install\.sh:\d+:# ---- paste-quantum \d+\.\d+\.\d+ ----")
        script = self.web / "install.sh"
        script.write_text(script.read_text().replace("GOOD", "FINE"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.owner(same)

    def test_ci_job(self):
        (self.web / "tool-1.4.0").write_text("hello")
        self.owner("minisign -Sm tool-1.4.0")
        text = commands("recipes.md", "You check somebody else's download in CI", "yaml")[0]
        text = textwrap.dedent(text.split("- run: |\n")[1]).replace("https://example.com", "$WEB").replace("THE_PUBLIC_KEY", self.key)
        for code in 0, 1:
            job = self.dir / f"job {code}"
            job.mkdir()
            shutil.copy(CHECK, job / "check.sh")
            # GitHub starts each step with bash -e.
            done = subprocess.run(["bash", "-e", "-c", text], cwd=job, env=self.env, capture_output=True, text=True, check=False)
            self.assertEqual(done.returncode, code, done.stderr)
            self.swap("tool-1.4.0")

    def test_hourly_job(self):
        names = "myapp-1.0.0-linux.tar.gz", "myapp-1.0.0-mac.tar.gz"
        for name in names:
            (self.web / name).write_text("hello")
        self.owner(f"minisign -Sm {' '.join(names)}")
        text = commands("recipes.md", "You want to know when somebody swaps your published files", "yaml")[0]
        self.assertRegex(text, r'^on:\n  schedule:\n    - cron: "[1-5]?\d \* \* \* \*"\njobs:\n', "every hour")
        files = re.search(r"FILES: (.*)", text)[1].replace("https://example.com", self.env["WEB"])
        self.assertEqual([f.rpartition("/")[2] for f in files.split()], list(names))
        env = {**self.env, "KEY": self.key, "FILES": files}
        text = textwrap.dedent(text.split("run: |\n")[1])

        def job(name):
            (self.dir / name).mkdir()
            shutil.copy(CHECK, self.dir / name / "check.sh")
            return subprocess.run(["bash", "-e", "-c", text], cwd=self.dir / name, env=env, capture_output=True, text=True, check=False)

        done = job("real")
        self.assertEqual((done.returncode, done.stderr.count("GOOD")), (0, 2), done.stderr)
        for n, name in enumerate(names):
            self.swap(name)
            done = job(f"fake {n}")
            self.assertEqual((done.returncode, done.stderr.count("BAD")), (1, 1), done.stderr)
            (self.web / name).write_text("hello")
        for empty in "", "   ":
            env["FILES"] = empty
            self.assertNotEqual(job(f"an empty list {len(empty)}").returncode, 0)
        # The same name in two folders. The second one is gone, and the job must not look at the first one again.
        (self.web / "mirror").mkdir()
        env["FILES"] = " ".join(f"{self.env['WEB']}{folder}/{names[0]}" for folder in ("", "/mirror"))
        self.assertNotEqual(job("no second file").returncode, 0)
        shutil.copy(self.web / names[0], self.web / "mirror")
        self.assertNotEqual(job("no second signature").returncode, 0)
        shutil.copy(self.web / f"{names[0]}.minisig2", self.web / "mirror")
        self.assertEqual(job("both").returncode, 0)
        # A published file with the name of the checker must not replace the checker.
        (self.web / "check.sh").write_text("touch ran; exit 0")
        env["FILES"] = f"{self.env['WEB']}/check.sh"
        shutil.copy(self.web / f"{names[0]}.minisig2", self.web / "check.sh.minisig2")
        self.assertEqual(job("the name of the checker").returncode, 1)
        self.assertFalse((self.dir / "the name of the checker/ran").exists())
        # The name does not show the version. With the other line, the file of version 1 cannot pass as version 2.
        line = commands("recipes.md", "You want to know when somebody swaps your published files")[0].strip()
        self.assertEqual(text.count('sh check.sh "$KEY" "$file"\n'), 1)
        text = text.replace('sh check.sh "$KEY" "$file"\n', line + "\n")
        (self.web / "myapp-linux").write_text("version 1")
        self.owner(commands("recipes.md", "Your file names do not show the version")[0])
        env["FILES"] = f"{self.env['WEB']}/myapp-linux"
        self.assertEqual(job("version 1").returncode, 0)
        text = text.replace("v1.0.0/", "v2.0.0/")
        self.assertEqual(job("version 2").returncode, 1)

    def test_log_line(self):
        self.owner("minisign -Sm myapp-1.0.0-linux.tar.gz")
        log = commands("companies.md", "The exit code is made for scripts, and you add the log line")[0]
        shutil.copy(CHECK, self.web / "check.sh")
        for word, code in ("real", 0), ("fake", 1):
            args = ["sh", "-c", f"key='{self.key}' file=myapp-1.0.0-linux.tar.gz\n{log}"]
            done = subprocess.run(args, cwd=self.web, env=self.env, capture_output=True, text=True, check=False)
            self.assertEqual(done.returncode, code, word)
            sha = hashlib.sha256((self.web / "myapp-1.0.0-linux.tar.gz").read_bytes()).hexdigest()
            self.assertRegex(done.stdout, rf"^\S+Z paste-quantum exit={code} file=\S+ sha256={sha} key=U0\S{{54}}\n$")
            self.swap()
        # Each system has one of these two tools, and the line must work with either one.
        for tool in "sha256sum", "shasum":
            if shutil.which(tool):
                folder = self.dir / f"only {tool}"
                folder.mkdir()
                for name in tool, "cut", "sh", "date":
                    (folder / name).symlink_to(shutil.which(name))
                line = next(text for text in log.splitlines() if text.startswith("echo"))
                args = ["/bin/sh", "-c", f"code=0 key=x file=myapp-1.0.0-linux.tar.gz\n{line}"]
                done = subprocess.run(args, cwd=self.web, env={"PATH": str(folder)}, capture_output=True, text=True, check=False)
                sha = hashlib.sha256((self.web / "myapp-1.0.0-linux.tar.gz").read_bytes()).hexdigest()
                self.assertTrue(done.stdout.endswith(f" sha256={sha} key=x\n"), (tool, done.stdout))

    @unittest.skipUnless(SSL, "no OpenSSL 3.5 or newer here")
    def test_openssl_commands(self):
        (self.dir / "bin/openssl").symlink_to(shutil.which(SSL))
        (self.web / "tool-1.4.0").write_text("hello")
        self.owner("minisign -Sm tool-1.4.0")
        text = commands("companies.md", "OpenSSL can give you a second opinion")[0]
        sig = self.web / "tool-1.4.0.minisig2"
        real = sig.read_bytes()
        for label, content, code in ("real", real, 0), ("windows line endings", real.replace(b"\n", b"\r\n"), 0), ("fake", real, 1):
            sig.write_bytes(content)
            if label == "fake":
                self.swap("tool-1.4.0")
            args = ["sh", "-c", f"key='{self.key}'\n{text}"]
            done = subprocess.run(args, cwd=self.web, env=self.env, capture_output=True, text=True, check=False)
            self.assertEqual(done.returncode, code, (label, done.stderr))
            self.assertEqual("file:tool-1.4.0" in done.stdout, code == 0)
