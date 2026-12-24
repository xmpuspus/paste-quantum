# A company can use this as an extra lock for downloads

This page answers the questions that a security team asks first. The check is free, MIT-licensed and small enough to read in one sitting.

## Use it where people do not have a signing tool yet

| Your case | What we suggest |
|---|---|
| An install script that runs on a new computer | Use this |
| A Dockerfile or CI job that downloads a tool signed with minisign 2 | Use this, with the owner's key in your own repo |
| Container images | Use [cosign](https://docs.sigstore.dev/cosign/verifying/verify/) |
| CI jobs that have GitHub's `gh` tool | Use [GitHub attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations). They also show which workflow made the file |
| Downloads from GitHub, for users who have `gh` | Turn on [immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases). Nobody can swap a file in a release that you publish after that, and you do not keep a key. Users check a file that you uploaded with `gh release verify-asset`. It does not work for the source code archives that GitHub makes. A thief with your account can still publish a new release |
| Apps that update themselves | Use [TUF](https://theupdateframework.github.io/specification/latest/). It also stops old versions |
| US national security systems, or work that needs a FIPS-validated module | Do not use this |

## It follows FIPS 205, and it does not meet these other rules

The signature is SLH-DSA-SHA2-128s from [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final), a NIST standard. It is in security category 1, the lowest of the five. NIST lists it as a post-quantum signature, and has not set a date to stop using it ([IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf), October 2026).

Do not make these claims about it:

| Claim | Why it is wrong |
|---|---|
| "FIPS 140-3 validated" | This script did not go through that program. We ran NIST's test cases ourselves, and that is not a validation. |
| "CNSA 2.0 compliant" | The [NSA's list](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF) does not include SLH-DSA. |
| "Follows BSI TR-02102-1" | The [German agency](https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/Publications/TechGuidelines/TG02102/BSI-TR-02102-1.pdf) recommends categories 3 and 5 for this signature. |
| "Follows ANSSI" | The French agency asks for the highest level possible. |
| "SLSA compliant" | A signature does not say how somebody built the file. |
| "Our product is quantum-safe" | The check guards one download. |

## You can change a key without breaking installs

Put two keys into your script on the first day: the one that you sign with, and a spare. Keep the spare's secret file offline, in another place, and never sign with it. The check accepts a file from either key.

```sh
minisign -G -p spare.pub -s ~/.minisign/spare.key
sh paste-quantum/add.sh install.sh "THE_KEY THE_SPARE_KEY"
```

Then move `spare.key` to its offline place. Never put it into a repo.

If you lose the key, or somebody steals it:

1. Sign your current releases again with the spare key: `minisign -S -s /path/to/spare.key -m FILE`. Your install script already trusts this key.
2. For this, use your own copies of the files, and not the ones on the release page. Then upload the new signatures.
3. Make a new spare key, and give its files other names. From now on, sign with the old spare key.
4. Run `add.sh` with the old spare key and the new one. Leave the lost key out.
5. Publish the new install script the same day.
6. After a theft, tell your users. An install script that they saved earlier still trusts the stolen key.

Do not leave an old key in the list. A thief who has it can sign a new fake, and the check says GOOD.

## Two people can sign the same file

Each person has their own key on their own computer, and writes a different signature file. The first person runs this:

```sh
minisign -Sm myapp-1.0.0 -x myapp-1.0.0.first
```

The second person runs this:

```sh
minisign -Sm myapp-1.0.0 -x myapp-1.0.0.second
```

These lines replace the two lines from the README. If one signature is missing or wrong, the script stops:

```sh
FIRST="THE_FIRST_KEY" SECOND="THE_SECOND_KEY" name=${url##*/}
{ curl -fsSL "$url.first" -o "$file.first" && curl -fsSL "$url.second" -o "$file.second" &&
  pq_check "$FIRST" "$file" "$file.first" "$name" &&
  pq_check "$SECOND" "$file" "$file.second" "$name"; } || { rm -f "$file"; exit 1; }
```

## You can sign in CI if a person approves each release

The safest place for the secret key is a computer that is not your CI. If you must sign in CI, keep the key away from the job that builds:

1. One job builds the files and the list of checksums.
2. A second job signs the list. It runs in a [protected environment](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), so a person must approve it. Only this job can read the key.
3. The second job runs `check.sh` on the result before it publishes.

A thief who controls the approved job can still sign a fake. For your most important tools, add a second signature from a person.

This happened to TanStack, a popular web library, on 11 May 2026. Attackers got into its build job and published 84 bad files in six minutes. The files had valid build signatures, because the attackers ran their code inside the real build job. [Unit 42 describes the attack](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/). If the key is never on the build computer, the attackers cannot sign there. They can still change a file before somebody signs it, and the name stays the same. For your most important files, build them again on another computer, and compare the checksums before you approve.

We did not find a cloud key service that can make these signatures. minisign puts the label `minisign` inside each signature. Google's key service signs this type, but [its documents](https://docs.cloud.google.com/kms/docs/create-validate-signatures) do not show a way to add a label. Amazon and Azure do not list this type. We read their documents on 23 December 2026, and we did not test the services.

## The exit code is made for scripts, and you add the log line

| Exit code | Meaning |
|---|---|
| 0 | GOOD: use the file |
| 1 | BAD: somebody must look at this |
| 2 | STOP: the script could not check. Try the download again |

For an audit, put a log line around the check in your CI job. The check itself does not keep a log.

```sh
code=0; sh check.sh "$key" "$file" || code=$?
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) paste-quantum exit=$code file=$file sha256=$({ sha256sum <"$file" || shasum -a 256 <"$file"; } 2>/dev/null | cut -c1-64) key=$key"
exit $code
```

## You can find old copies in all your repos

The first line of the check has its version. This command finds each copy and shows the version:

```sh
git grep -n '^# ---- paste-quantum'
```

`sh paste-quantum/add.sh --same install.sh` also tells you if somebody edited a copy. You cannot find the install scripts that people saved on their own computers.

## OpenSSL can give you a second opinion

OpenSSL 3.5 or newer checks the same signature with other code. These commands check a file `tool-1.4.0` that has its signature next to it. Put the owner's public key into `$key` first.

```sh
f=tool-1.4.0
{ printf '\060\060\060\013\006\011\140\206\110\001\145\003\004\003\024\003\041\000'; printf %s "$key" | openssl base64 -d -A | tail -c 32; } >key.der
{ openssl dgst -sha256 -binary "$f"; sed -n 's/^trusted comment: //p' "$f.minisig2" | tr -d '\r\n'; } >message
sed -n 2p "$f.minisig2" | tr -d '\r' | openssl base64 -d -A | tail -c 7856 >signature
openssl pkeyutl -verify -rawin -pubin -keyform DER -inkey key.der -in message -sigfile signature -pkeyopt context-string:minisign &&
  sed -n 's/^trusted comment: //p' "$f.minisig2"
```

It prints `Signature Verified Successfully` and then the signed comment. Read the file name in that comment yourself, because OpenSSL does not compare it.

## One person runs this project

- We fix the newest version only. Watch the [releases](https://github.com/xmpuspus/paste-quantum/releases) and the [security advisories](https://github.com/xmpuspus/paste-quantum/security/advisories).
- A cryptographer has not reviewed it yet. AI agents did the reviews so far, and the [tests](../tests/README.md) show what they cover.
- If the project stops, your pasted copy still works. It does not contact any server.
