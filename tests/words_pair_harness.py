#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolbox tests/words_pair_topics.mjs drives: tests/words_harness.py's tree (the REAL hub over a
temporary tree, every store of config/ pointed at it), with what a0.8.1's workstreams 8 and 9 are driven on:

  * AN ENGLISH BOOK GLOSSED IN ENGLISH (a monolingual reader, as the owner has one): the books say English
    is "glossed in English", which is how the door once sent English to /words/en-en/;
  * WHAT AN OLDER INSTALL OR A SYNC LEFT: a words/en-en/ folder with its pair.json and a schedule file, and
    a words/xx-en/ folder of a language this Parseh no longer has;
  * A SPANISH-ENGLISH PACK WHOSE LARGEST TOPIC IS A RELIGION ("Islam", 60 words, Wiktionary's label), with
    a war, a narrow field (heraldry), everyday topics of each source (ARASAAC's "food" and "family",
    WordNet's "animal" and "verb.motion"), a topic of rare words ("astronomy") and a book's own topic shown
    by its title ("Cien años de soledad"): the order is held on it, and the menu's search.

    python3 tests/words_pair_harness.py build <tmp>
    python3 tests/words_pair_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, arasaac/ or config/.
"""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                           # noqa: E402  (puts lib/ on the path)

# topic -> (source, how many words, the rank its words start at): "Islam" the largest, its words common too
SPANISH_TOPICS = (
    ("Islam", "wiktionary", 60, 100),
    ("war", "wiktionary", 30, 300),
    ("heraldry", "wiktionary", 25, 50),
    ("astronomy", "arasaac", 22, 5000),
    ("food", "arasaac", 24, 900),
    ("family", "arasaac", 21, 1200),
    ("animal", "wordnet", 23, 2000),
    ("verb.motion", "wordnet", 22, 700),
    ("book:cien", "book:cien", 26, 400),
)


def spanish(path):
    """The Spanish-English pack (SPANISH_TOPICS), its connection open: words_fixture's builders do the same."""
    import words_fixture
    W, S = words_fixture.W, words_fixture.S
    words, tags = [], []
    for topic, source, n, rank in SPANISH_TOPICS:
        for i in range(n):
            key = "%s%d" % (topic.replace(".", "").replace(":", "").replace(" ", "").lower(), i)
            words.append(W(key, rank + i, [("w", "word", 1)], pos="noun", gloss="word",
                           sents=[S("Es %s." % key, "It is a word.", key, "w", "word")]))
            tags.append((key, topic, source))
    c = words_fixture.make(path, "es", "en", words)
    c.executemany("INSERT INTO topic VALUES (?,?,?)", tags)
    c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)", (json.dumps({"book:cien": "Cien años de soledad"}),))
    c.commit()
    return c


def build(tmp):
    words_harness.build(tmp)
    import wordpack
    spanish(wordpack.path_for("es", "en")).close()
    book = tmp / "root" / "books" / "english" / "env-book"
    book.mkdir(parents=True)
    (book / "book.json").write_text(json.dumps({"slug": "env-book", "language": "en", "gloss": "en",
                                                "title": "Environmental Engineering", "draft": True}))
    for name in ("en-en", "xx-en"):
        d = tmp / "words" / name / "schedule"
        d.mkdir(parents=True)
        (d.parent / "pair.json").write_text(json.dumps({"settings": {"new_per_day": 7}}))
        (d / "dog.json").write_text(json.dumps({"key": "dog", "head": "dog", "state": {}, "history": []}))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        tmp = Path(sys.argv[2])
        # the shelf of books is the tree's: books.all_books reads BOOKS_DIR as its default argument, bound when
        # the module was read, so the walker is pointed at the tree here (serve.py _glossed_in calls it bare)
        import books
        whole = books.all_books
        books.all_books = lambda root=str(tmp / "root" / "books"), language=None: whole(root, language)
        words_harness.serve_it(tmp, int(sys.argv[3]))
    else:
        sys.exit(__doc__)
