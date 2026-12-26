# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the local-glossing brief B: the dictionary in its own language (lib/owndict.py), built from a ready extract
of kaikki (B1) and from an edition's dump through Parseh's own parser (lib/wikiparse.py, B2).

The extract and the dump are made here, small, from pages as the editions write them (the Persian ones copied from
the dump of 2026-12-01, cut short).  No test reads the network: the fetch is from a file:// address."""
import bz2
import gzip
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.realpath(__file__))
import lookup                                                  # noqa: E402
import owndict
import wikiparse                                                 # noqa: E402

ZW = "\u200c"
DAST = """==فارسی==
===ریشه‌ لغت===
*{{پهلوی}}
===آوایش===
*/دَست/
*[[File:LL-Q9168 (fas)-Berrely-دست.wav|بندانگشتی]]
===[[file:Nuvola apps bookcase2.svg|40px]] اسم===
'''دست'''
#(جانوری): بخش انتهایی هر یک از دو عضو طرفین بالاتنه انسان پایین‌تر از [[مچ]]، شامل [[کف]]، و پنج [[انگشت]].
#دسته، جناح، لشکر.
#قاعده، روش.
====[[file:Nuvola apps bookcase2.svg|40px]] مصدر لازم====
'''دست‌افشاندن'''
#رقص و پایکوبی کردن.
====[[تصویر:Information icon4.svg|35px]] مثال‌ها====
#دست پا چلفتی کنایه از: بی عرضه، نالایق، بی دست و پا.
#دست از پا درازتر کنایه از: بی نصیب، ناموفق، ناکام.
#دست‌داشتن دخالت داشتن.
====برگردان‌ها====
{{برگردان-بالا|اندام بدن}}
*{{انگلیسی}}: {{ت|en|hand}}
*[[paw]]
*[[manipulation]]
{{ترجمه-پایین}}
====منابع====
*فرهنگ لغت معین

[[رده:اسم‌های فارسی]]
"""
FEKR = """==فارسی==
===آوایش===
*/فِکر/کردَن/
===[[file:Nuvola apps bookcase2.png|40px]] مصدر فعل لازم===
'''فکر کردن'''
#منتسب به [[فکر]]، قوای ذهنی خود را به کار انداختن، [[اندیشیدن]].
====برگردان‌ها====
*{{انگلیسی}}: [[think]]
"""
MOIN = """(مُ تَ بِ)

==عربی==
(اِ

==فارسی==
===ریشه‌شناسی===
(اِمف.)
# عاریت گرفته شده.
====منابع====
* فرهنگ لغت معین
"""
TERM = """==فارسی==
حوزه: [زیست‌شناسی-ژن‌شناسی و زیست‌فنّاوری]
# دیده نشدن برخی فام‌تن‌های یک یاخته در یاخته‌های دختری حاصل از آن.
"""
BAHARI = """==فارسی==
===آوایش===
*/خِرچْ/
===[[file:Nuvola apps bookcase2.png|40px]] اسم صوت===
'''خرچ'''
#صدای خرد شدن یا شکستن استخوان.

[[رده:اسم‌های زبان بهاری]]
"""
STUB = """==فارسی==
====برگردان‌ها====
;{{انگلیسی}}: [[outcast]]
"""
ENGLISH = """=={{{3|انگلیسی}}}==
===اسم===
#دست
"""
PAGES = [("دست", DAST), ("فکرکردن", FEKR), ("فکر کردن", "#تغییرمسیر [[فکرکردن]]"), ("معار", MOIN),
         ("ناپدیدی فام‌تنی", TERM), ("خرچ", BAHARI), ("منحصرکردن", STUB), ("hand", ENGLISH)]


def dump(pages):
    xml = ['<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/">']
    for title, text in pages:
        xml.append("<page><title>%s</title><ns>0</ns><revision><text>%s</text></revision></page>"
                   % (escape(title), escape(text)))
    xml.append("<page><title>Talk:x</title><ns>1</ns><revision><text>#x</text></revision></page></mediawiki>")
    return bz2.compress("\n".join(xml).encode("utf-8"))


