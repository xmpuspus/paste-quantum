# paste-quantum

## Can you trust this download?

Paste checks a download against a Minisign 2 signature and a public key you trust. Your installer can reject a changed file before it extracts or runs it. The check runs on macOS and Linux without a Minisign installation. You still decide whether to run the signed software.

We downloaded [uv 0.14.0](https://github.com/astral-sh/uv/releases/tag/0.14.0) and [ripgrep 16.0.0](https://github.com/BurntSushi/ripgrep/releases/tag/16.0.0) and checked their published checksums. We signed the list with a temporary key for our local mirror. Neither project signed the demo list.

![Paste accepts both archives. After we append one byte to uv, only ripgrep passes.](assets/hero.gif)

After we appended one byte to uv, Paste rejected that copy and accepted ripgrep.

[Check a download](#check-a-download) · [Add the check to an installer](#add-signature-checks-to-an-installer) · [Sign a release](docs/release.md) · [What the signature tells you](#what-the-signature-tells-you)

<a name="try-it"></a>

## Try Paste

From a trusted checkout, run `sh try.sh`. The demo runs offline and installs nothing.

![Paste accepts the signed program and rejects the copy with one changed letter.](assets/offline.gif)

### First download

Use a trusted [GitHub CLI](https://cli.github.com/) with release and attestation support. Sign in with `gh auth login` first. This example checks the archive before opening it. It stops on any error.

```sh
(
  set -u
  work=$(mktemp -d) || exit 1
  unset CDPATH
  cd "$work" || exit 1
  repo=xmpuspus/paste-quantum
  file=paste-quantum-0.4.0.tar
  gh release download v0.4.0 --repo "$repo" --pattern "$file" || exit 1
  gh release verify-asset v0.4.0 "$file" --repo "$repo" || exit 1
  commit=$(gh api "repos/$repo/commits/v0.4.0" --jq .sha) || exit 1
  test "${#commit}" = 40 || exit 1
  gh attestation verify "$file" --repo "$repo" --source-digest "$commit" --source-ref refs/heads/main \
    --limit 1000 --signer-workflow "$repo/.github/workflows/test.yml" || exit 1
  tar -xf "$file" || exit 1
  cd paste-quantum-0.4.0 || exit 1
  sh try.sh || exit 1
  pwd
)
```

The last line shows the new folder. Change into it before using `add.sh`. GitHub checks the release and build records. Paste checks the signed example with the key in that archive. [Release files and independent checks](docs/distribution.md).

From a source checkout, run `sh demo/mirror.sh` with Minisign 2 installed to repeat the uv and ripgrep demo. It downloads both archives into a temporary directory without extracting or running them.

## Check a download

Run these checks from the root of a trusted Paste checkout. This command downloads the [Minisign 2 archive](https://github.com/jedisct1/minisign/releases/tag/2.0.1) for your system. It checks the signature and the SHA-256 value in the script without installing Minisign.

```sh
sh tests/get-minisign.sh "$(mktemp -d)" --verify-only
```

### Check a file you already have

Get the publisher's Minisign 2 public key from a source you trust. Set `PUBLIC_KEY` to the encoded key on the second line of `minisign2.pub`. Put `tool-1.4.0.tar.gz.minisig2` next to the archive.

```sh
sh check.sh "$PUBLIC_KEY" tool-1.4.0.tar.gz
```

| Result | Exit code | What the installer should do |
|---|---|---|
| GOOD | 0 | The signature matches the key, file and expected name. Keep your installer’s other checks in place. |
| BAD | 1 | The file, name or signature doesn't match. Stop the install. |
| STOP | 2 | Paste couldn't complete the check. Fix the reported error and retry. |

Paste writes the result to standard error. Continue only on exit code 0.

<a name="you-add-it-in-three-steps"></a>

## Add signature checks to an installer

<a name="1-create-your-signing-key"></a>

### 1. Create a signing key

Run [Minisign 2](https://github.com/jedisct1/minisign/releases) or newer on the machine you use to sign releases.

```sh
minisign -G
```

Back up the secret key and password separately. Keep both out of the repository. Save the public key as `minisign2.pub` and share it with your users.

<a name="2-check-the-download-before-you-open-it"></a>

### 2. Check the file before extraction

```sh
sh add.sh path/to/your/install.sh minisign2.pub
```

The script adds your public key and 114 lines of shell code to the installer. Download the file to a private temporary directory. Call `pq_check` before you extract it or replace an installed file.

```sh
curl -fsSL "$url" -o "$file" || exit 1
{ curl -fsSL "$url.minisig2" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
```

Choose the version independently of the download server. Set `$url` to end in the exact signed filename, including the version. Omit query strings and fragments. The last argument to `pq_check` checks that filename. If the download server chooses the version, an older signed file can pass.

Keep the check in the main script. An `exit` inside a pipeline or subshell can leave the installer running.

Compare the [original installer](example/install-without-check.sh) with the [installer that checks the signature](example/install.sh). The [recipes](docs/recipes.md) cover wget, archives and CI.

<a name="3-sign-the-files-you-ship"></a>

### 3. Sign the release files

Check the build output. Include the project, version and platform in each filename.

```sh
minisign -Sm myapp-1.0.0-linux.tar.gz myapp-1.0.0-mac.tar.gz
```

Upload each file and its `.minisig2` signature to the draft. Publish them together.

![A maintainer creates a key, adds the check to an installer and signs a file.](assets/steps.gif)

<a name="what-happens-if-an-update-fails"></a>

## Test fresh installs and upgrades

Use a disposable CI job with Python 3.9 or newer and Minisign 2. The test runs your installer with your permissions. Use a trusted installer and keep release credentials out of the job.

```sh
python3 rehearse.py example/install.sh example/release/tinycat-1.0.0 TINYCAT_URL TINYCAT_BIN tinycat
```

The test runs a copy of your installer against local downloads. It checks the same four cases for fresh installs and upgrades.

- The original signed file must install.
- A changed file, a file without a signature and a file with a different signed name must each fail.

After a failed upgrade, the test checks that the earlier file remains executable and its contents match the original.

| Task | Instructions |
|---|---|
| Sign a release for several platforms | [Sign one list and check every file](docs/release.md#sign-one-list-for-several-platforms) |
| Approve tools for your team | [Set up a mirror](docs/release.md#approve-tools-for-an-internal-mirror) |
| Test the installer that users run | [Try your own archive and shell flags](docs/release.md#test-your-installer-in-ci) |
| Update an existing check | Run `sh add.sh path/to/install.sh`. Use `--same` to compare the copies. |
| Replace a signing key | [Plan the change](docs/companies.md#you-can-change-a-key-without-breaking-installs) |

<a name="what-the-signature-proves"></a>

## What the signature tells you

If someone replaces a download, they can replace a checksum on the same page. A signed list lets you check both against a public key you already trust.

A valid signature tells you the file matches what the key holder signed. You still need to choose the version and decide whether the software is safe to run. Anyone who controls your installer can remove the check. Anyone who controls the signing key can sign a replacement.

[Peek Quantum](https://github.com/xmpuspus/peek-quantum/blob/main/docs/upgrade.md) publishes a signed list for its shell script and desktop bundle. You can check both files with Paste.

<a name="why-post-quantum-signatures"></a>

### What a quantum computer can break

A sufficiently powerful quantum computer can break signature schemes such as RSA and ECDSA. A forged signature could make an installer accept a replacement file under the publisher's public key.

Minisign 2 uses [SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final), a signature scheme that relies on hash functions. NIST standardized it for post-quantum signatures. [NIST explains the limits of current quantum computers](https://www.nist.gov/cybersecurity-and-privacy/what-post-quantum-cryptography).

Paste checks signatures offline with `awk` and either `sha256sum` or `shasum`. [How the signature check works](docs/how-it-works.md).

![A small Linux container checks a real file and rejects a changed copy with networking off.](assets/empty-box.gif)

### How we checked Paste

We use [136 NIST test cases](tests/test_nist.py) with a copy of the checker adapted for NIST’s message format. Separate tests compare results with OpenSSL and check files signed by Minisign. Run `python3 -m unittest` or read the [test guide](tests/README.md).

NIST has not approved Paste. An independent cryptographer has yet to review it. Keep your existing checks and [report a problem privately](SECURITY.md).

[40 installer scripts we studied](docs/survey.md) · [20 incidents and where a signature could help](docs/attacks.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
