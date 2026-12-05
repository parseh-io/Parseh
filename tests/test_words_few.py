# SPDX-License-Identifier: GPL-3.0-or-later
"""A pair with few sentences says so (a0.8.0, after the second evaluation, workstream 4).

    python3 -m unittest tests/test_words_few.py

Two fixture packs, one under the line (fewer than 95 % of the words of levels 1-3 with three sentences or more)
and one over it, read through the pair page's own judge, wordspage.pack_state.  The per-level figures in the
pack's meta are counted from the pack's word table as the builder counts them (wordpack: `bands`, held by
tests/test_wordpack.py test_about_open_and_bands).  The browser half is tests/words_few.mjs.
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))
import words_fixture as F                                      # noqa: E402
import wordpack                                                # noqa: E402
import wordspage                                               # noqa: E402


def pack(path, lang, gloss, plan):
    """A pack of `plan`: [(level, sentences)], one word each; its meta `bands` counted from its word table."""
    words = []
    for i, (level, n) in enumerate(plan):
        key = "w%03d" % i
        w = F.W(key, 10 + i, [("t%03d" % i, "t%03d" % i, 3)], pos="noun", gloss="t%03d" % i,
                sents=[F.S("%s %d here." % (key, j), "t%03d %d there." % (i, j), key, "t%03d" % i, "t%03d" % i)
                       for j in range(n)])
        w["level"] = level
        words.append(w)
    c = F.make(path, lang, gloss, words)
    bands = [{"level": lv, "words": c.execute("SELECT COUNT(*) FROM word WHERE level = ?", (lv,)).fetchone()[0],
              "usable": c.execute("SELECT COUNT(*) FROM word WHERE level = ? AND nsent >= 3", (lv,)).fetchone()[0]}
             for lv in range(1, wordpack.LEVELS + 1)]
    c.execute("UPDATE meta SET value = ? WHERE key = 'bands'", (json.dumps(bands),))
    c.commit()
    c.close()


# under: levels 1-3 hold 20 words, 18 with three sentences (90 %); level 4's 30 words with three would lift the
# whole pack over the line, and must not count.  over: 20 words, all 20 with three (100 %, over the line, as W4 asks:
# "one under the line and one over it"), level 4's 30 words with none, which would pull it under if they counted.
# On the line itself (95 %) is test_the_line's.
UNDER = [(1, 3)] * 8 + [(2, 3)] * 6 + [(3, 3)] * 4 + [(2, 1), (3, 2)] + [(4, 3)] * 30
OVER = [(1, 3)] * 8 + [(2, 3)] * 6 + [(3, 3)] * 6 + [(4, 0)] * 30


class FewSentences(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(dir=None)
        tmp = Path(self._td.name)
        self.p = patch.object(wordpack, "CORPUS_DIR", str(tmp / "corpus"))
        self.p.start()
        (tmp / "corpus").mkdir()

    def tearDown(self):
        self.p.stop()
        self._td.cleanup()

    def state(self, code, gloss):
        ps = wordspage.pack_state(code, gloss)
        self.assertIn(ps["state"], ("current", "behind"), ps)
        return ps

    def test_under_the_line_says_so(self):
        pack(wordpack.path_for("hi", "en"), "hi", "en", UNDER)
        self.assertEqual(self.state("hi", "en")["few_sentences"], {"words": 20, "usable": 18, "levels": [1, 3]})

    def test_over_the_line_says_nothing(self):
        pack(wordpack.path_for("it", "en"), "it", "en", OVER)
        self.assertIsNone(self.state("it", "en")["few_sentences"])

    def test_every_pair_by_the_same_rule(self):
        # the rule reads no language: the same plan gives the same answer for any pair, a variety's too
        for code, gloss in (("fa", "en"), ("en", "fa"), ("ar", "en"), ("ja", "en")):
            pack(wordpack.path_for(code, gloss), code, gloss, UNDER)
            self.assertIsNotNone(self.state(code, gloss)["few_sentences"], (code, gloss))

    def test_the_line(self):
        b = lambda *u: [{"level": lv + 1, "words": 100, "usable": n} for lv, n in enumerate(u)]
        self.assertIsNone(wordspage.few_sentences(b(95, 95, 95)))
        self.assertEqual(wordspage.few_sentences(b(95, 95, 94))["usable"], 284)
        self.assertIsNone(wordspage.few_sentences([]))           # a pack built before bands: nothing said
        self.assertIsNone(wordspage.few_sentences(None))
        self.assertIsNone(wordspage.few_sentences(b(0, 0, 0, 100)[:0]))
        self.assertIsNone(wordspage.few_sentences([{"level": 4, "words": 100, "usable": 0}]))

    def test_not_the_dictionary_thin(self):
        # getfreq.thin is another thing (a dictionary offered); the pack's answer has its own name
        import getfreq
        self.assertTrue(hasattr(getfreq, "thin"))
        self.assertFalse(hasattr(wordspage, "thin"))
        ps = wordspage.pack_state("it", "en")
        self.assertNotIn("thin", ps)


if __name__ == "__main__":
    unittest.main()
