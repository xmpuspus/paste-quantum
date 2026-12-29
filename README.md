# paste-quantum

## Can you trust this download?

**Someone added one byte to a copy of uv. Would your installer still run it?**

Paste checks a download against a signature from a key you trust. Put the check in your install script, before it opens the file. Your users need only a shell and basic tools.

![A terminal checks uv and ripgrep. Both pass. The user adds one byte to uv and checks again. Only uv fails.](assets/hero.gif)

We copied the official [uv 0.14.0](https://github.com/astral-sh/uv/releases/tag/0.14.0) and [ripgrep 16.0.0](https://github.com/BurntSushi/ripgrep/releases/tag/16.0.0) archives into a local mirror. We checked their published checksums and signed the list with a temporary key. Neither project signed it.

[Try the demo](#try-it) · [Protect your installer](#you-add-it-in-three-steps) · [Check a release](docs/release.md) · [Understand the limits](#what-the-signature-proves)

## Try it

From a copy of this repo you trust, run the two commands below. The first checks the real [Minisign 2](https://github.com/jedisct1/minisign/releases/tag/2.0.1) archive for your system. The second downloads and runs the checker from `main` on a sample file. Neither command installs the download.

```sh
sh tests/get-minisign.sh "$(mktemp -d)" --verify-only
sh try.sh
```

To repeat the recording, install Minisign 2 and run `sh demo/mirror.sh`. The demo downloads both archives and signs a list. It changes only the local uv copy. It never extracts or runs either archive.

### Check a file you already have

Get the publisher's Minisign 2 public key through a channel you trust. Put the matching `.minisig2` file beside your download.

```sh
sh check.sh "$PUBLIC_KEY" tool-1.4.0.tar.gz
```

| Answer | What it means | What to do |
|---|---|---|
| **GOOD** · 0 | The signature matches the key, file and expected name. | Continue with your other checks. |
| **BAD** · 1 | The signature or file differs from what you expect. | Stop the install. |
| **STOP** · 2 | Paste lacks the information or tools to decide. | Fix the problem and try again. |

The result goes to standard error. In a script, continue only after exit code 0.

## You add it in three steps

### 1. Create your signing key

Run this once on the machine where you sign releases. Use [Minisign 2](https://github.com/jedisct1/minisign/releases) or newer.

```sh
minisign -G
```

Back up the secret key and its password separately. Keep both out of your repo. Give users the public key in `minisign2.pub`.

### 2. Check the download before you open it

```sh
git clone https://github.com/xmpuspus/paste-quantum
sh paste-quantum/add.sh path/to/your/install.sh minisign2.pub
```

This adds your public key and 114 lines of shell code.

Call the check before you extract or replace the file. Use a private temporary folder.

```sh
curl -fsSL "$url" -o "$file" || exit 1
{ curl -fsSL "$url.minisig2" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
```

Here `$url` ends in the expected file name. The last argument checks the file name, including the version. Keep the check in the main script. Inside a pipeline or subshell, `exit` can leave the rest of your installer running.

Compare the [original installer](example/install-without-check.sh) with the [working example](example/install.sh). For wget, archives and build jobs, use the [recipes](docs/recipes.md).

### 3. Sign the files you ship

Check the build output first. Include the project, version and platform in each file name.

```sh
minisign -Sm myapp-1.0.0-linux.tar.gz myapp-1.0.0-mac.tar.gz
```

Upload each file and its `.minisig2` signature to the draft. Publish them together.

![A maintainer creates a key, adds the check to an installer and signs a file.](assets/steps.gif)

## What happens if an update fails?

Try a fresh install and an upgrade in a disposable job with Python 3.9 or newer and Minisign 2.

```sh
python3 rehearse.py example/install.sh example/release/tinycat-1.0.0 TINYCAT_URL TINYCAT_BIN tinycat
```

The rehearsal runs a copy of the installer against local downloads. A good file must install. A changed file, a missing signature and a different signed name must all fail. After a failed upgrade, the old file must stay intact and executable.

Use only installers you trust. The rehearsal runs them with your permissions. Keep release credentials out of the job.

| If you need to… | Start here |
|---|---|
| Sign a release for several platforms | [Sign one list and check every file](docs/release.md#sign-one-list-for-several-platforms) |
| Approve tools for your team | [Set up a mirror](docs/release.md#approve-tools-for-an-internal-mirror) |
| Test the installer that users run | [Try your own archive and shell flags](docs/release.md#test-your-installer-in-ci) |
| Update an existing check | Run `sh add.sh path/to/install.sh`. Use `--same` to compare the copies. |
| Replace a signing key | [Plan the change](docs/companies.md#you-can-change-a-key-without-breaking-installs) |

## What the signature proves

A checksum next to a download can change with it. A signed checksum list lets you check the files with a public key you already have.

That trust starts with the key and the installer. If someone can replace both the file and your installer, they can remove the check. A stolen signing key also breaks that trust. A valid signature alone cannot tell you whether the software is safe or current. Choose the version independently.

The demo checks a mirror's approval. A publisher's signature answers a different question. For a real example, [Peek](https://github.com/xmpuspus/peek-quantum/blob/main/docs/upgrade.md) signs one list for its shell script and desktop bundle.

### Why post-quantum signatures?

Minisign 2 uses a signature designed to withstand future quantum computers. The shell check uses tools such as `awk` and `sha256sum` or `shasum`. Users can check files offline on macOS and Linux. [See how a signature works](docs/how-it-works.md).

![A small Linux container checks a real file and rejects a changed copy with networking off.](assets/empty-box.gif)

### How we checked Paste

Our tests include 136 official [NIST](https://csrc.nist.gov/pubs/fips/205/final) cases for this signature type. We also compare answers with OpenSSL and Minisign. Run `python3 -m unittest` or read the [test guide](tests/README.md).

NIST has not approved this project. An independent cryptographer has not reviewed it yet. Keep your existing checks and [report a problem privately](SECURITY.md).

[40 installer scripts we studied](docs/survey.md) · [20 incidents and where a signature could help](docs/attacks.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
