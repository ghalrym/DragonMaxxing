#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p build-tmp
TMPDIR="$PWD/build-tmp" g++ -O3 -DNDEBUG -std=c++17 bot.cpp -o astra
