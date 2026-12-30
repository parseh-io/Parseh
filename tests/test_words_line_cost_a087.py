# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the readings step's cost (the coordinator: "no more than a tenth over what it cost before the wiring"): the
Words line read as a book's (a8417b4a) looked the sentence up twice and its words again in every sentence, and asked
the analyzer twice.  wordgen.looked keeps the look-ups (RULE_LOOKUP_MEMO), glosssound the words' hyphens
(RULE_HYPHENS_MEMO), and line_parse asks the syntax the ezafe asks next (RULE_ONE_ANALYSIS).  None changes an answer:
the stored readings and the line drawn from them are the same, byte for byte, on or off.

The last class reads real sentences with the set-up's own dictionaries and analyzer: 300 of the installed corpus
(corpus/fa-en.db, Tatoeba's), put in a pack made here; or PARSEH_TEST_PACK (a Persian pack, read only: it is copied),
PARSEH_TEST_DICT and PARSEH_TEST_ANALYSIS (the folders)."""
import json
import os
import random
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))

import glosssound                                                # noqa: E402
import installed                                                 # noqa: E402
import lookup                                                    # noqa: E402
import wordgen                                                   # noqa: E402


class Memo(unittest.TestCase):
    def setUp(self):
        wordgen._LOOKED.clear()
        self.addCleanup(wordgen._LOOKED.clear)
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.file = os.path.join(self.dir, "fa.db")
        with open(self.file, "w") as f:
            f.write("one")
        self.asked = []

        def look(code, text, **kw):
            self.asked.append((code, text, kw))
            return {"words": [{"word": text, "hits": [{"pos": "noun"}]}]}
        for name, value in (("look_up", look), ("path_for", lambda code: self.file)):
            p = mock.patch.object(lookup, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_asked_once(self):
        a = wordgen.looked("fa", "کتاب")
        b = wordgen.looked("fa", "کتاب")
        self.assertEqual(a, b)
        self.assertEqual(len(self.asked), 1)
        wordgen.looked("fa", "کتاب", whole=True)                 # another question: asked
        self.assertEqual(len(self.asked), 2)

    def test_each_caller_its_own_copy(self):
        a = wordgen.looked("fa", "کتاب")
        a["words"][0]["hits"].append({"pos": "verb"})
        self.assertEqual(wordgen.looked("fa", "کتاب")["words"][0]["hits"], [{"pos": "noun"}])

    def test_a_dictionary_installed_again_is_asked_again(self):
        wordgen.looked("fa", "کتاب")
        with open(self.file, "w") as f:
            f.write("a longer one")
        wordgen.looked("fa", "کتاب")
        self.assertEqual(len(self.asked), 2)

    def test_off_every_time(self):
        with mock.patch.object(wordgen, "RULE_LOOKUP_MEMO", False):
            wordgen.looked("fa", "کتاب")
            wordgen.looked("fa", "کتاب")
        self.assertEqual(len(self.asked), 2)


def _pack_lines(pack, n=300):
    """(the stored rows of the readings step on `n` sentences of `pack`, each sentence's line drawn from them as the
    exercise draws it, the line_gaps of assembly), as JSON text."""
    import languages
    import wordnames
    import wordpack
    tmp = tempfile.mkdtemp()
    try:
        db = os.path.join(tmp, "p.db")
        shutil.copy2(pack, db)
        o = sqlite3.connect(db)
        en = {}
        for s, d in o.execute("SELECT src, dst FROM sent WHERE source >= 0"):
            en.setdefault(s, d)
        keep = sorted(en)
        random.Random(11).shuffle(keep)
        keep = keep[:n]
        o.execute("CREATE TEMP TABLE k (src TEXT PRIMARY KEY)")
        o.executemany("INSERT INTO k VALUES (?)", [(s,) for s in keep])
        o.execute("DELETE FROM sent WHERE src NOT IN (SELECT src FROM k)")
        o.execute("DELETE FROM reading")
        o.execute("DELETE FROM listed")
        o.commit()
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.L, b.out, b.say, b.has, b.rule_counts, b.cancel = languages.get_or_default("fa"), o, lambda *a: None, {}, {}, None
        b.download = type("D", (), {"check": staticmethod(lambda *_a: None)})()
        b.readings()
        o.commit()
        out = {"line_words": o.execute("SELECT value FROM meta WHERE key='line_words'").fetchone()[0],
               "reading": sorted(o.execute("SELECT * FROM reading").fetchall()),
               "listed": sorted(o.execute("SELECT * FROM listed").fetchall()), "lines": []}
        for s in keep:
            other = wordnames.other_side(en[s])
            chosen = wordgen.pack_choice(o, s)
            said = wordgen.sentence_reading("fa", s, None, wordgen.pack_readings(o, s), wordgen.pack_ezafe(o, s),
                                            choice=chosen, parse=None if chosen else wordgen.line_parse("fa", s),
                                            listed=wordgen.pack_listed(o, s), other=other)
            firsts = []
            gaps = wordgen.line_gaps("fa", s, other, listed=wordgen.NO_LIST, firsts=firsts)
            out["lines"].append({"src": s, "said": said, "gaps": gaps,
                                 "firsts": [[a, e, sorted(x)] for a, e, x in firsts]})
        o.close()
        return json.dumps(out, ensure_ascii=False, sort_keys=True)
    finally:
        shutil.rmtree(tmp)


def _made_pack(corpus, folder):
    """A pack holding the corpus's own first 3,000 Persian sentences and their English, nothing learned from it."""
    import wordpack
    at = os.path.join(folder, "made.db")
    c = sqlite3.connect("file:%s?mode=ro" % corpus, uri=True)
    rows = c.execute("SELECT id, src, dst FROM pair ORDER BY id LIMIT 3000").fetchall()
    c.close()
    o = sqlite3.connect(at)
    o.executescript(wordpack.SCHEMA)
    o.executemany("INSERT INTO sent (id, key, source, src, dst, form, at, len, level, words, ref) "
                  "VALUES (?, '', 0, ?, ?, '', 0, 0, 1, 1, '')", rows)
    o.commit()
    o.close()
    return at


def _routes_once():
    """lookup._routes (the ways to take a word's endings off) worked out once per word, each caller given a list of its
    own.  It lies UNDER the three rules compared here, which keep look-ups, hyphens and parses: with them off, those
    are all made again, from the same endings."""
    real, had = lookup._routes, {}

    def routes(word, L, depths=None):
        if depths is not None:
            return real(word, L, depths)
        k = (lookup.DICT_DIR, L.key, word)
        if k not in had:
            had[k] = real(word, L)
        return list(had[k])
    return mock.patch.object(lookup, "_routes", routes)


class RealPack(unittest.TestCase):
    def test_the_300_lines_byte_for_byte(self):
        import getanalysis
        pack = os.environ.get("PARSEH_TEST_PACK")
        if not pack:
            installed.needs_installed(self, "corpus", "analysis")
            tmp = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, tmp)
            pack = _made_pack(os.path.join(installed.folder("corpus"), "fa-en.db"), tmp)
        old = lookup.DICT_DIR, getanalysis.FOLDER
        lookup.DICT_DIR = os.environ.get("PARSEH_TEST_DICT") or lookup.DICT_DIR
        getanalysis.FOLDER = os.environ.get("PARSEH_TEST_ANALYSIS") or getanalysis.FOLDER
        installed.needs_dictionaries(self, "fa")
        once = _routes_once()
        once.start()
        self.addCleanup(once.stop)
        try:
            import analyzer
            with mock.patch.object(wordgen, "RULE_LOOKUP_MEMO", False), \
                    mock.patch.object(wordgen, "RULE_ONE_ANALYSIS", False), \
                    mock.patch.object(glosssound, "RULE_HYPHENS_MEMO", False):
                before = _pack_lines(pack)
            wordgen._LOOKED.clear()
            glosssound._HYPHENS.clear()
            wordgen._PARSES.clear()
            analyzer._CACHE.clear()
            now = _pack_lines(pack)
        finally:
            lookup.DICT_DIR, getanalysis.FOLDER = old
        self.assertGreater(len(json.loads(now)["lines"]), 0)
        self.assertEqual(now, before)


if __name__ == "__main__":
    unittest.main()
