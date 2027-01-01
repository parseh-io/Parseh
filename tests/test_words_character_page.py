# SPDX-License-Identifier: GPL-3.0-or-later
"""A CHINESE CHARACTER'S OWN PAGE IS ITS WORD IN A PACK (lib/wordpack.py RULE_CHARACTER_PAGE, a0.8.11): 家 is "home", not the
"flea" whose page names 家 as an alternative way to write itself."""
import sqlite3
import unittest

from test_written_words import Tree
import lookup

PAIRS = [("我的家很大。", "My home is big."), ("他的家很小。", "His home is small."),
         ("朋友的家在这里。", "My friend's home is here."), ("家很远。", "Home is far away.")]


class CharacterPage(Tree):
    def key_of(self, form, rows):
        self.dictionary("zh", [(i, w, pos, gloss, [f for f, _n in forms]) for i, w, pos, gloss, forms in rows]
                        + [(8, "朋友", "noun", "friend", []), (9, "这里", "noun", "here", [])])
        c = sqlite3.connect(lookup.path_for("zh"))
        for i, _w, _p, _g, forms in rows:
            c.executemany("UPDATE form SET note = ? WHERE entry_id = ? AND form = ?", [(n, i, f) for f, n in forms])
        c.commit()
        c.close()
        self.corpus("zh", "en", PAIRS)
        c = self.build("zh", "en", sentence_model=False)
        return [r[0] for r in c.execute("SELECT key FROM form WHERE form = ?", (form,))]

    def test_before_a_word_that_names_it_only_as_an_alternative(self):
        self.assertEqual(self.key_of("家", [(1, "家", "character", "home", []), (2, "虼", "noun", "flea", [("家", "alternative")])]), ["家"])

    def test_not_before_a_word_it_is_the_simplified_writing_of(self):
        self.assertEqual(self.key_of("家", [(1, "家", "character", "queen", []), (2, "傢", "noun", "home", [("家", "Simplified-Chinese")])]), ["傢"])


class DoNot(Tree):
    """Hindi मत is "not, do not": taught as "do" from the sentences' "don't", with "not" among its wrong answers (a0.8.11)."""

    def test_the_negative_word_is_dont_and_the_verb_stays_do(self):
        import types
        import wordpack
        import wordsense as ws
        gx = types.SimpleNamespace(english=True, fold=str.lower)
        for hits, negative, shown in ((["Don't", "don\u2019t"], True, "don't"), (["Don't"], False, "do"), (["Don't", "do"], True, "do")):
            t = ws.Translation("do")
            ws.shown_forms([("do", h) for h in hits], [t], gx, negative=negative)
            self.assertEqual(t.shown, shown, (hits, negative))
        self.dictionary("hi", [(1, "मत", "particle", "not, do not; prohibitive particle", []), (2, "मत", "noun", "vote", []),
                               (3, "न करना", "verb", "do not do", []), (4, "नहीं", "adv", "not; no", [])])
        import lookup
        c = sqlite3.connect(lookup.path_for("hi"))
        b = types.SimpleNamespace(gx=gx, dict=c, ws=ws, entries={e: (h, p) for e, h, p in c.execute("SELECT id, headword, pos FROM entry")})
        says = lambda *ids: wordpack._Builder.says_do_not(b, types.SimpleNamespace(entries=ids))
        self.assertEqual([says(1), says(1, 2), says(2), says(3), says(4), says()], [True, True, False, False, False, False])
        c.close()

    def test_a_built_deck_says_dont(self):
        # ("Don't go": "do" is the helper of "go", so the sentence was no one's; and the dictionary's own spelling, "do"
        # of "do not", is put in after the sentences')
        self.dictionary("hi", [(1, "मत", "particle", "not, do not; prohibitive particle", []), (2, "मत", "noun", "opinion\nvote", []),
                               (3, "जाना", "verb", "to go", ["जाओ"]), (4, "पढ़ना", "verb", "to read", ["पढ़ो"])])
        self.corpus("hi", "en", [("यहाँ मत जाओ %s।" % n, "Don't go here, %s." % n) for n in ("राम", "टॉम", "मैरी", "अली")]
                    + [("यह मत पढ़ो %s।" % n, "Don't read this, %s." % n) for n in ("राम", "टॉम", "मैरी", "अली")])
        c = self.build("hi", "en", sentence_model=False)
        self.assertEqual([tuple(r) for r in c.execute("SELECT trans, shown FROM trans WHERE key = 'मत'")], [("do", "don't")])
        self.assertEqual({r[0] for r in c.execute("SELECT hit FROM sent WHERE key = 'मत'")}, {"Don't"})
        import wordsense as ws
        gx, do, go = ws.GlossIndex("en"), ws.Translation("do"), ws.Translation("go")
        at = lambda dst, negative: ws.assign(dst, [do, go], gx, negative=negative)
        self.assertEqual([at("Please do not go.", True), at("Don't start doing that.", True), at("What are you doing?", True), at("Don't go.", False)],
                         [("do", "do not"), ("do", "Don't"), ("", ""), ("go", "go")])

    def test_two_apostrophes_are_one_answer(self):
        # (Turkish anlamıyorum and anlamadım: "don\u2019t understand" and "don't understand" stood among the four)
        import random
        import wordgen
        words = [("काम", "work"), ("घर", "house"), ("पानी", "water"), ("हवा", "wind"), ("आग", "fire")]
        self.dictionary("hi", [(i + 1, w, "noun", g, []) for i, (w, g) in enumerate(words)])
        self.corpus("hi", "en", [("%s और %s।" % (a, b), "The %s and the %s." % (x, y)) for a, x in words for b, y in words if a != b])
        c = sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        self.build("hi", "en", sentence_model=False).backup(c)
        c.row_factory = sqlite3.Row
        c.executemany("UPDATE trans SET shown = ? WHERE key = ?", [("don't understand", "घर"), ("don\u2019t understand", "पानी")])
        for right in ((), ("don't understand",), ("don\u2019t understand",)):
            for i in range(20):
                got = [v.replace("\u2019", "'") for v, _k in wordgen._distractors(c, wordgen._word(c, "काम"), 4, random.Random(i), want="gloss", right=right)]
                self.assertEqual(sorted(got), ["fire", "wind"] if right else ["don't understand", "fire", "wind"])

    def test_a_meaning_its_own_line_names_is_no_wrong_answer(self):
        import random
        import wordgen
        words = [("काम", "work"), ("घर", "house"), ("पानी", "water"), ("बड़ा", "big")]
        self.dictionary("hi", [(1, "बड़ा", "adj", "big, large (in size); the great", []), (2, "विशाल", "adj", "great", []), (3, "मोटा", "adj", "large", [])]
                        + [(10 + i, w, "noun", g, []) for i, (w, g) in enumerate(words[:3])])
        self.corpus("hi", "en", [("%s %s है।" % (a, w), "The %s is %s." % (g, x)) for w, g in words[:3] for a, x in (("बड़ा", "big"), ("विशाल", "great"), ("मोटा", "large"))])
        c = self.build("hi", "en", sentence_model=False)
        word = wordgen._word(c, "बड़ा")
        shown = {v for i in range(30) for v, _k in wordgen._distractors(c, word, 3, random.Random(i), want="gloss")}
        self.assertTrue(shown)
        self.assertFalse(shown & {"great", "large"}, shown)


if __name__ == "__main__":
    unittest.main()
