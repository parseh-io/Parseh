# SPDX-License-Identifier: GPL-3.0-or-later
"""The models' seam of a0.8.7 (docs/glossing.md "The models"): every model optional, each job earned.

    python3 -m unittest discover -s tests -p test_glossmodel.py

Starts no model and fetches nothing: the ONNX file is made up byte by byte, the writing model's record is written into
a temporary folder, and a writing model that is not there is never asked.
"""
import io
import json
import os
import sys
import shutil
import tempfile
import time
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glossmodel           # noqa: E402
import glossmodelearn       # noqa: E402
import glossmodelsent       # noqa: E402
import glossmodelwriteget   # noqa: E402
import glossmodelwrite      # noqa: E402
import installed            # noqa: E402


def _field(n, wire, payload):
    tag = glossmodelsent._varint(n << 3 | wire)
    if wire == 2:
        return tag + glossmodelsent._varint(len(payload)) + payload
    return tag + payload


def _read(buf):
    """[(field, wire, value)] of one protobuf message."""
    f, out = io.BytesIO(buf), []
    while f.tell() < len(buf):
        tag = glossmodelsent._read_varint(f)
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            out.append((field, 0, glossmodelsent._read_varint(f)))
        elif wire == 2:
            n = glossmodelsent._read_varint(f)
            out.append((field, 2, f.read(n)))
        else:
            raise AssertionError("unexpected wire type %d" % wire)
    return out


class OnnxOutput(unittest.TestCase):
    """The one change made to a published model: its link layer named as one more output of its graph."""

    def test_the_layer_becomes_an_output_and_nothing_else_changes(self):
        weights = os.urandom(300)
        node = _field(1, 2, b"x") + _field(2, 2, b"/encoder/layer.3/out")
        graph = _field(1, 2, node) + _field(5, 2, weights) + _field(12, 2, _field(1, 2, b"last_hidden_state"))
        model = _field(1, 0, glossmodelsent._varint(8)) + _field(7, 2, graph) + _field(8, 2, _field(2, 0, b"\x11"))
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "a.onnx"), os.path.join(d, "b.onnx")
            with open(src, "wb") as f:
                f.write(model)
            glossmodelsent.add_output(src, dst, "/encoder/layer.3/out")
            with open(dst, "rb") as f:
                got = _read(f.read())
        self.assertEqual([x[0] for x in got], [1, 7, 8], "the model's fields, in their order")
        g = _read(got[1][2])
        self.assertEqual(g[:3], _read(graph), "the graph's own fields untouched, the weights among them")
        outs = [dict((k, v) for k, _w, v in _read(v)) for k, _w, v in g if k == 12]
        self.assertEqual([o[1] for o in outs], [b"last_hidden_state", b"/encoder/layer.3/out"])
        self.assertEqual(_read(outs[1][2]), [(1, 2, _field(1, 0, b"\x01"))], "typed as a tensor of float")

    def test_a_file_that_is_not_onnx_is_refused_in_words(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "a.onnx")
            with open(src, "wb") as f:
                f.write(_field(1, 0, b"\x08"))
            with self.assertRaises(glossmodelsent.ModelError):
                glossmodelsent.add_output(src, os.path.join(d, "b"), "x")


class Smoothings(unittest.TestCase):
    def test_the_phrase_first_and_no_word_of_meaning_added(self):
        got = glossmodelwrite.smoothings("book read I", "en")
        self.assertEqual(got[0], "book read I")
        self.assertIn("I read book", got, "any order of up to four words")
        small = set(glossmodelwrite.SMALL["en"])
        for g in got:
            self.assertTrue(glossmodel.same_meaning("book read I", g, "en"), g)
            self.assertLessEqual({w.lower() for w in g.split()} - {"book", "read", "i"}, small, g)
        self.assertLessEqual(len(got), glossmodelwrite.MAX_SMOOTHINGS)

    def test_a_longer_phrase_swaps_neighbours_only(self):
        got = glossmodelwrite.smoothings("he went to school with his friend", "en")
        self.assertIn("he went school to with his friend", got)
        self.assertNotIn("friend his with school to went he", got)

    def test_a_pronoun_is_never_added_or_taken_away(self):
        # Italian "la" in "Tom la seguirà" is "her": "Tom seguirà" says something else
        for p in glossmodelwrite.smoothings("Tom la seguirà", "it"):
            self.assertIn("la", p.split(), p)
        self.assertNotIn("Ieri la ero malato", glossmodelwrite.smoothings("Ieri ero malato", "it"))
        for lang, pronouns in (("it", {"la", "lo", "le", "li"}), ("fr", {"le", "la", "les"}), ("es", {"la", "lo", "le"}),
                               ("ca", {"el", "la", "els", "les"})):
            self.assertFalse(pronouns & set(glossmodelwrite.SMALL[lang]), lang)

    def test_the_check_compares_the_words_of_meaning(self):
        self.assertTrue(glossmodel.same_meaning("house of my friend", "the house of my friend", "en"))
        self.assertFalse(glossmodel.same_meaning("house of my friend", "house of my old friend", "en"))
        self.assertFalse(glossmodel.same_meaning("house friend", "house", "en"))


class NothingInstalled(unittest.TestCase):
    """With no model at all every call answers None, and installed() says so, reading two files at most."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = [mock.patch.object(glossmodel, "WRITING", os.path.join(self.d.name, "writing.json")),
                  mock.patch.object(glossmodel, "FOLDER", self.d.name),     # nothing made in the install's own
                  mock.patch.object(glossmodelsent, "FOLDER", os.path.join(self.d.name, "glossmodel")),
                  mock.patch.object(glossmodel, "_sentence_info", lambda code: None)]
        for p in self.p:
            p.start()
        glossmodel._READ.clear()

    def tearDown(self):
        for p in self.p:
            p.stop()
        self.d.cleanup()
        glossmodel._READ.clear()

    def test_none_everywhere(self):
        self.assertEqual(glossmodel.installed("fa"), {"sentence": None, "writing": None})
        self.assertIsNone(glossmodel.sentence("fa"))
        opts = [{"equivalent": "lion"}, {"equivalent": "milk"}]
        self.assertIsNone(glossmodel.pick("fa", "en", "شیر خوردم", [0, 3], opts))
        self.assertIsNone(glossmodel.order("fa", "en", "شیر خوردم", [0, 3], opts))
        self.assertIsNone(glossmodel.smooth("fa", "en", "milk drank I", ["milk"]))

    def test_only_the_jobs_earned_for_the_language(self):
        model = os.path.join(self.d.name, "m.gguf")
        open(model, "wb").close()
        glossmodel.write_record({"name": "M", "size": "small", "path": model,
                                 "earned": {"fa": {"pick": {"ok": True}, "order": {"ok": False}},
                                            "tr": {"pick": {"ok": False}}},
                                 "earned_smooth": {"en": {"ok": True}, "it": {"ok": False}}})
        self.assertEqual(glossmodel.earned_jobs("fa", "en"), ["pick", "smooth"])
        self.assertEqual(glossmodel.earned_jobs("fa", "it"), ["pick"])
        self.assertEqual(glossmodel.earned_jobs("tr", "it"), [])
        self.assertEqual(glossmodel.earned_jobs("ar.egy", "it"), [], "a language with no questions earned nothing")
        self.assertEqual(glossmodel.earned_jobs("ar.egy", "en"), ["smooth"], "smoothing is the learner's language's")
        with mock.patch.object(glossmodelwrite, "runtime_python", return_value=None):
            self.assertIsNone(glossmodel.installed("fa")["writing"], "a model whose program is not here writes nothing")
        with mock.patch.object(glossmodelwrite, "runtime_python", return_value="/x/python"):
            got = glossmodel.installed("fa")["writing"]
        self.assertEqual((got["name"], got["size"], got["jobs"], got["glosses"]), ("M", "small", ["pick", "smooth"], ["en"]))
        # a job not earned never reaches a model: there is none to reach here, and nothing is started
        with mock.patch.object(glossmodelwrite, "Writer", side_effect=AssertionError("a model was started")):
            self.assertIsNone(glossmodel.pick("tr", "en", "x y", [0, 1], [{"equivalent": "a"}, {"equivalent": "b"}]))
            self.assertIsNone(glossmodel.order("fa", "en", "x y", [0, 1], [{"equivalent": "a"}, {"equivalent": "b"}]))
        os.remove(model)
        self.assertIsNone(glossmodel.installed("fa")["writing"], "a model file that went away is not installed")


class ComposedPhrases(unittest.TestCase):
    """a0.8.7, second turn: a phrase composed in the order of the language read is put back in the learner's order."""

    def test_the_words_go_in_the_source_order(self):
        # "He waited for his son with anxiety" against او با اضطراب منتظر پسرش بود: او 0, با 1, اضطراب 2, منتظر 3, پسرش 4
        links = [(0, 0, .9), (3, 1, .8), (4, 4, .7), (1, 5, .6), (2, 6, .8)]
        words = "He waited for his son with anxiety".split()
        got = [words[j] for j in glossmodelearn.compose(len(words), links)]
        # 'for' and 'his' have no link and go with the next linked word (son); 'with' is linked to با (1)
        self.assertEqual(" ".join(got), "He with anxiety waited for his son")
        self.assertLess(got.index("with"), got.index("waited"))
        self.assertLess(got.index("anxiety"), got.index("waited"))
        self.assertEqual(glossmodelearn.compose(3, []), [0, 1, 2])

    def test_a_script_without_spaces_is_cut_by_its_runs(self):
        self.assertEqual(len(glossmodelearn.word_spans("私は日曜日には学校に行かない。")), 8)   # 私 は 日曜日 には 学校 に 行 かない
        self.assertEqual(glossmodelearn.word_spans("Io non capisco"), [[0, 2], [3, 6], [7, 14]])

    def test_every_learners_language_has_its_small_words_or_says_why_not(self):
        import json
        langs = json.load(open(os.path.join(ROOT, "lib", "languages.json")))["_shipped"]
        for code in langs:
            self.assertTrue(code in glossmodelwrite.SMALL or code in glossmodelwrite.NO_SMOOTHING, code)
        for code, why in glossmodelwrite.NO_SMOOTHING.items():
            self.assertNotIn(code, glossmodelwrite.SMALL)
            self.assertTrue(why.strip(), code)
        # a smoothing in a language that writes no spaces would put spaces between its words
        self.assertIn("ja", glossmodelwrite.NO_SMOOTHING)
        self.assertIn("zh", glossmodelwrite.NO_SMOOTHING)

    def test_a_question_in_japanese_finds_its_words(self):
        # pick questions are made from a sentence's words: a language without spaces had none
        words = [w for w, _a, _b in glossmodelearn._words("私は日曜日には学校に行かない。")]
        self.assertEqual(words, ["私", "は", "日曜日", "には", "学校", "に", "行", "かない"])
        self.assertEqual([w for w, _a, _b in glossmodelearn._words("Io non capisco")], ["Io", "non", "capisco"])

    def test_the_search_finds_an_order_two_moves_away(self):
        target = "The chair is made of wood"
        phrase = "The chair of wood made is"
        self.assertNotIn(target, glossmodelwrite.smoothings(phrase, "en"), "the old candidates never reached it")
        w = glossmodelwrite.Writer.__new__(glossmodelwrite.Writer)
        asked = []

        def weigh(prefix, options):     # a stand-in model: the more words in the target's places, the likelier
            asked.extend(options)
            t = target.split()
            return [(float(sum(a == b for a, b in zip(o.rstrip("\u201d").split(), t))), 6) for o in options]
        w.weigh = weigh
        self.assertEqual(w.smooth("fa", "en", phrase), target)
        self.assertLessEqual(len(asked), glossmodelwrite.MAX_SMOOTHINGS)
        for o in asked:
            self.assertTrue(glossmodel.same_meaning(phrase, o.rstrip("\u201d"), "en"), o)

    def test_a_small_word_is_dropped_only_when_it_is_much_likelier(self):
        # a shorter phrase is likelier by its length alone: "He has a great attachment this town" beat the person's
        # "... to this town" (the trial on composed phrases), so a small word changes only past a margin
        target = "He has a great attachment to this town"
        w = glossmodelwrite.Writer.__new__(glossmodelwrite.Writer)

        def weigh_by(gain):
            def weigh(prefix, options):
                out = []
                for o in options:
                    o = o.rstrip("\u201d")
                    # a stand-in model: the more neighbouring pairs of words the target has, the likelier
                    pairs = set(zip(target.split(), target.split()[1:]))
                    s = float(sum(p in pairs for p in zip(o.split(), o.split()[1:])))
                    if o == target.replace(" to ", " "):
                        s = gain
                    out.append((s, 8))
                return out
            return weigh
        w.weigh = weigh_by(len(target.split()) - 1 + glossmodelwrite.SMALL_MARGIN - 0.5)
        self.assertEqual(w.smooth("ja", "en", "He has a this town to great attachment"), target)
        w.weigh = weigh_by(len(target.split()) - 1 + glossmodelwrite.SMALL_MARGIN + 0.5)
        self.assertEqual(w.smooth("ja", "en", "He has a this town to great attachment"), target.replace(" to ", " "))

    def test_the_door_keeps_a_reordering_and_refuses_a_new_word(self):
        with mock.patch.object(glossmodel, "_ask", return_value="The chair is made of wood"):
            self.assertEqual(glossmodel.smooth("fa", "en", "The chair of wood made is"), "The chair is made of wood")
        with mock.patch.object(glossmodel, "_ask", return_value="The old chair is made of wood"):
            self.assertIsNone(glossmodel.smooth("fa", "en", "The chair of wood made is"))


class EarningComposed(unittest.TestCase):
    def test_smoothing_is_earned_on_composed_phrases_judged_by_their_text(self):
        import contextlib
        import glossmodelwriteget
        q = {"job": "smooth", "sentence": "x", "span": None, "damage": "composed",
             "phrase": "The chair of wood made is", "answer_text": "The chair is made of wood"}

        class Writer(object):
            def smooth(self, code, gloss, phrase, meanings=None):
                return "The chair is made of wood" if phrase == q["phrase"] else phrase

            def order(self, *a):
                raise AssertionError("no pick question was planned")
        asked = []

        def composed(code, gloss, n, scorer):
            asked.append((code, gloss, scorer))
            return [dict(q) for _ in range(25)]
        rec = {"earned": {}, "earned_smooth": {}, "seconds": {}}
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[("fa", "en")]), \
                mock.patch.object(glossmodelearn, "items", return_value=[]), \
                mock.patch.object(glossmodelearn, "composed_items", side_effect=composed), \
                mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[]), \
                mock.patch.object(glossmodel, "sentence", return_value=contextlib.nullcontext("scorer")):
            # the wrong-word set is stubbed too: with a corpus installed it would be built from it, with the fake scorer
            glossmodelwriteget.earn("model.gguf", rec, lambda *a, **k: None, writer=Writer())
        self.assertEqual(asked, [("fa", "en", "scorer")])
        self.assertTrue(rec["earned_smooth"]["en"]["ok"], rec["earned_smooth"])
        self.assertEqual(rec["earned_smooth"]["en"]["n"], 25)

    def test_a_phrase_with_a_wrong_word_must_be_left_as_it_is_per_source(self):
        # the review of real glosses: smoothing a Persian phrase that was wrong into another wrong one harms
        import contextlib
        import glossmodelwriteget
        right = {"job": "smooth", "phrase": "The chair of wood made is", "answer_text": "The chair is made of wood"}
        wrong = {"job": "smooth", "phrase": "The seat of wood made is", "keep": True}

        class Writer(object):
            def smooth(self, code, gloss, phrase, meanings=None):
                if phrase == right["phrase"]:
                    return right["answer_text"]
                return "The seat is made of wood" if code == "fa" else phrase
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[("fa", "en"), ("tr", "en")]), \
                mock.patch.object(glossmodelearn, "items", return_value=[]), \
                mock.patch.object(glossmodelearn, "composed_items", return_value=[dict(right) for _ in range(25)]), \
                mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[dict(wrong) for _ in range(25)]), \
                mock.patch.object(glossmodel, "sentence", return_value=contextlib.nullcontext("scorer")):
            rec = {"earned": {}, "earned_smooth": {}, "seconds": {}}
            glossmodelwriteget.earn("model.gguf", rec, lambda *a, **k: None, writer=Writer())
        en = rec["earned_smooth"]["en"]
        self.assertFalse(en["sources"]["fa"]["ok"], en)
        self.assertIn("wrong word", en["sources"]["fa"]["why"])
        self.assertTrue(en["sources"]["tr"]["ok"], en)
        self.assertTrue(en["ok"])
        with tempfile.NamedTemporaryFile(suffix=".gguf") as f:
            rec.update(path=f.name)
            self.assertNotIn("smooth", glossmodel.earned_jobs("fa", "en", record=rec))
            self.assertIn("smooth", glossmodel.earned_jobs("tr", "en", record=rec))


class Questions(unittest.TestCase):
    def test_a_pick_is_asked_only_against_english(self):
        # the dictionaries' meanings are in English: against an Italian translation they would be matched by chance
        with mock.patch.object(glossmodelearn, "_corpus", side_effect=AssertionError("no corpus is read")), \
                mock.patch.object(glossmodelearn, "_dictionary", side_effect=AssertionError("no dictionary is read")):
            self.assertEqual(glossmodelearn.pick_items("en", "it", 10), [])
            self.assertEqual(glossmodelearn.pick_items("fa", "it", 10), [])
            self.assertEqual(glossmodelearn.pick_items("en", "en", 10), [])


class Rules(unittest.TestCase):
    def rows(self, right, n, firsts):
        return [{"answer": 0 if i < firsts else 1, "got": (0 if i < firsts else 1) if i < right else 2,
                 "ranks": [0, 1, 2] if i < firsts else [1, 0, 2]} for i in range(n)]

    def test_a_pick_must_beat_the_first_sense(self):
        self.assertFalse(glossmodelearn.passed("pick", self.rows(20, 40, 20))[0], "50 % when the first sense gives 50 %")
        self.assertTrue(glossmodelearn.passed("pick", self.rows(30, 40, 20))[0])
        self.assertFalse(glossmodelearn.passed("pick", self.rows(10, 10, 5))[0], "too few questions to tell")

    def test_a_smoothing_must_almost_never_be_wrong(self):
        rows = [{"answer": 0, "got": 0 if i < 25 else 1} for i in range(30)]
        self.assertFalse(glossmodelearn.passed("smooth", rows)[0])
        rows = [{"answer": 0, "got": 0 if i < 28 else 1} for i in range(30)]
        self.assertTrue(glossmodelearn.passed("smooth", rows)[0])


