#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossline.py, the reader of a dictionary line (lane dict, a0.8.7).  The owner, 2026-12-23: "the thing that
cuts the dictionary line should be smarter".  The shapes lib/glosslexicon.py's short_items read wrong (core's head
2d3e5ece): "see live, in" -> in, "God, seen as ..." -> God, "name of the letter K, k" -> k, "To rely on, trust, or
expect." -> or expect."""
import json
import os
import re
import sqlite3
import sys
import tempfile
import shutil
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import glossline  # noqa: E402
import lookup  # noqa: E402

# a small English dictionary: the check of rule 3
EN = [("in", "prep"), ("in", "adv"), ("live", "verb"), ("live", "adj"), ("rely on", "verb"), ("trust", "verb"),
      ("trust", "noun"), ("expect", "verb"), ("God", "name"), ("dog", "noun"), ("big", "adj"), ("large", "adj"),
      ("great", "adj"), ("grab", "verb"), ("grip", "verb"), ("water", "noun"), ("the", "article"), ("plate", "noun"),
      ("plate", "verb"), ("on", "prep"), ("with", "prep"), ("sibling", "noun"), ("be careful", "intj"), ("be", "verb")]


def read(line, pos=""):
    r = glossline.read(line, pos)
    return r["kind"], r["equivalents"]


