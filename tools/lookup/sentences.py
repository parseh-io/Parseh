# SPDX-License-Identifier: GPL-3.0-or-later
"""sentences.py <code> <seed> [--skip read.json ...] [--db path --side src|dst] [lib]: the items of a blind read IN SENTENCES
(docs/lookup-by-language.md, "The read").  Sentences of prose are drawn at random (the seed) from the Words door's pair
database (<corpus>/<code>-en.db, or the --db named, table xpair, the collections named in COLLS: translated books and
news, never speech; --side dst where the language is the database's second, as Italian in en-it.db, whose words are
then cut from the sentence here, the elided and hyphened ones kept whole); each word as the sentence writes it, its
capital kept;
in each, the words whose own-dictionary entries the new lookup changes (owndict.entries, the established lookup against
the new); one such word is drawn, and one entry the new lookup ADDS for it, with its first senses.  One item per form;
a form of an earlier read (--skip: a read's items file, read 1 or read 2 or a read of this tool) is never drawn again,
since a diagnosed item is development.  -> <work>/read/<code>.<seed>.sentences.json: {"items": [...]} with the
sentence, the word, the entry; and, apart, how each was found (never shown to a reader)."""
import json
import random
import re
import sqlite3
import sys

import common

COLLS = ("mizan", "globalvoices")     # translated books (Persian's Mizan) and news; never covost or commonvoice
args = sys.argv[1:]
skip_files, opts = [], {"--db": None, "--side": "src"}
while "--skip" in args:
    i = args.index("--skip")
    skip_files.append(args[i + 1])
    del args[i:i + 2]
for o in opts:
    if o in args:
        i = args.index(o)
        opts[o] = args[i + 1]
        del args[i:i + 2]
code, seed = args[0], int(args[1])
lookup, owndict = common.setup(args[2] if len(args) > 2 else None)
import resolve  # noqa: E402

skip = set()
for p in skip_files:
    d = json.load(open(p))
    skip |= {it.get("form") or it.get("word") for it in (d.get("items") if isinstance(d, dict) else d)}
db = sqlite3.connect("file:%s?mode=ro" % (opts["--db"] or common.os.path.join(common.CORPUS, "%s-en.db" % code)),
                     uri=True)
side = opts["--side"]
assert side in ("src", "dst")
WORD = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*")
ids = [i for (i,) in db.execute("SELECT id FROM xpair WHERE coll IN (%s) ORDER BY id" % ",".join("?" * len(COLLS)),
                                COLLS)]
rnd = random.Random(seed)
rnd.shuffle(ids)


def sig(form, on):
    with resolve.reader(code, on):
        es = owndict.entries(code, form, quoted=True)
    return es, {(e["source"], e["headword"], e.get("via") or "") for e in es}


out, drawn, seen = [], 0, set()
for pid in ids:
    if len(out) >= 60:
        break
    src, coll = db.execute("SELECT %s, coll FROM xpair WHERE id = ?" % side, (pid,)).fetchone()
    drawn += 1
    # each word AS THE SENTENCE WRITES IT (a capital kept: a person taps Martin, not martin); the database's own
    # words (xtok, lower-cased) say which, where the language is its first
    written = {w.casefold(): w for w in WORD.findall(src)}
    if side == "src":
        words = [written.get(w.casefold(), w) for (w,) in
                 db.execute("SELECT word FROM xtok WHERE xpair_id = ? ORDER BY rowid", (pid,))]
    else:
        words = WORD.findall(src)
    changed = []
    for w in dict.fromkeys(words):
        if w in skip or w in seen or not any(ch.isalpha() for ch in w):
            continue
        _old, a = sig(w, False)
        new, b = sig(w, True)
        if b - a:
            changed.append((w, new, sorted(b - a)))
    if not changed:
        continue
    w, new, added = rnd.choice(changed)
    s, head, via = rnd.choice(added)
    e = next(e for e in new if (e["source"], e["headword"], e.get("via") or "") == (s, head, via))
    senses = [x.get("definition") for x in e.get("senses") or () if x.get("definition")][:3]
    seen.add(w)
    out.append({"n": len(out) + 1, "sentence": src, "word": w, "headword": head, "pos": e.get("pos") or "",
                "senses": [x[:200] for x in senses], "source": s, "via": via, "collection": coll, "pair": pid})
json.dump({"code": code, "seed": seed, "collections": COLLS, "sentences_drawn": drawn, "skipped_forms": len(skip),
           "items": out}, open(common.work("read", "%s.%d.sentences.json" % (code, seed)), "w"),
          ensure_ascii=False, indent=0)
print(code, seed, "sentences drawn", drawn, "items", len(out))
