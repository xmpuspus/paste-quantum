#!/bin/sh
# Records the terminal demos for the README. Needs vhs, ttyd, ffmpeg, gifsicle and Docker.
#   sh demo/record.sh              all of them
#   sh demo/record.sh hero         one of them
set -eu
cd "$(dirname "$0")/.."
mkdir -p tmp assets
[ $# -gt 0 ] || set -- hero steps empty-box
for name in "$@"; do
  vhs "demo/$name.tape" >/dev/null
  pkill -f 'http.server 8799' || true
  ffmpeg -v error -y -i "tmp/$name.mp4" -vf "fps=12,scale=1100:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none" "tmp/$name.gif"
  gifsicle -O3 --lossy=40 "tmp/$name.gif" -o "assets/$name.gif"
  ls -l "assets/$name.gif" | awk '{print $NF, int($5 / 1024) " KB"}'
done
rm -rf /tmp/pq-demo
