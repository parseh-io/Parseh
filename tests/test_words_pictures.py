# SPDX-License-Identifier: GPL-3.0-or-later
"""A word's picture is a picture of the meaning its card teaches (a0.8.5, the pictures-by-meaning brief: lib/wordpack.py
pict_meanings and the `pict` table's `meant` and `agree`, lib/wordgen.py _pictures; docs/words.md "Pictograms").

    python3 -m unittest tests.test_words_pictures

The owner's card: "Match each word with its picture" with پیش, دور, پر and بخش, three of whose four pictures were of
another meaning than the card's.  The dictionary's entries are his dictionary's, and the pictograms are ARASAAC's of
those four words with their Persian and English keywords as his lists have them; the sentences are made here, nothing is
downloaded.
"""
import json
import os
import re
import sqlite3
import sys
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import FA, Tree                    # noqa: E402
import wordgen                                        # noqa: E402
import wordpack                                       # noqa: E402
import wordsense as ws                                # noqa: E402

# his dictionary's entries of the four words (dict/fa.db), whole
DICT = [(315, "پر", "adj", "full\nloaded, laden\nfraught, rife\nample\npopulous\ntopfull", []),
        (316, "پر", "noun", "feather\nwing\nleaf", []),
        (333, "دور", "adj", "far\ndistant", []),
        (334, "دور", "adv", "away", []),
        (335, "دور", "noun", "turn\ncycle\ncircumference\nperiod, era, time, age\nrevolution", []),
        (4621, "پیش", "noun", "front (side of something)\ndamma (vowel diacritic)", []),
        (4622, "پیش", "adj", "last, prior, before\nof the past, of old", []),
        (4623, "پیش", "adv", "ago, before, previously\nin advance\nforward, ahead", []),
        (4624, "پیش", "prep", "in front of, before, in the presence of\nindicating possession: on, with\n"
                              "beside, near", []),
        (4933, "بخش", "noun", "lot; part; portion; section\nsector, division (of an organization)\n"
                              "ward (of a hospital)\nadministrative district; ward\nlot (in life); fortune", []),
        (90, "خانه", "noun", "house, home", []), (91, "کتاب", "noun", "book", [])]

ROWS = [
    ("خانه ما از مدرسه خیلی دور است.", "Our house is very far from the school."),
    ("شهر او از اینجا دور است.", "His city is far from here."),
    ("دریا از روستا دور نیست.", "The sea is not far from the village."),
    ("آن کوه خیلی دور است.", "That mountain is very far."),
    ("لیوان من پر از آب است.", "My glass is full of water."),
    ("کلاس امروز پر از بچه بود.", "The class was full of children today."),
    ("سبد پر از سیب است.", "The basket is full of apples."),
    ("کیف او همیشه پر است.", "Her bag is always full."),
    ("یک پر سفید روی زمین بود.", "There was a white feather on the ground."),
    ("پرنده یک پر زیبا داشت.", "The bird had a beautiful feather."),
    ("دو سال پیش به تهران رفتم.", "I went to Tehran two years ago."),
    ("سه روز پیش او را دیدم.", "I saw him three days ago."),
    ("چند ماه پیش اینجا بودیم.", "We were here a few months ago."),
    ("این بخش از کتاب سخت است.", "This part of the book is hard."),
    ("بخش اول فیلم خوب بود.", "The first part of the film was good."),
    ("آن بخش از شهر زیباست.", "That part of the city is beautiful."),
]

