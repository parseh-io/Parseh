#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSLITERATION LINE IN HINDI, CHINESE AND JAPANESE (a0.8.5, the seven points: the other languages,
TODOs/PROMPT-a0.8.5-seven-line-hi-zh-ja.md), and the "or" crash of every language.

Stand-in dictionaries: no test reads a real pack or the network."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import lookup                                                    # noqa: E402
import wordgen                                                   # noqa: E402
import wordsound                                                 # noqa: E402
from test_words_transliteration import Tmp, dictionary           # noqa: E402


class SoundOr(Tmp):
    """0. A word whose sound is "or" (Hindi ओर "side") lost the WHOLE sentence's line: the sound was split as the
    English "or" between two alternatives, nothing was left, and max() of nothing failed."""

    def test_choose_keeps_a_sound_that_is_or(self):
        self.assertEqual(wordsound.choose([{"sound": "or", "entry": 1}], code="hi")["sound"], "or")
        self.assertEqual(wordsound.choose([{"sound": "or", "entry": 1}, {"sound": "or", "entry": 2}],
                                          code="fa")["sound"], "or")
        # two sounds written as one are still split (the dictionary's "nah or neh")
        self.assertEqual(wordsound.choose([{"sound": "nah or neh", "entry": 1}], code="fa")["sound"], "nah")

    def test_hindi_line_with_or(self):
        dictionary(lookup.path_for("hi"), [("ओर", "or", "noun", "side", []), ("मेरी", "merī", "pron", "my", []),
                                           ("देखा", "dekhā", "verb", "saw", [])])
        self.assertEqual(wordgen.sentence_reading("hi", "मेरी ओर देखा")["translit"], "merī or dekhā")

    def test_persian_line_with_or(self):
        dictionary(lookup.path_for("fa"), [("اُر", "or", "noun", "a stand-in word said or", []),
                                           ("این", "in", "det", "this", []), ("کار", "kār", "noun", "work", [])])
        self.assertEqual(wordgen.sentence_reading("fa", "این اُر کار")["translit"], "in or kār")


def hi_dictionary(path, entries):
    """A Hindi dictionary: entries = [(headword, translit, ipa, pos, sense, [(form, note, roman)])]."""
    c = lookup.create(path)
    for i, (head, tr, ipa, pos, sense, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, ipa, pos, sense) VALUES (?,?,?,?,?,?)",
                  (i, head, tr, ipa, pos, sense))
        for form, note, roman in [(head, "", "")] + list(forms):
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


HI = [("ने", "ne", "", "postp", "by", []), ("देखा", "dekhā", "", "verb", "saw", []),
      ("ख़तम", "xatam", "", "adj", "finished", []), ("हो", "ho", "", "verb", "be", []),
      ("गया", "gayā", "", "verb", "went", []), ("नहीं", "nahīṁ", "", "adv", "not", []),
      ("जल्द", "jald", "", "adv", "soon", []), ("से", "se", "", "postp", "from", []),
      ("में", "meṁ", "", "postp", "in", []), ("इंतज़ार", "intzār", "/ɪn.t̪ə.zɑːɾ/", "noun", "waiting", []),
      ("कृपया", "kripayā", "/kɾɪp.jɑː/", "adv", "please", []),
      ("बहन", "bahan", "/bə.ɦən/", "noun", "sister", [("बहनें", "direct plural", "bahaneṁ")]),
      ("सड़क", "saṛak", "/sə.ɽək/", "noun", "road", []), ("गरीब", "garīb", "", "adj", "poor", []),
      ("आई", "āyī", "", "verb", "came", []), ("लिए", "lie", "", "postp", "for", []),
      ("नियम", "niyam", "", "noun", "rule", []), ("वह", "vah", "/ʋəɦ/", "pron", "he, that", []),
      ("यह", "yah", "/jəɦ/", "pron", "this", []), ("विज्ञान", "vijñān", "", "noun", "science", []),
      ("पहला", "pahlā", "", "adj", "first", []), ("शहर", "śahar", "", "noun", "city", []),
      ("कहा", "kahā", "", "verb", "said", []), ("है", "hai", "", "verb", "is", [])]


