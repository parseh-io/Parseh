# SPDX-License-Identifier: GPL-3.0-or-later
"""A meaning is earned, near meanings are one unit, and the pack keeps the dictionary's entries (a0.8.5, the meanings
brief, Part 1: lib/wordsense.py, lib/wordpack.py, lib/wordgen.py, lib/wordstore.py; docs/words.md "Translations the
pack does not trust" and "Units and keys").

    python3 -m unittest tests.test_words_meanings

The cases are the owner's (عده "Number, woman") and the brief's examples, made here: the sentences and lines are
fixtures, nothing is downloaded and no real corpus is read.
"""
import json
import os
import sqlite3
import sys
import unittest
from datetime import timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
from test_wordpack import FA, Tree                    # noqa: E402
from test_wordstore import T0, Base                   # noqa: E402
import wordgen                                        # noqa: E402
import wordpack                                       # noqa: E402
import wordsense as ws                                # noqa: E402
import wordstore                                      # noqa: E402

BACKGROUND = (["The weather is nice today.", "My brother works in a big city.", "We eat pasta at lunch.",
               "The train leaves at eight.", "She reads a book every evening.", "They bought a new car.",
               "I like music very much.", "He is very tired tonight."] * 5)


def index(texts=BACKGROUND):
    gx = ws.GlossIndex("en")
    for t in texts:
        gx.add(t)
    return gx


def names(line):
    return ws.line_names(line, index(), several=True)[0]


class Lines(unittest.TestCase):
    """A: a line names its glosses, and of an explanation only its head."""

    def test_no_word_out_of_an_explanation(self):
        self.assertEqual(names("Having small or invisible breasts and/or buttocks."), [])
        self.assertEqual(names("not having eaten since having awoken"), [])
        self.assertNotIn("seven", names("Dastgāh-e Šur, one of the seven dastgahs of Persian Music."))
        self.assertEqual(names("a person who is guilty of a major crime, notably breaking the law"), [])
        self.assertNotIn("woman", names("waiting period upon a woman after her marriage has ended until she can "
                                        "remarry"))

    def test_the_head_of_an_explanation_and_the_glosses(self):
        gx = index()
        self.assertEqual(names("mat woven of rushes, palm-leaves, etc.")[0], gx.fold("mat"))
        got, _w, kinds, spelled = ws.line_names("waiting period upon a woman after her marriage has ended", gx)
        self.assertEqual((got, kinds[got[0]], spelled[got[0]]), (["wait period"], "head", "waiting period"))
        self.assertEqual(names("fountain pen"), ["fountain", "pen"])
        got, _w, kinds, spelled = ws.line_names("number (of people)", gx, several=True)
        self.assertEqual((got, kinds["number"], spelled["number"]), (["number"], "gloss", "number (of people)"))
        self.assertEqual(ws.line_names("number (of people)", gx)[3]["number"], "number")
        self.assertEqual(names("to be pleasing to"), ["be", gx.fold("pleasing")])

    def test_no_synonym_of_an_explanation(self):
        gx = index()
        syn = {"mat": ["rug"], gx.fold("rushes"): ["reed"]}
        _n, wide, _k, _s = ws.line_names("mat woven of rushes", gx, syn)
        self.assertNotIn("reed", wide)
        _n, wide, _k, _s = ws.line_names("mat", gx, syn)
        self.assertIn("rug", wide)


# عده: "number (of people)", and an explanation; one sentence holds "woman", one holds "Number One" (شماره's)
EDDE_SENSES = [(0, "number (of people)"),
               (1, "waiting period upon a woman after her marriage has ended until she can remarry")]
EDDE_WOMAN = "Several people listening to a woman in a office or classroom"
EDDE_NUMBER = "They've done in Number One, I've heard"


