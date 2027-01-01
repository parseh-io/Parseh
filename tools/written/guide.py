# SPDX-License-Identifier: GPL-3.0-or-later
"""The written entries' figures as the guide shows them (html-guide/, "Written entries: how they are made").
    guide.py                     the JSON, on standard output: every language that has a file of entries
Read from the state files and the data alone, no work file and no model; html-guide/engine/written.py reads it at every
compile made in a checkout, and keeps the answer in html-guide/written.json for an install, which has no tools/.

EVERY LANGUAGE BY THE SAME LIST: the newest count, as if no entry had been written.  It is put together again from what
the state keeps (coverage.json's gaps of the heads considered, and the frontier), because Japanese's own newest list
takes its entries as known.  So its ranks here are this list's, and may differ from a rank a record or stops.py prints."""
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import coverage  # noqa: E402
import ledger  # noqa: E402

EXAMPLES = (("ca", "ingrés"), ("ca", "llista"), ("ca", "estar a punt"))       # the words the page follows through the count
POINTS = 40                     # points of a curve, each side of the rank reached
NEXT = 5 * common.BAND          # "the words after those": five bands


def ranked(code, k, c, L, F):
    """[(gaps, asked, head)] of the newest list, in its order; among equals the ones asked first, as they were"""
    now = {}
    for r in L:
        h, known = r["head"], k["considered_before"]
        g = known[h] if h in known else int(r["gaps"] or 0) if r["count"] == c["id"] else 0
        if g:
            now[h] = g
    rows = [(g, True, h) for h, g in now.items()] + [(int(r["gaps"]), False, r["head"]) for r in F if r.get("source") != "pilot"]
    return sorted(rows, key=lambda x: (-x[0], not x[1]))


def thin(points):
    """a curve's points, its ends and POINTS between them"""
    step = max(1, len(points) // POINTS)
    return points[::step] + ([points[-1]] if (len(points) - 1) % step else [])


def when(c):
    return datetime.date.fromisoformat(c["made"][:10]).isoformat()


def language(code):
    f = coverage.figures(code)
    if f is None:
        raise SystemExit("%s: its newest count has no kept figures (coverage.py keep %s, after the count)" % (code, code))
    with open(ledger.path(code, "coverage.json"), encoding="utf-8") as fh:
        k = json.load(fh)
    with open(ledger.path(code, "record.json"), encoding="utf-8") as fh:
        rec = json.load(fh)
    L, F, cs = ledger.ledger(code), ledger.frontier(code), ledger.counts(code)
    c, pairs, ruler = cs[-1], cs[-1]["pairs"], common.RULER
    rows = ranked(code, k, c, L, F)
    total = k["listed"]["gaps"]
    share = f["entries"] / len(L)                                    # entries kept, of the heads asked
    yields = f["explained"]["gaps"] / f["covered"]["gaps"]           # explained, of the gaps covered
    says = k["explained"]

    def worth(rs):
        """what asking these words would add: coverage.py's own forecast"""
        g = share * sum(x[0] for x in rs)
        return {"heads": len(rs), "entries": round(share * len(rs)), "covered_per_1000": round(1000 * g / pairs, 2),
                "explained_per_1000": round(1000 * yields * g / pairs, 2), "explained_share": round(yields * g / total, 4)}
    above = [x for x in rows if 1000.0 * x[0] / pairs >= ruler]
    missing = [x for x in above if not x[1]]
    below = [x for x in rows if not x[1] and 1000.0 * x[0] / pairs < ruler]
    done, y = [[0, 0]], 0
    for i, x in enumerate((x for x in rows if x[1]), 1):
        y += min(x[0], says.get(x[2], 0))
        done.append([i, round(y / total, 4)])
    at, ahead = done[-1][0], [done[-1]]
    for i, x in enumerate((x for x in rows if not x[1]), 1):
        y += share * yields * x[0]
        ahead.append([at + i, round(y / total, 4)])
    asked_above = sum(min(x[0], says.get(x[2], 0)) for x in above if x[1])
    asked_below = [x for x in rows if x[1] and 1000.0 * x[0] / pairs < ruler]
    first = next(x for x in cs if x["id"] == L[-1]["count"])          # the list its last band was cut from
    lo = f["left_out"]
    # the newest list's own numbering, where it is this list; Japanese's is not (above)
    rank = next((i for i, x in enumerate(rows) if not x[1]), len(rows))
    if F and f["listed"]["heads"] == c["heads"]:
        rank = f["rank_reached"]
    # a level somebody set on an earlier count ("reach rank 10,200"), which has another rank in this one
    level = re.search(r"reach rank ([\d,]+)", (rec.get("rule") or {}).get("words", ""))
    return {
        "code": code, "language": f["language"], "counted": when(c), "pairs": pairs,
        "collections": [{"name": x["name"].split(" (")[0], "pairs": x["pairs_in_corpus"]} for x in c["collections"]
                        if x["key"] not in c.get("left_out", [])],
        "left_out_collections": [next(x["name"].split(" (")[0] for x in c["collections"] if x["key"] == k2) for k2 in c.get("left_out", [])],
        "on_the_list_with_an_entry": f["covered"]["heads"],
        "unexplained": f["words_with_a_gap"], "expressions": f["expressions"]["heads"],
        "left_out": {"few": lo["fewer than %d gaps" % coverage.MIN_GAPS]["heads"],
                     "share": lo["gap share under %s" % coverage.MIN_SHARE]["heads"],
                     "names": lo["a name"]["heads"], "grammar": lo["grammar words"]["heads"] + lo["cleaning"]["heads"]},
        "listed": f["listed"]["heads"], "listed_gaps": total,
        "asked": sum(1 for x in rows if x[1]), "entries": f["entries"],
        # the rank down to which every word of the newest list was asked; where words high in it never were (counted
        # again, and nothing written since), `written_from` has the last rank of the list they were written from
        "rank": rank,
        "written_from": {"counted": when(first), "pairs": first["pairs"], "listed": first["heads"],
                         "rank": max(int(r["rank"]) for r in L if r["count"] == first["id"])} if missing else None,
        "rank_before": int(level[1].replace(",", "")) if level else None,
        "ruler": {"per_1000": ruler, "rank": len(above), "asked": len(above) - len(missing)},
        "list_ends_above_the_ruler": not [x for x in rows if 1000.0 * x[0] / pairs < ruler],
        "covered": {"share": f["covered"]["share_of_the_list"], "per_1000": f["covered"]["per_1000_pairs"]},
        "explained": {"share": f["explained"]["share_of_the_list"], "per_1000": f["explained"]["per_1000_pairs"],
                      "share_of_all": f["explained"]["share_of_all"]},
        "gaps_per_1000": round(1000.0 * total / pairs, 1),
        "missing": worth(missing), "after": worth(below[:NEXT]), "rest": worth([x for x in rows if not x[1]]),
        "explained_above_the_ruler": round(1000.0 * asked_above / pairs, 2),
        "asked_below_the_ruler": {"heads": len(asked_below), "to_the_rank": max(0, rank - len(above)),
                                  "further": len(asked_below) - max(0, rank - len(above)), "explained_per_1000": round(
            1000.0 * sum(min(x[0], says.get(x[2], 0)) for x in asked_below) / pairs, 2)},
        "tokens_per_entry": rec["totals"]["tokens_per_kept_entry"],
        "done": thin(done), "ahead": thin(ahead)}


def words():
    """{"<code> <head>": its facts, as the page says them}: where it was ranked last, and the entry it was given then"""
    out = {}
    for code, head in EXAMPLES:
        r = [r for r in ledger.ledger(code) if r["head"] == head and r["fate"] in ledger.KEPT][-1]
        batch = "%s-b%02d" % (code, int(r["band"]))
        e = next(x for x in ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code))
                 if x["head"] == r["entry_head"] and x["batch"].rstrip("e") == batch)
        with open(ledger.path(code, "coverage.json"), encoding="utf-8") as f:
            met = json.load(f)["explained"].get(head, 0)
        gaps, occ, x = int(r["gaps"]), int(r["occ"]), json.loads(e["example"])
        out["%s %s" % (code, head)] = {
            "rank": "{:,}".format(int(r["rank"])), "gaps": "{:,}".format(gaps), "uses": "{:,}".format(occ),
            "share": "%d" % (100 * gaps / occ), "explained": "{:,}".format(min(met, gaps)),
            "meanings": e["meanings"].replace(" ; ", "; "), "example": x["text"], "translation": x["trans"]}
    return out


