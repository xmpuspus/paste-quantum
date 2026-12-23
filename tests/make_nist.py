"""Make tests/nist.json.gz from the official NIST test files. You only need this to check or replace it.

    python3 -m tests.make_nist

It downloads about 70 MB from NIST's public repo at one fixed commit, and keeps the cases for our signature type.
If the file in the repo already holds the same cases, it says so and changes nothing.
"""

import gzip
import hashlib
import json
import pathlib
import subprocess

COMMIT = "c719d09ba78c58c8a2083f0967c23fafb2e088bc"  # 1 December 2026
URL = f"https://raw.githubusercontent.com/usnistgov/ACVP-Server/{COMMIT}/gen-val/json-files"
# One file has good and bad signatures to check. In the other, NIST made signatures, so all of those are good.
FILES = {"sigVer": "SLH-DSA-sigVer-FIPS205", "sigGen": "SLH-DSA-sigGen-FIPS205"}
OUT = pathlib.Path(__file__).resolve().parent / "nist.json.gz"

# Some cases sign the hash of a message. The standard puts the number of the hash in front of it.
HASHES = {
    "SHA2-256": ("sha256", 1), "SHA2-384": ("sha384", 2), "SHA2-512": ("sha512", 3), "SHA2-224": ("sha224", 4),
    "SHA2-512/224": ("sha512_224", 5), "SHA2-512/256": ("sha512_256", 6), "SHA3-224": ("sha3_224", 7),
    "SHA3-256": ("sha3_256", 8), "SHA3-384": ("sha3_384", 9), "SHA3-512": ("sha3_512", 10),
    "SHAKE-128": ("shake_128", 11), "SHAKE-256": ("shake_256", 12),
}  # fmt: skip


def hashed(message, name):
    algorithm, number = HASHES[name]
    h = hashlib.new(algorithm, message)
    size = {"shake_128": (32,), "shake_256": (64,)}.get(algorithm, ())
    return bytes.fromhex("06096086480165030402") + bytes([number]) + h.digest(*size)


def case(source, group, test):
    """What gets signed is a label and then the file. The kind of case decides what they are."""
    message, name = bytes.fromhex(test["message"]), bytes.fromhex(test.get("context") or "")
    if group["signatureInterface"] == "internal":
        kind, label, file = "no label", b"", message
    elif group["preHash"] == "pure":
        kind, label, file = "file", bytes([0, len(name)]) + name, message
    else:
        kind, label, file = "hash of the file", bytes([1, len(name)]) + name, hashed(message, test["hashAlg"])
    good = test["testPassed"] if source == "sigVer" else True
    return {"id": f"{source} {test['tcId']}", "kind": kind, "good": good, "key": test["pk"].lower(),
            "label": label.hex(), "file": file.hex(), "signature": test["signature"].lower()}  # fmt: skip


def main():
    cases = []
    for source, folder in FILES.items():
        got = subprocess.run(["curl", "-fsSL", f"{URL}/{folder}/internalProjection.json"], check=True, capture_output=True)
        for group in json.loads(got.stdout)["testGroups"]:
            if group["parameterSet"] == "SLH-DSA-SHA2-128s":
                cases += [case(source, group, test) for test in group["tests"]]
    if OUT.exists() and json.loads(gzip.decompress(OUT.read_bytes())) == cases:
        print(f"The file in the repo holds the same {len(cases)} cases.")
        return
    OUT.write_bytes(gzip.compress(json.dumps(cases).encode(), 9, mtime=0))
    print(f"{len(cases)} cases, {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