class Find(unittest.TestCase):
    def test_edde_is_no_woman(self):
        gx = index(BACKGROUND + [EDDE_WOMAN, EDDE_NUMBER])
        trs = ws.find([EDDE_WOMAN, EDDE_NUMBER, "Some of them came.", "Some went home."], gx, EDDE_SENSES)
        self.assertNotIn("woman", [t.trans for t in trs])

    def test_a_meaning_found_elsewhere_in_an_aligned_sentence_is_another_words(self):
        # B: the alignment gives عده "done" in the Number One sentence: "number" is شماره's
        gx = index(BACKGROUND + [EDDE_NUMBER] * 3)
        aligned = {EDDE_NUMBER: ({gx.fold("done")}, set(), {gx.fold("done"): "done"})}
        trs = ws.find([EDDE_NUMBER], gx, EDDE_SENSES, aligned=aligned)
        self.assertNotIn("number", [t.trans for t in trs])
        num = ws.Translation("number", 0)
        self.assertEqual(ws.assign(EDDE_NUMBER, [num], gx, aligned[EDDE_NUMBER]), ("", ""))

    def test_meanings_from_a_translation_table_are_found_anywhere_as_before(self):
        # B holds where the lines are the gloss language's own (fa-en, tr-en); a table's or a bridge's words (en-it,
        # fa-it) are found in the whole sentence: read on en-it, B left out three right meanings for each wrong one
        gx = index(BACKGROUND + [EDDE_NUMBER] * 3)
        aligned = {EDDE_NUMBER: ({gx.fold("done")}, set(), {gx.fold("done"): "done"})}
        trs = ws.find([EDDE_NUMBER], gx, EDDE_SENSES, aligned=aligned, at_word=False)
        self.assertIn("number", [t.trans for t in trs])
        num = [t for t in trs if t.trans == "number"][0]
        self.assertTrue(num.whole)
        self.assertEqual(ws.assign(EDDE_NUMBER, [num], gx, aligned[EDDE_NUMBER]), ("number", "Number"))
        cands = [{"dst": "a", "trans": "first"}, {"dst": EDDE_NUMBER, "trans": "number"}]
        first = ws.Translation("first", 0)
        self.assertEqual(ws.one_sentence(cands, [first, num], lambda s: aligned.get(s["dst"])), [first, num])

    def test_a_sentence_the_alignment_says_nothing_of_is_sorted_as_before(self):
        gx = index(BACKGROUND + [EDDE_NUMBER])
        trs = ws.find([EDDE_NUMBER], gx, EDDE_SENSES)
        self.assertEqual([t.trans for t in trs], ["number"])
        self.assertEqual(ws.assign(EDDE_NUMBER, trs, gx), ("number", "Number"))

    def test_a_phrase_of_the_line_written_whole_still_counts(self):
        gx = index()
        dst = "I lost my old fountain pen yesterday."
        aligned = {dst: ({"pen"}, set(), {"pen": "pen"})}
        trs = ws.find([dst], gx, [(0, "fountain pen")], aligned=aligned)
        self.assertEqual([t.trans for t in trs], ["fountain pen"])
        self.assertEqual(ws.assign(dst, trs, gx, aligned[dst]), ("fountain pen", "fountain pen"))


class OneSentence(unittest.TestCase):
    """C: a second meaning on one sentence stays only as a gloss aligned to the word."""

    def cands(self):
        return [{"dst": "a", "trans": "first"}, {"dst": "b", "trans": "first"}, {"dst": "c", "trans": "second"}]

    def test_kept_and_dropped(self):
        first, second = ws.Translation("first", 0), ws.Translation("second", 1)
        al = {"c": ({"second"}, set(), {})}
        cands = self.cands()
        self.assertEqual(ws.one_sentence(cands, [first, second], lambda s: al.get(s["dst"])), [first, second])
        # an explanation's head on one sentence: dropped, the sentence unsorted
        head = ws.Translation("second", 1, kind="head")
        cands = self.cands()
        self.assertEqual(ws.one_sentence(cands, [first, head], lambda s: al.get(s["dst"])), [first])
        self.assertEqual(cands[2]["trans"], "")
        # a gloss the alignment puts elsewhere (at another word): dropped
        cands = self.cands()
        elsewhere = {"c": ({"other"}, set(), {})}
        self.assertEqual(ws.one_sentence(cands, [first, second], lambda s: elsewhere.get(s["dst"])), [first])
        # a sentence the alignment says nothing about (most of a big pair's are never aligned): kept as today (B)
        cands = self.cands()
        self.assertEqual(ws.one_sentence(cands, [first, second], lambda s: None), [first, second])
        self.assertEqual(cands[2]["trans"], "second")
        # ... but a meaning that is not a gloss of the dictionary still needs the alignment's word
        cands = self.cands()
        self.assertEqual(ws.one_sentence(cands, [first, ws.Translation("second", 1, kind="head")], lambda s: None),
                         [first])
        # a meaning only the sentences give: dropped; the first is never touched
        cands = self.cands()
        corp = ws.Translation("second")
        self.assertEqual(ws.one_sentence(cands, [first, corp], lambda s: al.get(s["dst"])), [first])


