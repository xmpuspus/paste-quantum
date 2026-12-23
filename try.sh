#!/bin/sh
# See paste-quantum work on your own computer. It installs nothing and removes its files at the end.
#   curl -fsSL https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/try.sh | sh
set -eu

main() {
  url=${PQ_TRY_URL:-https://raw.githubusercontent.com/xmpuspus/paste-quantum/main}
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  cd "$tmp"
  for f in check.sh example/install.sh example/release/tinycat-1.0.0 example/release/tinycat-1.0.0.sig; do
    curl -fsSL "$url/$f" -o "${f##*/}"
  done
  owner=$(sed -n 's/^PQ_OWNER=//p' install.sh)

  echo "1. A small program, just as its owner signed it:"
  code=0; sh check.sh "$owner" tinycat-1.0.0 tinycat-1.0.0.sig || code=$?
  [ $code = 0 ] || { echo "That was not the expected answer. Tell us about your system: https://github.com/xmpuspus/paste-quantum/issues"; exit 1; }

  # "Hello!" becomes "Hellp!". One letter is enough.
  sed 's/Hello!/Hellp!/' tinycat-1.0.0 >changed && mv changed tinycat-1.0.0
  echo
  echo "2. The same program after somebody changed one letter:"
  code=0; sh check.sh "$owner" tinycat-1.0.0 tinycat-1.0.0.sig || code=$?
  [ $code = 1 ] || { echo "That was not the expected answer. Tell us about your system: https://github.com/xmpuspus/paste-quantum/issues"; exit 1; }

  echo
  echo "That was a post-quantum signature check, in $(sed -n '/^# ---- paste-quantum/,/^# ---- end/p' check.sh | wc -l | tr -d ' ') lines of shell."
}

main "$@"