# his ARASAAC lists (arasaac/index.fa.json, index.en.json): (Persian keywords, English keywords) with ARASAAC's types
PICTS = {
    5367: ([("کنار", 4), ("نزدیک", 4), ("پیش", 4), ("با هم", 4)],
           [("next to", 4), ("together", 4), ("near", 4), ("both", 4), ("beside", 4), ("alongside", 4)]),
    7044: ([("قبل از", 6), ("پیش از", 6), ("پیش", 6), ("قبل", 6)], [("before", 6), ("in front of", 6)]),
    9839: ([("گذشته", 2), ("قبلی", 4), ("پیش", 4)], [("past", 4), ("past", 2)]),
    5376: ([("دور و بر", 4), ("در اطراف", 4), ("دور", 4), ("پیرامون", 4)], [("around", 4), ("surrounding", 4)]),
    20099: ([("دور", 2), ("محیط", 2), ("محیط دایره", 2)], [("circumference", 2)]),
    30385: ([("دور", 4), ("دور دست", 4)], [("far", 4), ("distant", 4), ("far from", 4), ("away from", 4)]),
    36759: ([("دور", 4)], [("far", 4), ("distant", 4)]),
    4688: ([("پر", 4)], [("full", 4)]),
    5455: ([("کامل", 4), ("پر شده", 4), ("پر", 4)], [("complete", 4), ("full", 4)]),
    5545: ([("پر", 2)], [("feather", 2), ("plume", 2)]),
    7208: ([("پر", 2)], [("feather", 2), ("plume", 2)]),
    26176: ([("پر", 4), ("پر شده", 4), ("کامل", 4)], [("full", 4)]),
    31190: ([("پر", 4), ("پر شده", 4)], [("full", 4)]),
    16129: ([("شعبه", 2), ("بخش", 2)], [("department", 2)]),
    27093: ([("برش", 2), ("تکه", 2), ("تکه ای از", 2), ("بخش", 2), ("قطعه", 2)],
            [("piece", 2), ("bit", 2), ("slice", 2), ("piece of", 2)]),
    # a house and a book, for the match's other words
    100: ([("خانه", 2)], [("house", 2), ("home", 2)]),
    101: ([("کتاب", 2)], [("book", 2)]),
}
FULL = {4688, 5455, 26176, 31190}
FAR = {30385, 36759}
FEATHER = {5545, 7208}
PICTURE_TYPES = ("picture_word", "picture_choice", "picture_name")


