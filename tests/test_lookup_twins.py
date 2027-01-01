# SPDX-License-Identifier: GPL-3.0-or-later
"""A simplified character reaches its traditional word (a0.8.11, lane db-zh; lib/lookup.py RULE_ZH_TWINS).

Wiktionary keeps its Chinese under the traditional characters and points a simplified one at them only where its own page
says nothing else: 后, whose page says "queen", never led to 後 "after", and 仅 led to 奴 "slave".  The dictionary here is
made in the test, with the rows the real one has."""
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

import glosslexicon                                             # noqa: E402
import lookup                                                   # noqa: E402
import words                                                    # noqa: E402

S = "Simplified-Chinese"
# (id, headword, romanisation, part of speech, senses, [(form, note)])
ENTRIES = [
    (1, "后", "hòu", "character", "king; ruler\nqueen; empress", []),
    (2, "後", "hòu", "character", "behind; rear\nlater; after", []),
    (3, "里", "lǐ", "character", "li (a unit of distance)", []),
    (4, "裡", "lǐ", "character", "in; inside", []),
    (5, "奴", "nú", "character", "slave", [("仅", "another spelling")]),
    (6, "僅", "jǐn", "character", "only; merely", []),
    (7, "家", "jiā", "character", "home; family", []),
    (8, "傢", "jiā", "character", "stubborn", []),
    (9, "干", "gān", "character", "to concern\na shield", []),
    (10, "乾", "gān", "character", "dry\nclean\nempty", []),
    (11, "幹", "gàn", "character", "to do", []),
    (12, "鹽", "yán", "character", "salt", [("盐", S)]),
    (13, "鹽", "yàn", "character", "to salt\nto pickle\nto covet", []),
    (14, "時間", "shíjiān", "noun", "time", [("时间", S)]),
    (15, "這隻", "zhè zhī", "phrase", "this one", []),
    (16, "不過", "bùguò", "conj", "but", [("不过", S)]),
    (17, "皇后", "huánghòu", "noun", "empress", []),
    (18, "说", "shuō", "character", "to say", []),
    (19, "說", "shuō", "character", "to say; to speak", []),
    (20, "面包", "miànbāo", "noun", "face", []),
    (21, "麵包", "miànbāo", "noun", "bread", [("面包", S)]),
    (22, "天干", "tiāngān", "noun", "heavenly stem", []),
    (23, "天乾", "tiāngān", "noun", "drought", []),
]


class Tree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="twins-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.make("zh")

    def make(self, code):
        c = lookup.create(lookup.path_for(code))
        for i, head, roman, pos, sense, forms in ENTRIES:
            c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)", (i, head, roman, pos, sense))
            c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)",
                          [(head, i, "")] + [(f, i, n) for f, n in forms])
        c.commit()
        c.close()

    def heads(self, text, code="zh"):
        return {w["word"]: [h["headword"] for h in w["hits"]] for w in lookup.look_up(code, text)["words"]}


class TheTap(Tree):
    def test_both_readings_and_the_common_word_first(self):
        self.assertEqual(self.heads("后"), {"后": ["後", "后"]})
        self.assertEqual(self.heads("里"), {"里": ["裡", "里"]})
        self.assertEqual(self.heads("干"), {"干": ["乾", "幹", "干"]})

    def test_a_character_whose_own_page_is_the_common_word_keeps_it_first(self):
        self.assertEqual(self.heads("家"), {"家": ["家", "傢"]})

    def test_a_whole_word_has_an_order_of_its_own(self):
        self.assertEqual(self.heads("面包"), {"面包": ["麵包", "面包"]})
        self.assertEqual(self.heads("天干"), {"天干": ["天干", "天乾"]})      # 干 reads 乾 first, the word does not

    def test_two_listed_characters_side_by_side_are_no_listed_word(self):
        first = lookup._twin_first("zh")
        pair = lookup.rules("zh")["twin_first"][:2]
        self.assertTrue(pair[0] in first and pair[1] in first and pair not in first)

    def test_the_hit_says_the_spelling_of_the_text(self):
        h = lookup.look_up("zh", "后")["words"][0]["hits"][0]
        self.assertEqual((h["spelled"], h["note"], h["translit"]), ("后", S, "hòu"))

    def test_a_character_with_no_page_reaches_its_word_before_another_s(self):
        self.assertEqual(self.heads("仅"), {"仅": ["僅", "奴"]})

    def test_the_page_the_rows_name_stays_first_among_one_word_s(self):
        hits = lookup.look_up("zh", "盐")["words"][0]["hits"]
        self.assertEqual([h["translit"] for h in hits], ["yán", "yàn"])

    def test_a_traditional_text_keeps_the_character_it_writes_first(self):
        self.assertEqual(self.heads("后說")["后"], ["后", "後"])
        self.assertEqual(self.heads("后说")["后"], ["後", "后"])

    def test_the_sentence_says_the_script_where_the_tapped_word_cannot(self):
        r = lookup.in_context("zh", lookup.look_up("zh", "后"), "后", "后說時間不過如此")
        self.assertEqual([h["headword"] for h in r["words"][0]["hits"]], ["后", "後"])
        r = lookup.in_context("zh", lookup.look_up("zh", "后"), "后", "后说时间不过如此")
        self.assertEqual([h["headword"] for h in r["words"][0]["hits"]], ["後", "后"])

    def test_a_mixed_word_turns_only_what_no_traditional_text_writes(self):
        self.assertEqual(self.heads("時间"), {"時间": ["時間"]})
        self.assertNotIn("這只", self.heads("這只不過"))

    def test_the_corpus_does_not_undo_the_order(self):
        import corpus
        with patch.object(corpus, "any_for", lambda code: "en"), \
                patch.object(corpus, "counts", lambda code, gloss, need: {"后": 500}):
            self.assertEqual(self.heads("后"), {"后": ["後", "后"]})

    def test_japanese_is_read_as_before(self):
        self.make("ja")
        self.assertEqual(self.heads("后", "ja"), {"后": ["后"]})


