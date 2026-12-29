#!/bin/sh
# First run sh add.sh --sums on a copy of this file. This example needs a trusted release URL and an install folder.
set -eu
main() {
  : "${APP_URL:?set the base URL}" "${APP_BIN:?set the install folder}"
  name=app.tar.gz list=SHA256SUMS-1
  folder=$(mktemp -d)
  trap 'rm -rf "$folder"' EXIT
  for item in "$name" "$list" "$list.minisig2"; do
    curl -fsSL "$APP_URL/$item" -o "$folder/$item" || exit 1
  done
  # shellcheck disable=SC2154
  pq_sums "$PQ_OWNER" "$folder/$list" "$list" "$folder/$name" || exit 1
  tar -xzf "$folder/$name" -C "$folder" app
  [ -f "$folder/app" ] && [ ! -L "$folder/app" ] || { echo "The archive must contain a regular file named app." >&2; exit 1; }
  mkdir -p "$APP_BIN"
  [ ! -d "$APP_BIN/app" ] || { echo "The command path is a directory." >&2; exit 1; }
  chmod +x "$folder/app"
  mv "$folder/app" "$APP_BIN/app"
}
main "$@"
