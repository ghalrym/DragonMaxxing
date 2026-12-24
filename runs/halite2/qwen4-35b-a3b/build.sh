#!/bin/sh
set -e
DIR=$(cd "$(dirname "$0")" && pwd)
g++ -O2 -std=c++17 -o "$DIR/bin/dragon" "$DIR/src/dragon.cpp"
echo "built $DIR/bin/dragon"