#!/bin/sh
# See paste-quantum work on your own computer. It installs nothing and removes its files at the end.
#   curl -fsSL https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/try.sh | sh
set -eu

main() {
  url=${PQ_TRY_URL:-https://raw.githubusercontent.com/xmpuspus/paste-quantum/main}
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  cd "$tmp"
  curl -fsSL "$url/check.sh" -o check.sh
  curl -fsSL "$url/example/install.sh" -o install.sh
  curl -fsSL "$url/example/release/tinycat-1.0.0" -o tinycat-1.0.0
  curl -fsSL "$url/example/release/tinycat-1.0.0.sig" -o tinycat-1.0.0.sig
  key=$(sed -n 's/^PQ_OWNER=//p' install.sh)

  echo "1. A small program, just as its owner signed it:"
  sh check.sh "$key" tinycat-1.0.0 tinycat-1.0.0.sig | sed 's/^/     /'

  # "Hello!" becomes "Hellp!". One letter is enough.
  sed 's/Hello!/Hellp!/' tinycat-1.0.0 >changed && mv changed tinycat-1.0.0
  echo "2. The same program after somebody changed one letter:"
  sh check.sh "$key" tinycat-1.0.0 tinycat-1.0.0.sig | sed 's/^/     /' || true

  echo
  echo "That was a post-quantum signature check, in $(sed -n '/^# ---- paste-quantum/,/^# ---- end/p' check.sh | wc -l | tr -d ' ') lines of shell."
}

main "$@"
