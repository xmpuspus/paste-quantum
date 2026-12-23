# Fingerprints lead from your file up to the owner's key

![A real check climbs from a file to the key and prints GOOD. One letter changes, and the next check prints BAD.](../assets/how-it-works.gif)

## A fingerprint is a short code for a file

SHA-256 turns any file into a code of 64 characters. The same file always gives the same code. Change one letter, and you get a completely different code:

```
Hello!   334d016f755cd6dc58c53a86e183882f8ec14f52fb05345887c8a5edd42c87b7
Hellp!   93ee0d46aa4359a9e6b18232ed99075d24977423611d8626380193940dbe869e
```

People have not found a way to turn the code back into the file. They can only guess files and test each one.

## The owner signs by giving away 14 secret numbers

The owner's computer can make a huge set of secret numbers from one small secret. The owner keeps that secret and shares one fingerprint. With it, anybody can check the numbers that the owner gives away. This fingerprint is the second half of the public key.

To sign a file, the owner takes its fingerprint. That picks 14 numbers from the set, and the owner puts them in the signature. The set is so big that numbers from old signatures are almost no help to a faker.

## The check climbs until one code is left

The script takes the fingerprint of your download. Then it takes the 14 numbers from the signature and fingerprints them again and again. On the way up, it mixes in more pieces from the signature.

If the last code equals the second half of the public key, the owner's secret signed this exact file. The script prints GOOD. If one letter is different, the fingerprint picks other numbers. The 14 numbers in the signature no longer fit, so the last code is wrong. The script prints BAD.

The first check in the animation takes 2,100 fingerprints. The number changes a little with each signature.

## A quantum computer gets little help against fingerprints

Older signatures, such as RSA and ECDSA, rest on math problems that a large quantum computer could solve. As far as the public knows, a computer that large does not exist yet.

This signature rests on fingerprints. The best known quantum attack on them is a faster way to guess, and the speed-up is limited. NIST, the US standards agency, thinks that attackers will [quite likely get little or no advantage](https://csrc.nist.gov/projects/post-quantum-cryptography/faqs) from it.

This signature follows a public NIST standard, [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final). It is designed to resist attacks from a large quantum computer. Researchers have not proved that a fingerprint can never be turned back, so the standard calls that difficulty "presumed".

## The comments in check.sh follow the same climb

| Comment in [check.sh](../check.sh) | What happens there |
|---|---|
| Fingerprint the file | The script fingerprints the file with its name, the key and a random number from the signature. |
| Step 1 | The script fingerprints each of the 14 numbers. Each result climbs 12 levels. On each level, it joins a piece from the signature, and the script fingerprints the pair. Then the 14 results become one code. |
| Step 2 | That code climbs 7 floors. On each floor, it decides how many steps are left in 35 chains. Each step is one more fingerprint. The 35 ends become one code, which climbs 9 levels. |
| Step 3 | The last code must equal the second half of the public key. |

In the animation, the brown boxes are the 14 numbers. On each floor, the thin bars are the 35 chains and the squares are the 9 levels.
