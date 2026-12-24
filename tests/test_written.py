"""lib/written.py: the written entries, off by default, read from a plain file, met by any spelling."""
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
        self.old = (written.WRITTEN_ENTRIES, written.DIR, written.BATCHES)
        written.DIR = self.tmp.name
        written.write(written.path_for("fa", "en"), ROWS)

    def tearDown(self):
        written.WRITTEN_ENTRIES, written.DIR, written.BATCHES = self.old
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


def owndict_fold(w):
    import owndict
    return owndict.fold(w, "fa")


if __name__ == "__main__":
    unittest.main()
