# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PAGE'S ANSWER, on a fresh unanswered sample (docs/lookup-by-language.md, step 5: the page is what is measured).

    python3 tools/lookup/page.py <code> <seed> <out.jsonl> [--words <words.json>]

Draws 60 forms the lookup alone (owndict.entries under the new lookup, a word typed alone) leaves unanswered, at
random by <seed> from the language's frequency list (corpus/<code>.freq.txt, or PARSEH_FREQ_DIR; ranks 1-30000,
past the 2,000 forms of tools/lookup/draw.py, letters only), and writes for each what the Dictionary door's PAGE
shows: dictdoor.search, its first five entries in the order shown (headword, part of speech, first sense, the way
it names).  With --words, the same forms again (the page after a change: the "after" of a read)."""
import json
import os
import random
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common                           # noqa: E402

lookup, od = common.setup()
import resolve                          # noqa: E402
import dictdoor                         # noqa: E402


def page(code, w):
    with resolve.reader(code, True):
        r = dictdoor.search(code, w)
    return [{"headword": e["headword"], "pos": e.get("pos") or "", "first": (e.get("first") or "")[:160],
             "via": e.get("via") or "", "how": e.get("how") or "", "source": e.get("source") or ""}
            for e in r["entries"][:5]]


def draw(code, seed, n=60):
    done = {r["w"] for r in json.load(open(common.work("forms", "%s.json" % code)))["rows"]}
    import corpus
    fl = os.path.join(os.environ.get("PARSEH_FREQ_DIR") or corpus.CORPUS_DIR, "%s.freq.txt" % code)
    cand = []
    with open(fl, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= 30000:
                break
            w = unicodedata.normalize("NFC", line.split()[0]) if line.split() else ""
            if w and w not in done and all(unicodedata.category(ch)[0] in "LM" or ch in "\u200c'\u2019-" for ch in w):
                cand.append(w)
    random.Random("page-%s-%s" % (code, seed)).shuffle(cand)
    out = []
    for w in cand:
        with resolve.reader(code, True):
            if od.entries(code, w, quoted=True):
                continue
        out.append(w)
        if len(out) == n:
            break
    return out


def main(argv):
    code, seed, out = argv[1], argv[2], argv[3]
    words = json.load(open(argv[argv.index("--words") + 1])) if "--words" in argv else draw(code, seed)
    with open(out, "w", encoding="utf-8") as f:
        for w in words:
            f.write(json.dumps({"w": w, "page": page(code, w)}, ensure_ascii=False) + "\n")
    print(code, len(words), "answered by the page", sum(1 for w in words if page(code, w)))


if __name__ == "__main__":
    main(sys.argv)
