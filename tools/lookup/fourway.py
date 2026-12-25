# SPDX-License-Identifier: GPL-3.0-or-later
"""fourway.py <code> <seed> [--skip read.json ...] [--db path --side src|dst] [--n 60] [lib]: the items of a read
that DRIVES THE LOOKUP AS THE PRODUCT DOES (docs/lookup-by-language.md, "The read"; the coordinator's ruling of
12-25: every earlier read measured the Dictionary door's path alone).

Sentences of prose are drawn at random (the seed) from the Words door's pair database, as tools/lookup/sentences.py
draws them; in each, ONE word is drawn at random among its words, and it gets FOUR answers:
  reader/established, reader/new  the sentence glossed by the engine (its analysis of the sentence, then
                                  glossunits.units, as the glossing does), and the own-language entry the reader
                                  would show for that word: the entry its unit names where that is the language's
                                  own (glossunits._own_whole), else, among its unit's lemma's own entries as
                                  written (glosslexicon's own senses: owndict.entries(lemma, via_forms=False)), the
                                  first of the part of speech the sentence's analysis gives the word, else the
                                  first (a stand-in for the glossing's vote, which weighs the part of speech);
  door/established, door/new      the word typed alone into the Dictionary door: the first entry owndict.entries
                                  gives the bare word.
Each under the established lookup and under the new (resolve.reader).  A form of an earlier read (--skip) is never
drawn again.  -> <work>/read/<code>.<seed>.fourway.json: {"items": [...], "counts": {...}}, the counts saying how
often _own_whole was asked and answered (on every word of every sentence glossed), how many of the drawn words reach
an own entry in the reader, and how many of them the engine reads as names."""
import json
import random
import re
import sqlite3
import sys

import common

COLLS = ("mizan", "globalvoices")
args = sys.argv[1:]
skip_files, opts = [], {"--db": None, "--side": "src", "--n": "60"}
while "--skip" in args:
    i = args.index("--skip")
    skip_files.append(args[i + 1])
    del args[i:i + 2]
for o in opts:
    if o in args:
        i = args.index(o)
        opts[o] = args[i + 1]
        del args[i:i + 2]
code, seed, N = args[0], int(args[1]), int(opts["--n"])
lookup, owndict = common.setup(args[2] if len(args) > 2 else None)
import analyzer  # noqa: E402
import glossunits  # noqa: E402
import resolve  # noqa: E402

skip = set()
for p in skip_files:
    d = json.load(open(p))
    skip |= {it.get("form") or it.get("word") for it in (d.get("items") if isinstance(d, dict) else d)}
db = sqlite3.connect("file:%s?mode=ro" % (opts["--db"] or common.os.path.join(common.CORPUS, "%s-en.db" % code)),
                     uri=True)
side = opts["--side"]
assert side in ("src", "dst")
ids = [i for (i,) in db.execute("SELECT id FROM xpair WHERE coll IN (%s) ORDER BY id" % ",".join("?" * len(COLLS)),
                                COLLS)]
rnd = random.Random(seed)
rnd.shuffle(ids)

# how often the reader's one out-of-sentence path is asked, and answers
COUNT = {"own_whole_asked": 0, "own_whole_answered": 0, "with_token": 0}
_real = glossunits._own_whole


def _counted(c, word, res, token=None):
    COUNT["own_whole_asked"] += 1
    COUNT["with_token"] += token is not None
    got = _real(c, word, res, token)
    COUNT["own_whole_answered"] += got is not res and bool(got.get("words"))
    return got


glossunits._own_whole = _counted


def shown(e):
    if not e:
        return None
    senses = [x.get("definition") for x in e.get("senses") or () if x.get("definition")][:3]
    return {"headword": e.get("headword"), "pos": e.get("pos") or "", "senses": [x[:200] for x in senses],
            "source": e.get("source"), "via": e.get("via") or ""}


def _pos_fits(pos, upos):
    p = (pos or "").lower()
    u = resolve._POS_AS_ENGINE.get((upos or "").lower(), (upos or "").lower())
    return bool(u) and (p == u or {p, u} <= {"verb", "aux"} or {p, u} <= {"name", "propn", "noun"} and u != "noun")


def reader_answer(u, on, upos):
    """The own entry the reader shows for the word of unit `u`, under the lookup `on`: the one its unit names where
    that is the language's own, else, among its lemma's own entries as written, the first of the part of speech the
    sentence's analysis gives the word (the glossing's vote weighs the part of speech), else the first."""
    with resolve.reader(code, on):
        ent = u.get("entry")
        if isinstance(ent, (list, tuple)) and len(ent) == 2 and ent[0] == "own":
            return shown(owndict.entry(code, ent[1])), "own-whole"
        lemma = u.get("lemma") or ""
        es = owndict.entries(code, lemma, via_forms=False) if lemma else []
        fit = [e for e in es if _pos_fits(e.get("pos"), upos)]
        return shown((fit or es or [None])[0]), "lemma"


def door_answer(word, on):
    with resolve.reader(code, on):
        es = owndict.entries(code, word, quoted=True)
    return shown(es[0] if es else None)


WORDISH = re.compile(r"[^\W\d_]")
out, drawn, seen, names, reach = [], 0, set(), 0, 0
for pid in ids:
    if len(out) >= N:
        break
    src, coll = db.execute("SELECT %s, coll FROM xpair WHERE id = ?" % side, (pid,)).fetchone()
    drawn += 1
    try:
        a = analyzer.analyze(code, src, syntax=True)
        a = a if a.ok else None
    except Exception:           # noqa: BLE001  as the glossing: an analyzer that breaks is not there
        a = None
    us = {}
    for on in (False, True):
        with resolve.reader(code, on):
            us[on] = glossunits.units(code, src, a)
    cands = []
    for u in us[False]:
        text = src[u["span"][0]:u["span"][1]]
        if len(u.get("pieces") or ()) == 1 and WORDISH.search(text) and text not in skip and text not in seen:
            cands.append((u, text))
    if not cands:
        continue
    u0, word = rnd.choice(cands)
    u1 = next((u for u in us[True] if u["span"] == u0["span"]), None) or \
        next((u for u in us[True] if u["span"][0] <= u0["span"][0] < u["span"][1]), u0)
    seen.add(word)
    upos = next((w.upos for t in (a.tokens if a else ()) if t.start < u0["span"][1] and t.end > u0["span"][0]
                 for w in t.parsed() if w.upos), "")
    r_est, how_est = reader_answer(u0, False, upos)
    r_new, how_new = reader_answer(u1, True, upos)
    name = (u1.get("sort") or "") == "name" or (u1.get("kind") or "") == "name"
    names += name
    reach += r_new is not None
    out.append({"n": len(out) + 1, "sentence": src, "word": word, "collection": coll, "pair": pid,
                "unit": {"lemma": u1.get("lemma"), "kind": u1.get("kind"), "sort": u1.get("sort"), "name": name,
                         "upos": upos},
                "reader": {"established": r_est, "new": r_new, "how": [how_est, how_new]},
                "door": {"established": door_answer(word, False), "new": door_answer(word, True)}})
    print(len(out), word, file=sys.stderr, flush=True)
counts = dict(COUNT, sentences_glossed=drawn, items=len(out), reader_reach_new=reach, names=names)
json.dump({"code": code, "seed": seed, "collections": COLLS, "sentences_drawn": drawn, "skipped_forms": len(skip),
           "counts": counts, "items": out},
          open(common.work("read", "%s.%d.fourway.json" % (code, seed)), "w"), ensure_ascii=False, indent=0)
print(code, seed, json.dumps(counts))