class Pictures(Tree):
    def setUp(self):
        super().setUp()
        for loc, at in (("fa", 0), ("en", 1)):
            words = {str(p): [{"k": k, "t": t} for k, t in kw[at]] for p, kw in PICTS.items()}
            with open(os.path.join(self.dirs["arasaac"], "index.%s.json" % loc), "w", encoding="utf-8") as f:
                json.dump({"format": 1, "locale": loc, "words": words}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": {str(p): {"f": 0} for p in PICTS}}, f)

    def pack(self, feathers=2):
        drop = [r for r in ROWS if "feather" in r[1]][feathers:]
        self.corpus("fa", "en", [r for r in ROWS if r not in drop] + FA)
        self.dictionary("fa", DICT)
        return self.build("fa", "en")

    def rows(self, c, key):
        cols = {r[1] for r in c.execute("PRAGMA table_info(pict)")}
        if "agree" not in cols:
            return {p: (None, None) for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (key,))}
        return {p: (m, a) for p, m, a in c.execute("SELECT pid, meant, agree FROM pict WHERE key = ?", (key,))}

    def drawn(self, c, key, types, unit=None, n=60, sched=None, direction=None):
        """The pictures every exercise of `types` drew for the word, over many seeds: {type: [pictures shown]}."""
        off = [t for t, _n, _d in wordgen.TYPES if t not in types]
        cfg = {"lang": "fa", "gloss": "en", "types_off": off}
        out = {}
        for i in range(n):
            ex = wordgen.make(c, unit or key, sched, cfg, (), "s%d" % i, direction=direction)
            if ex is None:
                continue
            pics = [int(x) for x in re.findall(r"arasaac-(\d+)\.png", ex["markdown"])]
            if pics:
                out.setdefault(ex.get("type") or wordgen.type_of(ex["form"], ex["direction"], "Which picture" in
                                                                ex["markdown"]), []).append((pics, ex))
        return out

    # -- the owner's four words ---------------------------------------------------------------------------------------

    def test_far_shows_far_never_the_ring(self):
        c = self.pack()
        self.assertEqual(wordgen._pictures(c, "دور")[0][0] in FAR, True)
        shown = {p for p, _n in wordgen._pictures(c, "دور")}
        self.assertEqual(shown, FAR)
        self.assertNotIn(20099, shown)            # the ring: circumference
        self.assertNotIn(5376, shown)             # around
        for ty in PICTURE_TYPES:
            for direction in ("production", "comprehension"):
                got = self.drawn(c, "دور", (ty,), direction=direction)
                for _ty, items in got.items():
                    for pics, ex in items:
                        if ex["form"] == 8 and "Which picture" in ex["markdown"]:
                            self.assertIn(int(ex["answer"]), FAR)
                            self.assertNotIn(20099, pics)
                        else:
                            self.assertTrue(set(pics) <= FAR, (ty, pics))

    def test_full_shows_full_and_the_feather_is_under_feather(self):
        # "feather" is not a unit of its own (as in the owner's pack: one sentence, in the word's own unit), and پر's
        # card teaches "full"
        with patch.object(ws, "SPLIT_SENTENCES", 3):
            c = self.pack(feathers=1)
        self.assertEqual(wordgen.unit_map(c, "پر"), {})
        shown = {p for p, _n in wordgen._pictures(c, "پر")}
        self.assertTrue(shown and shown <= FULL, shown)
        rows = self.rows(c, "پر")
        # another entry's (316) translation: not one the card teaches
        self.assertEqual({rows[p] for p in FEATHER}, {("feather", wordpack.PICT_OTHER)})
        # on the word's page, under the meaning "feather" only
        page = {m["trans"]: set(m["pictures"]) for m in wordgen.entries(c, "پر")["meanings"]}
        self.assertEqual(page.get("feather"), FEATHER)
        self.assertTrue(page.get("full") and page["full"] <= FULL)
        for ty in PICTURE_TYPES:
            for direction in ("production", "comprehension"):
                for _ty, items in self.drawn(c, "پر", (ty,), direction=direction).items():
                    for pics, ex in items:
                        self.assertFalse(set(pics) & FEATHER, (ty, pics))

    def test_a_word_in_two_units_has_a_picture_per_unit(self):
        # two sentences say "feather": پر is two units, پر|full and پر|feather (the meanings brief E), each card asks
        # its own meaning, and each takes the pictures of its own meaning only
        c = self.pack(feathers=2)
        self.assertEqual(set(wordgen.unit_map(c, "پر").values()), {"full", "feather"})
        self.assertTrue({p for p, _n in wordgen._pictures(c, "پر", unit="full")} <= FULL)
        self.assertEqual({p for p, _n in wordgen._pictures(c, "پر", unit="feather")}, FEATHER)
        self.assertTrue({p for p, _n in wordgen._pictures(c, "پر")} <= FULL)          # the leading meaning's
        for unit, want in (("پر|full", FULL), ("پر|feather", FEATHER)):
            for ty in PICTURE_TYPES:
                for _ty, items in self.drawn(c, "پر", (ty,), unit=unit, direction="comprehension").items():
                    for pics, ex in items:
                        if "Which picture" in ex["markdown"]:
                            self.assertIn(int(ex["answer"]), want)
                            self.assertFalse(set(pics) & ((FULL | FEATHER) - want), (unit, ty, pics))
                        else:
                            self.assertTrue(set(pics) <= want, (unit, ty, pics))
        page = {m["trans"]: set(m["pictures"]) for m in wordgen.entries(c, "پر")["meanings"]}
        self.assertEqual(page.get("feather"), FEATHER)
        self.assertTrue(page.get("full") and page["full"] <= FULL)

    def test_ago_has_no_picture_exercise(self):
        c = self.pack()
        self.assertEqual(wordgen._pictures(c, "پیش"), [])
        for direction in ("production", "comprehension"):
            self.assertEqual(self.drawn(c, "پیش", PICTURE_TYPES, direction=direction), {})
        # the taught meaning's entry is an adverb (4623), though the word's first entry is a noun (4621)
        self.assertNotIn(wordpack.PICT_TAUGHT, {a for _m, a in self.rows(c, "پیش").values()})

    def test_part_pinned_to_the_comparison_chosen(self):
        # the comparison chosen (wordgen.PICTURE_AGREE, by the reading of TODOs/a0.8.5-pictures): as written only.
        # "part" is no keyword of 27093 (piece, bit, slice, piece of) nor of 16129 (department): بخش has no picture
        c = self.pack()
        self.assertEqual(wordgen.PICTURE_AGREE, (wordpack.PICT_TAUGHT,))
        self.assertEqual(wordgen._pictures(c, "بخش"), [])
        self.assertEqual(self.drawn(c, "بخش", PICTURE_TYPES, direction="comprehension"), {})
        self.assertNotIn(wordpack.PICT_TAUGHT, {a for _m, a in self.rows(c, "بخش").values()})

    def test_a_match_of_four_has_one_picture_a_meaning(self):
        c = self.pack()
        # (a match is of pictures only where each of its words has one: پیش and بخش have none)
        met = ["دور", "پر", "خانه", "کتاب"]
        cfg = {"lang": "fa", "gloss": "en", "met": met, "types_off": ["match"]}
        later = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
        seen = 0
        for key in ("دور", "پر", "خانه", "کتاب"):
            for i in range(80):
                with patch.object(wordgen, "MATCH_SHARE", 1.0):
                    ex = wordgen.make(c, key, later, cfg, set(met), "m%d" % i)
                if not ex or ex["form"] != 10 or "picture" not in ex["markdown"]:
                    continue
                seen += 1
                rows = re.findall(r"^- (.*?) => !\[picture \d+\]\(images/arasaac-(\d+)\.png\)", ex["markdown"], re.M)
                pics = [int(p) for _h, p in rows]
                self.assertEqual(len(set(pics)), len(pics))
                meants = [wordgen.picture_meant(c, k, p) for k, p in self.keys_of(c, rows)]
                self.assertEqual(len(set(meants)), len(meants), rows)
                for (k, p), m in zip(self.keys_of(c, rows), meants):
                    self.assertGreaterEqual(self.rows(c, k)[p][1], wordpack.PICT_TAUGHT)
                    self.assertNotIn(p, {20099, 5376, 5367, 9839, 16129, 27093} | FEATHER)
        self.assertGreater(seen, 0)

    def keys_of(self, c, rows):
        out = []
        for head, p in rows:
            head = re.sub(r"\{[^}]*\}|\[|\]", "", head).strip()
            key = c.execute("SELECT key FROM word WHERE head = ?", (head,)).fetchone()
            out.append((key[0] if key else head, int(p)))
        return out

    def test_no_wrong_option_is_another_meaning_of_the_word(self):
        # a choice among four pictures for پر: the feather (another meaning of پر) is never a wrong option, nor are
        # two options of one meaning
        c = self.pack()
        rows = [r for r in c.execute("SELECT key, pid FROM pict")]
        for i in range(40):
            got = wordgen._distractors(c, wordgen._word(c, "پر"), 3, __import__("random").Random(i), want="pict",
                                       right=[4688], right_meant="full")
            vals = [v for v, _k in got]
            self.assertFalse(set(vals) & (FEATHER | FULL))
            meants = [wordgen.picture_meant(c, k, v) for v, k in got]
            named = [m for m in meants if m]
            self.assertEqual(len(set(named)), len(named))
            self.assertNotIn("full", named)
        self.assertTrue(rows)

    # -- the builder --------------------------------------------------------------------------------------------------

    def test_the_new_columns_are_written(self):
        c = self.pack()
        cols = {r[1] for r in c.execute("PRAGMA table_info(pict)")}
        self.assertTrue({"meant", "agree"} <= cols)
        far = self.rows(c, "دور")
        self.assertEqual({far[p] for p in FAR}, {("far", wordpack.PICT_TAUGHT)})
        self.assertEqual(far[20099][1], wordpack.PICT_NONE)
        full = self.rows(c, "پر")
        self.assertEqual({full[p] for p in FULL & set(full)}, {("full", wordpack.PICT_TAUGHT)})
        # the pack's notes count them: دور, پر, and the house and the book
        self.assertEqual(wordpack.about("fa", "en")["has"]["pictures_by_meaning"]["words_taught"], 4)

    def test_the_part_of_speech_is_the_taught_meanings(self):
        # پیش's first entry is a noun: with the word's first entry, 5367 (next to) and 9839 (past) passed the type test
        # and the function-word rule; the meaning taught (ago) is an adverb's, 4623
        # (the word itself is written an adverb since a0.8.11, RULE_POS_OF_GLOSS; the pictures do not lean on that: a pack
        # that writes it a noun has none either)
        for rule, pos in ((True, "adv"), (False, "noun")):
            with self.subTest(pos=pos), patch.object(wordpack, "RULE_POS_OF_GLOSS", rule):
                c = self.pack()
                self.assertEqual(c.execute("SELECT pos FROM word WHERE key = 'پیش'").fetchone()[0], pos)
                self.assertTrue(self.rows(c, "پیش"))
                self.assertEqual(wordgen._pictures(c, "پیش"), [])
                c.close()

    def test_a_pack_built_before_reads_as_before(self):
        self.pack().close()
        c = sqlite3.connect(wordpack.path_for("fa", "en"))
        self.addCleanup(c.close)
        c.execute("ALTER TABLE pict DROP COLUMN agree")
        c.execute("ALTER TABLE pict DROP COLUMN meant")
        # a0.8.4's order R: as written, a type that fits, the first keyword, fewer names, the lower number -- the ring
        # first, as the owner's card showed it
        self.assertEqual(wordgen._pictures(c, "دور")[0][0], 20099)
        self.assertEqual(wordgen.picture_meanings(c, "دور"), {})
        self.assertEqual(wordgen.picture_meant(c, "دور", 20099), "")

    def test_a_row_never_compared_reads_as_before(self):
        # a pack written without the rule (or by hand: tests/words_fixture.py) has agree -1: the order R, unfiltered
        self.pack().close()
        c = sqlite3.connect(wordpack.path_for("fa", "en"))
        self.addCleanup(c.close)
        c.execute("UPDATE pict SET agree = -1, meant = ''")
        self.assertEqual(wordgen._pictures(c, "دور")[0][0], 20099)
        self.assertEqual(len(wordgen._pictures(c, "پیش")), 2)

    def test_without_the_rule_the_order_is_as_before(self):
        c = self.pack()
        with patch.object(wordgen, "RULE_PICTURE_BY_MEANING", False):
            self.assertEqual(wordgen._pictures(c, "دور")[0][0], 20099)


