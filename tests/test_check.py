"""What check.sh must say about honest, changed and odd input. From the repo root: python3 -m unittest"""

import os
import select
import shutil
import subprocess
import time
import unittest
from functools import partial

from .helpers import AWKS, CHECK, KEY, ROOT, SHELLS, SIGNED, STRANGER, Case, block, find, pack_key, pack_sig, unpack_key, unpack_sig
from .make_signed import LONG, ODD

HONEST = (SIGNED / "tool-1.4.0").read_bytes()
SIGNATURE = (SIGNED / "tool-1.4.0.minisig2").read_bytes()
EVIL = b"#!/bin/sh\necho evil\n"
KEY_NAME, OWNER = unpack_key(KEY)
_, RAW, NOTE = unpack_sig(SIGNATURE)


def flip(data, at):
    return data[:at] + bytes([data[at] ^ 1]) + data[at + 1 :]


class TheFile(Case):
    def test_honest_files(self):
        shutil.copy(SIGNED / "empty-file.minisig2", self.dir)
        self.write("empty", b"")
        (self.dir / "my folder").mkdir()
        self.write("my folder/tool-1.4.0", HONEST)
        jobs = {
            "a file": self.check,
            "an empty file": partial(self.check, "empty", "empty-file.minisig2", "tool-1.4.0"),
            # The folder is not part of the name.
            "a file in a folder": partial(self.check, self.dir / "my folder" / "tool-1.4.0"),
            # Without a third word, it looks for the signature next to the file.
            "only a key and a file": partial(self.run_it, ["sh", CHECK, KEY, "tool-1.4.0"]),
        }
        self.all_say("GOOD", jobs)

    def test_color_only_on_a_terminal(self):
        # The other tests read a pipe, and there the answer never has color.
        def screen(file="tool-1.4.0", **more):
            env = {name: value for name, value in os.environ.items() if name != "NO_COLOR"}
            ours, theirs = os.openpty()
            subprocess.run(["sh", CHECK, KEY, file], cwd=self.dir, stderr=theirs, env={**env, **more}, check=False)
            shown = os.read(ours, 1000) if select.select([ours], [], [], 5)[0] else b""
            os.close(theirs)
            os.close(ours)
            return shown.split(b":")[0]

        self.write("fake", b"x")
        self.write("fake.minisig2", (self.dir / "tool-1.4.0.minisig2").read_bytes())
        jobs = {"color": screen, "NO_COLOR": partial(screen, NO_COLOR="1"), "bad": partial(screen, "fake"), "stop": partial(screen, "gone")}
        want = {"color": b"\x1b[1;32mGOOD\x1b[0m", "NO_COLOR": b"GOOD", "bad": b"\x1b[1;31mBAD\x1b[0m", "stop": b"\x1b[1;35mSTOP\x1b[0m"}
        self.assertEqual(self.side_by_side(jobs), want)

    def test_changed_file(self):
        changes = {"bit": flip(HONEST, 5), "longer": HONEST + b"\n", "shorter": HONEST[:-1], "empty": b"", "other": EVIL}
        for change, data in changes.items():
            self.write(change, data)
        self.all_say("BAD", {change: partial(self.check, change, "tool-1.4.0.minisig2", "tool-1.4.0") for change in changes})

    def test_changed_signature(self):
        # The signature has a random start, 14 small trees and 7 floors. Break each part once.
        jobs = {}
        for at in [0, 16, 2927] + [2928 + 704 * floor + 300 for floor in range(7)]:
            jobs[at] = partial(self.check, "tool-1.4.0", self.write(f"{at}.sig", pack_sig(KEY_NAME, flip(RAW, at), NOTE)))
        self.all_say("BAD", jobs)

    def test_signature_of_another_file(self):
        shutil.copy(SIGNED / "tool-1.5.0.minisig2", self.dir)
        names = "tool-1.4.0", "tool-1.5.0"
        self.all_say("BAD", {name: partial(self.check, "tool-1.4.0", "tool-1.5.0.minisig2", name) for name in names})


