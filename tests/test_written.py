# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/written.py: the written entries, off by default, read from a plain file, met by any spelling."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import written  # noqa: E402

ROWS = [{"head": "پاسخ دادن", "pos": "verb", "meanings": ["to answer", "to reply"], "tag": "", "class": "b",
         "agreement": "same first"},
        {"head": "اعتنا", "pos": "noun", "meanings": ["attention", "heed"], "tag": "", "class": "a",
         "agreement": "first among"}]


class Written(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (written.WRITTEN_ENTRIES, written.DIR, written.BATCHES, getattr(written, "BESIDE_SOURCES", False))
        written.DIR = self.tmp.name
        written.write(written.path_for("fa", "en"), ROWS)

    def tearDown(self):
        written.WRITTEN_ENTRIES, written.DIR, written.BATCHES, written.BESIDE_SOURCES = self.old
        self.tmp.cleanup()

    def test_off_by_default_gives_nothing(self):
        self.assertFalse(self.old[0])
        written.WRITTEN_ENTRIES = False
        self.assertEqual(written.entries("fa", "en", "پاسخ دادن"), [])

    def test_on_gives_the_row_marked_written(self):
        written.WRITTEN_ENTRIES = True
        got = written.entries("fa", "en", "پاسخ دادن")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["meanings"], ["to answer", "to reply"])
        self.assertEqual(got[0]["source"], "written")
        self.assertEqual(got[0]["class"], "b")

    def test_any_spelling(self):
        written.WRITTEN_ENTRIES = True
        self.assertTrue(written.entries("fa", "en", "پاسخ\u200cدادن"))
        self.assertTrue(written.entries("fa", "en", "پاسخدادن"))

    def test_heads_the_whole_table(self):
        written.WRITTEN_ENTRIES = False
        self.assertEqual(written.heads("fa", "en"), {})
        written.WRITTEN_ENTRIES = True
        got = written.heads("fa", "en")
        self.assertEqual(sorted(len(v) for v in got.values()), [1, 1])
        rows = [r for v in got.values() for r in v]
        self.assertEqual({r["head"] for r in rows}, {"پاسخ دادن", "اعتنا"})
        self.assertTrue(all(r["source"] == "written" for r in rows))
        self.assertEqual(written.heads("tr", "en"), {})

    def test_no_file_or_no_dir(self):
        written.WRITTEN_ENTRIES = True
        self.assertEqual(written.entries("tr", "en", "x"), [])
        written.DIR = None
        self.assertEqual(written.entries("fa", "en", "اعتنا"), [])


    def test_batches_switch_apart(self):
        """Each batch a source tag of its own (the enumerated 1,392 and stage 1's 1,560): a run turns one on alone."""
        written.write(written.path_for("fa", "en"), ROWS + [
            {"head": "تریلی", "pos": "noun", "meanings": ["trailer"], "tag": "", "class": "a",
             "agreement": "same first", "batch": "stage1"}])
        written.WRITTEN_ENTRIES = True
        self.assertIsNone(self.old[2])                               # every batch, by default
        self.assertEqual(written.entries("fa", "en", "تریلی")[0]["batch"], "stage1")
        self.assertEqual(written.entries("fa", "en", "اعتنا")[0]["batch"], "enum")   # a row with none: the first
        written.BATCHES = {"enum"}
        self.assertEqual(written.entries("fa", "en", "تریلی"), [])
        self.assertTrue(written.entries("fa", "en", "اعتنا"))
        self.assertNotIn(owndict_fold("تریلی"), written.heads("fa", "en"))
        written.BATCHES = {"stage1"}
        self.assertTrue(written.entries("fa", "en", "تریلی"))
        self.assertEqual(written.entries("fa", "en", "اعتنا"), [])

    def test_a_file_of_six_columns_still_reads(self):
        with open(written.path_for("fa", "en"), "w", encoding="utf-8") as fh:
            fh.write("head\tpos\tmeanings\ttag\tclass\tagreement\nاعتنا\tnoun\tattention\t\ta\tsame first\n")
        written.WRITTEN_ENTRIES = True
        self.assertEqual(written.entries("fa", "en", "اعتنا")[0]["batch"], "enum")

    # THE DATABASE'S FOURTEEN COLUMNS (agreed with lane distil 2026-12-24: ~/.cache/parseh-a087-distil/targeted/FORM.md)
    PROOF = {"ref": "written:w-model:tr-b01", "check": "kept", "checker": "c-model", "writer_effort": "low",
             "checker_effort": "low"}
    FOURTEEN = [
        ("head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach", "example",
         "rank", "batch"),
        ("ne kadar", "phrase", "ne kadar", "ADV", "", "how much ; how long", "before an adjective", "",
         json.dumps(PROOF), "", "how much", json.dumps({"id": "tatoeba:pair:1", "text": "Ne kadar?", "trans": "How much?"}),
         "12", "tr-b01"),
        ("olacak", "word", "", "AUX", json.dumps({"lemma": "olmak", "tags": ["future", "3sg"]}), "will be", "",
         "tr.own.wiktionary:7:0", json.dumps(dict(PROOF, check="mended")), "literary", "will be", "", "30", "tr-b02"),
        ("şimdiye kadar", "phrase", "şimdi kadar", "ADV", "", "so far", "", "", "{}", "", "so far", "", "40", "tr-b01")]

    def fourteen(self):
        with open(written.path_for("tr", "en"), "w", encoding="utf-8") as fh:
            fh.write("".join("\t".join(r) + "\n" for r in self.FOURTEEN))
        written.WRITTEN_ENTRIES = True

    def test_the_fourteen_columns_read_by_their_names(self):
        self.fourteen()
        r = written.entries("tr", "en", "ne kadar")[0]
        self.assertEqual((r["kind"], r["parts"], r["pos"], r["meanings"], r["when"], r["teach"], r["rank"], r["batch"]),
                         ("phrase", "ne kadar", "ADV", ["how much", "how long"], "before an adjective", "how much",
                          "12", "tr-b01"))
        self.assertEqual(r["proof"]["check"], "kept")
        self.assertEqual(r["example"]["text"], "Ne kadar?")
        f = written.entries("tr", "en", "olacak")[0]
        self.assertEqual(f["form_of"], {"lemma": "olmak", "tags": ["future", "3sg"]})
        self.assertEqual((f["own_sense"], f["tag"], f["proof"]["check"]), ("tr.own.wiktionary:7:0", "literary", "mended"))
        self.assertEqual(r["form_of"], None)

    def test_a_unit_is_found_from_any_of_its_parts(self):
        self.fourteen()
        self.assertEqual(sorted(u["head"] for u in written.units("tr", "en", "kadar")), ["ne kadar", "şimdiye kadar"])
        self.assertEqual([u["head"] for u in written.units("tr", "en", "şimdi")], ["şimdiye kadar"])
        self.assertEqual([u["head"] for u in written.units("tr", "en", "olacak")], [], "a word is no unit")
        written.WRITTEN_ENTRIES = False
        self.assertEqual(written.units("tr", "en", "kadar"), [])

    def test_beside_sources_is_its_own_switch_off_by_default(self):
        self.assertFalse(written.BESIDE_SOURCES)
        self.assertFalse(written.beside())
        written.BESIDE_SOURCES = True
        written.WRITTEN_ENTRIES = False
        self.assertFalse(written.beside(), "WRITTEN_ENTRIES is the master switch")
        written.WRITTEN_ENTRIES = True
        self.assertTrue(written.beside())


def owndict_fold(w):
    import owndict
    return owndict.fold(w, "fa")


if __name__ == "__main__":
    unittest.main()
