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

from test_wordpack import FA, FILLER_IT, PIANO_FLOOR, PIANO_PLAN, Tree      # noqa: E402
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
HEADER_ROW = {k: k for k in HEADER}
PROOF = json.dumps({"ref": "written:test", "check": "kept", "checker": "claude-opus-5-5"})
KAR_WRITTEN = {"head": "کار", "kind": "word", "parts": "کار", "pos": "NOUN", "meanings": "job ; task",
               "when": "a paid position", "proof": PROOF, "teach": "job",
               "example": json.dumps({"id": "tatoeba:1", "text": KAR[0][0], "trans": KAR[0][1]}, ensure_ascii=False)}


# heads the dictionary has no entry for: a phrase and a word, each in four sentences written for the test
BA = [("او با استفاده از یک چاقو نان را برید.", "He cut the bread using a knife."),
      ("ما با استفاده از نقشه راه خانه را پیدا کردیم.", "We found the way home using a map."),
      ("من با استفاده از این کتاب فارسی یاد گرفتم.", "I learned Persian using this book."),
      ("آنها خانه را با استفاده از چوب ساختند.", "They built the house using wood.")]
GHATAN = [("من قطعا فردا به خانه تو می‌آیم.", "I will certainly come to your house tomorrow."),
          ("او قطعا این کار را فردا تمام می‌کند.", "He will certainly finish this job tomorrow."),
          ("این قطعا بهترین کتاب من در خانه است.", "This is certainly the best book in my house."),
          ("ما قطعا در این شهر بزرگ می‌مانیم.", "We will certainly stay in this big city.")]
BA_WRITTEN = {"head": "با استفاده از", "kind": "phrase", "parts": "با استفاده از", "pos": "ADP",
              "meanings": "using ; by means of", "proof": PROOF, "teach": "using"}
GHATAN_WRITTEN = {"head": "قطعا", "kind": "word", "parts": "قطعا", "pos": "ADV", "meanings": "certainly ; surely",
                  "proof": PROOF, "teach": "certainly"}


