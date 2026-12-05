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
        (8, "pes", "هوا سرد است.", "reza"),
        # NOBODY TRANSLATED THESE (corpus format 3): 4 is kept, by a native speaker; 9 is 4 written again;
        # 10 is in Latin letters; 11 too short; 14 is pivoted 3's text again; 15 kept, its author no level
        (4, "pes", "من هر روز به مدرسه می‌روم.", "ali"),
        (9, "pes", "من هر روز به مدرسه می‌روم.", "sara"),
        (10, "pes", "Man har ruz be madrese miravam.", "ali"),
        (11, "pes", "سلام.", "ali"),
        (14, "pes", "سگ در باغ است.", "ali"),
        (15, "pes", "دوست من در یک کتابفروشی کار می‌کند.", "\\N"),
        # 16: every word of it in a translated sentence already (SOLO_NEED); 17 and 18: the same words, by
        # sara and by ali, the native speaker
        (16, "pes", "من خسته هستم او معلم است.", "reza"),
        (17, "pes", "قطار امروز دیر رسید.", "sara"),
        (18, "pes", "امروز قطار دیر رسید.", "ali")]),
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


def _tar_bz2(name, text):
    import io
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:bz2") as tar:
        body = text.encode("utf-8")
        info = tarfile.TarInfo(name)
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
    return buf.getvalue()


# Tatoeba's members' own levels (getcorpus.USER_LANGUAGES): ali native in Persian, sara 3, reza none given
EXPORTS["user_languages.tar.bz2"] = _tar_bz2("user_languages.csv", (
    "pes\t5\tali\tMy native language.\n"
    "eng\t2\tali\t\n"
    "pes\t3\tsara\t\n"
    "pes\t\\N\treza\t\n"
    "\t0\tnobody\t\n"))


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
        # no collection from outside Tatoeba (tests/test_outside.py builds with them)
        self.no_outside = patch.object(getcorpus, "OUTSIDE", False)
        self.no_outside.start()

    def tearDown(self):
        self.no_outside.stop()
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

    def test_the_format_is_the_one_a_built_corpus_holds(self):
        # corpus.DB_FORMAT is what a build writes, read from the file's own tables (format_of: 3 holds the
        # sentences nobody translated), so a corpus of the format before it is called older on the pair's page
        self.build()
        self.assertEqual(corpus.format_of("fa", "en"), corpus.DB_FORMAT)
        self.assertEqual(corpus.DB_FORMAT, 3)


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


