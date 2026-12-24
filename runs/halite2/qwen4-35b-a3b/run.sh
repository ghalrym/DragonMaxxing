#!/bin/sh
# Draconis — Halite II bot launcher (works from any cwd)
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd) || DIR=.
if [ -x "$DIR/bin/dragon" ]; then
    exec "$DIR/bin/dragon"
fi
# fallback: absolute install path
exec /home/andrew/.t3/projects/the-dragon-test/runs/halite2/qwen4-35b-a3b/bin/dragon