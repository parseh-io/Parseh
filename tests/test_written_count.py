# SPDX-License-Identifier: GPL-3.0-or-later
"""The count's own steps, on toy data (docs/written-database.md, "The count"): an expression is found as the reading
finds its units, inflected and, for a verb, with words between its parts; a word goes to
its headword only by a step that does not guess."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools", "written")
MINE = ("common", "expressions", "headwords")


class Steps(unittest.TestCase):
    def setUp(self):
        for m in MINE:
            sys.modules.pop(m, None)
        sys.path[:0] = [os.path.join(ROOT, "lib"), TOOLS]

    def tearDown(self):
        for p in (os.path.join(ROOT, "lib"), TOOLS):
            sys.path.remove(p)
        for m in MINE:
            sys.modules.pop(m, None)

    def found(self, ents, sents, forms=None, gap=2, apart=()):
        import expressions
        keys = lambda w: frozenset({w} | set((forms or {}).get(w, ())))  # noqa: E731
        return [(n, eid, at) for n, eid, at, _w in expressions.find(ents, [(s.split(), stops) for s, stops in sents],
                                                                    keys, gap, set(apart))]

    def test_side_by_side_and_inflected(self):
        ents = {1: ("under foot put", True, [("under", "foot", "put")])}
        self.assertEqual(self.found(ents, [("he under foot puts it", set())], {"puts": ["put"]}), [(0, 1, (1, 2, 3))])
        self.assertEqual(self.found(ents, [("he under foot puts it", set())]), [])

    def test_words_between_only_for_a_verb(self):
        verb = {1: ("eye throw", True, [("eye", "throw")])}
        noun = {1: ("eye throw", False, [("eye", "throw")])}
        s = [("eye quickly throw", set())]
        self.assertEqual(self.found(verb, s), [(0, 1, (0, 2))])
        self.assertEqual(self.found(noun, s), [])
        self.assertEqual(self.found(verb, [("eye a b c throw", set())]), [])
        self.assertEqual(self.found(verb, [("eye a mi b throw", set())], apart=("mi",)), [(0, 1, (0, 4))])

    def test_side_by_side_before_words_between(self):
        ents = {1: ("eye slowly throw", True, [("eye", "slowly", "throw")]), 2: ("a throw", True, [("a", "throw")])}
        self.assertEqual(self.found(ents, [("eye a slowly b a throw", set())]), [(0, 2, (4, 5))])

    def test_never_across_a_stop(self):
        ents = {1: ("eye throw", True, [("eye", "throw")])}
        self.assertEqual(self.found(ents, [("eye throw", {0})]), [])

    def test_the_longer_holds_the_words(self):
        ents = {1: ("a b", False, [("a", "b")]), 2: ("a b c", False, [("a", "b", "c")])}
        self.assertEqual(self.found(ents, [("x a b c", set()), ("a b", set())]), [(0, 2, (1, 2, 3)), (1, 1, (0, 1))])

    def test_the_longer_pieces_of_two_on_the_same_words(self):
        ents = {1: ("ac do", True, [("ac", "do")]), 2: ("acm do", True, [("acm", "do")])}
        self.assertEqual(self.found(ents, [("acm do", set())], {"acm": ["ac"]}), [(0, 2, (0, 1))])

    def test_an_expression_with_english_answers_its_words(self):
        """a word's gap inside an expression the dictionary gives English for is none where that English is met, and
        only there; the expression is no head"""
        import array
        import collections
        import types
        import expressions as X
        rows = [("p:%d" % n, s, t) for n, (s, t) in enumerate(
            [("x b c", "sometimes")] * 2 + [("x b d c", "sometimes"), ("x b c", "went"), ("x b", "sometimes")] + [("b", "went")] * 3)]
        S, T = [s.split() for _r, s, _t in rows], [t.split() for _r, _s, t in rows]
        links = [array.array("H", [k for i, w in enumerate(s) if w == "b" for k in (i, 0)]).tobytes() for s in S]
        rare = types.SimpleNamespace(ekeys=lambda w: {w}, text_keys=lambda x: set((x or "").split()), base=lambda w: w)
        ents = {1: ("b c", True, [("b", "c")], "b c")}
        sense = {"b c": [{"origin": "bilingual", "equivalents": [{"text": "sometimes"}]}]}
        G = {"code": "fa", "S": S, "T": T, "rows": rows, "LINKS": links, "fs": None, "src_words": str.split, "rare": rare,
             "english": lambda ss: ss, "NEG": {}, "STOP": set(), "AUX": set(), "NAMEW": set(), "moved": [],
             "dict_keys": lambda w: (False, set()), "form_lemmas": lambda w: [], "lemmas": lambda w: [],
             "heads": {"b": {"head": "b", "source": "alignment", "gaps": 8, "occ": 8, "examples": []}},
             "gap": collections.Counter(b=8), "occ": collections.Counter(b=8),
             "eng": {"b": collections.Counter(sometimes=4, went=4)}, "ex": {"b": {}}}
        was = X.entries, X.word_keys, X.glosslexicon.senses, X.glossunits._unit_grammar, X.glossunits.recipe
        X.entries, X.word_keys = lambda code: ents, lambda code, L, met: lambda w: frozenset({w})
        X.glosslexicon.senses = lambda code, gl, h: sense.get(h, [])
        X.glossunits._unit_grammar, X.glossunits.recipe = lambda code: {}, lambda code: {"gap_parse": 2}
        try:
            self.assertEqual(X.add(G), {})
        finally:
            (X.entries, X.word_keys, X.glosslexicon.senses, X.glossunits._unit_grammar, X.glossunits.recipe) = was
        self.assertEqual((G["heads"]["b"]["gaps"], G["heads"]["b"]["occ"]), (5, 8))      # twice side by side, once apart
        self.assertEqual(G["eng"]["b"], {"sometimes": 1, "went": 4})

    def test_the_words_tried_for_a_form_are_the_look_up_s(self):
        """what a reader would be shown, in every language: a guess can meet a gap, the word is not counted under it"""
        import headwords
        answer = {}
        real = headwords.glossunits._looked_up
        headwords.glossunits._looked_up = lambda code, w, register: answer

        def ask(code, w, via, *heads, met=2):
            headwords._ANSWERS.clear()
            answer.clear()
            answer.update(hits=[{"headword": h} for h in heads], via=via)
            return headwords.answers(code, w, {w: met})
        try:
            self.assertEqual(ask("fa", "نشنیدم", "the negative na- taken off", "شنیدن"), (False, ["شنیدن"], False))
            self.assertIsNone(ask("fa", "نشنیدم", "the negative na- taken off", "شنیدن", met=1), "met once: never aligned")
            self.assertEqual(ask("fa", "استرن", "by reading it as spoken Persian: -n", "استر"), (False, ["استر"], True))
            self.assertEqual(ask("fa", "جراتی", "the possessive ending taken off", "جر"), (False, ["جر"], True), "a stem of two letters")
            self.assertEqual(ask("ar", "لأبي", "the preposition li- taken off", "أَب"), (False, ["أب"], False), "a word in Arabic, without its signs")
            self.assertEqual(ask("hi", "जा", "as written", "जा", "जाना", "जाना"), (True, ["जाना"], False), "a rare noun, and the stem of to go")
            self.assertIsNone(ask("hi", "जा", ""))
            self.assertIsNone(ask("ja", "行っ", "as written", "行く"), "its cut already chose the word")
        finally:
            headwords.glossunits._looked_up = real
            headwords._ANSWERS.clear()

    def test_a_word_nothing_finds_goes_without_its_ending(self):
        import headwords
        self.assertEqual(headwords.bare("fa", "ژانرهای", {"ژانرهای": 2, "ژانر": 4}), ["ژانر"])
        self.assertEqual(headwords.bare("fa", "ژانرهای", {"ژانرهای": 2}), [], "never met without its ending")
        self.assertEqual(headwords.bare("ca", "ژانرهای", {"ژانرهای": 2, "ژانر": 4}), [])


if __name__ == "__main__":
    unittest.main()
