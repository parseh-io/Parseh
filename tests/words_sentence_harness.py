#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_sentence.mjs drives (a0.8.1, lane D: the exercise's sentence, its words, its translation,
the types of exercise and recall): tests/words_harness.py's tree -- the real hub over an Italian-English and a
Persian-English practice pack -- and beside it what these workstreams need that it has not:

  * ENGLISH GLOSSED IN PERSIAN (a right-to-left gloss language) and ENGLISH GLOSSED IN ITALIAN (the owner's recall
    pair: sentences a person translated, one word with only a sentence nobody translated, one with none);
  * JAPANESE-ENGLISH with its pack (an unspaced script: a tap on a word joined to its neighbours);
  * an ITALIAN DICTIONARY that knows the short common words the pack leaves out (il, sul) and an inflected form
    (dorme, under dormire), a PERSIAN one (the harness's, with در "in"), a JAPANESE one (庭 "garden").

    python3 tests/words_sentence_harness.py build <tmp>
    python3 tests/words_sentence_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, arasaac/ or config/ (words_harness.point)."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)
from words_fixture import S, SOLO, W                         # noqa: E402


def english_persian(path):
    """English glossed in Persian: the gloss right to left."""
    import words_fixture
    return words_fixture.make(path, "en", "fa", [
        W("dog", 50, [("سگ", "سگ", 3)], gloss="سگ", sents=[
            S("The dog sleeps on the red sofa.", "سگ روی مبل قرمز می‌خوابد.", "dog", "سگ", "سگ",
              others=["the", "sleep", "on", "red", "sofa"])]),
        W("cat", 60, [("گربه", "گربه", 3)], gloss="گربه"),
        W("bread", 70, [("نان", "نان", 3)], gloss="نان"),
        W("house", 80, [("خانه", "خانه", 3)], gloss="خانه"),
    ])


def english_italian(path):
    """The owner's recall pair, English glossed in Italian: `run` has two sentences a person translated (one with
    the word inflected, runs), `table` one, `window` only a sentence nobody translated, `chair` no sentence."""
    import words_fixture
    return words_fixture.make(path, "en", "it", [
        W("run", 40, [("correre", "correre", 3)], pos="verb", gloss="correre", forms=("run", "runs", "ran"), sents=[
            S("She runs to school every morning.", "Lei corre a scuola ogni mattina.", "runs", "correre", "corre"),
            S("I run in the park on Sundays.", "Corro nel parco la domenica.", "run", "correre", "Corro")]),
        W("table", 45, [("tavolo", "tavolo", 3)], pos="noun", gloss="tavolo", forms=("table", "tables"), sents=[
            S("The book is on the table.", "Il libro è sul tavolo.", "table", "tavolo", "tavolo")]),
        W("window", 50, [("finestra", "finestra", 3)], pos="noun", gloss="finestra", sents=[
            SOLO("Open the window, please.", "window", 8801, "kim", lang="en")]),
        W("chair", 55, [("sedia", "sedia", 3)], pos="noun", gloss="sedia"),
        W("water", 60, [("acqua", "acqua", 3)], pos="noun", gloss="acqua", sents=[
            S("I drink water every day.", "Bevo acqua ogni giorno.", "water", "acqua", "acqua")]),
    ], bands=[{"level": 1, "words": 5, "usable": 3}])


ITALIAN_WORDS = [(2, "il", "article", "the", ("il",)), (3, "su", "preposition", "on\nupon", ("sul", "su")),
                 (4, "dormire", "verb", "to sleep", ("dormire", "dorme", "dormo")),
                 (5, "rosso", "adj", "red", ("rosso", "rossa")), (6, "divano", "noun", "sofa\ncouch", ("divano",)),
                 (7, "la", "article", "the", ("la",)), (8, "di", "preposition", "of", ("di",))]


def italian_words(path):
    """The Italian dictionary's short words the pack leaves out, and a verb found by its form (into the dictionary
    at `path`, made when it is not there)."""
    import lookup
    import sqlite3
    if not os.path.isfile(path):
        lookup.create(path).close()
        d = sqlite3.connect(path)
        d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (1, 'cane', 'noun', 'dog')")
        d.execute("INSERT INTO form (form, entry_id) VALUES ('cane', 1)")
        d.execute("INSERT INTO meta VALUES ('built', '2026-12-01')")
        d.commit()
        d.close()
    d = sqlite3.connect(path)
    for eid, head, pos, sense, forms in ITALIAN_WORDS:
        d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
        for f in forms:
            d.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (f, eid))
    d.commit()
    d.close()


def device(tree):
    """What a device holds for tests/app_words_sentence.mjs: the Italian-English pack (as its computer's sync brings
    it) and the Italian dictionary (as Settings -> Reading help fetches it on the device)."""
    import words_fixture
    tree = Path(tree)
    (tree / "corpus").mkdir(parents=True, exist_ok=True)
    (tree / "dict").mkdir(parents=True, exist_ok=True)
    words_fixture.italian(str(tree / "corpus" / "it-en.words.db")).close()
    italian_words(str(tree / "dict" / "it.db"))
    every_word(str(tree / "corpus" / "it-en.words.db"), str(tree / "dict" / "it.db"))
    print("{}")


def every_word(pack, path):
    """Every word of the pack's sentences into the dictionary at `path`, as an entry of its own where no form has it:
    the test taps a word of whichever cloze the day's schedule brings, and a sentence of none of the dictionary's
    words ("Ci sediamo sulla banca del parco.") had nothing to find (red on 2026-12-11, green the day before)."""
    import re
    import sqlite3
    p = sqlite3.connect(pack)
    words = {w.lower() for (src,) in p.execute("SELECT src FROM sent") for w in re.findall(r"\w+", src)}
    p.close()
    d = sqlite3.connect(path)
    have = {f for (f,) in d.execute("SELECT form FROM form")}
    eid = d.execute("SELECT MAX(id) FROM entry").fetchone()[0]
    for w in sorted(words - have):
        eid += 1
        d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, 'word', 'a word of the test')", (eid, w))
        d.execute("INSERT INTO form (form, entry_id) VALUES (?, ?)", (w, eid))
    d.commit()
    d.close()


def build(tmp):
    import lookup
    import wordpack
    import words_fixture
    tmp = Path(tmp)
    words_harness.build(tmp)
    english_persian(wordpack.path_for("en", "fa")).close()
    english_italian(wordpack.path_for("en", "it")).close()
    words_fixture.japanese(wordpack.path_for("ja", "en")).close()
    italian_words(lookup.path_for("it"))
    # a Japanese dictionary of four words
    d = lookup.create(lookup.path_for("ja"))
    for eid, (head, pos, sense) in enumerate((("庭", "noun", "garden"), ("犬", "noun", "dog"),
                                               ("寝る", "verb", "to sleep"), ("は", "particle", "topic marker")), 1):
        d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
        d.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
    d.execute("INSERT INTO meta VALUES ('built', '2026-12-01')")
    d.commit()
    d.close()


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "device":
        device(tmp)
    elif what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        words_harness.serve_it(tmp, int(sys.argv[3]))