class TheOtherReaders(Tree):
    def test_headwords_known_and_part_of_speech(self):
        self.assertEqual([h["headword"] for h in lookup.headwords("zh", "后")], ["後", "后"])
        self.assertEqual([h["headword"] for h in lookup.headwords("zh", "家")], ["家", "傢"])
        self.assertTrue(lookup.known("zh", "干"))
        self.assertEqual(lookup.pos_of("zh", "这只"), ["phrase"])
        self.assertEqual(lookup.pos_weights("zh", "这只"), [("phrase", 1)])

    def test_the_glosser_s_lexicon_reads_the_traditional_page_first(self):
        self.assertEqual([e[1] for e in glosslexicon._bilingual_entries("zh", "后")], ["後", "后"])
        self.assertEqual([e[1] for e in glosslexicon._bilingual_entries("zh", "仅")], ["僅", "奴"])
        self.assertEqual([e[1] for e in glosslexicon._bilingual_entries("zh", "後")], ["後"])

    def test_the_sounds_follow(self):
        import glossing
        import glosssound
        self.assertEqual(lookup.sounds_of("zh", ["仅"])["仅"]["sound"], "jǐn")
        self.assertEqual(lookup.page_sounds("zh", "干"), ["gān", "gàn", "gān"])
        self.assertEqual(glosssound._reading_rows("zh", "仅"), ["jǐn"])
        self.assertEqual(glossing._head_sound("zh", "仅", 6), "jǐn")

    def test_the_other_look_up_reads_it_too(self):
        import lookupboth
        with lookupboth.asked("zh", "new"), lookupboth.panel():
            self.assertEqual(self.heads("后"), {"后": ["後", "后"]})
            self.assertEqual(self.heads("家"), {"家": ["家", "傢"]})

    def test_the_dictionary_page_lists_the_common_word_first(self):
        import dictdoor

        def listed(q):
            g = [g for g in dictdoor.search("zh", q)["groups"] if g["source"] == "zh.bilingual"][0]
            return [(e["headword"], e["via"]) for e in g["entries"]]
        self.assertEqual(listed("后"), [("後", "lemma"), ("后", "")])
        self.assertEqual(listed("家"), [("家", ""), ("傢", "lemma")])
        self.assertEqual(listed("仅"), [("僅", "lemma"), ("奴", "form")])
        self.assertEqual(listed("後"), [("後", "")])
        self.assertEqual(listed("面包"), [("麵包", "lemma"), ("面包", "")])
        with patch.object(lookup, "RULE_ZH_TWINS", False):
            self.assertEqual(listed("后"), [("后", "")])
            self.assertEqual(listed("仅"), [("奴", "form")])

    def test_which_script_a_text_is_in(self):
        for text, want in (("皇后說", True), ("千家說", True), ("后来说", False), ("山上有人", False), ("", False)):
            self.assertIs(words.zh_traditional(text), want, text)

    def test_the_list_is_the_tool_s_and_says_so(self):
        with open(os.path.join(lookup.LANG_DIR, "zh.lookup.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        self.assertIn("tools/langdata/twins.py", d["_twin_first"])
        for ch in "里后种听远":
            self.assertIn(ch, d["twin_first"])
        for ch in "家出玩千只面":
            self.assertNotIn(ch, d["twin_first"])


if __name__ == "__main__":
    unittest.main()