class Lines(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glossline-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        c = sqlite3.connect(os.path.join(self.tmp, "en.db"))
        c.executescript("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
                        "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);")
        c.executemany("INSERT INTO entry (headword, pos) VALUES (?, ?)", EN)
        c.execute("INSERT INTO form VALUES ('siblings', (SELECT id FROM entry WHERE headword = 'sibling'), 'plural')")
        c.commit()
        c.close()
        p = patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)

    def test_the_old_shapes(self):
        self.assertEqual(read("Used other than figuratively or idiomatically: see live, in.", "verb"), ("parts", []))
        self.assertEqual(read("God, seen as self-sufficient and self-existent.", "name"), ("explanation", []))
        self.assertEqual(glossline.read("God, seen as self-sufficient and self-existent.", "name")["head"], "God")
        self.assertEqual(read("name of the letter K, k", "noun"), ("name", []))
        self.assertEqual(read("To rely on, trust, or expect.", "verb"),
                         ("equivalents", ["to rely on", "to trust", "to expect"]))

    def test_what_a_line_is(self):
        self.assertEqual(read("plural of کتاب", "noun"), ("form", []))
        self.assertEqual(read("The twenty-first letter of the Persian alphabet.", "character"), ("name", []))
        self.assertEqual(read("Final interrogative particle forming a tag question.", "particle"), ("explanation", []))
        self.assertEqual(read("Used to express surprise", "intj"), ("explanation", []))
        self.assertEqual(read("a male given name", "name"), ("explanation", []))
        self.assertEqual(read("one who teaches", "noun"), ("explanation", []))
        self.assertEqual(read("See rompersi.", "verb"), ("form", []))
        self.assertEqual(read("only used in 嫦娥 (Cháng'é)", "character"), ("form", []))
        self.assertEqual(read("Causative suffix.", "suffix"), ("explanation", []))
        self.assertEqual(read("a male given name, Shakir, from Arabic", "name"), ("equivalents", ["Shakir"]))
        self.assertEqual(read("right; opposite of left", "adj"), ("equivalents", ["right"]))
        self.assertEqual(read("compound of firmando, the gerund of firmare, with lo", "verb"), ("form", []))
        self.assertEqual(read("A barangay of Siquijor, Siquijor, Philippines.", "name"), ("explanation", []))
        # a name keeps the name; "present at ..." is a remark
        self.assertEqual(read("Mary, mother of Jesus, present at the Crucifixion", "name"), ("equivalents", ["Mary"]))
        self.assertEqual(read("UNEP, United Nations Environment Programme", "name"),
                         ("equivalents", ["UNEP", "United Nations Environment Programme"]))
        self.assertEqual(read("the resin obtained of such a plant, balsam, balm", "noun"),
                         ("equivalents", ["balsam", "balm"]))
        self.assertEqual(read("To violate rules in order to gain, or attempt to gain, advantage from a situation.",
                              "verb"), ("explanation", []))
        self.assertEqual(read("Mary, mother of Jesus, Mary of Clopas", "name"), ("equivalents", ["Mary"]))
        self.assertEqual(read("To become untwisted or frayed, as the end of a rope, or the edge of canvas.", "verb"),
                         ("equivalents", ["to become untwisted", "to become frayed"]))
        self.assertEqual(read("high tide; high water; but not necessarily", "noun"),
                         ("equivalents", ["high tide", "high water"]))

    def test_its_grammar(self):
        self.assertEqual(read("big, large; great", "adj"), ("equivalents", ["big", "large", "great"]))
        self.assertEqual(read("hand (side; part, camp)", "noun"), ("equivalents", ["hand"]))
        self.assertEqual(read("dog, especially a small one", "noun"), ("equivalents", ["dog"]))
        self.assertEqual(read("to plot or scheme", "verb"), ("equivalents", ["to plot", "to scheme"]))
        self.assertEqual(read("throbbing or shooting pain", "noun"), ("equivalents", ["throbbing or shooting pain"]))
        self.assertEqual(read("to be allowed, permitted (to do something)", "verb"),
                         ("equivalents", ["to be allowed", "to be permitted"]))
        self.assertEqual(read("indicating possession: on, with", "prep"), ("equivalents", ["on", "with"]))
        self.assertEqual(read("鍍金, 滅金: plate", "verb"), ("equivalents", ["plate"]))
        self.assertEqual(read("a dog", "noun"), ("equivalents", ["dog"]))
        self.assertEqual(read("Water", "noun"), ("equivalents", ["water"]))

    def test_the_english_dictionary_refuses_a_contradiction_only(self):
        # "in" is a word of grammar for a verb's line; a word it does not know is no contradiction
        self.assertEqual(read("live, in", "verb"), ("equivalents", ["live"]))
        self.assertEqual(read("siblings, wished-for", "noun"), ("equivalents", ["siblings", "wished-for"]))
        self.assertEqual(read("to take care; to be careful", "verb"), ("equivalents", ["to take care", "to be careful"]))

    def test_without_the_english_dictionary_rules_one_and_two(self):
        with patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "none")):
            # rule 2 alone: a preposition after a verb's head is a fragment
            self.assertEqual(read("live, in", "verb"), ("equivalents", ["live"]))
            self.assertEqual(read("God, seen as self-sufficient and self-existent.", "name"), ("explanation", []))
            self.assertEqual(glossline.read("x", "noun")["why"], [])


