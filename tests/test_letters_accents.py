# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the lookup mend: the accent provider of lib/letters.py (shipped for Spanish, Italian and Catalan).

A form written with an accent left off or mistyped (frances, perche, cafe, pèrche) is offered the headwords of the
language's dictionaries whose letters agree once the accents are set aside, as `variants` with the why "accent"
(never `same`, never applied to output), and ONLY where the form as written is in no dictionary of the language: many
accent pairs are two words (a / à, mes / més, si / sí, e / è), and a word that is in a dictionary is never offered as
another.  The dictionaries are temporary ones: the bilingual dict/<code>.db and one own source of the language."""
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import letters   # noqa: E402
import lookup    # noqa: E402
import owndict   # noqa: E402


def engine(tmp, code, heads, forms=()):
    """dict/<code>.db with `heads` as entries and `forms` [(form, headword)] as form rows, os.replace'd in."""
    p = os.path.join(tmp, code + ".db")
    part = p + ".part"
    c = sqlite3.connect(part)
    c.executescript(lookup.SCHEMA)
    ids = {}
    for i, h in enumerate(heads, 1):
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?,?,'noun','x','')", (i, h))
        ids[h] = i
    for f, h in forms:
        c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,'')", (f, ids[h]))
    c.commit()
    c.close()
    time.sleep(0.01)
    os.replace(part, p)


def own(tmp, code, words):
    """One own source of `code` with `words` as its entries: [(x, connection)] as owndict._open gives it."""
    p = os.path.join(tmp, "%s.own.test.db" % code)
    if os.path.exists(p):
        os.unlink(p)
    c = sqlite3.connect(p)
    c.executescript(owndict.SCHEMA)
    for i, w in enumerate(words, 1):
        c.execute("INSERT INTO entry (id, word, folded, pos) VALUES (?,?,?,'noun')", (i, w, owndict.fold(w, code)))
    c.commit()
    return [({"key": "test", "path": p}, c)]


def spellings(code, word):
    return [v for v, _why in letters.variants(code, word)]


