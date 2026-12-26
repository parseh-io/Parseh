# SPDX-License-Identifier: GPL-3.0-or-later
"""The practice pack of the Words door (lib/wordpack.py, docs/words.md).

    python3 -m unittest tests.test_wordpack

Fixtures of its own, made here in a temporary tree: small corpora in both
shapes (format 1, and format 2 with Tatoeba's numbers and the pivot tables),
small dictionaries (with and without the example and topic tables), an
ARASAAC folder, WordNet's tables and a video on the shelf.  Nothing is
downloaded, and nothing outside the temporary tree is read or written.
"""
import json
import os
import sqlite3
import sys
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
import books         # noqa: E402
import corpus        # noqa: E402
import download      # noqa: E402
import getanalysis   # noqa: E402
import getarasaac    # noqa: E402
import getsyn        # noqa: E402
import getsentmodel  # noqa: E402
import lookup        # noqa: E402
import analyzer  # noqa: E402
import wordpack      # noqa: E402
import wordsense     # noqa: E402
import wordstore     # noqa: E402
import writtensource  # noqa: E402
import ytpages       # noqa: E402

FILLER_IT = [
    ("Oggi il tempo è molto bello e caldo.", "Today the weather is very nice and warm."),
    ("Mio fratello lavora in una grande città.", "My brother works in a big city."),
    ("Domani andiamo al mare con gli amici.", "Tomorrow we go to the sea with friends."),
    ("La mia casa è vicina alla stazione centrale.", "My house is near the central station."),
    ("Lei legge un libro ogni sera prima di dormire.", "She reads a book every evening before sleeping."),
    ("Noi mangiamo sempre la pasta a pranzo.", "We always eat pasta at lunch."),
    ("Il treno parte alle otto di mattina.", "The train leaves at eight in the morning."),
    ("Loro hanno comprato una macchina nuova ieri.", "They bought a new car yesterday."),
]
# more, so that a word in a third of one word's translations is plainly rarer
# in the corpus as a whole, as it is in Tatoeba's hundreds of thousands
FILLER_IT += [("%s %s." % (a, b), "%s %s." % (c, d)) for a, c in (
    ("Mio cugino", "My cousin"), ("La ragazza", "The girl"), ("Il vecchio", "The old man"),
    ("Lo studente", "The student")) for b, d in (
    ("legge un libro in giardino", "reads a book in the garden"),
    ("mangia una mela in cucina", "eats an apple in the kitchen"),
    ("guarda la televisione ogni sera", "watches television every evening"),
    ("scrive una lettera alla nonna", "writes a letter to grandma"),
    ("ascolta la musica alla radio", "listens to music on the radio"),
    ("beve un caffè al bar", "drinks a coffee at the bar"))]


def make_corpus(path, code, rows, numbers=False, pivots=(), mid_by=True, solos=None):
    """A corpus as lib/getcorpus.py builds it.  `rows` [(src, dst)] or, with
    `numbers` (format 2), [(src, dst, src_no, dst_no, src_by, dst_by)].
    `pivots` [(src, dst, src_no, dst_no, via, mid, mid_no, routes)] make the
    pivot and ptok tables of docs/words.md; the middle's author is "carla",
    or, `mid_by` False, a pivot table built before it was kept.  `solos`
    (format 3) [(src, no, by, skill)] or dicts with the `solo` table's columns
    (coll, grp, ref, licence, credit, ana) are the sentences nobody
    translated; None makes a corpus of format 2, with no such table."""
    c = corpus.create(path)
    if solos is None:
        c.executescript("DROP TABLE IF EXISTS stok; DROP TABLE IF EXISTS solo; DROP TABLE IF EXISTS coll;")
    for r in solos or ():
        r = r if isinstance(r, dict) else dict(zip(("src", "src_no", "src_by", "skill"), r))
        r = dict({"coll": "tatoeba", "grp": 1, "ref": "solo:%s" % r.get("src_no"), "licence": "CC BY 2.0 FR",
                  "credit": "{}", "ana": "", "src_no": None, "src_by": None, "skill": None}, **r)
        sid = c.execute("INSERT INTO solo (src, coll, grp, ref, src_no, src_by, skill, licence, credit, ana) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)", tuple(r[k] for k in (
                            "src", "coll", "grp", "ref", "src_no", "src_by", "skill", "licence", "credit",
                            "ana"))).lastrowid
        c.executemany("INSERT INTO stok VALUES (?,?)",
                      [(w, sid) for w in dict.fromkeys(corpus.words_of(code, r["src"]))])
    # corpus.create makes today's format (2: numbers and the pivot tables);
    # a fixture of an older corpus takes away what that one did not have.
    if not numbers:
        for col in ("src_no", "dst_no", "src_by", "dst_by"):
            c.execute("ALTER TABLE pair DROP COLUMN %s" % col)
    if not pivots:
        c.executescript("DROP TABLE IF EXISTS ptok; DROP TABLE IF EXISTS pivot;")
    elif not mid_by:
        c.execute("ALTER TABLE pivot DROP COLUMN mid_by")
    df = {}
    for r in rows:
        if numbers:
            pid = c.execute("INSERT INTO pair (src, dst, src_no, dst_no, src_by, dst_by) "
                            "VALUES (?,?,?,?,?,?)", r).lastrowid
        else:
            pid = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", r[:2]).lastrowid
        words = corpus.words_of(code, r[0])
        c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)", [(w, pid) for w in words])
        for w in words:
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    if pivots:
        for src, dst, sno, dno, via, mid, mno, routes in pivots:
            pid = c.execute("INSERT INTO pivot (src, dst, src_no, dst_no, src_by, dst_by, via, "
                            "mid, mid_no, routes) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (src, dst, sno, dno, "ann", "bob", via, mid, mno, routes)).lastrowid
            if mid_by:
                c.execute("UPDATE pivot SET mid_by = 'carla' WHERE id = ?", (pid,))
            c.executemany("INSERT INTO ptok VALUES (?,?)",
                          [(w, pid) for w in corpus.words_of(code, src)])
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                  [("pairs", str(len(rows))), ("built", "2026-12-01"), ("source", "a fixture")])
    c.commit()
    c.close()


def make_dict(path, entries, examples=None, topics=None, meta=None):
    """A dictionary as lib/getdict.py builds it: entries [(id, headword, pos,
    senses (one per line), [forms])]; `examples` [(entry_id, sense, text,
    trans, ref)] and `topics` [(entry_id, sense, topic)] make the a0.8.0
    tables, absent otherwise."""
    c = lookup.create(path)
    # lookup.create makes a0.8.0's example and topic tables; an older
    # dictionary (examples/topics None) had neither.
    if examples is None:
        c.execute("DROP TABLE IF EXISTS example")
    if topics is None:
        c.execute("DROP TABLE IF EXISTS topic")
    for eid, head, pos, sense, forms in entries:
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)",
                  (eid, head, pos, sense))
        for f in [head] + list(forms):
            c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (f, eid))
    if examples is not None:
        c.executemany("INSERT INTO example VALUES (?,?,?,?,?)", examples)
    if topics is not None:
        c.executemany("INSERT INTO topic VALUES (?,?,?)", topics)
    for k, v in dict({"licence": "CC BY-SA 4.0", "built": "2026-11-30"}, **(meta or {})).items():
        c.execute("INSERT INTO meta VALUES (?,?)", (k, v))
    c.commit()
    c.close()


# the meanings as a0.8.2's sorter kept them (fixes.md 1 holds the new rules: tests/test_words_fixes_build.py)
OLD_SORTER = patch.multiple(wordsense, RULE_SORT_HIGHLIGHT=False, RULE_SORT_DICTIONARY_ONLY=False,
                            RULE_SORT_NOT_COMMON=False)


class Tree(unittest.TestCase):
    """A temporary Parseh tree every module is pointed at, with NO ANALYZER AND NO SENTENCE MODEL in it, whatever the
    computer running the tests has installed: the analyzer's backends are none (analyzer.reset(()), put back after the
    test), the analyzers' folder (lib/getanalysis.py FOLDER, through which the Arabic vocaliser is reached) and the
    sentence model's folder (lib/getsentmodel.py FOLDER) are the tree's own, empty.  A test that wants
    either brings its own stand-in (FakeAnalyzer, wordpack.build's sentence_model).  Without this, on a computer with
    the analyzer installed every build of this module took the analyzer's path, and with the sentence model installed
    the second of two builds kept the first's links and scores (NoAnalyzer's meta: "links": 44, "links_kept": 0
    against "links": 0, "links_kept": 44)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-wordpack-")
        self.addCleanup(self.tmp.cleanup)        # even when setUp or tearDown fails part-way
        t = self.tmp.name
        self.dirs = {k: os.path.join(t, k) for k in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words",
                                                           "written")}
        for d in self.dirs.values():
            os.makedirs(d)
        self.patches = [patch.object(corpus, "CORPUS_DIR", self.dirs["corpus"]),
                        patch.object(wordpack, "CORPUS_DIR", self.dirs["corpus"]),
                        patch.object(lookup, "DICT_DIR", self.dirs["dict"]),
                        patch.object(getarasaac, "ARASAAC_DIR", self.dirs["arasaac"]),
                        patch.object(getsyn, "MT_DIR", self.dirs["mt"]),
                        patch.object(books, "BOOKS_DIR", self.dirs["books"]),
                        patch.object(ytpages, "VIDEOS", self.dirs["videos"]),
                        # the build reads the pair's choice of books and videos (a0.8.3): this tree's, never the checkout's
                        patch.object(wordstore, "WORDS_DIR", self.dirs["words"]),
                        # no sentence model, whatever is installed beside the checkout: an absent folder
                        patch.object(getsentmodel, "FOLDER", os.path.join(t, "sentmodel")),
                        # the analyzers' folder too: the Arabic vocaliser (lib/glosssound.py _vocalise) is reached
                        # through it, not through analyzer's backends, and where it is installed it read every word
                        # of test_an_arabic_pack_differs_only_by_the_analyzer_s_readings' "without" build
                        patch.object(getanalysis, "FOLDER", os.path.join(t, "analysis")),
                        # the written database (lib/writtensource.py, a0.8.7): the tree's own folder, empty unless a
                        # test writes a file there; the shipped files would otherwise be read by every Persian build
                        patch.object(writtensource, "SHIPPED", self.dirs["written"])]
        for p in self.patches:
            p.start()
        self.analyzer_before = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)
        self.analyzer_put_back_after()
        analyzer.reset(())              # no analyzer, whatever is installed beside the checkout

    def analyzer_put_back_after(self):
        """The analyzer's backends as they are now, put back when the test ends: a later test in this
        process that expects the default backends finds them (reset() alone would leave none, and the
        defaults marked as loaded)."""
        was = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)

        def put_back():
            with analyzer._LOCK:
                analyzer._BACKENDS.clear()
                analyzer._BACKENDS.update(was[0])
                analyzer._defaults_loaded = was[1]
            analyzer.clear_cache()
        self.addCleanup(put_back)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def corpus(self, code, gloss, rows, **kw):
        make_corpus(corpus.path_for(code, gloss), code, rows, **kw)

    def dictionary(self, code, entries, **kw):
        make_dict(lookup.path_for(code), entries, **kw)

    def build(self, code="it", gloss="en", **kw):
        wordpack.build(code, gloss, say=lambda *_a: None, **kw)
        c = wordpack.open(code, gloss)
        self.addCleanup(c.close)
        return c

    def sents(self, c, key):
        return [dict(r) for r in c.execute("SELECT * FROM sent WHERE key = ? ORDER BY id", (key,))]


PIANO_PLAN = [
    ("Il nostro piano per domani è molto semplice.", "Our plan for tomorrow is very simple."),
    ("Lui ha un piano segreto per la festa.", "He has a secret plan for the party."),
    ("Questo piano non funzionerà mai, credimi.", "This plan will never work, believe me."),
    ("Abbiamo bisogno di un piano migliore adesso.", "We need a better plan now."),
]
PIANO_FLOOR = [
    ("Abito al terzo piano di questo palazzo.", "I live on the third floor of this building."),
    ("Il suo ufficio è al primo piano, vero?", "His office is on the first floor, right?"),
    ("Siamo saliti fino all'ultimo piano a piedi.", "We climbed to the top floor on foot."),
    ("Il bagno è al piano di sopra, a destra.", "The bathroom is on the upper floor, on the right."),
]


class Sentences(Tree):
    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)     # (fixes.md 9 off: the caps are tested)
    def test_senses_split_by_translation_with_the_word_as_written(self):
        self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
        c = self.build()
        trans = {r["trans"]: dict(r) for r in c.execute("SELECT * FROM trans WHERE key='piano'")}
        self.assertEqual(set(trans), {"plan", "floor"}, trans)
        self.assertEqual((trans["plan"]["split"], trans["floor"]["split"]), (1, 1))
        self.assertEqual(trans["plan"]["dict_sense"], -1)     # no dictionary: corpus-led
        got = self.sents(c, "piano")
        self.assertEqual(len(got), 8)
        for s in got:
            self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], s["form"])
            self.assertEqual(s["form"], "piano")
            self.assertIn(s["hit"], s["dst"])
            self.assertEqual(s["source"], 1)
            self.assertTrue(s["ref"].startswith("text:"))       # format 1: no numbers
            self.assertEqual(json.loads(s["origin"])["source"], "tatoeba")
            others = json.loads(s["others"])
            self.assertNotIn("piano", others)
        floor = [s for s in got if s["trans"] == "floor"]
        self.assertEqual(len(floor), 4)
        a = wordpack.about("it", "en")
        self.assertFalse(a["has"]["numbers"])
        self.assertEqual(a["has"]["senses_by"], "corpus")

    def test_format_2_refs_name_the_tatoeba_numbers_and_authors(self):
        rows = [(s, d, 100 + i, 900 + i, "giulia", "" if i % 2 else "tom")
                for i, (s, d) in enumerate(PIANO_PLAN + FILLER_IT)]
        self.corpus("it", "en", rows, numbers=True)
        c = self.build()
        s = self.sents(c, "piano")[0]
        self.assertRegex(s["ref"], r"^tatoeba:1\d\d-9\d\d$")
        o = json.loads(s["origin"])
        self.assertEqual(o["licence"], "CC BY 2.0 FR")
        self.assertEqual(o["tatoeba"][0]["by"], "giulia")
        self.assertEqual(o["tatoeba"][0]["lang"], "it")
        self.assertEqual(o["tatoeba"][1]["lang"], "en")
        self.assertTrue(wordpack.about("it", "en")["has"]["numbers"])

    def test_every_human_translation_of_a_kept_sentence(self):
        # a0.8.0 review, point 12: the full sentence (form 4) is "compared with every known human
        # translation" -- the corpus's other sentences linked to the same gloss sentence travel in the pack
        dst = PIANO_PLAN[0][1]
        other = "Per domani il progetto è molto semplice."
        many = [("Frase numero %d per un altro piano qui." % i, "Too many.") for i in range(wordpack.ALT_MAX + 5)]
        self.corpus("it", "en", PIANO_PLAN + [(other, dst), (PIANO_PLAN[0][0], dst)] + FILLER_IT + many)
        c = self.build()
        alts = [r[0] for r in c.execute("SELECT src FROM alt WHERE dst = ? ORDER BY rowid", (dst,))]
        self.assertEqual(alts, [PIANO_PLAN[0][0], other])          # deduplicated, as written
        # a gloss sentence translated once has nothing to add
        self.assertEqual(c.execute("SELECT COUNT(*) FROM alt WHERE dst = ?", (PIANO_PLAN[1][1],)).fetchone()[0], 0)
        for (n,) in c.execute("SELECT COUNT(*) FROM alt GROUP BY dst"):
            self.assertLessEqual(n, wordpack.ALT_MAX)
        self.assertEqual(wordpack.about("it", "en")["has"]["alternatives"],
                         c.execute("SELECT COUNT(*) FROM alt").fetchone()[0])

    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)     # (fixes.md 9 off: the caps are tested)
    def test_near_duplicates_and_the_cap_of_five(self):
        rows = list(PIANO_PLAN)
        rows.append(("Il nostro piano per domani è molto semplice!", "Our plan for tomorrow is very simple!"))
        rows += [("Il piano numero %s non era buono per noi." % n, "Plan number %s was not good for us." % n)
                 for n in ("uno", "due", "tre", "quattro")]
        self.corpus("it", "en", rows + FILLER_IT)
        c = self.build()
        got = self.sents(c, "piano")
        self.assertEqual(len([s for s in got if s["trans"] == "plan"]), wordpack.KEEP_PER_SENSE)
        srcs = [s["src"].rstrip(".!") for s in got]
        self.assertEqual(len(srcs), len(set(srcs)), srcs)

    def test_the_pool_holds_each_sentence_once_whatever_its_translations(self):
        # brief 1.1: the corpus holds one row per translation, and one sentence may have many (tu, Lei,
        # voi...).  Its rows, all of one score, filled the word's pool and `choose` kept one of them:
        # en-it's *ever* had 3,960 sentences in the corpus and 2 in the pack
        many = ("Il piano è semplice e lo sappiamo.",)
        copies = [(many[0], "Variant %d: the plan is simple and we know it." % i)
                  for i in range(wordpack.POOL + 8)]
        self.corpus("it", "en", copies + PIANO_PLAN + FILLER_IT)
        c = self.build()
        srcs = [s["src"] for s in self.sents(c, "piano")]
        self.assertEqual(len(srcs), 5, srcs)
        self.assertIn(many[0], srcs)
        self.assertEqual(sorted(set(srcs) - set(many)), sorted(x[0] for x in PIANO_PLAN))

    def test_the_pool_holds_each_sentence_once_in_the_other_direction_too(self):
        # brief 1.1, "check the other direction too": English learned, one English sentence with many Italian
        # translations (tu, Lei, voi, masculine, feminine), as en-it's "Have you ever climbed Mt. Fuji?"
        many = "Our plan is simple and we know it."
        copies = [(many, "Variante %d: il nostro piano è semplice e lo sappiamo." % i)
                  for i in range(wordpack.POOL + 8)]
        plan = [(e, i) for i, e in PIANO_PLAN]
        self.corpus("en", "it", copies + plan + [(e, i) for i, e in FILLER_IT])
        c = self.build("en", "it")
        srcs = [s["src"] for s in self.sents(c, "plan")]
        self.assertEqual(len(srcs), 5, srcs)
        self.assertEqual(srcs.count(many), 1, srcs)
        self.assertEqual(sorted(set(srcs) - {many}), sorted(e for e, _i in plan))

    def test_the_pool_takes_a_sentence_once_and_keeps_it_when_it_is_pushed_out(self):
        # push(): a copy of a sentence already in the pool is turned away; one pushed out of the
        # pool may come back
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.why = None
        w = wordpack._Word("piano", "piano")
        with patch.object(wordpack, "POOL", 2):
            b.push(w, (-1.0, 1, 0, 7, "A", "piano", ()))
            b.push(w, (-1.0, 2, 0, 7, "A", "piano", ()))      # the same sentence, translated again
            b.push(w, (-2.0, 3, 0, 7, "B", "piano", ()))
            self.assertEqual(sorted(x[4] for x in w.pool), ["A", "B"])
            b.push(w, (-0.5, 4, 0, 7, "C", "piano", ()))      # better: B goes out
            self.assertEqual(sorted(x[4] for x in w.pool), ["A", "C"])
            self.assertEqual(w.in_pool, {"A", "C"})
            b.push(w, (-3.0, 5, 0, 7, "D", "piano", ()))      # worse than both: never in
            self.assertEqual(w.in_pool, {"A", "C"})

    def test_a_sentence_one_word_longer_is_a_near_duplicate(self):
        # a0.8.0 review: "near-duplicate" caught only the same set of words
        rows = PIANO_PLAN + [("Il nostro piano per domani è davvero semplice.",
                              "Our plan for tomorrow is really simple.")]
        self.corpus("it", "en", rows + FILLER_IT)
        c = self.build()
        srcs = [s["src"] for s in self.sents(c, "piano")]
        self.assertEqual(sum(1 for x in srcs if x.startswith("Il nostro piano per domani")), 1, srcs)
        self.assertEqual(len(srcs), 4, srcs)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_sentence_whose_rarest_word_it_is_comes_first(self):
        # a0.8.0 review: the word being taught is the rarest of its sentence where the sentences allow
        a = ("Il gatto vede il topo nel giardino.", "The cat sees the mouse in the garden.")
        b = ("Il gatto dorme nel giardino della nonna.", "The cat sleeps in grandma's garden.")
        self.corpus("it", "en", [a, b] + FILLER_IT)
        common = []
        for src, _d in [a] + FILLER_IT + [b]:
            common += [w for w in corpus.words_of("it", src) if w not in common and w not in ("gatto", "topo")]
        with open(os.path.join(self.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(common + ["gatto", "topo"]) + "\n")
        c = self.build()
        self.assertEqual([s["src"] for s in self.sents(c, "gatto")], [b[0], a[0]])
        self.assertEqual([s["src"] for s in self.sents(c, "topo")], [a[0]])

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)    # (fixes.md 9: its level-1 sentences are long)
    def test_short_sentences_only_to_reach_three(self):
        rows = [("Il piano è pronto.", "The plan is ready."),
                ("Ecco il piano.", "Here is the plan."),
                ("Un piano molto buono davvero.", "A really good plan."),
                ("Il piano di Marta per domani è molto semplice.", "Marta's plan for tomorrow is very simple.")]
        self.corpus("it", "en", rows + FILLER_IT)
        c = self.build()
        got = self.sents(c, "piano")
        self.assertEqual(len(got), 3, [s["src"] for s in got])
        self.assertEqual(got[0]["words"], 9)                      # the long one first
        self.assertTrue(all(s["words"] >= wordpack.SENT_SHORT_WORDS for s in got))
        self.assertNotIn("Ecco il piano.", [s["src"] for s in got])   # 3 words: never

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_word_is_taught_only_in_its_own_band(self):
        rare = ("Il piano di Tom prevede uno zeppelin argentato.",
                "Tom's plan includes a silver zeppelin.")
        self.corpus("it", "en", PIANO_PLAN + [rare] + FILLER_IT)
        # every word of the corpus but the four of the rare sentence's own is
        # common (level 1); those four rank after, one level each
        common = []
        for s, _d in PIANO_PLAN + FILLER_IT:
            common += [w for w in corpus.words_of("it", s) if w not in common]
        with open(os.path.join(self.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(common) + "\n")
        n = len(common)
        with patch.object(wordpack, "BAND_EDGES", (n, n + 1, n + 2, n + 3, n + 4)):
            c = self.build()
        piano = c.execute("SELECT level FROM word WHERE key='piano'").fetchone()[0]
        zep = c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0]
        self.assertLess(piano, zep)
        self.assertNotIn(rare[0], [s["src"] for s in self.sents(c, "piano")])
        self.assertEqual([s["src"] for s in self.sents(c, "zeppelin")], [rare[0]])
        self.assertEqual(self.sents(c, "zeppelin")[0]["level"], zep)

    def common_list(self, rows, but=()):
        """A frequency list of every word of `rows` but `but`, in order: those are level 1 under
        the BAND_EDGES the caller patches, and every other word ranks after them."""
        common = []
        for src, _d in rows:
            common += [w for w in corpus.words_of("it", src) if w not in common and w not in but]
        with open(os.path.join(self.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(common) + "\n")
        return len(common)

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_one_harder_word_lets_a_sentence_serve_a_commoner_word_glossed(self):
        # A5: a sentence with ONE word harder than piano's band serves piano, after piano's own-band
        # sentences, and says which word to gloss, where, and with the meaning the pack gives it;
        # two harder words, or one the pack has no meaning for, keep it out as before
        own = PIANO_PLAN[:2]
        one = [("Il piano per lo zeppelin è pronto oggi.", "The plan for the zeppelin is ready today."),
               ("Abbiamo un piano nuovo per lo zeppelin.", "We have a new plan for the zeppelin."),
               ("Lui ha un piano: lo zeppelin parte domani.", "He has a plan: the zeppelin leaves tomorrow.")]
        zep = [("Lo zeppelin vola sopra la città oggi.", "The zeppelin flies over the city today."),
               ("Mio fratello guarda lo zeppelin ogni sera.", "My brother watches the zeppelin every evening."),
               ("Domani lo zeppelin parte alle otto.", "Tomorrow the zeppelin leaves at eight.")]
        two = ("Il piano dello zeppelin argentato è pronto.", "The silver zeppelin's plan is ready.")
        bare = ("Il nostro piano è molto bizzarro oggi.", "Our plan is very odd today.")
        rows = own + one + zep + [two, bare] + FILLER_IT
        self.corpus("it", "en", rows)
        n = self.common_list(rows, but=("zeppelin", "argentato", "bizzarro", "dello"))
        with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
            c = self.build()
        self.assertEqual(c.execute("SELECT level FROM word WHERE key='piano'").fetchone()[0], 1)
        self.assertEqual(c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0], 2)
        got = self.sents(c, "piano")
        srcs = [x["src"] for x in got]
        self.assertEqual(sorted(srcs[:2]), sorted(x[0] for x in own))      # its own band's first
        self.assertEqual(sorted(srcs[2:]), sorted(x[0] for x in one))
        self.assertNotIn(two[0], srcs)                       # two harder words
        self.assertNotIn(bare[0], srcs)                      # bizzarro has no meaning in the pack
        self.assertEqual([x["help"] for x in got[:2]], ["", ""])
        for x in got[2:]:
            h = json.loads(x["help"])
            self.assertEqual(len(h), 1)
            self.assertEqual(h[0]["key"], "zeppelin")
            self.assertEqual(x["src"][h[0]["at"]:h[0]["at"] + h[0]["len"]], "zeppelin")
            self.assertEqual(h[0]["gloss"], "zeppelin")
        self.assertEqual(c.execute("SELECT nsent FROM word WHERE key='piano'").fetchone()[0], 5)
        # (every common word of those sentences may take them the same way: the count is the pack's)
        self.assertEqual(wordpack.about("it", "en")["has"]["helped"],
                         c.execute("SELECT COUNT(*) FROM sent WHERE help != ''").fetchone()[0])
        # bizzarro (in one sentence: no translation of its own to come) is known for no help before
        # the sentences are chosen, so its sentence takes no place of piano's and none is dropped after
        self.assertEqual(wordpack.about("it", "en")["has"]["help_dropped"], 0)
        # zeppelin's own sentences need no help
        self.assertTrue(all(x["help"] == "" for x in self.sents(c, "zeppelin")))

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_second_harder_word_only_for_a_word_short_of_three(self):
        # brief 1.4 (the owner, 2026-12-04): a sentence with two harder words serves a word every other
        # sentence leaves short of three, after them, both words glossed on a tap; a word with three
        # takes none
        own = PIANO_PLAN[:1]
        one = [("Il piano per lo zeppelin è pronto oggi.", "The plan for the zeppelin is ready today.")]
        two = [("Il piano dello zeppelin argentato è pronto.", "The silver zeppelin's plan is ready."),
               ("Abbiamo un piano per lo zeppelin argentato.", "We have a plan for the silver zeppelin.")]
        zep = [("Lo zeppelin vola sopra la città oggi.", "The zeppelin flies over the city today."),
               ("Mio fratello guarda lo zeppelin ogni sera.", "My brother watches the zeppelin every evening."),
               ("Domani lo zeppelin parte alle otto.", "Tomorrow the zeppelin leaves at eight.")]
        arg = [("Il vecchio treno argentato parte domani.", "The old silver train leaves tomorrow."),
               ("Lei ha comprato una macchina argentata ieri.", "She bought a silver car yesterday."),
               ("Mio cugino ha un orologio argentato nuovo.", "My cousin has a new silver watch.")]
        # gatto: three of its own band, and a sentence with two harder words it never needs
        gatto = [("Il gatto dorme sempre sul divano.", "The cat always sleeps on the sofa."),
                 ("Mio fratello ha un gatto nero.", "My brother has a black cat."),
                 ("La ragazza guarda il gatto in giardino.", "The girl watches the cat in the garden."),
                 ("Il gatto guarda lo zeppelin argentato.", "The cat watches the silver zeppelin.")]
        rows = own + one + two + zep + arg + gatto + FILLER_IT
        self.corpus("it", "en", rows)
        n = self.common_list(rows, but=("zeppelin", "argentato", "argentata"))
        with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
            c = self.build()
        got = self.sents(c, "piano")
        srcs = [x["src"] for x in got]
        self.assertEqual(srcs[:2], [own[0][0], one[0][0]], srcs)
        # (with no dictionary a harder word's meaning is a guess until its own translation is read,
        # and a guessed help does not count towards three: both are taken)
        self.assertEqual(sorted(srcs[2:]), sorted(x[0] for x in two))
        for x in got[2:]:
            h = json.loads(x["help"])
            self.assertEqual(sorted(y["key"] for y in h), ["argentato", "zeppelin"])
            self.assertEqual(sorted(y["gloss"] for y in h), ["silver", "zeppelin"], h)
        self.assertEqual(sorted(x["src"] for x in self.sents(c, "gatto")), sorted(x[0] for x in gatto[:3]))
        # turned off, piano keeps two
        with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)), \
                patch.object(wordpack, "HELP_FALLBACK", 1):
            c = self.build()
        self.assertEqual([x["src"] for x in self.sents(c, "piano")], srcs[:2])

    def test_without_the_allowance_a_commoner_word_keeps_only_its_band(self):
        own = PIANO_PLAN[:2]
        one = [("Il piano per lo zeppelin è pronto oggi.", "The plan for the zeppelin is ready today.")]
        rows = own + one + FILLER_IT
        self.corpus("it", "en", rows)
        n = self.common_list(rows, but=("zeppelin",))
        with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)), \
                patch.object(wordpack, "HELP_WORDS", 0):
            c = self.build()
        self.assertNotIn(one[0][0], [x["src"] for x in self.sents(c, "piano")])

    def test_sentence_lengths_come_from_the_corpus(self):
        # A4: a corpus whose sentences are long prefers long ones; Italian's 6-15 is not every
        # language's.  Its range is in the pack's meta and about()
        long_ = [("%s %s e poi %s." % (a, b, b2), "%s %s and then %s." % (c_, d, d2))
                 for a, c_ in (("Mio cugino", "My cousin"), ("La ragazza", "The girl"),
                               ("Il vecchio", "The old man"), ("Lo studente", "The student"))
                 for (b, d), (b2, d2) in zip(
                     (("legge un libro in giardino", "reads a book in the garden"),
                      ("mangia una mela in cucina", "eats an apple in the kitchen"),
                      ("guarda la televisione ogni sera", "watches television every evening")),
                     (("scrive una lettera alla nonna", "writes a letter to grandma"),
                      ("ascolta la musica alla radio", "listens to music on the radio"),
                      ("beve un caffè al bar", "drinks a coffee at the bar")))]
        seventeen = ("Il piano di mio cugino per domani sera è molto semplice ma forse non funziona mai bene.",
                     "My cousin's plan for tomorrow evening is very simple but perhaps never works well.")
        self.assertEqual(len(corpus.words_of("it", seventeen[0])), 17)
        rows = PIANO_PLAN + [seventeen] + long_ * 3
        self.corpus("it", "en", rows)
        with patch.object(wordpack, "LENGTH_MIN_PAIRS", 10):
            c = self.build()
        lens = wordpack.about("it", "en")["lengths"]
        self.assertEqual(lens["by"], "corpus")
        self.assertGreaterEqual(lens["max"], 17)
        self.assertGreater(lens["min"], wordpack.SENT_MIN_WORDS)
        self.assertIn(seventeen[0], [x["src"] for x in self.sents(c, "piano")])
        # a small corpus keeps Italian's own
        self.corpus("it", "en", rows)
        c = self.build()
        self.assertEqual(wordpack.about("it", "en")["lengths"]["by"], "default")
        self.assertNotIn(seventeen[0], [x["src"] for x in self.sents(c, "piano")])

    def test_lengths_from_shares(self):
        # Italian-English's own shape gives back its 4, 6-15 (the shares were measured on it)
        it = {1: 5, 2: 43, 3: 122, 4: 190, 5: 210, 6: 171, 7: 114, 8: 64, 9: 35, 10: 18, 11: 10,
              12: 6, 13: 3, 14: 2, 15: 2, 16: 5}
        got = wordpack.lengths_from({k: v * 100 for k, v in it.items()})
        self.assertEqual((got["short"], got["min"], got["max"], got["mid"]), (4, 6, 15, [7, 10]))
        # the same sentences said in one word fewer: every cut one lower
        tr = {k - 1: v * 100 for k, v in it.items() if k > 1}
        tr[1] += 500
        got = wordpack.lengths_from(tr)
        self.assertEqual((got["short"], got["min"], got["max"]), (3, 5, 15))   # (15: the ceiling's floor)
        # never under the floor, and too few pairs to say anything: Italian's
        self.assertGreaterEqual(wordpack.lengths_from({1: 900, 2: 900, 3: 200, 4: 100})["short"],
                                wordpack.LENGTH_FLOOR)
        self.assertEqual(wordpack.lengths_from({8: 100})["by"], "default")

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_names_written_with_a_capital_are_not_words(self):
        rows = [("Ieri %s è andato al mercato con sua madre." % "Marco", "Yesterday Marco went to the market with his mother."),
                ("Domani anche Marco viene alla festa da noi.", "Tomorrow Marco is coming to the party too."),
                ("Penso che Marco sia molto stanco stasera.", "I think Marco is very tired tonight."),
                ("Non ho mai visto Marco così felice prima.", "I have never seen Marco so happy before.")]
        self.corpus("it", "en", rows + FILLER_IT)
        c = self.build()
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key='marco'").fetchone())
        self.assertIsNotNone(c.execute("SELECT 1 FROM word WHERE key='madre'").fetchone())

    def test_cancel_keeps_the_pack_that_was_there(self):
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT)
        self.build()
        before = os.path.getsize(wordpack.path_for("it", "en"))
        seen = []
        with self.assertRaises(download.Cancelled):
            wordpack.build("it", "en", say=lambda *_a: None,
                           progress=lambda d, t, p: seen.append((d, t, p)), cancel=lambda: True)
        self.assertEqual(os.path.getsize(wordpack.path_for("it", "en")), before)
        self.assertFalse(os.path.exists(wordpack.path_for("it", "en") + ".part"))
        seen = []
        wordpack.build("it", "en", say=lambda *_a: None, progress=lambda d, t, p: seen.append((d, t, p)))
        self.assertEqual(seen[-1][0], seen[-1][1])                # the bar ends full

    def test_about_open_and_bands(self):
        self.assertEqual(wordpack.about("it", "en"), {})
        self.assertIsNone(wordpack.open("it", "en"))
        self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
        self.build()
        a = wordpack.about("it", "en")
        self.assertEqual(a["format"], str(wordpack.PACK_FORMAT))
        self.assertEqual(a["lang"], "it")
        self.assertEqual(a["corpus_built"], "2026-12-01")
        self.assertEqual([b["level"] for b in a["bands"]], list(range(1, 7)))
        b1 = a["bands"][0]
        self.assertGreater(b1["words"], 10)
        self.assertFalse(b1["ready"])                 # fewer than BAND_MIN_WORDS words
        # workstream 4 (a thin pair says so) reads these: per level the words and those with 3 sentences or more
        db = sqlite3.connect(wordpack.path_for("it", "en"))
        for b in a["bands"]:
            self.assertEqual((b["words"], b["usable"]), db.execute(
                "SELECT COUNT(*), COALESCE(SUM(nsent >= 3), 0) FROM word WHERE level = ?", (b["level"],)).fetchone())
        db.close()
        with patch.object(wordpack, "BAND_MIN_WORDS", 1):
            self.build()
        self.assertTrue(wordpack.about("it", "en")["bands"][0]["ready"])

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_frequency_list_sets_the_rank(self):
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT)
        # a list holds the corpus's words, as a real one does (FREQ_COVER: a list of other words is left unused)
        cc = sqlite3.connect(corpus.path_for("it", "en"))
        rest = [w for (w,) in cc.execute("SELECT word FROM df WHERE word != 'macchina' ORDER BY n DESC, word")]
        cc.close()
        with open(os.path.join(self.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
            f.write("macchina\nil\n" + "".join(w + "\n" for w in rest))
        c = self.build()
        self.assertEqual(c.execute("SELECT key FROM word WHERE rank = 1").fetchone()[0], "macchina")
        self.assertTrue(wordpack.about("it", "en")["has"]["frequency_list"])


ITALIAN_DICT = [
    (1, "cane", "noun", "dog, male dog\nhammer", ["cani"]),
    (2, "essere", "verb", "Used as a copula. to be\nto exist", ["sono", "è", "era"]),
    (3, "Tom", "name", "Tom (a name)", []),
    (4, "piano", "noun", "plan, project\nfloor, storey\npiano", ["piani"]),
    (5, "dare via", "verb", "to give away", ["diede via"]),
    (6, "dare", "verb", "to give", ["do", "dà", "diede"]),
    (7, "via", "adv", "away, off", []),
    (8, "sonare", "verb", "obsolete form of suonare", ["sono"]),
]
CANE = [
    ("Il cane di Tom dorme sempre sul divano.", "Tom's dog always sleeps on the sofa."),
    ("I cani del vicino abbaiano tutta la notte.", "The neighbour's dogs bark all night."),
    ("Mio padre porta il cane al parco ogni giorno.", "My father takes the dog to the park every day."),
    ("Tom è un uomo molto gentile con tutti.", "Tom is a very kind man to everyone."),
    ("Tom ha dato via tutti i suoi vecchi libri.", "Tom gave away all his old books."),
    ("Lei ha dato via la sua bicicletta rossa ieri.", "She gave away her red bicycle yesterday."),
    ("Mio nonno diede via la sua casa al mare.", "My grandfather gave away his house by the sea."),
    ("Io sono molto stanco dopo il lavoro di oggi.", "I am very tired after today's work."),
]


class Traced(Tree):
    """The measure's hook (TRACE, tests/words_eval): each step that turns a sentence away names itself."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()

    def test_every_turned_away_sentence_is_counted_under_its_step(self):
        import collections
        rows = list(PIANO_PLAN)
        rows.append(("Il nostro piano per domani è molto semplice!", "Our plan for tomorrow is very simple!"))
        rows.append(("Piano.", "Plan."))                                             # too short
        self.corpus("it", "en", rows + FILLER_IT)
        wordpack.TRACE = collections.defaultdict(collections.Counter)
        self.build()
        why = wordpack.TRACE["piano"]
        self.assertGreaterEqual(why["length"], 1, dict(why))
        self.assertGreaterEqual(why["near-duplicate"] + why["same sentence again"], 1, dict(why))
        self.assertTrue(set(why) <= set(wordpack.STEPS), dict(why))

    def test_nothing_is_counted_without_a_measure(self):
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT)
        self.assertIsNone(wordpack.TRACE)
        self.build()
        self.assertIsNone(wordpack.TRACE)


