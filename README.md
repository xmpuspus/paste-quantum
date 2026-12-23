# paste-quantum

**Post-quantum security that you can paste.**

90 lines of shell for your install script. If somebody swaps your download for a fake, the install stops. Your users do not install anything extra.

![A real install says GOOD and prints a cat. Then somebody swaps the file on the release page, and the same install says BAD and stops.](assets/hero.gif)

See it on your own computer. This does not install anything, and you can [read it first](try.sh):

```sh
curl -fsSL https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/try.sh | sh
```

## An attacker swapped a real download in October

OVHcloud, a cloud company, makes a command-line tool. On 19 October 2026, somebody used a stolen account to swap its downloads for a fake. The fake was up for an hour and a half, with about 250 downloads. It was made to steal passwords, and data from tools such as Cursor and Claude. The install script did not check the file, so it installed the fake like any other version. [OVHcloud's own report](https://github.com/ovh/ovhcloud-cli/security/advisories/GHSA-862f-55f5-vmvw) has the details.

A signature closes that gap. You sign each release with a secret key that stays on your computer. Your install script has the matching public key, and it refuses a file that you did not sign.

## You add it in three steps

![Three commands: make a key, add the check to the install script, sign a release.](assets/steps.gif)

```sh
git clone https://github.com/xmpuspus/paste-quantum && cd paste-quantum

sh sign.sh new                     # once: make your key
sh sign.sh add path/to/install.sh  # once: put the check into your install script
sh sign.sh myapp-1.0.0.tar.gz      # each release: makes myapp-1.0.0.tar.gz.sig
```

Upload the `.sig` file next to your release. Then find the line in your script that downloads the file, and add two lines after it:

```sh
curl -fsSL "$url.sig" -o "$file.sig"
pq_check "$PQ_OWNER" "$file" "$file.sig" || exit 1
```

The signature also covers the file name. Keep the version in the name, so that an old release cannot pose as a new one.

You need OpenSSL 3.5 or newer to sign. Your users do not need it to check. Here is [a finished script](example/install.sh), and [the same script before](example/install-without-check.sh).

## Fingerprints do all the work

![A file's fingerprint picks 14 numbers. They climb to one last code, and it equals the key. After one changed letter, the last code is different.](assets/how-it-works.gif)

"Post-quantum" means that it is designed to hold even against a large quantum computer. That sounds like hard math. Here it is one idea, used about 2,100 times.

A fingerprint is a short code for a file. Change one letter, and the code is completely different. Your computer can already make one, with a tool called `sha256sum` or `shasum`.

The signature holds a few secret numbers that only the owner could give away. The script fingerprints them again and again until one code is left. If that code equals the owner's public key, the file is real.

[Read how it works](docs/how-it-works.md). It takes three minutes, and you do not need to know any math.

## It runs on an almost empty computer

![In a tiny Linux box, the network is off and the usual signing tools are missing. The check says GOOD for the real file and BAD for the fake.](assets/empty-box.gif)

It needs `sh` and the basic tools that come with macOS and nearly every Linux system. It takes about a second.

## It stops a swapped file, and it cannot stop everything

| What happens | Does the check stop it? |
|---|---|
| Somebody swaps the file on your release page or on a mirror | Yes |
| The download breaks or changes on the way | Yes |
| Somebody offers an old release under a new name | Yes, if the version is in the file name |
| Your script looks up "the latest version", and a thief sends the old number | No |
| Somebody can also change your install script | No. They can remove the check |
| Somebody steals your secret key and its password | No |
| People click a download link in a browser | No. The check never runs |

On GitHub, one stolen login can often change both the release and the script. The check is strongest when the script and the download are in different places. It also helps people who already have your script.

## None of 40 well-known install scripts checks a signature

We read the install scripts of 40 popular developer tools on 23 December 2026. None of them checks a signature on the program that it installs. Of the 40, 13 compare a checksum and 13 use neither. The other 14 give the job to npm, git or a similar tool. [See the list and how we counted](docs/survey.md).

This does not mean that those projects are unsafe. It shows how rare this check is today.

## You can test it yourself

- All 94 official test cases for this signature type give the right answer. They come from NIST, the US agency that writes [the standard](https://csrc.nist.gov/pubs/fips/205/final).
- We also check random files with OpenSSL. It gives the same answer as this script each time.
- The tests run on macOS, Ubuntu, Debian, Fedora, Alpine and busybox.

```sh
python3 -m unittest discover tests
```

**A cryptographer has not reviewed this yet.**
If you are one, [open an issue](https://github.com/xmpuspus/paste-quantum/issues).

Until then, treat it as an extra lock and keep the ones you have.

## Questions

**Why not GPG, minisign or cosign?** They are good tools, and they do more. But your users must install them first. This check is for people who have not.

**Does this make my app safe from quantum computers?** No. It guards one thing: the file that your install script downloads.

**Do I need to worry about quantum computers today?** Not for this. As far as the public knows, they are still too small to break today's signatures. This check is useful now because it runs with the basic tools of the computer. It is also built for later.

**Can I check a signature without your script?** Yes. OpenSSL gives the same answer. [tests/README.md](tests/README.md) shows the command.

**What if I lose my secret key?** Make a new one, and put the new public key in your install script.

**Can I load `check.sh` instead of pasting it?** No, paste it. The last line of that file runs the check, so loading it with `.` can end your script.

## License

[MIT](LICENSE). Paste it anywhere.
