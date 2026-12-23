#!/bin/sh
# Puts the current check.sh into install.sh. Run it when check.sh or tinycat changes.
# If tinycat changed, it also signs it again with a new key, and then it deletes that key.
set -eu
cd "$(dirname "$0")"
PQ_HOME=$(mktemp -d); PQ_PASSWORD=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
export PQ_HOME PQ_PASSWORD
trap 'rm -rf "$PQ_HOME"' EXIT

key=$(sed -n 's/^PQ_OWNER=//p' install.sh 2>/dev/null || true)
if sh ../check.sh "$key" release/tinycat-1.0.0 release/tinycat-1.0.0.sig >/dev/null 2>&1; then
  echo "$key" >"$PQ_HOME/public.txt"
else
  sh ../sign.sh new >/dev/null
  sh ../sign.sh release/tinycat-1.0.0
fi
cp install-without-check.sh install.sh
sh ../sign.sh add install.sh >/dev/null

# Add the two lines that a person adds by hand: get the signature, then check it.
awk '
  /^# Installs tinycat/ { print "# Installs tinycat, a toy. This is the script after \"sh sign.sh add\" and two new lines."; next }
  { print }
  /-o "\$tmp\/\$file"$/ {
    print "  curl -fsSL \"$url/$file.sig\" -o \"$tmp/$file.sig\""
    print "  pq_check \"$PQ_OWNER\" \"$tmp/$file\" \"$tmp/$file.sig\" || { echo \"Stopped. tinycat was not installed.\"; exit 1; }"
  }' install.sh >"$PQ_HOME/install.sh"
cat "$PQ_HOME/install.sh" >install.sh
echo "example/install.sh is up to date."
