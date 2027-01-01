# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LOOK-UP ASKS ONLY THE RULES WHOSE ENDING OR BEGINNING A WORD HAS (lib/lookup.py _may_peel, a0.8.11), and no answer changes:
every rule it leaves out would have taken nothing off.  Counted, never timed."""
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "lib")]
import languages     # noqa: E402
import lookup        # noqa: E402


class Edges(unittest.TestCase):
    def test_no_rule_that_takes_something_off_is_left_out(self):
        asked = everyone = 0
        for L in languages.LANGS.values():
            rules = lookup.rules(L).get("affixes") or []
            r = random.Random(7)
            for rule in r.sample(rules, min(60, len(rules))):
                other = r.choice(rules)
                for word in ("%s%s%s" % (rule.get("prefix") or "", stem, rule.get("suffix") or "") + (other.get("suffix") or "") * twice
                             for stem in ("بینا", "abanda") for twice in (0, 1)):
                    may = lookup._may_peel(word, rules)
                    takes = [x for x in rules if lookup._peel(word, x) is not None]
                    self.assertEqual([x for x in may if lookup._peel(word, x) is not None], takes, (L.key, word))
                    asked, everyone = asked + len(may), everyone + len(rules)
        self.assertGreater(everyone, 0)
        self.assertLess(asked * 20, everyone, "nearly every rule is still asked")

    def test_a_rule_added_or_a_new_list_is_seen(self):
        rules = [{"suffix": "s"}]
        self.assertEqual(len(lookup._may_peel("cats", rules)), 1)
        rules.append({"prefix": "c"})
        self.assertEqual(lookup._may_peel("cats", rules), rules)
        self.assertEqual(lookup._may_peel("s", rules), [])


if __name__ == "__main__":
    unittest.main()