def in_use():
    """[the glosses read with the entries off, then on]: one row a language, its newest measure with one translator installed
    (the last such row; a second reader of the same sentences is left out), from the table "What a0.8.11 measured" of docs/written-database.md, which is where the measure is kept"""
    with open(os.path.join(common.HERE, "..", "..", "docs", "written-database.md"), encoding="utf-8") as f:
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in f if ln.startswith("| ")]
    out = {}
    for r in rows:
        if len(r) == 8 and r[1].startswith("one translator") and "reader 2" not in r[1] and r[7] in ("on", "off"):
            better, worse, same = (int(x) for x in r[4].split("/"))
            before, after = (int(x) for x in r[5].split("\u2192"))
            out[r[0].split("-")[0]] = {
                "sentences": int(r[2]), "changed": int(r[3]), "better": better, "worse": worse, "same": same,
                "wrong_before": before, "wrong_after": after, "on": r[7] == "on"}
    return out


def in_a_deck():
    """{code: {"before", "after", "of"}}: of the entries' heads the dictionary lacks, how many were words of a practice pack
    before Parseh looked for phrases in an unspaced language's sentences, and how many are since (written-database.md)"""
    with open(os.path.join(common.HERE, "..", "..", "docs", "written-database.md"), encoding="utf-8") as f:
        said = re.search(r"in the deck before -> after (.{0,90})", " ".join(f.read().split()))
    return {c: {"before": int(a), "after": int(b), "of": int(n)}
            for c, a, b, n in re.findall(r"([a-z]+)-en (\d+) -> (\d+) of (\d+)", said[1] if said else "")}


def codes():
    tail = "-en.written.tsv"
    return sorted(n[:-len(tail)] for n in os.listdir(common.DATA) if n.endswith(tail))


def said():
    return json.dumps({"rule": {"gaps": coverage.MIN_GAPS, "share": coverage.MIN_SHARE, "band": common.BAND}, "words": words(), "in_use": in_use(), "in_a_deck": in_a_deck(),
                       "languages": sorted((language(c) for c in codes()), key=lambda x: -x["entries"])}, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(said())
