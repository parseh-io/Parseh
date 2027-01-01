"""The pack builder never reads the corpus's word table once a sentence (a0.8.11): `tok` has no index by pair, and for Japanese,
2.2 million rows and 150,000 pairs, the alignment alone was hours.  Counted in statements, never in seconds."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib")]
import wordpack                       # noqa: E402
from test_wordpack import Tree        # noqa: E402


class WordTable(Tree):
    def test_an_unspaced_language_is_aligned_by_the_hundred(self):
        nouns = [("猫", "cat"), ("犬", "dog"), ("本", "book"), ("水", "water"), ("花", "flower")]
        self.dictionary("ja", [(i + 1, w, "noun", g, []) for i, (w, g) in enumerate(nouns)]
                        + [(9, "が", "particle", "marks the subject", []), (10, "好き", "adj", "liked", []), (11, "です", "verb", "to be", [])])
        self.corpus("ja", "en", [("%sと%sが好きです。" % (a, b), "I like the %s and the %s." % (x, y)) for a, x in nouns for b, y in nouns if a != b])
        said, fed, align = [], [], wordpack._Builder.align_pass

        def watched(b):
            import wordalign
            b.c.set_trace_callback(said.append)
            add = wordalign.Model.add
            with mock.patch.object(wordalign.Model, "add", lambda m, keys, ts: (fed.append(list(keys)), add(m, keys, ts))[1]):
                align(b)
            b.c.set_trace_callback(None)
        with mock.patch.object(wordpack._Builder, "align_pass", watched):
            self.build("ja", "en", sentence_model=False)
        self.assertEqual(len(fed), 10)             # (猫と犬 and 犬と猫 are one)
        self.assertTrue(all("好き" in keys and len(set(keys) & {w for w, _g in nouns}) == 2 for keys in fed), fed)
        reads = [q for q in said if "FROM tok" in q]
        self.assertLessEqual(len(reads), 2, reads[:3])


if __name__ == "__main__":
    unittest.main()
