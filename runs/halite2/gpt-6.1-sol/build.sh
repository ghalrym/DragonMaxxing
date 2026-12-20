#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
g++ -std=c++17 -O3 -DNDEBUG -Wall -Wextra "$HERE/bot.cpp" -o "$HERE/bot"
