# SPDX-License-Identifier: GPL-3.0-or-later
"""The written database as a dictionary of its own (lib/writtensource.py, lib/owndict.py's written=True; lane
written-use, a0.8.7).  Read from the SHIPPED files, data/written/<code>-<gloss>.written.tsv: what a person who has only
the release sees.  The glossing engine's own switch (lib/written.py WRITTEN_ENTRIES) is not this, and stays off."""
import builtins
import glob
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
import installed                                               # noqa: E402
import lookup                                                  # noqa: E402
import owndict                                                 # noqa: E402
import written                                                 # noqa: E402
import writtensource                                           # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer

ZW = "\u200c"


class Sandbox(unittest.TestCase):
    """No dictionary installed: the written source stands alone (it is shipped, not fetched)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="writtensrc-")
        self.dirs = mock.patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))
        self.dirs.start()
        os.makedirs(lookup.DICT_DIR)

    def tearDown(self):
        self.dirs.stop()
        shutil.rmtree(self.tmp)


class TheSource(Sandbox):
    def test_a_source_only_when_asked(self):
        self.assertNotIn("fa.written-en", [x["id"] for x in owndict.sources("fa")])
        last = owndict.sources("fa", written=True)[-1]
        self.assertEqual((last["id"], last["format"], last["name"]), ("fa.written-en", "written",
                                                                     "Written entries (AI model)"))
        self.assertEqual(last["licence"], "GPL-3.0-or-later (part of Parseh); also CC BY-SA 4.0")
        self.assertIn("AI model (Claude Sonnet)", last["credit"]["by"])
        self.assertIn("Not a published dictionary", last["credit"]["by"])
        self.assertEqual(last["entries"], len(writtensource.rows("fa", "en")))
        self.assertEqual(last["explained_in"], "en")
        self.assertTrue(owndict.installed("fa.written-en"))
        self.assertEqual(owndict.declared("fa.written-en")[1]["format"], "written")

    def test_every_language_with_a_file_and_only_those(self):
        # the files there are are the languages whose record (tools/written/state) says it has rows: none typed here
        recs = {os.path.basename(p).split("-")[0]: json.load(open(p, encoding="utf-8")) for p in
                glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "written", "state", "*-en.record.json"))}
        self.assertEqual(writtensource.languages_with(), sorted(c for c in recs if recs[c]["totals"]["rows_in_data_file"]))
        for code in writtensource.languages_with():
            got = [x for x in owndict.sources(code, written=True) if x["format"] == "written"]
            self.assertEqual([x["entries"] for x in got], [len(writtensource.rows(code, "en"))], code)
        for code in ("it", "fr", "en"):
            self.assertEqual([x for x in owndict.sources(code, written=True) if x["format"] == "written"], [], code)

    def test_a_head_only_the_written_database_has(self):
        import resolve
        for on in (True, False):                    # the new lookup and the established one
            with resolve.reader("fa", on):
                self.assertEqual(owndict.entries("fa", "جرئت داشتن", quoted=True), [])
                got = owndict.entries("fa", "جرئت داشتن", quoted=True, written=True)
                self.assertEqual([(e["headword"], e["source"], e["kind"], e["pos"]) for e in got],
                                 [("جرئت داشتن", "fa.written-en", "compound-verb", "verb")])
                e = got[0]
                self.assertTrue(e["id"].startswith("fa.written-en:"))
                self.assertEqual(e["explained_in"], "en")
                s = e["senses"][0]
                self.assertEqual(s["definition"], "to dare; to have the nerve; to have the courage")
                self.assertEqual(s["gov"], "often followed by که and a subjunctive")
                self.assertEqual(s["cited"], [{"text": "شما خیلی جرئت دارید که مردم را متهم می کنید.",
                                               "ref": "CoVoST 2, covost:xpair:49063",
                                               "trans": "\"You've got a nerve accusing people of things!\""}])
                self.assertEqual(owndict.entry("fa", e["id"])["headword"], "جرئت داشتن")

    def test_starting_and_units(self):
        self.assertEqual(owndict.starting("fa", "جرئت"), [])
        self.assertIn("جرئت داشتن", [x["headword"] for x in owndict.starting("fa", "جرئت", written=True)])
        self.assertEqual(owndict.units("fa", "جرئت"), [])
        u = owndict.units("fa", "جرئت", written=True)
        self.assertIn(("جرئت داشتن", "fa.written-en"), [(x["headword"], x["source"]) for x in u])

    def test_an_example_from_an_uncredited_collection_is_left_out(self):
        named = writtensource.record()["examples_from"]
        rows = [r for r in writtensource.rows("fa", "en") if (r.get("example") or {}).get("id", "").split(":")[0]
                not in named and (r.get("example") or {}).get("text")]
        self.assertTrue(rows)                       # the pilot's prose, a table with no collection named
        for r in rows[:5]:
            got = [e for e in owndict.entries("fa", r["head"], written=True, via_forms=False)
                   if e["source"] == "fa.written-en" and str(e["id"]).endswith(str(writtensource.entry_id(r)))]
            self.assertTrue(got, r["head"])     # the row's own entry: the head may have another, with a credited example
            self.assertTrue(all(not s["cited"] for e in got for s in e["senses"]), r["head"])

    def test_a_form_says_whose(self):
        r = [r for r in writtensource.rows("fa", "en") if r.get("form_of")][0]
        got = [e for e in owndict.entries("fa", r["head"], written=True, via_forms=False) if e["source"] == "fa.written-en"]
        self.assertIn("form of %s" % r["form_of"]["lemma"], " ".join(got[0]["senses"][0]["labels"]))


class TheEngineSeesNothing(Sandbox):
    """The glossing engine never asks for the source, and lib/written.py's switch is untouched."""

    def test_the_engine_switch_is_off(self):
        self.assertFalse(written.WRITTEN_ENTRIES)
        self.assertIsNone(written.DIR)
        self.assertFalse(written.BESIDE_SOURCES)

    def test_no_engine_module_reads_the_source(self):
        lib = os.path.join(os.path.dirname(HERE), "lib")
        for name in ("glosslexicon", "glossing", "glossunits", "glossagree", "glossquality", "getdict", "making",
                     "texparse", "lookup", "resolve"):
            with open(os.path.join(lib, name + ".py"), encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn("writtensource", text, name)
            self.assertNotIn("written=True", text, name)

    def test_without_the_flag_nothing_opens_the_files(self):
        opened = []
        real = builtins.open

        def spy(path, *a, **k):
            opened.append(str(path))
            return real(path, *a, **k)
        with mock.patch.object(builtins, "open", spy):
            for w in ("جرئت داشتن", "با استفاده از", "بعد", "دست"):
                owndict.entries("fa", w)
                owndict.entries("fa", w, quoted=True)
                owndict.units("fa", w)
                owndict.starting("fa", w)
            list(owndict.multiword("fa"))
            owndict.sources("fa")
        self.assertEqual([p for p in opened if os.sep + "written" + os.sep in p], [])


if __name__ == "__main__":
    unittest.main()


class TheReadersDoor(Sandbox):
    """serve.py _lookup_answer, as a book's panel, a video's and the Vocabulary list ask it (lib/lookupwritten.py):
    `written_rows` and `written_source` beside `words`, which do not change."""

    def door(self):
        import serve
        return serve.Handler.__new__(serve.Handler)

    def test_no_dictionary_the_written_database_alone(self):
        h = self.door()
        with mock.patch.object(serve_corpus(), "available", return_value=False):
            got = h._lookup_answer("fa", {"text": "شما خیلی جرئت دارید."}, "en")
        self.assertFalse(got["available"])
        self.assertTrue(got["help"] and got["written_available"])
        self.assertNotIn("words", got)
        rows = {r["word"]: r for r in got["written_rows"]}
        self.assertIn("جرئت", rows)
        self.assertTrue(all(e["id"].startswith("fa.written-en:") for r in got["written_rows"] for e in r["written"]))
        self.assertEqual(got["written_source"]["name"], "Written entries (AI model)")
        self.assertIn("Not a published dictionary", got["written_source"]["by"])

    def test_a_language_without_a_file_is_answered_as_before(self):
        h = self.door()
        with mock.patch.object(serve_corpus(), "available", return_value=False):
            got = h._lookup_answer("it", {"text": "la casa"}, "en")
        self.assertFalse(got["help"])
        self.assertNotIn("written_rows", got)
        self.assertFalse(got["written_available"])

    def test_the_vocabulary_lists_words(self):
        h = self.door()
        got = h._lookup_answer("fa", {"written": ["جرئت داشتن", "تا حدی", "نیستان‌نیست"]}, "en")
        self.assertEqual(sorted(got["written"]), ["تا حدی", "جرئت داشتن"])
        self.assertEqual(got["written"]["تا حدی"][0]["meaning"], "to some extent; to a certain degree; partly")
        self.assertEqual(got["written_source"]["licence"], "GPL-3.0-or-later (part of Parseh); also CC BY-SA 4.0")


class TheReadersDoorWithTheDictionary(unittest.TestCase):
    """With the Persian dictionary's own entries (tests/small): the unit جرئت داشتن found from its
    sentence (دارید read as داشتن by the dictionary), and `words` byte-equal with and without the written rows."""

    def setUp(self):
        self.dirs = mock.patch.object(lookup, "DICT_DIR", installed.folder("dict"))
        self.dirs.start()
        self.addCleanup(self.dirs.stop)

    def test_the_unit_and_the_words_unchanged(self):
        import json
        import serve
        import lookupwritten
        h = serve.Handler.__new__(serve.Handler)
        body = {"text": "شما خیلی جرئت دارید که مردم را متهم می کنید.",
                "sentence": "شما خیلی جرئت دارید که مردم را متهم می کنید."}
        with mock.patch.object(serve_corpus(), "available", return_value=False):
            got = h._lookup_answer("fa", dict(body), "en")
            with mock.patch.object(lookupwritten, "rows", return_value=[]):
                bare = h._lookup_answer("fa", dict(body), "en")
        self.assertEqual(json.dumps(got["words"], ensure_ascii=False, sort_keys=True),
                         json.dumps(bare["words"], ensure_ascii=False, sort_keys=True))
        self.assertNotIn("written_rows", bare)
        heads = [e["headword"] for r in got["written_rows"] for e in r["written"]]
        self.assertIn("جرئت داشتن", heads)
        self.assertEqual(len(heads), len(set(heads)))        # a unit once, under its first word


def serve_corpus():
    import serve
    return serve.corpus
