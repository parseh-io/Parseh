# SPDX-License-Identifier: GPL-3.0-or-later
"""A word found as written that may also be another word with an ending (lookup._and_the_word, the affix rules'
`and_the_word`): Persian کتابی is "bookish" and "a book", کاری "you sow" and "a job".  On toy dictionaries' answers:
which word is added, where it stands, and that only a page is given it."""
import unittest
from unittest import mock

import lookup                                                   # noqa: E402
import lookupboth                                               # noqa: E402

RULE = {"affixes": [{"suffix": "i", "note": "-i taken off", "and_the_word": {
    "pos": ["noun", "adj"], "rarer": 10, "first_when": 10, "first_after": ["a"]}},
    {"suffix": "s", "note": "-s taken off"}]}


class L:
    key = code = "xx"
    _strip_re = None
    script = ""


def hit(head, pos="noun", tier=lookup.T_IS):
    return {"entry": "%s %s" % (head, pos), "headword": head, "pos": pos, "note": "", "_tier": tier}


class AndTheWord(unittest.TestCase):
    def ask(self, word, hits, others, counts=None, kind="surface", page=True):
        one = {"word": word, "hits": hits, "tried": [word], "kind": kind, "via": "as written"}
        with mock.patch.object(lookup, "rules", lambda _L: RULE), \
                mock.patch.object(lookup, "_hits_for", lambda _c, form: [dict(h) for h in others.get(form, ())]), \
                mock.patch.object(lookup, "_used", lambda _code, _words: counts or {}):
            if page:
                with lookupboth.panel():
                    got = lookup._and_the_word(None, one, L)
            else:
                got = lookup._and_the_word(None, one, L)
        return [h["headword"] for h in got["hits"]]

    def test_after_a_headword(self):
        others = {"book": [hit("book")]}
        self.assertEqual(self.ask("booki", [hit("booki", "adj")], others), ["booki", "book"])
        self.assertEqual(self.ask("booki", [hit("booki", "adj")], others, {"book": 900, "booki": 1}), ["booki", "book"])

    def test_before_a_form_where_it_is_far_commoner(self):
        kill = [hit("kill", "verb", lookup.T_FORM)]
        others = {"job": [hit("job")]}
        self.assertEqual(self.ask("jobi", kill, others, {"job": 180, "kill": 3}), ["job", "kill"])
        self.assertEqual(self.ask("jobi", kill, others, {"job": 20, "kill": 3}), ["kill", "job"])
        self.assertEqual(self.ask("jobi", kill, others), ["kill", "job"])            # no collection: nothing to go by

    def test_a_plain_form_of_the_same_verb_keeps_the_verb_first(self):
        give = hit("give", "verb", lookup.T_FORM)
        others = {"gave": [hit("gave"), dict(give)]}
        self.assertEqual(self.ask("gavei", [give], others, {"gave": 900}), ["give", "gave"])

    def test_after_a_vowel_the_ending_is_a_glide(self):
        eunuch = [hit("agha", "noun", lookup.T_FORM)]
        self.assertEqual(self.ask("aqai", eunuch, {"aqa": [hit("aqa")]}), ["aqa", "agha"])
        want = [hit("want", "verb", lookup.T_FORM)]
        self.assertEqual(self.ask("xai", want, {"xa": [hit("xa")]}), ["want", "xa"])

    def test_not_given(self):
        others = {"but": [hit("but")], "run": [hit("run", "verb")], "man": [hit("man")]}
        self.assertEqual(self.ask("buti", [hit("buti", "conj")], others, {"buti": 47, "but": 2}), ["buti"])    # far rarer
        self.assertEqual(self.ask("runi", [hit("runi")], others), ["runi"])                                 # no noun
        self.assertEqual(self.ask("mani", [hit("mani"), hit("man")], others), ["mani", "man"])              # there already
        self.assertEqual(self.ask("mans", [hit("mans")], others), ["mans"])                                 # a rule without it
        self.assertEqual(self.ask("mani", [hit("man")], others, kind="affix"), ["man"])
        self.assertEqual(self.ask("buti", [hit("buti")], others, page=False), ["buti"])                     # the engine, the builder

    def test_one_more_than_the_four(self):
        four = [hit("x%d" % n) for n in range(4)]
        self.assertEqual(self.ask("booki", four, {"book": [hit("book"), hit("book", "adj")]}), ["x0", "x1", "x2", "x3", "book"])


if __name__ == "__main__":
    unittest.main()