class Synonyms(unittest.TestCase):
    """An own dictionary's definition: its synonyms, by each language's punctuation; a definition that explains
    gives none (lib/glosslexicon.py cut ، , ؛ ; and took every piece of two words, so a Chinese or Japanese
    sentence, written without spaces, was one "word")."""

    def setUp(self):
        # NO INSTALLED DICTIONARY DECIDES THESE ANSWERS (core's checkout has tr.db, where Irmak is a name: the name
        # rule then dropped it, and the test went red there only); a test that wants one builds its own
        self.tmp = tempfile.mkdtemp(prefix="parseh-gl-syn-")
        self.dirs = patch.object(lookup, "DICT_DIR", self.tmp)
        self.dirs.start()
        glossline._NAMES.clear()
        glossline._FORMS.clear()

    def tearDown(self):
        self.dirs.stop()
        glossline._NAMES.clear()
        glossline._FORMS.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_each_language(self):
        S = glossline.synonyms
        self.assertEqual(S("خوب، نیکو؛ پسندیده", "fa"), ["خوب", "نیکو", "پسندیده"])
        self.assertEqual(S("مجازاً: تیزرو.", "fa"), ["تیزرو"])
        self.assertEqual(S("جيد، حسن", "ar"), ["جيد", "حسن"])
        self.assertEqual(S("美丽；漂亮、好看", "zh"), ["美丽", "漂亮", "好看"])
        self.assertEqual(S("液體不斷流出的樣子", "zh"), [])
        self.assertEqual(S("中國戰國時期哲學家。", "zh"), [])
        self.assertEqual(S("美しい、きれい", "ja"), ["美しい", "きれい"])
        self.assertEqual(S("なかば酒に酔っていること。", "ja"), [])
        self.assertEqual(S("सुंदर, मनोहर", "hi"), ["सुंदर", "मनोहर"])
        self.assertEqual(S("Hund, Köter", "de"), ["Hund", "Köter"])
        self.assertEqual(S("an Zahl oder Intensität zunehmen", "de"), [])
        self.assertEqual(S("bello o grazioso", "it"), ["bello", "grazioso"])
        self.assertEqual(S("vedi casa", "it"), ["casa"])      # a pointer is followed one step (a0.8.7, kuşpalazı)
        self.assertEqual(S("仅按字面意思，并无比喻或俗语义；参见炒、魷魚。", "zh"), [])
        self.assertEqual(S("Action d’encocher.", "fr"), [])
        self.assertEqual(S("Apellido.", "es"), [])
        self.assertEqual(S("deutscher Nachname, Familienname", "de"), [])
        self.assertEqual(S("गैल । मार्ग । रास्ता ।", "hi"), ["गैल", "मार्ग", "रास्ता"])
        self.assertEqual(S("姓氏", "zh"), [])

    def test_a_pointer_names_its_head(self):
        """kuşpalazı «Difteri» (tr-en diagnosis): one word, a "see X" or a "synonym of X" names the head whose
        English it takes, one step only; a definition with other words of its own gives none."""
        S = glossline.synonyms
        self.assertEqual(S("Difteri", "tr"), ["Difteri", "difteri"])        # the sentence's capital, and the word
        self.assertEqual(S("Irmak", "tr"), ["Irmak", "ırmak"])              # Turkish's dotless i
        self.assertEqual(S("Hund", "de"), ["Hund"])                         # a German noun keeps its capital
        self.assertEqual(S("Keskin, acı", "tr"), ["Keskin", "keskin", "acı"])   # a list's first piece too
        self.assertEqual(S("Blanco, diana", "es"), ["Blanco", "blanco", "diana"])
        self.assertEqual(S("Hund, Köter", "de"), ["Hund", "Köter"])
        self.assertEqual(S("bkz. difteri", "tr"), ["difteri"])
        self.assertEqual(S("oda kelimesinin eş anlamlısı", "tr"), ["oda"])
        self.assertEqual(S("Sinonimo di casa.", "it"), ["casa"])
        self.assertEqual(S("Synonyme de maison.", "fr"), ["maison"])
        self.assertEqual(S("Sinónimo de casa.", "es"), ["casa"])
        self.assertEqual(S("نک شکوه.", "fa"), ["شکوه"])
        self.assertEqual(S("दे॰ 'मृग' ।", "hi"), ["मृग"])
        self.assertEqual(S("vedi casa di campagna, villa", "it"), [])       # the target is no head-sized word
        self.assertEqual(S("siehe unten", "de"), [])                        # where to look, not what it means
        self.assertEqual(S("siehe auch", "de"), [])
        self.assertEqual(S("نک‌ اجرا.", "fa"), ["اجرا"])               # the joiner after نک is no part of it
        self.assertEqual(S("Çoğunlukla çocuklarda görülen bulaşıcı hastalık", "tr"), [])


    def test_an_inflected_form_is_no_synonym(self):
        """tr nöbetleşe «Değişerek, sıra ile» came out "to change", takılı «Takılmış; tutturulmuş» "to stumble": a
        piece that is only an inflected form (değişerek, a converb of değişmek) brings its lemma's English, which is
        another part of speech and often another meaning. Measured on 104 fresh definition-only heads (tr, fr, hi):
        reached through a form only, 17 wrong, 1 rarer, 1 right; through a headword, 45 right, 16 rarer, 24 wrong."""
        import getdict
        src = os.path.join(self.tmp, "tr.jsonl")
        with open(src, "w", encoding="utf-8") as f:
            for r in ({"word": "değişmek", "pos": "verb", "senses": [{"glosses": ["to change"]}],
                       "forms": [{"form": "değişerek", "tags": ["converb"]}]},
                      {"word": "takılmak", "pos": "verb", "senses": [{"glosses": ["to stumble"]}],
                       "forms": [{"form": "takılmış", "tags": ["participle"]}]},
                      {"word": "hafifçe", "pos": "adv", "senses": [{"glosses": ["slightly"]}]}):
                f.write(json.dumps(dict(r, lang_code="tr"), ensure_ascii=False) + "\n")
        getdict.convert(src, "tr", lookup.path_for("tr"), say=lambda *a: None)
        self.assertEqual(glossline.synonyms("Değişerek", "tr"), [])
        self.assertEqual(glossline.synonyms("Takılmış; hafifçe", "tr"), ["hafifçe"])
        self.assertEqual(glossline.synonyms("Hafifçe", "tr"), ["Hafifçe", "hafifçe"])
        self.assertEqual(glossline.synonyms("yavaşça, hafifçe", "tr"), ["yavaşça", "hafifçe"])   # in no dictionary: kept

    def test_a_name_is_no_synonym(self):
        """विश्वमोहन «विष्णु ।» (diag-b, S-pivot-name-stays): the one word names a god, and the bilingual dictionary's
        entry for it is a NAME, so it gives the head no equivalent ("Vishnu" for a character): the head keeps its
        sound. A word with an ordinary entry is still followed (साधु)."""
        import getdict
        with tempfile.TemporaryDirectory(prefix="parseh-gl-name-") as d, patch.object(lookup, "DICT_DIR", d):
            src = os.path.join(d, "hi.jsonl")
            with open(src, "w", encoding="utf-8") as f:
                for r in ({"word": "विष्णु", "pos": "name", "senses": [{"glosses": ["Vishnu (a Hindu god)"]}]},
                          {"word": "साधु", "pos": "noun", "senses": [{"glosses": ["a sadhu; monk"]}]},
                          {"word": "शिव", "pos": "name", "senses": [{"glosses": ["Shiva"]}]},
                          {"word": "शिव", "pos": "adj", "senses": [{"glosses": ["auspicious"]}]}):
                    f.write(json.dumps(dict(r, lang_code="hi"), ensure_ascii=False) + "\n")
            getdict.convert(src, "hi", lookup.path_for("hi"), say=lambda *a: None)
            glossline._NAMES.clear()
            self.assertEqual(glossline.synonyms("विष्णु ।", "hi"), [])
            self.assertEqual(glossline.synonyms("दे॰ 'विष्णु' ।", "hi"), [])
            self.assertEqual(glossline.synonyms("साधु ।", "hi"), ["साधु"])
            self.assertEqual(glossline.synonyms("शिव । साधु ।", "hi"), ["साधु"])   # its first entry is the name
            glossline._NAMES.clear()