class TheKeys(Case):
    def test_the_last_code_must_equal_the_whole_key(self):
        # Nobody can make a signature whose last code is almost right, so change one letter of that code in a copy.
        text = CHECK.read_text()
        line = "    if (length(top) == 32 && top == substr(key, 33)) exit 3; exit 4"
        self.assertEqual(text.count(line), 1, "check.sh compares the last code in another way now, so change this line too")
        jobs = {}
        for at in 1, 9, 17, 32:
            change = f'top = substr(top, 1, {at - 1}) (substr(top, {at}, 1) == "0" ? "1" : "0") substr(top, {at + 1})'
            copy = self.write(f"copy-{at}.sh", text.replace(line, f"    {change}\n{line}").encode())
            jobs[f"letter {at}"] = partial(self.run_it, ["sh", copy, KEY, "tool-1.4.0"])
        self.all_say("BAD", jobs)

    def test_wrong_key(self):
        name, other = unpack_key(STRANGER)
        keys = {
            "a stranger": STRANGER,
            # The first 8 bytes only name the key. Anybody can copy them, so they prove nothing.
            "a stranger who uses the owner's key name": pack_key(KEY_NAME, other),
            "the first half is right": pack_key(KEY_NAME, OWNER[:16] + other[16:]),
            "the second half is right": pack_key(KEY_NAME, other[:16] + OWNER[16:]),
            "only the name is wrong": pack_key(name, OWNER),
        }
        self.all_say("BAD", {label: partial(self.check, key=key) for label, key in keys.items()})

    def test_more_than_one_key(self):
        shutil.copy(SIGNED / "stranger.minisig2", self.dir)
        both = f"{KEY} {STRANGER}"
        jobs = {
            "first key": partial(self.check, key=both),
            "second key": partial(self.check, sig="stranger.minisig2", key=both),
            "extra spaces": partial(self.check, key=f"  {STRANGER}   {KEY} "),
        }
        self.all_say("GOOD", jobs)
        # The stranger signs, but says that it was the owner. Both keys are in the list, and it is still not right.
        _, theirs, note = unpack_sig((SIGNED / "stranger.minisig2").read_bytes())
        self.write("liar", pack_sig(KEY_NAME, theirs, note))
        self.says("BAD", self.check(sig="liar", key=both))

    def test_one_broken_key_stops_the_check(self):
        for broken in KEY[:-4], "x", (SIGNED / "old-kind.txt").read_text().strip():
            with self.subTest(broken):
                self.says("STOP", self.check(key=f"{KEY} {broken}"))
                self.says("STOP", self.check(key=f"{broken} {KEY}"))

    def test_key_with_a_mistake(self):
        for key in "", " ", KEY[:-1], KEY + "A", KEY[:-1] + "=", KEY[:-1] + "-", KEY + "\n", KEY.lower(), "$(touch ran)" + KEY[12:]:
            with self.subTest(key):
                self.says("STOP", self.check(key=key))
        self.assertFalse((self.dir / "ran").exists(), "a command in the key ran")

    def test_the_older_kind_of_minisign(self):
        for f in "old-kind.minisig", "old-kind.txt":
            shutil.copy(SIGNED / f, self.dir)
        old = (SIGNED / "old-kind.txt").read_text().strip()
        self.says("STOP", self.check(sig="old-kind.minisig"))
        self.says("STOP", self.check(sig="old-kind.minisig", key=old))