class WithDictionary(Tree):
    def test_forms_under_headwords_names_and_unknown_words(self):
        self.corpus("it", "en", CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT)
        c = self.build()
        self.assertEqual(c.execute("SELECT key FROM form WHERE form='cani'").fetchone()[0], "cane")
        self.assertEqual(c.execute("SELECT key FROM form WHERE form='sono'").fetchone()[0], "essere")
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key='tom'").fetchone())
        # a word the dictionary does not know is no word of the pack
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key='divano'").fetchone())
        w = dict(c.execute("SELECT * FROM word WHERE key='cane'").fetchone())
        self.assertEqual((w["head"], w["pos"], w["gloss"]), ("cane", "noun", "dog, male dog"))
        e = dict(c.execute("SELECT * FROM word WHERE key='essere'").fetchone())
        self.assertEqual(e["gloss"], "to exist")                    # not the usage note
        forms = {s["form"] for s in self.sents(c, "cane")}
        self.assertEqual(forms, {"cane", "cani"})
        t = c.execute("SELECT trans, dict_sense FROM trans WHERE key='cane'").fetchall()
        self.assertEqual([tuple(x) for x in t], [("dog", 0)])
        # Tom is no harder than anything: a sentence with him still teaches
        self.assertIn("Il cane di Tom dorme sempre sul divano.",
                      [s["src"] for s in self.sents(c, "cane")])
        self.assertEqual(wordpack.about("it", "en")["has"]["senses_by"], "dictionary+corpus")

    def test_a_headword_of_several_words_found_where_it_stands_together(self):
        self.corpus("it", "en", CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT)
        c = self.build()
        w = c.execute("SELECT multi, head FROM word WHERE key='dare via'").fetchone()
        self.assertEqual(tuple(w), (1, "dare via"))
        got = self.sents(c, "dare via")
        self.assertEqual({s["form"] for s in got}, {"diede via"})
        s = got[0]
        self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], "diede via")
        self.assertNotIn("via", json.loads(s["others"]))

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_word_s_key_is_the_same_in_every_pair_of_its_language(self):
        # the specification, "A stable key, no pair id": a word's key is its folded headword, the same in
        # Italian in English and Italian in French, so its schedule follows it from one pair to the other
        self.corpus("it", "en", CANE + FILLER_IT)
        self.corpus("it", "fr", [(i, "Phrase %d." % n) for n, (i, _e) in enumerate(CANE + FILLER_IT)])
        self.dictionary("it", ITALIAN_DICT)
        en = {tuple(r) for r in self.build("it", "en").execute("SELECT key, head FROM word")}
        fr = {tuple(r) for r in self.build("it", "fr").execute("SELECT key, head FROM word")}
        self.assertTrue(en)
        self.assertEqual({k for k, _h in en}, {k for k, _h in fr})
        for k, head in en:
            self.assertEqual(k, head.lower())
            self.assertFalse(any(x in k for x in ("it-en", "it-fr", ":", "#")), k)

    def test_wiktionary_examples_when_the_gloss_is_english(self):
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT + CANE[:1])
        ex = [(1, 0, "Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.", "Q1"),
              (1, 0, "Cane", "Dog", "")]                                  # too short: not kept
        self.dictionary("it", ITALIAN_DICT, examples=ex, topics=[(1, 0, "mammals")])
        c = self.build()
        got = self.sents(c, "cane")
        self.assertEqual([s["source"] for s in got], [1, 2])          # Tatoeba first
        s = got[1]
        self.assertEqual((s["source"], s["ref"], s["whole"]), (2, "wiktionary:cane:0:0", 1))
        o = json.loads(s["origin"])
        self.assertEqual((o["source"], o["entry"], o["licence"]), ("wiktionary", "cane", "CC BY-SA 4.0"))
        self.assertEqual(s["trans"], "dog")
        self.assertIn(("mammals", "wiktionary"),
                      [tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='cane'")])
        has = wordpack.about("it", "en")["has"]
        self.assertTrue(has["examples"] and has["topics"])

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_no_examples_for_another_gloss_and_older_dictionaries(self):
        self.corpus("it", "fr", [("Il mio cane corre sempre dietro ai gatti.", "Mon chien court toujours après les chats.")])
        ex = [(1, 0, "Il mio cane dorme sempre sul divano.", "My dog always sleeps on the sofa.", "")]
        self.dictionary("it", ITALIAN_DICT, examples=ex)
        c = self.build("it", "fr")
        self.assertEqual([s["source"] for s in self.sents(c, "cane")], [1])
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='cane'").fetchone()[0], "")
        self.assertEqual(wordpack.about("it", "fr")["has"]["senses_by"], "corpus")
        # a0.8.0 review, point 8: the example table is installed, but no example was used
        self.assertEqual(wordpack.about("it", "fr")["has"]["used"]["examples"], 0)

    def test_a_pivot_is_kept_with_its_route_and_its_three_authors(self):
        # cane has no direct pair here, and essere three: what a pivot keeps (its route, the middle and the
        # three authors).  Which word reads pivots (1.2: one short of three, after its own) is held by the
        # test after this one
        piv = [("Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
                5, 7, "fra", "Mon chien court toujours après les chats.", 6, 2),
               ("Io sono molto stanco dopo il lavoro di ieri.", "I am very tired after yesterday's work.",
                8, 9, "fra", "Je suis très fatigué.", 10, 1)]
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT[:3] + CANE[-1:], pivots=piv)
        self.dictionary("it", ITALIAN_DICT)
        c = self.build()
        got = self.sents(c, "cane")
        self.assertEqual(len(got), 1)
        s = got[0]
        self.assertEqual((s["source"], s["whole"], s["ref"]), (4, 0, "pivot:5-6-7"))
        o = json.loads(s["origin"])
        self.assertEqual((o["via"], o["routes"]), ("fra", 2))
        self.assertEqual([x["lang"] for x in o["tatoeba"]], ["it", "fra", "en"])
        # a0.8.0 review, point 7: the middle sentence is credited to its author too
        self.assertEqual([x["by"] for x in o["tatoeba"]], ["ann", "carla", "bob"])
        # essere has three direct pairs: it reads no pivot (1.2), so its pivot is not taken
        self.assertGreaterEqual(len(self.sents(c, "essere")), 3)
        self.assertEqual({s["source"] for s in self.sents(c, "essere")}, {1})
        self.assertTrue(wordpack.about("it", "en")["has"]["pivots"])
        self.assertEqual(wordpack.about("it", "en")["has"]["used"]["pivots"], 1)


    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)     # (fixes.md 9 off: the caps are tested)
    def test_pivots_for_a_word_short_of_three_after_its_direct_pairs(self):
        # brief 1.2: pivoted pairs were read only for a word with no sentence at all (Persian used 970
        # of its corpus's 6,973).  Now a word the direct pairs leave short of three reads them, after
        # its own; one with three needs none; a pivot may hold the one harder word a direct pair may,
        # glossed on a tap
        direct = [CANE[0], CANE[2]]
        zep = [("Lo zeppelin vola sopra la città oggi.", "The zeppelin flies over the city today."),
               ("Mio fratello guarda lo zeppelin ogni sera.", "My brother watches the zeppelin every evening."),
               ("Domani lo zeppelin parte alle otto.", "Tomorrow the zeppelin leaves at eight.")]
        piv = [("Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
                5, 7, "fra", "Mon chien court toujours après les chats.", 6, 2),
               ("Il cane guarda lo zeppelin dalla finestra.", "The dog watches the zeppelin from the window.",
                8, 9, "fra", "Le chien regarde le zeppelin.", 10, 1),
               ("Il nostro piano per la festa è pronto.", "Our plan for the party is ready.",
                11, 12, "fra", "Notre plan pour la fête est prêt.", 13, 1)]
        rows = direct + PIANO_PLAN + zep + FILLER_IT
        self.corpus("it", "en", rows, pivots=piv)
        n = self.common_list(rows + [p[:2] for p in piv], but=("zeppelin",))
        with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
            c = self.build()
        self.assertEqual(c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0], 2)
        got = self.sents(c, "cane")
        self.assertEqual([x["source"] for x in got], [1, 1, 4, 4], [x["src"] for x in got])
        self.assertEqual(sorted(x["src"] for x in got[:2]), sorted(x[0] for x in direct))
        helped = [x for x in got if x["help"]]
        self.assertEqual([x["src"] for x in helped], [piv[1][0]])
        h = json.loads(helped[0]["help"])
        self.assertEqual([x["key"] for x in h], ["zeppelin"])
        self.assertTrue(h[0]["gloss"])
        self.assertEqual(helped[0]["level"], 1)
        # piano has four direct pairs: its pivot is not read
        self.assertEqual({x["source"] for x in self.sents(c, "piano")}, {1})

    def common_list(self, rows, but=()):
        return Sentences.common_list(self, rows, but)

    def test_a_pivot_table_without_the_middles_author_still_builds(self):
        # a corpus fetched before the middle's author was kept: never re-fetched behind the
        # learner's back; the middle is "author not known" (None), not "nobody named" ('')
        piv = [("Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
                5, 7, "fra", "Mon chien court toujours après les chats.", 6, 2)]
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT[:3], pivots=piv, mid_by=False)
        self.dictionary("it", ITALIAN_DICT)
        c = self.build()
        o = json.loads(self.sents(c, "cane")[0]["origin"])
        self.assertEqual([x["by"] for x in o["tatoeba"]], ["ann", None, "bob"])


class Trust(Tree):
    """The checks that keep a wrong translation out (2026-12-03, measured on the owner's
    Italian-English: docs/words.md "Translations the pack does not trust")."""

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_articles_and_grammatical_prepositions_are_left_out(self):
        rows = [("Il libro di Tom è senza copertina.", "Tom's book is without a cover."),
                ("Il gatto di Maria dorme senza paura.", "Maria's cat sleeps without fear."),
                ("Vado a casa di Luca senza ombrello.", "I go to Luca's house without an umbrella."),
                ("Il cane è sotto il tavolo di legno.", "The dog is under the wooden table."),
                ("La chiave è sotto il libro di Tom.", "The key is under Tom's book."),
                ("Il gatto dorme sotto il letto.", "The cat sleeps under the bed.")] + FILLER_IT
        self.corpus("it", "en", rows)
        self.dictionary("it", ITALIAN_DICT + [
            (20, "il", "article", "the", ["la", "lo"]), (21, "di", "prep", "of", []),
            (22, "senza", "prep", "without", []), (23, "sotto", "prep", "under, below", []),
            (24, "a", "prep", "to, at", []), (25, "a", "noun", "The name of the Latin script letter A/a.", [])])
        # in a fixture this small every word is among the commonest hundred, where a preposition
        # stays only on a content word's sense (GRAMMAR_RANK): the rank rule is off here, the rest on
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            c = self.build()
        # an article always goes; a preposition stays where its own line names the small word its sentences say
        # (the function-words brief, second round: the owner's aim reverses 2026-12-03 for these): a "to"
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key='il'").fetchone())
        got = [r[0] for r in c.execute("SELECT shown FROM trans WHERE key='a'")]
        self.assertEqual(got[:1], ["to"], got)
        for k, t in (("senza", "without"), ("sotto", "under")):
            self.assertEqual(c.execute("SELECT shown FROM trans WHERE key=?", (k,)).fetchone()[0], t)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_marked_sense_no_sentence_uses_is_no_gloss(self):
        rows = [("Gli zucchini sono verdi.", "Courgettes are green."),
                ("Mangio gli zucchini ogni giorno.", "I eat courgettes every day.")] + FILLER_IT + CANE
        self.corpus("it", "en", rows)
        e = ITALIAN_DICT + [(30, "zucchino", "noun", "German-speaking Swiss", ["zucchini"])]
        self.dictionary("it", e)
        import sqlite3
        d = sqlite3.connect(lookup.path_for("it"))
        d.execute("UPDATE entry SET sense_tags='Switzerland, colloquial, masculine' WHERE id=30")
        d.commit()
        d.close()
        c = self.build()
        row = c.execute("SELECT gloss FROM word WHERE key='zucchino'").fetchone()
        # the word stays (two sentences of its own), with no gloss: not the Swiss sense no sentence uses
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "")
        self.assertEqual([k for (k,) in c.execute("SELECT key FROM form WHERE form = 'zucchini'")], ["zucchino"])

    def test_an_expression_of_the_dictionary_owns_its_translation(self):
        # orologeria was taught as `time`: its sentences say "bomba a orologeria", a time bomb
        rows = [("C'è una bomba a orologeria nel treno.", "There's a time bomb on the train."),
                ("La polizia ha trovato una bomba a orologeria.", "The police found a time bomb."),
                ("Era una bomba a orologeria pronta a esplodere.", "It was a time bomb ready to explode."),
                ("Ho passato molto tempo in quella orologeria.", "I spent a lot of time in that watchmaker's.")]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [
            (50, "orologeria", "noun", "watchmaking\nwatchmaker's (shop or workshop)", []),
            (51, "bomba", "noun", "bomb", []),
            (52, "bomba a orologeria", "noun", "time bomb", [])])
        c = self.build()
        got = [r[0] for r in c.execute("SELECT shown FROM trans WHERE key='orologeria'")]
        self.assertNotIn("time", got)
        # shown as the dictionary writes it, bracket kept (two lines): the meanings brief's D (a0.8.5)
        self.assertIn("watchmaker's (shop or workshop)", got)

    def test_a_compound_has_its_base_words_meaning(self):
        rows = [("Voglio chiamarla domani mattina.", "I want to call her tomorrow morning."),
                ("Devo chiamarla subito.", "I have to call her right away."),
                ("Puoi chiamarla stasera?", "Can you call her tonight?")] + FILLER_IT + CANE
        self.corpus("it", "en", rows)
        self.dictionary("it", ITALIAN_DICT + [
            (40, "chiamare", "verb", "to call", []),
            (41, "chiamarla", "verb", "compound of the infinitive chiamare with la", [])])
        c = self.build()
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='chiamarla'").fetchone()[0], "to call")
        self.assertEqual(c.execute("SELECT shown FROM trans WHERE key='chiamarla'").fetchone()[0], "call")


class Aligned(Tree):
    """Word alignment (lib/wordalign.py): a word's translations come from the words of the
    translation aligned to it, not from everything the translation holds.  A fixture is far
    below ALIGN_MIN_PAIRS, so the threshold is lowered here; each test fails with it raised."""

    def build_aligned(self, on=True):
        # in a fixture this small every word is among the commonest hundred, whose own senses
        # sense_keys() leaves to their sentences (EXPLAIN_RANK): that rule is off here
        with patch.object(wordpack, "ALIGN_MIN_PAIRS", 0 if on else 10 ** 9), \
                patch.object(wordpack, "ALIGN_MIN_FREE_MB", 0), patch.object(wordpack, "EXPLAIN_RANK", 0):
            c = self.build()
        self.assertEqual(bool(wordpack.about("it", "en")["has"]["aligned"]), on)
        return c

    def trans(self, c, key):
        return [r[0] for r in c.execute("SELECT shown FROM trans WHERE key=? ORDER BY rowid", (key,))]

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_neighbours_word_is_not_the_words_translation(self):
        # novello's sentences are all about the beach, and none says the dictionary's "newly
        # made": `young` is novello's, `beach` spiaggia's
        rows = [("Il vino novello sulla spiaggia è buono.", "The young wine on the beach is good."),
                ("Bevo vino novello in spiaggia.", "I drink young wine at the beach."),
                ("Sulla spiaggia c'è vino novello.", "There is young wine on the beach."),
                ("Un vino novello e una spiaggia.", "A young wine and a beach.")]
        rows += [("La spiaggia è %s." % a, "The beach is %s." % b) for a, b in (
            ("bella", "beautiful"), ("grande", "big"), ("vuota", "empty"), ("calda", "hot"),
            ("piena", "full"), ("lontana", "far"))]
        rows += [("Il vino è %s." % a, "The wine is %s." % b) for a, b in (
            ("rosso", "red"), ("buono", "good"), ("caro", "expensive"), ("dolce", "sweet"))]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        # spiaggia is in no dictionary here: no other rule can give `beach` to it
        self.dictionary("it", ITALIAN_DICT + [(60, "novello", "adj", "newly made", []),
                                              (62, "vino", "noun", "wine", [])])
        got = self.trans(self.build_aligned(), "novello")
        self.assertIn("young", got)
        self.assertNotIn("beach", got)

    @patch.object(wordpack, "GLOSS_LEAD_RANK", 0)          # cognome ranks under 100 only in a fixture (4.1)
    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_translation_of_two_words_is_kept_whole(self):
        # cognome is "last name" in its sentences, which no sense of it writes
        rows = [("Qual è il tuo cognome?", "What is your last name?"),
                ("Il mio cognome è Rossi.", "My last name is Rossi."),
                ("Non so il suo cognome.", "I don't know his last name."),
                ("Scrivi qui il cognome.", "Write your last name here."),
                ("Il cognome di Tom è lungo.", "Tom's last name is long.")]
        rows += [("Nome %s." % n, "Name %s." % n) for n in ("Anna", "Luca", "Marco", "Sara", "Paolo", "Giulia")]
        rows += [("Ultimo %s." % a, "Last %s." % b) for a, b in (
            ("treno", "train"), ("giorno", "day"), ("libro", "book"), ("pezzo", "piece"))]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(70, "cognome", "noun", "surname", []),
                                              (71, "nome", "noun", "name", []),
                                              (72, "ultimo", "adj", "last", [])])
        self.assertEqual(self.trans(self.build_aligned(), "cognome")[:1], ["last name"])

    def test_a_form_another_word_also_has_gives_that_words_meaning_away(self):
        # "chiese" is churches and chiedere's "asked": chiesa is `church`, never `asked`
        rows = [("Tom chiese a Maria di venire.", "Tom asked Maria to come."),
                ("Lei chiese un caffè.", "She asked for a coffee."),
                ("Mi chiese dove fosse.", "He asked me where it was."),
                ("Gli chiese aiuto.", "She asked him for help."),
                ("La chiesa è vecchia.", "The church is old."),
                ("Andiamo in chiesa domenica.", "We go to church on Sunday."),
                ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful.")]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(80, "chiesa", "noun", "church", ["chiese"]),
                                              (81, "chiedere", "verb", "to ask", ["chiese", "chiesto"])])
        got = self.trans(self.build_aligned(), "chiesa")
        self.assertIn("church", got)
        self.assertNotIn("asked", got)


