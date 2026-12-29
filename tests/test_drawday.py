# SPDX-License-Identifier: GPL-3.0-or-later
"""NO SUITE'S OUTCOME IS DRAWN BY THE DATE (tests/lib/drawday.py): in a server a suite starts, the Words door asks the
same word with the same exercise whatever the day; in the product as it is, it does not.

    python3 -m unittest tests.test_drawday
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# the real next() of a pair never studied, asked on forty days running: the word, its form and its sentence
CODE = """
import json, os, sys
root, tmp = sys.argv[1:]
sys.path[:0] = [root + "/tests", root + "/lib", root, root + "/markdown/app"]
from datetime import datetime, timedelta, timezone
import words_fixture, wordpack, wordstore
wordpack.CORPUS_DIR, wordstore.WORDS_DIR = tmp + "/corpus", tmp + "/words"
os.makedirs(wordpack.CORPUS_DIR)
words_fixture.italian(wordpack.path_for("it", "en")).close()
out = []
for day in range(40):
    r = wordstore.next("it", "en", {}, now=datetime(2026, 12, 20, 12, tzinfo=timezone.utc) + timedelta(days=day))
    out.append([r["unit"], r["exercise"]["form"], r["exercise"]["sentence"]])
print(json.dumps(out))
"""


class DrawnAsOnOneDay(unittest.TestCase):
    def forty_days(self, *how):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, *how, "-c", CODE, str(ROOT), tmp], capture_output=True, text=True,
                               timeout=120, cwd=str(ROOT))
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return {json.dumps(x) for x in json.loads(r.stdout)}

    def test_one_word_and_one_exercise_in_a_suite_s_server_and_many_without(self):
        self.assertEqual(len(self.forty_days(str(ROOT / "tests" / "lib" / "bindfree.py"), "-")), 1)
        self.assertGreater(len(self.forty_days()), 5, "the product draws by the day: the check can fail")


if __name__ == "__main__":
    unittest.main()
