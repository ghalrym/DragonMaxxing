#!/bin/sh
# GlimmerII launcher — POSIX sh, works from any working directory.
# The engine spawns bots via `sh -c "<command>"`, so $0 (the script
# path) is the reliable way to locate the binary; BASH_SOURCE is not.
# Builds the bot on first use (if the binary is missing), then execs it.
# All build diagnostics go to /dev/null: the engine merges stderr into
# the bot's stdout pipe, so nothing but protocol may reach stdout.
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
if [ ! -x "$DIR/bot" ]; then
  if command -v g++ >/dev/null 2>&1; then
    tmp="$DIR/.bot.$$"
    g++ -O2 -std=c++17 -o "$tmp" "$DIR/bot.cpp" 2>/dev/null \
      && mv -f "$tmp" "$DIR/bot" || exit 1
  else
    exit 1
  fi
fi
exec "$DIR/bot"
