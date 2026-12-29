#!/bin/sh
# Download two upstream archives into a temporary mirror. Never extract or run them.
# The signature represents the demo mirror operator. Neither upstream project uses this key.
set -eu
repo=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
tool=${MINISIGN:-minisign}
mkdir "$work/mirror"
cd "$work"
fetch() {
  curl -fsSL --retry 2 "$1" -o "mirror/$2"
  if command -v sha256sum >/dev/null; then got=$(sha256sum <"mirror/$2"); else got=$(shasum -a 256 <"mirror/$2"); fi
  [ "${got%% *}" = "$3" ] || { echo "Unexpected download for $2" >&2; exit 1; }
  printf '%s  %s\n' "$3" "$2" >> tools-1.sha256
}
fetch https://github.com/BurntSushi/ripgrep/releases/download/16.0.0/ripgrep-16.0.0-aarch64-apple-darwin.tar.gz ripgrep-16.0.0.tar.gz \
  5a145656d5067144001bfce6648767fd3254599aa736f1ffdb7fb907760b8ca1
fetch https://github.com/astral-sh/uv/releases/download/0.14.0/uv-aarch64-apple-darwin.tar.gz uv-0.14.0.tar.gz \
  9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1
"$tool" -G -W -p mirror.pub -s demo.key >/dev/null
"$tool" -S -W -s demo.key -m tools-1.sha256
rm demo.key
cp "$repo/check.sh" "$repo/sums.sh" .
key=$(sed -n 2p mirror.pub)
list=tools-1.sha256
sh sums.sh "$key" "$list" "$list" mirror/ripgrep-16.0.0.tar.gz mirror/uv-0.14.0.tar.gz
if [ "${1:-}" = --record ]; then
  export MIRROR_DIR="$work"
  cd "$repo"
  vhs demo/hero.tape
else
  printf x >> mirror/uv-0.14.0.tar.gz
  code=0
  sh sums.sh "$key" "$list" "$list" mirror/ripgrep-16.0.0.tar.gz mirror/uv-0.14.0.tar.gz 2>result || code=$?
  cat result >&2
  if [ "$code" != 1 ] || ! grep -Fxq 'GOOD: ripgrep-16.0.0.tar.gz matches the signed list.' result ||
    ! grep -Fxq 'BAD: uv-0.14.0.tar.gz differs from the signed list.' result; then
    echo "Expected GOOD for ripgrep and BAD for the changed uv copy." >&2
    exit 1
  fi
fi
