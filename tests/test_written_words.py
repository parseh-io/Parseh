# SPDX-License-Identifier: GPL-3.0-or-later
"""The written database in a Words pack (a0.8.7, lane written-use; lib/wordpack.py RULE_WRITTEN_SENSES, rules 7).

    python3 -m unittest tests.test_written_words

A written entry (an AI model's, checked: lib/writtensource.py) is a candidate meaning beside the dictionary's lines,
earned by the same rule as theirs.  A meaning it names is stored as the sentences' (trans dict_sense -1, what an older
Parseh shows as "not in the dictionary"), as kind "written" in `meaning`, its entry whole in `wentry` and the link in
`wmeaning`; the word's gloss stays the dictionary's.  Built in a temporary tree (tests/test_wordpack.py's Tree), the
written file the tree's own: nothing downloaded, no real corpus or shipped file read.
"""
import json
import os
import shutil
import sqlite3
import unittest
from unittest.mock import patch

from test_wordpack import FA, Tree      # noqa: E402
import wordpack                          # noqa: E402
import writtensource                     # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED_RECORD = os.path.join(os.path.dirname(HERE), "data", "written", "source.json")

# کار: "work" in the dictionary; its sentences say "job", which only the written entry names
KAR = [("من یک کار خوب در این شهر پیدا کردم.", "I found a good job in this city."),
       ("او کار خودش را دیروز از دست داد.", "He lost his job yesterday."),
       ("این کار برای من خیلی سخت و طولانی است.", "This job is very hard and long for me."),
       ("برادرم دنبال یک کار تازه در تهران است.", "My brother is looking for a new job in Tehran."),
       ("ما امروز خیلی کار در خانه داریم.", "We have a lot of work at home today."),
       ("کار کردن در باغ برای او خوب است.", "Working in the garden is good for him."),
       ("کار امروز را به فردا نینداز، دوست من.", "Do not put off today's work until tomorrow, my friend.")]
KAR_DICT = [(50, "کار", "noun", "work; labour", []),
            (51, "شهر", "noun", "city", []),
            (52, "خانه", "noun", "house; home", [])]
HEADER = ["head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach",
          "example", "rank", "batch"]
PROOF = json.dumps({"ref": "written:test", "check": "kept", "checker": "claude-opus-5-5"})
KAR_WRITTEN = {"head": "کار", "kind": "word", "parts": "کار", "pos": "NOUN", "meanings": "job ; task",
               "when": "a paid position", "proof": PROOF, "teach": "job",
               "example": json.dumps({"id": "tatoeba:1", "text": KAR[0][0], "trans": KAR[0][1]}, ensure_ascii=False)}