class TheSignatureFile(Case):
    def test_not_a_signature(self):
        # When a signature is missing, many servers send a page that says so. That is no proof of a fake.
        first, middle, last = SIGNATURE.splitlines(keepends=True)
        files = {
            "empty": b"",
            "web page": b"<html>\n<h1>Not found</h1>\n</html>\n",
            "too short": first + middle[:-5] + b"\n" + last,
            "too long": first + middle[:-1] + b"AAAA\n" + last,
            "not a letter of the code": first + b"U0y!" + middle[4:] + last,
            "filled up with =": first + middle[:-3] + b"==\n" + last,
            "no signed comment": first + middle,
            "comment without its first words": first + middle + last.replace(b"trusted ", b""),
            "lines in another order": middle + first + last,
        }
        self.all_say("STOP", {label: partial(self.check, sig=self.write(label, data)) for label, data in files.items()})

    def test_huge_signature(self):
        # A server can send anything as the signature. It must not fill the memory.
        with open(self.dir / "tool-1.4.0.minisig2", "wb") as f:
            f.truncate(100_000_000)
        start = time.monotonic()
        self.says("STOP", self.check())
        self.assertLess(time.monotonic() - start, 3)
        # Even a real signature is too big with enough lines after it.
        self.write("long.sig", SIGNATURE + b"x\n" * 5000)
        self.says("STOP", self.check(sig="long.sig"))

    def test_same_signature_written_in_another_way(self):
        # minisign reads these two as well. Nobody signed the first line or what comes after the third.
        files = {"windows line endings": SIGNATURE.replace(b"\n", b"\r\n"), "more lines": b"x" + SIGNATURE + b"file:evil\n"}
        self.all_say("GOOD", {label: partial(self.check, sig=self.write(label, data)) for label, data in files.items()})

    def test_changed_comment(self):
        # The comment is signed too, so nobody can write another name or time into it.
        notes = {
            "another name": NOTE.replace(b"tool-1.4.0", b"tool-1.5.0"),
            "one more name": NOTE + b"\tfile:tool-1.5.0",
            "another time": flip(NOTE, 15),
            "a space at the end": NOTE + b" ",
        }
        for label, note in notes.items():
            self.write(label, pack_sig(KEY_NAME, RAW, note))
        names = {"another name": ["tool-1.5.0"], "one more name": ["tool-1.5.0"]}
        self.all_say("BAD", {label: partial(self.check, "tool-1.4.0", label, *names.get(label, [])) for label in notes})

    def test_hidden_second_name(self):
        # Some shells drop everything after a zero byte. If the name came from the full line and the fingerprint from
        # the short one, anybody could add a name to a real signature. In ksh93 with gawk, an earlier draft said GOOD.
        self.write("forged", pack_sig(KEY_NAME, RAW, NOTE + b"\0\tfile:tool-1.5.0"))
        forged, honest = {}, {}
        for awk in AWKS:
            name, *more = awk.split()
            path = self.tools(awk=" ".join(["exec", find(name), *more, '"$@"']))
            for shell in SHELLS:
                full = " ".join([find(shell.split()[0]), *shell.split()[1:]])
                forged[shell, awk] = partial(self.check, "tool-1.4.0", "forged", "tool-1.5.0", shell=full, path=path)
                honest[shell, awk] = partial(self.check, shell=full, path=path)
        self.all_say("BAD", forged)
        self.all_say("GOOD", honest)


