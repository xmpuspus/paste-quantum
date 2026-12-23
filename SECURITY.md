# Security

If you find a way to make `check.sh` print GOOD for a file that the owner did not sign, report it in private first. Use **Report a vulnerability** on the [Security tab](https://github.com/xmpuspus/paste-quantum/security).

Send the file, the signature, the public key, your system and your shell. A command that shows the problem is best.

For anything else, open a normal issue.

## What the check promises

`pq_check` returns 0 only when the signature fits the file, the file name and the public key. It returns 1 for BAD and 2 for STOP. If the system ends the check early, it returns another number. An install script must use the file only after a 0.

The README lists what the check cannot stop.

## What it is built on

- The signature is SLH-DSA-SHA2-128s from [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final). The file name goes in the standard's context field.
- OpenSSL makes the keys and the signatures. This project does not contain its own signing code.
- The check does not use a secret, so its running time cannot leak one.
- No cryptographer has reviewed it yet.