class Words(unittest.TestCase):
    """The earning's own cut of a sentence into words (glossmodelearn.word_spans)."""

    def test_a_word_goes_on_through_its_combining_marks(self):
        # Hindi's vowel signs are combining marks: "\u0915\u093e\u0932\u093e" was cut into "\u0915", "\u0932", and no word had a
        # meaning, so the Hindi earning found 15 questions in 4000 sentences
        t = "\u0915\u093e\u0932\u093e \u0935\u093e\u0932\u093e \u092e\u0947\u0930\u093e \u0939\u0948\u0964"
        self.assertEqual([t[a:b] for a, b in glossmodelearn.word_spans(t)],
                         ["\u0915\u093e\u0932\u093e", "\u0935\u093e\u0932\u093e", "\u092e\u0947\u0930\u093e", "\u0939\u0948"])
        a = "\u0643\u064e\u062a\u064e\u0628\u064e \u0627\u0644\u0648\u064e\u0644\u064e\u062f\u064f"     # Arabic with its short vowels
        self.assertEqual(len(glossmodelearn.word_spans(a)), 2)
        self.assertEqual([x[1] - x[0] for x in glossmodelearn.word_spans(a)], [6, 8])

    def test_an_unspaced_sentence_is_cut_by_the_dictionary_where_the_scripts_do_not_cut_it(self):
        # a Chinese sentence is one run of one script: it never had the four words a question needs (zh-en: 1 question)
        import lookup
        t = "\u6211\u4e0d\u77e5\u9053\u4ed6\u662f\u8c01\u3002"
        with mock.patch.object(lookup, "available", return_value=True), \
                mock.patch.object(lookup, "_conn", return_value=object()), \
                mock.patch.object(lookup, "_segment", return_value=["\u6211", "\u4e0d", "\u77e5\u9053", "\u4ed6", "\u662f", "\u8c01"]):
            got = glossmodelearn.word_spans(t, "zh")
        self.assertEqual([t[a:b] for a, b in got], ["\u6211", "\u4e0d", "\u77e5\u9053", "\u4ed6", "\u662f", "\u8c01"])
        self.assertEqual(len(glossmodelearn.word_spans(t)), 1, "with no language named, the cut by scripts as before")
        j = "\u79c1\u306f\u732b\u304c\u597d\u304d\u3067\u3059"
        self.assertEqual(len(glossmodelearn.word_spans(j, "ja")), 6, "Japanese cut by its scripts, as measured")


class Door(unittest.TestCase):
    def test_a_model_of_ones_own_is_named_from_the_computer_only(self):
        import network
        import sentmodelpage
        code, got = sentmodelpage.api("get", {"model": "writing", "path": "/etc/passwd"}, network.LAN)
        self.assertEqual(code, 403, got)
        self.assertIn("changed on the computer", got["error"])

    def test_the_state_says_all_three(self):
        import sentmodelpage
        code, v = sentmodelpage.api("state", {})
        self.assertEqual(code, 200)
        self.assertIn("light", v)
        self.assertIn("writing", v)
        self.assertIn("model", v)

    def test_a_stopped_install_says_what_arrived(self):
        import download
        import glossmodelwriteget
        with tempfile.TemporaryDirectory() as d, mock.patch.object(glossmodelwriteget, "FOLDER", d):
            dest = glossmodelwriteget._path_of("medium")
            with open(download.part_of(dest), "wb") as f:
                f.write(b"x" * 1000)
            open(download.sidecar_of(dest), "w").write("{}")
            st = glossmodelwriteget.status()
            self.assertEqual(st["part"], {"medium": 1000})
            self.assertFalse(st["have"]["medium"])
        page = open(os.path.join(ROOT, "lib", "sentmodelpage.py"), encoding="utf-8").read()
        self.assertIn("'Go on: '", page)

    def test_the_small_size_is_recommended_and_the_others_say_they_were_not_better(self):
        S = glossmodelwrite.SIZES
        self.assertEqual([k for k, v in S.items() if v.get("recommended")], ["small"])
        self.assertIn("as good as medium and large", S["small"]["note"])
        for k in ("medium", "large"):
            self.assertIn("not better", S[k]["note"])
            self.assertIn("slower", S[k]["note"])
        # one sentence each on writing a part of a sentence's gloss (6.L), as the review found it; no score
        self.assertIn("worse than the gloss Parseh makes word by word", S["small"]["note"])
        self.assertNotIn("not asked to", S["small"]["note"], "where it earned writing here it IS asked: say so")
        self.assertIn("only where it earned that on this computer", S["small"]["note"])
        self.assertIn("better than the word-by-word gloss in some languages only", S["medium"]["note"])
        self.assertIn("better than the word-by-word gloss in every language reviewed", S["large"]["note"])
        for k in S:
            self.assertNotRegex(S[k]["note"], r"\d+ ?%", "no score on a page")
        page = open(os.path.join(ROOT, "lib", "sentmodelpage.py"), encoding="utf-8").read()
        self.assertIn("data-wm-recommended", page)
        self.assertIn("data-wm-measured", page)

    def test_each_size_keeps_what_it_took_on_this_computer(self):
        import glossmodelwriteget
        with tempfile.TemporaryDirectory() as d, mock.patch.object(glossmodelwriteget, "FOLDER", d):
            glossmodelwriteget._keep_measured("medium", {"pick": 0.5, "smooth": 4.0})
            glossmodelwriteget._keep_measured("own", {"pick": 0.1})
            st = glossmodelwriteget.status()
        self.assertEqual(set(st["measured"]), {"medium"})
        m = st["measured"]["medium"]
        self.assertEqual(m["sentence"], round(0.5 * glossmodelwriteget.ASKED_PER_SENTENCE, 1))
        self.assertEqual(m["phrase"], 4.0)

    def test_the_page_says_smoothing_per_source(self):
        import glossmodelwriteget
        import sentmodelpage
        rec = {"earned_smooth": {"en": {"ok": True, "sources": {"fa": {"ok": False, "why": "x"},
                                                                 "tr": {"ok": True, "why": "y"}}}}}
        with mock.patch.object(glossmodelwriteget, "status", return_value={"record": rec}):
            got = sentmodelpage._writing()["smooth_list"]
        self.assertEqual([(x["code"], x["source"], x["from"], x["ok"]) for x in got],
                         [("en", "fa", "Persian", False), ("en", "tr", "Turkish", True)])
        self.assertNotIn("why", json.dumps(got), "no reason (no score) goes to the page")


class Writing(unittest.TestCase):
    """L5: the writing model WRITES the gloss of a chunk the translation did not answer, and what it writes is kept
    only where every word of meaning in it is one the sources give."""

    UNITS = [{"text": "با", "lemma": "با", "meanings": ["with"]},
             {"text": "خودم", "lemma": "خود", "meanings": ["self", "myself"], "form": "my"},
             {"text": "حرف می‌زدم", "lemma": "حرف زدن", "meanings": ["to talk", "to speak"], "form": "I, past"}]

    def setUp(self):
        # never the install's writing record nor its kept writings (a checkout with glossmodel/writing.json served
        # one test's kept answer to the next, and wrote lexicon/fa-en.write.db): a record and a lexicon of the test's
        import glosslexicon
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for target, name, value in ((glossmodel, "WRITING", os.path.join(d, "writing.json")),
                                    (glosslexicon, "LEXICON_DIR", d)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def check(self, text, translation=None, units=None, senses=()):
        import glosslexicon
        with mock.patch.object(glosslexicon, "senses", return_value=[{"equivalents": [{"text": t}]} for t in senses]):
            return glossmodel.write_check("fa", "en", text, translation, units or self.UNITS)

    def test_a_written_gloss_is_kept_only_with_words_the_sources_give(self):
        self.assertTrue(self.check("I was talking to myself")[0], "every word of meaning is a unit's meaning")
        self.assertTrue(self.check("I was speaking with myself")[0])
        ok, why = self.check("I was chatting with my friend")
        self.assertFalse(ok)
        self.assertIn("chatting", why)
        self.assertIn("friend", why)
        # a word of the translation is a source too, and so is the lexicon's every sense of a unit
        self.assertTrue(self.check("I was chatting to myself", "I was chatting to myself all night.")[0])
        self.assertTrue(self.check("I was discussing with myself", senses=["to discuss"])[0])
        self.assertFalse(self.check("")[0])

    def test_a_written_gloss_says_no_more_than_its_chunk(self):
        # the rest of the translation is no licence to gloss the rest of the sentence (the small model's "and he
        # proudly opened" on a chunk of three words)
        tr = "I was talking to myself and laughing loudly at the old jokes."
        ok, why = self.check("talking to myself and laughing loudly at the old jokes", tr)
        self.assertFalse(ok)
        self.assertIn("more words", why)

    def test_the_door_answers_only_where_writing_was_earned_and_the_check_holds(self):
        asked = []

        class W(object):
            def write(self, *a):
                asked.append(a)
                return {"I was talking to myself": "I was talking to myself"}.get(a[2], "I was chatting with Tom")
        args = ("fa", "en", "با خودم حرف می‌زدم.", None, "با خودم حرف می‌زدم.", self.UNITS)
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["pick"]):
            self.assertIsNone(glossmodel.write(*args), "not earned: not asked")
        self.assertEqual(asked, [])
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write"]):
            self.assertIsNone(glossmodel.write(*args), "earned with a translation only: none here")
            self.assertIsNone(glossmodel.write("fa", "en", "دیشب حرف زدم", "I talked.", "x", self.UNITS),
                              "a word of meaning the sources do not give: thrown away")
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write_alone"]):
            got = glossmodel.write("fa", "en", "I was talking to myself", None, "x", self.UNITS)
        self.assertEqual(got, "I was talking to myself")
        self.assertEqual(glossmodel.WRITE_TALLY["kept"] >= 1 and glossmodel.WRITE_TALLY["thrown"] >= 1, True)

    def test_a_write_the_model_did_not_answer_says_why(self):
        # de-en 69.0 and 83.0 (core, 2026-12-24): written at 58eb337a, None at 21a766a2 before any check, at a load of
        # 50; a question past its deadline raises in the writer and _ask returned None saying nothing
        class Late(object):
            def write(self, *a):
                raise RuntimeError("the writing model took longer than 120 s")
        args = ("fa", "en", "I was talking to myself", None, "x", self.UNITS)
        glossmodel.WRITE_TALLY.setdefault("why_none", {}).clear()
        with mock.patch.object(glossmodel, "_writer", return_value=Late()), \
                mock.patch.object(glossmodel, "close_writer"), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write_alone"]):
            self.assertIsNone(glossmodel.write(*args))
        with mock.patch.object(glossmodel, "_writer", return_value=None), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write_alone"]):
            self.assertIsNone(glossmodel.write(*args))
        self.assertEqual(glossmodel.WRITE_TALLY["why_none"],
                         {"failed: the writing model took longer than 120 s": 1, "no writing model": 1})

    def test_a_measuring_run_lengthens_the_write_deadline_and_the_product_keeps_its_own(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PARSEH_WRITE_SECONDS", None)
            self.assertEqual(glossmodelwrite.write_seconds(), glossmodelwrite.CALL_SECONDS)
        with mock.patch.dict(os.environ, {"PARSEH_WRITE_SECONDS": "900"}):
            self.assertEqual(glossmodelwrite.write_seconds(), 900.0)
        for bad in ("", "x", "-5", "0"):
            with mock.patch.dict(os.environ, {"PARSEH_WRITE_SECONDS": bad}):
                self.assertEqual(glossmodelwrite.write_seconds(), glossmodelwrite.CALL_SECONDS)
        seen = []
        w = glossmodelwrite.Writer.__new__(glossmodelwrite.Writer)
        w.chat, w.meanings = None, None
        w._ask = lambda body, seconds: seen.append(seconds) or {"text": "x"}
        with mock.patch.dict(os.environ, {"PARSEH_WRITE_SECONDS": "900"}):
            w.write("fa", "en", "a b", None, "a b", self.UNITS)
        self.assertEqual(seen, [900.0])

    def test_a_write_question_lost_to_time_or_a_stopped_worker_is_asked_once_more(self):
        answers = []

        class Flaky(object):
            def __init__(self, fails):
                self.fails = fails

            def write(self, *a):
                if self.fails:
                    self.fails -= 1
                    raise glossmodelwrite.Unavailable("The writing model gave no answer in 120 seconds.")
                answers.append(a)
                return "I was talking to myself"
        args = ("fa", "en", "I was talking to myself", None, "x", self.UNITS)
        glossmodel.WRITE_TALLY["why_none"] = {}
        glossmodel.WRITE_TALLY["retried"] = 0
        once = Flaky(1)
        with mock.patch.object(glossmodel, "_writer", return_value=once), \
                mock.patch.object(glossmodel, "close_writer"), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write_alone"]):
            self.assertEqual(glossmodel.write(*args), "I was talking to myself")
        self.assertEqual(glossmodel.WRITE_TALLY["retried"], 1)
        self.assertEqual(glossmodel.WRITE_TALLY["why_none"], {})
        twice = Flaky(2)
        with mock.patch.object(glossmodel, "_writer", return_value=twice), \
                mock.patch.object(glossmodel, "close_writer"), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write_alone"]):
            self.assertIsNone(glossmodel.write(*args))
        self.assertEqual(glossmodel.WRITE_TALLY["retried"], 2)
        self.assertEqual(glossmodel.WRITE_TALLY["why_none"],
                         {"failed: The writing model gave no answer in 120 seconds.": 1})

    def test_one_line_says_what_the_writing_did_in_a_run(self):
        glossmodel.write_tally_reset()
        class W(object):
            def write(self, *a):
                return {"x": "I was talking to myself"}.get(a[4], "I was chatting with Tom")
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write_alone"]):
            glossmodel.write("fa", "en", "I was talking to myself", None, "x", self.UNITS)
            glossmodel.write("fa", "en", "I was talking to myself", None, "y", self.UNITS)
        t = glossmodel.write_tally()
        self.assertEqual((t["asked"], t["kept"], t["thrown"]), (2, 1, 1))
        self.assertEqual(sum(t["why_thrown"].values()), 1)
        with mock.patch.object(glossmodel, "earned_jobs", return_value=["pick"]):
            glossmodel.write("fa", "en", "I was talking to myself", None, "x", self.UNITS)
        self.assertEqual(glossmodel.write_tally()["why_none"], {"not earned for the pair": 1})
        line = glossmodel.write_report()
        self.assertTrue(line.startswith("WRITE asked 2, kept 1, thrown 1"), line)
        self.assertIn("thrown by the check:", line)

    def test_the_grammar_keeps_the_answer_one_short_line(self):
        g = glossmodelwrite.write_grammar("en", 4)
        self.assertIn("root ::=", g)
        self.assertIn("{0,3}", g)
        self.assertTrue(g.split("\n")[0].rstrip().endswith('"\u201d"'), g)
        import re
        classes = re.findall(r"\[[^\]]*\]", g.split("word ::=")[1])
        self.assertEqual(len(classes), 2)
        self.assertFalse([c for c in classes if " " in c], "no space inside a word")
        self.assertIn("\u00e8", glossmodelwrite.write_grammar("it", 4), "Italian's own letters")
        # every learner's language has its letters now (eval-c): a language with no row keeps the open grammar
        self.assertIn("x0A", glossmodelwrite.write_grammar("xx", 4), "another language: anything but a line's end")
        self.assertEqual(glossmodelwrite.write_words(self.UNITS), 10 if 3 * 3 + 2 > 10 else 11)
        self.assertEqual(glossmodelwrite.write_words(self.UNITS[:1]), 5)

    def test_the_question_gives_the_sentence_its_translation_the_chunk_and_each_unit_s_form(self):
        q = glossmodelwrite.write_question("fa", "en", "دیشب با خودم حرف می‌زدم.", "Last night I talked to myself.",
                                           "با خودم حرف می‌زدم.", self.UNITS, "chatml-think")
        self.assertTrue(q.endswith("<think>\n\n</think>\n\n\u201c"), q[-60:])
        for want in ("Persian sentence: دیشب", "English translation: Last night", "The part: با خودم",
                     "\u201cحرف می‌زدم\u201d: one of: to talk / to speak \u2014 form: I, past", "use its words"):
            self.assertIn(want, q)
        alone = glossmodelwrite.write_question("fa", "en", "دیشب با خودم حرف می‌زدم.", None, "با خودم", self.UNITS,
                                               "phi")
        self.assertNotIn("translation", alone.split("<|user|>")[-1])
        self.assertNotIn("use its words", alone)
        self.assertTrue(alone.endswith("<|assistant|>\u201c"))
        self.assertTrue(glossmodelwrite.write_question("fa", "en", "x", None, "x", self.UNITS).endswith("Answer: \u201c"))

    def test_the_chat_format_is_the_file_s_own(self):
        self.assertEqual(glossmodelwrite.chat_format("{%- if x %}<|im_start|>{{ '<think>' }}"), "chatml-think")
        self.assertEqual(glossmodelwrite.chat_format("<|im_start|>user"), "chatml")
        self.assertEqual(glossmodelwrite.chat_format("<|user|>{{m}}<|end|><|assistant|>"), "phi")
        self.assertIsNone(glossmodelwrite.chat_format(None))

    def test_the_units_are_the_choosers_words(self):
        sentence = "با خودم حرف می‌زدم."
        words = [{"span": [0, 2], "lemma": "با", "equivalent": "with", "alts": [], "endings": [],
                  "unit": {"kind": "word"}},
                 {"span": [3, 7], "lemma": "خود", "equivalent": "self (oneself)", "alts": [{"equivalent": "myself"}],
                  "endings": [{"key": "my", "name": "my"}], "unit": {"kind": "word"}},
                 {"span": [8, 18], "lemma": "حرف زدن", "equivalent": "to talk", "alts": [{"equivalent": "to speak"}],
                  "endings": [{"key": "I", "name": "I"}, {"key": "past", "name": "past"}],
                  "unit": {"kind": "compound-verb"}}]
        got = glossmodel.write_units(sentence, words, [0, 1, 2])
        self.assertEqual([u["text"] for u in got], ["با", "خودم", "حرف می‌زدم"])
        self.assertEqual(got[1]["meanings"], ["self", "myself"])
        self.assertEqual(got[2]["form"], "I, past")
        self.assertEqual(got[2]["kind"], "compound-verb")
        # a grammar word or a name with no meaning of its own: what the composed gloss says for it
        import glossing
        words.append({"span": [0, 2], "lemma": "همان", "equivalent": "", "alts": [], "endings": [],
                      "unit": {"kind": "grammar"}})
        with mock.patch.object(glossing, "_phrase", return_value="that same") as said:
            got = glossmodel.write_units(sentence, words, [3], "en")
        self.assertEqual(got[0]["meanings"], ["that same"])
        said.assert_called_once_with("en", words[3])
        self.assertEqual(glossmodel.write_units(sentence, words, [3])[0]["meanings"], [])

    def test_writing_is_earned_per_source_where_it_comes_nearer_the_people_s_translation(self):
        import contextlib
        import glossmodelwriteget
        import glosstranslate
        item = {"job": "write", "sentence": "s", "chunk": "c", "units": self.UNITS, "reference": "talking to myself",
                "composed": "with myself was talking", "translation": None}

        class Writer(object):
            def write(self, code, gloss, sentence, translation, chunk, units):
                return "talking to myself" if code == "fa" else "with my friend"

        class Scorer(object):
            def near(self, text, others):
                return [1.0 if o == text else 0.5 for o in others]

        def items(code, gloss, n, scorer, translator=None):
            return [dict(item) for _ in range(25)]
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[("fa", "en"), ("tr", "en")]), \
                mock.patch.object(glossmodelearn, "items", return_value=[]), \
                mock.patch.object(glossmodelearn, "composed_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "write_items", side_effect=items), \
                mock.patch.object(glossmodelearn, "divide_items", return_value=[]), \
                mock.patch.object(glosstranslate, "translator", return_value=None), \
                mock.patch.object(glossmodel, "sentence", return_value=contextlib.nullcontext(Scorer())):
            rec = {"earned": {}, "earned_smooth": {}, "seconds": {}}
            glossmodelwriteget.earn("model.gguf", rec, lambda *a, **k: None, writer=Writer())
        en = rec["earned_write"]["en"]["sources"]
        self.assertTrue(en["fa"]["write_alone"]["ok"], en)
        self.assertFalse(en["tr"]["write_alone"]["ok"], en)
        self.assertIn("kept by the check", en["tr"]["write_alone"]["why"])
        self.assertIn("write", rec["seconds"])
        with tempfile.NamedTemporaryFile(suffix=".gguf") as f:
            rec.update(path=f.name)
            self.assertIn("write_alone", glossmodel.earned_jobs("fa", "en", record=rec))
            self.assertNotIn("write_alone", glossmodel.earned_jobs("tr", "en", record=rec))
            self.assertNotIn("write", glossmodel.earned_jobs("fa", "en", record=rec), "asked without a translation")

    def test_the_seconds_a_chunk_are_kept_per_size_and_told_to_the_estimate(self):
        import glossmodelwriteget
        with tempfile.TemporaryDirectory() as d, mock.patch.object(glossmodelwriteget, "FOLDER", d):
            glossmodelwriteget._keep_measured("small", {"pick": 0.25, "write": 1.6})
            m = glossmodelwriteget.status()["measured"]["small"]
        self.assertEqual(m["chunk"], 1.6)
        rec = {"name": "Qwen3 0.6B", "size": "small", "seconds": {"write": 1.6},
               "earned_write": {"en": {"sources": {"fa": {"write": {"ok": True}}}}}}
        with tempfile.NamedTemporaryFile(suffix=".gguf") as f, mock.patch.object(glossmodel, "writing_record",
                                                                                   return_value=dict(rec, path=f.name)), \
                mock.patch.object(glossmodelwrite, "runtime_python", return_value="/x/python"):
            got = glossmodel.installed("fa")["writing"]
            self.assertEqual(glossmodel.write_cost("fa", "en"), 1.6)
            self.assertIsNone(glossmodel.write_cost("tr", "en"), "not earned for Turkish: it adds nothing")
        self.assertIn("write", got["jobs"])
        self.assertEqual(got["seconds_a_chunk"], 1.6)
        self.assertIn("seconds_load", got, "the load the seconds were measured at, for the estimate to weigh")

    def test_the_page_says_writing_per_source(self):
        import glossmodelwriteget
        import sentmodelpage
        rec = {"earned_write": {"en": {"sources": {"fa": {"write": {"ok": True, "why": "x"},
                                                          "write_alone": {"ok": False, "why": "y"}}}}}}
        with mock.patch.object(glossmodelwriteget, "status", return_value={"record": rec}):
            got = sentmodelpage._writing()["write_list"]
        self.assertEqual([(x["code"], x["source"], x["from"], x["with"], x["alone"]) for x in got],
                         [("en", "fa", "Persian", True, False)])
        self.assertNotIn("why", json.dumps(got), "no reason (no score) goes to the page")

    def test_a_gloss_in_english_is_asked_faithfully_and_its_meanings_as_equals(self):
        # measured 2026-12-23 (large, with the translation, two readers on the changed glosses): fa-en right 8 -> 15.5
        # of 36, it-en 4 -> 10 of 17, tr-en level; the check kept as many
        import glossmodelwrite
        u = [{"text": "\u062f\u06cc\u06af\u0631", "meanings": ["other", "any more", "else"]},
             {"text": "\u0631\u0641\u062a", "meanings": ["to go"], "form": "he, past perfect"}]
        q = glossmodelwrite.write_question("fa", "en", "S.", "T.", "x", u, chat="phi")
        self.assertIn("one of: other / any more / else", q, "no meaning put first")
        self.assertIn("need not be the first listed", q)
        self.assertIn("Say every word of the part", q)
        self.assertIn("\u201chad washed his face\u201d", q, "the worked example: not the first meaning, the tense kept")
        self.assertIn("hundred / face / to swim", q)
        self.assertNotIn("The part before it", q, "the neighbours named made the model take their words: dropped")
        it = glossmodelwrite.write_question("fa", "it", "S.", "T.", "x", u, chat="phi")
        self.assertIn("other; any more; else", it, "a gloss in Italian keeps the prompt it was measured with")
        self.assertNotIn("Say every word of the part", it)

    def test_a_pair_with_no_sentences_here_says_it_was_not_tested_and_where_to_fetch_them(self):
        # the earning asks its questions from the pair's translated sentences: a language with a dictionary and no
        # sentences for the pair was asked nothing, and the row must say why the model does nothing there
        import tempfile
        import corpus
        import glossmodelwriteget
        import lookup
        import sentmodelpage
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "dict")); os.makedirs(os.path.join(d, "corpus"))
        for c in ("fa", "fr", "en"):
            open(os.path.join(d, "dict", "%s.db" % c), "w").close()
        open(os.path.join(d, "corpus", "fa-en.db"), "w").close()
        rec = {"path": "x.gguf", "earned_write": {"en": {"sources": {"fa": {"write": {"ok": True, "why": "x"},
                                                                          "write_alone": {"ok": False, "why": "y"}}}}}}
        with mock.patch.object(glossmodelwriteget, "status", return_value={"record": rec}), \
                mock.patch.object(lookup, "DICT_DIR", os.path.join(d, "dict")), \
                mock.patch.object(corpus, "CORPUS_DIR", os.path.join(d, "corpus")):
            got = sentmodelpage._writing()["write_list"]
        rows = {(x["code"], x["source"]): x for x in got}
        self.assertTrue(rows[("en", "fr")]["untested"], "French has a dictionary and no sentences for the pair")
        self.assertFalse(rows[("en", "fa")].get("untested"))
        self.assertNotIn(("en", "en"), rows)
        page = open(os.path.join(ROOT, "lib", "sentmodelpage.py"), encoding="utf-8").read()
        self.assertIn("not tested: no sentences people translated are here for this pair", page)
        # the way to the door where they are fetched, landing on the pair's own row (dict's anchor): Settings ->
        # Reading help on a computer, its twin /m/settings/reading/ in the app's own mode (d10f5cce)
        self.assertIn("""<a href="' + (document.documentElement.getAttribute('data-app') ? '/m/settings/reading/' : """
                      """'/settings/reading-help/') + '#sentences-' + esc(x.source) + '-' + esc(x.code) + '">""", page,
                      "the way to the door where they are fetched, landing on the pair's own row, in either mode")

    def test_a_pair_that_writes_without_the_translation_says_so(self):
        import glossmodelwriteget
        import sentmodelpage
        one = {"write": {"ok": True, "kept": 13}, "write_alone": {"ok": True, "kept": 27}}
        rec = {"path": __file__, "earned_write": {"en": {"sources": {"de": one}}}}
        with mock.patch.object(glossmodelwriteget, "status", return_value={"record": rec}):
            got = {(x["code"], x["source"]): x for x in sentmodelpage._writing()["write_list"]}
        self.assertTrue(got[("en", "de")]["instead"])
        page = open(os.path.join(ROOT, "lib", "sentmodelpage.py"), encoding="utf-8").read()
        self.assertIn("glosses written without the translation, even where one is there: so it kept more", page)

    def test_the_page_says_per_pair_what_it_writes_and_where_it_divides_in_one_row(self):
        import glossmodelwriteget
        import sentmodelpage
        rec = {"earned_write": {"en": {"sources": {"fa": {"write": {"ok": True, "why": "x"},
                                                          "write_alone": {"ok": False, "why": "y"}}}}},
               "earned_divide": {"en": {"sources": {"fa": {"ok": False, "why": "x"}, "it": {"ok": True, "why": "y"}}}}}
        with mock.patch.object(glossmodelwriteget, "status", return_value={"record": rec}):
            got = sentmodelpage._writing()
        self.assertNotIn("divide_list", got, "no second row per pair")
        self.assertEqual([(x["code"], x["source"], x["from"], x["with"], x["alone"], x["divide"]) for x in got["write_list"]],
                         [("en", "fa", "Persian", True, False, False), ("en", "it", "Italian", False, False, True)])
        self.assertNotIn("why", json.dumps(got["write_list"]), "no reason (no score) goes to the page")
        page = open(os.path.join(ROOT, "lib", "sentmodelpage.py"), encoding="utf-8").read()
        self.assertNotIn("Translations into", page)
        self.assertIn("the translation shared out among the parts", page)
        self.assertIn("nothing: made word by word", page, "where it does none of it, the row says so once")

    def test_a_question_of_writing_has_a_reference_worth_judging_by(self):
        import sqlite3
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE pair (id INTEGER PRIMARY KEY, src TEXT, dst TEXT)")
        c.execute("INSERT INTO pair VALUES (1, 'aa bb cc dd', 'the AA likes BB a lot')")

        class Scorer(object):
            def __init__(self, links):
                self.ln = links

            def links(self, items):
                return [self.ln for _ in items]
        eqs = {"aa": ["what?", "which"], "bb": ["question (n.)"], "cc": ["x"], "dd": ["y"]}
        with mock.patch.object(glossmodelearn, "_corpus", return_value=(c, ("src", "dst"))), \
                mock.patch.object(glossmodelearn, "_equivalents", side_effect=lambda code, g, w, cache: eqs[w]), \
                mock.patch.object(glossmodelearn, "WRITE_SPAN", (2, 2)), \
                mock.patch("random.Random.randint", side_effect=lambda a, b: a):
            one = glossmodelearn.write_items("fa", "en", 1, Scorer([(0, 1, 0.9)]), limit_rows=1)
            two = glossmodelearn.write_items("fa", "en", 1, Scorer([(0, 1, 0.9), (1, 3, 0.8)]), limit_rows=1)
        self.assertEqual(one, [], "a reference of one word judges nothing")
        self.assertEqual(len(two), 1)
        self.assertEqual(two[0]["reference"], "AA BB")
        self.assertEqual(two[0]["units"][0]["meanings"], ["what", "which"], "a meaning as a gloss writes it")
        self.assertEqual(two[0]["composed"], "what question")

    def test_a_written_gloss_must_come_nearer_than_the_composed_one_often_enough(self):
        def rows(win, lose, same, thrown):
            return ([{"kept": True, "win": 1}] * win + [{"kept": True, "win": -1}] * lose +
                    [{"kept": True, "win": 0}] * same + [{"kept": False, "win": 0}] * thrown)
        self.assertTrue(glossmodelearn.passed("write", rows(12, 3, 5, 5))[0])
        self.assertFalse(glossmodelearn.passed("write", rows(8, 6, 6, 5))[0], "nearer hardly more often than further")
        self.assertFalse(glossmodelearn.passed("write", rows(4, 0, 2, 19))[0], "the check threw most away")
        self.assertFalse(glossmodelearn.passed("write", rows(5, 1, 1, 0))[0], "too few to tell")


