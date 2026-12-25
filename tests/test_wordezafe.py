# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.4, the Persian ezafe in the Words transliteration line (TODOs/PROMPT-a0.8.4-words-persian-ezafe.md).

A: the written signs (kasra, ۀ, ه with the hamza above), drawn where the line is made, with no analyzer.  B: the
parse's ezafe (lib/wordezafe.py), a pure rule over a parse -- here hand-made CoNLL-U in the shape UDPipe's
persian-seraji model prints, read by analyzer_udpipe.from_conllu: no UDPipe is needed -- kept in the pack's table
`ezafe` and read by the line (wordgen.pack_ezafe).  C: the answer's gap never carries one.  Dictionaries are made
by lookup.create and INSERTs (as tests/test_wordgen_a083.py); no test reads a real pack or the network."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import words_fixture as F                                      # noqa: E402
import analyzer_udpipe                                         # noqa: E402
import lookup                                                  # noqa: E402
import wordgen                                                 # noqa: E402

ZW = "‌"
KASRA = "ِ"


def dictionary(path, entries):
    """entries = [(headword, translit, pos, sense[, [(form, note, roman)]])]: each its own form, and the forms given."""
    c = lookup.create(path)
    for i, (head, tr, pos, sense, *more) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)", (i, head, tr, pos, sense))
        c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, i, "", ""))
        for form, note, roman in (more[0] if more else ()):
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


FA = [("کتاب", "ketāb", "noun", "book"), ("خانه", "xāne", "noun", "house"), ("خوب", "xub", "adj", "good"),
      ("بزرگ", "bozorg", "adj", "big"), ("من", "man", "pron", "I"), ("صدا", "sedā", "noun", "voice"),
      ("مرد", "mard", "noun", "man"), ("نیرو", "niru", "noun", "force"), ("ما", "mā", "pron", "we"),
      ("دانشجو", "dānešju", "noun", "student"), ("را", "rā", "part", "object marker"),
      ("است", "ast", "verb", "is"), ("زیبا", "zibā", "adj", "beautiful"), ("مزه", "maze", "noun", "taste"),
      # as the real fa.db has them (Parseh-mine, 2026-12-07): درباره's own sound holds the ezafe, جای is جا's
      # form with its own `jây`
      ("درباره", "darbâre-ye", "prep", "about", [("دربارهٔ", "canonical", "")]), ("مردن", "mordan", "verb", "to die"),
      ("جا", "jā", "noun", "place", [("جای", "alternative", "jây")]), ("آن", "ān", "pron", "that"),
      ("به", "be", "prep", "to"), ("دنبال", "dombāl", "noun", "behind")]


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordezafe-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def constant(self, mod, name, value):
        old = getattr(mod, name)
        self.addCleanup(setattr, mod, name, old)
        setattr(mod, name, value)


class TestedOn(Tmp):
    """The tests of B as the line would draw it: the line's switch on (a0.8.4 ships it off, `Off` below)."""

    def setUp(self):
        super().setUp()
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_SAID", True)


class Dict(TestedOn):
    """The fixture dictionary and the line drawn over it."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        dictionary(lookup.path_for("fa"), FA)
        d = sqlite3.connect(lookup.path_for("fa"))
        d.execute("UPDATE entry SET ipa = ? WHERE headword = 'درباره'", ("[d̪æɹ bɒː.ɹé.je]",))   # as the real fa.db
        d.execute("UPDATE entry SET ipa = ? WHERE headword = 'جا'", ("[d͡ʒɒː(j)]",))            # the same: jāy
        d.commit()
        d.close()

    def line(self, text, blank=None, ezafe=None):
        return wordgen.sentence_reading("fa", text, blank, None, ezafe)["translit"]

    def ends(self, text, *words):
        """{end offset} of each word (its first place in `text`), as the pack's table keeps them."""
        return {text.index(w) + len(w) for w in words}


