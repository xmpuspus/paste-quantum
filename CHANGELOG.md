# Changelog

## 0.4.0

- Run `sh try.sh` offline from the checkout or the release archive.
- Check the archive against GitHub's release and build records before extraction.
- Test the signed Peek upgrades with both versions of Paste. See the release guide.
- The verifier has a new version label. Existing public keys and signatures still work.

## 0.3.1

- Test installers with their own shell flags. Try a different archive that still opens.
- The installer update stops on shell syntax errors in the list helper. The archive example checks for a regular file.
- The draft check reports when a folder denies access. The Minisign demo also works with `sha256sum`.
- The full macOS job now has 40 minutes. You can still use your existing signatures.

## 0.3.0

- Run `python3 rehearse.py` to test a copy of your installer with a temporary key and local downloads.
- Use `sh add.sh --sums` for a signed checksum list. Use `sh sums.sh` to check the files in a draft before publication.
- You can check a real Minisign download without opening it. See the [release guide](docs/release.md).
- The default check has a new version label. Your public keys and signatures still work.

- `add.sh` reminds you if a check in your script does not have an `exit` after it.

## 0.2.1

Your keys, signatures and pasted copies from 0.2.0 still work. To get the new color, run `add.sh` again. Until then, `add.sh --same` says that your copy is another version.

- A new recipe checks your published files every hour, and tells you when somebody swaps one.
- `add.sh` now tells you when an older minisign made your key.
- A new page shows [what could have helped in 20 real attacks](docs/attacks.md). Often, that is not a signature.
- STOP was hard to read on a white window, so it has another color.
- The log line for audits had an empty checksum on small Linux systems. If you copied it, copy it again.

## 0.2.0

You now sign with minisign 2, and the check reads its signatures. Signatures and keys from 0.1.0 do not work any more. To change from 0.1.0:

1. Make a new key with `minisign -G`.
2. Run `sh paste-quantum/add.sh path/to/your/install.sh minisign2.pub`.
3. In your script, change the two lines after the download to the ones that `add.sh` prints.
4. Sign your current releases again with `minisign -Sm`, and upload the `.minisig2` files.
5. Publish the new install script. If you publish it before step 4, installs stop.

What changed:

- `add.sh` replaces `sign.sh`. It adds the check, renews an old copy and changes the key.
- `add.sh --same` tells your CI if a copy is old, or if somebody edited it.
- A planted link could make `sign.sh` overwrite your secret key. We removed `sign.sh`.
- The check accepts more than one public key.
- The two lines that you paste now delete the download if the check does not say GOOD.
- They also delete it if the signature is missing.
- So the fake stays out even if those lines are inside `( )`, `$( )`, a pipe or a background job.
- All answers go to standard error, so they do not mix with what your script prints.
- A web page in place of the signature now gets STOP, and not BAD.
- A tool that does nothing now gets STOP. So does a file that the check cannot read.
- The tests use 42 more official cases, 136 in total.
- The tests also compare the answers with the real minisign, and run the commands in the documentation.
- New pages: [recipes](docs/recipes.md) and [a page for companies](docs/companies.md).

## 0.1.0

The first version.
