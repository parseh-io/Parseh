# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.3, the Words fixes of lane 2 (TODOs/PROMPT-a0.8.3-words-fixes.md): the exercise and its marking.

One class per entry of the evaluation's fixes.md, named by its key.  Each test fails on a0.8.2's code (532abf17) and
passes on this; where a rule has a constant, the test sets it both ways where that is cheap.  Packs are made by hand
(tests/words_fixture.py), dictionaries by lookup.create and INSERTs: no test reads a real pack or the network."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
import lookup                                                  # noqa: E402
import translit                                                # noqa: E402
import wordgen                                                 # noqa: E402

LEARNING = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
MATURE = {"state": {"state": "review", "interval": 40, "ease": 2.5, "due": None, "reps": 6}, "history": []}


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordgen-a083-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def pack(self, maker, name="p.db", *a):
        c = maker(os.path.join(self.tmp, name), *a)
        self.addCleanup(c.close)
        return c


def dictionary(path, entries):
    """A dictionary file of lookup's schema: entries = [(headword, translit, pos, sense, [(form, note, roman)])]."""
    c = lookup.create(path)
    for i, (head, tr, pos, sense, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)",
                  (i, head, tr, pos, sense))
        for form, note, roman in forms:
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


# ---------------------------------------------------------------- 3 translit

class Translit(Tmp):
    """fixes.md 3 `translit`: (a) a form's romanisation from a later row where the first has none, and a form is the
    headword only when spelt so; (b) a gap in the sentence's line for a word reached by taking affixes off, and for a
    form the dictionary does not romanise; 私 alone read わたし."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        dictionary(lookup.path_for("fa"), [
            ("بودن", "budan", "verb", "to be", [("بودن", "", ""), ("بودند", "", ""),
                                                ("بودند", "indicative, past, plural, third-person", "budand"),
                                                ("هستند", "present", "")]),
            ("کردن", "kardan", "verb", "to do", [("کردن", "", ""), ("کرد", "past, third-person", "kard")]),
            ("او", "u", "pron", "he, she", [("او", "", "")]),
            ("آنها", "ānhā", "pron", "they", [("آنها", "", "")]),
        ])

    def test_a_later_row_says_the_form_unless_its_register_is_refused(self):
        self.assertEqual(translit.form_sound("fa", ["", "budand"]), "budand")
        self.assertEqual(translit.form_sound("fa", ["", "bídihēd"]), "")        # Dari: refused, as before
        old = translit.RULE_FORM_SOUND_LATER_ROW
        self.addCleanup(setattr, translit, "RULE_FORM_SOUND_LATER_ROW", old)
        translit.RULE_FORM_SOUND_LATER_ROW = False
        self.assertEqual(translit.form_sound("fa", ["", "budand"]), "")

    def test_a_bare_row_does_not_make_a_form_its_headword(self):
        res = lookup.look_up("fa", "بودند")
        hit = res["words"][0]["hits"][0]
        self.assertEqual(hit["headword"], "بودن")
        self.assertEqual(hit["translit"], "budand")                              # a0.8.2: budan, "to be"

    def test_the_line_has_a_gap_for_a_peeled_word_and_an_unromanised_form(self):
        # the gaps of a0.8.3, without the table of affix sounds that came after them (Readings, below: نکرد nakard)
        old = wordgen.RULE_TRANSLIT_AFFIX_SOUNDS
        self.addCleanup(setattr, wordgen, "RULE_TRANSLIT_AFFIX_SOUNDS", old)
        wordgen.RULE_TRANSLIT_AFFIX_SOUNDS = False
        toks = wordgen.sentence_tokens("fa", "آنها نکرد هستند بودند")
        said = [tr for _a, _b, _r, tr in toks]
        self.assertEqual(said, ["ānhā", "", "", "budand"])                       # a0.8.2: ānhā kard budan budan
        for name in ("RULE_TRANSLIT_PEELED_GAP", "RULE_TRANSLIT_LEMMA_GAP"):
            old = getattr(wordgen, name)
            self.addCleanup(setattr, wordgen, name, old)
            setattr(wordgen, name, False)
        said = [tr for _a, _b, _r, tr in wordgen.sentence_tokens("fa", "آنها نکرد هستند بودند")]
        self.assertEqual(said, ["ānhā", "kard", "budan", "budand"])

    def test_watashi_alone(self):
        import words
        R = words.rules("ja")
        self.assertEqual((R.get("alone") or {}).get("私"), "わたし")
        fake = [["私", "わたくし", False, []], ["は", "は", False, []], ["私たち", "わたしたち", False, []]]
        with mock.patch.object(words, "_japanese_words", lambda text, R: [list(x) for x in fake]):
            self.assertEqual(words._japanese("私は私たち", R), [("私", "わたし"), ("は", ""), ("私たち", "わたしたち")])


# ---------------------------------------------------------------- 13 fold

class Fold(Tmp):
    """fixes.md 13 `fold`: a keyboard's variant of a letter is the same answer, on both sides, one table per language;
    an accent, a hamza seat, ة, ى, the nukta or ı is "right, mind the spelling" (judge_detail's `spelling`)."""

    def v(self, code, accept, typed, near=()):
        d = wordgen.judge_detail(code, accept, list(near), typed)
        return d["verdict"] + ("+spelling" if d["spelling"] else "")

    def test_keyboard_variants_are_right(self):
        self.assertEqual(self.v("fa", ["زندگی"], "زندگي"), "right")              # Arabic yeh (a0.8.2: typo)
        self.assertEqual(self.v("fa", ["زندگي"], "زندگی"), "right")              # both sides
        self.assertEqual(self.v("fa", ["کتاب"], "كتاب"), "right")                # Arabic kaf
        self.assertEqual(self.v("ar", ["كتاب"], "کتاب"), "right")                # Persian kaf for Arabic
        self.assertEqual(self.v("de", ["böse"], "boese"), "right")
        self.assertEqual(self.v("en", ["cane"], "ｃａｎｅ"), "right")              # full-width
        self.assertEqual(self.v("it", ["l'acqua"], "l’acqua"), "right")
        self.assertEqual(self.v("fr", ["cœur"], "coeur"), "right")
        # one table per language: a Persian yeh in an Arabic answer is the Arabic keyboard's, and German's ae
        # is no Italian rule
        self.assertEqual(self.v("it", ["pàe"], "paee"), "wrong")

    def test_spelling_is_right_mind_the_spelling(self):
        self.assertEqual(self.v("fr", ["élève"], "eleve"), "right+spelling")
        self.assertEqual(self.v("es", ["está"], "esta"), "right+spelling")
        self.assertEqual(self.v("ca", ["però"], "pero"), "right+spelling")
        self.assertEqual(self.v("de", ["böse"], "bose"), "right+spelling")
        self.assertEqual(self.v("ar", ["مدرسة"], "مدرسه"), "right+spelling")    # ة typed ه
        self.assertEqual(self.v("ar", ["أكبر"], "اكبر"), "right+spelling")      # the hamza's seat
        self.assertEqual(self.v("ar", ["في"], "فى"), "right+spelling")
        self.assertEqual(self.v("hi", ["ज़मीन"], "जमीन"), "right+spelling")      # the nukta
        self.assertEqual(self.v("tr", ["ılık"], "ilik"), "right+spelling")
        self.assertEqual(self.v("it", ["cane"], "cani", ["cani"]), "near")     # unchanged
        self.assertEqual(self.v("it", ["cane"], "cnae"), "typo")
        self.assertEqual(wordgen.judge("fr", ["élève"], [], "eleve"), "right")  # what the a0.8.2 page reads
        old = wordgen.RULE_FOLD_SPELLING
        self.addCleanup(setattr, wordgen, "RULE_FOLD_SPELLING", old)
        wordgen.RULE_FOLD_SPELLING = False
        self.assertEqual(self.v("fr", ["élève"], "eleve"), "wrong")
        wordgen.RULE_FOLD_SPELLING = old
        old = wordgen.RULE_FOLD_KEYBOARD
        self.addCleanup(setattr, wordgen, "RULE_FOLD_KEYBOARD", old)
        wordgen.RULE_FOLD_KEYBOARD = False
        self.assertEqual(self.v("fa", ["زندگی"], "زندگي"), "typo")

    def test_recall_finds_the_word_typed_on_another_keyboard(self):
        self.assertEqual(wordgen.found_in("من زندگي خوبی دارم", ["زندگی"], "fa"), "زندگی")

    def test_the_other_chinese_script_and_the_kana_of_a_japanese_answer(self):
        c = F.make(os.path.join(self.tmp, "zh.db"), "zh", "en", [
            F.W("什麼", 10, [("what", "what", 3)], gloss="what", forms=("什麼", "什么", "什麽"), sents=[
                F.S("你在做什麼呢？", "What are you doing?", "什麼", "what", "What")]),
            F.W("我", 11, [("i", "I", 3)], gloss="I"), F.W("你", 12, [("you", "you", 3)], gloss="you"),
            F.W("好", 13, [("good", "good", 3)], gloss="good")])
        self.addCleanup(c.close)
        ex = wordgen.make(c, "什麼", LEARNING, {"lang": "zh", "gloss": "en"}, set(), "s")
        self.assertEqual(ex["form"], 2)
        self.assertIn("什么", ex["accept"])                                       # a0.8.2: in `near`
        self.assertNotIn("什么", ex["near"])
        self.assertEqual(wordgen.judge("zh", ex["accept"], ex["near"], "什么"), "right")
        j = F.japanese(os.path.join(self.tmp, "ja.db"))
        self.addCleanup(j.close)
        with mock.patch.object(wordgen, "kana_of", lambda text, code: {"犬": "いぬ"}.get(text, ""), create=True):
            ex = wordgen.make(j, "犬", LEARNING, {"lang": "ja", "gloss": "en"}, set(), "s")
            self.assertEqual(ex["form"], 2)
            self.assertEqual(wordgen.judge("ja", ex["accept"], ex["near"], "いぬ"), "right")


# ---------------------------------------------------------------- 12 typed-meaning

class TypedMeaning(Tmp):
    """fixes.md 12 `typed-meaning`: (A) another form or a synonym is right on a typed word card; (C) "Type the
    meaning" takes the parts of the dictionary's gloss and a leading "to"; (D) "Type the word for the picture" takes
    the pictogram's other names."""

    def setUp(self):
        super().setUp()
        self.p = self.pack(F.italian, "it.db", [
            F.W("russare", 640, [("snore", "snored", 2)], pos="verb", gloss="to snore, to wheeze (of a dog)",
                forms=("russare", "russo")),
            F.W("pomo", 650, [("apple", "apple", 1)], pos="noun", gloss="apple", pict=[(2500, 1, 0)])])
        self.cfg = {"lang": "it", "gloss": "en"}

    def card(self, key, form, direction, sched=LEARNING):
        for i in range(200):
            ex = wordgen.make(self.p, key, sched, self.cfg, set(), "s%d" % i, direction=direction)
            if ex and ex["form"] == form:
                return ex
        self.fail("form %d never drawn for %s" % (form, key))

    def test_A_another_form_is_right_on_a_word_card(self):
        ex = self.card("cavallo", 6, "production")
        self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "cavalli"), "right")   # a0.8.2: near

    def test_C_the_dictionary_gloss_and_a_leading_to(self):
        ex = self.card("russare", 6, "comprehension")
        self.assertIn(ex["answer"], ("snored", "to snore, to wheeze (of a dog)"))   # (entry 7: the gloss first)
        for typed in ("snore", "to snore", "wheeze", "snored", "to snored"):
            self.assertEqual(wordgen.judge("en", ex["accept"], ex["near"], typed), "right", typed)
        old = wordgen.RULE_TYPED_MEANING_GLOSS
        self.addCleanup(setattr, wordgen, "RULE_TYPED_MEANING_GLOSS", old)
        wordgen.RULE_TYPED_MEANING_GLOSS = False
        ex = self.card("russare", 6, "comprehension")
        self.assertEqual(wordgen.judge("en", ex["accept"], ex["near"], "wheeze"), "wrong")

    def test_D_the_pictures_other_names(self):
        with mock.patch.object(wordgen, "picture_keywords", lambda pid, code: ["melo"] if pid == 2500 else [],
                               create=True):
            ex = self.card("mela", 7, "production")
            self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "pomo"), "right")  # a0.8.2: wrong
            self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "melo"), "right")
            old = wordgen.RULE_PICTURE_WORD_NAMES
            self.addCleanup(setattr, wordgen, "RULE_PICTURE_WORD_NAMES", old)
            wordgen.RULE_PICTURE_WORD_NAMES = False
            ex = self.card("mela", 7, "production")
            self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "pomo"), "wrong")