class Shown(unittest.TestCase):
    """D: the dictionary's spelling; a meaning only the sentences name in lower case."""

    def test_number_of_people(self):
        gx = index(BACKGROUND + [EDDE_NUMBER])
        trs = ws.find([EDDE_NUMBER], gx, EDDE_SENSES)
        ws.shown_forms([ws.assign(EDDE_NUMBER, trs, gx)], trs, gx)
        ws.dictionary_spelling(trs, several=True)
        self.assertEqual(trs[0].shown, "number (of people)")

    def test_a_meaning_only_the_sentences_name_is_lower_case(self):
        gx = index()
        t = ws.Translation("number")
        ws.shown_forms([("number", "Number")], [t], gx)
        self.assertEqual(t.shown, "number")


def meaning(trans, entry, line, text, gx):
    return ws.Meaning(trans, entry, line, ws.line_keys(text, gx), text)


class Units(unittest.TestCase):
    """E: near meanings are one unit, far ones two, whatever their counts."""

    def test_adad_is_one_unit(self):
        gx = index()
        ms = [meaning("number", 1, 0, "number (entity representing quantity)", gx),
              meaning("numer", 1, 1, "numeral (word representing a number)", gx),
              meaning("digit", 1, 2, "digit, numeral (symbol representing a number)", gx),
              meaning("figur", 1, 3, "quantity, figure (amount of something)", gx)]
        self.assertEqual(set(ws.units(ms).values()), {"number"})

    def test_dande_and_baron_are_two(self):
        gx = index()
        got = ws.units([meaning("gear", 7, 1, "gear, gearstick", gx), meaning("rib", 7, 0, "rib", gx)])
        self.assertEqual(got, {"gear": "gear", "rib": "rib"})
        got = ws.units([meaning("baron", 8, 0, "baron", gx), meaning("rain", 9, 0, "rain", gx)])
        self.assertEqual(got, {"baron": "baron", "rain": "rain"})

    def test_forms_of_one_word_are_one_unit_across_entries(self):
        # English Wiktionary has an entry per part of speech: shop's noun gives negozio, its verb "andare per negozi";
        # read on en-it, the two were two cards.  And Italian inflects in the last letter: seme, semi
        gx = index()
        got = ws.units([meaning("negozio", 10527, 0, "magazzino, negozio, bottega", gx),
                        meaning("negozi", 10528, 0, "andare per negozi", gx)])
        self.assertEqual(set(got.values()), {"negozio"})
        got = ws.units([meaning("seme", 15560, 2, "seme", gx), ws.Meaning("semi", word="semi")])
        self.assertEqual(set(got.values()), {"seme"})
        # baron and rain stay two (test_dande_and_baron_are_two); so do forms that only begin alike
        self.assertFalse(ws._family("male", "mare"))

    def test_a_meaning_only_the_sentences_name_goes_with_its_nearest(self):
        gx = index()
        lines = {"summit": {"highest", "point", "mountain", "peak"}}
        ms = [meaning("peak", 3, 0, "peak (of a mountain)", gx), ws.Meaning("summit", word="summit"),
              ws.Meaning("afternoon", word="afternoon")]
        got = ws.units(ms, gloss_lines=lambda w: lines.get(w, frozenset()))
        self.assertEqual(got, {"peak": "peak", "summit": "peak", "afternoon": "afternoon"})

    def test_the_model_decides_where_the_lists_are_silent(self):
        gx = index()
        ms = [meaning("cruelti", 4, 0, "cruelty, injustice, inhumanity", gx),
              meaning("oppress", 4, 1, "oppression, tyranny", gx)]
        self.assertEqual(len(set(ws.units(ms).values())), 2)
        self.assertEqual(set(ws.units(ms, score=lambda a, b: 0.9).values()), {"cruelti"})


