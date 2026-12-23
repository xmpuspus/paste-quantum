#!/bin/sh
# Installs tinycat, a toy. This is the script before "sh sign.sh add".
set -eu

main() {
  url=${TINYCAT_URL:-https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/example/release}
  bin=${TINYCAT_BIN:-$HOME/.local/bin}
  file=tinycat-1.0.0
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT

  echo "Downloading $file"
  curl -fsSL "$url/$file" -o "$tmp/$file"

  mkdir -p "$bin"
  chmod +x "$tmp/$file"
  mv "$tmp/$file" "$bin/tinycat"
  echo "Installed tinycat in $bin"
}

# The work starts on the last line, so a download that breaks off installs nothing.
main "$@"
