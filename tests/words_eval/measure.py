# SPDX-License-Identifier: GPL-3.0-or-later
"""How thorough each level of a pair's practice pack is, and why a word falls short: the Words evaluation's
measure (docs/words.md, "Measuring the packs").

    python3 tests/words_eval/measure.py <tree> <code> <gloss> <out-dir> [--align off] [--tag NAME]

<tree> is a throwaway Parseh tree holding the pair's corpus, the dictionaries, the frequency lists and the rest
(tests/words_eval/tree.py makes one); its lib/ is the code measured.  The pack is built there once, with
lib/wordpack.py's TRACE set, and <out-dir> gets:

  <pair>.json      per level: words, usable (three sentences or more), the words short of three split into
                   NOT IN THE DATA (their forms, as the pack joins and pivots them, are in fewer than three of
                   the corpus's sentences) and LOST TO THE RULES; for the lost ones the named step that turned
                   each of their sentences away (wordpack.STEPS); the short words' classes (a name, an
                   interjection, a letter or affix or piece of the list, a word of another script, a word);
                   sources, harder words per sentence, translations; the pack's meta; size, time and memory
  <pair>.sheet.md  the first 100 words of level 1: word, gloss, main translation (and whether the dictionary
                   names it), the first sentence and its translation, for a person to read
  <pair>.db        the pack itself, for tests/words_eval/expect.py

Nothing outside <tree> and <out-dir> is read or written.
"""
import argparse
import collections
import json
import os
import resource
import shutil
import sqlite3
import statistics
import sys
import time
import unicodedata

ap = argparse.ArgumentParser()
ap.add_argument("tree")
ap.add_argument("code")
ap.add_argument("gloss")
ap.add_argument("out")
ap.add_argument("--align", choices=("on", "off"), default="on")
ap.add_argument("--tag", default="")
a = ap.parse_args()

TREE = os.path.abspath(a.tree)
OUT = os.path.abspath(a.out)
os.makedirs(OUT, exist_ok=True)
os.chdir(TREE)
sys.path.insert(0, os.path.join(TREE, "lib"))
import languages      # noqa: E402
import lookup         # noqa: E402
import wordpack       # noqa: E402

if a.align == "off":
    wordpack.ALIGN_MIN_PAIRS = 10 ** 9
pair = "%s-%s" % (a.code, a.gloss)
name = pair + (("." + a.tag) if a.tag else "")
wordpack.TRACE = collections.defaultdict(collections.Counter)
t0 = time.time()
b = wordpack._Builder(a.code, a.gloss, lambda *x, **k: None, None, None)
path = b.run(wordpack.path_for(a.code, a.gloss))
secs = round(time.time() - t0, 1)
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
why = wordpack.TRACE
L = b.L

# -- what the corpus holds for each word, as the pack reads it (joins and pivots counted: the first
#    evaluation's count read the corpus's own table and missed Persian's joined forms)
data = {k: sum(b.df.get(f, 0) for f in w.forms) for k, w in b.words.items()}

c = sqlite3.connect(path)
cols = {r[1] for r in c.execute("PRAGMA table_info(sent)")}
tr = collections.defaultdict(list)
for k, shown, n, ds in c.execute("SELECT key, shown, n, dict_sense FROM trans ORDER BY rowid"):
    tr[k].append((shown, n, ds))
topics = {k for (k,) in c.execute("SELECT DISTINCT key FROM topic")}
picts = {k for (k,) in c.execute("SELECT DISTINCT key FROM pict")}
sents = collections.defaultdict(list)
for row in c.execute("SELECT key, words, level, whole, source, dst, help, origin FROM sent ORDER BY id"):
    sents[row[0]].append(row[1:])
rows = list(c.execute("SELECT key, head, pos, rank, level, multi, gloss, nsent FROM word ORDER BY level, rank"))

# -- the classes of a word (0.4), from the dictionary as the pack read it
dpath = lookup.path_for(L.key) if hasattr(lookup, "path_for") else None
dic = sqlite3.connect("file:%s?mode=ro" % dpath, uri=True) if dpath and os.path.isfile(dpath) else None
NOT_WORDS = getattr(wordpack, "_NOT_WORDS", frozenset())


def entries_of(forms):
    if dic is None:
        return []
    out = []
    for f in forms:
        out += dic.execute("SELECT e.pos, e.headword FROM form f JOIN entry e ON e.id = f.entry_id "
                           "WHERE f.form = ?", (f,)).fetchall()
    return out


def other_script(s):
    letters = [ch for ch in s if ch.isalpha()]
    if not letters:
        return False
    if L.chars:
        return not L.has_script(s)
    return any(not unicodedata.name(ch, "").startswith("LATIN") for ch in letters)


def klass(k, head, pos):
    w = b.words.get(k)
    forms = sorted((w.forms if w else {k}) | {k, head})
    es = entries_of(forms)
    poses = {(p or "").lower() for p, _h in es}
    if other_script(head):
        return "another script"
    if "name" in poses or (pos or "") == "name":
        return "name"
    if es and poses <= {"intj", "interjection"}:
        return "interjection"
    if (L.spaced and len(head) == 1) or (es and poses <= NOT_WORDS) or not es:
        return "letter, affix or piece of the list"
    return "word"