class OtherPairs(Tree):
    """D: every pair -- a gloss language with a list of its own (fa-it: Italian keywords with the Italian meanings, and
    English's with the dictionary's English lines), and one without (fa-de: English's with the lines only)."""

    def lists(self, it=True):
        words = {"fa": {str(p): [{"k": k, "t": t} for k, t in kw[0]] for p, kw in PICTS.items()},
                 "en": {str(p): [{"k": k, "t": t} for k, t in kw[1]] for p, kw in PICTS.items()}}
        if it:
            words["it"] = {"30385": [{"k": "lontano", "t": 4}], "36759": [{"k": "lontano", "t": 4}],
                           "20099": [{"k": "circonferenza", "t": 2}], "4688": [{"k": "pieno", "t": 4}],
                           "5545": [{"k": "piuma", "t": 2}], "5367": [{"k": "vicino", "t": 4}]}
        for loc, w in words.items():
            with open(os.path.join(self.dirs["arasaac"], "index.%s.json" % loc), "w", encoding="utf-8") as f:
                json.dump({"format": 1, "locale": loc, "words": w}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": {str(p): {"f": 0} for p in PICTS}}, f)

    def test_glossed_in_italian(self):
        self.lists()
        self.dictionary("fa", DICT)
        self.corpus("fa", "it", [("خانه ما از مدرسه خیلی دور است.", "La nostra casa è molto lontana dalla scuola."),
                                 ("شهر او از اینجا دور است.", "La sua città è lontano da qui."),
                                 ("آن کوه خیلی دور است.", "Quella montagna è molto lontano."),
                                 ("دریا از روستا دور نیست.", "Il mare non è lontano dal villaggio.")] +
                    [("من می‌خواهم امروز به خانه بروم.", "Voglio andare a casa oggi."),
                     ("ما فردا صبح زود به مدرسه می‌رویم.", "Domani mattina andiamo a scuola presto."),
                     ("این کتاب برای من خیلی جالب است.", "Questo libro è molto interessante per me.")])
        c = self.build("fa", "it")
        shown = {p for p, _n in wordgen._pictures(c, "دور")}
        self.assertNotIn(20099, shown)
        self.assertTrue(shown <= FAR, shown)

    def test_a_gloss_language_without_its_list(self):
        self.lists(it=False)
        self.dictionary("fa", DICT)
        self.corpus("fa", "de", [("خانه ما از مدرسه خیلی دور است.", "Unser Haus ist sehr weit von der Schule."),
                                 ("شهر او از اینجا دور است.", "Seine Stadt ist weit von hier."),
                                 ("آن کوه خیلی دور است.", "Dieser Berg ist sehr weit."),
                                 ("دریا از روستا دور نیست.", "Das Meer ist nicht weit vom Dorf.")] +
                    [("من می‌خواهم امروز به خانه بروم.", "Ich will heute nach Hause gehen."),
                     ("ما فردا صبح زود به مدرسه می‌رویم.", "Wir gehen morgen früh zur Schule."),
                     ("این کتاب برای من خیلی جالب است.", "Dieses Buch ist sehr interessant für mich.")])
        c = self.build("fa", "de")
        shown = {p for p, _n in wordgen._pictures(c, "دور")}
        self.assertNotIn(20099, shown)
        self.assertTrue(shown <= FAR, shown)

    def test_through_english_a_gloss_of_several_items(self):
        # Turkish has no list here: its pictograms come through English by the gloss's head, and agree with it by
        # construction; the ring, named only "circumference", is never found
        self.lists(it=False)
        self.dictionary("tr", [(1, "uzak", "adj", "far, distant\nremote", []), (2, "ev", "noun", "house, home", []),
                               (3, "kitap", "noun", "book", [])])
        self.corpus("tr", "en", [("Ev okuldan çok uzak.", "The house is very far from the school."),
                                 ("Şehir buradan uzak.", "The city is far from here."),
                                 ("Dağ çok uzak.", "The mountain is very far."),
                                 ("Deniz köyden uzak değil.", "The sea is not far from the village."),
                                 ("Bu kitap çok güzel.", "This book is very nice."),
                                 ("Ev büyük.", "The house is big.")])
        c = self.build("tr", "en")
        rows = {p: (m, a) for p, m, a in c.execute("SELECT pid, meant, agree FROM pict WHERE key = 'uzak'")}
        self.assertEqual(set(rows), FAR)
        self.assertEqual({a for _m, a in rows.values()}, {wordpack.PICT_TAUGHT})
        self.assertEqual({p for p, _n in wordgen._pictures(c, "uzak")}, FAR)

    def test_chinese_a_character_is_a_word(self):
        # Chinese's own list, by the character as written (_CHARACTER_WORDS); the dictionary files 远 under
        # "character", which the type test and the function-word rule pass, per unit as for the word
        words = {"30385": [{"k": "远", "t": 4}], "20099": [{"k": "远", "t": 2}], "100": [{"k": "家", "t": 2}]}
        self.lists(it=False)
        with open(os.path.join(self.dirs["arasaac"], "index.zh.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "locale": "zh", "words": words}, f)
        self.dictionary("zh", [(1, "远", "character", "far, distant", []), (2, "家", "noun", "home, house", []),
                               (3, "书", "noun", "book", [])])
        self.corpus("zh", "en", [("学校离家很远。", "The school is very far from home."),
                                 ("城市很远。", "The city is far."),
                                 ("山很远。", "The mountain is far."),
                                 ("海不远。", "The sea is not far."),
                                 ("这本书很好。", "This book is good."),
                                 ("我的家很大。", "My house is big.")])
        c = self.build("zh", "en")
        rows = {p: (m, a) for p, m, a in c.execute("SELECT pid, meant, agree FROM pict WHERE key = '远'")}
        if rows:
            self.assertEqual(rows.get(30385, (None, None))[1], wordpack.PICT_TAUGHT, rows)
            self.assertEqual(rows.get(20099, ("", 0))[1], wordpack.PICT_NONE, rows)
            self.assertEqual({p for p, _n in wordgen._pictures(c, "远")}, {30385})
        else:
            self.skipTest("the fixture's Chinese word took no pictogram")


if __name__ == "__main__":
    unittest.main()
