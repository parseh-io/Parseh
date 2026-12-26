#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_shelf.mjs drives (a0.8.3, item 8: which books and videos a pack uses): tests/words_harness.py's
tree -- the real hub -- with Italian glossed in English made by THE REAL BUILDER (lib/wordpack.py build), from
tests/words_shelf_fixture.py's corpus and dictionary and a shelf of a book and two videos, one badly glossed.  The
hub builds with the real builder too (words_harness's stand-in is put back), so Build again on the page is a build.

    python3 tests/words_shelf_harness.py build <tmp>
    python3 tests/words_shelf_harness.py serve <tmp> <port>
    python3 tests/words_shelf_harness.py video <tmp> <id> <title>     glosses one more video, later

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point, and the
shelf pointed at the tree's root before anything is built)."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)
import words_shelf_fixture as SF                             # noqa: E402


def shelf(tmp):
    import books
    import ytpages
    books.BOOKS_DIR = str(tmp / "root" / "books")
    ytpages.VIDEOS = str(tmp / "root" / "youtube" / "videos")
    return books.BOOKS_DIR, ytpages.VIDEOS


def build(tmp):
    import corpus
    import lookup
    import wordpack
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    from test_wordpack import make_corpus, make_dict
    words_harness.build(tmp)
    books_dir, videos_dir = shelf(tmp)
    os.makedirs(videos_dir, exist_ok=True)
    for p in (corpus.path_for("it", "en"), lookup.path_for("it"), wordpack.path_for("it", "en")):
        if os.path.isfile(p):
            os.remove(p)
    rows, entries = SF.corpus_and_dict()
    make_corpus(corpus.path_for("it", "en"), "it", rows)
    make_dict(lookup.path_for("it"), entries)
    SF.shelf(books_dir, videos_dir)
    wordpack.build("it", "en", say=lambda *_a: None)
    print("{}")


def serve(tmp, port):
    import cardkit_harness
    import wordpack
    real_build, real_serve = wordpack.build, cardkit_harness.serve_it

    def serve_it(*a, **k):
        wordpack.build = real_build              # words_harness put its stand-in there: a real build here
        return real_serve(*a, **k)
    cardkit_harness.serve_it = serve_it
    shelf(tmp)
    words_harness.serve_it(tmp, port)


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    elif what == "video":
        SF.video(shelf(tmp)[1], sys.argv[3], sys.argv[4], SF.GOOD_CHUNKS)
    else:
        serve(tmp, int(sys.argv[3]))
