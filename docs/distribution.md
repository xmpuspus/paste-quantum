# Check the files you ship

## Install from the release archive

Use the [first download instructions](../README.md#first-download). Start with a GitHub CLI you trust. The archive includes the shell scripts, installer rehearsal, license, security policy and local example. The checkout also includes tests, docs and recording scripts.

GitHub signs two records. A [release record](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) binds the tag, commit and assets. A [build record](https://docs.github.com/en/actions/concepts/security/artifact-attestations) shows which workflow produced the files. Only the Minisign 2 check in the demo uses SLH-DSA.

The CycloneDX inventory lists the files inside the archive. Python 3.9 or later builds the archive. Paste needs a POSIX shell, awk, standard utilities and sha256sum or shasum. The installer rehearsal needs Python and Minisign 2.

## Rebuild and compare

Run this from the trusted release commit with a new output folder. Set `RELEASE` to a folder with all three published files.

```sh
set -eu
commit=$(git rev-parse --verify HEAD) || exit 1
test "${#commit}" = 40 || exit 1
python3 release.py rebuilt
for file in rebuilt/*; do
  cmp "$file" "$RELEASE/${file##*/}"
  gh attestation verify "$file" --repo xmpuspus/paste-quantum \
    --source-ref refs/heads/main --source-digest "$commit" --limit 1000 \
    --signer-workflow xmpuspus/paste-quantum/.github/workflows/test.yml
done
```

The uncompressed tar uses fixed permissions, ownership and time. The checksum list covers the archive and inventory. Check the build record for the list before using it.

## Prepare a release

Confirm that GitHub release immutability is on before publishing. Only new releases get the signed release record.

1. Update the version in `check.sh`, the changelog, tests and README. Run `sh example/make.sh`.
2. Check the PR results for macOS, Linux, small images and Peek compatibility.
3. After merge, wait for the test workflow on that commit. Download the `distribution` artifact from that run.
4. Rebuild and compare each file. Check the commit and workflow identity. Create the draft with `gh release create "$tag" --target "$commit" --draft rebuilt/*`. Check the target commit before publication.
5. Download the draft. Compare the names and bytes with the build. Stop on any difference or incomplete test.
6. Publish once. Download again and run `gh release verify-asset TAG FILE --repo xmpuspus/paste-quantum` for each file. Try the README instructions.

The weekly run follows current image tags. PR and release builds pin image digests. The package job compares two builds. A separate job signs the build records on main.

## Test a Peek upgrade offline

Use trusted checkouts. Use a folder named for each version, with the script, bundle, checksum list and signature. A local copy stands in for the transfer. The test calls Peek's real upgrade script and checks the outputs. It never runs downloaded Peek code.

```sh
python3 tests/compat.py --paste ../previous-paste --paste . --peek ../peek-quantum \
  ../0.5.0 ../0.5.1 ../0.5.2
```

Pin the Peek key in the test after checking it through an independent channel. Change it only during a reviewed rotation. The JSON records hashes of both helpers, the upgrade script, each list and the two files. Keep it with the release evidence.

## Arrange an independent review

Give the reviewer the commit, release archive, build records and [test guide](../tests/README.md). Ask for a comparison of the shipped and embedded checkers with Minisign and OpenSSL. Include the signed name, comment, list format and status codes. Publish scope, versions, results, follow-up commits and retest date with permission. An independent cryptographic review is still pending.

## Recover from a key change

Run `python3 -m unittest -v tests.test_compat` with Minisign 2 to rehearse a change with disposable keys. Confirm the test runs. Follow the [key recovery procedure](companies.md#you-can-change-a-key-without-breaking-installs). Publish a new immutable release and tell users which saved copies to replace. Older installers still trust their embedded keys. Report a problem through [the private channel](../SECURITY.md).
