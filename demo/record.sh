#!/bin/sh
# Records the terminal demos for the README. Needs vhs, ttyd, ffmpeg, gifsicle, Minisign 2 and Docker.
#   sh demo/record.sh              all of them
#   sh demo/record.sh hero         one of them
set -eu
cd "$(dirname "$0")/.."
mkdir -p tmp assets
[ $# -gt 0 ] || set -- offline hero steps empty-box
for name in "$@"; do
  if [ "$name" = hero ]; then
    sh demo/mirror.sh --record
  else
    vhs "demo/$name.tape" >/dev/null
    if [ "$name" = steps ] || [ "$name" = empty-box ]; then pkill -f 'http.server 8799' || true; fi
  fi
  ffmpeg -v error -y -i "tmp/$name.mp4" -vf "fps=12,scale=1100:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none" "tmp/$name.gif"
  if [ "$name" = hero ]; then
    # Open on the last picture, because some pages show only the first frame of a GIF.
    gifsicle -U "tmp/$name.gif" -d150 '#-1' --same-delay '#0--2' -d450 '#-1' -o "tmp/$name-2.gif"
    mv "tmp/$name-2.gif" "tmp/$name.gif"
  fi
  gifsicle -O3 --lossy=40 "tmp/$name.gif" -o "assets/$name.gif"
  echo "assets/$name.gif: $(($(wc -c <"assets/$name.gif") / 1024)) KB"
done
case " $* " in *" steps "*|*" empty-box "*) rm -rf /tmp/pq-demo;; esac
