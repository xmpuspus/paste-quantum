# Check a release before you publish it

For Paste itself, see [the distribution checklist](distribution.md). The instructions below cover the files your own project ships.

## Sign one list for several platforms

In a private build folder, start with files you trust. Check the build output before signing. Put the version into the list name and pin that name in your installer.

```sh
shasum -a 256 app-linux app-mac > SHA256SUMS-1
minisign -Sm SHA256SUMS-1
```

[GoReleaser](recipes.md#you-release-with-goreleaser) can sign its own list. Use lowercase SHA-256, two spaces or a space and a star, then a file name. The check accepts letters, digits, plus, `_`, dots and hyphens. A name cannot start with a dot or hyphen. Use one entry per file. A duplicate or malformed line fails the check.

Download your draft into a fresh folder. Get the public key from a trusted copy. Pass the expected files from your release plan, including each platform. A wildcard can miss a file that you forgot to upload.

```sh
key=$(sed -n 2p /trusted/minisign2.pub)
sh /trusted/paste-quantum/sums.sh "$key" SHA256SUMS-1 SHA256SUMS-1 app-linux app-mac
```

The first list argument is the local path. The second is the signed name you expect. Keep the signature next to the list with the suffix `.minisig2`.

The command checks the signature once and reports each requested file. A missing or different file fails the job.

An unresolved link gives STOP because the checker cannot distinguish a missing target from a blocked folder. It ignores extra files in the folder. Use files only after exit 0.

## Put the check into an installer

```sh
sh add.sh --sums install.sh minisign2.pub
```

Download the file, list and signature into a private folder. Keep their original names. Run this line before you open the download.

```sh
pq_sums "$PQ_OWNER" "$folder/$list" "$list" "$folder/$name" || exit 1
```

[The archive example](../example/from-list.sh) shows the installer before you run `add.sh --sums`. Later, `add.sh install.sh` keeps the helper. `add.sh --same install.sh` compares the pasted code. The installer still needs a call to the helper.

## Test your installer in CI

Use a disposable job without release credentials. Run only a trusted installer. The test starts a local HTTP server and runs a copy of the installer with a temporary public key. It does not isolate the script from your machine. The installer must read the base URL and install folder from two variables and must work without root.

```sh
python3 rehearse.py example/install.sh example/release/tinycat-1.0.0 TINYCAT_URL TINYCAT_BIN tinycat
```

Give the script, a small local download, both variable names and the installed file name. For an archive, supply the expected unpacked file. This example uses Python 3.9 or newer and Minisign 2. It needs only a public key to prepare the script.

```sh
work=$(mktemp -d)
cp example/from-list.sh "$work/install.sh"
sh add.sh --sums "$work/install.sh" minisign2.pub
cp example/release/tinycat-1.0.0 "$work/app"
tar -czf "$work/app.tar.gz" -C "$work" app
python3 rehearse.py "$work/install.sh" "$work/app.tar.gz" APP_URL APP_BIN app --expected "$work/app" --list SHA256SUMS-1
```

The test runs each case for a fresh install and an upgrade. First the right bytes must reach the install folder. Then a changed download, a missing signature and a different signed name must each fail. An upgrade must leave the old file intact. A failed first install must leave the target file absent.

The test starts a fresh install without a bin folder. It checks the installed bytes, exit code and executable bit. For upgrades, it installs a small script that prints `0.0.0`. A failed upgrade must leave that script intact and executable. Use a separate test if your installer needs a real older version.

Keep `add.sh` and `sums.sh` from the same release. The updater checks the exact list helper before it copies it.

Keep the `PQ_OWNER` assignment on its own line. The test counts lines that start with `PQ_OWNER=`, even after spaces or tabs. Omit such lines from help text and here-documents. Put a space before a comment. The test accepts exit codes 1 through 125 for a refused download.

The default command is `sh install.sh`. Add `--direct` to run the test copy with the interpreter and flags from its first line.

For a regular gzip archive, the test changes one byte of the header timestamp. The archive still opens. For another format or a gzip header with a checksum, the test appends bytes. For a second archive, use `--changed other.tar.gz --changed-expected other/app` with `--expected app`.

For a direct download, use `--changed other-build` alone. The test signs the alternate download and compares the installed bytes with the file you named. Use only a trusted test file for this step.

If the installer expects a version in the signed name, use `--signed-name v1/tinycat-1.0.0`. The test checks the files left behind. Inspect the installer to check when it first opens the download.

## Approve tools for an internal mirror

For a tool such as [uv](https://github.com/astral-sh/uv/releases), check the upstream build with your usual tools. For example, pin the release tag and the source repository when you check its attestation.

```sh
gh attestation verify "$archive" --repo astral-sh/uv --source-ref "refs/tags/$version"
```

Review the result and keep the upstream evidence. Sign a versioned list of the approved files in a separate job. Publish the files, list and signature on your mirror. Put the team public key and the expected list name in a trusted installer. Use the same check on an offline copy.

Your signature records team approval. Check upstream provenance and file safety separately. A server that chooses the version can offer an old signed release.
