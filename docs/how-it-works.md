# How Paste checks a Minisign 2 signature

![A check prints GOOD for the original file. After one letter changes, it prints BAD.](../assets/how-it-works.gif)

## SHA-256 produces a 64-character hexadecimal digest

SHA-256 produces the same digest for the same file. This example shows the digest before and after a one-letter change.

```
Hello!   334d016f755cd6dc58c53a86e183882f8ec14f52fb05345887c8a5edd42c87b7
Hellp!   93ee0d46aa4359a9e6b18232ed99075d24977423611d8626380193940dbe869e
```

The digest lets Paste detect changes without storing a second copy of the file.

## The signature reveals 14 values selected for the file

The signer's computer derives a large set of secret values from one small secret. The signer keeps that secret and publishes a digest. This digest is the second half of the public key and lets anyone check values disclosed in a signature.

The digest determines which 14 values the signer includes in the signature. The set is large enough that values from earlier signatures offer little help in forging a new one.

## The check compares the computed value with the public key

The script hashes the downloaded file. It repeatedly hashes the 14 values from the signature with other values from the same signature.

If the final value equals the second half of the public key, the signature matches the file and the script prints GOOD. A one-letter change alters which 14 values the script expects. The final value differs and the script prints BAD.

The first check in the animation computes 2,131 hashes. The count varies by signature.

## SLH-DSA uses hash functions to protect signatures

A sufficiently powerful quantum computer can break RSA and ECDSA signatures. Today’s publicly known quantum computers cannot do this.

Minisign 2 uses SLH-DSA. NIST standardized this hash-based signature scheme in [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final) for use against quantum threats.

## Signature checks in check.sh

| Comment in [check.sh](../check.sh) | What happens there |
|---|---|
| The owner signed the fingerprint | The script hashes the file. It then combines that digest with the signed comment, the public key and a random value from the signature. It hashes the combined value. |
| Step 1 | For each of the 14 values, the script computes a hash. At each of the next 12 levels it hashes the result with another value from the signature. It then combines the 14 results into one value. |
| Step 2 | The result from Step 1 feeds into the first of 7 layers. In each layer, the script computes the remaining hashes in 35 chains. It combines the 35 results and hashes through another 9 levels. |
| Step 3 | The final value must equal the second half of the public key. |

In the animation, the brown boxes show the 14 values. Within each layer, the thin bars show the 35 chains and the squares show the 9 levels.
