#!/bin/sh
# paste-quantum, the owner's side: make a key, sign a release, add the check to an install script.
#
#   sh sign.sh new                make your key (once)
#   sh sign.sh add install.sh     put your public key and the check into your install script (once)
#   sh sign.sh FILE...            sign files (each release). Writes FILE.sig next to each one
#
# The secret key stays in ~/.paste-quantum, or in the folder PQ_HOME. OpenSSL 3.5 or newer does the signing.
# It asks for your password. A script can set PQ_PASSWORD instead.
set -eu
umask 077
home=${PQ_HOME:-$HOME/.paste-quantum}
here=$(cd "$(dirname "$0")" && pwd)
die() { echo "$1" >&2; exit 2; }

# Keep the password out of the environment, because every program that we start could read it there.
unset password once
given=${PQ_PASSWORD+yes} password=${PQ_PASSWORD-}
unset PQ_PASSWORD

ssl=
for try in "${OPENSSL:-openssl}" /opt/homebrew/opt/openssl/bin/openssl /usr/local/opt/openssl/bin/openssl; do
  if "$try" list -signature-algorithms 2>/dev/null | grep -q SLH-DSA-SHA2-128s; then ssl=$try; break; fi
done
need_ssl() { [ -n "$ssl" ] || die "Signing needs OpenSSL 3.5 or newer. On a Mac: brew install openssl"; }

ask() {
  [ -z "$given" ] || return 0
  [ -t 0 ] || die "Set PQ_PASSWORD, because there is no keyboard to ask."
  printf '%s' "$1" >&2
  trap 'stty echo' EXIT; trap 'stty echo; exit 130' INT
  stty -echo; IFS= read -r password; stty echo
  trap - EXIT INT; echo >&2
}
# printf is part of the shell, so the password does not show in the process list.
ssl_with_password() { printf '%s\n' "$password" | "$ssl" "$@"; }

new() {
  need_ssl
  [ ! -e "$home/secret.pem" ] || die "You already have a key in $home. Move it away first if you really want a new one."
  ask "Choose a password for your new key: "; once=$password
  ask "Type it again: "; [ "$password" = "$once" ] || die "The two passwords are different. Nothing was made."
  [ ${#password} -ge 8 ] || die "The password needs 8 characters or more."
  mkdir -p "$home"
  work=$(mktemp -d "$home/new.XXXXXX"); trap 'rm -rf "$work"' EXIT
  ssl_with_password genpkey -algorithm SLH-DSA-SHA2-128s -aes-256-cbc -pass stdin -out "$work/first.pem"
  # Wrap the key again with 600,000 rounds, because genpkey uses 2,048 and has no option for it.
  printf '%s\n%s\n' "$password" "$password" | "$ssl" pkcs8 -topk8 -v2 aes-256-cbc -iter 600000 \
    -in "$work/first.pem" -passin stdin -passout stdin -out "$work/secret.pem"
  ssl_with_password pkey -in "$work/secret.pem" -passin stdin -pubout -outform DER -out "$work/public.der"
  tail -c 32 "$work/public.der" | od -An -v -tx1 | tr -d ' \n' >"$work/public.txt"
  [ "$(wc -c <"$work/public.txt")" -eq 64 ] || die "OpenSSL did not give a public key, so there is no new key."
  # ln refuses to replace a key that somebody made in the meantime.
  ln "$work/secret.pem" "$home/secret.pem" 2>/dev/null ||
    { [ ! -e "$home/secret.pem" ] && cp "$work/secret.pem" "$home/secret.pem"; } || die "Could not save the key in $home."
  mv "$work/public.txt" "$home/public.txt"

  case $home in "$HOME"/*) short="~${home#"$HOME"}";; *) short=$home;; esac
  echo "Your public key, safe to share:"
  echo "  $(cat "$home/public.txt")"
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
    made=$f.sig.paste-quantum.tmp; trap 'rm -f -- "$made"' EXIT
    ssl_with_password pkeyutl -sign -rawin -inkey "$home/secret.pem" -passin stdin -in "$f" -out "$made" \
      -pkeyopt "hexcontext-string:$label" || die "Signing $f failed. Is the password right?"
    # Read it back with the same check that your users run.
    sh "$here/check.sh" "$(cat "$home/public.txt")" "$f" "$made" >/dev/null || die "The new signature of $f did not pass."
    chmod -- 644 "$made"; mv -f -- "$made" "$f.sig"
    echo "Signed $name"
  done
}

add() {
  [ $# = 1 ] && [ -f "$1" ] || die "Say which script: sh sign.sh add install.sh"
  [ ! -h "$1" ] || die "$1 is a link. Give the real file."
  [ -f "$home/public.txt" ] || die "Make a key first: sh sign.sh new"
  ! grep -q '^# ---- paste-quantum' "$1" || die "$1 already has the check."
  case $(head -n 1 "$1") in '#!'*) first=1;; *) first=0;; esac
  # Build the new script beside the old one and swap them at the end, so a crash leaves the old one whole.
  made=$1.paste-quantum.tmp; trap 'rm -f "$made"' EXIT
  cp -p "$1" "$made"
  { [ $first = 0 ] || head -n 1 "$1"
    echo "PQ_OWNER=$(cat "$home/public.txt")"
    sed -n '/^# ---- paste-quantum/,/^# ---- end of paste-quantum/p' "$here/check.sh"
    tail -n +$((first + 1)) "$1"; } >"$made" || die "Could not write $made. Your script is unchanged."
  grep -q '^# ---- end of paste-quantum' "$made" || die "Could not write $made. Your script is unchanged."
  mv -f "$made" "$1"
  echo "Added the check to $1."
  echo "Add two lines after the download, before anything opens the file:"
  echo '  curl -fsSL "$url.sig" -o "$file.sig"'
  echo '  pq_check "$PQ_OWNER" "$file" "$file.sig" "${url##*/}" || exit 1'
  echo "Do not put them inside ( ), \$( ) or a pipe."
  echo "There, exit 1 does not stop the whole script."
}

case ${1:-} in
  new) new;;
  add) shift; add "$@";;
  ''|-h|--help|help) sed -n '2,10s/^# \{0,1\}//p' "$0";;
  *) sign "$@";;
esac
