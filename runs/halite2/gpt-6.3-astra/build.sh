#!/bin/sh
set -eu
cd "$(dirname "$0")"
export TMPDIR="$PWD"
g++ -std=c++20 -Wall -Wextra -O3 -DNDEBUG "$@" bot.cpp -o kestrel