class Dividing(unittest.TestCase):
    """L5's first form (6.M.2): the writing model as a COPIER that divides the sentence's translation among the
    chunks, under a grammar that allows nothing but the translation's own words."""

    SENT = "دیشب با خودم حرف می‌زدم و می‌خندیدم."
    TR = "Last night I was talking to myself and laughing."
    CHUNKS = ["دیشب", "با خودم حرف می‌زدم", "و می‌خندیدم."]

    def test_the_grammar_allows_only_the_translation_s_words_one_line_a_chunk(self):
        g = glossmodelwrite.divide_grammar(self.TR, 3)
        self.assertIn('root ::= "1:" line "\\n" "2:" line "\\n" "3:" line "\\n"', g)
        for w in ("Last", "night", "talking", "myself", "laughing"):
            self.assertIn('"%s"' % w, g)
        self.assertNotIn('"."', g, "punctuation is no word")
        self.assertIn("{0,9}", g, "a line has at most the translation's words")
        q = glossmodelwrite.divide_grammar('He said "no" then', 1)
        self.assertIn('"no"', q, "a quote around a word is no part of it")
        self.assertNotIn('"\\"', q)

    def test_a_line_may_be_held_to_one_run_of_the_translation(self):
        g = glossmodelwrite.divide_grammar("the cat sat", 2, contiguous=True)
        self.assertIn('line ::= "" | " " r0 | " " r1 | " " r2', g)
        self.assertIn('r0 ::= "the" (" " "cat" (" " "sat")?)?', g)
        self.assertIn('r2 ::= "sat"', g)
        self.assertNotIn("word ::=", g)

    def test_the_question_numbers_the_chunks(self):
        q = glossmodelwrite.divide_question("fa", "en", self.SENT, self.TR, self.CHUNKS, chat="chatml-think")
        for want in ("Persian sentence: " + self.SENT, "English translation: " + self.TR, "1. دیشب",
                     "2. با خودم حرف می‌زدم", "3. و می‌خندیدم."):
            self.assertIn(want, q)
        self.assertTrue(q.endswith("</think>\n\n"), q[-40:])
        it = glossmodelwrite.divide_question("fa", "it", self.SENT, "Ieri sera parlavo da solo.", self.CHUNKS,
                                             language="learner")
        self.assertIn("Frase", it, "the question in the learner's language where asked so")
        m = glossmodelwrite.divide_question("fa", "en", self.SENT, self.TR, self.CHUNKS,
                                            meanings=[["last night"], ["with", "self", "to talk"], ["and", "to laugh"]])
        self.assertIn("to talk", m)

    def test_the_answer_is_read_back_to_the_translation_s_words(self):
        spans = glossmodelwrite.translation_words(self.TR)
        self.assertEqual(len(spans), 9)
        got = glossmodelwrite.read_division(self.TR, 3, "1: Last night\n2: I was talking to myself\n3: and laughing\n")
        self.assertEqual(got["pieces"], [[0, 1], [2, 3, 4, 5, 6], [7, 8]])
        self.assertEqual(got["left"], [])
        # a word given to two chunks goes to neither; one given to none is left over
        got = glossmodelwrite.read_division(self.TR, 3, "1: Last night\n2: night talking to myself\n3: laughing\n")
        self.assertEqual(got["pieces"], [[0], [4, 5, 6], [8]])
        self.assertEqual(got["left"], [1, 2, 3, 7])
        # a word the translation says twice may go to two chunks
        tr = "the cat and the dog"
        got = glossmodelwrite.read_division(tr, 2, "1: the cat\n2: the dog\n")
        self.assertEqual(got["pieces"], [[0, 1], [3, 4]])
        self.assertEqual(got["left"], [2])
        self.assertIsNone(glossmodelwrite.read_division(tr, 2, "1: the cat\n"), "a line missing: no answer")

    def test_a_line_that_holds_another_whole_keeps_only_what_is_left_of_it(self):
        # the coordinator's reading of the raw runs: a greedy line voided every chunk it covered
        got = glossmodelwrite.read_division(self.TR, 3, "1: Last night\n2: Last night I was talking to myself\n"
                                                         "3: Last night I was talking to myself and laughing\n")
        self.assertEqual(got["pieces"], [[0, 1], [2, 3, 4, 5, 6], [7, 8]], "the shorter claim keeps; the rest is one run")
        got = glossmodelwrite.read_division(self.TR, 2, "1: Last night I was talking\n2: I was\n")
        self.assertEqual(got["pieces"], [[], [2, 3]], "what is left is no single run: nothing")
        self.assertEqual(got["left"], [0, 1, 4, 5, 6, 7, 8])

    def test_two_lines_the_same_go_to_the_chunk_whose_meanings_say_them(self):
        raw = "1: talking\n2: talking\n3: laughing\n"
        got = glossmodelwrite.read_division(self.TR, 3, raw, meanings=[["night"], ["to talk"], ["to laugh"]])
        self.assertEqual(got["pieces"], [[], [4], [8]])
        got = glossmodelwrite.read_division(self.TR, 3, raw)
        self.assertEqual(got["pieces"], [[], [], [8]], "no meaning to tell them apart: neither")

    def test_a_line_is_read_where_it_stands_in_the_translation(self):
        tr = "to go and to come back to go"
        got = glossmodelwrite.read_division(tr, 3, "1: to go\n2: to come back\n3: to go\n")
        self.assertEqual(got["pieces"], [[0, 1], [3, 4, 5], [6, 7]], "each line one run, the occurrence free of others")

    def test_divide_is_earned_per_source_where_it_gives_the_known_words_to_their_chunks(self):
        import contextlib
        import glossmodelwriteget
        q = {"job": "divide", "sentence": self.SENT, "translation": self.TR, "chunks": self.CHUNKS,
             "meanings": [["last night"], ["to talk"], ["to laugh"]], "anchors": {"0": 0, "1": 0, "4": 1, "8": 2}}

        class Writer(object):
            def divide(self, code, gloss, sentence, translation, chunks, meanings=None, language="en",
                       contiguous=False):
                if code == "fa":
                    return "1: Last night\n2: I was talking to myself\n3: and laughing\n"
                return "1: laughing\n2: Last night\n3: talking\n"

        def items(code, gloss, n, scorer):
            return [dict(q) for _ in range(glossmodelwriteget.QUESTIONS["divide"])]
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[("fa", "en"), ("tr", "en")]), \
                mock.patch.object(glossmodelearn, "items", return_value=[]), \
                mock.patch.object(glossmodelearn, "composed_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "write_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "divide_items", side_effect=items), \
                mock.patch.object(glossmodel, "sentence", return_value=contextlib.nullcontext(object())):
            rec = {"earned": {}, "earned_smooth": {}, "seconds": {}}
            glossmodelwriteget.earn("model.gguf", rec, lambda *a, **k: None, writer=Writer())
        en = rec["earned_divide"]["en"]["sources"]
        self.assertTrue(en["fa"]["ok"], en)
        self.assertFalse(en["tr"]["ok"], en)
        self.assertIn("given to their part", en["tr"]["why"])
        self.assertIn("divide", rec["seconds"])
        with tempfile.NamedTemporaryFile(suffix=".gguf") as f:
            rec.update(path=f.name)
            self.assertIn("divide", glossmodel.earned_jobs("fa", "en", record=rec))
            self.assertNotIn("divide", glossmodel.earned_jobs("tr", "en", record=rec))
            self.assertNotIn("divide", glossmodel.earned_jobs("fa", "it", record=rec), "earned per learner's language")
            with mock.patch.object(glossmodel, "writing_record", return_value=rec), \
                    mock.patch.object(glossmodel, "_writer", return_value=Writer()):
                self.assertIsNotNone(glossmodel.divide("fa", "en", self.SENT, self.TR, self.CHUNKS))
                self.assertIsNone(glossmodel.divide("tr", "en", self.SENT, self.TR, self.CHUNKS), "not earned: none")

    def test_the_earning_says_it_is_at_work_before_its_questions_are_chosen(self):
        import glossmodelwriteget
        said = []
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[]):
            glossmodelwriteget.earn("model.gguf", {"earned": {}, "earned_smooth": {}, "seconds": {}},
                                    lambda m, *a: said.append(m), writer=object())
        self.assertTrue(said and said[0].startswith("Asking the writing model"), said)
        self.assertIn("choosing", said[0], "choosing the questions takes minutes on a busy computer: it says so")

    def test_the_seconds_stored_are_the_median_with_the_load_they_were_measured_at(self):
        import glossmodelwriteget
        q = {"job": "divide", "sentence": self.SENT, "translation": self.TR, "chunks": self.CHUNKS,
             "meanings": [[], [], []], "anchors": {"0": 0}}
        slow = iter([0.0, 1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 13.0])     # one stalled question of four
        # the module's own clock: `time` itself is everybody's, and a thread of another test's worker that asked the time
        # meanwhile took one of these
        clock = types.SimpleNamespace(**dict(vars(time), monotonic=lambda: next(slow)))

        class Writer(object):
            def divide(self, *a, **k):
                return "1: Last night\n2: talking\n3: laughing\n"
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[("it", "en")]), \
                mock.patch.object(glossmodelearn, "items", return_value=[]), \
                mock.patch.object(glossmodelearn, "composed_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "write_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "divide_items", return_value=[dict(q) for _ in range(4)]), \
                mock.patch.object(glossmodel, "sentence", return_value=__import__("contextlib").nullcontext(object())), \
                mock.patch.object(glossmodelwriteget, "time", clock), \
                mock.patch.object(glossmodelwriteget.os, "getloadavg", return_value=(5.5, 4.0, 3.0)):
            rec = {"earned": {}, "earned_smooth": {}, "seconds": {}}
            glossmodelwriteget.earn("model.gguf", rec, lambda *a, **k: None, writer=Writer())
        self.assertEqual(rec["seconds"]["divide"], 1.0, "the median: one stalled question does not set it")
        self.assertEqual(rec["seconds_load"], 5.5, "the computer's load when it was measured")

    def test_divide_on_the_line_is_asked_twice_as_many_questions(self):
        # a pair within one question's worth of the threshold flipped between two installs (20 questions): it is
        # asked 20 more and judged on all 40; a pair clearly in or out is asked 20
        import glossmodelwriteget
        self.assertTrue(glossmodelearn.on_the_line("divide", [{"right": 6, "wrong": 1, "anchors": 10}] * 20))   # 60 %
        self.assertTrue(glossmodelearn.on_the_line("divide", [{"right": 7, "wrong": 2, "anchors": 10}] * 20))   # 20 %
        self.assertFalse(glossmodelearn.on_the_line("divide", [{"right": 9, "wrong": 0, "anchors": 10}] * 20))
        self.assertFalse(glossmodelearn.on_the_line("divide", [{"right": 3, "wrong": 5, "anchors": 10}] * 20))
        q = {"job": "divide", "sentence": self.SENT, "translation": self.TR, "chunks": self.CHUNKS,
             "meanings": [[], [], []], "anchors": {}}
        asked = {"n": 0}
        answers = {"it": "1: Last night\n2: talking\n3: laughing\n", "fa": "1: myself and laughing\n2:\n3:\n"}

        class Writer(object):
            def divide(self, code, *a, **k):
                asked["n"] += 1
                asked[code] = asked.get(code, 0) + 1
                return answers[code]

        def score(item, division):
            return (6, 1, 10) if item["code"] == "it" else (1, 8, 10)     # it on the line, fa clearly out
        items = lambda code, gloss, n, s, **k: [dict(q, code=code, i=i) for i in range(n)]
        with mock.patch.object(glossmodelwriteget, "_pairs_here", return_value=[("it", "en"), ("fa", "en")]), \
                mock.patch.object(glossmodelearn, "items", return_value=[]), \
                mock.patch.object(glossmodelearn, "composed_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "write_items", return_value=[]), \
                mock.patch.object(glossmodelearn, "divide_items", side_effect=items), \
                mock.patch.object(glossmodelearn, "divide_score", side_effect=score), \
                mock.patch.object(glossmodel, "sentence", return_value=__import__("contextlib").nullcontext(object())):
            rec = {"earned": {}, "earned_smooth": {}, "seconds": {}}
            glossmodelwriteget.earn("model.gguf", rec, lambda *a, **k: None, writer=Writer())
        self.assertEqual(asked["it"], 40, "on the line: 20 more")
        self.assertEqual(asked["fa"], 20, "clearly out: 20")
        self.assertEqual(rec["earned_divide"]["en"]["sources"]["it"]["n"], 40)
        self.assertEqual(rec["earned_divide"]["en"]["sources"]["fa"]["n"], 20)

    def test_the_passing_rule_of_divide(self):
        good = [{"right": 9, "wrong": 0, "anchors": 10}] * 20
        bad = [{"right": 4, "wrong": 4, "anchors": 10}] * 20
        # as calibrated: large it-en 75 / 18 % and tr-en 62 / 19 % earn; large Persian 47-49 / 27 % does not
        self.assertTrue(glossmodelearn.passed("divide", [{"right": 62, "wrong": 19, "anchors": 100}] * 20)[0])
        self.assertFalse(glossmodelearn.passed("divide", [{"right": 49, "wrong": 27, "anchors": 100}] * 20)[0])
        self.assertTrue(glossmodelearn.passed("divide", good)[0])
        self.assertFalse(glossmodelearn.passed("divide", bad)[0])
        self.assertFalse(glossmodelearn.passed("divide", good[:5])[0], "too few sentences to tell")

    def test_a_line_may_be_empty_but_the_worked_example_shows_none(self):
        # measured (large, the same sentences): an example with an empty line made the model leave real parts empty
        # (fa-it 4 -> 13 empty of 40, exact 41 -> 38 %; it-en 82 -> 79 %)
        q = glossmodelwrite.divide_question("fa", "en", self.SENT, self.TR, self.CHUNKS, chat="chatml")
        self.assertNotIn("\n1:\n", q)
        self.assertIn("1: Ali\n2: Last night\n3: went to his house\n", q)
        self.assertIn('line ::= "" |', glossmodelwrite.divide_grammar(self.TR, 3, contiguous=True))

    def test_the_door_answers_with_a_writing_model_and_none_without(self):
        class W(object):
            def divide(self, *a, **k):
                return "1: Last night\n2: I was talking to myself\n3: and laughing\n"
        with mock.patch.object(glossmodel, "_writer", return_value=None):
            self.assertIsNone(glossmodel.divide("fa", "en", self.SENT, self.TR, self.CHUNKS))
        earned = {"path": __file__, "earned_divide": {"en": {"sources": {"fa": {"ok": True}}}}}
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "writing_record", return_value=earned):
            got = glossmodel.divide("fa", "en", self.SENT, self.TR, self.CHUNKS)
            self.assertIsNone(glossmodel.divide("fa", "en", self.SENT, "", self.CHUNKS), "no translation: nothing")
        self.assertEqual(got["pieces"][1], [2, 3, 4, 5, 6])
        self.assertEqual(got["words"][2], [11, 12], "each index is a word of the translation, by its span")
        self.assertEqual(got["chunk_of"], {0: 0, 1: 0, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 2, 8: 2})


