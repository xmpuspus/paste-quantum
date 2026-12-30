"""The owner's side: add.sh, the example, and what the README promises about them."""

import functools
import http.server
import itertools
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from .helpers import KEY, ROOT, SIGNED, STRANGER, block, pack_key
from .test_minisign import MINISIGN

REPO = pathlib.Path(__file__).resolve().parent.parent
PLAIN = "#!/bin/sh\necho it runs\n"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name).resolve()

    def script(self, text=PLAIN, name="install.sh"):
        path = self.dir / name
        path.write_text(text)
        return path

    def add(self, *args, shell="sh", **more):
        return subprocess.run([shell, REPO / "add.sh", *args], capture_output=True, text=True, check=False, timeout=60, **more)


class Add(Folder):
    def test_with_and_without_a_first_line(self):
        for first in "#!/bin/sh\n", "#!/usr/bin/env bash\n", "#!/bin/sh -e\n", "":
            with self.subTest(first=first):
                script = self.script(f"{first}echo it runs\n")
                script.chmod(0o755)
                self.assertEqual(self.add(script, KEY).returncode, 0)
                text = script.read_text()
                self.assertTrue(text.startswith(f'{first}PQ_OWNER="{KEY}"\n# ---- paste-quantum'))
                self.assertIn(block(), text)
                self.assertEqual(script.stat().st_mode & 0o777, 0o755)
                ran = subprocess.run(["sh", script], capture_output=True, text=True, check=False)
                self.assertEqual((ran.stdout, ran.returncode), ("it runs\n", 0))
                self.assertEqual(len(list(self.dir.iterdir())), 1, "add.sh left a file behind")

    def test_key_from_a_pub_file(self):
        pub = self.dir / "minisign2.pub"
        for end in "\n", "\r\n":
            pub.write_bytes(f"untrusted comment: minisign2 public key 0123456789ABCDEF{end}{KEY}{end}".encode())
            script = self.script()
            self.assertEqual(self.add(script, pub).returncode, 0)
            self.assertIn(f'\nPQ_OWNER="{KEY}"\n', script.read_text())

    def test_file_with_the_name_of_a_key(self):
        # Somebody could put such a file into the folder, with another key in it.
        key = pack_key(b"\0" * 8, b"\0" * 32)
        self.assertNotIn("/", key)
        (self.dir / key).write_text(f"untrusted comment: x\n{STRANGER}\n")
        script = self.script()
        done = self.add(script, key, cwd=self.dir)
        self.assertIn(f'\nPQ_OWNER="{key}"\n', script.read_text())
        self.assertIn(f"It trusts this public key: {key}\n", done.stdout)

    def test_key_file_that_starts_like_a_key(self):
        (self.dir / "U0x-release.pub").write_text(f"untrusted comment: x\n{KEY}\n")
        self.assertEqual(self.add(self.script(), self.dir / "U0x-release.pub").returncode, 0)
        script = self.script()
        self.assertEqual(self.add(script, "U0x-release.pub", cwd=self.dir).returncode, 0)
        self.assertIn(f'\nPQ_OWNER="{KEY}"\n', script.read_text())

    def test_every_kind_of_first_letters(self):
        # The third letter also holds a part of the random key name, so it can be w, x, y or z.
        keys = [pack_key(bytes([first]) + bytes(7), bytes(32)) for first in (0, 64, 128, 255)]
        self.assertEqual({key[:3] for key in keys}, {"U0w", "U0x", "U0y", "U0z"})
        for key in keys:
            self.assertEqual(self.add(self.script(), key).returncode, 0)

    def test_renew_an_old_copy(self):
        script = self.script("#!/bin/sh\necho it runs\n\n# the end, without a last newline")
        self.add(script, KEY)
        new = script.read_text()
        old = new.replace("paste-quantum 0.", "paste-quantum 0.0.", 1).replace("  cannot() {", "  echo old; cannot() {")
        self.assertNotEqual(old, new)
        script.write_text(old)
        self.assertEqual(self.add("--same", script).returncode, 1)
        script.chmod(0o755)
        self.assertEqual(self.add(script).returncode, 0)
        self.assertEqual(script.read_text(), new)
        self.assertEqual(script.stat().st_mode & 0o777, 0o755)
        self.assertEqual(self.add("--same", script).returncode, 0)

    def test_change_the_key(self):
        script = self.script()
        self.add(script, KEY)
        before = script.read_text()
        self.assertEqual(self.add(script, f"{KEY}  {STRANGER}").returncode, 0)
        self.assertEqual(script.read_text(), before.replace(KEY, f"{KEY} {STRANGER}"))
        # It keeps a comment, and it does not guess when the line holds more than the key.
        for line, new in {
            f"PQ_OWNER={KEY}": f'PQ_OWNER="{STRANGER}"',
            f"PQ_OWNER='{KEY}'   # mine": f'PQ_OWNER="{STRANGER}"   # mine',
            f'PQ_OWNER="{KEY}"; BIN=/usr/bin': None,
            f"PQ_OWNER={KEY} cd /tmp": None,
            f"PQ_OWNER={KEY}#mine": None,
            "PQ_OWNER=": None,
            "PQ_OWNER= # put your key here": None,
            f'PQ_OWNER=\\\n"{KEY}"': None,
            f'PQ_OWNER="{KEY}"\nPQ_OWNER="{KEY}"': None,
        }.items():
            text = before.replace(f'PQ_OWNER="{KEY}"', line)
            script.write_text(text)
            done = self.add(script, STRANGER)
            with self.subTest(line):
                self.assertEqual(done.returncode, 0 if new else 2, done.stderr)
                self.assertEqual(script.read_text(), text.replace(line, new) if new else text)

    def test_renew_a_copy_from_0_1_0(self):
        # That version had another kind of key and got a .sig file. With the old key, the new check stops every install.
        script = self.script()
        self.add(script, KEY)
        new = script.read_text()
        new = new.replace("paste-quantum 0.4.0", "paste-quantum 0.1.0")
        for line in "PQ_OWNER=%s", 'PQ_OWNER="%s"', "PQ_OWNER='%s' # my key", 'MINE=%s\nPQ_OWNER="$MINE"':
            text = new.replace(f'PQ_OWNER="{KEY}"', line % ("0123456789abcdef" * 4))
            script.write_text(text + '# TODO: use minisig2\necho "Moving to minisig2"\ncurl -fsSL "$url.sig" -o "$file.sig"\n')
            before = script.read_text()
            done = self.add(script)
            self.assertEqual((done.returncode, script.read_text()), (2, before), line)
            self.assertIn("0.1.0", done.stderr)
        script.write_text(script.read_text().replace('PQ_OWNER="$MINE"\n', "").replace("MINE=", "PQ_OWNER="))
        done = self.add(script, KEY)
        self.assertEqual(done.returncode, 0)
        self.assertIn(f'\nPQ_OWNER="{KEY}"\n', script.read_text())
        self.assertIn('"$url.minisig2"', done.stdout, "it must say which lines to change")
        self.assertIn("In place of your two lines with .sig", done.stdout)
        # When the script has both new lines, it does not repeat them.
        script.write_text(script.read_text().replace('.sig"', '.minisig2"'))
        self.assertIn("$url", self.add(script).stdout, "it gets the signature, but nobody calls the check")
        script.write_text(script.read_text() + 'pq_check "$PQ_OWNER" "$file"\n')
        self.assertNotIn("$url", self.add(script).stdout)

    def test_renew_keeps_everything_else(self):
        # Empty lines above the check, and a key that comes from another line of the script.
        for above in "\n\nPQ_OWNER=$MY_KEY\n\n\n", "\n# no key line here\n\n":
            with self.subTest(above):
                script = self.script(f"#!/bin/sh{above}{block()}# ---- end of paste-quantum ----\n\n\necho it runs\n\n")
                before = script.read_text()
                self.assertEqual(self.add(script).returncode, 0)
                self.assertEqual(script.read_text(), before)
        self.assertEqual(self.add(script, KEY).returncode, 2, "the new key has no place")

    def test_same_notices_an_edit(self):
        script = self.script()
        for wrong in ["--same"], ["--same", ""], [""], ["", KEY], ["--same", script, script], [script, KEY, STRANGER], ["--what", script]:
            done = self.add(*wrong)
            self.assertEqual((done.returncode, done.stdout, script.read_text()), (2, "", PLAIN), wrong)
        for help_ in [], ["--help"], ["-h"]:
            self.assertIn("sh add.sh install.sh", self.add(*help_).stdout)
        self.assertEqual(self.add("--same", script).returncode, 1)
        self.add(script, KEY)
        self.assertEqual(self.add("--same", script).returncode, 0)
        script.write_text(script.read_text().replace("exit 1; }", "exit 0; }", 1))
        self.assertEqual(self.add("--same", script).returncode, 1)

    def test_what_it_refuses(self):
        damaged = self.script(name="damaged.sh")
        self.add(damaged, KEY)
        damaged.write_text(damaged.read_text().replace("# ---- end of paste-quantum ----\n", ""))
        old_kind = (SIGNED / "old-kind.txt").read_text().strip()
        cases = {
            "a python script": (self.script("#!/usr/bin/env python3\nprint(1)\n", "a.py"), KEY),
            "a fish script": (self.script("#!/usr/bin/env fish\necho 1\n", "a.fish"), KEY),
            "a lost marker line": (damaged, KEY),
            "marker lines in the wrong order": (
                self.script("#!/bin/sh\n# ---- end of paste-quantum ----\necho once\n# ---- paste-quantum 0.2.0 ----\n", "g.sh"),
                KEY,
            ),
            "no key": (self.script(name="b.sh"),),
            "half a key": (self.script(name="c.sh"), KEY[:-1]),
            "an older kind of key": (self.script(name="d.sh"), old_kind),
            "a star as a key": (self.script(name="h.sh"), "*"),
            "a command as a key": (self.script(name="e.sh"), 'U0y"; touch ran; "' + KEY[18:]),
            "a secret key file": (self.script(name="f.sh"), self.script("untrusted comment: secret\nU0xTYwBC\n", "me.key")),
        }
        for label, (script, *key) in cases.items():
            with self.subTest(label):
                before = script.read_bytes()
                done = self.add(script, *key, cwd=self.dir)
                self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)
                self.assertNotIn("U0xTYwBC", done.stderr, "it printed a secret key")
                self.assertEqual(script.read_bytes(), before)
        self.assertEqual(self.add(self.dir / "no such file", KEY).returncode, 2)

    def test_key_of_an_older_minisign(self):
        # Three keys that minisign 0.12 made, and the start of a secret key. People get 0.12 from Debian and Ubuntu.
        script = self.script()
        for key, text in (
            ("RWRE7XEmQ8RBhsnrauktHw/shibyRPGBOHC+pQgHFRXeiahhowuI4cES", "An older minisign made this key."),
            ("RWRvzFe7Zcb3Cmf4FmSvF/da0wKKUWDzqdd+Qr25UYaqsDKgbefZXBv1", "An older minisign made this key."),
            ("RWTka4fy1E0w8qi5oCp2Y90HJWWQYczfvplKyPM62Ve2bouWL9U9FnGr", "An older minisign made this key."),
            ("RWRTY0IyAAAA", "not a minisign 2 public key"),
            ("RWR!" + "0" * 52, "not a minisign 2 public key"),
        ):
            done = self.add(script, key)
            self.assertEqual((done.returncode, done.stdout), (2, ""))
            self.assertIn(text, done.stderr)
            self.assertNotIn(key, done.stderr)

    def test_damaged_check(self):
        # If the download of this project broke off, add.sh must not put half a check into a script.
        copy = self.dir / "copy"
        copy.mkdir()
        shutil.copy(REPO / "add.sh", copy)
        script = self.script()
        self.add(script, KEY)
        before = script.read_text()
        for damage in None, "", "#!/bin/sh\n", block():
            if damage is not None:
                (copy / "check.sh").write_text(damage)
            with self.subTest(damage and damage[:20]):
                done = subprocess.run(["sh", copy / "add.sh", script], capture_output=True, text=True, check=False)
                self.assertEqual((done.returncode, script.read_text()), (2, before))

    def test_link(self):
        # Replacing the link would leave the real script without the check.
        real = self.script()
        link = self.dir / "link.sh"
        link.symlink_to(real)
        self.assertEqual(self.add(link, KEY).returncode, 2)
        self.assertEqual((real.read_text(), link.is_symlink()), (PLAIN, True))

    @unittest.skipIf(ROOT, "root can write to a read-only file")
    def test_read_only_script(self):
        script = self.script()
        script.chmod(0o444)
        # dash, the sh of Debian and Ubuntu, ends a script at a failed write. Others go on.
        for shell in filter(shutil.which, ("sh", "dash", "bash")):
            with self.subTest(shell):
                done = self.add(script, KEY, shell=shell)
                self.assertEqual(done.returncode, 2)
                self.assertIn("Your script is unchanged", done.stderr)
                self.assertEqual(script.read_text(), PLAIN)

    def test_from_another_folder(self):
        # With CDPATH set, a plain `cd` can go to another folder and print its name.
        self.script()
        (self.dir / "x" / REPO.name).mkdir(parents=True)
        env = {**os.environ, "CDPATH": str(self.dir / "x")}
        done = subprocess.run(
            ["sh", f"{REPO.name}/add.sh", self.dir / "install.sh", KEY], cwd=REPO.parent, env=env, capture_output=True, check=False
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_warning_about_an_open_pipe(self):
        for line, warns in {
            'curl -fsSL "$u" | tar xz': 1,
            "wget -qO- $u |sudo tar x": 1,
            'curl "$u"|tar xz': 1,
            'curl "$u" -o f && tar xf f': 1,
            'curl --fail \\\n  "$u" | zstd -d | $SUDO tar -xf - -C "$dir"': 1,
            'curl "$u" -o f': 0,
            'curl "$u" -o f || echo "tar is next"\ntar xf f': 0,
            '# curl "$u" | sh': 0,
        }.items():
            with self.subTest(line):
                done = self.add(self.script(PLAIN + line + "\n"), KEY)
                self.assertEqual((done.returncode, "Careful" in done.stderr), (0, bool(warns)))

    def test_reminder_to_stop_after_the_check(self):
        check = 'pq_check "$PQ_OWNER" f f.minisig2 "${u##*/}"'
        for line, reminds in {
            check: 1,
            check.replace(" ", "\t", 1): 1,
            f"curl -fsSLO $u/f && {check}": 1,
            f"{check[:20]}\\\n{check[20:]}": 1,
            f"{check} || echo bad": 1,
            f"{check} || true": 1,
            f"{check} &&\n  tar xf f": 1,
            f"{check} | cat": 1,
            f"cd . || exit 1; {check}": 1,
            f"{check} || exit 1": 0,
            f"{check} ||\n  exit 1": 0,
            f"{check} \\\n  || exit 1": 0,
            f"{{ curl -fsSLO $u/f &&\n  {check}; }} || {{ rm -f f; exit 1; }}": 0,
            f"{{ {check} &&\n  {check}; }} || {{ rm -f f; exit 1; }}": 0,
            f"# {check}": 0,
            "my_pq_check a b": 0,
        }.items():
            with self.subTest(line):
                done = self.add(self.script(PLAIN + line + "\n"), KEY)
                self.assertEqual((done.returncode, "end the check with: || exit 1" in done.stderr), (0, bool(reminds)))
                self.assertEqual("pq_check" in done.stderr, bool(reminds), "it shows the line")

    def test_the_recipes_do_not_get_the_reminder(self):
        pages = "".join(page.read_text() for page in (REPO / "README.md", *(REPO / "docs").glob("*.md")))
        recipes = re.findall(r"^```\w*\n((?:(?!```).*\n)*?.*pq_check (?:.*\n)*?)```", pages, re.MULTILINE)
        recipes = [recipe for recipe in recipes if "# ----" not in recipe]
        self.assertGreater(len(recipes), 5)
        for recipe in recipes:
            with self.subTest(recipe):
                done = self.add(self.script(PLAIN + recipe), KEY)
                self.assertEqual((done.returncode, "Does your script stop" in done.stderr), (0, False))

    def test_secret_scanners_stay_quiet(self):
        if not shutil.which("gitleaks"):
            if os.getenv("PQ_NEED_FIXTURE"):
                self.fail("The Linux fixture check requires gitleaks")
            self.skipTest("gitleaks is not installed")
        self.add(self.script(), KEY)
        self.assertEqual(subprocess.run(["gitleaks", "dir", self.dir], capture_output=True, check=False).returncode, 0)


# In all of these but the first, `exit 1` ends only a part of the script. Then the rest goes on as if all was well.
# The line that add.sh prints also deletes the download, so there is nothing left to install.
WAYS = {
    "plain": "get",
    "( )": "(get)",
    "$( )": "path=$(get)",
    "echo $( )": 'echo "$(get)"',
    "a pipe": "get | cat",
    "a loop that reads": "echo one | while read -r _; do get; done",
    "in the background": "get & wait",
}


class PrintedLines(Folder):
    """The lines that add.sh prints, just as it prints them, in many kinds of scripts."""

    def run_one(self, get, way, web, start, shell):
        folder = self.dir / f"{list(WAYS).index(way)} {web} {len(start)} {shell}"
        folder.mkdir()
        for f in "tool-1.4.0", "tool-1.4.0.minisig2":
            shutil.copy(SIGNED / f, folder)
        if web != "real":
            (folder / "tool-1.4.0").write_text("a fake")
        if web == "fake without a signature":
            (folder / "tool-1.4.0.minisig2").unlink()
        # `curl` needs %20 for a space in an address.
        address = str(folder).replace(" ", "%20")
        script = self.script(
            f'{start}PQ_OWNER="{KEY}"\n{block()}\nurl="file://{address}/tool-1.4.0" file=$1/download\n'
            f'get() {{\n{get}\n}}\n{WAYS[way]}\necho the end\ncp "$file" "$1/installed"\n',
            f"{folder.name}.sh",
        )
        done = subprocess.run([shell, script, folder], capture_output=True, check=False, timeout=100)
        # Where nothing is around the two lines, the whole script must stop at them.
        if way == "plain" and web != "real":
            self.assertEqual((done.returncode, done.stdout), (1, b""), done.stderr)
        return (folder / "installed").exists()

    def test_every_way(self):
        lines = re.findall(r"^  (.*)$", self.add(self.script(name="lines.sh"), KEY).stdout, re.MULTILINE)
        self.assertEqual(len(lines), 2)
        for page in "README.md", "docs/recipes.md":
            self.assertIn("\n".join(lines), (REPO / page).read_text())
        get = "\n".join(['curl -fsSL "$url" -o "$file"', *lines])
        webs, starts = ("real", "fake", "fake without a signature"), ("", "set -e\n")
        shells = [s for s in ("sh", "dash") if shutil.which(s)]
        runs = list(itertools.product(WAYS, webs, starts, shells))
        with ThreadPoolExecutor(16) as pool:
            installed = list(pool.map(lambda run: self.run_one(get, *run), runs))
        for (way, web, start, shell), there in zip(runs, installed):
            with self.subTest(way=way, web=web, start=start, shell=shell):
                self.assertEqual(there, web == "real")


class Example(Folder):
    def setUp(self):
        super().setUp()
        self.web = self.dir / "web"
        shutil.copytree(REPO / "example/release", self.web)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.web)))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_port}"

    def install(self, script):
        env = {**os.environ, "TINYCAT_URL": self.url, "TINYCAT_BIN": str(self.dir / "bin")}
        return subprocess.run(["sh", script], env=env, capture_output=True, text=True, check=False, timeout=60)

    def installed(self):
        return (self.dir / "bin/tinycat").exists()

    def test_real_release_installs(self):
        self.assertEqual(self.install(REPO / "example/install.sh").returncode, 0)
        self.assertTrue(self.installed())

    def test_fake_release_does_not(self):
        shutil.copy(REPO / "example/fake/tinycat-1.0.0", self.web)
        done = self.install(REPO / "example/install.sh")
        self.assertIn("BAD", done.stderr)
        self.assertEqual((done.returncode, self.installed()), (1, False))
        self.assertEqual(self.install(REPO / "example/install-without-check.sh").returncode, 0)

    def test_the_readme_test(self):
        """Change the last letter of PQ_OWNER in a copy. The copy must not install."""
        text = (REPO / "example/install.sh").read_text()
        old = re.search(r'^PQ_OWNER=".*(.)"$', text, re.MULTILINE)
        new = "A" if old[1] != "A" else "B"
        copy = self.script(text[: old.start(1)] + new + text[old.end(1) :], "copy.sh")
        done = self.install(copy)
        self.assertEqual((done.returncode, self.installed()), (1, False))
        self.assertIn("BAD", done.stderr)

    def test_example_has_the_current_check(self):
        self.assertEqual(self.add("--same", REPO / "example/install.sh").returncode, 0, "run: sh example/make.sh")

    def make(self, change, *args, **env):
        copy = self.dir / "repo"
        shutil.copytree(REPO / "example", copy / "example")
        for f in "check.sh", "add.sh":
            shutil.copy(REPO / f, copy)
        change(copy / "example")
        command = ["sh", copy / "example/make.sh", *args]
        return subprocess.run(command, env={**os.environ, **env}, capture_output=True, text=True, check=False)

    def test_make_changes_nothing_now(self):
        done = self.make(lambda _: None)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.dir / "repo/example/install.sh").read_text(), (REPO / "example/install.sh").read_text())

    def test_make_notices_a_new_download_line(self):
        def wget(example):
            plain = example / "install-without-check.sh"
            plain.write_text(plain.read_text().replace('curl -fsSL "$url" -o "$file"', 'wget -O "$file" "$url"'))

        done = self.make(wget)
        self.assertEqual(done.returncode, 1)
        self.assertIn("nobody calls the check", done.stderr)

    def test_make_with_a_broken_signer_changes_nothing(self):
        signer = self.script('#!/bin/sh\nif [ "$1" = -G ]; then printf "x\\n%s\\n" key >"$4"; exit 0; fi\nexit 1\n', "minisign")
        signer.chmod(0o755)
        self.assertNotEqual(self.make(lambda _: None, "new", MINISIGN=str(signer)).returncode, 0)
        for f in "install.sh", "release/tinycat-1.0.0.minisig2":
            self.assertEqual((self.dir / "repo/example" / f).read_bytes(), (REPO / "example" / f).read_bytes())

    @unittest.skipUnless(MINISIGN, "no minisign 2 here, so nobody can sign")
    def test_make_new_signs_a_changed_release(self):
        old = (REPO / "example/install.sh").read_text().splitlines()[1]
        done = self.make(lambda example: (example / "release/tinycat-1.0.0").write_text("changed"), "new", MINISIGN=MINISIGN)
        self.assertEqual(done.returncode, 0, done.stderr)
        example = self.dir / "repo/example"
        self.assertNotIn(old, (example / "install.sh").read_text(), "it must use a new key")
        shutil.copytree(example / "release", self.web, dirs_exist_ok=True)
        self.assertEqual(self.install(example / "install.sh").returncode, 0)
        self.assertEqual((self.dir / "bin/tinycat").read_text(), "changed")

    def test_make_never_changes_the_key_by_itself(self):
        done = self.make(lambda example: (example / "release/tinycat-1.0.0").write_text("changed"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("make.sh new", done.stderr)


class TryIt(Folder):
    """try.sh is the first thing that a visitor runs, so it must work with the files of this repo."""

    def run_try(self, root):
        # A trusted checkout must work from another directory without curl.
        curl = self.script('#!/bin/sh\ntouch "$TMPDIR/called"\nexit 99\n', "curl")
        curl.chmod(0o755)
        env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}", "TMPDIR": str(self.dir)}
        return subprocess.run(["sh", root / "try.sh"], cwd=self.dir, env=env, capture_output=True, text=True, check=False, timeout=60)

    def test_both_answers(self):
        done = self.run_try(REPO)
        self.assertFalse((self.dir / "called").exists())
        self.assertEqual(done.returncode, 0, done.stderr)
        # The answers must be in one stream with the numbered lines, or they show up in the wrong order.
        self.assertEqual(re.findall(r"^(1|2|GOOD|BAD)\b", done.stdout, re.MULTILINE), ["1", "GOOD", "2", "BAD"])
        self.assertIn(f"in {block().count(chr(10)) + 1} lines", done.stdout)

    def test_missing_files(self):
        shutil.copy(REPO / "try.sh", self.dir)
        done = self.run_try(self.dir)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("check.sh", done.stderr)
        self.assertFalse((self.dir / "called").exists())


class Readme(unittest.TestCase):
    def test_number_of_lines(self):
        real = block().count("\n") + 1
        said = {int(n) for n in re.findall(r"(\d+) lines", (REPO / "README.md").read_text())}
        self.assertEqual(said, {real})


if __name__ == "__main__":
    unittest.main()