class TheName(Case):
    def test_old_release_with_a_new_name(self):
        shutil.move(self.dir / "tool-1.4.0", self.dir / "tool-1.5.0")
        self.good_and_bad(
            good=partial(self.check, "tool-1.5.0", "tool-1.4.0.minisig2", "tool-1.4.0"),
            bad=partial(self.check, "tool-1.5.0", "tool-1.4.0.minisig2"),
        )

    def test_wrong_name(self):
        names = "tool-1.4.1", "tool-1.4.0 ", "Tool-1.4.0", "./tool-1.4.0", "tool-1.4.0\n", "tool", "tool-1.4.0\thashed", "hashed", ".*"
        self.all_say("BAD", {name: partial(self.check, "tool-1.4.0", "tool-1.4.0.minisig2", name) for name in names})

    def test_owner_wrote_another_comment(self):
        for f in "no-name.minisig2", "with-folder.minisig2":
            shutil.copy(SIGNED / f, self.dir)
        # An empty name counts as no name, and then the check uses the name of the file.
        jobs = {"no name given": [], "empty name given": [""], "the comment as a name": ["the owner wrote only this"]}
        self.all_say("BAD", {how: partial(self.check, "tool-1.4.0", "no-name.minisig2", *name) for how, name in jobs.items()})
        # Two names in one comment: which one did the owner mean? Neither counts.
        shutil.copy(SIGNED / "two-names.minisig2", self.dir)
        names = "tool-1.4.0", "tool-1.5.0"
        self.all_say("BAD", {name: partial(self.check, "tool-1.4.0", "two-names.minisig2", name) for name in names})
        # An owner whose file names have no version can sign the version as a folder.
        self.good_and_bad(
            good=partial(self.check, "tool-1.4.0", "with-folder.minisig2", "v1.4.0/tool"),
            bad=partial(self.check, "tool-1.4.0", "with-folder.minisig2", "v1.5.0/tool"),
        )

    def test_long_name(self):
        shutil.copy(SIGNED / "long-name.minisig2", self.dir)
        self.good_and_bad(
            good=partial(self.check, "tool-1.4.0", "long-name.minisig2", LONG),
            bad=partial(self.check, "tool-1.4.0", "long-name.minisig2", LONG + "n"),
        )

    def test_name_with_spaces_and_commands(self):
        shutil.copy(SIGNED / "odd-name.minisig2", self.dir / (ODD + ".sig"))
        (self.dir / "evil").mkdir()
        self.write(ODD, HONEST)
        self.write("evil/" + ODD, EVIL)
        self.good_and_bad(good=partial(self.check, ODD, ODD + ".sig"), bad=partial(self.check, "evil/" + ODD, ODD + ".sig"))
        self.assertFalse((self.dir / "ran").exists(), "a command in the name ran")

    def test_name_that_looks_like_an_option(self):
        # Many tools read standard input for `-`. Then the check would look at the wrong bytes.
        shutil.copy(SIGNED / "dash-name.minisig2", self.dir / "sig")
        for word, data, stdin in ("BAD", EVIL, HONEST), ("GOOD", HONEST, EVIL):
            files = [self.write(name, data) for name in ("-", "--", "-u", "a=b")]
            self.all_say(word, {file: partial(self.check, file, "sig", "-", stdin=stdin) for file in files})


