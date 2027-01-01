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


if __name__ == "__main__":
    unittest.main()
