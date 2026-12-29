"""Exercise a trusted sh installer in a disposable CI job. This is not a sandbox."""

import argparse
import functools
import hashlib
import os
import re
import subprocess
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Downloads(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def replace_owner(source, owner):
    prefix = rb"^[ \t]*PQ_OWNER="
    content, count = re.subn(
        prefix + rb"""(?:"[A-Za-z0-9+/ ]+"|'[A-Za-z0-9+/ ]+'|[A-Za-z0-9+/]+)"""
        rb"(?:[ \t]+#.*|[ \t]*)$",
        f'PQ_OWNER="{owner}"'.encode(),
        source,
        flags=re.MULTILINE,
    )
    if count != 1 or len(re.findall(prefix, source, re.MULTILINE)) != 1:
        raise SystemExit("FAIL: expected one PQ_OWNER line in the installer.")
    return content


def changed_download(data):
    # Changing the gzip timestamp leaves the packed files and their CRC intact.
    if len(data) >= 10 and data.startswith(b"\x1f\x8b\x08") and not data[3] & 2:
        return data[:4] + bytes([data[4] ^ 1]) + data[5:]
    return data + b"changed"


def read_fixture(path):
    try:
        return path.read_bytes()
    except OSError as exc:
        raise SystemExit(f"FAIL: cannot read {path}: {exc.strerror}") from None


def prepare(args, root):
    script = root / "install.sh"
    signer = os.getenv("MINISIGN", "minisign")
    key = root / "test.key"
    public = root / "test.pub"
    subprocess.run(
        [signer, "-G", "-W", "-s", key, "-p", public],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    owner = public.read_text().splitlines()[1]
    script.write_bytes(replace_owner(read_fixture(args.installer), owner))
    if args.direct:
        if not script.read_bytes().startswith(b"#!"):
            raise SystemExit("FAIL: --direct needs an installer with a shebang.")
        script.chmod(0o700)
    data = read_fixture(args.file)
    name = args.file.name
    changed = read_fixture(args.changed) if args.changed else changed_download(data)
    if changed == data:
        raise SystemExit("FAIL: --changed needs a different download.")
    files = {name: data}
    if args.list:
        files[args.list] = f"{hashlib.sha256(data).hexdigest()}  {name}\n".encode()
    signed = args.list or name
    fixture = root / "fixture"

    def sign(content, label):
        fixture.write_bytes(content)
        dest = root / "signature"
        subprocess.run(
            [
                signer,
                "-S",
                "-W",
                "-s",
                key,
                "-m",
                fixture,
                "-t",
                "file:" + label,
                "-x",
                dest,
            ],
            check=True,
        )
        return dest.read_bytes()

    expected_name = args.signed_name or signed
    primary = sign(files[signed], expected_name)
    old = sign(files[signed], "old/" + expected_name)
    alternate = {name: changed}
    if args.changed:
        if args.list:
            alternate[args.list] = (
                f"{hashlib.sha256(changed).hexdigest()}  {name}\n".encode()
            )
        alternate[signed + ".minisig2"] = sign(alternate[signed], expected_name)
    key.unlink()
    sig = signed + ".minisig2"
    valid = {**files, sig: primary}
    cases = [
        ("signed release", valid),
        ("changed download", {**valid, name: changed}),
        ("missing signature", files),
        ("different signed name", {**files, sig: old}),
    ]
    if args.changed:
        cases.append(("signed alternate", alternate))
    return cases


def exercise(args, root, url, cases):
    expected = read_fixture(args.expected or args.file)
    alternate = (
        read_fixture(args.changed_expected or args.changed) if args.changed else None
    )
    for number, (label, files) in enumerate(cases * 2):
        upgrade = number < len(cases)
        control = label == "signed alternate"
        valid = control or number % len(cases) == 0
        label += " (upgrade)" if upgrade else " (new install)"
        web = root / "web"
        for item in web.iterdir():
            item.unlink()
        for name, content in files.items():
            (web / name).write_bytes(content)
        home = root / str(number)
        folder = home / "bin"
        home.mkdir()
        output = folder / args.output
        previous = b"#!/bin/sh\necho 0.0.0\n"
        if upgrade:
            folder.mkdir()
            output.write_bytes(previous)
            output.chmod(0o755)
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            args.url_var: url,
            args.bin_var: str(folder),
        }
        try:
            run = subprocess.run(
                [root / "install.sh"] if args.direct else ["sh", root / "install.sh"],
                check=False,
                cwd=home,
                env=env,
                timeout=60,
                stdin=subprocess.DEVNULL,
                capture_output=True,
            )
        except OSError as exc:
            line = (root / "install.sh").read_bytes().splitlines()[0]
            command = line.decode(errors="replace") if args.direct else "sh"
            raise SystemExit(f"FAIL: cannot start {command}: {exc.strerror}") from None
        except subprocess.TimeoutExpired:
            raise SystemExit(f"FAIL: {label} timed out.") from None
        if valid or upgrade:
            wanted = alternate if control else expected if valid else previous
            if (
                output.is_symlink()
                or not output.is_file()
                or output.read_bytes() != wanted
            ):
                problem = (
                    "wrong installed bytes" if valid else "changed the previous file"
                )
                raise SystemExit(f"FAIL: {label} {problem}.")
            if not os.access(output, os.X_OK):
                what = "installed" if valid else "previous"
                raise SystemExit(f"FAIL: {label} {what} command is not executable.")
        elif output.exists() or output.is_symlink():
            raise SystemExit(f"FAIL: {label} left a file behind.")
        if valid != (run.returncode == 0) or not 0 <= run.returncode < 126:
            raise SystemExit(f"FAIL: {label} returned {run.returncode}.")
        print(f"PASS  {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("installer", type=Path)
    parser.add_argument(
        "file", type=Path, help="local release fixture with the exact download name"
    )
    parser.add_argument("url_var", help="variable for the base URL")
    parser.add_argument("bin_var", help="variable for the install directory")
    parser.add_argument("output", help="installed file name")
    parser.add_argument("--list", help="signed checksum list name")
    parser.add_argument(
        "--changed", type=Path, help="a different valid archive for the refusal test"
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="run the copy with its own interpreter and flags",
    )
    parser.add_argument("--signed-name", help="exact name in the signed comment")
    parser.add_argument(
        "--expected",
        type=Path,
        help="expected installed file if the download is an archive",
    )
    parser.add_argument(
        "--changed-expected",
        type=Path,
        help="expected installed file from the second archive",
    )
    args = parser.parse_args()
    if args.changed_expected and not (args.changed and args.expected):
        parser.error("--changed-expected needs --changed and --expected")
    if args.changed and args.expected and not args.changed_expected:
        parser.error("give --changed-expected for the second archive")
    for path in (args.installer, args.changed, args.expected, args.changed_expected):
        if path is not None and not path.is_file():
            parser.error(f"expected a regular file: {path}")
    if args.signed_name is not None and not re.fullmatch(
        r"[^\x00-\x1f]+", args.signed_name
    ):
        parser.error("give a nonempty signed name without control characters")
    if not args.file.is_file() or re.search(r"[\x00-\x1f]", args.file.name):
        parser.error("give a release file without control characters in its name")
    for name in [args.output] + (
        [args.file.name, args.list] if args.list is not None else []
    ):
        if not re.fullmatch(r"[A-Za-z0-9_+][A-Za-z0-9_.+-]*", name):
            parser.error("use simple file names")
    if args.list and args.file.name in (args.list, args.list + ".minisig2"):
        parser.error("give distinct names for the list, its signature and the download")
    if args.url_var == args.bin_var or any(
        v in ("PATH", "HOME") or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", v)
        for v in [args.url_var, args.bin_var]
    ):
        parser.error("give two different installer variables")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        cases = prepare(args, root)
        web = root / "web"
        web.mkdir()
        handler = functools.partial(Downloads, directory=str(web))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                exercise(args, root, f"http://127.0.0.1:{server.server_port}", cases)
            finally:
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    main()
