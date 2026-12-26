#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_written.mjs drives (a0.8.7, lane written-words): tests/words_harness.py's tree, its
Persian-English pack replaced by one THE REAL BUILDER makes with both written rules on (wordpack.RULE_WRITTEN_SENSES,
RULE_WRITTEN_UNITS), from sentences written for the tests (tests/test_written_words.py) and a written file of three
entries in the tree's own written/:

  * کار: in the dictionary as "work; labour"; its sentences say "job", which only the written entry names;
  * قطعا "certainly" and با استفاده از "using": in no dictionary; the written entries bring them as units.

    python3 tests/words_written_harness.py build <tmp>
    python3 tests/words_written_harness.py serve <tmp> <port>     (writtensource reads the tree's written/)
    python3 tests/words_written_harness.py pack <file>            (the same pack alone, for a device's tree)
    python3 tests/words_written_harness.py rules <pack file> <n>  (the pack's rules number, as an older Parseh built it)

Never touches the checkout's words/, corpus/, dict/, config/ or data/written/ (words_harness.point)."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ on the path)


def written_dir(tmp):
    import writtensource
    d = Path(tmp) / "written"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(str(REPO / "data" / "written" / "source.json"), str(d / "source.json"))
    writtensource.SHIPPED = str(d)
    return d


def make(tmp):
    """The pack, built in `tmp` (pointed at already): -> its path."""
    import corpus
    import lookup
    import wordpack
    from test_wordpack import FA, make_corpus, make_dict
    import test_written_words as T
    d = written_dir(tmp)
    with open(d / "fa-en.written.tsv", "w", encoding="utf-8") as fh:
        fh.write("\t".join(T.HEADER) + "\n")
        for r in (T.KAR_WRITTEN, T.BA_WRITTEN, T.GHATAN_WRITTEN):
            fh.write("\t".join(r.get(k, "") for k in T.HEADER) + "\n")
    for p in (corpus.path_for("fa", "en"), lookup.path_for("fa"), wordpack.path_for("fa", "en")):
        if os.path.exists(p):
            os.remove(p)
    make_corpus(corpus.path_for("fa", "en"), "fa", T.KAR + FA + T.BA + T.GHATAN)
    make_dict(lookup.path_for("fa"), T.KAR_DICT)
    wordpack.RULE_WRITTEN_SENSES = wordpack.RULE_WRITTEN_UNITS = True
    import analyzer
    analyzer.reset(())                  # no analyzer, whatever is installed beside the checkout
    wordpack.build("fa", "en", say=lambda *_a: None, sentence_model=False)
    return wordpack.path_for("fa", "en")


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "build":
        tmp = Path(sys.argv[2])
        words_harness.build(tmp)
        make(tmp)
        # the Italian deck as a0.8.6 built it (rules 6): Italian has no written file, so nothing new is said of it
        import sqlite3
        import wordpack
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', '6')")
        c.commit()
        c.close()
    elif what == "rules":
        import sqlite3
        c = sqlite3.connect(sys.argv[2])
        c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (sys.argv[3],))
        c.commit()
        c.close()
    elif what == "pack":
        with tempfile.TemporaryDirectory(prefix="parseh-wwritten-") as t:
            words_harness.point(Path(t))
            for k in ("corpus", "dict", "words", "arasaac"):
                (Path(t) / k).mkdir()
            shutil.copy(make(Path(t)), sys.argv[2])
    else:
        tmp = Path(sys.argv[2])
        written_dir(tmp) if not (tmp / "written").is_dir() else None
        import writtensource
        import wordpack
        writtensource.SHIPPED = str(tmp / "written")
        # the server's Parseh as the build's: both rules read the files (a pack is behind for its file only then)
        wordpack.RULE_WRITTEN_SENSES = wordpack.RULE_WRITTEN_UNITS = True
        words_harness.serve_it(tmp, int(sys.argv[3]))
