#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The corpus as the Words door needs it (a0.8.0, corpus format 2): Tatoeba's
sentence numbers and authors kept with each pair, and the pairs linked only
through a third language kept apart in `pivot`, which the reading help never
reads.  And a corpus built before (format 1) still reading everywhere.

    python3 -m unittest tests.test_corpus_words

Fixtures of its own: a few sentences per export, made here; nothing is
downloaded.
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


def _bz2(text):
    return bz2.compress(text.encode("utf-8"))


def _detailed(rows):
    """A detailed sentences export: id, lang, text, username, added, modified."""
    return _bz2("".join("%s\t%s\t%s\t%s\t2020-01-01 00:00:00\t\\N\n" % r for r in rows))


# Persian sentences 1, 5-8 have a direct English translation; 2 and 3 only
# through German (and 2 through French too, to the same English sentence);
# 1 is linked to German as well, and must not be pivoted: it has a direct one.
EXPORTS = {
    "pes-eng_links.tsv.bz2": _bz2("1\t11\n5\t15\n6\t16\n7\t17\n8\t18\n"),
    "pes_sentences_detailed.tsv.bz2": _detailed([
        (1, "pes", "من کتاب دارم.", "ali"),
        (2, "pes", "گربه روی میز است.", "\\N"),
        (3, "pes", "سگ در باغ است.", "sara"),
        (5, "pes", "باغ بزرگ است.", "ali"),
        (6, "pes", "من خسته هستم.", "ali"),
        (7, "pes", "او معلم است.", "reza"),
        (8, "pes", "هوا سرد است.", "reza")]),
    "eng_sentences_detailed.tsv.bz2": _detailed([
        (11, "eng", "I have a book.", "tom"),
        (12, "eng", "The cat is on the table.", "\\N"),
        (13, "eng", "The dog is in the garden.", "ann"),
        (14, "eng", "A dog is in the garden.", "ann"),
        (15, "eng", "The garden is big.", "tom"),
        (16, "eng", "I am tired.", "tom"),
        (17, "eng", "He is a teacher.", "tom"),
        (18, "eng", "The weather is cold.", "tom"),
        (19, "eng", "Nobody links to me.", "tom")]),
    "pes-deu_links.tsv.bz2": _bz2("1\t23\n2\t21\n3\t22\n"),
    "deu-eng_links.tsv.bz2": _bz2("21\t12\n22\t13\n22\t14\n23\t11\n29\t19\n"),
    "deu_sentences_detailed.tsv.bz2": _detailed([
        (21, "deu", "Die Katze ist auf dem Tisch.", "kurt"),
        (22, "deu", "Der Hund ist im Garten.", "kurt"),
        (23, "deu", "Ich habe ein Buch.", "kurt"),
        (29, "deu", "Niemand.", "kurt")]),
    "pes-fra_links.tsv.bz2": _bz2("2\t31\n"),
    "fra-eng_links.tsv.bz2": _bz2("31\t12\n"),
    "fra_sentences_detailed.tsv.bz2": _detailed([
        (31, "fra", "Le chat est sur la table.", "luc")]),
}
# what Tatoeba says the links exports from Persian weigh (a HEAD): German and
# French are worth a pivot, Spanish too small (PIVOT_MIN_BYTES), the rest none
SIZES = {"pes-deu_links.tsv.bz2": 9000, "pes-fra_links.tsv.bz2": 5000,
         "pes-spa_links.tsv.bz2": 100,
         # (a middle's links to English are millions: its thinner leg is Persian's)
         "deu-eng_links.tsv.bz2": 3_500_000, "fra-eng_links.tsv.bz2": 2_700_000,
         "spa-eng_links.tsv.bz2": 1_700_000}


def fake_fetch(url, dest, **kw):
    name = url.rsplit("/", 1)[-1]
    if name not in EXPORTS:
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    if kw.get("progress"):
        kw["progress"](len(EXPORTS[name]), len(EXPORTS[name]), "download")
    with open(dest, "wb") as f:
        f.write(EXPORTS[name])


def fake_probe(url, *a, **k):
    name = url.rsplit("/", 1)[-1]
    return SIZES.get(name, len(EXPORTS[name]) if name in EXPORTS else None)