class Hindi(Tmp):
    """A. Hindi (hi.md): a word the dictionary lacks was "…" although Devanagari spells its sound."""

    def setUp(self):
        super().setUp()
        hi_dictionary(lookup.path_for("hi"), HI)

    def line(self, text):
        return wordgen.sentence_reading("hi", text)

    def test_a1_an_unknown_word_is_read_by_its_letters_as_a_guess(self):
        said = self.line("टॉम ने देखा")
        self.assertEqual(said["translit"], "ṭŏm ne dekhā")
        w = said["translit_words"][0]
        self.assertTrue(w.get("guess"))
        self.assertEqual(w.get("said"), wordsound.HOW_SAID[wordsound.HOW_LETTERS])
        self.assertFalse(said["translit_words"][1].get("guess"))

    def test_a1_figures_and_latin_letters_as_written(self):
        self.assertEqual(self.line("१७६३ में")["translit"], "1763 meṁ")
        self.assertEqual(self.line("A ने देखा")["translit"], "A ne dekhā")

    def test_a1_the_letters_agree_with_the_dictionary(self):
        """The reading by letters against the line's own sounds of 120 words of the investigation's 2,000 sentences
        (hi.md: 98.3 per cent of the 11,999 words the line reads), spelling-only differences folded."""
        import re
        import translit

        def fold(s):
            s = re.sub("([aāiīuūeo])y(?=[iīe])", r"\1", s)
            return s.replace("-", "")
        pairs = [x.split("=") for x in SAMPLE.split()]
        same = sum(1 for word, snd in pairs if fold(translit.hi_letters(word)) == fold(snd))
        self.assertGreaterEqual(same, 112, [(w, s, translit.hi_letters(w)) for w, s in pairs
                                            if fold(translit.hi_letters(w)) != fold(s)])

    def test_a1_the_rule(self):
        import translit
        for word, snd in (("कमल", "kamal"), ("समझना", "samajhnā"), ("मंत्र", "mantra"), ("न", "na"),
                          ("मेकअप", "mekap"), ("ठंडा", "ṭhaṇḍā"), ("हिंदी", "hindī"), ("दुःख", "duḥkh"),
                          ("ज़िरी", "zirī"), ("ऑफ़िस", "ŏfis"), ("कम्प्यूटर", "kampyūṭar"),
                          ("काॅफी", "kŏphī")):
            self.assertEqual(translit.hi_letters(word), snd, word)

    def test_a2_the_table_s_endings_in_the_line_s_notation(self):
        self.assertEqual(self.line("गरीबों")["translit"], "garīboṁ")

    def test_a2_the_glide_one_way(self):
        self.assertEqual(self.line("आई")["translit"], "āī")
        self.assertEqual(self.line("लिए")["translit"], "liye")              # the dictionary's lie, said liye

    def test_a3_spoken(self):
        said = self.line("वह यह विज्ञान पहला शहर कहा")
        self.assertEqual(said["translit"], "vah yah vijñān pahlā śahar kahā")
        self.assertEqual(said["translit_spoken"], "vo ye vigyān pehlā śehar kahā")

    def test_a4_the_ipa_decides_a_schwa(self):
        self.assertEqual(self.line("इंतज़ार कृपया")["translit"], "intazār kripyā")
        self.assertEqual(self.line("बहन")["translit"], "bahan")

    def test_a4_an_inflected_form_drops_the_stem_s_schwa(self):
        self.assertEqual(self.line("बहनें")["translit"], "bahneṁ")           # the dictionary's own row
        self.assertEqual(self.line("सड़कें")["translit"], "saṛkeṁ")          # the table of affix sounds
        self.assertEqual(self.line("नियमों")["translit"], "niyamoṁ")         # never after the glide

    def test_a5_spelling_folds(self):
        said = self.line("खतम हो गया")                 # the nuqta left out: said as the dictionary says it
        self.assertEqual(said["translit"], "xatam ho gayā")
        self.assertFalse(said["translit_words"][0].get("guess"))
        self.assertEqual(self.line("नहीँ")["translit"], "nahīṁ")             # candrabindu for the anusvara
        self.assertEqual(self.line("जल्द-से-जल्द")["translit"], "jald-se-jald")


