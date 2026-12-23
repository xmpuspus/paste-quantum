#!/bin/sh
# Installs tinycat, a toy. This is the script before "sh sign.sh add".
set -eu

main() {
  name=tinycat-1.0.0
  url=${TINYCAT_URL:-https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/example/release}/$name
  bin=${TINYCAT_BIN:-$HOME/.local/bin}
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  file=$tmp/$name

  echo "Downloading $name"
  curl -fsSL "$url" -o "$file"

  mkdir -p "$bin"
  chmod +x "$file"
  mv "$file" "$bin/tinycat"
  echo "Installed tinycat in $bin"
}

# The work starts on the last line, so a download that breaks off installs nothing.
main "$@"
