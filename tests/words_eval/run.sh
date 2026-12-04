#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Measure every pair of the Words evaluation, one at a time (docs/words.md, "Measuring the packs").
#
#   bash tests/words_eval/run.sh <tree> <out-dir> [--align-both]
#
# PAIRS (space-separated, "fr-en de-en ...") picks the pairs; the default is the evaluation's fifteen.
# --align-both also builds each pair with word alignment off (tag "off") and compares the two
# (tests/words_eval/compare.py).  After the pairs, tests/words_eval/expect.py checks the brief's named words.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
TREE=$1; OUT=$2; BOTH=${3:-}
PY=${PYTHON:-python3}
mkdir -p "$OUT"
for p in ${PAIRS:-fr-en de-en es-en ca-en tr-en ar-en hi-en zh-en it-en ja-en fa-en en-it en-de en-ja en-fa}; do
  set -- ${p/-/ }
  echo "== $1-$2 $(date +%T)"
  $PY "$HERE/measure.py" "$TREE" "$1" "$2" "$OUT" 2>&1 | tail -3
  if [ "$BOTH" = "--align-both" ]; then
    $PY "$HERE/measure.py" "$TREE" "$1" "$2" "$OUT" --align off --tag off 2>&1 | tail -1
    $PY "$HERE/compare.py" "$OUT/$1-$2.off.db" "$OUT/$1-$2.db" > "$OUT/$1-$2.align.json"
    rm -f "$OUT/$1-$2.off.db"
  fi
done
$PY "$HERE/expect.py" "$OUT" > "$OUT/expect.txt"; tail -3 "$OUT/expect.txt"
echo DONE