class JudgeBound(Tmp):
    """THE MARKER'S BOUND (a0.8.3, after the second measurement): no exercise make() draws holds more in `accept` and
    `near` -- or recall in its `forms` -- than the doors take (wordgen.JUDGE_MAX_*, judge_fits).  Rule (A) above put
    every form and synonym of a word in a typed card's `accept`: 125 and more in the measured packs, past the 50 the
    judge door took, so the card could not be marked.  Under the bound nothing is cut; past it the exercise is cut to
    fit, its answer first."""

    def setUp(self):
        super().setUp()
        self.p = self.pack(F.italian, "it.db")
        self.cfg = {"lang": "it", "gloss": "en"}

    def forms(self, key, n, stem):
        self.p.executemany("INSERT INTO form (form, key) VALUES (?, ?)", [("%s%04d" % (stem, i), key) for i in range(n)])
        self.p.commit()

    def drawn(self, key, form, direction="production", sched=LEARNING, cfg=None):
        for i in range(200):
            ex = wordgen.make(self.p, key, sched, dict(self.cfg, **(cfg or {})), set(), "b%d" % i, direction=direction)
            if ex and ex["form"] == form:
                return ex
        self.fail("form %d never drawn for %s" % (form, key))

    def fits(self, ex):
        self.assertTrue(wordgen.judge_fits(ex["accept"], ex["near"]),
                        "form %d: %d accepted, %d near" % (ex["form"], len(ex["accept"]), len(ex["near"])))
        if ex.get("recall"):
            self.assertLessEqual(len(ex["recall"]["forms"]), wordgen.JUDGE_MAX_ANSWERS)

    def test_a_word_card_with_125_forms_keeps_them_all_and_fits(self):
        self.forms("cavallo", 125, "cavall")
        ex = self.drawn("cavallo", 6)
        self.assertGreater(len(ex["accept"]), 125)                                 # every form: none cut
        self.fits(ex)
        self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "cavall0124"), "right")

    def test_past_the_bound_every_typed_exercise_is_cut_to_fit_its_answer_first(self):
        n = wordgen.JUDGE_MAX_ANSWERS
        # past it: a word card's own forms (mela), a gap's word and its synonym's forms (`near`), recall's forms (cane)
        self.forms("mela", n + 300, "melax")
        self.forms("cane", n + 300, "canex")
        self.forms("cagnolino", n // 2, "cagnolinx")
        for key, form, sched, cfg in (("mela", 6, LEARNING, None), ("mela", 7, LEARNING, None),
                                      ("cane", 2, LEARNING, None), ("cane", 9, MATURE, {"practice": "recall"})):
            ex = self.drawn(key, form, "production", sched, cfg)
            self.assertGreater(len(ex["accept"]) + len(ex["near"]) + len((ex.get("recall") or {}).get("forms") or ()),
                               n // 2, form)                                       # the lists were long indeed
            self.fits(ex)
            if form != 9:
                self.assertEqual(ex["accept"][0], wordgen.fold(ex["answer"], "it"), form)
                self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], ex["answer"]), "right", form)
        # by bytes as well as by count: a few long forms
        self.p.execute("DELETE FROM form WHERE key = 'mela' AND form LIKE 'melax%'")
        self.forms("mela", 200, "m" * 1000)
        ex = self.drawn("mela", 6)
        self.assertGreater(sum(len(x) for x in ex["accept"]), 0)
        self.fits(ex)
        self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "mela"), "right")


# ---------------------------------------------------------------- 15 spoken-near

class SpokenNear(unittest.TestCase):
    """fixes.md 15 `spoken-near`: a typed spoken twin of a written answer, and the written twin of a spoken one, is
    "another word is wanted": Persian from lib/lang/fa.spoken.*.tsv, Turkish by the rule for -yor."""

    def test_persian_both_ways(self):
        self.assertEqual(wordgen.judge("fa", ["کارخانه"], [], "کارخونه"), "near")    # a0.8.2: typo
        self.assertEqual(wordgen.judge("fa", ["متشکرم"], [], "مچکرم"), "near")       # a0.8.2: wrong
        self.assertEqual(wordgen.judge("fa", ["دارد"], [], "داره"), "near")          # a verb, by its table
        self.assertEqual(wordgen.judge("fa", ["یه"], [], "یک"), "near")              # the written twin
        self.assertEqual(wordgen.judge("fa", ["کارخانه"], [], "مدرسه"), "wrong")
        # the same word as it is said, never "another word" (the phase-2 review's A 2): the page is told
        self.assertTrue(wordgen.judge_detail("fa", ["نان"], [], "نون").get("spoken"))
        self.assertTrue(wordgen.judge_detail("fa", ["یه"], [], "یک").get("spoken"))
        self.assertFalse(wordgen.judge_detail("fa", ["نان"], ["خوراک"], "خوراک").get("spoken"))

    def test_turkish_yor(self):
        self.assertEqual(wordgen.judge("tr", ["geliyorum"], [], "geliyom"), "near")
        self.assertEqual(wordgen.judge("tr", ["gidiyorsun"], [], "gidiyon"), "near")
        self.assertEqual(wordgen.judge("tr", ["geliyo"], [], "geliyor"), "near")

    def test_no_other_language_and_the_constant(self):
        self.assertEqual(wordgen.judge("it", ["dorme"], [], "dormo"), "typo")
        old = wordgen.RULE_SPOKEN_NEAR
        self.addCleanup(setattr, wordgen, "RULE_SPOKEN_NEAR", old)
        wordgen.RULE_SPOKEN_NEAR = False
        self.assertEqual(wordgen.judge("fa", ["کارخانه"], [], "کارخونه"), "typo")
        self.assertEqual(wordgen.judge("tr", ["geliyorum"], [], "geliyom"), "wrong")