KAIKKI = [
    {"word": "göz", "lang_code": "tr", "pos": "noun", "senses": [
        {"glosses": ["Görme organı."], "raw_tags": ["organlar"],
         "examples": [{"text": "Gözü iki numara miyop."}]},
        {"glosses": ["oda kelimesinin eş anlamlısı"]},
        {"glosses": ["suyun topraktan kaynadığı yer."], "topics": ["geography"]}],
     "sounds": [{"ipa": "/ɟœz/"}],
     "synonyms": [{"word": "basar", "sense": "Görme organı."}, {"word": "(per es. palazzo"}],
     "idioms": [{"word": "göz atmak"}], "proverbs": [{"word": "göz görmeyince gönül katlanır"}]},
    {"word": "gözü", "lang_code": "tr", "pos": "noun",
     "senses": [{"glosses": ["göz sözcüğünün belirtme hâli"], "tags": ["form-of", "accusative"],
                 "form_of": [{"word": "göz"}]}]},
    {"word": "göz atmak", "lang_code": "tr", "pos": "phrase", "senses": [{"glosses": ["kısaca bakmak"]}]},
    {"word": "kelebek", "lang_code": "tr", "pos": "noun", "senses": [{"glosses": ["kelebek ( approfondimento) f sing"]}]},
    {"word": "hand", "lang_code": "en", "pos": "noun", "senses": [{"glosses": ["el"]}]},
    {"title": "Göz", "redirect": "göz", "pos": "hard-redirect"},
]


class Own(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="owndict-")
        self.dirs = mock.patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))
        self.dirs.start()
        os.makedirs(lookup.DICT_DIR)

    def tearDown(self):
        self.dirs.stop()
        shutil.rmtree(self.tmp)

    def write(self, name, data):
        p = os.path.join(self.tmp, name)
        with open(p, "wb") as fh:
            fh.write(data)
        return p


