"""What check.sh must say about honest, changed and odd input. From the repo root: python3 -m unittest"""

import os
import shutil
import subprocess
import time
import unittest
from functools import partial

from .helpers import CHECK, KEY, ROOT, SHELLS, SIGNED, STRANGER, Case, block, find
from .make_signed import LONG, ODD

HONEST = (SIGNED / "tool-1.4.0").read_bytes()
SIG = (SIGNED / "tool-1.4.0.sig").read_bytes()
EVIL = b"#!/bin/sh\necho evil\n"


def flip(data, at):
    return data[:at] + bytes([data[at] ^ 1]) + data[at + 1 :]


class TheFile(Case):
    def test_honest_files(self):
        shutil.copy(SIGNED / "empty-file.sig", self.dir)
        self.write("empty", b"")
        (self.dir / "my folder").mkdir()
        self.write("my folder/tool-1.4.0", HONEST)
        jobs = {
            "a file": self.check,
            "an empty file": partial(self.check, "empty", "empty-file.sig", "tool-1.4.0"),
            # The folder is not part of the name.
            "a file in a folder": partial(self.check, self.dir / "my folder" / "tool-1.4.0"),
        }
        self.all_say("GOOD", jobs)

    def test_color_only_on_a_terminal(self):
        # The other tests read a pipe, and there the answer never has color.
        def screen(**more):
            env = {name: value for name, value in os.environ.items() if name != "NO_COLOR"}
            ours, theirs = os.openpty()
            subprocess.run(["sh", CHECK, KEY, "tool-1.4.0", "tool-1.4.0.sig"], cwd=self.dir, stdout=theirs, env={**env, **more}, check=True)
            shown = os.read(ours, 1000)
            os.close(theirs)
            os.close(ours)
            return shown.split(b":")[0]

        shown = self.side_by_side({"color": screen, "NO_COLOR": partial(screen, NO_COLOR="1")})
        self.assertEqual(shown, {"color": b"\x1b[1;32mGOOD\x1b[0m", "NO_COLOR": b"GOOD"})

    def test_changed_file(self):
        changes = {"bit": flip(HONEST, 5), "longer": HONEST + b"\n", "shorter": HONEST[:-1], "empty": b"", "other": EVIL}
        for change, data in changes.items():
            self.write(change, data)
        self.all_say("BAD", {change: partial(self.check, change, "tool-1.4.0.sig", "tool-1.4.0") for change in changes})

    def test_changed_signature(self):
        # The signature has a random start, 14 small trees and 7 floors. Break each part once.
        jobs = {}
        for at in [0, 16, 2927] + [2928 + 704 * floor + 300 for floor in range(7)]:
            jobs[at] = partial(self.check, "tool-1.4.0", self.write(f"{at}.sig", flip(SIG, at)))
        self.all_say("BAD", jobs)

    def test_signature_of_another_file(self):
        shutil.copy(SIGNED / "tool-1.5.0.sig", self.dir)
        names = "tool-1.4.0", "tool-1.5.0"
        self.all_say("BAD", {name: partial(self.check, "tool-1.4.0", "tool-1.5.0.sig", name) for name in names})

    def test_wrong_key(self):
        # The last two are half right. The check uses both halves of the key.
        keys = STRANGER, KEY[:32] + STRANGER[32:], STRANGER[:32] + KEY[32:]
        self.all_say("BAD", {key: partial(self.check, key=key) for key in keys})

    def test_wrong_size(self):
        for size in 0, 7855, 7857:
            with self.subTest(size):
                self.write("tool-1.4.0.sig", (SIG + b"x")[:size])
                self.says("BAD", self.check())

    def test_huge_signature(self):
        # A server can send anything as the signature. It must not fill the memory.
        with open(self.dir / "tool-1.4.0.sig", "wb") as f:
            f.truncate(100_000_000)
        start = time.monotonic()
        self.says("BAD", self.check())
        self.assertLess(time.monotonic() - start, 3)


