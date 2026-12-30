# Report an incorrect signature check

If Paste returns GOOD for a file the key holder didn't sign, report it privately. Select **Report a vulnerability** on the [Security tab](https://github.com/xmpuspus/paste-quantum/security).

Include the file, signature, public key, operating system, shell and command that produced the result. Never send a private key. Open a regular issue for other problems.

## Install only on exit code 0

`pq_check` returns 0 when a trusted key signed the file and its expected name. BAD returns 1. STOP returns 2. An interrupted check can return another code. Stop the installer on any nonzero exit.

## What the installer must trust

| If someone can change… | Effect |
|---|---|
| The download on a release page, mirror or network | Paste rejects a replacement that lacks a matching signature. |
| The installer | They can remove the check or replace the public key. |
| The files a trusted key signs | Paste accepts files signed with that key, even if someone stole it. |
| The requested version | They can supply an older signed release. |
| Programs that run as the installing user | They can replace tools such as `awk` or `sha256sum`. |

## Signature format and review status

Paste checks SLH-DSA-SHA2-128s signatures as defined in [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final). NIST places this parameter set in security category 1.

[Minisign 2](https://github.com/jedisct1/minisign) generates keys and signs files. It signs the SHA-256 digest and a comment that includes the filename. The check depends on SHA-256 collision resistance. Paste uses only public inputs, so the timing of the check cannot reveal a signing key.

An independent cryptographer has yet to review Paste. Paste is not a FIPS-validated module. It does not appear on the NSA's CNSA 2.0 list. See [deployment considerations](https://github.com/xmpuspus/paste-quantum/blob/v0.4.0/docs/companies.md).

## Sign releases in a private directory

Minisign writes `FILE.minisig2` next to the file. In our test, Minisign 2.0.1 followed an existing symlink at that path. It can overwrite the target, including a private key.

Use a directory that only you can change. Avoid shared directories and directories from someone else's archive.

## Supported versions

Only the latest release receives fixes. From that checkout, run `sh add.sh path/to/install.sh` to update the check in your installer.
