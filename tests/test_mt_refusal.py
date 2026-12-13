#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A TRANSLATOR THAT REFUSES FOR MEMORY, ON THE SERVER'S SIDE (a0.8.4,
TODOs/PROMPT-a0.8.4-translator-refusal-in-the-reader.md).

    python3 -m unittest discover -s tests -p test_mt_refusal.py

  * the memory rule (lib/ct2translate.py): its refusal carries, beside its sentence (whose words are unchanged), the
    facts a page acts on -- kind "memory", what it needs with the margin, what is free -- and the other refusals say
    their kind; POST /mt/api/translate hands those facts to the page (serve.py);
  * the Mac check's switch: with mt/memory-rule-off.txt the rule says in the log what it would have refused, loads
    the model all the same, and says how long the load and the first answer took; without it, refused as before;
  * the job between computers (lib/syncjobs.py `translate`): a computer that refuses for memory says it in the rule's
    words, naming itself, since the asker reads it on another device.

The pages' side is tests/mt_refusal.mjs.  No network: nothing here fetches.
"""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_ct2translators import Tree             # noqa: E402  (mt/ and the stand-in runtime in a temporary tree)
import ct2translate                              # noqa: E402
import getnllb                                   # noqa: E402
import translators                               # noqa: E402

SHORT = os.path.join(HERE, "fixtures", "translators", "shortline.py")
GB = 1_000_000_000


class Rule(Tree):
    def test_a_refusal_for_memory_says_its_facts_beside_its_sentence(self):
        self.nllb()
        self.free[0] = 1 * GB
        with self.assertRaises(ct2translate.Refused) as e:
            translators.translate("nllb", "fa", "en", ["salam"])
        self.assertEqual(str(e.exception),
                         "NLLB-200 needs about 2.9 GB of memory while it works, and this computer has 1.0 GB free "
                         "now. Close a program or two and ask again, or use another translator for this pair.")
        self.assertEqual(e.exception.facts, {"kind": "memory", "need": getnllb.MEMORY + ct2translate.MEMORY_MARGIN,
                                             "free": 1 * GB})
        self.assertEqual(self.loads(), [])
        # the sentence alone, as every caller before a0.8.4 asked it
        self.assertEqual(ct2translate.memory_refusal(getnllb.MEMORY, "NLLB-200"), str(e.exception))
        self.free[0] = 64 * GB
        self.assertIsNone(ct2translate.memory_check(getnllb.MEMORY, "NLLB-200"))
        self.assertEqual(ct2translate.memory_refusal(getnllb.MEMORY, "NLLB-200"), "")

    def test_the_other_refusals_say_their_kind(self):
        self.nllb()
        with mock.patch.object(ct2translate, "runtime_path", lambda: None):
            with self.assertRaises(ct2translate.Refused) as e:
                translators.translate("nllb", "fa", "en", ["salam"])
        self.assertEqual(e.exception.facts, {"kind": "program"})
        with mock.patch.object(ct2translate, "app_mode", lambda: True):
            with self.assertRaises(ct2translate.Refused) as e:
                ct2translate.translate(getnllb.folder(), "tokenizer", getnllb.MEMORY, "NLLB-200", ["salam"])
        self.assertEqual(e.exception.facts, {"kind": "app"})

    def test_the_sentence_names_another_computer(self):
        self.assertEqual(ct2translate.memory_sentence("NLLB-200", 2_856_000_000, 1_800_000_000, where="bruno-mac"),
                         "On bruno-mac, NLLB-200 needs about 2.9 GB of memory while it works, and bruno-mac has 1.8 GB "
                         "free now. Close a program or two there and ask again, or use another translator for this "
                         "pair.")

    def test_the_mac_check_s_switch_loads_all_the_same_and_says_so(self):
        self.nllb()
        self.free[0] = 1 * GB
        switch = self.mt / ct2translate.TRY_ANYWAY
        switch.write_text("", encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            out = translators.translate("nllb", "fa", "en", ["salam"])
        self.assertEqual(len(out), 1)
        self.assertEqual(len(self.loads()), 1, "the model loaded")
        said = err.getvalue()
        self.assertIn("[translators] the memory rule is set aside (memory-rule-off.txt in mt/): it would have said: "
                      "NLLB-200 needs about 2.9 GB of memory while it works, and this computer has 1.0 GB free now.",
                      said)
        self.assertRegex(said, r"\[translators\] NLLB-200 loaded in \d+\.\d s with the memory rule set aside; its "
                               r"first answer \(1 sentence\) took \d+\.\d s more: answered")
        # the switch removed: refused again, once the worker is let go
        switch.unlink()
        ct2translate.stop()
        with self.assertRaises(ct2translate.Refused):
            translators.translate("nllb", "fa", "en", ["salam"])
        self.assertEqual(len(self.loads()), 1)

    def test_the_switch_is_offered_on_no_page(self):
        repo = os.path.dirname(HERE)
        for top, _dirs, names in os.walk(os.path.join(repo, "lib")):
            for n in names:
                if n.endswith((".js", ".css", ".html")) or (n.endswith(".py") and n != "ct2translate.py"):
                    with io.open(os.path.join(top, n), encoding="utf-8", errors="replace") as fh:
                        self.assertNotIn("memory-rule-off", fh.read(), n)


class Server(Tree):
    """POST /mt/api/translate: the refusal's facts beside its sentence, for the page (lib/mt.js failure)."""

    def test_the_seam_s_answer_carries_the_facts(self):
        text = io.open(os.path.join(os.path.dirname(HERE), "serve.py"), encoding="utf-8").read()
        at = text.index('if what == "translate":')
        part = text[at:at + 1600]
        self.assertIn('getattr(e, "facts", None)', part)
        self.assertIn('"refusal"', part)


try:
    from test_words_after import Base             # noqa: E402  (two installs, the fake transport)
    import syncjobs as J                          # noqa: E402
except Exception:                                 # noqa: BLE001
    Base = None

if Base is not None:
    class Job(Base):
        """A computer that refuses a sentence for memory, asked by another device."""

        def setUp(self):
            super().setUp()
            os.environ["PARSEH_TRANSLATORS"] = SHORT
            self.patch = mock.patch.object(ct2translate, "free_memory", lambda: 1 * GB)
            self.patch.start()

        def tearDown(self):
            self.patch.stop()
            super().tearDown()

        def test_the_refusal_names_the_computer_it_ran_on(self):
            jid = self.ask()
            self.step(self.B)
            self.step(self.B)
            v = self.state(self.B, jid)
            self.assertEqual(v["state"], "failed", v)
            self.assertEqual(v["reason"],
                             "On A, The made-up translator that needs much memory needs about 2.9 GB of memory while "
                             "it works, and A has 1.0 GB free now. Close a program or two there and ask again, or use "
                             "another translator for this pair.")


if __name__ == "__main__":
    unittest.main()
