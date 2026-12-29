# SPDX-License-Identifier: GPL-3.0-or-later
"""A function word is taught as the function word it is (a0.8.5, TODOs/PROMPT-a0.8.5-words-function-words.md A to C:
lib/wordsense.py, lib/wordpack.py; docs/words.md "A meaning is earned", "A function word's meaning").

    python3 -m unittest tests.test_words_function_words

The owner's cases, made here: در taught *door, lid* and never *in*; و taught *two*; جان *life, john*; «می دانم» (the
verb's prefix written apart) filed under می *wine*.  The lines are Wiktionary's, the sentences fixtures."""
import os
import shutil
import sqlite3
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import FA, FakeAnalyzer, Tree      # noqa: E402
import analyzer                                       # noqa: E402
import wordgen                                        # noqa: E402
from test_words_meanings import index                 # noqa: E402
import wordpack                                       # noqa: E402
import wordsense as ws                                # noqa: E402

# Wiktionary's Persian و and در, as the owner's dictionary has them
VA = ("expressing two elements to be taken together or in addition to each other:\nconnecting words to each other: "
      "and\nconnecting two clauses: and\nconnecting certain numbers: and\ncombining numbers in addition")
DAR_PREP = "at, in, inside, within\nin, on; used of time units.\nby, per"


class Lines(unittest.TestCase):
    """A and B's cause, in a line's reading."""

    def test_a_closed_class_line_names_its_small_word(self):
        gx = index()
        self.assertIn(gx.fold("in"), ws.line_names("at, in, inside, within", gx, closed=True)[0])
        self.assertIn(gx.fold("and"), ws.line_names("connecting words to each other: and", gx, closed=True)[0])

    def test_a_small_word_the_index_does_not_count_common_is_still_small(self):
        # en-it's "or": the Italian index of a small fixture does not count "o" among its commonest words; the line
        # names it as a small word all the same, and the sorter keeps it
        gx = ws.GlossIndex("it")
        dsts = ["Vieni o resti?", "Tè o caffè?", "Oggi o domani.", "Il cane e il gatto."]
        for d in dsts:
            gx.add(d)
        got = ws.find(dsts[:3], gx, senses=[(0, "o, od, oppure")], closed_lines=frozenset({0}))
        self.assertEqual([(t.trans, t.small) for t in got][:1], [("o", True)])

    def test_a_line_that_is_one_word_alone_names_it(self):
        # یک "one", چطور "how": a line that is the word alone is the dictionary's whole gloss, though the word is one
        # of the gloss language's commonest (the full fa-en taught یک "single" and چطور nothing)
        dsts = ["I have one brother.", "One day he came.", "Give me one apple.", "We have one car.",
                "How are you?", "How did he come?", "I know how he did it."]
        gx = index(dsts + ["The cat and the dog."])
        self.assertEqual(ws.line_names("one", gx)[0], [gx.fold("one")])
        got = ws.find(dsts[:4], gx, senses=[(0, "one")])
        t = next((t for t in got if t.trans == gx.fold("one")), None)
        self.assertTrue(t is not None and t.small, got)
        # (the full English index counts "how" among its commonest words, as this fixture's is too small to)
        stop = gx.stop()
        gx.stop = lambda: frozenset(stop | {gx.fold("how")})
        got = ws.find(dsts[4:], gx, senses=[(0, "how"), (1, "how about, what about")])
        t = next((t for t in got if t.trans == gx.fold("how")), None)
        self.assertTrue(t is not None and t.small, got)
        # a content word's one-word line ("hour", "shiny") is no small word: ساعت kept "hour" on two drawn sentences
        # beside "watch" (the full fa-en lost "hour", "true", "shiny" to the stray-small rule when it was marked)
        hd = ["What time is it by your watch?", "My watch is slow.", "I waited an hour.", "He came an hour later."]
        gx2 = index(hd + ["The cat and the dog."])
        got = ws.find(hd, gx2, senses=[(0, "watch"), (1, "hour")])
        self.assertFalse(any(t.small for t in got), [(t.trans, t.small) for t in got])
        # a dialect's one-word line is not the word's own (می "but", a dialect's conjunction: `unmarked`)
        got = ws.find(dsts[4:] + ["But he came."], gx, senses=[(0, "wine"), (1, "how")], unmarked=frozenset({0}))
        self.assertFalse(any(t.small for t in got), [(t.trans, t.small) for t in got])
        # a longer line names its common words as before: not alone, not small
        got = ws.find(dsts[4:], gx, senses=[(0, "in what way, how")])
        self.assertFalse(any(t.small for t in got), got)

    def test_a_line_of_common_words_alone_names_them(self):
        # هم "also, too; (in negative constructions) either, neither": every word of its first part is one of the
        # gloss language's commonest, alone: the dictionary's whole gloss (the full fa-en taught هم "even" first and
        # "also" not at all)
        dsts = ["He also came.", "I also know it.", "Me too.", "She came too.", "Even he knows."]
        gx = index(dsts + ["The cat and the dog."])
        # (the full English index counts "too" among its commonest words and not "also": the full fa-en dropped "too",
        # 194 sentences, though the line lists it alone)
        stop = gx.stop()
        gx.stop = lambda: frozenset(stop | {gx.fold("too")})
        self.assertNotIn(gx.fold("also"), ws.common_keys(gx))
        got = ws.find(dsts, gx, senses=[(0, "also, too; (in negative constructions) either, neither"),
                                        (1, "even; often with hatta")])
        t = next((t for t in got if t.trans in (gx.fold("also"), gx.fold("too"))), None)
        self.assertTrue(t is not None and (t.small or t.trans not in ws.common_keys(gx)), got)
        dsts2 = [d for d in dsts if "also" not in d]
        got = ws.find(dsts2, gx, senses=[(0, "also, too; (in negative constructions) either, neither"),
                                         (1, "even; often with hatta")])
        t = next((t for t in got if t.trans == gx.fold("too")), None)
        self.assertTrue(t is not None and t.small, got)
        # a part of several words, or a content word among them, is a longer line: as before
        got = ws.find(dsts, gx, senses=[(0, "also, in addition")])
        self.assertFalse(any(t.small for t in got), got)

    def test_a_closed_class_line_s_word_is_small_whatever_the_index_counts(self):
        # en-it but: its conjunction's line names "ma, però, tuttavia"; the Italian index does not count ma among its
        # small words, so "ma" was no small word and the preposition's page left the word out (a stray "che" of the
        # corpus had kept it before); here English plays Italian with a word the index counts nowhere
        dsts = ["Nevertheless he came.", "Nevertheless she went.", "He was tired; nevertheless he ran."]
        gx = index(dsts + ["The cat and the dog."])
        self.assertNotIn(gx.fold("nevertheless"), gx.stop() | ws.common_keys(gx) | gx.noise())
        got = ws.find(dsts, gx, senses=[(0, "nevertheless, yet")], closed_lines=frozenset({0}))
        t = next((t for t in got if t.trans == gx.fold("nevertheless")), None)
        self.assertTrue(t is not None and t.small, got)

    def test_a_content_line_never_names_one(self):
        gx = index()
        self.assertNotIn(gx.fold("in"), ws.line_names("at, in, inside, within", gx)[0])
        self.assertNotIn(gx.fold("the"), ws.line_names("the", gx)[0])

    def test_the_gloss_after_the_colon(self):
        # "connecting two clauses: and" explains, then glosses: it names "and", never "two" or "clauses"
        gx = index()
        for line in VA.split("\n"):
            got = ws.line_names(line, gx)[0]
            self.assertFalse({gx.fold("two"), gx.fold("number"), gx.fold("clause")} & set(got), (line, got))
        self.assertEqual(ws.line_names("expressing two elements to be taken together or in addition to each "
                                       "other:", gx, closed=True)[0], [])
        # a short gloss that heads the lines under it is still the word's: رفیق "a companion:", بلند شدن "to rise, in
        # particular:" (the full fa-en lost both meanings when every line ending at its colon named nothing)
        self.assertIn(gx.fold("companion"), ws.line_names("a companion:", gx)[0])
        self.assertIn(gx.fold("rise"), ws.line_names("to rise, in particular:", gx)[0])