# ---------------------------------------------------------------- the measure (a0.8.7, core's step 7)
# core's cutter before the reader (lib/glosslexicon.py's short_items at 2d3e5ece), kept here as the baseline
_O_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_O_FORM_OF = re.compile(r"\b(form|spelling|plural|singular|variant|participle|stem|abbreviation|contraction|"
                        r"romanization|transliteration) of\b", re.I)


def old_cutter(line, n=3):
    t = _O_PAREN.sub("", line or "").strip()
    if _O_FORM_OF.search(t):
        return []
    out = []
    for part in re.split(r"[;,]", t):
        p = re.sub(r"^(e\.g\.|i\.e\.|esp\.|usually|often)\s+", "", part.strip()).strip(".:").strip()
        if not p or len(p.split()) > 4 or any(ch in p for ch in "=\"“”"):
            continue
        if p.lower() not in [o.lower() for o in out]:
            out.append(p)
        if len(out) >= n:
            break
    return out


def measure(lines):
    """(senses, empty by the old cutter, empty by the reader, headwords, headwords empty old, empty reader)."""
    heads, empty_o, empty_n = {}, 0, 0
    for h, pos, ln, tags in lines:
        o = bool(old_cutter(ln))
        r = glossline.read(ln, pos, tags)
        n = bool(r["equivalents"])
        empty_o += not o
        empty_n += not n
        was = heads.get(h, (False, False))
        heads[h] = (was[0] or o, was[1] or n)
    return (len(lines), empty_o, empty_n, len(heads), sum(not o for o, _n in heads.values()),
            sum(not n for _o, n in heads.values()))