class WrittenInThePack(Tree):
    def setUp(self):
        super().setUp()
        # the meanings' rule alone (off by default until its measure passes); the units' rule, on by default, is asked
        # for by name in its own tests
        on = patch.multiple(wordpack, RULE_WRITTEN_SENSES=True, RULE_WRITTEN_UNITS=False)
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
        self.assertTrue(w[0][0].startswith("fa.written-en:"), w[0][0])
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

    def test_a_chinese_word_finds_its_entry_by_either_script(self):
        """The sentences write 網絡, the entry is filed under 网络 and its proof names both (writtensource.other_spellings)."""
        two = json.dumps(dict(json.loads(PROOF), scripts={"traditional": "網絡", "simplified": "网络"}), ensure_ascii=False)
        row = {"head": "网络", "kind": "word", "parts": "网络", "pos": "NOUN", "meanings": "the internet ; online",
               "proof": two, "teach": "the internet"}
        with open(os.path.join(self.dirs["written"], "zh-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("\t".join(HEADER) + "\n" + "\t".join(row.get(k, "") for k in HEADER) + "\n")
        self.dictionary("zh", [(1, "網絡", "noun", "network; net", ["网络"]), (2, "朋友", "noun", "friend", []),
                               (3, "今天", "noun", "today", []), (4, "老師", "noun", "teacher", [])])   # first: it cuts the sentences
        self.corpus("zh", "en", [("他每天晚上都用網絡和朋友說話。", "He talks with his friends on the internet every evening."),
                                 ("我的哥哥想在網絡上買一輛新車。", "My brother wants to buy a new car on the internet."),
                                 ("這個城市的網絡今天非常慢。", "The internet in this city is very slow today."),
                                 ("老師在網絡上找到了這些照片。", "The teacher found these pictures on the internet.")])
        c = self.build("zh", "en", sentence_model=False)
        self.assertEqual([tuple(r) for r in c.execute("SELECT key, head, meaning FROM wentry WHERE key = '網絡'")],
                         [("網絡", "网络", "the internet; online")])

    def test_a_simplified_character_is_its_traditional_word_in_a_pack(self):
        """后 has a page of its own ("queen"), and the sentences mean 後 "after" (lookup.twin_entries)."""
        self.dictionary("zh", [(1, "后", "character", "queen; empress", []), (2, "後", "character", "later; after", []),
                               (3, "朋友", "noun", "friend", []), (4, "今天", "noun", "today", [])])
        self.corpus("zh", "en", [("三年后，他的朋友来了。", "Three years later his friend came."),
                                 ("两天后，我们去看你的朋友。", "Two days later we went to see your friend."),
                                 ("今天下课后我去找朋友。", "Today after class I am going to see a friend."),
                                 ("吃饭后，他们去看电影了。", "After dinner they went to see a film.")])
        c = self.build("zh", "en", sentence_model=False)
        self.assertEqual([r[0] for r in c.execute("SELECT key FROM form WHERE form = '后'")], ["後"])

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
        self.assertEqual({m["trans"]: m.get("written", "")[:14] for m in got["meanings"]}.get("job"), "fa.written-en:")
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

    def test_a_word_s_two_entries_are_both_there_under_the_word_said_once(self):
        # a head asked once more keeps its first entry (tools/written/bands.py --again); both name "job"
        import wordgen
        import wordspage
        self.written([dict(KAR_WRITTEN, batch="fa-b01", rank="9"),
                      dict(KAR_WRITTEN, meanings="job ; affair", when="a matter", batch="fa-b06", rank="9")])
        self.assertEqual(writtensource.dropped("fa", "en"), [])
        c = self.built()
        w = c.execute("SELECT wid, meaning FROM wentry WHERE key = 'کار'").fetchall()
        self.assertEqual((len({r[0] for r in w}), sorted(r[1] for r in w)), (2, ["job; affair", "job; task"]))
        self.assertEqual([r[0] for r in c.execute("SELECT trans FROM wmeaning WHERE key = 'کار'")], ["job"])        # taught once
        self.assertEqual(len(wordgen.entries(c, "کار")["written"]), 2)
        h = wordspage.dictionary_html(wordspage.dictionary_view("fa", "en", "کار", card="job", c=c), "fa", "en", page=True)
        block = h[h.index("data-wd-written>"):]
        self.assertEqual((block.count("data-wd-went>"), block.count('class="wd-dent-word"')), (2, 1))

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

    def test_a_changed_or_removed_file_asks_for_a_rebuild_with_either_rule(self):
        # the pack's stamp is written-use's (has.written digest, wordjobs._written_behind); RULE_WRITTEN_UNITS alone
        # reads the files too, so it is asked as well, and a file taken away is said (lane written-words)
        import wordjobs
        for senses, units in ((True, False), (False, True)):
            with self.subTest(senses=senses, units=units), patch.object(wordpack, "RULE_WRITTEN_SENSES", senses), \
                    patch.object(wordpack, "RULE_WRITTEN_UNITS", units):
                self.written([KAR_WRITTEN])
                self.corpus("fa", "en", KAR + FA)
                self.dictionary("fa", KAR_DICT)
                c = self.build("fa", "en")
                has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
                self.assertEqual(has["written"]["digest"], writtensource.stamp("fa", "en")["digest"])
                c.close()
                self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "")
                self.written([KAR_WRITTEN, dict(KAR_WRITTEN, head="شهر", parts="شهر", meanings="town")])
                st = wordjobs.pack_state("fa", "en")
                self.assertEqual((st["state"], st["action"]), ("behind", "build"), st)
                self.assertEqual(st["why"], "the written entries (an AI model's) were enlarged or changed after the "
                                            "pack was built")
                os.remove(os.path.join(self.dirs["written"], "fa-en.written.tsv"))
                self.assertEqual(wordjobs.pack_state("fa", "en")["why"],
                                 "the written entries (an AI model's) were taken away after the pack was built")

    def test_a_pack_built_with_no_rule_reading_the_files_is_never_behind_for_them(self):
        import wordjobs
        self.written([KAR_WRITTEN])
        c = self.built(rule=False)
        self.assertNotIn("written", json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"]))
        c.close()
        self.written([dict(KAR_WRITTEN, meanings="task")])
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", False), patch.object(wordpack, "RULE_WRITTEN_UNITS", False):
            self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "")

    def shown(self, c, key):
        return {r[0]: (r[1], r[2]) for r in c.execute(
            "SELECT t.shown, m.kind, t.dict_sense FROM meaning m JOIN trans t ON t.key = m.key AND t.trans = m.trans "
            "WHERE m.key = ?", (key,))}

    def units(self, units=True, senses=False):
        self.written([KAR_WRITTEN, BA_WRITTEN, GHATAN_WRITTEN])
        self.corpus("fa", "en", KAR + FA + BA + GHATAN)
        self.dictionary("fa", KAR_DICT)
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", senses), patch.object(wordpack, "RULE_WRITTEN_UNITS", units):
            return self.build("fa", "en")

    def test_a_written_head_the_dictionary_lacks_enters_the_deck_by_the_pack_s_own_door(self):
        c = self.units()
        rows = {r[0]: tuple(r[1:]) for r in c.execute("SELECT key, multi, pos FROM word")}
        self.assertEqual(rows.get("با استفاده از"), (1, "phrase"), rows)      # as the dictionary's expressions enter
        self.assertEqual(rows.get("قطعا"), (0, "adv"), rows)                  # as a headword the sentences write
        for key, want in (("با استفاده از", "using"), ("قطعا", "certainly")):
            got = self.shown(c, key)
            self.assertEqual(got.get(want), ("written", -1), (key, got))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry WHERE key = ?", (key,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM dentry WHERE key = ?", (key,)).fetchone()[0], 0)
            self.assertEqual(len(c.execute("SELECT trans FROM wmeaning WHERE key = ?", (key,)).fetchall()), 1)
            self.assertTrue(c.execute("SELECT COUNT(*) FROM sent WHERE key = ?", (key,)).fetchone()[0] >= 3)
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has["written"]["units"], {"phrase": 1, "word": 1})
        # the rule for units alone leaves a dictionary word's meanings to its dictionary: کار is not taught "job"
        self.assertNotIn("written", {k for k, _d in self.meanings(c, "کار").values()})
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry WHERE key = 'کار'").fetchone()[0], 0)

    def test_the_pages_say_a_written_unit_comes_from_the_written_entries(self):
        import wordspage
        c = self.units()
        v = wordspage.dictionary_view("fa", "en", "قطعا", card="certainly", c=c)
        self.assertEqual((v["entries"], v["word_written"]), ([], True))
        h = wordspage.dictionary_html(v, "fa", "en", page=True)
        self.assertIn("data-wd-dicts-word-written", h)
        self.assertIn("this word comes from the written entries", h)
        self.assertIn("a written entry (AI model) names it", h)
        self.assertIn("data-wd-written", h)
        # a dictionary's word says nothing of the kind
        v = wordspage.dictionary_view("fa", "en", "کار", c=c)
        self.assertFalse(v["word_written"])
        self.assertNotIn("data-wd-dicts-word-written", wordspage.dictionary_html(v, "fa", "en", page=True))

    def test_a_written_unit_has_a_meaning_to_show_also_where_no_sentence_says_one(self):
        # its translations never say the entry's meaning: a dictionary's word would show its gloss, and so does this
        dst = ["He cut the bread, a knife in hand.", "The map took us home.", "This book taught me Persian.",
               "Their house is all wood."]
        self.written([KAR_WRITTEN, BA_WRITTEN])
        self.corpus("fa", "en", KAR + FA + [(a, d) for (a, _b), d in zip(BA, dst)])
        self.dictionary("fa", KAR_DICT)
        with patch.object(wordpack, "RULE_WRITTEN_UNITS", True), patch.object(wordpack, "RULE_WRITTEN_SENSES", False):
            c = self.build("fa", "en")
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key = 'با استفاده از'").fetchone()[0], "using")
        self.assertEqual(c.execute("SELECT COUNT(*) FROM sent WHERE key = 'با استفاده از'").fetchone()[0], 4)

    def test_a_rare_written_unit_is_not_dropped_after_taking_a_word_s_sentences(self):
        # two sentences, neither saying the entry's meaning: the unit is found in both, so its pieces are no longer
        # asked there; dropped for having no meaning it left them with neither (لغو lost its 18 sentences to لغو شدن)
        self.written([KAR_WRITTEN, BA_WRITTEN])
        self.corpus("fa", "en", KAR + FA + [(BA[0][0], "He cut the bread, a knife in hand."),
                                            (BA[1][0], "The map took us home.")])
        self.dictionary("fa", KAR_DICT)
        with patch.object(wordpack, "RULE_WRITTEN_UNITS", True), patch.object(wordpack, "RULE_WRITTEN_SENSES", False):
            c = self.build("fa", "en")
        self.assertEqual([tuple(r) for r in c.execute("SELECT gloss, nsent FROM word WHERE key = 'با استفاده از'")],
                         [("using", 2)])

    def test_a_pack_just_built_is_never_behind_for_its_file_also_without_a_dictionary(self):
        import wordjobs
        self.written([KAR_WRITTEN, BA_WRITTEN])
        self.corpus("fa", "en", KAR + FA + BA)
        with patch.object(wordpack, "RULE_WRITTEN_UNITS", True), patch.object(wordpack, "RULE_WRITTEN_SENSES", False):
            self.build("fa", "en").close()
            self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "")

    def test_the_kinds_that_enter_are_data(self):
        with patch.object(wordpack, "WRITTEN_UNIT_KINDS", frozenset(("phrase",))):
            c = self.units()
        self.assertIsNotNone(c.execute("SELECT 1 FROM word WHERE key = 'با استفاده از'").fetchone())
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key = 'قطعا'").fetchone())
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has["written"]["units"], {"phrase": 1})

    def test_a_written_word_that_is_a_dictionary_s_form_stays_the_dictionary_s(self):
        # (b): قطعا is listed as a form of the dictionary's قطع: it is that entry's, never a written unit
        self.written([KAR_WRITTEN, BA_WRITTEN, GHATAN_WRITTEN])
        self.corpus("fa", "en", KAR + FA + BA + GHATAN)
        self.dictionary("fa", KAR_DICT + [(60, "قطع", "noun", "cutting; severance", ["قطعا"])])
        with patch.object(wordpack, "RULE_WRITTEN_UNITS", True), patch.object(wordpack, "RULE_WRITTEN_SENSES", False):
            c = self.build("fa", "en")
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has["written"]["units"], {"phrase": 1})
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry WHERE key = 'قطعا'").fetchone()[0], 0)

    def test_a_deck_of_older_rules_is_behind_for_the_written_rules_only_where_a_rebuild_would_change_it(self):
        import wordjobs
        self.written([KAR_WRITTEN])
        self.corpus("fa", "en", KAR + FA)
        self.dictionary("fa", KAR_DICT)
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", False):
            c = self.build("fa", "en")
        c.close()
        p = wordpack.path_for("fa", "en")
        w = sqlite3.connect(p)
        w.execute("UPDATE meta SET value = '6' WHERE key = 'rules'")    # as a0.8.6 built it
        w.execute("DELETE FROM meta WHERE key = 'made_of'")
        w.commit()
        w.close()
        # (rules 8, a0.8.8, are another matter, asked in tests/test_words_function_words.py: off here)
        eight = patch.object(wordpack, "RULE_SPOKEN_NAMED", False)
        eight.start()
        self.addCleanup(eight.stop)
        off = patch.multiple(wordpack, RULE_WRITTEN_SENSES=False, RULE_WRITTEN_UNITS=False)
        with off:
            self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "", "both rules off: nothing new")
        with patch.multiple(wordpack, RULE_WRITTEN_SENSES=False, RULE_WRITTEN_UNITS=True):
            self.assertIn("before Parseh read the written entries", wordjobs.pack_state("fa", "en")["why"])
            # a French deck, no written file for its pair: nothing new, the rule on or off
            self.assertEqual(wordpack.rules_lacked({"rules": "6", "lang": "fr", "gloss": "en"}), "")
            self.assertEqual(wordpack.rules_lacked({"rules": "5", "lang": "fr", "gloss": "en"}),
                             "it was built " + wordpack.RULES_LACKED[6])

    def test_a_file_that_comes_after_the_pack_asks_for_a_rebuild_under_the_rule_for_units(self):
        import wordjobs
        self.corpus("fa", "en", KAR + FA)
        self.dictionary("fa", KAR_DICT)
        with patch.multiple(wordpack, RULE_WRITTEN_SENSES=False, RULE_WRITTEN_UNITS=True):
            self.build("fa", "en").close()
            self.assertEqual(wordjobs.pack_state("fa", "en")["why"], "")
            self.written([KAR_WRITTEN])
            self.assertEqual(wordjobs.pack_state("fa", "en")["why"],
                             "written entries (an AI model's) came with Parseh after the pack was built")

    def test_with_the_rule_for_units_off_no_written_head_enters(self):
        c = self.units(units=False)
        for key in ("با استفاده از", "قطعا"):
            self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key = ?", (key,)).fetchone(), key)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM wentry").fetchone()[0], 0)

    def test_both_rules_on_together(self):
        c = self.units(senses=True)
        self.assertEqual(self.meanings(c, "کار").get("job"), ("written", -1))
        self.assertEqual(self.shown(c, "قطعا").get("certainly"), ("written", -1))

    def test_the_pack_has_rules_seven(self):
        self.assertGreaterEqual(wordpack.PACK_RULES, 7)
        self.assertIn(7, wordpack.RULES_LACKED)


