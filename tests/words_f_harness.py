#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree the a0.8.1 lane F suites drive (tests/words_compound.mjs): tests/words_harness.py's tree -- the real hub
-- with practice packs made by THE REAL BUILDER (lib/wordpack.py build) from fixture corpora and dictionaries:

  * PERSIAN-ENGLISH from tests/test_wordpack_meaning.py's دوست داشتن fixture: دوستت دارم ("I love you"), دوست ندارم,
    دوست "friend" -- the compound a pack of lane C's rules knows, with a `span` row for each of its words;
  * GERMAN-ENGLISH with the separable verb anrufen ("Ich rufe dich morgen früh wieder an": two pieces apart);
  * SPANISH-ENGLISH made by hand (tests/words_f_fixture.py): levels 1-3, the topic "food", a video's topic "Mi vídeo"
    whose words have its chunks or not, pictograms for eight words (each a PNG in the tree's arasaac/).

    python3 tests/words_f_harness.py build <tmp>
    python3 tests/words_f_harness.py serve <tmp> <port>
    python3 tests/words_f_harness.py sents <tmp> <code> <gloss> <key>    a word's sentences, as JSON

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point, and the
shelf pointed at the tree's root before anything is built)."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)


def shelf(tmp):
    """The builder reads the shelf for a book's or a video's topic: the tree's, never the checkout's."""
    import books
    import ytpages
    books.BOOKS_DIR = str(tmp / "root" / "books")
    ytpages.VIDEOS = str(tmp / "root" / "youtube" / "videos")


def build(tmp):
    import corpus
    import lookup
    import wordpack
    from test_wordpack import make_corpus, make_dict
    from test_wordpack_meaning import DUST, DUST_DICT, FA
    from test_wordgen_compound import ANRUFEN, ANRUFEN_DICT
    words_harness.build(tmp)
    shelf(tmp)
    # the Persian dictionary of the fixture in place of the harness's ten words (their sounds kept: the target
    # sentence's transliteration line is made from them)
    for p in (lookup.path_for("fa"), wordpack.path_for("fa", "en")):
        if os.path.isfile(p):
            os.remove(p)
    make_dict(lookup.path_for("fa"), DUST_DICT)
    import sqlite3
    d = sqlite3.connect(lookup.path_for("fa"))
    d.execute("UPDATE entry SET sense_tags = ? WHERE headword = ?", ("\nIran,auxiliary", "داشتن"))
    d.commit()
    d.close()
    make_corpus(corpus.path_for("fa", "en"), "fa", DUST + FA)
    make_dict(lookup.path_for("de"), ANRUFEN_DICT)
    make_corpus(corpus.path_for("de", "en"), "de", ANRUFEN)
    for code in ("fa", "de"):
        wordpack.build(code, "en", say=lambda *_a: None)
    import words_f_fixture
    words_f_fixture.spanish(wordpack.path_for("es", "en")).close()
    pics = tmp / "arasaac" / "pictograms"
    pics.mkdir(parents=True, exist_ok=True)
    for pid in words_f_fixture.PICTS:
        if not (pics / ("%d.png" % pid)).exists():
            (pics / ("%d.png" % pid)).write_bytes(words_harness.PNG)
    print("{}")


def sents(code, gloss, key):
    import json
    import sqlite3
    import wordpack
    c = sqlite3.connect(wordpack.path_for(code, gloss))
    print(json.dumps([{"ref": r[0], "src": r[1], "trans": r[2]} for r in c.execute(
        "SELECT ref, src, trans FROM sent WHERE key = ? ORDER BY id", (key,))], ensure_ascii=False))


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "sents":
        words_harness.point(tmp)
        sents(*sys.argv[3:6])
    elif what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        shelf(tmp)
        words_harness.serve_it(tmp, int(sys.argv[3]))
