# SPDX-License-Identifier: GPL-3.0-or-later
"""Practice packs made by hand for a0.8.1 lane F (workstreams 10 and 11): tests/words_fixture.py's way (the schema the
builder fills, INSERTed), so the filter, the levels inside a topic, a video's own sentences and the match are pinned
on a pack whose levels and topics are known.

    spanish(path)   Spanish glossed in English: 36 words, levels 1 to 3 (12 each); the topic "food" (8 + 8 + 6 words);
                    the topic "video:v1", "Mi vídeo" (4 + 12 + 8 words), whose words 1-4, 13-18, 25-28 have a chunk of
                    it among their sentences (14) and the others none (10); every word a Tatoeba pair; pictograms for
                    the food words of level 1 (ids 2317, 2400, 2500, ...), the rest none
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from words_fixture import S, W, make                       # noqa: E402

SYL = ["ma", "pe", "lo", "si", "ru", "ta", "no", "ve"]
PICTS = [2317, 2400, 2500, 2501, 2502, 2503, 2504, 2505]


def word_of(i):
    """The i-th word (1..36): two syllables and a third, no two alike ("mape", "malo", ...)."""
    return SYL[(i - 1) // 8 % 8] + SYL[(i - 1) % 8] + ("" if i <= 8 else SYL[(i - 1) // 8])


def spanish_words():
    out = []
    for i in range(1, 37):
        w = word_of(i)
        level = 1 + (i - 1) // 12
        topics = []
        if i in list(range(1, 9)) + list(range(13, 21)) + list(range(25, 31)):
            topics.append("food")
        video = i in list(range(1, 5)) + list(range(13, 25)) + list(range(25, 33))
        if video:
            topics.append("video:v1")
        mean = "meaning %d" % i
        sents = [S("Yo veo %s en la casa hoy." % w, "I see %s in the house today." % mean, w, mean, mean,
                   ref="tatoeba:%d-%d" % (100 + i, 500 + i))]
        if video and (i <= 4 or 13 <= i <= 18 or 25 <= i <= 28):
            sents.append(S("Mira, el %s está aquí ahora." % w, "Look, the %s is here now." % mean, w, mean, mean,
                           source=3, ref="chunk:v1:%d.0" % i,
                           origin={"source": "chunk", "kind": "video", "book": "Mi vídeo", "slug": "v1",
                                   "place": "%d.0" % i}))
        pict = [(PICTS[i - 1], 1)] if i <= 8 else []
        out.append(W(w, i * 10, [(mean, mean, len(sents))], pos="noun", gloss=mean, topics=topics, sents=sents,
                     pict=pict, level=level))
    return out


def spanish(path):
    c = make(path, "es", "en", spanish_words(),
             bands=[{"level": lv, "words": 12, "usable": 12, "ready": True} for lv in (1, 2, 3)])
    c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)", (json.dumps({"video:v1": "Mi vídeo"}),))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', '1')")
    c.commit()
    return c
