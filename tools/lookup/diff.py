# SPDX-License-Identifier: GPL-3.0-or-later
"""diff.py <code> [lib]: per form of <work>/forms/<code>.json, owndict.entries with the established lookup and with
the new one (resolve.find), via_forms True and False, each as sorted (source, headword, via) ->
<work>/diff/<code>.jsonl, one line [form, n, [[old, new] via_forms], [[old, new] as written]].  The analyzer is
whatever this checkout has installed (analysis/): say which in the record.  ~3 min for eleven languages."""
import json
import sys

import common

code = sys.argv[1]
lookup, owndict = common.setup(sys.argv[2] if len(sys.argv) > 2 else None)
import resolve  # noqa: E402

R = json.load(open(common.work("forms", "%s.json" % code)))["rows"]
sig = lambda es: sorted({(e.get("source") or "", e.get("headword") or "", e.get("via") or "") for e in es})
with open(common.work("diff", "%s.jsonl" % code), "w") as out:
    for r in R:
        row = [r["w"], r["n"]]
        for vf in (True, False):
            pair = []
            for new in (False, True):
                with resolve.reader(code, new):
                    pair.append(sig(owndict.entries(code, r["w"], via_forms=vf, quoted=True)))
            row.append(pair)
        out.write(json.dumps(row, ensure_ascii=False) + "\n")
