# SPDX-License-Identifier: GPL-3.0-or-later
"""Take in one band, in one step, once its checkers have answered:
    intake.py <code> <band> [--tokens writers=N,checkers=M]
1. validate the answers (every writer item answered or skipped; every checker verdict for an item of the file);
2. give the verdicts of entries carried in from earlier bands back to their bands, and take those bands in again;
3. score the band (bands.score): kept and mended rows into data/written, right-no-new-sense rows into state/;
4. the band's ledger rows (one per head: its count, rank and gaps there, its fate) replace any it had; a head asked
   again (bands.py write --again) has a second row, and its band's record entry names it in `asked_again`;
5. the record's band entry and totals (record.refresh).
Run twice, the files are the same.  It prints the band's kept share and tokens; under common.FLOOR it says stop."""
import collections
import glob
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import bands  # noqa: E402
import ledger  # noqa: E402


def skip_class(s):
    s = (s or "").lower()
    if any(w in s for w in ("name", "proper noun", "surname", "place")):
        return "skipped: name"
    if any(w in s for w in ("dictionary", "already", "covered", "gives")):
        return "skipped: dictionary has it"
    if any(w in s for w in ("not a word", "fragment", "piece", "debris", "cut", "particle")):
        return "skipped: not a word"
    if "misspel" in s or "typo" in s:
        return "skipped: misspelling"
    return "skipped: other"


def verdicts(code, b):
    V = {}
    for kind in ("c", "r"):
        k = 0
        while os.path.exists("%s/%s-b%02d.%s%d.out.json" % (bands.B, code, b, kind, k)):
            for v in json.load(open("%s/%s-b%02d.%s%d.out.json" % (bands.B, code, b, kind, k), encoding="utf-8"))["verdicts"]:
                V[v["id"]] = v
            k += 1
    return V


def validate(code, b):
    errs = []
    k = 0
    while os.path.exists("%s/%s-b%02d.w%d.in.json" % (bands.B, code, b, k)):
        n = len(json.load(open("%s/%s-b%02d.w%d.in.json" % (bands.B, code, b, k), encoding="utf-8"))["items"])
        p = "%s/%s-b%02d.w%d.out.json" % (bands.B, code, b, k)
        if not os.path.exists(p):
            errs.append("writer file w%d has no answer" % k)
        else:
            got = {e.get("n") for e in json.load(open(p, encoding="utf-8"))["entries"]}
            if got - set(range(n)):
                errs.append("w%d answers items it was not given: %s" % (k, sorted(got - set(range(n)))[:5]))
        k += 1
    k = 0
    while os.path.exists("%s/%s-b%02d.c%d.in.json" % (bands.B, code, b, k)):
        ids = {it["id"] for it in json.load(open("%s/%s-b%02d.c%d.in.json" % (bands.B, code, b, k), encoding="utf-8"))["items"]}
        p = "%s/%s-b%02d.c%d.out.json" % (bands.B, code, b, k)
        if not os.path.exists(p):
            errs.append("checker file c%d has no answer" % k)
        else:
            vs = json.load(open(p, encoding="utf-8"))["verdicts"]
            bad = [v.get("id") for v in vs if v.get("id") not in ids or v.get("verdict") not in ("kept", "mended", "thrown")]
            if bad:
                errs.append("c%d: verdicts for no item or of no kind: %s" % (k, bad[:5]))
        k += 1
    return errs


def give_back_carried(code, b):
    """verdicts given in band b for entries carried from earlier bands -> <code>-bNN.c<next>.out.json of those bands"""
    p = "%s/%s-b%02d.carry.json" % (bands.B, code, b)
    if not os.path.exists(p):
        return []
    V = verdicts(code, b)
    by = collections.defaultdict(list)
    for ob, i in json.load(open(p)):
        if i in V:
            by[ob].append(V[i])
    for ob, vs in by.items():
        have = sorted(glob.glob("%s/%s-b%02d.c*.out.json" % (bands.B, code, ob)))
        if any(json.load(open(h)).get("carried_in") == "%s-b%02d" % (code, b) for h in have):
            continue                                   # given back already: run twice, the same files
        n = 0
        while os.path.exists("%s/%s-b%02d.c%d.out.json" % (bands.B, code, ob, n)):
            n += 1
        json.dump({"verdicts": vs, "carried_in": "%s-b%02d" % (code, b)},
                  open("%s/%s-b%02d.c%d.out.json" % (bands.B, code, ob, n), "w", encoding="utf-8"), ensure_ascii=False)
    return sorted(by)


def _bands_before(code):
    """The bands the record already holds ([] where the language has no record yet)."""
    import record
    try:
        return record.load(code).get("bands") or []
    except (OSError, ValueError):
        return []


