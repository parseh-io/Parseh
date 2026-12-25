# SPDX-License-Identifier: GPL-3.0-or-later
"""fourway.py <code> <seed> [--skip read.json ...] [--db path --side src|dst] [--n 60] [lib]: the items of a read
that DRIVES THE LOOKUP AS THE PRODUCT DOES (docs/lookup-by-language.md, "The read"; the coordinator's ruling of
12-25: every earlier read measured the Dictionary door's path alone).

Sentences of prose are drawn at random (the seed) from the Words door's pair database, as tools/lookup/sentences.py
draws them; in each, ONE word is drawn at random among its words, and it gets FOUR answers:
  reader/established, reader/new  THE PAGE'S OWN ANSWER: the sentence read by glossing.read_sentence (the
                                  engine's analysis, units and vote, gloss English), the word's chosen sense and
                                  the equivalent it gives, wherever that sense came from (the bilingual
                                  dictionary, the English tables, the language's own);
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
import glossing  # noqa: E402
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


def door_answer(word, on):
    with resolve.reader(code, on):
        es = owndict.entries(code, word, quoted=True)
    return shown(es[0] if es else None)


WORDISH = re.compile(r"[^\W\d_]")


def page_answer(r, span):
    """What the page shows for the word at `span` of the sentence read by glossing.read_sentence: its chosen sense
    (from the bilingual dictionary, the English tables or the language's own) and the equivalent it gives."""
    w = next((w for w in r["words"] if w["span"][0] <= span[0] < w["span"][1]), None)
    if not w:
        return None
    sn = w.get("sense") or {}
    if not sn and not w.get("equivalent"):
        return None
    return {"headword": w.get("lemma") or "", "pos": (w.get("upos") or "").lower(),
            "senses": [x for x in ((w.get("equivalent") or "") + (" — " + sn["definition"][:180] if sn.get("definition")
                                                                   else ""),) if x],
            "source": sn.get("source") or "", "via": ""}


out, drawn, seen, names, reach, own_shown = [], 0, set(), 0, 0, 0
for pid in ids:
    if len(out) >= N:
        break
    src, coll = db.execute("SELECT %s, coll FROM xpair WHERE id = ?" % side, (pid,)).fetchone()
    drawn += 1
    rs = {}
    for on in (False, True):
        with resolve.reader(code, on):
            rs[on] = glossing.read_sentence(code, "en", src, None, None, None, None)
    cands = []
    for w in rs[False]["words"]:
        text = src[w["span"][0]:w["span"][1]]
        if len((w.get("unit") or {}).get("pieces") or [w["span"]]) == 1 and WORDISH.search(text) \
                and text not in skip and text not in seen:
            cands.append((w, text))
    if not cands:
        continue
    w0, word = rnd.choice(cands)
    seen.add(word)
    r_est, r_new = page_answer(rs[False], w0["span"]), page_answer(rs[True], w0["span"])
    unit = w0.get("unit") or {}
    name = (unit.get("sort") or "") == "name" or (unit.get("kind") or "") == "name"
    names += name
    reach += bool(r_new)
    own_shown += bool(r_new and r_new["source"] == "own")
    out.append({"n": len(out) + 1, "sentence": src, "word": word, "collection": coll, "pair": pid,
                "span": w0["span"],
                "unit": {"lemma": w0.get("lemma"), "kind": unit.get("kind"), "sort": unit.get("sort"), "name": name,
                         "upos": w0.get("upos")},
                "reader": {"established": r_est, "new": r_new, "how": ["page", "page"]},
                "door": {"established": door_answer(word, False), "new": door_answer(word, True)}})
    print(len(out), word, file=sys.stderr, flush=True)
counts = dict(COUNT, sentences_glossed=drawn, items=len(out), reader_answered_new=reach, names=names,
              reader_own_sense_shown=own_shown)
json.dump({"code": code, "seed": seed, "collections": COLLS, "sentences_drawn": drawn, "skipped_forms": len(skip),
           "counts": counts, "items": out},
          open(common.work("read", "%s.%d.fourway.json" % (code, seed)), "w"), ensure_ascii=False, indent=0)
print(code, seed, json.dumps(counts))
