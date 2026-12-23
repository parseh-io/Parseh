# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PERSIAN PACK'S ANALYZER PASS, WITH THE REAL ANALYZER (a0.8.7, the tests reworked, P4: the installed tier).

a0.8.5 was released with every Persian build failing, on a computer with the analyzer installed, with the bare word
'at': the pass that keeps the analyzer's choices (wordpack._Builder.choices -> _choices_by_parse) read the place of
every sound "chosen by the sentence", and the spoken ending («خونه تون» xune-tun) is one with no place of its own.
No test could see it: the hermetic ones run with no analyzer, where the pass is never reached, and the pass was
proved with a parse written by hand.  This one runs the path the build runs -- the analyzer's own reading of the
sentence, through wordgen.parse_of, into the pass -- against copies of a real analyzer and a real dictionary.

It needs the parts analysis:fa and dict:fa (tests/parts.py); where they are not filled it is skipped, and says so.
It also proves that it can tell: a0.8.5's own pass, read from git, fails on the same sentences.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PARSEH_TIER = "installed"
PARSEH_PARTS = ("analysis:fa", "dict:fa")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT / "lib")):
    if p not in sys.path:
        sys.path.insert(0, p)
import parts  # noqa: E402

SPOKEN = ("خونه تون", "خانه تون درست", "این خونه تون")
A085 = "a69d1501^"                                   # the commit before a0.8.6 mended the pass


class WithTheRealAnalyzer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parts.need(*PARSEH_PARTS)                       # SkipTest, with the reason and the step, where absent
        import analyzer
        import lookup
        import wordgen
        import wordpack
        lookup._CONNS.__dict__.clear()
        if not analyzer.available("fa"):
            raise AssertionError("analysis:fa is filled, yet the analyzer says it is not available: the copy is "
                                 "broken (python3 tests/parts.py status)")
        cls.analyzer, cls.wordgen, cls.wordpack = analyzer, wordgen, wordpack

    def parse(self, text):
        res = self.analyzer.analyze("fa", text)
        self.assertTrue(res.ok, (text, res))
        return self.wordgen.parse_of(res)

    def test_the_analyzer_reads_each_sentence_and_the_spoken_ending_is_in_its_line(self):
        for text in SPOKEN:
            toks = self.wordgen.sentence_tokens("fa", text, parse=self.parse(text))
            self.assertTrue(any(len(t) > 4 and t[4] and t[4].get("how") == "sentence" and "at" not in t[4]
                                for t in toks), (text, toks))      # the case the build met, with the real parse

    def test_the_pass_the_build_runs_keeps_no_choice_for_a_spoken_ending(self):
        for text in SPOKEN:
            got = self.wordpack._Builder._choices_by_parse("fa", text, self.parse(text))
            for (a, b), c in got.items():
                self.assertTrue(0 <= a < b <= len(text), (text, a, b))
                self.assertTrue(c["sound"], (text, c))
            self.assertFalse(any("تون" in text[a:b] for a, b in got), (text, got))

    def test_a0_8_5_s_own_pass_fails_here_so_this_test_can_tell(self):
        try:
            old = subprocess.run(["git", "-C", str(ROOT), "show", A085 + ":lib/wordpack.py"], capture_output=True,
                                 text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError) as e:
            self.skipTest("a0.8.5's lib/wordpack.py is not in this checkout's history (%s)" % e)
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            path = Path(d) / "wordpack_a085.py"
            path.write_text(old, encoding="utf-8")
            spec = importlib.util.spec_from_file_location("wordpack_a085", str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        failed = []
        for text in SPOKEN:
            try:
                mod._Builder._choices_by_parse("fa", text, self.parse(text))
            except KeyError as e:
                failed.append((text, str(e)))
        self.assertTrue(failed, "a0.8.5's pass did not fail with the real analyzer: this test cannot tell")
        self.assertEqual({why for _, why in failed}, {"'at'"})


if __name__ == "__main__":
    unittest.main()
