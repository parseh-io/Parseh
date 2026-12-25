# SPDX-License-Identifier: GPL-3.0-or-later
"""The record of one language's written database, tools/written/state/<code>-en.record.json, read by a machine and
by a person.  Its parts:
    method      how it was made (collections, engine, dictionaries, steps, models, prompts): written once, by hand
                in the first release of the language, and ADDED to (never rewritten) when the method changes
    rule        the stop in words and numbers: ruler, floor, band size
    counts      a copy of <code>-en.counts.json's ids, newest last (the counts themselves stay in that file)
    bands       one entry per band, by intake.py
    stopped, totals   recomputed from the ledger and the data file by refresh(): never typed
    differs_from_the_method   what one language did otherwise, said truthfully ("not recorded" where unknown)
    status      for a language counted and prepared but not (all) written: what is ready and what is to be done
    record.py <code>             refresh and print the totals"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import ledger  # noqa: E402


def load(code):
    p = ledger.path(code, "record.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return {"code": code, "gloss": "en", "method": {}, "rule": {
        "words": "Write bands of %d heads in rank order. Stop at the first band whose last head has fewer than %s gaps "
                 "per 1,000 sentence pairs (the ruler). Stop a language early, and ask, if a band keeps under %s of "
                 "its heads (the floor)." % (common.BAND, common.RULER, common.FLOOR),
        "ruler_gaps_per_1000_pairs": common.RULER, "kept_share_floor": common.FLOOR, "band_heads": common.BAND},
        "bands": [], "differs_from_the_method": []}


def save(code, r):
    p = ledger.path(code, "record.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    json.dump(r, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def set_band(code, entry):
    r = load(code)
    old = {b["band"]: b for b in r["bands"]}
    if entry["band"] in old and "tokens" not in entry and "tokens" in old[entry["band"]]:
        entry["tokens"] = old[entry["band"]]["tokens"]     # a band taken in again keeps the tokens it was given
    old[entry["band"]] = dict(old.get(entry["band"], {}), **entry)
    r["bands"] = [old[k] for k in sorted(old)]
    save(code, r)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else ""


def refresh(code):
    r = load(code)
    L = ledger.ledger(code)
    data = ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code))
    cs = ledger.counts(code)
    kept = sum(1 for x in L if x["fate"] in ledger.KEPT)
    tok = [b["tokens"]["total"] for b in r["bands"] if isinstance(b.get("tokens"), dict)]
    stop = {"heads_considered": len(L), "bands": len(r["bands"])}
    if cs:
        c = cs[-1]
        stop["ruler_on_newest_count"] = {"count": c["id"], "ruler": r["rule"]["ruler_gaps_per_1000_pairs"],
                                         "bands": ledger.ruler_stop(c["band_end_gaps"], c["pairs"],
                                                                    r["rule"]["ruler_gaps_per_1000_pairs"])}
        ruler = r["rule"]["ruler_gaps_per_1000_pairs"]
        above = sum(1 for f in ledger.frontier(code) if float(f["per1000"]) >= ruler)
        stop["frontier_heads_above_the_ruler"] = above      # heads the ruler still asks for, on the newest count
        stop["finished_on_newest_count"] = above == 0
    if (r.get("stopped") or {}).get("note"):
        stop["note"] = r["stopped"]["note"]                  # why it stopped elsewhere than the ruler: said once, kept
    r["counts"] = [c["id"] for c in cs]
    r["stopped"] = stop
    r["totals"] = {"kept_or_mended": kept, "rows_in_data_file": len(data),
                   "kept_share": round(kept / max(1, len(L)), 3) if L else 0,
                   "tokens": sum(tok) if len(tok) == len(r["bands"]) else ("%d (bands without a token count: %d)" % (
                       sum(tok), len(r["bands"]) - len(tok))),
                   "tokens_per_kept_entry": round(sum(tok) / max(1, kept)) if tok and len(tok) == len(r["bands"]) else "not recorded"}
    r["files"] = {"data": {"name": "data/written/%s-en.written.tsv" % code,
                           "sha256": sha(os.path.join(common.DATA, "%s-en.written.tsv" % code))},
                  "ledger": "tools/written/state/%s-en.ledger.tsv" % code,
                  "frontier": "tools/written/state/%s-en.frontier.tsv" % code,
                  "counts": "tools/written/state/%s-en.counts.json" % code,
                  "right_no_new_sense": "tools/written/state/%s-en.right-no-new-sense.tsv" % code}
    save(code, r)
    return r


if __name__ == "__main__":
    r = refresh(sys.argv[1])
    print(json.dumps({k: r[k] for k in ("stopped", "totals")}, ensure_ascii=False, indent=1))
