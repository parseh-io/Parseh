#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glosscorpus.py: how common each sense is, counted from the sentence pairs on the computer.

A small corpus is made here (corpus.create), its source side read by a stand-in for glossunits (one key a word, a
unit one key), so the aligner and the earned rule are what is tested: nothing is fetched, no dictionary is needed
but the stand-in's."""
import functools
import multiprocessing
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess

HERE = os.path.dirname(os.path.abspath(__file__))
import corpus                                                   # noqa: E402
import glosscorpus                                              # noqa: E402

# A made-up language "tr" glossed in English: mox is "brain" in most of its sentences and "marrow" in a few, as مخ.
# fen is "go", ta is a function word, Zor a name, "pa lo" one unit (to think).
LEX = {"mox": "noun", "fen": "verb", "ta": "", "zor": "name", "pa lo": "verb", "bix": "noun", "kul": "adj",
       "dun": "noun", "sel": "noun"}


def units(code, sentence):
    """[(key, text, content)] as glosscorpus reads a sentence: "pa lo" one unit, ta a function word, Zor a name."""
    ws = sentence.lower().strip(".").split()
    out, i = [], 0
    while i < len(ws):
        if ws[i] == "pa" and i + 1 < len(ws) and ws[i + 1] == "lo":
            out.append(("pa lo", "pa lo", True))
            i += 2
            continue
        w = ws[i]
        if w == "zan":                                  # a form the look-up reads as the verb first (زن: زدن, زن)
            out.append(("zad", "zad", True, ("zan",)))
            i += 1
            continue
        out.append((w, w, LEX.get(w, "noun") not in ("", "name")))
        i += 1
    return out


def pairs():
    """(tr, en) pairs: enough of them that IBM Model 1 tells the words apart."""
    out = []
    fill = [("bix", "box"), ("kul", "red"), ("dun", "house"), ("sel", "chair")]
    for n in range(40):
        a, b = fill[n % 4]
        c, d = fill[(n + 1) % 4]
        out.append(("ta mox %s." % a, "the brain %s." % b))
        out.append(("fen ta %s %s." % (a, c), "go to the %s %s." % (b, d)))
        out.append(("Zor fen %s." % a, "Zor goes %s." % b))
        out.append(("pa lo ta %s." % c, "think of the %s." % d))
        out.append(("%s %s." % (a, c), "%s %s." % (b, d)))
    for n in range(8):
        out.append(("mox ta %s." % fill[n % 4][0], "marrow of the %s." % fill[n % 4][1]))
    out.append(("mox dun.", "spinal house."))          # one stray sentence: never earned
    for n in range(12):                                  # a name written in the language's letters: Ellen
        out.append(("ela %s." % fill[n % 4][0], "the %s of Ellen." % fill[n % 4][1]))
    for n in range(24):                                  # "mel ta", like مثل این که: "it seems", never "like the"
        a, b = fill[n % 4]
        c, d = fill[(n + 1) % 4]
        out.append(("mel ta %s %s." % (a, c), "it seems %s %s." % (b, d)))
    for n in range(16):                                  # mel alone is "like"
        out.append(("mel %s." % fill[n % 4][0], "like %s." % fill[n % 4][1]))
    for n in range(20):
        out.append(("zan %s." % fill[n % 4][0], "woman %s." % fill[n % 4][1]))
        out.append(("zad %s." % fill[n % 4][0], "hit %s." % fill[n % 4][1]))
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glosscorpus-")
        self.cdir = os.path.join(self.tmp, "corpus")
        self.ldir = os.path.join(self.tmp, "lexicon")
        c = corpus.create(os.path.join(self.cdir, "tr-en.db"))
        for i, (s, d) in enumerate(pairs()):
            c.execute("INSERT INTO pair (id, src, dst) VALUES (?, ?, ?)", (i + 1, s, d))
        c.commit()
        c.close()
        self.old = (glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR, glosscorpus.units_of, glosscorpus.named_of,
                    glosscorpus.CHUNK, glosscorpus.MIN_PAIRS)
        glosscorpus.MIN_PAIRS = 50                      # the toy corpus is smaller than a real one may be
        glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR = self.cdir, self.ldir
        glosscorpus.units_of = units
        glosscorpus.named_of = lambda code, gloss, text: {"mox": ["brain", "marrow"], "fen": ["to go"],
                                                              "zan": ["woman"], "zad": ["to hit"],
                                                              "mel": ["like"], "ta": ["of", "the"]}.get(text, [])
        self.old_phrase = glosscorpus.PHRASE_MIN, glosscorpus.PHRASE_LIFT, glosscorpus.PHRASES
        # the toy corpus's sequences are fewer than a real one's, and its function word ta a tenth of its words
        glosscorpus.PHRASE_MIN, glosscorpus.PHRASE_LIFT, glosscorpus.PHRASES = 12, 3.0, True
        glosscorpus.CHUNK = 37                          # several chunks, so that a stop between two is possible

    def tearDown(self):
        (glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR, glosscorpus.units_of, glosscorpus.named_of,
         glosscorpus.CHUNK, glosscorpus.MIN_PAIRS) = self.old
        glosscorpus.PHRASE_MIN, glosscorpus.PHRASE_LIFT, glosscorpus.PHRASES = self.old_phrase
        glosscorpus.close_all()
        shutil.rmtree(self.tmp)


