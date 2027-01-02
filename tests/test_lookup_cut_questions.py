# SPDX-License-Identifier: GPL-3.0-or-later
"""CUTTING A TEXT WITHOUT SPACES ASKS THE DICTIONARY LITTLE, AND CUTS WHERE IT ALWAYS DID (lib/lookup.py _greedy, a0.8.11): two
rows say how far any form of the dictionary goes along with the text, and no piece beyond that is asked.  Counted, never timed;
the cuts are held against longest match as it is described, every piece asked by itself."""
import os
import random
import tempfile
import unittest
from unittest.mock import patch

import languages     # noqa: E402
import lookup        # noqa: E402
from test_wordpack import make_dict     # noqa: E402

WORDS = {
    "ja": ([(1, "住む", "verb", "to live", ["住み"]), (2, "本", "noun", "book", []), (3, "日本", "name", "Japan", []),
            (4, "日本語", "noun", "Japanese", []), (5, "を", "particle", "object", []), (6, "読む", "verb", "to read", ["読み"]),
            (7, "難しい", "adj", "difficult", ["難しく"]), (8, "る", "suffix", "-ru", []), (9, "食べる", "verb", "to eat", ["食べ"]),
            (10, "日本語能力試験", "name", "a test", []), (11, "Ｔシャツ", "noun", "T-shirt", ["tシャツ"])],
           ["住んで", "住みませんでした", "読んだ", "食べたくて", "食べなかった", "難しかった", "日本語能力", "日本", "本", "を", "Ｔシャツ", "ｘ", "、", "食",
            "ありましょう", "た", "って", "\u200c", "Tom", "é"]),
    "zh": ([(1, "知道", "verb", "to know", []), (2, "不", "adv", "not", []), (3, "時間", "noun", "time", []), (4, "后", "noun", "queen", []),
            (5, "後", "noun", "after", []), (6, "圖書館", "noun", "library", []), (7, "图", "noun", "picture", []), (8, "道", "noun", "way", [])],
           ["不知道", "时间", "時間", "图书馆", "图书", "后", "道", "，", "Bob", "馆", "书"])}


def asked_one_by_one(c, text, L, longest=None, most=lookup.MAX_PIECES):
    out, i = [], 0
    while i < len(text) and len(out) < most:
        if not lookup._keeps(text[i]):
            i += 1
            continue
        out.append(next((text[i:i + j] for j in range(min(lookup.MAX_TOKEN, len(text) - i, longest or lookup.MAX_TOKEN), 0, -1)
                         if lookup._is_word(c, text[i:i + j], L)), text[i]))
        i += len(out[-1])
    return out


class CutQuestions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        p = patch.object(lookup, "DICT_DIR", tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def dictionary(self, code, rows):
        make_dict(lookup.path_for(code) + ".new", rows)
        os.replace(lookup.path_for(code) + ".new", lookup.path_for(code))
        return lookup._conn(code)

    def texts(self, code, n):
        r = random.Random(11)
        return ["".join(r.choice(WORDS[code][1]) for _ in range(r.randint(1, 9))) for _ in range(n)]

    def test_the_cuts_are_those_of_every_piece_asked_by_itself(self):
        for code in WORDS:
            c, L = self.dictionary(code, WORDS[code][0]), languages.get(code)
            for text in self.texts(code, 400):
                for longest in (None, max(1, len(text) - 1)):
                    self.assertEqual(lookup._greedy(c, text, L, longest=longest), asked_one_by_one(c, text, L, longest), text)

    def test_few_questions_a_word(self):
        c, L, asked = self.dictionary("ja", WORDS["ja"][0]), languages.get("ja"), []
        text = "日本語を読んだ本を住みませんでした" * 2
        c.set_trace_callback(asked.append)
        try:
            words = lookup._greedy(c, text, L)
        finally:
            c.set_trace_callback(None)
        self.assertEqual(words, ["日本語", "を", "読んだ", "本", "を", "住みませんでした"] * 2)
        self.assertLessEqual(len(asked), 5 * len(words))

    def test_the_traditional_spellings_of_every_piece_in_one_question(self):
        c, asked, n = self.dictionary("zh", WORDS["zh"][0]), [], 0
        for text in self.texts("zh", 400):
            run = text[:lookup.MAX_TOKEN]
            one = {j for j in range(1, len(run) + 1) if lookup.twin_entries(c, run[:j])}
            c.set_trace_callback(asked.append)
            got = lookup._twin_lengths(c, run)
            c.set_trace_callback(None)
            self.assertEqual(set(got), one, run)
            n += bool(one)
        self.assertGreater(n, 50)
        self.assertLessEqual(len(asked), 400)

    def test_a_route_leaves_what_it_says_it_leaves(self):
        n = 0
        for L in languages.LANGS.values():
            rules = lookup.rules(L).get("affixes") or []
            off = lookup._most_off(rules, lookup._peels(L))
            if L.spaced or off is None:
                continue
            for code in off:
                for other in off:
                    word = "山川田中林森石" + other + code
                    kept = word[:len(word) - max(off[e] for e in off if word.endswith(e))]
                    for route in lookup._routes(word, L):
                        n += 1
                        self.assertTrue(route.form.startswith(kept), (word, route.form, kept))
        self.assertGreater(n, 500)
        self.assertIsNone(lookup._most_off([{"suffix": "b%d" % i} for i in range(6000)], 2))      # (never six thousand squared)
        self.assertIsNone(lookup._most_off([{"prefix": "a"}, {"suffix": "b"}], 2))

    def test_a_dictionary_put_in_its_place_is_the_one_asked(self):
        L = languages.get("ja")
        self.assertEqual(lookup._greedy(self.dictionary("ja", [(1, "日本", "name", "Japan", [])]), "日本語", L), ["日本", "語"])
        self.assertEqual(lookup._greedy(self.dictionary("ja", [(1, "日本語", "noun", "Japanese", [])]), "日本語", L), ["日本語"])


if __name__ == "__main__":
    unittest.main()
