# SPDX-License-Identifier: GPL-3.0-or-later
"""The written database in a Words pack, for every language (a0.8.7, lane written-words).

    python3 -m unittest tests.test_written_languages

One mechanism, no language named in the code: a language gains the written meanings by its file alone.
- THE REAL FILES of Arabic, Turkish, Hindi and Japanese (data/written/<code>-en.written.tsv, copied whole into the
  tree): a small build of sentences written for the test, where the dictionary lacks the meaning a real entry gives.
- A LANGUAGE WITH NO FILE: its pack is the same with the rule on and off, table by table and row by row; the meta
  differs only by `written_file`, which records that there was none (so a file that comes later asks for a rebuild).
- A MADE-UP FILE for German and Chinese, which ship none: the same build gains the meaning from the file alone.
Built in a temporary tree (tests/test_wordpack.py's Tree): nothing downloaded, no real corpus read.
"""
import json
import os
import shutil
import unittest
from unittest.mock import patch

from test_wordpack import Tree           # noqa: E402
import wordpack                          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(os.path.dirname(HERE), "data", "written")
HEADER = ["head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach",
          "example", "rank", "batch"]
PROOF = json.dumps({"ref": "written:test", "check": "kept", "checker": "claude-opus-5-5"})

# (language, head, the dictionary's line for it (without the written meaning), the other words' entries,
#  sentences written for the test whose translations say the written meaning, the meaning looked for)
REAL = {
    "ar": ("مسار", "course; orbit", [],
           [("مشينا على مسار طويل في الجبل أمس.", "We walked on a long trail in the mountain yesterday."),
            ("هذا مسار جميل للمشي في الغابة.", "This is a beautiful trail for walking in the forest."),
            ("تبع الأطفال مسار النهر حتى القرية.", "The children followed the river trail to the village."),
            ("فقدنا مسار العودة في الظلام الليلة.", "We lost the trail back in the dark tonight.")], "trail"),
    "tr": ("başka", "other; different", [],
           [("Başka bir şey ister misin bugün?", "Do you want anything else today?"),
            ("Burada başka kimse yok, sadece biz varız.", "There is nobody else here, only us."),
            ("Başka ne yapmamız gerekiyor şimdi, anne?", "What else do we need to do now, mum?"),
            ("Başka nereye gitmek istersin bu akşam?", "Where else would you like to go this evening?")], "else"),
    "hi": ("निरपराध", "blameless", [],
           [("वह आदमी निरपराध था और उसे छोड़ दिया गया।", "That man was innocent and he was released."),
            ("अदालत ने कहा कि लड़का निरपराध है।", "The court said that the boy is innocent."),
            ("मैं निरपराध हूँ, मैंने कुछ नहीं किया।", "I am innocent, I did nothing."),
            ("पुलिस ने एक निरपराध औरत को पकड़ लिया।", "The police caught an innocent woman.")], "innocent"),
    "ja": ("隣", "neighbour", [("私", "pron", "I"), ("の", "particle", "of"), ("に", "particle", "at"),
                               ("犬", "noun", "dog"), ("が", "particle", "subject marker"),
                               ("います", "verb", "to be"), ("駅", "noun", "station"), ("店", "noun", "shop"),
                               ("あります", "verb", "to be"), ("彼", "pron", "he"), ("は", "particle", "topic marker"),
                               ("座ります", "verb", "to sit"), ("学校", "noun", "school"), ("公園", "noun", "park")],
           [("私の隣に犬がいます。", "There is a dog next to me."),
            ("駅の隣に店があります。", "There is a shop next to the station."),
            ("彼は私の隣に座ります。", "He sits next to me."),
            ("学校の隣に公園があります。", "There is a park next to the school.")], "next"),
}
# languages that ship no file: a file made up for the test, a word whose dictionary lacks the meaning
MADE_UP = {
    "de": ("toll", "ADJ", "mad; crazy", "great ; terrific", [],
           [("Das Essen war heute wirklich toll, danke.", "The food was really great today, thanks."),
            ("Der Film gestern Abend war einfach toll.", "The film last night was simply great."),
            ("Ich finde deine Idee wirklich toll, Anna.", "I think your idea is really great, Anna."),
            ("Das Wetter am Wochenende war toll und warm.", "The weather at the weekend was great and warm.")],
           "great"),
    "zh": ("走", "VERB", "to walk", "to leave ; to go away",
           [("他", "pron", "he"), ("說", "verb", "to say"), ("要", "verb", "to want"), ("了", "particle", "(done)"),
            ("我", "pron", "I"), ("明天", "noun", "tomorrow"), ("就", "adv", "then"), ("她", "pron", "she"),
            ("你", "pron", "you"), ("什麼時候", "pron", "when"), ("現在", "noun", "now"), ("必須", "verb", "must")],
           [("他說他要走了。", "He said he had to leave."),
            ("我明天就走。", "I leave tomorrow."),
            ("你什麼時候走？", "When do you leave?"),
            ("我現在必須走。", "I must leave now.")], "leave"),
}


