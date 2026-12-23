# Sets up a throwaway home for the recordings. Source it from bash in the repo root:  . demo/stage.sh
# It serves a pretend release page on this computer, so the demos need no internet.
REPO=$PWD
STAGE=/tmp/pq-demo
rm -rf "$STAGE"
mkdir -p "$STAGE/you" "$STAGE/release-page" "$STAGE/fake"
cp example/release/* "$STAGE/release-page/"
cp example/fake/* "$STAGE/fake/"
cp example/install.sh check.sh sign.sh "$STAGE/"
cp example/install-without-check.sh "$STAGE/plain-install.sh"
# Docker finds its socket through the real home, so save the address before HOME changes.
DOCKER_HOST=$(docker context inspect -f '{{.Endpoints.docker.Host}}' 2>/dev/null) && export DOCKER_HOST
export HOME=$STAGE/you TINYCAT_URL=http://127.0.0.1:8799 PATH="$STAGE/you/.local/bin:$PATH"
export PS1='\[\033[1;38;2;201;168;119m\]$\[\033[0m\] ' BASH_SILENCE_DEPRECATION_WARNING=1
python3 -m http.server 8799 --bind 127.0.0.1 --directory "$STAGE/release-page" >/dev/null 2>&1 &
disown
cd "$STAGE" || return