# ---------------------------------------------------------------- 7 gloss-first

class GlossFirst(Tmp):
    """fixes.md 7 `gloss-first`: a word on its own shows the dictionary's gloss first, and a translation row only
    where it is a dictionary line's; a dictionary line's translation is shown as its own word (wordsense)."""

    def setUp(self):
        super().setUp()
        self.p = self.pack(F.italian, "it.db", [
            F.W("russare", 640, [("snore", "snored", 2), ("noise", "noise", 2)], pos="verb", gloss="to snore",
                forms=("russare", "russo"))])
        self.p.execute("UPDATE trans SET dict_sense = 0 WHERE key = 'russare' AND trans = 'snore'")

    def test_the_card_shows_the_gloss_then_the_dictionarys_lines(self):
        for i in range(60):
            ex = wordgen.make(self.p, "russare", None, {"lang": "it", "gloss": "en"}, set(), "s%d" % i,
                              direction="production")
            if ex["form"] == 6:
                break
        self.assertIn("Type the Italian word for: to snore; snored", ex["markdown"])   # a0.8.2: snored; noise
        self.assertNotIn("noise", ex["markdown"])
        self.assertEqual(wordgen.word_alone_meanings({"gloss": "to snore"}, [], ["x"], {"trans": "x"}), ["x"])

    def test_a_match_shows_the_gloss(self):
        got = None
        for i in range(200):
            ex = wordgen.make(self.p, "russare", LEARNING, {"lang": "it", "gloss": "en",
                                                           "met": ["cane", "gatto", "topo", "pane"]},
                              set(), "m%d" % i)
            if ex and ex["form"] == 10:
                got = ex
                break
        self.assertIsNotNone(got)
        mine = [r for r in got["match"]["rows"] if r["card"]][0]
        self.assertEqual(mine["meaning"], "to snore")                                    # a0.8.2: snored

    def test_shown_forms_the_dictionary_lines_own_word(self):
        import wordsense as ws
        from test_wordsense import BACKGROUND_EN, index
        dsts = ["He snored all night.", "She snored loudly.", "Do not snore!", "The dog snored."]
        gx = index("en", BACKGROUND_EN + dsts)
        t = ws.Translation("snore", 0)
        ws.shown_forms([("snore", "snored"), ("snore", "snored"), ("snore", "snore"), ("snore", "snored")], [t], gx)
        self.assertEqual(t.shown, "snore")                                               # a0.8.2: snored
        t2 = ws.Translation("snore", -1)
        ws.shown_forms([("snore", "snored"), ("snore", "snored"), ("snore", "snore")], [t2], gx)
        self.assertEqual(t2.shown, "snored")                                             # the sentences' own


# ---------------------------------------------------------------- 5 picture-per-meaning, and 6's order R

class PicturePerMeaning(Tmp):
    """fixes.md 5 `picture-per-meaning`: (a) no hint picture for a word with two or more meanings in the pack; (b),
    off by default, none beside a sentence of another meaning than the gloss begins with.  The picture exercises keep
    the picture."""

    def setUp(self):
        super().setUp()
        self.p = self.pack(F.italian, "it.db")
        self.p.execute("INSERT INTO pict (key, pid, names, flags) VALUES ('banca', 3000, 1, 0)")
        self.p.execute("UPDATE trans SET dict_sense = 0 WHERE key = 'banca' AND trans = 'bank'")
        self.p.commit()
        self.cfg = {"lang": "it", "gloss": "en"}

    def test_a_no_hint_for_a_word_of_two_meanings(self):
        ex = wordgen.make(self.p, "banca", None, self.cfg, set(), "s")
        self.assertEqual(ex["form"], 1)
        self.assertIsNone(ex["hint"]["picture"])                                   # a0.8.2: 3000
        self.assertNotIn("arasaac-3000", ex["markdown"])
        one = wordgen.make(self.p, "cane", None, self.cfg, set(), "s")
        self.assertEqual(one["hint"]["picture"], 2317)                             # one meaning: kept
        old = wordgen.RULE_HINT_ONE_MEANING
        self.addCleanup(setattr, wordgen, "RULE_HINT_ONE_MEANING", old)
        wordgen.RULE_HINT_ONE_MEANING = False
        self.assertEqual(wordgen.make(self.p, "banca", None, self.cfg, set(), "s")["hint"]["picture"], 3000)

    def test_b_off_by_default_and_what_it_does_on(self):
        self.assertFalse(wordgen.RULE_HINT_GLOSS_MEANING)
        for name, value in (("RULE_HINT_ONE_MEANING", False), ("RULE_HINT_GLOSS_MEANING", True)):
            self.addCleanup(setattr, wordgen, name, getattr(wordgen, name))
            setattr(wordgen, name, value)
        got = {}
        for i in range(80):
            ex = wordgen.make(self.p, "banca", None, self.cfg, set(), "b%d" % i)
            if ex["form"] == 1:
                got[ex["trans"]] = ex["hint"]["picture"]
        self.assertEqual(got.get("bench", "never"), None)
        self.assertEqual(got.get("bank"), 3000)


class PictureOrder(Tmp):
    """fixes.md 6 `picture-match`, its order R (no removal): the spelling as written, a type that fits, the word as
    the picture's first keyword, then the number -- from the pack's columns where it has them, else from ARASAAC's
    words installed here."""

    def setUp(self):
        super().setUp()
        self.p = self.pack(F.italian, "it.db")
        # cavallo: 2320 (names 2) and 9999 (sensitive, never); add 2390 and 2310 (names 1, lower number)
        self.p.execute("INSERT INTO pict (key, pid, names, flags) VALUES ('cavallo', 2390, 1, 0)")
        self.p.execute("INSERT INTO pict (key, pid, names, flags) VALUES ('cavallo', 2310, 1, 0)")
        self.p.commit()

    def test_columns_of_the_pack(self):
        self.assertEqual([p for p, _n in wordgen._pictures(self.p, "cavallo")], [2310, 2390, 2320])   # a0.8.2
        have = {r[1] for r in self.p.execute("PRAGMA table_info(pict)")}      # a0.8.3's packs have them already
        for col in ("spelled", "fits", "first"):
            if col not in have:
                self.p.execute("ALTER TABLE pict ADD COLUMN %s INTEGER NOT NULL DEFAULT 0" % col)
        self.p.execute("UPDATE pict SET spelled = 1 WHERE key = 'cavallo' AND pid IN (2320, 2390)")
        self.p.execute("UPDATE pict SET first = 1 WHERE key = 'cavallo' AND pid = 2390")
        self.assertEqual([p for p, _n in wordgen._pictures(self.p, "cavallo")], [2390, 2320, 2310])
        old = wordgen.RULE_PICTURE_ORDER
        self.addCleanup(setattr, wordgen, "RULE_PICTURE_ORDER", old)
        wordgen.RULE_PICTURE_ORDER = False
        self.assertEqual([p for p, _n in wordgen._pictures(self.p, "cavallo")], [2310, 2390, 2320])

    def test_arasaacs_words_where_the_pack_has_no_columns(self):
        # a0.8.2's shape of the table: no spelled, fits, first (the fixture's builder writes them since a0.8.3)
        self.p.executescript("CREATE TABLE p2 AS SELECT key, pid, names, flags FROM pict; DROP TABLE pict; "
                             "ALTER TABLE p2 RENAME TO pict;")
        words = {2310: [("cavalla", 2)], 2390: [("Cavallo", 2)], 2320: [("cavallo", 2), ("destriero", 2)]}
        with mock.patch.object(wordgen, "picture_entries", lambda pid, code: words.get(pid, []), create=True):
            got = [p for p, _n in wordgen._pictures(self.p, "cavallo", None, "cavallo", "it")]
        self.assertEqual(got, [2320, 2390, 2310])                                  # a0.8.2: 2310 first


