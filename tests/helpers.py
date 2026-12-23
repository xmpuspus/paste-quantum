"""Shared by the tests. Every test gets its own new temporary folder and writes nowhere else."""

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
SHELLS = [s for s in ("sh", "dash", "bash", "zsh", "ksh", "mksh", "busybox sh") if shutil.which(s.split()[0])]
TOOLS = ["sh", "awk", "od", "tr", "cut", "cat", "wc", "mktemp", "rm", "sha256sum", "shasum", "perl"]
ROOT = os.geteuid() == 0  # root can read and write everything, so tests about permissions mean nothing


def find(tool):
    return shutil.which(tool, path="/usr/bin:/bin:/usr/sbin:/sbin") or shutil.which(tool)


def block():
    """The part of check.sh that people paste into their own script."""
    text = CHECK.read_text()
    return text[text.index("# ---- paste-quantum") : text.index("# ---- end of paste-quantum")]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name).resolve()
        for f in "tool-1.4.0", "tool-1.4.0.sig":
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

    def check(self, file="tool-1.4.0", sig="tool-1.4.0.sig", *name, key=KEY, shell="sh", **more):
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
        """One clear word, the exit code that belongs to it, and STOP goes to standard error."""
        out, err = done.stdout.decode(errors="replace"), done.stderr.decode(errors="replace")
        words = [re.findall(r"^(GOOD|BAD|STOP):", text, re.MULTILINE) for text in (out, err)]
        want = [[], [word]] if word == "STOP" else [[word], []]
        self.assertEqual((words, done.returncode), (want, ["GOOD", "BAD", "STOP"].index(word)), out + err)
