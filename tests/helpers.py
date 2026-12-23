"""Shared by the tests. Every test gets its own new temporary folder and writes nowhere else."""

import base64
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
SIGNED = HERE / "signed"
# Point PQ_CHECK at a copy of check.sh to see which test notices a change.
CHECK = pathlib.Path(os.environ.get("PQ_CHECK", HERE.parent / "check.sh")).resolve()
KEY = (SIGNED / "key.txt").read_text().strip()
STRANGER = (SIGNED / "stranger.txt").read_text().strip()
SHELLS = [s for s in ("sh", "dash", "bash", "zsh", "ksh", "ksh93", "mksh", "busybox sh") if shutil.which(s.split()[0])]
AWKS = [a for a in ("awk", "gawk", "mawk", "original-awk", "busybox awk") if shutil.which(a.split()[0])]
TOOLS = ["sh", "awk", "cut", "wc", "mktemp", "rm", "sha256sum", "shasum", "perl", "printf"]  # mksh needs a printf
ROOT = os.geteuid() == 0  # root can read and write everything, so tests about permissions mean nothing
WORDS = ["GOOD", "BAD", "STOP"]


def find(tool):
    return shutil.which(tool, path="/usr/bin:/bin:/usr/sbin:/sbin") or shutil.which(tool)


def block():
    """The part of check.sh that people paste into their own script."""
    text = CHECK.read_text()
    return text[text.index("# ---- paste-quantum") : text.index("# ---- end of paste-quantum")]


# A minisign 2 key is SL, 8 bytes that name the key, and the key. A signature starts with the same 10 bytes.
def unpack_key(key):
    raw = base64.b64decode(key)
    return raw[2:10], raw[10:]


def pack_key(name, key):
    return base64.b64encode(b"SL" + name + key).decode()


def unpack_sig(text):
    lines = text.split(b"\n")
    raw = base64.b64decode(lines[1])
    return raw[2:10], raw[10:], lines[2].removeprefix(b"trusted comment: ")


def pack_sig(name, sig, note):
    return b"untrusted comment: a test\n" + base64.b64encode(b"SL" + name + sig) + b"\ntrusted comment: " + note + b"\n"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name).resolve()
        for f in "tool-1.4.0", "tool-1.4.0.minisig2":
            shutil.copy(SIGNED / f, self.dir)

    def write(self, name, data):
        (self.dir / name).write_bytes(data)
        return name

    def tools(self, *missing, **fake):
        """A folder for PATH with only the tools that check.sh uses: some left out, some replaced by a fake."""
        folder = pathlib.Path(tempfile.mkdtemp(prefix="bin", dir=self.dir))
        for tool in TOOLS:
            if find(tool) and tool not in missing and tool not in fake:
                (folder / tool).symlink_to(find(tool))
        for tool, script in fake.items():
            (folder / tool).write_text(f"#!/bin/sh\n{script}\n")
            (folder / tool).chmod(0o755)
        return str(folder)

    def run_it(self, args, stdin=b"", path=None):
        env = {**os.environ, "PATH": path or os.environ["PATH"]}
        return subprocess.run(args, cwd=self.dir, input=stdin, capture_output=True, check=False, env=env, timeout=120)

    def check(self, file="tool-1.4.0", sig="tool-1.4.0.minisig2", *name, key=KEY, shell="sh", **more):
        return self.run_it([*shell.split(), CHECK, key, file, sig, *name], **more)

    def side_by_side(self, jobs):
        """Run {label: function} at the same time, because one check takes a second or two and mostly waits."""
        with ThreadPoolExecutor(20) as pool:
            return dict(zip(jobs, pool.map(lambda job: job(), jobs.values())))

    def all_say(self, word, jobs):
        for label, done in self.side_by_side(jobs).items():
            with self.subTest(label):
                self.says(word, done)

    def good_and_bad(self, good, bad):
        done = self.side_by_side({"GOOD": good, "BAD": bad})
        self.says("GOOD", done["GOOD"])
        self.says("BAD", done["BAD"])

    def says(self, word, done):
        """One clear word and the exit code that belongs to it. Everything goes to standard error."""
        out, err = done.stdout.decode(errors="replace"), done.stderr.decode(errors="replace")
        words = re.findall(r"^(GOOD|BAD|STOP):", err, re.MULTILINE)
        self.assertEqual((out, words, done.returncode), ("", [word], WORDS.index(word)), err)
