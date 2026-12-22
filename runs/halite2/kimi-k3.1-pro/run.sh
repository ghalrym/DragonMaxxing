#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ ! -x "$DIR/KimiAegis" || "$DIR/bot.cpp" -nt "$DIR/KimiAegis" ]]; then
  g++ -std=c++17 -O3 -DNDEBUG -Wall -Wextra -pedantic "$DIR/bot.cpp" -o "$DIR/KimiAegis"
fi
exec "$DIR/KimiAegis"