class Line(Dict):
    """A and the line: the written signs, the glide ی with and without the parse, a gap word, the answer's gap."""

    def setUp(self):
        super().setUp()
        # the parse here is the one a test gives (`ezafe`): the installed analyzer is pinned off (core's full set-up,
        # 12-25: its own parse wrote morq-hā-ye man where the test gives none)
        q = mock.patch("analyzer.available", return_value=False)
        q.start()
        self.addCleanup(q.stop)

    def test_a_kasra_writes_the_ezafe(self):
        self.assertEqual(self.line("کتاب" + KASRA + " خوب را"), "ketāb-e xub rā")
        self.assertEqual(self.line("خانه" + KASRA + " من"), "xāne-ye man")                # -ye after a vowel
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (with the rule off)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_WRITTEN", False)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_ADJ", False)       # a0.8.7: else the noun before its adjective
        self.assertEqual(self.line("کتاب" + KASRA + " خوب را"), "ketāb xub rā")

    def test_heh_with_the_ezafe_written_on_it(self):
        self.assertEqual(self.line("خانۀ بزرگ"), "xāne-ye bozorg")                         # ۀ, one letter
        self.assertEqual(self.line("خانهٔ بزرگ"), "xāne-ye bozorg")                   # ه + the hamza above
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (with the rule off)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_WRITTEN", False)
        self.assertEqual(self.line("خانۀ بزرگ را"), "… bozorg rā")

    def test_the_glide_is_an_ezafe_only_where_the_parse_says_so(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        # a0.8.4's rule, a0.8.5's rules off (a0.8.5 guesses the glide where another word follows:
        # tests/test_words_line_ezafe.py YeEndings)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_RULES", False)
        text = "صدای مرد را"
        self.assertEqual(self.line(text), "… mard rā")                                    # as before: a gap
        self.assertEqual(self.line(text, None, self.ends(text, "صدای")), "sedā-ye mard rā")
        text = "نیروهای ما را"
        self.assertEqual(self.line(text, None, self.ends(text, "نیروهای")), "niruhā-ye mā rā")
        text = "دانشجوی خوب را"
        self.assertEqual(self.line(text, None, self.ends(text, "دانشجوی")), "dānešju-ye xub rā")
        # ه‌ای is the indefinite: never the glide, whatever a parse says
        text = "مزه" + ZW + "ای خوب را"
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_RULES", True)        # (a0.8.5 reads ‌ای as the indefinite -i)
        self.assertEqual(self.line(text, None, self.ends(text, "مزه" + ZW + "ای")), "maze-i xub rā")
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_RULES", False)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_PARSED", False)
        text = "صدای مرد را"
        self.assertEqual(self.line(text, None, self.ends(text, "صدای")), "… mard rā")

    def test_the_parse_on_a_plain_word_and_no_ezafe_twice(self):
        text = "کتاب خوب من را"
        self.assertEqual(self.line(text, None, self.ends(text, "کتاب", "خوب")), "ketāb-e xub-e man rā")
        text = "کتاب" + KASRA + " خوب را"                                                   # written and parsed: once
        self.assertEqual(self.line(text, None, self.ends(text, "کتاب" + KASRA)), "ketāb-e xub rā")

    def test_a_gap_word_stays_a_gap(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        # زرد is not in the dictionary: its ezafe, written or parsed, is never `…-e`
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_ADJ", False)       # a0.8.7: ketāb-e xub by the dictionary
        text = "زرد" + KASRA + " کتاب خوب را"
        self.assertEqual(self.line(text), "… ketāb xub rā")
        text = "زرد کتاب خوب را"
        self.assertEqual(self.line(text, None, self.ends(text, "زرد")), "… ketāb xub rā")

    def test_the_answer_s_gap_never_carries_one(self):
        text = "کتاب خوب من را"
        ez = self.ends(text, "کتاب", "خوب")
        self.assertEqual(self.line(text, (0, 4), ez), "___ xub-e man rā")                  # the answer: no -e on it
        self.assertEqual(self.line(text, (5, 3), ez), "ketāb-e ___ man rā")                # the word before keeps its own
        text = "کتاب" + KASRA + " خوب من را"
        self.assertEqual(self.line(text, (0, 5)), "___ xub man rā")

    def test_a_two_piece_word_said_again(self):
        # the dictionary answers a word once: مرغ های the second time is read again, not two gaps (cell 1521)
        old = wordgen.sentence_tokens
        self.addCleanup(setattr, wordgen, "sentence_tokens", old)
        text = "مرغ های من و مرغ های ما"
        wordgen.sentence_tokens = lambda code, t: [(0, 7, "", "morq-hā"), (8, 10, "", "man"), (11, 12, "", "o"),
                                                    (21, 23, "", "mā")]
        self.assertEqual(self.line(text), "morq-hā man o morq-hā mā")
        # the parse's glide: the dictionary's sound of the word without its ی (morq-hā), and -ye
        self.assertEqual(self.line(text, None, {7, 20}), "morq-hā-ye man o morq-hā-ye mā")

    def test_a_dictionary_sound_that_holds_the_ezafe_is_not_given_it_twice(self):
        # دربارهٔ: the dictionary's درباره is `darbâre-ye`; the line said darbāreye-ye (found on the real fa.db)
        self.assertEqual(self.line("دربارهٔ مردن را"), "darbāre-ye mordan rā")
        self.assertEqual(self.line("دربارۀ مردن را"), "darbāre-ye mordan rā")

    def test_a_kasra_on_the_glide(self):
        # جایِ: the kasra written on the glide ی is the ezafe, sure: jā-ye, not the form's jây with -e
        self.assertEqual(self.line("به جای" + KASRA + " آن"), "be jā-ye ān")
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (with the rule off)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_WRITTEN", False)
        self.assertEqual(self.line("به جای" + KASRA + " آن"), "be jāy ān")

    def test_a_kasra_written_apart(self):
        # «دنبال ِ منی»: the kasra after a space is the word before's ezafe, and is not printed in the line
        self.assertEqual(self.line("دنبال " + KASRA + " من را"), "dombāl-e man rā")
        self.assertEqual(self.line("کتاب " + KASRA + " خوب را", (0, 4)), "___ xub rā")          # the answer: no -e
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_WRITTEN", False)
        self.assertEqual(self.line("دنبال " + KASRA + " من را"), "dombāl man rā")

    def test_other_languages_have_none(self):
        self.assertEqual(wordgen.ezafe_sound("ar", "كتابِ", "kitāb", True), "kitāb")
        self.assertEqual(wordgen.ezafe_sound("fa", "کتاب", "ketāb", True), "ketāb-e")


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "ezafe_sample_parses.json"),
          encoding="utf-8") as _f:
    SAMPLE = json.load(_f)                       # {n: {"text", "conllu"}}: the real model's parses of the sample


