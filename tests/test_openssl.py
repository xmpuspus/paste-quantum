"""A second opinion: OpenSSL signs random files, then OpenSSL and check.sh must agree on each one.

This needs OpenSSL 3.5 or newer, and is skipped without it. Set PQ_NEED_OPENSSL=1 to fail instead of skip.
"""

import os
import random
import shutil
import subprocess
import unittest
from functools import partial

from .helpers import Case

ROUNDS = 6


def find_openssl():
    for ssl in os.environ.get("OPENSSL", "openssl"), "/opt/homebrew/opt/openssl/bin/openssl", "/opt/homebrew/opt/openssl@3/bin/openssl":
        if shutil.which(ssl):
            known = subprocess.run([ssl, "list", "-signature-algorithms"], capture_output=True, check=False).stdout
            if b"SLH-DSA-SHA2-128s" in known:
                return ssl
    return None


SSL = find_openssl()


class SecondOpinion(Case):
    def ssl(self, *args, check=True):
        return subprocess.run([SSL, *args], cwd=self.dir, capture_output=True, check=check)

    @unittest.skipUnless(SSL or os.environ.get("PQ_NEED_OPENSSL"), "no OpenSSL 3.5 or newer here, so there is no second opinion")
    def test_same_answer_as_openssl(self):
        self.assertIsNotNone(SSL, "PQ_NEED_OPENSSL is set, but there is no OpenSSL 3.5 or newer")
        seed = random.randrange(2**32)
        rng = random.Random(seed)
        # The secret key lives and dies in the temporary folder.
        self.ssl("genpkey", "-algorithm", "SLH-DSA-SHA2-128s", "-out", "secret.pem")
        self.ssl("pkey", "-in", "secret.pem", "-pubout", "-out", "public.pem")
        key = self.ssl("pkey", "-in", "secret.pem", "-pubout", "-outform", "DER").stdout[-32:].hex()

        ours, theirs, honest = {}, {}, set()
        for n in range(ROUNDS):
            # SHA-256 works in blocks of 64 bytes, so sizes near a block edge are worth a try.
            # OpenSSL 3.5.5 cannot sign an empty file. test_check.py has a sample of that.
            size = rng.choice([1, 22, 23, 63, 64, 65, rng.randrange(300_000)])
            data, name = rng.randbytes(size), bytes(rng.choices(range(1, 256), k=rng.randint(1, 255)))
            self.write("file", data)
            sign = ["pkeyutl", "-sign", "-rawin", "-inkey", "secret.pem", "-in", "file", "-out", "sig"]
            self.ssl(*sign, "-pkeyopt", "hexcontext-string:" + name.hex())
            sig = (self.dir / "sig").read_bytes()
            at, bit = rng.randrange(len(sig)), 1 << rng.randrange(8)
            tries = {
                "honest": (data, sig, name),
                "changed file": (data[:-1] + b"?!", sig, name),
                "changed signature": (data, sig[:at] + bytes([sig[at] ^ bit]) + sig[at + 1 :], name),
                "changed name": (data, sig, name[1:] + b"x!"[len(name) == 255 :]),
            }
            for kind, (data_, sig_, name_) in tries.items():
                label = f"round {n}, {kind}, {size} bytes, byte {at}, seed {seed}"
                file, signature = self.write(f"{n} {kind}", data_), self.write(f"{n} {kind}.sig", sig_)
                ours[label] = partial(self.check, file, signature, name_, key=key)
                verify = ["pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", "public.pem", "-in", file, "-sigfile", signature]
                theirs[label] = partial(self.ssl, *verify, "-pkeyopt", "hexcontext-string:" + name_.hex(), check=False)
                if kind == "honest":
                    honest.add(label)

        ours, theirs = self.side_by_side(ours), self.side_by_side(theirs)
        for label in ours:
            with self.subTest(label):
                self.assertEqual(theirs[label].returncode == 0, label in honest, theirs[label].stderr)
                self.says("GOOD" if theirs[label].returncode == 0 else "BAD", ours[label])
