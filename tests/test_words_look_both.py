# SPDX-License-Identifier: GPL-3.0-or-later
"""Both lookups at hand on every tap of a Words exercise (a0.8.7, the owner's order of 12-26 and 12-27: "make it so
that one can use both from every interface where the lookup is situated"; wordspage.look_both, lib/lookupboth.py).

    python3 -m unittest tests.test_words_look_both

Before the answer as after it, for a word the pack has as for one it has not, the tap's answer carries `both`: which
lookup answered, the rows it gave and, asked, what the other one finds.  The word the exercise asks stays closed in
both.  The two lookups are told apart here by a stand-in dictionary answer that reads the choice as the real one does."""
import unittest
from unittest import mock

from test_words_cgloss import Built                    # noqa: E402
import lookup                                          # noqa: E402
import resolve                                         # noqa: E402
import wordspage                                       # noqa: E402
import wordstore                                       # noqa: E402

S = "شما فکر می‌کنید که او آنجا بود."


def hit(head, meaning):
    return {"headword": head, "pos": "noun", "translit": "", "senses": [meaning], "entry": 1}


class LookBoth(Built):
    def setUp(self):
        super().setUp()
        self.other = "اندیشه"                     # what the new lookup finds and the established one does not

        def look_up(code, text, **kw):
            new = resolve.panel_new(code)
            return {"words": [{"word": text, "hits": [hit(self.other, "idea")] if new else []}]}
        for p in (mock.patch.object(lookup, "look_up", side_effect=look_up),
                  mock.patch.object(lookup, "around", return_value=[]),
                  mock.patch.object(wordspage, "_units_here", return_value=[])):
            p.start()
            self.addCleanup(p.stop)
        c = wordstore._open_pack("fa", "en")
        self.fekr = wordstore._pack_key(c, "فکر", "fa")
        c.close()

    def look(self, which=None, closed="", **kw):
        return wordspage.look_both("fa", "en", "فکر", which, closed=closed, sentence=S, at=S.index("فکر"), **kw)

    def test_a_word_the_deck_has_before_the_answer(self):
        d = self.look(closed="another word")
        self.assertEqual(d["state"], "ok", d)
        self.assertEqual(d["entries"][0]["from"], "pack")
        self.assertEqual((d["both"]["lookups"]["used"], d["both"]["lookups"]["other"]), ("established", "new"))
        self.assertNotIn("also", d["both"])                      # nothing of the other until it is asked
        self.assertEqual(d["also"], [])                          # the compounds the pack refused: their own name still
        o = self.look("other", closed="another word")["both"]["also"]
        self.assertFalse(o["same"])
        self.assertIn(self.other, [h["headword"] for h in o["words"][0]["hits"]])

    def test_the_word_the_exercise_asks_stays_closed(self):
        d = self.look("other", closed=self.fekr)
        self.assertEqual(d["state"], "closed")
        self.assertNotIn("both", d)

    def test_the_other_lookup_never_gives_the_answer(self):
        """The tapped word is another, and only the other lookup reaches the word asked: said closed, never shown."""
        c = wordstore._open_pack("fa", "en")
        head = c.execute("SELECT head, key FROM word WHERE key != ? LIMIT 1", (self.fekr,)).fetchone()
        c.close()
        self.other = head[0]
        o = self.look("other", closed=head[1])
        self.assertEqual(o["state"], "ok")
        self.assertTrue(o["both"]["also"]["closed"], o)
        self.assertNotIn(self.other, str(o["both"]["also"]))

    def test_the_cards_own_word_after_the_answer(self):
        d = self.look("other", key=self.fekr)
        self.assertEqual(d["entries"][0]["key"], self.fekr)
        self.assertEqual(d["both"]["also"]["lookup"], "new")

    def test_nothing_where_no_lookup_was_asked(self):
        with mock.patch.object(lookup, "available", return_value=False):
            self.assertNotIn("both", self.look("other"))


if __name__ == "__main__":
    unittest.main()