class EveryLanguage(Tree):
    def setUp(self):
        super().setUp()
        shutil.copy(os.path.join(SHIPPED, "source.json"), os.path.join(self.dirs["written"], "source.json"))

    def lay(self, code, head, line, others, rows):
        entries = [(1, head, "noun", line, [])] + [(i, h, p, s, []) for i, (h, p, s) in enumerate(others, 2)]
        self.dictionary(code, entries)
        self.corpus(code, "en", rows)

    def written(self, c, key):
        return {t["shown"] or t["trans"]: t["kind"] for t in c.execute(
            "SELECT m.trans, m.kind, t.shown FROM meaning m JOIN trans t ON t.key = m.key AND t.trans = m.trans "
            "WHERE m.key = ?", (key,))}

    def built(self, code, rule):
        with patch.object(wordpack, "RULE_WRITTEN_SENSES", rule):
            return self.build(code, "en")

    def earned(self, code, head, want):
        c = self.built(code, True)
        key = c.execute("SELECT key FROM word WHERE head = ? OR key = ?", (head, head)).fetchone()
        self.assertIsNotNone(key, "%s: %s is a word of the pack" % (code, head))
        got = self.written(c, key[0])
        self.assertTrue(any(k == "written" and want in t for t, k in got.items()), (code, head, got))
        self.assertTrue(c.execute("SELECT COUNT(*) FROM wmeaning WHERE key = ?", key).fetchone()[0], (code, got))
        self.assertTrue(json.loads(dict(c.execute("SELECT key, value FROM meta"))["written_file"])["stamp"])
        c.close()
        c = self.built(code, False)
        self.assertNotIn("written", self.written(c, key[0]).values(), (code, "the rule off"))
        c.close()

    def test_the_real_files_give_their_meanings_in_a_small_build(self):
        for code, (head, line, others, rows, want) in sorted(REAL.items()):
            with self.subTest(code=code):
                shutil.copy(os.path.join(SHIPPED, "%s-en.written.tsv" % code), self.dirs["written"])
                self.lay(code, head, line, others, rows)
                self.earned(code, head, want)

    def test_a_made_up_file_alone_gives_a_language_the_feature(self):
        for code, (head, pos, line, meanings, others, rows, want) in sorted(MADE_UP.items()):
            with self.subTest(code=code):
                self.assertFalse(os.path.isfile(os.path.join(SHIPPED, "%s-en.written.tsv" % code)), "ships none")
                r = {"head": head, "kind": "word", "parts": head, "pos": pos, "meanings": meanings, "proof": PROOF,
                     "teach": meanings.split(";")[0].strip()}
                with open(os.path.join(self.dirs["written"], "%s-en.written.tsv" % code), "w",
                          encoding="utf-8") as fh:
                    fh.write("\t".join(HEADER) + "\n" + "\t".join(r.get(k, "") for k in HEADER) + "\n")
                self.lay(code, head, line, others, rows)
                self.earned(code, head, want)

    def test_a_language_with_no_file_builds_the_same_pack_with_and_without_the_rule(self):
        code, (head, _pos, line, _m, others, rows, _w) = "de", MADE_UP["de"]
        self.lay(code, head, line, others, rows)

        def dump(c):
            meta = dict(c.execute("SELECT key, value FROM meta"))
            tables = [n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
            rows_ = {t: sorted(repr(tuple(r)) for r in c.execute("SELECT * FROM %s" % t)) for t in tables if t != "meta"}
            return meta, rows_
        off_meta, off = dump(self.built(code, False))
        on_meta, on = dump(self.built(code, True))
        self.assertEqual(on, off)
        self.assertEqual(json.loads(on_meta.pop("written_file")), {"file": "", "stamp": ""})
        self.assertNotIn("written_file", off_meta)
        self.assertEqual(on_meta, off_meta)


if __name__ == "__main__":
    unittest.main()