# ---------------------------------------------------------------- 19 option-form

class OptionForm(Tmp):
    """fixes.md 19 `option-form`: a meaning choice's wrong options in the right one's form (English glosses), where
    three other words have a translation in it; else today's (each word's first translation)."""

    def pack_of(self, others):
        words = [F.W("correre", 600, [("run", "running", 3)], pos="verb", gloss="to run", sents=[
            F.S("Ogni giorno corro nel parco vicino.", "Every day I am running in the park.", "corro", "run",
                "running")])]
        for i, (k, en) in enumerate(others):
            words.append(F.W(k, 601 + i, [(en, en, 3), (en + "ing", en + "ing", 1)], pos="verb", gloss="to " + en))
        return self.pack(lambda path: F.make(path, "it", "en", words), "of%d.db" % len(others))

    def options(self, c):
        ex = wordgen.make(c, "correre", LEARNING, {"lang": "it", "gloss": "en"}, set(), "s", direction="comprehension")
        self.assertEqual(ex["form"], 5)
        import re
        return sorted(re.findall(r"^- \[ \] (.*)$", ex["markdown"], re.M))

    def test_three_in_the_right_ones_form(self):
        c = self.pack_of([("camminare", "walk"), ("saltare", "jump"), ("nuotare", "swim")])
        self.assertEqual(self.options(c), ["jumping", "swiming", "walking"])         # a0.8.2: jump, swim, walk
        old = wordgen.RULE_OPTION_FORM
        self.addCleanup(setattr, wordgen, "RULE_OPTION_FORM", old)
        wordgen.RULE_OPTION_FORM = False
        self.assertEqual(self.options(c), ["jump", "swim", "walk"])

    def test_fewer_than_three_keep_todays(self):
        words = [("camminare", "walk"), ("saltare", "jump")]
        c = self.pack_of(words)
        c.execute("INSERT INTO word VALUES ('nuotare', 'nuotare', 'verb', 603, 1, 0, 'to swim', 0)")
        c.execute("INSERT INTO trans VALUES ('nuotare', 'swim', 'swim', 3, -1, 0)")
        c.commit()
        self.assertEqual(self.options(c), ["jump", "swim", "walk"])


# ---------------------------------------------------------------- 25 recall

class Recall(Tmp):
    """fixes.md 25 `recall`, built as a rank: recall asks first where the word is the usual equivalent of the marked
    gloss word (at least half the sentences of the pack's commonest word for that translation)."""

    def test_the_usual_equivalent_first(self):
        c = self.pack(lambda path: F.make(path, "it", "en", [
            F.W("cagnolino", 300, [("dog", "dog", 1), ("puppy", "puppy", 4)], pos="noun", gloss="puppy", sents=[
                F.S("Il cagnolino dorme qui.", "The dog sleeps here.", "cagnolino", "dog", "dog"),
                F.S("Il cagnolino gioca ora.", "The puppy plays now.", "cagnolino", "puppy", "puppy")]),
            F.W("cane", 120, [("dog", "dog", 10)], pos="noun", gloss="dog")]))
        cfg = {"lang": "it", "gloss": "en", "practice": "recall"}

        def drawn():
            return {wordgen.make(c, "cagnolino", MATURE, cfg, set(), "r%d" % i)["trans"] for i in range(40)}
        self.assertEqual(drawn(), {"puppy"})                                             # a0.8.2: dog and puppy
        old = wordgen.RULE_RECALL_USUAL_FIRST
        self.addCleanup(setattr, wordgen, "RULE_RECALL_USUAL_FIRST", old)
        wordgen.RULE_RECALL_USUAL_FIRST = False
        self.assertEqual(drawn(), {"dog", "puppy"})

    def test_a_word_with_none_keeps_its_recall(self):
        c = self.pack(lambda path: F.make(path, "it", "en", [
            F.W("cagnolino", 300, [("dog", "dog", 1)], pos="noun", gloss="puppy", sents=[
                F.S("Il cagnolino dorme qui.", "The dog sleeps here.", "cagnolino", "dog", "dog")]),
            F.W("cane", 120, [("dog", "dog", 10)], pos="noun", gloss="dog")]), "b.db")
        ex = wordgen.make(c, "cagnolino", MATURE, {"lang": "it", "gloss": "en", "practice": "recall"}, set(), "s")
        self.assertEqual(ex["form"], 9)


# ---------------------------------------------------------------- 4 picture-meaning

class PictureMeaning(Tmp):
    """fixes.md 4 `picture-meaning`, the generator's side: no pictogram beside "Choose the meaning" before the answer;
    it is sent in `after.picture`, for the page to show with the feedback."""

    def test_the_picture_comes_after(self):
        c = self.pack(F.italian, "it.db")
        cfg = {"lang": "it", "gloss": "en"}
        ex = wordgen.make(c, "cane", LEARNING, cfg, set(), "s", direction="comprehension")
        self.assertEqual(ex["form"], 5)
        self.assertIsNone(ex["hint"]["picture"])                                   # a0.8.2: 2317
        self.assertNotIn("arasaac-2317", ex["markdown"])
        self.assertEqual(ex["after"]["picture"], 2317)
        self.assertIn("2317", ex["footnotes"])                                     # credited, as it is shown
        self.addCleanup(setattr, wordgen, "RULE_MEANING_PICTURE_AFTER", wordgen.RULE_MEANING_PICTURE_AFTER)
        wordgen.RULE_MEANING_PICTURE_AFTER = False
        ex = wordgen.make(c, "cane", LEARNING, cfg, set(), "s", direction="comprehension")
        self.assertEqual((ex["hint"]["picture"], ex["after"]["picture"]), (2317, None))


# ---------------------------------------------------------------- 14 self-rate

class SelfRate(Tmp):
    """fixes.md 14 `self-rate`: "Type the missing word" and "Build the sentence" say the learner may rate the answer
    after a miss (`self_rate`); a pack synonym's inflected forms are "another word"; a mature word's cloze keeps the
    marked word and the first letter."""

    def setUp(self):
        super().setUp()
        self.c = self.pack(F.italian, "it.db")
        self.c.execute("INSERT INTO form (form, key) VALUES ('cagnolini', 'cagnolino')")
        self.c.commit()
        self.cfg = {"lang": "it", "gloss": "en"}

    def find(self, form, sched, cfg=None):
        for i in range(200):
            ex = wordgen.make(self.c, "cane", sched, dict(self.cfg, **(cfg or {})), set(), "f%d" % i)
            if ex and ex["form"] == form:
                return ex
        self.fail("no form %d" % form)

    def test_the_gap_and_the_order_may_be_rated(self):
        self.assertEqual(self.find(2, LEARNING).get("self_rate"), "gap")
        self.assertEqual(self.find(3, MATURE, {"build_sentence": True}).get("self_rate"), "order")
        self.assertIsNone(self.find(1, None).get("self_rate"))

    def test_a_synonyms_forms_are_another_word(self):
        ex = self.find(2, LEARNING)
        self.assertIn("cagnolini", ex["near"])
        self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "cagnolini"), "near")

    def test_a_mature_cloze_keeps_its_hint(self):
        ex = self.find(2, MATURE, {"full_sentence": False})
        self.assertIn("hint: first-letter", ex["markdown"])
        self.assertRegex(ex["markdown"], r"\*\*dogs?\*\*")
        self.assertEqual(ex["hint"]["first"], "c")
        self.assertIsNone(ex["hint"]["picture"])