class OneMeaning(unittest.TestCase):
    """WRITE_MEANINGS (off): the write question lists only a unit's first meanings, the chooser's own first; with
    one, the faithful question says nothing of several meanings, and its worked example lists the meaning meant
    (fa-en, large, 70 chunks: wrong 16.1 -> 12.3, right 33.4 -> 29.7, as many seconds)."""

    UNITS = [{"text": "\u0628\u0633\u062a\u0647", "meanings": ["package", "closed", "parcel"], "form": ""}]

    def ask(self, n):
        with mock.patch.object(glossmodelwrite, "WRITE_MEANINGS", n):
            return glossmodelwrite.write_question("fa", "en", "x", "The package.", "\u0628\u0633\u062a\u0647", self.UNITS)

    def test_off_the_list_is_as_today(self):
        q = self.ask(None)
        self.assertIn("one of: package / closed / parcel", q)
        self.assertIn("need not be the first listed", q)

    def test_one_meaning_alone_and_no_word_of_several(self):
        q = self.ask(1)
        self.assertIn("\u201d: package\n", q)
        self.assertNotIn("closed", q)
        self.assertNotIn("several meanings", q)
        self.assertIn("yüzünü\u201d: face \u2014", q, "the example lists the meaning meant, not 'hundred'")
        self.assertNotIn("hundred", q)

    def test_two_meanings_as_equals(self):
        q = self.ask(2)
        self.assertIn("one of: package / closed\n", q)
        self.assertIn("one of: face / hundred", q)


class ConfirmedMeaning(unittest.TestCase):
    """WRITE_MEANINGS = "confirmed": a unit whose chosen meaning core confirmed (WordChoice "confirmed", copied by
    write_units) is listed with that meaning alone, any other with up to four as equals; the sentence about several
    meanings, and the worked example's several meanings, only where some unit of the question has more than one."""

    def ask(self, units):
        with mock.patch.object(glossmodelwrite, "WRITE_MEANINGS", "confirmed"):
            return glossmodelwrite.write_question("fa", "en", "x", "The package.", "c", units)

    def test_write_units_carries_the_flag(self):
        words = [{"span": [0, 1], "lemma": "a", "equivalent": "package", "unit": {"kind": "word"}, "confirmed": True,
                  "alts": [{"equivalent": "closed"}]},
                 {"span": [2, 3], "lemma": "b", "equivalent": "table", "unit": {"kind": "word"}}]
        got = glossmodel.write_units("a b", words, [0, 1])
        self.assertEqual([u.get("confirmed") for u in got], [True, False])

    def test_a_confirmed_unit_alone_the_others_as_equals(self):
        q = self.ask([{"text": "A", "meanings": ["package", "closed"], "confirmed": True},
                      {"text": "B", "meanings": ["on", "head", "over"]}])
        self.assertIn("\u201cA\u201d: package\n", q)
        self.assertIn("\u201cB\u201d: one of: on / head / over", q)
        self.assertIn("several meanings", q)
        self.assertIn("hundred / face", q)

    def test_all_confirmed_says_nothing_of_several(self):
        q = self.ask([{"text": "A", "meanings": ["package", "closed"], "confirmed": True}])
        self.assertNotIn("several meanings", q)
        self.assertNotIn("hundred", q)


class MeaningsPerLevel(unittest.TestCase):
    """WRITE_MEANINGS's default is the writing model's record's own ("meanings"): "confirmed" for the large model,
    None (four as equals) for the medium one -- core's blind A/B on fa-en's 150 against None: large 10 changed, better
    5 / worse 1 / same 4; medium 13 changed, better 2 / worse 7.5 / same 3.5.  The record takes it from its size's
    pin when made; a record made before the field takes its size's pin's; an explicit WRITE_MEANINGS (measuring)
    wins over both."""

    UNITS = [{"text": "A", "meanings": ["package", "closed"], "confirmed": True},
             {"text": "B", "meanings": ["on", "head"]}]

    def test_the_pins_state_their_own(self):
        self.assertEqual(glossmodelwrite.SIZES["large"]["meanings"], "confirmed")
        self.assertIn("meanings", glossmodelwrite.SIZES["medium"])
        self.assertIsNone(glossmodelwrite.SIZES["medium"]["meanings"])
        self.assertEqual(glossmodelwrite.WRITE_MEANINGS, glossmodelwrite.FROM_RECORD, "no value set in code")

    def test_the_record_decides(self):
        self.assertEqual(glossmodel.write_meanings({"size": "medium", "meanings": "confirmed"}), "confirmed",
                         "the record's own field, not its size")
        self.assertIsNone(glossmodel.write_meanings({"size": "large", "meanings": None}))
        self.assertEqual(glossmodel.write_meanings({"size": "large"}), "confirmed", "an older record: its pin's")
        self.assertIsNone(glossmodel.write_meanings({"size": "medium"}))
        self.assertIsNone(glossmodel.write_meanings({"size": "own"}))
        self.assertIsNone(glossmodel.write_meanings({}))

    def test_an_explicit_setting_wins(self):
        for n in (None, 1, "confirmed"):
            with mock.patch.object(glossmodelwrite, "WRITE_MEANINGS", n):
                self.assertEqual(glossmodel.write_meanings({"size": "large", "meanings": "confirmed"}
                                                           if n is None else {"size": "medium"}), n)

    def test_the_question_follows_the_value_given(self):
        q = glossmodelwrite.write_question("fa", "en", "x", "The package.", "c", self.UNITS, meanings="confirmed")
        self.assertIn("\u201cA\u201d: package\n", q)
        q = glossmodelwrite.write_question("fa", "en", "x", "The package.", "c", self.UNITS, meanings=None)
        self.assertIn("\u201cA\u201d: one of: package / closed", q)
        q = glossmodelwrite.write_question("fa", "en", "x", "The package.", "c", self.UNITS)
        self.assertIn("\u201cA\u201d: one of: package / closed", q, "nothing given: four as equals")
        with mock.patch.object(glossmodelwrite, "WRITE_MEANINGS", 1):
            q = glossmodelwrite.write_question("fa", "en", "x", "The package.", "c", self.UNITS, meanings=None)
        self.assertIn("\u201cB\u201d: on\n", q, "an explicit setting wins over the value given")
        body = glossmodelwrite.write_request("fa", "en", "x", "The package.", "c", self.UNITS, "phi", "confirmed")
        self.assertIn("\u201cA\u201d: package\n", body["prompt"])

    def test_a_new_record_carries_its_pins_value(self):
        import glossmodelwriteget
        made = []
        for size, want in (("large", "confirmed"), ("medium", None), ("own", None)):
            with mock.patch.object(glossmodelwriteget, "earn"), \
                    mock.patch.object(glossmodelwriteget, "_keep_measured"), \
                    mock.patch.object(glossmodel, "close_writer"), \
                    mock.patch.object(glossmodel, "write_record", side_effect=lambda r: made.append(dict(r))):
                glossmodelwriteget._use("/x/m.gguf", "m", size, lambda *a, **k: None)
            self.assertIn("meanings", made[-1], size)
            self.assertEqual(made[-1]["meanings"], want, size)


