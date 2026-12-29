# The tests try to fool the check

`check.sh` answers one question: did the owner of this key sign this file? The tests give it honest files, changed files and odd input, and look at the answer. It must never say GOOD to a file that the owner did not sign.

## Run them

From the main folder of the repo:

```
python3 -m unittest
```

You need Python 3.9 or newer and nothing else. The full set can take over 20 minutes on macOS. Each one works in its own temporary folder and removes it at the end.

On a small system without Python, run the short version:

```
sh tests/small.sh
```

## What each file proves

| File | What it proves |
|---|---|
| `test_release.py` | Check a release list and test a plain install and a tar archive with a temporary signing key. |
| `test_check.py` | Changed files, changed signatures, wrong keys and old releases with a new name all get BAD. If something is missing or broken, the answer is STOP. The check also works when you paste it into your own script. |
| `test_nist.py` | The math is right. NIST, the US standards office that published this type of signature, also publishes 136 test signatures with the right answer for each one. We accept and refuse the same ones. In 24 cases, the signature has the wrong size, so we say STOP before any math. The cases run through a copy of `check.sh` with one changed line, because NIST signs plain messages and minisign signs a fingerprint. |
| `test_openssl.py` | OpenSSL agrees with us on the math and on that one line. It signs random files, and then both tools check the same good and broken copies. This one needs OpenSSL 3.5 or newer, and is skipped without it. |
| `test_minisign.py` | The real minisign agrees with us on the files that it writes. This one needs minisign 2, and is skipped without it. |
| `test_add.py` | The owner's side works. `add.sh` adds the check, renews it and changes the key without harming your script. In seven kinds of scripts, the two lines that it prints install the real file and never the fake. The README says the right number of lines. |
| `test_docs.py` | Most commands in `docs/` work as people copy them. The real file installs, and a fake does not. This one needs minisign 2, and is skipped without it. |
| `small.sh` | The main checks also pass on very small systems, such as `busybox` and Alpine. |

GitHub runs all of this on macOS and Linux for each change. It gets minisign with `get-minisign.sh`, and it checks that download with `check.sh`.

## Where the samples come from

- `signed/` holds two tiny programs and their signatures. We made them once with minisign 2.0.1 (`make_signed.py`). The secret key is gone, so only the public key is here.
- `nist.json.gz` and `nist-2.json.gz` hold the NIST cases. `python3 -m tests.make_nist` downloads the originals and compares them with these files.

## See a test catch a mistake

Copy `check.sh`, break something in the copy, and point the tests at it:

```
cp check.sh /tmp/broken.sh
PQ_CHECK=/tmp/broken.sh python3 -m unittest
```

For example, change `exit 3; exit 4` to `exit 3; exit 3`. Then the last code no longer matters, and `test_changed_file` fails.

## What the tests do not prove

They do not replace a review by a cryptographer. They also say nothing about how safely the owner keeps the secret key.
