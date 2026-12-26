#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The device tests/app_words_ezafe.mjs drives (a0.8.4, the Persian ezafe): a device's tree with a Persian-English
practice pack and a Persian dictionary, and no analyzer.

ON ITS OWN (the default, every suite run): the pack is made by THE REAL BUILDER (lib/wordpack.py) from a fixture
written here -- a few sentences of common words and the one wanted, «کتاب من با حرفِ بزرگ شروع می‌شود.», whose
ezafe on حرف is written with a kasra -- over a fixture dictionary with each word's sound.  The pack is then given
the table `ezafe` as an assembly with the analyzer would: کتاب taking it (ketāb-e man).  a0.8.4 ships the line
without the parse's ezafe (wordgen.RULE_TRANSLIT_EZAFE_SAID off), so the line says harf-e bozorg and ketāb man.

BY HAND, on a real pack (not a suite): PARSEH_EZAFE_FROM=<a Parseh tree> copies its corpus/fa-en.words.db and
dict/fa.db (read-only; never the owner's own install while it runs), with PARSEH_EZAFE_WORD, PARSEH_EZAFE_SENT and
the drive's PARSEH_EZAFE_BEFORE / _AFTER naming the card; PARSEH_EZAFE_MOVE files a sentence the pack keeps under a
word with no card with it (cell 1521's) under WORD.  The drive of 2026-12-13 used حرف and «این کلمه با حرفِ بزرگ
شروع می‌کند.» from a copy of the owner's pack (TODOs/IMPLEMENTED-words-persian-ezafe.md).

In both, WORD is made the commonest (its rank 1, the others one further) and keeps only SENT, so the study page
opens on its cloze.

    python3 tests/words_ezafe_device.py device <tree>
"""
import os
import shutil
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORD = os.environ.get("PARSEH_EZAFE_WORD") or "حرف"
SENT = os.environ.get("PARSEH_EZAFE_SENT") or "کتاب من با حرفِ بزرگ شروع می‌شود."
PARSED = "کتاب"                      # the fixture's word the table gives the ezafe (the parse's, not written)

# the fixture: (headword, sound, pos, gloss); every sentence below is made of them
WORDS = [("کتاب", "ketāb", "noun", "book"), ("من", "man", "pron", "I, my"), ("با", "bā", "prep", "with"),
         ("حرف", "harf", "noun", "letter (of the alphabet)"), ("بزرگ", "bozorg", "adj", "big, capital"),
         ("شروع", "šoru'", "noun", "beginning"), ("می‌شود", "mi-šavad", "verb", "becomes"),
         ("او", "u", "pron", "he, she"), ("این", "in", "det", "this"), ("خوب", "xub", "adj", "good"),
         ("خانه", "xāne", "noun", "house"), ("است", "ast", "verb", "is"), ("ما", "mā", "pron", "we"),
         ("امروز", "emruz", "adv", "today"), ("دیروز", "diruz", "adv", "yesterday"), ("هم", "ham", "adv", "also")]
ROWS = [(SENT, "My book begins with a capital letter."),
        ("این حرف بزرگ است.", "This letter is big."),
        ("او با این حرف شروع می‌شود.", "He begins with this letter."),
        ("ما امروز با او هم خوب است.", "We are also good with him today."),
        ("این خانه بزرگ است.", "This house is big."),
        ("کتاب او خوب است.", "His book is good."),
        ("من امروز با او هم خانه است.", "Today I am also at home with him."),
        ("دیروز این کتاب خوب است.", "Yesterday this book is good."),
        ("ما دیروز با این کتاب شروع می‌شود.", "Yesterday we begin with this book."),
        ("او امروز هم با من است.", "Today he is also with me."),
        ("این خانه من است.", "This is my house."),
        ("ما امروز خوب است.", "We are good today."),
        ("دیروز او با ما هم است.", "Yesterday he is also with us."),
        ("کتاب من بزرگ است.", "My book is big."),
        ("خانه او خوب است.", "His house is good.")]


def fixture(tree):
    """The pack and the dictionary of the fixture, made in a scratch tree by the real builder, written into `tree`."""
    import tempfile
    from unittest import mock
    sys.path.insert(0, str(HERE))
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    import test_wordpack as TW                                     # noqa: E402  (puts lib/ on the path)
    import corpus
    import lookup
    import wordgen
    import wordpack
    with tempfile.TemporaryDirectory(prefix="parseh-ezafe-device-", dir=os.environ.get("TMPDIR")) as t:
        dirs = {k: os.path.join(t, k) for k in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words")}
        for d in dirs.values():
            os.makedirs(d)
        with mock.patch.object(corpus, "CORPUS_DIR", dirs["corpus"]), \
                mock.patch.object(wordpack, "CORPUS_DIR", dirs["corpus"]), \
                mock.patch.object(lookup, "DICT_DIR", dirs["dict"]), \
                mock.patch.object(TW.getarasaac, "ARASAAC_DIR", dirs["arasaac"]), \
                mock.patch.object(TW.getsyn, "MT_DIR", dirs["mt"]), \
                mock.patch.object(TW.books, "BOOKS_DIR", dirs["books"]), \
                mock.patch.object(TW.ytpages, "VIDEOS", dirs["videos"]), \
                mock.patch.object(TW.wordstore, "WORDS_DIR", dirs["words"]), \
                mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False):
            TW.make_corpus(corpus.path_for("fa", "en"), "fa", ROWS)
            TW.make_dict(lookup.path_for("fa"), [(i, h, pos, g, []) for i, (h, _s, pos, g) in enumerate(WORDS, 1)])
            d = sqlite3.connect(lookup.path_for("fa"))
            d.executemany("UPDATE entry SET translit = ? WHERE headword = ?", [(s, h) for h, s, _p, _g in WORDS])
            d.commit()
            d.close()
            wordpack.build("fa", "en", say=lambda *_a: None)
            pack, fadict = wordpack.path_for("fa", "en"), lookup.path_for("fa")
            c = sqlite3.connect(pack)
            # the table an assembly with the analyzer makes (wordezafe.parsed_ezafe): کتاب takes it
            c.execute("CREATE TABLE IF NOT EXISTS ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL)")
            c.execute("INSERT INTO ezafe VALUES (?, ?)", (wordgen.sentence_hash(SENT), SENT.index(PARSED) + len(PARSED)))
            c.commit()
            c.close()
            shutil.copyfile(pack, tree / "corpus" / "fa-en.words.db")
            shutil.copyfile(fadict, tree / "dict" / "fa.db")


def device(tree):
    tree = Path(tree)
    (tree / "corpus").mkdir(parents=True, exist_ok=True)
    (tree / "dict").mkdir(parents=True, exist_ok=True)
    pack = tree / "corpus" / "fa-en.words.db"
    if os.environ.get("PARSEH_EZAFE_FROM"):
        src = Path(os.environ["PARSEH_EZAFE_FROM"])
        shutil.copyfile(src / "corpus" / "fa-en.words.db", pack)
        shutil.copyfile(src / "dict" / "fa.db", tree / "dict" / "fa.db")
    else:
        fixture(tree)
    c = sqlite3.connect(pack)
    if os.environ.get("PARSEH_EZAFE_MOVE"):
        # the sentence filed under WORD (its first place in it, one of WORD's own meanings): a sentence the pack keeps
        # under a word that has no card with it (cell 1521's, under نوروزی, a meaning with no translation) is drawn
        # as WORD's cloze; its line is the sentence's and the pack's `ezafe`'s, which this leaves as they are
        row = c.execute("SELECT id FROM sent WHERE src = ? LIMIT 1", (SENT,)).fetchone()
        mean = c.execute("SELECT trans FROM sent WHERE key = ? AND trans != '' LIMIT 1", (WORD,)).fetchone()
        if not row or not mean:
            raise SystemExit("the pack has not the sentence %r, or %r has no meaning with a sentence" % (SENT, WORD))
        c.execute("DELETE FROM sent WHERE key = ? AND id != ?", (WORD, row[0]))
        c.execute("UPDATE sent SET key = ?, trans = ?, hit = '', form = ?, at = ?, len = ? WHERE id = ?",
                  (WORD, mean[0], WORD, SENT.index(WORD), len(WORD), row[0]))
    if not c.execute("SELECT 1 FROM sent WHERE key = ? AND src = ?", (WORD, SENT)).fetchone():
        raise SystemExit("the pack has not the sentence %r under %r" % (SENT, WORD))
    c.execute("DELETE FROM sent WHERE key = ? AND src != ?", (WORD, SENT))
    c.execute("UPDATE word SET rank = rank + 1")
    # the new word is drawn among the lowest level's (a0.8.5, wordstore.draw_new): WORD alone at level 1 is the one
    c.execute("UPDATE word SET level = MAX(level, 2)")
    c.execute("UPDATE word SET rank = 1, level = 1, nsent = 1 WHERE key = ?", (WORD,))
    c.commit()
    c.close()
    print("{}")


if __name__ == "__main__":
    if sys.argv[1] == "device":
        device(sys.argv[2])