class GapOthers(Tmp):
    """The owner's answers of 2026-12-11, workstream B: after a typed gap, the pack's other words of the same meaning
    (`after.others`), words with their meaning, the word asked left out, whatever letter they begin with; not in the
    exercise's markdown, never in `near`'s raw forms only."""

    def setUp(self):
        super().setUp()
        extra = [F.W("segugio", 700, [("dog", "hound", 3)], pos="noun", gloss="hound", forms=("segugio", "segugi")),
                 F.W("botolo", 710, [("dog", "mutt", 3)], pos="noun", gloss="mutt", forms=("botolo", "botoli")),
                 # shares another meaning of no sentence here: not of the gap's meaning
                 F.W("gattone", 720, [("tomcat", "tomcat", 3)], pos="noun", gloss="tomcat")]
        self.c = self.pack(lambda p: F.italian(p, extra=extra), "it.db")
        self.c.executemany("INSERT INTO syn VALUES (?,?)", [("cane", "segugio"), ("cane", "botolo"),
                                                            ("cane", "gattone")])
        self.c.commit()
        self.cfg = {"lang": "it", "gloss": "en"}

    def find(self, form, sched, want=None, cfg=None):
        for i in range(300):
            ex = wordgen.make(self.c, "cane", sched, dict(self.cfg, **(cfg or {})), set(), "g%d" % i)
            if ex and ex["form"] == form and (want is None or want(ex)):
                return ex
        self.fail("no form %d" % form)

    def test_every_other_word_of_the_meaning_whatever_its_first_letter(self):
        ex = self.find(2, LEARNING)
        others = ex["after"]["others"]
        words = [o["word"] for o in others]
        self.assertEqual(sorted(words), ["botolo", "cagnolino", "segugio"])
        self.assertNotIn("cane", words)
        self.assertEqual({o["word"]: o["meaning"] for o in others},
                         {"segugio": "hound", "botolo": "mutt", "cagnolino": "puppy"})
        self.assertEqual({w[0] for w in words}, {"b", "c", "s"}, "not only the hint's letter")
        self.assertEqual(ex["hint"]["first"] or "c", "c")
        # the same list with or without the hint shown (the mature cloze keeps its first letter)
        mature = self.find(2, MATURE, cfg={"full_sentence": False})
        self.assertEqual(sorted(o["word"] for o in mature["after"]["others"]), sorted(words))

    def test_the_form_that_agrees_beside_the_word(self):
        ex = self.find(2, LEARNING, want=lambda e: e["answer"] == "cani")
        got = {o["word"]: o["form"] for o in ex["after"]["others"]}
        self.assertEqual(got["segugio"], "segugi")
        self.assertEqual(got["botolo"], "botoli")
        self.assertEqual(got["cagnolino"], "", "the pack holds no plural of it: the word alone")
        ex = self.find(2, LEARNING, want=lambda e: e["answer"] == "cane")
        self.assertEqual({o["form"] for o in ex["after"]["others"]}, {""}, "asked as its headword: the words alone")

    def test_the_page_can_mark_the_word_the_learner_typed(self):
        ex = self.find(2, LEARNING, want=lambda e: e["answer"] == "cani")
        keys = {o["word"]: o["keys"] for o in ex["after"]["others"]}
        self.assertIn("segugi", keys["segugio"])
        self.assertEqual(wordgen.judge("it", ex["accept"], ex["near"], "segugi"), "near", "the marking is as it was")

    def test_nothing_of_it_before_the_answer_and_only_on_the_typed_gap(self):
        ex = self.find(2, LEARNING)
        for o in ex["after"]["others"]:
            self.assertNotIn(o["word"], ex["markdown"])
            self.assertNotIn(o["meaning"], ex["markdown"])
        self.assertNotIn("others", self.find(1, None)["after"])
        with mock.patch.object(wordgen, "RULE_GAP_OTHER_WORDS", False):
            self.assertNotIn("others", self.find(2, LEARNING)["after"])

    def test_no_list_where_there_is_no_other_word(self):
        for i in range(200):
            ex = wordgen.make(self.c, "pane", LEARNING, self.cfg, set(), "p%d" % i)
            if ex and ex["form"] == 2:
                self.assertNotIn("others", ex["after"])
                return
        self.skipTest("no typed gap of pane")


# ---------------------------------------------------------------- 16 cue

class Cue(Tmp):
    """fixes.md 16 `cue`: the cue of a sentence with no translation is the dictionary's gloss; failing that, a line
    of the dictionary with three sentences or more -- never a row only the sentences gave."""

    def test_the_gloss_is_the_cue(self):
        c = self.pack(lambda path: F.italian(path, F.solo_words()), "it.db")
        ex = wordgen.make(c, "riva", LEARNING, {"lang": "it", "gloss": "en"}, set(), "l")
        self.assertEqual(ex["cue"], ["shore"])                                     # a0.8.2: shore and bank

    def test_no_gloss_a_dictionary_row_with_three(self):
        c = self.pack(lambda path: F.italian(path, F.solo_words()), "it.db")
        c.execute("UPDATE word SET gloss = '' WHERE key = 'riva'")
        c.execute("UPDATE trans SET dict_sense = 0, n = 3 WHERE key = 'riva' AND trans = 'bank'")
        c.execute("UPDATE trans SET dict_sense = -1 WHERE key = 'riva' AND trans = 'shore'")
        c.commit()
        ex = wordgen.make(c, "riva", LEARNING, {"lang": "it", "gloss": "en"}, set(), "l")
        self.assertEqual(ex["cue"], ["bank"])


# ---------------------------------------------------------------- 18 source-note

class SourceNote(Tmp):
    """fixes.md 18 `source-note`: the line under the exercise before the answer (`footnotes_before`) holds no
    Wiktionary entry's name, title or link; `footnotes` keeps them, for after the answer and for a deck."""

    def test_the_entry_and_the_links_wait(self):
        o = {"source": "wiktionary", "says": "A sentence from a dictionary.", "entry": "cane",
             "licence": "CC BY-SA 4.0"}
        self.assertNotIn("cane", wordgen._note(o, before=True))
        self.assertIn("Wiktionary, cane", wordgen._note(o))
        o = {"source": "solo", "collection": "gutenberg", "says": "A sentence of a book.", "name": "Project Gutenberg",
             "credit": "Il cane nero, by A. Writer", "link": "https://example.org/b/1", "licence": "Public domain"}
        before = wordgen._note(o, before=True)
        for bit in ("Il cane nero", "example.org"):
            self.assertNotIn(bit, before)
            self.assertIn(bit, wordgen._note(o))
        self.assertIn("Project Gutenberg", before)

    def test_the_exercise_sends_both(self):
        c = self.pack(F.italian, "it.db")
        ex = wordgen.make(c, "cane", LEARNING, {"lang": "it", "gloss": "en"}, set(), "s")
        self.assertIn("footnotes_before", ex)
        self.assertTrue(ex["footnotes_before"].startswith("[^o]:"))


# ---------------------------------------------------------------- 8 match-topic

class MatchTopic(Tmp):
    """fixes.md 8 `match-topic`: no topic named over a match; two pack synonyms or two words of one translation are
    never in one match."""

    def matches(self, c, met):
        cfg = {"lang": "it", "gloss": "en", "pictured": None, "met": sorted(met)}
        sched = {"state": {"state": "review", "interval": 30}}
        return [ex for ex in (wordgen.make(c, "cane", sched, cfg, (), "m%d" % i) for i in range(150))
                if ex and ex["form"] == 10]

    def test_no_synonyms_and_no_topic(self):
        c = self.pack(F.italian, "it.db")
        got = self.matches(c, {"cane", "cagnolino", "gatto", "topo", "cavallo", "lupo"})
        self.assertTrue(got)
        for ex in got:
            keys = {r["key"] for r in ex["match"]["rows"]}
            self.assertNotIn("cagnolino", keys)                                    # a0.8.2: now and then beside cane
            self.assertEqual(ex["match"].get("topic") or "", "")
            self.assertNotIn("“", ex["markdown"].split("\n")[1])


# ---------------------------------------------------------------- 29 block-list