SAMPLE = """पास=pās शोर=śor बेवक़ूफ़ी=bevaqūfī प्रदेश=pradeś कक्षा=kakśā स्पेनी=spenī बजाई=bajāyī भला=bhalā लगाऊँगा=lagāūṅgā गर्भवती=garbhvatī लेती=letī जायेगा=jāyegā कम=kam हिंदू=hindū बदल=badal वह=vah ऑस्ट्रेलिया=ŏsṭreliyā सा=sā अधिकार=adhikār जहाज़=jahāz मदद=madad होने=hone यादें=yādeṁ रखना=rakhnā जल्दबाज़ी=jaldbāzī अमरीकी=amrīkī ख़राब=xarāb सत्तर=sattar अच्छाई=acchāī उसका=uskā करते=karte अध्यापक=adhyāpak दूध=dūdh जूते=jūte घुसते=ghuste रहेगा=rahegā पैसा=paisā केला=kelā चले=cale अनहोनी=anhonī धीरे=dhīre पहनना=pahannā शराब=śarāb मुझे=mujhe था=thā सुन=sun हे=he कोशिश=kośiś सम्मानित=sammānit थोड़ी=thoṛī पहचाना=pahcānā प्रारम्भिक=prārambhik जापानी=jāpānī आने=āne पीना=pīnā वर्ष=varś हादसे=hādse जीता=jītā सीखी=sīkhī होकर=hokar पत्र=patra बनाया=banāyā रेल=rel गुड=guḍ स्वाधीनता=svādhīntā काली=kālī घुन=ghun कुत्ते=kutte पवित्र=pavitra घनिष्ठ=ghaniśṭh करेगी=karegī सितारे=sitāre सालगिरह=sālgirah मुझसे=mujhse इसके=iske झंडे=jhaṇḍe मंगल=maṅgal प्रक्रिया=prakriyā गर्म=garm मौत=maut बिल=bil ठंड=ṭhaṇḍ इतालवी=itālvī भूखे=bhūkhe आऊँगा=āūṅgā करोगी=karogī चढ़ेगा=caṛhegā आते=āte जाने=jāne किला=qilā निर्माण=nirmāṇ बेटा=beṭā प्रधान=pradhān महत्त्वपूर्ण=mahattvapūrṇ झगड़ा=jhagṛā उल्टी=ulṭī लम्बी=lambī आएगी=āyegī शिक्षा=śikśā तलाश=talāś लगभग=lagbhag तुम्हारे=tumhāre मैं=maiṁ कायदे=kāyde आ=ā माहौल=māhaul प्याला=pyālā लेते=lete कहती=kahtī की=kī सीख=sīkh फ़ोन=fon हमेशा=hameśā खराब=kharāb काट=kāṭ कहो=kaho उड़ता=uṛtā बनाना=banānā टोपी=ṭopī मसीह=masīh"""


if __name__ == "__main__":
    unittest.main()


def _zh_ok():
    import words
    return words.available("zh")


