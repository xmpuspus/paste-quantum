"""Make the signed samples in tests/signed. You only need this to replace them.

    python3 -m tests.make_signed

It needs minisign 2 on PATH, or its address in MINISIGN. We used version 2.0.1.
The secret key is new each time, lives in a temporary folder and goes away with it.
Only the public key is saved, so nobody can sign another sample with the same key.
"""

import os
import pathlib
import shutil
import subprocess
import tempfile

SIGNED = pathlib.Path(__file__).resolve().parent / "signed"
# A name that tries to run commands if any part of the check forgets a quote.
ODD = "a b; touch ran; $(touch ran) `touch ran` %s\\n \\101 \"'*=é"
LONG = "n" * 240  # most disks allow 255 letters, and the signature needs 9 more


def main():
    minisign = os.environ.get("MINISIGN", "minisign")
    with tempfile.TemporaryDirectory() as tmp:
        new = pathlib.Path(tmp, "signed")
        new.mkdir()
        for name in "key", "stranger":
            subprocess.run([minisign, "-G", "-W", "-p", f"{tmp}/{name}.pub", "-s", f"{tmp}/{name}.key"], check=True, capture_output=True)
            (new / f"{name}.txt").write_text(pathlib.Path(tmp, f"{name}.pub").read_text().splitlines()[1] + "\n")

        def sign(data, name, out, *more, who="key"):
            path = pathlib.Path(tmp, name)
            path.write_bytes(data)
            subprocess.run([minisign, "-S", "-s", f"{tmp}/{who}.key", "-x", new / out, *more, "-m", path], check=True, capture_output=True)

        for release in "tool-1.4.0", "tool-1.5.0":
            data = f"#!/bin/sh\necho {release}\n".encode()
            (new / release).write_bytes(data)
            sign(data, release, f"{release}.minisig2")
        old = (new / "tool-1.4.0").read_bytes()
        sign(old, "tool-1.4.0", "stranger.minisig2", who="stranger")
        sign(old, "tool-1.4.0", "no-name.minisig2", "-t", "the owner wrote only this")
        sign(old, "tool-1.4.0", "with-folder.minisig2", "-t", "file:v1.4.0/tool")
        sign(old, "tool-1.4.0", "two-names.minisig2", "-t", "file:tool-1.4.0\tfile:tool-1.5.0")
        sign(old, "-", "dash-name.minisig2")
        sign(old, ODD, "odd-name.minisig2")
        sign(old, LONG, "long-name.minisig2")
        sign(b"", "tool-1.4.0", "empty-file.minisig2")
        # The older kind of minisign signature. The check must not take it for a new one.
        subprocess.run([minisign, "-G", "-E", "-W", "-p", f"{tmp}/old.pub", "-s", f"{tmp}/old.key"], check=True, capture_output=True)
        (new / "old-kind.txt").write_text(pathlib.Path(tmp, "old.pub").read_text().splitlines()[1] + "\n")
        sign(old, "tool-1.4.0", "old-kind.minisig", who="old")
        # Everything worked, so the new samples can replace the old ones.
        shutil.rmtree(SIGNED, ignore_errors=True)
        shutil.copytree(new, SIGNED)


if __name__ == "__main__":
    main()