class Persian(Own):
    def setUp(self):
        super().setUp()
        self.src = self.write("fa.xml.bz2", dump(PAGES))
        owndict.build("fa.wiktionary", src=self.src, say=lambda *a: None)
        self.db = owndict.path_for("fa.wiktionary")

    def test_senses_labels_and_the_written_sound(self):
        e = [x for x in owndict.entries("fa", "دست") if x["headword"] == "دست"][0]
        self.assertEqual([s["definition"] for s in e["senses"]],
                         ["بخش انتهایی هر یک از دو عضو طرفین بالاتنه انسان پایین‌تر از مچ، شامل کف، و پنج انگشت.",
                          "دسته، جناح، لشکر.", "قاعده، روش."])
        self.assertEqual(e["senses"][0]["labels"], ["جانوری"])
        self.assertEqual((e["pos"], e["kind"], e["pron"], e["under"]), ("noun", "word", "دَست", None))
        self.assertEqual(owndict.entry("fa", e["id"])["headword"], "دست")

    def test_a_switch_of_the_wiki_software_is_no_word_of_a_definition(self):
        o = {"word": "\u66f8", "lang_code": "zh", "pos": "noun", "senses": [
            {"glosses": ["__NOTITLECONVERT__ \u6210\u518a\u7684\u8457\u4f5c"], "examples": [{"text": "\u8b80 _____ \u66f8"}]}]}
        got = owndict._kaikki_entry(o, "zh")
        self.assertIn("\u6210\u518a\u7684\u8457\u4f5c", repr(got))
        self.assertNotIn("NOTITLECONVERT", repr(got))
        self.assertIn("_____", repr(got), "a blank to fill in is the dictionary's own")

    def test_a_second_headword_on_the_page_is_its_own_entry(self):
        e = owndict.entries("fa", "دست" + ZW + "افشاندن")
        self.assertEqual([(x["headword"], x["pos"], x["senses"][0]["definition"]) for x in e],
                         [("دست" + ZW + "افشاندن", "verb", "رقص و پایکوبی کردن.")])

    def test_idioms_with_their_own_definitions(self):
        e = owndict.entries("fa", "دست از پا درازتر")
        self.assertEqual([(x["kind"], x["senses"][0]["definition"], x["senses"][0]["labels"]) for x in e],
                         [("idiom", "بی نصیب، ناموفق، ناکام.", ["کنایه", "figurative"])])
        head = [x for x in owndict.entries("fa", "دست") if x["headword"] == "دست"][0]
        self.assertEqual(head["related"], [("idiom", "دست پا چلفتی"), ("idiom", "دست از پا درازتر")])
        self.assertEqual(sorted(u["headword"] for u in owndict.units("fa", "دست")),
                         ["دست از پا درازتر", "دست پا چلفتی"])
        self.assertEqual(e[0]["under"], head["id"])
        self.assertEqual(sorted((w, k) for _i, w, k in owndict.multiword("fa")),
                         [("دست از پا درازتر", "idiom"), ("دست پا چلفتی", "idiom"), ("فکر کردن", "compound-verb"),
                          ("ناپدیدی فام‌تنی", "phrase")])
        # a line whose idiom has no marker is not split and not kept
        self.assertEqual(owndict.entries("fa", "دست" + ZW + "داشتن"), [])

    def test_headwords_starting_with_a_text(self):
        # the Dictionary door's search (lane dictdoor, 12-25): headwords whose folded form begins with the folded text,
        # shortest first, every installed source in the order declared
        got = owndict.starting("fa", "دست")
        heads = [x["headword"] for x in got]
        self.assertEqual(heads[0], "دست")
        self.assertIn("دست از پا درازتر", heads)
        self.assertEqual([len(owndict.fold(h, "fa")) for h in heads], sorted(len(owndict.fold(h, "fa")) for h in heads))
        self.assertEqual(set(got[0]), {"id", "headword", "kind", "pos", "source"})
        self.assertEqual(got[0]["source"], "fa.wiktionary")
        self.assertEqual(owndict.entry("fa", got[0]["id"])["headword"], "دست")
        self.assertEqual(len(owndict.starting("fa", "دست", limit=2)), 2)
        self.assertEqual(owndict.starting("fa", "فکرکر")[0]["headword"], "فکر کردن", "a folded prefix")
        self.assertEqual(owndict.starting("fa", ""), [])
        self.assertEqual(owndict.starting("tr", "göz"), [], "no source installed")

    def test_a_compound_verb_its_sound_by_its_words_and_the_redirect(self):
        for asked in ("فکر کردن", "فکرکردن", "فکر" + ZW + "کردن"):
            e = owndict.entries("fa", asked)
            self.assertEqual([(x["headword"], x["kind"], x["pos"], x["pron"]) for x in e],
                             [("فکر کردن", "compound-verb", "verb", "فِکر کردَن")], asked)
        c = sqlite3.connect(self.db)
        self.assertEqual(c.execute("SELECT page, target FROM redirect").fetchall(), [("فکر کردن", "فکرکردن")])

    def test_moin_page_and_academy_term(self):
        e = owndict.entries("fa", "معار")
        self.assertEqual([(x["pos"], x["hint"], x["senses"][0]["definition"]) for x in e],
                         [("adj", "مُ تَ بِ", "عاریت گرفته شده.")])
        e = owndict.entries("fa", "ناپدیدی فام‌تنی")
        self.assertEqual(e[0]["labels"], ["زیست‌شناسی-ژن‌شناسی و زیست‌فنّاوری"])
        self.assertEqual(e[0]["kind"], "phrase")

    def test_translations_are_never_read(self):
        c = sqlite3.connect(self.db)
        text = " ".join(str(v) for t in ("entry", "sense", "example", "related", "part", "form")
                        for row in c.execute("SELECT * FROM %s" % t) for v in row)
        for english in ("hand", "paw", "manipulation", "think", "outcast"):
            self.assertNotIn(english, text)

    def test_the_yield(self):
        c = sqlite3.connect(self.db)
        y = json.loads(dict(c.execute("SELECT key, value FROM meta"))["yield"])
        self.assertEqual({k: y[k] for k in ("pages", "redirect", "understood", "excluded", "no_definition",
                                             "not_language")},
                         {"pages": 8, "redirect": 1, "understood": 4, "excluded": 1, "no_definition": 1,
                          "not_language": 1})
        self.assertEqual(y["example_lines_not_split"], 1)
        self.assertEqual([x["page"] for x in y["unread_sample"]], ["منحصرکردن"])
        self.assertEqual(owndict.entries("fa", "خرچ"), [])

    def test_about_older_and_remove(self):
        self.assertTrue(owndict.available("fa"))
        self.assertFalse(owndict.available("tr"))
        src = owndict.sources("fa")[0]
        self.assertEqual((src["id"], src["licence"], src["entries"], src["pages"]),
                         ("fa.wiktionary", "CC BY-SA 4.0", 7, 8))
        a = owndict.about("fa.wiktionary")
        self.assertTrue(a["have"])
        self.assertFalse(a["older"])
        self.assertEqual(a["entries"], 7)
        with mock.patch.object(owndict, "OWN_RULES", owndict.rules_for("wikimedia-dump") + 1):
            self.assertTrue(owndict.about("fa.wiktionary")["older"])
        self.assertTrue(owndict.remove("fa.wiktionary"))
        self.assertFalse(owndict.installed("fa.wiktionary"))
        self.assertEqual(owndict.entries("fa", "دست"), [])
        self.assertFalse(owndict.available("fa"))

    def _rules(self, key, n):
        c = sqlite3.connect(owndict.path_for(key))
        c.execute("UPDATE meta SET value = ? WHERE key = 'rules'", (str(n),))
        c.commit()
        c.close()

    def test_a_dump_read_by_the_parser_before_the_audit_is_older(self):
        # the parser of 12-25 takes definitions it dropped (lib/wikiparse.py): an edition's file read by the parser
        # before it says so; a kaikki file, which the parser never read, does not
        self.assertFalse(owndict.about("fa.wiktionary")["older"])
        self._rules("fa.wiktionary", 2)
        self.assertTrue(owndict.about("fa.wiktionary")["older"])


