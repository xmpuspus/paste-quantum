#!/bin/sh
# Puts the current check.sh into install.sh. Run it when check.sh or tinycat changes.
# If tinycat changed, it also signs it again with a new key, and then it deletes that key.
set -eu
cd "$(dirname "$0")"
PQ_HOME=$(mktemp -d); PQ_PASSWORD=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
export PQ_HOME PQ_PASSWORD
trap 'rm -rf "$PQ_HOME"' EXIT

owner=$(sed -n 's/^PQ_OWNER=//p' install.sh 2>/dev/null || true)
if sh ../check.sh "$owner" release/tinycat-1.0.0 release/tinycat-1.0.0.sig >/dev/null 2>&1; then
  echo "$owner" >"$PQ_HOME/public.txt"
else
  sh ../sign.sh new >/dev/null
  sh ../sign.sh release/tinycat-1.0.0
fi
cp install-without-check.sh "$PQ_HOME/install.sh"
sh ../sign.sh add "$PQ_HOME/install.sh" >/dev/null

# Add the two lines that a person adds by hand: get the signature, then check it.
awk '
  /^# Installs tinycat/ { print "# Installs tinycat, a toy. This is the script after \"sh sign.sh add\" and two new lines."; next }
  { print }
  /curl -fsSL "\$url" -o "\$file"/ {
    print "  curl -fsSL \"$url.sig\" -o \"$file.sig\""
    print "  pq_check \"$PQ_OWNER\" \"$file\" \"$file.sig\" \"${url##*/}\" || { echo \"Stopped. tinycat was not installed.\"; exit 1; }"
  }' "$PQ_HOME/install.sh" >"$PQ_HOME/done.sh"
grep -q '^  pq_check "\$PQ_OWNER"' "$PQ_HOME/done.sh" || { echo "The download line changed, so nobody calls the check. Fix make.sh." >&2; exit 1; }
cat "$PQ_HOME/done.sh" >install.sh
echo "example/install.sh is up to date."