def written_row(head, kind, pos, meanings, **proof):
    return {"head": head, "kind": kind, "parts": head, "pos": pos, "meanings": meanings, "teach": meanings.split(" ; ")[0],
            "proof": json.dumps(dict(json.loads(PROOF), **proof), ensure_ascii=False)}


class WrittenWithoutSpaces(Tree):
    """a0.8.11, RULE_WRITTEN_PHRASES: in a language written without spaces a written head of several words is found in the
    sentence by the builder, on the boundaries of the sentence's own cut; the collection and its cut stay as they are."""

    ZH = [("这个房间里没有人。", "There is nobody in this room."),
          ("昨天没有人去学校。", "Nobody went to school yesterday."),
          ("没有人喜欢他的房间。", "Nobody likes his room."),
          ("今天没有人在学校吃饭。", "Nobody eats at school today."),
          ("我今天没有书和朋友。", "I do not have a book or a friend today."),
          ("他在学校没有朋友。", "He does not have a friend at school."),
          ("我们今天没有书。", "We do not have a book today."),
          ("那个人是我的朋友。", "That person is my friend."),
          ("这个人喜欢书。", "This person likes books."),
          ("他是好人。", "He is a good person.")]
    # 没有人民币: the letters of 没有人 with the cut's 人民币 "renminbi" across its end
    ACROSS = [("我今天没有人民币。", "I have no renminbi today."), ("他没有人民币。", "He has no renminbi.")]
    ZH_DICT = [(i, h, p, s, []) for i, (h, p, s) in enumerate((
        ("没有", "verb", "to not have; there is not"), ("人", "noun", "person"), ("人民币", "noun", "renminbi"),
        ("房间", "noun", "room"), ("学校", "noun", "school"), ("喜欢", "verb", "to like"), ("今天", "noun", "today"),
        ("昨天", "noun", "yesterday"), ("朋友", "noun", "friend"), ("书", "noun", "book"), ("吃饭", "verb", "to eat"),
        ("这个", "pron", "this"), ("那个", "pron", "that"), ("我们", "pron", "we")), 1)]
    JA = [("彼は嘘をつく。", "He tells a lie."), ("友達は毎日嘘をつく。", "My friend tells a lie every day."),
          ("子供は先生に嘘をつく。", "The child tells a lie to the teacher."), ("彼女も時々嘘をつく。", "She tells a lie too sometimes."),
          ("それは嘘だ。", "That is a lie."), ("先生は嘘が嫌いだ。", "The teacher hates a lie."), ("彼の話は嘘だ。", "His story is a lie.")]
    JA_DICT = [(i, h, p, s, []) for i, (h, p, s) in enumerate((
        ("嘘", "noun", "lie"), ("つく", "verb", "to attach"), ("を", "particle", "object marker"), ("友達", "noun", "friend"),
        ("毎日", "noun", "every day"), ("子供", "noun", "child"), ("先生", "noun", "teacher"), ("彼女", "pron", "she"),
        ("時々", "adv", "sometimes"), ("嫌い", "adj", "hated"), ("話", "noun", "story"), ("彼", "pron", "he")), 1)]

    def pack(self, code, rows, entries, written, on=True):
        shutil.copy(SHIPPED_RECORD, os.path.join(self.dirs["written"], "source.json"))
        with open(os.path.join(self.dirs["written"], code + "-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("\n".join("\t".join(r.get(k, "") for k in HEADER) for r in [HEADER_ROW] + written) + "\n")
        self.dictionary(code, entries)          # first: it cuts the sentences
        self.corpus(code, "en", rows)
        with patch.object(wordpack, "RULE_WRITTEN_PHRASES", on):
            return self.build(code, "en", sentence_model=False)

    def said(self, c, key):
        return {r[0] for r in c.execute("SELECT src FROM sent WHERE key = ?", (key,))}

    def found(self, c, key, rows):
        """Three sentences at least (the pack's own choice among them), all of them from `rows`."""
        got = self.said(c, key)
        self.assertGreaterEqual(len(got), 3, got)
        self.assertLessEqual(got, {s for s, _d in rows})

    def test_a_chinese_phrase_becomes_a_word_with_its_meaning_earned(self):
        c = self.pack("zh", self.ZH, self.ZH_DICT, [written_row("没有人", "phrase", "PRON", "nobody ; no one")])
        w = c.execute("SELECT gloss, pos, nsent FROM word WHERE key = '没有人'").fetchone()
        self.assertEqual(w and tuple(w)[:2], ("nobody", "phrase"))
        self.found(c, "没有人", self.ZH[:4])
        self.assertEqual([tuple(r) for r in c.execute("SELECT DISTINCT substr(src, at + 1, len), trans FROM sent "
                                                      "WHERE key = '没有人'")], [("没有人", "nobodi")])
        self.assertEqual(json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])["written"]["units"],
                         {"phrase": 1})

    def test_the_words_inside_it_keep_their_sentences_and_cards(self):
        def cards(c):
            return {k: (self.said(c, k), c.execute("SELECT gloss, level FROM word WHERE key = ?", (k,)).fetchone()[:])
                    for k in ("没有", "人")}
        row = [written_row("没有人", "phrase", "PRON", "nobody ; no one")]
        without = cards(self.pack("zh", self.ZH, self.ZH_DICT, row, on=False))
        for f in os.listdir(self.dirs["corpus"]) + os.listdir(self.dirs["dict"]):
            for d in ("corpus", "dict"):
                if os.path.isfile(os.path.join(self.dirs[d], f)):
                    os.remove(os.path.join(self.dirs[d], f))
        with_it = self.pack("zh", self.ZH, self.ZH_DICT, row)
        self.found(with_it, "没有人", self.ZH[:4])
        self.assertEqual(cards(with_it), without)
        self.assertTrue(all(len(said) >= 3 for said, _w in without.values()), without)

    def test_letters_across_another_word_s_edge_are_not_the_phrase(self):
        c = self.pack("zh", self.ZH + self.ACROSS, self.ZH_DICT,
                      [written_row("没有人", "phrase", "PRON", "nobody ; no one")])
        self.found(c, "没有人", self.ZH[:4])

    def test_a_phrase_written_in_the_other_script_is_the_same_word(self):
        rows = [(s.replace("没", "沒"), d) for s, d in self.ZH]
        entries = [(i, h.replace("没", "沒"), p, s, f) for i, h, p, s, f in self.ZH_DICT]
        c = self.pack("zh", rows, entries, [written_row("没有人", "phrase", "PRON", "nobody ; no one",
                                                        scripts={"traditional": "沒有人", "simplified": "没有人"})])
        got = c.execute("SELECT w.head, w.gloss, w.nsent FROM form f JOIN word w ON w.key = f.key "
                        "WHERE f.form = '沒有人'").fetchone()
        self.assertEqual(got and tuple(got)[:2], ("没有人", "nobody"))
        self.assertGreaterEqual(got[2], 3)

    def test_a_japanese_phrase_of_three_words(self):
        c = self.pack("ja", self.JA, self.JA_DICT, [written_row("嘘をつく", "phrase", "VERB", "to tell a lie")])
        w = c.execute("SELECT gloss, pos, nsent FROM word WHERE key = '嘘をつく'").fetchone()
        self.assertEqual(w and tuple(w)[:2], ("to tell a lie", "phrase"))
        self.found(c, "嘘をつく", self.JA[:4])
        self.assertGreaterEqual(len(self.said(c, "嘘")), 3)

    def test_with_the_rule_off_no_phrase_enters(self):
        c = self.pack("zh", self.ZH, self.ZH_DICT, [written_row("没有人", "phrase", "PRON", "nobody ; no one")], on=False)
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key = '没有人'").fetchone())


