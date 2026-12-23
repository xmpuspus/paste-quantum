#!/bin/sh
# paste-quantum, the owner's side: make a key, sign a release, add the check to an install script.
#
#   sh sign.sh new                make your key (once)
#   sh sign.sh FILE...            sign files (each release). Writes FILE.sig next to each one
#   sh sign.sh add install.sh     put your public key and the check into your install script (once)
#
# The secret key stays in ~/.paste-quantum, or in the folder PQ_HOME. OpenSSL 3.5 or newer does the signing.
set -eu
home=${PQ_HOME:-$HOME/.paste-quantum}
here=$(cd "$(dirname "$0")" && pwd)
die() { echo "$1" >&2; exit 2; }

ssl=
for try in "${OPENSSL:-openssl}" /opt/homebrew/opt/openssl/bin/openssl /usr/local/opt/openssl/bin/openssl; do
  if "$try" list -signature-algorithms 2>/dev/null | grep -q SLH-DSA-SHA2-128s; then ssl=$try; break; fi
done
need_ssl() { [ -n "$ssl" ] || die "Signing needs OpenSSL 3.5 or newer. On a Mac: brew install openssl"; }

# The password goes to OpenSSL through the environment, so it does not show in the process list.
ask() {
  [ -n "${PQ_PASSWORD+set}" ] && { export PQ_PASSWORD; return; }
  [ -t 0 ] || die "Set PQ_PASSWORD, because there is no keyboard to ask."
  printf '%s' "$1" >&2; stty -echo; trap 'stty echo' EXIT INT
  IFS= read -r PQ_PASSWORD; stty echo; trap - EXIT INT; echo >&2; export PQ_PASSWORD
}

new() {
  need_ssl
  [ ! -e "$home/secret.pem" ] || die "You already have a key in $home. Move it away first if you really want a new one."
  ask "Choose a password for your new key: "
  [ ${#PQ_PASSWORD} -ge 8 ] || die "The password needs 8 characters or more."
  umask 077; mkdir -p "$home"
  "$ssl" genpkey -algorithm SLH-DSA-SHA2-128s -aes-256-cbc -pass env:PQ_PASSWORD -out "$home/secret.pem"
  "$ssl" pkey -in "$home/secret.pem" -passin env:PQ_PASSWORD -pubout -outform DER |
    tail -c 32 | od -An -v -tx1 | tr -d ' \n' >"$home/public.txt"
  echo "Your public key, safe to share:"
  echo "  $(cat "$home/public.txt")"
  case $home in "$HOME"/*) short="~${home#"$HOME"}";; *) short=$home;; esac
  echo "Your secret key:"
  echo "  $short/secret.pem"
  echo "Keep a copy in a safe place. Never put it on GitHub."
}

sign() {
  need_ssl
  [ -f "$home/secret.pem" ] || die "Make a key first: sh sign.sh new"
  for f in "$@"; do [ -f "$f" ] || die "There is no file $f."; done
  ask "Password for your key: "
  for f in "$@"; do
    name=${f##*/}
    label=$(printf %s "$name" | od -An -v -tx1 | tr -d ' \n')
    "$ssl" pkeyutl -sign -rawin -inkey "$home/secret.pem" -passin env:PQ_PASSWORD -in "$f" -out "$f.sig" \
      -pkeyopt "hexcontext-string:$label" || die "Signing $f failed."
    # Read it back with the same check that your users run.
    sh "$here/check.sh" "$(cat "$home/public.txt")" "$f" "$f.sig" >/dev/null || die "The new signature of $f did not pass."
    echo "Signed $name"
  done
}

add() {
  [ $# = 1 ] && [ -f "$1" ] || die "Say which script: sh sign.sh add install.sh"
  [ -f "$home/public.txt" ] || die "Make a key first: sh sign.sh new"
  ! grep -q '^# ---- paste-quantum' "$1" || die "$1 already has the check."
  case $(head -n 1 "$1") in '#!'*) first=1;; *) first=0;; esac
  made=$(mktemp)
  { head -n "$first" "$1"
    echo "PQ_OWNER=$(cat "$home/public.txt")"
    sed -n '/^# ---- paste-quantum/,/^# ---- end of paste-quantum/p' "$here/check.sh"
    tail -n +$((first + 1)) "$1"; } >"$made"
  cat "$made" >"$1"; rm -f "$made"
  echo "Added the check to $1."
  echo "Now add two lines after the line that downloads your file:"
  echo '  curl -fsSL "$url.sig" -o "$file.sig"'
  echo '  pq_check "$PQ_OWNER" "$file" "$file.sig" || exit 1'
}

case ${1:-} in
  new) new;;
  add) shift; add "$@";;
  ''|-h|--help|help) sed -n '2,9s/^# \{0,1\}//p' "$0";;
  *) sign "$@";;
esac
