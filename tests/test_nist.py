"""The official NIST cases for our signature type: 94 signatures, each with the right answer.

A signature covers a label and then the file. pq_check always builds the label from the name, so it can only meet
the 19 cases with a plain file and a name that you can pass to a script. Those run through check.sh as it is.

The other 75 have no label, sign a hash of the file, or have a name that is empty or holds a zero byte. For them we
change one line in a copy of check.sh, so that the label comes from the test. All the math after that line is the
same, so these cases still test it.
"""

import gzip
import json
from functools import partial

from .helpers import CHECK, HERE, Case

CASES = json.loads(gzip.decompress((HERE / "nist.json.gz").read_bytes()))
LINE = "label=$(printf '00%02x%s' $((${#n} / 2)) \"$n\")"


def name(case):
    """The name as bytes, or None if pq_check cannot meet this case."""
    label = bytes.fromhex(case["label"])
    return label[2:] if case["kind"] == "file" and label[2:] and 0 not in label[2:] else None


class Nist(Case):
    def run_cases(self, script, cases):
        """cases: a list of (case, more arguments). Each answer must be the one that NIST gives."""
        jobs, answers = {}, {}
        for case, more in cases:
            number = case["id"].replace(" ", "-")
            file = self.write(number, bytes.fromhex(case["file"]))
            sig = self.write(number + ".sig", bytes.fromhex(case["signature"]))
            jobs[number] = partial(self.run_it, ["sh", script, case["key"], file, sig, *more])
            answers[number] = "GOOD" if case["good"] else "BAD"
        for number, done in self.side_by_side(jobs).items():
            with self.subTest(number):
                self.says(answers[number], done)

    def test_all_are_here(self):
        good = sum(case["good"] for case in CASES)
        self.assertEqual((good, len(CASES) - good), (58, 36))
        self.assertEqual(sum(name(case) is not None for case in CASES), 19)

    def test_check_sh_as_it_is(self):
        self.run_cases(CHECK, [(case, [name(case)]) for case in CASES if name(case)])

    def test_the_rest_with_the_label_from_nist(self):
        text = CHECK.read_text()
        self.assertEqual(text.count(LINE), 1, "check.sh builds the label in another way now, so change LINE here too")
        copy = self.dir / "check-copy.sh"
        # The label travels as a fifth argument, after a name that nothing uses.
        copy.write_text(text.replace(LINE, "label=$5"))
        self.run_cases(copy, [(case, ["unused", case["label"]]) for case in CASES if not name(case)])