AZMIYAN = """==فارسی==
====برگردان‌ها====
;{{انگلیسی}}: [[through]]
*[[abrogate]]
*[[abolish]]
*[[logogriph]]
*{{fr}}: [[parmi]]
*[[entre]]
*{{آلمانی}}: {{ت|de|durch}}
#ازمیان بردن
"""


class Unsorted(Own):
    """THE TRANSLATIONS SECTIONS AS A WITNESS (a0.8.7, off): their unsorted English lists in a table of their own,
    never an entry's sense; owndict.unsorted(code, word) reads them."""
    def build(self, on):
        with mock.patch.object(wikiparse, "UNSORTED", on):
            owndict.build("fa.wiktionary", src=self.write("fa.xml.bz2", dump(PAGES + [("ازمیان", AZMIYAN)])),
                          say=lambda *a: None)
        return owndict.path_for("fa.wiktionary")

    def test_off_by_default_nothing_is_kept(self):
        self.assertFalse(wikiparse.UNSORTED)
        db = self.build(False)
        self.assertEqual(owndict.unsorted("fa", "دست"), [])
        c = sqlite3.connect(db)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'unsorted'").fetchone()[0], 0)

    def test_on_the_english_lines_only_in_their_order(self):
        db = self.build(True)
        self.assertEqual(owndict.unsorted("fa", "دست"), ["hand", "paw", "manipulation"])
        self.assertEqual(owndict.unsorted("fa", "فکر‌کردن"), ["think"])
        # a page with no definition of its own keeps its list; another language's lines never (parmi, entre, durch)
        self.assertEqual(owndict.unsorted("fa", "ازمیان"), ["through", "abrogate", "abolish", "logogriph"])
        # read as every own entry is, by its folded spelling (spaces and joiners out): از میان finds ازمیان
        self.assertEqual(owndict.unsorted("fa", "از میان"), ["through", "abrogate", "abolish", "logogriph"])
        # and never a sense, an example or a related word
        c = sqlite3.connect(db)
        text = " ".join(str(v) for t in ("entry", "sense", "example", "related", "part", "form")
                        for row in c.execute("SELECT * FROM %s" % t) for v in row)
        for english in ("hand", "paw", "think", "through", "abolish"):
            self.assertNotIn(english, text)
        self.assertEqual(c.execute("SELECT value FROM meta WHERE key = 'unsorted_pages'").fetchone()[0], "4")


