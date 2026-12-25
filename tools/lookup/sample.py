# SPDX-License-Identifier: GPL-3.0-or-later
"""sample.py <code> <seed> [lib]: a seeded 60 of the forms whose entries the new lookup CHANGES (from
<work>/diff/<code>.jsonl), each with ONE entry it adds (drawn at random among the added) and that entry's first sense
-> <work>/read/<code>.<seed>.json, the items of a blind read (docs/lookup-by-language.md, "The read").  A seed is
used once: the record names every seed used."""
import json
import random
import sys

import common

code, seed = sys.argv[1], int(sys.argv[2])
lookup, owndict = common.setup(sys.argv[3] if len(sys.argv) > 3 else None)
import resolve  # noqa: E402

rows = [json.loads(l) for l in open(common.work("diff", "%s.jsonl" % code))]
ch = [r for r in rows if set(map(tuple, r[2][1])) - set(map(tuple, r[2][0]))]
rnd = random.Random(seed)
out = []
for r in rnd.sample(ch, min(60, len(ch))):
    src, head, via = rnd.choice(sorted(set(map(tuple, r[2][1])) - set(map(tuple, r[2][0]))))
    with resolve.reader(code, True):
        es = [e for e in owndict.entries(code, r[0], quoted=True)
              if e["source"] == src and e["headword"] == head and (e.get("via") or "") == via]
    e = es[0] if es else {}
    sense = next((s.get("definition") for s in e.get("senses") or () if s.get("definition")), "")
    out.append({"form": r[0], "headword": head, "pos": e.get("pos") or "", "sense": sense[:160], "via": via,
                "source": src})
json.dump({"code": code, "seed": seed, "changed": len(ch), "forms": len(rows), "items": out},
          open(common.work("read", "%s.%d.json" % (code, seed)), "w"), ensure_ascii=False, indent=0)
print(code, len(ch), len(out))
