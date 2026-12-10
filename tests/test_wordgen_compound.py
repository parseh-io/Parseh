# SPDX-License-Identifier: GPL-3.0-or-later
"""A compound asked as one thing on the study page (a0.8.1, workstream 3's page side; lib/wordgen.py,
docs/words.md "Which words of a sentence are the card's").

    python3 -m unittest tests.test_wordgen_compound

Packs built by the real builder from fixture corpora and dictionaries (tests/test_wordpack_meaning.py's), in a
temporary tree: دوستت دارم ("I love you"), دوست ندارم, German "rufe ... an", English "give up".  Every piece of
the card's word is marked in the sentence, blanked in a cloze and kept out of the harder words; an unsorted sentence
of a pack built by lane C's rules carries no meaning.  Each test failed on the code before (39960c32).
"""
import os
import sqlite3
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from test_wordpack_meaning import DUST, DUST_DICT, FA, Tree, tag_lines   # noqa: E402
import wordgen                                                         # noqa: E402
import wordpack                                                        # noqa: E402

LEARNING = {"state": {"state": "learning"}}
REVIEW = {"state": {"state": "review", "interval": 40}}

ANRUFEN = [("Ich rufe dich morgen früh wieder an.", "I will call you again tomorrow morning."),
           ("Er ruft seine Mutter jeden Abend an.", "He calls his mother every evening."),
           ("Sie ruft mich heute leider nicht an.", "Unfortunately she does not call me today."),
           ("Das Kind ruft laut nach seiner Mutter.", "The child shouts loudly for his mother."),
           ("Er ruft den Hund laut im Garten.", "He shouts for the dog loudly in the garden."),
           ("Wir rufen die Kinder zum Essen herein.", "We shout for the children to come in to eat."),
           ("Heute ist das Wetter sehr schön und warm.", "Today the weather is very nice and warm."),
           ("Mein Bruder arbeitet in einer großen Stadt.", "My brother works in a big city.")]
ANRUFEN_DICT = [(50, "anrufen", "verb", "to call (on the telephone)", ["rufe an", "ruft an", "rief an", "angerufen"]),
                (51, "rufen", "verb", "to call, to shout", ["rufe", "ruft", "rief"]),
                (52, "an", "prep", "at, on", []),
                (53, "Mutter", "noun", "mother", [])]

GIVE_UP = [("Never give your dreams up, my friend.", "Non rinunciare mai ai tuoi sogni, amico mio."),
           ("I will never give up my dream.", "Non voglio mai rinunciare al mio sogno."),
           ("She gave up smoking last year.", "Ha voluto rinunciare al fumo l'anno scorso."),
           ("He gave his sister a book.", "Ha dato un libro a sua sorella."),
           ("Give me the water, please.", "Dammi l'acqua, per favore."),
           ("They give money to the poor.", "Danno soldi ai poveri."),
           ("The book is on the table.", "Il libro è sul tavolo."),
           ("I drink water every day.", "Bevo acqua ogni giorno.")]
GIVE_UP_DICT = [(1, "give", "verb", "dare", ["gives", "gave", "given"]),
                (2, "give up", "verb", "rinunciare\nsmettere", ["gives up", "gave up", "given up"]),
                (3, "up", "adv", "su", []), (4, "book", "noun", "libro", []), (5, "water", "noun", "acqua", []),
                (6, "dream", "noun", "sogno", ["dreams"])]


def marked(view):
    """The marks of a sentence_view as the text they cover."""
    u = view["text"].encode("utf-16-le")
    return [u[a * 2:(a + n) * 2].decode("utf-16-le") for a, n in view["marks"]]