# the shape every corpus had before a0.8.0
FORMAT_1 = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE pair (id INTEGER PRIMARY KEY, src TEXT NOT NULL, dst TEXT NOT NULL);
CREATE TABLE tok (word TEXT NOT NULL, pair_id INTEGER NOT NULL);
CREATE TABLE df (word TEXT PRIMARY KEY, n INTEGER NOT NULL);
CREATE INDEX tok_ix ON tok(word);
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-corpus-words-")
        self.dir = os.path.join(self.tmp.name, "corpus")
        self.patch = patch.object(corpus, "CORPUS_DIR", self.dir)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def build(self, **kw):
        with patch.object(download, "fetch", fake_fetch), \
                patch.object(download, "probe", fake_probe):
            return getcorpus.build("fa", "en", say=lambda m: None, **kw)

    def rows(self, sql):
        c = sqlite3.connect(corpus.path_for("fa", "en"))
        try:
            return c.execute(sql).fetchall()
        finally:
            c.close()


class Numbers(Case):
    def test_numbers_and_authors_are_kept(self):
        self.assertEqual(self.build(), 5)
        self.assertTrue(corpus.has_numbers("fa", "en"))
        got = self.rows("SELECT src_no, dst_no, src_by, dst_by FROM pair ORDER BY src_no")
        self.assertEqual(got[0], (1, 11, "ali", "tom"))
        self.assertEqual(len(got), 5)

    def test_an_author_tatoeba_does_not_name_is_empty(self):
        rows = getcorpus._sentences(self._write("x.bz2", EXPORTS["pes_sentences_detailed.tsv.bz2"]))
        self.assertEqual(rows["2"], ("گربه روی میز است.", ""))
        self.assertEqual(rows["3"], ("سگ در باغ است.", "sara"))

    def test_a_plain_export_still_reads(self):
        rows = getcorpus._sentences(self._write("y.bz2", _bz2("4\tpes\tسلام.\n")))
        self.assertEqual(rows, {"4": ("سلام.", "")})

    def _write(self, name, body):
        p = os.path.join(self.tmp.name, name)
        with open(p, "wb") as f:
            f.write(body)
        return p

    def test_the_format_was_raised(self):
        self.assertEqual(corpus.DB_FORMAT, 2)


