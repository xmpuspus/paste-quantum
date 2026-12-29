#!/bin/sh
# paste-quantum, the owner's side: put the check into your install script, and keep it up to date.
#
#   sh add.sh --sums install.sh KEY      include the signed checksum list helper
#   sh add.sh install.sh minisign2.pub    add the check and your public key
#   sh add.sh install.sh                  replace an old copy of the check, and keep the key
#   sh add.sh --same install.sh           is the copy in this script the same as here? (exit 0 or 1)
#
# You can give the key itself in place of the .pub file. For two keys, give "KEY1 KEY2".
# shellcheck disable=SC2016
set -euf  # -f: a star in a key must not turn into file names
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
die() { echo "$1" >&2; exit 2; }
block() { sed -n '/^# ---- paste-quantum/,/^# ---- end of paste-quantum/p' "$1"; }
after_block() { sed '1,/^# ---- end of paste-quantum/d' "$1"; }
whole() { case $(block "$1" 2>/dev/null | sed -n '1p;$p') in '# ---- paste-q'*'# ---- end of paste-q'*) return 0;; esac; return 1; }
version() { sed -n 's/^# ---- paste-quantum \([0-9.]*\).*/\1/p' "$1"; }

same='' sums=
if [ "${1:-}" = --sums ]; then sums=yes; shift; fi
if [ "${1:-}" = --same ]; then same=yes; shift; fi
[ $# -gt 0 ] || [ -n "$same$sums" ] || set -- --help
case ${1:-} in -h|--help) sed -n '2,9s/^# \{0,1\}//p' "$0"; exit 0;; '') die "Say which script, for example install.sh.";; -*) die "There is no option $1.";; esac
[ $# -le "$([ -n "$same" ] && echo 1 || echo 2)" ] || die "There are too many words. Put two keys into one pair of quotes: \"KEY1 KEY2\""
script=$1
[ -f "$script" ] || die "There is no file $script."
whole "$here/check.sh" || die "The file check.sh next to add.sh is missing or damaged. Get this project again."
starts=$(grep -c '^# ---- paste-quantum' "$script" || true)
ends=$(grep -c '^# ---- end of paste-quantum' "$script" || true)
[ "$starts$ends" = 00 ] || { [ "$starts$ends" = 11 ] && whole "$script"; } ||
  die "The marker lines of the check in $script are damaged. Remove the old check by hand first."

markers() { awk '/^# ---- signed list ----$/ {a=1; printf "A"} /^# ---- end signed list ----$/ {printf "B"} /^pq_sums\(\)/ && !a {printf "X"}'; }
found=$(block "$script" | markers) || die "Could not read signed list markers. Your script is unchanged."
case $found in
  AB) sums=yes;;
  '') ;;
  *) die "The signed list markers are damaged. Your script is unchanged.";;
esac
if [ -n "$sums" ]; then
  [ "$(markers <"$here/sums.sh")" = AB ] || die "Get sums.sh next to add.sh first."
  helper=$(sed -n '/^# ---- signed list ----$/,/^# ---- end signed list ----$/p' "$here/sums.sh") || die "Cannot read sums.sh."
  printf '%s\n' "$helper" | grep -q '^pq_sums() (' || die "The helper is missing from sums.sh. Your script is unchanged."
  # Use the helper from this release. Some shells defer syntax errors until a function runs.
  if command -v sha256sum >/dev/null 2>&1; then digest=$(printf '%s\n' "$helper" | sha256sum)
  else digest=$(printf '%s\n' "$helper" | shasum -a 256); fi
  [ "${digest%% *}" = 9cda4d23576db76aa450861550cc698baa0deb3d4d2c3dc65e7cb8eae3901fb8 ] ||
    die "Get sums.sh from the same release as add.sh. Your script is unchanged."
fi
current() {
  if [ -z "$sums" ]; then block "$here/check.sh"; return; fi
  block "$here/check.sh" | sed '$d'
  printf '%s\n' "$helper"
  block "$here/check.sh" | tail -n 1
}

if [ -n "$same" ]; then
  [ "$starts" = 1 ] || { echo "$script does not have the check."; exit 1; }
  if [ "$(block "$script")" = "$(current)" ]; then
    echo "$script has version $(version "$script"), the same as here."; exit 0
  fi
  echo "$script has another copy of the check: version $(version "$script") there, version $(version "$here/check.sh") here."
  exit 1
fi

[ ! -h "$script" ] || die "$script is a link. Give the real file."
[ -w "$script" ] || die "$script is read-only. Your script is unchanged."
line=$(head -n 1 "$script")
case $line in
  '#!'*fish*|'#!'*csh*) die "$script is not for sh, bash or zsh.";;
  '#!'*sh|'#!'*sh\ *) first=1;;
  '#!'*) die "$script is not a shell script.";;
  *) first=0;;
esac

