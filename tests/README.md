# The tests try to fool the check

`check.sh` answers one question: did the owner of this key sign this file? The tests give it honest files, changed files and odd input, and look at the answer. It must never say GOOD to a file that the owner did not sign.

## Run them

From the main folder of the repo:

```
python3 -m unittest
```

You need Python 3.9 or newer and nothing else. The tests take about a minute. Each one works in its own temporary folder and removes it at the end.

On a small system without Python, run the short version:

```
sh tests/small.sh
```

## What each file proves

| File | What it proves |
|---|---|
| `test_check.py` | Changed files, changed signatures, wrong keys and old releases with a new name all get BAD. If something is missing or broken, the answer is STOP. The check also works when you paste it into your own script. |
| `test_nist.py` | The math is right. NIST, the US standards office that published this type of signature, also publishes 94 test signatures with the right answer for each one. We give the same 94 answers. 19 cases run through `check.sh` as it is. The other 75 use forms of this signature that `check.sh` does not accept, so they run through a copy with one changed line. |
| `test_openssl.py` | OpenSSL agrees with us. It signs random files, and then both tools check the same good and broken copies. This one needs OpenSSL 3.5 or newer, and is skipped without it. |
| `test_sign.py` | The owner's side works. `sign.sh` makes a key, signs files and adds the check without harming your script. The example stops the fake. The README says the right number of lines. |
| `small.sh` | The main checks also pass on very small systems, such as `busybox` and Alpine. |

GitHub runs all of this on macOS and Linux for each change.

## Where the samples come from

- `signed/` holds two tiny programs and their signatures. We made them once with OpenSSL (`make_signed.py`). The secret key is gone, so only the public key is here.
- `nist.json.gz` holds the NIST cases. `python3 -m tests.make_nist` downloads the originals and compares them with this file.

## See a test catch a mistake

Copy `check.sh`, break something in the copy, and point the tests at it:

```
cp check.sh /tmp/broken.sh
PQ_CHECK=/tmp/broken.sh python3 -m unittest
```

For example, change `cat <"$file"` to `cat "$file"`. Then `test_name_that_looks_like_an_option` fails, because a file named `-` now makes `cat` read something else.

## What the tests do not prove

They do not replace a review by a cryptographer. They also say nothing about how safely the owner keeps the secret key.