class Compound(Tree):
    def make(self, c, key, src, sched, code, gloss, direction="production", **cfg):
        """One exercise of `key` drawn from its sentence `src` (every other sentence of it avoided)."""
        rows = self.sents(c, key)
        want = [s for s in rows if s["src"] == src]
        self.assertTrue(want, "%s has the sentence %s" % (key, src))
        avoid = [s["ref"] for s in rows if s["src"] != src]
        cf = dict({"lang": code, "gloss": gloss, "pictured": None}, **cfg)
        return wordgen.make(c, key, sched, cf, (), "seed", direction=direction, avoid=avoid)

    def writable(self, code, gloss):
        """The pack opened for writing beside the builder's read-only handle: a fixture of an older pack."""
        w = sqlite3.connect(wordpack.path_for(code, gloss))
        self.addCleanup(w.close)
        return w

    def persian(self):
        self.corpus("fa", "en", DUST + FA)
        self.dictionary("fa", DUST_DICT)
        tag_lines("fa", "داشتن", "\nIran,auxiliary")
        return self.build("fa", "en")

    def test_dustet_daram_is_marked_in_both_its_words_and_asked_whole(self):
        c = self.persian()
        ex = self.make(c, "دوست داشتن", "دوستت دارم و همیشه با تو هستم.", REVIEW, "fa", "en",
                       direction="comprehension")
        self.assertEqual(ex["form"], 5)
        self.assertEqual(marked(ex["sentence_view"]), ["دوستت", "دارم"])
        # the meaning choice colours each word of the compound, and asks the compound's meaning
        self.assertIn("[دوستت]{crimson}", ex["markdown"])
        self.assertIn("[دارم]{crimson}", ex["markdown"])
        self.assertIn(ex["answer"], ("to love", "love", "to like", "like"))
        # a cloze blanks the compound whole, where its words stand together: nothing of it left in view
        ex = self.make(c, "دوست داشتن", "من این نوع موسیقی را اصلا دوست ندارم.", LEARNING, "fa", "en")
        self.assertEqual(ex["form"], 2)
        self.assertEqual(marked(ex["sentence_view"]), ["دوست", "ندارم"])
        text = [x for x in ex["markdown"].splitlines() if x.startswith("text:")][0]
        self.assertNotIn("دوست", text)
        self.assertNotIn("ندارم", text)
        self.assertEqual(ex["answer"], "دوست ندارم")

    def test_a_separable_verb_is_gapped_in_every_piece(self):
        self.corpus("de", "en", ANRUFEN)
        self.dictionary("de", ANRUFEN_DICT)
        c = self.build("de", "en")
        src = "Ich rufe dich morgen früh wieder an."
        ex = self.make(c, "anrufen", src, LEARNING, "de", "en")
        self.assertEqual(ex["form"], 2)
        text = [x for x in ex["markdown"].splitlines() if x.startswith("text:")][0]
        self.assertEqual(text, "text: [Ich [[w]] dich morgen früh wieder [[w2]].]{tl}")
        self.assertIn("- [w2] [an]{tl}", ex["markdown"])
        self.assertEqual(ex["answer"], "rufe … an")
        self.assertEqual(wordgen.judge("de", ex["accept"], ex["near"], "rufe an"), "right")
        self.assertEqual(wordgen.judge("de", ex["accept"], ex["near"], "rufe"), "wrong")
        self.assertEqual(marked(ex["sentence_view"]), ["rufe", "an"])
        # the bank: both pieces have their place, and the bank offers them with the wrong words
        ex = self.make(c, "anrufen", src, None, "de", "en")
        self.assertEqual(ex["form"], 1)
        self.assertIn("[[w]]", ex["markdown"])
        self.assertIn("[[w2]]", ex["markdown"])
        self.assertIn("- [w2] [an]{tl}", ex["markdown"])
        # the meaning choice colours both
        ex = self.make(c, "anrufen", src, REVIEW, "de", "en", direction="comprehension")
        self.assertEqual(ex["form"], 5)
        self.assertIn("[rufe]{crimson}", ex["markdown"])
        self.assertIn("[an]{crimson}", ex["markdown"])

    # its fixture's words have no meaning and fewer than three sentences: fixes.md 28 would leave them out
    @mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
    def test_english_give_up(self):
        self.corpus("en", "it", GIVE_UP)
        self.dictionary("en", GIVE_UP_DICT)
        c = self.build("en", "it")
        ex = self.make(c, "give up", "I will never give up my dream.", LEARNING, "en", "it")
        self.assertEqual(marked(ex["sentence_view"]), ["give", "up"])
        text = [x for x in ex["markdown"].splitlines() if x.startswith("text:")][0]
        self.assertEqual(text, "text: [I will never [[w]] my dream.]{tl}")
        self.assertEqual(wordgen.judge("en", ex["accept"], ex["near"], "give up"), "right")

    def test_a_piece_is_never_a_harder_word(self):
        s = {"src": "Ich rufe dich morgen an.", "at": 4, "len": 4,
             "help": '[{"key": "an", "at": 21, "len": 2, "gloss": "at"}, {"key": "morgen", "at": 14, "len": 6,'
                     ' "gloss": "tomorrow"}]'}
        self.assertEqual([h["word"] for h in wordgen.help_of(s, [(4, 4), (21, 2)])], ["morgen"])

    def test_an_unsorted_sentence_of_a_rules_pack_carries_no_meaning(self):
        # دوست has one translation, "friend"; one of its sentences made unsorted, as the builder keeps a sentence
        # whose translation named none of the word's meanings
        c = self.persian()
        src = "علی دوست خیلی خوب من است."
        w = self.writable("fa", "en")
        w.execute("UPDATE sent SET trans = '' WHERE key = 'دوست' AND src = ?", (src,))
        w.commit()
        self.assertEqual([r[0] for r in c.execute("SELECT shown FROM trans WHERE key = 'دوست'")], ["friend"])
        ex = self.make(c, "دوست", src, REVIEW, "fa", "en", direction="comprehension")
        self.assertNotEqual(ex["form"], 5, "no meaning asked of a sentence whose translation named none")
        # a pack built before the rules keeps the old reading: its one translation
        w.execute("DELETE FROM meta WHERE key = 'rules'")
        w.commit()
        ex = self.make(c, "دوست", src, REVIEW, "fa", "en", direction="comprehension")
        self.assertEqual((ex["form"], ex["answer"]), (5, "friend"))

    def test_a_pack_before_the_span_table_is_one_piece(self):
        c = self.persian()
        w = self.writable("fa", "en")
        w.execute("DROP TABLE span")
        w.commit()
        ex = self.make(c, "دوست داشتن", "دوستت دارم و همیشه با تو هستم.", REVIEW, "fa", "en",
                       direction="comprehension")
        self.assertEqual(marked(ex["sentence_view"]), ["دوستت دارم"])


if __name__ == "__main__":
    unittest.main()
