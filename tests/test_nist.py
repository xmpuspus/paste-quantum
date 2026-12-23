"""The official NIST cases for our signature type: 136 signatures, each with the right answer.

NIST signs plain messages. minisign signs the fingerprint of a file and a comment, so no NIST case looks like one of
its files. We put each NIST key and signature into the form that minisign uses. Then we change one line in a copy of
check.sh, so that the signed message comes from NIST. All the math is the same, so these cases test it.

test_openssl.py and test_minisign.py test the line that we change here.
"""

import gzip
import json
from functools import partial

from .helpers import CHECK, HERE, Case, pack_key, pack_sig

CASES = [case for name in ("nist.json.gz", "nist-2.json.gz") for case in json.loads(gzip.decompress((HERE / name).read_bytes()))]
LINE = """m=$(raw "$r${key}00086d696e697369676e$h") && d=$( { printf "$m"; printf %s "$note"; } | sum)"""
# The label travels as a fifth argument.
NIST_LINE = """m=$(raw "$r$key$label") && d=$( { printf "$m"; cat <"$file"; } | sum)"""
SIZE = 7856


class Nist(Case):
    def test_all_are_here(self):
        good = sum(case["good"] for case in CASES)
        self.assertEqual((good, len(CASES) - good), (64, 72))
        self.assertEqual(len({case["id"] for case in CASES}), len(CASES))

    def test_every_case(self):
        text = CHECK.read_text()
        self.assertEqual(text.count(LINE), 1, "check.sh builds the signed message in another way now, so change LINE here too")
        copy = self.dir / "check-copy.sh"
        copy.write_text(text.replace(LINE, NIST_LINE).replace("keys=$1 file=$2", "label=$5 keys=$1 file=$2"))
        jobs, answers = {}, {}
        for case in CASES:
            number, signature = case["id"].replace(" ", "-"), bytes.fromhex(case["signature"])
            file = self.write(number, bytes.fromhex(case["file"]))
            sig = self.write(number + ".sig", pack_sig(b"nist key", signature, b"file:" + number.encode()))
            key = pack_key(b"nist key", bytes.fromhex(case["key"]))
            jobs[number] = partial(self.run_it, ["sh", copy, key, file, sig, number, case["label"]])
            # A signature of another size is not one that minisign can make, so the check cannot start.
            answers[number] = "GOOD" if case["good"] else "BAD" if len(signature) == SIZE else "STOP"
        for number, done in self.side_by_side(jobs).items():
            with self.subTest(number):
                self.says(answers[number], done)