class BlockList(Tmp):
    """fixes.md 29 `block-list`: a translation the gloss language's dictionary tags vulgar, offensive or a slur, and a
    word's gloss where every sense is so tagged, are never a meaning, an option or a cue (read from the pack's table
    `register`, absent in a0.8.2's packs); ARASAAC's categories of violence and sex join its flags."""

    REGISTER = "CREATE TABLE IF NOT EXISTS register (key TEXT NOT NULL, trans TEXT NOT NULL DEFAULT '', tags TEXT NOT NULL, " \
               "every INTEGER NOT NULL DEFAULT 0)"

    def test_tagged_rows_are_never_shown(self):
        c = self.pack(F.italian, "it.db")
        c.execute(self.REGISTER)
        c.execute("INSERT INTO trans (key, trans, shown, n, dict_sense, split) VALUES ('gatto', 'brute', 'brute', 9, 0, 0)")
        c.execute("UPDATE trans SET rowid = -rowid WHERE key = 'gatto' AND trans = 'brute'")
        c.execute("INSERT INTO register (key, trans, tags, every) VALUES ('gatto', 'brute', 'offensive,vulgar', 0)")
        c.commit()
        self.assertEqual(wordgen._trans(c, "gatto")[0]["shown"], "brute")
        cfg = {"lang": "it", "gloss": "en"}
        for i in range(60):
            for key in ("gatto", "cane"):
                ex = wordgen.make(c, key, LEARNING, cfg, set(), "b%d" % i, direction="comprehension")
                self.assertNotIn("brute", ex["markdown"])
                self.assertNotIn("brute", ex.get("cue") or [])

    def test_the_gloss_only_where_every_sense_is_tagged(self):
        c = self.pack(lambda path: F.italian(path, F.solo_words()), "it.db")
        c.execute(self.REGISTER)
        c.execute("INSERT INTO register (key, trans, tags, every) VALUES ('riva', '', 'vulgar', 0)")
        c.commit()
        cfg = {"lang": "it", "gloss": "en"}
        self.assertEqual(wordgen.make(c, "riva", LEARNING, cfg, set(), "l")["cue"], ["shore"])     # one sense: kept
        c.execute("UPDATE register SET every = 1")
        c.commit()
        self.assertNotEqual(wordgen.make(c, "riva", LEARNING, cfg, set(), "l")["cue"], ["shore"])

    def test_no_table_no_change(self):
        self.assertTrue(wordgen.gloss_ok({"gloss": "x"}))
        self.assertTrue(wordgen.trans_ok({"trans": "x"}))
        self.assertFalse(wordgen.trans_ok({"register": ("derogatory,ethnic slur", 0)}))
        self.assertTrue(wordgen.trans_ok({"register": ("informal", 1)}))

    def test_a_gloss_the_builder_emptied_draws_what_a_withheld_gloss_draws(self):
        # the owner's answer of 2026-12-12 (wordpack RULE_GLOSS_ITEM_TAGS): a word whose every gloss item is tagged is
        # written with gloss ''; no new state: seed for seed, it is asked as the word whose gloss gloss_ok withholds
        def drawn(c):
            out = []
            for st in (None, LEARNING, MATURE):
                for direction in (None, "comprehension", "production"):
                    for i in range(6):
                        kw = {"direction": direction} if direction else {}
                        try:
                            ex = wordgen.make(c, "riva", st, cfg, set(), "s%d" % i, **kw)
                        except Exception as e:                         # noqa: BLE001 -- the same either way
                            ex = repr(e)
                        out.append(json.dumps(ex, sort_keys=True, ensure_ascii=False, default=str))
            return out
        cfg = {"lang": "it", "gloss": "en"}
        withheld = self.pack(lambda path: F.italian(path, F.solo_words()), "w.db")
        withheld.execute("INSERT INTO register (key, trans, tags, every) VALUES ('riva', '', 'vulgar', 1)")
        withheld.commit()
        emptied = self.pack(lambda path: F.italian(path, F.solo_words()), "e.db")
        emptied.execute("UPDATE word SET gloss = '' WHERE key = 'riva'")
        emptied.commit()
        a, b = drawn(withheld), drawn(emptied)
        self.assertEqual(a, b)
        # (and the gloss did count: the same word with its gloss shown draws otherwise)
        self.assertNotEqual(drawn(self.pack(lambda path: F.italian(path, F.solo_words()), "p.db")), b)

    def test_the_threshold_on_the_senses_any_half_every(self):
        # TRANS_TAGGED_SENSES (the owner's question of 2026-12-12): a row whose word is tagged on a quarter, half and
        # all of its senses (the pack's register.share)
        c = self.pack(F.italian, "it.db")
        for trans, share in (("dog", 0.25), ("cat", 0.5), ("mouse", 1.0)):
            key = {"dog": "cane", "cat": "gatto", "mouse": "topo"}[trans]
            c.execute("INSERT INTO register (key, trans, tags, every, share) VALUES (?, ?, 'vulgar', ?, ?)",
                      (key, trans, int(share == 1), share))
        c.commit()
        rows = {k: wordgen._trans(c, k)[0] for k in ("cane", "gatto", "topo")}
        want = {"any": (False, False, False), "half": (True, False, False), "every": (True, True, False)}
        for th, ok in want.items():
            with mock.patch.object(wordgen, "TRANS_TAGGED_SENSES", th):
                self.assertEqual(tuple(wordgen.trans_ok(rows[k]) for k in ("cane", "gatto", "topo")), ok, th)
        # a row tagged only "derogatory" is never hidden; a pack without the share hides a tagged row at any threshold
        self.assertTrue(wordgen.trans_ok({"register": ("derogatory", 1), "tagged_share": 0.0}))
        for th in ("any", "half", "every"):
            with mock.patch.object(wordgen, "TRANS_TAGGED_SENSES", th):
                self.assertEqual((wordgen.trans_ok({"register": ("vulgar", 0)}),
                                  wordgen.trans_ok({"register": ("vulgar", 1)})), (False, False), th)
        self.assertEqual(wordgen.TRANS_TAGGED_SENSES, "half")          # the default since the owner's answer

    def test_a_row_of_the_words_own_sense_is_judged_by_that_sense_alone(self):
        # the owner, 2026-12-12 (RULE_TRANS_OWN_SENSE): a row that is a sense of the studied word's own dictionary is
        # hidden only where that line is tagged (register.own 1); the gloss word's tags in other senses do not count
        # (buono "good"); a row only the sentences gave (dict_sense -1) is judged by the gloss word's share
        good = {"trans": "good", "dict_sense": 0, "register": ("offensive,slur", 0), "tagged_share": 0.04, "own_sense": 0}
        cock = {"trans": "cazzo", "dict_sense": 1, "register": ("vulgar", 1), "tagged_share": 1.0, "own_sense": 1}
        loose = {"trans": "bullshit", "dict_sense": -1, "register": ("vulgar", 0), "tagged_share": 0.875, "own_sense": -1}
        unread = dict(good, own_sense=-1)
        for th in ("any", "half", "every"):
            with mock.patch.object(wordgen, "TRANS_TAGGED_SENSES", th):
                self.assertTrue(wordgen.trans_ok(good), th)
                self.assertFalse(wordgen.trans_ok(cock), th)
                self.assertEqual(wordgen.trans_ok(loose), th == "every", th)
                self.assertEqual(wordgen.trans_ok(unread), th != "any", th)
        with mock.patch.object(wordgen, "RULE_TRANS_OWN_SENSE", False), mock.patch.object(wordgen, "TRANS_TAGGED_SENSES", "any"):
            self.assertFalse(wordgen.trans_ok(good))                    # as built before his answer
        # TRANS_OWN_SENSE_ALSO, "every" since 2026-12-12: a clean own line's row is still hidden where its gloss word
        # is tagged on every sense (scopare "fuck"), and "good" is not; at "half" also on 6 of 7 (مزخرف "bullshit");
        # with None, never
        self.assertEqual(wordgen.TRANS_OWN_SENSE_ALSO, "every")
        fuck = dict(good, trans="fuck", register=("vulgar", 1), tagged_share=1.0)
        bull = dict(good, trans="bullshit", register=("vulgar", 0), tagged_share=6 / 7)
        self.assertEqual((wordgen.trans_ok(fuck), wordgen.trans_ok(bull), wordgen.trans_ok(good)), (False, True, True))
        with mock.patch.object(wordgen, "TRANS_OWN_SENSE_ALSO", "half"):
            self.assertEqual((wordgen.trans_ok(fuck), wordgen.trans_ok(bull), wordgen.trans_ok(good)), (False, False, True))
        with mock.patch.object(wordgen, "TRANS_OWN_SENSE_ALSO", None):
            self.assertEqual((wordgen.trans_ok(fuck), wordgen.trans_ok(bull), wordgen.trans_ok(good)), (True, True, True))

    def test_the_sentences_of_a_hidden_pairing_go_with_it(self):
        c = self.pack(F.italian, "it.db")
        c.execute("INSERT INTO register VALUES ('banca', 'bench', 'vulgar', 1, 1.0, 1)")
        c.execute("UPDATE trans SET dict_sense = 1 WHERE key = 'banca' AND trans = 'bench'")
        c.commit()
        refs = {s["ref"]: s["trans"] for s in wordgen._sentences(c, "banca")}
        self.assertIn("bench", refs.values())
        cfg = {"lang": "it", "gloss": "en"}
        got = set()
        for st in (None, LEARNING, MATURE):
            for d in ("comprehension", "production"):
                for i in range(15):
                    ex = wordgen.make(c, "banca", st, cfg, set(), "h%d" % i, direction=d)
                    if ex:
                        got.add(ex.get("sentence"))
                        self.assertNotIn("bench", ex["markdown"])
        self.assertTrue(got - {None})
        self.assertFalse({r for r, t in refs.items() if t == "bench"} & got)
        self.assertEqual([wordgen.senses_tagged_enough(x, "half") for x in (0, 0.49, 0.5, 1)], [False, False, True, True])

    def test_a_category_of_violence_is_left_out(self):
        c = self.pack(F.italian, "it.db")
        with mock.patch.object(wordgen, "picture_categories", lambda pid: ["war"] if pid == 2317 else [],
                               create=True):
            self.assertEqual(wordgen._pictures(c, "cane"), [])
            self.assertNotEqual(wordgen._pictures(c, "gatto"), [])


# ---------------------------------------------------------------- the owner's answers of 2026-12-11, A: readings

