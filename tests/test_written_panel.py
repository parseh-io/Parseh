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
        for r in writtensource.rows(code):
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


if __name__ == "__main__":
    unittest.main()