class FakeAnalyzer:
    """A stand-in analyzer (lib/analyzer.py's backend interface) that answers by rules {form: f(prev) ->
    (lemma, upos)}, prev the word before; every other word is its own lemma."""
    name = "udpipe"

    def __init__(self, codes, rules):
        self.codes, self.rules = tuple(codes), rules

    def languages(self):
        return self.codes

    def status(self, code):
        return {"package": True, "resource": True, "usable": True, "loaded": True, "version": "fake",
                "resource_id": "fake", "why": ""}

    def analyze(self, code, text, syntax=False, context=""):
        spans = analyzer.source_tokens(text)
        tokens = []
        for i, (a, b) in enumerate(spans):
            surface = text[a:b]
            prev = text[spans[i - 1][0]:spans[i - 1][1]] if i else ""
            lemma, upos = self.rules.get(surface.lower(), lambda _p: (surface.lower(), "X"))(prev)
            word = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe",
                                 status=analyzer.CONTEXTUAL, lemma=lemma, upos=upos, start=a, end=b,
                                 surface=surface)
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0",
                                         words=(word,)))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="udpipe",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


class ArabicStandIn(FakeAnalyzer):
    """A stand-in for Farahidi: each word of `vowelled` {surface: [(vocalized, stem, upos, clitics)]} gets those
    candidates, chosen by the sentence (CONTEXTUAL); every other word nothing."""
    name = "farahidi"

    def __init__(self, vowelled):
        super().__init__(("ar",), {})
        self.vowelled = vowelled

    def analyze(self, code, text, syntax=False, context=""):
        tokens = []
        for i, (a, b) in enumerate(analyzer.source_tokens(text)):
            surface = text[a:b]
            cands = tuple(analyzer.Candidate(source="farahidi", rank=n, lemma=st, vocalized=v, stem=st, upos=u,
                                             clitics=tuple({"kind": k, "form": f} for k, f in cl))
                          for n, (v, st, u, cl) in enumerate(self.vowelled.get(surface, ())))
            sel = analyzer.Selection(source="farahidi", lemma=cands[0].lemma,
                                     lemma_status=analyzer.CONTEXTUAL) if cands else None
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0",
                                         candidates=cands, selection=sel))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="farahidi",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


class PersianSyntaxStandIn(FakeAnalyzer):
    """A stand-in for UDPipe's Persian parse with dependencies: خوب and بزرگ are adjectives (amod) of the word
    before them, کتاب and میز nouns, روی an adposition (case) of the word after it; every other word hangs on the
    last word of the sentence."""

    ADJ, NOUN = {"خوب", "بزرگ"}, {"کتاب", "میز", "اتاق", "کتابخانه"}

    def __init__(self):
        super().__init__(("fa",), {})

    def analyze(self, code, text, syntax=False, context=""):
        spans = analyzer.source_tokens(text)
        last = len(spans)
        tokens = []
        for i, (a, b) in enumerate(spans):
            surface = text[a:b]
            if not syntax:
                head = rel = None
            elif surface in self.ADJ:
                head, rel = "s0.w%d" % i, "amod"
            elif surface == "روی":
                head, rel = "s0.w%d" % (i + 2), "case"
            elif i + 1 == last:
                head, rel = None, "root"
            else:
                head, rel = "s0.w%d" % last, "dep"
            upos = "ADJ" if surface in self.ADJ else "NOUN" if surface in self.NOUN else \
                "PUNCT" if not surface.strip(".") else "X"
            word = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe",
                                 status=analyzer.CONTEXTUAL, lemma=surface, upos=upos, start=a, end=b,
                                 surface=surface, head=head, relation=rel)
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0",
                                         words=(word,)))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="udpipe",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


