"""A second opinion on the math: OpenSSL signs random files, then OpenSSL and check.sh must agree on each one.

OpenSSL does not know the files that minisign writes, so we build them here. Other people wrote each of the three
programs, so one mistake cannot hide in all of them.

This needs OpenSSL 3.5 or newer, and is skipped without it. Set PQ_NEED_ALL=1 to fail instead of skip.
"""

import hashlib
import os
import random
import shutil
import subprocess
import unittest
from functools import partial

from .helpers import Case, pack_key, pack_sig

ROUNDS = 6
LABEL = ["-pkeyopt", "hexcontext-string:" + b"minisign".hex()]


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

    @unittest.skipUnless(SSL or os.environ.get("PQ_NEED_ALL"), "no OpenSSL 3.5 or newer here, so there is no second opinion")
    def test_same_answer_as_openssl(self):
        self.assertIsNotNone(SSL, "PQ_NEED_ALL is set, but there is no OpenSSL 3.5 or newer")
        seed = random.randrange(2**32)
        rng = random.Random(seed)
        # The secret key lives and dies in the temporary folder.
        self.ssl("genpkey", "-algorithm", "SLH-DSA-SHA2-128s", "-out", "secret.pem")
        self.ssl("pkey", "-in", "secret.pem", "-pubout", "-out", "public.pem")
        name = rng.randbytes(8)
        key = pack_key(name, self.ssl("pkey", "-in", "secret.pem", "-pubout", "-outform", "DER").stdout[-32:])

        ours, theirs, honest = {}, {}, set()
        for n in range(ROUNDS):
            # SHA-256 works in blocks of 64 bytes, so sizes near a block edge are worth a try.
            size = rng.choice([0, 1, 22, 23, 63, 64, 65, rng.randrange(300_000)])
            # minisign allows any letters in the comment except control characters, so spaces and odd letters must survive.
            note = b"file:app\t" + "".join(rng.choices(" %\\$'\"*;=#é漢~!", k=rng.randrange(200))).encode()
            data = rng.randbytes(size)
            message = hashlib.sha256(data).digest() + note
            self.write("message", message)
            self.ssl("pkeyutl", "-sign", "-rawin", "-inkey", "secret.pem", "-in", "message", "-out", "sig", *LABEL)
            sig = (self.dir / "sig").read_bytes()
            at, bit = rng.randrange(len(sig)), 1 << rng.randrange(8)
            tries = {
                "honest": (data, sig, note),
                "changed file": (data + b"!", sig, note),
                "changed signature": (data, sig[:at] + bytes([sig[at] ^ bit]) + sig[at + 1 :], note),
                "changed comment": (data, sig, note + b"."),
            }
            for kind, (data_, sig_, note_) in tries.items():
                label = f"round {n}, {kind}, {size} bytes, byte {at}, seed {seed}"
                file, signature = self.write(f"{n} {kind}", data_), self.write(f"{n} {kind}.sig", pack_sig(name, sig_, note_))
                ours[label] = partial(self.check, file, signature, "app", key=key)
                message, raw = (
                    self.write(f"{n} {kind}.message", hashlib.sha256(data_).digest() + note_),
                    self.write(f"{n} {kind}.raw", sig_),
                )
                verify = ["pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", "public.pem", "-in", message, "-sigfile", raw]
                theirs[label] = partial(self.ssl, *verify, *LABEL, check=False)
                if kind == "honest":
                    honest.add(label)

        ours, theirs = self.side_by_side(ours), self.side_by_side(theirs)
        for label in ours:
            with self.subTest(label):
                self.assertEqual(theirs[label].returncode == 0, label in honest, theirs[label].stderr)
                self.says("GOOD" if theirs[label].returncode == 0 else "BAD", ours[label])
