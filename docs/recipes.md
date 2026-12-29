# Recipes for scripts, releases, Dockerfiles and CI

Each recipe starts from the [three steps in the README](../README.md#you-add-it-in-three-steps). Use your own names for `$url`, `$file` and the rest.

## Your script pipes the download into tar

`curl "$url" | tar -xz` opens the file before anybody can check it. Save it first, check it, and then open it.

```sh
file=$(mktemp)
curl -fsSL "$url" -o "$file"
{ curl -fsSL "$url.minisig2" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
tar -xzf "$file" -C "$folder"
```

If your script removes an old version, do that after the check. Then a BAD leaves the old version in place.

## Your script uses wget

The check is the same. Only the way to get the signature changes.

```sh
wget -qO "$file" "$url"
{ wget -qO "$file.minisig2" "$url.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }
```

If your script tries `curl` first and then `wget`, do the same for the signature.

## Your address does not end in the file name

Some addresses end in `?download=1` or have `%20` in the name. Then `${url##*/}` is not the name that you signed. Write the name yourself.

```sh
name=myapp-1.0.0-linux.tar.gz
curl -fsSL "$site/$name?download=1" -o "$file"
{ curl -fsSL "$site/$name.minisig2?download=1" -o "$file.minisig2" &&
  pq_check "$PQ_OWNER" "$file" "$file.minisig2" "$name"; } || { rm -f "$file"; exit 1; }
```

## Your file names do not show the version

Perhaps each release has a file with the name `myapp-linux`. Then somebody can offer last year's file as the new one, and the check says GOOD. To stop that, sign the version as if it were a folder. Sign one file at a time, because this comment holds the name of one file:

```sh
minisign -Sm myapp-linux -t "file:v1.0.0/myapp-linux"
```

In your script, use the same words as the name:

```sh
pq_check "$PQ_OWNER" "$file" "$file.minisig2" "$version/myapp-linux" || { rm -f "$file"; exit 1; }
```

This helps only if you write the version into the script. If the script looks up "the latest version", a thief can answer with an old one.

## You release many files

[The signed list helper](release.md) adds a check to a script and checks a whole draft. The manual recipe follows.

Sign one list of checksums, and not each file. You upload one signature for each release, and each user downloads a small list.

```sh
shasum -a 256 myapp-1.0.0-* > SHA256SUMS-1.0.0
minisign -Sm SHA256SUMS-1.0.0
```

Your script checks the list, and then it looks for the file in the list:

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

Put the version in the name of the list. Put all of this where `exit 1` ends the whole script, and not inside `( )`, `$( )` or a pipe.

## You release with GoReleaser

GoReleaser makes the list of checksums already. This part of `.goreleaser.yaml` signs it:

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

Copy `check.sh` into your repo and put the owner's public key into your Dockerfile. Take the key from a place that you trust, and not from the same release page.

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

The check in your install script stops a fake at your users. This job tells you about it. Every hour, it downloads your files like a user does, and it fails if one of them is not yours.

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

If the names of your files do not show the version, a thief can put an old file there, and the job passes. So [sign the version too](#your-file-names-do-not-show-the-version), and use this line for the check:

```sh
sh check.sh "$KEY" "$file" "$file.minisig2" "v1.0.0/${url##*/}"
```

- GitHub tells only the person who last changed the `cron` line, or who last turned the job on again.
- That person must switch on [emails about failed runs](https://docs.github.com/en/subscriptions-and-notifications/how-tos/managing-github-actions-notifications).
- Use another account than the one that holds the files. A thief there can also stop the job.
- The fake files of OVHcloud were up for an hour and a half, so a daily job is too slow.
- In a public repo, GitHub turns the job off after 60 days without a change. Use a private repo, or turn it on again.
- A thief who controls the server can show the real file to this job only. So a pass does not prove that all users get it.

## You want CI to find an old copy of the check

`add.sh --same` compares the check in your script with the one in this project. It ends with 1 if they are different, or if somebody edited your copy.

```sh
sh paste-quantum/add.sh --same install.sh
```

To update, run `sh paste-quantum/add.sh install.sh`. It keeps your key and the rest of your script.

## Your container has a read-only disk

The check needs one small temporary folder, about 140 KB. If `/tmp` is read-only, you get STOP. On Linux, put the folder in memory:

```sh
TMPDIR=/dev/shm sh check.sh "THE_PUBLIC_KEY" tool-1.4.0
```