class Pivot(Case):
    def test_pivoted_pairs_are_their_own_table(self):
        self.build()
        got = self.rows("SELECT src_no, dst_no, via, mid, mid_no, routes, src_by, dst_by"
                        " FROM pivot ORDER BY src_no, dst_no")
        self.assertEqual(got, [
            (2, 12, "deu", "Die Katze ist auf dem Tisch.", 21, 2, "", ""),
            (3, 13, "deu", "Der Hund ist im Garten.", 22, 1, "sara", "ann"),
            (3, 14, "deu", "Der Hund ist im Garten.", 22, 1, "sara", "ann")])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM pair")[0][0], 5,
                         "no pivoted pair in `pair`")
        m = corpus.about("fa", "en")
        self.assertEqual((m["pairs"], m["pivots"], m["via"]), ("5", "3", "deu,fra"))
        words = {w for (w,) in self.rows(
            "SELECT word FROM ptok JOIN pivot ON pivot.id = pivot_id WHERE src_no = 3")}
        self.assertIn("باغ", words)

    def test_the_middle_sentences_author_is_kept(self):
        # a0.8.0 review, point 7: CC BY names every sentence shown, the middle one too
        self.build()
        got = self.rows("SELECT mid_no, mid_by FROM pivot ORDER BY src_no, dst_no")
        self.assertEqual(got, [(21, "kurt"), (22, "kurt"), (22, "kurt")])

    def test_a_sentence_with_a_direct_translation_is_not_pivoted(self):
        self.build()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM pivot WHERE src_no = 1")[0][0], 0)

    def test_the_reading_help_never_shows_a_pivoted_pair(self):
        self.build()
        r = corpus.look_up("fa", "en", "باغ", limit=10)
        self.assertEqual([p["dst"] for p in r["pairs"]], ["The garden is big."])
        self.assertEqual(corpus.counts("fa", "en", ["باغ"]), {"باغ": 1},
                         "df counts the direct pairs only")

    def test_a_pair_with_enough_direct_pairs_is_not_pivoted(self):
        with patch.object(getcorpus, "PIVOT_BELOW", 5):
            self.build()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM pivot")[0][0], 0)
        self.assertEqual(corpus.about("fa", "en")["via"], "")
        self.assertTrue(corpus.has_pivots("fa", "en"), "the table is there, empty")

    def test_the_middles_are_the_two_linking_most(self):
        L, G = getcorpus._known("fa", "x"), getcorpus._known("en", "x")
        with patch.object(download, "probe", fake_probe):
            self.assertEqual(getcorpus._middles(L, G), (["deu", "fra"], True))
        with patch.object(download, "probe", return_value=None):
            self.assertEqual(getcorpus._middles(L, G), (["fra", "deu"], False),
                             "Tatoeba unasked: the list's own order")
        self.assertNotIn("eng", getcorpus._candidates(L, G))
        it = getcorpus._known("it", "x")
        self.assertEqual(getcorpus._candidates(it, G)[:2], ["fra", "deu"])
        self.assertNotIn("ita", getcorpus._candidates(it, G))

    def test_a_pair_and_its_reverse_take_the_same_middles(self):
        # brief 1.3: sized by the language's own links alone, English-Persian went through Russian
        # and Italian (English links millions to each: 364 pivoted pairs) and Persian-English through
        # German and French (6,973), the same sentences read from the other side.  A middle links
        # as much as its thinner leg.  Sizes as Tatoeba gave them on 2026-12-04
        legs = {("pes", "deu"): 68115, ("pes", "fra"): 13045, ("pes", "spa"): 1697, ("pes", "por"): 679,
                ("pes", "rus"): 2005, ("pes", "ita"): 1889, ("pes", "jpn"): 1092,
                ("eng", "fra"): 2688925, ("eng", "deu"): 3559942, ("eng", "spa"): 1764251,
                ("eng", "por"): 1867559, ("eng", "rus"): 5049647, ("eng", "ita"): 3818999,
                ("eng", "jpn"): 1437741}

        def probe(url, *a, **k):
            a_, b_ = url.rsplit("/", 1)[-1].split("_")[0].split("-")
            return legs.get((a_, b_)) or legs.get((b_, a_))
        fa, en = getcorpus._known("fa", "x"), getcorpus._known("en", "x")
        with patch.object(download, "probe", probe):
            self.assertEqual(getcorpus._middles(fa, en), (["deu", "fra"], True))
            self.assertEqual(getcorpus._middles(en, fa), (["deu", "fra"], True))
        # Hindi (2026-12-04): its largest middle, Japanese, is 1,753 bytes, some 290 links, of which
        # about 200 are Hindi sentences with no direct English one -- no middle is worth its download
        hi = {("hin", "fra"): 554, ("hin", "deu"): 835, ("hin", "spa"): 400, ("hin", "por"): 381,
              ("hin", "rus"): 606, ("hin", "ita"): 279, ("hin", "jpn"): 1753}
        legs.update(hi)
        with patch.object(download, "probe", probe):
            self.assertEqual(getcorpus._middles(getcorpus._known("hi", "x"), en), ([], True))

    def test_middle_sentences_are_read_only_where_wanted(self):
        seen = []
        real = getcorpus._sentences

        def spy(path, want=None, *a, **k):
            seen.append((os.path.basename(path), want))
            return real(path, want, *a, **k)
        with patch.object(getcorpus, "_sentences", spy):
            self.build()
        deu = [w for n, w in seen if n.startswith("deu_")]
        self.assertEqual(deu, [{"21", "22"}], "the linked middles only, not 23 or 29")

    def test_the_bar_is_still_download_then_build(self):
        calls = []
        self.build(progress=lambda d, t, p: calls.append(p), cancel=lambda: False)
        phases = [p for i, p in enumerate(calls) if i == 0 or calls[i - 1] != p]
        self.assertEqual(phases, ["download", "build"])

    def test_the_downloads_are_gone_after(self):
        self.build()
        self.assertFalse(os.path.isdir(os.path.join(self.dir, "_dl")))


