# SPDX-License-Identifier: GPL-3.0-or-later
"""The Texts shelf between devices (a0.8.7, part B; docs/texts.md "How it syncs").

    python3 -m unittest tests.test_sync_texts

  * the units: texts/<folder>/<id>.json is a text, texts/sentences/<code>-<gloss>/<hash>.json a sentence glossed;
    sources.json and anything else is never a unit;
  * through the real exchange between two installs (tests/syncfake.py): a text and its sentences reach the other
    install; the tidy-up's removal of a sentence is here only, never sent: the other install keeps it.
"""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synctree import SyncTree                  # noqa: E402
from syncfake import World                     # noqa: E402
import syncexchange as X                       # noqa: E402
import synclog                                 # noqa: E402
import syncrules as R                          # noqa: E402
import syncunits                               # noqa: E402
import texts                                   # noqa: E402

H = "0123456789abcdef0123"


class Units(SyncTree):
    def setUp(self):
        super().setUp()
        self.w("texts/persian/0123456789ab.json", "{}")
        self.w("texts/arabic-egy/abcdef012345.json", "{}")
        self.w("texts/sentences/fa-en/%s.json" % H, "{}")
        self.w("texts/sentences/ar.egy-en/%s.json" % H, "{}")
        # never units: the index, a temporary file, a name texts never makes
        self.w("texts/sentences/fa-en/sources.json", "{}")
        self.w("texts/persian/0123456789ab.json.tmp", "{}")
        self.w("texts/persian/notes.json", "{}")
        self.w("texts/Not A Folder/0123456789ab.json", "{}")

    def test_every_unit_found_by_its_id_and_nothing_else(self):
        self.assertEqual([i for i in self.ids() if i.startswith("text")], sorted([
            "text:persian/0123456789ab", "text:arabic-egy/abcdef012345",
            "textsent:fa-en/" + H, "textsent:ar.egy-en/" + H]))

    def test_rules_files_and_locate(self):
        self.assertEqual(syncunits.rule_of("text:persian/0123456789ab"), syncunits.CHOICE)
        self.assertEqual(syncunits.rule_of("textsent:fa-en/" + H), syncunits.CHOICE)
        for u in syncunits.walk():
            if u.kind in ("text", "textsent"):
                where = syncunits.locate(u.id)
                self.assertEqual((where.where, where.kind), (u.where, u.kind), u.id)
                self.assertEqual(list(syncunits.files_of(u)), [u.id.split("/", 1)[1] + ".json"])
        import syncrules
        self.w("texts/persian/0123456789ab.json", '{"title": "سلام دوست من"}')
        self.w("texts/sentences/fa-en/%s.json" % H, '{"s": "سلام دوست من."}')
        self.assertEqual(syncrules.title("text:persian/0123456789ab"), "Texts: «سلام دوست من»")
        self.assertEqual(syncrules.title("textsent:fa-en/" + H), "Texts, Persian–English: the sentence «سلام دوست من.»")
        for bad in ("text:persian/../x", "text:sentences/0123456789ab", "textsent:fa-en/short", "text:persian/XYZ"):
            with self.assertRaises(KeyError, msg=bad):
                syncunits.locate(bad)


class Between(unittest.TestCase):
    def setUp(self):
        self.w = World("A", "B").__enter__()
        self.addCleanup(self.w.__exit__, None, None, None)
        self.A, self.B = self.w.A, self.w.B
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL))
        self.addCleanup(self.restore)
        was = texts.REMOVE
        texts.REMOVE = texts.remove_here
        self.addCleanup(setattr, texts, "REMOVE", was)
        R.install()

    def restore(self):
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = self._hooks
        R.close()

    def both(self):
        with self.w.on(self.A):
            X.sync_with(self.B.id)
        with self.w.on(self.B):
            X.sync_with(self.A.id)

    def test_a_text_and_its_sentences_travel_and_a_tidy_up_removal_is_never_sent(self):
        with self.w.on(self.A):
            t = texts.new_text("Sono qui. Tu dove sei?", "it", "en")
            for s in ("Sono qui.", "Tu dove sei?"):
                texts.keep_sentence("it", "en", s, {"chunks": [{"fa": s, "en": "x"}], "by": "parseh"},
                                    "text:italian/" + t["id"])
        self.both()
        h = texts.sentence_hash("it", "en", "Sono qui.")
        with self.w.on(self.B):
            self.assertEqual(texts.read_text("italian", t["id"])["paras"], t["paras"])
            self.assertEqual(texts.sentence("it", "en", "Sono qui.")["chunks"][0]["en"], "x")
        # A deletes the text (sent: a text's deletion is an ordinary one) and later tidies the sentences away
        with self.w.on(self.A):
            texts.delete_text("italian", t["id"])
        self.both()
        with self.w.on(self.B):
            self.assertIsNone(texts.read_text("italian", t["id"]), "the text's deletion travels")
        now = time.time()
        with self.w.on(self.A):
            texts.tidy(now)
            gone = texts.tidy(now + 31 * 86400)
            self.assertIn("it-en/" + h, gone)
            synclog.scan()
            self.assertIsNone(synclog.get("textsent:it-en/" + h), "no tombstone: the log forgot it")
        self.both()
        with self.w.on(self.B):
            self.assertIsNotNone(texts.sentence("it", "en", "Sono qui."), "B keeps it: the removal was A's alone")
            synclog.scan()
            row = synclog.get("textsent:it-en/" + h)
            self.assertTrue(row and not row.get("deleted"), row)


if __name__ == "__main__":
    unittest.main()
