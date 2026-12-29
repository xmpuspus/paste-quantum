# paste-quantum

**A post-quantum check that you can paste.**

Paste 114 lines of shell into your install script. If somebody swaps your download for a fake, the install stops. You sign with [minisign](https://jedisct1.github.io/minisign/). Your users do not install anything extra.

See it on your own computer. This does not install anything, and you can [read it first](try.sh):

```sh
curl -fsSL https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/try.sh | sh
```

![A real install says GOOD and prints a cat. Then somebody swaps the file on the release page, and the same install says BAD and stops.](assets/hero.gif)

## Try a real release or test your installer

From a trusted copy of this repo, check a Minisign 2 download without running it. The script checks the signature and a pinned checksum.

```sh
sh tests/get-minisign.sh "$(mktemp -d)" --verify-only
```

Maintainers can test an installer before a release. With Python 3.9 or newer and Minisign 2, try the example in a disposable job.

```sh
python3 rehearse.py example/install.sh example/release/tinycat-1.0.0 TINYCAT_URL TINYCAT_BIN tinycat
```

The test installs the signed file, then checks that three failed installs leave the earlier file in place. It runs the installer, so use only scripts you trust.

For several platforms, [sign one checksum list, check a draft or approve tools for your team](docs/release.md). The optional `sh add.sh --sums` puts the list check into your installer.

## An attacker swapped a real download in October

OVHcloud, a cloud company, makes a command-line tool. On 19 October 2026, somebody used a stolen account to swap its downloads for a fake. The fake was up for an hour and a half, with about 250 downloads. It was made to steal secrets, such as cloud keys and the saved data of AI coding tools like Cursor and Claude.

The attacker changed the downloads and left the install script alone. [That script](https://github.com/ovh/ovhcloud-cli/blob/ef5296f4308f73e11bcd9d5303e536177ee6b1c2/install.sh) did not check the file, so it installed the fake. [OVHcloud's own report](https://github.com/ovh/ovhcloud-cli/security/advisories/GHSA-862f-55f5-vmvw) has the details.

With a signature, the script can refuse the fake. You sign each release with a secret key that stays on your computer. Your install script has the matching public key, and it stops if the file and the signature do not match.

## You add it in three steps

Signing needs minisign 2 or newer. On a Mac, run `brew install minisign`. For Linux and Windows, get it from [its release page](https://github.com/jedisct1/minisign/releases). Your users do not need it.

**1. Make your key. You do this once.**

```sh
minisign -G
```

You choose a password. Your secret key goes into `~/.minisign/minisign2.key`. Keep a copy of that file and its password in a safe place, such as a password manager. Never put it on GitHub. Your public key goes into `minisign2.pub`, in the folder where you are.

**2. Add the check to your install script. You do this once.**

```sh
git clone https://github.com/xmpuspus/paste-quantum
sh paste-quantum/add.sh path/to/your/install.sh minisign2.pub
```

This puts your public key and the 114 lines at the top of your script. They do nothing until you call them. Find the line that downloads your file, and add two lines after it:

```sh
# You have this line already. The two new lines get the signature, and stop if the file is a fake.
curl -fsSL "$url" -o "$file"
{ curl -fsSL "$url.minisig2" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
```

- `$url` is the address of your download, and `$file` is the place where you save it. Use your own names.
- `PQ_OWNER` is your public key. Step 2 already set it.
- `${url##*/}` is the last part of the address, for example `myapp-1.0.0-linux.tar.gz`. The signature covers this name too.

Check the file before anything opens it, and before you remove an old version. Try to keep the lines out of `( )`, `$( )` and pipes. There, a BAD still deletes the fake, but `exit 1` ends only that part, and the rest of your script runs on.

Does your script use `| tar`, `wget` or many files? [Copy a recipe for it](docs/recipes.md).

**3. Sign each release.**

```sh
minisign -Sm myapp-1.0.0-linux.tar.gz myapp-1.0.0-mac.tar.gz
```

This writes a `.minisig2` file next to each file. Upload all of them to the same release. If GitHub Actions makes your release, let it make a draft. Then add the `.minisig2` files and publish. While a signature is missing, installs stop.

Put your project, the version and the system in the file name. Then nobody can pass off an old release, or the file of your other project, as this one.

Sign the file that you built. If GitHub built it, compare its checksum with the build log first.

**Then test it once.** Make a copy of your install script, and change the last letter of `PQ_OWNER` in the copy. Run the copy. It must say BAD, and it must not install anything.

Here is [a finished script](example/install.sh), and [the same script before](example/install-without-check.sh).

![The three commands: make a key, add the check to the install script, sign a release.](assets/steps.gif)

## It stops a swapped file, and it cannot stop everything

| What happens | Does the check stop it? |
|---|---|
| Somebody swaps the file on your release page or on a mirror | Yes |
| The download breaks or changes on the way | Yes |
| Somebody renames an old release to look new | Yes, if the version is in the file name |
| Your script looks up "the latest version", and a thief answers with an old one | No. Write the version in the script |
| Somebody can also change your install script | No. They can remove the check |
| Somebody steals your secret key and its password | No |
| People click a download link in a browser | No. The check never runs |

On GitHub, one stolen login can often change both the release and the script. The check is strongest when the script and the download are in different places. It also helps people who already have your script.

## It says GOOD, BAD or STOP

| Answer | What it means | Exit code |
|---|---|---|
| GOOD | The owner of the key signed this file, with this name. | 0 |
| BAD | The file, its name or the signature is not what the owner signed. Do not use the file. | 1 |
| STOP | The script could not check. For example, the signature is missing, or the server sent a web page. | 2 |

Use the file only after GOOD. All answers go to standard error, so they do not mix with what your script prints. These codes come from `check.sh` and `pq_check`. The two lines that you paste end your script with 1 in every bad case.

## You can also check somebody else's download

You do not have to own the project. If it signs with minisign 2, put its public key into your own script, Dockerfile or CI job. This is the strongest way to use the check, because an attacker there cannot change your copy of the key.

```sh
sh check.sh "THE_PUBLIC_KEY" tool-1.4.0.tar.gz
```

[The recipes](docs/recipes.md) have a Dockerfile and a CI job. For keys, audits and rules at work, read [the page for companies](docs/companies.md).

## It uses fingerprints instead of hard math

![A file's fingerprint picks 14 numbers. They climb to one last code, and it equals the key. After one changed letter, the last code is different.](assets/how-it-works.gif)

"Post-quantum" means that it is designed to stay safe even from a large quantum computer. That sounds like hard math. Here it is one idea, used about 2,100 times.

A fingerprint is a short code for a file. Change one letter, and the code is completely different. Your computer can already make one, with a tool called `sha256sum` or `shasum`.

The signature holds a few numbers that only the owner can produce. The script fingerprints them again and again until one code is left. If that code fits the owner's public key, the owner signed this file. [Here is the whole idea in three minutes](docs/how-it-works.md).

## It runs on an almost empty computer

![In a tiny Linux box, the network is off and the usual signing tools are missing. The check says GOOD for the real file and BAD for the fake.](assets/empty-box.gif)

It needs `sh` and the basic tools that come with macOS and nearly every Linux system. It takes less than half a second on Linux and about a second on a Mac. It does not run on Windows without a Linux shell.

## None of 40 well-known install scripts checks a signature

We read the install scripts of 40 popular developer tools on 23 December 2026. None of them checks a signature on the program that it installs. Of the 40, 13 compare a checksum and 13 use neither. The other 14 let npm, git or a similar tool do the download.

That does not make those projects unsafe. It shows how rare this check is. [See the list and how we counted](docs/survey.md).

## You can test it yourself

- The check accepts and refuses the right ones in all 136 official test cases of this signature type. They come from NIST, the US agency that writes [the standard](https://csrc.nist.gov/pubs/fips/205/final).
- NIST did not approve this project. This is our own test run.
- OpenSSL and minisign sign files in our tests, and both give the same answers as this script.
- The tests run on macOS, Ubuntu, Debian, Fedora, Alpine and busybox. [Here is what each one proves](tests/README.md).

```sh
python3 -m unittest
```

**A cryptographer has not reviewed this yet.**
If you are one, [open an issue](https://github.com/xmpuspus/paste-quantum/issues).

Until then, treat it as an extra lock and keep the ones you have.

## Questions

**Why not let users run minisign?** If they all have minisign 2, do that. It checks the same signatures. Most computers do not have it. An install script then has to skip the check, or ask people to install something first.

**Why not GPG or cosign?** They are good tools, and they do more. But macOS and Alpine have neither, and small Linux images often have only a part of GPG. So an install script cannot count on them. For container images, and for CI jobs that have GitHub's `gh` tool, [other tools fit better](docs/companies.md).

**Why not `ssh-keygen`?** It can check signatures too, and macOS has it. If all your users have it, it is a good choice. Small Linux systems often do not, and its usual keys are not post-quantum.

**Does this stop hackers?** It stops one kind of attack: somebody swaps the file that your users download. We looked at 20 real attacks from 2024 to 2026. A signature could have helped in 5 of them, and maybe in 3 more. Those are other places for a signature, such as packages and bank details. Several of the others began with a stolen password, and there a second step at login helps more. [See all 20, and what could have helped](docs/attacks.md).

**Does this make my app safe from quantum computers?** No. It guards one thing: the file that your install script downloads. The script itself still arrives over HTTPS, which uses older signatures. One day, a large quantum computer could fake the script and remove the check.

**What about my connections?** Somebody can record them today and open them later. The sister project [peek-quantum](https://github.com/xmpuspus/peek-quantum) finds the ones at risk.

**Do I need to worry about quantum computers today?** Not for this. As far as the public knows, they are still too small to break today's signatures. This check is useful now because it runs with the basic tools of the computer. It is also designed for the day when quantum computers are bigger.

**What if I lose my key, or somebody steals it?** Make a new key, and sign your current releases again with it. Then run `add.sh` again with the new public key. After a theft, do it the same day. [Here are all the steps](docs/companies.md#you-can-change-a-key-without-breaking-installs).

**How do I update the check later?** Get the new version of this project. Then run `sh paste-quantum/add.sh path/to/your/install.sh`. It replaces the old lines and keeps your key. Version 0.1.0 used another kind of key, so from there, [follow the changelog](CHANGELOG.md).

**Can I load `check.sh` instead of pasting it?** No, paste it, or run it with `sh check.sh`. The last line of that file runs the check, so loading it with `.` can end your script.

## License

[MIT](LICENSE). Paste it anywhere.
