# SPDX-License-Identifier: GPL-3.0-or-later
"""The collections from outside Tatoeba in the corpus and in the practice pack
(the a0.8.0 words improvements, 6.8): pairs a person translated (`xpair`) and
sentences nobody translated (`solo`) as lib/getcorpus.py keeps them, and what
lib/wordpack.py makes of them -- their groups, their credits, the reading help
that never sees them.

    python3 -m unittest tests.test_outside_pack

Fixtures of its own, made here in a temporary tree (tests/test_wordpack.py's);
nothing is downloaded.
"""
import json
import os
import sqlite3
import sys
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_wordpack import FILLER_IT, Tree   # noqa: E402
import corpus        # noqa: E402
import wordgen       # noqa: E402
import wordpack      # noqa: E402

COVOST_CREDIT = {"name": "CoVoST 2", "credit": "The translation from CoVoST 2 (Wang, Wu, Pino, 2020), CC0; the "
                 "sentence from Mozilla Common Voice, CC0", "link": "https://github.com/facebookresearch/covost",
                 "licence": "CC0"}
STORY_CREDIT = {"name": "African Storybook", "credit": "“La torta”, by Ana, translated by Bo; African Storybook "
                "(Global Storybooks), CC BY 3.0", "link": "https://example.org/it/1", "link_other":
                "https://example.org/en/1", "licence": "CC BY 3.0"}
GV_CREDIT = {"name": "Global Voices", "credit": "“Il forno”, by Cy, translated by Di — “The oven”, by Cy, "
             "translated by Ed; Global Voices, CC BY 3.0", "link": "https://it.globalvoices.org/x",
             "link_other": "https://globalvoices.org/x", "licence": "CC BY 3.0"}

# FORNO: three of Tatoeba's (one of them short), two of Global Voices' that score
# better (middling length, common words) than Tatoeba's
TATOEBA_FORNO = [("Il forno della nonna è molto vecchio ormai.", "Grandma's oven is very old by now."),
                 ("Mia madre ha messo la torta nel forno caldo.", "My mother put the cake in the hot oven."),
                 ("Il forno è caldo.", "The oven is hot.")]
GV_FORNO = [("Oggi il forno è molto caldo e bello.", "Today the oven is very hot and nice."),
            ("Il forno è nella cucina della casa.", "The oven is in the kitchen of the house.")]


def add_outside(code, gloss, xpairs=(), colls=(), solos=()):
    """The corpus's own tables for the collections from outside Tatoeba, as getcorpus.build fills them:
    `xpairs` [(src, dst, coll, grp, ref, credit dict or None, piv)], `colls` [(key, grp, name, licence, kind,
    credit dict)], `solos` [(src, coll, grp, ref, licence, ana)]."""
    c = sqlite3.connect(corpus.path_for(code, gloss))
    nid = 0
    for src, dst, coll, grp, ref, credit, piv in xpairs:
        nid += 1
        c.execute("INSERT INTO xpair (id, src, dst, coll, grp, ref, credit, piv) VALUES (?,?,?,?,?,?,?,?)",
                  (nid, src, dst, coll, grp, ref, json.dumps(credit) if credit else "", piv))
        c.executemany("INSERT INTO xtok VALUES (?,?)", [(w, nid) for w in corpus.words_of(code, src)])
    for key, grp, name, licence, kind, credit in colls:
        c.execute("INSERT INTO coll (key, grp, name, licence, kind, credit) VALUES (?,?,?,?,?,?)",
                  (key, grp, name, licence, kind, json.dumps(credit) if credit else ""))
    for src, coll, grp, ref, licence, ana in solos:
        sid = c.execute("INSERT INTO solo (src, coll, grp, ref, licence, credit, ana) VALUES (?,?,?,?,?,'',?)",
                        (src, coll, grp, ref, licence, ana)).lastrowid
        c.executemany("INSERT INTO stok VALUES (?,?)", [(w, sid) for w in dict.fromkeys(corpus.words_of(code, src))])
    c.commit()
    c.close()


