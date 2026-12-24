#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The chunk said on its own by the translator (a0.8.7 lane `own`): the translators' door for several answers and a
forced beginning (lib/ct2worker.py "hypotheses", "prefix_text"; ct2translate.translate_n; the providers'
translate_n), and lib/glossown.py.

    python3 -m unittest discover -s tests -p test_glossown.py

The worker runs for real as a child process with tests/test_ct2translators.py's STAND-IN RUNTIME, whose
translate_batch is given scores and several answers here: the k-th answer is the first with "ALTk" after it, its
score -k / 10 (the first's last piece replaced by "ALTk", so it is no copy of the sentence), so a test sees which answer came back in which order.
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
import glossown                                                 # noqa: E402
import translators                                              # noqa: E402

MANY = '''

class _RS:
    def __init__(self, hyps, scores): self.hypotheses, self.scores = hyps, scores


_one_batch = Translator.translate_batch


def _many_batch(self, batch, target_prefix=None, beam_size=1, num_hypotheses=1, max_decoding_length=256,
                no_repeat_ngram_size=0, disable_unk=False, max_batch_size=0, return_scores=False):
    got = _one_batch(self, batch, target_prefix=target_prefix, beam_size=beam_size, num_hypotheses=1,
                     max_decoding_length=max_decoding_length, no_repeat_ngram_size=no_repeat_ngram_size,
                     disable_unk=disable_unk, max_batch_size=max_batch_size)
    with open(os.path.join(os.environ["STAND_IN_LOG"], "many"), "a") as f:
        f.write(json.dumps({"beam": beam_size, "n": num_hypotheses, "scores": return_scores,
                            "prefix": target_prefix}) + "\\n")
    out = []
    for r in got:
        first = r.hypotheses[0]
        hyps = [first] + [first[:-1] + ["ALT%d" % k] for k in range(1, num_hypotheses)]
        out.append(_RS(hyps, [-k / 10 for k in range(num_hypotheses)]))
    return out


Translator.translate_batch = _many_batch
'''


class Door(T.Tree):
    def setUp(self):
        super().setUp()
        cs = self.runtime / "ctranslate2.py"
        cs.write_text(cs.read_text(encoding="utf-8") + MANY, encoding="utf-8")

    def many(self):
        try:
            return [json.loads(x) for x in (self.log / "many").read_text().splitlines()]
        except OSError:
            return []

    def test_several_answers_in_the_beam_s_order_with_their_scores(self):
        self.quickmt("de", "en")
        got = translators.get("quickmt").translate_n("de", "en", ["guten tag"], 3)
        self.assertEqual(got, [[("GUTEN TAG", 0.0), ("GUTEN ALT1", -0.1), ("GUTEN ALT2", -0.2)]])
        ask = self.many()[-1]
        self.assertTrue(ask["scores"])
        self.assertEqual(ask["beam"], max(ct2translate.BEAM_SIZE, 3), "the door's beam, or wider for more answers")
        self.assertEqual(ask["n"], ask["beam"], "the whole beam asked, its first n given back")

    def test_a_forced_beginning_is_the_target_s_pieces_and_is_taken_off_the_answer(self):
        self.nllb()
        got = translators.get("nllb").translate_n("de", "en", ["guten tag"], 2, prefixes=["good"])
        self.assertEqual(got[0][0][0], "GUTEN TAG", "the answer is what follows the forced beginning")
        ask = self.many()[-1]
        self.assertEqual(ask["prefix"], [["eng_Latn", "good"]], "NLLB's code first, then the beginning's pieces")

    def test_no_beginning_and_one_answer_is_the_door_as_it_was(self):
        self.quickmt("de", "en")
        one = translators.translate("quickmt", "de", "en", ["guten tag"])
        n1 = translators.get("quickmt").translate_n("de", "en", ["guten tag"], 1)
        self.assertEqual(n1[0][0][0], one[0])

    def test_the_worker_refuses_a_malformed_ask(self):
        import ct2worker
        import io
        spec = json.dumps({"folder": "/nowhere"})
        out = io.StringIO()
        ct2worker.serve(io.StringIO(spec + "\n"), out)
        self.assertFalse(json.loads(out.getvalue().splitlines()[0])["ok"])
        self.quickmt("de", "en")
        with self.assertRaises(RuntimeError):
            ct2translate.translate_n(getattr(__import__("getquickmt"), "folder")("de", "en"), "pieces",
                                     1, "quickmt", ["a"], n=99)
        with self.assertRaises(RuntimeError):
            ct2translate.translate_n(getattr(__import__("getquickmt"), "folder")("de", "en"), "pieces",
                                     1, "quickmt", ["a", "b"], n=2, prefixes=["x"])



class Asks(unittest.TestCase):
    S = "Hasan'la Dadaruh, dere kenarına inmişlerdi."
    C = ["Hasan'la Dadaruh,", "dere kenarına", "inmişlerdi."]

    def test_every_way_s_source_and_beginning(self):
        q = glossown.asks(self.S, self.C, 1)
        self.assertEqual(q["alone"], ("dere kenarına", None))
        self.assertEqual(q["mark"], ("Hasan'la Dadaruh, [dere kenarına] inmişlerdi.", None))
        self.assertEqual(q["sentfp"], ("Hasan'la Dadaruh, dere kenarına", "Hasan'la Dadaruh,"))
        self.assertEqual(q["clausefp"], ("dere kenarına", None), "the clause starts after the comma: asked alone")
        q = glossown.asks(self.S, self.C, 2)
        self.assertEqual(q["clausefp"], ("dere kenarına inmişlerdi.", "dere kenarına"))
        self.assertEqual(q["sentfp"], (self.S, "Hasan'la Dadaruh, dere kenarına"))

    def test_the_first_chunk_has_no_beginning(self):
        q = glossown.asks(self.S, self.C, 0)
        self.assertEqual(q["sentfp"], ("Hasan'la Dadaruh,", None))

    def test_spans_given_as_spans_or_texts(self):
        self.assertEqual(glossown.spans(self.S, self.C), glossown.spans(self.S, glossown.spans(self.S, self.C)))
        with self.assertRaises(ValueError):
            glossown.spans(self.S, ["nowhere"])

    def test_the_marks_come_back_once_each_or_nothing(self):
        self.assertEqual(glossown.unmark("Hasan and Dadaruh [to the creek] went down."), "to the creek")
        self.assertIsNone(glossown.unmark("Hasan and Dadaruh to the creek went down."))
        self.assertIsNone(glossown.unmark("[a] [b]"))
        self.assertIsNone(glossown.unmark("] wrong way ["))
        self.assertIsNone(glossown.unmark("x [ ] y"), "nothing between the signs")


class Agree(unittest.TestCase):
    def test_content_words_on_their_first_letters_small_words_not_counted(self):
        small = {"the", "of", "to", "a"}
        self.assertEqual(glossown.agree("to the creek", "the creeks", small), 1.0)
        self.assertEqual(glossown.agree("the order", "the task", small), 0.0)
        self.assertAlmostEqual(glossown.agree("which he began to take off", "who he immediately began to take off",
                                              {"he", "to", "who", "which"}), 0.8571, places=3)
        self.assertIsNone(glossown.agree("anything", "of the", small), "a share of small words says nothing")


class Guards(unittest.TestCase):
    def test_the_share_s_person_is_kept(self):
        self.assertEqual(glossown.agreement("en", "he asked.", ["said I asked."]), 0.0)
        self.assertGreater(glossown.agreement("en", "I said and asked.", ["said I asked."]), 0.5)
        self.assertIsNotNone(glossown.agreement("en", "asked.", ["said I asked."]), "no subject said: no clash")

    def test_into_english_a_pick_keeps_most_of_the_share(self):
        self.assertEqual(glossown.agreement("en", "B.", ["B. noticed"]), 0.0)
        self.assertGreater(glossown.agreement("en", "B. noticed", ["B. noticed"]), 0.5)
        self.assertEqual(glossown.AGREE_COVER, {"en": 0.75})

    def test_a_gloss_language_without_the_data_keeps_f1(self):
        self.assertEqual(glossown.agreement("tr", "kapı", ["kapı açtı"]), glossown.agree("kapı", "kapı açtı"))


class Module(Door):
    def setUp(self):
        super().setUp()
        self.lex = self.tmp / "lexicon"
        self.lex.mkdir()
        self.more = [mock.patch.object(glosslexicon, "LEXICON_DIR", str(self.lex))]
        for p in self.more:
            p.start()
        glossown.close_all()

    def tearDown(self):
        glossown.close_all()
        for p in reversed(self.more):
            p.stop()
        super().tearDown()

    def test_off_by_default_and_then_nothing_is_asked(self):
        self.assertFalse(glossown.RULE_OWN)
        self.quickmt("tr", "en")
        self.assertIsNone(glossown.candidates("tr", "en", Asks.S, Asks.C, 1))
        self.assertEqual(self.asks(), [])

    def test_no_translator_here_is_none(self):
        self.assertIsNone(glossown.candidates("tr", "en", Asks.S, Asks.C, 1, force=True))

    def test_every_way_asked_kept_and_asked_once(self):
        self.quickmt("tr", "en")
        got = glossown.candidates("tr", "en", Asks.S, Asks.C, 2, force=True)
        ways = {c["way"] for c in got["candidates"]}
        self.assertTrue({"alone", "sentfp", "clausefp"} <= ways, ways)
        first = [c for c in got["candidates"] if c["way"] == "alone"]
        self.assertEqual([c["rank"] for c in first], list(range(glossown.HYPOTHESES)))
        sent = [c for c in got["candidates"] if c["way"] == "sentfp"][0]
        forced = [a["prefix"][0] for a in self.many() if a["prefix"]]
        self.assertIn(["HASAN'LA", "DADARUH,", "DERE", "KENARINA"], forced, "sentfp: the beginning's translation")
        self.assertIn(["DERE", "KENARINA"], forced, "clausefp: the clause's beginning's translation")
        self.assertEqual(sent["text"], Asks.S.upper().replace("I", "I"),
                         "what the stand-in says after the forced beginning, the beginning taken off")
        self.assertTrue(all(c["by"] == "quickmt" for c in got["candidates"]))
        n = len(self.many())
        glossown.candidates("tr", "en", Asks.S, Asks.C, 2, force=True)
        self.assertEqual(len(self.many()), n, "kept: asked once")
        self.assertTrue(os.path.isfile(glossown.path_for("tr", "en")))

    def test_a_chunk_without_words_is_not_asked(self):
        self.quickmt("fr", "en")
        S, C = "Il dit : « Oui » .", ["Il dit :", "« Oui", "» ."]
        self.assertIsNone(glossown.candidates("fr", "en", S, C, 2, force=True))
        self.assertEqual(self.many(), [], "nothing asked: a translator asked about «»» alone invents a sentence")

    def test_a_pair_measured_to_ask_no_way_is_not_asked(self):
        self.quickmt("tr", "en")
        with mock.patch.dict(glossown.WAYS_BY_PAIR, {("tr", "en"): ()}):
            self.assertIsNone(glossown.candidates("tr", "en", Asks.S, Asks.C, 2, force=True))
        self.assertEqual(self.asks(), [])

    def test_the_measured_order_is_data_and_every_pair_in_it_is_a_known_way(self):
        for (a, b), ways in glossown.WAYS_BY_PAIR.items():
            self.assertTrue(set(ways) <= set(glossown.WAYS), (a, b, ways))
        self.assertEqual(glossown.ways_for("xx", "yy"), glossown.DEFAULT_WAYS)

    def test_in_place_is_scored_only_when_asked(self):
        self.quickmt("tr", "en")
        tr = "Hasan and Dadaruh INMIŞLERDI. down"
        with mock.patch.object(glossown, "_in_place", side_effect=AssertionError("scored")) as ip:
            got = glossown.candidates("tr", "en", Asks.S, Asks.C, 2, translations={"quickmt": tr},
                                      shares={"quickmt": [18, 29]}, force=True)
            self.assertFalse(ip.called)
            self.assertTrue(all(c["in_place"] is None for c in got["candidates"]))
        self.assertFalse(glossown.IN_PLACE, "measured: the score in place does not choose better (hand-over)")

    def test_own_the_seam_call_english_as_the_text_only(self):
        self.quickmt("en", "tr")
        S = "The old man opened the door slowly."
        s, e = S.index("opened the door"), S.index("opened the door") + len("opened the door")
        self.assertIsNone(glossown.own("en", "tr", S, [s, e], None, {"quickmt": "x"}, []), "off by default")
        with mock.patch.object(glossown, "RULE_OWN", True):
            got = glossown.own("en", "tr", S, [s, e], {"provider": "quickmt", "unexpressed": True},
                               {"quickmt": "YASLI ADAM KAPIYI YAVAŞÇA AÇTI."}, [])
            self.assertIsNotNone(got)
            self.assertIsInstance(got["line"], str)
            self.assertIn(got["way"], glossown.WAYS)
            self.assertTrue(0.0 <= got["strength"] <= 1.0)
            self.assertIn("candidates", got)
        self.quickmt("tr", "en")
        with mock.patch.object(glossown, "RULE_OWN", True):
            self.assertIsNone(glossown.own("tr", "en", Asks.S, glossown.spans(Asks.S, Asks.C)[1], None,
                                           {"quickmt": "x"}, []), "into English: measured worse than lane A's share")

    def test_own_finds_the_proposals_share_in_its_translation(self):
        self.assertEqual(glossown.share_of({"provider": "quickmt", "text": "kapıyı açtı"},
                                           {"quickmt": "Yaşlı adam kapıyı açtı."}), {"quickmt": [11, 22]})
        self.assertEqual(glossown.share_of({"provider": "quickmt", "unexpressed": True, "text": ""},
                                           {"quickmt": "Yaşlı adam."}), {})

    def test_own_pieces_keep_the_clause(self):
        S = "He came in, sat down and slowly opened the door."
        s = S.index("slowly")
        pieces, j = glossown.pieces(S, [s, len(S)])
        self.assertEqual(glossown.clause_start(S, glossown.spans(S, pieces), j), S.index("sat"))

    def test_else_alone_where_the_pair_measured_it(self):
        cands = [{"text": "x", "way": "mark", "by": "q", "rank": 0, "agree": 0.0, "consensus": 0},
                 {"text": "y", "way": "alone", "by": "q", "rank": 0, "agree": 0.1, "consensus": 0}]
        self.assertEqual(glossown.choose("en", "de", cands)[0], None)
        k, why = glossown.choose("en", "fa", cands)
        self.assertEqual(k, 1)
        self.assertIn("alone", why)
        self.assertEqual(glossown.ELSE_ALONE, {("en", "fa"), ("en", "tr")})

    def test_evidence_agree_with_the_share(self):
        self.quickmt("tr", "en")
        tr = "Hasan and Dadaruh INMIŞLERDI. down"
        got = glossown.candidates("tr", "en", Asks.S, Asks.C, 2, translations={"quickmt": tr},
                                  shares={"quickmt": [18, 29]}, force=True)
        alone0 = [c for c in got["candidates"] if c["way"] == "alone" and c["rank"] == 0][0]
        self.assertEqual(alone0["agree"], 1.0)
        self.assertEqual(alone0["evidence"]["share"], {"quickmt": "INMIŞLERDI."})
        self.assertIn("pick", got)
        self.assertIn("why", got)


if __name__ == "__main__":
    unittest.main()