class Solo(Case):
    """Sentences a person wrote that nobody translated into the gloss language (format 3, the a0.8.0
    improvements' workstream 5): kept in `solo`, never in `pair`."""

    def test_the_sentences_nobody_translated_are_kept(self):
        self.build()
        got = self.rows("SELECT src, coll, grp, ref, src_no, src_by, skill, licence FROM solo ORDER BY src_no")
        self.assertEqual(got[:2], [
            ("من هر روز به مدرسه می‌روم.", "tatoeba", 1, "solo:4", 4, "ali", 5, "CC BY 2.0 FR"),
            ("دوست من در یک کتابفروشی کار می‌کند.", "tatoeba", 1, "solo:15", 15, "", None, "CC BY 2.0 FR")])
        self.assertEqual([r[4] for r in got], [4, 15, 16, 17, 18],
            "not a linked one, not a pivoted one, not one written twice, in Latin letters, too short, or "
            "already a pivot's text")
        words = {w for (w,) in self.rows("SELECT word FROM stok JOIN solo ON solo.id = solo_id WHERE src_no = 4")}
        self.assertIn("مدرسه", words)
        m = corpus.about("fa", "en")
        self.assertEqual((m["solo"], m["solo_native"], m["solo_lengths"]), ("5", "2", "4-15"))
        self.assertEqual(self.rows("SELECT key, grp, name, licence, sentences FROM coll"),
                         [("tatoeba", 1, "Tatoeba (tatoeba.org)", "CC BY 2.0 FR", 5)])
        self.assertTrue(corpus.has_solo("fa", "en"))
        self.assertEqual(corpus.format_of("fa", "en"), 3)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM pair")[0][0], 5, "none of them in `pair`")

    def test_the_reading_help_never_shows_one(self):
        self.build()
        r = corpus.look_up("fa", "en", "مدرسه کتابفروشی", limit=10)
        self.assertEqual(r["pairs"], [], "a word only such a sentence holds finds nothing")
        self.assertEqual(corpus.counts("fa", "en", ["مدرسه"]), {}, "and df counts the direct pairs only")

    def test_the_authors_levels_are_a_help_never_a_condition(self):
        real = fake_fetch

        def no_levels(url, dest, **kw):
            if url == getcorpus.USER_LANGUAGES:
                raise urllib.error.URLError("unreachable")
            return real(url, dest, **kw)
        with patch.object(download, "fetch", no_levels), patch.object(download, "probe", fake_probe):
            getcorpus.build("fa", "en", say=lambda m: None)
        self.assertEqual(self.rows("SELECT src_no, skill FROM solo ORDER BY src_no"),
                         [(4, None), (15, None), (16, None), (17, None), (18, None)])
        self.assertEqual(corpus.about("fa", "en")["solo_native"], "0")

    def test_only_what_a_word_can_use_and_a_native_speaker_first(self):
        # a sentence is kept while one of its words has fewer than SOLO_NEED sentences: at one, 16 (every word
        # in a pair) goes, and of 17 and 18 (the same words) the native speaker's is the one kept
        with patch.object(getcorpus, "SOLO_NEED", 1):
            self.build()
        self.assertEqual(self.rows("SELECT src_no FROM solo ORDER BY src_no"), [(4,), (15,), (18,)])

    def test_the_length_range_is_the_corpus_own(self):
        # a corpus whose pairs measure their own range keeps only what that range holds
        with patch.object(getcorpus.corpus, "words_of", side_effect=lambda code, text: text.split()), \
                patch("wordpack.lengths_from", return_value={"short": 7, "max": 9}):
            self.build()
        self.assertEqual(self.rows("SELECT src_no FROM solo"), [(15,)], "4 and 16 have six words, 15 seven")

    def test_the_levels_are_read_from_their_own_file(self):
        p = os.path.join(self.tmp.name, "ul.tar.bz2")
        with open(p, "wb") as f:
            f.write(EXPORTS["user_languages.tar.bz2"])
        self.assertEqual(getcorpus._skills(p, {"pes"}), {("pes", "ali"): 5, ("pes", "sara"): 3})
        self.assertEqual(getcorpus._skills(p + ".none", {"pes"}), {})

    def test_the_own_script(self):
        fa = getcorpus._own_script(getcorpus._known("fa", "x"))
        self.assertTrue(fa("من خسته هستم، ۱۲ ساعت."))
        self.assertFalse(fa("من iPhone دارم."))
        it = getcorpus._own_script(getcorpus._known("it", "x"))
        self.assertTrue(it("Perché è già così?"))
        self.assertFalse(it("Это кот."))

    def test_plan_says_the_extra_size(self):
        p = getcorpus.plan("fa", "en", probe=False)
        self.assertTrue(p["solo"] and p["solo_measured"], p)
        self.assertEqual(p["kept"], getcorpus.MEASURED[("fa", "en")][1] + p["solo"])
        sizes = {"jpn-eng_links.tsv.bz2": 1_000_000, "jpn_sentences_detailed.tsv.bz2": 2_000_000,
                 "eng_sentences_detailed.tsv.bz2": 35_000_000}
        with patch.object(download, "probe", side_effect=lambda u, *a, **k: sizes.get(u.rsplit("/", 1)[-1])):
            p = getcorpus.plan("ja", "en")
        self.assertEqual((p["solo"], p["solo_measured"]), (int(getcorpus.SOLO_PER_BYTE * 2_000_000), False),
                         "an unmeasured pair: estimated from the language's own export")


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
        first, done = threading.Event(), threading.Event()

        def kept_alive():
            said.append(corpus.about("it", "en")["built"])
            first.set()
            ask.wait(10)
            said.append(corpus.about("it", "en")["built"])
            done.set()
        t = threading.Thread(target=kept_alive, daemon=True)
        t.start()
        self.assertTrue(first.wait(10), "the kept-alive thread never read the corpus")   # a state, not a spin
        make("2026-12-09")
        self.assertEqual(corpus.about("it", "en")["built"], "2026-12-09")      # another thread sees it first
        ask.set()
        self.assertTrue(done.wait(10))
        t.join(10)
        self.assertEqual(said, ["2026-12-01", "2026-12-09"])


class Plan(Case):
    def test_a_measured_pivoted_pair_counts_its_middles_here(self):
        dl = os.path.join(self.dir, "_dl")
        os.makedirs(dl)
        with open(os.path.join(dl, "fra_sentences_detailed.tsv.bz2"), "wb") as f:
            f.write(b"x" * 1234)
        p = getcorpus.plan("fa", "en", probe=False)
        self.assertEqual(p["download"], getcorpus.MEASURED[("fa", "en")][0] + getcorpus.USER_LANGUAGES_BYTES)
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
        self.assertEqual(p["download"], sum(sizes.values()) + getcorpus.USER_LANGUAGES_BYTES)
        self.assertFalse(p["measured"])

    def test_an_unmeasured_big_pair_is_not_pivoted(self):
        with patch.object(download, "probe", return_value=1_000_000) as asked:
            p = getcorpus.plan("ar", "en")
        self.assertEqual(asked.call_count, 3)
        self.assertEqual(p["download"], 3_000_000 + getcorpus.USER_LANGUAGES_BYTES)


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
        self.assertFalse(corpus.has_solo("fa", "en"))
        self.assertEqual(corpus.format_of("fa", "en"), 1)
        self.assertIsNone(corpus.format_of("it", "en"))
        self.assertFalse(corpus.has_numbers("fa", "en"))
        self.assertFalse(corpus.has_pivots("fa", "en"))
        self.assertFalse(corpus.has_numbers("it", "en"), "and no corpus at all is no numbers")

    def test_look_up_still_reads_it(self):
        r = corpus.look_up("fa", "en", "باغ")
        self.assertEqual([p["dst"] for p in r["pairs"]], ["The garden is big."])
        self.assertEqual(corpus.df("fa", "en", "باغ"), 1)


if __name__ == "__main__":
    unittest.main()