class Turkish(Own):
    def setUp(self):
        super().setUp()
        self.src = self.write("tr.jsonl.gz", gzip.compress(
            "\n".join(json.dumps(o, ensure_ascii=False) for o in KAIKKI).encode("utf-8")))
        owndict.build("tr.wiktionary", src=self.src, say=lambda *a: None)

    def test_a_kaikki_file_is_not_older_for_the_parsers_rules(self):
        c = sqlite3.connect(owndict.path_for("tr.wiktionary"))
        c.execute("UPDATE meta SET value = '2' WHERE key = 'rules'")
        c.commit()
        c.close()
        self.assertFalse(owndict.about("tr.wiktionary")["older"])

    def test_senses_synonyms_by_sense_and_a_form(self):
        e = owndict.entries("tr", "gözü")
        self.assertEqual([(x["headword"], x["via"], x["pron"]) for x in e], [("göz", "form", "/ɟœz/")])
        s = e[0]["senses"]
        self.assertEqual([x["definition"] for x in s],
                         ["Görme organı.", "oda kelimesinin eş anlamlısı", "suyun topraktan kaynadığı yer."])
        self.assertEqual((s[0]["synonyms"], s[0]["labels"], s[0]["examples"][0]),
                         (["basar"], ["organlar"], "Gözü iki numara miyop."))
        self.assertEqual(s[1]["synonyms"], ["oda"])
        self.assertEqual(s[2]["labels"], ["geography"])
        self.assertEqual(sorted(e[0]["related"]), [("idiom", "göz atmak"), ("proverb", "göz görmeyince gönül katlanır")])

    def test_idiom_entry_redirect_and_what_is_left_out(self):
        self.assertEqual([(x["kind"], x["senses"][0]["definition"]) for x in owndict.entries("tr", "göz atmak")],
                         [("idiom", "kısaca bakmak")])
        self.assertEqual([u["headword"] for u in owndict.units("tr", "göz")], ["göz atmak"])
        self.assertEqual(owndict.entries("tr", "kelebek"), [])            # the headword and shorthand only
        self.assertEqual(owndict.entries("tr", "hand"), [])               # another language's entry
        c = sqlite3.connect(owndict.path_for("tr.wiktionary"))
        self.assertEqual(c.execute("SELECT page, target FROM redirect").fetchall(), [("Göz", "göz")])
        self.assertNotIn("(per es. palazzo", [w for (w,) in c.execute("SELECT word FROM related")])


class FormOfAForm(Turkish):
    """A form row whose lemma is itself only a form (German bereitstehenden -> bereitstehend -> bereitstehen: 124,459
    of the German own dictionary's 813,532 form rows): followed to the entry, a loop guarded."""
    def add(self, rows):
        c = sqlite3.connect(owndict.path_for("tr.wiktionary"))
        c.executemany("INSERT INTO form (form, folded, lemma, tags) VALUES (?, ?, ?, ?)",
                      [(f, owndict.fold(f, "tr"), l, json.dumps(t)) for f, l, t in rows])
        c.commit()
        c.close()

    def test_followed_to_the_head(self):
        self.add([("gözlerimizden", "gözlerimiz", ["ablative"]), ("gözlerimiz", "gözü", ["plural"])])
        e = owndict.entries("tr", "gözlerimizden")
        self.assertEqual([(x["headword"], x["via"], x["of"]) for x in e], [("göz", "form", "göz")])
        self.assertEqual(e[0]["tags"], ["ablative"])

    def test_a_loop_ends(self):
        self.add([("aaa", "bbb", []), ("bbb", "aaa", [])])
        self.assertEqual(owndict.entries("tr", "aaa"), [])