class Floor(unittest.TestCase):
    """A small word held by one or two sentences beside ten times more under the first meaning is no meaning."""

    def test_a_stray_small_word_is_left_out(self):
        def tr(trans, n, small=True, ds=0):
            t = ws.Translation(trans, ds)
            t.n, t.small = n, small
            return t
        # و: "and" 3042, "by" (the oath's line) 2, "plus" 1; ما: "we" 52, "me" 1 (a ratio of ten)
        va = [tr("and", 3042), tr("by", 2, ds=5), tr("plu", 1, ds=4)]
        cands = [{"trans": "and"}] * 3 + [{"trans": "by"}, {"trans": "by"}, {"trans": "plu"}]
        got = ws.rare_small([dict(c) for c in cands], va)
        self.assertEqual([t.trans for t in got], ["and"])
        ma = [tr("we", 52), tr("me", 1, ds=1)]
        self.assertEqual([t.trans for t in ws.rare_small([{"trans": "me"}], ma)], ["we"])
        # what stays: در "lid" 8 beside "in" 663 (three sentences or more), نه "nine" 15 beside "no" 49, a content
        # meaning of one sentence (the one-sentence rule's), and the word's first meaning
        dar = [tr("in", 663), tr("door", 116, small=False), tr("lid", 8, small=False)]
        self.assertEqual(len(ws.rare_small([], dar)), 3)
        self.assertEqual(len(ws.rare_small([], [tr("no", 49), tr("nine", 15, small=False)])), 2)
        self.assertEqual(len(ws.rare_small([], [tr("and", 15), tr("by", 2)])), 2)
        # its sentences are unsorted, as the one-sentence rule's are
        cs = [{"trans": "and"}, {"trans": "by"}]
        ws.rare_small(cs, [tr("and", 500), tr("by", 1)])
        self.assertEqual((cs[1]["trans"], cs[1].get("was")), ("", "by"))


class Table(unittest.TestCase):
    """A translation table's small word counts only where the alignment puts it (en-it, fa-it)."""

    def test_a_table_s_small_word_elsewhere_in_the_sentence_is_another_word_s(self):
        # en-it "on": its table says "su" and "a"; Italian "a" is in nearly every sentence, so counted anywhere it
        # taught on "a 6, con 3, di 2"; the alignment puts "su" at on's place (here English plays Italian)
        dsts = ["He went to the shop on foot.", "I want to sit on the bench.", "Tell me what to put on it.",
                "We have to wait on the bus.", "She came to rest on the hill."]
        gx = index(dsts + ["The cat and the dog.", "A man came home."])
        aligned = {d: ({gx.fold("on")}, set(), {gx.fold("on"): "on"}) for d in dsts}
        lines = [(0, "on, upon"), (1, "to")]
        got = ws.find(dsts, gx, senses=lines, aligned=aligned, at_word=False, closed_lines=frozenset({0, 1}))
        self.assertEqual([t.trans for t in got], ["on"])
        # a content word of the table is still found anywhere, as before (three right for each wrong on en-it)
        got = ws.find(dsts[:2], gx, senses=[(0, "shop"), (1, "bench")], aligned=aligned, at_word=False)
        self.assertEqual(sorted(t.trans for t in got), ["bench", "shop"])

    def test_a_small_meaning_no_sentence_says_is_not_taught(self):
        # en-it "at": "in 0, alle 9": no sentence is left under "in"
        def tr(trans, n, small=True, ds=0):
            t = ws.Translation(trans, ds)
            t.n, t.small = n, small
            return t
        got = ws.rare_small([], [tr("alle", 9, small=False), tr("in", 0, ds=1)])
        self.assertEqual([t.trans for t in got], ["alle"])
        got = ws.rare_small([], [tr("in", 0), tr("alle", 9, small=False, ds=1)])
        self.assertEqual([t.trans for t in got], ["alle"])


