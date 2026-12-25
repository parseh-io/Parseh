# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY DICTIONARY IN ITS OWN RIGHT (the owner, 2026-12-25; docs/dictionary.md): two invented Turkish dictionaries,
Wiktionary and KeNet, both holding ev.  A search shows each under its own name in the registry's order, none merged
and none hidden; a dictionary is read by form even when another has the word as written; the headwords that begin
with the word and the longer entries are listed for each dictionary; an entry's page names the same word in the other."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import lookup                           # noqa: E402
import owndict                          # noqa: E402


def build(d):
    w = owndict.Writer(os.path.join(d, "tr.own.wiktionary.db"), "tr")
    w.add({"word": "ev", "pos": "noun", "page": "ev", "senses": [{"gloss": "İçinde oturulan yapı."}],
           "related": [("idiom", "ev bark")]})
    w.add({"word": "ev bark", "kind": "idiom", "page": "ev bark", "senses": [{"gloss": "Aile ve yuva."}]})
    w.add({"word": "evli", "pos": "adj", "page": "evli", "senses": [{"gloss": "Evlenmiş olan."}]})
    w.form("evler", "ev", ["plural"])
    w.close(dictdoor_harness._meta("tr.wiktionary", "Turkish Wiktionary"))
    w = owndict.Writer(os.path.join(d, "tr.own.kenet.db"), "tr")
    w.add({"word": "ev", "pos": "noun", "page": "ev", "senses": [{"gloss": "Bir ailenin yaşadığı yer."}]})
    w.add({"word": "evli", "pos": "adj", "page": "evli", "senses": [{"gloss": "Eşi olan kimse."}]})
    w.add({"word": "ev kadını", "kind": "phrase", "page": "ev kadını", "senses": [{"gloss": "Evde çalışan kadın."}]})
    w.close(dictdoor_harness._meta("tr.kenet", "KeNet"))


class EachInItsOwnRight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="dds-")
        cls.dicts = os.path.join(cls.tmp, "dict")
        os.makedirs(cls.dicts)
        build(cls.dicts)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE)
        lookup.DICT_DIR = cls.dicts
        dictdoor.STORE = os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def groups(self, q):
        r = dictdoor.search("tr", q)
        return r, {g["source"]: g for g in r.get("groups") or ()}

    def test_both_dictionaries_under_their_names_in_the_registrys_order(self):
        r, g = self.groups("ev")
        order = [s["id"] for s in dictdoor.sources("tr") if s["installed"]]
        self.assertEqual([x["source"] for x in r["groups"]], order)
        self.assertEqual(set(g), {"tr.wiktionary", "tr.kenet"})
        for sid in g:
            self.assertEqual([(e["headword"], e["via"]) for e in g[sid]["entries"]], [("ev", "")], sid)
            self.assertTrue(all(e["source"] == sid for e in g[sid]["entries"]))
            self.assertTrue(g[sid]["name"])

    def test_a_form_in_one_does_not_hide_the_other(self):
        _r, g = self.groups("evler")
        self.assertEqual([e["via"] for e in g["tr.wiktionary"]["entries"]], ["form"])
        self.assertEqual([e["headword"] for e in g["tr.kenet"]["entries"]], ["ev"],
                         "KeNet has no form row: its ev is found by the endings, beside Wiktionary's form")

    def test_beginning_and_longer_entries_for_each(self):
        _r, g = self.groups("ev")
        self.assertIn("evli", [x["headword"] for x in g["tr.wiktionary"]["starting"]])
        self.assertIn("evli", [x["headword"] for x in g["tr.kenet"]["starting"]])
        self.assertEqual([u["headword"] for u in g["tr.wiktionary"]["units"]], ["ev bark"])
        self.assertEqual([u["headword"] for u in g["tr.kenet"]["units"]], ["ev kadını"])

    def test_the_entry_names_the_word_in_the_other_dictionary(self):
        _r, g = self.groups("ev")
        e = dictdoor.entry("tr", g["tr.wiktionary"]["entries"][0]["id"])
        self.assertEqual([x["source"] for x in e["elsewhere"]], ["tr.kenet"])
        self.assertEqual(e["elsewhere"][0]["entries"][0]["first"], "Bir ailenin yaşadığı yer.")
        self.assertEqual([u["headword"] for u in e["units"]], ["ev bark"], "another dictionary's units mixed in")


if __name__ == "__main__":
    unittest.main()
