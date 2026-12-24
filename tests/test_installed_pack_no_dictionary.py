# SPDX-License-Identifier: GPL-3.0-or-later
"""A PACK BUILT WITH THE ANALYZER INSTALLED AND NO DICTIONARY OF THE LANGUAGE (a0.8.7, the tests reworked: the installed
tier).

a0.8.5 and a0.8.6 were released with this build failing: a Persian-English pack built where Settings' Linguistic
analysis has Persian (or Arabic, whose analyzer comes with the same runtime) and the reading help has no dictionary
of the language ended "The last build failed: '_Builder' object has
no attribute 'by_head'".  The analyzer's roles pass (wordpack._Builder.roles, the analyzer at the build) reads the
dictionary's headwords for a word the pack does not teach, and the builder keeps them only when it has a dictionary.
A build with no dictionary is a supported one (a pair that is not thin never fetches it; a thin one built offline
goes on without it), and no hermetic test could see the fault: they run with no analyzer, where the pass returns at
once.  This test runs the whole build, with the real analyzer, once without the dictionary and once with it, and an
Arabic-English one without its dictionary.

It needs the parts analysis:fa and dict:fa (tests/parts.py); where they are not filled it is skipped, and says so.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PARSEH_TIER = "installed"
PARSEH_PARTS = ("analysis:fa", "dict:fa")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "lib"), str(ROOT / "youtube" / "lib")):
    if p not in sys.path:
        sys.path.insert(0, p)
import parts  # noqa: E402

FA = [("من هر روز به مدرسه می‌روم.", "I go to school every day."),
      ("او در را بست.", "He closed the door."),
      ("کتاب روی میز است.", "The book is on the table."),
      ("ما در خانه غذا می‌خوریم.", "We eat food at home."),
      ("برادرم در شهر بزرگی کار می‌کند.", "My brother works in a big city."),
      ("فردا با دوستانم به دریا می‌رویم.", "Tomorrow we go to the sea with my friends."),
      ("این کتاب را دیروز خریدم.", "I bought this book yesterday."),
      ("هوا امروز خیلی خوب است.", "The weather is very good today."),
      ("مادرم هر شب کتاب می‌خواند.", "My mother reads a book every night."),
      ("در این شهر خانه‌ها گران هستند.", "In this city houses are expensive."),
      ("او کتاب را به من داد.", "He gave the book to me."),
      ("ما هر روز در پارک راه می‌رویم.", "We walk in the park every day.")] * 3
AR = [("أنا أذهب إلى المدرسة كل يوم.", "I go to school every day."), ("هو أغلق الباب.", "He closed the door."),
      ("الكتاب على الطاولة.", "The book is on the table."), ("نحن نأكل الطعام في البيت.", "We eat food at home."),
      ("أخي يعمل في مدينة كبيرة.", "My brother works in a big city."),
      ("غدا نذهب إلى البحر مع أصدقائي.", "Tomorrow we go to the sea with my friends."),
      ("اشتريت هذا الكتاب أمس.", "I bought this book yesterday."), ("الطقس جميل جدا اليوم.", "The weather is very nice today."),
      ("أمي تقرأ كتابا كل ليلة.", "My mother reads a book every night."),
      ("البيوت غالية في هذه المدينة.", "Houses are expensive in this city."),
      ("هو أعطاني الكتاب.", "He gave me the book."), ("نمشي في الحديقة كل يوم.", "We walk in the park every day.")] * 3


class WithTheRealAnalyzer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.placed = parts.need(*PARSEH_PARTS)          # SkipTest, with the reason and the step, where absent
        import analyzer
        if not analyzer.available("fa"):
            raise AssertionError("analysis:fa is filled, yet the analyzer says it is not available: the copy is "
                                 "broken (python3 tests/parts.py status)")

    def setUp(self):
        import books, corpus, getarasaac, getsyn, lookup, wordpack, wordstore, ytpages
        self.corpus, self.lookup, self.wordpack = corpus, lookup, wordpack
        tmp = tempfile.TemporaryDirectory(prefix="parseh-pack-nodict-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(tmp.cleanup)
        self.dirs = {k: os.path.join(tmp.name, k) for k in ("corpus", "dict", "arasaac", "mt", "books", "videos",
                                                             "words")}
        for d in self.dirs.values():
            os.makedirs(d)
        for p in (patch.object(corpus, "CORPUS_DIR", self.dirs["corpus"]),
                  patch.object(wordpack, "CORPUS_DIR", self.dirs["corpus"]),
                  patch.object(lookup, "DICT_DIR", self.dirs["dict"]),
                  patch.object(getarasaac, "ARASAAC_DIR", self.dirs["arasaac"]),
                  patch.object(getsyn, "MT_DIR", self.dirs["mt"]),
                  patch.object(books, "BOOKS_DIR", self.dirs["books"]),
                  patch.object(ytpages, "VIDEOS", self.dirs["videos"]),
                  patch.object(wordstore, "WORDS_DIR", self.dirs["words"])):
            p.start()
            self.addCleanup(p.stop)
        lookup._CONNS.__dict__.clear()
        self.addCleanup(lookup._CONNS.__dict__.clear)
        self.write_corpus("fa", FA)

    def write_corpus(self, code, rows):
        corpus = self.corpus
        c = corpus.create(corpus.path_for(code, "en"))
        df = {}
        for src, dst in rows:
            pid = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", (src, dst)).lastrowid
            words = corpus.words_of(code, src)
            c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)", [(w, pid) for w in words])
            for w in words:
                df[w] = df.get(w, 0) + 1
        c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
        c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                      [("pairs", str(len(rows))), ("built", "2026-12-24"), ("source", "a fixture")])
        c.commit()
        c.close()

    def build(self, code="fa"):
        said = []
        self.wordpack.build(code, "en", say=said.append)
        c = self.wordpack.open(code, "en")
        self.addCleanup(c.close)
        self.assertIn("  the analyzer's roles, %d sentences" % c.execute(
            "SELECT COUNT(DISTINCT src) FROM sent").fetchone()[0], said)          # the pass ran, with the analyzer
        return c

    def test_with_no_dictionary_of_the_language_the_pack_is_built(self):
        self.assertEqual(os.listdir(self.dirs["dict"]), [])
        c = self.build()
        self.assertGreater(c.execute("SELECT COUNT(*) FROM word").fetchone()[0], 0)

    def test_with_the_dictionary_the_pack_is_built_and_keeps_roles(self):
        for path in self.placed["dict:fa"]:
            shutil.copy(path, self.dirs["dict"])            # a copy: the build never writes the kept part
        c = self.build()
        self.assertGreater(c.execute("SELECT COUNT(*) FROM role").fetchone()[0], 0)

    def test_an_arabic_pack_with_no_dictionary_is_built(self):
        import analyzer
        if not analyzer.available("ar"):
            raise AssertionError("analysis:fa's runtime is here, yet Arabic's analyzer (Farahidi, in that runtime) is "
                                 "not available: the copy is broken (python3 tests/parts.py status)")
        self.write_corpus("ar", AR)
        c = self.build("ar")
        self.assertGreater(c.execute("SELECT COUNT(*) FROM word").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
