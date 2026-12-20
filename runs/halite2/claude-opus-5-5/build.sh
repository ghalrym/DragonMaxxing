#!/bin/bash
# builds src/MyBot.cpp -> bin/wyrm (or given output name)
cd "$(dirname "$0")"
mkdir -p bin
OUT=${1:-bin/wyrm}
SRC=${2:-src/MyBot.cpp}
g++ -O2 -std=c++17 -march=x86-64-v2 -static -o "$OUT" "$SRC" 2>&1 || g++ -O2 -std=c++17 -o "$OUT" "$SRC"