class CannotCheck(Case):
    """No answer is not a good answer. Each of these must say STOP, not GOOD or BAD."""

    def test_missing_file(self):
        self.says("STOP", self.check("nothing-here"))
        self.says("STOP", self.check("tool-1.4.0", "nothing-here"))
        self.says("STOP", self.check("."))
        # With `set -u`, a script dies without a clear word when it reads an argument that is not there.
        self.says("STOP", self.run_it(["sh", "-u", CHECK, KEY]))

    def test_missing_tool(self):
        self.all_say("STOP", {tool: partial(self.check, path=self.tools(tool)) for tool in ("awk", "cut", "wc", "mktemp")})

    def test_missing_hash_tool(self):
        self.says("STOP", self.check(path=self.tools("sha256sum", "shasum")))

    def test_tool_that_does_nothing(self):
        # It says that all went well, and it did nothing. Then there is no answer, so it must not count as GOOD.
        for script in "exit 0", "exit 1", "cat >/dev/null":
            with self.subTest(script):
                self.all_say(
                    "STOP", {tool: partial(self.check, path=self.tools(**{tool: script})) for tool in ("awk", "cut", "sha256sum", "wc")}
                )

    def test_tool_that_fails(self):
        # The check starts awk many times. If one of them fails, that is no proof of a fake.
        real = f'exec {find("awk")} "$@"'
        broken = {
            "awk that cannot read the comment": {"awk": f'case "$*" in "NR == 2") exit 1;; esac; {real}'},
            "awk that finds no comment": {"awk": f'case "$*" in "NR == 2") exit 0;; esac; {real}'},
            "awk that finds no name": {"awk": f'case "$*" in *"/^file:/"*) exit 0;; esac; {real}'},
            "awk that cannot write bytes": {"awk": f'case "$*" in "-v h="*) exit 1;; esac; {real}'},
            "awk that does nothing at the end": {"awk": f'case "$*" in "-v key="*) exit 0;; esac; {real}'},
            "cut": {"cut": "exit 42"},
            "sha256sum": {"sha256sum": "exit 42"},
            "sha256sum that answers and then fails": {"sha256sum": f"echo {'0' * 64}; exit 1"},
        }
        for tool, change in broken.items():
            path = self.tools(**change)
            # With -e, a shell ends at the first failure. Then the user must still see a clear word.
            files = {"honest": "tool-1.4.0", "evil": self.write("evil", EVIL)}
            jobs = {}
            for how in "sh", "sh -e":
                for label, file in files.items():
                    args = [*how.split(), CHECK, KEY, file, "tool-1.4.0.minisig2", "tool-1.4.0"]
                    jobs[how, label] = partial(self.run_it, args, path=path)
            with self.subTest(tool):
                self.all_say("STOP", jobs)

    @unittest.skipIf(ROOT, "root can read every file")
    def test_unreadable_file(self):
        # It must not count as an empty file, because the owner may have signed one.
        shutil.copy(SIGNED / "empty-file.minisig2", self.dir)
        (self.dir / "tool-1.4.0").chmod(0)
        self.says("STOP", self.check("tool-1.4.0", "empty-file.minisig2"))
        (self.dir / "tool-1.4.0").chmod(0o600)
        (self.dir / "tool-1.4.0.minisig2").chmod(0)
        self.says("STOP", self.check())

    def test_no_temporary_folder(self):
        # Without its own folder, it would write files named 0 to 34 over yours.
        self.write("0", b"my notes")
        shells = {shell: " ".join([find(shell.split()[0]), *shell.split()[1:]]) for shell in SHELLS}
        for problem, fake in {"mktemp fails": "exit 1", "mktemp says nothing": "exit 0", "folder is gone": "echo /no/such/folder"}.items():
            with self.subTest(problem):
                path = self.tools(mktemp=f": >'{self.dir}/used'; {fake}")
                # Ubuntu's busybox-static always runs its own mktemp, so a fake one tests nothing there. small.sh covers busybox.
                jobs = {}
                for name, shell in shells.items():
                    (self.dir / "used").unlink(missing_ok=True)
                    self.run_it([*shell.split(), "-c", "mktemp -d"], path=path)
                    if (self.dir / "used").exists():
                        jobs[name] = partial(self.check, shell=shell, path=path)
                self.assertIn("sh", jobs)
                (self.dir / "used").touch()
                before = sorted(self.dir.iterdir())
                self.all_say("STOP", jobs)
                self.assertEqual(sorted(self.dir.iterdir()), before)
        self.assertEqual((self.dir / "0").read_bytes(), b"my notes")

    @unittest.skipIf(ROOT, "root can write to every folder")
    def test_write_that_fails(self):
        # Keep the files of a good run, then make the folder read-only. If a failed write
        # did not stop the check, it would read the old files again and say GOOD.
        old = self.dir / "old"
        old.mkdir()
        path = self.tools(mktemp=f"echo '{old}'", rm=":")
        self.says("GOOD", self.check(path=path))
        self.assertGreater(len(list(old.iterdir())), 30)
        for f in old.iterdir():
            f.chmod(0o400)
        old.chmod(0o500)
        self.addCleanup(old.chmod, 0o700)
        self.write("tool-1.4.0", EVIL)
        self.says("STOP", self.check(path=path))


LONG_SCRIPT = """set -eu
%s
trap 'echo my trap' EXIT
file=1 name=2 key=3 sig=4 all=5 h=6 r=7 d=8 tmp=9 sha=10 keys=11 code=12
here=$(pwd)
pq_check "$1" tool-1.4.0 || exit 1
[ "$file$name$key$sig$all$h$r$d$tmp$sha$keys$code" = 123456789101112 ] && [ "$(pwd)" = "$here" ] && echo unchanged
pq_check "$1" evil tool-1.4.0.minisig2 tool-1.4.0 || exit 1
echo installed
"""
# Here nobody wrote `|| exit 1`, so `set -e` alone must stop the script.
SHORT_SCRIPT = """set -eu
%s
pq_check "$1" evil tool-1.4.0.minisig2 tool-1.4.0
echo installed
"""


