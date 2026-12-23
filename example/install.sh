#!/bin/sh
PQ_OWNER=fdabbe924331a6447cbc10d5419283b1f7d164e829abb9a4555e3868bd80552c
# ---- paste-quantum 0.1.0 ---- https://github.com/xmpuspus/paste-quantum
pq_check() (
  cannot() { echo "STOP: $1, so nothing was checked." >&2; exit 2; }
  [ $# -ge 3 ] || cannot "it needs a public key, a file and a signature"
  export LC_ALL=C; key=$1 file=$2 sig=$3 name=${4:-${2##*/}}
  hex() { od -An -v -tx1 | tr -d ' \n'; }
  raw() { awk -v h="$1" 'BEGIN { for (i = 0; i < 256; i++) o[sprintf("%02x", i)] = sprintf("\\%03o", i)
          for (i = 1; i < length(h); i += 2) printf "%s", o[substr(h, i, 2)] }'; }
  case $key in *[!0-9a-f]*) cannot "the public key is not made of 0-9 and a-f";; esac
  [ ${#key} = 64 ] || cannot "the public key must have 64 characters"
  [ -f "$file" ] && [ -f "$sig" ] || cannot "the file or its signature is missing"
  [ -r "$file" ] && [ -r "$sig" ] || cannot "the file or its signature cannot be read"
  for tool in awk od tr cut cat wc mktemp; do command -v $tool >/dev/null 2>&1 || cannot "this computer has no $tool"; done
  if sh -c 'command -v sha256sum' >/dev/null 2>&1; then sha=sha256sum; else sha="shasum -a 256"; fi
  [ "$(wc -c <"$sig")" -eq 7856 ] && s=$(hex <"$sig") && [ ${#s} = 15712 ] || { echo "BAD: the signature has the wrong size."; exit 1; }
  n=$(printf %s "$name" | hex); [ ${#n} -le 510 ] || cannot "the file name is too long"

  # Fingerprint the file together with its name, so an old release cannot pose as a new one.
  # If the file cannot be read to its end, the extra text spoils the fingerprint.
  r=$(printf %.32s "$s"); label=$(printf '00%02x%s' $((${#n} / 2)) "$n")
  d=$( { printf "$(raw "$r$key$label")"; cat <"$file" || echo unreadable; } | sh -c "$sha" | cut -c1-64)
  d=$(printf "$(raw "$r$(printf %.32s "$key")$d")\000\000\000\000" | sh -c "$sha" | cut -c1-60)

  # Work in a new empty folder, and stop if there is none.
  tmp=$(mktemp -d) && [ -n "$tmp" ] && cd "$tmp" && tmp=$(pwd) || cannot "there is no temporary folder"
  trap 'rm -rf "$tmp"' EXIT

  # From here on it is only fingerprints of fingerprints, until one is left. That one must be the key.
  [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && color=1 || color=0
  printf %s "$s" | awk -v key="$key" -v d="$d" -v sha="$sha" -v color=$color '
  function say(word, c, rest) { print (color ? "\033[1;" c "m" word "\033[0m" : word) ": " rest }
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
    for (i = 0; i < n; i++) {
      if ((cmd | getline line) <= 0) { print "STOP: a step failed, so nothing was checked." | "cat >&2"; exit 2 }
      done[i] = substr(line, 1, 32) }
    close(cmd) }
  BEGIN {
    for (i = 0; i < 256; i++) oct[sprintf("%02x", i)] = sprintf("\\%03o", i)
    for (i = 0; i < 16; i++) { x = sprintf("%x", i); val[x] = i
      bin[x] = int(i / 8) % 2 "" int(i / 4) % 2 "" int(i / 2) % 2 "" i % 2 }
    start = escape(substr(key, 1, 32)); for (i = 0; i < 48; i++) start = start "\\000" }
  { sig = sig $0 }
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
    if (length(top) == 32 && top == substr(key, 33)) { say("GOOD", 32, "the owner of this key signed this file."); exit 0 }
    say("BAD", 31, "the owner did not sign this file, or the name was changed."); exit 1
  }'
)
# ---- end of paste-quantum ----
# Installs tinycat, a toy. This is the script after "sh sign.sh add" and two new lines.
set -eu

main() {
  url=${TINYCAT_URL:-https://raw.githubusercontent.com/xmpuspus/paste-quantum/main/example/release}
  bin=${TINYCAT_BIN:-$HOME/.local/bin}
  file=tinycat-1.0.0
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT

  echo "Downloading $file"
  curl -fsSL "$url/$file" -o "$tmp/$file"
  curl -fsSL "$url/$file.sig" -o "$tmp/$file.sig"
  pq_check "$PQ_OWNER" "$tmp/$file" "$tmp/$file.sig" || { echo "Stopped. tinycat was not installed."; exit 1; }

  mkdir -p "$bin"
  chmod +x "$tmp/$file"
  mv "$tmp/$file" "$bin/tinycat"
  echo "Installed tinycat in $bin"
}

# The work starts on the last line, so a download that breaks off installs nothing.
main "$@"
