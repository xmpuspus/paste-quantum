# Security

If you find a way to make `check.sh` print GOOD for a file that the owner did not sign, report it in private first. Use **Report a vulnerability** on the [Security tab](https://github.com/xmpuspus/paste-quantum/security).

Send the file, the signature, the public key, your system and your shell. A command that shows the problem is best.

For anything else, open a normal issue.

## What the check promises

`pq_check` returns 0 only when a key in your list signed this file with this name. It returns 1 for BAD and 2 for STOP. If the system ends the check early, it returns another number. An install script must use the file only after a 0.

## Who can still get around it

| Attacker | Result |
|---|---|
| Can swap files on the release page, on a mirror or on the way | The check stops the fake |
| Can also change your install script | They can remove the check |
| Has a secret key from your list | The check says GOOD to what they sign |
| Decides which version your script asks for | They can offer an old release that you signed |
| Can already run programs as the user | They can replace `awk` or `sha256sum`, and they do not need a fake download |

## What it is built on

- The signature is SLH-DSA-SHA2-128s from [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final). NIST puts it in security category 1.
- [minisign](https://github.com/jedisct1/minisign) 2 makes the keys and the signatures. This project does not contain its own signing code.
- minisign signs the SHA-256 fingerprint of the file, and a comment that holds the file name. So the check also relies on this: nobody can make two files with the same fingerprint.
- The check does not use a secret, so its running time cannot leak one.
- A cryptographer has not reviewed it yet.
- It is not a FIPS-validated module, and it is not on the NSA's CNSA 2.0 list. [The page for companies](docs/companies.md) has more.

## Sign in a folder that only you can change

minisign writes `FILE.minisig2` next to your file. If somebody put a link with that name there, minisign follows it and can overwrite another file, such as your secret key. We saw this with version 2.0.1. So do not sign in a shared folder, or in a folder that you unpacked from somebody else.

## Which versions get fixes

We fix the newest version only. To renew the check in your script, run `sh paste-quantum/add.sh install.sh` with the newest version.