def band_rows(code, b):
    """the band's ledger rows, its counts by fate, and the facts of its record entry"""
    ents = bands.written(code, b)
    V = verdicts(code, b)
    data = ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code))
    in_data = {(r["batch"].rstrip("e"), r["head"]) for r in data}
    rows, fates = [], collections.Counter()
    for n, (it, e) in enumerate(ents):
        r = {"count": it.get("count", ""), "rank": it["rank"], "head": it["head"], "gaps": it.get("gaps", ""),
             "occ": it.get("occ", ""), "band": b, "fate": "", "entry_head": ""}
        if not e or not e.get("meanings") or (e.get("skip") or "").strip():
            r["fate"] = skip_class(e.get("skip")) if e else "skipped: no answer"
        else:
            head = (e.get("head") or it["head"]).strip()
            v = V.get(bands.mask(code, b, n))
            if not v:
                r["fate"] = "no verdict"
            else:
                verdict = v.get("verdict")
                if verdict == "kept" and not (v.get("right") == "yes" and v.get("adds") == "yes" and v.get("invented") == "no"):
                    verdict = "thrown"
                if verdict == "mended":
                    head = ((v.get("mend") or {}).get("head") or head).strip()
                if verdict in ledger.KEPT:
                    r["fate"] = verdict if ("%s-b%02d" % (code, b), head) in in_data else "thrown: mend left no meaning"
                else:
                    r["fate"] = "thrown: " + (v.get("cause") or "unsaid")
            r["entry_head"] = head
        fates[r["fate"]] += 1
        rows.append(r)
    # a head a second shape of the same band kept (a measure of two prompts, Turkish band 6): <code>-bNN.second-shape.json
    # lists [item n, head written]; its data rows carry the batch <code>-bNNe
    p2 = "%s/%s-b%02d.second-shape.json" % (bands.B, code, b)
    left = collections.Counter(r["head"] for r in data if r["batch"] == "%s-b%02de" % (code, b))   # rows still unclaimed
    for n, head in (json.load(open(p2, encoding="utf-8")) if os.path.exists(p2) else []):
        x = rows[n]
        if x["fate"] not in ledger.KEPT and left[head] > 0:
            left[head] -= 1
            fates[x["fate"]] -= 1
            x["fate"], x["entry_head"] = "kept", head
            fates["kept"] += 1
    own = sum(1 for it, _e in ents if it.get("own_dictionary"))
    prompts = {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
               for p in sorted(glob.glob("%s/%s-b%02d.[wc][0-9].txt" % (bands.B, code, b)))}
    kept = fates["kept"] + fates["mended"]
    entry = {"band": b, "count": rows[0]["count"] if rows else "", "ranks": [rows[0]["rank"], rows[-1]["rank"]] if rows else [],
             "heads": len(rows), "own_definitions_given": own,
             "written": sum(1 for _it, e in ents if e and e.get("meanings") and not (e.get("skip") or "").strip()),
             "kept": fates["kept"], "mended": fates["mended"], "kept_share": round(kept / max(1, len(rows)), 3),
             "thrown": {k[8:]: v for k, v in sorted(fates.items()) if k.startswith("thrown: ") and v},
             "skipped": {k[9:]: v for k, v in sorted(fates.items()) if k.startswith("skipped: ") and v},
             "no_verdict": fates["no verdict"], "prompts_sha256_16": prompts}
    more = [it["head"] for it, _e in ents if it.get("again")]
    if more:
        entry["asked_again"] = more             # the ledger holds these a second time: what they had, and this band's
    was = next((x for x in _bands_before(code) if x["band"] == b), None)
    if was is None or "models" in was:          # a band taken in before its entry named them keeps what the method says
        entry["models"] = (was or {}).get("models") or {"writer": common.WRITER["model"], "checker": common.CHECKER["model"]}
    return rows, entry


def take_in(code, b, tokens=None, quiet=False):
    import record
    bands.use(code)
    errs = validate(code, b)
    if errs:
        raise SystemExit("band %d not taken in: %s" % (b, "; ".join(errs)))
    again = give_back_carried(code, b)
    for ob in again:
        bands.score(code, ob)
        rows, entry = band_rows(code, ob)
        ledger.set_band(code, ob, rows)
        record.set_band(code, entry)
    bands.score(code, b)
    rows, entry = band_rows(code, b)
    if tokens:
        entry["tokens"] = dict(tokens, total=sum(tokens.values()))
    ledger.set_band(code, b, rows)
    record.set_band(code, entry)
    record.refresh(code)
    if not quiet:
        print("%s band %d: %d heads, kept %d + mended %d, share %.3f%s" % (
            code, b, entry["heads"], entry["kept"], entry["mended"], entry["kept_share"],
            "  UNDER THE FLOOR %.2f: stop this language and ask" % common.FLOOR if entry["kept_share"] < common.FLOOR else ""))
    return entry


if __name__ == "__main__":
    code, b = sys.argv[1], int(sys.argv[2])
    tok = None
    if "--tokens" in sys.argv:
        tok = {k: int(v) for k, v in (x.split("=") for x in sys.argv[sys.argv.index("--tokens") + 1].split(","))}
    take_in(code, b, tok)
