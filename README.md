# paste-quantum

**A post-quantum check that you can paste.**

Paste 90 lines of shell into your install script. If somebody swaps your download for a fake, the install stops. Your users do not install anything extra.

See it on your own computer. This does not install anything, and you can [read it first](try.sh):

```sh
curl -fsSL https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/try.sh | sh
```

![A real install says GOOD and prints a cat. Then somebody swaps the file on the release page, and the same install says BAD and stops.](assets/hero.gif)

## An attacker swapped a real download in October

OVHcloud, a cloud company, makes a command-line tool. On 19 October 2026, somebody used a stolen account to swap its downloads for a fake. The fake was up for an hour and a half, with about 250 downloads. It was made to steal secrets, such as cloud keys and the saved data of AI coding tools like Cursor and Claude.

The attacker changed the downloads and left the install script alone. [That script](https://github.com/ovh/ovhcloud-cli/blob/ef5296f4308f73e11bcd9d5303e536177ee6b1c2/install.sh) did not check the file, so it installed the fake. [OVHcloud's own report](https://github.com/ovh/ovhcloud-cli/security/advisories/GHSA-862f-55f5-vmvw) has the details.

With a signature, the script can refuse the fake. You sign each release with a secret key that stays on your computer. Your install script has the matching public key, and it stops if the file and the signature do not match.

## You add it in three steps

Signing needs OpenSSL 3.5 or newer. On a Mac, run `brew install openssl`. Your users do not need it.

**1. Make your key. You do this once.**

```sh
git clone https://github.com/xmpuspus/paste-quantum
cd paste-quantum
sh sign.sh new
```

You choose a password. Your secret key goes into `~/.paste-quantum/secret.pem`. Keep a copy of that file and its password in a safe place, such as a password manager. Never put it on GitHub.

**2. Add the check to your install script. You do this once.**

```sh
sh sign.sh add path/to/your/install.sh
```

This puts your public key and the 90 lines at the top of your script. They do nothing until you call them. Find the line that downloads your file, and add two lines after it:

```sh
curl -fsSL "$url" -o "$file"            # you have this line already
curl -fsSL "$url.sig" -o "$file.sig"    # new: get the signature
pq_check "$PQ_OWNER" "$file" "$file.sig" "${url##*/}" || exit 1    # new: stop if it is a fake
```

- `$url` is the address of your download, and `$file` is the place where you save it. Use your own names.
- `PQ_OWNER` is your public key. Step 2 already set it.
- `${url##*/}` is the last part of the address, for example `myapp-1.0.0.tar.gz`. The signature covers this name too. If your address ends in something like `?download=1`, write the file name there yourself.

Check the file before anything opens it. If the same line downloads and unpacks, for example with `| tar` or `&& tar`, split it into two lines. The check goes between them.

Put the two lines where `exit 1` ends the whole script. Inside `( )`, `$( )` or a pipe, it ends only that part, and the install goes on.

**3. Sign each release.**

```sh
sh sign.sh path/to/myapp-1.0.0.tar.gz
```

This writes `myapp-1.0.0.tar.gz.sig` next to your file. Upload both files to the same GitHub release.

Put the version in the file name. Then nobody can rename an old release to make it look new.

Sign on your own computer, and not in GitHub Actions. If GitHub has your secret key, a stolen GitHub login can use it.

**Then test it once.** Make a copy of your install script, and change one character of `PQ_OWNER` in the copy. Run the copy. It must say BAD or STOP, and it must not install anything.

Here is [a finished script](example/install.sh), and [the same script before](example/install-without-check.sh).

![The three commands: make a key, add the check to the install script, sign a release.](assets/steps.gif)

## It stops a swapped file, and it cannot stop everything

| What happens | Does the check stop it? |
|---|---|
| Somebody swaps the file on your release page or on a mirror | Yes |
| The download breaks or changes on the way | Yes |
| Somebody renames an old release to look new | Yes, if the version is in the file name |
| Your script looks up "the latest version", and a thief answers with an old one | No |
| Somebody can also change your install script | No. They can remove the check |
| Somebody steals your secret key and its password | No |
| People click a download link in a browser | No. The check never runs |

On GitHub, one stolen login can often change both the release and the script. The check is strongest when the script and the download are in different places. It also helps people who already have your script.

## It uses fingerprints instead of hard math

![A file's fingerprint picks 14 numbers. They climb to one last code, and it equals the key. After one changed letter, the last code is different.](assets/how-it-works.gif)

"Post-quantum" means that it is designed to stay safe even from a large quantum computer. That sounds like hard math. Here it is one idea, used about 2,100 times.

A fingerprint is a short code for a file. Change one letter, and the code is completely different. Your computer can already make one, with a tool called `sha256sum` or `shasum`.

The signature holds a few numbers that only the owner can produce. The script fingerprints them again and again until one code is left. If that code fits the owner's public key, the owner signed this file. [Here is the whole idea in three minutes](docs/how-it-works.md).

## It runs on an almost empty computer

![In a tiny Linux box, the network is off and the usual signing tools are missing. The check says GOOD for the real file and BAD for the fake.](assets/empty-box.gif)

It needs `sh` and the basic tools that come with macOS and nearly every Linux system. It takes a second or two. It does not run on Windows without a Linux shell.

## None of 40 well-known install scripts checks a signature

We read the install scripts of 40 popular developer tools on 23 December 2026. None of them checks a signature on the program that it installs. Of the 40, 13 compare a checksum and 13 use neither. The other 14 let npm, git or a similar tool do the download.

That does not make those projects unsafe. It shows how rare this check is. [See the list and how we counted](docs/survey.md).

## You can test it yourself

- The math gives the right answer for all 94 official test cases of this signature type. They come from NIST, the US agency that writes [the standard](https://csrc.nist.gov/pubs/fips/205/final).
- OpenSSL signs random files in our tests, and it gives the same answer as this script for each one.
- The tests run on macOS, Ubuntu, Debian, Fedora, Alpine and busybox. [Here is what each one proves](tests/README.md).

```sh
python3 -m unittest
```

**A cryptographer has not reviewed this yet.**
If you are one, [open an issue](https://github.com/xmpuspus/paste-quantum/issues).

Until then, treat it as an extra lock and keep the ones you have.

## Questions

**Why not GPG, minisign or cosign?** They are good tools, and they do more. But many computers do not have them. This check is for those computers.

**Why not `ssh-keygen`?** It can check signatures too, and macOS has it. If all your users have it, it is a good choice. Small Linux systems often do not, and its usual keys are not post-quantum.

**Does this make my app safe from quantum computers?** No. It guards one thing: the file that your install script downloads. The script itself still arrives over HTTPS, which uses older signatures. One day, a large quantum computer could fake the script and remove the check.

**Do I need to worry about quantum computers today?** Not for this. As far as the public knows, they are still too small to break today's signatures. This check is useful now because it runs with the basic tools of the computer. It is also designed for the day when quantum computers are bigger.

**Can I check a signature without your script?** Yes. OpenSSL 3.5 or newer can check the same signatures, and [this test](tests/test_openssl.py) does it.

**What if I lose my secret key?** Make a new one, and put the new public key in your install script.

**Can I load `check.sh` instead of pasting it?** No, paste it. The last line of that file runs the check, so loading it with `.` can end your script.

## License

[MIT](LICENSE). Paste it anywhere.
