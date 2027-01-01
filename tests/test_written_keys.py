# SPDX-License-Identifier: GPL-3.0-or-later
"""When the gap count says two English words are one (tools/written/keys.py), on a small English dictionary made here in
the shape of dict/en.db; and that a count refuses to run with a dictionary missing."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "written")
PARSEH_TIER = "gate"     # a temporary database: no process, server or built file
FORMS = [("story", "stories", "plural"), ("city", "cities", "plural"), ("apple", "apples", "plural"), ("use", "used", "past"),
         ("use", "using", "present participle"), ("stop", "stopped", "past"), ("live", "lived", "past"), ("live", "lives", "third-person singular"),
         ("life", "lives", "plural"), ("eat", "ate", "past"), ("child", "children", "plural"), ("name", "named", "past"),
         ("good", "best", "superlative"), ("die", "died", "past"), ("become", "became", "past"), ("area", "areas", "plural"),
         ("colour", "color", "alternative spelling of the past"), ("doe", "does", "plural"), ("do", "does", "third-person singular")]


class Keys(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="written-keys-")
        self.en = os.path.join(self.tmp, "en.db")
        c = sqlite3.connect(self.en)
        c.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT)")
        c.execute("CREATE TABLE form (entry_id INTEGER, form TEXT, note TEXT)")
        for n, (h, f, note) in enumerate(FORMS):
            c.execute("INSERT INTO entry VALUES (?, ?)", (n, h))
            c.execute("INSERT INTO form VALUES (?, ?, ?)", (n, f, note))
        c.commit()
        c.close()
        sys.modules.pop("keys", None)
        sys.path.insert(0, TOOLS)
        import keys
        self.keys = keys
        keys.load_english(self.en)

    def tearDown(self):
        sys.modules.pop("keys", None)
        sys.path.remove(TOOLS)
        shutil.rmtree(self.tmp)

    def meet(self, a, b):
        return bool(self.keys.ekeys(a) & self.keys.ekeys(b))

    def test_a_form_meets_its_headword(self):
        for a, b in (("stories", "story"), ("cities", "city"), ("apples", "apple"), ("used", "use"), ("using", "used"), ("stopped", "stop"),
                     ("lives", "live"), ("lives", "life"), ("ate", "eat"), ("children", "child"), ("named", "name"), ("died", "die"),
                     ("became", "become"), ("best", "good"), ("areas", "area"), ("does", "do"), ("quickly", "quick"), ("happily", "happy")):
            self.assertTrue(self.meet(a, b), "%s / %s" % (a, b))

    def test_another_word_does_not(self):
        for a, b in (("area", "zone"), ("used", "us"), ("bed", "be"), ("seed", "see"), ("live", "love"), ("stop", "step"), ("city", "cite"),
                     ("planet", "plan"), ("number", "numb"), ("life", "live"), ("child", "chill"), ("color", "colour")):
            self.assertFalse(self.meet(a, b), "%s / %s" % (a, b))

    def test_a_dictionarys_line(self):
        k = self.keys.text_keys("to use a cell phone, the (big) city")
        for w in ("used", "cellphone", "phone", "cities"):
            self.assertTrue(self.keys.ekeys(w) & k, w)
        for w in ("to", "a", "the"):
            self.assertFalse(self.keys.ekeys(w) & k, w)

    def test_a_count_wants_every_dictionary(self):
        keep = {k: sys.modules.pop(k, None) for k in ("common",)}
        was = os.environ.get("PARSEH_WRITTEN_DICT")
        os.environ["PARSEH_WRITTEN_DICT"] = self.tmp
        try:
            import common
            with self.assertRaises(SystemExit) as e:
                common.need_dictionaries("xx")
            self.assertIn("xx.db", str(e.exception))
            self.assertIn("xx.own.wiktionary.db", str(e.exception))
            self.assertNotIn("en.db", str(e.exception))
            for n in ("xx.db", "xx.own.wiktionary.db"):
                shutil.copy(self.en, os.path.join(self.tmp, n))
            common.need_dictionaries("xx")
            self.assertEqual([d["name"] for d in common.dictionaries("xx")], ["xx.db", "en.db", "xx.own.wiktionary.db"])
            self.assertTrue(all(len(d["sha256"]) == 64 for d in common.dictionaries("xx")))
        finally:
            sys.modules.pop("common", None)
            sys.modules.update({k: v for k, v in keep.items() if v})
            os.environ.pop("PARSEH_WRITTEN_DICT") if was is None else os.environ.__setitem__("PARSEH_WRITTEN_DICT", was)


class Forms(unittest.TestCase):
    """which word a form is counted under (tools/written/forms.py)"""

    def setUp(self):
        sys.path.insert(0, TOOLS)
        import forms
        self.forms = forms
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE form (form TEXT, lemma TEXT)")
        c.executemany("INSERT INTO form VALUES (?, ?)", [("diverses", "diversa"), ("diversa", "divers"), ("havia", "heure/haver"), ("sap", "saber")])
        self.t = forms.table([c])
        c.close()

    def tearDown(self):
        sys.path.remove(TOOLS)
        sys.modules.pop("forms", None)

    def test_a_lemma_that_is_only_a_form_is_followed(self):
        self.assertEqual(self.forms.lemmas("diverses", self.t, {"divers"}), ["divers", "diversa"])
        self.assertEqual(self.forms.lemmas("diverses", self.t, {"divers", "diversa"}), ["diversa"])

    def test_two_spellings_written_as_one_lemma(self):
        self.assertEqual(self.forms.lemmas("havia", self.t, {"haver"}), ["haver", "heure"])

    def test_the_other_word_only_where_the_sentences_mean_it(self):
        self.assertEqual(self.forms.meant(0, {"saber": 200}, 220), "saber")
        self.assertIsNone(self.forms.meant(0, {"desar": 6}, 618), "a few chance matches")
        self.assertIsNone(self.forms.meant(1500, {"donar": 400}, 2026), "woman, more often than gives")
        self.assertIsNone(self.forms.meant(0, {}, 10))


if __name__ == "__main__":
    unittest.main()