out = {"pair": pair, "tag": a.tag, "align": a.align, "secs": secs, "peak_mb": peak,
       "size_mb": round(os.path.getsize(path) / 1e6, 1), "levels": []}
six = [r for r in rows if r[4] == 6]
groups = [(lv, None, [r for r in rows if r[4] == lv]) for lv in sorted({r[4] for r in rows})]
for nm, lo, hi in (("6a", 12000, 24000), ("6b", 24000, 48000), ("6c", 48000, 1 << 40)):
    part = [r for r in six if lo < r[3] <= hi]
    if part:
        groups.append((nm, (lo, hi), part))
for lv, span, ws in groups:
    n = len(ws) or 1
    ns = [r[7] for r in ws]
    translated = [sum(1 for s in sents.get(r[0], ()) if s[4]) for r in ws]
    short = [r for r in ws if r[7] < 3]
    lost = [r for r in short if data.get(r[0], 0) >= 3]
    steps = collections.Counter()
    for r in lost:
        steps.update(why.get(r[0], {}))
    by_source = collections.Counter(s[3] for r in ws for s in sents.get(r[0], ()))
    helps = [len(json.loads(s[5])) if s[5] else 0 for r in ws for s in sents.get(r[0], ())]
    lens = [s[0] for r in ws for s in sents.get(r[0], ())]
    classes = collections.Counter(klass(r[0], r[1], r[2]) for r in short)
    lost_classes = collections.Counter(klass(r[0], r[1], r[2]) for r in lost)
    row = lambda r: [r[1], r[2], r[3], r[7], data.get(r[0], 0), [t[0] for t in tr.get(r[0], [])[:3]],
                     (r[6] or "")[:60]]
    out["levels"].append({
        "level": lv, "ranks": span, "words": len(ws),
        "usable_3plus": round(sum(1 for x in ns if x >= 3) / n, 3),
        "usable_translated_3plus": round(sum(1 for x in translated if x >= 3) / n, 3),
        "short_of_3": len(short),
        "short_not_in_data": len(short) - len(lost),
        "short_lost_to_rules": len(lost),
        "lost_steps": dict(steps),
        "lost_offered_3plus": sum(1 for r in lost if sum(why.get(r[0], {}).values()) >= 3),
        "short_classes": dict(classes), "lost_classes": dict(lost_classes),
        "no_sentence": sum(1 for x in ns if x == 0),
        "median_sentences": statistics.median(ns) if ns else 0,
        "with_translation": round(sum(1 for r in ws if tr.get(r[0])) / n, 3),
        "main_from_dictionary": round(sum(1 for r in ws if tr.get(r[0]) and tr[r[0]][0][2] >= 0) / n, 3),
        "with_gloss": round(sum(1 for r in ws if r[6]) / n, 3),
        "with_topic": round(sum(1 for r in ws if r[0] in topics) / n, 3),
        "with_pictogram": round(sum(1 for r in ws if r[0] in picts) / n, 3),
        "sentences_by_source": {str(k): v for k, v in sorted(by_source.items())},
        "harder_words_per_sentence": round(statistics.mean(helps), 3) if helps else 0,
        "sentence_words_mean": round(statistics.mean(lens), 1) if lens else 0,
        "first": [row(r) for r in ws[:30]],
        "lost_sample": [row(r) + [dict(why.get(r[0], {}))] for r in lost[:30]],
        "short_sample_by_class": {k: [r[1] for r in short if klass(r[0], r[1], r[2]) == k][:20]
                                  for k in classes},
    })
out["meta"] = {k: (json.loads(v) if v[:1] in "[{" else v) for k, v in c.execute("SELECT key, value FROM meta")}
with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)

# -- the translation sheet (0.6)
first = [r for r in rows if r[4] == 1][:100]
lines = ["# %s: the first %d words of level 1" % (pair, len(first)), "",
         "Main translation marked * where the dictionary names it.", "",
         "| # | word | gloss | main translation | first sentence | its translation |",
         "|---|---|---|---|---|---|"]
named = 0
for i, r in enumerate(first, 1):
    t = tr.get(r[0], [])
    main = ""
    if t:
        main = (t[0][0] or "") + ("*" if t[0][2] >= 0 else "")
        named += t[0][2] >= 0
    s = c.execute("SELECT src, dst FROM sent WHERE key = ? ORDER BY id LIMIT 1", (r[0],)).fetchone()
    cell = lambda x: (x or "").replace("|", "/").replace("\n", " ")
    lines.append("| %d | %s | %s | %s | %s | %s |" % (i, cell(r[1]), cell((r[6] or "")[:50]), cell(main),
                                                      cell(s[0] if s else ""), cell(s[1] if s else "")))
lines += ["", "Main translation from the dictionary: %d of %d." % (named, len(first))]
with open(os.path.join(OUT, name + ".sheet.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
c.close()
shutil.copy(path, os.path.join(OUT, name + ".db"))
lv = {x["level"]: x for x in out["levels"]}
print("%s %.0fs %dMB %s" % (name, secs, peak, " ".join(
    "%s:%d/%d" % (k, round(v["usable_3plus"] * v["words"]), v["words"]) for k, v in lv.items()
    if isinstance(k, int))))