def conllu(rows, text=None):
    """Hand-made CoNLL-U as UDPipe prints it with tokenizer=ranges: rows = (form, upos, head, relation), or
    ("A+B", [(form, upos, head, relation), ...]) for a token the parser splits (پدرم = پدر + م).  The words are
    joined by one space; TokenRange is filled in."""
    out, at, wid, parts = [], 0, 1, []
    for r in rows:
        form = r[0].replace("+", "")
        parts.append(form)
        rng = "TokenRange=%d:%d" % (at, at + len(form))
        if isinstance(r[1], list):
            out.append("%d-%d\t%s\t_\t_\t_\t_\t_\t_\t_\t%s" % (wid, wid + len(r[1]) - 1, form, rng))
            for f, u, h, rel in r[1]:
                out.append("%d\t%s\t%s\t%s\t_\t_\t%d\t%s\t_\t_" % (wid, f, f, u, h, rel))
                wid += 1
        else:
            out.append("%d\t%s\t%s\t%s\t_\t_\t%d\t%s\t_\t%s" % (wid, form, form, r[1], r[2], r[3], rng))
            wid += 1
        at += len(form) + 1
    built = " ".join(parts)
    return "\n".join(out) + "\n\n", text or built


class Off(Dict):
    """a0.8.4 shipped B off in the line: two fresh readers found more than one in ten of what it adds wrong (16.7 %,
    then 15.1 % with the guards). The pack keeps the parse's table all the same; the written signs stay on.  a0.8.5
    says it, as a guess (the owner, 2026-12-21): these tests keep the switch's off position honest."""

    def setUp(self):
        super().setUp()
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_SAID", False)
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_RULES", False)

    def test_b_is_off_in_the_line_and_the_pack_keeps_the_table(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        self.assertTrue(wordgen.RULE_TRANSLIT_EZAFE_WRITTEN)
        self.assertTrue(wordgen.RULE_TRANSLIT_EZAFE_PARSED)                 # the builder still fills `ezafe`
        text = "صدای مرد را"
        self.assertEqual(self.line(text, None, self.ends(text, "صدای")), "… mard rā")
        text = "کتاب خوب من را"
        self.assertEqual(self.line(text, None, self.ends(text, "کتاب")), "ketāb xub man rā")
        self.assertEqual(self.line("کتابِ خوب را"), "ketāb-e xub rā")      # A: a kasra, as before
        c = sqlite3.connect(os.path.join(self.tmp, "p.db"))
        self.addCleanup(c.close)
        c.execute("CREATE TABLE ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL)")
        c.execute("INSERT INTO ezafe VALUES (?,?)", (wordgen.sentence_hash("s"), 4))
        self.assertEqual(wordgen.pack_ezafe(c, "s"), set())

    def test_shipped_on_in_a085(self):
        # the constant as written in lib/wordgen.py, whatever a test has set it to since: a0.8.5 says it, as a guess
        with open(wordgen.__file__, encoding="utf-8") as f:
            self.assertIn("\nRULE_TRANSLIT_EZAFE_SAID = True\n", f.read())


class Rule(unittest.TestCase):
    """B: the chain rule over hand-made parses (the Seraji treebank's relations, as its model prints them)."""

    def ez(self, rows):
        import wordezafe
        c, text = conllu(rows)
        res = analyzer_udpipe.from_conllu(c, "fa", text, True)
        ends = wordezafe.ezafe_ends(res)
        words, out = text.split(" "), []
        at = 0
        for w in words:
            at += len(w)
            out.append(w + ("·e" if at in ends else ""))
            at += 1
        return " ".join(out)

    def test_an_adjective_and_a_possessor(self):
        self.assertEqual(self.ez([("صدای", "NOUN", 3, "nsubj"), ("مرد", "NOUN", 1, "nmod:poss"),
                                  ("بلند", "ADJ", 0, "root"), ("بود", "AUX", 3, "cop")]),
                         "صدای·e مرد بلند بود")

    def test_the_chain(self):
        # خانه بزرگ پدرم: xāne-ye bozorg-e pedaram; the clitic م is not given one
        self.assertEqual(self.ez([("خانه", "NOUN", 5, "nsubj"), ("بزرگ", "ADJ", 1, "amod"),
                                  ("پدر+م", [("پدر", "NOUN", 1, "nmod:poss"), ("م", "PRON", 3, "nmod:poss")]),
                                  ("در", "ADP", 5, "case"), ("تهران", "NOUN", 7, "obl"), ("است", "VERB", 0, "root")]),
                         "خانه·e بزرگ·e پدرم در تهران است")

    def test_cell_1521(self):
        # the evaluation's sentence, as the model parses it: های written apart is its noun's; مینا read as an
        # adposition makes هندی a prepositional phrase (no ezafe: missing, not wrong); رایج before the copula is
        # the predicate, not an adjective of نوروزی
        self.assertEqual(self.ez([("مرغ", "NOUN", 2, "nsubj"), ("های", "NOUN", 0, "root"), ("مینا", "ADP", 4, "case"),
                                  ("هندی", "NOUN", 2, "nmod"), ("و", "CCONJ", 6, "cc"), ("مرغ", "NOUN", 4, "conj"),
                                  ("های", "NOUN", 6, "nmod:poss"), ("نوروزی", "NOUN", 7, "nmod:poss"),
                                  ("رایج", "ADJ", 8, "amod"), ("هستند", "AUX", 2, "cop")]),
                         "مرغ های مینا هندی و مرغ های·e نوروزی رایج هستند")

    def test_a_possessor_before_a_verb_that_is_no_light_verb(self):
        # a0.8.7 (core's review, the text bare): the light verb's noun (به پلیس گزارش کرد) took the ezafe off every
        # possessor before a verb -- به قسمت خزندگان رفتند, در نگاه آن استاد دیده بود.  A possessor keeps it where
        # the verb is no light verb; before one (کرد, شد, زد ...) the noun is still the verb's.  The glosser's line
        # only (wordgen.GLOSS_LINE): the Words line, and a pack's, keep their reading
        import wordgen
        self.assertEqual(self.ez([("به", "ADP", 2, "case"), ("قسمت", "NOUN", 4, "obl"),
                                  ("خزندگان", "NOUN", 2, "nmod:poss"), ("رفتند", "VERB", 0, "root")]),
                         "به قسمت خزندگان رفتند")
        token = wordgen.GLOSS_LINE.set(True)
        self.addCleanup(wordgen.GLOSS_LINE.reset, token)
        self.assertEqual(self.ez([("به", "ADP", 2, "case"), ("قسمت", "NOUN", 4, "obl"),
                                  ("خزندگان", "NOUN", 2, "nmod:poss"), ("رفتند", "VERB", 0, "root")]),
                         "به قسمت·e خزندگان رفتند")
        self.assertEqual(self.ez([("در", "ADP", 2, "case"), ("نگاه", "NOUN", 5, "obl"), ("آن", "DET", 4, "det"),
                                  ("استاد", "NOUN", 2, "nmod:poss"), ("دیده", "VERB", 0, "root")]),
                         "در نگاه·e آن استاد دیده")
        self.assertEqual(self.ez([("به", "ADP", 2, "case"), ("پلیس", "NOUN", 4, "obl"),
                                  ("گزارش", "NOUN", 2, "nmod:poss"), ("کرد", "VERB", 0, "root")]), "به پلیس گزارش کرد")
        self.assertEqual(self.ez([("به", "ADP", 2, "case"), ("پلیس", "NOUN", 4, "obl"),
                                  ("گزارش", "NOUN", 2, "nmod:poss"), ("می" + ZW + "دهد", "VERB", 0, "root")]),
                         "به پلیس گزارش می" + ZW + "دهد")
        self.assertEqual(self.ez([("پول", "NOUN", 3, "obj"), ("درآوردن", "NOUN", 1, "nmod:poss"),
                                  ("بکنی", "VERB", 0, "root")]), "پول درآوردن بکنی")    # بکنی: کردن behind its ب

    def test_no_ezafe_where_none_is_said(self):
        # a name (flat), a light verb's noun, a prepositional phrase, the indefinite, a superlative, a comma
        self.assertEqual(self.ez([("علی", "NOUN", 4, "nsubj"), ("رضایی", "NOUN", 1, "flat"),
                                  ("کتاب", "NOUN", 4, "obj"), ("خرید", "VERB", 0, "root")]), "علی رضایی کتاب خرید")
        self.assertEqual(self.ez([("به", "ADP", 2, "case"), ("پلیس", "NOUN", 4, "obl"),
                                  ("گزارش", "NOUN", 2, "nmod"), ("کرد", "VERB", 0, "root")]), "به پلیس گزارش کرد")
        self.assertEqual(self.ez([("دانشجو", "NOUN", 4, "nsubj"), ("در", "ADP", 3, "case"), ("تهران", "NOUN", 1, "nmod"),
                                  ("است", "AUX", 0, "root")]), "دانشجو در تهران است")
        self.assertEqual(self.ez([("یک", "NUM", 2, "nummod"), ("مزه" + ZW + "ای", "NOUN", 4, "obj"),
                                  ("خوب", "ADJ", 2, "amod"), ("داشت", "VERB", 0, "root")]),
                         "یک مزه" + ZW + "ای خوب داشت")
        self.assertEqual(self.ez([("نزدیک", "ADJ", 2, "amod"), ("ترین", "ADJ", 3, "amod"), ("پمپ", "NOUN", 0, "root"),
                                  ("بنزین", "NOUN", 3, "nmod:poss")]), "نزدیک ترین پمپ·e بنزین")
        self.assertEqual(self.ez([("کتاب", "NOUN", 0, "root"), ("،", "PUNCT", 3, "punct"), ("خوب", "ADJ", 1, "amod")]),
                         "کتاب ، خوب")
        self.assertEqual(self.ez([("کتاب", "NOUN", 2, "nsubj"), ("خوب", "ADJ", 0, "root"), ("است", "AUX", 2, "cop")]),
                         "کتاب خوب است")
        self.assertEqual(self.ez([("کتاب", "NOUN", 0, "root")]), "کتاب")                   # the last word: nothing

    def test_none_before_a_word_written_with_its_preposition(self):
        # a0.8.7 (core's plain read, fa-en 139): در آینه به‌صورت خود, the model makes به‌صورت (be + surat, written as
        # one word) a modifier of آینه: a prepositional phrase all the same, no ezafe in front of it; its own stays
        self.assertEqual(self.ez([("در", "ADP", 2, "case"), ("آینه", "NOUN", 5, "obl"), ("به" + ZW + "صورت", "NOUN", 2, "nmod"),
                                  ("خود", "PRON", 3, "nmod:poss"), ("نگاه", "NOUN", 0, "root")]),
                         "در آینه به" + ZW + "صورت·e خود نگاه")

    def sample(self, n):
        """A line of the first reader's sample (TODOs/words-persian-ezafe/d-sample.md), as the real model parses
        it (tests/fixtures/ezafe_sample_parses.json), marked as in ez()."""
        import wordezafe
        f = SAMPLE[n]
        ends = wordezafe.ezafe_ends(analyzer_udpipe.from_conllu(f["conllu"], "fa", f["text"], True))
        s = f["text"]
        for e in sorted(ends, reverse=True):
            s = s[:e] + "·e" + s[e:]
        return s

    def test_the_sample_s_wrong_ezafe_are_guarded(self):
        # each a place the first reader counted wrong, on the model's own parse; the right ones beside it are kept
        want = {
            # an adverb, said twice (دوان دوان, running): no ezafe before it
            "6": "یک پسر دوان دوان به سمت·e من آمد.",
            # a number is not a head (صد دانشجو, a hundred students)
            "7": "چند صد دانشجوی·e پرتغالی·e پیگیر·e دوره های·e چهره به چهره بعد از فارغ التحصیلی هستند.",
            # a piece the parser hangs a verb on (طول می کشد): the noun before it is the light verb's
            "11": "با وجود·e هماهنگی·e کامل·e دو طرف، این موضوع تا سال ها به شکل·e خانمان براندازی طول می کشد.",
            # an adverbial phrase (در آخر, in the end) is not a head
            "13": "جایی که کتابها را آتش می‌زنند در آخر آدمها را هم آتش می‌زنند.",
            # a time said with بعد / قبل / پیش (سال بعد, the next year) is not a modifier
            "22": "این مفهوم سال بعد به میکروب‌های بالاتر تعمیم داده شد.",
            # به نظر before an adjective (it seemed): no ezafe
            "36": "این خانه·e ییلاقی به نظر کم‌ارزش و حقیر می‌آمد و به کار نیاز داشت.",
            # a counted noun (چندین جلد سفرنامه, several volumes of travels): no ezafe after the counter
            "41": "او شاعر نیز بود و چندین جلد سفرنامه از او منتشر شده است.",
            # a word the model lemmatises as a verb (بهبود#باش) is neither a head nor a modifier
            "44": "Hugh به طور·e کامل بهبود نیافت و مدتی بعد از رسیدن مرد.",
            # a suffix written apart (لعاب دار, glazed) is its word's: no ezafe before it
            "45": "از آجرهای·e لعاب دار با هفت رنگ ساخته شده است.",
            # a verb written apart (می تواند): neither its prefix nor its stem is a head
            "49": "خاتمه·e جستجوی·e محلی، می تواند براساس·e زمان محدود باشد.",
            # the indefinite on a plural in -ات (حرکاتی, some movements)
            "66": "همچنین حرکاتی ایستایی نیز وجود دارند که بازیکنان باید از آن‌ها اجتناب کنند.",
            "81": "در نتیجه، کراش·e اقدام به تشکیل·e گروه·e کشتی·e کج کاران با مضمون·e فرشتگان جهنمی کرد.",
            # a comparative with از (چهار فوت بالاتر از, four feet higher than) is not a modifier
            "89": "سپس این آرامگاه چهار فوت بالاتر از سطح·e زمین با چوب بنا کردند.",
            # (کلارک·e یک: not guarded, the dictionary leaves کلارک unread, so the line draws no ezafe there)
            "97": "کلارک·e یک مجموعه دار هنری و وارث·e ثروت شرکت سینگر بود.",
            "98": "اولین گزارش·e این وبسایت در اکتبر ٢٠١٣ درباره شهر اهواز بود که در مرکز·e استان نفت خیز·e خوزستان واقع شده است.",
        }
        for n, line in want.items():
            self.assertEqual(self.sample(n), line, "sample line " + n)

    def test_the_sample_s_right_ezafe_stay(self):
        # lines where the first reader counted every ezafe right: the guards take none of them away
        want = {
            "1": "در بعضی قضایا، یک ریشه چهار گوشه در حقیقت یک تکرار·e دوباره یک توالی دو بیصدا است.",
            "3": "شهرستان سواین از اعضای·e شورای·e کمیسیون·e فرمانداری‌های·e جنوب غربی است.",
            "23": "از آرایه·e ادبی·e تکرار·e حرف·e ربط در نسخه·e کینگ جیمز انجیل به وفور استفاده شده است.",
            "34": "در حین·e استخراج·e مواد، ممکن است غارهای·e زیرزمینی به شکل‌های·e مختلفی ایجاد شود.",
            "61": "تمام پولی که شب جمع شده بود صرف·e هزینه·e قبض‌های·e پزشکی·e او شد.",
        }
        for n, line in want.items():
            self.assertEqual(self.sample(n), line, "sample line " + n)

    def test_no_dependencies_no_ezafe(self):
        import wordezafe
        c, text = conllu([("کتاب", "NOUN", 2, "nsubj"), ("خوب", "ADJ", 1, "amod")])
        res = analyzer_udpipe.from_conllu(c, "fa", text, False)                              # parsed without syntax
        self.assertEqual(wordezafe.ezafe_ends(res), [])
        self.assertFalse(wordezafe.takes_parse("ar"))
        self.assertTrue(wordezafe.takes_parse("fa"))


class Pack(TestedOn):
    """The pack's table `ezafe` read by the line, an older pack without it, and the exercise's two lines."""

    def test_pack_ezafe_and_an_older_pack(self):
        c = sqlite3.connect(os.path.join(self.tmp, "p.db"))
        self.addCleanup(c.close)
        self.assertEqual(wordgen.pack_ezafe(c, "x"), set())                                  # before a0.8.4
        c.execute("CREATE TABLE ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL)")
        c.executemany("INSERT INTO ezafe VALUES (?,?)", [(wordgen.sentence_hash("s"), 4), (wordgen.sentence_hash("s"), 9),
                                                         (wordgen.sentence_hash("t"), 2)])
        self.assertEqual(wordgen.pack_ezafe(c, "s"), {4, 9})
        self.constant(wordgen, "RULE_TRANSLIT_EZAFE_PARSED", False)
        self.assertEqual(wordgen.pack_ezafe(c, "s"), set())

    def test_the_exercise_blanks_the_answer_and_says_it_after(self):
        old = wordgen.sentence_tokens
        self.addCleanup(setattr, wordgen, "sentence_tokens", old)

        def fa(code, text):
            sounds = {"سگ": "sag", "من": "man", "در": "dar", "خانه": "xāne", "خواب": "xāb", "است.": "ast"}
            out, at = [], 0
            for w in text.split():
                i = text.find(w, at)
                out.append((i, i + len(w), "", sounds.get(w, "")))
                at = i + len(w)
            return out
        wordgen.sentence_tokens = fa
        p = F.persian(os.path.join(self.tmp, "fa.db"))
        self.addCleanup(p.close)
        p.execute("CREATE TABLE IF NOT EXISTS ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL)")
        p.execute("INSERT INTO ezafe VALUES (?,?)", (wordgen.sentence_hash("سگ من در خانه خواب است."), 2))
        p.commit()
        ex = wordgen.make(p, "سگ", None, {"lang": "fa", "gloss": "en"}, set(), "s")
        self.assertIn("transliteration: ___ man dar xāne xāb ast.", ex["markdown"])
        self.assertNotIn("sag", ex["markdown"])
        self.assertEqual(ex["after"].get("translit"), "sag-e man dar xāne xāb ast.")

    def test_the_table_travels_with_the_pack_to_a_computer_with_no_analyzer(self):
        # the pack assembled where the analyzer is installed, with its `ezafe`, fetched by another computer
        # (wordjobs.install: what sync calls, lib/syncpacks.py) that has no analyzer: its line says the same
        import analyzer
        import wordjobs
        import wordpack
        old = wordgen.sentence_tokens
        self.addCleanup(setattr, wordgen, "sentence_tokens", old)

        def fa(code, text):
            sounds = {"سگ": "sag", "من": "man", "در": "dar", "خانه": "xāne", "خواب": "xāb", "است.": "ast"}
            out, at = [], 0
            for w in text.split():
                i = text.find(w, at)
                out.append((i, i + len(w), "", sounds.get(w, "")))
                at = i + len(w)
            return out
        wordgen.sentence_tokens = fa
        src = os.path.join(self.tmp, "made-elsewhere.db")
        c = F.persian(src)
        c.execute("CREATE TABLE IF NOT EXISTS ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL)")
        c.execute("INSERT INTO ezafe VALUES (?,?)", (wordgen.sentence_hash("سگ من در خانه خواب است."), 2))
        c.commit()
        c.close()
        p = mock.patch.object(wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus"))
        p.start()
        self.addCleanup(p.stop)
        with mock.patch.object(analyzer, "available", lambda *a, **k: False), \
                mock.patch.object(analyzer, "analyze", side_effect=AssertionError("the line never parses")):
            dest = wordjobs.install(src, "fa", "en", built_on="the office")
            here = sqlite3.connect("file:%s?mode=ro" % dest, uri=True)
            self.addCleanup(here.close)
            self.assertEqual(wordgen.pack_ezafe(here, "سگ من در خانه خواب است."), {2})
            ex = wordgen.make(here, "سگ", None, {"lang": "fa", "gloss": "en"}, set(), "s")
        self.assertIn("transliteration: ___ man dar xāne xāb ast.", ex["markdown"])
        self.assertEqual(ex["after"].get("translit"), "sag-e man dar xāne xāb ast.")


if __name__ == "__main__":
    unittest.main()


class GapAndItsMark(Tmp):
    """a0.8.4 look: a combining mark written right after the card's word (the kasra of حرفِ, outside the pack's span
    of حرف) is the word's, not the sentence's next letters: the cloze's gap takes it, so it never hangs beside the
    gap box.  The answer stays the word as the bank and the typed field give it."""

    def test_the_kasra_after_the_word_goes_into_the_gap(self):
        p = F.persian(os.path.join(self.tmp, "fa.db"))
        self.addCleanup(p.close)
        rows = p.execute("SELECT id, src, at, len FROM sent WHERE key = 'سگ'").fetchall()
        self.assertTrue(rows)
        for i, src, at, n in rows:
            p.execute("UPDATE sent SET src = ? WHERE id = ?", (src[:at + n] + KASRA + src[at + n:], i))
        p.commit()
        ex = wordgen.make(p, "سگ", None, {"lang": "fa", "gloss": "en"}, set(), "s")
        md = ex["markdown"]
        self.assertIn("[[w]]", md)
        self.assertNotIn("[[w]]" + KASRA, md)
        self.assertNotIn(KASRA, md.split("[[w]]", 1)[1].split("\n", 1)[0])
        self.assertIn("- [w] [سگ]{tl}", md)                  # the answer: the word, without the mark