class Readings(Tmp):
    """Workstream A (TODOs/PROMPT-a0.8.3-words-readings-and-other-answers.md, §3): a word the dictionary leaves unread is
    read by the closed table of affix sounds (lib/wordsound.py affix_sound) and, before it, by the analyzer's reading
    the pack keeps (`reading`); a word still unread keeps one gap at its place; a word's sound is its own or nothing.
    Stand-in dictionaries and a stand-in analyzer: no test reads a real pack, the network or an installed analyzer."""

    FA = [("کردن", "kardan", "verb", "to do", [("کرد", "past stem", "kard")]),
          ("دادن", "dādan", "verb", "to give", [("ده", "present stem", "dah")]),
          ("نیرو", "niru", "noun", "force", []),
          ("پست", "", "noun", "post", []),
          ("پس", "pas", "adv", "then", []),
          ("آنها", "ānhā", "pron", "they", []),
          ("کتاب", "ketāb", "noun", "book", []),
          ("خانه", "xāne", "noun", "house", [])]
    AR = [("بيت", "bayt", "noun", "house", [("البيت", "definite", "al-bayt")]),
          ("شمس", "šams", "noun", "sun", [("الشمس", "definite", "aš-šams")]),
          ("مدرسة", "madrasa", "noun", "school", []),
          ("كتب", "kataba", "verb", "to write", []),
          ("كيلو", "", "noun", "kilo", []),
          ("في", "fī", "prep", "in", [])]

    def setUp(self):
        super().setUp()
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        dictionary(lookup.path_for("fa"), [(h, t, pos, sense, [(h, "", "")] + forms) for h, t, pos, sense, forms in self.FA])
        dictionary(lookup.path_for("ar"), [(h, t, pos, sense, [(h, "", "")] + forms) for h, t, pos, sense, forms in self.AR])

    def line(self, code, text, **kw):
        # a word may carry a fifth item, what the line's popover says of it (a0.8.5): the sound is the fourth
        return [tok[3] for tok in wordgen.sentence_tokens(code, text, **kw)]

    def constant(self, mod, name, value):
        old = getattr(mod, name)
        self.addCleanup(setattr, mod, name, old)
        setattr(mod, name, value)

    def test_persian_affixes_put_back_on_the_stem_s_own_sound(self):
        zw = "\u200c"
        text = "آنها نکرد می" + zw + "دهد نیروهای کتابش خانه" + zw + "ها"
        self.assertEqual(self.line("fa", text), ["ānhā", "nakard", "mi-dahad", "", "ketābaš", "xānehā"])
        self.constant(wordgen, "RULE_TRANSLIT_AFFIX_SOUNDS", False)                    # a0.8.3: the gaps
        self.assertEqual(self.line("fa", text), ["ānhā", "", "", "", "", ""])

    def test_a_word_of_its_own_is_not_another_word_with_an_ending(self):
        # پست is a word the dictionary holds with no sound: not پس "pas" with -at put back
        self.assertEqual(self.line("fa", "آنها پست"), ["ānhā", ""])
        import wordsound
        self.assertEqual(wordsound.affix_sound("fa", "پست"), "pasat")                 # the table alone would say it
        self.assertEqual(wordsound.affix_sound("fa", "پست", {"another entry"}), "")

    def test_a_present_ending_is_never_put_on_an_infinitive(self):
        # a0.8.4 look: هستند and بودند were gaps -- read both as hast + and (right) and as the infinitive هستن + ad,
        # which Persian never writes -- so the line printed "…" for "they are" (cell 1521's رایج هستند)
        import wordsound
        dictionary(lookup.path_for("fa"), [
            ("هستن", "hastan", "verb", "to be", [("هستن", "", ""), ("هست", "present stem", "hast"), ("هستند", "", "")]),
            ("بودن", "budan", "verb", "to be", [("بودن", "", ""), ("بود", "past stem", "bud"), ("بودند", "", "")]),
            ("کردن", "kardan", "verb", "to do", [("کردن", "", ""), ("کن", "present stem", "kon")]),
            ("زدن", "zadan", "verb", "to hit", [("زدن", "", ""), ("زن", "present stem", "zan")])])
        self.assertEqual(wordsound.affix_sound("fa", "هستند"), "hastand")
        self.assertEqual(wordsound.affix_sound("fa", "بودند"), "budand")
        self.assertEqual(wordsound.affix_sound("fa", "کند"), "konad")                 # a present stem in ن keeps -ad
        self.assertEqual(wordsound.affix_sound("fa", "زند"), "zanad")

    def test_the_ezafe_and_a_vowel_s_enclitic(self):
        import wordsound
        # a ی after a vowel: the ezafe's glide or the indefinite, written alike; its sound would need the ezafe
        self.assertEqual(wordsound.affix_sound("fa", "نیروی"), "")
        self.assertEqual(wordsound.affix_sound("fa", "نیروها"), "niruhā")
        # a0.8.5 (the seven points, A2, the owner's yes): ‌ای after ه is the indefinite, said -i
        self.assertEqual(wordsound.affix_sound("fa", "خانه" + "\u200c" + "ای"), "xāne-i")
        self.assertEqual(wordsound.affix_sound("fa", "نیروش"), "")                   # -aš after a vowel: a gap

    def test_the_conjunction_wa_is_not_the_letter_s_name(self):
        # phase-2 review B 19: و is the letter wāw (pos character), its numeral (pos symbol) and the conjunction wa,
        # in Wiktionary's order; a word in running text is the conjunction, never a letter's name or numeral
        dictionary(lookup.path_for("ar"), [("و", "wāw", "character", "the letter", [("و", "", "")]),
                                           ("و", "wāw", "symbol", "the numeral six", [("و", "", "")]),
                                           ("و", "wa", "conj", "and", [("و", "", "")]),
                                           ("في", "fī", "prep", "in", [("في", "", "")])])
        lookup._CONNS.__dict__.clear()
        self.assertEqual(self.line("ar", "في و"), ["fī", "wa"])

    def test_arabic_clitics_and_the_article(self):
        self.assertEqual(self.line("ar", "وبيتها بالبيت والشمس لمدرستها"),
                         ["wa-bayt-hā", "bi-l-bayt", "wa-š-šams", "li-madrasat-hā"])
        # bi- and ka- never stand on a verb (كيلو is not ka- + a verb): its own word with no sound stays a gap
        self.assertEqual(self.line("ar", "كيلو في"), ["", "fī"])

    def test_the_line_keeps_one_gap_per_unread_word_and_the_two_in_three_rule(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        said = wordgen.sentence_reading("fa", "آنها نکرد زیبا کتاب.")["translit"]
        self.assertEqual(said, "ānhā nakard … ketāb.")
        self.assertEqual(wordgen.sentence_reading("fa", "زیبا زیبا زیبا کتاب.")["translit"], "")   # 1 of 4: withheld
        blanked = wordgen.sentence_reading("fa", "آنها نکرد زیبا کتاب.", (0, 4))["translit"]
        self.assertEqual(blanked, "___ nakard … ketāb.")                               # the answer's gap stays apart

    def test_the_pack_s_reading_comes_first_then_the_table(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        text = "آنها نکرد زیبا کتاب."
        at = text.index("زیبا")
        self.assertEqual(wordgen.sentence_reading("fa", text, None, {at: "zibā"})["translit"], "ānhā nakard zibā ketāb.")
        self.constant(wordgen, "RULE_TRANSLIT_PACK_READINGS", False)
        self.assertEqual(wordgen.sentence_reading("fa", text, None, {at: "zibā"})["translit"], "ānhā nakard … ketāb.")

    def test_unread_words_are_what_neither_reads(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        text = "آنها نکرد زیبا کتابش."
        self.assertEqual([text[a:b] for a, b in wordgen.unread_words("fa", text)], ["زیبا"])
        self.assertEqual(wordgen.unread_words("ja", "犬は庭で寝ています。"), [])

    def test_pack_readings_and_an_older_pack(self):
        import sqlite3
        c = sqlite3.connect(os.path.join(self.tmp, "p.db"))
        self.addCleanup(c.close)
        self.assertEqual(wordgen.pack_readings(c, "x"), {})                            # no table: before a0.8.3
        c.execute("CREATE TABLE reading (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL, "
                  "sound TEXT NOT NULL DEFAULT '')")
        h = wordgen.sentence_hash("s")
        c.executemany("INSERT INTO reading VALUES (?,?,?,?)", [(h, 3, 2, "ab"), (h, 7, 2, ""),
                                                               (wordgen.sentence_hash("t"), 3, 2, "cd")])
        self.assertEqual(wordgen.pack_readings(c, "s"), {3: "ab"})
        self.assertNotEqual(wordgen.sentence_hash("s"), wordgen.sentence_hash("t"))


class VowelledArabic(unittest.TestCase):
    """The sound of a fully vowelled Arabic word, by rule (lib/wordsound.py vowelled_ar), and its pausal end."""

    def test_the_rule(self):
        import wordsound
        for written, said in (("الشَّمْسُ", "aš-šamsu"), ("الْكِتَابُ", "al-kitābu"), ("كِتَابٌ", "kitābun"),
                              ("مَدْرَسَةٌ", "madrasatun"), ("كَتَبُوا", "katabū"), ("أَكَلَ", "akala"),
                              ("سَأَلَ", "saʾala"), ("الِاجْتِمَاعِيُّ", "al-ijtimāʿiyyu"), ("هَذَا", "hāḏā"),
                              ("لَكِنَّ", "lākinna"), ("شُكْرًا", "šukran"), ("مُسْتَشْفًى", "mustašfan")):
            self.assertEqual(wordsound.vowelled_ar(written), said, written)
        self.assertEqual(wordsound.vowelled_ar("كتب"), "")                             # unvowelled: nothing said

    def test_the_pausal_end(self):
        import wordsound
        for full, pause in (("kitābun", "kitāb"), ("al-kitābi", "al-kitāb"), ("kataba", "katab"),
                            ("al-ijtimāʿiyyu", "al-ijtimāʿī"), ("katabū", "katabū"), ("šukran", "šukran")):
            self.assertEqual(wordsound.ar_pausal(full), pause, full)


class StandInAnalyzer(unittest.TestCase):
    """What the analyzer's reading of a word is (lib/wordsound.py token_sounds, taken): a stand-in token of the
    analyzer's own classes, never an installed analyzer."""

    def token(self, status, cands, lemma="بَيْت"):
        import analyzer
        cs = [analyzer.Candidate(source="farahidi", rank=i, lemma=lemma, vocalized=v, stem=st, upos=u,
                                 clitics=tuple({"kind": k, "form": f} for k, f in cl))
              for i, (v, st, u, cl) in enumerate(cands)]
        return analyzer.Token(id="t0", start=0, end=6, surface="وبيتها", sentence="s0", candidates=tuple(cs),
                              selection=analyzer.Selection(source="farahidi", lemma=lemma, lemma_status=status))

    def test_chosen_by_the_sentence_and_one_sound(self):
        import analyzer
        import wordsound
        cl = (("proclitic", "وَ"), ("enclitic", "هَا"))
        cases = [("وَبَيْتُهَا", "بَيْت", "NOUN", cl), ("وَبَيْتِهَا", "بَيْت", "NOUN", cl)]   # the case: not said
        st, sounds = wordsound.token_sounds("ar", self.token(analyzer.CONTEXTUAL, cases))
        self.assertEqual(sounds, ["wa-bayt-hā", "wa-bayt-hā"])
        self.assertEqual(wordsound.taken(st, sounds), "wa-bayt-hā")
        st, sounds = wordsound.token_sounds("ar", self.token(analyzer.LEXICAL, cases))
        self.assertEqual(wordsound.taken(st, sounds), "")                              # chosen by frequency: a gap
        self.assertEqual(wordsound.taken(st, sounds, first=True), "wa-bayt-hā")

    def test_candidates_that_sound_differently_leave_a_gap_unless_relaxed(self):
        import analyzer
        import wordsound
        cl = (("proclitic", "وَ"),)
        cases = [("وَكَتَبُوا", "كَتَبُوا", "VERB", cl), ("وَكُتِبُوا", "كُتِبُوا", "VERB", cl)]
        st, sounds = wordsound.token_sounds("ar", self.token(analyzer.CONTEXTUAL, cases, "كَتَبَ"))
        self.assertEqual(sounds, ["wa-katabū", "wa-kutibū"])
        self.assertEqual(wordsound.taken(st, sounds), "")
        old = wordsound.READING_FIRST_CANDIDATE
        self.addCleanup(setattr, wordsound, "READING_FIRST_CANDIDATE", old)
        wordsound.READING_FIRST_CANDIDATE = True
        self.assertEqual(wordsound.taken(st, sounds), "wa-katabū")

    def test_a_verb_keeps_its_vowel_before_its_pronoun_and_ta_marbuta(self):
        import analyzer
        import wordsound
        st, s = wordsound.token_sounds("ar", self.token(analyzer.CONTEXTUAL, [
            ("كَتَبَهَا", "كَتَبَ", "VERB", (("enclitic", "هَا"),))], "كَتَبَ"))
        self.assertEqual(s, ["katabahā"])
        st, s = wordsound.token_sounds("ar", self.token(analyzer.CONTEXTUAL, [
            ("بِنَصِيحَتِهِ", "نَصِيحَة", "NOUN", (("proclitic", "بِ"), ("enclitic", "هِ")))], "نَصِيحَة"))
        self.assertEqual(s, ["bi-naṣīḥat-hi"])
        st, s = wordsound.token_sounds("ar", self.token(analyzer.CONTEXTUAL, [
            ("وَالطَّرِيقَةُ", "طَرِيقَة", "NOUN", (("proclitic", "وَال"),))], "طَرِيقَة"))
        self.assertEqual(s, ["wa-ṭ-ṭarīqa"])

    def test_a_root_s_own_n_is_no_tanwin(self):
        import analyzer
        import wordsound
        for voc, lemma, upos, said in (("الْمُزْمِنُ", "مُزْمِن", "ADJ", "al-muzmin"), ("مَازِنٌ", "مَازِن", "PROPN", "māzin"),
                                       ("كِتَابٌ", "كِتَاب", "NOUN", "kitāb"), ("الِاجْتِمَاعِيُّ", "اِجْتِمَاعِيّ", "ADJ",
                                                                           "al-ijtimāʿī"),
                                       ("يَكْتُبُ", "كَتَبَ", "VERB", "yaktub")):
            art = (("proclitic", "ال"),) if voc.startswith("ال") else ()
            st, s = wordsound.token_sounds("ar", self.token(analyzer.CONTEXTUAL, [(voc, lemma, upos, art)], lemma))
            self.assertEqual(s, [said], voc)

    def test_only_arabic(self):
        import wordsound
        self.assertTrue(wordsound.reads_by_analyzer("ar"))
        self.assertFalse(wordsound.reads_by_analyzer("fa"))
        self.assertEqual(wordsound.analyzer_readings("fa", "x", [(0, 1)]), {})


class PairPageLine(Tmp):
    """The pair's page says, for a Persian or Arabic pack, how many of its sentences keep a word the line cannot read
    and, where the analyzer would read more (Arabic, a pack built without it), the way there (wordjobs._unread)."""

    def pack_with(self, code, rows):
        import wordpack
        c = wordpack.create(os.path.join(self.tmp, code + ".db"))
        self.addCleanup(c.close)
        for i, src in enumerate(("s1", "s2", "s3")):
            c.execute("INSERT INTO sent (key, source, src, dst, form, at, len, level, words, ref) "
                      "VALUES ('k', 1, ?, '', '', 0, 1, 1, 5, ?)", (src, "r%d" % i))
        c.executemany("INSERT INTO reading VALUES (?,?,?,?)", [(wordgen.sentence_hash(r[0]),) + r[1:] for r in rows])
        return c

    def test_the_counts_and_the_analyzer(self):
        import analyzer
        import wordjobs
        c = self.pack_with("ar", [("s1", 0, 2, ""), ("s1", 3, 2, ""), ("s2", 0, 2, "")])
        with mock.patch.object(analyzer, "available", lambda code, *a, **k: False):
            self.assertEqual(wordjobs._unread(c, "ar"), {"lines": 2, "of": 3, "by_analyzer": 0,
                                                          "analyzer": "not installed"})
        with mock.patch.object(analyzer, "available", lambda code, *a, **k: True):
            self.assertEqual(wordjobs._unread(c, "ar")["analyzer"], "installed")
        c.execute("UPDATE reading SET sound = 'x' WHERE src_h = ?", (wordgen.sentence_hash("s2"),))
        self.assertEqual(wordjobs._unread(c, "ar"), {"lines": 1, "of": 3, "by_analyzer": 1, "analyzer": ""})
        fa = self.pack_with("fa", [("s1", 0, 2, "")])
        self.assertEqual(wordjobs._unread(fa, "fa"), {"lines": 1, "of": 3, "by_analyzer": 0, "analyzer": ""})
        it = self.pack_with("it", [])
        self.assertIsNone(wordjobs._unread(it, "it"))

    def test_an_older_pack_says_nothing_and_is_behind(self):
        import sqlite3
        import wordjobs
        import wordpack
        c = sqlite3.connect(os.path.join(self.tmp, "old.db"))
        self.addCleanup(c.close)
        c.execute("CREATE TABLE sent (src TEXT)")
        self.assertIsNone(wordjobs._unread(c, "ar"))
        self.assertIn("read more of the words in the transliteration line", wordpack.rules_lacked({"rules": "2"}))


if __name__ == "__main__":
    unittest.main()
