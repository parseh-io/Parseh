# SPDX-License-Identifier: GPL-3.0-or-later
"""How much of what the dictionaries leave unexplained the written entries cover, and what further bands would add.
    coverage.py keep <code> [<count.json>]   after count.py and clean.py, and again after every band is taken in: what
                                             the count's work files know and the state does not, into
                                             state/<code>-en.coverage.json
    coverage.py <code> [--json]              the figures, from the state files alone (the guide's build reads the JSON)

What `keep` keeps, of the NEWEST count: the words with any gap and their gaps; how many heads (and gaps) each rule left
out; the list's gaps; and the gaps that count gives to each head the ledger held already (a recount ranks them anew and
the frontier leaves them out).  The rest (bands, entries, ranks) is read from the ledger, the frontier and the record.

What the figures say, and what they do not.  A gap is one occurrence, in the sentence pairs read, of a word whose
English in that sentence no dictionary sense gives.  The gaps of a head with an entry are called COVERED: the most the
entries can explain.  Those whose English meets one of the ENTRY's meanings are EXPLAINED: the count's own test
(keys.py), on every occurrence and not on a sample.  It is a test of words: an entry that says "nevertheless" is not
counted as explaining a sentence translated "even so", and two words of one stem are taken for one.  Where a count takes
the written entries as known (cutcount.py), its own list no longer holds what they explain: give `keep` the file it
writes beside it, count-<code>.dictionary.json, the same count as if no entry had been written.  A head of the ledger that the newest count no longer lists (the dictionary, or the way of
counting, improved) is counted apart and covers nothing; one whose row was taken out because another row of its word says the same
(takeout.py --repeats) is covered by that row.  What further bands add is a forecast: the gaps of the
frontier's next heads, times the language's own kept share (and its own share of explained in covered)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import keys  # noqa: E402
import ledger  # noqa: E402

MIN_GAPS, MIN_SHARE = 3, 0.15          # count.py's keep rule, told here to say which part of it left a head out
AHEAD = (5, 10, 20)


def _sum(heads, gaps):
    return {"heads": len(heads), "gaps": sum(gaps[h] for h in heads)}


def explained(code, english):
    """{head considered: its gaps whose English meets the entry it was given} for every kept head"""
    data = {(r["batch"].rstrip("e"), r["head"]): r["meanings"] for r in
            ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code))}
    out, met, said = {}, {}, {}
    for r in ledger.ledger(code):
        if r["fate"] in ledger.KEPT:                    # a head asked again has two entries: what either says
            said.setdefault(r["head"], set()).update(keys.text_keys(data["%s-b%02d" % (code, int(r["band"])), r["entry_head"]]))
        elif r["fate"].startswith(ledger.REPEATS):      # its word is answered by the row that stays
            said.setdefault(r["head"], set()).update(keys.text_keys(data[tuple(r["fate"][len(ledger.REPEATS):].split(" ", 1))]))
    for h, have in said.items():
        out[h] = 0
        for en, k in (english.get(h) or {}).items():
            if en not in met:
                met[en] = {x for w in en.split() for x in keys.ekeys(w)}
            out[h] += k * bool(met[en] & have)
    return out


def keep(code, src=None):
    """state/<code>-en.coverage.json from the newest count's work files"""
    src = src or os.path.join(common.work(code), "count-%s.json" % code)
    with open(src, encoding="utf-8") as f:
        raw = json.load(f)
    with open(src.replace(".json", ".stats.json"), encoding="utf-8") as f:
        st = json.load(f)
    c = ledger.counts(code)[-1]
    with open(os.path.join(common.work(code), "count-%s.json" % c["id"]), encoding="utf-8") as f:
        L = json.load(f)["heads"]
    alone = bool(raw.get("by_dictionary"))               # counted as if no entry had been written: its own list is the measure
    if raw.get("cleaned") and not alone:
        raise SystemExit("%s takes the written entries as known: keep %s" % (src, src.replace(".json", ".dictionary.json")))
    L = raw["heads"] if alone else L
    if raw["pairs"] != c["pairs"] or not alone and len(L) != c["heads"]:
        raise SystemExit("%s is not the count %s was registered from" % (src, c["id"]))
    gap, occ = st["gap_by_head"], st["occ_by_head"]
    listed = set(st["listed"])
    noise = set(raw.get("closed_noise") or []) - listed
    out = [h for h in gap if h not in listed and h not in noise]
    few = [h for h in out if gap[h] < MIN_GAPS]
    low = [h for h in out if gap[h] >= MIN_GAPS and gap[h] < MIN_SHARE * occ[h]]
    done = set(few) | set(low)
    left = {"fewer than %d gaps" % MIN_GAPS: _sum(few, gap), "gap share under %s" % MIN_SHARE: _sum(low, gap),
            "a name": _sum([h for h in out if h not in done], gap), "grammar words": _sum(noise, gap)}
    in_list = [h for h in L if h.get("source") != "pilot"]
    lg = sum(h["gaps"] for h in in_list)
    beside = sum(h["gaps"] for h in raw["heads"] if h.get("source") not in ("alignment", "pilot"))
    # clean.py takes more out (the grammar table, Japanese pieces, ...): each step's heads are in the count's record
    left["cleaning"] = {"heads": max(0, len(raw["heads"]) - len(L)),
                        "gaps": max(0, sum(h["gaps"] for h in raw["heads"] if h.get("source") != "pilot") - lg)}
    now = {h["head"]: h["gaps"] for h in L}
    older = [r["head"] for r in ledger.ledger(code) if alone or r["count"] != c["id"]]
    keys.load_english(os.path.join(common.DICT_DIR, "en.db"))
    r = {"code": code, "count": c["id"], "pairs": c["pairs"],
         "words_with_a_gap": {"heads": len(gap), "gaps": sum(gap.values())},
         "expressions_counted_beside": {"heads": sum(1 for h in raw["heads"] if h.get("source") not in ("alignment", "pilot")),
                                        "gaps": beside},
         "left_out": left, "listed": {"heads": len(L), "gaps": lg},
         "considered_before": {h: now.get(h, 0) for h in older}, "explained": explained(code, st["english_by_head"])}
    p = ledger.path(code, "coverage.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=0)
    os.replace(p + ".tmp", p)
    return r


def figures(code):
    """the figures of one language, from its state files; None where its newest count has no kept figures"""
    p = ledger.path(code, "coverage.json")
    cs = ledger.counts(code)
    if not cs or not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        k = json.load(f)
    c = cs[-1]
    if k["count"] != c["id"]:
        return None                                     # a newer count came and nobody kept its figures: say nothing
    L, F = ledger.ledger(code), ledger.frontier(code)
    before, pairs = k["considered_before"], float(c["pairs"])
    covered = {"heads": 0, "gaps": 0}
    says, unread = 0, 0                                 # gaps explained; kept heads taken in since `keep` last ran
    gone = {"heads": 0, "with_an_entry": 0}
    kept_heads = {r["head"] for r in L if r["fate"] in ledger.KEPT or r["fate"].startswith(ledger.REPEATS)}
    for r in {r["head"]: r for r in L}.values():        # a head once, whether or not it was asked again
        g = before[r["head"]] if r["head"] in before else int(r["gaps"] or 0) if r["count"] == c["id"] else 0
        kept = r["head"] in kept_heads
        if not g:
            gone["heads"] += 1
            gone["with_an_entry"] += kept
        elif kept:
            covered["heads"] += 1
            covered["gaps"] += g
            says += min(g, k["explained"].get(r["head"], 0))
            unread += r["head"] not in k["explained"]
    everything = k["words_with_a_gap"]["gaps"] + k["expressions_counted_beside"]["gaps"]

    def of(g):
        return {"gaps": round(g), "per_1000_pairs": round(1000 * g / pairs, 2),
                "share_of_the_list": round(g / max(1, k["listed"]["gaps"]), 4), "share_of_all": round(g / max(1, everything), 4)}
    entries = sum(1 for r in L if r["fate"] in ledger.KEPT)
    share = entries / len(L) if L else 0
    if unread:
        raise SystemExit("%s: %d entries came in after its figures were kept: coverage.py keep %s" % (code, unread, code))
    ahead = []
    for n in AHEAD:
        x = F[: n * common.BAND]
        if not x or not L:
            break
        add = share * sum(int(h["gaps"]) for h in x if h.get("source") != "pilot")
        ahead.append({"bands": n, "heads": len(x), "through_rank": int(x[-1]["rank"]), "entries": round(share * len(x)),
                      "adds": of(add), "covered_then": of(covered["gaps"] + add),
                      "explained_then": of(says * (1 + add / covered["gaps"])) if covered["gaps"] else of(0)})
        if len(x) < n * common.BAND:
            break                                       # the list ends here: a longer reach would say the same
    return {"code": code, "language": common.LANG.get(code, code), "count": c["id"], "pairs": c["pairs"],
            "words_with_a_gap": k["words_with_a_gap"], "left_out": k["left_out"], "expressions": k["expressions_counted_beside"],
            "listed": k["listed"], "considered": len(L), "rank_reached": int(F[0]["rank"]) - 1 if F else c["heads"],
            "entries": entries, "kept_share": round(share, 3), "covered": dict(of(covered["gaps"]), heads=covered["heads"]), "explained": of(says),
            "no_longer_a_gap": gone, "ahead": ahead}


def text(x):
    def pc(v):
        return "%.1f %%" % (100 * v)

    def line(g):
        return "%.2f gaps per 1,000 pairs, %s of the list's, %s of all" % (
            g["per_1000_pairs"], pc(g["share_of_the_list"]), pc(g["share_of_all"]))
    out = ["%s (count %s): %d sentence pairs read" % (x["language"], x["count"], x["pairs"]),
           "words with a gap: %d, %d gaps" % (x["words_with_a_gap"]["heads"], x["words_with_a_gap"]["gaps"])]
    out += ["  left out, %s: %d words, %d gaps" % (k, v["heads"], v["gaps"]) for k, v in x["left_out"].items()]
    if x["expressions"]["heads"]:
        out.append("expressions counted beside them: %d, %d gaps" % (x["expressions"]["heads"], x["expressions"]["gaps"]))
    out += ["ranked: %d heads, %d gaps; considered: %d; rank reached: %d" % (
        x["listed"]["heads"], x["listed"]["gaps"], x["considered"], x["rank_reached"]),
        "entries: %d (kept share %.3f); heads with one that are still a gap without it: %d" % (
            x["entries"], x["kept_share"], x["covered"]["heads"]),
        "covered: " + line(x["covered"]), "explained: " + line(x["explained"]),
        "considered and no longer a gap in this count: %d, %d of them with an entry" % (
            x["no_longer_a_gap"]["heads"], x["no_longer_a_gap"]["with_an_entry"])]
    out += ["%d bands more (%d heads, to rank %d): about %d entries, +%.2f covered; then covered %s; explained %s" % (
        a["bands"], a["heads"], a["through_rank"], a["entries"], a["adds"]["per_1000_pairs"], line(a["covered_then"]),
        line(a["explained_then"]))
        for a in x["ahead"]]
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1] == "keep":
        keep(sys.argv[2], *sys.argv[3:4])
        sys.argv = [sys.argv[0], sys.argv[2]]
    f = figures(sys.argv[1])
    if f is None:
        raise SystemExit("%s: its newest count has no kept figures (coverage.py keep %s, after the count)" % (sys.argv[1], sys.argv[1]))
    print(json.dumps(f, ensure_ascii=False, indent=1) if "--json" in sys.argv else text(f))