class Pasted(Case):
    """The check lives inside somebody else's script. It must stop that script, and change nothing else in it."""

    def test_script_with_set_eu(self):
        self.write("evil", EVIL)
        self.write("long.sh", (LONG_SCRIPT % block()).encode())
        self.write("short.sh", (SHORT_SCRIPT % block()).encode())
        want = {"long.sh": (["unchanged", "my trap"], ["GOOD", "BAD"]), "short.sh": ([], ["BAD"])}
        jobs = {(shell, script): partial(self.run_it, [*shell.split(), script, KEY]) for shell in SHELLS for script in want}
        for (shell, script), done in self.side_by_side(jobs).items():
            with self.subTest(shell=shell, script=script):
                words = [line.split(":")[0] for line in done.stderr.decode().splitlines()]
                self.assertEqual((done.stdout.decode().splitlines(), words, done.returncode), (*want[script], 1), done.stderr)

    def test_stop_in_every_shell(self):
        # On a Mac, ksh knows `stop` as another name for `kill`. A function with that name would not stop.
        self.all_say("STOP", {shell: partial(self.check, "nothing-here", shell=shell) for shell in SHELLS})

    def test_piped_into_sh(self):
        # With `curl ... | sh`, the script itself is standard input. The check must not eat the rest of it.
        script = f'{block()}\npq_check "$1" tool-1.4.0 || exit 1\necho the rest\n'
        done = self.run_it(["sh", "-s", KEY], stdin=script.encode())
        self.assertEqual(done.stdout, b"the rest\n", done.stderr)

    def test_function_that_prints_the_path(self):
        # Many scripts write path=$(download ...). The answer must not get into the path.
        script = f'{block()}\nget() {{ pq_check "$1" tool-1.4.0 || return 1; echo tool-1.4.0; }}\npath=$(get "$1") && cat "$path"\n'
        done = self.run_it(["sh", "-c", script, "sh", KEY])
        self.assertEqual(done.stdout, HONEST, done.stderr)

    def test_script_with_a_broken_awk(self):
        # A script can bring its own function with the name of a tool. Even one that does nothing must not mean GOOD.
        script = f'awk() {{ :; }}\n{block()}\npq_check "$1" evil tool-1.4.0.minisig2 tool-1.4.0\n'
        self.write("evil", EVIL)
        self.all_say("STOP", {shell: partial(self.run_it, [*shell.split(), "-c", script, "sh", KEY]) for shell in SHELLS})

    def test_script_that_changes_exit(self):
        # If `exit` does nothing, the check runs on after a BAD. Its last line must still say no.
        self.write("evil", EVIL)
        jobs = {}
        for shell in SHELLS:
            for change in "exit() { :; }", "alias exit=: bad=: cannot=:":
                for args in "evil tool-1.4.0.minisig2 tool-1.4.0", "tool-1.4.0 tool-1.4.0.minisig2 other", "evil":
                    script = f'{change}\n{block()}\npq_check "$1" {args} && echo installed\n'
                    jobs[shell, change, args] = partial(self.run_it, [*shell.split(), "-c", script, "sh", KEY])
        for label, done in self.side_by_side(jobs).items():
            with self.subTest(label):
                self.assertNotIn(b"installed", done.stdout, done.stderr)
                self.assertNotIn(b"GOOD", done.stderr)

    @unittest.skipUnless(find("shasum"), "this computer has no shasum")
    def test_script_with_its_own_sha256sum(self):
        # Install scripts often bring this function for older Macs. A new `sh` does not know it.
        script = f'sha256sum() {{ shasum -a 256 "$@"; }}\n{block()}\npq_check "$1" tool-1.4.0\n'
        self.says("GOOD", self.run_it(["sh", "-c", script, "sh", KEY], path=self.tools("sha256sum")))

    def test_leaves_nothing_behind(self):
        left = self.dir / "left"
        left.mkdir()
        path = self.tools(mktemp=f"exec '{find('mktemp')}' -d '{left}/x.XXXXXX'")
        self.write("evil", EVIL)
        self.good_and_bad(
            good=partial(self.check, path=path), bad=partial(self.check, "evil", "tool-1.4.0.minisig2", "tool-1.4.0", path=path)
        )
        self.assertEqual(list(left.iterdir()), [])
