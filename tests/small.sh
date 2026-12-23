#!/bin/sh
# The main checks once more, in plain sh, for small systems without Python.
#   sh tests/small.sh
#   docker run --rm --network none -v "$PWD:/repo:ro" busybox sh /repo/tests/small.sh
here=$(cd "$(dirname "$0")" && pwd)
key=$(cat "$here/signed/key.txt")
work=$(mktemp -d) && cd "$work" || exit 1
trap 'rm -rf "$work"' EXIT
cp "$here"/signed/tool-1.4.0* "$here"/signed/*-name.sig .
failed=0

says() {  # the word we want, what we try, then the arguments of check.sh
  want=$1 what=$2; shift 2
  answer=$(sh "$here/../check.sh" "$@" 2>&1); code=$?
  case $want in GOOD) right=0;; BAD) right=1;; STOP) right=2;; esac
  case $code:$answer in
    "$right:$want: "*) echo "ok      $want  $what";;
    *) echo "FAILED  $want  $what: exit $code, $answer"; failed=1;;
  esac
}

echo "awk is $(readlink -f "$(command -v awk)"), sh is $(readlink -f "$(command -v sh)")"
says GOOD "honest file" "$key" tool-1.4.0 tool-1.4.0.sig

cp tool-1.4.0 changed; echo "echo evil" >>changed
says BAD "changed file" "$key" changed tool-1.4.0.sig tool-1.4.0

# Move the first 16 bytes of the signature to its end. The size stays right.
{ tail -c +17 tool-1.4.0.sig; head -c 16 tool-1.4.0.sig; } >mixed.sig
says BAD "changed signature" "$key" tool-1.4.0 mixed.sig

says BAD "somebody else's key" "$(cat "$here/signed/stranger.txt")" tool-1.4.0 tool-1.4.0.sig

cp tool-1.4.0 tool-1.5.0
says BAD "old release with a new name" "$key" tool-1.5.0 tool-1.4.0.sig
says BAD "signature without a name" "$key" tool-1.4.0 no-name.sig

cp tool-1.4.0 ./-; cp changed "with space"
says GOOD "file named -" "$key" - dash-name.sig
says BAD "file name with a space" "$key" "with space" tool-1.4.0.sig tool-1.4.0

: >empty.sig
says BAD "empty signature" "$key" tool-1.4.0 empty.sig
says STOP "no signature" "$key" tool-1.4.0 nothing.sig
says STOP "half a key" "${key%????????}" tool-1.4.0 tool-1.4.0.sig

# A mktemp that fails must stop the check before it writes into the current folder.
mkdir bin; printf '#!/bin/sh\nexit 1\n' >bin/mktemp; chmod +x bin/mktemp
PATH="$work/bin:$PATH"; export PATH
says STOP "no temporary folder" "$key" tool-1.4.0 tool-1.4.0.sig
[ ! -e 0 ] || { echo "FAILED  it wrote into the current folder"; failed=1; }
exit $failed
