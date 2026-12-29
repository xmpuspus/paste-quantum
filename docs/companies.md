# Signature checks for company downloads

The checker is free, MIT-licensed and small enough to read in one sitting.

## Use the checker where a separate signing tool is unavailable

| Your case | What we suggest |
|---|---|
| An install script that runs on a new computer | Check the download in the installer |
| A Dockerfile or CI job that downloads a tool signed with minisign 2 | Check the download with the owner's public key pinned in your repo |
| Container images | Use [cosign](https://docs.sigstore.dev/cosign/verifying/verify/) |
| CI jobs that have GitHub's `gh` tool | Use [GitHub attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) to check which workflow built the file |
| Downloads from GitHub, for users who have `gh` | Turn on [immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases). Nobody can swap a file in a release that you publish after that, and you do not keep a key. Users check a file that you uploaded with `gh release verify-asset`. It does not work for the source code archives that GitHub makes. A thief with your account can still publish a new release |
| Apps that update themselves | Use [TUF](https://theupdateframework.github.io/specification/latest/) to reject old versions |
| US national security systems, or work that needs a FIPS-validated module | Do not use this |

## The signature follows FIPS 205

The signature uses SLH-DSA-SHA2-128s from [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final), a NIST standard. It is in security category 1, the lowest of the five. NIST lists it as a post-quantum signature and does not specify an end date for its use ([IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf), October 2026).

| Claim | Why it is wrong |
|---|---|
| "FIPS 140-3 validated" | The script lacks FIPS 140-3 validation. The project ran the NIST test cases independently. |
| "CNSA 2.0 compliant" | The [NSA's list](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF) does not include SLH-DSA. |
| "Follows BSI TR-02102-1" | The [German agency](https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-1.pdf) recommends categories 3 and 5 for this signature. |
| "Follows ANSSI" | The French agency asks for the highest level possible. |
| "SLSA compliant" | A signature does not say how somebody built the file. |
| "Our product is quantum-safe" | The check guards one download. |

## You can change a key without breaking installs

Pin the active public key and a spare public key in the installer on the first day. Keep the spare private key offline and in a separate place until you need it. The check accepts signatures from either key.

```sh
minisign -G -p spare.pub -s ~/.minisign/spare.key
sh paste-quantum/add.sh install.sh "THE_KEY THE_SPARE_KEY"
```

Move `spare.key` to offline storage. Keep it out of the repo.

If you lose the active key or someone steals it, use the spare.

1. Sign your current releases again with the spare key using `minisign -S -s /path/to/spare.key -m FILE`. The installer already trusts this key.
2. Sign your trusted copies of the files. Then upload the new signatures.
3. Create a new spare key with different file names. Use the original spare as the active key.
4. Run `add.sh` with the old spare key and the new one. Leave the lost key out.
5. Publish the new install script the same day.
6. After a theft, tell your users that installers they saved before the theft still trust the stolen key.

Remove the old key from the list. Anyone with that key can sign a file that the checker accepts.

## Two people can sign the same file

Each signer uses a separate key and computer and writes a separate signature file. The first signer runs the following command.

```sh
minisign -Sm myapp-1.0.0-linux.tar.gz -x myapp-1.0.0-linux.tar.gz.first
```

The second signer runs the following command.

```sh
minisign -Sm myapp-1.0.0-linux.tar.gz -x myapp-1.0.0-linux.tar.gz.second
```

Publish the archive and both signature files together. Keep the archive download in the README example. Replace only the block that downloads and checks the signature. The script stops if either signature is missing or invalid.

```sh
FIRST="THE_FIRST_KEY" SECOND="THE_SECOND_KEY" name=${url##*/}
{ curl -fsSL "$url.first" -o "$file.first" && curl -fsSL "$url.second" -o "$file.second" &&
  pq_check "$FIRST" "$file" "$file.first" "$name" &&
  pq_check "$SECOND" "$file" "$file.second" "$name"; } || { rm -f "$file"; exit 1; }
```

## You can sign in CI if a person approves each release

Keep the private key off the CI runner when possible. If you sign in CI, keep the key out of the build job.

1. One job builds the files and the list of checksums.
2. A second job signs the list. It runs in a [protected environment](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), so a person must approve it. Only this job can read the key.
3. The second job runs `check.sh` on the result before it publishes.

Anyone who controls the approved job can still sign a changed file. For your most important tools, have a second person sign.

On 11 May 2026, attackers gained access to the TanStack build job and published 84 malicious files in six minutes. The files had valid build signatures because the attackers ran code in the real build job. [Unit 42 describes the attack](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/).

Keeping the key off the build runner prevents signing on that runner. The runner can still change a file before someone signs it without changing the name. For your most important files, rebuild on a separate computer and compare checksums before approval.

We did not find a cloud key service that can make these signatures. minisign puts the label `minisign` inside each signature. Google's key service signs this type, but [its documents](https://docs.cloud.google.com/kms/docs/create-validate-signatures) do not show a way to add a label. Amazon and Azure do not list this type. We read their documents on 23 December 2026, and we did not test the services.

## The exit code is made for scripts, and you add the log line

| Exit code | Meaning |
|---|---|
| 0 | `GOOD`. Use the file |
| 1 | `BAD`. Investigate the failure |
| 2 | `STOP`. The check could not finish. Try the download again |

For an audit, put a log line around the check in your CI job. The check itself does not keep a log.

```sh
code=0; sh check.sh "$key" "$file" || code=$?
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) paste-quantum exit=$code file=$file sha256=$({ sha256sum <"$file" || shasum -a 256 <"$file"; } 2>/dev/null | cut -c1-64) key=$key"
exit $code
```

## You can find old copies in all your repos

The first line of the pasted check gives its version. Run this command to find each copy and its version.

```sh
git grep -n '^# ---- paste-quantum'
```

`sh paste-quantum/add.sh --same install.sh` detects edits to a pasted copy. Copies that users saved locally are outside the repo search.

## OpenSSL can give you a second opinion

OpenSSL 3.5 or newer checks the same signature with a separate implementation. Put the owner's public key in `$key`. Keep the signature beside `tool-1.4.0`.

```sh
f=tool-1.4.0
{ printf '\060\060\060\013\006\011\140\206\110\001\145\003\004\003\024\003\041\000'; printf %s "$key" | openssl base64 -d -A | tail -c 32; } >key.der
{ openssl dgst -sha256 -binary "$f"; sed -n 's/^trusted comment: //p' "$f.minisig2" | tr -d '\r\n'; } >message
sed -n 2p "$f.minisig2" | tr -d '\r' | openssl base64 -d -A | tail -c 7856 >signature
openssl pkeyutl -verify -rawin -pubin -keyform DER -inkey key.der -in message -sigfile signature -pkeyopt context-string:minisign &&
  sed -n 's/^trusted comment: //p' "$f.minisig2"
```

OpenSSL prints `Signature Verified Successfully` and the signed comment. Compare the file name in that comment with the name you expect.

## One person runs this project

- We fix the newest version only. Watch the [releases](https://github.com/xmpuspus/paste-quantum/releases) and the [security advisories](https://github.com/xmpuspus/paste-quantum/security/advisories).
- A cryptographer has not reviewed it yet. AI agents did the reviews so far, and the [tests](../tests/README.md) show what they cover.
- If the project stops, your pasted copy still works. It does not contact any server.
