#!/bin/sh
# Resolve the binary relative to this script, so invocation works from any cwd.
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$DIR/nebula"
