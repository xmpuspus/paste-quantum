"""The real minisign: it signs, then minisign and check.sh must agree on honest and changed files.

This needs minisign 2, and is skipped without it. Set PQ_NEED_ALL=1 to fail instead of skip.
If minisign is not on PATH, put its address in MINISIGN.
"""

import os
import pathlib
import shutil
import subprocess
import unittest
from functools import partial

from .helpers import Case, pack_sig, unpack_sig


def find_minisign():
    tool = shutil.which(os.environ.get("MINISIGN", "minisign"))
    if tool:
        says = subprocess.run([tool, "-v"], capture_output=True, text=True, check=False).stdout
        if says.startswith("minisign 2."):
            return str(pathlib.Path(tool).absolute())  # the tests run in other folders
    return None


MINISIGN = find_minisign()


class SecondOpinion(Case):
    def minisign(self, *args, check=True):
        return subprocess.run([MINISIGN, *args], cwd=self.dir, capture_output=True, check=check)

    @unittest.skipUnless(MINISIGN or os.environ.get("PQ_NEED_ALL"), "no minisign 2 here, so there is no second opinion")
    def test_same_answer_as_minisign(self):
        self.assertIsNotNone(MINISIGN, "PQ_NEED_ALL is set, but there is no minisign 2")
        self.minisign("-G", "-W", "-p", "me.pub", "-s", "me.key")
        key = (self.dir / "me.pub").read_text().splitlines()[1]
        files = {
            "app-1.0.0": b"hello",
            "empty": b"",
            "my app é 100%": os.urandom(70_000),
            "SHA256SUMS": b"0" * 64 + b"  app-1.0.0\n",
        }
        for name, data in files.items():
            self.write(name, data)
        # One command signs them all, as the README says.
        self.minisign("-S", "-W", "-s", "me.key", "-m", *files)

        ours, theirs, honest = {}, {}, set()
        for name, data in files.items():
            sig = (self.dir / f"{name}.minisig2").read_bytes()
            who, raw, note = unpack_sig(sig)
            tries = {
                "honest": (data, sig),
                "changed file": (data + b"!", sig),
                "changed signature": (data, pack_sig(who, raw[:5000] + bytes([raw[5000] ^ 1]) + raw[5001:], note)),
                "changed comment": (data, pack_sig(who, raw, note.replace(b"timestamp:1", b"timestamp:2"))),
                "windows line endings": (data, sig.replace(b"\n", b"\r\n")),
            }
            for kind, (data_, sig_) in tries.items():
                label = f"{name}, {kind}"
                file, signature = self.write(f"{label}.file", data_), self.write(f"{label}.sig", sig_)
                ours[label] = partial(self.check, file, signature, name, key=key)
                theirs[label] = partial(self.minisign, "-V", "-P", key, "-m", file, "-x", signature, check=False)
                if kind in ("honest", "windows line endings"):
                    honest.add(label)
        ours, theirs = self.side_by_side(ours), self.side_by_side(theirs)
        for label in ours:
            with self.subTest(label):
                self.assertEqual(theirs[label].returncode == 0, label in honest, theirs[label].stderr)
                self.says("GOOD" if label in honest else "BAD", ours[label])
