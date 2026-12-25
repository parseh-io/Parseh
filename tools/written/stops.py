# SPDX-License-Identifier: GPL-3.0-or-later
"""Where each ruler falls for one language, and what moving the stop there would add.
    stops.py <code> [ruler ...]          (default 0.05 0.04 0.03 0.02 0.01)
On the newest count's frontier.  Expected entries = heads added x the language's own kept share over the bands it
has written; tokens = entries x its own tokens per kept entry.  Both are that language's own measures, on its own
bands (a development set, not a held-out one): a forecast, and the share has moved by band before.  A language with no
band written yet borrows the pooled share and tokens per kept entry of every language that has one, and says so."""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import ledger  # noqa: E402
import record  # noqa: E402


def pooled():
    """kept share and tokens per kept entry over every language with written bands"""
    kept = heads = tok = 0
    for p in glob.glob(os.path.join(common.STATE, "*-en.record.json")):
        t = json.load(open(p, encoding="utf-8"))
        if t["bands"] and isinstance(t["totals"]["tokens"], int):
            kept += t["totals"]["kept_or_mended"]
            heads += t["stopped"]["heads_considered"]
            tok += t["totals"]["tokens"]
    return (round(kept / heads, 3), round(tok / kept)) if kept else (0, None)


def table(code, rulers):
    rec = record.load(code)
    F = ledger.frontier(code)
    c = ledger.counts(code)[-1]
    share, tpe = rec["totals"]["kept_share"], rec["totals"]["tokens_per_kept_entry"]
    if not rec["bands"]:
        share, tpe = pooled()
    out = []
    for r in rulers:
        n = 0
        while n < len(F):
            n = min(n + common.BAND, len(F))
            if 1000.0 * int(F[n - 1]["gaps"]) / c["pairs"] < r:
                break
        if F and 1000.0 * int(F[0]["gaps"]) / c["pairs"] < r:
            n = 0                                       # the ruler falls before the frontier: nothing to add
        e = round(n * share)
        out.append({"ruler": r, "through_rank": int(F[n - 1]["rank"]) if n else None, "bands": -(-n // common.BAND),
                    "heads": n, "entries": e, "tokens": e * tpe if isinstance(tpe, (int, float)) else None})
    return out


if __name__ == "__main__":
    code = sys.argv[1]
    rulers = [float(x) for x in sys.argv[2:]] or [0.05, 0.04, 0.03, 0.02, 0.01]
    rec = record.load(code)
    if not rec["bands"]:
        print("%s has no band written: expected entries and tokens use the pooled share %s and %s tokens per kept entry"
              " of the languages that have" % ((code,) + pooled()))
    print("%s: %d heads considered in %d bands; kept share %s; tokens per kept entry %s; frontier %d heads"
          % (code, rec["stopped"]["heads_considered"], rec["stopped"]["bands"], rec["totals"]["kept_share"],
             rec["totals"]["tokens_per_kept_entry"], len(ledger.frontier(code))))
    print("ruler\tthrough rank\tbands\theads\texpected entries\texpected tokens")
    for x in table(code, rulers):
        print("%.3f\t%s\t%d\t%d\t%d\t%s" % (x["ruler"], x["through_rank"] or "-", x["bands"], x["heads"], x["entries"],
                                            "%.1f M" % (x["tokens"] / 1e6) if x["tokens"] is not None else "not recorded"))