class Names(unittest.TestCase):
    """B: a name is a name, written with its capital, its own unit."""

    def test_a_name_the_sentences_write_with_a_capital(self):
        gx = index()
        dsts = ["He has a son whose name is John.", "She and John had a son and a daughter.",
                "Yesterday John came home late.", "I saw John at the station."]
        for d in dsts:
            gx.add(d)
        got = ws.find(dsts, gx, senses=[(0, "soul; life")], confirmed=frozenset({gx.fold("john")}))
        t = next((t for t in got if t.trans == gx.fold("john")), None)
        self.assertIsNotNone(t, got)
        self.assertEqual((t.kind, t.shown), ("name", "John"))

    def test_a_common_noun_written_as_a_title_is_no_name(self):
        # لوح "the Tablet of ...", آدمکش "the Killer": the sentences write them with a capital, but the gloss
        # language's dictionary has them only written small; John is one of its capitalised headwords
        gx = index()
        dsts = ["He read the Tablet of Wisdom.", "This Tablet was revealed in Baghdad.",
                "The Tablet speaks of justice.", "In that Tablet he wrote of love."]
        for d in dsts:
            gx.add(d)
        heads = {"John"}
        got = ws.find(dsts, gx, senses=[(0, "plate")], confirmed=frozenset({gx.fold("tablet")}),
                      capital=lambda shown: shown in heads)
        t = next((t for t in got if t.trans == gx.fold("tablet")), None)
        self.assertIsNotNone(t, got)
        self.assertNotEqual(t.kind, "name")
        # and the builder's question, asked of the gloss language's own dictionary
        b = wordpack._Builder.__new__(wordpack._Builder)
        conn = sqlite3.connect(":memory:")
        conn.executescript("CREATE TABLE entry (id INTEGER, headword TEXT, pos TEXT);"
                           "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
                           "INSERT INTO entry VALUES (1, 'John', 'name'), (2, 'tablet', 'noun'), (3, 'Pole', 'noun');"
                           "INSERT INTO form VALUES ('Poles', 3, '')")
        b.gloss_db = lambda: conn
        self.assertTrue(b.gloss_capital("John"))
        self.assertTrue(b.gloss_capital("Poles"))
        self.assertFalse(b.gloss_capital("Tablet"))
        b.gloss_db = lambda: None
        self.assertIsNone(b.gloss_capital("Tablet"))

    def test_a_name_is_never_joined_to_a_meaning(self):
        gx = index()
        life = ws.Meaning("life", 1148, 0, ws.line_keys("soul; life; life-force", gx), "soul; life; life-force")
        john = ws.Meaning("john", word="John", name=True)
        # even where a list would say they are near
        got = ws.units([life, john], gloss_lines=lambda w: {"life", "john", "soul"})
        self.assertEqual(got, {"life": "life", "john": "john"})


# در: the preposition in most sentences, the door in two
DAR = [("من در خانه هستم.", "I am in the house."),
       ("ما هر روز در مدرسه کار می‌کنیم.", "We work in the school every day."),
       ("او در شهر زندگی می‌کند.", "He lives in the city."),
       ("کتاب در کیف است.", "The book is in the bag."),
       ("کسی در اتاق نیست.", "There is nobody in the room."),
       ("در را باز کن.", "Open the door."),
       ("در بسته است.", "The door is closed.")]
VA_SENTS = [("من و تو آمدیم.", "You and I came."),
            ("نان و پنیر خوردیم.", "We ate bread and cheese."),
            ("ما دو پسر و یک دختر داریم.", "We have two boys and a girl."),
            ("او و برادرش رفتند.", "He and his brother left.")]
DICT = [(70, "در", "prep", DAR_PREP, []), (71, "در", "noun", "door\nlid", []),
        (72, "و", "conj", VA, []),
        (73, "خانه", "noun", "house", []), (74, "مدرسه", "noun", "school", []), (75, "شهر", "noun", "city", []),
        (76, "کتاب", "noun", "book", []), (77, "اتاق", "noun", "room", []), (78, "نان", "noun", "bread", []),
        (79, "دو", "num", "two", []), (80, "می", "noun", "wine\nalcoholic beverage", []),
        (81, "دانستن", "verb", "to know", ["می‌دانم", "دانم", "نمی‌دانم", "می‌دانی", "دانی"])]