class Counts(Base):
    def test_the_common_sense_first_and_the_rare_one_counted(self):
        got = glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(got["state"], "done")
        c = glosscorpus.counts("tr", "en", "mox")
        self.assertEqual([x[0] for x in c[:2]], ["brain", "marrow"], c)
        brain, marrow = c[0], c[1]
        self.assertGreaterEqual(brain[1], 35)
        self.assertGreaterEqual(marrow[1], 6)
        self.assertGreater(brain[2], 0.7)
        # the stray "spinal" of one sentence is under the earned bar (three sentences and a share)
        self.assertNotIn("spinal", [x[0] for x in c])

    def test_a_unit_aligns_as_one_and_a_verb_is_its_lemma(self):
        glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(glosscorpus.counts("tr", "en", "pa lo")[0][0], "think")
        self.assertEqual(glosscorpus.counts("tr", "en", "fen")[0][0], "go")

    def test_an_equivalent_goes_to_the_lemma_that_names_it(self):
        glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(glosscorpus.counts("tr", "en", "zan")[0][0], "woman")
        self.assertEqual([x[0] for x in glosscorpus.counts("tr", "en", "zad")], ["hit"])

    def test_function_words_and_names_are_given_no_meaning(self):
        glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(glosscorpus.counts("tr", "en", "ta"), [])
        self.assertEqual(glosscorpus.counts("tr", "en", "zor"), [])
        # a gloss word written with a capital inside its sentences is a name: never a meaning the dictionary lacks
        self.assertNotIn("Ellen", [x[0] for x in glosscorpus.counts("tr", "en", "ela")])
        self.assertNotIn("ellen", [x[0] for x in glosscorpus.counts("tr", "en", "ela")])

    def test_examples_and_the_door_without_a_file(self):
        self.assertEqual(glosscorpus.counts("tr", "en", "mox"), [])          # nothing compiled: nothing, no error
        self.assertIsNone(glosscorpus.about("tr", "en"))
        glosscorpus.compile("tr", "en", workers=1)
        ex = glosscorpus.examples("tr", "en", "mox", "marrow")
        self.assertTrue(ex and all(r.startswith("p:") for r in ex))
        self.assertEqual(glosscorpus.about("tr", "en")["pairs"], len(pairs()))

    def test_stopped_and_resumed(self):
        calls = {"n": 0}

        def cancel():
            calls["n"] += 1
            return calls["n"] == 3                      # stop inside the reading
        got = glosscorpus.compile("tr", "en", workers=1, cancel=cancel)
        self.assertEqual(got["state"], "stopped")
        self.assertEqual(glosscorpus.counts("tr", "en", "mox"), [])
        said = []
        got = glosscorpus.compile("tr", "en", workers=1, say=lambda step, done, total: said.append(step))
        self.assertEqual(got["state"], "done")
        self.assertGreater(got["resumed"], 0)           # the chunks read before the stop were not read again
        self.assertIn("aligning", said)
        self.assertEqual(glosscorpus.counts("tr", "en", "mox")[0][0], "brain")

    def test_a_finished_count_leaves_no_work_folder(self):
        """a0.8.7 left it, 209 MB of Persian-English: compile's own `keep` was hidden by a function of that name."""
        work = glosscorpus._work_dir("tr", "en")
        asked = iter([False] * 2 + [True] * 99)
        self.assertEqual(glosscorpus.compile("tr", "en", workers=1, cancel=lambda: next(asked))["state"], "stopped")
        self.assertEqual(sorted(os.listdir(work)), ["read-00000.pkl", "read-00001.pkl", "stamp"])  # what Go on needs
        got = glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual((got["state"], got["resumed"]), ("done", 2))
        self.assertEqual(os.listdir(self.ldir), ["tr-en.corpus.db"])
        glosscorpus.compile("tr", "en", workers=1, force=True, keep=True)       # asked to keep it, it does
        self.assertIn("stamp", os.listdir(work))

    def test_what_an_older_count_left_goes_at_the_pair_s_next(self):
        glosscorpus.compile("tr", "en", workers=1, keep=True)                   # as a0.8.7 left it: beside its counts
        work = glosscorpus._work_dir("tr", "en")
        others = [os.path.join(self.ldir, n) for n in ("fa-en.corpus.db.work", "tr-it.corpus.db.work", "tr-en.corpus.db.work2")]
        for d in others:
            shutil.copytree(work, d)
        self.assertEqual(glosscorpus.compile("tr", "en", workers=1)["state"], "kept")       # counted already: at once
        self.assertFalse(os.path.exists(work))
        self.assertEqual([os.path.isfile(os.path.join(d, "stamp")) for d in others], [True] * 3)    # no other's
        self.assertEqual(glosscorpus.counts("tr", "en", "mox")[0][0], "brain")
        # a folder of that name that no count made, and one elsewhere that the name points at, are left
        os.mkdir(work)
        open(os.path.join(work, "mine.txt"), "w").close()
        glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(os.listdir(work), ["mine.txt"])
        if os.name != "nt":
            shutil.rmtree(work)
            os.symlink(others[0], work)
            glosscorpus.compile("tr", "en", workers=1)
            self.assertTrue(os.path.isfile(os.path.join(others[0], "stamp")))

    def test_no_collection_none(self):
        got = glosscorpus.compile("ca", "en", workers=1)
        self.assertEqual(got["state"], "no collection")