class Accents(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="letters-accents-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.owns = {}
        o = mock.patch.object(owndict, "_open", lambda code: self.owns.get(code.split("-")[0], []))
        o.start()
        self.addCleanup(o.stop)
        letters._ACCENT_INDEX.clear()
        self.addCleanup(letters._ACCENT_INDEX.clear)
        # French is not in the shipped table (a reader held 2 of 22 of its landings wrong: foreign words in French
        # text); its cases here exercise the rule itself, on a block the test gives it
        block = letters._block
        b = mock.patch.object(letters, "_block", lambda code: {"provider": "accents"} if code == "fr" else block(code))
        b.start()
        self.addCleanup(b.stop)

    def test_french(self):
        engine(self.tmp, "fr", ["café", "élève", "a", "à", "garçon", "où", "ou"])
        self.assertEqual(spellings("fr", "cafe"), ["café"])
        self.assertEqual(spellings("fr", "eleve"), ["élève"])
        self.assertEqual(spellings("fr", "élêve"), [])                             # ê is no retyped è
        self.assertEqual(spellings("fr", "elevé"), [])                             # an accent where élève has none
        self.assertEqual(spellings("fr", "a"), [])                                 # a word as written: never à
        self.assertEqual(spellings("fr", "ou"), [])
        self.assertEqual(letters.variants("fr", "cafe"), [("café", "accent")])

    def test_spanish(self):
        engine(self.tmp, "es", ["francés", "si", "sí", "canción", "año"])
        self.assertEqual(spellings("es", "frances"), ["francés"])
        self.assertEqual(spellings("es", "cancion"), ["canción"])
        self.assertEqual(spellings("es", "si"), [])                                # si is a word: never sí
        self.assertEqual(spellings("es", "ano"), [])                               # ñ is a letter, not an accent

    def test_italian(self):
        engine(self.tmp, "it", ["perché", "città", "e", "è"])
        self.assertEqual(spellings("it", "perche"), ["perché"])
        self.assertEqual(spellings("it", "perchè"), ["perché"])                   # the grave written for the acute
        self.assertEqual(spellings("it", "citta"), ["città"])
        self.assertEqual(spellings("it", "e"), [])

    def test_an_accent_written_is_meant(self):
        engine(self.tmp, "it", ["batte", "guida", "perché"])
        self.assertEqual(spellings("it", "battè"), [])                            # battere's form, never batte
        self.assertEqual(spellings("it", "guidà"), [])
        engine(self.tmp, "fr", ["appelle", "éclipse"])
        self.assertEqual(spellings("fr", "appellé"), [])
        self.assertEqual(spellings("fr", "eclipsé"), [])
        engine(self.tmp, "fr", ["pénétré"])
        self.assertEqual(spellings("fr", "pénétre"), [])                          # no accent added to an accented form
        self.assertEqual(spellings("fr", "penetre"), ["pénétré"])

    def test_the_umlaut_only_where_the_language_writes_it(self):
        engine(self.tmp, "es", ["vergüenza", "freqüentemente"])
        self.assertEqual(spellings("es", "verguenza"), ["vergüenza"])
        self.assertEqual(spellings("es", "frequentemente"), [])                    # Spanish writes ü after g only

    def test_a_short_form_and_a_name(self):
        engine(self.tmp, "es", ["cárter", "qué"])
        self.assertEqual(spellings("es", "que"), [])                               # under four letters: no guess
        engine(self.tmp, "es", ["Adrián", "recién"])
        self.assertEqual(spellings("es", "Adrian"), [])                            # a name keeps its own spelling
        self.assertEqual(spellings("es", "Recien"), [])                            # a capital: no accent added
        engine(self.tmp, "es", ["recién", "pérsico", "àngela"])
        self.assertEqual(spellings("es", "Angela"), [])
        self.assertEqual(spellings("es", "Pérsico"), [])                           # a capital: a name, maybe

    def test_catalan_and_a_word_held_by_an_own_source_only(self):
        engine(self.tmp, "ca", ["més", "camió"])
        self.owns["ca"] = own(self.tmp, "ca", ["mes", "camió", "què"])
        self.assertEqual(spellings("ca", "mes"), [])                               # mes (month) is in a dictionary
        self.assertEqual(spellings("ca", "camio"), ["camió"])
        self.owns["ca"] = own(self.tmp, "ca", ["mes", "camió", "què", "pàgina"])
        self.assertEqual(spellings("ca", "pagina"), ["pàgina"])                    # found in the own source alone

    def test_a_form_row_is_a_word_as_written(self):
        engine(self.tmp, "fr", ["être", "été"], forms=[("ete", "être")])        # a form row, however odd
        self.assertEqual(spellings("fr", "ete"), [])

    def test_a_dictionary_installed_again_is_read_again(self):
        engine(self.tmp, "fr", ["café"])
        self.assertEqual(spellings("fr", "fenetre"), [])
        engine(self.tmp, "fr", ["café", "fenêtre"])
        self.assertEqual(spellings("fr", "fenetre"), ["fenêtre"])

    def test_the_shipped_table_offers_accents_in_spanish_italian_catalan_only(self):
        import json
        d = json.load(open(letters.PATH, encoding="utf-8"))
        self.assertEqual(sorted(k for k, v in d.items() if isinstance(v, dict) and v.get("provider") == "accents"),
                         ["ca", "es", "it"])

    def test_no_other_language_and_no_fold(self):
        engine(self.tmp, "de", ["Café"])
        self.assertEqual(spellings("de", "cafe"), [])                              # only es, it, ca
        engine(self.tmp, "fr", ["café"])
        self.assertEqual(letters.fold("fr", "cafe"), "cafe")                       # never a `same`: output untouched


if __name__ == "__main__":
    unittest.main()
