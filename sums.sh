#!/bin/sh
# sh sums.sh PUBLIC_KEY LIST EXPECTED_LIST_NAME FILE...
# Give expected file names from your installer or release plan. Only these files get checked.
# ---- signed list ----
pq_sums() (
  export LC_ALL=C
  list_message() {
    if [ -t 2 ] && [ -z "${NO_COLOR:-}" ]; then printf '\033[1;%sm%s\033[0m: %s\n' "$@"
    else printf '%s: %s\n' "$2" "$3"; fi >&2
  }
  stop_list() { list_message 35 STOP "$1"; exit 2; }
  [ "$#" -ge 4 ] && [ -n "$3" ] || stop_list "give a key, list, expected list name and at least one file."
  [ -f "$2" ] || stop_list "the checksum list is missing."
  work=$(mktemp -d) && [ -n "$work" ] || stop_list "cannot make a private folder."
  trap 'rm -rf "$work"' EXIT
  cat <"$2" >"$work/list" || stop_list "cannot copy the list."
  pq_check "$1" "$work/list" "$2.minisig2" "$3" || exit "$?"
  shift 3
  result=0
  for file; do
    name=${file##*/}
    case $name in ''|.*|-*|*[!a-zA-Z0-9._+-]*) stop_list "use simple file names in the list.";; esac
    want=$(awk -v name="$name" '
      { sub(/\r$/, ""); hash = substr($0,1,64); gap = substr($0,65,2); item = substr($0,67)
        if (length(hash)!=64 || hash ~ /[^a-f0-9]/ || (gap!="  " && gap!=" *") ||
            item !~ /^[a-zA-Z0-9_+][a-zA-Z0-9_.+-]*$/ || seen[item]++) invalid=1
        if ("x" item == "x" name) found=hash }
      END { if (!invalid && found!="") print found }' <"$work/list") || stop_list "cannot read the list."
    if [ -z "$want" ]; then list_message 31 BAD "invalid list or missing entry for $name."; result=1; continue; fi
    if [ ! -f "$file" ]; then
      parent=$file
      [ ! -L "$parent" ] || stop_list "cannot access the link for $name."
      while [ "${parent%/*}" != "$parent" ]; do
        parent=${parent%/*}
        [ -n "$parent" ] || break
        if [ -d "$parent" ]; then
          [ -x "$parent" ] || stop_list "cannot access the folder for $name."
          break
        fi
        [ ! -L "$parent" ] || stop_list "cannot access the folder for $name."
      done
      list_message 31 BAD "missing file $name."; result=1; continue
    fi
    if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum <"$file"); else got=$(shasum -a 256 <"$file"); fi ||
      stop_list "cannot read $name or calculate SHA-256."
    if [ "${got%% *}" = "$want" ]; then list_message 32 GOOD "$name matches the signed list."
    else list_message 31 BAD "$name differs from the signed list."; result=1; fi
  done
  exit "$result"
)
# ---- end signed list ----

here=$(CDPATH='' cd "$(dirname "$0")" && pwd) || exit 2
pq_check() { sh "$here/check.sh" "$@"; }
pq_sums "$@"
