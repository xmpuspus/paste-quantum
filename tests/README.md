# Signature verification tests

The tests check that `check.sh` accepts signed downloads and refuses changed files and malformed input. GOOD needs a signature from the expected key.

## Run the tests

Run the full suite from the root of the repo.

```
python3 -m unittest
```

You need Python 3.9 or newer and nothing else. The full set can take over 20 minutes on macOS. Each one works in its own temporary folder and removes it at the end.

If Python is unavailable, run the short suite.

```
sh tests/small.sh
```

## Coverage by test file

| File | Coverage |
|---|---|
| `test_distribution.py` | Build twice, try the unpacked demo offline and stop the README example after a failed check. |
| `test_compat.py` | Rehearse key retirement with disposable keys. The separate `compat.py` command checks actual Peek upgrades. |
| `test_release.py` | Check a release list and test a plain install and a tar archive with a temporary signing key. |
| `test_check.py` | Checks BAD for changed files, changed signatures, wrong keys and old releases with new names. Expects STOP for missing or malformed input. Runs the check after pasting it into an installer. |
| `test_nist.py` | Compares results against 136 NIST signature cases. Of those, 24 have the wrong signature size and get STOP before verification. The test changes one line in a copy of `check.sh` because NIST signs messages and minisign signs a digest. |
| `test_openssl.py` | Compares results on random files and changed copies against OpenSSL 3.5 or newer using the Minisign message format. Skips when that version is unavailable. |
| `test_minisign.py` | Checks files signed by minisign 2. Skips when minisign 2 is unavailable. |
| `test_add.py` | Checks that `add.sh` adds and updates the checker, changes the key and preserves the rest of the installer. In seven script patterns, its two printed lines install only the signed file. The tests check the line count against the README. |
| `test_docs.py` | Runs commands copied from the guides to make sure the signed file installs and a modified file fails. Skips when minisign 2 is unavailable. |
| `small.sh` | Runs the main checks on minimal systems such as `busybox` and Alpine. |

GitHub runs all of this on macOS and Linux for each change. It gets minisign with `get-minisign.sh`, and it checks that download with `check.sh`.

## Where the samples come from

- `signed/` holds two tiny programs and their signatures. We made them once with minisign 2.0.1 (`make_signed.py`). The secret key is gone, so only the public key is here.
- `nist.json.gz` and `nist-2.json.gz` hold the NIST cases. `python3 -m tests.make_nist` downloads the originals and compares them with these files.

## See a test catch a mistake

Copy `check.sh`, make a deliberate error in the copy and point the tests at it.

```
cp check.sh /tmp/broken.sh
PQ_CHECK=/tmp/broken.sh python3 -m unittest
```

For example, change `exit 3; exit 4` to `exit 3; exit 3`. Then the last code no longer matters, and `test_changed_file` fails.

## Cryptographic review and key storage

The tests cover the checker’s behavior. Cryptographic review and the signer’s private key storage need separate checks.
