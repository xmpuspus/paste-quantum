"""A release-key rotation rehearsal. Use disposable Minisign keys only."""

import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from .test_minisign import MINISIGN

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(MINISIGN or os.environ.get("PQ_NEED_ALL"), "needs Minisign 2")
class Retirement(unittest.TestCase):
    def test_transition_and_retirement(self):
        self.assertIsNotNone(MINISIGN)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            name = "example-1.sha256"
            (path / "app").write_bytes(b"release")
            (path / name).write_text(hashlib.sha256(b"release").hexdigest() + "  app\n")
            keys = {}
            for signer in ("old", "spare", "replacement"):
                pub = signer + ".pub"
                subprocess.run([MINISIGN, "-G", "-W", "-s", signer, "-p", pub], cwd=path, capture_output=True, check=True)
                keys[signer] = (path / pub).read_text().splitlines()[1]
            for signer, expected in (("old", (0, 1)), ("spare", (0, 0)), ("replacement", (1, 0))):
                subprocess.run([MINISIGN, "-S", "-W", "-s", signer, "-m", name], cwd=path, capture_output=True, check=True)
                for pair, code in zip((("old", "spare"), ("spare", "replacement")), expected):
                    owners = " ".join(keys[s] for s in pair)
                    result = subprocess.run(["sh", ROOT / "sums.sh", owners, name, name, "app"], cwd=path, capture_output=True, check=False)
                    self.assertEqual(result.returncode, code, result.stderr)