class Measure(unittest.TestCase):
    """The commonest headwords' lines (tests/fixtures/glossline_common.json), read without the English dictionary
    (rule 3 off: the numbers do not move with it).  PINNED, with the full installed run beside them in
    TODOs/IMPLEMENTED-a0.8.7-dict.md (turn 10): a change to the reader that moves one says so here.  The reader
    may leave a headword empty that the old cutter did not only where the old cutter's items were a label: a
    name's ("a female given name"), a letter's, an affix's ("Third-person singular possessive suffix")."""

    PINNED = {
        # code: (senses, empty old, empty reader, headwords, headwords empty old, headwords empty reader)
        "fa": (638, 30, 38, 200, 2, 4),
        "tr": (557, 45, 60, 200, 7, 11),
        "ja": (1313, 157, 268, 200, 6, 8),
        "zh": (957, 75, 105, 200, 0, 0),
        "it": (1008, 58, 54, 200, 0, 0),
        "de": (929, 30, 42, 200, 0, 0),
        "en": (1544, 546, 670, 100, 8, 9),
    }

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, "fixtures", "glossline_common.json"), encoding="utf-8") as f:
            cls.data = json.load(f)

    def test_pinned(self):
        with patch.object(glossline, "_en_pos", lambda word, exact=False: None):
            got = {code: measure(self.data[code]["lines"]) for code in self.data}
        if os.environ.get("GLOSSLINE_PRINT"):
            for code, v in got.items():
                print('        "%s": %r,' % (code, v))
        self.assertEqual(got, self.PINNED)

    def test_new_empty_headwords_are_labels(self):
        """Every headword the reader leaves empty and the old cutter did not: all its lines are a name's, a
        letter's, an affix's or a form's, or explain what the word does."""
        allowed = ("a name's label", "a letter's or sign's name", "a form of another word", "opening words of an "
                   "explanation", "a counter: what it counts", "a name's description")
        with patch.object(glossline, "_en_pos", lambda word, exact=False: None):
            for code in self.data:
                by = {}
                for h, pos, ln, tags in self.data[code]["lines"]:
                    by.setdefault(h, []).append((ln, old_cutter(ln), glossline.read(ln, pos, tags)))
                for h, rs in by.items():
                    if any(r["equivalents"] for _l, _o, r in rs) or not any(o for _l, o, _r in rs):
                        continue
                    for ln, o, r in rs:
                        if o:
                            self.assertTrue(any(w.startswith(allowed) for w in r["why"]), (code, h, ln, r["why"]))



