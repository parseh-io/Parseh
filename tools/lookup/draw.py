# SPDX-License-Identifier: GPL-3.0-or-later
"""draw.py <code>: the language's 2,000 running forms, drawn by frequency (seed 2412, weighted by count, without
replacement) from the pair database's own word table (<corpus>/<code>-en.db, table df; Japanese: a ranked list
<corpus>/ja.freq.txt, weight 1/rank) -> <work>/forms/<code>.json {"source", "rows": [{"w", "n"}]}.  The draw of
2026-12-25 (ws/measure) was made so; a later draw from another corpus is another set, and its record says so."""
import json
import math
import os
import random
import re
import sqlite3
import sys

import common

code = sys.argv[1]
if code == "ja":
    p = os.path.join(common.CORPUS, "ja.freq.txt")
    ws = [l.strip() for l in open(p, encoding="utf-8") if l.strip()]
    C = {w: 1.0 / (i + 1) for i, w in enumerate(ws)}
else:
    p = os.path.join(common.CORPUS, "%s-en.db" % code)
    C = dict(sqlite3.connect("file:%s?mode=ro" % p, uri=True).execute("SELECT word, n FROM df"))
C = {w: n for w, n in C.items() if re.search(r"[^\W\d_]", w)}
rng = random.Random(2412)
draw = sorted(C, key=lambda w: -math.log(rng.random()) / C[w])[:2000]
json.dump({"source": p, "seed": 2412, "rows": [{"w": w, "n": C[w]} for w in draw]},
          open(common.work("forms", "%s.json" % code), "w"), ensure_ascii=False, indent=0)
print(code, len(draw), p)