class PinnedVerdicts(unittest.TestCase):
    """Each size's pin carries the write verdicts its model earned on the makers' computer, for every pair but English
    as the text; earned_jobs falls back to them for a job this computer has not earned for the pair, and a verdict
    earned here always wins.  write_from says, per pair and job, which of the two is in force."""

    def setUp(self):
        self.f = tempfile.NamedTemporaryFile(suffix=".gguf")
        self.rec = {"path": self.f.name, "size": "large", "earned": {}, "earned_smooth": {}, "earned_write": {}}

    def tearDown(self):
        self.f.close()

    def test_the_pins_hold_every_pair_into_english_and_say_what_they_were_earned_on(self):
        for size in ("large", "medium"):
            pin = glossmodelwrite.SIZES[size]
            en = pin["earned_write"]["en"]["sources"]
            self.assertEqual(sorted(en), ["ar", "ca", "de", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh"], size)
            self.assertIn("fa", pin["earned_write"]["it"]["sources"], size)
            self.assertNotIn("en", pin["earned_write"]["it"]["sources"], "English as the text waits")
            for v in en.values():
                self.assertEqual((v["write"]["n"], v["write_alone"]["n"]), (30, 30))
            on = pin["earned_write_on"]
            for words in ("30", "4,000", "sentences people translated", "not this computer"):
                self.assertIn(words, on, size)
        self.assertFalse(glossmodelwrite.SIZES["large"]["earned_write"]["en"]["sources"]["hi"]["write_alone"]["ok"])
        self.assertEqual(glossmodelwrite.SIZES["medium"]["earned_write"]["en"]["sources"]["de"]["ask"], "write_alone")
        self.assertFalse(glossmodelwrite.SIZES["small"].get("earned_write"), "small has none under today's question")

    def test_a_pair_not_earned_here_takes_the_pins_verdict(self):
        self.assertIn("write", glossmodel.earned_jobs("de", "en", record=self.rec))
        self.assertIn("write_alone", glossmodel.earned_jobs("de", "en", record=self.rec))
        self.assertIn("write", glossmodel.earned_jobs("hi", "en", record=self.rec))
        self.assertNotIn("write_alone", glossmodel.earned_jobs("hi", "en", record=self.rec))
        self.assertNotIn("write", glossmodel.earned_jobs("en", "it", record=self.rec), "English as the text: none")
        self.assertNotIn("write", glossmodel.earned_jobs("de", "it", record=self.rec), "a pair the pin has not")
        self.assertIn("write", glossmodel.earned_jobs("de", record=self.rec), "against any learner's language")
        own = dict(self.rec, size="own")
        self.assertEqual(glossmodel.earned_jobs("de", "en", record=own), [], "a model of one's own has no pin")

    def test_a_verdict_earned_here_wins(self):
        self.rec["earned_write"] = {"en": {"sources": {"de": {"write": {"ok": False, "n": 30, "kept": 3},
                                                              "write_alone": {"ok": False, "n": 30, "kept": 2}}}}}
        self.assertEqual([j for j in glossmodel.earned_jobs("de", "en", record=self.rec) if "write" in j], [])
        self.assertIn("write", glossmodel.earned_jobs("fr", "en", record=self.rec), "the others still the pin's")
        self.assertEqual(glossmodel.write_from(self.rec)["de-en"], {"write": "here", "write_alone": "here"})
        self.assertEqual(glossmodel.write_from(self.rec)["fr-en"], {"write": "pin", "write_alone": "pin"})
        self.assertNotIn("en-it", glossmodel.write_from(self.rec))

    def test_a_job_not_asked_here_keeps_the_pins_verdict(self):
        # no translator here: only write_alone was asked; "write" (a book's own translation) stays the pin's
        self.rec["earned_write"] = {"en": {"sources": {"de": {"write_alone": {"ok": False, "n": 30, "kept": 2}}}}}
        jobs = glossmodel.earned_jobs("de", "en", record=self.rec)
        self.assertIn("write", jobs)
        self.assertNotIn("write_alone", jobs)
        self.assertEqual(glossmodel.write_from(self.rec)["de-en"], {"write": "pin", "write_alone": "here"})

    def test_the_question_asked_is_the_pins_where_it_is_in_force(self):
        med = dict(self.rec, size="medium")
        self.assertEqual(glossmodel.write_question("de", "en", record=med), "write_alone")
        self.assertEqual(glossmodel.write_question("de", "en", record=self.rec), "write")

    def test_the_status_says_which_is_in_force(self):
        import glossmodelwriteget
        with mock.patch.object(glossmodel, "writing_record", return_value=self.rec), \
                mock.patch.object(glossmodelwriteget, "poke"):
            st = glossmodelwriteget.status()
        self.assertEqual(st["write_from"]["de-en"], {"write": "pin", "write_alone": "pin"})
        self.assertIn("not this computer", st["write_from_pin_on"])

    def test_the_kept_writings_follow_the_verdict_in_force(self):
        with mock.patch.object(glossmodel, "writing_record", return_value=self.rec), \
                mock.patch.object(glossmodel, "_model_identity", return_value={"name": "m"}):
            pinned = glossmodel._kept_stamp("de", "en")
            self.rec["earned_write"] = {"en": {"sources": {"de": {"write": {"ok": True, "n": 30, "kept": 30},
                                                                  "write_alone": {"ok": True, "n": 30, "kept": 26},
                                                                  "ask": "write"}}}}
            self.assertNotEqual(glossmodel._kept_stamp("de", "en"), pinned)


class EarningIntoUnspaced(unittest.TestCase):
    """en-zh earned 1 question of 30 (2026-12-24): the people's translation was cut with no language, a Chinese
    sentence one run of letters, every row skipped.  The translation side is cut as its language cuts it."""

    def test_the_translation_is_cut_in_its_own_language(self):
        import sqlite3
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE pair (id INTEGER PRIMARY KEY, src TEXT, dst TEXT)")
        for i in range(40):
            c.execute("INSERT INTO pair (src, dst) VALUES (?, ?)", ("Ali went to his house last night %d" % i,
                                                                    "\u963f\u91cc\u6628\u665a\u56de\u4e86\u4ed6\u7684\u5bb6"))
        seen = []
        real = glossmodelearn.word_spans

        def spans(text, code=None):
            seen.append(code)
            if code == "zh":
                return [[0, 2], [2, 4], [4, 5], [5, 6], [6, 8], [8, 9]]
            return real(text, code)

        class Scorer(object):
            def links(self, items):
                return [[(i, j, 0.9) for i, j in ((0, 0), (1, 4), (2, 2), (3, 5), (4, 5), (5, 1))] for _ in items]
        with mock.patch.object(glossmodelearn, "_corpus", return_value=(c, ("src", "dst"))), \
                mock.patch.object(glossmodelearn, "word_spans", side_effect=spans), \
                mock.patch.object(glossmodelearn, "_equivalents", return_value=["x"]):
            got = glossmodelearn.write_items("en", "zh", 5, Scorer())
        self.assertIn("zh", seen)
        self.assertTrue(got, "rows of a Chinese translation give questions")


class PairEarning(unittest.TestCase):
    """A pair whose corpus or sentence model arrived after the model earns its own write verdicts in the background:
    one pair at a time, never while a book is being glossed, stoppable, and an interrupted earning leaves the record
    as it was."""

    def setUp(self):
        import contextlib
        import glossmodelwriteget
        import glosstranslate
        self.g = glossmodelwriteget
        self.d = tempfile.TemporaryDirectory()
        self.model = os.path.join(self.d.name, "m.gguf")
        open(self.model, "w").close()
        self.rec = {"path": self.model, "size": "large", "name": "m", "asked": "2026-12-24", "earned": {"fa": {}},
                    "earned_smooth": {}, "seconds": {"pick": 0.2, "write": 1.5},
                    "earned_write": {"en": {"sources": {"fa": {"write": {"ok": True, "n": 30, "kept": 29},
                                                               "write_alone": {"ok": True, "n": 30, "kept": 27},
                                                               "ask": "write"}}}}}
        item = {"job": "write", "sentence": "s", "chunk": "c", "units": [{"text": "c", "meanings": ["c"]}],
                "reference": "the c", "composed": "c", "translation": None}
        self.asked = []
        test = self

        class Writer(object):
            def write(self, code, gloss, sentence, translation, chunk, units):
                test.asked.append((code, gloss))
                if test.on_ask:
                    test.on_ask()
                return "the c"

            def close(self):
                pass

        class Scorer(object):
            def near(self, text, others):
                return [1.0 if o == text else 0.5 for o in others]
        self.Writer = Writer
        self.on_ask = None
        self.items = mock.MagicMock(side_effect=lambda code, gloss, n, scorer, translator=None: [dict(item)] * 25)
        self.p = [mock.patch.object(glossmodel, "WRITING", os.path.join(self.d.name, "writing.json")),
                  mock.patch.object(glossmodel, "FOLDER", self.d.name),
                  mock.patch.object(glossmodelwriteget, "_pairs_here",
                                    return_value=[("fa", "en"), ("de", "en"), ("en", "de"), ("es", "en")]),
                  mock.patch.object(glossmodelearn, "items", return_value=[]),
                  mock.patch.object(glossmodelearn, "composed_items", return_value=[]),
                  mock.patch.object(glossmodelearn, "wrong_word_items", return_value=[]),
                  mock.patch.object(glossmodelearn, "write_items", self.items),
                  mock.patch.object(glossmodelearn, "divide_items", return_value=[]),
                  mock.patch.object(glosstranslate, "translator", return_value=None),
                  mock.patch.object(glossmodel, "sentence", side_effect=lambda c: contextlib.nullcontext(Scorer())),
                  mock.patch.object(glossmodel, "_sentence_info", return_value={"kind": "light"}),
                  mock.patch.object(glossmodelwrite, "runtime_python", return_value="/x/python"),
                  mock.patch.object(glossmodelwriteget, "_glossing", return_value=False),
                  mock.patch.object(glossmodelwriteget, "AUTO_EARN", True)]
        for x in self.p:
            x.start()
            self.addCleanup(x.stop)
        glossmodel.write_record(self.rec)
        glossmodel._READ.clear()
        glossmodelwriteget._DONE.clear()
        glossmodelwriteget._AUTO.update(stopped=False)

    def tearDown(self):
        glossmodel._READ.clear()
        self.g._DONE.clear()
        self.d.cleanup()

    def on_disk(self):
        with open(glossmodel.WRITING, encoding="utf-8") as f:
            return f.read()

    def test_the_pairs_to_earn_are_those_not_earned_here_but_english_as_the_text(self):
        self.assertEqual(self.g.pairs_to_earn(), [("de", "en"), ("es", "en")])
        with mock.patch.object(glossmodel, "_sentence_info", return_value=None):
            self.assertEqual(self.g.pairs_to_earn(), [], "no sentence model: nothing can be asked")
        with mock.patch.object(glossmodelwrite, "runtime_python", return_value=None):
            self.assertEqual(self.g.pairs_to_earn(), [])
        import glosslexicon
        with mock.patch.object(self.g, "_pairs_here", return_value=[("fa", "it"), ("tr", "it")]), \
                mock.patch.object(glosslexicon, "_pack_path", side_effect=lambda c, g: c == "fa"):
            self.assertEqual(self.g.pairs_to_earn(), [("fa", "it")], "meanings in Italian only from a Words pack")

    def test_a_pair_with_nothing_to_ask_does_not_load_the_model(self):
        self.items.side_effect = lambda *a, **k: []
        with mock.patch.object(glossmodelwrite, "Writer", side_effect=AssertionError("loaded")):
            self.assertFalse(self.g.earn_pair("de", "en", say=lambda *a, **k: None))
        self.assertEqual(self.g.pairs_to_earn(), [("es", "en")], "not asked again in this run")

    def test_a_pairs_earning_asks_its_write_questions_alone_and_adds_its_verdict(self):
        before = json.loads(self.on_disk())
        self.g.earn_pair("de", "en", say=lambda *a, **k: None, writer=self.Writer())
        self.assertEqual(set(self.asked), {("de", "en")}, "that pair's write questions only")
        self.assertEqual(len(self.asked), 25, "write_alone's 25: with no translator, no write questions")
        after = json.loads(self.on_disk())
        de = after["earned_write"]["en"]["sources"]["de"]
        self.assertTrue(de["write_alone"]["ok"])
        self.assertIn("earned_at", de)
        self.assertEqual(after["earned_write"]["en"]["sources"]["fa"], before["earned_write"]["en"]["sources"]["fa"])
        self.assertEqual(after["seconds"], before["seconds"], "the record's seconds are the install's")
        self.assertEqual(after["earned"], before["earned"])
        self.assertEqual(glossmodel.write_from(after)["de-en"], {"write": "pin", "write_alone": "here"})
        self.assertEqual(self.g.pairs_to_earn(), [("es", "en")])

    def test_an_interrupted_earning_leaves_the_record_as_it_was(self):
        import download
        before = self.on_disk()

        def stop_now():
            self.g._cancel.set()
        self.on_ask = stop_now
        with self.assertRaises(download.Cancelled):
            self.g.earn_pair("de", "en", say=lambda *a, **k: None, writer=self.Writer())
        self.g._cancel.clear()
        self.assertEqual(self.on_disk(), before)
        self.on_ask = None
        with mock.patch.object(self.g, "_glossing", side_effect=[False, True] + [True] * 100):
            with self.assertRaises(self.g.Yielded):
                self.g.earn_pair("de", "en", say=lambda *a, **k: None, writer=self.Writer())
        self.assertEqual(self.on_disk(), before, "a book began to be glossed: the earning gave way, nothing written")

    def test_a_record_changed_meanwhile_is_not_written_over(self):
        def swap():
            glossmodel.write_record(dict(self.rec, asked="another install"))
            self.on_ask = None
        self.on_ask = swap
        self.g.earn_pair("de", "en", say=lambda *a, **k: None, writer=self.Writer())
        got = json.loads(self.on_disk())
        self.assertEqual(got["asked"], "another install")
        self.assertNotIn("de", got["earned_write"]["en"]["sources"])

    def test_the_background_earns_one_pair_at_a_time_and_waits_for_the_glossing(self):
        order = []

        def one(code, gloss, **kw):
            order.append((code, gloss, self.g._glossing()))
            self.g._DONE.add((self.model, code, gloss))
            return True
        waits = iter([True, True, False, False, False, False])
        with mock.patch.object(self.g, "_glossing", side_effect=lambda: next(waits)), \
                mock.patch.object(self.g, "WAIT", 0), mock.patch.object(self.g, "_run_pair", side_effect=one):
            self.g._auto_run()
        self.assertEqual([(c, g) for c, g, _ in order], [("de", "en"), ("es", "en")])
        self.assertTrue(all(not busy for _c, _g, busy in order), "never while a book is glossed")

    def test_a_person_s_stop_ends_the_background_earning(self):
        def one(code, gloss, **kw):
            return False                # stopped by the person
        with mock.patch.object(self.g, "WAIT", 0), mock.patch.object(self.g, "_run_pair", side_effect=one) as run:
            self.g._auto_run()
            self.assertEqual(run.call_count, 1)
            self.assertFalse(self.g.poke(force=True), "not started again until the next install or Ask again")

    def test_glossing_is_a_live_gloss_task_or_a_model_question_just_asked(self):
        import tasks
        self.p[12].stop()               # the real _glossing
        try:
            with mock.patch.object(tasks, "live", return_value=[{"kind": "gloss"}]):
                self.assertTrue(self.g._glossing())
            with mock.patch.object(tasks, "live", return_value=[{"kind": "fetch"}]):
                glossmodel._W["glossed"] = -1e9
                self.assertFalse(self.g._glossing())
                glossmodel._W["glossed"] = __import__("time").monotonic()
                self.assertTrue(self.g._glossing())
                glossmodel._W["glossed"] = -1e9
        finally:
            self.p[12].start()

    def test_a_page_that_needs_a_pair_pokes_and_a_sentence_model_install_too(self):
        f = tempfile.NamedTemporaryFile(suffix=".gguf")
        rec = {"path": f.name, "size": "large", "earned_write": {}}
        with mock.patch.object(self.g, "poke") as poke:
            glossmodel.earned_jobs("de", "en", record=rec)
            self.assertTrue(poke.called, "a pair not earned here: look whether it can be")
            poke.reset_mock()
            rec["earned_write"] = {"en": {"sources": {"de": {"write": {"ok": True}, "write_alone": {"ok": True}}}}}
            glossmodel.earned_jobs("de", "en", record=rec)
            self.assertFalse(poke.called, "earned here: nothing to do")
        f.close()
        import getsentmodel
        for mod in (glossmodelsent, getsentmodel):
            self.assertIn("glossmodelwriteget.poke(force=True)", open(mod.__file__, encoding="utf-8").read(),
                          mod.__name__)


class JoinedUnits(unittest.TestCase):
    """WRITE_JOINED (off): the chunk's consecutive pieces of a join no dictionary lists (core's w["joined"], fa-en 119
    «دست کردم»: دست "hand" + کردن "to do") are named in the write question as ONE unit, its pieces' meanings shown,
    no meaning listed for the whole, so the model reads it as an expression of its sentence.  A piece whose partner
    stands in another chunk is listed as itself; units without "joined" are as before, byte for byte."""

    SENT = "\u062f\u0633\u062a \u06a9\u0631\u062f\u0645 \u062a\u0648\u06cc \u062c\u06cc\u0628\u0645."
    WORDS = [{"span": [0, 3], "lemma": "\u062f\u0633\u062a", "equivalent": "hand", "unit": {"kind": "word"},
              "joined": "\u062f\u0633\u062a \u06a9\u0631\u062f\u0646"},
             {"span": [4, 8], "lemma": "\u06a9\u0631\u062f\u0646", "equivalent": "to do", "unit": {"kind": "word"},
              "alts": [{"equivalent": "to make"}], "endings": [{"name": "I"}, {"name": "past"}],
              "joined": "\u062f\u0633\u062a \u06a9\u0631\u062f\u0646"},
             {"span": [9, 13], "lemma": "\u062a\u0648\u06cc", "equivalent": "in", "unit": {"kind": "word"}}]

    def ask(self, units, on):
        with mock.patch.object(glossmodelwrite, "WRITE_JOINED", on):
            return glossmodelwrite.write_request("fa", "en", self.SENT, "I put my hand in my pocket.",
                                                 "\u062f\u0633\u062a \u06a9\u0631\u062f\u0645 \u062a\u0648\u06cc",
                                                 units, "phi", None)

    def test_write_units_carries_the_join_on_its_pieces_alone(self):
        got = glossmodel.write_units(self.SENT, self.WORDS, [0, 1, 2])
        self.assertEqual([u.get("joined") for u in got], ["\u062f\u0633\u062a \u06a9\u0631\u062f\u0646"] * 2 + [None])
        self.assertEqual(got[1]["span"], [4, 8])
        plain = [dict(w) for w in self.WORDS]
        for w in plain:
            w.pop("joined", None)
        self.assertEqual(got[2], glossmodel.write_units(self.SENT, plain, [0, 1, 2])[2])
        self.assertEqual(set(got[2]), {"text", "lemma", "kind", "meanings", "form", "confirmed"}, "as before")

    def test_off_the_question_is_as_without_the_join(self):
        units = glossmodel.write_units(self.SENT, self.WORDS, [0, 1, 2])
        plain = [{k: v for k, v in u.items() if k not in ("joined", "span")} for u in units]
        self.assertEqual(glossmodelwrite.WRITE_JOINED, False)
        self.assertEqual(self.ask(units, False), self.ask(plain, False))

    def test_on_the_pieces_are_one_unit_with_no_listed_meaning(self):
        units = glossmodel.write_units(self.SENT, self.WORDS, [0, 1, 2])
        on, off = self.ask(units, True), self.ask(units, False)
        q = on["prompt"]
        self.assertIn("\u201c\u062f\u0633\u062a \u06a9\u0631\u062f\u0645\u201d: an expression no dictionary lists, "
                      "its pieces hand + to do", q)
        self.assertIn("form: I, past", q)
        self.assertNotIn("\u201c\u062f\u0633\u062a\u201d:", q)
        self.assertIn("\u201c\u062a\u0648\u06cc\u201d: in", q, "the other units as they are")
        self.assertEqual((on["grammar"], on["most"]), (off["grammar"], off["most"]), "as many words allowed")

    def test_a_piece_alone_in_its_chunk_is_listed_as_itself(self):
        units = glossmodel.write_units(self.SENT, self.WORDS, [1, 2])
        plain = [{k: v for k, v in u.items() if k not in ("joined", "span")} for u in units]
        self.assertEqual(self.ask(units, True), self.ask(plain, True))

    def test_two_joins_side_by_side_stay_two(self):
        words = [dict(self.WORDS[0]), dict(self.WORDS[1], joined="another")]
        units = glossmodel.write_units(self.SENT, words, [0, 1])
        plain = [{k: v for k, v in u.items() if k not in ("joined", "span")} for u in units]
        self.assertEqual(self.ask(units, True), self.ask(plain, True))


class OtherGlossLanguages(unittest.TestCase):
    """English as the text, and any source into a learner's language other than English (eval-c, en-AS-THE-TEXT.md E,
    J): (a) the earning reads a word's meanings from the compiled lexicon without a Words pack, where the dictionary
    (English meanings) cannot serve; (b) the write question has a worked example and the letters of each learner's
    language, so the model is shown an answer in it and cannot answer in Latin letters where they are not its own."""

    GLOSSES = ("fa", "tr", "ar", "hi", "de", "fr", "es", "ca", "ja", "zh")

    def test_the_lexicon_serves_without_a_pack_where_the_dictionary_cannot(self):
        import glosslexicon
        sense = [{"equivalents": [{"text": "\u062f\u0631"}]}, {"equivalents": [{"text": "\u0645\u0627\u0646\u0639"}]}]
        with mock.patch.object(glosslexicon, "_pack_path", return_value=None), \
                mock.patch.object(glosslexicon, "senses", return_value=sense) as senses:
            self.assertEqual(glossmodelearn._equivalents("en", "fa", "door", {}), ["\u062f\u0631", "\u0645\u0627\u0646\u0639"])
            senses.assert_called_with("en", "fa", "door")

    def test_into_english_the_dictionary_still_serves_as_before(self):
        import glosslexicon
        with mock.patch.object(glosslexicon, "_pack_path", return_value=None), \
                mock.patch.object(glosslexicon, "senses", side_effect=AssertionError("lexicon read")), \
                mock.patch.object(glossmodelearn, "_dictionary", return_value=False):
            self.assertEqual(glossmodelearn._equivalents("fa", "en", "\u062f\u0631", {}), [])

    def test_every_learners_language_has_letters_and_a_worked_example(self):
        import re
        for g in self.GLOSSES + ("en", "it"):
            self.assertIn(g, glossmodelwrite.WRITE_LETTERS, g)
            ex = glossmodelwrite.WRITE_EXAMPLE.get(g)
            self.assertIsNotNone(ex, g)
            self.assertEqual(len(ex), 6, g)
            letters = glossmodelwrite.WRITE_LETTERS[g] + glossmodelwrite.WRITE_INNER.get(g, "")
            word = re.compile(r"^[%s][%s'\u2019/-]*$" % (glossmodelwrite.WRITE_LETTERS[g], letters))
            for w in ex[5].split():
                self.assertRegex(w.strip(","), word, "%s: the example's answer is in the grammar's letters" % g)
        for g in ("fa", "ar", "hi", "ja", "zh"):
            self.assertNotIn("A-Za-z", glossmodelwrite.WRITE_LETTERS[g], g)

    def test_the_persian_grammar_takes_a_half_space_inside_a_word(self):
        grammar = glossmodelwrite.write_grammar("fa", 4)
        self.assertIn("\u200c", grammar)
        first = grammar.split("word ::= ")[1].split("]")[0]
        self.assertNotIn("\u200c", first, "never a word's first letter")

    def test_the_question_into_each_language_shows_its_example(self):
        units = [{"text": "door", "meanings": ["x"]}]
        for g in self.GLOSSES:
            ex = glossmodelwrite.WRITE_EXAMPLE[g]
            q = glossmodelwrite.write_question("en", g, "The door.", None, "door", units, chat="phi")
            self.assertIn("\u201c%s\u201d<|end|>" % ex[5], q, g)

    def test_each_example_answer_passes_the_check_as_it_stands(self):
        import languages
        for g in [x for x in self.GLOSSES if x != "zh"]:
            lang, sent, tr, chunk, units, answer = glossmodelwrite.WRITE_EXAMPLE[g]
            code = {v.name: k for k, v in ((c, languages.get_or_default(c)) for c in ("en", "tr", "fa"))}[lang]
            ok, why = glossmodel.write_check(code, g, answer, tr, units)
            self.assertTrue(ok, "%s: %s" % (g, why))

    def test_an_unspaced_gloss_is_kept_only_as_a_whole_run_where_the_engine_reads_a_run_as_one_word(self):
        # where glosstranslate.words reads a run of Chinese letters as ONE word (no cutter installed: before
        # entext's 749e7ce4 always), 去了他家 is not a run of 阿里昨天晚上去了他家: a Chinese gloss is thrown unless it
        # stands whole between the translation's stops
        import re
        import glosstranslate
        runs = lambda t: [[m.start(), m.end()] for m in re.finditer(r"[^\W\d_]+", t or "")]
        lang, sent, tr, chunk, units, answer = glossmodelwrite.WRITE_EXAMPLE["zh"]
        with mock.patch.object(glosstranslate, "words", side_effect=runs):
            self.assertFalse(glossmodel.write_check("tr", "zh", answer, tr, units)[0])
            self.assertTrue(glossmodel.write_check("tr", "zh", answer, "\u6628\u5929\u665a\u4e0a\uff0c" + answer,
                                                   units)[0])


class CheckReadsWords(unittest.TestCase):
    """write_check reads a gloss's words as the language writes them: (1) Persian's half space joins a word
    (خانه‌اش is one), (2) the learner's language's grammar words, from the closed lists Parseh already holds
    (glossunits.grammar_words: lib/lang/<key>.chunk.json's function words, the look-up's grammar table, docs/lang's
    never-gloss list), are no words of meaning, (3) a run of Chinese or Japanese letters is cut into words by
    glosstranslate.words (entext's 749e7ce4 cuts Chinese with pkuseg)."""

    U2 = [{"text": "evine", "meanings": ["x"]}, {"text": "gitti", "meanings": ["y"]}]

    def test_a_half_space_does_not_end_a_word(self):
        w = "\u062e\u0627\u0646\u0647\u200c\u0627\u0634"
        self.assertEqual(glossmodel._words_of(w, "fa"), [w])
        tr = "\u0639\u0644\u06cc \u062f\u06cc\u0634\u0628 \u0628\u0647 %s \u0631\u0641\u062a." % w
        ok, why = glossmodel.write_check("tr", "fa", "\u0628\u0647 %s \u0631\u0641\u062a" % w, tr, self.U2)
        self.assertTrue(ok, why)

    def test_the_grammar_words_come_from_parseh_s_own_lists(self):
        import glossing
        import glossunits
        with mock.patch.object(glossunits, "grammar_words", return_value={"zzglue": {"class": "AUX"}}):
            self.assertIn("zzglue", glossmodel._free("fr"))
            # into English and Italian core's STOP serves as before: their check (and the pins) unchanged
            self.assertEqual(glossmodel._free("en"), set(glossing.STOP["en"]))
            self.assertEqual(glossmodel._free("it"), set(glossing.STOP["it"]))

    def test_a_compound_past_is_not_one_word_too_many(self):
        for g, tr, answer in (("fr", "Hier soir, Ali est all\u00e9 chez lui.", "est all\u00e9 chez lui"),
                              ("es", "Anoche Ali fue a su casa.", "fue a su casa")):
            ok, why = glossmodel.write_check("tr", g, answer, tr, self.U2)
            self.assertTrue(ok, "%s: %s" % (g, why))

    def test_an_auxiliary_and_a_possessive_are_grammar_words(self):
        # Parseh's own lists (lib/lang/ca.chunk.json, de.chunk.json, filled by their owner) hold the auxiliary
        # (va, ist) and the possessive (seva, seinem): the check reads them as grammar words
        for g, tr, answer in (("ca", "Ahir al vespre l'Ali va anar a casa seva.", "va anar a casa seva"),
                              ("de", "Ali ist gestern Abend zu seinem Haus gegangen.", "ist zu seinem Haus gegangen")):
            ok, why = glossmodel.write_check("tr", g, answer, tr, self.U2)
            self.assertTrue(ok, "%s: %s" % (g, why))

    def test_a_vowel_sign_stays_in_its_word(self):
        self.assertEqual(glossmodel._words_of("\u0917\u092f\u093e \u0939\u0948", "hi"),
                         ["\u0917\u092f\u093e", "\u0939\u0948"])
        self.assertEqual(glossmodel._words_of("\u0622\u062e\u0650\u0631", "fa"), ["\u0622\u062e\u0650\u0631"])

    def test_the_check_asks_the_engine_for_the_words_of_an_unspaced_script(self):
        import glosstranslate
        with mock.patch.object(glosstranslate, "words", return_value=[[0, 2], [2, 4]]) as words:
            self.assertEqual(glossmodel._words_of("\u53bb\u4e86\u4ed6\u5bb6", "zh"), ["\u53bb\u4e86", "\u4ed6\u5bb6"])
            words.assert_called()

    def test_a_chinese_gloss_is_read_in_the_engine_s_words(self):
        # entext's 749e7ce4: glosstranslate.words cuts Chinese into words (pkuseg); the check reads them, so 去了他家
        # is kept for its words 去 了 他家, every one of them in the translation
        import glosstranslate
        known = ("\u963f\u91cc", "\u6628\u5929", "\u6628\u665a", "\u665a\u4e0a", "\u4ed6\u5bb6")

        def words(t):                   # a cutter's words: the longest known word at each place, else one letter
            out, i, t = [], 0, t or ""
            while i < len(t):
                n = next((len(k) for k in known if t.startswith(k, i)), 1)
                if t[i:i + n].strip() and t[i].isalpha():
                    out.append([i, i + n])
                i += n
            return out
        lang, sent, tr, chunk, units, answer = glossmodelwrite.WRITE_EXAMPLE["zh"]
        with mock.patch.object(glosstranslate, "words", side_effect=words):
            self.assertTrue(glossmodel.write_check("tr", "zh", answer, tr, units)[0])


class NamesAsThemselves(unittest.TestCase):
    """A word the chunk writes as itself is a source of the check: en-tr's «Boston with Tom» → "Boston ile Tom" was
    thrown ("words no source gives: tom", the lexicon giving Tom only "geniş")."""

    U = [{"text": "Boston", "meanings": ["Boston"]}, {"text": "with", "meanings": ["ile", "-l\u0131", "kar\u015f\u0131"]},
         {"text": "Tom", "meanings": ["geni\u015f"]}]

    def test_a_name_written_as_the_chunk_writes_it_is_kept(self):
        ok, why = glossmodel.write_check("en", "tr", "Boston ile Tom", None, self.U)
        self.assertTrue(ok, why)

    def test_only_as_the_chunk_writes_it_and_never_a_small_word_of_the_text(self):
        self.assertFalse(glossmodel.write_check("en", "tr", "Boston ile tom", None, self.U)[0], "a name keeps its capital")
        u = [{"text": "The", "meanings": ["bu"]}, {"text": "house", "meanings": ["ev"]}]
        self.assertFalse(glossmodel.write_check("en", "tr", "The ev", None, u)[0], "the text's grammar word copied back")
        u = [{"text": "Ali", "meanings": ["Ali"]}, {"text": "went", "meanings": ["gitmek"]}]
        self.assertFalse(glossmodel.write_check("en", "tr", "Ali went", None, u)[0], "a word in lower case is no name")
        u = [{"text": "das", "meanings": ["the"]}, {"text": "Haus", "meanings": ["house"]}]
        self.assertFalse(glossmodel.write_check("de", "en", "the Haus", None, u)[0], "a German noun is no name")


class NeighboursWords(unittest.TestCase):
    """WRITE_NEIGHBOUR (off; "refuse" | "repair"): a word of meaning of a written gloss whose only source is the
    translation is allowed only where that translation word is linked to a word of this chunk, never where it is
    linked to a neighbour chunk's only (en-fr «eat before you» -> "manger avant de partir", the commonest "further"
    fault of every job not earned); a word no link speaks for counts by the chunk's own units, as before."""

    TR = "Tu dois manger avant de partir."
    # the translation's words: Tu 0-2, dois 3-7, manger 8-14, avant 15-20, de 21-23, partir 24-30
    LINKS = {"here": [[8, 14], [15, 20]], "elsewhere": [[0, 2], [3, 7], [24, 30]]}
    U = [{"text": "eat", "meanings": ["manger"]}, {"text": "before", "meanings": ["avant"]},
         {"text": "you", "meanings": ["tu", "vous"], "kind": "grammar"}]

    def tearDown(self):
        glossmodel.WRITE_NEIGHBOUR = None

    def test_the_neighbour_s_word_is_found(self):
        self.assertEqual(glossmodel.neighbour_words("en", "fr", "manger avant de partir", self.TR, self.U, self.LINKS),
                         ["partir"])
        self.assertEqual(glossmodel.neighbour_words("en", "fr", "manger avant", self.TR, self.U, self.LINKS), [])
        no_link = {"here": [[8, 14]], "elsewhere": []}
        self.assertEqual(glossmodel.neighbour_words("en", "fr", "manger avant de partir", self.TR, self.U, no_link), [],
                         "a word no link speaks for counts by the units")

    def test_off_it_is_the_check_as_before(self):
        glossmodel.WRITE_NEIGHBOUR = None
        got = glossmodel.write_judged("en", "fr", "manger avant de partir", self.TR, self.U, self.LINKS)
        self.assertEqual(got[:2], ("manger avant de partir", True))

    def test_refuse(self):
        glossmodel.WRITE_NEIGHBOUR = "refuse"
        text, ok, why = glossmodel.write_judged("en", "fr", "manger avant de partir", self.TR, self.U, self.LINKS)
        self.assertFalse(ok)
        self.assertIn("partir", why)
        self.assertTrue(glossmodel.write_judged("en", "fr", "manger avant", self.TR, self.U, self.LINKS)[1])
        self.assertTrue(glossmodel.write_judged("en", "fr", "manger avant de partir", self.TR, self.U, None)[1],
                        "no links given: the check as before")

    def test_repair_drops_the_word(self):
        glossmodel.WRITE_NEIGHBOUR = "repair"
        text, ok, why = glossmodel.write_judged("en", "fr", "manger avant de partir", self.TR, self.U, self.LINKS)
        self.assertTrue(ok, why)
        self.assertEqual(text, "manger avant de")
        u = [{"text": "x", "meanings": ["y"]}]
        text, ok, why = glossmodel.write_judged("en", "fr", "partir", self.TR, u, self.LINKS)
        self.assertFalse(ok, "nothing of meaning left")

    def test_the_door_and_the_earning_take_the_links(self):
        glossmodel.WRITE_NEIGHBOUR = "refuse"

        class W(object):
            def write(self, *a):
                return "manger avant de partir"
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write"]), \
                mock.patch.object(glossmodel, "write_question", return_value="write"), \
                mock.patch.object(glossmodel, "_kept_key", return_value=None):
            self.assertIsNone(glossmodel.write("en", "fr", "You must eat before you leave.", self.TR, "eat before you",
                                               self.U, links=self.LINKS))
            self.assertEqual(glossmodel.write("en", "fr", "You must eat before you leave.", self.TR, "eat before you",
                                              self.U), "manger avant de partir", "no links: as before")

    def test_the_earning_s_questions_carry_the_links_to_the_translator_s_translation(self):
        import sqlite3
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE pair (id INTEGER PRIMARY KEY, src TEXT, dst TEXT)")
        for i in range(30):
            c.execute("INSERT INTO pair (src, dst) VALUES (?, ?)",
                      ("You must eat before you leave %d" % i, "Tu dois manger avant de partir"))

        class Scorer(object):
            def links(self, items):
                return [[(k, k, 0.9) for k in range(min(len(x["a_spans"]), len(x["b_spans"])))] for x in items]
        with mock.patch.object(glossmodelearn, "_corpus", return_value=(c, ("src", "dst"))), \
                mock.patch.object(glossmodelearn, "_equivalents", return_value=["x"]):
            got = glossmodelearn.write_items("en", "fr", 3, Scorer(), translator=lambda s: "Tu dois manger avant de partir.")
        self.assertTrue(got)
        for q in got:
            self.assertEqual(set(q["links"]), {"here", "elsewhere"})
            self.assertTrue(q["links"]["here"])


class SaysItsUnits(unittest.TestCase):
    """WRITE_SAYS (off; "refuse" | "repair"): a written gloss with fewer words of meaning than the chunk has content
    units (a unit with a meaning, not a grammar word, not an auxiliary) dropped a unit (diag-b hi-en 14, 77, 81, 114,
    eval-a at 58eb337a: each kept by the check).  "refuse": no gloss (the line falls back to the composed or part
    one); "repair": asked once more, the same question and one line naming the units not said; the second answer if
    it passes, else none."""

    G = "grammar"
    HI = [  # (chunk, sentence, translation, units, the written gloss the check kept)
        ("\u0938\u092e\u092f \u0939\u0948\u0964", "\u0924\u0940\u0938\u0930\u0947 \u092a\u0939\u0930 \u0915\u093e \u0938\u092e\u092f \u0939\u0948\u0964",
         "It is three o 'clock.",
         [{"text": "\u0938\u092e\u092f", "meanings": ["time"], "kind": "word"},
          {"text": "\u0939\u0948", "meanings": ["to be"], "kind": "word", "aux": True}], "it is"),
        ("\u0915\u0940 \u0915\u094d\u092f\u093e \u0906\u0935\u0936\u094d\u092f\u0915\u0924\u093e \u0925\u0940?", "x",
         "You are saying, not that man is often forced to do many things involuntarily, so why should I think about it?",
         [{"text": "\u0915\u0940", "meanings": [], "kind": G}, {"text": "\u0915\u094d\u092f\u093e", "meanings": [], "kind": G},
          {"text": "\u0906\u0935\u0936\u094d\u092f\u0915\u0924\u093e", "meanings": ["need"], "kind": "word"},
          {"text": "\u0925\u0940", "meanings": ["to be"], "kind": "word", "aux": True}], "what should be?"),
        ("\u0909\u0928\u094d\u0939\u0947\u0902 \u0909\u0924\u094d\u0924\u0930 \u0926\u0947\u0928\u0947", "x",
         "I wished they would leave anyway, but all I had to say to them was that you are a complete ignoramus.",
         [{"text": "\u0909\u0928\u094d\u0939\u0947\u0902", "meanings": [], "kind": G},
          {"text": "\u0909\u0924\u094d\u0924\u0930", "meanings": ["answer"], "kind": "word"},
          {"text": "\u0926\u0947\u0928\u0947", "meanings": ["to give"], "kind": "word"}], "give to them"),
        ("\u0926\u0947\u0915\u0930 \u0935\u0939 \u0905\u0928\u094d\u0926\u0930 \u0906\u0908 \u0964", "x",
         "Then she sewed the cloth and handed it to Faizhu , and came in .",
         [{"text": "\u0926\u0947\u0915\u0930", "meanings": ["to give"], "kind": "word"}, {"text": "\u0935\u0939", "meanings": [], "kind": G},
          {"text": "\u0905\u0928\u094d\u0926\u0930", "meanings": ["inside"], "kind": "word"},
          {"text": "\u0906\u0908", "meanings": ["to come"], "kind": "word"}], "she came in"),
    ]

    def tearDown(self):
        glossmodel.WRITE_SAYS = None

    def _write(self, answers, row):
        chunk, sentence, tr, units, _ = row
        asked = []

        class W(object):
            def write(self, *a):
                asked.append(getattr(self, "note", None))
                return answers[len(asked) - 1] if len(asked) <= len(answers) else None
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "earned_jobs", return_value=["write", "write_alone"]), \
                mock.patch.object(glossmodel, "write_question", return_value="write"), \
                mock.patch.object(glossmodel, "_kept_key", return_value=None):
            return glossmodel.write("hi", "en", sentence, tr, chunk, units), asked

    def test_the_four_hindi_drops_pass_the_check_and_are_short(self):
        for chunk, sentence, tr, units, got in self.HI:
            self.assertTrue(glossmodel.write_check("hi", "en", got, tr, units)[0], chunk)
            self.assertTrue(glossmodel.unsaid("en", got, units), chunk)
        self.assertEqual([u["text"] for u in glossmodel.unsaid("en", "it is", self.HI[0][3])], ["\u0938\u092e\u092f"])

    def test_off_the_line_is_as_before(self):
        glossmodel.WRITE_SAYS = None
        for row in self.HI:
            self.assertEqual(self._write([row[4]], row)[0], row[4])

    def test_refuse(self):
        glossmodel.WRITE_SAYS = "refuse"
        for row in self.HI:
            got, asked = self._write([row[4]], row)
            self.assertIsNone(got, row[0])
            self.assertEqual(len(asked), 1)

    def test_repair_takes_a_second_answer_that_passes(self):
        glossmodel.WRITE_SAYS = "repair"
        row = self.HI[2]
        got, asked = self._write(["give to them", "give them an answer"], row)
        self.assertEqual(got, "give them an answer")
        self.assertEqual(asked[0], None)
        self.assertIn("\u201c\u0909\u0924\u094d\u0924\u0930\u201d", asked[1])
        self.assertIn("answer", asked[1])
        got, asked = self._write(["give to them", "give to them"], row)
        self.assertIsNone(got, "a second answer still short: none")
        got, asked = self._write(["give to them", "give a reply to them now please"], row)
        self.assertIsNone(got, "a second answer the check throws: none")

    def test_a_gloss_that_says_its_units_is_left_alone(self):
        for arm in ("refuse", "repair"):
            glossmodel.WRITE_SAYS = arm
            got, asked = self._write(["what need was there?"], self.HI[1])
            self.assertEqual(got, "what need was there?")
            self.assertEqual(len(asked), 1)

    def test_a_measuring_run_arms_it(self):
        glossmodel.WRITE_SAYS = None
        with mock.patch.dict(os.environ, {"PARSEH_WRITE_SAYS": "refuse"}):
            self.assertEqual(glossmodel.write_says(), "refuse")
        with mock.patch.dict(os.environ, {"PARSEH_WRITE_SAYS": "nonsense"}):
            self.assertIsNone(glossmodel.write_says())

    def test_the_units_carry_an_auxiliary_and_the_question_does_not_change(self):
        words = [{"span": [0, 2], "lemma": "\u0939\u094b\u0928\u093e", "equivalent": "to be", "aux": "\u0939\u094b\u0928\u093e"}]
        u = glossmodel.write_units("\u0939\u0948", words, [0])
        self.assertTrue(u[0]["aux"])
        plain = [dict(u[0])]
        plain[0].pop("aux")
        self.assertEqual(glossmodelwrite.write_question("hi", "en", "\u0939\u0948", None, "\u0939\u0948", u),
                         glossmodelwrite.write_question("hi", "en", "\u0939\u0948", None, "\u0939\u0948", plain))


class VulgarMeanings(unittest.TestCase):
    """A meaning the dictionary labels vulgar (core's glossing._decent decides) is not offered in the question's list
    unless the translation says that word, and does not take one of the four places (fa-en: کردم was offered "to do;
    to make; to fuck; act")."""

    WORDS = [{"span": [0, 4], "lemma": "\u06a9\u0631\u062f\u0646", "equivalent": "to do", "unit": {"kind": "word"},
              "alts": [{"equivalent": e} for e in ("to make", "to fuck", "act", "to perform")]}]

    def units(self, translation):
        import glossing
        def decent(gloss, meanings, translation=""):
            said = (translation or "").casefold()
            return [m for m in meanings if "fuck" not in m or "fuck" in said]
        with mock.patch.object(glossing, "_decent", side_effect=decent, create=True):
            return glossmodel.write_units("\u06a9\u0631\u062f\u0645", self.WORDS, [0], "en", translation=translation)

    def test_a_vulgar_meaning_is_left_out_and_takes_no_place_of_the_four(self):
        self.assertEqual(self.units("I did it.")[0]["meanings"], ["to do", "to make", "act", "to perform"])
        self.assertEqual(self.units(None)[0]["meanings"], ["to do", "to make", "act", "to perform"])

    def test_it_stays_where_the_translation_says_that_word(self):
        self.assertIn("to fuck", self.units("They fuck it up.")[0]["meanings"])


class WriteWithoutTheTranslation(unittest.TestCase):
    """Where a size keeps clearly more glosses written without the translation than with it, for a pair, that pair
    writes without it even where one is there (measured: medium de-en kept 13 of 30 with, 27 without; fr-en 18 and
    25: with the translation, medium copied the source's words in all 29 thrown)."""

    UNITS = [{"text": "Hund", "lemma": "Hund", "meanings": ["dog"]}]

    def rec(self, kept_with, kept_alone):
        one = {"write": {"ok": True, "n": 30, "kept": kept_with}, "write_alone": {"ok": True, "n": 30, "kept": kept_alone}}
        return {"path": __file__, "earned_write": {"en": {"sources": {"de": one}}}}

    def asked(self, rec):
        seen = []
        def ask(job, code, gloss, fn):
            seen.append(job)
            return "the dog"
        with mock.patch.object(glossmodel, "writing_record", return_value=rec), \
                mock.patch.object(glossmodel, "_ask", side_effect=ask), \
                mock.patch.object(glossmodel, "write_check", return_value=(True, "")) as check:
            got = glossmodel.write("de", "en", "Der Hund", "The dog.", "Der Hund", self.UNITS)
        return got, seen, check.call_args[0][3]

    def test_clearly_more_kept_without_writes_without_even_where_a_translation_is_there(self):
        got, seen, checked_with = self.asked(self.rec(13, 27))
        self.assertEqual((got, seen), ("the dog", ["write_alone"]))
        self.assertIsNone(checked_with, "checked as a gloss written without the translation")
        self.assertEqual(glossmodel.write_question("de", "en", record=self.rec(13, 27)), "write_alone")

    def test_alike_or_fewer_without_keeps_the_question_with_the_translation(self):
        for w, a in ((21, 24), (30, 18), (25, 27)):
            self.assertEqual(self.asked(self.rec(w, a))[1], ["write"], (w, a))

    def test_an_older_record_is_read_from_its_sentence(self):
        rec = self.rec(None, None)
        one = rec["earned_write"]["en"]["sources"]["de"]
        one["write"]["why"] = "13 of 30 written glosses kept by the check (43 %); of those, nearer ..."
        one["write_alone"]["why"] = "27 of 30 written glosses kept by the check (90 %); of those, nearer ..."
        for j in one.values():
            del j["kept"]
        self.assertEqual(glossmodel.write_question("de", "en", record=rec), "write_alone")

    def test_the_earning_records_what_it_kept_and_which_question_to_ask(self):
        rows = [{"kept": i < 13, "win": 1, "got": "x"} for i in range(30)]
        alone = [{"kept": i < 27, "win": 1, "got": "x"} for i in range(30)]
        rec = glossmodelwriteget._write_record({("write", ("en", "de")): rows, ("write_alone", ("en", "de")): alone})
        one = rec["en"]["sources"]["de"]
        self.assertEqual((one["write"]["kept"], one["write_alone"]["kept"], one["ask"]), (13, 27, "write_alone"))


class KeptWritings(unittest.TestCase):
    """A written gloss is KEPT between runs (lib/glossmodelkept.py): a page glossed again does not ask the writing
    model again.  The key holds everything that can change the answer -- the model file, the record's question for
    the pair, the question's whole text, the check's version -- and what is kept is what the model wrote and the
    check's verdict; on reading it back the check judges again, so a refused gloss is never served."""

    UNITS = [{"text": "با", "lemma": "با", "meanings": ["with"]},
             {"text": "خودم", "lemma": "خود", "meanings": ["self", "myself"], "form": "my"},
             {"text": "حرف می‌زدم", "lemma": "حرف زدن", "meanings": ["to talk", "to speak"], "form": "I, past"}]
    ARGS = ("fa", "en", "با خودم حرف می‌زدم.", "I was talking to myself.", "با خودم حرف می‌زدم.")
    MODEL = {"name": "Model-Q4.gguf", "size": 1234, "header_sha256": "ab" * 32, "chat": "phi"}

    def setUp(self):
        import glossmodelkept
        self.kept = glossmodelkept
        self.d = tempfile.TemporaryDirectory()
        self.rec = {"path": "/x/Model-Q4.gguf", "asked": "2026-12-23",
                    "earned_write": {"en": {"sources": {"fa": {"write": {"ok": True, "kept": 20},
                                                               "write_alone": {"ok": True, "kept": 21},
                                                               "ask": "write"}}}}}
        self.asked = []
        test = self

        class W(object):
            chat = "phi"

            def write(self, code, gloss, sentence, translation, chunk, units):
                test.asked.append((translation, chunk))
                test.meanings.append(getattr(self, "meanings", "unset"))
                return test.answer
        self.meanings = []
        self.answer = "I was talking to myself"
        self.p = [mock.patch.object(glossmodelkept, "path_for",
                                    side_effect=lambda c, g: os.path.join(self.d.name, "%s-%s.write.db" % (c, g))),
                  mock.patch.object(glossmodel, "_model_identity", side_effect=lambda: dict(self.MODEL)),
                  mock.patch.object(glossmodel, "writing_record", side_effect=lambda: self.rec),
                  mock.patch.object(glossmodel, "earned_jobs", return_value=["write", "write_alone"]),
                  mock.patch.object(glossmodel, "_writer", side_effect=lambda: W())]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.kept.close_all()
        self.d.cleanup()

    def write(self, translation="I was talking to myself.", chunk=None, units=None):
        a = list(self.ARGS)
        a[3] = translation
        if chunk is not None:
            a[4] = chunk
        return glossmodel.write(*a, units or self.UNITS)

    def test_a_gloss_written_again_is_not_asked_again_and_is_the_same(self):
        first = self.write()
        self.assertEqual(first, "I was talking to myself")
        self.answer = "something else entirely"          # were it asked again, this would show
        cached = glossmodel.WRITE_TALLY.get("cached", 0)
        self.assertEqual(self.write(), first)
        self.assertEqual(len(self.asked), 1, "the second run did not ask the model")
        self.assertEqual(glossmodel.WRITE_TALLY["cached"], cached + 1)

    def test_a_kept_gloss_does_not_load_the_model(self):
        self.write()
        with mock.patch.object(glossmodel, "_writer", side_effect=AssertionError("loaded")):
            self.assertEqual(self.write(), "I was talking to myself")

    def test_every_change_to_the_question_asks_again(self):
        self.write()
        n = 1
        changes = [lambda: self.write(translation="I talked to myself."),          # the translation given
                   lambda: self.write(translation=None),                           # none: written alone
                   lambda: self.write(chunk="با خودم"),                            # another chunk
                   lambda: self.write(units=self.UNITS[:2])]                       # other units
        for i, change in enumerate(changes):
            change()
            n += 1
            self.assertEqual(len(self.asked), n, "change %d asked again" % i)
        for patch in (mock.patch.object(glossmodelwrite, "WRITE_MEANINGS", 1),     # the meanings shown
                      mock.patch.object(glossmodelwrite, "WRITE_FAITHFUL", ())):  # the faithful question
            with patch:
                self.write()
            n += 1
            self.assertEqual(len(self.asked), n, patch.attribute)

    def test_another_model_record_or_check_asks_again(self):
        self.write()
        self.MODEL = dict(self.MODEL, header_sha256="cd" * 32)
        self.write()
        self.assertEqual(len(self.asked), 2, "another model file")
        self.MODEL = dict(self.MODEL, chat="chatml")
        self.write()
        self.assertEqual(len(self.asked), 3, "another chat format: another question")
        self.rec = dict(self.rec, asked="2026-12-24")
        self.write()
        self.assertEqual(len(self.asked), 4, "the record earned again")
        one = self.rec["earned_write"]["en"]["sources"]["fa"]
        one["ask"] = "write_alone"
        self.write()
        self.assertEqual(self.asked[-1][0], None, "the pair's question changed: written without the translation")
        self.assertEqual(len(self.asked), 5)
        one["ask"] = "write"
        with mock.patch.object(glossmodel, "WRITE_CHECK_VERSION", glossmodel.WRITE_CHECK_VERSION + 1):
            self.write()
        self.assertEqual(len(self.asked), 6, "another check")

    def test_a_refused_gloss_is_kept_with_its_verdict_and_refused_again(self):
        self.answer = "I was chatting with Tom"
        self.assertIsNone(self.write())
        self.assertIsNone(self.write(), "refused again, never served unchecked")
        self.assertEqual(len(self.asked), 1)
        row = self.kept.rows("fa", "en")
        self.assertEqual([(r["text"], r["ok"]) for r in row], [("I was chatting with Tom", False)])
        self.assertIn("tom", row[0]["why"])

    def test_a_kept_gloss_is_judged_again_on_the_way_out(self):
        self.write()
        with mock.patch.object(glossmodel, "write_check", return_value=(False, "judged again")):
            self.assertIsNone(self.write(), "the check of now decides, not the one kept")
        self.assertEqual(len(self.asked), 1)

    def test_neither_nothing_written_nor_a_failure_is_kept(self):
        # core, 2026-12-23: keep no empty or failed answer (.mt.db had kept a failure as '' for good, 35ac42a7)
        self.answer = None
        self.assertIsNone(self.write())
        self.assertIsNone(self.write())
        self.assertEqual(len(self.asked), 2, "the model wrote nothing: not kept, asked again")
        self.assertEqual(self.kept.rows("fa", "en"), [])
        self.answer = ""
        self.assertIsNone(self.write())
        self.assertEqual(self.kept.rows("fa", "en"), [], "an empty answer is not kept")

        class Broken(object):
            chat = "phi"

            def write(self, *a):
                raise RuntimeError("the program stopped")
        with mock.patch.object(glossmodel, "_writer", side_effect=lambda: Broken()), \
                mock.patch.object(glossmodel, "close_writer"):
            self.assertIsNone(self.write(translation="Another one."))
        self.assertIsNone(self.write(translation="Another one."))
        self.assertEqual(len(self.asked), 4, "a failure was not kept: asked again")

    def test_a_changed_question_empties_the_file(self):
        # the file is stamped with everything a question of this pair is made of: what an older question wrote is
        # thrown away, not left to linger until the bound
        self.write()
        self.write(translation="Another one.")
        self.assertEqual(len(self.kept.rows("fa", "en")), 2)
        ex = dict(glossmodelwrite.WRITE_EXAMPLE_FAITHFUL)
        ex["en"] = tuple(ex["en"][:5]) + ("had washed his own face",)
        for patch in (mock.patch.object(glossmodelwrite, "WRITE_MEANINGS", 1),
                      mock.patch.object(glossmodelwrite, "WRITE_EXAMPLE_FAITHFUL", ex),
                      mock.patch.object(glossmodelwrite, "_instruction", lambda *a, **k: "Another instruction.")):
            with patch:
                self.write()
                self.assertEqual(len(self.kept.rows("fa", "en")), 1, patch.attribute)
        self.write()
        self.write()
        self.assertEqual(len(self.kept.rows("fa", "en")), 1, "back to today's question: one row, asked once more")

    def test_the_writer_is_given_the_records_value_and_each_keeps_its_own(self):
        self.write()
        self.assertEqual(self.meanings, [None], "a record with no size and no field: four as equals")
        self.rec["meanings"] = "confirmed"
        self.write()
        self.assertEqual(self.meanings, [None, "confirmed"], "another value in force: asked again, with it")
        self.assertEqual(len(self.kept.rows("fa", "en")), 1, "the stamp empties what the other value wrote")
        self.write()
        self.assertEqual(len(self.asked), 2, "the same value again: kept")

    def test_close_all_lets_the_files_go(self):
        self.write()
        self.assertTrue(self.kept._CONNS)
        glossmodel.close_all()
        self.assertEqual(self.kept._CONNS, {})
        self.assertEqual(self.write(), "I was talking to myself")

    def test_no_model_file_keeps_nothing(self):
        with mock.patch.object(glossmodel, "_model_identity", return_value=None):
            self.write()
            self.write()
        self.assertEqual(len(self.asked), 2)
        self.assertEqual(self.kept.rows("fa", "en"), [])

    def test_the_file_has_a_bound_and_the_least_used_go_first(self):
        with mock.patch.object(self.kept, "MOST", 5):
            for i in range(12):
                self.write(translation="Sentence %d." % i)
            self.assertLessEqual(len(self.kept.rows("fa", "en")), 5)
            self.write(translation="Sentence 11.")
            self.assertEqual(len(self.asked), 12, "the newest is still kept")

    def test_the_kept_writings_are_emptied_with_the_pair(self):
        self.write()
        path = self.kept.path_for("fa", "en")
        self.assertTrue(os.path.isfile(path))
        self.kept.remove("fa", "en")
        self.assertFalse(os.path.isfile(path))
        self.write()
        self.assertEqual(len(self.asked), 2, "emptied: asked again")

    def test_the_file_sits_beside_the_pairs_other_caches(self):
        import glosslexicon
        self.p[0].stop()
        try:
            self.assertEqual(self.kept.path_for("fa", "en"), glosslexicon.path_for("fa", "en")[:-3] + ".write.db")
        finally:
            self.p[0].start()


class Literal(unittest.TestCase):
    """6.M.1b: the translation REWRITTEN to follow the source chunk by chunk, from the translations' words, each
    chunk's dictionary equivalents and the learner's language's small words only; kept only where the meaning held."""

    SENT = "دیشب با خودم حرف می‌زدم."
    TRS = ["Last night I talked to myself.", "I was speaking to myself last night."]
    CHUNKS = ["دیشب", "با خودم", "حرف می‌زدم."]
    ALLOWED = [["last night"], ["with", "myself"], ["to talk", "to speak"]]

    def test_each_line_may_use_only_the_pool_its_chunk_s_equivalents_and_small_words(self):
        g = glossmodelwrite.literal_grammar("en", self.TRS, self.ALLOWED)
        self.assertIn('root ::= "1:" l1 "\\n" "2:" l2 "\\n" "3:" l3 "\\n"', g)
        rules = dict(x.split(" ::= ", 1) for x in g.strip().split("\n"))
        self.assertIn('"speaking"', rules["pool"])
        self.assertIn('"the"', rules["pool"], "a small word is free")
        self.assertIn('"with"', rules["c2"])
        self.assertNotIn('"with"', rules["c3"], "a chunk's equivalent is that chunk's only")
        self.assertIn('"talk"', rules["c3"])
        self.assertIn("pool | c3", rules["l3"].replace("(", " ").replace(")", " "))
        g = glossmodelwrite.literal_grammar("en", self.TRS, self.ALLOWED, chunks=self.CHUNKS)
        rules = dict(x.split(" ::= ", 1) for x in g.strip().split("\n"))
        self.assertTrue(rules["l1"].endswith("{1,4}"), "a line no longer than twice its chunk and two: no loop")

    def test_the_question_gives_the_translations_and_the_parts_in_order(self):
        q = glossmodelwrite.literal_question("fa", "en", self.SENT, self.TRS, self.CHUNKS, self.ALLOWED, "chatml-think")
        for want in ("English translation 1: Last night", "English translation 2: I was speaking", "1. دیشب",
                     "3. حرف می‌زدم. (to talk; to speak)", "in the order of the parts"):
            self.assertIn(want, q)

    def test_literal_is_off_as_measured_and_answers_nothing(self):
        class W(object):
            def literal(self, *a, **k):
                return "1: last night\n2: with myself\n3: I talked\n"
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "writing_record", return_value={"path": __file__}), \
                mock.patch.object(glossmodel, "_keeps", return_value=True):
            self.assertIsNone(glossmodel.literal("fa", "en", self.SENT, self.TRS, self.CHUNKS, self.ALLOWED),
                              "not better than composed, and divide gives as much for less: off")

    @mock.patch.object(glossmodel, "LITERAL_ON", True, create=True)
    def test_a_rewriting_is_kept_only_where_its_meaning_held(self):
        class W(object):
            def literal(self, *a, **k):
                return "1: last night\n2: with myself\n3: I talked\n"

        class Near(object):
            def __init__(self, x):
                self.x = x

            def near(self, text, others):
                return [self.x for _ in others]

            def __enter__(self):
                return self

            def __exit__(self, *e):
                return False
        rec = {"path": __file__}
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "writing_record", return_value=rec), \
                mock.patch.object(glossmodel, "_keeps", return_value=None), \
                mock.patch.object(glossmodel, "sentence", return_value=Near(0.97)):
            got = glossmodel.literal("fa", "en", self.SENT, self.TRS, self.CHUNKS, self.ALLOWED)
        self.assertEqual(got, ["last night", "with myself", "I talked"])
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "writing_record", return_value=rec), \
                mock.patch.object(glossmodel, "_keeps", return_value=None), \
                mock.patch.object(glossmodel, "sentence", return_value=Near(0.4)):
            self.assertIsNone(glossmodel.literal("fa", "en", self.SENT, self.TRS, self.CHUNKS, self.ALLOWED),
                              "far from the translation: thrown away whole")
        with mock.patch.object(glossmodel, "_writer", return_value=W()), \
                mock.patch.object(glossmodel, "writing_record", return_value=rec), \
                mock.patch.object(glossmodel, "_keeps", return_value=False), \
                mock.patch.object(glossmodel, "sentence", return_value=Near(0.99)):
            self.assertIsNone(glossmodel.literal("fa", "en", self.SENT, self.TRS, self.CHUNKS, self.ALLOWED),
                              "the translator's own check refuses it: thrown away")