@unittest.skipUnless(_zh_ok(), "spacy-pkuseg and pypinyin are not installed")
class Chinese(Tmp):
    """B. Chinese (zh-ja.md): a wrong sound in 9 % of sentences, 27 % with the missing neutral tones."""

    def line(self, text):
        return wordgen.sentence_reading("zh", text)["translit"]

    def test_z1_a_lone_character_by_its_neighbours(self):
        self.assertIn("wǒ děi shuō", self.line("我得说这事。"))
        self.assertIn("zǒu de bù tài", self.line("这块手表走得不太准啊。"))
        self.assertIn("láoláo de zhuāzhù", self.line("他牢牢地抓住了她的手臂。"))
        self.assertIn("nà zhī gǒu", self.line("他在抚摸那只狗。"))
        self.assertIn("yǒu cháng ěr", self.line("兔子有长耳朵和短尾巴。"))
        self.assertIn("néng jiāo wǒ", self.line("你能教我英语吗？"))
        self.assertIn("dānxīn zhe", self.line("我们担心着爷爷和奶奶。"))
        self.assertIn("zài dìshang", self.line("书在地上。").replace("dìshàng", "dìshang"))
        self.assertIn("mǎi le zhī gǒu", self.line("昨日我伯伯买了只狗。"))
        self.assertIn("bèi cháng", self.line("這條隧道是那條的兩倍長。"))
        self.assertIn("kěyǐ wèi tā", self.line("她可以为她女儿感到自豪。"))
        self.assertIn("dāngxuǎn wéi", self.line("她當選為委員會主席。"))
        self.assertIn("zhǐ xiǎng", self.line("我只想说。"))
        # the reader: a character's own rule never inside a word (教授 jiàoshòu, 基督教), the twin cut keeps 隻
        self.assertIn("jiàoshòu", self.line("他是教授。"))
        self.assertIn("jīdūjiào", self.line("他信基督教。"))
        self.assertIn("zhī hǎo", self.line("這支鉛筆比那隻好。"))         # not zhǐhǎo "had to"
        self.assertIn("tán", self.line("她彈鋼琴。"))
        self.assertIn("jiěde kāi", self.line("這個鞋帶打成死結，不容易解得開。"))
        self.assertIn("zháojí", self.line("他很著急。"))
        self.assertIn("wùrènwéi", self.line("他誤認為我是老師。").replace(" ", ""))
        self.assertIn("shì zhī", self.line("是隻螢火蟲。"))

    def test_z2_latin_words_and_figures_as_written(self):
        self.assertEqual(self.line("Tom在和Mary打牌。"), "Tom zài hé Mary dǎpái.")
        self.assertEqual(self.line("我有３个。"), "wǒ yǒu 3 gè.")
        self.assertIn("1990 nián", self.line("我是在1990年出生的。"))
        self.assertIn("èr líng èr", self.line("二〇二五年。"))
        self.assertTrue(self.line("ＪＡＬ００２很好。").startswith("JAL002"))

    def test_z3_erhua_as_a_final_r(self):
        self.assertIn("nǎr le", self.line("你是不是碰巧知道我把钥匙放哪儿了？"))
        self.assertIn("qù nàr", self.line("你决定我们去不去那兒。"))
        self.assertIn("yīhuìr", self.line("等一会儿。"))
        self.assertIn("nǚ'ér", self.line("她是我的女儿。"))          # a 儿 that is a syllable

    def test_z4_traditional_through_its_twin(self):
        self.assertIn("shuìjiào", self.line("我能在這裡睡覺嗎？"))
        self.assertIn("rènwéi", self.line("你認為他是故意犯錯?"))
        self.assertIn("yīnyuè", self.line("不管是文學、音樂、都是。"))
        self.assertIn("názhe", self.line("他總是隨手拿著一本字典。"))
        self.assertIn("tāmen wèi", self.line("他們為自己買些東西。"))   # cut as its twin: 他们|为, not 他|們為
        said = wordgen.sentence_reading("zh", "我能在這裡睡覺嗎？")
        self.assertEqual("".join(w["t"] for w in said["translit_words"]).count("睡"), 0)
        import words
        self.assertEqual([w for w, _r in words.propose("我能在這裡睡覺嗎？", "zh")][3:5], ["這裡", "睡覺"])

    def test_z4_a_character_whose_twin_reads_otherwise_is_read_as_written(self):
        import words
        self.assertEqual(words.zh_twin("頭髮"), "头发")
        self.assertFalse(words._zh_same_sound("髮"))                 # 发 fā/fà: 髮 is fà
        self.assertIn("fà", self.line("髮"))
        self.assertIn("tóufa", self.line("她的頭髮很長。"))           # the twin's phrase: 头发, its neutral tone

    def test_z5_neutral_tones_the_shipped_list(self):
        self.assertIn("péngyou", self.line("我最好的朋友现在住在澳洲。"))
        self.assertIn("péngyoumen", self.line("朋友们好。"))
        self.assertIn("mǎi dōngxi", self.line("我在帮人在网上买东西。"))
        self.assertIn("yéye hé nǎinai", self.line("我们担心着爷爷和奶奶。"))
        self.assertIn("gàosu", self.line("告訴他我生病了。"))           # traditional, by its twin
        said = wordgen.sentence_reading("zh", "我们担心着爷爷和奶奶。")
        self.assertIn("nǎinai", said["translit_spoken"] or said["translit"])   # a neutral syllable takes no tone change

    def test_z5_neutral_tones_from_the_dictionary(self):
        self.assertIn("lǎobǎn", self.line("他是老板。"))
        dictionary(lookup.path_for("zh"), [("老板", "lǎobǎn", "noun", "boss", []),
                                           ("东边儿", "dōngbianr", "noun", "east side", []),
                                           ("伙计", "huǒji", "noun", "fellow", []),
                                           ("伙计", "huǒjì", "noun", "partner", [])])
        said = wordgen.sentence_reading("zh", "他是我的伙计。")
        self.assertIn("huǒji", said["translit"])
        w = [x for x in said["translit_words"] if x["t"].startswith("huǒji")][0]
        self.assertEqual([a["sound"] for a in w.get("alts") or ()], ["huǒjì"])
        self.assertIn("lǎobǎn", self.line("他是老板。"))              # the dictionary's own tones: nothing made neutral


