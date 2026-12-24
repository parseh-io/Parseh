#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translator asked to score (a0.8.7, section L3): lib/ct2worker.py's "score" request and lib/glossscore.py.

    python3 -m unittest discover -s tests -p test_glossscore.py

The worker runs for real as a child process with tests/test_ct2translators.py's STAND-IN RUNTIME, to which a
score_batch is added: a target piece is likelier the more often the source holds it, "</s>" is a fixed cost, and
each ask is written down, so a test sees what the worker was given and how often it was asked.

  * the same program and model translate and score (one load), NLLB with its FLORES codes, the target's left out;
  * a phrase without "</s>" and against an empty source; a whole translation with "</s>"; lengths compare;
  * kept in its own file beside the translations, asked once;
  * no translator here, the app mode, a translator that fails, a stop: None, and nothing else changes.
"""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "lib"))
sys.path.insert(0, str(REPO / "tests"))
import test_ct2translators as T                                 # noqa: E402
import ct2translate                                             # noqa: E402
import glosslexicon                                             # noqa: E402
import glossscore                                               # noqa: E402
import translators                                              # noqa: E402

SCORE = '''

class _S:
    def __init__(self, tokens, lp): self.tokens, self.log_probs = tokens, lp


def _score_batch(self, source, target, max_batch_size=0, batch_type="examples", max_input_length=1024,
                 offset=0, asynchronous=False):
    out = []
    for src, tgt in zip(source, target):
        if "CRASH" in src:
            os._exit(3)
        with open(os.path.join(os.environ["STAND_IN_LOG"], "scores"), "a") as f:
            f.write(json.dumps({"src": src, "tgt": tgt, "offset": offset}) + "\\n")
        toks = list(tgt) + ["</s>"]
        lp = [(-5.0 if t == "</s>" else -2.0 / (1 + src.count(t))) for t in toks]
        out.append(_S(toks[offset:], lp[offset:]))
    return out


Translator.score_batch = _score_batch
'''

OFFSETS = {"sentencepiece.py": '''

class _P:
    def __init__(self, piece, begin, end): self.piece, self.begin, self.end = piece, begin, end


class _Proto:
    def __init__(self, pieces): self.pieces = pieces


def _encode(self, text, out_type=str):
    import re as _re
    words = [(m.group(), m.start(), m.end()) for m in _re.finditer(r"\\S+", text)]
    if out_type == "proto":
        return _Proto([_P(w, len(text[:a].encode()), len(text[:b].encode())) for w, a, b in words])
    return [w for w, _a, _b in words]


SentencePieceProcessor.encode = _encode
''', "tokenizers.py": '''

def _encode(self, text, add_special_tokens=True):
    import re as _re
    e = _E([m.group() for m in _re.finditer(r"\\S+", text)])
    e.offsets = [(m.start(), m.end()) for m in _re.finditer(r"\\S+", text)]
    return e


Tokenizer.encode = _encode
'''}


class Scoring(T.Tree):
    def setUp(self):
        super().setUp()
        cs = self.runtime / "ctranslate2.py"
        cs.write_text(cs.read_text(encoding="utf-8") + SCORE, encoding="utf-8")
        for name, more in OFFSETS.items():
            f = self.runtime / name
            f.write_text(f.read_text(encoding="utf-8") + more, encoding="utf-8")
        self.lex = self.tmp / "lexicon"
        self.lex.mkdir()
        self.more = [mock.patch.object(glosslexicon, "LEXICON_DIR", str(self.lex))]
        for p in self.more:
            p.start()
        glossscore.close_all()
        self.asks_before = glossscore.ASKED["asks"]

    def tearDown(self):
        glossscore.close_all()
        for p in reversed(self.more):
            p.stop()
        super().tearDown()

    def scores(self):
        try:
            return [json.loads(x) for x in (self.log / "scores").read_text().splitlines()]
        except OSError:
            return []

    def test_the_model_that_translates_scores_and_is_loaded_once(self):
        self.quickmt("fa", "en")
        translators.translate("quickmt", "fa", "en", ["asb ra bord"])
        got = glossscore.score("fa", "en", "asb ra bord", ["asb", "sib"], provider="quickmt")
        self.assertEqual(len(self.loads()), 1, "the same program and model")
        self.assertEqual(len(got), 2)
        self.assertGreater(got[0], got[1], "the piece the source holds is likelier")

    def test_nllb_scores_with_its_codes_and_the_target_s_code_left_out(self):
        self.nllb()
        got = glossscore.score("fa", "it", "asb ra bord", ["asb"])
        self.assertIsNotNone(got)
        asks = self.scores()
        self.assertEqual(asks[0]["src"], ["pes_Arab", "asb", "ra", "bord", "</s>"])
        self.assertEqual(asks[0]["tgt"], ["ita_Latn", "asb"], "the target without </s>: the scorer adds it")
        self.assertEqual(asks[0]["offset"], 1)
        self.assertEqual(asks[1]["src"], ["pes_Arab", "</s>"], "the empty source: the prefix and </s> alone")

    def test_a_phrase_is_its_pieces_without_eos_against_an_empty_source_per_piece(self):
        self.quickmt("fa", "en")
        a, b = glossscore.score("fa", "en", "asb ra bord", ["asb", "asb sib"])
        # asb: (-1 - -2) / 1 = 1.0; asb sib: ((-1 - 2) - (-2 - 2)) / 2 = 0.5; no </s> anywhere
        self.assertAlmostEqual(a, 1.0)
        self.assertAlmostEqual(b, 0.5)

    def test_a_whole_translation_counts_eos_per_piece(self):
        self.quickmt("fa", "en")
        a, = glossscore.score("fa", "en", "asb ra bord", ["asb ra"], whole=True)
        self.assertAlmostEqual(a, (-1.0 - 1.0 - 5.0) / 3)
        self.assertEqual(len(self.scores()), 1, "a whole translation needs no empty source")

    def test_kept_in_its_own_file_and_asked_once(self):
        self.quickmt("fa", "en")
        one = glossscore.score("fa", "en", "asb ra bord", ["asb", "sib"])
        n = len(self.scores())
        two = glossscore.score("fa", "en", "asb ra bord", ["sib", "asb"])
        self.assertEqual(len(self.scores()), n, "nothing asked again")
        self.assertEqual(two, [one[1], one[0]])
        path = glossscore.path_for("fa", "en")
        self.assertTrue(path.endswith("fa-en.score.db"), path)
        self.assertTrue(os.path.isfile(path))
        self.assertFalse(os.path.exists(path[:-len(".score.db")] + ".mt.db"), "the translations' file is not touched")

    def test_the_second_translator_is_asked_by_name(self):
        self.quickmt("fa", "en")
        self.nllb()
        self.assertEqual(sorted(glossscore.providers("fa", "en")), ["nllb", "quickmt"])
        glossscore.score("fa", "en", "asb", ["asb"], provider="nllb")
        self.assertEqual(self.scores()[0]["src"][0], "pes_Arab")

    def test_no_translator_here_answers_none_and_asks_nothing(self):
        self.assertEqual(glossscore.providers("fa", "en"), [])
        self.assertIsNone(glossscore.score("fa", "en", "asb ra bord", ["asb"]))
        self.assertEqual(self.loads(), [])
        self.quickmt("fa", "en")
        self.assertIsNone(glossscore.score("fa", "en", "asb", ["asb"], provider="opusmt"), "one that cannot score")
        with mock.patch.object(ct2translate, "app_mode", lambda: True):
            self.assertIsNone(glossscore.score("fa", "en", "asb ra bord", ["asb"]))
        self.assertEqual(self.loads(), [])

    def test_a_translator_that_fails_or_a_stop_answers_none(self):
        self.quickmt("fa", "en")
        self.assertIsNone(glossscore.score("fa", "en", "CRASH now", ["x"]))
        self.assertIsNone(glossscore.score("fa", "en", "asb", ["asb"], cancel=lambda: True))
        self.assertIsNotNone(glossscore.score("fa", "en", "asb", ["asb"]), "and it is started again after")

    def test_empty_candidates_score_none_beside_the_others(self):
        self.quickmt("fa", "en")
        got = glossscore.score("fa", "en", "asb", ["", "asb"])
        self.assertIsNone(got[0])
        self.assertIsNotNone(got[1])
        self.assertIsNone(glossscore.score("fa", "en", "", ["asb"]))

    def test_off_it_is_earned_nowhere(self):
        self.nllb()
        self.assertFalse(glossscore.RULE_SCORE)
        self.assertIsNone(glossscore.earned("it", "en"))
        self.assertIsNone(glossscore.in_place("it", "en", "asb", "he put asb", (7, 10), ["asb"]))
        self.assertIsNotNone(glossscore.in_place("it", "en", "asb", "he put asb", (7, 10), ["asb"], provider="nllb"),
                             "a provider named is asked: the measure's own way")

    @mock.patch.object(glossscore, "RULE_SCORE", True)
    def test_it_is_earned_only_where_measured_and_with_nllb(self):
        self.nllb()
        self.quickmt("fa", "en")
        self.assertEqual(glossscore.earned("it", "en"), "nllb")
        self.assertEqual(glossscore.earned("tr", "en"), "nllb")
        self.assertIsNone(glossscore.earned("fa", "it"), "fa-it: the cheaper form kept too little of the gain")
        self.assertIsNone(glossscore.earned("fa", "en"), "fa-en: no better")
        self.assertIsNone(glossscore.earned("de", "en"), "not measured: off")
        with mock.patch.object(glossscore, "EARNED", glossscore.EARNED | {("fa", "en")}):
            self.assertEqual(glossscore.earned("fa", "en"), "nllb", "the scorer, never quickmt")

    @mock.patch.object(glossscore, "RULE_SCORE", True)
    def test_in_place_puts_each_candidate_in_the_translation_s_place(self):
        self.nllb()
        tr = "he put asb on table"
        got = glossscore.in_place("it", "en", "asb ra bord", tr, (7, 10), ["asb", "sib", ""])
        self.assertIsNotNone(got)
        self.assertIsNone(got[2])
        self.assertGreater(got[0], got[1])
        targets = [a["tgt"] for a in self.scores()]
        self.assertIn(["eng_Latn", "he", "put", "sib", "on", "table"], targets)
        self.assertIsNone(glossscore.in_place("it", "en", "x", tr, (0, len(tr)), ["a"]), "a place of five words")
        self.assertIsNone(glossscore.in_place("it", "en", "x", "", (0, 1), ["a"]))
        self.assertIsNone(glossscore.in_place("fa", "en", "asb", tr, (7, 10), ["a"]), "fa-en has not earned it")

    def test_available_only_on_for_an_earned_pair_with_its_scorer(self):
        self.assertFalse(glossscore.available("it", "en"), "nothing installed")
        self.nllb()
        self.assertFalse(glossscore.available("it", "en"), "the switch off")
        with mock.patch.object(glossscore, "RULE_SCORE", True):
            self.assertTrue(glossscore.available("it", "en"))
            self.assertFalse(glossscore.available("fa", "en"))
            with mock.patch.object(ct2translate, "app_mode", lambda: True):
                self.assertFalse(glossscore.available("it", "en"))

    def test_weak_and_pick(self):
        self.assertTrue(glossscore.weak({"evidence": {"weak": True, "margin": 2.0}}))
        self.assertTrue(glossscore.weak({"evidence": {"weak": False, "margin": 0.29}}))
        self.assertFalse(glossscore.weak({"evidence": {"weak": False, "margin": 0.3}}))
        self.assertEqual(glossscore.pick("fa", "it", [-1.0, -0.9, -2.0]), 1)
        self.assertIsNone(glossscore.pick("fa", "it", [-0.9, -1.0]), "the chooser's own is best")
        self.assertIsNone(glossscore.pick("tr", "en", [-1.0, -0.7]), "tr-en: a lead under 0.4")
        self.assertEqual(glossscore.pick("tr", "en", [-1.0, -0.5]), 1)
        self.assertIsNone(glossscore.pick("fa", "it", [-1.0, None]))

    def test_one_sentence_is_one_ask(self):
        self.nllb()
        tr = "he put asb on table"
        got = glossscore.in_place_many("fa", "it", "asb ra bord", tr,
                                       [((7, 10), ["asb", "sib", "x", "y"]), (None, ["a"]), ((14, 19), ["table", "desk"])],
                                       provider="nllb")
        self.assertEqual(len(got[0]), 3, "the first three candidates only")
        self.assertIsNone(got[1])
        self.assertEqual(len(got[2]), 2)
        self.assertEqual(glossscore.ASKED["asks"] - self.asks_before, 1)
        self.assertEqual(got[0], glossscore.in_place("fa", "it", "asb ra bord", tr, (7, 10), ["asb", "sib", "x"],
                                                     provider="nllb"), "the same numbers one by one")
        self.assertIsNone(glossscore.in_place_many("fa", "it", "asb", tr, [((7, 10), ["a"])]), "off: not asked")

    def test_each_sign_marks_and_reads_back(self):
        pieces = ["one two", "three", "four five"]
        for sign in glossscore.SIGNS:
            self.assertEqual(glossscore.unmark(glossscore.mark(pieces, sign), 3, sign), pieces, sign)
        self.assertIsNone(glossscore.unmark("a | b", 3, "bar"), "a sign lost")
        self.assertIsNone(glossscore.unmark("a || b", 2, "bar"), "a double bar is not a bar")
        self.assertIsNone(glossscore.unmark("[2] a [1] b", 2, "number"), "out of order")
        self.assertIsNone(glossscore.unmark("[1] a [2] b [3] c", 2, "number"))
        self.assertIsNone(glossscore.unmark('"a" and then "b"', 2, "quote"), "words outside the quotes")
        self.assertIsNone(glossscore.unmark("a |  | b", 3, "bar"), "an empty piece")

    def test_segmented_is_one_request_cut_back_by_its_sign(self):
        self.quickmt("fa", "en")
        s = "asb ra bord be khane"
        got = glossscore.segmented("fa", "en", s, [[0, 6], [7, 11], [12, 20]], provider="quickmt", sign="bar")
        self.assertEqual(got, ["ASB RA", "BORD", "BE KHANE"])
        self.assertEqual([a["src"] for a in self.asks()], [["asb", "ra", "|", "bord", "|", "be", "khane", "</s>"]],
                         "one request, the sign inside it, never cut into sentences")
        glossscore.segmented("fa", "en", s, [[0, 6], [7, 11], [12, 20]], provider="quickmt", sign="bar")
        self.assertEqual(len(self.asks()), 1, "kept")
        self.assertIsNone(glossscore.segmented("fa", "it", s, [[0, 6]]), "no translator for the pair")

    def test_grown_and_windowed_take_what_a_chunk_added(self):
        self.quickmt("fa", "en")
        s = "asb ra bord be khane"
        cuts = [[0, 6], [7, 11], [12, 20]]
        self.assertEqual(glossscore.grown("fa", "en", s, cuts, provider="quickmt"), ["ASB RA", "BORD", "BE KHANE"])
        self.assertEqual(glossscore.windowed("fa", "en", s, cuts, provider="quickmt", only=[1]), [None, "BORD", None])
        self.assertEqual(glossscore._gained("he went home", "he quickly went home."), "quickly")

    def test_keeps_scores_the_reshaped_against_the_own(self):
        self.quickmt("fa", "en")
        with mock.patch.object(glossscore, "_near_model", lambda g: None):
            alone = glossscore.keeps("fa", "en", "asb ra bord", "asb ra bord", "asb ra bord")
        self.assertEqual(alone, {"ok": None, "margin": 0.0, "near": None}, "the score alone does not tell meaning")

        class Near:
            def __init__(self, v):
                self.v = v

            def near(self, text, others):
                return [self.v for _ in others]
        with mock.patch.object(glossscore, "_near_model", lambda g: Near(0.99)), \
                mock.patch.object(glossscore, "MEANING_MARGIN", 0.5):
            same = glossscore.keeps("fa", "en", "asb ra bord", "asb ra bord", "asb ra bord")
            other = glossscore.keeps("fa", "en", "asb ra bord", "asb ra bord", "sib sib sib")
        self.assertEqual(same, {"ok": True, "margin": 0.0, "near": 0.99})
        self.assertFalse(other["ok"], "near, but the translator finds it far less likely")
        self.assertGreater(other["margin"], 0.5)
        with mock.patch.object(glossscore, "_near_model", lambda g: Near(0.5)):
            far = glossscore.keeps("fa", "en", "asb ra bord", "asb ra bord", "asb ra bord")
        self.assertEqual((far["ok"], far["near"]), (False, 0.5), "the sentence model says it moved away")
        self.assertIsNone(glossscore.keeps("de", "en", "x", "y", "z"), "no translator")

    def test_attribute_gives_a_word_to_the_chunk_whose_leaving_makes_it_fall(self):
        self.quickmt("fa", "en")
        s = "asb ra bord"
        chunks = [[0, 6], [7, 11]]                               # "asb ra" | "bord"
        tr = "bord the asb"
        f = glossscore.falls("fa", "en", s, chunks, tr, provider="quickmt")
        self.assertEqual(f, [[0.0, 1.0], [0.0, 0.0], [1.0, 0.0]], "bord falls without bord, asb without asb ra")
        asks = self.scores()
        self.assertEqual(len(asks), 3, "the sentence and once without each chunk")
        self.assertEqual([a["src"] for a in asks], [["asb", "ra", "bord", "</s>"], ["bord", "</s>"],
                                                    ["asb", "ra", "</s>"]])
        self.assertEqual(glossscore.ASKED["asks"] - self.asks_before, 1, "one ask a sentence")
        plain = mock.patch.multiple(glossscore, ATTRIBUTE_FILLER=None, ATTRIBUTE_RELATIVE=False, UNEXPRESSED_FALL=0.0)
        plain.start()
        self.addCleanup(plain.stop)
        got = glossscore.attribute("fa", "en", s, chunks, tr, provider="quickmt")
        self.assertEqual(got, {"strength": [[0.0, 1.0], [0.0, 0.0], [1.0, 0.0]], "unexpressed": []})
        self.assertEqual(len(self.scores()), 3, "kept: asked once")
        none = glossscore.attribute("fa", "en", s, chunks, "the the", provider="quickmt")
        self.assertEqual(none["unexpressed"], [0, 1], "nothing falls: the translation does not say them")
        with mock.patch.object(glossscore, "ATTRIBUTE_FILLER", "x"), mock.patch.object(glossscore, "ATTRIBUTE_RELATIVE", True):
            glossscore.attribute("fa", "en", s, chunks, tr, provider="quickmt")
        self.assertIn(["x", "bord", "</s>"], [a["src"] for a in self.scores()], "the filler in the chunk's place")
        self.assertIsNone(glossscore.attribute("de", "en", s, chunks, tr), "no translator")
        self.assertIsNone(glossscore.attribute("fa", "en", s, [], tr, provider="quickmt"))

    def test_cuts_groups_units_so_each_chunk_has_a_clean_piece(self):
        self.quickmt("fa", "en")
        s = "asb bord kal"
        units = {"words": [{"i": 0, "at": 0, "len": 3, "word": "asb"}, {"i": 1, "at": 4, "len": 4, "word": "bord"},
                           {"i": 2, "at": 9, "len": 3, "word": "kal"}], "units": []}
        tr = "asb kal bord"
        before = glossscore.ASKED["asks"]
        whole = glossscore.cuts("fa", "en", s, units, tr, provider="quickmt", cost=1.0)
        self.assertEqual(whole["texts"], [s], "one chunk claims everything: clean, hence the length's cost")
        self.assertEqual(glossscore.ASKED["asks"] - before, 1, "every candidate chunk in one ask")
        got = glossscore.cuts("fa", "en", s, units, tr, provider="quickmt", cost=1.0, max_words=2)
        self.assertEqual(got["texts"], ["asb", "bord kal"], "asb bord would claim a run kal sits in: not clean")
        self.assertEqual(got["clean"], [True, True])
        self.assertEqual([tr[a:b] for a, b in got["pieces"]], ["asb", "kal bord"])
        self.assertEqual((got["clean_words"], got["all_words"], got["atoms"]), (3, 3, 3))
        both = glossscore.cuts("fa", "en", s, units, tr, provider=["quickmt", "quickmt"], cost=1.0, max_words=2)
        self.assertEqual((both["texts"], both["pieces"]), (got["texts"], got["pieces"]), "translators that agree")
        self.assertEqual(glossscore.clean_share("fa", "en", s, [[0, 8], [9, 12]], tr, provider="quickmt"),
                         [(False, None), (True, [4, 7])], "the shelf's cut by the same rule")
        held = dict(units, units=[{"layer": "lexical", "pieces": [0, 1]}])
        got = glossscore.cuts("fa", "en", s, held, tr, provider="quickmt", cost=1.0, max_words=2)
        self.assertEqual(got["texts"][0], "asb bord", "a boundary is never inside a unit")
        self.assertEqual(got["clean"][0], False)
        self.assertEqual(got["atoms"], 2)
        self.assertIsNone(glossscore.cuts("de", "en", s, units, tr), "no translator")
        self.assertIsNone(glossscore.cuts("fa", "en", s, units, "", provider="quickmt"))

    def test_strengths_relative_and_the_least_fall(self):
        rows = [[3.0, 1.0, 1.0], [0.4, 0.2, 0.0], [2.0, 2.0, 2.0]]
        got = glossscore.strengths(rows, relative=False, least=1.0, unexpressed_fall=0.0)
        self.assertEqual(got["strength"], [[1.0, 0.3333, 0.3333], [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
        rel = glossscore.strengths(rows, relative=True, least=1.0, unexpressed_fall=0.0)
        self.assertEqual(rel["strength"][0], [1.0, 0.0, 0.0], "against the others' mean")
        self.assertEqual(rel["strength"][2], [0.0, 0.0, 0.0], "a word every removal disturbs is nobody's")
        self.assertEqual(rel["unexpressed"], [1, 2])
        weak = glossscore.strengths([[3.0, 0.0], [0.0, 1.2]], relative=False, least=1.0, unexpressed_fall=2.5)
        self.assertEqual(weak["strength"], [[1.0, 0.0], [0.0, 1.0]], "the strengths stay")
        self.assertEqual(weak["unexpressed"], [1], "too small a fall: the translation does not say it")

    def test_nllb_pieces_carry_their_places(self):
        self.nllb()
        f = glossscore.falls("fa", "en", "asb ra", [[0, 3], [4, 6]], "ra asb", provider="nllb")
        self.assertEqual(f, [[0.0, 1.0], [1.0, 0.0]])
        self.assertTrue(all(a["offset"] == 1 for a in self.scores()), "the target's code left out")

    def test_swap_puts_a_listed_equivalent_where_the_translator_accepts_it(self):
        self.quickmt("fa", "en")
        s = "asb ra bord"
        chunks = [[0, 6], [7, 11]]
        tr = "horse took"                          # the stand-in: a word the source holds is likelier
        with mock.patch.object(glossscore, "_near_model", lambda g: type("N", (), {"near": lambda self, a, b: [0.99]})()), \
                mock.patch.object(glossscore, "forms", lambda gloss, w: [w]), \
                mock.patch.object(glossscore, "UNEXPRESSED_FALL", 0.0):
            got = glossscore.swap("fa", "en", s, tr, chunks, 1, ["bord"], places=[1], provider="quickmt")
            self.assertEqual((got["translation"], got["word"]), ("horse bord", "bord"), "the source's word is likelier")
            self.assertLessEqual(got["margin"], 0)
            none = glossscore.swap("fa", "en", s, "horse bord", chunks, 1, ["zzz"], places=[1], provider="quickmt")
            self.assertEqual(none["accepted"], False)
            self.assertEqual(none["why"], "the translator accepts none")
        far = type("N", (), {"near": lambda self, a, b: [0.5]})()
        with mock.patch.object(glossscore, "_near_model", lambda g: far), \
                mock.patch.object(glossscore, "forms", lambda gloss, w: [w]):
            moved = glossscore.swap("fa", "en", s, tr, chunks, 1, ["bord"], places=[1], provider="quickmt")
        self.assertEqual(moved["why"], "the meaning moved")
        self.assertIsNone(glossscore.swap("de", "en", s, tr, chunks, 1, ["bord"]), "no translator")

    def test_the_worker_refuses_a_malformed_score_ask(self):
        import ct2worker
        import io

        class One:
            def __call__(self, *a):
                return ""
        one = One()
        one.scores = lambda items, sp, tp, eos, per_piece=False: [[0.0, 1] for _ in items]
        with mock.patch.object(ct2worker, "load", lambda spec: one):
            out = io.StringIO()
            ct2worker.serve(io.StringIO("{}\n" + json.dumps({"score": [{"source": 1}]}) + "\n" +
                                        json.dumps({"score": [{"source": "a", "target": "b"}], "eos": "no"}) + "\n" +
                                        json.dumps({"score": [{"source": "a", "target": "b"}]}) + "\n"), out)
        lines = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertFalse(lines[1]["ok"])
        self.assertFalse(lines[2]["ok"])
        self.assertEqual(lines[3], {"ok": True, "scores": [[0.0, 1]]})


if __name__ == "__main__":
    unittest.main()