class WrittenInThePack(Tree):
    def setUp(self):
        super().setUp()
        on = patch.object(wordpack, "RULE_WRITTEN_SENSES", True)     # off by default until its measure passes
        on.start()
        self.addCleanup(on.stop)
        shutil.copy(SHIPPED_RECORD, os.path.join(self.dirs["written"], "source.json"))

    def written(self, rows):
        with open(os.path.join(self.dirs["written"], "fa-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("\t".join(HEADER) + "\n")
            for r in rows:
                fh.write("\t".join(r.get(k, "") for k in HEADER) + "\n")

    def built(self, rule=True):
        self.corpus("fa", "en", KAR + FA)
        self.dictionary("fa", KAR_DICT)
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", rule):
            return self.build("fa", "en")

    def meanings(self, c, key):
        return {r[0]: (r[1], r[2]) for r in c.execute(
            "SELECT m.trans, m.kind, t.dict_sense FROM meaning m JOIN trans t ON t.key = m.key AND t.trans = m.trans "
            "WHERE m.key = ?", (key,))}

    def test_a_meaning_only_the_written_entry_names_is_earned_and_credited_as_written(self):
        self.written([KAR_WRITTEN])
        c = self.built()
        got = self.meanings(c, "کار")
        self.assertIn("job", got, got)
        self.assertEqual(got["job"], ("written", -1))          # never a dictionary line's
        self.assertNotEqual(got.get("work", ("",))[0], "written")
        self.assertEqual([tuple(r) for r in c.execute("SELECT key, trans FROM wmeaning")], [("کار", "job")])
        w = c.execute("SELECT wid, head, pos, meaning, note, example FROM wentry WHERE key = 'کار'").fetchall()
        self.assertEqual(len(w), 1)
        self.assertTrue(w[0][0].startswith("fa.written:"), w[0][0])
        self.assertEqual(tuple(w[0][1:5]), ("کار", "noun", "job; task", "a paid position"))
        self.assertEqual(json.loads(w[0][5])["text"], KAR[0][0])
        # the gloss stays the dictionary's
        gloss = c.execute("SELECT gloss FROM word WHERE key = 'کار'").fetchone()[0]
        self.assertTrue(gloss.startswith("work"), gloss)
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has["written"]["entries"], 1)
        self.assertEqual(has["written"]["source"], writtensource.record()["name"])

    def test_with_the_rule_off_the_pack_has_no_written_meaning(self):
        self.written([KAR_WRITTEN])
        c = self.built(rule=False)
        self.assertNotIn("written", {k for k, _d in self.meanings(c, "کار").values()})
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry").fetchone()[0], 0)
        self.assertNotIn("written", json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"]))

    def test_without_a_file_the_pack_is_as_before(self):
        c = self.built()
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry").fetchone()[0], 0)
        self.assertNotIn("written", {k for k, _d in self.meanings(c, "کار").values()})

    def test_a_meaning_the_dictionary_names_stays_the_dictionary_s(self):
        # the dictionary has both meanings, on two lines; the written entry puts them on one: what find makes of the
        # dictionary's lines must not change (a fa-en draw: قانون "law; rule" lost the dictionary's "rule")
        self.written([dict(KAR_WRITTEN, meanings="work ; job")])
        self.corpus("fa", "en", KAR + FA)
        self.dictionary("fa", [(50, "کار", "noun", "work\njob", [])] + KAR_DICT[1:])
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", False):
            c = self.build("fa", "en")
        before = self.meanings(c, "کار")
        c.close()
        c = self.build("fa", "en")
        self.assertEqual(self.meanings(c, "کار"), before)
        self.assertTrue(before)
        self.assertNotIn("written", {k for k, _d in before.values()})
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wmeaning").fetchone()[0], 0)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry").fetchone()[0], 1)

    def test_a_meaning_no_sentence_says_is_not_taught(self):
        self.written([dict(KAR_WRITTEN, meanings="occupation ; employment")])
        c = self.built()
        got = self.meanings(c, "کار")
        self.assertNotIn("occupation", got)
        self.assertNotIn("employment", got)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wmeaning").fetchone()[0], 0)
        # the entry is still kept whole, to be shown credited
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry").fetchone()[0], 1)

    def test_the_words_pages_show_it_apart_and_credited(self):
        import wordgen
        import wordspage
        self.written([KAR_WRITTEN])
        c = self.built()
        got = wordgen.entries(c, "کار")
        self.assertEqual([w["meaning"] for w in got["written"]], ["job; task"])
        self.assertEqual({m["trans"]: m.get("written", "")[:11] for m in got["meanings"]}.get("job"), "fa.written:")
        v = wordspage.dictionary_view("fa", "en", "کار", card="job", c=c)
        self.assertEqual([(w["meaning"], w["mark"]) for w in v["written"]], [("job; task", "this")])
        self.assertEqual([x["written"] for x in v["notin"] if x["shown"] == "job"], [True])
        # never among the dictionary's lines
        self.assertNotIn("job; task", [x["t"] for e in v["entries"] for x in e["lines"]])
        h = wordspage.dictionary_html(v, "fa", "en", page=True)
        self.assertIn("data-wd-written", h)
        self.assertIn("Written entries (AI model) &mdash; not a published dictionary", h)
        self.assertIn("a written entry (AI model) names it", h)
        self.assertIn("GPL-3.0-or-later (part of Parseh)", h)
        self.assertIn("Not a published dictionary", h)
        # the dictionary's own entries come before the written block
        self.assertLess(h.index("data-wd-dent="), h.index("data-wd-written"))

    def test_an_older_pack_shows_no_written_block(self):
        import wordgen
        import wordspage
        self.written([KAR_WRITTEN])
        c = sqlite3.connect(":memory:")                       # the pack opens read-only: its copy, as before a0.8.7
        self.addCleanup(c.close)
        self.built().backup(c)
        c.execute("DROP TABLE wentry")
        c.execute("DROP TABLE wmeaning")
        self.assertEqual(wordgen.entries(c, "کار")["written"], [])
        v = wordspage.dictionary_view("fa", "en", "کار", c=c)
        self.assertNotIn("data-wd-written", wordspage.dictionary_html(v, "fa", "en", page=True))

    def test_the_pack_knows_its_written_file_and_a_changed_file_asks_for_a_rebuild(self):
        import wordjobs
        self.written([KAR_WRITTEN])
        c = self.built()
        meta = dict(c.execute("SELECT key, value FROM meta"))
        had = json.loads(meta["written_file"])
        self.assertEqual(had, wordpack.written_stamp("fa"))
        self.assertEqual((had["file"], len(had["stamp"])), ("fa-en.written.tsv", 16))
        c.close()
        st = wordjobs.pack_state("fa", "en")
        self.assertEqual((st["state"], st["why"]), ("current", ""), st)
        self.written([KAR_WRITTEN, dict(KAR_WRITTEN, head="شهر", parts="شهر", meanings="town")])
        st = wordjobs.pack_state("fa", "en")
        self.assertEqual((st["state"], st["action"]), ("behind", "build"), st)
        self.assertEqual(st["why"], "the entries written by an AI model changed after the pack was built")
        os.remove(os.path.join(self.dirs["written"], "fa-en.written.tsv"))
        self.assertEqual(wordjobs.pack_state("fa", "en")["why"],
                         "the entries written by an AI model were taken away after the pack was built")

    def test_a_file_that_comes_after_the_pack_asks_for_a_rebuild(self):
        import wordjobs
        self.built().close()                                  # no file yet: the language had none
        self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "")
        self.written([KAR_WRITTEN])
        self.assertEqual(wordjobs.pack_state("fa", "en")["why"],
                         "entries written by an AI model were added after the pack was built")

    def test_a_pack_built_with_no_rule_reading_the_files_records_none_and_says_nothing(self):
        import wordjobs
        self.written([KAR_WRITTEN])
        c = self.built(rule=False)
        self.assertNotIn("written_file", dict(c.execute("SELECT key, value FROM meta")))
        c.close()
        self.written([dict(KAR_WRITTEN, meanings="task")])
        self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "")

    def test_the_pack_says_rules_seven(self):
        self.assertEqual(wordpack.PACK_RULES, 7)
        self.assertIn(7, wordpack.RULES_LACKED)


if __name__ == "__main__":
    unittest.main()
