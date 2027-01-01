# SPDX-License-Identifier: GPL-3.0-or-later
"""Which sentences a writer is shown for a head: the ones that hold its COMMONEST missing meanings, one each, and not the
first ones met (count.py, expressions.py).  Catalan's first band had three chance sentences a head: part, whose gaps are
"most" and "member", was written as a part que, "apart from the fact that", 3 gaps of 276.  (The idea is lane db-ja's.)

A head's sentences are kept by the English its gap went to: {"most": [{id, text, trans}, ...]}, the KEEP best of each."""
import collections

KEEP = 4            # sentences kept of each English, so that one taken away later leaves others
SHORT = 30          # letters under which a sentence shows too little of the word's use to come first


def _rank(x):
    return (len(x["text"]) < SHORT, len(x["text"]), x["id"])


def add(kept, english, ref, text, trans):
    xs = kept.setdefault(english, [])
    if all(x["text"] != text for x in xs):
        xs.append({"id": ref, "text": text, "trans": trans})
        xs.sort(key=_rank)
        del xs[KEEP:]


def merge(kept, other):
    for en, xs in other.items():
        for x in xs:
            add(kept, en, x["id"], x["text"], x["trans"])


def drop(kept, ref):
    """a sentence whose gap is another head's after all (an expression's)"""
    for en in list(kept):
        kept[en] = [x for x in kept[en] if x["id"] != ref]
        if not kept[en]:
            del kept[en]


def meanings(counts, base):
    """[the English of one meaning]: the gap's English grouped by headword (features, featured: feature), commonest
    group first, in each its commonest writing first"""
    groups = collections.defaultdict(collections.Counter)
    for en, n in counts.items():
        groups[" ".join(base(w) for w in en.split())][en] += n
    return [[e for e, _n in sorted(g.items(), key=lambda x: (-x[1], x[0]))]
            for _k, g in sorted(groups.items(), key=lambda x: (-sum(x[1].values()), x[0]))]


def pick(kept, counts, base, n=3):
    """n sentences: the best one of each of the n commonest meanings; fewer meanings, more sentences of the first"""
    out, seen = [], set()
    ms = meanings(counts, base)
    for turn in range(n):
        for g in ms[:n]:
            for x in [x for e in g for x in kept.get(e, ())]:
                if len(out) < n and x["text"] not in seen:
                    seen.add(x["text"])
                    out.append(x)
                    break
    for g in ms[n:]:                                    # the first ones had no sentence left
        for x in [x for e in g for x in kept.get(e, ())]:
            if len(out) < n and x["text"] not in seen:
                seen.add(x["text"])
                out.append(x)
    return out
