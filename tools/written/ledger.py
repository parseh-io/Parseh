# SPDX-License-Identifier: GPL-3.0-or-later
"""The bookkeeping of one language's written database, in tools/written/state/ (never shipped):

    <code>-en.counts.json    every count ever made for the language, oldest first: its id, when, the engine commit,
                             the collections and pairs, the list's sha256, the steps that cleaned it, and the gaps
                             of each 300th head (what the ruler is measured on).  A recount ADDS a count; none is
                             replaced.
    <code>-en.ledger.tsv     one line per head ever considered, by band: the count that ranked it and its rank and
                             gaps THERE (for good), its fate, the head the entry was written under.
    <code>-en.frontier.tsv   the newest count's heads that the ledger does not hold, in that count's order, with
                             their forms and their sentences by id (read again from the corpus when a band is cut).
                             A last column, `facts`, only where a head has any: what the cleaning said of it for
                             its writer (FACTS: Japanese cut_note, Chinese scripts), as JSON.
    <code>-en.record.json    the record: method, rule, where it stopped, per band and totals (record.py writes it).

A ledger row is never edited except to fill a fate a band left open (a lost verdict found again)."""
import csv
import json
import os

import common

LEDGER_COLS = ["count", "rank", "head", "gaps", "occ", "band", "fate", "entry_head"]
FRONTIER_COLS = ["rank", "head", "gaps", "occ", "per1000", "source", "forms", "examples"]
FACTS = ("cut_note", "scripts", "scripts_guess")      # what clean.py may say of a head, read back when its band is cut
KEPT = ("kept", "mended")
REPEATS = "taken out: repeats "                 # ... "<batch> <head>": the row of the same word that says it all (takeout.py)
csv.field_size_limit(10 ** 9)


def path(code, what):
    return os.path.join(common.STATE, "%s-en.%s" % (code, what))


def read_tsv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def write_tsv(p, cols, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(cols) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "")) for c in cols) + "\n")
    os.replace(tmp, p)


def counts(code):
    p = path(code, "counts.json")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)["counts"]


def add_count(code, c):
    """a new count beside the old ones (same id twice: the second is refused)"""
    cs = counts(code)
    if any(x["id"] == c["id"] for x in cs):
        raise SystemExit("count %s is recorded already" % c["id"])
    cs.append(c)
    os.makedirs(common.STATE, exist_ok=True)
    json.dump({"code": code, "counts": cs}, open(path(code, "counts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def ledger(code):
    return read_tsv(path(code, "ledger.tsv"))


def considered(code):
    return {r["head"] for r in ledger(code)}


def frontier(code):
    return read_tsv(path(code, "frontier.tsv"))


def join_forms(forms):
    """a head's forms in the frontier's one column: a space between them, or a bar after each where a form is of several
    words (an expression's: "en línia|en línies|")"""
    forms = forms or []
    return "".join(f + "|" for f in forms) if any(" " in f for f in forms) else " ".join(forms)


def split_forms(column):
    return [f for f in (column or "").split("|" if "|" in (column or "") else " ") if f]


def newest_count(code):
    """(count id, the heads to draw from in order: the frontier, as dicts bands.py takes)"""
    cs = counts(code)
    if not cs:
        raise SystemExit("no count recorded for %s: run count.py first" % code)
    out = []
    c = common.ro(common.corpus(code)) if os.path.exists(common.corpus(code)) else None
    for r in frontier(code):
        ex = []
        for i in (r.get("examples") or "").split():
            coll, tab, n = i.rsplit(":", 2)
            if c is not None and tab in ("pair", "xpair"):
                got = c.execute("SELECT src, dst FROM %s WHERE id=?" % tab, (int(n),)).fetchone()
                if got:
                    ex.append({"id": i, "text": got[0], "trans": got[1]})
        out.append({"head": r["head"], "rank": int(r["rank"]), "gaps": int(r["gaps"]), "occ": r["occ"],
                    "forms": split_forms(r.get("forms")) or [r["head"]], "examples": ex,
                    **(json.loads(r["facts"]) if r.get("facts") else {})})
    return cs[-1]["id"], out


def write_frontier(code, count_id, heads, pairs):
    """the frontier of a count: its heads the ledger does not hold, in its order (heads: the count's list)"""
    done = considered(code)
    rows = []
    for n, h in enumerate(heads, 1):
        if h["head"] in done:
            continue
        rows.append({"rank": h.get("rank", n), "head": h["head"], "gaps": h["gaps"], "occ": h.get("occ", ""),
                     "per1000": "%.4f" % (1000.0 * h["gaps"] / pairs), "source": h.get("source", ""),
                     "forms": join_forms(h.get("forms")),
                     "examples": " ".join(x["id"] for x in (h.get("examples") or []) if x.get("trans")),
                     "facts": facts_of(h)})
    write_tsv(path(code, "frontier.tsv"), frontier_cols(rows), rows)
    return rows


def facts_of(h):
    got = {k: h[k] for k in FACTS if h.get(k)}
    return json.dumps(got, ensure_ascii=False, sort_keys=True) if got else ""


def frontier_cols(rows):
    """the `facts` column only where a head has any: a language without them keeps its file as it was"""
    return FRONTIER_COLS + (["facts"] if any(r.get("facts") for r in rows) else [])


def ruler_stop(band_end_gaps, pairs, ruler, band=common.BAND):
    """bands written under `ruler`: the first band whose last head has fewer than `ruler` gaps per 1,000 pairs is the
    last one (band_end_gaps: the gaps of the 300th, 600th, ... head of the count)"""
    for b, g in enumerate(band_end_gaps, 1):
        if 1000.0 * g / pairs < ruler:
            return b
    return len(band_end_gaps) + 1


def set_band(code, b, rows):
    """the ledger with band b's rows replaced by `rows` (run twice: the same file); rows keep LEDGER_COLS"""
    keep = [r for r in ledger(code) if int(r["band"]) != b]
    write_tsv(path(code, "ledger.tsv"), LEDGER_COLS, keep + rows)
    # the frontier loses the heads the ledger now holds
    fr = [r for r in frontier(code) if r["head"] not in {x["head"] for x in rows}]
    write_tsv(path(code, "frontier.tsv"), frontier_cols(fr), fr)


def no_verdict(code):
    """(band, checker item) of every written entry still without a verdict, from the band files in work"""
    import bands
    out = []
    for r in ledger(code):
        if r["fate"] != "no verdict":
            continue
        b = int(r["band"])
        k = 0
        while os.path.exists("%s/%s-b%02d.c%d.in.json" % (bands.B, code, b, k)):
            for it in json.load(open("%s/%s-b%02d.c%d.in.json" % (bands.B, code, b, k), encoding="utf-8"))["items"]:
                if it["met"] == r["head"]:
                    out.append((b, {x: it[x] for x in it if x != "k"}))
            k += 1
    return out
