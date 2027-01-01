#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which simplified characters are read as their traditional word first: `twin_first` of lib/lang/zh.lookup.json.

    python3 tools/langdata/twins.py <zh.db>            # print the string, and every character's figure
    python3 tools/langdata/twins.py <zh.db> --check    # non-zero if the language's file says otherwise

Wiktionary keeps its Chinese under the traditional characters.  A simplified character that is ALSO an old or rare
character of its own has a page that says only that (后 "queen", 远 "the meaning of this term is uncertain"), and its
common word is on the traditional page (後 "after", 遠 "far").  lib/lookup.py shows both; which comes first is decided
here, from the dictionary itself and by nobody's hand:

    weight(character) = (headwords of two characters or more that hold it, names aside, + 1)
                      x (example sentences in traditional characters that hold it, + 1)

Traditional examples only, since a simplified one cannot tell the two; an example of another lect's sense does not
count (係 is "to be" in Cantonese).  The traditional word comes first where the heaviest of the character's
traditional spellings weighs at least TIMES its own reading: 裡 4 times 里, 後 220 times 后; but 傢, 齣, 翫 and 韆 far
under 家, 出, 玩 and 千, which keep their own first.  A spelling weighing under LEAST (腼's 靦: two words, no example) is
no evidence, and the character keeps its own page first.

WORDS (`twin_first_words`), the 88 with a page in each script that say different things (面包 "face", 麵包 "bread"): the
same weight, the headwords that hold the word and the traditional examples that do, and the same two limits.  The
characters do not decide for a word: by 干, 天干 "heavenly stem" would read 天乾 "drought".  Standard library and the toolbox only."""
import collections
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))
TIMES = 2
LEAST = 4


def weights(path):
    """({simplified character with a page of its own: [(traditional, weight over its own, weight), ...], heaviest first}, the same of the words of two characters or more)"""
    import lookup
    import words
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    lect, pos, tags = lookup._lects("zh"), collections.defaultdict(set), {}
    for i, h, p, t in c.execute("SELECT id, headword, pos, sense_tags FROM entry"):
        pos[h].add(p)
        tags[i] = (t or "").split("\n")
    texts = []
    for i, sense, text in c.execute("SELECT entry_id, sense, text FROM example"):
        of = tags.get(i) or []
        if words.zh_twin(text) != text and not (sense < len(of) and lookup._other_lect(of[sense], lect)):
            texts.append(text)
    c.close()
    heads, used = collections.Counter(), collections.Counter()
    whole = [h for h, ps in pos.items() if len(h) > 1 and ps != {"name"}]
    for h in whole:
        heads.update(set(h))
    for text in texts:
        used.update(set(text))
    pairs = {}
    for h in pos:
        t = words.zh_twin(h)
        if t != h and t in pos:
            pairs.setdefault(t, []).append(h)
    for w in {w for s, v in pairs.items() if len(s) > 1 for w in [s] + v}:
        heads[w], used[w] = sum(w in h for h in whole if h != w), sum(w in x for x in texts)

    def weight(ch):
        return (heads[ch] + 1) * (used[ch] + 1)
    out = {s: sorted(((h, weight(h) / weight(s), weight(h)) for h in v), key=lambda x: -x[1])
           for s, v in sorted(pairs.items())}
    return {s: v for s, v in out.items() if len(s) == 1}, {s: v for s, v in out.items() if len(s) > 1}


def first(table):
    return [s for s, v in table.items() if v[0][1] >= TIMES and v[0][2] >= LEAST]


def main(argv):
    import lookup
    table, whole = weights(argv[0])
    chars = "".join(first(table))
    got = {"twin_first": chars, "twin_first_words": first(whole)}
    if "--check" in argv:
        bad = 0
        for k, v in got.items():
            was = lookup.rules("zh").get(k) or ""
            if set(v) != set(was):
                bad = 1
                print("%s, to add: %s\nto take out: %s" % (k, " ".join(sorted(set(v) - set(was))),
                                                          " ".join(sorted(set(was) - set(v)))))
        if not bad:
            print("the language's file says the same (%d characters, %d words)" % tuple(map(len, got.values())))
        return bad
    for s, v in sorted(list(table.items()) + list(whole.items()), key=lambda kv: kv[1][0][1]):
        print("%s %s" % (s, " ".join("%s %.2f" % x[:2] for x in v)))
    print("\n%s\n%d of %d" % (chars, len(chars), len(table)))
    print("\n%s\n%d of %d" % (json.dumps(got["twin_first_words"], ensure_ascii=False), len(got["twin_first_words"]), len(whole)))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