class Builder(Tree):
    def trans(self, c, key):
        return [r[0] for r in c.execute("SELECT shown FROM trans WHERE key = ? ORDER BY rowid", (key,))]

    def test_dar_is_taught_in_first_and_keeps_the_door(self):
        self.corpus("fa", "en", DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT)
        c = self.build("fa", "en")
        got = self.trans(c, "در")
        self.assertTrue(got and got[0] == "in", got)
        self.assertIn("door", got)
        units = {r[0]: r[1] for r in c.execute("SELECT trans, unit FROM meaning WHERE key = 'در'")}
        self.assertNotEqual(units.get("in") or "in", units.get("door") or "door", units)

    def spoken_sents(self, rows, dictionary=DICT, **rules):
        """The (word, meaning, form, sentence) of every sentence of the pack filed by a form the dictionary lacks."""
        for name, value in rules.items():
            p = mock.patch.object(wordpack, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.corpus("fa", "en", rows)
        self.dictionary("fa", dictionary)
        return [tuple(r) for r in self.build("fa", "en").execute("SELECT key, trans, form, src FROM sent")]

    def test_a_sentence_of_you_is_not_filed_under_in(self):
        # a0.8.8: تو "you", which this dictionary lacks, is read by the spoken pass as تو "in" (در), and «من و تو
        # آمدیم.» stood among در's sentences with no meaning.  With the entries Parseh ships and without them
        shipped = os.path.join(os.path.dirname(HERE), "data", "written")
        for f in (None, "source.json", "fa-en.written.tsv"):
            if f:
                shutil.copy(os.path.join(shipped, f), self.dirs["written"])
            if f == "source.json":
                continue
            with self.subTest(written=bool(f)):
                got = self.spoken_sents(DAR + VA_SENTS + FA)
                self.assertEqual([r for r in got if r[0] == "در" and r[2] == "تو"], [])
                self.assertTrue([r for r in got if r[0] == "در" and r[1] == "in"], got)
                self.assertIn(("و", "and", "و", "من و تو آمدیم."), got)      # it stays the sentence of what it says

    def test_a_spoken_form_keeps_the_sentences_that_name_its_word(self):
        # the same rule for any form: قربونی, spoken for قربانی "victim", is taught where the translation says so and
        # not where it says something else (a name)
        rows = DAR + FA + [("این مرد قربونی جنگ است.", "This man is a victim of the war."),
                           ("خانم قربونی دیروز آمد.", "Mrs Ghorbooni came yesterday.")]
        got = [r[1:] for r in self.spoken_sents(rows, DICT + [(95, "قربانی", "noun", "victim", [])]) if r[0] == "قربانی"]
        self.assertEqual(got, [("victim", "قربونی", "این مرد قربونی جنگ است.")])

    def test_the_word_itself_in_another_keyboard_s_letters_is_no_guess(self):
        # قربانی with the Arabic ي, which the spoken pass cleans: the word itself, kept though the translation is free
        rows = DAR + FA + [("این مرد قربانی جنگ است.", "This man is a victim of the war."),
                           ("خانه قرباني جنگ بزرگ است.", "Their house was destroyed.")]
        got = [r[1] for r in self.spoken_sents(rows, DICT + [(95, "قربانی", "noun", "victim", [])]) if r[0] == "قربانی"]
        self.assertEqual(sorted(got), ["", "victim"])

    def test_a_pack_of_rules_seven_is_behind_only_where_there_are_spoken_rules(self):
        self.assertEqual(wordpack.rules_lacked({"rules": "7", "lang": "fa", "gloss": "en"}),
                         "it was built " + wordpack.RULES_LACKED[8])
        self.assertEqual(wordpack.rules_lacked({"rules": "7", "lang": "tr", "gloss": "en"}), "")
        self.assertEqual(wordpack.rules_lacked({"rules": "8", "lang": "fa", "gloss": "en"}), "")

    def test_va_is_and_never_two(self):
        self.corpus("fa", "en", DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT)
        c = self.build("fa", "en")
        got = self.trans(c, "و")
        self.assertNotIn("two", got)
        self.assertNotIn("numbers", got)
        self.assertEqual(got[:1], ["and"], got)

    def test_a_stray_small_word_is_no_meaning_in_a_build(self):
        # و "by": the oath's line, one sentence, beside "and" in all the others (the full fa-en taught "by" 2)
        nouns = [("نان", "bread"), ("کتاب", "book"), ("خانه", "house"), ("مدرسه", "school"), ("شهر", "city"),
                 ("اتاق", "room")]
        many = [("%s و %s اینجاست." % (a, b), "The %s and the %s are here." % (x, y))
                for a, x in nouns for b, y in nouns if a != b]
        oath = [("و خدا که راست می‌گویم.", "By God, I am telling the truth.")]
        self.corpus("fa", "en", many + oath + DAR + FA)
        self.dictionary("fa", [d for d in DICT if d[0] != 72] + [
            (72, "و", "conj", VA + "\nparticle denoting an oath: by", [])])
        got = self.trans(self.build("fa", "en"), "و")
        self.assertEqual(got[:1], ["and"], got)
        self.assertNotIn("by", got)

    def test_a_dialect_s_line_names_no_small_word(self):
        # از "I": Wiktionary's dialectal pronoun; every sentence with I in its translation was filed there
        az = [("من از خانه آمدم.", "I came from home."), ("از شهر آمدم.", "I came from the city."),
              ("او از مدرسه آمد.", "He came from school."), ("ما از کار آمدیم.", "We came from work."),
              ("از تو ممنونم.", "I thank you."), ("از او پرسیدم.", "I asked him."),
              ("از تو خواهش کردم.", "I begged you.")]
        self.corpus("fa", "en", az + DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT + [(94, "از", "prep", "of, from\nsince\nthan", []),
                                      (95, "از", "pron", "I, first person singular subjective pronoun.", [])])
        import lookup
        c = sqlite3.connect(lookup.path_for("fa"))
        c.execute("UPDATE entry SET sense_tags = 'dialectal,regional' WHERE id = 95")
        c.commit()
        c.close()
        got = self.trans(self.build("fa", "en"), "از")
        self.assertIn("from", got)
        self.assertNotIn("I", got)
        # the rule itself (the fixture's English is too small for "I" to be one of its commonest words): the lines
        # senses_of read, and which of them may name a small word
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.line_pos = {0: "prep", 1: "prep", 2: "prep", 3: "pron", 4: "noun"}
        b.line_marked = {3: True}
        senses = [(0, "of, from"), (1, "since"), (2, "than"), (3, "I, first person singular subjective pronoun."),
                  (4, "door")]
        self.assertEqual(b.closed_lines(senses), frozenset({0, 1, 2}))

    def test_an_informal_line_is_the_word_s_own(self):
        # نه: "not; no" and "no" are tagged informal in the owner's dictionary, "nine" is not; an informal line is no
        # dialect's, and نه is "no" in its sentences (the full fa-en lost it when every marked line was kept out)
        na = [("نه، من دیروز آمدم.", "No, I came yesterday."), ("نه، او در خانه است.", "No, he is in the house."),
              ("نه، ما نان خوردیم.", "No, we ate bread."), ("نه، کتاب در کیف است.", "No, the book is in the bag."),
              ("او نه سال دارد.", "He is nine years old.")]
        self.corpus("fa", "en", na + DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT + [(96, "نه", "adv", "not\nno", []), (97, "نه", "particle", "no", []),
                                      (98, "نه", "num", "nine", [])])
        import lookup
        c = sqlite3.connect(lookup.path_for("fa"))
        c.execute("UPDATE entry SET sense_tags = ?||char(10)||'informal' WHERE id = 96", ("",))
        c.execute("UPDATE entry SET sense_tags = 'informal' WHERE id = 97")
        c.commit()
        c.close()
        # the rule, during a real build: the particle's "no" (tagged informal) is a closed line that may name its
        # small word, as the full fa-en's 49 sentences of "no" need (a fixture this small has too few sentences to
        # keep "no" as a meaning on other grounds)
        seen = {}
        real = wordpack._Builder.closed_lines

        def spy(b, senses):
            got = real(b, senses)
            if any(t == "nine" for _l, t in senses):
                seen.update({t: (line in got) for line, t in senses})
            return got
        with mock.patch.object(wordpack._Builder, "closed_lines", spy):
            self.build("fa", "en")
        self.assertEqual(seen.get("no"), True, seen)

    def test_a_conjunction_with_a_preposition_s_page_is_still_taught(self):
        # English "or": a conjunction, and an old preposition ("ere"); its sentences say "o", which its conjunction's
        # line names: a word to learn, not grammar (the owner's rule of 2026-12-03 is for articles and prepositions)
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.line_pos = {0: "conj", 1: "prep"}
        b.G = type("G", (), {"code": "it"})()
        b.dict = type("D", (), {"execute": lambda self, q, a: iter([("conj",), ("prep",)])})()
        b.social = lambda w: False
        b.lines_named = lambda senses: {"o": {0}}
        b.gx = index(["Vieni o resti?", "Il cane e il gatto."])
        w = type("W", (), {"entries": [1, 2], "rank": 77, "key": "or"})()
        t = ws.Translation("o", 0)
        t.n, t.small, t.shown = 15, True, "o"
        self.assertFalse(b.grammatical(w, [t], [(0, "o, oppure"), (1, "prima")], ["Vieni o resti?"]))

    def test_a_preposition_its_own_line_names_is_taught(self):
        # با "with", برای "for": the owner's aim (2026-12-18) reverses the rule of 2026-12-03 that a preposition is
        # grammar, where the preposition's own line names the small word its sentences say; an article still goes
        b = wordpack._Builder.__new__(wordpack._Builder)
        b.line_pos = {0: "prep", 1: "prep"}
        b.G = type("G", (), {"code": "en"})()
        b.social = lambda w: False
        b.lines_named = lambda senses: {"with": {0, 1}}
        b.gx = index(["I came with him.", "The cat and the dog."])
        for pos, want in (("prep", False), ("article", True)):
            b.dict = type("D", (), {"execute": lambda self, q, a, p=pos: iter([(p,)])})()
            w = type("W", (), {"entries": [1], "rank": 7, "key": "با"})()
            t = ws.Translation("with", 0)
            t.n, t.small, t.shown = 14, True, "with"
            self.assertEqual(b.grammatical(w, [t], [(0, "with (someone)"), (1, "with, by, using")],
                                           ["I came with him."]), want, pos)
        # in a build: the preposition is a word of the pack, taught its small word
        ba = [("من با او آمدم.", "I came with him."), ("با برادرش رفت.", "He went with his brother."),
              ("ما با تو کار می‌کنیم.", "We work with you."), ("با من بیا.", "Come with me."),
              ("او با دختر آمد.", "He came with the girl.")]
        self.corpus("fa", "en", ba + DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT + [(99, "با", "prep", "with (someone)\nwith, by, using\ndespite", [])])
        got = self.trans(self.build("fa", "en"), "با")
        # (shown as the dictionary writes it: "with (someone)")
        self.assertTrue(got and got[0].split(" (")[0] == "with", got)

    def test_a_usage_note_s_gloss_after_its_colon_is_a_meaning(self):
        # به: Wiktionary writes each line as a usage note, a colon and the gloss ("Expresses the indirect object: to;
        # for"); the note names nothing, the gloss after it does (the full fa-en taught به nothing)
        be = [("من به مدرسه رفتم.", "I went to school."), ("کتاب را به او دادم.", "I gave the book to him."),
              ("ما به شهر رفتیم.", "We went to the city."), ("به من بده.", "Give it to me."),
              ("او به خانه آمد.", "He came to the house.")]
        self.corpus("fa", "en", be + DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT + [(100, "به", "prep", "Expresses the indirect object: to; for\n"
                                       "Expresses the direction of movement: to; towards; into\n"
                                       "Used to form vows: by, in", []), (101, "به", "noun", "quince", [])])
        got = self.trans(self.build("fa", "en"), "به")
        self.assertTrue(got and got[0].split(" (")[0] == "to", got)

    def test_a_content_word_never_earns_a_small_word(self):
        self.corpus("fa", "en", DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT)
        c = self.build("fa", "en")
        small = {"in", "and", "the", "of", "to", "at", "a"}
        for (key, shown) in c.execute("SELECT t.key, t.shown FROM trans t JOIN word w ON w.key = t.key "
                                      "WHERE w.pos IN ('noun', 'verb', 'adj', 'num')"):
            self.assertNotIn(shown.lower(), small, key)

    def test_the_prefix_written_apart_is_the_verbs(self):
        # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
        # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
        self.addCleanup(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
        wordpack.RULE_MEND_TEXT = False
        chunk = [(1, "مَن نمی دانَم", "I don't know", True), (2, "تا مِی خوریم،", "and drink wine,", True)]
        self.corpus("fa", "en", DAR + VA_SENTS + FA + [("من نمی دانم کجاست.", "I don't know where it is."),
                                                       ("تو می دانی؟ من نمی دانم.", "Do you know? I don't know.")])
        self.dictionary("fa", DICT)
        with mock.patch.object(wordpack, "shelf_items",
                               lambda *_a, **_k: iter([("book", "b", "A book", chunk)])):
            c = self.build("fa", "en")
        mi = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'می'")]
        self.assertFalse([s for s in mi if "دان" in s], mi)
        know = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'دانستن'")]
        self.assertIn("مَن نمی دانَم", know)


    def test_a_compound_keeps_its_sentences_with_a_prefix_apart(self):
        # «نمی توانم ... تحمل کنم»: the prefix written apart is the next verb's, never a hard word of the sentence;
        # the full fa-en lost تحمل کردن's "tolerate" when every free نمی went into a join and so read as rare
        tah = [("من نمی توانم دروغ را تحمل کنم.", "I can't tolerate lies."),
               ("او نمی تواند سرما را تحمل کند.", "He can't tolerate the cold."),
               ("ما نمی توانیم این را تحمل کنیم.", "We can't tolerate this."),
               ("من درد را تحمل کردم.", "I endured the pain.")]
        self.corpus("fa", "en", tah + DAR + VA_SENTS + FA)
        self.dictionary("fa", DICT + [
            (110, "تحمل کردن", "verb", "to tolerate\nto endure", ["تحمل کنم", "تحمل کند", "تحمل کنیم", "تحمل کردم"]),
            (111, "تحمل", "noun", "tolerance", []),
            (112, "توانستن", "verb", "can, to be able", ["می‌توانم", "نمی‌توانم", "نمی‌تواند", "نمی‌توانیم", "توانم",
                                                          "تواند", "توانیم"]),
            (113, "دروغ", "noun", "lie", []), (114, "سرما", "noun", "cold", []), (115, "درد", "noun", "pain", [])])
        c = self.build("fa", "en")
        got = [r[0] for r in c.execute("SELECT dst FROM sent WHERE key = 'تحمل کردن'")]
        self.assertTrue(any("can't" in d for d in got), got)

    def test_the_prefix_in_another_spelling_is_the_verb_s_too(self):
        # «مي دانم» in the Arabic yeh: the reader reads it as دانستن (its spoken pass), and so does the builder now
        # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
        # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
        self.addCleanup(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
        wordpack.RULE_MEND_TEXT = False
        yeh = [("من خوب مي دانم که او اینجاست.", "I know well that he is here."),
               ("او مي داند که من اینجا هستم.", "He knows that I am here.")]
        self.corpus("fa", "en", DAR + VA_SENTS + FA + yeh + [
            ("بیا تا مِی خوریم و شاد باشیم.", "Come, let us drink wine and be merry."),
            ("من نمی دانم کجاست.", "I don't know where it is.")])
        self.dictionary("fa", DICT + [(96, "دانستن", "verb", "to know", ["داند"])])
        c = self.build("fa", "en")
        mi = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'می'")]
        self.assertFalse([x for x in mi if "مي" in x], mi)
        know = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'دانستن'")]
        self.assertTrue(set(s for s, _d in yeh) & set(know), know)

    def test_the_spoken_verb_after_its_prefix_is_the_verb_s(self):
        # «می ترسونه»: the reader reads ترساندن through its spoken pass, where the affix rules alone find nothing
        spoken = [("او همیشه بچه ها را می ترسونه.", "He always scares the children."),
                  ("این صدا همه را می ترسونه.", "This noise scares everyone.")]
        self.corpus("fa", "en", DAR + VA_SENTS + FA + spoken + [
            ("بیا تا مِی خوریم و شاد باشیم.", "Come, let us drink wine and be merry.")])
        self.dictionary("fa", DICT + [(97, "ترساندن", "verb", "to frighten, to scare", ["ترساند", "می‌ترساند"])])
        # the reader's spoken pass reads «می ترسونه» as ترساندن on the owner's dictionary (a rule over its verb
        # tables, which this fixture does not have): a stand-in gives the reader's answer for it, and only for it
        import lookup
        real = lookup.look_up

        def reader(code, text, *a, **k):
            if text == "می ترسونه":
                return {"words": [{"word": text, "hits": [{"entry": 97, "headword": "ترساندن", "pos": "verb",
                                                           "spoken": {"kind": "rule"}}]}]}
            return real(code, text, *a, **k)
        with mock.patch.object(lookup, "look_up", reader):
            c = self.build("fa", "en")
        mi = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'می'")]
        self.assertFalse([x for x in mi if "ترسونه" in x], mi)

    def test_the_ending_written_apart_is_its_word_s(self):
        # ای "oh" stands free in «ای برادر»; «گربه ای» is گربه with its ending, written apart (a book's chunk)
        chunk = [(1, "شکلِ دُمِ گُربِه ای را دید", "he saw the shape of a cat's tail", True),
                 (2, "ای برادر، بیا اینجا", "oh brother, come here", True)]
        self.corpus("fa", "en", DAR + VA_SENTS + FA + [("ای خدا، کمک کن!", "Oh God, help!"),
                                                       ("ای دوست من، بیا.", "Oh my friend, come."),
                                                       ("ای کاش اینجا بودی.", "Oh, if only you were here.")])
        self.dictionary("fa", DICT + [(91, "ای", "adv", "oh (vocative)", []), (92, "گربه", "noun", "cat", []),
                                      (93, "برادر", "noun", "brother", [])])
        with mock.patch.object(wordpack, "shelf_items",
                               lambda *_a, **_k: iter([("book", "b", "A book", chunk)])):
            c = self.build("fa", "en")
        ey = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'ای'")]
        self.assertTrue(ey)
        self.assertFalse([x for x in ey if "گُربِه" in x], ey)


class Roles(Tree):
    """The analyzer at the build: its reading is kept where it agreed with the pack's filing, and files nothing."""

    def build_with(self, rules):
        """The pack built with the stand-in analyzer reading by `rules`; with None, with NO ANALYZER INSTALLED, whatever
        this computer has (a0.8.7, the tests reworked: no backend, and none loaded from lib/getanalysis.py FOLDER)."""
        was = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)

        def put_back():
            with analyzer._LOCK:
                analyzer._BACKENDS.clear()
                analyzer._BACKENDS.update(was[0])
                analyzer._defaults_loaded = was[1]
            analyzer.clear_cache()
        self.addCleanup(put_back)
        analyzer.reset([FakeAnalyzer(("fa",), rules)] if rules is not None else [])
        return self.build("fa", "en")

    def rows(self, c):
        srcs = {wordgen.sentence_hash(a): a for a, _b in DAR + VA_SENTS + FA + RA}
        return {(srcs[h][at:at + n] if at >= 0 else "", key, pos) for h, at, n, key, pos in
                c.execute("SELECT src_h, at, len, key, pos FROM role")}

    def setUp(self):
        super().setUp()
        self.corpus("fa", "en", DAR + VA_SENTS + FA + RA)
        self.dictionary("fa", DICT + [(90, "را", "particle", "marks the definite direct object", [])])

    def test_a_reading_that_agrees_is_kept(self):
        door = ("در را باز کن.", "در بسته است.")
        c = self.build_with({"در": lambda prev, s=None: ("در", "ADP"), "را": lambda _p: ("را", "PART")})
        before = {r[0]: r[1] for r in c.execute("SELECT src, trans FROM sent WHERE key = 'در'")}
        got = self.rows(c)
        # در read ADP everywhere, the door's sentences too: the reading did not agree, nothing is kept of it
        self.assertFalse([r for r in got if r[1] == "در"], got)
        # را, which the pack does not teach, read PART as its dictionary has it: kept once
        self.assertIn(("", "را", "particle"), got)
        # and nothing was filed by it
        self.assertTrue(all(before.get(s) in ("door", "", None) for s in door), before)

    def test_a_reading_that_agrees_is_kept_at_each_place(self):
        # the stand-in reads the door's در NOUN (at a sentence's start, or after ما), the preposition ADP; the
        # fixture's pack keeps two of در's sentences filed, both agreeing
        self.addCleanup(setattr, wordpack, "ROLE_MIN", wordpack.ROLE_MIN)
        wordpack.ROLE_MIN = 2
        c = self.build_with({"در": lambda prev: ("در", "NOUN" if prev in ("", "ما") else "ADP"),
                             "را": lambda _p: ("را", "PART")})
        got = self.rows(c)
        mine = {r for r in got if r[1] == "در"}
        self.assertTrue(mine, got)
        self.assertEqual({r[2] for r in mine}, {"noun", "prep"})

    def test_a_filed_sentence_is_never_said_to_be_what_its_meaning_is_not(self):
        # UDPipe reads در ADP in «او در را بست» "He closed the door" (20 of 20 such sentences of the owner's fa-en): a
        # word whose reading is trusted elsewhere gets no row where the pack filed the sentence under another entry,
        # or the cloud would call the door's در a preposition (D)
        for name, v in (("ROLE_MIN", 2), ("ROLE_TRUST", 0.5)):
            self.addCleanup(setattr, wordpack, name, getattr(wordpack, name))
            setattr(wordpack, name, v)
        c = self.build_with({"در": lambda prev: ("در", "NOUN" if prev == "" else "ADP"),
                             "را": lambda _p: ("را", "PART")})
        filed = {wordgen.sentence_hash(src): (at, trans) for src, trans, at in
                 c.execute("SELECT src, trans, at FROM sent WHERE key = 'در' AND trans != ''")}
        self.assertTrue([1 for _at, t in filed.values() if t == "door"], filed)
        said = {(h, at): pos for h, at, key, pos in c.execute("SELECT src_h, at, key, pos FROM role WHERE key = 'در'")}
        wrong = [(h, at, filed[h][1], pos) for (h, at), pos in said.items()
                 if h in filed and filed[h][0] == at and (filed[h][1] == "door") != (pos == "noun")]
        self.assertEqual(wrong, [])

    def test_with_no_analyzer_installed_the_table_is_empty(self):
        c = self.build_with(None)
        self.assertEqual(list(c.execute("SELECT * FROM role")), [])
        import json
        self.assertNotIn("roles", json.loads(dict(c.execute("SELECT * FROM meta").fetchall())["has"]))


class Tap(Tree):
    """D and C's tap: the cloud opens the meaning the word has in THIS sentence, the others under it; what the analyzer
    read it as, where the pack keeps that; را's "no translation of its own"; a piece written apart opens its word."""

    def setUp(self):
        super().setUp()
        self.corpus("fa", "en", DAR + VA_SENTS + FA + RA + [
            ("من خوب می دانم که او اینجاست.", "I know well that he is here."),
            ("او می داند که من اینجا هستم.", "He knows that I am here.")])
        self.dictionary("fa", DICT + [(90, "را", "particle", "marks the definite direct object", [])])

    def look(self, src, word, nth=0, **kw):
        at = -1
        for _ in range(nth + 1):
            at = src.index(word, at + 1)
        import wordspage
        return wordspage.look_word("fa", "en", word, sentence=src, at=at, **kw)

    def filed(self, c, key, trans):
        rows = list(c.execute("SELECT src, at FROM sent WHERE key = ? AND trans = ?", (key, trans)))
        self.assertTrue(rows, (key, trans))
        return rows[0]

    def test_the_meaning_here_comes_first_the_others_under_it(self):
        c = self.build("fa", "en")
        import wordspage
        # the pack files a sentence of در under "in" and keeps "door" for two others: "in" here, first
        src, at = self.filed(c, "در", "in")
        e = wordspage.look_word("fa", "en", "در", sentence=src, at=at)["entries"][0]
        self.assertEqual((e["key"], e.get("here"), e["meanings"][0]), ("در", "in", "in"), e)
        # the meaning here is first even where it is not the commonest: the door's sentence, filed under door
        w = sqlite3.connect(wordpack.path_for("fa", "en"))
        w.execute("UPDATE sent SET trans = 'door' WHERE src = ? AND key = 'در'", (src,))
        w.commit()
        w.close()
        e = wordspage.look_word("fa", "en", "در", sentence=src, at=at)["entries"][0]
        self.assertEqual((e.get("here"), e["meanings"][:2]), ("door", ["door", "in"]), e)
        # a sentence the pack does not keep, and no sentence: the commonest first, nothing said to be "here"
        for kw in ({"sentence": "در را باز کن.", "at": 0}, {}):
            e = wordspage.look_word("fa", "en", "در", **kw)["entries"][0]
            self.assertNotIn("here", e)
            self.assertEqual(e["meanings"][0], "in", e)

    def test_a_piece_written_apart_opens_its_word(self):
        # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
        # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
        self.addCleanup(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
        wordpack.RULE_MEND_TEXT = False
        self.build("fa", "en")
        src = "من خوب می دانم که او اینجاست."
        for word in ("می", "دانم"):
            got = self.look(src, word)
            e = got["entries"][0]
            self.assertEqual(e.get("key"), "دانستن", (word, got))
            self.assertEqual(e.get("one_form"), "می دانم", got)
            self.assertEqual(e.get("pieces"), [[src.index("می"), len("می دانم")]], got)
        # before the answer of the verb's own card, the piece is the word asked: nothing shown
        self.assertEqual(self.look(src, "می", closed="دانستن")["state"], "closed")

    def test_the_analyzer_s_role_and_ra_s_no_translation(self):
        for name, v in (("ROLE_MIN", 2), ("ROLE_TRUST", 0.5)):
            self.addCleanup(setattr, wordpack, name, getattr(wordpack, name))
            setattr(wordpack, name, v)
        was = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)

        def put_back():
            with analyzer._LOCK:
                analyzer._BACKENDS.clear()
                analyzer._BACKENDS.update(was[0])
                analyzer._defaults_loaded = was[1]
            analyzer.clear_cache()
        self.addCleanup(put_back)
        analyzer.reset([FakeAnalyzer(("fa",), {"در": lambda prev: ("در", "NOUN" if prev == "" else "ADP"),
                                               "را": lambda _p: ("را", "PART")})])
        c = self.build("fa", "en")
        src, at = self.filed(c, "در", "in")
        import wordspage
        got = wordspage.look_word("fa", "en", "در", sentence=src, at=at)
        self.assertEqual(got["entries"][0].get("role"), "a preposition", got)
        src = "من کتاب را خواندم."
        got = self.look(src, "را")
        self.assertEqual(got.get("no_own"), {"word": "را", "pos": "a particle"}, got)
        # without a sentence, nothing is said of the word here
        self.assertNotIn("role", wordspage.look_word("fa", "en", "در")["entries"][0])


RA = [("من کتاب را خواندم.", "I read the book."), ("او نان را خورد.", "He ate the bread."),
      ("ما در را بستیم.", "We closed the door."), ("شما کتاب را آوردید.", "You brought the book.")]


if __name__ == "__main__":
    unittest.main()