class NoScan(Turkish):
    """eval-c's profile (a0.8.7): 549 of one chunk's 618 seconds went in "SELECT rel, word FROM related WHERE
    sense_id = ?" -- no index on sense_id, so a scan of related (752,867 rows in French) for every sense of every
    word asked. No statement a word's look-up runs may scan a table of the file, and the builder writes the index."""
    def statements(self, words):
        c = owndict._conn(owndict.path_for("tr.wiktionary"))
        seen = []
        c.set_trace_callback(seen.append)
        try:
            for w in words:
                owndict.entries("tr", w)
                owndict.units("tr", w)
        finally:
            c.set_trace_callback(None)
        return c, [x for x in seen if x.lstrip().upper().startswith("SELECT")]

    def test_no_lookup_scans_a_table(self):
        owndict.entries("tr", "göz")                 # the connection, opened
        c, seen = self.statements(["göz", "gözü", "göz atmak", "Göz", "kelebek"])
        self.assertTrue(any("related" in x for x in seen))
        scans = sorted({d for x in seen for *_i, d in c.execute("EXPLAIN QUERY PLAN " + x)
                        if d.startswith("SCAN") and "meta" not in d})
        self.assertEqual(scans, [])

    def test_a_file_built_before_the_index_does_not_scan_either(self):
        c = sqlite3.connect(owndict.path_for("tr.wiktionary"))
        c.executescript("DROP INDEX related_sense; DROP INDEX pron_entry; "
                        "INSERT INTO pron (entry_id, n, pron) SELECT id, 0, 'x' FROM entry;")
        c.close()
        before = [x["prons"] for x in owndict.entries("tr", "göz")]
        c, seen = self.statements(["göz", "gözü", "göz atmak"])
        scans = sorted({d for x in seen for *_i, d in c.execute("EXPLAIN QUERY PLAN " + x)
                        if d.startswith("SCAN") and "meta" not in d})
        self.assertEqual(scans, [])
        self.assertEqual(before, [["x"]])

    def test_the_builder_writes_the_index(self):
        c = sqlite3.connect(owndict.path_for("tr.wiktionary"))
        self.assertIn("related_sense", [r[1] for r in c.execute("PRAGMA index_list(related)")])
        c.close()



class Fetch(Own):
    def test_a_pinned_dump_that_is_not_the_one_declared_installs_nothing(self):
        src = self.write("fawiktionary-20261201-pages-articles.xml.bz2", dump(PAGES))
        code, x = owndict.declared("fa.wiktionary")
        fake = dict(x, base="file://" + self.tmp, dump="w")
        os.makedirs(os.path.join(self.tmp, "w", "20261201"))
        shutil.copy(src, os.path.join(self.tmp, "w", "20261201", "w-20261201-pages-articles.xml.bz2"))
        with mock.patch.object(owndict, "_declared", lambda c: [fake] if c == "fa" else []):
            with self.assertRaises(SystemExit) as e:
                owndict.build("fa.wiktionary", say=lambda *a: None)
            self.assertIn("is not the file Parseh knows", str(e.exception))
            self.assertFalse(owndict.installed("fa.wiktionary"))
            right = dict(fake, sha256=__import__("download").digest(src), size=os.path.getsize(src))
            with mock.patch.object(owndict, "_declared", lambda c: [right] if c == "fa" else []):
                owndict.build("fa.wiktionary", say=lambda *a: None)
                self.assertTrue(owndict.installed("fa.wiktionary"))
                self.assertFalse(os.path.exists(owndict._download("fa.wiktionary")))
                meta = dict(sqlite3.connect(owndict.path_for("fa.wiktionary")).execute("SELECT * FROM meta"))
                self.assertEqual((meta["revision"], meta["licence"]), ("20261201", "CC BY-SA 4.0"))


class Fold(unittest.TestCase):
    def test_vowel_signs_joiners_and_turkish_capitals(self):
        self.assertEqual(owndict.fold("صِدایِ", "fa"), owndict.fold("صدای", "fa"))
        self.assertEqual(owndict.fold("فکر" + ZW + "کردن", "fa"), owndict.fold("فکر کردن", "fa"))
        self.assertEqual(owndict.fold("İyi", "tr"), "iyi")
        self.assertEqual(owndict.fold("Işık", "tr"), "ışık")
        self.assertNotEqual(owndict.fold("città", "it"), owndict.fold("citta", "it"))   # an accent is a letter


