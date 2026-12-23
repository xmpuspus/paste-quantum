"""Make the signed samples in tests/signed. You only need this to replace them.

    python3 -m tests.make_signed

We used OpenSSL 4.1.1. Version 3.5.5 cannot sign an empty file, and one sample needs that.
The secret key is new each time, lives in a temporary folder and goes away with it.
Only the public key is saved, so nobody can sign another sample with the same key.
"""

import os
import pathlib
import subprocess
import tempfile

SIGNED = pathlib.Path(__file__).resolve().parent / "signed"
# A name that tries to run commands if any part of the check forgets a quote.
ODD = "a b; touch ran; $(touch ran) `touch ran` %s\\n \\101 \"'*\nsecond line"
LONG = "n" * 255  # the standard allows 255 bytes, not one more


def main():
    ssl = os.environ.get("OPENSSL", "openssl")
    SIGNED.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        secret, stranger = f"{tmp}/secret.pem", f"{tmp}/stranger.pem"
        for pem, public in (secret, "key.txt"), (stranger, "stranger.txt"):
            subprocess.run([ssl, "genpkey", "-algorithm", "SLH-DSA-SHA2-128s", "-out", pem], check=True)
            der = subprocess.run([ssl, "pkey", "-in", pem, "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
            (SIGNED / public).write_text(der[-32:].hex() + "\n")

        def sign(data, name, out):
            path = pathlib.Path(tmp, "file")
            path.write_bytes(data)
            option = ["-pkeyopt", "hexcontext-string:" + name.encode().hex()] if name else []
            subprocess.run([ssl, "pkeyutl", "-sign", "-rawin", "-inkey", secret, "-in", path, "-out", SIGNED / out, *option], check=True)

        for release in "tool-1.4.0", "tool-1.5.0":
            data = f"#!/bin/sh\necho {release}\n".encode()
            (SIGNED / release).write_bytes(data)
            sign(data, release, release + ".sig")
        old = (SIGNED / "tool-1.4.0").read_bytes()
        sign(old, "", "no-name.sig")
        sign(old, "-", "dash-name.sig")
        sign(old, ODD, "odd-name.sig")
        sign(old, LONG, "long-name.sig")
        sign(b"", "tool-1.4.0", "empty-file.sig")


if __name__ == "__main__":
    main()
