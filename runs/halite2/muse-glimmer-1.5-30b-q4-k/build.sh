#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
g++ -O2 -std=c++17 -Wall -Wextra -o "$DIR/bot" "$DIR/bot.cpp"
echo "built $DIR/bot"