class Declared(unittest.TestCase):
    def test_first_group_declared_credited_and_on_the_page(self):
        import notices
        import lookuppage
        have = owndict.languages_with()
        self.assertTrue({"fa", "it", "tr", "ar"} <= set(have), have)
        who = notices.credits()
        for code in have:
            for x in owndict.sources(code):
                self.assertIn(x["licence"], who["own:" + x["id"]][1])
                self.assertTrue(x["size"] and x["kept"] and x["example"] and x["what"], x["id"])
        self.assertEqual(lookuppage.MODULES["own"], "owndict")
        self.assertIn("own:fa.wiktionary", lookuppage.sizes())
        self.assertEqual(lookuppage.own_dicts("fa")[0]["key"], "fa.wiktionary")


if __name__ == "__main__":
    unittest.main()


class TheBilingualDictionaryAtTheDoor(Own):
    """The owner, 2026-12-26 ("Yes, show it"): the Dictionary door shows the language's bilingual dictionary
    (dict/<code>.db) as a dictionary of its own, after the declared ones, wherever it has the word, found by the same
    resolver (رفتم: a form of رفتن there only).  ONLY a caller that says bilingual=True gets it: every other caller
    (the glossing, the packs, the units lane) sees the declared sources exactly as before."""

    def setUp(self):
        super().setUp()
        import analyzer
        import resolve
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        self.src = self.write("fa.xml.bz2", dump(PAGES))
        owndict.build("fa.wiktionary", src=self.src, say=lambda *a: None)
        c = sqlite3.connect(os.path.join(lookup.DICT_DIR, "fa.db"))
        c.executescript(
            "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT NOT NULL, translit TEXT NOT NULL DEFAULT '',"
            " ipa TEXT NOT NULL DEFAULT '', reading TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '',"
            " sense TEXT NOT NULL DEFAULT '', sense_tags TEXT NOT NULL DEFAULT '', head TEXT NOT NULL DEFAULT '');"
            "CREATE TABLE form (form TEXT NOT NULL, entry_id INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',"
            " roman TEXT NOT NULL DEFAULT '', ipa TEXT NOT NULL DEFAULT '');"
            "CREATE TABLE example (entry_id INTEGER, sense INTEGER, text TEXT, ref TEXT, trans TEXT);"
            "CREATE INDEX entry_ix ON entry(headword);"
            "INSERT INTO meta VALUES ('entries', '1');"
            "INSERT INTO entry (id, headword, pos, sense) VALUES (7, 'رفتن', 'verb', 'to go');"
            "INSERT INTO form (form, entry_id, note) VALUES ('رفتم', 7, 'first-person singular past');")
        c.commit()
        c.close()

    def test_a_source_only_when_asked(self):
        self.assertNotIn("fa.bilingual", [x["id"] for x in owndict.sources("fa")])
        last = owndict.sources("fa", bilingual=True)[-1]
        self.assertEqual((last["id"], last["format"], last["name"]), ("fa.bilingual", "bilingual",
                                                                     "English Wiktionary: Persian"))
        self.assertEqual(last["licence"], "CC BY-SA 4.0")

    def test_the_door_reaches_a_form_only_the_bilingual_has(self):
        import resolve
        for on in (True, False):                # the new lookup and the established one
            with resolve.reader("fa", on):
                self.assertEqual(owndict.entries("fa", "رفتم", quoted=True), [])
                got = owndict.entries("fa", "رفتم", quoted=True, bilingual=True)
                self.assertEqual([(e["headword"], e["source"]) for e in got], [("رفتن", "fa.bilingual")])
                self.assertTrue(got[0]["id"].startswith("fa.bilingual:"))
                self.assertEqual(owndict.entry("fa", got[0]["id"])["senses"][0]["definition"], "to go")
        # the own entries stay as they were, the bilingual's after them
        with resolve.reader("fa", True):
            own = [e["id"] for e in owndict.entries("fa", "دست", quoted=True)]
            both = [e["id"] for e in owndict.entries("fa", "دست", quoted=True, bilingual=True)]
        self.assertEqual(both[:len(own)], own)

    def test_starting_and_units_with_the_flag(self):
        self.assertNotIn("رفتن", [x["headword"] for x in owndict.starting("fa", "رف")])
        self.assertIn("رفتن", [x["headword"] for x in owndict.starting("fa", "رف", bilingual=True)])
        self.assertEqual(owndict.units("fa", "رفتن", bilingual=True), owndict.units("fa", "رفتن"))
