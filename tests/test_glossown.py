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


if __name__ == "__main__":
    unittest.main()
