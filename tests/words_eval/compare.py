# SPDX-License-Identifier: GPL-3.0-or-later
"""Two packs of one pair, word alignment off and on: how many words' main translation it changes.

    python3 tests/words_eval/compare.py <off.db> <on.db>      -> JSON on stdout
"""
import json
import random
import sqlite3
import sys


def trans(db):
    c = sqlite3.connect(db)
    t = {}
    for k, shown, n, ds in c.execute("SELECT key, shown, n, dict_sense FROM trans ORDER BY rowid"):
        t.setdefault(k, []).append((shown, n, ds))
    rank = dict(c.execute("SELECT key, rank FROM word"))
    gl = dict(c.execute("SELECT key, gloss FROM word"))
    return t, rank, gl


toff, _r, _g = trans(sys.argv[1])
ton, rank, gl = trans(sys.argv[2])
changed = sorted([k for k in ton if k in toff and ton[k][:1] and toff[k][:1] and ton[k][0][0] != toff[k][0][0]],
                 key=lambda k: rank.get(k, 1e9))
rnd = random.Random(1)
sample = sorted(rnd.sample(changed, min(60, len(changed))), key=lambda k: rank.get(k, 1e9))
row = lambda k: (k, gl.get(k, ""), [x[0] for x in toff[k][:3]], [x[0] for x in ton[k][:3]])
print(json.dumps({"changed_main": len(changed), "of": len(ton),
                  "top_changed": [row(k) for k in changed[:40]],
                  "sample_changed": [row(k) for k in sample]}, ensure_ascii=False, indent=1))