class TheName(Case):
    def test_old_release_with_a_new_name(self):
        shutil.move(self.dir / "tool-1.4.0", self.dir / "tool-1.5.0")
        self.good_and_bad(
            good=partial(self.check, "tool-1.5.0", "tool-1.4.0.sig", "tool-1.4.0"),
            bad=partial(self.check, "tool-1.5.0", "tool-1.4.0.sig"),
        )

    def test_wrong_name(self):
        names = "tool-1.4.1", "tool-1.4.0 ", "Tool-1.4.0", "./tool-1.4.0"
        self.all_say("BAD", {name: partial(self.check, "tool-1.4.0", "tool-1.4.0.sig", name) for name in names})

    def test_signature_without_a_name(self):
        shutil.copy(SIGNED / "no-name.sig", self.dir)
        # An empty name counts as no name, and then the check uses the name of the file.
        names = {"no name given": [], "empty name given": [""]}
        self.all_say("BAD", {how: partial(self.check, "tool-1.4.0", "no-name.sig", *name) for how, name in names.items()})

    def test_longest_name(self):
        shutil.copy(SIGNED / "long-name.sig", self.dir)
        self.says("GOOD", self.check("tool-1.4.0", "long-name.sig", LONG))
        self.says("STOP", self.check("tool-1.4.0", "long-name.sig", LONG + "n"))

    def test_name_with_spaces_and_commands(self):
        shutil.copy(SIGNED / "odd-name.sig", self.dir / (ODD + ".sig"))
        (self.dir / "evil").mkdir()
        self.write(ODD, HONEST)
        self.write("evil/" + ODD, EVIL)
        self.good_and_bad(good=partial(self.check, ODD, ODD + ".sig"), bad=partial(self.check, "evil/" + ODD, ODD + ".sig"))
        self.assertFalse((self.dir / "ran").exists(), "a command in the name ran")

    def test_name_that_looks_like_an_option(self):
        # `cat -` reads standard input. Then the check would look at the wrong bytes.
        shutil.copy(SIGNED / "dash-name.sig", self.dir / "sig")
        for word, data, stdin in ("BAD", EVIL, HONEST), ("GOOD", HONEST, EVIL):
            files = [self.write(name, data) for name in ("-", "--", "-u")]
            self.all_say(word, {file: partial(self.check, file, "sig", "-", stdin=stdin) for file in files})


