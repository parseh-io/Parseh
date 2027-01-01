# SPDX-License-Identifier: GPL-3.0-or-later
"""The written entries in the readers' panels and the Vocabulary list (a0.8.7, the coordinator's order of 12-26 to
lane written-panel; lib/written.js, serve.py _lookup_answer's written parts).  Read from the SHIPPED files,
data/written/<code>-en.written.tsv, with no dictionary installed (the written entries ship with Parseh)."""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import lookup                                                  # noqa: E402
import serve                                                   # noqa: E402
import writtensource                                           # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer


class Door(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="writtenpanel-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))
        p.start()
        self.addCleanup(p.stop)
        os.makedirs(lookup.DICT_DIR)
        self.h = serve.Handler.__new__(serve.Handler)

    def heads(self, code):
        # two written heads of the shipped file whose meanings have two parts or more, found, never named here
        out = []
        for r in writtensource.rows(code, "en"):
            parts = [x.strip() for x in (r.get("meanings") or r.get("meaning") or "").split(";") if x.strip()]
            if len(parts) >= 2 and r.get("head"):
                out.append((r["head"], parts))
            if len(out) == 2:
                return out
        self.fail("no written head of two meanings in " + code)


class AVocabularyRowSaysOnlyWhatIsNew(Door):
    """A written line that says nothing new is not drawn in a Vocabulary row ("eye … AI eye"): a written meaning the
    row's own meaning already names is left out of the row; a row whose written line adds nothing has none."""

    def test_a_meaning_the_row_names_is_left_out(self):
        (a, pa), (b, pb) = self.heads("fa")
        said = {a: pa[0], b: "; ".join(pb)}
        got = self.h._lookup_answer("fa", {"written": [a, b], "written_said": said}, "en")["written"]
        self.assertNotIn(b, got)                                 # every meaning named: no AI line at all
        line = "; ".join(e["meaning"] for e in got[a])
        self.assertNotIn(pa[0], [x.strip() for x in line.split(";")])
        for x in pa[1:]:
            self.assertIn(x, line)

    def test_without_the_rows_meanings_the_entries_are_whole(self):
        (a, pa), (b, _pb) = self.heads("fa")
        bare = self.h._lookup_answer("fa", {"written": [a, b]}, "en")
        none = self.h._lookup_answer("fa", {"written": [a, b], "written_said": {}}, "en")
        self.assertEqual(json.dumps(none, sort_keys=True, ensure_ascii=False), json.dumps(bare, sort_keys=True, ensure_ascii=False))

    def test_the_panel_keeps_the_entry_whole(self):
        (a, pa), _ = self.heads("fa")
        got = self.h._lookup_answer("fa", {"text": a}, "en")
        meanings = [e["meaning"] for r in got.get("written_rows", []) for e in r["written"]]
        self.assertTrue(any(all(x in m for x in pa) for m in meanings), meanings)


class EveryLanguage(Door):
    """One mechanism for every language: a language with no file is answered as before, byte for byte; a file for a
    language nobody wrote one for yet is read with no change of code."""

    def shipped(self, where):
        p = mock.patch.object(writtensource, "SHIPPED", where)
        p.start()
        self.addCleanup(p.stop)

    def dump(self, code, body):
        return json.dumps(self.h._lookup_answer(code, dict(body), "en"), sort_keys=True, ensure_ascii=False)

    def test_a_language_with_no_file_byte_for_byte(self):
        none = os.path.join(self.tmp, "none")
        os.makedirs(none)
        shutil.copy(os.path.join(writtensource.SHIPPED, writtensource.RECORD), none)
        for code, body in (("it", {"text": "la casa è grande"}), ("de", {"text": "das Haus"}),
                           ("it", {"written": ["casa"]})):
            self.assertFalse(writtensource.path_for(code, "en"), code)
            today = self.dump(code, body)
            self.shipped(none)
            self.assertEqual(self.dump(code, body), today, code)
            mock.patch.stopall()
            self.setUp()

    def test_a_made_up_german_file_with_no_code_change(self):
        made = os.path.join(self.tmp, "written")
        os.makedirs(made)
        shutil.copy(os.path.join(writtensource.SHIPPED, writtensource.RECORD), made)
        head = open(writtensource.path_for("fa", "en"), encoding="utf-8").readline()
        names = head.rstrip("\n").split("\t")
        row = dict.fromkeys(names, "")
        row.update(head="Fernweh", kind="word", parts="Fernweh", pos="NOUN", meanings="wanderlust ; longing for far places",
                   teach="wanderlust", rank="1", batch="de-b01")
        with open(os.path.join(made, "de-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write(head + "\t".join(row[k] for k in names) + "\n")
        self.shipped(made)
        self.assertIn("de", writtensource.languages_with())
        got = self.h._lookup_answer("de", {"text": "Fernweh"}, "en")
        self.assertTrue(got["written_available"])
        self.assertEqual([(e["headword"], e["meaning"]) for r in got["written_rows"] for e in r["written"]],
                         [("Fernweh", "wanderlust; longing for far places")])
        self.assertEqual(got["written_source"]["name"], "Written entries (AI model)")
        # the panel's note is one line; the whole statement is kept beside it for the places a person reads it
        self.assertEqual(got["written_source"]["short"], "Written by an AI model, checked by a second")
        self.assertIn("Not a published dictionary", got["written_source"]["by"])
        lst = self.h._lookup_answer("de", {"written": ["Fernweh"], "written_said": {"Fernweh": "wanderlust"}}, "en")
        self.assertEqual([e["meaning"] for e in lst["written"]["Fernweh"]], ["longing for far places"])


class TheInstallHintStays(Door):
    """The "dictionary" switch now shows for a language with written entries and no dictionary (they ship with
    Parseh): nothing that tells a person to install a dictionary goes quiet because of it."""

    def test_a_written_language_with_no_dictionary_still_says_so(self):
        import glossjob
        for code in writtensource.languages_with():
            got = self.h._lookup_answer(code, {"about": 1}, "en")
            self.assertEqual((got["help"], got["written_available"], got["available"]), (True, True, False), code)
            inst = glossjob.installed(code, "en", None)
            self.assertFalse(inst["can"], code)
            self.assertIn("no dictionary is installed", inst["say"], code)


import installed                                                 # noqa: E402

REAL_DICT = installed.folder("dict")        # real entries, those of tests/small


class TagsSaidOnce(unittest.TestCase):
    """A form's note is its rows' tags joined; what a longer one says already is not said again on a page (a0.8.11:
    "imperfect indicative third-person singular, imperfect, indicative")."""

    def shown(self, note):
        given = {"words": [{"hits": [{"note": note}]}]}
        got = lookup.for_page(given)["words"][0]["hits"][0]["note"]
        self.assertEqual(given["words"][0]["hits"][0]["note"], note, "the engine's own hit is left as it was")
        return got

    def test_it(self):
        for note, seen in (
                ("imperfect indicative third-person singular, imperfect, indicative", "imperfect indicative third-person singular"),
                ("indicative, imperfect indicative", "imperfect indicative"),
                ("genitive plural, plural genitive", "genitive plural"),
                ("plural, genitive plural", "plural, genitive plural"),             # two forms, not one
                ("genitive singular, genitive plural", "genitive singular, genitive plural"),
                ("error-unrecognized-form present, present", "present"), ("past stem", "past stem"), ("", "")):
            self.assertEqual(self.shown(note), seen)


class TheExtractorsOwnNote(unittest.TestCase):
    """A tag that begins "error-" is the extractor's note about itself (Wiktionary's error-unrecognized-form): never
    in what a page draws, for any language (a0.8.6 showed it under است: "error-unrecognized-form, present, ...");
    but the HIT keeps it raw, for the glossing engine reads a hit's note (lib/glossunits.py picks a form row by it)."""

    def setUp(self):
        import glob
        import re
        p = mock.patch.object(lookup, "DICT_DIR", REAL_DICT)
        p.start()
        self.addCleanup(p.stop)
        self.h = serve.Handler.__new__(serve.Handler)
        self.tagged = lambda n: bool(re.search(r"(^|[ ,])error-", n or ""))
        self.texts = []
        for book in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "books", "*", "mini-*"))):
            code = book.rsplit("-", 1)[1]
            for f in sorted(glob.glob(os.path.join(book, "*.tex"))):
                for text in re.findall(r"\\ch\{[^}]*\}\{([^}]*)\}", open(f, encoding="utf-8").read()):
                    self.texts.append((code, text))

    def notes(self, answer):
        out = []

        def walk(x, hits=False):
            if isinstance(x, dict):
                if hits and "note" in x:
                    out.append(x["note"])
                for k, v in x.items():
                    walk(v, k == "hits")
            elif isinstance(x, list):
                for v in x:
                    walk(v, hits)
        walk(answer)
        return out

    def test_the_engines_hit_keeps_the_raw_tag(self):
        raw = [n for code, text in self.texts for n in self.notes(lookup.look_up(code, text) or {}) if self.tagged(n)]
        self.assertGreater(len(raw), 0)

    def test_no_note_a_page_is_sent_says_error(self):
        # THE ONE PAGE DOOR THAT SENDS HITS (serve._lookup_answer): the book's __lookup, the player's
        # /youtube/api/lookup, the Words study page after an answer (lib/wordsafter.py), with the lookup either way
        seen, bad = 0, []
        for choice in (None, "other"):
            for code, text in self.texts:
                body = {"text": text} if choice is None else {"text": text, "lookup": choice}
                for n in self.notes(self.h._lookup_answer(code, body, "en")):
                    seen += 1
                    if self.tagged(n):
                        bad.append((code, n))
        self.assertGreater(seen, 100)
        self.assertEqual(bad[:3], [])


if __name__ == "__main__":
    unittest.main()