class ALanguageWithoutAFileToday(WrittenInThePack):
    """Italian has no written file today: a made-up one is taken by the same code; none, and the pack is as with the
    rule off (only its rules number differs)."""

    def it_written(self, rows):
        with open(os.path.join(self.dirs["written"], "it-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("\t".join(HEADER) + "\n")
            for r in rows:
                fh.write("\t".join(r.get(k, "") for k in HEADER) + "\n")

    def build_it(self, rule=True):
        self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
        self.dictionary("it", [(1, "piano", "noun", "floor (of a building)", [])])
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", rule):
            return self.build("it", "en")

    def test_a_made_up_file_is_taken(self):
        self.it_written([{"head": "piano", "kind": "word", "parts": "piano", "pos": "NOUN", "meanings": "plan ; scheme",
                          "proof": PROOF, "rank": "1", "batch": "it-b01"}])
        c = self.build_it()
        got = self.meanings(c, "piano")
        self.assertEqual(got.get("plan"), ("written", -1), got)
        self.assertEqual(json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])["written"]["rows"], 1)

    def test_no_file_the_same_pack_as_the_rule_off(self):
        def content(c):
            return (sorted(tuple(r) for r in c.execute("SELECT key, trans, shown, n, dict_sense FROM trans")),
                    sorted(tuple(r) for r in c.execute("SELECT key, src, trans FROM sent")),
                    sorted(tuple(r) for r in c.execute("SELECT key, trans, kind FROM meaning")))
        off = content(self.build_it(rule=False))
        on = self.build_it(rule=True)
        self.assertEqual(content(on), off)
        self.assertNotIn("written", json.loads(dict(on.execute("SELECT key, value FROM meta"))["has"]))


if __name__ == "__main__":
    unittest.main()