class NoAnalyzer(Tree):
    """The after-second-evaluation brief, workstream 1, as the owner's answers of 2026-12-11 changed it
    (TODOs/PROMPT-a0.8.3-words-readings-and-other-answers.md §3.3), and the function-words brief (a0.8.5): the
    analyzer only says which of a word's entries a sentence uses -- the reading of the words the transliteration line
    leaves unread, the line's choices, and the role a word is read in (`role`, kept where the reading agreed with the
    pack's filing).  A pack built where one is installed has the same rows in every table as the pack built where none
    is, but those three (`reading`, `choice`, `role`) and the line of `has` that says the analyzer was used; for a
    language the analyzer does not read the line of, the reading too; the builder never imports it there."""

    # the fixtures the analyzer used to act on: a form two headwords share (chiese), a word that is its
    # own headword (soldi), a noun and an adverb (piano), a sentence with no translation whose form is shared
    IT_ROWS = [("Tom chiese a Maria di venire.", "Tom asked Maria to come."),
               ("Lei chiese un caffè.", "She asked for a coffee."),
               ("Mi chiese dove fosse.", "He asked me where it was."),
               ("La chiesa è vecchia.", "The church is old."),
               ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful."),
               ("Non ho soldi oggi.", "I have no money today."),
               ("I soldi sono sul tavolo.", "The money is on the table."),
               ("Tom ha bisogno di soldi.", "Tom needs money."),
               ("Parla piano del piano nuovo.", "He talks slowly about the new plan."),
               ("Il piano è semplice.", "The plan is simple."),
               ("Cammina piano, per favore.", "Walk slowly, please.")]
    IT_DICT = [(80, "chiesa", "noun", "church", ["chiese"]), (81, "chiedere", "verb", "to ask", ["chiese"]),
               (82, "soldi", "noun", "money", []), (83, "soldo", "noun", "penny, coin", ["soldi"]),
               (90, "piano", "noun", "plan", ["piani"]), (91, "piano", "adv", "slowly, softly", []),
               (100, "il", "article", "the", ["la", "lo", "le", "i"]), (101, "molto", "adv", "very", []),
               (102, "vecchio", "adj", "old", ["vecchia", "vecchie"])]
    IT_SOLOS = [("Le chiese sono molto vecchie.", 7008, "lucia", 5),
                ("Il forno della nonna è vecchio.", 7001, "lucia", 5)]
    IT_RULES = {"chiese": lambda prev: ("chiesa", "NOUN") if prev.lower() == "le" else ("chiedere", "VERB"),
                "soldi": lambda _p: ("soldo", "NOUN"),
                "piano": lambda prev: ("piano", "ADV") if prev.lower() in ("parla", "cammina") else ("piano", "NOUN")}

    def tables(self, code, gloss="en"):
        """Every row of every table of the pack, in the order it is stored (the day it was built aside)."""
        c = wordpack.open(code, gloss)
        try:
            out = {}
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
                out[t] = [tuple(r) for r in c.execute('SELECT * FROM "%s" ORDER BY rowid' % t)]
            out["meta"] = [r for r in out["meta"] if r[0] != "built"]
            return out
        finally:
            c.close()

    @staticmethod
    def meta_but_the_analyzer(meta):
        """`meta` without what says the analyzer was used: `has`'s "roles" and the counts of them."""
        out = []
        for k, v in meta:
            try:
                x = json.loads(v)
            except (TypeError, ValueError):
                x = None
            if isinstance(x, dict):
                x = {a: b for a, b in x.items() if a != "roles" and not str(a).startswith("roles:")}
                if k == "line_words":
                    x.pop("gaps", None)    # a0.8.5 (A7): the words the line cannot read, fewer with the analyzer's
                v = json.dumps(x, sort_keys=True)
            out.append((k, v))
        return out

    def test_the_stand_in_leaves_the_analyzer_as_it_was(self):
        # as it was before the test: the Tree's own pin (no analyzer) is put back by the same cleanups
        self.analyzer_put_back_after()
        analyzer.reset([FakeAnalyzer(("it",), {})])
        self.doCleanups()
        self.assertEqual((dict(analyzer._BACKENDS), analyzer._defaults_loaded), self.analyzer_before)

    def same_with_and_without(self, code, rules, keys, backend=None, other=()):
        """Build the pack with no analyzer, then with one made available for `code`: every table equal but
        `reading`, `choice` (a0.8.5: the transliteration line's choices by the sentence, the analyzer's work, empty
        without it) and the tables named in `other` -> (`reading`'s rows without, its rows with)."""
        self.analyzer_put_back_after()
        analyzer.reset(())
        with patch.object(wordpack, "EXPLAIN_RANK", 0):
            self.build(code, "en")
            without = self.tables(code)
            analyzer.reset([backend or FakeAnalyzer((code,), rules)])
            self.assertTrue(analyzer.available(code))
            self.build(code, "en")
            with_one = self.tables(code)
        held = {r[0] for r in without["word"]}
        self.assertTrue(set(keys) <= held, (keys, sorted(held)))
        self.assertTrue(without["sent"])
        self.assertEqual(sorted(without), sorted(with_one))
        for t in sorted(without):
            if t not in ("reading", "choice", "role", "meta") and t not in other:
                self.assertEqual(without[t], with_one[t], "table %s differs" % t)
        self.assertEqual(self.meta_but_the_analyzer(without["meta"]), self.meta_but_the_analyzer(with_one["meta"]))
        self.assertIn("roles", json.loads(dict(with_one["meta"])["has"]))
        self.assertNotIn("roles", json.loads(dict(without["meta"])["has"]))
        self.assertEqual(without["choice"], [])
        self.assertEqual(without["role"], [])
        self.assertNotIn("analysis", json.loads(dict(without["meta"])["has"]))
        self.tables_with = with_one
        self.tables_without = without
        return without["reading"], with_one["reading"]

    def test_an_italian_pack_is_the_same_with_an_analyzer_installed(self):
        self.corpus("it", "en", self.IT_ROWS + FILLER_IT + CANE, solos=self.IT_SOLOS)
        self.dictionary("it", ITALIAN_DICT + self.IT_DICT)
        self.assertEqual(self.same_with_and_without("it", self.IT_RULES, ("chiesa", "soldi", "piano")), ([], []))

    AR_ROWS = [("هذا الكتاب جديد.", "This book is new."), ("قرأت الكتاب أمس.", "I read the book yesterday."),
               ("الكتاب على الطاولة.", "The book is on the table.")] + [
        ("قرأ الولد الكتاب رقم %s." % n, "The boy read book number %s." % n)
        for n in ("واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة")]

    def test_an_arabic_pack_differs_only_by_the_analyzer_s_readings(self):
        # the owner's decision of 2026-12-11: the analyzer reads the words the line leaves unread, and nothing else
        # of the pack changes.  Here the dictionary gives no sound at all, so every word is unread; the stand-in
        # reads الكتاب (al-kitāb, without its case ending) and the article's sun letter of الطاولة
        self.dictionary("en", [(2, "book", "noun", "A collection of sheets.", [])])
        self.corpus("ar", "en", self.AR_ROWS)
        self.dictionary("ar", [(2, "كتاب", "noun", "book", ["الكتاب"]), (3, "ولد", "noun", "boy", ["الولد"])])
        art = (("proclitic", "ال"),)
        stand_in = ArabicStandIn({"الكتاب": [("الْكِتَابُ", "كِتَاب", "NOUN", art), ("الْكِتَابَ", "كِتَاب", "NOUN", art)],
                                  "الطاولة": [("الطَّاوِلَةِ", "طَاوِلَة", "NOUN", art)]})
        without, with_one = self.same_with_and_without("ar", {}, ("كتاب",), stand_in)
        self.assertTrue(without)
        self.assertEqual([r[:3] for r in without], [r[:3] for r in with_one])       # the same words, unread
        self.assertEqual({r[3] for r in without}, {""})
        import wordgen
        srcs = {wordgen.sentence_hash(a): a for a, _b in self.AR_ROWS}
        read = {(srcs[r[0]][r[1]:r[1] + r[2]], r[3]) for r in with_one if r[3]}
        self.assertIn(("الكتاب", "al-kitāb"), read)
        self.assertLessEqual(read, {("الكتاب", "al-kitāb"), ("الطاولة", "aṭ-ṭāwila")})

    def test_a_persian_pack_is_the_same_with_an_analyzer_installed(self):
        # UDPipe reads no Persian sound the table of affix sounds does not (lib/wordsound.py): not asked at all
        self.corpus("fa", "en", FA + [("او دیروز کار را کرد.", "He did the work yesterday.")] * 3)
        self.dictionary("fa", FA_DICT)
        without, with_one = self.same_with_and_without("fa", {}, ("پدر",))
        self.assertTrue(without)
        self.assertEqual(without, with_one)

    def test_a_persian_pack_keeps_the_parse_s_ezafe(self):
        # a0.8.4 (TODOs/PROMPT-a0.8.4-words-persian-ezafe.md, B): where the Persian analyzer is installed, the builder
        # parses each sentence and keeps where a word takes the ezafe (`ezafe`: the sentence's hash, the end of the
        # word); nothing else of the pack changes, and a pack built without the analyzer has the table, empty
        self.corpus("fa", "en", FA + [("او دیروز کار را کرد.", "He did the work yesterday.")] * 3)
        self.dictionary("fa", FA_DICT)
        _r0, _r1 = self.same_with_and_without("fa", {}, ("کتاب",), PersianSyntaxStandIn(), other=("ezafe",))
        self.assertEqual(self.tables_without["ezafe"], [])
        import wordgen
        srcs = {wordgen.sentence_hash(a): a for a, _b in FA}
        got = sorted((srcs[h][:at].split()[-1], srcs[h]) for h, at in self.tables_with["ezafe"])
        self.assertEqual(got, sorted([("کتاب", "دیروز در کتابخانه یک کتاب خوب خواندم."),
                                      ("میز", "کتاب‌ها روی میز بزرگ اتاق هستند.")]))
        old = wordgen.RULE_TRANSLIT_EZAFE_PARSED
        self.addCleanup(setattr, wordgen, "RULE_TRANSLIT_EZAFE_PARSED", old)
        wordgen.RULE_TRANSLIT_EZAFE_PARSED = False
        with patch.object(wordpack, "EXPLAIN_RANK", 0):
            self.build("fa", "en")
        self.assertEqual(self.tables("fa")["ezafe"], [])

    def test_a_german_pack_is_the_same_with_an_analyzer_installed(self):
        # 2.2's noun split from a verb form: a sentence's first Macht went by the analyzer's part of speech
        self.corpus("de", "en", WhichWord.DE_MACHT + [("Macht verdirbt den Charakter.", "It corrupts character.")]
                    + [("Er macht das jeden Tag.", "He does that every day.")])
        self.dictionary("de", WhichWord.DE_DICT)
        self.same_with_and_without("de", {
            "macht": lambda prev: ("machen", "VERB") if prev.lower() in ("er", "sie", "was", "das")
            else ("Macht", "NOUN")}, ("machen", "macht"))

    def test_a_catalan_pack_is_the_same_with_an_analyzer_installed(self):
        # a regrouped form (soc under ser) whose one stump sentence the analyzer used to give back
        more = [("Sempre soc puntual a la feina.", "I am always on time at work."),
                ("Aquí soc el cap de la colla.", "Here I am the head of the group."),
                ("Ja soc gran per jugar.", "I am already old to play."),
                ("Avui no soc al despatx.", "Today I am not at the office."),
                ("Vaig seure al soc del jardí.", "I sat on the garden stump."),
                ("Els socs del bosc són vells.", "The forest stumps are old."),
                ("Hi ha socs per tot arreu.", "There are stumps everywhere."),
                ("Vam cremar els socs secs.", "We burned the dry stumps.")]
        self.corpus("ca", "en", WhichWord.CA_SOC + more + WhichWord.CA_FILL * 2)
        self.dictionary("ca", WhichWord.CA_DICT)
        self.same_with_and_without("ca", {
            "soc": lambda prev: ("soc", "NOUN") if prev.lower() == "al" else ("ser", "AUX"),
            "socs": lambda _p: ("soc", "NOUN")}, ("soc", "ser"))

    def test_the_analyzer_s_step_and_has_analysis_are_gone_from_the_list_the_pages_and_the_docs(self):
        # S1 W1: "has.analysis leaves the pack and every page and document line that reads it. The lost step
        # `analyzer: another word's` leaves the list."  The list itself, then what reads a pack's `has`
        import re
        self.assertFalse([s for s in wordpack.STEPS if "analy" in s.lower()], wordpack.STEPS)
        reads = re.compile(r"""has\s*(?:\.\s*analysis\b|\[\s*["']analysis["']\s*\])|["']analysis["']\s*:""")
        for rel in ("lib/wordpack.py", "lib/wordgen.py", "lib/words.js", "lib/wordspage.py", "lib/wordjobs.py",
                    "docs/words.md"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                text = fh.read()
            self.assertFalse(reads.findall(text), rel)
            self.assertNotIn("analyzer: another word", text, rel)

    def test_with_no_analyzer_installed_the_builder_never_imports_one(self):
        import ast
        import subprocess
        # driven: whole builds, in a Python of its own (this one has imported the analyzer for the stand-in),
        # of the three languages whose builds read an analyzer before: Italian with a dictionary and a sentence
        # nobody translated, Persian (its joins and contested forms) and German (the case split).  The
        # analyzer is never loaded.  NO ANALYZER INSTALLED, whatever this computer has (a0.8.7, the tests reworked): its
        # folder (lib/getanalysis.py FOLDER, which the builder reads to know whether one may be there) is an empty one;
        # since a0.8.5 a build where one is installed loads it for the readings, the choices and the roles
        self.corpus("it", "en", self.IT_ROWS + FILLER_IT + CANE, solos=self.IT_SOLOS)
        self.dictionary("it", ITALIAN_DICT + self.IT_DICT)
        self.corpus("fa", "en", FA + [("او دیروز کار را کرد.", "He did the work yesterday.")] * 3)
        self.dictionary("fa", FA_DICT)
        self.corpus("de", "en", WhichWord.DE_MACHT)
        self.dictionary("de", WhichWord.DE_DICT)
        script = (
            "import json, sys\n"
            "sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
            "import corpus, lookup, getarasaac, getsyn, books, ytpages, wordpack\n"
            "d = json.loads(sys.argv[1])\n"
            "corpus.CORPUS_DIR = wordpack.CORPUS_DIR = d['corpus']; lookup.DICT_DIR = d['dict']\n"
            "getarasaac.ARASAAC_DIR = d['arasaac']; getsyn.MT_DIR = d['mt']; books.BOOKS_DIR = d['books']\n"
            "ytpages.VIDEOS = d['videos']\n"
            # (a stand-in for lib/getanalysis.py, which itself imports the analyzer: its FOLDER alone, empty, as the
            # builder reads it; a build that asked it anything else would end in an error here, and fail)
            "import types; ga = sys.modules['getanalysis'] = types.ModuleType('getanalysis')\n"
            "ga.FOLDER = d['analysis']\n"
            "for code in ('it', 'fa', 'de'):\n"
            "    wordpack.build(code, 'en', say=lambda *_a: None)\n"
            "print(json.dumps([m for m in sys.modules if m.startswith('analy')]))\n"
        ) % (os.path.join(ROOT, "lib"), os.path.join(ROOT, "youtube", "lib"))
        none = os.path.join(self.tmp.name, "analysis")
        os.makedirs(none)
        got = subprocess.run([sys.executable, "-c", script, json.dumps(dict(self.dirs, analysis=none))],
                             capture_output=True,
                             text=True, timeout=600, cwd=self.tmp.name)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        for code in ("it", "fa", "de"):
            self.assertTrue(os.path.isfile(wordpack.path_for(code, "en")), code)
        self.assertEqual(json.loads(got.stdout.strip().splitlines()[-1]), [])
        # and read: no module the build runs names it, not even in a branch the fixtures do not reach -- but where the
        # owner's answers of 2026-12-11 let it in: the readings of the line's unread words (wordpack's `readings`,
        # which asks only a language whose analyzer reads the line, and lib/wordsound.py's reading of an answer)
        # (a0.8.4: and the Persian ezafe's parse, wordpack's `ezafes`, which imports it only where it may be there)
        # (a0.8.5: and the transliteration line's choices by the sentence, wordpack's `choices`, the same way)
        # and wordgen's `line_parse`, the line of a sentence the pack did not parse, made on a computer whose analyzer
        # is loaded already or installed (its folder not empty): never during a build, as the run above shows
        # (a0.8.5, the function-words brief: and the role a word is read in, wordpack's `roles`, the same way)
        allowed = {"wordpack": {"readings", "ezafes", "choices", "roles"},
                   "wordsound": {"taken", "analyzer_readings", "analyzer_choices"},
                   "wordgen": {"line_parse"}}
        for mod in ("wordpack", "wordsense", "wordalign", "wordgen", "corpus", "wordsound"):
            with open(os.path.join(ROOT, "lib", mod + ".py"), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            names = set()

            def walk(node, where):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    where = node.name
                got = set()
                if isinstance(node, ast.Import):
                    got = {a.name for a in node.names}
                elif isinstance(node, ast.ImportFrom):
                    got = {node.module or ""}
                elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) \
                        in ("import_module", "__import__") and node.args \
                        and isinstance(node.args[0], ast.Constant):
                    got = {str(node.args[0].value)}          # importlib.import_module("analyzer") too
                names.update((n, where) for n in got)
                for child in ast.iter_child_nodes(node):
                    walk(child, where)
            walk(tree, "")
            self.assertFalse({(n, w) for n, w in names if n.startswith("analy") and w not in allowed.get(mod, ())},
                             mod)



class Helps(Tree):
    # the match as a0.8.2 made it: fixes.md 6's five rules off here (tests/test_words_fixes_build.py PictureMatch
    # holds each of them on)
    PICT_RULES = ("RULE_PICT_EN_PLAIN_NOUN", "RULE_PICT_OWN_POS", "RULE_PICT_AS_WRITTEN",
                  "RULE_PICT_FUNCTION_WORDS", "RULE_PICT_TYPE56")

    def setUp(self):
        super().setUp()
        for name in self.PICT_RULES:
            p = patch.object(wordpack, name, False)
            p.start()
            self.addCleanup(p.stop)

    def arasaac(self, locale, words, facts):
        with open(os.path.join(self.dirs["arasaac"], "index.%s.json" % locale), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "locale": locale, "words": words}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": facts}, f)

    def test_pictograms_topics_and_shared_translations(self):
        rows = CANE + FILLER_IT + [
            ("Il cagnolino della mia vicina abbaia tutto il giorno.", "My neighbour's dog barks all day long."),
            ("Il cagnolino dorme nel suo cesto ogni notte.", "The dog sleeps in its basket every night.")]
        self.corpus("it", "en", rows)
        self.dictionary("it", ITALIAN_DICT + [(9, "cagnolino", "noun", "puppy, little dog", [])])
        self.arasaac("en", {"10": [{"k": "dog", "p": "dogs"}], "11": [{"k": "dog"}], "12": [{"k": "cat"}]},
                     {"10": {"f": 0, "c": ["animal", "pet"]}, "11": {"f": 32, "c": ["animal"]},
                      "12": {"f": 0}})
        with open(os.path.join(self.dirs["mt"], "lexnames.en.json"), "w", encoding="utf-8") as f:
            json.dump({"source": "WordNet", "licence": "x", "built": "2026-12-03",
                       "classes": {"dog": ["noun.animal"], "puppy": ["noun.animal"]}}, f)
        c = self.build()
        p = [tuple(r) for r in c.execute("SELECT pid, names, flags FROM pict WHERE key='cane' ORDER BY pid")]
        self.assertEqual(p, [(10, 2, 0), (11, 2, 32)])     # the violence bit (32) kept
        topics = {tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='cane'")}
        self.assertIn(("animal", "arasaac"), topics)
        self.assertIn(("pet", "arasaac"), topics)
        self.assertIn(("animal", "wordnet"), topics)          # noun. taken off
        syn = {tuple(r) for r in c.execute("SELECT key, other FROM syn")}
        self.assertIn(("cane", "cagnolino"), syn)
        self.assertIn(("cagnolino", "cane"), syn)
        has = wordpack.about("it", "en")["has"]
        self.assertEqual(has["pictograms"], "en")
        self.assertTrue(has["lexnames"])
        # a0.8.0 review, point 8: how many words each topic source named
        self.assertGreaterEqual(has["topics_by"]["wordnet"], 2)       # cane, cagnolino
        self.assertGreaterEqual(has["topics_by"]["arasaac"], 1)
        self.assertEqual(has["topics_by"]["wiktionary"], 0)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_pictograms_through_english_for_another_gloss(self):
        # glossed in French, a word has no English gloss of its own; the dictionary's meanings are
        # English whatever the gloss, so the pictograms (and WordNet's topics) come through them
        self.corpus("it", "fr", [("Il mio cane corre sempre dietro ai gatti.", "Mon chien court toujours après les chats.")])
        self.dictionary("it", ITALIAN_DICT)
        self.arasaac("en", {"10": [{"k": "dog"}]}, {"10": {"f": 0, "c": ["animal"]}})
        c = self.build("it", "fr")
        self.assertEqual([r[0] for r in c.execute("SELECT pid FROM pict WHERE key='cane'")], [10])

    def test_a_word_the_own_list_lacks_goes_through_its_english_gloss(self):
        # owner, 2026-12-03 (C9): word by word, not only for a language with no list at all.  Padre
        # is in the Italian list; cane is not, and its gloss "dog" is in the English one.  Piano
        # ("plan") is a noun, and the English list's "plan" is only the verb: no picture of it
        self.corpus("it", "en", CANE + FILLER_IT + [
            ("Il piano di Tom è molto semplice e chiaro.", "Tom's plan is very simple and clear."),
            ("Il nostro piano per domani è andare al mare.", "Our plan for tomorrow is to go to the sea."),
            ("Mio padre ha un piano per la casa nuova.", "My father has a plan for the new house.")])
        self.dictionary("it", ITALIAN_DICT + [(20, "padre", "noun", "father", ["padri"])])
        self.arasaac("it", {"30": [{"k": "padre", "t": 2}]}, {"30": {"f": 0}, "10": {"f": 0}, "40": {"f": 0}})
        self.arasaac("en", {"30": [{"k": "father", "t": 2}], "10": [{"k": "dog", "t": 2}],
                            "40": [{"k": "plan", "t": 3}]},
                     {"30": {"f": 0}, "10": {"f": 0}, "40": {"f": 0}})
        c = self.build()
        got = {k: sorted(p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,)))
               for k in ("padre", "cane", "piano")}
        self.assertEqual(got, {"padre": [30], "cane": [10], "piano": []})
        has = wordpack.about("it", "en")["has"]
        self.assertEqual(has["pictograms"], "it")
        self.assertEqual(has["pictograms_through_en"], 1)

    def test_through_english_only_the_pictograms_of_the_words_part_of_speech(self):
        # the noun piano ("plan") is no picture of the verb "to plan"; a keyword without a type
        # (older lists) is kept
        self.corpus("it", "en", CANE + FILLER_IT + [
            ("Il piano di Tom è molto semplice e chiaro.", "Tom's plan is very simple and clear."),
            ("Il nostro piano per domani è andare al mare.", "Our plan for tomorrow is to go to the sea.")])
        self.dictionary("it", ITALIAN_DICT)
        self.arasaac("en", {"10": [{"k": "dog"}], "40": [{"k": "plan", "t": 3}]}, {"10": {"f": 0}, "40": {"f": 0}})
        c = self.build()
        self.assertEqual([p for (p,) in c.execute("SELECT pid FROM pict WHERE key='piano'")], [])
        self.assertEqual([p for (p,) in c.execute("SELECT pid FROM pict WHERE key='cane'")], [10])

    def test_a_grammar_word_takes_only_aacs_own_pictures_of_grammar(self):
        # ARASAAC pictures because, with, against (type 6) for AAC; a conjunction glossed "like"
        # ("such as") is no picture of the verb like (type 3)
        self.corpus("it", "en", CANE + FILLER_IT + [
            ("Resto a casa perché piove molto forte.", "I stay home because it is raining hard."),
            ("Mangio perché ho molta fame stasera.", "I eat because I am very hungry tonight."),
            ("Animali come il cane sono fedeli.", "Animals like the dog are loyal."),
            ("Frutti come la mela sono sani.", "Fruits like the apple are healthy.")])
        self.dictionary("it", ITALIAN_DICT + [(50, "perché", "conj", "because", []),
                                              (51, "come", "conj", "like, such as", [])])
        self.arasaac("en", {"60": [{"k": "because", "t": 6}], "61": [{"k": "like", "t": 3}]},
                     {"60": {"f": 0}, "61": {"f": 0}})
        c = self.build()
        got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("perché", "come")}
        self.assertEqual(got, {"perché": [60], "come": []})

    def test_chinese_through_its_simplified_spelling_and_a_character_as_a_word(self):
        # Tatoeba's Chinese is mostly Traditional, ARASAAC's list Simplified: 說 is found as 说, the
        # spelling its dictionary files as the word itself.  餓 ("hungry") is a "character" entry, as
        # Wiktionary files a one-character word, and still goes through the English list (measured
        # on zh-en: level 1 44% -> 63% with a pictogram)
        rows = [("他說他很餓。", "He said he was very hungry."), ("我說我很餓。", "I said I was very hungry."),
                ("她說她不餓。", "She said she was not hungry."), ("你說你很餓嗎？", "Did you say you were hungry?")]
        # (the dictionary first: it is what cuts unspaced Chinese into words)
        self.dictionary("zh", [(1, "說", "character", "to say; to speak", []),
                               (2, "餓", "character", "hungry", []),
                               (3, "他", "pron", "he", []), (4, "我", "pron", "I", []), (5, "她", "pron", "she", []),
                               (6, "你", "pron", "you", []), (7, "很", "adv", "very", []), (8, "不", "adv", "not", [])])
        self.corpus("zh", "en", rows)
        c = sqlite3.connect(lookup.path_for("zh"))
        c.execute("INSERT INTO form (form, entry_id, note) VALUES ('说', 1, 'another spelling')")
        c.commit()
        c.close()
        self.arasaac("zh", {"70": [{"k": "说", "t": 3}]}, {"70": {"f": 0}, "71": {"f": 0}})
        self.arasaac("en", {"71": [{"k": "hungry", "t": 4}]}, {"70": {"f": 0}, "71": {"f": 0}})
        c = self.build("zh", "en")
        got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("說", "餓")}
        self.assertEqual(got, {"說": [70], "餓": [71]})

    def test_the_english_gloss_is_read_up_to_a_colon_or_a_bracket(self):
        # "water: one of the five classical elements" names water; "To be: the copula" no being
        self.corpus("it", "en", CANE + FILLER_IT + [
            ("Il mio cane beve acqua fresca ogni giorno.", "My dog drinks fresh water every day."),
            ("La nonna beve acqua calda la sera.", "Grandma drinks hot water in the evening.")])
        self.dictionary("it", ITALIAN_DICT + [(60, "acqua", "noun", "water: one of the classical elements", []),
                                              (61, "essere", "verb", "To be: the copula", ["è"])])
        self.arasaac("en", {"80": [{"k": "water", "t": 2}], "81": [{"k": "be", "t": 3}]},
                     {"80": {"f": 0}, "81": {"f": 0}})
        c = self.build()
        got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("acqua", "essere")}
        self.assertEqual(got, {"acqua": [80], "essere": []})

    def test_wordnet_topics_of_english_words_come_from_their_own_lemma(self):
        # a0.8.0 review, point 9: an English word learnt glossed in Italian was looked up by its
        # definition's last word ("to make a loud noise like a dog": dog, noun.animal)
        rows = [("The dogs bark all night in the yard.", "I cani abbaiano tutta la notte nel cortile."),
                ("Why do those dogs bark at the mailman?", "Perché quei cani abbaiano al postino?"),
                ("I heard the dogs bark outside our house.", "Ho sentito i cani abbaiare fuori casa."),
                ("The children run quickly to the school.", "I bambini corrono veloci a scuola."),
                ("We run every morning in the park.", "Corriamo ogni mattina nel parco."),
                ("They run home after the long game.", "Corrono a casa dopo la lunga partita.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(1, "bark", "verb", "to make a loud noise like a dog", ["barks"]),
                               (2, "run", "verb", "to move swiftly", ["runs"]),
                               (3, "dog", "noun", "a domestic animal", ["dogs"])])
        with open(os.path.join(self.dirs["mt"], "lexnames.en.json"), "w", encoding="utf-8") as f:
            json.dump({"source": "WordNet", "licence": "x", "built": "2026-12-03", "classes": {
                "bark": ["noun.plant", "verb.communication"], "dog": ["noun.animal"],
                "run": ["noun.act", "verb.motion"], "swiftly": ["adv.all"], "move": ["verb.motion"]}}, f)
        c = self.build("en", "it")
        topics = lambda k: {r[0] for r in c.execute("SELECT topic FROM topic WHERE key=? AND source='wordnet'", (k,))}
        self.assertEqual(topics("bark"), {"verb.communication"})     # its own lemma, the verb's class
        self.assertEqual(topics("run"), {"verb.motion"})
        self.assertEqual(topics("dog"), {"animal"})

    def test_wordnet_topic_of_a_verbs_gloss_is_its_verb(self):
        # "to move swiftly" names move's class, not swiftly's (a generic one, so no topic at all)
        rows = [("Lui sfreccia sempre sulla sua bici rossa.", "He always dashes on his red bike."),
                ("Il treno sfreccia veloce nella notte buia.", "The train dashes fast in the dark night."),
                ("La macchina sfreccia sulla strada bagnata.", "The car dashes along the wet road.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(9, "sfrecciare", "verb", "to move swiftly", ["sfreccia"])])
        with open(os.path.join(self.dirs["mt"], "lexnames.en.json"), "w", encoding="utf-8") as f:
            json.dump({"source": "WordNet", "licence": "x", "built": "2026-12-03", "classes": {
                "move": ["noun.act", "verb.motion"], "swiftly": ["adv.all"]}}, f)
        c = self.build()
        self.assertEqual({tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='sfrecciare'")},
                         {("verb.motion", "wordnet")})

    def test_the_learners_own_chunks_and_the_video_as_a_topic(self):
        self.corpus("it", "en", PIANO_PLAN[:2] + FILLER_IT)
        d = os.path.join(self.dirs["videos"], "italian", "abc123")
        os.makedirs(d)
        with open(os.path.join(d, "video.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "abc123", "title": "Un video", "language": "it", "gloss": "en"}, f)
        segs = [{"start": 0, "chunks": [
                    {"fa": "Il mio piano per domani è semplice.", "en": "My plan for tomorrow is simple."}]},
                {"start": 4, "chunks": [
                    {"fa": "un piano molto strano e complicato", "en": "a very strange and complicated plan"},
                    {"fa": "che nessuno capisce.", "en": "that nobody understands."}]}]
        with open(os.path.join(d, "annotations.json"), "w", encoding="utf-8") as f:
            json.dump({"video": "abc123", "segments": segs}, f)
        c = self.build()
        own = [s for s in self.sents(c, "piano") if s["source"] == 3]
        self.assertEqual({(s["ref"], s["whole"]) for s in own},
                         {("chunk:abc123:0.0", 1), ("chunk:abc123:1.0", 0)})
        o = json.loads(own[0]["origin"])
        self.assertEqual((o["source"], o["kind"], o["book"]), ("chunk", "video", "Un video"))
        self.assertIn(("video:abc123",), [tuple(r) for r in c.execute(
            "SELECT topic FROM topic WHERE key='piano'")])
        self.assertEqual(wordpack.about("it", "en")["has"]["chunks"], 3)
        # the page names the topic by the video's title, not by its address
        shelf = json.loads(c.execute("SELECT value FROM meta WHERE key='shelf'").fetchone()[0])
        self.assertEqual(shelf, {"video:abc123": "Un video"})


FA = [
    ("من می‌خواهم امروز به خانه بروم.", "I want to go home today."),
    ("او می‌خواهم را نمی‌گوید و فقط می‌خندد.", "He does not say it and only laughs."),
    ("ما فردا صبح زود به مدرسه می‌رویم.", "We go to school early tomorrow morning."),
    ("کتاب‌ها روی میز بزرگ اتاق هستند.", "The books are on the big table of the room."),
    ("این کتاب برای من خیلی جالب است.", "This book is very interesting for me."),
    ("دیروز در کتابخانه یک کتاب خوب خواندم.", "Yesterday I read a good book in the library."),
]


def add_tables(path, rows):
    """Translation-table rows [(entry_id, line, heading, sense, lang, word)] into a dictionary
    made by make_dict (lookup.create makes the table; folded as written, these words have no marks)."""
    c = sqlite3.connect(path)
    c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                  "VALUES (?,?,?,?,?,?,?)", [r + (r[5].lower(),) for r in rows])
    c.commit()
    c.close()


class Tables(Tree):
    """C10: Wiktionary's translation tables in the English dictionary."""

    def test_an_english_word_glossed_in_italian_has_the_tables_senses(self):
        # en-it: the dictionary's meanings are English definitions; its tables name cane and
        # mascalzone, and the sentences say which is meant
        rows = [("The dog sleeps on the sofa every day.", "Il cane dorme sul divano ogni giorno."),
                ("My dog runs in the park every morning.", "Il mio cane corre nel parco ogni mattina."),
                ("Our dog barks at the postman again.", "Il nostro cane abbaia di nuovo al postino."),
                ("The children run quickly to the school.", "I bambini corrono veloci a scuola."),
                ("We walk every morning in the park.", "Camminiamo ogni mattina nel parco.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(3, "dog", "noun", "A mammal of the family Canidae\nA despicable man", ["dogs"])])
        add_tables(lookup.path_for("en"), [(3, 0, 0, "animal", "it", "cane"),
                                           (3, 1, 1, "despicable man", "it", "mascalzone"),
                                           (3, 0, 0, "animal", "it", "Il cane dorme."),   # an example, no word
                                           (3, -1, 2, "male", "it", "cane maschio"),
                                           (3, 0, 0, "animal", "fr", "chien")])
        c = self.build("en", "it")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='dog'").fetchone()[0], "cane")
        self.assertEqual([tuple(r) for r in c.execute("SELECT shown, dict_sense FROM trans WHERE key='dog'")],
                         [("cane", 0)])
        has = wordpack.about("en", "it")["has"]
        self.assertEqual(has["translation_tables"], "senses")
        self.assertEqual(has["senses_by"], "tables+corpus")
        self.assertEqual(has["table_glosses"], 1)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_an_older_english_dictionary_builds_as_before(self):
        rows = [("The dog sleeps on the sofa every day.", "Il cane dorme sul divano ogni giorno.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(3, "dog", "noun", "A mammal of the family Canidae", ["dogs"])])
        c = sqlite3.connect(lookup.path_for("en"))
        c.execute("DROP TABLE translation")
        c.commit()
        c.close()
        c = self.build("en", "it")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='dog'").fetchone()[0], "")
        self.assertFalse(wordpack.about("en", "it")["has"]["translation_tables"])

    # every word of a fixture this small ranks under GRAMMAR_RANK, where the dictionary's gloss leads
    # (4.1); micio, a noun of a real pack, does not
    @patch.object(wordpack, "GLOSS_LEAD_RANK", 0)
    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_the_tables_confirm_a_translation_of_few_sentences(self):
        # it-en with the English dictionary here: two sentences say "cat" for micio, fewer than
        # the corpus alone keeps a translation on; cat's table names micio
        rows = CANE + FILLER_IT + [("Il micio dorme sempre sul divano rosso.", "The cat always sleeps on the red sofa."),
                                   ("Il micio mangia il pesce in cucina.", "The cat eats the fish in the kitchen.")]
        self.corpus("it", "en", rows)
        self.dictionary("it", ITALIAN_DICT + [(30, "micio", "noun", "pussycat", ["mici"])])
        self.dictionary("en", [(1, "cat", "noun", "A domestic feline", ["cats"])])
        add_tables(lookup.path_for("en"), [(1, 0, 0, "animal", "it", "micio")])
        c = self.build()
        self.assertEqual([r[0] for r in c.execute("SELECT trans FROM trans WHERE key='micio'")], ["cat"])
        has = wordpack.about("it", "en")["has"]
        self.assertEqual(has["translation_tables"], "confirm")
        self.assertEqual(has["table_confirmed"], 1)


    def test_a_harder_word_glossed_by_the_tables_helps_an_english_sentence(self):
        # en-it: zeppelin is in two sentences only (no translation of its own to come), but the
        # tables gloss it "dirigibile": known before the sentences are chosen, as a dictionary's
        # gloss is, so plan takes the sentences with zeppelin in them, glossed on a tap.
        # (Measured on the real en-fa: the guess "three sentences" left level 1 304 of 490 usable)
        own = [("The plan is very good for us today.", "Il piano è molto buono per noi oggi."),
               ("We have a plan for the day now.", "Abbiamo un piano per la giornata adesso.")]
        helped = [("The plan for the zeppelin is good today.", "Il piano per il dirigibile è buono oggi."),
                  ("We have a plan for the zeppelin now.", "Abbiamo un piano per il dirigibile adesso.")]
        filler = [("The day is very good for us now.", "La giornata è molto buona per noi adesso."),
                  ("We are very good today and now.", "Siamo molto bravi oggi e adesso."),
                  ("The new day is for us today.", "Il nuovo giorno è per noi oggi.")]
        rows = own + helped + filler
        self.corpus("en", "it", rows)
        self.dictionary("en", [(3, "plan", "noun", "A set of intended actions", ["plans"]),
                               (4, "zeppelin", "noun", "A rigid airship", ["zeppelins"])])
        add_tables(lookup.path_for("en"), [(3, 0, 0, "intended actions", "it", "piano"),
                                           (4, 0, 0, "airship", "it", "dirigibile")])
        common = []
        for src, _d in rows:
            common += [w for w in corpus.words_of("en", src) if w not in common and w != "zeppelin"]
        with open(os.path.join(self.dirs["corpus"], "en.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(common) + "\n")
        # zeppelin, in no list, ranks last: level 1 is every word but it (the forms grouped first)
        n = self.build("en", "it").execute("SELECT COUNT(*) FROM word").fetchone()[0] - 1
        with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
            c = self.build("en", "it")
        self.assertEqual(c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0], 2)
        got = self.sents(c, "plan")
        # (the second is a near-duplicate of plan's own "We have a plan for the day now.")
        mine = {x["src"]: x["help"] for x in got}
        self.assertIn(helped[0][0], mine)
        self.assertEqual([h["gloss"] for h in json.loads(mine[helped[0][0]])], ["dirigibile"])

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_symbol_filed_as_an_alternative_groups_nothing(self):
        # Wiktionary files mR / mr as an "alternative" form of milliroentgen: Mr. was level 1's
        # "milliroentgen" in every English pack.  An alternative spelling of like length still groups
        rows = [("Mr Smith is at home today.", "Il signor Smith è a casa oggi."),
                ("Mr Brown is at work today.", "Il signor Brown è al lavoro oggi."),
                ("The grandad is at home today.", "Il nonno è a casa oggi.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(5, "milliroentgen", "noun", "A unit of exposure to radiation", []),
                               (6, "granddad", "noun", "A grandfather", []),
                               (7, "home", "noun", "A dwelling", [])])
        c = sqlite3.connect(lookup.path_for("en"))
        c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, 'alternative')",
                      [("mR", 5), ("mr", 5), ("grandad", 6)])
        c.commit()
        c.close()
        c = self.build("en", "it")
        key_of = dict(c.execute("SELECT form, key FROM form"))
        self.assertNotIn("milliroentgen", key_of.values())
        self.assertEqual(key_of.get("grandad"), "granddad")

class ChooseShort(unittest.TestCase):
    """choose(): a short sentence whose harder word's meaning is still a guess does not count
    towards the three a word needs, so a sure one is taken too (the guess may fail at the end,
    help_glosses drops that sentence, and the word was left with two: en-fa level 1, 329 -> 383)."""

    def test_a_guessed_help_does_not_count_towards_three(self):
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.lens = {"min": 6}
        b.form_key = {"zep": "zep", "blimp": "blimp"}
        b.early_meaning = lambda k: {"zep": True, "blimp": "dirigibile"}[k]     # True: a guess
        b.place = lambda s, w: s.update(words=[s["src"]]) or True
        cands = [{"src": "s%d" % i, "dup": i, "trans": "", "n": 5, "source": 1, "score": i, "ref": "",
                  "hard": h} for i, h in enumerate([(), ("zep",), (), ("blimp",), ()])]
        kept = b.choose(cands, None)
        # s0 sure, s1 a guess, s2 sure, s3 sure: three sure ones, then stop
        self.assertEqual([s["src"] for s in kept], ["s0", "s1", "s2", "s3"])

class CoreConcepts(Tree):
    """C8: the basic concepts (lib/lang/en.concepts.json, the Swadesh list) levels 1-2 have no word for."""

    def test_a_concept_with_no_word_is_seeded_from_the_dictionary_and_said_in_meta(self):
        # cane is in the sentences ("dog": covered); no sentence has a word for "fish", and the
        # English dictionary's table names pesce, an Italian entry: it goes into level 1 with no
        # sentence, as a word card, marked by its topic
        self.corpus("it", "en", CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(40, "pesce", "noun", "fish", ["pesci"]),
                                              (41, "nuotare", "verb", "to swim", ["nuota"])])
        self.dictionary("en", [(1, "fish", "noun", "A cold-blooded aquatic vertebrate", ["fishes"]),
                               (2, "fish", "verb", "To try to catch fish", ["fished"])])
        add_tables(lookup.path_for("en"), [(1, 0, 0, "animal", "it", "pesce"), (2, 0, 0, "catch fish", "it", "pescare")])
        c = self.build()
        core = json.loads(dict(c.execute("SELECT key, value FROM meta"))["core"])
        self.assertEqual((core["concepts"], core["levels"]), (207, 2))
        self.assertGreaterEqual(core["covered"], 1)
        missing = {m["concept"]: m for m in core["missing"]}
        self.assertNotIn("dog", missing)
        self.assertEqual((missing["fish"]["status"], missing["fish"]["word"]), ("seeded", "pesce"))
        # the verb concept "to swim" takes the verb the Italian dictionary's first meaning names
        self.assertEqual((missing["to swim"]["status"], missing["to swim"]["word"]), ("seeded", "nuotare"))
        self.assertEqual(tuple(c.execute("SELECT level, gloss, nsent FROM word WHERE key='pesce'").fetchone()),
                         (1, "fish", 0))
        self.assertEqual([tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='pesce'")],
                         [("basic concepts", "core")])
        self.assertEqual(wordpack.about("it", "en")["has"]["core_seeded"], core["seeded"])
        # the door teaches it as the word alone (wordgen's form 6), from the dictionary
        import wordgen
        ex = wordgen.make(c, "pesce", None, {"lang": "it", "gloss": "en"}, set(), "s")
        self.assertEqual((ex["form"], ex["origin"]["source"]), (6, "dictionary"))
        self.assertIn("fish", ex["markdown"])


class OtherScripts(Tree):
    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_persian_keeps_the_zwnj_in_the_answer(self):
        self.corpus("fa", "en", FA)
        c = self.build("fa", "en")
        got = self.sents(c, "میخواهم")
        self.assertTrue(got)
        s = got[0]
        self.assertEqual(s["form"], "می‌خواهم")
        self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], "می‌خواهم")
        # کتاب is not found inside کتاب‌ها or کتابخانه
        for s in self.sents(c, "کتاب"):
            self.assertEqual(s["form"], "کتاب")
            after = s["src"][s["at"] + s["len"]:]
            self.assertTrue(after[:1] in (" ", ""), s["src"])

    def test_a_word_followed_by_a_mark_that_folds_away_is_found(self):
        # کاملاً folds to کاملا: its tanvin is no letter of a longer word, and the sentence is kept
        rows = [("من کاملاً با تو موافق هستم.", "I completely agree with you."),
                ("این کار کاملاً درست است.", "This work is completely right."),
                ("او کاملاً خسته به خانه آمد.", "He came home completely tired.")] + FA
        self.corpus("fa", "en", rows)
        c = self.build("fa", "en")
        got = self.sents(c, "کاملا")
        self.assertEqual(len(got), 3)
        self.assertEqual({x["form"] for x in got}, {"کاملا"})

    def test_a_name_in_a_script_without_capitals_is_told_by_its_translations(self):
        # مری is Mary in every sentence Tatoeba has, though the dictionary's مری is the
        # oesophagus; انگلیسی is English, written with a capital too, and its dictionary
        # sense says so; Tom walks through the sentences of دوست without being its name
        # (lane G: the owner's Persian pack taught مری as "oesophagus" with Mary's sentences)
        mary = [("مری امروز به مدرسه رفت.", "Mary went to school today."),
                ("من دیروز مری را در بازار دیدم.", "I saw Mary in the market yesterday."),
                ("فکر می‌کنم مری خیلی خسته است.", "I think Mary is very tired."),
                ("تام و مری با هم کار می‌کنند.", "Tom and Mary work together."),
                ("کتاب مری روی میز است.", "Mary's book is on the table.")]
        english = [("او انگلیسی را خوب صحبت می‌کند.", "He speaks English well."),
                   ("من انگلیسی یاد می‌گیرم.", "I am learning English."),
                   ("کتاب انگلیسی تو کجاست؟", "Where is your English book?")]
        friend = [("تام دوست خوب من است.", "Tom is my good friend."),
                  ("تام یک دوست قدیمی دارد.", "Tom has an old friend."),
                  ("تام با دوست خود رفت.", "Tom went with his friend.")]
        self.corpus("fa", "en", mary + english + friend + FA)
        self.dictionary("fa", [(1, "مری", "noun", "oesophagus", []),
                               (2, "انگلیسی", "adj", "English", []),
                               (3, "دوست", "noun", "friend", []),
                               (4, "تام", "name", "Tom", [])])
        c = self.build("fa", "en")
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key='مری'").fetchone())
        self.assertIsNotNone(c.execute("SELECT 1 FROM word WHERE key='انگلیسی'").fetchone())
        self.assertIsNotNone(c.execute("SELECT 1 FROM word WHERE key='دوست'").fetchone())

    def test_the_gloss_is_the_sense_the_sentences_use(self):
        # به was "quince" first in the dictionary and "to" in nearly every sentence: the owner's Persian
        # pack taught its fourth commonest word as a fruit (lane G).  به was grammar and left out (2026-12-03);
        # since the function-words brief's second round it is taught "to", its own line's; شیر, "lion" first and
        # "milk" in the sentences, keeps the rule.
        milk = [("من هر روز شیر می‌نوشم.", "I drink milk every day."),
                ("شیر در یخچال است.", "The milk is in the fridge."),
                ("این شیر تازه است.", "This milk is fresh."),
                ("او شیر را گرم کرد.", "She warmed the milk."),
                ("من به مدرسه می‌روم.", "I go to school."),
                ("او به خانه رفت.", "He went to the house."),
                ("ما به بازار می‌رویم.", "We are going to the market.")]
        self.corpus("fa", "en", milk + FA)
        self.dictionary("fa", [(1, "شیر", "noun", "lion", []), (2, "شیر", "noun", "milk", []),
                               (3, "به", "noun", "quince", []), (4, "به", "prep", "to; toward", [])])
        c = self.build("fa", "en")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='شیر'").fetchone()[0], "milk")
        got = [r[0] for r in c.execute("SELECT shown FROM trans WHERE key='به'")]
        self.assertTrue(got and got[0].split(" (")[0] == "to" and "quince" not in got, got)

    def test_japanese_is_located_by_its_own_pieces(self):
        entries = [(1, "はし", "noun", "chopsticks", []), (2, "で", "particle", "with", []),
                   (3, "私", "pron", "I", []), (4, "は", "particle", "topic marker", []),
                   (5, "すし", "noun", "sushi", []), (6, "を", "particle", "object marker", []),
                   (7, "食べます", "verb", "to eat", []), (8, "犬", "noun", "dog", []),
                   (9, "が", "particle", "subject marker", []), (10, "好き", "adj", "liked", []),
                   (11, "です", "verb", "to be", []), (12, "とても", "adv", "very", []),
                   (13, "花", "noun", "flower", []), (14, "きれい", "adj", "pretty", [])]
        self.dictionary("ja", entries)
        rows = [("はしで私はすしを食べます。", "I eat sushi with chopsticks."),
                ("私は犬がとても好きです。", "I like dogs very much."),
                ("花はとてもきれいです。", "The flowers are very pretty."),
                ("私は花がとても好きです。", "I like flowers very much.")]
        self.corpus("ja", "en", rows)
        c = self.build("ja", "en")
        got = {s["src"]: s for s in self.sents(c, "すし")}
        s = got["はしで私はすしを食べます。"]
        self.assertEqual((s["at"], s["len"], s["form"]), (5, 2, "すし"))
        self.assertEqual(json.loads(s["others"])[:3], ["はし", "で", "私"])
        # the particles no sentence translates are grammar, no words of the door (the owner, 2026-12-03); で, whose
        # line says "with" as its sentence does, is taught it (the function-words brief, second round)
        for p in ("は", "を", "が"):
            self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key=?", (p,)).fetchone(), p)
        self.assertEqual([r[0] for r in c.execute("SELECT shown FROM trans WHERE key='で'")][:1], ["with"])


# THE READER'S AFFIX RULES AND JOINS IN THE GROUPING (wave 5, the owner's A1 and A2): forms the dictionary lists
# under no headword reach one through lib/lang/<code>.lookup.json, as the reader's lookup reaches them; a name
# is never peeled; Persian's می and نمی and its plural ها written apart are read with their neighbour.
PEDAR = [("پدرم هر روز صبح به کار می‌رود.", "My father goes to work every morning."),
         ("من پدرم را خیلی دوست دارم.", "I love my father very much."),
         ("پدرم دیروز یک ماشین نو خرید.", "My father bought a new car yesterday."),
         ("پدر او معلم یک مدرسه بزرگ است.", "His father is a teacher at a big school.")]
NAKARD = [("او دیروز کارش را تمام نکرد.", "He did not finish his work yesterday."),
          ("علی تکالیفش را هرگز درست نکرد.", "Ali never did his homework right."),
          ("مادرم آن روز هیچ کاری نکرد.", "My mother did nothing that day.")]
MARY = [("ماری امروز به مدرسه رفت.", "Mary went to school today."),
        ("من دیروز ماری را در بازار دیدم.", "I saw Mary in the market yesterday."),
        ("فکر می‌کنم ماری خیلی خسته است.", "I think Mary is very tired."),
        ("تام و ماری با هم کار می‌کنند.", "Tom and Mary work together."),
        ("کتاب ماری روی میز است.", "Mary's book is on the table.")]
SNAKE = [("یک مار بزرگ در باغ بود.", "There was a big snake in the garden."),
         ("مار زیر سنگ پنهان شد.", "The snake hid under the stone."),
         ("من از مار خیلی می‌ترسم.", "I am very afraid of snakes.")]
APART = [("من هر روز در خانه کار می کنم.", "I work at home every day."),
         ("من این کار را با دقت می کنم.", "I do this work carefully."),
         ("من همیشه به حرف تو گوش می کنم.", "I always listen to what you say."),
         ("شاعر از می ناب و ساقی گفت.", "The poet spoke of pure wine and the cupbearer."),
         ("کتاب ها روی میز بزرگ اتاق هستند.", "The books are on the big table of the room."),
         ("من کتاب ها را دیروز به او دادم.", "I gave him the books yesterday."),
         ("آن کتاب ها خیلی قدیمی و گران هستند.", "Those books are very old and expensive.")]
FA_DICT = [(1, "پدر", "noun", "father", []),
           (2, "کردن", "verb", "to do", ["کرد", "کنم"]),
           (3, "کرد", "noun", "Kurd", []),
           (4, "مار", "noun", "snake", []),
           (5, "می", "noun", "wine", []),
           (6, "ناب", "adj", "pure", []),
           (7, "کتاب", "noun", "book", []),
           (8, "کار", "noun", "work", [])]


class Grouping(Tree):
    def key_of(self, c, form):
        r = c.execute("SELECT key FROM form WHERE form = ?", (form,)).fetchone()
        return r[0] if r else None

    def test_a_form_no_row_names_is_grouped_by_the_affix_rules(self):
        # پدرم (my father) is in no form row: the clitic -am comes off as the reader takes it off, and the
        # sentence is پدر's, the word marked where it stands
        self.corpus("fa", "en", PEDAR + NAKARD + FA)
        self.dictionary("fa", FA_DICT)
        c = self.build("fa", "en")
        self.assertEqual(self.key_of(c, "پدرم"), "پدر")
        got = self.sents(c, "پدر")
        self.assertIn("پدرم", {s["form"] for s in got})
        for s in got:
            self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], s["form"])

    def test_a_verb_prefix_reaches_a_verb_and_nothing_else(self):
        # نکرد with na- off is کرد, which is a Kurd as well as the past stem of کردن: na- makes a verb
        # (fa.lookup.json `pos`), so the word is کردن
        self.corpus("fa", "en", PEDAR + NAKARD + FA)
        self.dictionary("fa", FA_DICT)
        c = self.build("fa", "en")
        self.assertEqual(self.key_of(c, "نکرد"), "کردن")
        self.assertIn("نکرد", {s["form"] for s in self.sents(c, "کردن")})

    def test_a_name_is_not_peeled(self):
        # ماری is Mary; with the final -i off it would be مار, a snake, and Mary's sentences the snake's
        self.corpus("fa", "en", MARY + SNAKE + FA)
        self.dictionary("fa", FA_DICT)
        c = self.build("fa", "en")
        self.assertIsNone(self.key_of(c, "ماری"))
        self.assertTrue(self.sents(c, "مار"))
        self.assertFalse([s for s in self.sents(c, "مار") if "Mary" in s["dst"]])

    def test_a_verb_prefix_written_apart_is_read_with_its_verb(self):
        # می کنم is کردن where it stands, marked as written; می ناب stays wine and pure
        # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
        # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
        self.addCleanup(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
        wordpack.RULE_MEND_TEXT = False
        self.corpus("fa", "en", APART + FA)
        self.dictionary("fa", FA_DICT)
        c = self.build("fa", "en")
        self.assertEqual(self.key_of(c, "میکنم"), "کردن")
        self.assertEqual(self.key_of(c, "می کنم"), "کردن")
        got = [s for s in self.sents(c, "کردن") if s["form"] == "می کنم"]
        self.assertTrue(got)
        for s in got:
            self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], "می کنم")
            self.assertNotIn("می", json.loads(s["others"]))          # the prefix is no other word of it
        self.assertEqual(self.key_of(c, "می"), "می")
        self.assertIsNone(self.key_of(c, "میناب"))
        # the typed answer is right written apart, joined, or with the joiner
        import wordgen
        learning = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
        for i in range(200):
            ex = wordgen.make(c, "کردن", learning, {"lang": "fa", "gloss": "en"}, set(), "s%d" % i)
            if ex["form"] == 2 and ex["answer"] == "می کنم":
                break
        else:
            self.fail("no typed cloze on می کنم")
        for typed in ("می کنم", "میکنم", "می‌کنم"):
            self.assertEqual(wordgen.judge("fa", ex["accept"], ex["near"], typed), "right", typed)
        self.assertIn("- [w] [میکنم]{tl}", ex["markdown"])

    def test_locate_finds_a_joined_form_where_it_is_written_apart(self):
        b = wordpack._Builder("fa", "en", None, None, None)
        b.apart = {"میکنم": {"می کنم"}}
        src = "من کار می کنم."
        at, n = b.locate(src, "میکنم")
        self.assertEqual(src[at:at + n], "می کنم")
        self.assertIsNone(b.locate(src, "میخورم"))

    def test_locate_with_no_forms_finds_nothing(self):
        # place()'s second try passes the word's forms, which may be none: that stopped a whole de-en build
        # (every outside collection ticked, a0.8.2) on sorting None by its length
        b = wordpack._Builder("de", "en", None, None, None)
        b.apart = {}
        self.assertIsNone(b.locate("Ich gehe nach Hause.", None, None, []))
        self.assertIsNone(b.locate("Ich gehe nach Hause.", None, None, ()))
        at, n = b.locate("Ich gehe nach Hause.", None, None, ["", "gehe"])
        self.assertEqual((at, n), (4, 4))

    def test_a_plural_written_apart_is_read_with_its_word(self):
        # کتاب ها is کتابها, as the reader's spoken pass reads it (spoken.join.suffix_words)
        # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
        # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
        self.addCleanup(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
        wordpack.RULE_MEND_TEXT = False
        self.corpus("fa", "en", APART + FA)
        self.dictionary("fa", FA_DICT)
        c = self.build("fa", "en")
        self.assertEqual(self.key_of(c, "کتابها"), "کتاب")
        got = [s for s in self.sents(c, "کتاب") if s["form"] == "کتاب ها"]
        self.assertTrue(got)
        for s in got:
            self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], "کتاب ها")

    def test_a_word_the_pack_joins_takes_no_rank_from_the_frequency_list(self):
        # subtitles write ها apart and the list counts it there (22nd in Persian's); the dictionary's
        # ها "yeah" took the rank of every plural and stood at level 1.  Ranked by the sentences left
        # it once the plurals are joined, it comes after the words it is written after
        self.corpus("fa", "en", APART + FA + [("ها، راست می گویی.", "Yeah, you are right.")])
        # (its meaning "yes" here: an interjection with no social word's meaning is no word of the pack, 3.7)
        self.dictionary("fa", FA_DICT + [(9, "ها", "intj", "yes", [])])
        with open(os.path.join(self.dirs["corpus"], "fa.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(["ها", "می", "کتاب", "کار", "پدر"]) + "\n")
        with patch.object(wordpack, "FREQ_COVER", 0.0):
            c = self.build("fa", "en")
        rank = dict(c.execute("SELECT key, rank FROM word"))
        self.assertIn("ها", rank)
        self.assertGreater(rank["ها"], rank["کتاب"])
        self.assertGreater(rank["ها"], rank["کار"])

    def test_a_german_noun_written_with_a_capital_is_no_name(self):
        # every German noun is written with a capital mid-sentence: the name test took Frau, Kind and
        # Haus out of the German pack (21,028 words; 28,789 with them), and Tom stays a name
        rows = [("Ich sehe die Frau jeden Tag im Park.", "I see the woman every day in the park."),
                ("Die alte Frau wohnt neben uns.", "The old woman lives next to us."),
                ("Er hilft der Frau mit den Taschen.", "He helps the woman with the bags."),
                ("Heute besucht Tom seine Mutter.", "Today Tom visits his mother."),
                ("Ich habe Tom gestern gesehen.", "I saw Tom yesterday."),
                ("Wir warten hier auf Tom.", "We are waiting here for Tom.")]
        self.corpus("de", "en", rows)
        self.dictionary("de", [(1, "Frau", "noun", "woman", ["Frauen"]), (2, "Mutter", "noun", "mother", []),
                               (3, "Tom", "name", "a male given name", [])])
        c = self.build("de", "en")
        keys = {k for (k,) in c.execute("SELECT key FROM word")}
        self.assertIn("frau", keys)
        self.assertNotIn("tom", keys)

    def test_a_form_written_small_is_the_verb_s_and_not_the_capitalised_noun_s(self):
        # macht is a form of machen where the text writes it small, and Macht "power" only with its capital:
        # the folded form had grouped habe, muss, würde and macht under Habe, Muss, Würde and Macht
        rows = [("Er macht jeden Morgen seine Hausaufgaben.", "He does his homework every morning."),
                ("Sie macht heute einen Kuchen.", "She is making a cake today."),
                ("Das macht mir wirklich Spaß.", "That is really fun for me."),
                ("Was macht dein Bruder jetzt?", "What is your brother doing now?"),
                ("Die Macht des Königs war groß.", "The king's power was great."),
                ("Er hat keine Macht über uns.", "He has no power over us.")]
        self.corpus("de", "en", rows)
        self.dictionary("de", [(1, "machen", "verb", "to make, to do", ["macht", "machte"]),
                               (2, "Macht", "noun", "power, might", ["Mächte"])])
        c = self.build("de", "en")
        self.assertEqual(self.key_of(c, "macht"), "machen")

    def test_a_name_behind_an_elision_is_kept_and_a_surname_page_is_not_a_name(self):
        # dell'India is one token written small first: the capital after the apostrophe makes it a name, so
        # it is not peeled to indio; dell'acqua is the surname Dell'Acqua's page in the dictionary, and in
        # its sentences "of the water", so it is acqua's
        rows = [("Ho letto la storia dell'India ieri sera.", "I read the history of India last night."),
                ("Il clima dell'India è molto caldo d'estate.", "India's climate is very hot in summer."),
                ("La capitale dell'India è una città enorme.", "The capital of India is a huge city."),
                ("Vorrei un bicchiere dell'acqua fresca, per favore.", "I would like a glass of the fresh water, please."),
                ("La temperatura dell'acqua è perfetta oggi.", "The water's temperature is perfect today."),
                ("Il colore dell'acqua del lago è verde.", "The colour of the lake's water is green.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(21, "acqua", "noun", "water", []),
                                              (22, "indio", "adj", "Indian (of the Americas)", ["india"]),
                                              (23, "Dell'Acqua", "name", "a surname", [])])
        c = self.build()
        self.assertEqual(self.key_of(c, "dell'acqua"), "acqua")
        self.assertIsNone(self.key_of(c, "dell'india"))

    def test_an_abbreviation_row_or_a_lone_letter_groups_nothing(self):
        # ad is "to" before a vowel and the initialism of amministratore delegato; c is the letter's page and
        # cavallo's abbreviation: neither row makes the sentence that word's (lane Q: lira and cavallo ranked
        # among Italian's forty commonest words through l and c)
        rows = [("Domani vado ad abitare in una casa nuova.", "Tomorrow I am going to live in a new house."),
                ("Lui ha insegnato ad ascoltare ai suoi figli.", "He taught his children to listen."),
                ("Siamo andati ad Ancona con il treno.", "We went to Ancona by train."),
                ("La lettera c si scrive come in inglese.", "The letter c is written as in English."),
                ("Nel mio nome la c è sempre dura.", "In my name the c is always hard."),
                ("Questa c sembra quasi una o qui.", "This c looks almost like an o here.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(31, "amministratore delegato", "noun", "chief executive", ["ad"]),
                                              (32, "a", "prep", "to, at", ["ad"]),
                                              (33, "cavallo", "noun", "horse", ["c"]),
                                              (34, "c", "character", "the letter c", [])])
        import sqlite3
        d = sqlite3.connect(lookup.path_for("it"))
        d.execute("UPDATE form SET note = 'abbreviation, initialism' WHERE form = 'ad' AND entry_id = 31")
        d.execute("UPDATE form SET note = 'abbreviation spelling' WHERE form = 'c' AND entry_id = 33")
        d.execute("UPDATE form SET note = 'alternative' WHERE form = 'ad' AND entry_id = 32")
        d.commit()
        d.close()
        c = self.build()
        # (a, a preposition, is grammar and left out of the pack; ad is no other word's)
        self.assertNotEqual(self.key_of(c, "ad"), "amministratore delegato")
        self.assertFalse(self.sents(c, "amministratore delegato"))
        self.assertIsNone(self.key_of(c, "c"))
        self.assertFalse(self.sents(c, "cavallo"))

    def test_italian_forms_reach_their_word_through_the_rules(self):
        # comprata is in no form row; its feminine -a comes off and the participle's -o goes back (it.lookup.json)
        rows = [("La casa è stata comprata da mio padre ieri.", "The house was bought by my father yesterday."),
                ("Quella macchina rossa è stata comprata a Roma.", "That red car was bought in Rome."),
                ("La torta è stata comprata stamattina in centro.", "The cake was bought this morning downtown.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(20, "comprare", "verb", "to buy", ["comprato", "compro"])])
        c = self.build()
        self.assertEqual(self.key_of(c, "comprata"), "comprare")
        self.assertIn("comprata", {s["form"] for s in self.sents(c, "comprare")})



class WhichWord(Tree):
    """a0.8.0's second round, lane B: the word a form belongs to (2.1-2.5, 3.3) and what is a word of the
    pack (3.1, 3.2, 3.4, 3.5, 3.7, 7.2)."""

    def loaded(self, code, gloss="en"):
        """A builder that has read the words (gloss_pass and load_words), as the build does first."""
        b = wordpack._Builder(code, gloss, lambda *_a: None, None, None)
        b.c = wordpack._ro(corpus.path_for(code, gloss))
        self.addCleanup(b.c.close)
        tabs = wordpack._tables(b.c)
        b.numbers = {"src_no", "dst_no"} <= wordpack._cols(b.c, "pair")
        b.pivots = {"pivot", "ptok"} <= tabs
        b.gloss_pass(lambda _x: None)
        b.load_words(lambda _x: None)
        return b

    def key_of(self, c, form):
        r = c.execute("SELECT key FROM form WHERE form = ?", (form,)).fetchone()
        return r[0] if r else None

    # -- 2.1: the sentences say which word -----------------------------------------------------------
    CA_SOC = [("Jo soc el teu amic de sempre.", "I am your friend forever."),
              ("Ara soc molt feliç aquí.", "Now I am very happy here."),
              ("No soc el teu germà gran.", "I am not your older brother."),
              ("Avui soc a casa tot el dia.", "Today I am at home all day."),
              ("Encara soc jove per això.", "I am still young for that."),
              ("Potser soc massa cansat ara.", "Maybe I am too tired now.")]
    CA_FILL = [("El gat dorm al sofà.", "The cat sleeps on the sofa."),
               ("La nena llegeix un llibre.", "The girl reads a book."),
               ("Mengem pa cada matí.", "We eat bread every morning."),
               ("El tren surt a les vuit.", "The train leaves at eight."),
               ("Tinc una casa nova.", "I have a new house."),
               ("Ell escriu una carta.", "He writes a letter.")]
    CA_DICT = [(1, "soc", "noun", "stump, stub", ["socs"]),
               (2, "ser", "verb", "to be", ["soc", "és", "som", "era"]),
               (3, "gat", "noun", "cat", []), (4, "llibre", "noun", "book", [])]

    def test_a_form_whose_sentences_all_say_another_word_is_that_word(self):
        # Catalan soc has a page of its own (a stump) and is "I am" in every sentence: ser's, not the stump's
        self.corpus("ca", "en", self.CA_SOC + self.CA_FILL)
        self.dictionary("ca", self.CA_DICT)
        b = self.loaded("ca")
        self.assertEqual(b.form_key["soc"], "ser")
        self.assertEqual(b.regrouped.get("soc"), "ser")
        self.assertEqual(b.contested["soc"], {"soc": 0, "ser": 6})

    def test_a_word_whose_own_spelling_went_to_another_word_takes_no_list_rank_from_it(self):
        # the list's line of soc is ser's once soc is ser's: the stump, left with its plural, ranks by the corpus
        self.corpus("ca", "en", self.CA_SOC + self.CA_FILL + [("Hi ha socs al bosc.", "There are stumps in the wood.")])
        self.dictionary("ca", self.CA_DICT)
        with open(os.path.join(self.dirs["corpus"], "ca.freq.txt"), "w", encoding="utf-8") as f:
            f.write("soc\nel\nun\n")
        with patch.object(wordpack, "FREQ_COVER", 0.0):
            b = self.loaded("ca")
        self.assertEqual(b.words["ser"].freq, 1)
        self.assertIsNone(b.words["soc"].freq)
        self.assertGreater(b.words["soc"].rank, b.words["ser"].rank)

    def test_a_regrouped_form_is_found_under_its_word_only(self):
        # the pack's form table gives soc to ser alone: the stump, kept for its plural, is not found by it
        self.corpus("ca", "en", self.CA_SOC + self.CA_FILL + [("Hi ha socs al bosc.", "There are stumps in the wood."),
                                                              ("Els socs són vells.", "The stumps are old."),
                                                              ("Cremem els socs secs.", "We burn the dry stumps.")])
        self.dictionary("ca", self.CA_DICT)
        c = self.build("ca", "en")
        self.assertEqual(sorted(k for (k,) in c.execute("SELECT key FROM form WHERE form = 'soc'")), ["ser"])
        self.assertEqual(self.key_of(c, "socs"), "soc")

    def test_english_i_is_a_pronoun_and_no_name(self):
        rows = [("Tom and I went home.", "Tom e io siamo andati a casa."),
                ("Yesterday I saw a dog.", "Ieri io ho visto un cane."),
                ("Now I am tired.", "Ora io sono stanco."),
                ("Today I work at home.", "Oggi io lavoro a casa.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(3, "I", "pron", "The speaker or writer", []), (4, "i", "character", "the letter i", [])])
        add_tables(lookup.path_for("en"), [(3, 0, 0, "the speaker", "it", "io")])
        c = self.build("en", "it")
        self.assertIn("i", {k for (k,) in c.execute("SELECT key FROM word")})

    def test_a_headword_in_another_script_groups_no_form_of_the_language(self):
        # the Chinese dictionary lists 苏 as a form of "so" (a romanised page): a form of the language's own
        # script is no form of a headword written in another one (3.5); here in Hindi, whose corpus cuts here
        rows = [("मैं घर जा रहा हूँ।", "I am going home."), ("वह घर पर है।", "He is at home."),
                ("हमारा घर बड़ा है।", "Our house is big.")]
        self.corpus("hi", "en", rows)
        self.dictionary("hi", [(1, "ghar", "romanization", "romanization of घर", ["घर"]),
                               (2, "so", "noun", "a Latin page", ["घर"])])
        b = self.loaded("hi")
        self.assertNotEqual(b.form_key.get("घर"), "so")
        self.assertNotIn("so", b.words)

    def test_a_word_made_from_an_affix_s_entry_is_written_as_its_word(self):
        self.corpus("en", "it", [("The gate is open.", "Il cancello è aperto.")])
        self.dictionary("en", [(1, "-gate", "suffix", "a scandal", []), (2, "gate", "noun", "a door in a fence", [])])
        b = self.loaded("en", "it")
        w = b._word_for(1, {})
        self.assertEqual((w.key, w.head, w.entries), ("gate", "gate", [2]))

    def test_a_form_whose_sentences_say_its_own_page_stays_there(self):
        rows = [("Vam tallar el soc vell.", "We cut the old stump."),
                ("El soc del pi és gran.", "The pine stump is big."),
                ("Seu sobre el soc, si us plau.", "Sit on the stump, please.")]
        self.corpus("ca", "en", rows + self.CA_FILL)
        self.dictionary("ca", self.CA_DICT)
        b = self.loaded("ca")
        self.assertEqual(b.form_key["soc"], "soc")
        self.assertNotIn("soc", b.regrouped)

    # -- 2.2: German case, sentence by sentence ------------------------------------------------------
    DE_MACHT = [("Er macht jeden Morgen seine Hausaufgaben.", "He does his homework every morning."),
                ("Sie macht heute einen Kuchen.", "She is making a cake today."),
                ("Was macht dein Bruder jetzt?", "What is your brother doing now?"),
                ("Das macht er immer so.", "He always does that like that."),
                ("Er hat keine Macht über uns.", "He has no power over us."),
                ("Die Macht des Königs war groß.", "The king's power was great."),
                ("Macht ist nicht alles im Leben.", "Power is not everything in life."),
                ("Macht euch keine Sorgen.", "Do not worry.")]
    DE_DICT = [(1, "machen", "verb", "to make, to do", ["macht", "machte"]),
               (2, "Macht", "noun", "power, might", ["Mächte"]),
               (3, "Sorge", "noun", "worry, care", ["Sorgen"])]

    def test_a_german_noun_and_a_verb_form_are_told_apart_by_the_capital_and_the_translation(self):
        # macht is machen's where it is written small; Macht "power" is the noun's mid-sentence, and at a
        # sentence's start where the translation says power ("Macht ist nicht alles"); "Macht euch keine
        # Sorgen" says neither and goes with the form's habit, which is small
        self.corpus("de", "en", self.DE_MACHT)
        self.dictionary("de", self.DE_DICT)
        c = self.build("de", "en")
        noun = {s["dst"] for s in self.sents(c, "macht")}
        verb = {s["dst"] for s in self.sents(c, "machen")}
        self.assertEqual(noun, {"He has no power over us.", "The king's power was great.",
                                "Power is not everything in life."})
        self.assertIn("He does his homework every morning.", verb)
        self.assertFalse(noun & verb)
        for s in self.sents(c, "macht"):
            self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], "Macht")
        self.assertEqual(wordpack.about("de", "en")["has"]["split_by_case"], 3)

    # -- 2.3, 2.4, 2.5 --------------------------------------------------------------------------------
    def test_a_persian_colloquial_form_stays_a_word_of_its_own(self):
        # S1 Decided 7 (2026-12-04): Persian colloquial forms stay words of their own; the reader's normaliser
        # (lib/spoken.py), which reads کنه as کند, groups nothing in a pack.  کنه is "(he) does" in every
        # sentence here, and still it is کنه's, never کردن's -- the dictionary does not make it a form of کردن
        rows = [("نمی دونم چی کار کنه.", "I don't know what he should do."),
                ("اون باید این کار رو کنه.", "He has to do this."),
                ("بذار هر کاری می خواد کنه.", "Let him do whatever he wants.")]
        self.corpus("fa", "en", rows + FA)
        self.dictionary("fa", [e for e in FA_DICT if e[1] != "کردن"] + [(2, "کردن", "verb", "to do", ["کرد", "کنم", "کند"]),
                                                                (50, "کنه", "noun", "tick (arachnid)", [])])
        b = self.loaded("fa")
        self.assertEqual(b.form_key["کنه"], "کنه")
        self.assertNotIn("کنه", b.regrouped)
        self.assertNotIn("کردن", b.contested.get("کنه", {}))

    # many translations say "do" whatever their Persian is: "to do" is in them by chance as often as not
    FA_DO = [("تو امروز خیلی %s دیدی." % w, "Do you see the %s today?" % w)
             for w in ("خانه", "باغ", "دریا", "کوه", "شهر", "رود", "ماه", "ابر", "گل", "سنگ",
                       "درخت", "اسب", "سگ", "گربه", "میز", "در", "راه", "پل", "دشت", "برف")]

    def test_a_form_whose_own_page_no_sentence_names_goes_to_the_word_the_table_inflects_it_from(self):
        # کرد is "Kurd" on its own page and the past of کردن in its forty sentences; a compound verb's
        # translation seldom says "do" (3 of 40), and "do" is in half the corpus's translations anyway
        verbs = ("سعی", "دعوت", "شروع", "صحبت", "کار", "فکر", "گریه", "عادت", "پیدا", "باور")
        rows = [("او دیروز %s کرد و رفت %d." % (verbs[i % 10], i), "She tried and left %d." % i) for i in range(37)]
        rows += [("او کار را کرد %d." % i, "He did do the work %d." % i) for i in range(3)]
        self.corpus("fa", "en", rows + self.FA_DO + FA)
        self.dictionary("fa", FA_DICT)
        b = self.loaded("fa")
        self.assertEqual(b.contested["کرد"]["کرد"], 0)
        self.assertEqual(b.form_key["کرد"], "کردن")

    def test_a_form_of_several_headwords_with_one_meaning_is_contested(self):
        # نیست is a form of هست, بودن and هستن, all "to be", and of its own page "annihilated": two readings
        # under four headwords -- not a paradigm the sentences cannot tell apart
        rows = [("او امروز اینجا نیست %d." % i, "He is not here today %d." % i) for i in range(12)]
        self.corpus("fa", "en", rows + FA)
        self.dictionary("fa", FA_DICT + [(60, "نیست", "adj", "annihilated", []),
                                         (61, "هست", "verb", "there is, is", ["نیست"]),
                                         (62, "بودن", "verb", "to be", ["نیست", "باشد"]),
                                         (63, "هستن", "verb", "to be", ["نیست"]),
                                         (64, "است", "verb", "is", ["نیست"])])
        b = self.loaded("fa")
        # the four "to be" are one reading, named in every sentence; its own page in none
        self.assertEqual(b.contested["نیست"], {"نیست": 0, "هست": 12, "بودن": 12, "هستن": 12, "است": 12})
        # and among the one reading's headwords the one the corpus itself writes most (است, in FA) is chosen
        # (`by_dict`: its own page first, then the headword's count in the corpus, then the dictionary's order)
        self.assertEqual(b.form_key["نیست"], "است")

    def test_an_ok_is_a_social_word(self):
        # باشه "Used to indicate acknowledgement or acceptance. OK" is taught, as yes and hello are
        rows = [("باشه، بریم %d." % i, "OK, let's go %d." % i) for i in range(4)]
        self.corpus("fa", "en", rows + FA)
        self.dictionary("fa", FA_DICT + [(70, "باشه", "intj", "Used to indicate acknowledgement or acceptance. OK", []),
                                         (71, "باشه", "noun", "sparrowhawk", [])])
        b = self.loaded("fa")
        self.assertIn("باشه", b.words)
        self.assertFalse(b.interjections)
        # and it is glossed "OK", the note's own gloss, not its other page's sparrowhawk
        c = self.build("fa", "en")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key = 'باشه'").fetchone()[0], "OK")

    def test_an_arabic_form_with_a_word_attached_goes_to_the_peeled_word(self):
        # وقد has a page of its own (to kindle); "and he has ..." in its sentences is قد after و
        rows = [("وقد وصل الرجل الى البيت.", "And the man has arrived home."),
                ("وقد قال ذلك امس.", "And he has said that yesterday."),
                ("وقد ذهبت الى المدرسة.", "And she has gone to school."),
                ("وقد اكل الولد الخبز.", "And the boy has eaten the bread."),
                ("وقد كتب رسالة طويلة.", "And he has written a long letter."),
                ("وقد شرب الماء البارد.", "And he has drunk the cold water."),
                ("وقد فتح الباب ببطء.", "And he has opened the door slowly."),
                ("وقد نام الطفل مبكرا.", "And the child has slept early."),
                ("وقد رأيت القمر الليلة.", "And I have seen the moon tonight."),
                ("وقد سمعت الخبر اليوم.", "And I have heard the news today.")]
        fill = [("البيت كبير.", "The house is big."), ("الولد صغير.", "The boy is small."),
                ("الماء بارد.", "The water is cold."), ("القمر جميل.", "The moon is beautiful."),
                ("الرجل طويل.", "The man is tall."), ("الكتاب جديد.", "The book is new.")] * 3
        self.corpus("ar", "en", rows + fill)
        self.dictionary("ar", [(1, "وقد", "verb", "to kindle, to light (a fire)", []),
                               (2, "قد", "particle", "has, have (with the perfect)\nmay, might", []),
                               (3, "بيت", "noun", "house", []), (4, "ماء", "noun", "water", [])])
        b = self.loaded("ar")
        self.assertEqual(b.form_key["وقد"], "قد")

    def test_a_page_that_is_only_another_word_s_spelling_joins_that_word(self):
        # bel is "preconsonantal form of bello": its sentences, its rank and its gloss are bello's
        rows = [("Che bel giorno oggi!", "What a beautiful day today!"),
                ("Ha un bel giardino.", "He has a beautiful garden."),
                ("Il tempo è bello.", "The weather is beautiful.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(60, "bello", "adj", "beautiful, nice", ["bella"]),
                                              (61, "bel", "adj", "preconsonantal form of bello", [])])
        c = self.build()
        self.assertEqual(self.key_of(c, "bel"), "bello")
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key = 'bel'").fetchone())
        self.assertIn("bel", {s["form"] for s in self.sents(c, "bello")})

    def test_a_spelling_s_page_joins_its_word_in_every_language(self):
        # 2.5 "For every language": Hindi's nuqtaless forms (the brief's own), Persian's unhamzated one,
        # English's alternative spelling -- each page's sentences are its word's, and it is no word apart
        cases = {
            "hi": ([("मुझे पानी की जरूरत है।", "I need water."), ("उसे मदद की जरूरत है।", "He needs help."),
                    ("हमें समय की ज़रूरत है।", "We need time."), ("यह घर बड़ा है।", "This house is big."),
                    ("वह घर पर है।", "He is at home.")],
                   [(1, "ज़रूरत", "noun", "need, necessity", []), (2, "जरूरत", "noun", "nuqtaless form of ज़रूरत", []),
                    (3, "घर", "noun", "house, home", [])], "जरूरत", "ज़रूरत"),
            "fa": ([("این کار استمنا است.", "This act is masturbation."), ("او از استمنا گفت.", "He spoke of masturbation."),
                    ("کتاب استمناء را خواند.", "He read the book on masturbation."), ("این کتاب خوب است.", "This book is good."),
                    ("کتاب روی میز است.", "The book is on the table.")],
                   [(1, "استمناء", "noun", "masturbation", []), (2, "استمنا", "noun", "unhamzated form of استمناء", []),
                    (3, "کتاب", "noun", "book", [])], "استمنا", "استمناء"),
            "en": ([("The colour of the sky is blue.", "Il colore del cielo è blu."),
                    ("What colour is your car?", "Di che colore è la tua macchina?"),
                    ("I like the color red.", "Mi piace il colore rosso."), ("The sky is blue.", "Il cielo è blu."),
                    ("My car is red.", "La mia macchina è rossa.")],
                   [(1, "color", "noun", "The property of light", []), (2, "colour", "noun", "Alternative spelling of color", []),
                    (3, "sky", "noun", "The air above", [])], "colour", "color")}
        for code, (rows, entries, form, word) in cases.items():
            with self.subTest(code):
                self.tearDown()
                self.setUp()
                gloss = "it" if code == "en" else "en"
                self.corpus(code, gloss, rows)
                self.dictionary(code, entries)
                with patch.object(wordpack, "GRAMMAR_RANK", 0):
                    c = self.build(code, gloss)
                self.assertEqual(self.key_of(c, form), word)
                self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key = ?", (form,)).fetchone())
                self.assertIn(form, {s["form"] for s in self.sents(c, word)})

    # -- 3.3: names -------------------------------------------------------------------------------------
    def test_an_english_name_with_a_noun_page_is_a_name(self):
        # George has a page as a noun too (a slang word); English does not write its nouns with a capital, so
        # the name test is asked, and its capital mid-sentence says name
        rows = [("I saw George at the station yesterday.", "Ho visto George alla stazione ieri."),
                ("Tell George that dinner is ready.", "Di' a George che la cena è pronta."),
                ("We are waiting for George here.", "Aspettiamo George qui."),
                ("The dog sleeps on the sofa.", "Il cane dorme sul divano."),
                ("My dog is very old.", "Il mio cane è molto vecchio."),
                ("Your dog runs fast.", "Il tuo cane corre veloce.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(1, "George", "noun", "an automatic pilot (slang)", []),
                               (2, "George", "name", "a male given name", []),
                               (3, "dog", "noun", "a domesticated canine", ["dogs"])])
        c = self.build("en", "it")
        keys = {k for (k,) in c.execute("SELECT key FROM word")}
        self.assertNotIn("george", keys)

    def test_a_german_word_with_a_noun_page_among_others_is_no_name(self):
        # plan is the adjective "flat" and Plan "plan": one word, written with its capital mid-sentence
        rows = [("Wir haben einen Plan für morgen.", "We have a plan for tomorrow."),
                ("Der Plan ist sehr einfach.", "The plan is very simple."),
                ("Er hat keinen guten Plan.", "He has no good plan."),
                ("Ich mag deinen Plan nicht.", "I don't like your plan.")]
        self.corpus("de", "en", rows)
        self.dictionary("de", [(1, "plan", "adj", "flat, level", []), (2, "Plan", "noun", "plan, scheme", ["Pläne"])])
        c = self.build("de", "en")
        self.assertIn("plan", {k for (k,) in c.execute("SELECT key FROM word")})

    def test_a_german_noun_with_a_name_page_that_its_translation_keeps_is_a_name(self):
        # Charlotte is a dessert's page and a name's: the translation writes Charlotte as it is, so a name;
        # Zeit has a name's page (the newspaper) and is "time" in the translation, so a word
        rows = [("Ich habe Charlotte gestern gesehen.", "I saw Charlotte yesterday."),
                ("Wir warten auf Charlotte.", "We are waiting for Charlotte."),
                ("Das Buch gehört Charlotte.", "The book belongs to Charlotte."),
                ("Ich habe keine Zeit heute.", "I have no time today."),
                ("Wir haben viel Zeit.", "We have a lot of time."),
                ("Die Zeit vergeht schnell.", "Time passes quickly.")]
        self.corpus("de", "en", rows)
        self.dictionary("de", [(1, "Charlotte", "noun", "charlotte (dessert)", []),
                               (2, "Charlotte", "name", "a female given name", []),
                               (3, "Zeit", "noun", "time", ["Zeiten"]), (4, "Zeit", "name", "a newspaper", []),
                               (5, "Buch", "noun", "book", [])])
        c = self.build("de", "en")
        keys = {k for (k,) in c.execute("SELECT key FROM word")}
        self.assertNotIn("charlotte", keys)
        self.assertIn("zeit", keys)

    # -- 3.1: the grammar filter by the sentences ----------------------------------------------------------
    def test_a_word_with_a_grammar_page_stays_when_its_sentences_use_a_content_meaning(self):
        # know has a page as a particle too (y'know); its sentences say sai and sa, which the Italian
        # dictionary gives as forms of sapere, the word the verb's table names.  I is a pronoun and stays
        rows = [("I know the answer.", "Io so la risposta."),
                ("Do you know where he is?", "Sai dove si trova?"),
                ("You know that I am right.", "Sai che ho ragione."),
                ("You know my sister.", "Sai mia sorella."),
                ("You know the city well.", "Sai bene la città."),
                ("She does not know the way.", "Lei non sa la strada."),
                ("He does not know my name.", "Lui non sa il mio nome."),
                ("I know your brother.", "Io so tuo fratello.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "know", "verb", "To perceive the truth of something.", ["knows", "knew"]),
                               (2, "know", "particle", "(colloquial) Used as a filler: you know", []),
                               (3, "I", "pron", "The speaker or writer", []),
                               (4, "I", "particle", "(dialectal) in", [])])
        add_tables(lookup.path_for("en"), [(1, 0, 0, "be certain", "it", "sapere"),
                                           (3, 0, 0, "the speaker", "it", "io")])
        self.dictionary("it", [(1, "sapere", "verb", "to know", ["so", "sai", "sa", "sanno"])])
        c = self.build("en", "it")
        keys = {k for (k,) in c.execute("SELECT key FROM word")}
        self.assertIn("know", keys)
        self.assertIn("i", keys)

    def test_a_numeral_stays_whatever_its_other_pages_and_up_keeps_its_adverb(self):
        # 3.1: "A pronoun and a numeral always stay": one also has a particle's page ("a, an"), and every
        # sentence translates it un/uno, an Italian article -- the grammar line named in each -- and it stays.
        # up, a preposition and an adverb, stays with sentences that say su (one of 3.1's list: know, can, out,
        # up, off, one, times)
        rows = [("I have one dog.", "Ho un cane."), ("Give me one book.", "Dammi un libro."),
                ("She has one brother.", "Lei ha un fratello."), ("We want one apple.", "Vogliamo una mela."),
                ("Look up.", "Guarda su."), ("Go up now.", "Vai su adesso."), ("Come up here.", "Vieni su qui."),
                ("The dog is big.", "Il cane è grande."), ("The book is old.", "Il libro è vecchio.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "one", "num", "The number 1.", []),
                               (2, "one", "particle", "a, an (indefinite)", []),
                               (3, "up", "prep", "From a lower to a higher point on.", []),
                               (4, "up", "adv", "To a higher place.", []),
                               (5, "dog", "noun", "A mammal.", []), (6, "book", "noun", "A collection of pages.", [])])
        add_tables(lookup.path_for("en"), [(2, 0, 0, "indefinite", "it", "uno"), (2, 0, 0, "indefinite", "it", "un"),
                                           (4, 0, 0, "higher", "it", "su"), (5, 0, 0, "animal", "it", "cane"),
                                           (6, 0, 0, "pages", "it", "libro")])
        c = self.build("en", "it")
        keys = {k for (k,) in c.execute("SELECT key FROM word")}
        self.assertIn("one", keys)
        self.assertIn("up", keys)

    def test_a_gloss_verb_s_forms_are_all_read_however_many(self):
        # potere has 256 forms in the Italian dictionary and posso came after the 200th: can, whose
        # sentences say posso and puoi, was left out as grammar for its page as a particle
        rows = [("I can swim.", "Posso nuotare."), ("I can see the sea.", "Posso vedere il mare."),
                ("Can you help me?", "Puoi aiutarmi?"), ("You can come.", "Puoi venire."),
                ("I can read the book.", "Posso leggere il libro."),
                ("You can stay here.", "Puoi restare qui.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "can", "verb", "To be able to.", ["could"]),
                               (2, "can", "particle", "(dialectal) a particle", [])])
        add_tables(lookup.path_for("en"), [(1, 0, 0, "be able", "it", "potere")])
        many = ["poter%03d" % i for i in range(300)]
        self.dictionary("it", [(1, "potere", "verb", "to be able", many + ["posso", "puoi"])])
        c = self.build("en", "it")
        self.assertIn("can", {k for (k,) in c.execute("SELECT key FROM word")})

    # -- 3.2: the frequency list where the corpus agrees ---------------------------------------------------
    def test_a_list_word_the_corpus_barely_has_ranks_by_the_corpus(self):
        # the list puts t (don't cut at the apostrophe) third; the corpus has it once among words that have
        # hundreds: it ranks where the corpus's counts fall to one
        import itertools
        letters = "bcdfglmnprstvz"
        names = ["".join(p) + "a" for p in itertools.product(letters, "aeiou", "lnr")][:150]
        rows = []
        for i, w in enumerate(names):
            rows += [("%s %s." % (w, w), "%s." % w)] * max(1, 150 - i)
        rows.append(("ott ott t.", "t."))
        self.corpus("it", "en", rows)
        with open(os.path.join(self.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(names[:2] + ["t"] + names[2:]) + "\n")
        b = self.loaded("it")
        self.assertEqual(b.words[names[0]].rank, 1)
        self.assertGreater(b.words["t"].rank, 140)
        self.assertIn("t", b.list_moved)
        self.assertNotIn(names[2], b.list_moved)
        self.assertEqual(b.has["list_ranks_not_believed"], len(b.list_moved))

    def test_a_split_word_ranks_beside_a_word_the_corpus_moved_past_the_list(self):
        # German (2.2's noun split from a verb form): a split word's rank is read from the
        # list's neighbours, and one of them had just been moved past the end of the list (freq None): the
        # build stopped on None + 0.5.  Every count a split word may have gets a rank or None, never an error
        import types
        def word(k, freq, count):
            return types.SimpleNamespace(key=k, freq=freq, count=count)
        fake = types.SimpleNamespace(social=lambda w: False, has={})
        for n in range(1, 2100, 3):
            words = {"w%03d" % i: word("w%03d" % i, i + 1, 2000 - 10 * i) for i in range(119)}
            words["last"] = word("last", 120, 1)          # the corpus barely has it: past the list's end
            words["split"] = word("split", None, n)
            wordpack._Builder.corpus_rank(fake, words, {"split"})
            self.assertIsNone(words["last"].freq)
            self.assertTrue(words["split"].freq is None or words["split"].freq > 0, n)

    # -- 3.4, 3.5, 3.7 ---------------------------------------------------------------------------------------
    def test_a_form_that_is_only_an_affix_s_page_is_no_word(self):
        rows = [("Lui è il mio ex da anni.", "He has been my ex for years."),
                ("La sua ex vive a Roma.", "His ex lives in Rome."),
                ("Ho visto il tuo ex ieri.", "I saw your ex yesterday.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(70, "ex-", "prefix", "former", [])])
        b = self.loaded("it")
        self.assertIn("ex", b.not_words)
        self.assertNotIn("ex", b.form_key)
        self.assertNotIn("ex", b.peeled)

    def test_a_form_in_another_script_is_no_word_and_counts_as_a_name(self):
        rows = [("Lui dice привет ogni mattina.", "He says hello every morning."),
                ("Lei ha scritto привет sul foglio.", "She wrote hello on the sheet."),
                ("Il bambino dice привет a tutti.", "The child says hello to everyone.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        b = self.loaded("it")                     # no dictionary: every form was a word
        self.assertNotIn("привет", b.words)
        self.assertIn("привет", b.names)
        self.assertEqual(b.flevel["привет"], 0)
        self.dictionary("it", ITALIAN_DICT)
        b = self.loaded("it")
        self.assertNotIn("привет", b.form_key)
        self.assertIn("привет", b.names)

    def test_a_form_with_no_letter_is_no_word(self):
        # 24/7 and 9/11 have pages in the English dictionary (3.6); they are digits, not words to learn
        rows = [("Our store is open 24/7 for you.", "Il nostro negozio è aperto sempre per te."),
                ("The help line works 24/7 now.", "La linea di aiuto funziona sempre adesso."),
                ("Where were you on 9/11 then?", "Dov'eri l'11 settembre allora?")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "24/7", "adv", "all the time", []), (2, "9/11", "noun", "the attacks", [])])
        b = self.loaded("en", "it")
        self.assertEqual({f for f in ("24/7", "9/11") if f in b.form_key}, set())
        self.assertIn("24/7", b.names)

    def test_an_interjection_is_left_out_unless_it_is_a_social_word(self):
        rows = [("Boh, non lo so.", "Dunno, I don't know."), ("Boh, chi lo sa?", "Who knows?"),
                ("Lui ha detto boh.", "He said dunno."),
                ("Ciao, come stai?", "Hello, how are you?"), ("Ciao a tutti!", "Hello everyone!"),
                ("Lei mi ha detto ciao.", "She said hello to me.")]
        self.corpus("it", "en", rows + CANE + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(80, "boh", "intj", "dunno, who knows", []),
                                              (81, "boh", "noun", "a shrug", []),
                                              (82, "ciao", "intj", "hello!/goodbye!", [])])
        b = self.loaded("it")
        self.assertNotIn("boh", b.words)
        self.assertIn("boh", b.names)
        self.assertEqual(b.interjections, {"boh"})
        self.assertIn("ciao", b.words)

    def test_a_social_word_stays_whatever_the_gloss_language(self):
        # 3.7: "read against the dictionary's English meaning whatever the gloss language": Spanish hola and
        # Catalan adeu glossed in French and in Italian stay; uf ("phew") goes as boh does
        cases = {("es", "fr"): ([("Hola, ¿cómo estás?", "Salut, comment vas-tu ?"), ("Hola a todos.", "Salut tout le monde."),
                                 ("Ella me dijo hola.", "Elle m'a dit salut."), ("Uf, qué calor.", "Ouf, quelle chaleur."),
                                 ("Uf, estoy cansado.", "Ouf, je suis fatigué."), ("Él dijo uf.", "Il a dit ouf."),
                                 ("El perro duerme.", "Le chien dort."), ("El perro es grande.", "Le chien est grand.")],
                                [(1, "hola", "intj", "hello", []), (2, "uf", "intj", "phew", []),
                                 (3, "perro", "noun", "dog", [])], "hola", "uf"),
                 ("ca", "it"): ([("Adeu, fins demà.", "Ciao, a domani."), ("Adeu a tothom.", "Ciao a tutti."),
                                 ("Em va dir adeu.", "Mi ha detto ciao."), ("Ui, quin fred.", "Uh, che freddo."),
                                 ("Ui, estic cansat.", "Uh, sono stanco."), ("Ell va dir ui.", "Lui ha detto uh."),
                                 ("El gos dorm.", "Il cane dorme."), ("El gos és gran.", "Il cane è grande.")],
                                [(1, "adeu", "intj", "goodbye", []), (2, "ui", "intj", "ouch, oops", []),
                                 (3, "gos", "noun", "dog", [])], "adeu", "ui")}
        for (code, gloss), (rows, entries, social, other) in cases.items():
            with self.subTest(code + "-" + gloss):
                self.tearDown()
                self.setUp()
                self.corpus(code, gloss, rows)
                self.dictionary(code, entries)
                b = self.loaded(code, gloss)
                self.assertIn(social, b.words)
                self.assertNotIn(other, b.words)
                self.assertEqual(b.interjections, {other})

    def test_in_an_english_pack_the_word_itself_is_read_and_a_title_stays(self):
        # 3.7: hello stays by its own spelling; uh, hmm and wow go; titles (Dr, Miss, Major) stay
        rows = [("Hello, how are you?", "Ciao, come stai?"), ("Hello everyone!", "Ciao a tutti!"),
                ("She said hello to me.", "Mi ha detto ciao."),
                ("Uh, I don't know.", "Ehm, non lo so."), ("Uh, wait a moment.", "Ehm, aspetta un momento."),
                ("Hmm, let me think.", "Mmm, fammi pensare."), ("Hmm, that is strange.", "Mmm, è strano."),
                ("Wow, what a view!", "Wow, che vista!"), ("Wow, that is big.", "Wow, è grande."),
                ("Dr Smith is at the hospital.", "Il dottor Smith è in ospedale."),
                ("Ask Dr Brown about it.", "Chiedi al dottor Brown."), ("The Dr is busy today.", "Il dottore è occupato oggi."),
                ("Miss Jones teaches music.", "La signorina Jones insegna musica."),
                ("Good morning, Miss Lee.", "Buongiorno, signorina Lee."), ("Excuse me, Miss.", "Mi scusi, signorina."),
                ("Major Brown is here.", "Il maggiore Brown è qui."), ("The Major gave an order.", "Il maggiore diede un ordine."),
                ("Yes, Major.", "Sì, maggiore.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "hello", "intj", "A greeting.", []), (2, "uh", "intj", "Expression of hesitation.", []),
                               (3, "hmm", "intj", "Expression of thought.", []), (4, "wow", "intj", "Expression of wonder.", []),
                               (5, "Dr", "noun", "Abbreviation of doctor: a title.", []),
                               (6, "Miss", "noun", "A title for an unmarried woman.", []),
                               (7, "major", "noun", "A military rank.", ["Major"])])
        b = self.loaded("en", "it")
        self.assertIn("hello", b.words)
        self.assertEqual(b.interjections, {"uh", "hmm", "wow"})
        for k in ("dr", "miss", "major"):
            self.assertIn(k, b.words)

    # -- 7.2: a basic concept that sits deeper -----------------------------------------------------------------
    def test_a_basic_concept_s_word_deeper_down_is_moved_to_the_end_of_level_2(self):
        # with levels of two words, largo ("wide", a basic concept) is the corpus's seventh word: it moves to
        # level 2's end, and the word it displaces opens level 3
        words = ["casa", "gatto", "pane", "tavolo", "porta", "vino", "largo", "sedia"]
        rows = []
        for i, w in enumerate(words):
            rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
        self.corpus("it", "en", rows)
        self.dictionary("it", [(i + 1, w, "noun" if w != "largo" else "adj",
                                {"largo": "wide, broad"}.get(w, "thing %d" % i), [])
                               for i, w in enumerate(words)])
        with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
            b = self.loaded("it")
            order = sorted(b.words.values(), key=lambda w: w.rank)
            self.assertEqual(b.core_moved, ["largo"])
            self.assertEqual((b.words["largo"].rank, b.words["largo"].level), (4, 2))
            self.assertEqual(sum(1 for w in order if w.level == 2), 2)
            self.assertEqual(b.words["pane"].level, 2)
            self.assertEqual((b.words["tavolo"].rank, b.words["tavolo"].level), (5, 3))


    def test_a_noun_at_level_2_does_not_stand_for_a_verb_concept(self):
        # nuoto "swimming" at level 2 is no word for "to swim": nuotare still moves up
        words = ["casa", "gatto", "nuoto", "tavolo", "porta", "vino", "nuotare", "sedia"]
        rows = []
        for i, w in enumerate(words):
            rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
        self.corpus("it", "en", rows)
        senses = {"nuoto": "swimming", "nuotare": "to swim"}
        self.dictionary("it", [(i + 1, w, "verb" if w == "nuotare" else "noun", senses.get(w, "thing %d" % i), [])
                               for i, w in enumerate(words)])
        with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
            b = self.loaded("it")
            self.assertEqual(b.core_moved, ["nuotare"])

    def test_a_basic_concept_s_word_at_level_2_is_not_displaced_by_one_moved_up(self):
        # tavolo stands for "mountain" here and ends level 2: largo moving up displaces pane, not it
        words = ["casa", "gatto", "pane", "tavolo", "porta", "vino", "largo", "sedia"]
        rows = []
        for i, w in enumerate(words):
            rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
        self.corpus("it", "en", rows)
        senses = {"largo": "wide, broad", "tavolo": "mountain"}
        self.dictionary("it", [(i + 1, w, "noun" if w != "largo" else "adj", senses.get(w, "thing %d" % i), [])
                               for i, w in enumerate(words)])
        with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
            b = self.loaded("it")
            self.assertEqual(b.core_moved, ["largo"])
            self.assertEqual([(k, b.words[k].level) for k in ("tavolo", "largo", "pane")],
                             [("tavolo", 2), ("largo", 2), ("pane", 3)])


# SENTENCES NOBODY TRANSLATED (lane D, the improvements' 5.2)
SOLO_DICT = [
    (1, "il", "article", "the", ["la", "lo", "le"]), (2, "essere", "verb", "to be", ["è", "sono"]),
    (3, "forno", "noun", "oven", ["forni"]), (4, "nonna", "noun", "grandmother", []),
    (5, "vecchio", "adj", "old", ["vecchia", "vecchie"]), (6, "molto", "adv", "very", []),
    (7, "caldo", "adj", "hot", ["calda"]), (8, "adesso", "adv", "now", []),
    (9, "mettere", "verb", "to put", ["metto"]), (10, "torta", "noun", "cake", []),
    (11, "nel", "prep", "in the", []), (12, "della", "prep", "of the", ["del"]),
    (13, "e", "conj", "and", []), (14, "pronto", "adj", "ready", ["pronta"]),
    (15, "questo", "pron", "this", ["questa"]), (16, "non", "adv", "not", []),
    (17, "funzionare", "verb", "to work", ["funziona"]), (18, "riva", "noun", "shore\nbank", []),
    (19, "fiume", "noun", "river", []), (20, "bello", "adj", "beautiful", ["bella"]),
    (21, "chiesa", "noun", "church", ["chiese"]), (22, "chiedere", "verb", "to ask", ["chiese"]),
    (23, "cane", "noun", "dog", ["cani"]), (24, "grande", "adj", "big", []),
    (25, "sulla", "prep", "on the", []), (26, "Roma", "name", "Rome", []),
]
SOLO_PAIRS = [
    ("Il forno è molto caldo adesso.", "The oven is very hot now."),
    ("La riva del fiume è bella.", "The bank of the river is beautiful."),
    ("La chiesa è vecchia e bella.", "The church is old and beautiful."),
    ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful."),
    ("Il gatto è nel giardino adesso.", "The cat is in the garden now."),
    ("Il cane è vecchio e molto bello.", "The dog is old and very beautiful."),
    ("Il cane della nonna è grande.", "Grandmother's dog is big."),
    ("Questo cane non è molto grande.", "This dog is not very big."),
    ("La nonna è molto vecchia adesso.", "Grandmother is very old now."),
    ("La torta è pronta adesso.", "The cake is ready now."),
    ("Questa torta è molto bella.", "This cake is very beautiful."),
] + FILLER_IT
SOLOS = [
    ("Il forno della nonna è vecchio.", 7001, "lucia", 5),
    ("Metto la torta nel forno adesso.", 7002, "marco", 3),
    ("Il forno è caldo e la torta è pronta.", 7003, "", None),
    ("Questo forno sgangherato non funziona.", 7004, "ann", 5),         # a word the pack does not know
    ("Il forno!", 7005, "ann", 5),                                                            # too short
    ("Il forno della nonna è molto vecchio.", 7006, "ann", 3),                      # a near-duplicate
    ("La nonna è sulla riva del fiume adesso.", 7007, "lucia", 5),
    ("Le chiese sono molto vecchie.", 7008, "lucia", 5),
    ("Il cane della nonna è vecchio.", 7009, "lucia", 5),            # cane has three translated already
]


class Solo(Tree):
    """Sentences a person wrote that nobody translated (source 5): read only for a word short of three,
    held to the rules of any sentence, a native speaker's preferred, and sorted by the sense rule."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()

    def build_solo(self, solos=SOLOS, **kw):
        import collections
        self.corpus("it", "en", SOLO_PAIRS, numbers=False, solos=solos)
        self.dictionary("it", SOLO_DICT)
        wordpack.TRACE = collections.defaultdict(collections.Counter)
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            return self.build(**kw)

    def test_a_word_short_of_three_takes_them_after_its_translated_ones(self):
        c = self.build_solo()
        got = self.sents(c, "forno")
        self.assertEqual([s["source"] for s in got], [1, 5, 5, 5], [s["src"] for s in got])
        solo = got[1:]
        self.assertEqual({s["ref"] for s in solo}, {"solo:7001", "solo:7002", "solo:7003"})
        for s in solo:
            self.assertEqual((s["dst"], s["hit"], s["whole"]), ("", "", 0))
            self.assertEqual(s["src"][s["at"]:s["at"] + s["len"]], s["form"])
            self.assertEqual(s["level"], c.execute("SELECT level FROM word WHERE key='forno'").fetchone()[0])
        o = json.loads(solo[0]["origin"])
        self.assertEqual((o["source"], o["collection"], o["group"], o["licence"], o["sense"]),
                         ("solo", "tatoeba", 1, "CC BY 2.0 FR", "one"))
        self.assertEqual(o["tatoeba"], [{"no": 7001, "by": "lucia", "lang": "it"}])
        self.assertTrue(o["native"])
        # a native speaker's first: the same score but for the author (7001 and 7003 are alike in length)
        self.assertEqual(solo[0]["ref"], "solo:7001")
        self.assertNotIn("native", json.loads(solo[2]["origin"]))
        has = wordpack.about("it", "en")["has"]
        self.assertTrue(has["solo"])
        self.assertEqual(has["used"]["solo"], len(c.execute("SELECT 1 FROM sent WHERE source=5").fetchall()))
        keys = {k for (k,) in c.execute("SELECT key FROM sent WHERE source = 5")}
        self.assertTrue({"forno", "riva"} <= keys, keys)
        self.assertEqual(has["solo_words"], len(keys))

    @patch.object(wordpack, "RULE_SOLO_CUE_FROM_DICT", False)     # (a0.8.2's rule: fixes.md 16 off)
    def test_one_meaning_goes_to_that_meaning_several_stay_unsorted(self):
        c = self.build_solo()
        forno = [s for s in self.sents(c, "forno") if s["source"] == 5]
        # forno's one meaning, oven (its one translated sentence says it): every sentence nobody translated
        # is sorted to it, never left unsorted
        self.assertEqual(c.execute("SELECT trans FROM trans WHERE key='forno' ORDER BY n DESC").fetchone()[0], "oven")
        self.assertEqual([s["trans"] for s in forno], ["oven"] * len(forno))
        self.assertEqual(len(forno), 3)
        riva = [s for s in self.sents(c, "riva") if s["source"] == 5]
        self.assertEqual([(s["ref"], s["trans"], json.loads(s["origin"])["sense"]) for s in riva],
                         [("solo:7007", "", "several")])

    def test_the_rules_of_any_sentence_hold(self):
        c = self.build_solo()
        refs = {s["ref"] for s in self.sents(c, "forno")}
        for no in (7004, 7005, 7006):
            self.assertNotIn("solo:%d" % no, refs)
        why = wordpack.TRACE["forno"]
        self.assertEqual(why["solo: a word not known"], 1, dict(why))
        self.assertGreaterEqual(why["length"], 1, dict(why))
        self.assertGreaterEqual(why["near-duplicate"], 1, dict(why))
        self.assertTrue(set(why) <= set(wordpack.STEPS), dict(why))

    def test_a_word_with_three_translated_reads_none(self):
        c = self.build_solo()
        self.assertEqual({s["source"] for s in self.sents(c, "cane")}, {1})

    def test_every_other_word_is_tapped_for_its_meaning(self):
        # (a0.8.2's help, kept behind fixes.md 17's constant; tests/test_words_fixes_build.py Helps holds the new)
        with patch.object(wordpack, "RULE_SOLO_ONE_HELP", False):
            c = self.build_solo()
        s = next(s for s in self.sents(c, "forno") if s["ref"] == "solo:7001")
        hs = json.loads(s["help"])
        words = {s["src"][h["at"]:h["at"] + h["len"]]: h["gloss"] for h in hs}
        self.assertEqual(words.get("nonna"), "grandmother", hs)
        self.assertEqual(words.get("vecchio"), "old", hs)
        self.assertNotIn("forno", words)

    def test_a_word_only_the_dictionary_knows_is_the_one_harder_word_glossed_there(self):
        with patch.object(wordpack, "RULE_SOLO_ONE_HELP", False):
            c = self.build_solo()
        s = next(s for s in self.sents(c, "forno") if s["ref"] == "solo:7002")
        words = {s["src"][h["at"]:h["at"] + h["len"]]: h["gloss"] for h in json.loads(s["help"])}
        self.assertEqual(words.get("Metto"), "to put", words)
        self.assertEqual(words.get("torta"), "cake", words)

    @patch.object(wordpack, "RULE_SOLO_OWN_FORM", False)     # (a0.8.2's rule: fixes.md 16 off)
    def test_a_form_another_word_shares_needs_someone_to_say_whose(self):
        c = self.build_solo()
        self.assertNotIn(5, {s["source"] for s in self.sents(c, "chiesa")})
        self.assertGreaterEqual(wordpack.TRACE["chiesa"]["solo: a form another word shares"], 1)

    @patch.object(wordpack, "RULE_SOLO_OWN_FORM", False)     # (a0.8.2's rule: fixes.md 16 off)
    def test_a_collections_own_analysis_says_whose(self):
        solos = [s for s in SOLOS if s[1] != 7008] + [
            {"src": "Le chiese sono molto vecchie.", "src_no": None, "coll": "treebank", "grp": 3,
             "ref": "ud:it_isdt:42", "licence": "CC BY-NC-SA 3.0",
             "credit": json.dumps({"credit": "Italian ISDT", "link": "https://example.org/isdt"}),
             "ana": json.dumps([["Le", "il", "DET"], ["chiese", "chiesa", "NOUN"]])}]
        c = self.build_solo(solos)
        got = [s for s in self.sents(c, "chiesa") if s["source"] == 5]
        self.assertEqual([s["ref"] for s in got], ["ud:it_isdt:42"])
        o = json.loads(got[0]["origin"])
        self.assertEqual((o["collection"], o["group"], o["licence"], o["credit"], o["link"]),
                         ("treebank", 3, "CC BY-NC-SA 3.0", "Italian ISDT", "https://example.org/isdt"))
        self.assertNotIn("tatoeba", o)
        # and a treebank's sentence the analysis gives to the other word is not chiesa's
        solos[-1] = dict(solos[-1], ana=json.dumps([["chiese", "chiedere", "VERB"]]))
        self.tearDown()
        self.setUp()
        c = self.build_solo(solos)
        self.assertNotIn(5, {s["source"] for s in self.sents(c, "chiesa")})

    def test_an_earlier_collection_comes_first(self):
        solos = [s for s in SOLOS if s[1] not in (7001, 7002, 7003, 7005, 7006)] + [
            {"src": "Il forno della nonna è vecchio.", "coll": "commonvoice", "grp": 2,
             "ref": "cv:abc", "licence": "CC0 1.0"},
            ("Il forno è caldo e la torta è pronta.", 7003, "", None)]
        c = self.build_solo(solos)
        got = [s["ref"] for s in self.sents(c, "forno") if s["source"] == 5]
        self.assertEqual(got, ["solo:7003", "cv:abc"])

    # 6.8, source 5's three groups: Tatoeba's (1), then Common Voice's (2), then the treebanks' (3).  The
    # later groups' sentences here are the best scored (short, every word common, no harder word), so only
    # the order of the groups puts them after Tatoeba's
    CV = {"src": "La torta della nonna è nel forno.", "coll": "commonvoice", "grp": 2, "ref": "cv:one",
          "licence": "CC0 1.0"}
    UD = {"src": "Il forno del cane è grande.", "coll": "treebank", "grp": 3, "ref": "ud:it_isdt:7",
          "licence": "CC BY-NC-SA 3.0", "ana": json.dumps([["forno", "forno", "NOUN"]])}

    def test_the_three_groups_of_source_five_come_in_their_order(self):
        tatoeba = [s for s in SOLOS if s[1] == 7002]           # a harder word, glossed by the dictionary
        c = self.build_solo([self.UD, self.CV] + tatoeba)
        got = [s["ref"] for s in self.sents(c, "forno") if s["source"] == 5]
        self.assertEqual(got, ["solo:7002", "cv:one", "ud:it_isdt:7"])

    @patch.object(wordpack, "RULE_SOLO_CUE_FROM_DICT", False)     # (a0.8.2's rule: fixes.md 16 off)
    def test_a_later_group_never_displaces_an_earlier_one(self):
        # forno has one translated sentence and room for KEEP_PER_SENSE in its one meaning: Tatoeba's
        # sentences fill every place left, and Common Voice's and the treebank's, better scored, take none
        tatoeba = [s for s in SOLOS if s[1] in (7001, 7002, 7003)] + [
            ("Il forno della nonna è molto grande.", 7010, "lucia", 5),
            ("Questo forno non è molto caldo adesso.", 7011, "lucia", 5)]
        c = self.build_solo([self.UD, self.CV] + tatoeba)
        got = [s["ref"] for s in self.sents(c, "forno") if s["source"] == 5]
        places = wordpack.KEEP_PER_SENSE - sum(1 for s in self.sents(c, "forno") if s["source"] != 5)
        self.assertEqual(len(got), places, got)
        self.assertTrue(all(r.startswith("solo:") for r in got), got)
        # and with one Tatoeba sentence fewer than the places, the next group takes what is left
        self.tearDown()
        self.setUp()
        c = self.build_solo([self.UD, self.CV] + tatoeba[:places - 1])
        got = [s["ref"] for s in self.sents(c, "forno") if s["source"] == 5]
        self.assertEqual(got[-1], "cv:one", got)
        self.assertNotIn("ud:it_isdt:7", got)

    def test_a_corpus_of_format_two_has_none(self):
        self.corpus("it", "en", SOLO_PAIRS, solos=None)
        self.dictionary("it", SOLO_DICT)
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            c = self.build()
        self.assertFalse(c.execute("SELECT 1 FROM sent WHERE source = 5").fetchall())
        has = wordpack.about("it", "en")["has"]
        self.assertFalse(has["solo"])
        self.assertEqual(has["used"]["solo"], 0)


class Meanings(Tree):
    """Workstream 4 of the improvements brief: the translation shown (4.1, 4.2) and 7.1's verbs."""

    def first(self, c, key):
        return c.execute("SELECT shown, dict_sense FROM trans WHERE key = ? ORDER BY rowid LIMIT 1",
                         (key,)).fetchone()

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_closed_class_word_is_shown_by_its_dictionary_gloss(self):
        # 4.1: e is "and", a word every English sentence has, so the corpus never names it; what it named
        # led (German und "between", Persian و "number").  Here every sentence of e says "number" too
        rows = [("Il numero %s e il numero %s." % (a, b), "Number %s and number %s." % (x, y))
                for a, b, x, y in (("uno", "due", "one", "two"), ("tre", "quattro", "three", "four"),
                                   ("cinque", "sei", "five", "six"), ("sette", "otto", "seven", "eight"))]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(40, "e", "conj", "and\nused to join two numbers: plus", [])])
        c = self.build()
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='e'").fetchone()[0], "and")
        shown, sense = self.first(c, "e")
        self.assertEqual(shown, "and")
        self.assertGreaterEqual(sense, 0)                 # the dictionary names it
        import wordgen                                    # noqa: E402
        self.assertEqual(wordgen._trans(c, "e")[0]["shown"], "and")     # the door reads it first too

    def test_a_heading_line_is_no_gloss_and_a_function_words_gloss_follows_its_colon(self):
        # Persian و: "expressing two elements to be taken together or in addition to each other:" heads
        # the lines under it, and "connecting words to each other: and" is "and"
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.line_tier = {}
        senses = [(0, "expressing two elements to be taken together or in addition to each other:"),
                  (1, "connecting words to each other: and"), (2, "combining numbers in addition: plus")]
        self.assertEqual(b.first_gloss(senses, closed=True), "and")
        self.assertEqual(b.first_gloss(senses), "connecting words to each other: and")
        # a content word's explanation after the colon is kept whole
        self.assertEqual(b.first_gloss([(0, "water: one of the five classical elements")], closed=True),
                         "water: one of the five classical elements")

    def english_words(self, rows, entries, forms=()):
        self.corpus("en", "fa", rows)
        self.dictionary("en", entries)
        if forms:
            d = sqlite3.connect(lookup.path_for("en"))
            d.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", forms)
            d.commit()
            d.close()

    def test_a_form_takes_the_tables_of_its_base_word(self):
        # 4.2: "is" has a page of its own and no table; be's table names بودن
        rows = [("The dog is in the garden.", "سگ در باغ است."), ("My father is at home.", "پدرم در خانه است."),
                ("The book is on the table.", "کتاب روی میز است."), ("It is very cold today.", "امروز خیلی سرد است."),
                ("I want to be a doctor.", "می‌خواهم دکتر بشوم.")]
        self.english_words(rows, [(1, "be", "verb", "To exist", []),
                                  (2, "is", "verb", "Used in phrases with existential there", []),
                                  (3, "i", "num", "The Roman numeral one", []),
                                  (4, "dog", "noun", "A mammal", [])],
                           forms=[("is", 1, "present singular third-person"), ("is", 3, "plural")])
        add_tables(lookup.path_for("en"), [(1, 0, 0, "exist", "fa", "بودن"), (3, 0, 0, "numeral", "fa", "یک"),
                                           (4, 0, 0, "animal", "fa", "سگ")])
        c = self.build("en", "fa")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='is'").fetchone()[0], "بودن")

    def test_the_gloss_languages_own_dictionary_read_backwards(self):
        # 4.2: no table names a Persian "he"; the Persian dictionary glosses او and وی "she, he", وی being
        # the commoner by the Persian list; نر "male, he-goat" is no "he"
        rows = [("He is my friend.", "او دوست من است."), ("He works at home.", "او در خانه کار می‌کند."),
                ("He has a dog.", "او یک سگ دارد."), ("The dog is big.", "سگ بزرگ است.")]
        self.english_words(rows, [(1, "he", "pron", "A male person", []), (4, "dog", "noun", "A mammal", [])])
        add_tables(lookup.path_for("en"), [(4, 0, 0, "animal", "fa", "سگ")])
        self.dictionary("fa", [(1, "او", "pron", "she, he, they (third person)", []),
                               (2, "وی", "pron", "she, he", []),
                               (3, "نر", "adj", "male, he-goat", []),
                               (4, "هه", "noun", "he (a letter)", [])])
        with open(os.path.join(self.dirs["corpus"], "fa.freq.txt"), "w", encoding="utf-8") as f:
            f.write("وی\nاو\n")
        c = self.build("en", "fa")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='he'").fetchone()[0], "وی, او")
        self.assertEqual(self.first(c, "he")[0], "او")          # the one its sentences say
        self.assertEqual(wordpack.about("en", "fa")["has"]["backward_glosses"], 1)

    THINGS = (("un cane", "one dog", "a dog"), ("un libro", "one book", "a book"), ("una mela", "one apple", "an apple"),
              ("un gatto", "one cat", "a cat"), ("una sedia", "one chair", "a chair"),
              ("un amico", "one friend", "a friend"), ("una casa", "one house", "a house"),
              ("un fratello", "one brother", "a brother"))

    VERBS = (("Vedo", "I see"), ("Voglio", "I want"), ("Compro", "I buy"), ("Cerco", "I look for"),
             ("Disegno", "I draw"), ("Conosco", "I know"), ("Trovo", "I find"), ("Aspetto", "I wait for"))

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_gloss_no_sentence_writes_does_not_lead_where_they_write_another(self):
        # en-fa just: عادل "righteous" led with no sentence, where eleven said فقط.  Here solo's
        # dictionary line is "alone, lonely" and every sentence says "only"
        rows = [("%s solo %s." % (v, it), "%s only %s." % (e, en)) for (v, e), (it, en, _a) in zip(self.VERBS, self.THINGS)]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely", [])])
        c = self.build()
        self.assertEqual(self.first(c, "solo")[0], "only")

    def test_a_translation_of_a_few_of_the_sentences_does_not_displace_the_gloss(self):
        # en-de is: "tun" in 6 of its 32 sentences did not make werden give up the lead; a third of them must
        # write another translation (GLOSS_YIELDS_SHARE).  Here three of ten write "merely"
        rows = [("Io vedo solo un cane nel parco.", "I merely see a dog in the park."),
                ("Io leggo solo un libro alla settimana.", "I merely read one book a week."),
                ("Lei canta sempre da sola nella stanza.", "She always sings in the room with nobody."),
                ("Io compro solo una mela al mercato.", "I merely buy an apple at the market."),
                ("Io vivo da solo in questa casa adesso.", "I live by myself in this house now."),
                ("Mio padre viaggia sempre solo in treno.", "My father always travels unaccompanied by train."),
                ("Io mangio solo la sera dopo il lavoro.", "I eat on my own in the evening after work."),
                ("Lui è un uomo solo e molto triste.", "He is a solitary and very sad man."),
                ("Mia sorella lavora da sola in ufficio.", "My sister works independently in the office."),
                ("Il bambino gioca solo nel giardino oggi.", "The child plays without company in the garden today.")]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely", ["sola"])])
        c = self.build()
        self.assertEqual(self.first(c, "solo")[0], "alone")

    def test_a_gloss_no_sentence_writes_gives_way_to_another_of_the_dictionarys_senses_they_write(self):
        # en-ja go: the gloss was 鳴く (an animal's cry), in none of its sentences; 行く, the dictionary's too,
        # in three.  Here "alone, lonely" is in none of solo's sentences and "only" in two of eleven
        rows = [("Io vedo solo un cane nel parco.", "I see only a dog in the park."),
                ("Io leggo solo un libro alla settimana.", "I read only one book a week."),
                ("Io vivo da solo in questa casa adesso.", "I live by myself in this house now."),
                ("Mio padre viaggia sempre solo in treno.", "My father always travels unaccompanied by train."),
                ("Io mangio solo la sera dopo il lavoro.", "I eat on my own in the evening after work."),
                ("Lui è un uomo solo e molto triste.", "He is a solitary and very sad man."),
                ("Mia sorella lavora da sola in ufficio.", "My sister works independently in the office."),
                ("Il bambino gioca solo nel giardino oggi.", "The child plays without company in the garden today."),
                ("Lei canta sempre da sola nella stanza.", "She always sings in the room with nobody."),
                ("Il vecchio cammina solo per la strada.", "The old man walks unescorted along the road."),
                ("Mio nonno pesca solo sul fiume.", "My grandfather fishes by himself on the river.")]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely\nonly", ["sola"])])
        c = self.build()
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='solo'").fetchone()[0], "alone, lonely")
        shown, sense = self.first(c, "solo")
        self.assertEqual((shown, sense >= 0), ("only", True))

    def test_a_meaning_the_dictionary_names_and_most_sentences_write_keeps_the_lead(self):
        # under GRAMMAR_RANK, the gloss leads where the sentences are split; where more than half write
        # another of the dictionary's senses, and twice as many as write the gloss, that one leads
        rows = [("%s solo %s." % (v, it), "%s only %s." % (e, en)) for (v, e), (it, en, _a) in zip(self.VERBS, self.THINGS)]
        rows += [("Sono solo a casa %s." % d, "I am alone at home %s." % e) for d, e in (
            ("oggi", "today"), ("stasera", "tonight"), ("domani", "tomorrow"))]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely\nonly", [])])
        c = self.build()
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='solo'").fetchone()[0], "alone, lonely")
        shown, sense = self.first(c, "solo")
        self.assertEqual((shown, sense >= 0), ("only", True))

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_closed_class_words_gloss_after_its_colon_may_be_longer_than_the_explanation(self):
        # Arabic من: "having partitive effect: of, some of, parts of, one of" is "of"; the list after the
        # colon is longer than the words before it, so the whole line was the gloss and "some of" led
        rows = [("Penso che %s sia qui." % it, "I think that %s is here." % en) for it, en in (
            ("Tom", "Tom"), ("il cane", "the dog"), ("mio padre", "my father"), ("la ragazza", "the girl"))]
        self.corpus("it", "en", rows + FILLER_IT + CANE)
        self.dictionary("it", ITALIAN_DICT + [(40, "che", "conj", "relative: that, which, who", [])])
        c = self.build()
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='che'").fetchone()[0], "that, which, who")
        self.assertEqual(self.first(c, "che")[0], "that")

    def test_the_gloss_counts_the_sentences_sorted_under_it_not_every_one_that_holds_it(self):
        # en-de me: the gloss ich had 8 sentences, mir (the dictionary's too) 24; 13 hold an "ich", the
        # subject's, and twice 13 is more than 24, so ich led.  Counted by what is sorted under it, mir leads
        import languages
        import wordsense
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.ws, b.gx = wordsense, wordsense.GlossIndex("en")
        b.G = languages.get_or_default("en")
        me, i = wordsense.Translation("me", 1), wordsense.Translation("i", 0)
        cands = ([{"dst": "He sees me every day %d." % k, "trans": "me"} for k in range(6)] +
                 [{"dst": "I think he sees me %d." % k, "trans": "me"} for k in range(3)] +
                 [{"dst": "I am here %d." % k, "trans": "i"} for k in range(2)])
        trs, lead = b.lead_with_gloss("I", [(0, "I"), (1, "me")], [me, i], cands)
        self.assertIs(lead, me)
        self.assertEqual([t.trans for t in trs], ["me", "i"])

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_a_leading_gloss_is_found_in_the_sentences_by_its_forms(self):
        # en-it is: the gloss essere is in no Italian sentence, which say "è"; counted by the forms the Italian
        # dictionary gives essere, it holds them, where "fare" (fa freddo, "it is cold") had led
        rows = [("The dog is big.", "Il cane è grande."), ("My house is near.", "La mia casa è vicina."),
                ("The book is red.", "Il libro è rosso."), ("It is cold today.", "Oggi fa freddo."),
                ("It is hot here.", "Qui fa caldo."), ("The dog is old.", "Il cane è vecchio.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(1, "be", "verb", "To exist", []), (2, "is", "verb", "Used in phrases", []),
                               (4, "dog", "noun", "A mammal", [])])
        d = sqlite3.connect(lookup.path_for("en"))
        d.execute("INSERT INTO form (form, entry_id, note) VALUES ('is', 1, 'present singular third-person')")
        d.commit()
        d.close()
        add_tables(lookup.path_for("en"), [(1, 0, 0, "exist", "it", "essere"), (1, 1, 0, "weather", "it", "fare"),
                                           (4, 0, 0, "animal", "it", "cane")])
        self.dictionary("it", [(1, "essere", "verb", "to be", ["è", "sono", "era"]),
                               (2, "fare", "verb", "to do, make", ["fa", "faccio"]), (3, "cane", "noun", "dog", [])])
        c = self.build("en", "it")
        self.assertEqual(tuple(c.execute("SELECT shown, n FROM trans WHERE key='is' ORDER BY rowid LIMIT 1").fetchone()),
                         ("essere", 4))

    def test_a_spelling_is_no_base_word_and_one_letter_is_read_backwards_only_as_written(self):
        # en-fa d ("I d" stands for a sentence cut at its apostrophe): Wiktionary files d as a
        # "pronunciation-spelling" of the (این), and the Persian ر is
        # the note "D"; neither is a meaning of d
        rows = [("I d like some tea.", "من چای می‌خواهم."), ("You d better go home.", "بهتر است به خانه بروی."),
                ("He d never seen a dog.", "او هرگز سگ ندیده بود."), ("The dog is big.", "سگ بزرگ است.")]
        self.english_words(rows, [(1, "the", "article", "The definite article", []),
                                  (2, "d", "num", "The fourth numeral symbol", []),
                                  (3, "D", "noun", "A grade better than failure", []),
                                  (4, "dog", "noun", "A mammal", [])],
                           forms=[("d", 1, "pronunciation-spelling spelling")])
        add_tables(lookup.path_for("en"), [(1, 0, 0, "definite", "fa", "این"), (4, 0, 0, "animal", "fa", "سگ")])
        self.dictionary("fa", [(1, "ر", "noun", "D, Re (the second note)", []), (2, "سگ", "noun", "dog", [])])
        c = self.build("en", "fa")
        # since 2.3 of the after-second-evaluation brief d is no word at all: a numeral's page for one letter
        # heads none, and the spelling's page (the) does not take it either
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key='d'").fetchone())
        self.assertEqual([r[0] for r in c.execute("SELECT gloss FROM word WHERE key='the'")], [])
        self.assertIsNone(self.first(c, "d"))

    @patch.object(wordpack, "RULE_PICT_EN_PLAIN_NOUN", False)     # (a verb through English: fixes.md 6 E off)
    def test_a_verb_takes_no_pictogram_from_a_keyword_arasaac_does_not_type(self):
        # 7.1: through English, a verb's picture is one ARASAAC files as a verb; an untyped keyword
        # (13 in the English list of 2026-12-03) passes for a noun only
        self.corpus("it", "en", CANE + FILLER_IT + [
            ("Tom corre nel parco ogni mattina presto.", "Tom runs in the park every morning early."),
            ("Mio fratello corre molto veloce oggi.", "My brother runs very fast today.")])
        self.dictionary("it", ITALIAN_DICT + [(20, "correre", "verb", "to run", ["corre"])])
        with open(os.path.join(self.dirs["arasaac"], "index.en.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "locale": "en", "words": {"10": [{"k": "dog"}], "50": [{"k": "run"}]}}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": {"10": {"f": 0}, "50": {"f": 0}}}, f)
        c = self.build()
        got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("cane", "correre")}
        self.assertEqual(got, {"cane": [10], "correre": []})

    @patch.object(wordpack, "RULE_PICT_EN_PLAIN_NOUN", False)     # (a verb through English: fixes.md 6 E off)
    def test_a_verb_takes_the_pictogram_arasaac_files_as_a_verb(self):
        # 7.1, the other side: the same verb, its English keyword typed a verb (3), takes the picture
        self.corpus("it", "en", CANE + FILLER_IT + [
            ("Tom corre nel parco ogni mattina presto.", "Tom runs in the park every morning early."),
            ("Mio fratello corre molto veloce oggi.", "My brother runs very fast today.")])
        self.dictionary("it", ITALIAN_DICT + [(20, "correre", "verb", "to run", ["corre"])])
        with open(os.path.join(self.dirs["arasaac"], "index.en.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "locale": "en", "words": {"10": [{"k": "dog"}], "50": [{"k": "run", "t": 3}],
                                                                "51": [{"k": "run", "t": 2}]}}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": {"10": {"f": 0}, "50": {"f": 0}, "51": {"f": 0}}}, f)
        c = self.build()
        got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("cane", "correre")}
        self.assertEqual(got, {"cane": [10], "correre": [50]})        # the verb's, not the noun's (a run)



class SecondEvaluationFaults(Tree):
    """The after-second-evaluation brief, workstream 2: the two faults the evaluation found, each first
    reproduced on fixtures, and the named words still failing (2.3) where a rule had a gap."""

    def keys(self, c):
        return {k for (k,) in c.execute("SELECT key FROM word")}

    # -- 2.1: expressions of several words lost to a fixed budget --------------------------------------------
    # forty expressions of two common words, each in `many` sentences; the search reads the commonest first
    OTHERS = ["%s %s" % (a, b) for a in ("gatto", "cane", "libro", "treno", "mare") for b in
              ("rosso", "verde", "nero", "bianco", "grande", "piccolo", "vecchio", "nuovo")]

    def expression_build(self, many):
        rows = []
        for i, e in enumerate(self.OTHERS):
            a, b = e.split()
            rows += [("Il %s %s di Tom numero %d." % (a, b, n), "Tom's %s number %d." % (e, n))
                     for n in range(many)]
        # the expression asked about: its rarest word (via) is rarer than any of theirs, so it comes last
        rows += [("Tom diede via tutti i suoi vecchi libri.", "Tom gave away all his old books."),
                 ("Lei diede via la sua bicicletta rossa.", "She gave away her red bicycle."),
                 ("Mio nonno diede via la sua casa al mare.", "My grandfather gave away his house by the sea."),
                 ("Mia madre diede via i vestiti vecchi.", "My mother gave away the old clothes.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(100 + i, e, "noun", "a thing %d" % i, [])
                                              for i, e in enumerate(self.OTHERS)])
        # The search had one budget for every expression together (400,000 sentences, 300 an expression),
        # which CoVoST's pairs used up; since 2026-12-04 each expression has its own bound only.  A budget
        # for all of them, under any name, is reached only by a corpus far larger than a fixture, so what is
        # held here is what it would change: how many sentences this expression reads (`multi_read`) and
        # which it keeps do not move when the others have thirty times as many
        b = wordpack._Builder("it", "en", lambda *_a: None, None, None)
        b.run(wordpack.path_for("it", "en"))
        c = wordpack.open("it", "en")
        got = [s["dst"] for s in self.sents(c, "dare via")]
        row = c.execute("SELECT rank, level FROM word WHERE key = 'dare via'").fetchone()
        c.close()
        return got, row, b.multi_read

    def test_an_expression_keeps_its_sentences_however_many_the_others_have(self):
        few, rank_few, read_few = self.expression_build(1)
        self.tearDown()
        self.setUp()
        many, _rank, read_many = self.expression_build(30)
        self.assertEqual(len(few), 4, few)
        self.assertEqual(many, few)
        # the expression read the same sentences, and the others read more only by their own bound
        self.assertEqual(read_many["dare via"], read_few["dare via"])
        self.assertEqual(set(read_many), set(read_few))
        self.assertGreater(sum(read_many.values()), sum(read_few.values()))
        self.assertTrue(all(n <= wordpack.MULTI_SAMPLE for n in read_many.values()), read_many)

    def test_an_expression_reads_a_bounded_number_of_sentences(self):
        # the cost stays bounded with no budget for all: each expression reads at most MULTI_SAMPLE sentences
        # of its rarest word, and fewer where they already found enough (MULTI_ENOUGH)
        rows = [("Il gatto rosso di Tom numero %d." % n, "Tom's red cat number %d." % n) for n in range(400)]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(100, "gatto rosso", "noun", "a red cat", [])])
        b = wordpack._Builder("it", "en", lambda *_a: None, None, None)
        b.run(wordpack.path_for("it", "en"))
        self.assertLessEqual(b.multi_read["gatto rosso"], wordpack.MULTI_SAMPLE)
        self.assertLess(b.multi_read["gatto rosso"], 400)
        c = wordpack.open("it", "en")
        self.addCleanup(c.close)
        self.assertGreaterEqual(c.execute("SELECT nsent FROM word WHERE key = 'gatto rosso'").fetchone()[0], 3)

    # -- 2.2: a content word the grammar filter dropped ------------------------------------------------
    def test_a_word_with_a_content_entry_stays_when_its_sentences_name_no_meaning(self):
        # English come has a page as a preposition ("come Monday"); with CoVoST's colloquial Persian none
        # of its sentences was matched to a meaning, and the filter took the verb out of English in
        # Persian.  Here the translations name neither of its lines (no gloss-language dictionary, no
        # table): come stays.  upon, a preposition only, is still left out, its sentences as silent
        rows = [("Come here now.", "Vieni qui adesso."),
                ("Please come with me.", "Per favore vieni con me."),
                ("They come every day.", "Vengono ogni giorno."),
                ("Come and see the garden.", "Vieni a vedere il giardino."),
                ("Once upon a time there was a king.", "C'era una volta un re."),
                ("He put it upon the table.", "Lo mise sul tavolo."),
                ("Upon arrival call me.", "All'arrivo chiamami.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "come", "verb", "To move nearer.", ["comes", "came"]),
                               (2, "come", "prep", "(informal) By the time of: come Monday", []),
                               (3, "upon", "prep", "On, on top of.", [])])
        c = self.build("en", "it")
        self.assertIn("come", self.keys(c))
        self.assertNotIn("upon", self.keys(c))

    def test_the_same_holds_for_a_word_learned_in_another_language(self):
        # every language: Italian dopo is a preposition ("after") and an adverb ("afterwards, later");
        # sentences whose translations say neither keep it; sopra, a preposition only, still goes
        rows = [("Ci vediamo dopo.", "See you then."),
                ("Dopo andiamo al mare.", "Then we go to the sea."),
                ("Lo faccio dopo, va bene?", "I will do it next, all right?"),
                ("Il gatto dorme sopra il letto.", "The cat sleeps on top of the bed."),
                ("Il libro è sopra il tavolo.", "The book is on top of the table."),
                ("La chiave è sopra la sedia.", "The key is on top of the chair.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(20, "dopo", "prep", "after", []),
                                              (21, "dopo", "adv", "afterwards, later", []),
                                              (22, "sopra", "prep", "above, over", [])])
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            c = self.build("it", "en")
        self.assertIn("dopo", self.keys(c))
        self.assertNotIn("sopra", self.keys(c))



class SecondEvaluationChecks(Tree):
    """The after-second-evaluation brief, 2.3: the named checks still failing at the evaluation's last stage,
    where a rule had a gap.  Each reproduced on fixtures (no pack is built from the real corpora)."""

    def keys(self, c):
        return {k for (k,) in c.execute("SELECT key FROM word")}

    def heads(self, c):
        return {h for (h,) in c.execute("SELECT head FROM word")}

    # -- a contraction's piece taught as a word (t, don, d, s, ll, ve, re, m) ---------------------------------
    EN_CONTRACTED = [
        ("I don’ t know the answer.", "Non so la risposta."),
        ("You don’ t like the cake.", "Non ti piace la torta."),
        ("We didn’ t see the dog.", "Non abbiamo visto il cane."),
        ("I don t want the book.", "Non voglio il libro."),            # CoVoST writes no apostrophe
        ("She’ d like a coffee.", "Vorrebbe un caffè."),
        ("I ' d go home now.", "Andrei a casa adesso."),
        ("They’ ll come tomorrow.", "Verranno domani."),
        ("We’ ve seen the dog.", "Abbiamo visto il cane."),
        ("You’ re my friend.", "Sei mio amico."),
        ("I’ m very tired.", "Sono molto stanco."),
        ("Tom’ s dog is big.", "Il cane di Tom è grande."),
        ("I can’ t swim.", "Non so nuotare."),
        ("I know the answer.", "So la risposta."),
        ("I can swim.", "So nuotare."),
        ("I know the dog.", "Conosco il cane."),
        ("You can see the dog.", "Puoi vedere il cane."),
        ("We’ l see the dog.", "Vedremo il cane."),                    # stand-ins for l and h (below)
        ("I can h’ see the dog.", "Posso vedere il cane.")]
    EN_CONTRACTIONS = [
        (1, "don't", "verb", "Do not.", []), (2, "didn't", "verb", "Did not.", []),
        (3, "can't", "verb", "Cannot.", []), (4, "you're", "contraction", "You are.", []),
        (5, "'d", "verb", "Would; had.", []), (6, "'ll", "verb", "Will, shall.", []),
        (7, "'ve", "verb", "Have.", []), (8, "'m", "verb", "Am.", []), (9, "'s", "verb", "Is; has.", []),
        (10, "don", "noun", "A university professor.", []), (11, "don", "verb", "To put on clothing.", []),
        (12, "t", "character", "The twentieth letter.", []), (13, "t", "num", "The twentieth numeral symbol.", []),
        (14, "d", "character", "The fourth letter.", []), (15, "d", "num", "The fourth numeral symbol.", []),
        (16, "m", "character", "The thirteenth letter.", []), (17, "m", "noun", "thousand", []),
        (18, "s", "character", "The nineteenth letter.", []), (19, "ll", "noun", "lines", []),
        (20, "re", "prep", "Regarding.", []), (21, "know", "verb", "To be certain of.", ["knows"]),
        (22, "i", "pron", "The speaker.", []), (23, "can", "verb", "To be able to.", []),
        (24, "dog", "noun", "A mammal.", ["dogs"]), (25, "didn", "noun", "A made-up page.", []),
        # a content page each, so that without the rule every piece would be a word of the pack (as t, d, l and
        # h were in English in Italian, from the symbols for tonne, penny, litre and hour); re's preposition
        # alone would leave it out as grammar
        (26, "t", "noun", "A tonne.", []), (27, "d", "noun", "A penny.", []), (28, "re", "noun", "A musical note.", []),
        (29, "l", "noun", "A litre.", []), (30, "h", "noun", "An hour.", []),
        (31, "s", "noun", "A second.", []), (32, "ve", "noun", "A made-up page.", []),
        # where the real data cut l and h off is not read in this round: an apostrophe's page of the
        # dictionary says that a piece is one ('l after a word, h' before one), as 'll and 've do
        (33, "'l", "verb", "Will (eye dialect).", []), (34, "h'", "particle", "A made-up elision.", [])]

    def test_what_a_contraction_is_cut_into_is_never_a_headword(self):
        # English in Italian taught t, don, d at levels 2-3 from Global Voices' "didn’ t" and CoVoST's "don t";
        # s, ll, ve, re, m with them.  i and can are cut off a contraction too, and are words of their own
        self.corpus("en", "it", self.EN_CONTRACTED + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", self.EN_CONTRACTIONS)
        c = self.build("en", "it")
        keys = self.keys(c)
        for k in ("don", "didn", "t", "d", "l", "h", "s", "ll", "ve", "re", "m"):
            self.assertNotIn(k, keys)
        for k in ("i", "can", "know", "dog"):
            self.assertIn(k, keys)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_without_the_rule_every_piece_of_the_fixture_would_be_a_word(self):
        # what makes the test above hold each piece: with contraction_pieces doing nothing, each is a word
        self.corpus("en", "it", self.EN_CONTRACTED + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", self.EN_CONTRACTIONS)
        with patch.object(wordpack._Builder, "contraction_pieces", lambda *_a: None):
            c = self.build("en", "it")
        keys = self.keys(c)
        self.assertEqual({k for k in ("don", "didn", "t", "d", "l", "h", "s", "ll", "ve", "re", "m") if k not in keys},
                         set())

    def test_an_elided_word_s_piece_is_no_headword_in_another_language(self):
        # every language: French qu’ (que before a vowel), written apart from its word, is no word to learn;
        # que itself, written whole, stays
        rows = [("Je pense qu’ il vient demain.", "I think he is coming tomorrow."),
                ("Il dit qu’ elle est malade.", "He says she is ill."),
                ("Je crois qu’ il pleut.", "I believe it is raining."),
                ("Je sais que tu viens.", "I know you are coming."),
                ("Il dit que le chien dort.", "He says the dog is sleeping."),
                ("Je pense que le chien mange.", "I think the dog is eating."),
                ("Le chien mange du pain.", "The dog eats bread."),
                ("Le chien dort dans le jardin.", "The dog sleeps in the garden.")]
        self.corpus("fr", "en", rows)
        self.dictionary("fr", [(1, "qu'", "conj", "that (before a vowel)", []),
                               (2, "qu", "conj", "that (before a vowel)", []),
                               (3, "que", "conj", "that", []), (4, "chien", "noun", "dog", []),
                               (5, "penser", "verb", "to think", ["pense"])])
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            c = self.build("fr", "en")
        self.assertNotIn("qu", self.keys(c))
        self.assertIn("que", self.keys(c))
        self.assertIn("chien", self.keys(c))

    # -- gasp and groan at level 2: the list's line of a caption ------------------------------------------------
    def test_a_form_s_list_line_ranks_the_word_only_where_the_corpus_writes_the_form(self):
        # the subtitle list counts its captions: gasps (1,144th) and groans (1,314th) gave gasp and groan level 2,
        # where gasp's own line is the 5,808th (groan's, here, after it).  The corpus writes gasp more than gasps: gasps' line is not
        # gasp's.  walks, which the corpus writes more often than walk, still ranks walk
        filler = ["word%02d" % i for i in range(40)]
        rows = []
        for i, f in enumerate(filler):
            rows += [("%s %s." % (f, f), "%s." % f)] * (60 - i)
        rows += [("gasp gasp.", "gasp.")] * 4 + [("gasps gasps.", "gasps.")]
        rows += [("groan groan.", "groan.")] * 3 + [("groans groans.", "groans.")]
        rows += [("walks walks.", "walks.")] * 5 + [("walk walk.", "walk.")] * 2
        self.corpus("en", "it", rows)
        self.dictionary("en", [(1, "gasp", "verb", "To draw in the breath suddenly.", ["gasps", "gasped"]),
                               (2, "walk", "verb", "To move on the feet.", ["walks", "walked"]),
                               (3, "groan", "verb", "To make a low sound of pain.", ["groans", "groaned"])]
                        + [(10 + i, f, "noun", "a thing", []) for i, f in enumerate(filler)])
        lines = ["word00", "gasps", "walks", "groans"] + filler[1:] + ["walk", "gasp", "groan"]
        with open(os.path.join(self.dirs["corpus"], "en.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        b = WhichWord.loaded(self, "en", "it")
        self.assertEqual(b.words["walk"].freq, lines.index("walks") + 1)
        self.assertEqual(b.words["gasp"].freq, lines.index("gasp") + 1)
        self.assertEqual(b.words["groan"].freq, lines.index("groan") + 1)

    # -- names: scott (English in Italian), molly (German) ------------------------------------------------------
    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_name_seldom_in_the_middle_of_its_sentences_is_told_by_its_translations(self):
        # English Scott has a name's page and a capitalised noun's (the stamp catalogue); two of its three
        # sentences start with it, so the capital mid-sentence cannot say; the translations keep it as it is
        rows = [("I don't know who Scott is.", "Non so chi sia Scott."),
                ("Scott was the first man to reach the pole.", "Scott è stato il primo uomo a raggiungere il polo."),
                ("Hey! Scott! Pay my bill!", "Ehi! Scott! Paga il mio conto!"),
                ("The dog is big.", "Il cane è grande."), ("The dog is old.", "Il cane è vecchio."),
                ("The dog sleeps.", "Il cane dorme.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(1, "Scott", "name", "A surname.", []),
                               (2, "Scott", "noun", "The Scott catalogue of postage stamps.", []),
                               (3, "dog", "noun", "A mammal.", [])])
        c = self.build("en", "it")
        self.assertNotIn("scott", self.keys(c))
        self.assertIn("dog", self.keys(c))

    def test_a_german_noun_its_translations_write_as_a_name_is_one_with_no_name_page(self):
        # German Molly has only a noun's page (the drug); every translation writes Molly with a capital, once
        # in the middle: a name.  Tennis, written so at a sentence's start in English too, is a word
        rows = [("Molly liest ein Buch.", "Molly is reading a book."),
                ("Molly hat eine große Uhr.", "Molly has a large clock."),
                ("Warum hasst er Molly?", "Why does he hate Molly?"),
                ("Tennis ist toll.", "Tennis is great."), ("Ich spiele gern Tennis.", "I like playing tennis."),
                ("Er spielt Tennis im Park.", "He plays tennis in the park."),
                ("Das Buch ist alt.", "The book is old."), ("Ich lese ein Buch.", "I read a book.")]
        self.corpus("de", "en", rows)
        self.dictionary("de", [(1, "Molly", "noun", "ecstasy, molly (the drug MDMA)", []),
                               (2, "Tennis", "noun", "tennis", []), (3, "Buch", "noun", "book", [])])
        c = self.build("de", "en")
        self.assertNotIn("molly", self.keys(c))
        self.assertIn("tennis", self.keys(c))
        self.assertIn("buch", self.keys(c))

    # -- heads that are no words: -gate, -2, n/t (Suffix is a German noun, a word: decided by the owner 2026-12-05) --
    def test_an_affix_s_spelling_a_head_with_no_letter_or_a_slash_is_never_a_head(self):
        rows = [("Will you take me to the gate?", "Mi porti al cancello?"),
                ("It is time to shut the gate.", "È ora di chiudere il cancello."),
                ("The gate is open.", "Il cancello è aperto."),
                ("Channel 2's news is late.", "Il telegiornale del canale 2 è in ritardo."),
                ("The 2s and the 3s are here.", "I 2 e i 3 sono qui."),
                ("The NT is big.", "Il NT è grande."), ("NT: can you talk?", "NT: puoi parlare?"),
                ("I live in the NT.", "Vivo nel NT.")]
        self.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
        self.dictionary("en", [(1, "-gate", "noun", "A scandal.", []), (2, "gate", "noun", "A door in a wall.", []),
                               (3, "-2", "noun", "A bad joke.", ["2's", "2s"]),
                               (4, "n/t", "noun", "No text.", ["nt", "NT"])])
        c = self.build("en", "it")
        heads = self.heads(c)
        self.assertIn("gate", heads)
        self.assertFalse([h for h in heads if h[:1] == "-" or h[-1:] == "-" or "/" in h], heads)
        self.assertFalse([h for h in heads if not any(ch.isalpha() for ch in h)], heads)

    # -- Arabic أوه at level 1: an interjection its dictionary files as a verb ------------------------------------
    def test_a_word_its_translations_say_as_an_interjection_is_left_out(self):
        # أوه has one page, a verb (to moan); its sentences say "Oh", which the English dictionary files as an
        # interjection: out, as the interjections are (3.7).  A word they translate as a word stays
        rows = [("أوه، هل كان الأمر كذلك؟", "Oh, was it so?"),
                ("أوه، لا، هذا لم يتم.", "Oh, no, that was not done."),
                ("أوه، من الرائع التفكير في الكتاب.", "Oh, it is glorious to think of the book."),
                ("أوه، أنا بخير.", "Oh, I am fine."),
                ("هذا الكتاب جديد.", "This book is new."), ("قرأت الكتاب أمس.", "I read the book yesterday."),
                ("الكتاب على الطاولة.", "The book is on the table.")]
        # (and sentences enough without "oh" that its four are plainly its own, as in a real corpus)
        rows += [("قرأ الولد الكتاب رقم %s." % n, "The boy read book number %s." % n)
                 for n in ("واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة")]
        self.dictionary("en", [(1, "oh", "intj", "An expression of surprise.", []),
                               (2, "book", "noun", "A collection of sheets.", [])])
        self.corpus("ar", "en", rows)
        self.dictionary("ar", [(1, "أوه", "verb", "to moan, sigh", []), (2, "كتاب", "noun", "book", ["الكتاب"])])
        c = self.build("ar", "en")
        self.assertNotIn("أوه", self.keys(c))
        self.assertIn("كتاب", self.keys(c))

    # -- grouping: German einen and Hindi खैर are no word's --------------------------------------------------------
    def test_a_form_of_a_word_left_out_is_no_word_s(self):
        # S1 2.3 "German einen is no word's (a form of ein)": ein is an article, left out of every pack, and
        # einen is not the verb einen (to unite) instead.  Hindi खैर is ख़ैर's nuqtaless spelling, and ख़ैर is
        # first an interjection (well, anyway), left out (3.7): खैर is no word's, not the catechu tree's
        de = ([("Ich habe einen Hund.", "I have a dog."), ("Er kauft einen Hund.", "He buys a dog."),
               ("Wir sehen einen Hund.", "We see a dog."), ("Der Hund schläft.", "The dog sleeps."),
               ("Der Hund ist groß.", "The dog is big.")],
              [(1, "ein", "article", "a, an", ["einen", "eine", "einem"]),
               (2, "einen", "verb", "to unite", ["einte"]), (3, "Hund", "noun", "dog", [])], "einen", "Hund")
        hi = ([("खैर, कोई बात नहीं।", "Well, never mind."), ("खैर, चलो घर चलें।", "Anyway, let's go home."),
               ("खैर, अब बताओ।", "Well, now tell me."), ("खैर, मैं जाता हूँ।", "Anyway, I am going."),
               ("ख़ैर, अब बताओ।", "Well, now tell me."), ("यह घर बड़ा है।", "This house is big."),
               ("वह घर पर है।", "He is at home.")],
              [(1, "ख़ैर", "intj", "well, anyway", []), (2, "खैर", "noun", "nuqtaless form of ख़ैर", []),
               (3, "खैर", "noun", "catechu tree", []), (4, "घर", "noun", "house, home", [])], "खैर", "घर")
        for code, (rows, entries, form, kept) in (("de", de), ("hi", hi)):
            with self.subTest(code):
                self.tearDown()
                self.setUp()
                self.corpus(code, "en", rows)
                self.dictionary(code, entries)
                with patch.object(wordpack, "GRAMMAR_RANK", 0):
                    c = self.build(code, "en")
                self.assertEqual([k for (k,) in c.execute("SELECT key FROM form WHERE form = ?", (form,))], [])
                self.assertIn(kept.lower(), self.keys(c))

    # -- another script: so, OK, G in Chinese; AIDS, web, TEL ... in Japanese ------------------------------------
    def test_a_head_written_only_in_another_script_is_no_word(self):
        # Japanese AIDS and web head the katakana エイズ and ウェブ, which the dictionary gives as their spellings;
        # Tシャツ, a word of the language written with a Latin letter, stays
        self.dictionary("ja", [(1, "AIDS", "noun", "AIDS (acquired immune deficiency syndrome)", ["エイズ"]),
                               (2, "web", "noun", "the Internet", ["ウェブ"]),
                               (3, "Tシャツ", "noun", "a T-shirt", []), (4, "研究", "noun", "research", []),
                               (5, "私", "pron", "I", []), (6, "赤い", "adj", "red", [])])
        rows = [("私はエイズの研究をしている。", "I do research on AIDS."),
                ("エイズの研究。", "Research on AIDS."), ("エイズは病気だ。", "AIDS is a disease."),
                ("ウェブの研究。", "Research on the web."), ("ウェブを見る。", "I look at the web."),
                ("ウェブは大きい。", "The web is big."),
                ("赤いTシャツ。", "A red T-shirt."), ("私のTシャツ。", "My T-shirt."), ("Tシャツを買う。", "I buy a T-shirt.")]
        self.corpus("ja", "en", rows)
        c = self.build("ja", "en")
        heads = self.heads(c)
        self.assertFalse({"AIDS", "web"} & heads, heads)
        self.assertIn("Tシャツ", heads)

    def test_the_brief_s_own_words_with_a_latin_letter_stay_in_chinese_and_japanese(self):
        # S1 2.3: "A head with Latin letters passes when the dictionary has it as an entry of the language
        # (T恤, X光, Eメール, PETボトル)"; what remains, so and OK in Chinese (好 and 所 filed only as their
        # forms here), is no word
        zh = ([(1, "T恤", "noun", "T-shirt", []), (2, "X光", "noun", "X-ray", []), (3, "OK", "intj", "okay", ["好"]),
               (4, "so", "noun", "a Latin page", ["所"]), (5, "我", "pron", "I, me", []), (6, "买", "verb", "to buy", []),
               (7, "红", "adj", "red", []), (8, "医生", "noun", "doctor", [])],
              [("我买T恤。", "I buy a T-shirt."), ("红T恤。", "A red T-shirt."), ("我的T恤。", "My T-shirt."),
               ("医生X光。", "The doctor's X-ray."), ("我X光。", "My X-ray."), ("X光好。", "The X-ray is good."),
               ("好。", "OK."), ("我好。", "I am good."), ("医生好。", "The doctor is good."),
               ("所好。", "The place is good.")], ("T恤", "X光"))
        ja = ([(1, "Eメール", "noun", "e-mail", []), (2, "PETボトル", "noun", "PET bottle", []),
               (3, "私", "pron", "I", []), (4, "赤い", "adj", "red", []), (5, "送る", "verb", "to send", [])],
              [("私のEメール。", "My e-mail."), ("Eメールを送る。", "I send an e-mail."), ("赤いEメール。", "A red e-mail."),
               ("私のPETボトル。", "My PET bottle."), ("赤いPETボトル。", "A red PET bottle."),
               ("PETボトルを送る。", "I send a PET bottle.")], ("Eメール", "PETボトル"))
        for code, (entries, rows, stay) in (("zh", zh), ("ja", ja)):
            with self.subTest(code):
                self.tearDown()
                self.setUp()
                self.dictionary(code, entries)
                self.corpus(code, "en", rows)
                c = self.build(code, "en")
                heads = self.heads(c)
                for h in stay:
                    self.assertIn(h, heads)
                self.assertFalse({h for h in heads if not any(ord(ch) > 0x2e7f for ch in h)}, heads)

    # -- basic concepts deeper than level 2: French sucer, German breit -------------------------------------------
    def test_a_basic_concept_is_moved_up_though_another_word_s_page_names_it_first(self):
        # German weit's page begins "wide" and the pack teaches it as "far"; French super has a verb page "to
        # suck" and is taught as "great".  The concept's own word (breit, sucer) is moved to level 2 all the same
        words = ["casa", "gatto", "lontano", "tavolo", "porta", "vino", "largo", "sedia"]
        rows = []
        for i, w in enumerate(words):
            rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
        self.corpus("it", "en", rows)
        senses = {"largo": "wide, broad", "lontano": "wide\nlarge\nfar, distant"}
        # largo's page first, so that the concept's word is largo
        ids = {"largo": 1}
        self.dictionary("it", [(ids.get(w, 10 + i), w, "noun" if w not in ("largo", "lontano") else "adj",
                                senses.get(w, "thing %d" % i), []) for i, w in enumerate(words)])
        with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
            b = WhichWord.loaded(self, "it")
            self.assertEqual(b.words["lontano"].level, 2)
            self.assertEqual(b.core_moved, ["largo"])
            self.assertEqual(b.words["largo"].level, 2)


# رعاية "care" and سيارة "car": the English stem made care, caring and cared `car`, so the two shared one
# translation and the pack made them synonyms (TODOs/phase2/mend-words.md A3; the owner's answer W1 of
# 2026-12-11: a short word keeps its e, lib/getsyn.py SHORT_CVC)
AR_CARE = [("المستشفى يقدم رعاية جيدة للمرضى.", "The hospital gives good care to the sick."),
           ("تحتاج أمي إلى رعاية طبية كل يوم.", "My mother needs medical care every day."),
           ("رعاية الأطفال عمل مهم جدا.", "Caring for children is very important work."),
           ("شكرا على رعاية القطط في غيابي.", "Thank you for caring for the cats while I was away."),
           ("هي تعمل في رعاية كبار السن.", "She works in the care of old people."),
           ("لقد تلقى رعاية ممتازة في المستشفى.", "He received excellent care in the hospital.")]
AR_CAR = [("اشترى أخي سيارة جديدة أمس.", "My brother bought a new car yesterday."),
          ("سيارة أبي حمراء وكبيرة.", "My father's car is red and big."),
          ("لدينا سيارة صغيرة في البيت.", "We have a small car at home."),
          ("أين سيارة المدير الآن؟", "Where is the manager's car now?"),
          ("هذه سيارة سريعة جدا.", "This is a very fast car."),
          ("ركبنا سيارة صديقي إلى المدينة.", "We rode in my friend's car to the city.")]
AR_FILLER = [("ذهبت إلى السوق مع صديقي.", "I went to the market with my friend."),
             ("الجو جميل اليوم في المدينة.", "The weather is nice today in the city."),
             ("أكلنا الخبز والجبن في الصباح.", "We ate bread and cheese in the morning."),
             ("قرأ الطالب الكتاب في المكتبة.", "The student read the book in the library.")]


class CareIsNotCar(Tree):
    def test_care_and_car_are_two_translations_and_no_synonyms(self):
        self.corpus("ar", "en", AR_CARE + AR_CAR + AR_FILLER)
        self.dictionary("ar", [(1, "رعاية", "noun", "care", []), (2, "سيارة", "noun", "car", [])])
        c = self.build("ar", "en")
        keys = {r[0]: r[1] for r in c.execute("SELECT head, key FROM word")}
        care, car = keys["رعاية"], keys["سيارة"]
        trans = {k: {r[0] for r in c.execute("SELECT trans FROM trans WHERE key = ? AND trans != ''", (k,))}
                 for k in (care, car)}
        self.assertIn("care", trans[care])
        self.assertIn("car", trans[car])
        self.assertFalse(trans[care] & trans[car], trans)
        syn = {tuple(r) for r in c.execute("SELECT key, other FROM syn")}
        self.assertNotIn((care, car), syn)
        self.assertNotIn((car, care), syn)


if __name__ == "__main__":
    unittest.main()