class ChineseTable(unittest.TestCase):
    """B4: the character table Parseh ships, its source pinned and its licence beside it and on the licences page."""

    def test_the_table_its_pin_and_its_licence(self):
        import json
        import notices
        lib = os.path.join(os.path.dirname(HERE), "lib")
        with open(os.path.join(lib, "lang", "zh.simplified.json"), encoding="utf-8") as f:
            doc = json.load(f)
        self.assertIn("ver.1.4.2", doc["_source"])
        self.assertIn("d5e960a8f60aa62fb252f48a23a577acb242f3f0", doc["_source"])
        self.assertIn("737c21c66f55a419dd6956cb3089476cdefc5a36877452631617696df1e5d925", doc["_source"])
        self.assertGreater(len(doc["chars"]), 3000)
        self.assertEqual(doc["chars"]["們"], "们")
        with open(os.path.join(lib, "lang", "zh.simplified.OPENCC-LICENSE.txt"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Apache License", text)
        self.assertIn("END OF TERMS AND CONDITIONS", text)
        page = notices.carried()
        self.assertIn("OpenCC", page)
        self.assertIn("lib/lang/zh.simplified.OPENCC-LICENSE.txt", page)
        with open(os.path.join(os.path.dirname(HERE), "html-guide", "markdown", "reference", "licences.md"),
                  encoding="utf-8") as f:
            self.assertIn("lib/lang/zh.simplified.json", f.read())


def _ja_ok():
    import words
    return words.available("ja")


@unittest.skipUnless(_ja_ok(), "SudachiPy is not installed")
class Japanese(Tmp):
    """C. Japanese (zh-ja.md): a wrong sound in 5 % of sentences, misleading or unread 13 %."""

    def kana(self, text):
        return wordgen.sentence_reading("ja", text)["reading"]

    def test_j1_readings(self):
        self.assertIn("なんじ に", self.kana("何時にチェックインすればいいですか。"))
        self.assertIn("なに を", self.kana("何をしているの。"))
        self.assertIn("なに が", self.kana("トムとメアリーは何が違うでしょう？"))
        self.assertIn("なに も", self.kana("実は、今朝から何も食べてないのです。"))
        self.assertIn("なん の", self.kana("何の本ですか。"))             # なん kept before の
        self.assertIn("にほん で", self.kana("日本で安い漢字の辞書があれば、買います。"))
        self.assertIn("にほんかい", self.kana("移住者は大陸から日本海を渡ってきた。"))
        self.assertIn("この はこ を", self.kana("この箱を持ち上げていただけますか。"))
        self.assertIn("あした", self.kana("ドアの塗装は明日だよ。"))
        self.assertIn("いちれつ", self.kana("タクシーが駅前で一列になっていた。"))
        self.assertIn("まるいちにち", self.kana("たまにまる一日ぼけっとしていても別に悪い事じゃない。"))
        self.assertIn("いった ん", self.kana("駅まで最短ルートで行ったんだ。"))
        self.assertIn("おこなった", self.kana("調査を行った。"))           # 行う after を
        self.assertIn("ニューヨークゆき", self.kana("ニューヨーク行きの便。"))

    def test_j2_katakana_stays_katakana(self):
        self.assertIn("スペインご", self.kana("娘はスペイン語の先生をしています。"))
        self.assertIn("ホワイトし", self.kana("ホワイト氏は彼らを助けた。"))
        self.assertIn("ビルくん", self.kana("ビル君、ここに来なさい。"))
        self.assertIn("チェックイン", self.kana("何時にチェックインすればいいですか。"))   # a katakana word as written

    def test_j3_numbers_and_counters(self):
        for text, said in (("三人", "さんにん"), ("一個", "いっこ"), ("９月", "くがつ"), ("２つ", "ふたつ"),
                           ("四人", "よにん"), ("二日", "ふつか"), ("一本", "いっぽん"), ("一杯", "いっぱい"),
                           ("十月", "じゅうがつ"), ("１箱", "ひとはこ"), ("三百五十円", "さんびゃくごじゅうえん"),
                           ("二十一人", "にじゅういちにん"), ("二十日", "はつか"), ("１０分", "じゅっぷん"),
                           ("六本", "ろっぽん"), ("三匹", "さんびき"), ("2024年", "にせんにじゅうよねん")):
            self.assertIn(said, self.kana("それは%sです。" % text), text)
        self.assertIn("ごがつ とおか", self.kana("５月１０日の便。"))
        self.assertIn("ごがつ ついたち", self.kana("五月一日に会おう。"))
        self.assertIn("やくさんびゃくだい", self.kana("年間約300台もの車を売る。"))
        self.assertIn("だいさん", self.kana("第三章を読む。"))
        # the reader: 30日, 十分, a numeral before a word that is no counter, 14 with よ
        self.assertIn("さんじゅうにち", self.kana("３０日に会う。"))
        self.assertIn("じゅうぶん の", self.kana("十分の一だ。"))
        self.assertIn("いっきょく", self.kana("一曲歌った。"))
        self.assertIn("ふたとおり", self.kana("二通りに解釈できる。"))
        self.assertIn("ろくねんめ", self.kana("６年目で戦争した。"))
        self.assertNotIn("いち ばん", self.kana("一晩中起きていた。"))
        for text, said in (("十四人", "じゅうよにん"), ("十四時", "じゅうよじ"), ("十四日", "じゅうよっか")):
            self.assertIn(said, self.kana("それは%sです。" % text), text)
        self.assertIn("十", "".join(w for w, _r in __import__("words").propose("十", "ja")))
        self.assertIn("００２", self.kana("ＪＡＬ００２便。"))               # a code of figures stays as written
        import words
        self.assertEqual(words.ja_counted(14, words.rules("ja")["counters"]["日"]), "じゅうよっか")
        self.assertEqual(words.ja_counted(800, words.rules("ja")["counters"]["本"]), "はっぴゃくほん")
        self.assertIsNone(words.ja_counted(11, words.rules("ja")["counters"]["つ"]))

    def test_j3_the_cut_still_rejoins_the_text(self):
        import words
        for text in ("５月１０日の便。", "一本の木と四人と二日。", "２ つ の 道"):
            got = words.propose(text, "ja")                  # [] where the words do not rejoin the text
            self.assertTrue(got, text)
            self.assertEqual("".join(w for w, _r in got), text.replace(" ", ""))
        self.assertNotIn("２つ", [w for w, _r in words.propose("２ つ の 道", "ja")])   # never across a space


class LineView(unittest.TestCase):
    """The page part: a line whose only mark is a guess (Hindi read by its letters, no other reading) is still sent
    to the page word by word, so the guess is drawn (it was None: the plain line, the guess unseen)."""

    def test_a_guess_alone_is_drawn(self):
        said = {"translit": "merā kampyūṭar", "translit_spoken": "",
                "translit_words": [{"t": "merā"}, {"t": "kampyūṭar", "how": "letters", "guess": "read by its letters"}]}
        got = wordgen.line_view(said)
        self.assertIsNotNone(got)
        self.assertEqual(got["translit"]["words"][1]["guess"], "read by its letters")

    def test_a_plain_line_stays_plain(self):
        self.assertIsNone(wordgen.line_view({"translit": "merā dost", "translit_words": [{"t": "merā"}, {"t": "dost"}]}))
