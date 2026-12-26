# SPDX-License-Identifier: GPL-3.0-or-later
"""A word tapped in a Words exercise opens the unit the book's panel reads there (a0.8.7, TODOs/a0.8.7-reuse-2/
REPORT.md 3.1): where neither the pack nor lookup.around gives an entry of several words, look_word asks
lib/lookupunits.py of the sentence and puts its unit first, the word alone under it.

    python3 -m unittest tests.test_words_tap_units

On the pack the REAL builder makes of tests/words_cgloss_fixture.py (its dictionary lists فکر کردن's forms فکر
می‌کنم, کرد, کردم, کردیم and, here, its present stem فکر کن, and کردن's «می‌کنید», as the real one does: «فکر می‌کنید» is no form listed,
so around finds nothing there, as on the real dictionary, and units reads it from the stem):
- the unit first, the word alone under it, its pieces where they stand;
- never the answer: a unit one of whose pieces is the word asked is not offered before the answer;
- only a unit units is SURE of and with its own entry: one carrying `passive_of` (X شدن read from X کردن: «خاموش شد»
  is never خاموش کردن) or `sure: false` is not taken;
- with no analyzer (a device), the same answer.
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_words_cgloss import Built, THINK         # noqa: E402
import lookup                                       # noqa: E402
import lookupunits                                  # noqa: E402
import wordspage                                    # noqa: E402
import wordstore                                    # noqa: E402

S = "شما فکر می‌کنید که او آنجا بود."


class TapUnits(Built):
    def setUp(self):
        super().setUp()
        lookupunits.forget()
        # WHAT UNITS READS ON THE REAL DICTIONARY (lib/glossunits.py, no analyzer): «فکر می‌کنید» from فکر کردن's
        # stems (فکر کن "present stem"), which around, looking a run up as one form, does not find there.  The
        # fixture's dictionary lists four whole forms and no stems, so the reading is given as units gave it
        # (TODOs/a0.8.7-reuse-2/raw/out/c1: entry_of True, around []); its pieces' entries are the fixture's
        self.unit = {"span": [4, 15], "pieces": [[4, 7], [8, 15]], "kind": "compound-verb", "lemma": THINK,
                     "entry": {"dict": "bilingual", "id": 137, "headword": THINK}, "checked": "dictionary",
                     "words": ["فکر", "می\u200cکنید"], "sure": True, "source": "dictionary", "certainty": "form"}
        p = mock.patch.object(lookupunits, "_units", side_effect=lambda code, s, v, r: [dict(self.unit)] if s == S else [])
        p.start()
        self.addCleanup(p.stop)

    def look(self, text, sentence=S, **kw):
        return wordspage.look_word("fa", "en", text, sentence=sentence, at=sentence.index(text), **kw)

    def test_around_finds_nothing_here(self):
        """The case 3.1 counts: the dictionary's neighbours miss «فکر می‌کنید» (no such form listed)."""
        self.assertEqual(lookup.around("fa", S, S.index("فکر"), 3), [])

    def test_the_unit_first_then_the_word_alone(self):
        for piece in ("فکر", "می‌کنید"):
            d = self.look(piece, closed="")
            self.assertEqual(d["state"], "ok", d)
            self.assertEqual([e["head"] for e in d["entries"]][:1], [THINK], (piece, d))
            self.assertEqual(d["entries"][0]["pieces"], [[S.index("فکر"), 3], [S.index("می‌کنید"), 7]], d)
            if piece == "فکر":                      # (the fixture's pack has no entry of «می‌کنید» alone)
                self.assertEqual([e["head"] for e in d["alone"]], ["فکر"], d)
            self.assertNotIn(THINK, [e["head"] for e in d["alone"]], d)
            self.assertEqual(d["also"], [])

    def test_never_the_answer(self):
        """A unit one of whose pieces is the word asked: not before the answer (asks_closed, as around's)."""
        c = wordstore._open_pack("fa", "en")
        fekr = wordstore._pack_key(c, "فکر", "fa")
        c.close()
        d = self.look("می‌کنید", closed=fekr)
        every = [e["head"] for e in d["entries"] + d["alone"]] + [a["entry"]["head"] for a in d["also"]]
        self.assertNotIn(THINK, every, d)

    def test_only_a_sure_unit_with_its_own_entry(self):
        unit = dict(self.unit)
        for bad in ({"sure": False}, {"entry": None, "passive_of": {"headword": THINK, "dict": "bilingual"}},
                    {"kind": "name"}):
            with mock.patch.object(lookupunits, "_units", return_value=[dict(unit, **bad)]):
                lookupunits.forget()
                self.assertEqual(wordspage._units_here("fa", S, 4, 3), [], bad)
                d = self.look("فکر", closed="")
                self.assertNotIn(THINK, [e["head"] for e in d["entries"]], (bad, d))
        with mock.patch.object(lookupunits, "_units", return_value=[unit]):
            self.assertEqual(len(wordspage._units_here("fa", S, 4, 3)), 1)

    def test_with_no_analyzer(self):
        """A device: no analyzer installed.  look_word asks units as the panel does, which reads the dictionary alone
        (lookupunits._analysis_for gives None), and the unit stands first."""
        import analyzer
        calls = []
        real = lookupunits._units.__wrapped__ if hasattr(lookupunits._units, "__wrapped__") else None
        self.assertIsNone(real)
        with mock.patch.object(analyzer, "available", return_value=False), \
                mock.patch.object(analyzer, "analyze", side_effect=AssertionError("no analyzer on a device")):
            self.assertIsNone(lookupunits._analysis_for("fa", S))
            d = self.look("فکر", closed="")
            calls.append(d)
        self.assertEqual([e["head"] for e in d["entries"]][:1], [THINK], d)

    def test_a_sentence_with_no_unit_is_as_before(self):
        s = "او دیروز آنجا بود."
        d = self.look("آنجا", sentence=s, closed="")
        self.assertEqual(d["also"], [])
        self.assertFalse(any(len(e["head"].split()) > 1 for e in d["entries"]), d)


class WordsOwnEntryUnderAlso(Built):
    """3.9 (TODOs/a0.8.7-reuse-2/REPORT.md): «شده» in «… بهتر شده است.» answered {"state": "none", "also": [{"with":
    "است", "entry": شدن}]}: around's entry of several words with the word's OWN headword (a verb group) went under
    `also`, and the word alone, of the same headword, was taken out of `alone` for it -- the page then said "Neither the
    practice pack nor the dictionary knows this word" (lib/words.js drawCloud: no entries).  The word's own entry
    is the answer."""

    def test_the_words_own_entry_is_the_answer(self):
        c = lookup._conn("fa")
        take = [h for h in lookup._hits_for(c, "گرفتن") if h["headword"] == "گرفتن"][0]
        s = "او آن را گرفتم است."
        at = s.index("گرفتم")
        group = [{"head": "گرفتن", "pos": "verb", "hit": dict(take), "pieces": [[at, 5], [s.index("است"), 3]],
                  "words": ["گرفتم", "است"]}]
        with mock.patch.object(lookup, "around", return_value=group):
            d = wordspage.look_word("fa", "en", "گرفتم", sentence=s, at=at, read=True, closed="")
        self.assertEqual(d["state"], "ok", d)
        self.assertEqual([e["head"] for e in d["entries"]], ["گرفتن"], d)
        self.assertEqual(d["also"], [], d)


if __name__ == "__main__":
    unittest.main()
