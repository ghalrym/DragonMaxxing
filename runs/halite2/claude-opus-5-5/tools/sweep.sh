#!/bin/bash
# usage: sweep.sh BASEBIN N P "param=val" "param=val" ...
# Each variant plays N games vs the base binary (base params). Prints summary lines.
cd "$(dirname "$0")/.."
BIN=$1; N=$2; PL=$3; shift 3
for v in "$@"; do
  res=$(python3 tools/match.py -n $N -p $PL -j ${J:-10} --seed ${SEED:-100} "WYRM_PARAMS=$v $BIN" "WYRM_PARAMS=${BASEP:-x=0} $BIN" 2>&1 | grep -E '^b0|^b1|errors')
  w=$(echo "$res" | grep '^b0' | sed -E 's/.*wins=([0-9]+) \(([0-9.]+)%\) avg_rank=([0-9.]+).*/\2% rank=\3/')
  e=$(echo "$res" | grep errors)
  echo "$v :: $w :: $e"
done