keys=
if [ $# -ge 2 ]; then
  # What looks like a key is a key, even if somebody put a file with that name here.
  case $2 in *[!A-Za-z0-9+/\ ]*) file=$2;; U0[wxyz]*) file=;; *) file=$2;; esac
  if [ -f "$file" ]; then given=$(sed -n 2p "$file" | tr -d '\r'); else given=$2; fi
  for key in $given; do
    # A minisign 2 key has 56 letters. It starts with SL, and in this code that is U0w, U0x, U0y or U0z.
    # The keys of older versions start with RW, and they have 56 letters too.
    case $key in *[!A-Za-z0-9+/]*) ;; RW[QRST]*) [ ${#key} != 56 ] || die "An older minisign made this key. Install minisign 2 or newer, and make a new key with it.";; esac
    case $key in *[!A-Za-z0-9+/]*) good=no;; U0[wxyz]*) good=yes;; *) good=no;; esac
    [ $good = yes ] && [ ${#key} = 56 ] ||
      die "That is not a minisign 2 public key. It has 56 letters and starts with U0."  # do not print it, it can be a secret
    keys="$keys${keys:+ }$key"
  done
  [ -n "$keys" ] || die "There is no public key in $2."
fi

if [ "$starts" = 0 ]; then
  [ -n "$keys" ] || die "Give your public key too: sh $0 $script minisign2.pub"
  top() { [ $first = 0 ] || printf '%s\n' "$line"; echo "PQ_OWNER=\"$keys\""; }
  rest() { tail -n +$((first + 1)) "$script"; }
else
  above() { sed '/^# ---- paste-quantum/,$d' "$script"; }
  if [ -z "$keys" ]; then
    # Version 0.1.0 used another kind of key. With that key, the new check would stop every install.
    case $(version "$script") in 0.1.*) die "Version 0.1.0 used another kind of key. Give a new one: sh $0 $script minisign2.pub";; esac
  elif [ "$(above | grep -c '^PQ_OWNER=')" != 1 ] || ! above | grep -qE "^PQ_OWNER=(\"[A-Za-z0-9+/ ]+\"|'[A-Za-z0-9+/ ]+'|[A-Za-z0-9+/]+)( *| +#.*)\$"; then
    die "There must be one line PQ_OWNER=\"KEY\" above the check in $script. Change the key by hand. Your script is unchanged."
  fi
  # Replace the key, and keep a comment that comes after it.
  top() { above | if [ -n "$keys" ]; then sed "s|^PQ_OWNER=[^#]*[^# ]|PQ_OWNER=\"$keys\"|"; else cat; fi; }
  rest() { after_block "$script"; }
fi

# Build the new script beside the old one and swap them at the end, so a crash leaves the old one whole.
made=$(mktemp "$script.XXXXXX") || die "Could not write next to $script. Your script is unchanged."
trap 'rm -f "$made"' EXIT
cp -p "$script" "$made"
{ top; current; rest; } >"$made" &&
  [ "$(cat "$made")" = "$(top; current; rest)" ] || die "Could not write the new script. Your script is unchanged."
mv -f "$made" "$script"

if [ "$starts" = 1 ]; then echo "$script now has version $(version "$script") of the check."; else echo "Added the check to $script."; fi
[ -z "$keys" ] || echo "It trusts this public key: $keys"
code=$(after_block "$script" | grep -v '^ *#' || true)
if [ "$sums" ]; then
  echo 'After downloading the file, the list and its .minisig2 file, call:'
  echo '  pq_sums "$PQ_OWNER" "$folder/$list" "$list" "$folder/$name" || exit 1'
elif ! printf '%s\n' "$code" | grep -q 'pq_check ' || ! printf '%s\n' "$code" | grep -qE '(curl|wget) .*minisig2'; then
  if printf '%s\n' "$code" | grep -q '\.sig"'; then echo "In place of your two lines with .sig, your script needs these two lines:"
  else echo "Your script needs these two lines after the download, before anything opens the file:"; fi
  echo '  { curl -fsSL "$url.minisig2" -o "$file.minisig2" &&'
  echo '    pq_check "$PQ_OWNER" "$file" "$file.minisig2" "${url##*/}"; } || { rm -f "$file"; exit 1; }'
fi
joined() { after_block "$script" | grep -v '^ *#' | sed -e ':a' -e '/\\$/N; s/\\\n//; ta'; }  # a line can end in a backslash
# People can forget the exit after the check. This is only a reminder: we do not try to understand the whole script.
if joined | awk '{ printf "%s%s", $0, (/(&&|[|][|])[ \t]*$/ ? " " : "\n") }' |
  grep -E '(^|[^A-Za-z0-9_])(pq_check|pq_sums)[[:space:]]' | grep -vE '(pq_check|pq_sums)[[:space:]].*[|][|].*exit' >&2; then
  echo "Does your script stop there after a BAD or a STOP? If not, end the check with: || exit 1" >&2
fi
# Look for a download that goes straight into another tool.
if joined | grep -E '(curl|wget) .*(\||&&)(.*[ |])?(tar|sh|bash|unzip|gunzip|zstd)( |$)' >&2; then
  echo "Careful: your script opens a download at once in the lines above." >&2
  echo "Save it to a file first, check that file, and then open it." >&2
fi
