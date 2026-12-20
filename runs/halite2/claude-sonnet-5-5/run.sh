#!/bin/bash
# Halite II bot "Wyrmling" launcher. Prints NOTHING itself; stdout/stderr belong to the bot protocol.
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$DIR/bin/wyrmling"
SRC="$DIR/src/bot.cpp"
if [ ! -x "$BIN" ]; then
    mkdir -p "$DIR/bin"
    TMP="$BIN.$$.tmp"
    if g++ -O2 -std=c++17 -o "$TMP" "$SRC" >/dev/null 2>&1; then
        mv -f "$TMP" "$BIN"
    elif clang++ -O2 -std=c++17 -o "$TMP" "$SRC" >/dev/null 2>&1; then
        mv -f "$TMP" "$BIN"
    fi
fi
exec "$BIN"