# the builder, on a fixture tree: عده and its neighbour شماره
EDDE = [("یک عده که به زنی در یک کلاس یا دفتر کار گوش می‌دهند.", EDDE_WOMAN + "."),
        ("توی شماره‌ی یک ترتیب یک عده را داده‌اند.", EDDE_NUMBER + "."),
        ("عده‌ای از مردم به خانه رفتند.", "Some people went home."),
        ("یک عده زیادی در خیابان بودند.", "A number of people were in the street."),
        ("یک عده از دانشجوها دیر آمدند.", "A number of students came late.")]
EDDE_DICT = [(50, "عده", "noun", "number (of people)\nwaiting period upon a woman after her marriage has ended "
              "until she can remarry", ["عده‌ای"]),
             (51, "شماره", "noun", "number", ["شماره‌ی"]),
             (52, "خانه", "noun", "house", [])]


class Builder(Tree):
    def test_edde_in_the_pack(self):
        self.corpus("fa", "en", EDDE + FA)
        self.dictionary("fa", EDDE_DICT)
        c = self.build("fa", "en")
        rows = {r[0]: r[1] for r in c.execute("SELECT trans, shown FROM trans WHERE key = 'عده'")}
        self.assertNotIn("woman", rows)
        self.assertEqual(rows.get("number"), "number (of people)")
        # G: the entries, whole, and each meaning's entry and line
        got = wordgen.entries(c, "عده")
        self.assertEqual([e["entry"] for e in got["entries"]], [50])
        self.assertEqual([x["t"] for x in got["entries"][0]["lines"]], [
            "number (of people)",
            "waiting period upon a woman after her marriage has ended until she can remarry"])
        mine = {m["trans"]: (m["entry"], m["line"], m["kind"]) for m in got["meanings"]}
        self.assertEqual(mine.get("number"), (50, 0, "gloss"))

    def test_a_pack_built_before_is_read_without_the_tables(self):
        self.corpus("fa", "en", EDDE + FA)
        self.dictionary("fa", EDDE_DICT)
        self.build("fa", "en").close()
        c = sqlite3.connect(wordpack.path_for("fa", "en"))
        self.addCleanup(c.close)
        c.execute("DROP TABLE dentry")
        c.execute("DROP TABLE meaning")
        self.assertEqual(wordgen.entries(c, "عده"), {"entries": [], "meanings": []})
        self.assertEqual(wordgen.unit_map(sqlite3.connect(":memory:"), "عده"), {})


class StoreUnits(Base):
    """E in the store: a part whose translation the pack now reviews in another's unit is merged into that one."""

    def test_a_member_merges_into_its_unit_with_the_newest_answer(self):
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
        later = T0 + timedelta(days=4)
        wordstore.answer(*self.pair, "banca|bench", {"form": 2, "result": "wrong", "trans": "bench"}, later)
        newest = self.sched("banca|bench")["state"]

        def edit(c):
            # bench is now a meaning of bank's unit; a third, far meaning is a unit of its own
            c.execute("INSERT INTO trans VALUES ('banca', 'shore', 'shore', 1, 2, 1)")
            c.execute("UPDATE trans SET split = 0 WHERE key = 'banca' AND trans = 'bench'")
            c.execute("INSERT INTO meaning VALUES ('banca', 'bench', 1, 1, '', 'bank', 'gloss')")
            c.execute("INSERT INTO meaning VALUES ('banca', 'bank', 1, 0, '', 'bank', 'gloss')")
            c.execute("INSERT INTO meaning VALUES ('banca', 'shore', 2, 0, '', 'shore', 'gloss')")
        self.rebuild(edit)
        wordstore.set_settings(*self.pair, {"direction": "production", "new_per_day": 0})
        wordstore.next(*self.pair, {}, later + timedelta(minutes=1))
        self.assertEqual(self.sched("banca|bench")["retired"], "merged")
        self.assertFalse(self.sched("banca|bank").get("retired"))
        self.assertEqual(self.sched("banca|bank")["state"], newest)
        # its sentences are the unit's: banca|bank asks bench's too
        u = wordgen._unit("banca|bank")
        pack = wordstore._open_pack(*self.pair)
        self.assertEqual(wordgen.members_of(wordgen.unit_map(pack, "banca"), u["trans"]), {"bank", "bench"})


if __name__ == "__main__":
    unittest.main()
