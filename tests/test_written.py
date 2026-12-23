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
        self.old = (written.WRITTEN_ENTRIES, written.DIR)
        written.DIR = self.tmp.name
        written.write(written.path_for("fa", "en"), ROWS)

    def tearDown(self):
        written.WRITTEN_ENTRIES, written.DIR = self.old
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

    def test_no_file_or_no_dir(self):
        written.WRITTEN_ENTRIES = True
        self.assertEqual(written.entries("tr", "en", "x"), [])
        written.DIR = None
        self.assertEqual(written.entries("fa", "en", "اعتنا"), [])


if __name__ == "__main__":
    unittest.main()