class ComposeSeam(unittest.TestCase):
    """Core's seam: compose() gives a written gloss in place of the composed one, or None (keep the composed);
    seconds_per_chunk(size) what one chunk costs here at that size."""

    def test_compose_answers_with_a_kept_gloss_and_none_otherwise(self):
        with mock.patch.object(glossmodel, "write", return_value="went to his house"):
            self.assertEqual(glossmodel.compose("tr", "en", "s", "t", "evine gitti", [{}], "his house to go"),
                             "went to his house")
            self.assertIsNone(glossmodel.compose("tr", "en", "s", "t", "evine gitti", [{}], "went to his house"),
                              "the same as the composed: nothing to change")
        with mock.patch.object(glossmodel, "write", return_value=None):
            self.assertIsNone(glossmodel.compose("tr", "en", "s", "t", "evine gitti", [{}], "his house to go"))

    def test_seconds_per_chunk_is_this_computer_s_for_the_size_installed(self):
        rec = {"path": __file__, "size": "large", "seconds": {"write": 4.5}}
        with mock.patch.object(glossmodel, "writing_record", return_value=rec):
            self.assertEqual(glossmodel.seconds_per_chunk("large"), 4.5)
            self.assertEqual(glossmodel.seconds_per_chunk(), 4.5)
            self.assertIsNone(glossmodel.seconds_per_chunk("small"), "a size not installed was never timed here")
        with mock.patch.object(glossmodel, "writing_record", return_value=None):
            self.assertIsNone(glossmodel.seconds_per_chunk("large"))