class CoreStepSeven(unittest.TestCase):
    """The lines core's reading of real glosses named (TODOs/IMPLEMENTED-a0.8.7-core.md, step 7)."""

    def test_a_describing_label_then_the_equivalent(self):
        for ln in ("connecting words to each other: and", "connecting two clauses: and",
                   "expressing two elements to be taken together or one at a time: and"):
            self.assertEqual(read(ln, "conj"), ("equivalents", ["and"]), ln)
        self.assertEqual(read("combining numbers in addition: plus", "conj"), ("equivalents", ["plus"]))
        self.assertEqual(read("particle denoting an oath: by", "conj"), ("equivalents", ["by"]))
        self.assertEqual(read("second-person personal pronoun: you, thou", "pron"), ("equivalents", ["you", "thou"]))

    def test_a_synonym_gives_its_gloss_in_any_quotes(self):
        # fa.db's ترن is written "synonym of قطار (qatâr, “train”)"; the coordinator drove it with ASCII quotes
        for ln in ("synonym of قطار (qatâr, “train”)", "synonym of قطار (qatâr, 'train')",
                   'synonym of قطار (qatâr, "train")'):
            self.assertEqual(read(ln, "noun"), ("equivalents", ["train"]), ln)

    def test_a_counter_gives_the_unit_it_is_not_what_it_counts(self):
        # 年 years, 分 minutes, 度 times, 公里: the unit a learner reads there
        self.assertEqual(read("years", "counter"), ("equivalents", ["years"]))
        self.assertEqual(read("minutes (duration)", "counter"), ("equivalents", ["minutes"]))
        self.assertEqual(read("times", "counter"), ("equivalents", ["times"]))
        self.assertEqual(read("kilometre/kilometer (SI unit)", "classifier"), ("equivalents", ["kilometre"]))
        # 本, 匹, 枚: what is counted is no equivalent
        for ln in ("falcons", "small animals", "counter for flat and thin objects, such as sheets",
                   "long cylindrical things such as glasses of drink", "Classifier for wells, springs, caves, etc.."):
            self.assertEqual(read(ln, "counter")[0], "explanation", ln)

    def test_short_phrases_are_equivalents(self):
        self.assertEqual(read("not at all", "adv"), ("equivalents", ["not at all"]))
        self.assertEqual(read("husband of maternal aunt", "noun"), ("equivalents", ["husband of maternal aunt"]))
        self.assertEqual(read("must, had to", "verb"), ("equivalents", ["must", "had to"]))
        self.assertEqual(read("of one's own", "pron"), ("equivalents", ["of one's own"]))
        self.assertEqual(read("for the time being", "adv"), ("equivalents", ["for the time being"]))
        self.assertEqual(read("at hand; with or on oneself", "noun")[1][:1], ["at hand"])
        self.assertEqual(read("should, it is good to", "verb"), ("equivalents", ["should"]))
        self.assertEqual(read("there is, there are", "verb"), ("equivalents", ["there is", "there are"]))

    def test_x_one_who_keeps_x(self):
        self.assertEqual(read("passenger, someone who is riding", "noun"), ("equivalents", ["passenger"]))
        self.assertEqual(read("servant, one who is hired to perform domestic duties", "noun"),
                         ("equivalents", ["servant"]))

    def test_a_grammatical_description_is_no_equivalent(self):
        self.assertEqual(read("An unspecified example of (something); the indefinite article.", "article"),
                         ("explanation", []))
        self.assertEqual(read("The people spoken, or written to, as an object.", "pron"), ("explanation", []))
        self.assertEqual(read("person of high rank", "noun"), ("equivalents", ["person of high rank"]))

    def test_marks_of_gender_and_number_are_notes(self):
        self.assertEqual(glossline.table_items("tuo m tua f tuoi m pl tue"), ["tuo", "tua", "tuoi", "tue"])
        self.assertEqual(glossline.table_items("chiaro m or f chiara"), ["chiaro", "chiara"])
        self.assertEqual(glossline.table_items("colpo m di frusta"), ["colpo di frusta"])
        self.assertEqual(glossline.table_items("casa"), ["casa"])

    def test_a_counter_and_a_synonym(self):
        self.assertEqual(read("falcons", "counter"), ("explanation", []))
        self.assertEqual(read("synonym of قطار (qatâr, “train”)", "noun"), ("equivalents", ["train"]))
        self.assertEqual(read("Expresses an obligation, equivalent to English must, have to", "verb"),
                         ("equivalents", ["must", "have to"]))

if __name__ == "__main__":
    unittest.main()