class LargeCollection(Base):
    """What only a large collection reaches, on one made here: more chunks than there are processes, the words asked of
    the dictionaries in processes too (2,000 of them), the aligner's second block and the second look at the cancel
    while counting (20,000 pairs).  tests/glosscount_page.mjs counts a small part of a real collection."""
    WORDS, PAIRS = 2400, 20600

    def setUp(self):
        super().setUp()
        c = corpus.create(os.path.join(self.cdir, "fa-en.db"))
        # each word in 17 sentences or so, with another neighbour each time, so that the aligner tells them apart
        rows = [(n + 1, "ka%d ka%d." % (n % self.WORDS, (n * 7 + n // self.WORDS) % self.WORDS),
                 "en%d en%d." % (n % self.WORDS, (n * 7 + n // self.WORDS) % self.WORDS)) for n in range(self.PAIRS)]
        rows[10] = (11, "boom ka1.", "en1.")                    # the reader refuses it
        rows[20] = (21, "ka1 " * 61, "en1.")                    # a paragraph, not a sentence
        c.executemany("INSERT INTO pair (id, src, dst) VALUES (?, ?, ?)", rows)
        c.commit()
        c.close()
        glosscorpus.CHUNK = 1000                                # 21 chunks

        def read(code, sentence):
            if "boom" in sentence:
                raise ValueError("a sentence the reader refuses")
            return units(code, sentence)
        glosscorpus.units_of = read
        self.asked = os.path.join(self.tmp, "asked")

        def named(code, gloss, text):
            with open(self.asked, "a") as f:
                f.write("%d\n" % os.getpid())
            return ["en" + text[2:]]                          # ka5: en5
        glosscorpus.named_of = named
        glosscorpus.PHRASES = False

    def rows(self):
        c = sqlite3.connect(glosscorpus.path_for("fa", "en"))
        try:
            tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'") if r[0] != "meta")
            return {t: sorted(map(repr, c.execute("SELECT * FROM %s" % t))) for t in tables}
        finally:
            c.close()

    @unittest.skipIf(os.name == "nt", "the made reader reaches the processes by a fork")
    def test_many_processes_stopped_and_resumed_count_as_one_does(self):
        alone = glosscorpus.compile("fa", "en", workers=1)
        self.assertEqual((alone["state"], alone["pairs"]), ("done", self.PAIRS - 2))    # those two left out, no more
        want = self.rows()
        self.assertEqual([x[0] for x in glosscorpus.counts("fa", "en", "ka5")][:1], ["en5"])
        os.unlink(self.asked)
        shutil.rmtree(glosscorpus._work_dir("fa", "en"), ignore_errors=True)       # read again, from nothing
        said = []
        got = glosscorpus.compile("fa", "en", workers=3, force=True, say=lambda *a: said.append(a),
                                  cancel=lambda: ("reading", 5, 21) in said)
        self.assertEqual(got["state"], "stopped")
        self.assertEqual(said[-1], ("reading", 5, 21))          # heard between two chunks, others still to be read
        said = []
        got = glosscorpus.compile("fa", "en", workers=3, force=True, say=lambda *a: said.append(a))
        self.assertEqual((got["state"], got["resumed"], got["pairs"]), ("done", 5, self.PAIRS - 2))
        self.assertIn(("counting", 20000, self.PAIRS - 2), said)
        with open(self.asked) as f:
            pids = set(f.read().split())
        self.assertGreater(len(pids), 1)                        # the dictionaries were asked in processes
        self.assertNotIn(str(os.getpid()), pids)
        self.assertEqual(self.rows(), want)

    def stops(self, inside, job):
        """A count of three processes, stopped once `inside` (a step, done) is said, where the others' `job` ends just
        as the count ends them: each result is written half, and the rest a moment after.  One of a0.8.7's stops in some
        hundreds fell there: the process was ended in that moment, and the count waited for the rest for ever, its row
        at "Stopping"."""
        here, whole, look, end = os.getpid(), Connection._send, Connection._poll, BaseProcess.terminate
        ending, middle = multiprocessing.RawValue("b", 0), multiprocessing.RawValue("b", 0)
        read = getattr(glosscorpus, job)

        mine = []                                       # in a process: its next result is one of those written half

        def told():                                     # in a process: the count has told it to end
            flag = getattr(glosscorpus, "_ENDING", None)
            return flag is not None and flag.value

        def until(flag, secs=2.0):
            for _ in range(int(secs * 100)):
                if flag.value or told():
                    break
                time.sleep(0.01)

        @functools.wraps(read)
        def after_the_first(args):
            if args[2][0][0] != "p:1" and "ka0" not in args[2] and not told():      # the first chunk, the first words
                mine.append(1)
                until(ending)
            return read(args)

        def halves(self, buf, *a):
            if mine and os.getpid() != here:
                mine.clear()
                whole(self, buf[:len(buf) // 2])
                middle.value = 1
                until(multiprocessing.RawValue("b", 0), 3.0)
                time.sleep(0.1)
                middle.value = 0
                buf = buf[len(buf) // 2:]
            whole(self, buf)

        def ended(self):
            ending.value = 1
            until(middle)
            end(self)

        def looked(self, timeout):
            if "_handle_results" in threading.current_thread().name:      # the pool's own last look for a result
                until(ending, 0.5)
                if ending.value:
                    until(middle)
            return look(self, timeout)
        said, got = [], []
        t = threading.Thread(daemon=True, target=lambda: got.append(glosscorpus.compile(
            "fa", "en", workers=3, say=lambda step, done, total: said.append((step, done)), cancel=lambda: inside in said)))
        setattr(glosscorpus, job, after_the_first)
        Connection._send, Connection._poll, BaseProcess.terminate = halves, looked, ended
        try:
            t.start()
            t.join(30)
        finally:
            setattr(glosscorpus, job, read)
            Connection._send, Connection._poll, BaseProcess.terminate = whole, look, end
            for p in multiprocessing.active_children() if t.is_alive() else ():
                p.kill()
        self.assertFalse(t.is_alive(), "stopped at %s %d, the count never ends" % inside)
        self.assertEqual((got[0]["state"], said[-1]), ("stopped", inside))
        self.assertEqual(multiprocessing.active_children(), [])

    @unittest.skipIf(os.name == "nt", "the made reader reaches the processes by a fork")
    def test_a_stop_while_another_process_writes_what_it_read_ends(self):
        self.stops(("reading", 1), "_read_rows")
        self.assertEqual(sorted(os.listdir(glosscorpus._work_dir("fa", "en"))), ["read-00000.pkl", "stamp"])

    @unittest.skipIf(os.name == "nt", "the made reader reaches the processes by a fork")
    def test_a_stop_while_another_process_writes_what_the_dictionaries_say_ends(self):
        self.stops(("naming", 200), "_named_rows")

    @unittest.skipIf(glosscorpus._np() is None, "numpy is not here: the aligner has no blocks without it")
    def test_the_aligner_in_blocks_links_as_in_one(self):
        np = glosscorpus._np()
        seen = []

        One = glosscorpus._Side

        class Side(One):
            def __init__(self, np, A, Aoff, B, Boff, nA, nB):
                super().__init__(np, A, Aoff, B, Boff, nA, nB)
                seen.append(len(self.chunks))
                whole = One(np, A, Aoff, B, Boff, nA, nB, chunk_pairs=10 ** 9)
                whole.train()
                self.whole = whole

            def best(self):
                got = super().best()
                np.testing.assert_allclose(self.t, self.whole.t)
                np.testing.assert_array_equal(got, self.whole.best())
                return got
        glosscorpus._Side = Side
        try:
            self.assertEqual(glosscorpus.compile("fa", "en", workers=1)["state"], "done")
        finally:
            glosscorpus._Side = One
        self.assertEqual(seen, [2, 2])                          # each direction, in two blocks


class Phrases(Base):
    def test_off_by_default_no_phrase_is_counted(self):
        glosscorpus.PHRASES = False
        glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(glosscorpus.phrases("tr", "en", units("tr", "mel ta bix kul.")), [])
        self.assertEqual(glosscorpus.about("tr", "en")["phrases"], 0)

    def test_a_phrase_earns_what_its_parts_do_not_say(self):
        self.assertEqual(glosscorpus.phrases("tr", "en", units("tr", "mel ta bix kul.")), [])     # nothing compiled
        glosscorpus.compile("tr", "en", workers=1)
        got = glosscorpus.phrases("tr", "en", units("tr", "mel ta bix kul."))
        self.assertEqual([(g["start"], g["end"], g["text"]) for g in got], [(0, 2, "mel ta")], got)
        top = got[0]["equivalents"][0]
        self.assertIn(top["text"], ("it seems", "seems"), got)
        self.assertGreaterEqual(top["count"], 12)
        # the part alone keeps its own meaning (its counts still hold the phrase's sentences too)
        self.assertIn("like", [x[0] for x in glosscorpus.counts("tr", "en", "mel")])

    def test_a_sequence_its_parts_say_is_no_phrase(self):
        # "bix kul" stands together in 40 sentences, and says "box red": what bix and kul say
        glosscorpus.compile("tr", "en", workers=1)
        self.assertEqual(glosscorpus.phrases("tr", "en", units("tr", "bix kul.")), [])
        self.assertEqual(glosscorpus.phrases("tr", "en", units("tr", "ta mox bix.")), [])
        self.assertEqual(glosscorpus.phrases("tr", "en", units("tr", "zor fen bix.")), [])      # a name and "go"

    def test_a_phrase_is_found_with_units_given_as_keys(self):
        glosscorpus.compile("tr", "en", workers=1)
        got = glosscorpus.phrases("tr", "en", ["dun", "mel", "ta", "kul"])
        self.assertEqual([(g["start"], g["end"]) for g in got], [(1, 3)])
        self.assertIn("n", got[0])


class WithoutEnglish(Base):
    def test_a_pair_without_english_is_composed_through_it(self):
        # en-it's own counts: brain is cervello, go is andare
        c = corpus.create(os.path.join(self.cdir, "en-it.db"))
        ps = ([("the brain.", "il cervello.")] * 20 + [("go home.", "andare casa.")] * 20 +
              [("the home.", "la casa.")] * 20 + [("the marrow.", "il midollo.")] * 6)
        for i, (s, d) in enumerate(ps):
            c.execute("INSERT INTO pair (id, src, dst) VALUES (?, ?, ?)", (i + 1, s, d))
        c.commit()
        c.close()

        def en_units(code, sentence):
            if code == "en":
                return [(w, w, w not in ("the",)) for w in sentence.lower().strip(".").split()]
            return units(code, sentence)
        glosscorpus.units_of = en_units
        # mox is named "brain" and "marrow" by tr's dictionaries, brain "cervello" by English's, marrow's midollo not
        glosscorpus.named_of = lambda code, gloss, text: {("tr", "en", "mox"): ["brain", "marrow"],
                                                          ("en", "it", "brain"): ["cervello"],
                                                          ("tr", "it", "mox"): ["cervello"]}.get((code, gloss, text), [])
        glosscorpus.compile("tr", "en", workers=1)
        glosscorpus.compile("en", "it", workers=1)
        c = corpus.create(os.path.join(self.cdir, "tr-it.db"))  # a collection of its own, too small to align
        c.execute("INSERT INTO pair (id, src, dst) VALUES (1, 'mox.', 'cervello.')")
        c.commit()
        c.close()
        got = glosscorpus.compile("tr", "it", workers=1)
        self.assertEqual(got["state"], "done")
        self.assertEqual(got["through"], "en")
        c = glosscorpus.counts("tr", "it", "mox")
        self.assertEqual(c[0][0], "cervello", c)
        # a sense the pair's own dictionaries do not name (marrow: midollo) is counted, never earned (COMPOSED_BAR)
        d = glosscorpus.details("tr", "it", "mox")["equivalents"]
        self.assertIn("midollo", [e["text"] for e in d if not e["earned"]], d)
        self.assertNotIn("midollo", [x[0] for x in c])


class GlossForms(Base):
    """A gloss language other than English is folded by its dictionary's form table: donne and donna one row."""

    def setUp(self):
        super().setUp()
        import lookup
        import sqlite3
        self.ddir = os.path.join(self.tmp, "dict")
        os.makedirs(self.ddir)
        d = sqlite3.connect(os.path.join(self.ddir, "it.db"))
        d.executescript("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT NOT NULL);"
                        "CREATE TABLE form (form TEXT NOT NULL, entry_id INTEGER NOT NULL);")
        for i, h in enumerate(("cervello", "midollo", "parte", "partire", "essere", "sonno", "casa"), 1):
            d.execute("INSERT INTO entry VALUES (?, ?)", (i, h))
        for f, e in (("cervelli", 1), ("midolli", 2), ("parte", 4), ("sono", 5), ("sono", 6), ("case", 7)):
            d.execute("INSERT INTO form VALUES (?, ?)", (f, e))
        d.commit()
        d.close()
        self.old_dict = lookup.DICT_DIR
        lookup.DICT_DIR = self.ddir
        glosscorpus._GX.clear()

    def tearDown(self):
        import lookup
        lookup.DICT_DIR = self.old_dict
        glosscorpus._GX.clear()
        super().tearDown()

    def test_a_form_of_one_headword_is_that_headword(self):
        gx = glosscorpus.FormGloss("it")
        got = gx.tokens("I cervelli sono in parte case. Cervelli")
        self.assertEqual([s for s, _k in got], ["I", "cervello", "sono", "in", "parte", "casa", "Cervello"])
        # sono is a form of two headwords, parte a headword itself: both stay as written
        self.assertEqual(gx.fold("cervelli"), gx.fold("cervello"))
        # English keeps its own stem, no form table read
        self.assertEqual([k for _s, k in glosscorpus.FormGloss("en").tokens("the brains")][-1], "brain")

    def test_the_counts_add_up(self):
        c = corpus.create(os.path.join(self.cdir, "en-it.db"))
        ps = ([("brain.", "cervello.")] * 12 + [("brains.", "cervelli.")] * 12 +
              [("house.", "casa.")] * 12 + [("houses.", "case.")] * 12 + [("marrow.", "midollo.")] * 6 +
              [("brain house.", "cervello casa.")] * 6)
        for i, (s, d) in enumerate(ps):
            c.execute("INSERT INTO pair (id, src, dst) VALUES (?, ?, ?)", (i + 1, s, d))
        c.commit()
        c.close()
        glosscorpus.units_of = lambda code, sentence: [
            (w.rstrip("s") if w != "the" else w, w, w != "the") for w in sentence.lower().strip(".").split()]
        glosscorpus.named_of = lambda code, gloss, text: []
        self.assertEqual(glosscorpus.compile("en", "it", workers=1)["state"], "done")
        got = glosscorpus.details("en", "it", "brain")["equivalents"]
        self.assertEqual(got[0]["text"], "cervello", got)
        self.assertEqual(got[0]["count"], 30, got)
        self.assertNotIn("cervelli", [e["text"] for e in got])


class WordForm(Base):
    """An earned English that is only a verb form is not offered for a head its dictionary gives only as a noun,
    adjective or adverb (تضرع "implored", حاکم "ruled"): kept as a count, unearned."""

    def setUp(self):
        super().setUp()
        self.old_form = glosscorpus.HEAD_POS, glosscorpus.VERB_ONLY
        glosscorpus.VERB_ONLY = lambda gloss, shown: shown in ("think", "brain")

    def tearDown(self):
        glosscorpus.HEAD_POS, glosscorpus.VERB_ONLY = self.old_form
        super().tearDown()

    def counts(self, pos):
        glosscorpus.close_all()
        glosscorpus.HEAD_POS = lambda code, text: pos.get(text)
        self.assertEqual(glosscorpus.compile("tr", "en", workers=1, force=True)["state"], "done")
        return glosscorpus.counts("tr", "en", "pa lo")

    def test_a_verb_form_is_not_offered_for_a_noun(self):
        # "pa lo" earns "think" from its sentences alone (no dictionary names it)
        self.assertEqual(self.counts({})[0][0], "think")
        self.assertEqual(self.counts({"pa lo": {"noun", "verb"}})[0][0], "think")
        self.assertNotIn("think", [x[0] for x in self.counts({"pa lo": {"noun"}})])
        think = [e for e in glosscorpus.details("tr", "en", "pa lo")["equivalents"] if e["text"] == "think"]
        self.assertEqual([(e["earned"], e["count"] >= 30) for e in think], [(0, True)], think)
        # a meaning the dictionary names is never demoted: mox's "brain"
        self.assertEqual(glosscorpus.counts("tr", "en", "mox")[0][0], "brain")

    def test_the_rule_itself(self):
        kept = [("a", "slept", 9, .5, 0, [], 1), ("b", "sleep", 5, .3, 0, [], 1), ("c", "nap", 2, .1, 1, [], 1),
                ("d", "rest", 1, .05, 0, [], 0)]
        vo = lambda s: s == "slept"
        self.assertEqual([(k, e) for k, _s, _c, _sh, _n, _r, e in glosscorpus._form_checked(kept, {"noun"}, vo)],
                         [("b", 1), ("c", 1), ("a", 0), ("d", 0)])
        self.assertEqual(glosscorpus._form_checked(kept, {"noun", "verb"}, vo), kept)
        self.assertEqual(glosscorpus._form_checked(kept, None, vo), kept)


if __name__ == "__main__":
    unittest.main()