class WritingForReal(unittest.TestCase):
    """The set-up's own writing model and its llama.cpp (or PARSEH_TEST_GGUF and PARSEH_TEST_LLAMA_PY)."""

    def setUp(self):
        given = os.environ.get("PARSEH_TEST_GGUF"), os.environ.get("PARSEH_TEST_LLAMA_PY")
        self.real = given if all(given) else installed.the_writer()
        if not self.real:
            self.skipTest("needs the installed writing model and its llama.cpp (glossmodel/, llm-scoring/runtime)")

    def test_a_real_model_writes_one_short_line_under_the_grammar(self):
        w = glossmodelwrite.Writer(self.real[0], python=self.real[1])
        try:
            units = Writing.UNITS
            got = w.write_detail("fa", "en", "دیشب با خودم حرف می‌زدم.", "Last night I talked to myself.",
                                 "با خودم حرف می‌زدم.", units)
            again = w.write_detail("fa", "en", "دیشب با خودم حرف می‌زدم.", "Last night I talked to myself.",
                                   "با خودم حرف می‌زدم.", units)
        finally:
            w.close()
        self.assertTrue(got["text"], got)
        self.assertNotIn("\n", got["text"])
        self.assertNotIn("\u201d", got["text"])
        self.assertLessEqual(len(got["text"].split()), glossmodelwrite.write_words(units))
        self.assertEqual(got["text"], again["text"], "the likeliest each time: the same answer twice")

    def test_a_real_model_divides_a_translation_under_its_grammar(self):
        w = glossmodelwrite.Writer(self.real[0], python=self.real[1])
        try:
            raw = w.divide("fa", "en", Dividing.SENT, Dividing.TR, Dividing.CHUNKS)
        finally:
            w.close()
        got = glossmodelwrite.read_division(Dividing.TR, 3, raw)
        self.assertIsNotNone(got, raw)
        words = {Dividing.TR[a:b] for a, b in glossmodelwrite.translation_words(Dividing.TR)}
        for line in raw.splitlines():
            self.assertTrue(set(line.split(":", 1)[1].split()) <= words, line)


