#!/bin/sh
PQ_OWNER="U0ydRlJ3Uy3xJsptM2tr86nOaqWhSI5o4elYp++ejCcWZNd/5ECdRQ8J"
# ---- paste-quantum 0.2.0 ---- https://github.com/xmpuspus/paste-quantum
# shellcheck disable=SC2015,SC2016,SC2059
pq_check() (
  say() { if [ -t 2 ] && [ -z "${NO_COLOR:-}" ]; then printf '\033[1;%sm%s\033[0m: %s\n' "$@"; else shift; printf '%s: %s\n' "$@"; fi >&2; }
  cannot() { say 33 STOP "$1, so nothing was checked."; exit 2; }
  bad() { say 31 BAD "$1 Do not use it."; exit 1; }
  sum() { o=$(sh -c "$sha") && printf %.64s "$o"; }
  raw() { awk -v h="$1" 'BEGIN { for (i = 0; i < 256; i++) o[sprintf("%02x", i)] = sprintf("\\%03o", i)
          for (i = 1; i < length(h); i += 2) printf "%s", o[substr(h, i, 2)] }'; }
  [ $# -ge 2 ] || cannot "it needs a public key and a file"
  export LC_ALL=C; keys=$1 file=$2 sig=${3:-$2.minisig2} name=${4:-${2##*/}}
  case $keys in *[!A-Za-z0-9+/\ ]*) cannot "the public key is not a minisign key";; esac
  [ -f "$file" ] && [ -r "$file" ] || cannot "the file is missing or cannot be read"
  [ -f "$sig" ] && [ -r "$sig" ] || cannot "the signature is missing or cannot be read"
  for tool in awk cut wc mktemp; do command -v $tool >/dev/null 2>&1 || cannot "this computer has no $tool"; done
  if sh -c 'command -v sha256sum' >/dev/null 2>&1; then sha=sha256sum; else sha="shasum -a 256"; fi
  [ "$(wc -c <"$sig")" -le 20000 ] || cannot "the signature is too big"

  # A signature file has a comment, the signature, and a signed comment with the file name.
  # Find the key that made it, and print that key and the signature as hex. Print the signed comment below them.
  all=$(awk -v keys="$keys" '
  function hex(t,  i, v, out) { if (t ~ /[^A-Za-z0-9+\/]/) return ""             # 4 letters are 3 bytes
    for (i = 1; i <= length(t); i++) { v = v * 64 + val[substr(t, i, 1)]; if (i % 4 == 0) { out = out sprintf("%06x", v); v = 0 } }
    return out }
  BEGIN { for (i = 0; i < 64; i++) val[substr("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", i + 1, 1)] = i
    n = split(keys, key, " "); if (!n) bye = 5; for (i = 1; i <= n; i++) { k = hex(key[i])
      if (length(key[i]) != 56 || substr(k, 1, 4) != "534c") { bye = 5; exit }   # it must start with SL
      owner[substr(k, 1, 20)] = substr(k, 21) } }
  { sub(/\r$/, "") } NR == 2 { s = $0 } NR == 3 { note = $0 }
  END { if (bye) exit bye
    if (length(s) != 10488 || (s = hex(s)) !~ /^534c/ || !sub(/^trusted comment: /, "", note)) exit 6
    if (!((k = substr(s, 1, 20)) in owner)) exit 7
    print owner[k] substr(s, 21); print note }' <"$sig") && code=0 || code=$?
  case $code in 0) ;; 5) cannot "the public key is not from minisign 2";; 6) cannot "that is not a minisign 2 signature";;
    7) bad "another key signed this file.";; *) cannot "the signature cannot be read";; esac
  key=$(printf %.64s "$all") && r=$(printf %.96s "$all" | cut -c65-) && [ "${#key} ${#r}" = "64 32" ] || cannot "a step failed"

  # The comment must hold one file name. Take it from the same text that goes into the fingerprint below.
  note=$(printf '%s\n' "$all" | awk 'NR == 2') && named=$(printf '%s\n' "$note" | awk '{ n = split($0, part, "\t")
    for (i = 1; i <= n; i++) if (sub(/^file:/, "", part[i])) { names++; last = part[i] } }
    END { print names + 0 ":" last }') && [ -n "$note" ] && [ -n "$named" ] || cannot "a step failed"
  [ "$named" = "1:$name" ] || bad "the signature is for another file name."

  # The owner signed the fingerprint of the file and the comment, with the label "minisign" in front.
  h=$(sum <"$file") &&
  m=$(raw "$r${key}00086d696e697369676e$h") && d=$( { printf "$m"; printf %s "$note"; } | sum) &&
  m=$(raw "$r$(printf %.32s "$key")${d}00000000") && e=$(printf "$m" | sum) &&
  [ "${#h} ${#d} ${#e}" = "64 64 64" ] || cannot "the file cannot be read, or a step failed"

  # Work in a new empty folder, and stop if there is none.
  tmp=$(mktemp -d) && [ -n "$tmp" ] && cd "$tmp" && tmp=$(pwd) || cannot "there is no temporary folder"
  trap 'rm -rf "$tmp"' EXIT

  # From here on it is only fingerprints of fingerprints, until one is left. That one must be the key.
  printf '%s\n' "$all" | awk -v key="$key" -v d="$e" -v sha="$sha" '
  function escape(h,  i, t) { for (i = 1; i < length(h); i += 2) t = t oct[substr(h, i, 2)]; return t }
  function bits(h,  i, t) { for (i = 1; i <= length(h); i++) t = t bin[substr(h, i, 1)]; return t }
  function number(b,  i, v) { v = 0; for (i = 1; i <= length(b); i++) v = v * 2 + substr(b, i, 1); return v }
  function hex64(b,  i, t) { while (length(b) < 64) b = "0" b
    for (i = 1; i < 64; i += 16) t = t sprintf("%04x", number(substr(b, i, 16))); return t }
  function piece(at) { return substr(sig, at * 2 + 1, 32) }                # 16 bytes of the signature
  function pair(x, i, other) { return i % 2 ? other x : x other }          # left and right, in order
  function place(kind, a, b, c) {                                          # every fingerprint covers its place,
    return sprintf("%02x%s%02x%08x%08x%08x", floor, tree, kind, a, b, c) }  # so no piece can move
  function fingerprint(n,  i, cmd, line) {                                 # of todo[0..n-1], into done[]
    cmd = "set -e"
    for (i = 0; i < n; i++) cmd = cmd "; printf \"" start escape(todo[i]) "\" >" i
    cmd = cmd "; " sha; for (i = 0; i < n; i++) cmd = cmd " " i
    for (i = 0; i < n; i++) { if ((cmd | getline line) <= 0) exit 2; done[i] = substr(line, 1, 32) }
    close(cmd) }
  BEGIN {
    for (i = 0; i < 256; i++) oct[sprintf("%02x", i)] = sprintf("\\%03o", i)
    for (i = 0; i < 16; i++) { x = sprintf("%x", i); val[x] = i
      bin[x] = int(i / 8) % 2 "" int(i / 4) % 2 "" int(i / 2) % 2 "" i % 2 }
    start = escape(substr(key, 1, 32)); for (i = 0; i < 48; i++) start = start "\\000" }
  NR == 1 { sig = substr($0, 65) }
  END {
    # Step 1. The file fingerprint picks 14 secret pieces. Climb 12 levels from each one.
    path = substr(bits(substr(d, 43, 14)), 3); leaf = number(substr(bits(substr(d, 57, 4)), 8))
    floor = 0; tree = hex64(path)
    for (i = 0; i < 14; i++) { pick[i] = number(bits(substr(d, i * 3 + 1, 3))); spot[i] = i * 4096 + pick[i]
      todo[i] = place(3, leaf, 0, spot[i]) piece(16 + i * 208) }
    fingerprint(14); for (i = 0; i < 14; i++) got[i] = done[i]
    for (up = 1; up <= 12; up++) {
      for (i = 0; i < 14; i++) { spot[i] = int(spot[i] / 2)
        todo[i] = place(3, leaf, up, spot[i]) pair(got[i], pick[i], piece(16 + i * 208 + up * 16)); pick[i] = int(pick[i] / 2) }
      fingerprint(14); for (i = 0; i < 14; i++) got[i] = done[i] }
    all = ""; for (i = 0; i < 14; i++) all = all got[i]
    todo[0] = place(4, leaf, 0, 0) all; fingerprint(1); top = done[0]

    # Step 2. Climb 7 floors. On each floor, finish 35 chains, then go up 9 levels.
    for (floor = 0; floor < 7; floor++) {
      tree = hex64(path); base = 2928 + floor * 704; sum = 0
      for (i = 0; i < 32; i++) { from[i] = val[substr(top, i + 1, 1)]; sum += 15 - from[i] }
      x = sprintf("%03x", sum); for (i = 0; i < 3; i++) from[32 + i] = val[substr(x, i + 1, 1)]
      for (i = 0; i < 35; i++) got[i] = piece(base + i * 16)
      for (link = 0; link < 15; link++) { n = 0
        for (i = 0; i < 35; i++) if (from[i] <= link) { who[n] = i; todo[n++] = place(0, leaf, i, link) got[i] }
        if (n) fingerprint(n); for (i = 0; i < n; i++) got[who[i]] = done[i] }
      all = ""; for (i = 0; i < 35; i++) all = all got[i]
      todo[0] = place(1, leaf, 0, 0) all; fingerprint(1); top = done[0]; side = leaf
      for (up = 1; up <= 9; up++) { next_side = int(side / 2)
        todo[0] = place(2, 0, up, next_side) pair(top, side, piece(base + 544 + up * 16)); side = next_side
        fingerprint(1); top = done[0] }
      leaf = number(substr(path, length(path) - 8)); path = substr(path, 1, length(path) - 9) }

    # Step 3. One fingerprint is left. It must be the second half of the public key.
    if (length(top) == 32 && top == substr(key, 33)) exit 3; exit 4 }' && code=0 || code=$?
  # A tool that does nothing also says 0, so only a 3 is GOOD. The last line answers again, for scripts that change `exit`.
  case "$code $named" in "3 1:$name") say 32 GOOD "the owner of this key signed $name.";;
    4\ *) bad "the owner did not sign this file.";; *) cannot "a step failed";; esac
  [ "$code $named" = "3 1:$name" ]
)
# ---- end of paste-quantum ----
# Installs tinycat, a toy. This is the script after "sh add.sh" and two new lines.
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
  { curl -fsSL "$url.minisig2" -o "$file.minisig2" &&
    pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; echo "tinycat was not installed."; exit 1; }

  mkdir -p "$bin"
  chmod +x "$file"
  mv "$file" "$bin/tinycat"
  echo "Installed tinycat in $bin"
}

# The work starts on the last line, so a download that breaks off installs nothing.
main "$@"
