# Recipes for scripts, releases, Dockerfiles and CI

Start with the [installer setup in the README](../README.md#add-signature-checks-to-an-installer). Choose the version independently of the download server. Build `$url` from that version and set `$file` to a private path.

## Your script pipes the download into tar

`curl "$url" | tar -xz` starts extracting before the download can pass a signature check. Save the archive, check its signature, then extract it.

```sh
file=$(mktemp)
curl -fsSL "$url" -o "$file"
{ curl -fsSL "$url.minisig2" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
tar -xzf "$file" -C "$folder"
```

If your script removes an old version, wait for the signature check to pass. A BAD result then leaves the old version in place.

## Your script uses wget

Use the same check and fetch the signature with `wget`.

```sh
wget -qO "$file" "$url"
{ wget -qO "$file.minisig2" "$url.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
```

If your script tries `curl` first and then `wget`, do the same for the signature.

## Your address does not end in the file name

If a URL ends in `?download=1` or encodes a space as `%20`, `${url##*/}` may differ from the signed name. Pass the expected name explicitly.

```sh
name=myapp-1.0.0-linux.tar.gz
curl -fsSL "$site/$name?download=1" -o "$file"
{ curl -fsSL "$site/$name.minisig2?download=1" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "$name"; } || { rm -f "$file"; exit 1; }
```

## Your file names do not show the version

If every version uses `myapp-linux`, the checker can accept an old file with a valid signature. Include the expected version as a directory prefix in the signed name. Sign one file at a time because each signed comment has one file name.

```sh
minisign -Sm myapp-linux -t "file:v1.0.0/myapp-linux"
```

Pass that same versioned name to the checker.

```sh
pq_check "$PQ_OWNER" "$file" "$file.minisig2" "$version/myapp-linux" || { rm -f "$file"; exit 1; }
```

Pin the expected version in the installer. If it asks the download server for the latest version, the server can return an older one.

## You release many files

Use [the signed list helper](release.md) to add the check to an installer and check a complete draft. The commands below show how to check the list manually.

Sign a checksum list for the whole release. Publish one signature per release so each user downloads a small list.

```sh
shasum -a 256 myapp-1.0.0-* > SHA256SUMS-1.0.0
minisign -Sm SHA256SUMS-1.0.0
```

Check the list signature before looking up the file.

```sh
list=SHA256SUMS-1.0.0
curl -fsSL "$site/$list" -o "$folder/$list"
curl -fsSL "$site/$list.minisig2" -o "$folder/$list.minisig2"
pq_check "$PQ_OWNER" "$folder/$list" || exit 1
curl -fsSL "$site/$name" -o "$folder/$name" || exit 1
if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum <"$folder/$name"); else got=$(shasum -a 256 <"$folder/$name"); fi
want=$(awk -v name="$name" 'substr($0, 67) == name { print $1 }' "$folder/$list")
[ -n "$want" ] && [ "${got%% *}" = "$want" ] || { echo "BAD: $name is not the file in the signed list." >&2; rm -f "$folder/$name"; exit 1; }
```

Include the version in the list name. Run this block where `exit 1` ends the installer. Keep it outside subshells, command substitutions and pipelines.

## You release with GoReleaser

GoReleaser already builds the checksum list. Set it up to sign the list in `.goreleaser.yaml`.

```yaml
signs:
  - cmd: minisign
    args: ["-S", "-x", "${signature}", "-m", "${artifact}"]
    signature: "${artifact}.minisig2"
    artifacts: checksum
    stdin: "{{ .Env.MINISIGN_PASSWORD }}"
```

GoReleaser puts the version into the name of the list, for example `myapp_1.0.0_checksums.txt`. Use that name in the script above.

Run this on your own computer if you can. If it runs in CI, the secret key is there too. Then read [how a company can sign in CI](companies.md#you-can-sign-in-ci-if-a-person-approves-each-release).

## You check somebody else's download in a Dockerfile

Copy `check.sh` into your repo and pin the owner's public key in your Dockerfile. Get the key from a trusted source independent of the release page.

```dockerfile
FROM alpine
COPY check.sh /check.sh
ADD https://example.com/tool-1.4.0 https://example.com/tool-1.4.0.minisig2 /tmp/
RUN sh /check.sh "THE_PUBLIC_KEY" /tmp/tool-1.4.0 && install /tmp/tool-1.4.0 /usr/local/bin/tool
```

If somebody swaps the file, the build stops.

## You check somebody else's download in CI

```yaml
- run: |
    curl -fsSLO https://example.com/tool-1.4.0
    curl -fsSLO https://example.com/tool-1.4.0.minisig2
    sh check.sh "THE_PUBLIC_KEY" tool-1.4.0
```

GitHub stops a step at the first command that fails, so the job ends at a BAD.

## You want to know when somebody swaps your published files

This job downloads the published files once an hour and fails if a signature check fails.

```yaml
on:
  schedule:
    - cron: "17 * * * *"
jobs:
  published:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
      - env:
          KEY: THE_PUBLIC_KEY
          FILES: https://example.com/myapp-1.0.0-linux.tar.gz https://example.com/myapp-1.0.0-mac.tar.gz
        run: |
          set -- $FILES
          [ $# -gt 0 ]
          for url; do
            file=$(mktemp -d)/${url##*/}
            curl -fsSL "$url" -o "$file"
            curl -fsSL "$url.minisig2" -o "$file.minisig2"
            sh check.sh "$KEY" "$file"
          done
```

Copy `check.sh` into the repo of this job. Each address must end in the file name. Two different files must not have the same name, because the job could take one for the other.

If the file names omit the version, an older signed file can pass. [Include the version in the signed name](#your-file-names-do-not-show-the-version) and use the following check.

```sh
sh check.sh "$KEY" "$file" "$file.minisig2" "v1.0.0/${url##*/}"
```

- GitHub tells only the person who last changed the `cron` line, or who last turned the job on again.
- That person must switch on [emails about failed runs](https://docs.github.com/en/subscriptions-and-notifications/how-tos/managing-github-actions-notifications).
- Run the check under a separate account. Someone who controls the account that hosts the files could stop a job that uses that account.
- The fake files of OVHcloud were up for an hour and a half, so a daily job is too slow.
- In a public repo, GitHub turns the job off after 60 days without a change. Use a private repo, or turn it on again.
- Someone who controls the server can send the valid file only to the check. A pass covers what the job received.

## You want CI to find an old copy of the check

`add.sh --same` compares the check in your script with the one in this project. It ends with 1 if they are different, or if somebody edited your copy.

```sh
sh paste-quantum/add.sh --same install.sh
```

To update, run `sh paste-quantum/add.sh install.sh`. It keeps your key and the rest of your script.

## Your container has a read-only disk

The check needs about 140 KB in a temporary directory. A read-only `/tmp` causes STOP. On Linux, mount the directory in memory.

```sh
TMPDIR=/dev/shm sh check.sh "THE_PUBLIC_KEY" tool-1.4.0
```