class FetchedAgain(Case):
    def test_every_thread_reads_a_corpus_fetched_again(self):
        # a0.8.0 lane K: one thread (a browser's kept-alive connection) held the old file open while another saw
        # the new one first and wrote the shared stamp; the first then read the old corpus for ever
        import threading

        def make(built):
            c = corpus.create(corpus.path_for("it", "en"))
            c.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", (built,))
            c.commit()
            c.close()
        make("2026-12-01")
        ask, said = threading.Event(), []
        done = threading.Event()

        def kept_alive():
            said.append(corpus.about("it", "en")["built"])
            ask.wait(10)
            said.append(corpus.about("it", "en")["built"])
            done.set()
        t = threading.Thread(target=kept_alive)
        t.start()
        while not said:
            pass
        make("2026-12-09")
        self.assertEqual(corpus.about("it", "en")["built"], "2026-12-09")      # another thread sees it first
        ask.set()
        done.wait(10)
        t.join()
        self.assertEqual(said, ["2026-12-01", "2026-12-09"])


class Plan(Case):
    def test_a_measured_pivoted_pair_counts_its_middles_here(self):
        dl = os.path.join(self.dir, "_dl")
        os.makedirs(dl)
        with open(os.path.join(dl, "fra_sentences_detailed.tsv.bz2"), "wb") as f:
            f.write(b"x" * 1234)
        p = getcorpus.plan("fa", "en", probe=False)
        self.assertEqual(p["download"], getcorpus.MEASURED[("fa", "en")][0])
        self.assertEqual(p["have"], 1234)
        self.assertEqual(getcorpus.discard("fa", "en"), 1234)

    def test_an_unmeasured_small_pair_asks_for_its_middles(self):
        sizes = {"ara-eng_links.tsv.bz2": 1000, "ara_sentences_detailed.tsv.bz2": 2000,
                 "eng_sentences_detailed.tsv.bz2": 35000, "ara-deu_links.tsv.bz2": 9000,
                 "ara-fra_links.tsv.bz2": 5000, "deu-eng_links.tsv.bz2": 30000,
                 "deu_sentences_detailed.tsv.bz2": 400, "fra-eng_links.tsv.bz2": 20000,
                 "fra_sentences_detailed.tsv.bz2": 40}
        with patch.object(download, "probe",
                          side_effect=lambda u, *a, **k: sizes.get(u.rsplit("/", 1)[-1])):
            p = getcorpus.plan("ar", "en")
        self.assertEqual(p["download"], sum(sizes.values()))
        self.assertFalse(p["measured"])

    def test_an_unmeasured_big_pair_is_not_pivoted(self):
        with patch.object(download, "probe", return_value=1_000_000) as asked:
            p = getcorpus.plan("ar", "en")
        self.assertEqual(asked.call_count, 3)
        self.assertEqual(p["download"], 3_000_000)


class FormatOne(Case):
    """A corpus built before a0.8.0 reads as it did."""

    def setUp(self):
        super().setUp()
        os.makedirs(self.dir)
        c = sqlite3.connect(corpus.path_for("fa", "en"))
        c.executescript(FORMAT_1)
        rows = [("باغ بزرگ است.", "The garden is big."), ("من خسته هستم.", "I am tired."),
                ("او معلم است.", "He is a teacher."), ("هوا سرد است.", "The weather is cold."),
                ("من کتاب دارم.", "I have a book.")]
        df = {}
        for s, d in rows:
            pid = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", (s, d)).lastrowid
            for w in corpus.words_of("fa", s):
                c.execute("INSERT INTO tok VALUES (?,?)", (w, pid))
                df[w] = df.get(w, 0) + 1
        c.executemany("INSERT INTO df VALUES (?,?)", df.items())
        c.execute("INSERT INTO meta VALUES ('pairs', '5')")
        c.commit()
        c.close()

    def test_it_says_it_has_no_numbers(self):
        self.assertFalse(corpus.has_numbers("fa", "en"))
        self.assertFalse(corpus.has_pivots("fa", "en"))
        self.assertFalse(corpus.has_numbers("it", "en"), "and no corpus at all is no numbers")

    def test_look_up_still_reads_it(self):
        r = corpus.look_up("fa", "en", "باغ")
        self.assertEqual([p["dst"] for p in r["pairs"]], ["The garden is big."])
        self.assertEqual(corpus.df("fa", "en", "باغ"), 1)


if __name__ == "__main__":
    unittest.main()
