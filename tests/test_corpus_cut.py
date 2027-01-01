#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""How the corpus cuts a sentence of an unspaced language into words (a0.8.7, lane order; core's review): by the
language's cutter where it is installed (lib/corpus.py CUT_RULES_FOR), not by longest match against the dictionary,
which made 大家都知道 into 大家|都知|道 and so matched 都知 «Duzhi», a title, for every 都知道.  The query is cut as
its INDEX was (meta `cut_rules`; none written is 1, longest match), so an index built by an older Parseh keeps
matching its own words until it is built again, and says so in Settings (corpus.cut_older); nothing rebuilds itself.

    python3 -m unittest tests.test_corpus_cut

Fixtures of its own: a few Chinese sentences per export and a small dictionary, made here; nothing is downloaded.
"""
import bz2
import os
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import corpus      # noqa: E402
import download    # noqa: E402
import getcorpus   # noqa: E402
import lookup      # noqa: E402
import segmenter   # noqa: E402


def _bz2(text):
    return bz2.compress(text.encode("utf-8"))


def _detailed(rows):
    return _bz2("".join("%s\t%s\t%s\t%s\t2020-01-01 00:00:00\t\\N\n" % r for r in rows))


EXPORTS = {
    "cmn-eng_links.tsv.bz2": _bz2("1\t11\n2\t12\n3\t13\n"),
    "cmn_sentences_detailed.tsv.bz2": _detailed([
        (1, "cmn", "大家都知道。", "li"),
        (2, "cmn", "谁都知道。", "li"),
        (3, "cmn", "都知是一个官名。", "wang")]),
    "eng_sentences_detailed.tsv.bz2": _detailed([
        (11, "eng", "Everybody knows.", "tom"),
        (12, "eng", "Everyone knows.", "tom"),
        (13, "eng", "Duzhi is the name of an office.", "ann")]),
}
# the dictionary: 都知 is a headword (a title), so longest match takes it out of 都知道
WORDS = ("大家", "都", "知道", "都知", "道", "谁", "是", "一个", "官名", "知")


def fake_fetch(url, dest, **kw):
    name = url.rsplit("/", 1)[-1]
    if name not in EXPORTS:
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    with open(dest, "wb") as f:
        f.write(EXPORTS[name])


def fake_probe(url, *a, **k):
    name = url.rsplit("/", 1)[-1]
    return len(EXPORTS[name]) if name in EXPORTS else None


def cutter():
    return segmenter.available("zh")


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-corpus-cut-")
        self.dict_dir = os.path.join(self.tmp.name, "dict")
        os.makedirs(self.dict_dir)
        c = lookup.create(os.path.join(self.dict_dir, "zh.db"))
        for w in WORDS:
            eid = c.execute("INSERT INTO entry (headword, translit, pos, sense) VALUES (?,?,?,?)",
                            (w, "", "noun", "a sense")).lastrowid
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (w, eid, ""))
        c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                      [("lang", "zh"), ("source", "a fixture"), ("licence", "none")])
        c.commit()
        c.close()
        self.patches = [patch.object(corpus, "CORPUS_DIR", os.path.join(self.tmp.name, "corpus")),
                        patch.object(lookup, "DICT_DIR", self.dict_dir),
                        patch.object(getcorpus, "OUTSIDE", False)]
        for p in self.patches:
            p.start()
        self.forget()

    def tearDown(self):
        self.forget()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    @staticmethod
    def forget():
        for mod in (lookup, corpus):
            have = getattr(mod._CONNS, "map", None) or {}
            for conn, _stamp in list(have.values()):
                try:
                    conn and conn.close()
                except Exception:                                   # noqa: BLE001
                    pass
            mod._CONNS.map = {}

    def build(self):
        with patch.object(download, "fetch", fake_fetch), patch.object(download, "probe", fake_probe):
            return getcorpus.build("zh", "en", say=lambda m: None)

    def tokens(self, pid):
        c = sqlite3.connect(corpus.path_for("zh", "en"))
        try:
            return [w for (w,) in c.execute("SELECT word FROM tok WHERE pair_id = ? ORDER BY rowid", (pid,))]
        finally:
            c.close()

    def pair_id(self, src):
        c = sqlite3.connect(corpus.path_for("zh", "en"))
        try:
            return c.execute("SELECT id FROM pair WHERE src = ?", (src,)).fetchone()[0]
        finally:
            c.close()

    def make_old(self):
        """The index as a Parseh before the mend wrote it: every token by longest match, no `cut_rules`."""
        path = corpus.path_for("zh", "en")
        c = sqlite3.connect(path)
        try:
            for pid, src in c.execute("SELECT id, src FROM pair").fetchall():
                c.execute("DELETE FROM tok WHERE pair_id = ?", (pid,))
                c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)",
                              [(w, pid) for w in corpus.words_of("zh", src, cut=1)])
            c.execute("DELETE FROM meta WHERE key = 'cut_rules'")
            c.commit()
        finally:
            c.close()
        self.forget()


class Words(Case):
    def test_longest_match_is_still_the_default(self):
        self.assertEqual(corpus.words_of("zh", "大家都知道。"), ["大家", "都知", "道"])
        self.assertEqual(corpus.words_of("zh", "大家都知道。", cut=1), ["大家", "都知", "道"])

    @unittest.skipUnless(cutter(), "the Chinese cutter is not installed here")
    def test_the_cutters_cut(self):
        self.assertEqual(corpus.words_of("zh", "大家都知道。", cut=2), ["大家", "都", "知道"])

    def test_a_sentence_is_cut_the_same_whatever_came_before(self):
        # the cutter tags 知道 a name in one sentence: the next one, where it does not, is cut as if alone
        names = []

        def tagged(text, L):
            lookup._CUTTING.names = set(names)
            lookup._CUT_NAMES.update(names)
            return ["大家", "都知道", "Bob"]
        with patch.object(lookup, "_cutter_words", tagged), patch.object(lookup, "_CUT_NAMES", set()):
            alone = corpus.words_of("zh", "大家都知道Bob", cut=2)
            names.append("都知道")
            self.assertEqual(corpus.words_of("zh", "大家都知道Bob", cut=2), ["大家", "都知道", "bob"])
            del names[:]
            self.assertEqual(corpus.words_of("zh", "大家都知道Bob", cut=2), alone)
        self.assertEqual(alone, ["大家", "都知", "道", "bob"])

    def test_the_cut_of_fewer_words(self):
        # what the cutter broke, longest match mends; what longest match took from the next word, the cutter does
        L, c = corpus.languages.get("zh"), lookup._conn("zh")
        self.assertTrue(lookup.rules(L).get("fewest_words"))
        self.assertFalse(lookup.rules(corpus.languages.get("ja")).get("fewest_words"))
        few = lambda a, b: lookup._fewest(c, a, b, L)
        self.assertEqual(few(["一", "个", "大", "家"], ["一个", "大家"]), ["一个", "大家"])
        self.assertEqual(few(["大家", "都", "知道"], ["大家", "都知", "道"]), ["大家", "都", "知道"])
        self.assertEqual(few(["大", "家", "都", "知道"], ["大家", "都知", "道"]), ["大家", "都", "知道"])
        self.assertEqual(few(["大家"], ["别的"]), ["大家"], "two texts that differ: the cutter's")

    def test_a_long_sentence_keeps_its_last_words(self):
        self.assertEqual(len(corpus.words_of("zh", "大家都知道谁是", cut=2)), len(set(corpus.words_of("zh", "大家都知道谁是", cut=2))))
        text = "。".join(["一个"] * 60) + "。大家"
        self.assertEqual(corpus.words_of("zh", text, cut=2)[-1], "大家")

    def test_a_spaced_language_is_untouched(self):
        self.assertEqual(corpus.words_of("en", "Everybody knows it.", cut=2),
                         corpus.words_of("en", "Everybody knows it."))


@unittest.skipUnless(cutter(), "the Chinese cutter is not installed here")
class Built(Case):
    def test_the_index_is_cut_by_the_cutter_and_says_so(self):
        self.build()
        self.assertEqual(self.tokens(self.pair_id("大家都知道。")), ["大家", "都", "知道"])
        self.assertEqual(corpus.cut_rules("zh", "en"), corpus.CUT_RULES_FOR["zh"])
        self.assertEqual(corpus.cut_older("zh", "en"), "")

    def test_a_word_is_found_only_where_the_sentence_holds_it(self):
        # 都知 «Duzhi» is in one sentence; 大家都知道 and 谁都知道 hold 都 and 知道, never 都知
        self.build()
        got = corpus.look_up("zh", "en", "都知", limit=10)
        self.assertEqual([p["src"] for p in got["pairs"]], ["都知是一个官名。"])

    def test_an_old_index_still_matches_its_own_words(self):
        # an index cut by longest match holds 都知 in all three: a query cut as that index was still finds them
        self.build()
        self.make_old()
        self.assertEqual(corpus.cut_rules("zh", "en"), 1)
        self.assertEqual(self.tokens(self.pair_id("大家都知道。")), ["大家", "都知", "道"])
        got = corpus.look_up("zh", "en", "大家都知道", limit=10)
        self.assertIn("大家都知道。", [p["src"] for p in got["pairs"]])
        # the query is cut exactly as that index cut its sentence
        self.assertEqual(corpus.words_of("zh", "大家都知道。", cut=corpus.cut_rules("zh", "en")),
                         self.tokens(self.pair_id("大家都知道。")))

    def test_an_old_index_is_named_in_settings(self):
        self.build()
        self.make_old()
        why = corpus.cut_older("zh", "en")
        self.assertTrue(why.startswith("An older Parseh cut these sentences"), why)
        import lookuppage
        held = lookuppage.held_sentences("zh", "en", corpus.about("zh", "en") or {})
        self.assertEqual(held.get("cut_older"), why)


class CutAgainWhereTheyAre(Case):
    """lib/recut.py (a0.8.11): a corpus an older Parseh cut, cut again with nothing downloaded.  The cutter is this test's own,
    so that it runs where none is installed."""
    CUTS = {"大家都知道": ["大家", "都", "知道"], "谁都知道": ["谁", "都", "知道"], "都知是一个官名": ["都知", "是", "一个", "官名"]}

    def setUp(self):
        super().setUp()
        for p in (patch.object(segmenter, "available", lambda code: code == "zh"),
                  patch.object(lookup, "_cutter_words", lambda text, L: self.CUTS.get(text.strip("。 "), []))):
            p.start()
            self.addCleanup(p.stop)
        self.build()
        self.new = self.whole()
        self.make_old()
        self.assertNotEqual(self.whole()["tok"], self.new["tok"])

    def whole(self):
        """Every table of the corpus, as rows, but what says when."""
        c = sqlite3.connect(corpus.path_for("zh", "en"))
        try:
            names = [n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
            return {n: sorted(c.execute("SELECT * FROM %s" % n).fetchall(), key=repr) for n in names}
        finally:
            c.close()

    def recut(self, **kw):
        import recut
        with patch.object(download, "fetch", side_effect=AssertionError("something was downloaded")):
            return recut.build("zh", "en", say=lambda m: None, **kw)

    def test_it_is_as_if_built_now(self):
        self.assertTrue(corpus.cut_older("zh", "en"))
        self.assertEqual(self.recut(), 3)
        self.assertEqual(self.whole(), self.new, "the same file a download would have made")
        self.assertEqual(corpus.cut_older("zh", "en"), "")
        self.assertEqual([p["src"] for p in corpus.look_up("zh", "en", "都知", limit=10)["pairs"]], ["都知是一个官名。"])
        self.assertEqual(os.listdir(corpus.CORPUS_DIR), ["zh-en.db"], "nothing is left beside it")
        self.assertEqual(self.recut(), 0, "pressed again: nothing to do")

    def test_stopped_it_goes_on_from_there(self):
        import recut
        import threading
        stop, cut, real = threading.Event(), [], corpus.words_of

        def words_of(code, text, cut_=1, **kw):
            cut.append(text)
            return real(code, text, kw.get("cut", cut_))
        old = self.whole()
        with patch.object(recut, "STEP", 1), patch.object(corpus, "words_of", words_of):
            with self.assertRaises(download.Cancelled):
                self.recut(cancel=stop, progress=lambda done, total, phase: done and stop.set())
            first = len(cut)
            self.assertEqual(self.whole(), old, "until the new words are whole the old ones are read")
            self.recut()
        self.assertTrue(0 < first < 3, first)
        self.assertEqual(len(cut), 3, "no sentence is cut twice")
        self.assertEqual(self.whole(), self.new)

    def test_sentences_got_again_meanwhile_begin_it_anew(self):
        import recut
        side = recut.side_of("zh", "en")
        c = recut._side(side, "another file's", 2)
        c.execute("INSERT INTO at VALUES ('tok', 3)")
        c.commit()
        c.close()
        self.recut()
        self.assertEqual(self.whole(), self.new)


if __name__ == "__main__":
    unittest.main()