class Chooser(unittest.TestCase):
    """THE CHOOSER (lib/glossmodelchoose.py): under JOINT, the measured model asked in both orders which share says a
    chunk better.  No model runs: the model's file is a sparse stand-in of its pinned size on the memory disk, and the
    letter it would give is a function of the question."""
    S = "Most of the remaining women were quarrelling."
    TR = "zzz qqq"

    def setUp(self):
        import glosslexicon
        import glossing
        import glossmodelchoose
        self.G, self.C = glossing, glossmodelchoose
        self.d = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        self.addCleanup(shutil.rmtree, self.d, True)
        self.addCleanup(glossmodelchoose.close_all)
        pin = glossmodelchoose.MEASURED[glossmodelchoose.DEFAULT]
        os.makedirs(os.path.join(self.d, "glossmodel", "writing"))
        self.model = os.path.join(self.d, "glossmodel", "writing", pin["file"])
        with open(self.model, "wb") as f:
            f.truncate(pin["size"])         # sparse: no room taken
        for target, name, value in ((glosslexicon, "LEXICON_DIR", os.path.join(self.d, "lexicon")),
                                    (glossmodel, "FOLDER", os.path.join(self.d, "glossmodel"))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        env = mock.patch.dict(os.environ, {"PARSEH_CHOOSE_MODEL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.asked = []

    def letters(self, want):
        """The stand-in model: the letter of the share `want` names (a share's text), or "A" always (want None)."""
        def ask(path, text):
            self.asked.append(text)
            if want is None:
                return "A"
            a = text.split("\nA: \u201c", 1)[1].split("\u201d", 1)[0]
            return "A" if a == want else "B"
        return mock.patch.object(self.C, "_ask_letter", ask)

    def read(self, nllb="the remaining women", quickmt="the other women", judge=None):
        import sys as _sys
        import types
        fake = types.ModuleType("glossdistribute")
        sh = lambda t, st: {"text": t, "stretches": [[0, len(t)]], "strength": st, "unexpressed": False,
                            "texts": t.split()}
        fake.distribute = lambda *x, **k: {"per": {"nllb": {"chunks": [sh(nllb, 0.8)]},
                                                   "quickmt": {"chunks": [sh(quickmt, 0.6)]}},
                                           "proposals": [{"provider": "nllb", "text": nllb, "stretches": [[0, 3]],
                                                          "strength": 0.8, "agreed": False, "unexpressed": False}]}
        patches = [mock.patch.dict(_sys.modules, {"glossdistribute": fake}), mock.patch.object(self.G, "JOINT", True),
                   mock.patch.object(self.G, "JUDGE", judge is not None)]
        if judge is not None:
            patches.append(mock.patch.dict(self.G.__dict__, {"judge": judge}))
        for p in patches:
            p.start()
        try:
            c = self.G.read_sentence("en", "fa", self.S, [[0, len(self.S)]],
                                     levels=["dictionary", "analyzer", "translator"],
                                     context={"translation": self.TR})["chunks"][0]
        finally:
            for p in reversed(patches):
                p.stop()
        return c["en"].rstrip("."), self.G.doubt_stored(c["evidence"]["en"].get("doubt"),
                                                       c["evidence"].get("words") or ())

    def on(self):
        return mock.patch.object(self.G, "CHOOSER", True)

    def test_off_by_default_and_off_changes_nothing(self):
        self.assertFalse(self.G.CHOOSER)
        with self.letters("the other women"):
            line, doubt = self.read()
        self.assertEqual(line, "the remaining women")
        self.assertNotIn("chooser", doubt["share"])
        self.assertEqual(self.asked, [])

    def test_off_the_stored_doubt_is_todays_byte_for_byte(self):
        # core 12-25: with CHOOSER off no "chooser" key, and the stored doubt is the one the engine stored before the
        # chooser existed (its module not even importable)
        import sys as _sys
        with self.letters("the other women"):
            off = self.read()
            with mock.patch.dict(_sys.modules, {"glossmodelchoose": None}):
                before = self.read()
        self.assertEqual(json.dumps(off, sort_keys=True, ensure_ascii=False),
                         json.dumps(before, sort_keys=True, ensure_ascii=False))
        self.assertNotIn("chooser", json.dumps(off[1]))

    def test_the_gate_asks_only_where_the_strengths_are_close(self):
        self.assertEqual(json.load(open(self.C.GATE))["gap_under"], {}, "asked everywhere until the curve is read")
        g = os.path.join(self.d, "gate.json")
        for x, asked in ((0.1, False), (0.3, True)):     # the two shares' strengths: 0.8 and 0.6
            with open(g, "w") as f:
                json.dump({"gap_under": {"en-fa": x}}, f)
            self.C.close_all()
            if os.path.exists(self.C.path_for("en", "fa")):
                os.unlink(self.C.path_for("en", "fa"))
            self.asked.clear()
            with self.on(), mock.patch.dict(os.environ, {"PARSEH_CHOOSE_GATE": g}), self.letters("the other women"):
                line, doubt = self.read()
            self.assertEqual(bool(self.asked), asked, x)
            self.assertEqual(doubt["share"]["chooser"]["asked"], asked, x)
            self.assertEqual(line, "the other women" if asked else "the remaining women", x)

    def test_one_order_asks_once_with_the_strengths_share_first(self):
        with self.on(), mock.patch.dict(os.environ, {"PARSEH_CHOOSE_ORDERS": "1"}), self.letters("the other women"):
            line, doubt = self.read()
        self.assertEqual(len(self.asked), 1)
        self.assertIn("\nA: \u201cthe remaining women\u201d", self.asked[0], "the strength's share listed first")
        self.assertEqual(line, "the other women")
        self.assertEqual(doubt["share"]["chooser"],
                         {"asked": True, "agreed": None, "pick": "quickmt", "strength_pick": "nllb"})

    def test_the_shares_last_prompt_is_a_setting_and_keeps_its_own_answers(self):
        with self.on(), self.letters("the other women"):
            self.read()
        with self.on(), mock.patch.dict(os.environ, {"PARSEH_CHOOSE_PROMPT": "2"}), self.letters("the other women"):
            self.asked.clear()
            line = self.read()[0]
        self.assertEqual(len(self.asked), 2, "a new question: asked again")
        self.assertEqual(line, "the other women")
        q = self.asked[0]
        self.assertLess(q.index("The dictionary, word by word"), q.index("\nA: \u201c"), "the shares last")

    def test_the_stored_keys_have_their_types(self):
        d = self.G.doubt_stored({"joint": "whole", "spoke": "share", "share": {"provider": "nllb", "strength": 0.8},
                                 "chooser": {"asked": 1, "agreed": 0, "pick": None, "strength_pick": "nllb",
                                             "stray": object()}}, [])
        self.assertEqual(d["share"]["chooser"], {"asked": True, "agreed": False, "pick": None, "strength_pick": "nllb"})
        one = self.G.doubt_stored({"joint": "whole", "spoke": "share", "share": {"provider": "nllb", "strength": 0.8},
                                   "chooser": {"asked": True, "agreed": None, "pick": "x", "strength_pick": "nllb"}}, [])
        self.assertEqual(one["share"]["chooser"], {"asked": True, "agreed": None, "pick": "x", "strength_pick": "nllb"},
                         "one order: agreed stays null")

    def test_agreeing_orders_give_the_models_share(self):
        with self.on(), self.letters("the other women"):
            line, doubt = self.read()
        self.assertEqual(line, "the other women")
        self.assertEqual(doubt["share"]["chooser"],
                         {"asked": True, "agreed": True, "pick": "quickmt", "strength_pick": "nllb"})
        self.assertEqual(doubt["share"]["by"], "quickmt")
        self.assertEqual(len(self.asked), 2)
        firsts = [q.split("\nA: \u201c", 1)[1].split("\u201d", 1)[0] for q in self.asked]
        self.assertEqual(sorted(firsts), ["the other women", "the remaining women"], "both orders asked")

    def test_the_environment_turns_it_on(self):
        with mock.patch.dict(os.environ, {"PARSEH_CHOOSER": "1"}), self.letters("the other women"):
            self.assertEqual(self.read()[0], "the other women")

    def test_orders_that_disagree_keep_the_strengths_share(self):
        with self.on(), self.letters(None):
            line, doubt = self.read()
        self.assertEqual(line, "the remaining women")
        self.assertEqual(doubt["share"]["chooser"],
                         {"asked": True, "agreed": False, "pick": None, "strength_pick": "nllb"})

    def test_the_model_agreeing_with_the_strength_changes_no_line(self):
        with self.letters("x"):
            off = self.read()
        with self.on(), self.letters("the remaining women"):
            line, doubt = self.read()
        self.assertEqual(line, off[0])
        self.assertEqual(doubt["share"]["chooser"]["pick"], "nllb")

    def test_shares_alike_after_normalising_are_not_asked(self):
        with self.on(), self.letters("the other women"):
            line, doubt = self.read(quickmt="The remaining women,")
        self.assertEqual(self.asked, [])
        self.assertEqual(line, "the remaining women")
        self.assertEqual(doubt["share"]["chooser"],
                         {"asked": False, "agreed": None, "pick": None, "strength_pick": "nllb"})

    def test_a_second_run_asks_nothing(self):
        with self.on(), self.letters("the other women"):
            first = self.read()
            self.asked.clear()
            second = self.read()
        self.assertEqual(self.asked, [])
        self.assertEqual(first, second)
        self.assertEqual(len(self.C.rows("en", "fa")), 2)
        self.assertTrue(self.C.path_for("en", "fa").endswith("en-fa.choose.db"), self.C.path_for("en", "fa"))

    def test_no_model_or_another_model_does_nothing(self):
        with self.letters("x"):
            off = self.read()
        os.unlink(self.model)
        with self.on(), self.letters("the other women"):
            self.assertEqual(self.read(), off, "no model here")
            with open(os.path.join(self.d, "Qwen3-1.7B-Q6_K.gguf"), "wb") as f:
                f.truncate(1000)
            for named in ("small", "medium", "large", os.path.join(self.d, "Qwen3-1.7B-Q6_K.gguf")):
                with mock.patch.dict(os.environ, {"PARSEH_CHOOSE_MODEL": named}):
                    self.assertEqual(self.read(), off, named)
        self.assertEqual(self.asked, [])

    def test_judge_is_given_the_picked_share_alone(self):
        given = []

        def judge(code, gloss, chunk, words, shares, translations):
            given.append(sorted(shares))
            best = max(shares.values(), key=lambda x: x["strength"])
            return {"line": best["text"], "outcome": "stand"}
        with self.on(), self.letters("the other women"):
            self.assertEqual(self.read(judge=judge)[0], "the other women")
        self.C.close_all()
        os.unlink(self.C.path_for("en", "fa"))      # the kept answers gone: the model is asked again
        with self.on(), self.letters("the remaining women"):
            self.assertEqual(self.read(judge=judge)[0], "the remaining women")
        self.assertEqual(given, [["quickmt"], ["nllb", "quickmt"]])

    def test_the_question_is_the_measured_one(self):
        q = self.C.prompt(self.C.question("it", "en", "Non ricordava.", "Non ricordava", "went", "had happened",
                                          "  Non\n    NOT IN ANY DICTIONARY"))
        self.assertEqual(q, (
            "<|im_start|>system\nYou check a language learner's gloss: the words that say what one chunk of a "
            "sentence means, in this sentence, close to its words. You answer with one letter.<|im_end|>\n"
            "<|im_start|>user\nLanguage of the text: Italian. The gloss is in English.\nSentence: Non ricordava.\n"
            "Chunk: Non ricordava\n\nTwo translators' glosses for this chunk (each one's share of its translation "
            "of the sentence):\nA: \u201cwent\u201d\nB: \u201chad happened\u201d\n\nThe dictionary, word by "
            "word, every sense it holds (\"definition only\" marks a sense that explains the word rather than "
            "translating it: weaker evidence; a lookup by form can also show an unrelated look-alike word, and a "
            "guessed entry may be the wrong word):\n  Non\n    NOT IN ANY DICTIONARY\n\nWhich gloss says better "
            "what this chunk means in this sentence, for a learner: A or B? Answer with the letter alone.<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n"))


if __name__ == "__main__":
    unittest.main()
