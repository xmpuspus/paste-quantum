#!/bin/sh
# Gets minisign for the tests on GitHub, and prints where it is. It checks the download with check.sh first.
#   MINISIGN=$(sh tests/get-minisign.sh FOLDER)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
folder=$1
case ${2:-} in ""|--verify-only) ;; *) exit 2;; esac
version=2.0.1
# The author's key, from https://github.com/jedisct1/minisign/releases/tag/2.0.0
owner=U0ydTozIP3s57PgrY/1q9ZDA1h28+6Yg2Omth5KCXI18cSA/YcLZe3ks
# We test check.sh here, so it cannot be the only guard. The checksums are a second one.
case $(uname -s) in
  Darwin) name=minisign-$version-macos.zip sha=ee31659a00637be255009ebfe056a3cd99d7fce08bc4e48dfdabf7e89c95aea6;;
  Linux) name=minisign-$version-linux.tar.gz sha=a6e6f0eb5affcd13b730fcd04acc0537c9260ef03eee0b510af2c35255c4273d;;
  *) echo "This is only for macOS and Linux." >&2; exit 1;;
esac
mkdir -p "$folder"; cd "$folder"
for f in "$name" "$name.minisig2"; do
  curl -fsSL --retry 3 "https://github.com/jedisct1/minisign/releases/download/$version/$f" -o "$f"
done
sh "$here/../check.sh" "$owner" "$name"
if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum <"$name"); else got=$(shasum -a 256 <"$name"); fi
got=${got%% *}
[ "$got" = "$sha" ] || { echo "The checksum of $name is $got." >&2; exit 1; }
if [ "${2:-}" = --verify-only ]; then echo "Verified $name without opening it."; exit 0; fi
case $name in
  *.zip) unzip -qo "$name"; tool=minisign;;
  *) tar -xzf "$name"; tool=minisign-linux/$(uname -m)/minisign;;
esac
chmod +x "$tool"
"./$tool" -v >&2
echo "$PWD/$tool"