class CannotCheck(Case):
    """No answer is not a good answer. Each of these must say STOP, not GOOD or BAD."""

    def test_missing_file(self):
        self.says("STOP", self.check("nothing-here"))
        self.says("STOP", self.check("tool-1.4.0", "nothing-here"))
        self.says("STOP", self.check("."))
        # With `set -u`, a script dies without a clear word when it reads an argument that is not there.
        self.says("STOP", self.run_it(["sh", "-u", CHECK, KEY, "tool-1.4.0"]))

    def test_key_with_a_mistake(self):
        for key in "", KEY[:-1], KEY + "0", KEY.upper(), KEY[:-1] + "g", KEY + "\n", "$(touch ran)" + KEY[12:]:
            with self.subTest(key):
                self.says("STOP", self.check(key=key))
        self.assertFalse((self.dir / "ran").exists(), "a command in the key ran")

    def test_missing_tool(self):
        tools = "awk", "od", "tr", "cut", "cat", "wc", "mktemp"
        self.all_say("STOP", {tool: partial(self.check, path=self.tools(tool)) for tool in tools})

    def test_missing_hash_tool(self):
        self.says("STOP", self.check(path=self.tools("sha256sum", "shasum")))

    @unittest.skipIf(ROOT, "root can read every file")
    def test_unreadable_file(self):
        # It must not count as an empty file, because the owner may have signed one.
        shutil.copy(SIGNED / "empty-file.sig", self.dir)
        (self.dir / "tool-1.4.0").chmod(0)
        self.says("STOP", self.check("tool-1.4.0", "empty-file.sig"))
        (self.dir / "tool-1.4.0").chmod(0o600)
        (self.dir / "tool-1.4.0.sig").chmod(0)
        self.says("STOP", self.check())

    def test_read_that_fails(self):
        # A disk error shows up as a `cat` that fails. BAD is fine here, but GOOD is not.
        shutil.copy(SIGNED / "empty-file.sig", self.dir)
        done = self.check("tool-1.4.0", "empty-file.sig", path=self.tools(cat="exit 1"))
        self.assertNotIn(b"GOOD", done.stdout)
        self.assertNotEqual(done.returncode, 0)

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
file=1 name=2 key=3 sig=4 s=5 n=6 r=7 d=8 tmp=9 sha=10 label=11
here=$(pwd)
pq_check "$1" tool-1.4.0 tool-1.4.0.sig || exit 1
[ "$file$name$key$sig$s$n$r$d$tmp$sha$label" = 1234567891011 ] && [ "$(pwd)" = "$here" ] && echo unchanged
pq_check "$1" evil tool-1.4.0.sig tool-1.4.0 || exit 1
echo installed
"""
# Here nobody wrote `|| exit 1`, so `set -e` alone must stop the script.
SHORT_SCRIPT = """set -eu
%s
pq_check "$1" evil tool-1.4.0.sig tool-1.4.0
echo installed
"""


class Pasted(Case):
    """The check lives inside somebody else's script. It must stop that script, and change nothing else in it."""

    def test_script_with_set_eu(self):
        self.write("evil", EVIL)
        self.write("long.sh", (LONG_SCRIPT % block()).encode())
        self.write("short.sh", (SHORT_SCRIPT % block()).encode())
        want = {"long.sh": ["GOOD", "unchanged", "BAD", "my trap"], "short.sh": ["BAD"]}
        jobs = {(shell, script): partial(self.run_it, [*shell.split(), script, KEY]) for shell in SHELLS for script in want}
        for (shell, script), done in self.side_by_side(jobs).items():
            with self.subTest(shell=shell, script=script):
                lines = [line.split(":")[0] for line in done.stdout.decode().splitlines()]
                self.assertEqual((lines, done.returncode), (want[script], 1), done.stderr)

    def test_stop_in_every_shell(self):
        # On a Mac, ksh knows `stop` as another name for `kill`. A function with that name would not stop.
        self.all_say("STOP", {shell: partial(self.check, "nothing-here", shell=shell) for shell in SHELLS})

    def test_piped_into_sh(self):
        # With `curl ... | sh`, the script itself is standard input. The check must not eat the rest of it.
        script = f'{block()}\npq_check "$1" tool-1.4.0 tool-1.4.0.sig || exit 1\necho the rest\n'
        done = self.run_it(["sh", "-s", KEY], stdin=script.encode())
        self.assertEqual(done.stdout.split(b"\n")[1:], [b"the rest", b""], done.stderr)

    @unittest.skipUnless(find("shasum"), "this computer has no shasum")
    def test_script_with_its_own_sha256sum(self):
        # Install scripts often bring this function for older Macs. A new `sh` does not know it.
        script = f'sha256sum() {{ shasum -a 256 "$@"; }}\n{block()}\npq_check "$1" tool-1.4.0 tool-1.4.0.sig\n'
        self.says("GOOD", self.run_it(["sh", "-c", script, "sh", KEY], path=self.tools("sha256sum")))

    def test_leaves_nothing_behind(self):
        left = self.dir / "left"
        left.mkdir()
        path = self.tools(mktemp=f"exec '{find('mktemp')}' -d '{left}/x.XXXXXX'")
        self.write("evil", EVIL)
        self.good_and_bad(good=partial(self.check, path=path), bad=partial(self.check, "evil", path=path))
        self.assertEqual(list(left.iterdir()), [])
