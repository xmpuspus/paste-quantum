#!/bin/sh
# Puts the current check.sh into install.sh. Run it when check.sh changes.
#   sh example/make.sh
# If tinycat changed, sign it again with a new key. This needs minisign 2, and it deletes the key at the end.
#   sh example/make.sh new
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
release=release/tinycat-1.0.0

if [ "${1:-}" = new ]; then
  minisign=${MINISIGN:-minisign}
  "$minisign" -G -W -p "$work/me.pub" -s "$work/me.key" >/dev/null
  "$minisign" -S -W -s "$work/me.key" -x "$work/sig" -m "$release" >/dev/null
  owner=$(sed -n 2p "$work/me.pub")
else
  cp "$release.minisig2" "$work/sig"
  owner=$(sed -n 's/^PQ_OWNER="\(.*\)"$/\1/p' install.sh)
fi
sh ../check.sh "$owner" "$release" "$work/sig" || { echo "If you changed tinycat, run: sh example/make.sh new" >&2; exit 1; }

cp install-without-check.sh "$work/install.sh"
sh ../add.sh "$work/install.sh" "$owner" >/dev/null

# Add the two lines that a person adds by hand: get the signature, then check it.
awk '
  /^# Installs tinycat/ { print "# Installs tinycat, a toy. This is the script after \"sh add.sh\" and two new lines."; next }
  { print }
  /curl -fsSL "\$url" -o "\$file"/ {
    print "  { curl -fsSL \"$url.minisig2\" -o \"$file.minisig2\" &&"
    print "    pq_check \"$PQ_OWNER\" \"$file\" \"$file.minisig2\" \"${url##*/}\"; } || { rm -f \"$file\"; echo \"tinycat was not installed.\"; exit 1; }"
  }' "$work/install.sh" >"$work/done.sh"
grep -q '^    pq_check "\$PQ_OWNER"' "$work/done.sh" || { echo "The download line changed, so nobody calls the check. Fix make.sh." >&2; exit 1; }
cat "$work/done.sh" >install.sh
cat "$work/sig" >"$release.minisig2"
echo "example/install.sh is up to date."