class Outside(Tree):
    def setUp(self):
        super().setUp()
        # a build never reaches the network
        net = patch("urllib.request.urlopen", side_effect=OSError("no network in this test"))
        net.start()
        self.addCleanup(net.stop)

    def forno(self, gv=GV_FORNO, more=(), tatoeba=TATOEBA_FORNO):
        self.corpus("it", "en", list(tatoeba) + FILLER_IT, solos=[])
        add_outside("it", "en", [(s, d, "globalvoices", 2, "globalvoices:a:%d" % i, GV_CREDIT, 0)
                                 for i, (s, d) in enumerate(gv)] + list(more),
                    [("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                                 "licence": "CC BY 3.0"}),
                     ("covost", 0, "CoVoST 2", "CC0", "pairs", COVOST_CREDIT)])

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)    # (fixes.md 9: its level-1 sentences are long)
    def test_a_later_group_takes_only_the_places_left_open(self):
        # Global Voices' sentences come after Tatoeba's three, the short one too, which a long sentence of a
        # later group would otherwise have pushed out (a 4-word sentence only while the word is short of three)
        self.forno()
        got = self.sents(self.build(), "forno")
        srcs = [s["src"] for s in got]
        self.assertEqual(srcs[:3], [s for s, _d in TATOEBA_FORNO[:2]] + [TATOEBA_FORNO[2][0]], srcs)
        self.assertEqual(sorted(srcs[3:]), sorted(s for s, _d in GV_FORNO), srcs)
        self.assertEqual([json.loads(s["origin"]).get("collection") for s in got[3:]], ["globalvoices"] * 2)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)    # (fixes.md 9: its level-1 sentences are long)
    def test_mizan_where_the_side_learned_is_the_translation_comes_after_global_voices(self):
        # a0.8.4: a Mizan row kept in the translated group (as the fetch keeps Persian-learned rows) takes only a
        # place Tatoeba's and Global Voices' left open, and its exercise names Mizan, its paper and OPUS
        import outside
        from outside import mizan
        credit = outside.origin_fields(mizan.credit())
        self.forno(tatoeba=TATOEBA_FORNO[:1], gv=GV_FORNO[:1],
                   more=[(s, d, "mizan", outside.TRANSLATION_STUDIED, "mizan:%d" % (i + 7), None, 0)
                         for i, (s, d) in enumerate(GV_FORNO[1:] + TATOEBA_FORNO[1:2])])
        add_outside("it", "en", colls=[("mizan", 2, "Mizan", "CC BY 4.0", "pairs", credit)])
        got = self.sents(self.build(), "forno")
        cols = [json.loads(s["origin"]).get("collection") or "tatoeba" for s in got]
        self.assertEqual(cols[:2], ["tatoeba", "globalvoices"], cols)
        self.assertEqual(cols[2:], ["mizan"] * (len(cols) - 2), cols)
        self.assertTrue(cols[2:], "Mizan fills the places left open")
        m = json.loads(got[2]["origin"])
        self.assertEqual(m["group"], outside.TRANSLATION_STUDIED)
        self.assertEqual((m["credit"], m["licence"]), ("Mizan (Kashefi 2018), CC BY 4.0, from OPUS", "CC BY 4.0"))
        sheet = wordgen.origin_of(got[2])
        self.assertIn("Mizan", sheet["says"])
        self.assertNotIn("Tatoeba", sheet["says"])
        self.assertIn("arXiv:1801.02107", sheet.get("cite", "") or json.dumps(sheet))
        self.assertIn("Thanks to OPUS", json.dumps(sheet, ensure_ascii=False))

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    @patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)    # (fixes.md 9: its level-1 sentences are long)
    def test_a_pair_from_outside_names_its_collection_and_its_credit(self):
        self.forno(more=[("Ieri la torta nel forno era buona per tutti.", "Yesterday the cake in the oven was good "
                          "for everyone.", "covost", 0, "covost:it_en:x1", None, 0),
                         ("La nonna apre il forno ogni mattina presto.", "Grandma opens the oven every morning "
                          "early.", "storybooks", 0, "story:7:2.1", STORY_CREDIT, 0)])
        got = {s["ref"]: s for s in self.sents(self.build(), "forno")}
        cv = got["covost:it_en:x1"]
        self.assertEqual(cv["source"], 1)
        o = json.loads(cv["origin"])
        # its own credit is the collection's, kept once in `coll`
        self.assertEqual((o["collection"], o["licence"], o["credit"]), ("covost", "CC0", COVOST_CREDIT["credit"]))
        st = json.loads(got["story:7:2.1"]["origin"])
        self.assertEqual((st["credit"], st["link"], st["link_other"]),
                         (STORY_CREDIT["credit"], STORY_CREDIT["link"], STORY_CREDIT["link_other"]))
        # the ⓘ sheet: CoVoST and Common Voice with CC0, never "written by people on Tatoeba"
        sheet = wordgen.origin_of(cv)
        self.assertIn("CoVoST 2", sheet["says"])
        self.assertNotIn("Tatoeba", sheet["says"])
        self.assertEqual(sheet["licence"], "CC0")
        self.assertIn("Mozilla Common Voice, CC0", sheet["credit"])
        note = wordgen._note(sheet)
        self.assertIn("CoVoST 2 (Wang, Wu, Pino, 2020)", note)
        self.assertNotIn("Tatoeba", note)
        story = wordgen.origin_of(got["story:7:2.1"])
        self.assertEqual((story["link"], story["link_other"]), (STORY_CREDIT["link"], STORY_CREDIT["link_other"]))
        used = wordpack.about("it", "en")["has"]["collections"]
        self.assertEqual(used["covost"]["sentences"], 1)        # sentences, not rows: other words share it
        self.assertGreaterEqual(used["globalvoices"]["sentences"], 1)
        self.assertGreaterEqual(used["covost"]["words"], 1)

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_global_voices_pair_translated_on_both_sides_is_pivoted(self):
        # (a pivoted pair is read for a word its direct ones leave short of three)
        self.forno(gv=[], more=[(GV_FORNO[0][0], GV_FORNO[0][1], "globalvoices", 2, "globalvoices:p:1", GV_CREDIT, 1)],
                   tatoeba=TATOEBA_FORNO[:1])
        got = [s for s in self.sents(self.build(), "forno") if s["ref"] == "globalvoices:p:1"]
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["source"], 4)
        o = json.loads(got[0]["origin"])
        self.assertTrue(o["pivoted"])
        self.assertEqual(o["collection"], "globalvoices")
        sheet = wordgen.origin_of(got[0])
        self.assertIn("third language", sheet["says"])
        self.assertEqual(sheet["link_other"], GV_CREDIT["link_other"])

    def test_the_reading_help_never_shows_one(self):
        self.forno()
        hits = [r["src"] if isinstance(r, dict) else r[0] for r in corpus.look_up("it", "en", "forno", limit=20)]
        self.assertTrue(hits, "Tatoeba's are found")
        for s, _d in GV_FORNO:
            self.assertNotIn(s, hits)

    def test_the_lengths_are_tatoebas_own(self):
        self.corpus("it", "en", TATOEBA_FORNO + FILLER_IT, solos=[])
        self.build()
        before = wordpack.about("it", "en")["lengths"]
        # 300 four-word pairs from outside would pull the range down if they were counted
        add_outside("it", "en", [("Il gatto %d dorme." % i, "The cat %d sleeps." % i, "covost", 0, "covost:x:%d" % i,
                                  None, 0) for i in range(300)],
                    [("covost", 0, "CoVoST 2", "CC0", "pairs", COVOST_CREDIT)])
        self.build()
        self.assertEqual(wordpack.about("it", "en")["lengths"], before)

    def test_a_sentence_with_no_translation_from_common_voice_has_its_collections_credit(self):
        # its row's own credit is '' (the same for all of Common Voice's): the collection's, kept once in `coll`
        self.corpus("it", "en", TATOEBA_FORNO[:1] + FILLER_IT, solos=[])
        self.dictionary("it", [(1, "forno", "noun", "oven", []), (2, "il", "art", "the", []),
                               (3, "di", "prep", "of", ["della"]), (4, "casa", "noun", "house", []),
                               (5, "nuovo", "adj", "new", ["nuova"]), (6, "essere", "verb", "to be", ["è"]),
                               (7, "molto", "adv", "very", []), (8, "grande", "adj", "big", [])])
        add_outside("it", "en", colls=[("commonvoice", 2, "Mozilla Common Voice", "CC0", "solo",
                                        {"name": "Mozilla Common Voice", "credit": "Mozilla Common Voice, CC0",
                                         "link": "https://github.com/common-voice/common-voice", "licence": "CC0"})],
                    solos=[("Il forno della casa nuova è molto grande.", "commonvoice", 2, "commonvoice:it:3",
                            "CC0", "")])
        rows = [s for s in self.sents(self.build(), "forno") if s["ref"] == "commonvoice:it:3"]
        self.assertEqual(len(rows), 1, [s["ref"] for s in self.sents(self.build(), "forno")])
        o = json.loads(rows[0]["origin"])
        self.assertEqual((o["collection"], o["credit"], o["licence"]),
                         ("commonvoice", "Mozilla Common Voice, CC0", "CC0"))
        self.assertIn("Mozilla Common Voice", wordgen.origin_of(rows[0])["says"])


if __name__ == "__main__":
    unittest.main()
