#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export HALITE_BOT_DIR="$DIR"
mkdir -p "$DIR/logs"

if [[ ! -x "$DIR/MyBot" ]]; then
  make -C "$DIR" -s
fi

exec "$DIR/MyBot"
