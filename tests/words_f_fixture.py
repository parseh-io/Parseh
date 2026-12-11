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
import wordpack                                                # noqa: E402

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
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(wordpack.PACK_RULES),))
    c.commit()
    return c


# ARABIC GLOSSED IN ENGLISH, right to left beside left to right: six words of "food", each with a pictogram and a
# sentence, and twenty more of food with none (a topic is offered from twenty words)
ARABIC = [("خبز", "bread"), ("ماء", "water"), ("تفاح", "apple"), ("حليب", "milk"), ("أرز", "rice"), ("شاي", "tea")]


def arabic(path):
    words = []
    for i, (w, mean) in enumerate(ARABIC, 1):
        words.append(W(w, i * 10, [(mean, mean, 1)], pos="noun", gloss=mean, topics=["food"],
                       sents=[S("أنا أحب %s كثيرا." % w, "I like %s a lot." % mean, w, mean, mean,
                                ref="tatoeba:%d-%d" % (900 + i, 950 + i))],
                       pict=[(PICTS[i - 1], 1)], level=1))
    # twenty more words of food without a picture, so the topic is offered on the pair's page
    for i in range(1, 21):
        w = "كلمة" + "ابتثجحخدذرزسشصضطظعغف"[i - 1]
        words.append(W(w, 100 + i, [("thing %d" % i, "thing %d" % i, 1)], pos="noun", gloss="thing %d" % i,
                       topics=["food"], sents=[S("هذه %s جديدة." % w, "This is a new thing %d." % i, w,
                                                 "thing %d" % i, "thing %d" % i, ref="tatoeba:%d-%d" % (1000 + i, 1100 + i))],
                       level=1))
    c = make(path, "ar", "en", words, bands=[{"level": 1, "words": 26, "usable": 26, "ready": True}])
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(wordpack.PACK_RULES),))
    c.commit()
    return c
