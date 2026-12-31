# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the Chinese Ministry of Education's Revised Mandarin Chinese Dictionary as a second own dictionary of
Chinese (the owner's decision, 12-25): the Ministry's zip of one spreadsheet, read with the standard library, each
entry stored as the Ministry wrote it (CC BY-ND 3.0 TW: no entry changed, nothing converted to simplified), in
traditional characters, a part of speech to an entry, the numbered lines its senses, its reading the pinyin."""
import io
import json
import os
import sqlite3
import sys
import unittest
from unittest import mock
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.realpath(__file__))
import owndict                                                  # noqa: E402
from test_owndict import Own                                    # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer

COLS = ["字詞名", "辭條別名", "字數", "字詞號", "部首字", "總筆畫數", "部首外筆畫數", "多音排序", "注音一式",
        "變體類型 1:變 2:又音 3:語音 4:讀音 5:或讀", "變體注音", "漢語拼音", "變體漢語拼音", "相似詞", "相反詞", "釋義",
        "多音參見訊息", "異體字"]
ROWS = [
    {"字詞名": "這", "多音排序": "1", "漢語拼音": "zhè",
     "釋義": "[代]\n指稱較近的人、事、時間或地方。\n[形]\n指示形容詞。如：「這裡」、「這個人」。"},
    {"字詞名": "這", "多音排序": "2", "漢語拼音": "zhèi", "釋義": "[代]\n「這」、「一」兩字的合音。"},
    {"字詞名": "想", "多音排序": "0", "漢語拼音": "xiǎng",
     "釋義": "[動]_x000D_\n1.思索、思考。如：「想辦法」。_x000D_\n2.欲、要、打算、希望。如：「想結婚」。"},
    {"字詞名": "老師", "多音排序": "0", "漢語拼音": "lǎo shī", "相似詞": "先生、師長、教師", "相反詞": "學生",
     "釋義": "1.對傳授道業、學問或技藝者的尊稱。\n2.學生對先生的尊稱。"},
    {"字詞名": "八", "多音排序": "0", "漢語拼音": "bā",
     "釋義": "[名]\n1.介於七與九之間的自然數。\n（「八」字口語連用在去聲字前讀成陽平，如：「八號」。）"},
    {"字詞名": "聲", "多音排序": "0", "漢語拼音": "shēng", "釋義": "[名]\n物體振動所發出的音波。"},
    {"字詞名": "声", "多音排序": "0", "漢語拼音": "shēng", "釋義": "「聲」的異體字。"},
    {"字詞名": "&8ff0._104_0.gif;", "多音排序": "0", "漢語拼音": "zhuàng", "釋義": "[名]\n中國少數民族之一。"},
]


def col(i):
    return chr(ord("A") + i)


def xlsx(rows):
    """A spreadsheet as the Ministry's is shaped: a header row of the column names, then a row per entry."""
    def cells(r, vals):
        return "".join('<c r="%s%d" t="inlineStr"><is><t>%s</t></is></c>' % (col(i), r, escape(v))
                       for i, v in enumerate(vals) if v)
    body = [cells(1, COLS)] + [cells(n + 2, [row.get(c, "") for c in COLS]) for n, row in enumerate(rows)]
    sheet = ('<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/'
             'spreadsheetml/2006/main"><sheetData>%s</sheetData></worksheet>'
             % "".join('<row r="%d">%s</row>' % (n + 1, b) for n, b in enumerate(body)))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return buf.getvalue()


class Ministry(Own):
    def setUp(self):
        super().setUp()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("dict_revised_2015_20260929.xlsx", xlsx(ROWS))
            z.writestr("dict_revised_2015_20260929_欄位說明.xlsx", xlsx([]))
        self.db = owndict.build("zh.moe", say=lambda *a: None, src=self.write("moe.zip", buf.getvalue()))

    def rows(self, word):
        c = sqlite3.connect(self.db)
        return [(pos, sound, [g for (g,) in c.execute("SELECT gloss FROM sense WHERE entry_id = ? ORDER BY n", (eid,))])
                for eid, pos, sound in c.execute("SELECT id, pos, sound FROM entry WHERE word = ? ORDER BY id", (word,))]

    def test_declared_beside_the_wiktionary_with_the_ministrys_attribution(self):
        code, x = owndict.declared("zh.moe")
        self.assertEqual((code, x["format"], x["credit"]["licence"]), ("zh", "moe-revised", "CC BY-ND 3.0 TW"))
        self.assertIn("中華民國教育部（Ministry of Education, R.O.C.）。《重編國語辭典修訂本》（版本編號：2015_20260929）",
                      x["credit"]["by"])

    def test_a_part_of_speech_to_an_entry_and_a_reading_to_each(self):
        self.assertEqual(self.rows("這"), [
            ("pron", "zhè", ["指稱較近的人、事、時間或地方。"]),
            ("adj", "zhè", ["指示形容詞。如：「這裡」、「這個人」。"]),
            ("pron", "zhèi", ["「這」、「一」兩字的合音。"])])

    def test_the_numbered_lines_are_the_senses_as_written(self):
        # the number is the order; the line, its examples within it, stays as the Ministry wrote it
        self.assertEqual(self.rows("想"), [("verb", "xiǎng", ["思索、思考。如：「想辦法」。",
                                                               "欲、要、打算、希望。如：「想結婚」。"])])
        self.assertEqual(self.rows("老師")[0][2], ["對傳授道業、學問或技藝者的尊稱。", "學生對先生的尊稱。"])

    def test_synonyms_and_opposites(self):
        c = sqlite3.connect(self.db)
        self.assertEqual(sorted(c.execute("SELECT rel, word FROM related")),
                         [("ant", "學生"), ("syn", "先生"), ("syn", "師長"), ("syn", "教師")])

    def test_a_note_in_parentheses_is_no_sense_and_a_head_drawn_as_a_picture_is_left_out(self):
        self.assertEqual(self.rows("八"), [("noun", "bā", ["介於七與九之間的自然數。"])])
        c = sqlite3.connect(self.db)
        self.assertEqual(c.execute("SELECT count(*) FROM entry WHERE word LIKE '%gif%'").fetchone()[0], 0)
        import json
        y = json.loads(dict(c.execute("SELECT key, value FROM meta"))["yield"])
        self.assertEqual((y["rows"], y["heads_drawn_as_pictures"], y["notes"]), (8, 1, 1))

    def test_found_by_resolve_in_traditional_only(self):
        import resolve
        got = resolve.find("zh", "想", sources=["zh.moe"], analyze=False)
        self.assertEqual([(c["source"], c["headword"]) for c in got], [("zh.moe", "想")])


    def test_a_variant_leads_to_the_entry_it_names(self):
        # 声 is 「聲」的異體字 in the Ministry's own words: its line stays, and 聲 is reached from it
        import resolve
        got = resolve.find("zh", "声", sources=["zh.moe"], analyze=False)
        self.assertEqual([(c["headword"], c["how"][-1]["step"]) for c in got], [("声", "as-written"), ("聲", "pointer")])


    def test_a_caller_that_says_nothing_gets_nothing_of_a_source_never_derived_from(self):
        # core's and the coordinator's ruling (12-25): "derive": false is the default's job, so a composing caller
        # written tomorrow without the argument takes nothing of the Ministry's; a caller that quotes the entry whole
        # and credited (the Dictionary door) or asks only whether there is one and of which part of speech says so
        import resolve
        for reader in (False, True):
            with mock.patch.object(resolve, "OWN_READER", reader):
                self.assertEqual(owndict.entries("zh", "想"), [], reader)
                self.assertEqual(owndict.entries("zh", "想", usual_first=True), [], reader)
                got = owndict.entries("zh", "想", quoted=True)
                self.assertEqual([(e["source"], e["headword"]) for e in got], [("zh.moe", "想")], reader)
                self.assertEqual([e["source"] for e in owndict.entries("zh", "想", quoted=True, usual_first=True)],
                                 ["zh.moe"], reader)


class OneCredit(unittest.TestCase):
    """owndict.credit(key): the one function a bundle, a pack or an export asks for a source's credit (the pages
    lane, 12-25), its words as lib/languages.json gives them, never a copy of the strings."""

    def test_a_key_or_an_entry_id_gives_the_record_s_credit_and_nothing_else_does(self):
        for code, name in (("zh", "moe"), ("zh", "wiktionary"), ("fa", "wiktionary")):
            x = owndict.declared("%s.%s" % (code, name))[1]
            want = dict({k: v for k, v in x["credit"].items() if k in ("by", "home", "licence", "note") and v},
                        key="%s.%s" % (code, name), name=x["name"])
            self.assertEqual(owndict.credit("%s.%s" % (code, name)), want)
            self.assertEqual(owndict.credit("%s.%s:12" % (code, name)), want)
        self.assertEqual(owndict.credit("zh.moe")["licence"], "CC BY-ND 3.0 TW")
        for other in ("en", "bilingual", "corpus", "", None, "zh.nosuch", "zh"):
            self.assertIsNone(owndict.credit(other), other)
        owndict.credit("zh.moe")["by"] = "changed"
        self.assertNotEqual(owndict.credit("zh.moe")["by"], "changed")

class CarriedWholeOrNotAtAll(unittest.TestCase):
    """The coordinator's ruling of 12-25 (the owner may change it: the rights are his): a Ministry entry is never cut,
    reworded, merged or translated where it is stored or sent; a pack, an export or a synced record carries it whole
    with its credit, or nothing of it.  Today no code path copies an own dictionary's sense into any of them: these
    tests fail the day one does, so that it is built with the rule."""

    LIB = os.path.join(os.path.dirname(HERE), "lib")

    def test_a_no_derivatives_source_is_carried_whole_only(self):
        self.assertTrue(owndict.whole_only("zh.moe"))
        self.assertFalse(owndict.whole_only("zh.wiktionary"))
        self.assertFalse(owndict.whole_only("tr.kenet"))
        # one key: the record's "derive": false, which lib/glosslexicon.py asks too (core, bcd912e3)
        self.assertIs(owndict.declared("zh.moe")[1].get("derive"), False)

    def test_no_pack_export_or_sync_module_reads_an_own_dictionary(self):
        import re
        for name in ("wordpack", "wordstore", "wordgen", "bundle", "shelf", "syncunits", "wholebackup"):
            with open(os.path.join(self.LIB, name + ".py"), encoding="utf-8") as fh:
                src = fh.read()
            self.assertIsNone(re.search(r"\bowndict\b|\bresolve\.find\b", src),
                              "%s reads an own dictionary: carry a whole_only source whole or not at all" % name)


class TheGlossingRecordTakesNothingOfTheMinistry(Own):
    """The coordinator's ruling (12-25): a text bundle carries glossing.json (the pages lane), so a chosen sense's
    definition from a FREE own dictionary travels; nothing whose source is never derived from ("derive": false,
    zh.moe) may be in it.  Chinese glossed with zh.moe installed beside a free source (zh.wiktionary): every sense
    the record names, chosen or a candidate, is the bilingual dictionary's or the free source's, the lexicon stores
    no row of zh.moe, and the bundle carries the record as it is."""

    WORD = "想"                 # in the Ministry's file (ROWS) and the free source both

    def setUp(self):
        import lookup
        from installed import needs_dictionaries
        needs_dictionaries(self, "zh", "en")        # the installed bilingual dictionaries, read before Own's temp dir
        shipped = lookup.DICT_DIR
        super().setUp()
        for f in ("zh.db", "en.db"):
            os.symlink(os.path.join(shipped, f), os.path.join(lookup.DICT_DIR, f))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("dict_revised_2015_20260929.xlsx", xlsx(ROWS))
            z.writestr("dict_revised_2015_20260929_欄位說明.xlsx", xlsx([]))
        owndict.build("zh.moe", say=lambda *a: None, src=self.write("moe.zip", buf.getvalue()))
        w = owndict.Writer(owndict.path_for("zh.wiktionary"), "zh")
        w.add({"word": self.WORD, "pos": "verb",
               "senses": [{"gloss": "思考。", "labels": [], "examples": [{"text": "我想一想。"}], "syn": ["思考"]}]})
        w.close({"name": "Chinese Wiktionary", "rules": "2", "language": "zh"})
        import glosslexicon
        lex = mock.patch.object(glosslexicon, "LEXICON_DIR", os.path.join(self.tmp, "lexicon"))
        lex.start()
        self.addCleanup(lex.stop)
        self.addCleanup(glosslexicon.close_all)

    def test_no_sense_of_the_ministry_is_chosen_offered_stored_or_carried(self):
        import sqlite3
        import bundle
        import glossing
        import glosslexicon
        self.assertEqual(sorted(e["source"] for e in owndict.entries("zh", self.WORD, quoted=True)),
                         ["zh.moe", "zh.wiktionary"])          # both installed, both hold the word
        word = glossing.choose_at("zh", "en", "我想你。", [1, 2])
        c = sqlite3.connect(glosslexicon.path_for("zh", "en"))
        stored = dict(c.execute("SELECT id, entry FROM sense WHERE origin = 'own'"))
        self.assertFalse([e for e in stored.values() if e.startswith("zh.moe:")])
        self.assertTrue([e for e in stored.values() if e.startswith("zh.wiktionary:")])
        named = {word["sense"]["id"]} | {a["sense"] for a in word.get("alts") or ()} | \
            {a["sense"] for a in word.get("senses_any") or ()}
        own = {stored[i] for i in named if i in stored}
        self.assertTrue(own and all(e.startswith("zh.wiktionary:") for e in own), own)
        # the record as glossing.json keeps the chunk's words, and the text bundle carries it, unchanged
        book = os.path.join(self.tmp, "book")
        os.makedirs(book)
        with open(os.path.join(book, "glossing.json"), "w", encoding="utf-8") as fh:
            json.dump({"chunks": {"1": {"words": [word]}}}, fh, ensure_ascii=False)
        take, _left = bundle._carried("book", book, "text")
        self.assertIn("glossing.json", take)
        with open(os.path.join(book, "glossing.json"), "rb") as fh:
            carried = bundle._cleaned("glossing.json", fh.read()).decode("utf-8")
        for moe in ("思索", "打算", "想辦法", "想結婚", "zh.moe"):
            self.assertNotIn(moe, carried)


if __name__ == "__main__":
    unittest.main()
