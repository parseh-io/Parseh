#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_another.mjs and tests/app_words_another.mjs drive (a0.8.5, the seven points, point 7: Another
sentence): tests/words_harness.py's tree -- the real hub -- with two packs made by hand (tests/words_fixture.py's way):

  * SPANISH-ENGLISH: perro (dog), the only word of level 1, with four sentences: three Tatoeba pairs and one chunk of
    the video "Mi vídeo" (his own, drawn first most often); gato (cat) with one sentence; pan (bread), level 3, three
    sentences and a pictogram; fillers for the meaning choice's other options.  perro and gato are of the topic
    "animal" (a cram's).
  * ARABIC-ENGLISH, right to left: كلب (dog), level 1, three sentences; fillers.

    python3 tests/words_another_harness.py build <tmp>
    python3 tests/words_another_harness.py serve <tmp> <port>
    python3 tests/words_another_harness.py device <tree>     the same packs in an app's device tree (corpus/)

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point)."""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)
from words_fixture import S, W, make                         # noqa: E402

PICT = 2400

PERRO = [("Mi perro duerme en el sofá.", "My dog sleeps on the sofa.", "tatoeba:201-601"),
         ("El perro corre en el parque.", "The dog runs in the park.", "tatoeba:202-602"),
         ("Tengo un perro muy pequeño.", "I have a very small dog.", "tatoeba:203-603")]
FILL = [("casa", "house"), ("libro", "book"), ("mesa", "table"), ("silla", "chair"), ("flor", "flower"),
        ("coche", "car"), ("calle", "street"), ("agua", "water")]


def spanish(path):
    sents = [S(src, dst, "perro", "dog", "dog", ref=ref) for src, dst, ref in PERRO]
    sents.append(S("Mira, el perro está aquí ahora.", "Look, the dog is here now.", "perro", "dog", "dog", source=3,
                   ref="chunk:v1:1.0", origin={"source": "chunk", "kind": "video", "book": "Mi vídeo", "slug": "v1",
                                               "place": "1.0"}))
    words = [W("perro", 10, [("dog", "dog", 4)], pos="noun", gloss="dog", topics=["animal"], sents=sents, level=1),
             W("gato", 20, [("cat", "cat", 1)], pos="noun", gloss="cat", topics=["animal"], level=2, sents=[
                 S("El gato bebe leche.", "The cat drinks milk.", "gato", "cat", "cat", ref="tatoeba:210-610")]),
             W("pan", 30, [("bread", "bread", 3)], pos="noun", gloss="bread", pict=[(PICT, 1)], level=3, sents=[
                 S("Compro pan cada mañana.", "I buy bread every morning.", "pan", "bread", "bread", ref="tatoeba:220-620"),
                 S("El pan está caliente.", "The bread is hot.", "pan", "bread", "bread", ref="tatoeba:221-621"),
                 S("Quiero pan con queso.", "I want bread with cheese.", "pan", "bread", "bread", ref="tatoeba:222-622")])]
    for i, (w, en) in enumerate(FILL):
        words.append(W(w, 100 + i, [(en, en, 1)], pos="noun", gloss=en, level=2 + i % 2, sents=[
            S("Veo la %s hoy." % w, "I see the %s today." % en, w, en, en, ref="tatoeba:%d-%d" % (300 + i, 700 + i))]))
    c = make(path, "es", "en", words, bands=[{"level": lv, "words": 12, "usable": 12, "ready": True} for lv in (1, 2, 3)])
    c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)", (json.dumps({"video:v1": "Mi vídeo"}),))
    return c


def arabic(path):
    words = [W("كلب", 10, [("dog", "dog", 3)], pos="noun", gloss="dog", level=1, sents=[
        S("عندي كلب صغير.", "I have a small dog.", "كلب", "dog", "dog", ref="tatoeba:401-801"),
        S("الكلب ينام في البيت.", "The dog sleeps in the house.", "كلب", "dog", "dog", ref="tatoeba:402-802"),
        S("رأيت كلبا في الشارع.", "I saw a dog in the street.", "كلبا", "dog", "dog", ref="tatoeba:403-803")])]
    for i, (w, en) in enumerate((("بيت", "house"), ("كتاب", "book"), ("ماء", "water"), ("شارع", "street"),
                                 ("باب", "door"))):
        words.append(W(w, 100 + i, [(en, en, 1)], pos="noun", gloss=en, level=2, sents=[
            S("هذا %s جميل." % w, "This %s is nice." % en, w, en, en, ref="tatoeba:%d-%d" % (500 + i, 900 + i))]))
    return make(path, "ar", "en", words, bands=[{"level": lv, "words": 12, "usable": 12, "ready": True} for lv in (1, 2)])


def packs(corpus_dir):
    import wordpack
    for code, fn in (("es", spanish), ("ar", arabic)):
        p = os.path.join(corpus_dir, "%s-en.words.db" % code)
        if os.path.isfile(p):
            os.remove(p)
        c = fn(p)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(wordpack.PACK_RULES),))
        c.commit()
        c.close()


def build(tmp):
    import wordpack
    import words_f_harness
    words_harness.build(tmp)
    packs(os.path.dirname(wordpack.path_for("es", "en")))
    pics = tmp / "arasaac" / "pictograms"
    pics.mkdir(parents=True, exist_ok=True)
    (pics / ("%d.png" % PICT)).write_bytes(words_f_harness.square(2))
    print("{}")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "device":
        (tmp / "corpus").mkdir(parents=True, exist_ok=True)
        packs(str(tmp / "corpus"))
    elif what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        words_harness.serve_it(tmp, int(sys.argv[3]))
