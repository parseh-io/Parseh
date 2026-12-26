# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary panel's door reads units (a0.8.7, second round: TODOs/PROMPT-a0.8.7-panel-units.md).

    python3 -m unittest tests.test_lookupunits

A. Every word of a long sentence has its row: the door (serve.py _lookup_answer: the book's __lookup, the player's
   /youtube/api/lookup, the Words door's /words/api/dict) looks the whole text up, a word written twice listed once.
B. The unit in the panel (lib/lookupunits.py): the multi-word unit glossunits.units reads in the sentence is added to
   each of its words' `compounds`, and a word whose units lemma differs gets that entry first.  A name, a unit the
   reader is unsure of, a unit without an entry add nothing; the payload keeps its shape.

Dictionaries are written here in lib/getdict.py's shape (tests/test_wordpack.py make_dict); nothing is downloaded,
and the server the door tests boot keeps every store in a temporary tree."""
import copy
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIX = os.path.join(HERE, "fixtures")
import glossunits                                   # noqa: E402
import lookup                                       # noqa: E402
import lookupunits                                  # noqa: E402
from test_wordpack import make_dict                 # noqa: E402

# a sentence of 30 different words, every one in the dictionary, the last «zucca»
LONG_WORDS = ["acqua", "barca", "carta", "dente", "erba", "fiore", "gatto", "isola", "lago", "mare", "naso", "oca",
              "pane", "rana", "sale", "tavolo", "uva", "vino", "zaino", "albero", "bosco", "cielo", "dado", "ferro",
              "gelo", "lana", "mela", "nube", "orso", "zucca"]
LONG = " ".join(LONG_WORDS) + "."

IT = [(k + 100, w, "noun", "thing %d" % k, []) for k, w in enumerate(LONG_WORDS)] + [
    (1, "drogare", "verb", "to drug", ["drogano"]),
    (2, "drogarsi", "verb", "to take drugs", ["si drògano", "si dròga"]),
    (3, "si", "pron", "oneself", []),
    (4, "quando", "conj", "when", []),
    (6, "essere", "verb", "to be", ["era"]),
    (7, "ragazzo", "noun", "boy", ["ragazzi"]),
    (8, "i", "art", "the", []),
    (9, "sera", "noun", "evening", []),
    (20, "prendere sole", "phrase", "to sunbathe", []), (21, "prendere", "verb", "to take", ["prende"]),
    (22, "sole", "noun", "sun", []), (24, "prendere qualcosa", "phrase", "to take something", []),
    (26, "prendere sale", "phrase", "see prendere, sale", []), (27, "di le", "phrase", "of the", []),
]
SOLE = "lei prende sole di la."
DROGANO = "i ragazzi si drogano quand’era sera."
FA = [(1, "باز", "adj", "open", []), (2, "کردن", "verb", "to do", ["کرد", "می‌کرد"]),
      (3, "باز کردن", "verb", "to open", ["باز کرد", "باز میکرد", "باز می‌کرد"]),
      (4, "در", "noun", "door", []), (5, "را", "postp", "(object marker)", [])]
BAZ = "در را باز می‌کرد."
TR = [(1, "ev", "noun", "house", ["evi"]), (2, "büyük", "adj", "big", []), (3, "bu", "det", "this", [])]
EV = "bu büyük ev."


def _dicts(where):
    make_dict(os.path.join(where, "it.db"), IT)
    make_dict(os.path.join(where, "fa.db"), FA)
    make_dict(os.path.join(where, "tr.db"), TR)


def _row(r, word):
    return next(w for w in r["words"] if w["word"].rstrip(".") == word)


def _door(code, text, sentence):
    """What the door does to a chunk, after core's look-up: the whole text, once a word, then the units."""
    r = lookup.look_up(code, text, whole=lookupunits.WHOLE)
    r = lookupunits.once(r)
    lookup.in_context(code, r, text, sentence)
    lookupunits.apply(code, r, text, sentence)
    return r


class Joining(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="lookupunits-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        lookup._CONNS.__dict__.clear()
        glossunits._READS.clear()
        lookupunits.forget()
        _dicts(self.tmp)
        # the analyzer is the reader's choice (Settings -> Linguistic analysis); off here unless a test says
        a = mock.patch.object(lookupunits, "_analysis", lambda code, sentence, variety=None: None)
        a.start()
        self.addCleanup(a.stop)

    # ---- A
    def test_a_long_sentence_keeps_its_last_word(self):
        r = _door("it", LONG, LONG)
        self.assertEqual([w["word"].rstrip(".") for w in r["words"]], LONG_WORDS)
        self.assertTrue(_row(r, "zucca")["hits"])

    def test_a_word_written_twice_is_listed_once(self):
        s = "acqua barca acqua barca carta."
        self.assertEqual([w["word"].rstrip(".") for w in _door("it", s, s)["words"]], ["acqua", "barca", "carta"])

    # ---- B
    def test_the_reflexive_verb_is_the_words_compound(self):
        r = _door("it", "si drogano", DROGANO)
        for word in ("si", "drogano"):
            heads = [c["head"] for c in _row(r, word).get("compounds") or []]
            self.assertEqual(heads[:1], ["drogarsi"], word)
        c = _row(r, "drogano")["compounds"][0]
        self.assertEqual(set(c), {"head", "pos", "hit", "pieces", "words"})       # lookup.around's shape
        self.assertEqual(c["words"], ["si", "drogano"])
        self.assertEqual([DROGANO[a:a + n] for a, n in c["pieces"]], ["si", "drogano"])
        self.assertEqual(c["hit"]["headword"], "drogarsi")
        self.assertEqual(c["hit"]["senses"][:1], ["to take drugs"])
        self.assertEqual([h["headword"] for h in _row(r, "drogano")["hits"]], ["drogare"])  # its own, kept
        self.assertNotIn("note", c["hit"])          # the headword's own form row says nothing of «si drogano»

    def test_the_persian_compound_verb(self):
        r = _door("fa", "باز می‌کرد", BAZ)
        for word in ("باز", "می‌کرد"):
            self.assertEqual([c["head"] for c in _row(r, word).get("compounds") or []][:1], ["باز کردن"], word)

    def test_an_elision_gets_its_full_word_first(self):
        with mock.patch.object(lookupunits, "LEMMA_FIRST", {"it"}):
            r = _door("it", "quand’era sera.", DROGANO)
        row = next(w for w in r["words"] if w["word"].startswith("quand"))
        self.assertEqual(row["hits"][0]["headword"], "quando")

    def test_a_lemma_units_reads_otherwise_comes_first_and_nothing_is_removed(self):
        before = lookup.look_up("it", "ragazzi", whole=True)
        fake = [{"span": [0, 7], "pieces": [[0, 7]], "kind": "word", "lemma": "sera", "sure": True, "words": ["ragazzi"],
                 "entry": {"dict": "bilingual", "id": 9, "headword": "sera"}, "sort": "word"}]
        with mock.patch.object(glossunits, "units", lambda *a, **k: copy.deepcopy(fake)):
            with mock.patch.object(lookupunits, "LEMMA_FIRST", {"it"}):
                r = _door("it", "ragazzi", "ragazzi")
            lookupunits.forget()
            kept = _door("it", "ragazzi", "ragazzi")           # Italian is not among LEMMA_FIRST: as the panel had it
        heads = [h["headword"] for h in r["words"][0]["hits"]]
        self.assertEqual(heads[0], "sera")
        self.assertEqual(heads[1:], [h["headword"] for h in before["words"][0]["hits"]])
        self.assertEqual([h["headword"] for h in kept["words"][0]["hits"]],
                         [h["headword"] for h in before["words"][0]["hits"]])

    def test_the_reorder_is_for_the_languages_read(self):
        self.assertEqual(lookupunits.LEMMA_FIRST, {"fa", "hi", "ca", "fr", "en", "zh", "es"})

    def test_a_name_keeps_its_row(self):
        fake = [{"span": [0, 5], "pieces": [[0, 5]], "kind": "name", "lemma": "acqua", "sure": True,
                 "words": ["acqua"], "entry": {"dict": "bilingual", "id": 4, "headword": "quando"}, "sort": "name"},
                {"span": [0, 11], "pieces": [[0, 5], [6, 11]], "kind": "phrase", "lemma": "x", "sure": True,
                 "words": ["acqua", "barca"], "entry": None, "sort": "name"}]
        today = self._today("it", "acqua barca")
        with mock.patch.object(glossunits, "units", lambda *a, **k: copy.deepcopy(fake)):
            self.assertEqual(json.dumps(_door("it", "acqua barca", "acqua barca"), ensure_ascii=False), today)

    def test_an_unsure_unit_adds_nothing(self):
        fake = [{"span": [0, 11], "pieces": [[0, 5], [6, 11]], "kind": "compound-verb", "lemma": "drogarsi",
                 "sure": False, "words": ["acqua", "barca"], "sort": "compound verb",
                 "entry": {"dict": "bilingual", "id": 2, "headword": "drogarsi"}}]
        today = self._today("it", "acqua barca")
        with mock.patch.object(glossunits, "units", lambda *a, **k: copy.deepcopy(fake)):
            self.assertEqual(json.dumps(_door("it", "acqua barca", "acqua barca"), ensure_ascii=False), today)

    def test_a_passive_shows_its_own_lemma_with_the_note(self):
        s = "در باز شد."
        fake = [{"span": [3, 9], "pieces": [[3, 6], [7, 9]], "kind": "compound-verb", "lemma": "باز شدن",
                 "sure": True, "words": ["باز", "شد"], "sort": "compound verb", "entry": None,
                 "passive_of": {"dict": "bilingual", "id": 3, "headword": "باز کردن"},
                 "note": "the passive of «باز کردن»"}]
        with mock.patch.object(glossunits, "units", lambda *a, **k: copy.deepcopy(fake)):
            r = _door("fa", s, s)
        c = _row(r, "باز")["compounds"][0]
        self.assertEqual(c["head"], "باز شدن")
        self.assertEqual(c["hit"]["headword"], "باز شدن")
        self.assertEqual(c["hit"]["note"], "the passive of «باز کردن»")
        self.assertNotIn("باز کردن", json.dumps(c["hit"]["headword"], ensure_ascii=False))

    # A READER WITHOUT THE ANALYZER: units' unsure unit taken where the sentence writes it as the entry does
    def _unsure(self, eid, head, pieces, words, text="prende"):
        fake = [{"span": [pieces[0][0], pieces[-1][1]], "pieces": pieces, "kind": "phrase", "lemma": head,
                 "sure": False, "words": words, "sort": "phrase",
                 "entry": {"dict": "bilingual", "id": eid, "headword": head}}]
        with mock.patch.object(glossunits, "units", lambda *a, **k: copy.deepcopy(fake)), \
                mock.patch.object(lookupunits, "SURFACE", {"it"}):
            return _door("it", text, SOLE)

    def test_without_the_analyzer_a_unit_written_as_its_entry_is_taken(self):
        r = self._unsure(20, "prendere sole", [[4, 10], [11, 15]], ["prende", "sole"])
        c = _row(r, "prende")["compounds"][0]
        self.assertEqual((c["head"], c["hit"]["headword"]), ("prendere sole", "prendere sole"))
        self.assertEqual(lookupunits.COUNTS["surface"], 1)

    def test_without_the_analyzer_the_guards_refuse(self):
        for why, args in (("placeholder", (24, "prendere qualcosa", [[4, 10], [11, 15]], ["prende", "sole"])),
                          ("count", (20, "prendere sole", [[4, 10], [11, 15], [16, 18]], ["prende", "sole", "di"])),
                          ("apart", (20, "prendere sole", [[4, 10], [16, 18]], ["prende", "di"])),
                          ("grammar", (27, "di le", [[16, 18], [19, 21]], ["di", "la"])),
                          ("sense", (26, "prendere sale", [[4, 10], [11, 15]], ["prende", "sole"]))):
            lookupunits.forget()
            text = "di la." if why == "grammar" else "prende"
            today = self._today("it", text, SOLE)
            self.assertEqual(json.dumps(self._unsure(*args, text=text), ensure_ascii=False), today, why)
            self.assertEqual(lookupunits.COUNTS["surface_refused_" + why], 1, why)

    def test_the_surface_match_is_for_the_languages_read(self):
        self.assertEqual(lookupunits.SURFACE, {"fa"})

    def test_without_the_switch_an_unsure_unit_still_adds_nothing(self):
        today = self._today("it", "prende", SOLE)
        with mock.patch.object(glossunits, "units", lambda *a, **k: [{"span": [4, 15], "pieces": [[4, 10], [11, 15]],
                               "kind": "phrase", "lemma": "prendere sole", "sure": False, "words": ["prende", "sole"],
                               "entry": {"dict": "bilingual", "id": 20, "headword": "prendere sole"}}]), \
                mock.patch.object(lookupunits, "SURFACE", set()):
            self.assertEqual(json.dumps(_door("it", "prende", SOLE), ensure_ascii=False), today)

    def _today(self, code, text, sentence=None):
        with mock.patch.object(lookupunits, "ON", False):
            return json.dumps(_door(code, text, sentence or text), ensure_ascii=False)

    def test_the_switch_answers_as_today(self):
        with mock.patch.object(lookupunits, "ON", False):
            r = _door("it", "si drogano", DROGANO)
        self.assertFalse(_row(r, "drogano").get("compounds"))

    def test_where_units_adds_nothing_the_answer_is_byte_equal(self):
        today = self._today("tr", EV)
        self.assertEqual(json.dumps(_door("tr", EV, EV), ensure_ascii=False), today)

    def test_a_chunk_costs_one_reading_of_its_sentence(self):
        calls = []
        real = glossunits.units
        with mock.patch.object(glossunits, "units", lambda *a, **k: calls.append(a[1]) or real(*a, **k)):
            for chunk in ("i ragazzi", "si drogano", "quand’era sera."):
                _door("it", chunk, DROGANO)
        self.assertEqual(calls, [DROGANO])
        self.assertEqual(lookupunits.COUNTS["readings"], 1)

    def test_the_analyzer_is_used_where_the_reader_chose_it(self):
        got = []
        sentinel = object()
        with mock.patch.object(glossunits, "units", lambda code, s, analysis=None, **k: got.append(analysis) or []):
            lookupunits._analysis = lambda code, sentence, variety=None: sentinel      # (setUp restores it)
            _door("it", "si drogano", DROGANO)
        self.assertIs(got[0], sentinel)

    def test_the_analyzer_only_where_chosen_and_installed(self):
        import analysisconfig
        import analyzer
        fn = lookupunits._analysis_for                                               # the unpatched one
        with mock.patch.object(analysisconfig, "choice", lambda what: "off"):
            self.assertIsNone(fn("it", DROGANO))
        with mock.patch.object(analysisconfig, "choice", lambda what: "show"), \
                mock.patch.object(analyzer, "available", lambda code: False):
            self.assertIsNone(fn("it", DROGANO))
        ok = mock.Mock(ok=True)
        with mock.patch.object(analysisconfig, "choice", lambda what: "assist"), \
                mock.patch.object(analyzer, "available", lambda code: True), \
                mock.patch.object(analyzer, "analyze", lambda code, s, syntax=False: ok):
            self.assertIs(fn("it", DROGANO), ok)
            self.assertIsNone(fn("it", DROGANO, variety="egy"))       # never for a variety, as lookupassist


# ---------------------------------------------------------------- the three doors, through a running serve.py

class SpokenReading(unittest.TestCase):
    """A word read as a spoken form (Persian's colloquial readings, lib/spoken.py) on a page that does not say it is
    speech: the panel draws that reading as a small closed row after the entry (tests/fa_colloquial_panel.mjs,
    small-row), so B's lemma reorder never puts it first.  خون از زخم جاری شد: خون is blood, not خواندن."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="lookupunits-spoken-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        lookup._CONNS.__dict__.clear()
        glossunits._READS.clear()
        lookupunits.forget()
        sys.path.insert(0, HERE)
        import fa_colloquial_dict
        fa_colloquial_dict.build(os.path.join(self.tmp, "fa.db"))
        a = mock.patch.object(lookupunits, "_analysis", lambda code, sentence, variety=None: None)
        a.start()
        self.addCleanup(a.stop)

    def order(self, text, word):
        r = lookupunits.once(lookup.look_up("fa", text, whole=lookupunits.WHOLE))
        lookup.in_context("fa", r, text, text)
        before = [h.get("headword") for h in [x for x in r["words"] if x.get("word") == word][0]["hits"]]
        lookupunits.apply("fa", r, text, text)
        after = [h.get("headword") for h in [x for x in r["words"] if x.get("word") == word][0]["hits"]]
        return before, after

    def test_the_written_entry_stays_first(self):
        before, after = self.order("خون از زخم جاری شد", "خون")
        self.assertEqual(before[0], "خون", "look_up's own order: the written entry first")
        self.assertEqual(after, before, "B leaves it: blood, not the units' خواندن")

    def test_a_spoken_reading_stays_first(self):
        before, after = self.order("اون خونه خیلی بزرگه", "خونه")
        self.assertEqual(before[0], "خانه")
        self.assertEqual(after, before, "خونه read as خانه, first")

    def test_the_dictionary_s_own_colloquial_page(self):
        before, after = self.order("اینجوری نمیشه", "اینجوری")
        self.assertEqual(before[0], "این\u200cطور")
        self.assertEqual(after, before, "its formal entry first")


BOOT = """
import os, runpy, sys, tempfile, atexit, shutil
sys.path.insert(0, os.path.join(os.getcwd(), "lib"))
home = tempfile.mkdtemp(prefix="parseh-lookupunits-test-")
atexit.register(shutil.rmtree, home, True)
import synclog, prefs, network, analysisconfig
synclog.HOME = home
prefs.STORE = os.path.join(home, "prefs.json")
network.STORE = os.path.join(home, "network.json")
analysisconfig.STORE = os.path.join(home, "analysis.json")
import lookup
lookup.DICT_DIR = sys.argv[1]
sys.argv = ["serve.py", "--http", "--local", sys.argv[2]]
runpy.run_path("serve.py", run_name="__main__")
"""


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Doors(unittest.TestCase):
    @classmethod
    def _park(cls, src, dst, ignore=None):
        if os.path.exists(dst):
            raise unittest.SkipTest("%s is on the shelf already" % dst)
        shutil.copytree(src, dst, ignore=ignore)
        cls.addClassCleanup(shutil.rmtree, dst, True)

    @classmethod
    def setUpClass(cls):
        tag = "lookupunits%d" % os.getpid()
        import sandbox                  # the shelves where the server looks: the sandbox's under the runner
        cls._park(os.path.join(FIX, "books", "italian", "mini-it"), str(sandbox.place("books") / "italian" / tag),
                  shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
        cls.reader = "/books/italian/%s/reader/" % tag
        cls.vid = tag
        cls._park(os.path.join(FIX, "videos", "italian", "kL9mN1oP3qR"),
                  str(sandbox.place("youtube/videos") / "italian" / tag))
        td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(td.cleanup)
        _dicts(td.name)
        cls.log = tempfile.NamedTemporaryFile("w+", suffix=".log", delete=False)
        cls.addClassCleanup(os.unlink, cls.log.name)
        cls.port = _free_port()
        cls.proc = subprocess.Popen([sys.executable, "-u", "-c", BOOT, td.name, str(cls.port)],
                                    cwd=ROOT, stdout=cls.log, stderr=subprocess.STDOUT)

        def stop():
            cls.proc.terminate()
            try:
                cls.proc.wait(10)
            except subprocess.TimeoutExpired:
                cls.proc.kill()
                cls.proc.wait()
        cls.addClassCleanup(stop)
        deadline = time.time() + 90
        while True:
            if cls.proc.poll() is not None:
                raise RuntimeError("serve.py exited: " + cls._log())
            try:
                c = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=2)
                c.request("GET", "/")
                r = c.getresponse()
                r.read()
                c.close()
                if r.status == 200:
                    break
            except OSError:
                pass
            if time.time() > deadline:
                raise RuntimeError("serve.py did not answer: " + cls._log())
            time.sleep(0.25)

    @classmethod
    def _log(cls):
        cls.log.flush()
        with open(cls.log.name, encoding="utf-8", errors="replace") as f:
            return f.read()

    def post(self, path, body):
        data = json.dumps(body).encode("utf-8")
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        try:
            c.request("POST", path, data, {"Content-Type": "application/json", "Content-Length": str(len(data))})
            r = c.getresponse()
            j = json.loads(r.read().decode("utf-8"))
            self.assertEqual(r.status, 200, j)
            return j
        finally:
            c.close()

    def doors(self, text, sentence):
        return {"book": self.post(self.reader + "__lookup", {"text": text, "sentence": sentence}),
                "video": self.post("/youtube/api/lookup", {"video": self.vid, "text": text, "sentence": sentence}),
                "words": self.post("/words/api/dict", {"code": "it", "gloss": "en", "text": text,
                                                       "sentence": sentence})}

    def test_a_long_sentence_has_its_last_word_at_every_door(self):
        for door, j in self.doors(LONG, LONG).items():
            if door == "words":
                continue        # the Words door sends one word (wordsafter.dictionary: 80 characters), below
            self.assertIn("zucca", [w["word"].rstrip(".") for w in j["words"]], door)
        j = self.post("/words/api/dict", {"code": "it", "gloss": "en", "text": "zucca", "sentence": LONG})
        self.assertEqual([w["word"] for w in j["words"]], ["zucca"])

    def test_the_reflexive_verb_at_every_door(self):
        for door, j in self.doors("drogano", DROGANO).items():
            row = next(w for w in j["words"] if w["word"] == "drogano")
            self.assertEqual([c["head"] for c in row.get("compounds") or []][:1], ["drogarsi"], door)
            self.assertEqual(row["hits"][0]["headword"], "drogare", door)


if __name__ == "__main__":
    unittest.main()
