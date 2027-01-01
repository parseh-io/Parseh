# SPDX-License-Identifier: GPL-3.0-or-later
"""Units before words, and the endings named (a0.8.7, workstream D: lib/glossunits.py, lib/glossendings.py).

    python3 -m unittest tests.test_glossunits

Each on a small dictionary made for the test (tests/test_wordpack.py make_dict) and no analyzer: the dictionary level
of the brief's section 4, which must work alone.  The analyzer's level is driven on the shelf (the hand-over); one
test holds the Turkish parse chosen by UDPipe's reading, on records made by hand.
"""
import os
import sqlite3
import shutil
import sys
import tempfile
import json
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
import analyzer                                     # noqa: E402
import glossendings                                 # noqa: E402
import glossunits                                   # noqa: E402
import lookup                                       # noqa: E402
from test_wordpack import make_dict                 # noqa: E402


from installed import needs_analyzer, needs_dictionaries      # noqa: E402  one helper for every suite (tests/installed.py)
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer


FA = [(1, "فکر", "noun", "thought", []),
      (2, "کردن", "verb", "to do", ["میکنم", "نمیکنم", "کرد"]),
      (3, "فکر کردن", "verb", "to think", ["فکر میکنم", "فکر کرد"]),
      (4, "کتاب", "noun", "book", []),
      (5, "را", "particle", "(object)", []),
      (6, "من", "pron", "I", []),
      (7, "گرفتن", "verb", "to take", ["گرفتم", "میگرفتم", "گرفته‌ام"]),
      (8, "آدم", "noun", "person", []),
      (9, "داشتن", "verb", "to have", ["دارن"]),
      (10, "رو داشتن", "verb", "to have the nerve", []),
      (11, "نبودن", "verb", "not to be", ["نیستن"]),
      (12, "ها", "noun", "(plural)", []),
      (13, "هر", "det", "every", []),
      (14, "آمدن", "verb", "to come", ["آمد"]),
      (15, "نشست", "noun", "session", []),
      (16, "نشستن", "verb", "to sit", ["نشست"]),
      (17, "برخاستن", "verb", "to rise", []),
      (18, "این", "det", "this", []),
      (19, "جا", "noun", "place", []),
      (20, "خالی", "adj", "empty", []),
      (21, "بودن", "verb", "to be", ["است"]),
      (22, "خواب", "noun", "sleep", []),
      (23, "خوابیدن", "verb", "to sleep", ["خوابم"]),
      (24, "رفتن", "verb", "to go", ["برد"]),
      (25, "بردن", "verb", "to carry", ["برد"]),
      (26, "خواب رفتن", "verb", "to fall asleep (a limb)", []),
      (27, "خواب بردن", "verb", "to fall asleep", []),
      (28, "کردن", "verb", "to do", ["می‌کرد"]),
      (29, "باز", "adj", "open", []),
      (30, "باز کردن", "verb", "to open", []),
      (31, "داشتن", "verb", "to have", ["داشت", "دارم"]),
      (32, "رفتن", "verb", "to go", ["می‌رفت"]),
      (33, "کتاب", "noun", "book", []),
      (34, "کاتب", "noun", "scribe", ["کتاب"]),
      (35, "خواندن", "verb", "to read", ["می‌خوانم"]),
      (36, "برخ", "noun", "share", []),
      (37, "آمد", "name", "Amed", []),
      (38, "همه", "det", "all", []),
      (39, "دست", "noun", "hand", ["دستش"]),
      (40, "خود", "pron", "self", []),
      (41, "تخم", "noun", "egg", []),
      (42, "مرغ", "noun", "hen", []),
      (43, "تخم مرغ", "noun", "egg (hen's)", []),
      (44, "رفتن", "verb", "to go", ["رفته"]),
      (45, "بودن", "verb", "to be", ["بود", "بودم", "باشد"]),
      (46, "شدن", "verb", "to become", ["شده"]),
      (47, "نوشتن", "verb", "to write", ["نوشته"]),
      (48, "گرفتن", "verb", "to take", ["بگیر"]),
      (49, "منو", "noun", "menu", []),
      (50, "مرا", "pron", "me", ["منو"]),
      (51, "برای", "prep", "for", []),
      (52, "بر", "noun", "side", []),
      (53, "دیدن", "verb", "to see", ["ببین", "دیدم"]),
      (54, "پاییز", "noun", "autumn", []),
      (55, "بتدریج", "adv", "gradually", []),
      (56, "کرم", "noun", "worm", []),
      (57, "زدن", "verb", "to strike", ["زده"]),
      (58, "میان", "noun", "middle", []),
      (59, "در", "prep", "in", []),
      (60, "شهر", "noun", "city", []),
      (61, "هی", "intj", "hey", [])]
IT = [(1, "avere", "verb", "to have", ["ho", "hai"]),
      (2, "bisogno", "noun", "need", []),
      (3, "avere bisogno", "verb", "to need", []),
      (4, "molto", "adv", "very", []),
      (5, "andarsene", "verb", "to go away", ["me ne vàdo"]),
      (6, "essere", "verb", "to be", ["sono"]),
      (7, "i suoi", "noun", "one's family", []),
      (8, "di", "prep", "of", ["dei"]),
      (9, "nuovo", "adj", "new", ["nuovi"]),
      (10, "di nuovo", "adv", "again", []),
      (11, "amico", "noun", "friend", ["amici"]),
      (12, "roma", "noun", "Romani woman", []),
      (13, "Roma", "name", "Rome", []),
      (14, "finito", "adj", "finite", []),
      (15, "finire", "verb", "to finish", ["finito"]),
      (16, "mani", "noun", "manes", []),
      (17, "mano", "noun", "hand", ["mani"]),
      (18, "porta", "noun", "door", []),
      (19, "portare", "verb", "to carry", ["porta"]),
      (20, "la", "article", "the", []),
      (21, "starsi", "verb", "to stay (oneself)", ["mi sto"]),
      (22, "stancare", "verb", "to tire", ["stancando"]),
      (23, "stancarsi", "verb", "to get tired", []),
      (24, "gioco", "noun", "game", []),
      (25, "tavolo", "noun", "table", []),
      (26, "gioco da tavolo", "noun", "board game", []),
      (27, "da", "prep", "from", []),
      (28, "portare a casa", "verb", "to take home", []),
      (29, "casa", "noun", "house", []),
      (30, "a", "prep", "to", []),
      (31, "farlo", "verb", "compound of the infinitive fare with lo", []),
      (32, "fare", "verb", "to do", []),
      (33, "vederla", "verb", "compound of the infinitive vedere with la", []),
      (34, "vedere", "verb", "to see", []),
      (35, "c'è", "verb", "Used other than figuratively or idiomatically: see c', è.", []),
      (36, "esserci", "verb", "to be there", ["c'è"]),
      (37, "fino a", "prep", "up to", []),
      (38, "fino", "prep", "until", []),
      (39, "otto", "num", "eight", []),
      (40, "andandomene", "verb", "compound of andando, the gerund of andare, with me (the conjunctive variant "
                                  "of mi) and ne", []),
      (41, "andare", "verb", "to go", ["andando"])]
TR = [(1, "akıl", "noun", "mind", ["aklına", "aklıma"]),
      (8, "on", "num", "ten", ["ona"]),
      (9, "o", "pron", "he, she, it", ["ona"]),
      (10, "etmek", "verb", "to do", ["ettim"]),
      (11, "teşekkür", "noun", "thanks", []),
      (12, "teşekkür etmek", "verb", "to thank", []),
      (13, "yazmak", "verb", "to write", []),
      (14, "okumak", "verb", "to read", []),
      (15, "kitap", "noun", "book", []),
      (16, "dalmak", "verb", "to dive", []),
      (17, "taş", "noun", "stone", []),
      (18, "öd", "noun", "gall", ["ödü"]),
      (19, "kopmak", "verb", "to snap", ["koptu"]),
      (20, "ödü kopmak", "verb", "to be scared stiff", []),
      (2, "gelmek", "verb", "to come", ["geldi"]),
      (3, "aklına gelmek", "verb", "to occur to", []),
      (4, "ev", "noun", "house", []),
      (5, "çıkmak", "verb", "to go out", ["çıktık"]),
      (6, "eve çıkmak", "verb", "to move in", []),
      (7, "pırıl", "adj", "shining", []),
      (21, "dere", "noun", "creek", []),
      (22, "kenar", "noun", "edge", []),
      (23, "inmek", "verb", "to descend", ["indiler"]),
      (24, "hayvan", "noun", "animal", []),
      (25, "üst", "noun", "top", []),
      (26, "yazın", "adv", "in summer", []),
      (27, "yaz", "noun", "summer", ["yazın"]),
      (28, "gene", "adv", "again", []),
      (29, "gen", "noun", "gene", ["gene"]),
      (30, "gitmek", "verb", "to go", ["gitti"]),
      (31, "göz", "noun", "eye", ["gözü", "gözleri"]),
      (32, "dönmek", "verb", "to turn", ["döndü"]),
      (33, "gözü dönmek", "verb", "to see red", []),
      (34, "ben", "pron", "I", ["bana"]),
      (35, "kitaplık", "noun", "bookcase", []),
      (36, "kırmızı", "adj", "red", []),
      (37, "kapı", "noun", "door", []),
      (38, "kasa", "noun", "safe", []),
      (39, "kasmak", "verb", "to tighten", ["kasa"]),
      (40, "ad", "noun", "name", ["adından"]),
      (41, "adın", "noun", "-", ["adından"])]

HI = [(1, "करना", "verb", "to do", ["करता", "करते", "किया", "करके", "करेगा"]),
      (2, "होना", "verb", "to be", ["हुई", "हो"]),
      (3, "है", "verb", "is", ["हैं"]),
      (4, "था", "verb", "was", ["थी", "थे"]),
      (5, "रहना", "verb", "to stay", ["रहा"]),
      (6, "जाना", "verb", "to go", ["जा", "गया"]),
      (7, "समाप्त", "adj", "finished", []),
      (8, "समाप्त होना", "verb", "to end", []),
      (9, "पुस्तक", "noun", "book", ["पुस्तकें"]),
      (10, "लड़का", "noun", "boy", ["लड़कों"]),
      (11, "मैं", "pron", "I", ["मेरा"]),
      (12, "तुम", "pron", "you", ["तुमने"]),
      (13, "किताब", "noun", "book", []),
      (14, "देना", "verb", "to give", ["दे", "दी"]),
      (15, "केन", "name", "Ken", []),
      (16, "से", "postp", "from", []),
      (17, "काम", "noun", "work", []),
      (18, "जलना", "verb", "to burn (itself)", ["जला"]),
      (19, "जलाना", "verb", "to burn", ["जला"]),
      (20, "सकना", "verb", "can", ["सकता"]),
      (21, "बसना", "verb", "to settle", ["बसे"]),
      (22, "होना", "verb", "to be", ["हुए", "है"]),
      (23, "लेना", "verb", "to take", ["ले", "लिए"]),
      (24, "चाहना", "verb", "to want", ["चाहिए"]),
      (25, "के लिए", "postp", "for", []),
      (26, "के", "postp", "of", []),
      (27, "जाना", "verb", "to go", ["जाएँगे"]),
      (29, "जन्म", "noun", "birth", []),
      (30, "जन्मना", "verb", "to be born", ["जन्म"]),
      (31, "पढ़ना", "verb", "to read", ["पढ़ो"]),
      (32, "लड़का", "noun", "boy", ["लड़के"]),
      (33, "आना", "verb", "to come", ["आए"]),
      (34, "का", "postp", "of", ["की"]),
      (35, "करना", "verb", "to do", ["की"])]
HI_NOTES = {"करता": "direct habitual masculine singular, counterfactual masculine past singular",
            "करते": "habitual masculine oblique singular, habitual masculine plural",
            "किया": "direct masculine perfective singular, indicative masculine perfect singular",
            "करके": "conjunctive", "करेगा": "future indicative masculine third-person singular",
            "हुई": "feminine perfective singular", "रहा": "direct masculine perfective singular",
            "गया": "direct masculine perfective singular", "पुस्तकें": "direct plural, direct, feminine, plural",
            "लड़कों": "oblique plural, masculine, oblique, plural", "मेरा": "genitive, genitive, masculine",
            "मेरी": "genitive, feminine", "तुमने": "ergative", "दी": "feminine perfective singular",
            "सकता": "direct habitual masculine singular", "बसे": "masculine oblique perfective singular",
            "हुए": "masculine oblique perfective singular", "चाहिए": "formal imperative",
            "जाएँगे": "future indicative masculine plural", "लिए": "masculine oblique perfective singular",
            "पढ़ो": "future masculine plural second-person subjunctive, imperative", "लड़के": "direct plural",
            "आए": "masculine plural perfective", "जन्म": "stem, imperative"}

AR = [(1, "كتب", "verb", "to write", ["كتبوا", "يكتب", "كتبت"]),
      (2, "يد", "noun", "hand", []),
      (3, "ودى", "verb", "to pay blood money", ["يد"]),
      (4, "رسالة", "noun", "letter", ["الرسالة"]),
      (5, "سياسة", "noun", "politics", ["السياسة"]),
      (6, "ذهب", "verb", "to go", ["يذهب"]),
      (7, "كتاب", "noun", "book", ["كتابين"]),
      (8, "لم", "particle", "did not", []),
      (9, "أن", "conj", "that", []),
      (10, "بيت", "noun", "house", []),
      (11, "حب", "verb", "to love", ["يحب"]),
      (12, "على", "prep", "on", ["عليه"]),
      (13, "وجد", "verb", "to find", ["وجدت"])]
AR_NOTES = {"كتبوا": "active indicative masculine past perfective plural third-person",
            "يكتب": "non-past, active masculine singular subjunctive third-person, active jussive masculine singular "
                    "third-person, active indicative masculine singular third-person imperfective non-past",
            "كتبت": "active first-person indicative masculine past perfective singular, active indicative masculine "
                    "past perfective second-person singular, active feminine indicative past perfective singular "
                    "third-person",
            "يد": "active jussive masculine singular third-person", "الرسالة": "definite singular triptote",
            "السياسة": "definite singular triptote",
            "يذهب": "active indicative masculine singular third-person imperfective non-past",
            "كتابين": "dual informal oblique",
            "يحب": "non-past, active masculine singular subjunctive third-person, imperfective indicative masculine "
                   "non-past passive singular third-person",
            "عليه": "masculine singular third-person",
            "وجدت": "active first-person indicative masculine past perfective singular"}

DE = [(1, "Haus", "noun", "house", ["Häuser"]), (2, "Haus", "name", "a surname", []),
      (3, "CIA", "name", "CIA", ["die"]), (4, "der", "article", "the", ["die", "dem"]),
      (5, "kratzen", "verb", "to scratch", ["kratzt"]), (6, "Maria", "name", "Maria", []),
      (7, "zu Hause", "adv", "at home", []), (8, "zu", "prep", "to", ["zum"]),
      (9, "gebaut", "adj", "built", []), (10, "bauen", "verb", "to build", ["gebaut"]),
      (11, "einen", "verb", "to unite", ["eine"]), (12, "ein", "article", "a", ["eine"]),
      (13, "er", "pron", "he", ["mich"]), (14, "ich", "pron", "I", ["mich"])]
DE_NOTES = {"kratzt": "present singular third-person", "Häuser": "plural, nominative", "die": "canonical feminine",
            "gebaut": "participle past", "eine": "first-person indicative present singular"}
ES = [(1, "hablar", "verb", "to speak", ["hablábamos"]), (2, "casa", "noun", "house", ["casas"]),
      (3, "al lado de", "prep", "next to", []), (4, "de", "prep", "of", ["del"]), (5, "lado", "noun", "side", []),
      (6, "casar", "verb", "to marry", ["casa"]), (7, "e", "noun", "the letter e", ["es"]),
      (8, "ser", "verb", "to be", ["es"]), (9, "los", "pron", "them", []), (10, "ustedes", "pron", "you", ["los"]),
      (11, "a casa", "phrase", "home", []), (12, "a", "prep", "to", []), (13, "la", "article", "the", []),
      (14, "escrito", "adj", "written", []), (15, "escribir", "verb", "to write", ["escrito"]),
      (16, "haber", "verb", "to have", ["he"]), (17, "un", "article", "a", [])]
ES_NOTES = {"escrito": "participle past", "los": "accusative plural", "hablábamos": "first-person imperfect indicative plural", "casas": "plural, feminine, plural",
            "casa": "indicative present singular third-person", "es": "plural"}

JA = [(1, "読む", "verb", "to read", ["読んだ"]), (2, "本", "noun", "book", []), (3, "昨日", "noun", "yesterday", []),
      (4, "を", "particle", "(object)", []), (5, "する", "verb", "to do", ["してない"]),
      (6, "食べる", "verb", "to eat", ["食べました"]), (7, "鍵", "noun", "key", []), (8, "は", "particle", "(topic)", []),
      (9, "墓", "noun", "grave", ["はか"]), (11, "T", "noun", "the letter T", []), (10, "掛かる", "verb", "to hang", ["かかっていなかった", "かって"])]
JA_NOTES = {"かかっていなかった": "conjunctive", "読んだ": "past", "してない": "contraction desiderative negative", "食べました": "polite"}

EN = [(1, "snakes", "intj", "(an oath)", []), (2, "snake", "noun", "snake", ["snakes"]),
      (3, "snake", "verb", "to wind", ["snakes"]), (4, "was", "verb", "(archaic)", []),
      (5, "be", "verb", "to be", ["was", "am"]), (6, "the", "article", "the", []),
      (7, "thee", "pron", "you (archaic)", ["the"]), (8, "you see", "intj", "you see", []), (9, "you", "pron", "you", []),
      (10, "see", "verb", "to see", ["saw"]), (11, "marry", "intj", "(an oath)", ["Mary"]),
      (12, "Mary", "name", "Mary", []), (13, "I am", "phrase", "I am", []), (14, "I", "pron", "I", []),
      (15, "saw", "noun", "saw", []), (16, "do", "verb", "to do", ["did"]), (17, "cat", "noun", "cat", [])]
EN_NOTES = {"snakes": "plural", "was": "first-person past singular", "saw": "past", "the": "alternative spelling",
            "Mary": "alternative spelling"}


# the tables glossunits fills from the dictionaries' files, and empties where a file changes (_fresh_dictionaries)
TABLES = ("_GRAMMAR", "_FA_HEADS", "_ENTRIES", "_PACKS", "_LOOKED", "_STRESSED", "_VERBS", "_CLOSED_PIECE",
          "_COMPOUND_OF", "_LEMMA_INDEX", "_LIGHT", "_READS")


class Base(unittest.TestCase):
    def setUp(self):
        # the made-up dictionaries fill tables of this test's own: the installed dictionaries' (seconds to make for one
        # language) wait untouched for the next class that reads those, and are not made anew after every fixture.
        # (That a changed file empties them is ADictionaryChangedUnderTheProcess's, which keeps the process's own.)
        for name in TABLES:
            p = mock.patch.object(glossunits, name, type(getattr(glossunits, name))())
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(glossunits, "_DICT_STAMP", [None])
        p.start()
        self.addCleanup(p.stop)
        self.tmp = tempfile.mkdtemp(prefix="glossunits-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for p in (mock.patch.object(lookup, "DICT_DIR", self.tmp),
                  mock.patch.object(glossunits, "pack_compounds", lambda code: set())):    # no pack
            p.start()
            self.addCleanup(p.stop)
        self.clear_caches()
        make_dict(lookup.path_for("fa"), FA)
        make_dict(lookup.path_for("it"), IT)
        make_dict(lookup.path_for("tr"), TR)
        make_dict(lookup.path_for("hi"), HI)
        make_dict(lookup.path_for("ar"), AR)
        make_dict(lookup.path_for("de"), DE)
        make_dict(lookup.path_for("es"), ES)
        import sqlite3
        make_dict(lookup.path_for("ja"), JA)
        make_dict(lookup.path_for("en"), EN)
        for code, notes in (("de", DE_NOTES), ("es", ES_NOTES), ("ja", JA_NOTES), ("en", EN_NOTES)):
            db = sqlite3.connect(lookup.path_for(code))
            for form, note in notes.items():
                db.execute("UPDATE form SET note = ? WHERE form = ?", (note, form))
            db.commit()
            db.close()
        db = sqlite3.connect(lookup.path_for("de"))
        db.execute("UPDATE form SET note = 'accusative first-person singular' WHERE form = 'mich' AND entry_id = 13")
        db.execute("UPDATE form SET note = 'accusative first-person singular, accusative, pronoun' "
                   "WHERE form = 'mich' AND entry_id = 14")
        db.commit()
        db.close()
        db = sqlite3.connect(lookup.path_for("es"))
        db.execute("UPDATE form SET note = 'accusative plural, second-person, formal' WHERE form = 'los' AND entry_id = 10")
        db.commit()
        db.close()
        make_dict(lookup.path_for("ar.egy"), [(1, "عايز", "adj", "wanting", []), (2, "حاجة", "noun", "thing", []),
                                             (3, "حاج", "noun", "pilgrim", [])])
        import sqlite3
        db = sqlite3.connect(lookup.path_for("ar"))
        for form, note in AR_NOTES.items():
            db.execute("UPDATE form SET note = ? WHERE form = ?", (note, form))
        db.commit()
        db.close()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("hi"))
        for form, note in HI_NOTES.items():
            db.execute("UPDATE form SET note = ? WHERE form = ?", (note, form))
        db.commit()
        db.close()

    @staticmethod
    def clear_caches():
        """Every cache that holds a read of a dictionary, emptied before the fixture is made.  (Never after it: a
        test that runs next on the installed dictionaries must find them read as they are by the engine itself,
        ADictionaryChangedUnderTheProcess.)"""
        for cache in (glossunits._ENTRIES, glossunits._LOOKED, glossunits._STRESSED, glossunits._LEMMA_INDEX,
                      glossunits._PACKS, getattr(glossunits, "_READS", {}), glossunits._COMPOUND_OF):
            cache.clear()
        lookup._CONNS.__dict__.clear()

    def read(self, code, text):
        got = glossunits.read(code, text, analysis=False)
        self.assertEqual(got["level"], "dictionary")
        return got

    def lexical(self, got):
        return [(u["head"], u["words"], u["sure"], u["apart"]) for u in got["units"] if u["layer"] == "lexical"]


class Units(Base):
    def test_a_form_of_the_compound_as_written_is_one_unit_and_sure(self):
        got = self.read("fa", "من فکر می‌کنم.")
        self.assertEqual(self.lexical(got), [("فکر کردن", ["فکر", "می‌کنم"], True, False)])
        words = got["words"]
        self.assertEqual([w["unit"] for w in words], [None, 0, 0])

    def test_the_pieces_over_the_lemmas_make_a_unit_that_says_it_is_not_sure(self):
        got = self.read("fa", "من فکر نمی‌کنم.")
        self.assertEqual(self.lexical(got), [("فکر کردن", ["فکر", "نمی‌کنم"], False, False)])
        self.assertEqual(got["units"][0]["check"], "none")

    def test_never_across_a_stop(self):
        got = self.read("fa", "فکر. می‌کنم")
        self.assertEqual(self.lexical(got), [])

    def test_a_verb_entry_with_a_word_between_its_pieces(self):
        got = self.read("it", "Ho molto bisogno di te.")
        self.assertEqual(self.lexical(got), [("avere bisogno", ["Ho", "bisogno"], False, True)])

    def test_a_form_written_with_its_stress(self):
        got = self.read("it", "Me ne vado.")
        self.assertEqual(self.lexical(got), [("andarsene", ["Me", "ne", "vado"], True, False)])

    def test_an_inflected_piece_matches_its_own_case_only(self):
        self.assertEqual(self.lexical(self.read("tr", "Aklıma geldi.")),
                         [("aklına gelmek", ["Aklıma", "geldi"], False, False)])
        self.assertEqual(self.lexical(self.read("tr", "Evlerimizden çıktık.")), [])

    def test_a_word_said_twice(self):
        self.assertEqual(self.lexical(self.read("tr", "pırıl pırıl")), [("pırıl pırıl", ["pırıl", "pırıl"], True,
                                                                         False)])

    def test_an_ending_written_apart(self):
        got = self.read("fa", "کتاب ها را")
        word = [(u["kind"], u["words"]) for u in got["units"] if u["layer"] == "word"]
        self.assertEqual(word, [("ending written apart", ["کتاب", "ها"])])

    def test_the_grammar_words_from_the_language_files(self):
        got = self.read("fa", "کتاب را")
        ra = got["words"][1]
        self.assertTrue(ra["never_gloss"])
        self.assertEqual(ra["grammar"], "PART")
        self.assertEqual(ra["endings"], {})


class Endings(Base):
    def test_turkish_with_no_analyzer_by_the_dictionary_and_the_shapes(self):
        got = self.read("tr", "evlerimizden")
        e = got["words"][0]["endings"]
        self.assertEqual(e["segmentation"], "ev-ler-imiz-den")
        self.assertEqual([p["name"] for p in e["pieces"]], ["plural", "our", "from"])
        self.assertEqual(e["names_in"], "en")

    def test_the_names_in_the_learners_language(self):
        got = glossunits.read("tr", "evlerimizden", analysis=False, gloss="it")
        e = got["words"][0]["endings"]
        self.assertEqual([p["name"] for p in e["pieces"]], ["plurale", "nostro", "da"])
        self.assertEqual(e["names_in"], "it")

    def test_the_names_in_persian_and_turkish(self):
        # lib/lang/<code>.names.json: the ending's name in the learner's language, where its tables have one;
        # a key they do not hold stays English, and the module says which (glossendings.ENGLISH_KEPT)
        got = glossunits.read("tr", "evlerimizden", analysis=False, gloss="fa")
        e = got["words"][0]["endings"]
        self.assertEqual([p["name"] for p in e["pieces"]], ["جمع", "ـمان", "از"])
        self.assertEqual(e["names_in"], "fa")
        got = glossunits.read("fa", "کتاب‌هایش", analysis=False, gloss="tr")
        e = got["words"][0]["endings"]
        self.assertEqual([p["name"] for p in e["pieces"]], ["çoğul", "onun"])
        self.assertEqual(e["names_in"], "tr")
        table, code = glossendings.names("tr")
        self.assertEqual(code, "tr")
        self.assertTrue(set(glossendings.NAMES["en"]) <= set(table))     # every key named, English where kept
        for k in glossendings.ENGLISH_KEPT["tr"]:
            self.assertEqual(table[k], glossendings.NAMES["en"][k])

    def test_persian_endings_peeled_off_the_headword(self):
        got = self.read("fa", "کتاب‌هایش")
        e = got["words"][0]["endings"]
        self.assertEqual(e["base"], "کتاب")
        self.assertEqual([(p["text"], p["key"]) for p in e["pieces"]], [("-hā", "plural"), ("-aš", "his")])

    def test_a_persian_verbs_form_from_the_dictionarys_note(self):
        c = lookup._conn("fa")
        c.close()
        lookup._CONNS.__dict__.clear()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("UPDATE form SET note = 'first-person indicative present singular' WHERE form = 'میکنم'")
        db.commit()
        db.close()
        glossunits._LOOKED.clear()
        got = self.read("fa", "می‌کنم")
        self.assertEqual(got["words"][0]["endings"]["form"], "I, present")


class AVarietyHasItsLanguagesGrammarWords(unittest.TestCase):
    """docs/languages.md "Varieties": a variety's file is read first and its language's after it.  grammar_words read
    the variety's alone, so Egyptian had none of lib/lang/ar.grammar.json."""

    def test_the_variety_first_then_the_language(self):
        ar = glossunits.grammar_words("ar")
        for v in ("egy", "lev", "gulf", "mor"):
            got = glossunits.grammar_words("ar." + v)
            self.assertEqual(sorted(set(ar) - set(got)), [], v)
            import chunker
            L = glossunits.languages.get_or_default("ar")
            first = {}
            for cls, ws in (chunker._read_rules("ar." + v).get("function_words") or {}).items():
                for w in ws if isinstance(ws, list) else ():
                    first.setdefault(lookup._fold(w, L), cls)
            self.assertTrue(first, v)
            self.assertEqual({w: got[w]["class"] for w in first}, first, v)      # its own word, its own class

    def test_without_the_grammar_files_none_of_them(self):
        w = lookup._fold("إنما", glossunits.languages.get_or_default("ar"))       # (no variety's own word)
        self.assertIn(w, glossunits.grammar_words("ar.egy"))
        self.assertNotIn(w, glossunits.grammar_words("ar.egy", files=False))

    def test_the_light_verbs_too(self):
        import chunker
        with mock.patch.dict(chunker._RULES, clear=True), mock.patch.dict(glossunits._LIGHT, clear=True), \
                mock.patch.object(chunker, "_read_rules", lambda k: {"ar": {"light_verbs": ["^b"]},
                                                                     "ar.egy": {"light_verbs": ["^a"]}}.get(k, {})):
            L = glossunits.languages.get_or_default("ar.egy")
            self.assertEqual([p.pattern for p in glossunits._light_verbs(L)], ["^a", "^b"])


class ADictionaryChangedUnderTheProcess(unittest.TestCase):
    """ONE LONG PROCESS (the server) reads a sentence by the dictionary as it is NOW: a dictionary built or rebuilt
    while it runs (the Settings door, a new edition) is never read through the entry lists, look-ups and kept reads
    made from the file before.  (Found by the suite: after Contract's fixture, PrefixApartInACompound still read the
    fixture's eight rows: no پیشرفت کردن.)  No cache is emptied between the two reads here."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glossunits-dict-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        Base.clear_caches()             # (a fresh fixture: nothing of another test's dictionaries)

    def compounds(self, s):
        return [u["lemma"] for u in glossunits.units("fa", s, analysis=False) if len(u["words"]) > 1]

    def test_a_rebuilt_dictionary_is_read_as_rebuilt(self):
        s = "من فکر میکنم"
        make_dict(lookup.path_for("fa"), [r for r in FA if r[1] != "فکر کردن"])
        self.assertEqual(self.compounds(s), [])
        os.remove(lookup.path_for("fa"))
        make_dict(lookup.path_for("fa"), FA)
        self.assertEqual(self.compounds(s), ["فکر کردن"])
        os.remove(lookup.path_for("fa"))
        make_dict(lookup.path_for("fa"), [r for r in FA if r[1] != "فکر کردن"])
        self.assertEqual(self.compounds(s), [])


class AnAnalyzerInstalledUnderTheProcess(unittest.TestCase):
    """A read kept with analysis="auto" is the installed analyzer's AS IT IS NOW: installed or updated from Settings
    while the server runs, the next read of the same sentence is its, never the kept read of before (core, 2026-12-25:
    the key was id("auto"), the same for ever)."""

    def setUp(self):
        needs_dictionaries(self, "fa")
        if not analyzer.available("fa", syntax=True):
            self.skipTest("needs the Persian analyzer")
        glossunits._READS.clear()
        self.addCleanup(glossunits._READS.clear)

    def lemma(self, s):
        return [u["lemma"] for u in glossunits.units("fa", s, analysis="auto") if u["words"] == ["کاری"]]

    def test_installed_after_a_read(self):
        s = "او چنین کاری نکرد."
        none = {"language": "fa", "morphology": None, "syntax": None}
        with mock.patch.object(analyzer, "available", lambda *a, **k: False), \
                mock.patch.object(analyzer, "about", lambda *a, **k: none), \
                mock.patch.object(analyzer, "analyze", lambda *a, **k: None):
            before = self.lemma(s)
        self.assertEqual(self.lemma(s), ["کار"], before)


class Contract(Base):
    """docs/glossing.md "What units gives (D)": units() covers every word once, in characters; endings() by span."""

    def test_every_word_in_exactly_one_unit_with_spans_in_characters(self):
        s = "من فکر نمی‌کنم که کتاب ها را"
        us = glossunits.units("fa", s)
        pieces = [tuple(p) for u in us for p in u["pieces"]]
        self.assertEqual(len(pieces), len(set(pieces)))
        self.assertEqual([s[a:b] for a, b in sorted(pieces)], s.split(" "))
        by = {tuple(s[a:b] for a, b in u["pieces"]): u for u in us}
        verb = by[("فکر", "نمی‌کنم")]
        self.assertEqual((verb["kind"], verb["lemma"], verb["checked"], verb["sure"]),
                         ("compound-verb", "فکر کردن", "dictionary", False))
        self.assertEqual(verb["entry"], {"dict": "bilingual", "id": 3, "headword": "فکر کردن"})
        self.assertEqual(verb["span"], [verb["pieces"][0][0], verb["pieces"][-1][1]])
        self.assertEqual(by[("کتاب", "ها")]["kind"], "clitic")
        self.assertEqual(by[("من",)]["kind"], "grammar")

    def test_a_split_verb_and_a_turkish_suffix_chain(self):
        it = glossunits.units("it", "ho molto bisogno")
        self.assertEqual([(u["kind"], u["lemma"]) for u in it], [("split-verb", "avere bisogno"), ("word", "molto")])
        tr = glossunits.units("tr", "evlerimizden çıktık")
        self.assertEqual(tr[0]["kind"], "suffix-chain")

    def test_the_endings_of_a_unit_stand_at_their_place_in_the_sentence(self):
        s = "ve evlerimizden çıktık"
        us = glossunits.units("tr", s)
        got = glossendings.endings("tr", "en", us[1])
        self.assertEqual([(s[a:b], e["piece"], e["name"], e["feature"]) for e, (a, b)
                          in ((e, e["span"]) for e in got)],
                         [("ler", "ler", "plural", "Number=Plur"),
                          ("imiz", "imiz", "our", "Number[psor]=Plur|Person[psor]=1"),
                          ("den", "den", "from", "Case=Abl")])
        self.assertEqual(glossendings.endings("tr", "en", us[0]), [])          # ve: a grammar word
        # the same unit with its sentence forgotten: read again from the sentence given
        glossunits._READS.clear()
        self.assertEqual(glossendings.endings("tr", "en", us[1], sentence=s), got)

    def test_a_persian_ending_spelled_and_named(self):
        s = "کتابهایم"
        got = glossendings.endings("fa", "it", glossunits.units("fa", s)[0])
        self.assertEqual([(e["piece"], e["name"], e["label"]) for e in got],
                         [("های", "plurale", "-hā"), ("م", "mio", "-am")])
        self.assertEqual((got[0]["span"], got[1]["span"]), ([4, 7], [7, 8]))

    def test_the_own_dictionary_adds_its_multiword_entries(self):
        own = mock.MagicMock()
        own.available.return_value = True
        own.multiword.return_value = iter([("o7", "کتاب خواندن", "compound-verb")])
        with mock.patch.dict(sys.modules, {"owndict": own}):
            glossunits._ENTRIES.clear()
            us = glossunits.units("fa", "کتاب خواندن")
        self.assertEqual([(u["kind"], u["entry"]) for u in us],
                         [("compound-verb", {"dict": "own", "id": "o7", "headword": "کتاب خواندن"})])

    def test_no_own_dictionary_module_is_no_fault(self):
        with mock.patch.dict(sys.modules, {"owndict": None}):          # import owndict -> ImportError
            glossunits._ENTRIES.clear()
            self.assertTrue(glossunits.units("fa", "من فکر می‌کنم"))


class FaultsFoundDriving(Base):
    """The coordinator's four, each as its KIND: a verb's form read off a note that merges every reading of the
    form; a word's lemma taken from the first hit where the closed list says which it is; a grammar word's ending
    never named; a Turkish cut refused where a causative t competes with the past's t."""

    def note(self, form, note):
        lookup._CONNS.__dict__.clear()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("UPDATE form SET note = ? WHERE form = ?", (note, form))
        db.commit()
        db.close()
        glossunits._LOOKED.clear()

    def test_a_persian_verbs_tense_by_its_shape_where_the_note_merges_readings(self):
        self.note("نمیکنم", "aorist first-person indicative singular, first-person, indicative, present, "
                            "singular, subjunctive")
        self.note("گرفتم", "first-person indicative past singular, first-person indicative perfect present "
                           "singular, first-person, indicative, preterite, singular")
        self.note("میگرفتم", "first-person indicative past singular, imperfect, progressive")
        self.note("گرفته‌ام", "first-person indicative perfect present singular, first-person, past, singular")
        forms = {w: self.read("fa", w)["words"][0]["endings"].get("form") for w in
                 ("نمی‌کنم", "گرفتم", "می‌گرفتم", "گرفته‌ام")}
        self.assertEqual(forms, {"نمی‌کنم": "I, present", "گرفتم": "I, past", "می‌گرفتم": "I, past continuous",
                                 "گرفته‌ام": "I, perfect"})

    def test_a_closed_list_word_takes_the_lemma_of_its_class(self):
        us = glossunits.units("tr", "ona")
        self.assertEqual((us[0]["kind"], us[0]["lemma"]), ("grammar", "o"))

    def test_a_grammar_word_with_an_ending_has_it_named(self):
        s = "ona"
        got = glossendings.endings("tr", "en", glossunits.units("tr", s)[0], sentence=s)
        self.assertEqual([(e["piece"], e["name"]) for e in got], [("na", "to")])

    def test_a_turkish_past_is_not_read_as_a_causative(self):
        s = "teşekkür ettim"
        us = glossunits.units("tr", s)
        self.assertEqual([u["lemma"] for u in us], ["teşekkür etmek"])
        got = glossendings.endings("tr", "en", us[0], sentence=s)
        self.assertEqual([(e["piece"], e["name"]) for e in got], [("ti", "past"), ("m", "I")])


class GuardsFromTheReaders(Base):
    """What the turn-3 readers found wrong, each as its kind (the parse's own guards are driven, not tested here)."""

    def own(self, code, entries):
        own = mock.MagicMock()
        own.available.return_value = True
        own.multiword.side_effect = lambda c: iter([(i, h, k) for i, h, k in entries])
        own._open.return_value = []
        p = mock.patch.dict(sys.modules, {"owndict": own})
        p.start()
        self.addCleanup(p.stop)
        glossunits._ENTRIES.clear()

    def multi(self, code, s):
        return [(u["lemma"], u["words"]) for u in glossunits.units(code, s) if len(u["pieces"]) > 1]

    def test_an_own_entry_of_a_grammar_word_and_an_auxiliary_is_no_unit(self):
        self.own("it", [("it.w:1", "non essere", "idiom")])
        self.assertEqual(self.multi("it", "io non sono"), [])

    def test_an_own_entry_ending_in_the_object_marker_or_a_conjunction_is_no_unit(self):
        self.own("fa", [("fa.w:1", "آدم رو", "phrase"), ("fa.w:2", "آدم و", "phrase")])
        self.assertEqual(self.multi("fa", "آدم رو دیدم"), [])
        self.assertEqual(self.multi("fa", "آدم و کتاب"), [])

    def test_an_article_and_a_possessive_are_no_unit(self):
        self.assertEqual(self.multi("it", "i suoi amici"), [])

    def test_a_grammar_word_is_matched_as_itself_only(self):
        self.assertEqual(self.multi("it", "dei nuovi amici"), [])          # dei is no di: no «di nuovo»
        self.assertEqual(self.multi("it", "di nuovo"), [("di nuovo", ["di", "nuovo"])])

    def test_the_object_marker_opens_no_unit(self):
        self.assertEqual(self.multi("fa", "رو دارن"), [])

    def test_ha_after_a_verb_is_no_plural_written_apart(self):
        self.assertEqual(self.multi("fa", "نیستن ها"), [])
        self.assertEqual(self.multi("fa", "کتاب ها"), [("کتاب", ["کتاب", "ها"])])


class Names(Base):
    """A name is a unit of its own kind, written as a name: never a grammar word with an ending (هری is no هر + ی)."""

    def kinds(self, code, s):
        return [(u["kind"], u["words"], u["sure"]) for u in glossunits.units(code, s)]

    def test_a_word_that_peels_only_to_a_grammar_word_is_a_name(self):
        s = "هری آمد"
        us = glossunits.units("fa", s)
        self.assertEqual((us[0]["kind"], us[0]["lemma"], us[0]["sure"]), ("name", "هری", False))
        self.assertEqual(glossendings.endings("fa", "en", us[0], sentence=s), [])

    def test_a_title_makes_the_name_sure_and_names_beside_each_other_are_one(self):
        self.assertIn(("name", ["دامبلدور"], True), self.kinds("fa", "پروفسور دامبلدور آمد"))
        self.assertIn(("name", ["هری", "دامبلدور"], False), self.kinds("fa", "هری دامبلدور آمد"))

    def test_a_capital_inside_the_sentence_takes_its_name_entry(self):
        self.assertIn(("name", ["Roma"], True), self.kinds("it", "vado a Roma"))
        self.assertNotIn("name", [k for k, _w, _s in self.kinds("it", "Roma")])        # the first word: no witness

    def test_a_book_s_recurring_name_is_a_witness(self):
        us = glossunits.units("fa", "هری آمد", names={"هری"})
        self.assertEqual((us[0]["kind"], us[0]["sure"]), ("name", True))


class WrittenPage(Base):
    """What the reader of turn 4 found: a written page names no spoken ending, a word written whole is one word,
    a grammar word with a possessive clitic is no name."""

    def test_a_word_written_whole_is_one_word(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "تخم‌مرغ")], ["تخم مرغ"])

    def test_no_colloquial_ending_on_a_written_page(self):
        s = "کتابه"
        self.assertNotIn("colloquial", [e["key"] for e in glossendings.endings(
            "fa", "en", glossunits.units("fa", s)[0], sentence=s)])
        self.assertIn("colloquial", [e["key"] for e in glossendings.endings(
            "fa", "en", glossunits.units("fa", s, register="spoken")[0], sentence=s, register="spoken")])

    def test_a_grammar_word_with_its_clitic_is_no_name(self):
        self.assertNotEqual([u["kind"] for u in glossunits.units("fa", "خودش")], ["name"])


class OwnEntryPartOfSpeech(Base):
    def test_a_verbs_idiom_is_a_verb(self):
        self.assertEqual(glossunits._own_pos("idiom", "verb"), "verb")
        self.assertEqual(glossunits._own_pos("idiom", "phrase"), "phrase")
        self.assertEqual(glossunits._own_pos("compound-verb", ""), "verb")


class ItalianProgressive(Base):
    def test_stare_and_a_gerund_is_the_gerunds_pronominal_verb(self):
        self.assertEqual([(u["words"], u["lemma"]) for u in glossunits.units("it", "mi sto stancando")],
                         [(["mi", "sto", "stancando"], "stancarsi")])


class EzafeWritten(Base):
    def test_a_group_ending_on_a_written_kasra_takes_the_next_word(self):
        self.assertEqual([g["span"] for g in glossunits.groups("fa", "جایِ خالی")], [[0, 9]])
        self.assertEqual([g["span"] for g in glossunits.groups("fa", "جایِ آن")], [[0, 7]])

    def test_a_vowelled_word_without_a_kasra_takes_no_ezafe(self):
        import wordezafe
        from unittest import mock

        def groups(s):
            words = glossunits.read("fa", s, analysis=False, _keep=True)["words"]
            ends = [w["at"] + w["len"] for w in words]
            with mock.patch.object(wordezafe, "ezafe_ends", lambda res: ends):     # a parse that links them all
                return glossunits._ezafe_groups("fa", s, words, object())
        self.assertEqual(len(groups("جا خالی")), 1)
        self.assertEqual(groups("جَا خالی"), [])


class NamesInAVowelledSentence(Base):
    def test_two_names_joined_by_a_case_are_two(self):
        self.assertEqual([u["words"] for u in glossunits.units("tr", "Sayın Ali'yle Veli")][1:],
                         [["Ali'yle"], ["Veli"]])

    def test_a_names_lemma_without_its_case(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "Ali Bey'e")][:1], ["Ali"])
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "Sayın Dadaruh'a")][1:], ["Dadaruh"])

    def test_no_word_joins_a_name_where_the_dictionary_has_it(self):
        self.assertEqual([(u["kind"], u["words"]) for u in glossunits.units("fa", "هری دستش")],
                         [("name", ["هری"]), ("word", ["دستش"])])
        self.assertNotIn("name", [u["kind"] for u in glossunits.units("fa", "همه‌ی")])

    def test_a_guessed_name_takes_no_neighbour_without_capitals(self):
        # (a word with its ezafe written is the head of a phrase, not a guessed name's second half)
        self.assertEqual([(u["kind"], u["words"]) for u in glossunits.units("fa", "هری جرئتِ")],
                         [("name", ["هری"]), ("word", ["جرئتِ"])])

    def test_a_name_entry_first_is_no_witness_beside_a_verbs_form(self):
        self.assertEqual([u["kind"] for u in glossunits.units("fa", "آمد")], ["word"])

    def test_a_vowelled_verb_beside_a_name_is_no_part_of_it(self):
        us = glossunits.units("fa", "پروفسور دامبلدور آمَد")
        self.assertEqual([(u["kind"], u["words"]) for u in us][1:], [("name", ["دامبلدور"]), ("word", ["آمَد"])])



class Lemmas(Base):
    """Which hit is the word here: the look-up puts the entry the word IS first, right for the panel and wrong for a
    gloss where the spelling is a form of a commoner word."""

    def setUp(self):
        super().setUp()
        import sqlite3
        for code, notes in (("fa", {("نشست", 16): "third-person singular past"}),
                            ("it", {("finito", 15): "participle, past", ("mani", 17): "plural, feminine",
                                    ("porta", 19): "third-person singular present"})):
            db = sqlite3.connect(lookup.path_for(code))
            for (form, eid), note in notes.items():
                db.execute("UPDATE form SET note = ? WHERE form = ? AND entry_id = ?", (note, form, eid))
            db.commit()
            db.close()
        lookup._CONNS.__dict__.clear()

    def lemmas(self, code, s):
        return [u["lemma"] for u in glossunits.units(code, s)]

    def test_a_verb_form_beats_a_noun_spelled_as_the_word(self):
        self.assertEqual(self.lemmas("fa", "نشست"), ["نشستن"])
        self.assertEqual(self.lemmas("it", "finito"), ["finire"])

    def test_not_after_an_article(self):
        self.assertEqual(self.lemmas("fa", "این نشست"), ["این", "نشست"])
        self.assertEqual(self.lemmas("it", "la porta"), ["la", "porta"])

    def test_a_nouns_plural_beats_a_headword_spelled_as_the_plural(self):
        self.assertEqual(self.lemmas("it", "mani"), ["mano"])

    def test_an_auxiliary_takes_its_verb(self):
        self.assertEqual(self.lemmas("it", "ha visto"), ["avere", "visto"])

    def test_a_persian_participle_the_dictionary_does_not_list(self):
        self.assertEqual(self.lemmas("fa", "برخاسته"), ["برخاستن"])

    def test_a_persian_past_stem_the_look_up_peels(self):
        self.assertEqual(self.lemmas("fa", "برخاست"), ["برخاستن"])


class TurkishEndings(Base):
    def names(self, s):
        return [[e["name"] for e in glossendings.endings("tr", "en", u, sentence=s)] for u in glossunits.units("tr", s)]

    def test_the_infinitive_and_the_verbal_noun_are_no_negative(self):
        self.assertEqual(self.names("yazmak okumayı"), [["to …"], ["…ing", "object"]])

    def test_lari_is_a_plural_and_the_i_named_both_ways(self):
        self.assertEqual(self.names("kitapları"), [["plural", "his, or object"]])

    def test_the_third_person_before_the_second(self):
        self.assertEqual(self.names("taşına"), [["his, her, its", "to"]])

    def test_after_a_bare_noun_the_third_person_joins_a_compound(self):
        # core's run: «dere kenarına» named -ı "his": it is the compound's mark (the creek edge), no one's
        self.assertEqual(self.names("dere kenarına"), [[], ["compound", "to"]])

    def test_after_a_genitive_the_third_person_is_its(self):
        self.assertEqual(self.names("hayvanın üstüne"), [["of"], ["its", "to"]])

    def test_a_word_the_dictionary_has_as_an_adverb_takes_no_ending(self):
        # yazın is "in summer", not yaz + -ın "your" or "of"; gene "again", not gen + -e "to"
        self.assertEqual(self.names("yazın gene gitti"), [[], [], ["past"]])

    def test_ar_maz_is_one_construction(self):
        us = glossunits.units("tr", "dalar dalmaz")
        self.assertEqual([(u["kind"], u["lemma"]) for u in us], [("idiom", "dalmak")])
        self.assertEqual(self.names("dalar dalmaz"), [["as soon as"]])


class WrittenKasra(Base):
    """A vowelled sentence keeps its kasra: the ezafe written is a sure witness, its span the kasra as written."""

    def test_the_written_kasra_is_the_ezafe_and_nothing_else(self):
        s = "جایِ خالی"
        us = glossunits.units("fa", s)
        self.assertEqual([u["lemma"] for u in us], ["جا", "خالی"])
        got = glossendings.endings("fa", "en", us[0], sentence=s)
        self.assertEqual([(e["key"], e["piece"], e["span"]) for e in got], [("ezafe", "\u0650", [3, 4])])
        self.assertEqual([(g["kind"], g["sure"]) for g in glossunits.groups("fa", s)], [("ezafe", True)])

    def test_a_lone_ya_after_alef_is_the_ezafes_glide(self):
        s = "جای خالی"
        got = glossendings.endings("fa", "en", glossunits.units("fa", s)[0], sentence=s)
        self.assertEqual([e["key"] for e in got], ["ezafe"])
        s = "جایی"
        got = glossendings.endings("fa", "en", glossunits.units("fa", s)[0], sentence=s)
        self.assertEqual([e["key"] for e in got], ["indefinite"])

    def test_the_parses_ezafe_after_a_vowel_shows_its_glide(self):
        # the ezafe the parse put on موی, دانشجوی: the ی the word writes is the ezafe's
        for word, head in (("موی", "مو"), ("دانشجوی", "دانشجو")):
            w = {"word": word, "fold": word, "_ezafe": True, "_hits": [{"headword": head, "pos": "noun"}]}
            got = glossendings.of_word("fa", w)["pieces"]
            self.assertEqual([(p["key"], p.get("written")) for p in got], [("ezafe", "ی")])

    def test_a_vowelled_word_finds_its_headword(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "خالیِ جا")], ["خالی", "جا"])


class CliticInsideAnIdiom(Base):
    """A possessive or a pronoun clitic on a non-final piece does not hide the entry."""

    def test_a_persian_clitic_on_the_noun(self):
        s = "خوابم برد"
        us = glossunits.units("fa", s)
        self.assertEqual([(u["kind"], u["lemma"]) for u in us], [("compound-verb", "خواب بردن")])
        self.assertEqual([e["name"] for e in glossendings.endings("fa", "en", us[0], sentence=s)],
                         ["my", "he, she, past"])     # برد: it took (the past's person is its ending)

    def test_a_turkish_possessive_of_another_person(self):
        s = "ödümüz koptu"
        us = glossunits.units("tr", s)
        self.assertEqual([(u["kind"], u["lemma"]) for u in us], [("compound-verb", "ödü kopmak")])
        self.assertEqual([e["name"] for e in glossendings.endings("tr", "en", us[0], sentence=s)][:1], ["our"])


class Progressive(Base):
    """داشتن before a می- verb is one verb group with one name; «imperfect» holds no «perfect»."""

    def setUp(self):
        super().setUp()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("fa"))
        for form, eid, note in (("می‌کرد", 28, "imperfect, indicative, singular, third-person"),
                                ("داشت", 31, "past, indicative, singular, third-person"),
                                ("دارم", 31, "present, indicative, singular, first-person"),
                                ("می‌رفت", 32, "imperfect, indicative, singular, third-person"),
                                ("کتاب", 34, "plural")):
            db.execute("UPDATE form SET note = ? WHERE form = ? AND entry_id = ?", (note, form, eid))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()

    def names(self, s):
        return [[e["name"] for e in glossendings.endings("fa", "en", u, sentence=s)] for u in glossunits.units("fa", s)]

    def test_imperfect_is_no_perfect(self):
        self.assertEqual(self.names("باز می‌کرد"), [["he, she, past continuous"]])

    def test_the_progressive_has_one_name(self):
        self.assertEqual(self.names("داشت می‌رفت"), [[], ["he, she, past progressive"]])
        self.assertEqual(self.names("دارم کتاب می‌خوانم")[0], [])
        self.assertEqual([g["kind"] for g in glossunits.groups("fa", "داشت می‌رفت")], ["verb-group"])

    def test_a_persian_word_before_a_broken_plural_reading(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "کتاب")], ["کتاب"])


class TurkishFromTheReview(Base):
    """core's readers on real Turkish: the verbal noun -mA is no negative (ağlamaya başladım), the genitive after a
    vowel is no «your» + «of», the dictionary's longer word is the stem (çiftlik-te-ki, no çift), a participle is
    named, the copula's past on an adjective (sivriydi), the negative imperative's -sın is «let», not «you»."""

    def names(self, s):
        return [[e["name"] for e in glossendings.endings("tr", "en", u, sentence=s)] for u in glossunits.units("tr", s)]

    def analyzed(self, word, parse, root):
        from analyzer_starlang import candidate
        L = glossunits.languages.get_or_default("tr")
        table, _n = glossendings.names("en")
        got = glossendings._tr_analyzed(L, word, [candidate(0, root, parse, "VERB" if "VERB" in parse else "NOUN")], None, table)
        return [p["name"] for p in got.get("pieces") or ()]

    def test_the_verbal_noun_before_a_case_is_no_negative(self):
        self.assertEqual(self.analyzed("okumaya", "oku+VERB+NEG+OPT+A3SG", "oku"), ["…ing", "to"])
        self.assertEqual(self.analyzed("yazmaya", "yaz+VERB+NEG+OPT+A3SG", "yaz"), ["…ing", "to"])

    def test_the_genitive_after_a_vowel(self):
        self.assertEqual(self.analyzed("kapının", "kapı+NOUN+A3SG+P2SG+GEN", "kapı"), ["of"])

    def test_the_hit_with_fewer_endings_is_the_stem(self):
        # oyundan: oy-u-ndan before oyun-dan, the look-up's order; here ad-ı-ndan before adın-dan, the fewer endings
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "adından", analysis=False)], ["adın"])

    def test_the_dictionarys_longer_word_is_the_stem(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "kitaplıktaki kitap")][0], "kitaplık")

    def test_a_participle_and_the_copulas_past(self):
        self.assertEqual(self.names("gelmeyen"), [["not", "who"]])
        self.assertEqual(self.names("kırmızıydı"), [["past"]])
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "kırmızıydı")], ["kırmızı"])

    def test_the_negative_imperatives_third_person(self):
        self.assertEqual(self.names("gelmesin"), [["not", "let"]])

    def test_the_adverb_spelled_as_the_word_before_the_parses_noun(self):
        # yazın «in summer» before yazın «literature» + of, which the parse read; unless the next word is owned
        L = glossunits.languages.get_or_default("tr")
        hits = [{"headword": "yazın", "pos": "noun", "note": "genitive"}, {"headword": "yazın", "pos": "adv", "note": ""}]
        ud = analyzer.Word(id="s0.w1", token="t0", source="udpipe", lemma="yazın", upos="NOUN", feats={"Case": "Gen"})
        w = {"word": "yazın", "fold": "yazın", "i": 0, "_hits": list(hits), "_parse": [ud], "lemmas": ["yazın"],
             "_stop": False, "grammar": False}
        nxt = {"word": "gitti", "fold": "gitti", "i": 1, "_parse": [], "_stop": False}
        glossunits._choose_lemma("tr", w, [w, nxt], glossunits.RECIPES["tr"], L, {}, None)
        self.assertEqual(w["_hits"][0]["pos"], "adv")

    def test_a_noun_before_another_verbs_optative(self):
        # «Dere kenarına» read the creek as dermek's optative: a noun spelled as the word is no wish of another verb
        import sqlite3
        db = sqlite3.connect(lookup.path_for("tr"))
        db.execute("UPDATE form SET note = 'optative plural second-person' WHERE form = 'kasa' AND entry_id = 39")
        db.commit()
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "kasa açık", analysis=False)][0], "kasa")


class TurkishParseChosenByUDPipe(unittest.TestCase):
    def test_the_parse_agreeing_with_the_sentence_is_taken(self):
        def cand(rank, root, parse, pos):
            from analyzer_starlang import candidate
            return candidate(rank, root, parse, pos)
        cands = [cand(0, "dü", "dü+NOUN+A3SG+P2SG+NOM", "NOUN"), cand(1, "dün", "dün+NOUN+A3SG+PNON+NOM", "NOUN")]
        ud = analyzer.Word(id="s0.w1", token="t0", source="udpipe", lemma="dün", upos="NOUN",
                           feats={"Case": "Nom", "Number": "Sing"})
        best, how = glossendings._tr_choose(cands, ud)
        self.assertEqual((best.root, how), ("dün", "udpipe"))
        self.assertEqual(glossendings._tr_segment("arkadaşlarımla", "arkadaş",
                                                  ["NOUN", "A3PL", "P1SG", "INS"]),
                         [("arkadaş", "ROOT"), ("lar", "A3PL"), ("ım", "P1SG"), ("la", "INS")])



class Bounds(Base):
    """A unit never crosses a chunk's bound when the seam gives the chunks (core's turn 3: «gioco | da tavolo» left
    the second chunk empty), nor a full stop."""
    S = "Tom ha giocato ad un gioco da tavolo con i suoi amici."

    def test_no_unit_crosses_a_bound_given(self):
        a = self.S.index("gioco")
        b = self.S.index("da tavolo")
        bounds = [[0, b - 1], [b, len(self.S)]]
        us = glossunits.units("it", self.S, bounds=bounds)
        for u in us:
            self.assertFalse(u["span"][0] < b <= u["span"][1] and u["span"][0] < b - 1,
                             "%r crosses the bound at %d" % (u, b))
        gs = glossunits.groups("it", self.S, bounds=bounds)
        for g in gs:
            self.assertFalse(g["span"][0] < b < g["span"][1], g)
        self.assertIn("gioco", [u["lemma"] for u in us if u["span"][0] == a])

    def test_without_bounds_the_unit_is_whole(self):
        us = glossunits.units("it", self.S)
        self.assertIn("gioco da tavolo", [u["lemma"] for u in us])

    def test_a_unit_inside_one_chunk_stays(self):
        b = self.S.index("con")
        us = glossunits.units("it", self.S, bounds=[[0, b - 1], [b, len(self.S)]])
        self.assertIn("gioco da tavolo", [u["lemma"] for u in us])

    def test_no_unit_crosses_a_full_stop(self):
        s = "Lo potrebbe portare. A casa?"
        us = glossunits.units("it", s)
        self.assertNotIn("portare a casa", [u["lemma"] for u in us])


class TurkishObjectOrHis(unittest.TestCase):
    """-ı after a consonant is the third person or the object: the analyzer's two readings, chosen by UDPipe's case
    and relation where they agree, named both ways where they do not (core's run: «Kitabı okudum» named "his")."""
    def cands(self):
        from analyzer_starlang import candidate
        return [candidate(0, "kitap", "kitap+NOUN+A3SG+P3SG+NOM", "NOUN"),
                candidate(1, "kitap", "kitap+NOUN+A3SG+PNON+ACC", "NOUN")]

    def names(self, feats, relation):
        L = glossunits.languages.get_or_default("tr")
        ud = analyzer.Word(id="s0.w1", token="t0", source="udpipe", lemma="kitap", upos="NOUN", feats=feats,
                           relation=relation)
        table, _n = glossendings.names("en")
        got = glossendings._tr_analyzed(L, "kitabı", self.cands(), ud, table)
        return [p["name"] for p in got["pieces"]]

    def test_an_object_read_nominative_is_named_both_ways(self):
        self.assertEqual(self.names({"Case": "Nom", "Person[psor]": "3"}, "obj"), ["his, or object"])

    def test_an_object_in_the_accusative_is_the_object(self):
        self.assertEqual(self.names({"Case": "Acc"}, "obj"), ["object"])

    def test_an_owner_named_by_the_parse_is_the_third_person(self):
        self.assertEqual(self.names({"Case": "Nom", "Person[psor]": "3"}, "nsubj"), ["his, her, its"])


class PersianPerfects(Base):
    """A participle and the بودن after it are one verb group with one name, on the participle: رفته بود is the
    pluperfect (core's run named رفته "perfect" and بود "past"); an imperative is named so, not subjunctive."""

    def setUp(self):
        super().setUp()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("fa"))
        for form, eid, note in (("رفته", 44, "participle past, indicative perfect present singular third-person"),
                                ("شده", 46, "participle past, indicative perfect present singular third-person"),
                                ("نوشته", 47, "participle past, indicative perfect present singular third-person"),
                                ("بود", 45, "past stem, past, stem"), ("بودم", 45, "indicative, past, singular"),
                                ("باشد", 45, "error-unrecognized-form"),
                                ("بگیر", 48, "imperative second-person singular")):
            db.execute("UPDATE form SET note = ? WHERE form = ? AND entry_id = ?", (note, form, eid))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()

    def names(self, s):
        return [[e["name"] for e in glossendings.endings("fa", "en", u, sentence=s)] for u in glossunits.units("fa", s)]

    def test_the_pluperfect_is_named_once_with_the_auxiliarys_person(self):
        self.assertEqual(self.names("رفته بود"), [["he, she, pluperfect"], []])
        self.assertEqual(self.names("رفته بودم"), [["I, pluperfect"], []])
        self.assertEqual([g["kind"] for g in glossunits.groups("fa", "رفته بود")], ["verb-group"])

    def test_the_perfect_and_the_past_subjunctive(self):
        self.assertEqual(self.names("رفته است"), [["he, she, perfect"], []])
        self.assertEqual(self.names("رفته باشد"), [["he, she, past subjunctive"], []])

    def test_a_participle_before_shodan_is_the_passive(self):
        self.assertEqual(self.names("نوشته شده بود"), [["passive"], ["he, she, pluperfect"], []])

    def test_the_auxiliary_written_apart_is_grammar(self):
        # the perfect's ending written as a word of its own (نوشته اند, رفته ایم): the participle's, glossed as nothing
        for s in ("نوشته اند", "رفته ایم", "رفته بودم"):
            with self.subTest(s=s):
                self.assertEqual([u["kind"] for u in glossunits.units("fa", s)], ["word", "grammar"])

    def test_the_imperative_is_no_subjunctive(self):
        self.assertEqual(self.names("بگیر"), [["you, imperative"]])


class PersianVerbsObject(Base):
    """An object clitic on a Persian verb is named as the object (گرفتمش: I took it), and a verb the spoken pass read
    takes its tense from the formal form it was read as (نمی‌کشوندمش: نمی‌کشاندم + ش, the past continuous)."""

    def names(self, s):
        return [[e["name"] for e in glossendings.endings("fa", "en", u, sentence=s)] for u in glossunits.units("fa", s)]

    def test_an_object_clitic_on_a_verb(self):
        got = self.names("میگرفتمت")[0]
        self.assertTrue(any(x.endswith("past continuous") for x in got), got)
        self.assertIn("you (obj.)", got)

    def test_a_spoken_verb_with_its_object(self):
        w = {"word": "نمی‌کشوندمش", "fold": "نمی‌کشوندمش", "_register": "spoken",
             "_hits": [{"headword": "کشاندن", "pos": "verb",
                        "note": "the negative of می‌کشاندم; the spoken stem کشوند for کشاند; first-person indicative past singular",
                        "spoken": {"kind": "rule", "as": "نمی‌کشاندمش", "parts": ["نمی‌کشاندم", "ش"]}}]}
        got = glossendings.of_word("fa", w)
        self.assertEqual(got.get("form"), "I, past continuous; coll.")
        self.assertIn("him, her, it", [p["name"] for p in got["pieces"]])
        # the person's ending the spoken pass wrote as a part is no object
        w["word"] = w["fold"] = "نمی‌کشوندم"
        w["_hits"][0]["spoken"] = {"kind": "rule", "as": "نمی‌کشاندم", "parts": ["نمی‌کشاند", "م"]}
        self.assertNotIn("me", [p["name"] for p in glossendings.of_word("fa", w)["pieces"]])


class PersianSpokenOnAWrittenPage(Base):
    """A book's dialogue is written as it is said: منو is مرا where the dictionary spells it so and nothing makes it
    the noun (no را after it, no preposition or determiner before it); برام is برای + م, never بر and a plural."""

    def setUp(self):
        super().setUp()
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("UPDATE form SET note = ? WHERE form = ? AND entry_id = ?", ("Tehrani, colloquial spelling", "منو", 50))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()

    def lemmas(self, s):
        return [u["lemma"] for u in glossunits.units("fa", s)]

    def test_the_colloquial_spelling_of_a_grammar_word(self):
        self.assertEqual(self.lemmas("منو ببین")[0], "مرا")
        self.assertEqual(self.lemmas("این منو")[1], "منو")
        self.assertEqual(self.lemmas("منو را دیدم")[0], "منو")

    def test_a_preposition_with_its_clitic_written_straight_on(self):
        self.assertEqual(self.lemmas("برام بگیر")[0], "برای")
        us = glossunits.units("fa", "برام بگیر")
        self.assertIn("me", [e["name"] for e in glossendings.endings("fa", "en", us[0], sentence="برام بگیر")])

    def test_the_object_marker_said_o(self):
        w = {"word": "کتابو", "fold": "کتابو", "_register": None,
             "_hits": [{"headword": "کتاب", "pos": "noun", "note": "-o is the object marker را",
                        "spoken": {"kind": "rule", "as": "کتاب را", "parts": ["کتاب", "را"]}}]}
        self.assertEqual([p["name"] for p in glossendings.of_word("fa", w)["pieces"]], ["object"])


class PersianSpellings(Base):
    """A word nothing reads as written, read in the spellings the dictionaries use: ئی for یی (پائیز: پاییز), به
    written apart where the dictionary writes it on (به‌تدریج: بتدریج); then the language's own dictionary, with the
    endings taken off (گودالهای: گودال and the plural)."""

    def test_the_dictionarys_spelling(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "پائیز آمد")][0], "پاییز")
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "به‌تدریج آمد")][0], "بتدریج")

    def test_words_written_together_that_no_dictionary_has_whole(self):
        # a preposition written on its noun, a compound no dictionary lists: each piece a word of its own
        self.assertEqual([u["words"] for u in glossunits.units("fa", "درمیان شهر")], [["در"], ["میان"], ["شهر"]])
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "کرم‌زده")], ["کرم", "زدن"])

    def test_the_own_dictionary_with_the_endings_off(self):
        import owndict
        own = {"گودال": [{"id": "fa.wiktionary:9", "headword": "گودال", "pos": "noun", "via": ""}]}
        with mock.patch.object(owndict, "entries", lambda code, word, **kw: own.get(word, [])):
            glossunits._LOOKED.clear()
            us = glossunits.units("fa", "این گودالهای عمیق")
            self.assertEqual(us[1]["lemma"], "گودال")
            self.assertEqual(us[1]["entry"], {"dict": "own", "id": "fa.wiktionary:9", "headword": "گودال"})
            self.assertIn("plural", [e["key"] for e in glossendings.endings("fa", "en", us[1], sentence="این گودالهای عمیق")])
        # a stem of two letters left by an ending (جر + ات) is a guess the own dictionary's whole word beats
        own["هیئت"] = [{"id": "fa.wiktionary:10", "headword": "هیأت", "pos": "noun", "via": ""}]
        with mock.patch.object(owndict, "entries", lambda code, word, **kw: own.get(word, [])):
            glossunits._LOOKED.clear()
            self.assertEqual([u["lemma"] for u in glossunits.units("fa", "هیئت آمد")][0], "هیأت")


class ItalianClitics(Base):
    """A verb and its clitics written as one word is the verb (farlo: fare + lo), the dictionary's «compound of»
    entry read as what it is; c'è is esserci; a set phrase ending on a preposition takes its contraction (fino alle:
    fino a)."""

    def setUp(self):
        super().setUp()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("it"))
        db.execute("UPDATE form SET note = ? WHERE form = ? AND entry_id = ?",
                   ("indicative, present, singular, third-person", "c'è", 36))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()

    def test_an_infinitive_with_its_clitic_is_the_verb(self):
        for s, lemma, parts in (("farlo", "fare", "fare + lo"), ("vederla", "vedere", "vedere + la"),
                                ("andandomene", "andare", "andare + me + ne")):
            us = glossunits.units("it", s)
            self.assertEqual([u["lemma"] for u in us], [lemma])
            names = [e["name"] for e in glossendings.endings("it", "en", us[0], sentence=s)]
            self.assertIn(parts, names)

    def test_c_e_is_esserci(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("it", "c'è")], ["esserci"])
        # it-en 40 «c’era»: a curly apostrophe is the dictionary's c'era (esserci), never era "age"
        self.assertEqual([u["lemma"] for u in glossunits.units("it", "c\u2019è")], ["esserci"])

    def test_a_phrase_ending_on_a_preposition_takes_its_contraction(self):
        us = glossunits.units("it", "fino alle otto")
        self.assertEqual([(u["lemma"], u["words"]) for u in us][0], ("fino a", ["fino", "alle"]))

    def test_but_a_contraction_inside_a_phrase_is_no_preposition(self):
        self.assertNotIn("di nuovo", [u["lemma"] for u in glossunits.units("it", "dei nuovi amici")])


class ItalianParseOfANonWord(unittest.TestCase):
    def test_a_parse_lemma_the_dictionary_lacks_names_no_tense(self):
        # UDPipe: «Arrivo» is «arrivere», imperfect; the dictionary: arrivare, 1sg present (no name: a citation form)
        w = {"word": "Arrivo", "fold": "arrivo", "_via": "",
             "_hits": [{"headword": "arrivare", "pos": "verb", "note": "first-person, indicative, present, singular"}],
             "_parse": [analyzer.Word(id="s0.w1", token="t0", source="udpipe", lemma="arrivere", upos="VERB",
                                      feats={"Mood": "Ind", "Number": "Sing", "Person": "1", "Tense": "Imp",
                                             "VerbForm": "Fin"})]}
        self.assertEqual(glossendings.of_word("it", w).get("form"), None)


def parsed(code, sentence, rows):
    """A parse made by hand: rows (word, lemma, upos, head row or None, relation), the words in order."""
    toks, at = [], 0
    for n, (word, lemma, upos, head, rel) in enumerate(rows):
        a = sentence.index(word, at)
        at = a + len(word)
        w = analyzer.Word(id="s0.w%d" % n, token="t%d" % n, source="udpipe", lemma=lemma, upos=upos,
                          head=("s0.w%d" % head) if head is not None else None, relation=rel, start=a, end=at,
                          surface=word)
        toks.append(analyzer.Token(id="t%d" % n, start=a, end=at, surface=word, sentence="s0", words=(w,)))
    return analyzer.Result(language=code, text=sentence, outcome=analyzer.OK, backend="hand",
                           sentences=(("s0", 0, len(sentence)),), tokens=tuple(toks))


class HindiReport(Base):
    """The hi-en read's rows (TODOs/a0.8.7-eval/hi-en/REPORT.md): the nuqta both ways and a hyphen joined (M); the
    auxiliaries' closed set after their verb (K: उड़ने लगेंगे "begin"); चाहे, दो, पहुँचा by their place (D); a
    dialogue dash or a hyphen for it parts two words (L); a word sounding as the translation's name is the name
    (N: सोना Sona, दुलारे Dulare)."""

    def setUp(self):
        super().setUp()
        _add("hi", [(1001, "फ़ैशन", "noun", "fashion", []),
                    (1003, "लायक", "adj", "nuqtaless form of लायक़ (lāyaq)", []), (1004, "लायक़", "adj", "fit", []),
                    (1005, "जानबूझकर", "adv", "deliberately", []),
                    (1006, "उड़ना", "verb", "to fly", ["उड़ने"], "oblique infinitive"),
                    (1007, "लगना", "verb", "to seem", ["लगेंगे", "लगूँगा"], "future"),
                    (1008, "जाना", "verb", "to go", ["जा"], "stem"),
                    (1009, "सकना", "verb", "to be able", ["सकता"], "imperfective"),
                    (1010, "पहुँचना", "verb", "to arrive", ["पहुँचा"], "perfective"),
                    (1011, "पहुँचाना", "verb", "to convey", []),
                    (1012, "रहना", "verb", "to stay", ["रहा", "रहने"], "perfective"),
                    (1013, "चाहे", "conj", "even if", []),
                    (1014, "चाहना", "verb", "to want", ["चाहे"], "subjunctive"),
                    (1016, "दो", "num", "two", []), (1017, "देना", "verb", "to give", ["दो"], "imperative"),
                    (1019, "पूछना", "verb", "to ask", ["पूछा"], "perfective"), (1020, "कैसे", "adv", "how", []),
                    (1021, "कहना", "verb", "to say", ["कहा"], "perfective"), (1022, "मेरा", "pron", "my", []),
                    (1023, "सोना", "noun", "gold", []), (1024, "फिर", "adv", "then", []),
                    (1025, "दुलारना", "verb", "to caress", ["दुलारे"], "perfective"),
                    (1026, "पढ़ना", "verb", "to read", ["पढ़ता"], "imperfective")])
        getattr(lookup, "_NUQTA", {}).clear()

    def got(self, s, names=None):
        return [(u["words"], u["lemma"], u["kind"]) for u in glossunits.units("hi", s, names=names)]

    def test_the_nuqta_both_ways_and_the_hyphen(self):
        self.assertIn((["फैशन"], "फ़ैशन", "word"), self.got("फैशन"))
        self.assertIn((["लायक"], "लायक़", "word"), self.got("लायक"))
        self.assertIn((["जान-बूझकर"], "जानबूझकर", "word"), self.got("जान-बूझकर"))

    def test_the_nuqta_makes_no_name(self):
        # (the parse's PROPN on a word found only with the nuqta: दिमाग is दिमाग़ "brain", no name)
        _add("hi", [(1030, "दिमाग़", "noun", "brain", [])])
        s = "दिमाग ने कहा"
        rows = [("दिमाग", "दिमाग", "PROPN", 2, "nsubj"), ("ने", "ने", "ADP", 0, "case"),
                ("कहा", "कह", "VERB", None, "root")]
        got = glossunits.units("hi", s, analysis=parsed("hi", s, rows))
        self.assertEqual((got[0]["lemma"], got[0]["kind"]), ("दिमाग़", "word"))

    def test_the_auxiliaries_after_their_verb(self):
        self.assertEqual(self.got("उड़ने लगेंगे"), [(["उड़ने"], "उड़ना", "word"), (["लगेंगे"], "-ने लगना", "grammar")])
        self.assertIn((["लगूॅंगा"], "-ने लगना", "grammar"), self.got("रहने लगूॅंगा"))
        self.assertEqual(self.got("जा सकता"), [(["जा"], "जाना", "word"), (["सकता"], "सकना", "grammar")])
        self.assertEqual(self.got("पढ़ता रहा"), [(["पढ़ता"], "पढ़ना", "word"), (["रहा"], "-ता रहना", "grammar")])
        note = [u.get("note") for u in glossunits.units("hi", "उड़ने लगेंगे")]
        self.assertEqual(note[1], "begin")

    def test_an_auxiliary_after_a_compound_verb(self):
        # (इस्तीफ़ा देना पड़ा "had to resign": the compound keeps its own entry, and पड़ा is still "have to")
        _add("hi", [(1040, "इस्तीफ़ा देना", "verb", "to resign", []), (1041, "इस्तीफ़ा", "noun", "resignation", []),
                    (1042, "पड़ना", "verb", "to fall", ["पड़ा"], "perfective"),
                    (1043, "देना", "verb", "to give", ["देना"], "infinitive")])
        self.assertEqual(self.got("इस्तीफ़ा देना पड़ा"), [(["इस्तीफ़ा", "देना"], "इस्तीफ़ा देना", "compound-verb"),
                                                     (["पड़ा"], "-ना पड़ना", "grammar")])

    def test_forms_by_their_place(self):
        self.assertEqual(self.got("पहुँचा रहा")[0], (["पहुँचा"], "पहुँचाना", "word"))
        self.assertIn((["चाहे"], "चाहे", "grammar"), self.got("कि चाहे"))
        self.assertIn((["दो"], "देना", "word"), self.got("दो तो कैसे"))
        self.assertIn((["दो"], "दो", "word"), self.got("दो फैशन"))

    def test_a_dash_parts_two_words(self):
        self.assertEqual([w for w, _l, _k in self.got("पूछा-कैसे")], [["पूछा"], ["कैसे"]])
        self.assertEqual([w for w, _l, _k in self.got("कहा—मेरा")], [["कहा"], ["मेरा"]])

    def test_the_translations_name(self):
        self.assertIn((["सोना"], "सोना", "name"), self.got("सोना फिर", names=["Sona"]))
        self.assertIn((["सोना"], "सोना", "word"), self.got("सोना फिर", names=["Tom"]))
        self.assertIn((["दुलारे"], "दुलारे", "name"), self.got("कि दुलारे", names=["Dulaire"]))


class ArabicHost(Base):
    """The ar-en read's groups D and H (TODOs/a0.8.7-eval/ar-en/REPORT.md): the word under its clitics as the
    analyzer reads it wins over a content word of the same bare letters (وهل: هل, never «to be weak»; قد the
    particle; فسُرّ: سر; ألمَ: ألم «pain», no لم; نعم «yes», the dictionary's sixth entry); with no analyzer a
    proclitic before a particle of the closed list is that particle; the hamza written without it is found (الا:
    إلا)."""

    def setUp(self):
        super().setUp()
        _add("ar", [(1101, "وهل", "verb", "to be weak", []), (1102, "هل", "particle", "is it?", []),
                    (1103, "قد", "verb", "to cut into strips", []), (1104, "قد", "particle", "already", []),
                    (1105, "فسر", "verb", "to explain", []), (1106, "سر", "verb", "to gladden", []),
                    (1107, "ألم", "noun", "pain", []), (1108, "لم", "verb", "to gather", ["ألم"], "form"),
                    (1109, "نعم", "verb", "to live in comfort", []), (1110, "نعم", "verb", "to be soft", []),
                    (1111, "نعم", "verb", "to pulverize", []), (1112, "نعم", "noun", "cattle", []),
                    (1113, "نعم", "adv", "yes", []), (1114, "إلا", "conj", "except", []),
                    (1115, "فلا", "noun", "valley", []), (1116, "لا", "particle", "not", []),
                    (1117, "لم", "particle", "did not", []), (1118, "أمامي", "adj", "frontal", []),
                    (1119, "أمام", "prep", "in front of", []), (1120, "ذهب", "verb", "to go", []),
                    (1121, "أذهب", "verb", "to make go", []), (1122, "كذلك", "adv", "likewise", []),
                    (1123, "ذل", "noun", "humiliation", [])])

    def lemma(self, s, rows=None):
        a = parsed("ar", s, rows) if rows else None
        u = glossunits.units("ar", s, analysis=a)[0]
        head = glossunits.lookup._conn("ar").execute("SELECT sense FROM entry WHERE id = ?",
                                                     ((u["entry"] or {}).get("id"),)).fetchone()
        return u["lemma"], head[0] if head else None

    def test_the_analyzers_host(self):
        self.assertEqual(self.lemma("وهل", [("وهل", "هَلْ", "PART", None, "root")]), ("هل", "is it?"))
        self.assertEqual(self.lemma("قد", [("قد", "قَدْ", "PART", None, "root")]), ("قد", "already"))
        self.assertEqual(self.lemma("فسُرّ", [("فسُرّ", "سَرَّ", "VERB", None, "root")]), ("سر", "to gladden"))
        self.assertEqual(self.lemma("ألمَ", [("ألمَ", "أَلَم", "NOUN", None, "root")]), ("ألم", "pain"))
        self.assertEqual(self.lemma("نعم", [("نعم", "نَعَمْ", "PART", None, "root")]), ("نعم", "yes"))

    def test_what_the_reader_found_wrong(self):
        # the question's أ before لم, though the analyzer reads a verb; a reading that cuts the word (أمام + me) before
        # the whole word's adjective; the imperative's alef of joining is no hamza; the dictionary's whole function
        # word stands against a reading that splits it
        self.assertEqual(self.lemma("ألم", [("ألم", "أَلِمَ", "VERB", None, "root")]), ("لم", "did not"))
        import dataclasses
        a = parsed("ar", "أمامي", [("أمامي", "أَمَامِيّ", "NOUN", None, "root")])
        t = a.tokens[0]
        cut = (dataclasses.replace(t.words[0], id="s0.w0", lemma="أَمَامَ", upos="ADP", end=t.start + 4),
               dataclasses.replace(t.words[0], id="s0.w1", lemma="هُوَ", upos="PRON", start=t.start + 4))
        a = dataclasses.replace(a, tokens=(dataclasses.replace(t, syntax=cut),))
        u = glossunits.units("ar", "أمامي", analysis=a)[0]
        self.assertEqual(u["lemma"], "أمام")
        self.assertEqual(self.lemma("اذهب", [("اذهب", "ذَهَبَ", "VERB", None, "root")]), ("ذهب", "to go"))
        self.assertEqual(self.lemma("كذلك", [("كذلك", "ذَلّ", "NOUN", None, "root")]), ("كذلك", "likewise"))

    def test_with_no_analyzer_a_particle_after_its_clitic(self):
        self.assertEqual(self.lemma("وهل"), ("هل", "is it?"))
        self.assertEqual(self.lemma("فلا"), ("لا", "not"))

    def test_the_hamza_written_without_it(self):
        self.assertEqual(self.lemma("الا"), ("إلا", "except"))


class PersianLeftovers(Base):
    """کارِ with no analyzer was کشتن (the dictionary's note «present, stem» passed the bare-stem guard, and a word
    with the ezafe's kasra is never a verb); اسلیترین was the own dictionary's noun اسلی + -tarin (the degree only on
    an adjective or an adverb); مشتاقانه was مشتاق + the plural -ān + a copula (-āne is the adverb, «-ly»)."""

    def test_kar_with_its_ezafe(self):
        _add("fa", [(1401, "کار", "noun", "work", []), (1402, "کشتن", "verb", "to kill", ["کار"], "present, stem"),
                    (1403, "خوب", "adj", "good", ["خوبی"])])
        self.assertEqual(glossunits.units("fa", "کارِ خوبی", analysis=None)[0]["lemma"], "کار")
        self.assertEqual(glossunits.units("fa", "کار خوبی", analysis=None)[0]["lemma"], "کار")

    def test_the_degree_only_on_an_adjective(self):
        from unittest import mock
        import owndict
        own = {"اسلی": [{"headword": "اسلی", "pos": "noun", "id": "fa.wiktionary:1", "via": ""}],
               "زیبا": [{"headword": "زیبا", "pos": "adj", "id": "fa.wiktionary:2", "via": ""}]}
        with mock.patch.object(owndict, "available", return_value=True), \
                mock.patch.object(owndict, "entries", side_effect=lambda code, w, *a, **k: own.get(w, [])):
            glossunits._LOOKED.clear()
            self.assertEqual(glossunits.units("fa", "اسلیترین", analysis=None)[0]["lemma"], "اسلیترین")
            self.assertEqual(glossunits.units("fa", "زیباترین", analysis=None)[0]["lemma"], "زیبا")

    def test_ane_is_the_adverb(self):
        import glossendings
        self.assertEqual(glossendings._fa_peel("انه"), [("انه", ("adverb",))])


class DictsFourJoins(Base):
    """Lane dict's four wrong joins (TODOs/a0.8.7-units/from-dict-joins.md): راه‌اندازی کرد keeps the sentence's
    joiner in its lemma (the dictionary writes راهاندازی کردن); «خاطر نشان کرد» is the dictionary's خاطرنشان کردن,
    never نشان کردن; «عقب نشینی کرد», both nouns the verb's, is عقب‌نشینی کردن, never عقب کردن over نشینی;
    «پخته شده» is no پخته کردن."""

    def setUp(self):
        super().setUp()
        _add("fa", [(1501, "راهاندازی کردن", "verb", "to launch", []), (1502, "راه‌اندازی", "noun", "launch", []),
                    (1503, "خاطرنشان کردن", "verb", "to point out", []), (1504, "خاطر", "noun", "mind", []),
                    (1512, "خاطرنشان", "adj", "noted", []),
                    (1505, "نشان", "noun", "sign", []), (1506, "نشان کردن", "verb", "to mark", []),
                    (1507, "عقب", "noun", "back", []), (1508, "عقب‌نشینی", "noun", "retreat", []),
                    (1509, "پخته", "adj", "cooked", []), (1510, "پخته کردن", "verb", "to cook", []),
                    (1511, "شدن", "verb", "to become", ["شده"])])
        getattr(glossunits, "_FA_HEADS", {}).clear()

    def lemmas(self, s, rows):
        return [u["lemma"] for u in glossunits.units("fa", s, analysis=parsed("fa", s, rows))]

    def test_the_sentences_joiner(self):
        s = "راه\u200cاندازی کرد"
        self.assertIn("راه\u200cاندازی کردن", self.lemmas(s, [("راه\u200cاندازی", "راه\u200cاندازی", "NOUN", 1,
                                                                   "compound:lvc"), ("کرد", "کرد#کن", "VERB", None, "root")]))

    def test_a_closed_noun_written_apart(self):
        s = "خاطر نشان کرد"
        got = self.lemmas(s, [("خاطر", "خاطر", "NOUN", 1, "nmod:poss"), ("نشان", "نشان", "NOUN", 2, "compound:lvc"),
                              ("کرد", "کرد#کن", "VERB", None, "root")])
        self.assertIn("خاطرنشان کردن", got)
        self.assertNotIn("نشان کردن", got)

    def test_two_nouns_of_one_light_verb(self):
        s = "عقب نشینی کرد"
        got = self.lemmas(s, [("عقب", "عقب", "NOUN", 2, "compound:lvc"), ("نشینی", None, "NOUN", 2, "compound:lvc"),
                              ("کرد", "کرد#کن", "VERB", None, "root")])
        self.assertIn("عقب\u200cنشینی کردن", got)
        self.assertNotIn("عقب کردن", got)

    def test_a_participle_adjective(self):
        s = "پخته شده"
        got = self.lemmas(s, [("پخته", "پخته", "ADJ", None, "root"), ("شده", "کرد#کن", "AUX", 0, "cop")])
        self.assertNotIn("پخته کردن", got)


class Certainty(unittest.TestCase):
    """Every unit says how sure it is (the span lane reads it): certainty exact | parse | form | guessed, and
    senses_one."""

    def test_the_grades(self):
        needs_dictionaries(self, "es", "fa")
        s = "Nos vemos el fin de semana y me di cuenta de todo."
        u = {x["lemma"]: x for x in glossunits.units("es", s, analysis=None)}
        self.assertEqual(u["fin de semana"]["certainty"], "exact")
        self.assertEqual(u["darse cuenta"]["certainty"], "form")
        self.assertTrue(u["fin de semana"]["senses_one"])
        a = analyzer.analyze("es", s, syntax=True)
        if not (a.ok and any(w.relation for t in a.tokens for w in t.parsed())):
            self.skipTest("no Spanish syntax here")
        u = {x["lemma"]: x for x in glossunits.units("es", s, analysis=a)}
        self.assertEqual(u["darse cuenta"]["certainty"], "parse")
        s = "کتاب‌ها را روی میز گذاشت."
        u = {x["lemma"]: x for x in glossunits.units("fa", s, analysis=glossunits._analysis("fa", s, "auto"))}
        self.assertEqual(u["میز"]["certainty"], "exact")
        self.assertEqual(u["گذاشتن"]["certainty"], "parse")
        for x in glossunits.units("fa", "زیبراخونگ آمد.", analysis=None):
            self.assertIn(x["certainty"], glossunits._GRADE)
            self.assertIn("senses_one", x)


class SurfaceRule(unittest.TestCase):
    """The surface rule (the pages lane's 24 rows, TODOs/a0.8.7-pages/panel-units/worse-rows-surface.md): in an entry of
    several words a grammar word stands as written, and an entry of a part of speech that does not inflect stands
    whole as written; with no analyzer too."""

    REFUSED = [
        ('es', 'De noche, y en las tardes muy oscuras de temporal, entraba la fábrica en gran movimiento.', 'en grande'),
        ('ca', 'I les Xanguetes les corrien totes, armant garola amb tots els pescadors, planyent-se de la dissort dels que no duien res i celebrant amb grans aclamacions i rialles la fortuna dels que havien fet bona pesca.', 'amb tot'),
        ('es', 'Apenas, fuera de la soberana, hubo abatimiento en aquel hogar, pues los niños eran incapaces de darse cuenta de lo que había pasado, y Manuela, la viuda casi sin saberlo, concentraba su vida y su ánimo todos en luchar, al modo de una planta, por la otra vida que llevaba en su seno y aun repitiendo, como un gemido de res herida, que se quería morir.', 'dar cuenta de'),
        ('en', "For that matter it's what everybody else is thinking.", 'I think'),
        ('fr', 'L’histoire du panier l’amusa bien.', 'histoire de'),
        ('fr', 'Haineusement, je lui dis que je comprenais fort bien qu’elle avait des devoirs et que son mari était à la guerre.', 'dire que'),
        ('es', 'En los primeros momentos de su soledad, Subercasaux había contado para criar a sus hijos con la ayuda de una excelente mujer, la misma cocinera que lloró y halló la casa demasiado sola a la muerte de su señora.', 'de suyo'),
        ('es', 'En punto a juegos, las criaturas estaban acordes en reconocer en su padre a un maestro; — particularmente en su modo de correr en cuatro patas, tan extraordinario que los hacía en seguida gritar de risa.', 'a juego'),
        ('es', 'Cuando en la casa temían por la pobre Manuela y todos los cuidados eran para ella, cayó de pronto en cama Ramiro, declarándosele desde luego una pulmonía.', 'y todo'),
        ('es', 'Más allá del Puerto Viejo se extendía, siguiendo la costa, en un espacio de kilómetros y kilómetros, la sucesión de puertos nuevos, donde venían a anclar grandes transatlánticos y buques de carga de todos los mares del planeta.', 'de todo'),
        ('es', 'Uno de los primeros en presentarse fue el duque de Orleáns, hermano del rey de Francia, amigo siempre fiel, que había favorecido su fuga del palacio sitiado.', 'una de'),
        ('fr', 'Elle me dit que je ne m’y prends pas comme il faut ; que je ne fais rien pour les garder et encore moins pour en avoir de nouvelles.', 'de nouveau'),
    ]

    def test_refused(self):
        needs_dictionaries(self, *sorted({code for code, _, _ in self.REFUSED}))
        for code, s, head in self.REFUSED:
            with self.subTest(head=head):
                self.assertNotIn(head, [u["lemma"] for u in glossunits.units(code, s, analysis=None)])

    KEPT = (("fr", "Il est parti à cause du bruit.", "à cause de"),
            ("es", "Me di cuenta de que llovía.", "darse cuenta"),
            ("es", "Nos vemos el fin de semana.", "fin de semana"),
            ("es", "Por supuesto que sí.", "por supuesto"),
            ("de", "Er kam zum Glück rechtzeitig.", "zum Glück"),
            ("en", "By the way, I saw him.", "by the way"),
            ("es", "De repente se fue.", "de repente"))

    def test_kept(self):
        needs_dictionaries(self, *sorted({code for code, _, _ in self.KEPT}))
        for code, s, head in self.KEPT:
            with self.subTest(head=head):
                self.assertIn(head, [u["lemma"] for u in glossunits.units(code, s, analysis=None)])


class DayNames(unittest.TestCase):
    """S-day-names: a capital the dictionary gives a common meaning first (a day, a month, a language, a people, a
    festival) is a word with its meaning, not a name; a person or a place stays a name, and the book's list wins."""

    def setUp(self):
        needs_dictionaries(self, "en", "es", "it")

    def kinds(self, code, s, names=None):
        us = glossunits.units(code, s, analysis=glossunits._analysis(code, s, "auto"), names=names)
        return {" ".join(u["words"]): u["kind"] for u in us}

    def test_the_calendar_and_the_languages(self):
        for code, s, word in (("en", "We met in January and married in June.", "January"),
                              ("en", "We met in January and married in June.", "June"),
                              ("en", "She speaks English and French.", "English"),
                              ("en", "She speaks English and French.", "French"),
                              ("en", "I'm looking forward to seeing you on Monday.", "Monday"),
                              ("es", "Nos vemos en Navidad.", "Navidad"),
                              ("it", "Ci vediamo a Natale.", "Natale")):
            with self.subTest(word=word):
                k = self.kinds(code, s)
                self.assertNotEqual(next(v for w, v in k.items() if word in w.split()), "name")

    def test_people_and_places_stay_names(self):
        k = self.kinds("en", "Mary and John flew from London to Paris.")
        for word in ("Mary", "John", "London", "Paris"):
            with self.subTest(word=word):
                self.assertEqual(next(v for w, v in k.items() if word in w.split()), "name")

    def test_the_books_list_wins(self):
        k = self.kinds("en", "June laughed and ran to the door.", names=["june"])
        self.assertEqual(k["June"], "name")


class BookNames(unittest.TestCase):
    """The book's own names list (the Hindi read on 21a766a2): a word the dictionary has is a name for the whole book
    where in two sentences it does what a person does and the translation writes it capitalised inside a sentence,
    sounding as it (सोना Sona, not «gold»); a vocative or a kinship term is no evidence (भौजी, लहू stay words)."""

    @classmethod
    def setUpClass(cls):
        import analyzer
        if not analyzer.available("hi", syntax=True):
            raise unittest.SkipTest("no Hindi analyzer here")
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "hi-book-names.json"),
                  encoding="utf-8") as f:
            cls.book = [tuple(x) for x in json.load(f)["sentences"]]
        cls.names = glossunits.book_names("hi", cls.book)

    def test_the_list(self):
        self.assertEqual(sorted(self.names), ["विश्वमोहन", "सोना"])

    def unit(self, start, word):
        s = next(x for x, _ in self.book if x.lstrip("\u200b ").startswith(start))
        return next(u for u in glossunits.units("hi", s, analysis=glossunits._analysis("hi", s, "auto"),
                                                names=self.names) if word in " ".join(u["words"]))

    def test_the_names_through_the_book(self):
        # (the r21 rows: 105, 113, 115, 119, 141 सोना; 107, 117 (two words), 145 विश्वमोहन)
        for start, word in (("फैजू वहीं", "सोना"), ("सोना से पति", "सोना"), ("सोना ने स्वप्न", "सोना"),
                            ("सोना ने फिर", "सोना"), ("सोना ने भय", "सोना"), ("विश्वमोहन ने सोचा", "विश्वमोहन"),
                            ("विश्व मोहन ने", "विश्व"), ("निभाया कर", "विश्वमोहन")):
            with self.subTest(start=start):
                self.assertEqual(self.unit(start, word)["kind"], "name")

    def test_the_words_stay_words(self):
        # (126 लहू «blood»; 102 भौजी, भौजाई's spelling «sister-in-law», in address: no name for the parse's PROPN)
        self.assertEqual(self.unit("पढ़ने के नाम", "लहू")["kind"], "word")
        self.assertEqual(self.unit("फैजू ने मुस्कुरा", "भौजी")["kind"], "word")

    def test_a_capitalising_language_takes_the_list(self):
        # (German writes every noun with a capital, English opens a sentence with one: Rose the girl, not «rose»)
        for code, s, word in (("de", "Rose lachte und lief zur Tür.", "Rose"), ("en", "Hope said nothing.", "Hope")):
            with self.subTest(word=word):
                us = glossunits.units(code, s, analysis=glossunits._analysis(code, s, "auto"), names=[word.lower()])
                self.assertEqual(next(u for u in us if word in u["words"])["kind"], "name")

    def test_a_language_with_no_signs_takes_the_translation_alone(self):
        saved = glossunits.BOOK_NAME_SIGNS.pop("it")
        try:
            book = [("Dico che Tom è stanco.", "I say that Tom is tired."), ("Ho visto Tom ieri.", "I saw Tom yesterday."),
                    ("Parlo con Tom.", "I talk with Tom."), ("Lui parla francese.", "He speaks French."),
                    ("Studio il francese.", "I study French."), ("Il francese è difficile.", "So French is hard.")]
            self.assertEqual(glossunits.book_names("it", book), ["tom"])
        finally:
            glossunits.BOOK_NAME_SIGNS["it"] = saved

    def test_a_listed_name_takes_in_no_next_word(self):
        # (the count's five worse rows: a word no dictionary has beside a listed name stays apart)
        for code, s, name, nxt in (("ar", "ربح سامي المزيد من المال.", "سامي", "المزيد"),
                                   ("fa", "ماری گقت که بدشانس است.", "ماری", "گقت"),
                                   ("hi", "क्या टॉम मुझें देखना चाहते हैं?", "टॉम", "मुझें")):
            with self.subTest(name=name):
                us = glossunits.units(code, s, analysis=glossunits._analysis(code, s, "auto"), names=[name])
                self.assertEqual(next(u for u in us if name in u["words"])["words"], [name])
        s = "هری پاتر به خانه رفت."
        us = glossunits.units("fa", s, analysis=glossunits._analysis("fa", s, "auto"), names=["هری", "پاتر"])
        self.assertEqual(us[0]["words"], ["هری", "پاتر"])

    def test_an_abbreviation_stays_whole(self):
        # (the unseen count's: डी० एस पी, D.S.P., keeps its पी, never पीना «drink»)
        s = "डी० एस पी साहब आ गए।"
        us = glossunits.units("hi", s, analysis=glossunits._analysis("hi", s, "auto"))
        self.assertTrue(all(u["kind"] == "name" for u in us if "पी" in u["words"]))


class ArabicTextVowels(unittest.TestCase):
    """The vowels the text writes choose the form (diag-b ar-en S-ar-text-vowels): of the forms a spelling can be,
    the one whose sound agrees with every written vowel; where none listed does and the verb opens on a damma, the
    passive the text writes, in the word's endings."""

    CASES = (
        # (rafii's sentences, the chunks of diag-b's rows)
        ('ومن طبيعة الكلام إذا أثر في النفس، أن ينتظم في مثل الحقائق الصغيرة التي تُلقَى للحفظ;',
         'تُلقَى', 'ألقى', 'passive'),                                   # 93: tulqā, no talaqqā «to receive»
        ('وأعلميها أننا لسنا على غارة نُغيِرُها، بل على نفوس نُغيِّرُها.', 'نُغيِرُها', 'أغار', None),   # 99: «we raid»
        ('وأعلميها أننا لسنا على غارة نُغيِرُها، بل على نفوس نُغيِّرُها.', 'نُغيِّرُها', 'غير', None),   # «we change»
        ('بل بقوّة الروح الدينية التي جعلها الإسلامُ مادة منفجرةَ تُشْبه الدينامِيتَ قبل أن يُعرفَ الدينامِيت!',
         'يُعرفَ', 'عرف', 'passive'),                                    # 71: «was known», no «it knew»
        ('وعند أبي أنهم بهذه الأخيرة سيملكون الدنيا; فلن تُقهرَ أمة عقيدتُها أن الموتَ أوسعُ الجانبين وأسعدُهما.',
         'تُقهرَ', 'قهر', 'passive'),                                    # 89: «will not be defeated»
        # (the count's: a lone damma the parse reads passive is the passive, never form IV; the ending's vowel alone
        # writes no passive)
        ('ترى منظمة هيومن رايتس ووتش أن القانون لن يُكتب له النجاح إلا إذا تجاوز العقبات.', 'يُكتب', 'كتب', 'passive'),
        ('الولد يأكلُ التفاحة.', 'يأكلُ', 'أكل', None),
        ('أكلتُ الخبز.', 'أكلتُ', 'أكل', None),
        ('حُرقت الغابة كلها.', 'حُرقت', 'حرق', 'passive'),
        ('لَا تَبِتْ عَنْ غَيْرِ وَصِيَّةٍ إنْ كُنْت مِنْ جِسْمِك فِي صِحَّةٍ', 'كُنْت', 'كان', None),   # kuntu «I was»
        # (an opening vowel is its hamza's: unammi never agrees with the text's أَ)
        ('ومن طبيعة الكلام أَنَمُّ على صاحبه من ملامحه.', 'أَنَمُّ', 'نم', None),
        ('أُطلق سراح آرمون في 21 يونيو/حزيران ، لكن أُعيد اعتقاله في 19 سبتمبر/أيلول و وُضع تحت المراقبة القضائية، مع مصادرة جواز سفره .', 'أُطلق', 'أطلق', 'passive'),   # ʔuṭliqa «was launched», no طلّق «I divorce»
    )

    def setUp(self):
        import analyzer
        if not analyzer.available("ar", syntax=True):
            self.skipTest("no Arabic analyzer here")

    def test_each(self):
        for s, word, lemma, voice in self.CASES:
            with self.subTest(word=word):
                r = glossunits.read("ar", s)
                w = next(x for x in r["words"] if x["word"] == word)
                self.assertEqual(w["lemmas"][0], lemma)
                form = (w.get("endings") or {}).get("form") or ""
                self.assertEqual("passive" in form, voice == "passive", form)

    def test_unvowelled_is_untouched(self):
        # (no vowel written: the look-up's order, and no passive)
        w = next(x for x in glossunits.read("ar", "قبل أن يعرف الديناميت")["words"] if x["word"] == "يعرف")
        self.assertNotIn("passive", (w.get("endings") or {}).get("form") or "")


class ArabicVerbalNoun(unittest.TestCase):
    """A verb's verbal noun or participle is listed as itself (diag-b ar-en S-ar-noun-pronoun): named as written,
    filed under its verb's entry with the dictionary's relation; a verb's headword + pronoun read a noun (after كيف,
    or with its case vowel written) is the verbal noun, its pronoun the noun's."""

    CASES = (
        ('أي عناء', 'عناء', 'عناء', 'عنى', 'verbal noun'),                       # 30: «hardship», no «to suffer»
        ('أو هناء.', 'هناء', 'هناء', 'هنأ', 'verbal noun'),                     # 112
        ('خاطف أيتها العذراء المسكينة!', 'خاطف', 'خاطف', 'خطف', 'participle'),    # 76: «abductor, snatching»
        ('كيف ظنها بنا؟', 'ظنها', 'ظن', 'ظن', 'verbal noun'),                    # 97: «her opinion»
        ('قلت: ظنُّها بفعلِ رجل كريم يأمره اثنان:', 'ظنُّها', 'ظن', 'ظن', 'verbal noun'),   # 98
    )

    def setUp(self):
        import analyzer
        if not analyzer.available("ar", syntax=True):
            self.skipTest("no Arabic analyzer here")

    def test_each(self):
        for s, word, lemma, under, rel in self.CASES:
            with self.subTest(word=word):
                u = next(x for x in glossunits.units("ar", s, analysis=glossunits._analysis("ar", s, "auto"))
                         if word in x["words"])
                self.assertEqual(u["lemma"], lemma)
                self.assertEqual((u["entry"] or {}).get("headword"), under)
                self.assertIn(rel, u.get("note") or "")

    def test_the_pronoun_is_the_nouns(self):
        w = next(x for x in glossunits.read("ar", "كيف ظنها بنا؟")["words"] if x["word"] == "ظنها")
        self.assertEqual([p["key"] for p in w["endings"]["pieces"]], ["her"])

    def test_the_verb_stays_a_verb(self):
        # (قال إنه ظنها صادقة: «he thought her truthful», the verb and its object)
        w = next(x for x in glossunits.read("ar", "قال إنه ظنها صادقة.")["words"] if x["word"] == "ظنها")
        self.assertEqual(w["pos"], "verb")
        self.assertEqual([p["key"] for p in w["endings"]["pieces"]], ["her-obj"])


class ArabicWholeForm(unittest.TestCase):
    """A form the dictionary lists whole (its own entry, or its form table's row as written) stands against the
    analyzer's cut into a clitic + rest; a host only a name against the look-up's common word; a word found as
    written keeps its spelling (no hamza fold); the text's fatha orders the seats (آ before إ); of the entries the
    vowelled lemma sounds as, the analyzer's part of speech (diag-b's ar-en rows and the pages lane's panel rows)."""

    CASES = (
        ('ثم إنهما مغفلان - ولا مؤاخذة - فتعالي نسأل أولاً الحارس الذي كان هنا متى رآها آخر مرة فقد خطرت لي فكرة أرجو من ورائها خيراً كثيراً وراحة تامة).', 'فكرة', 9043),
        ('ثم إنهما مغفلان - ولا مؤاخذة - فتعالي نسأل أولاً الحارس الذي كان هنا متى رآها آخر مرة فقد خطرت لي فكرة أرجو من ورائها خيراً كثيراً وراحة تامة).', 'لي', 850),
        ('لعرفتم أن الشرلكمزي نسبة إلى شرلوك هولمز) فقالت زوجتي وهي تضع كفها على فمي: (طيب اسكت بقى!).', 'فمي', 429),
        ('فقلت: (وهبيني فعلت ذلك فهل كنت تحسبين أني شرطي أو بوليس سري؟؟', 'شرطي', 8345),
        ('والعجيبُ يا مارية، أن هذا النبي قد خذله قومُه وناكروه وأجمعوا على خلافِه، فكان في ذلك كالمسيح، غير أن المسيحَ انتهى عند ذلك; أما هذا فقد ثبت ثباتَ الواقع حين يقع; لا يرتدُّ ولا يتغير; وهاجرَ من بلده، فكان ذلك اْول خُطَا الحقيقةِ التي أعلنت أنها ستَمشي في الدنيا، وقد أخذتْ من يومِئذ تمشي.', 'خُطَا', 8270),
        ('فقالت زوجتي لسليم: (بل أكون أنا معك فإني لا أكاد أطيق مزحه في هذه الساعات.', 'فإني', 2659),
        ('فضحك الرجل وجرتني لولو وهي تحتج.', 'فضحك', 4580),
        ('فقالت زوجتي أخيراً، وألقت ما بيدها - وكان شيئاً تطرزه - أو لا أدري ماذا تصنع به -: (إني لست اليوم كفئاً لك ولهزلك، فاسكت من فضلك!).', 'اليوم', 5878),
        ('وطائفة أخرى تثقفت ثقافة أجنبية بحتة يعرفون آخر ما وصلت إليه نظريات العلم في الطبيعة والكيمياء والرياضة.', 'إليه', 12677),
        ('ولا يتسنى لنا أن ننهض إلا بهم، ولا نسلك الطريق إلا على ضوئهم.', 'نسلك', 1696),
        ('إن بي حاجة إلى الشعور بأني لست أحلم وأن هذا ليس كابوساً.', 'لست', 1865),
        ('بارك الله فيهما من لصين جريئين!', 'لصين', 11355),
        ('كان يحترم الاَباءِ والأجداد.', 'الاَباءِ', 329),
        # the unseen count's (ar-fresh): the whole stands only against a clitic cut, and fits the analyzer's reading
        ('غير أن الأزمة نفسها تطال آلاف كبار السن في أمريكا اللاتينية.', 'كبار', 3165),
        ('أدركت أيضًا شركة إدارة النفايات أن البيانات من الممكن أن تكون مفيدة في عملها.', 'تكون', 2712),
        ('أثارت قصة ماريكارمن، السيدة المدريدية البالغة من العمر 87 عامًا، قضية كبيرة.', 'السيدة', 8316),
        ('وأنا رأسي يكاد يطير مذ عرفت أن هذه الطباخة الكريهة الوجه قد تخلت عنا.', 'رأسي', 321),
        ('وقامت مجموعة من أربعة شُبَّان من بينهم راميش وراين ومانجول وأريم والتي عُرفت باسم رالفا بجولة في نيبال.', 'باسم', 122),
        ('فأعتقلُ رِجلَه برجلي، فأدفعُه.', 'برجلي', 301),
    )

    def setUp(self):
        import analyzer
        if not analyzer.available("ar", syntax=True):
            self.skipTest("no Arabic analyzer here")

    def test_each(self):
        for s, word, eid in self.CASES:
            with self.subTest(word=word):
                u = next(x for x in glossunits.units("ar", s, analysis=glossunits._analysis("ar", s, "auto"))
                         if word in x["words"])
                self.assertEqual((u.get("entry") or {}).get("id"), eid, u["lemma"])


class PackNeverBeatsTheWord(unittest.TestCase):
    """A pack's attested compound never beats the entry spelled as the sentence's word: «آشنا کردم» is آشنا کردن,
    never the pack's شنا کردن (the look-up's peel of آشنا)."""

    def test_the_peel_is_not_attested(self):
        L = glossunits.languages.get_or_default("fa")
        w = {"word": "آشنا", "fold": "آشنا", "lemmas": ["آشنا", "شنا"], "_parse": [], "_hits": [{"pos": "adj"}]}
        packs = {"شنا کردن", "آشنا کردن"}
        self.assertFalse(glossunits._attested("شنا کردن", packs, [w], [0], L))
        self.assertTrue(glossunits._attested("آشنا کردن", packs, [w], [0], L))

    def test_a_verb_written_inflected_keeps_it(self):
        L = glossunits.languages.get_or_default("en")
        w = {"word": "gave", "fold": "gave", "lemmas": ["give"], "_parse": [], "_hits": [{"pos": "verb"}]}
        self.assertTrue(glossunits._attested("give up", {"give up"}, [w], [0], L))

    def test_in_the_sentence(self):
        needs_dictionaries(self, "fa")
        old = glossunits.pack_compounds
        glossunits.pack_compounds = lambda code: {"شنا کردن"}
        try:
            u = [x for x in glossunits.units("fa", "من حماقت کردم شما را با هم آشنا کردم.")
                 if "آشنا" in x["words"]]
            self.assertEqual(u[0]["lemma"], "آشنا کردن")
        finally:
            glossunits.pack_compounds = old


class ElidedIsNoName(unittest.TestCase):
    """An elided word with the curly apostrophe (J’, s’, m’, t’, n’, jusqu’, C’) is its full word, never a name,
    whatever the parse says (eval-b fr-en group N: «J’avais peur» "J' was afraid"; C’ the head CE "EC")."""

    def setUp(self):
        import analyzer
        if not analyzer.available("fr", syntax=True):
            self.skipTest("no French analyzer here")

    CASES = (("J’avais peur.", "J’", "je"), ("comme s’il m’avait dit", "s’", "se"),
             ("comme s’il m’avait dit", "m’", "me"), ("il faut que tu t’en ailles", "t’", "te"),
             ("Je n’ai jamais pu le dire.", "n’", "ne"), ("Il alla jusqu’à la maison.", "jusqu’", "jusque"),
             ("Elle s’est déplacée.", "s’", "se"), ("C’est ma mère.", "C’", "ce"))

    def test_the_eight_forms(self):
        for s, word, full in self.CASES:
            with self.subTest(s=s, word=word):
                r = glossunits.read("fr", s)
                w = next(x for x in r["words"] if x["word"] == word)
                self.assertNotEqual(w.get("upos"), "PROPN")
                self.assertNotIn(w.get("pos"), ("name", "propn"))
                self.assertEqual(w["lemmas"][0], full)
                u = next(x for x in glossunits.units("fr", s) if word in x["words"])
                self.assertNotEqual(u.get("sort"), "name")
                self.assertNotEqual(u["kind"], "name")

    def test_whatever_the_parse_says(self):
        import analyzer
        import dataclasses
        for s, word, full in (("J’avais peur.", "J’", "je"), ("C’est ma mère.", "C’", "ce")):
            with self.subTest(s=s):
                a = analyzer.analyze("fr", s, syntax=True)
                forged = dataclasses.replace(a, tokens=tuple(
                    dataclasses.replace(t, words=tuple(dataclasses.replace(w, upos="PROPN", lemma=t.surface)
                                                       for w in t.words),
                                        syntax=tuple(dataclasses.replace(w, upos="PROPN", lemma=t.surface)
                                                     for w in t.syntax)) if t.surface == word else t
                    for t in a.tokens))
                r = glossunits.read("fr", s, analysis=forged)
                w = next(x for x in r["words"] if x["word"] == word)
                self.assertNotEqual(w.get("upos"), "PROPN")
                self.assertEqual(w["lemmas"][0], full)
                u = next(x for x in glossunits.units("fr", s, analysis=forged) if word in x["words"])
                self.assertEqual(u["lemma"], full)
                self.assertNotEqual(u.get("sort"), "name")


class TranslationNameHeard(unittest.TestCase):
    """A name of the translation heard in a Persian word no dictionary has (هاگرید: Hagrid): the consonant table of
    the names is its own, not the Arabic transliteration's (19e90629 had shadowed it)."""

    def test_the_names_table_is_persian_consonants(self):
        self.assertEqual(glossunits._AR_SOUND.get("ه"), "h")
        self.assertEqual(glossunits._AR_SOUND.get("گ"), "g")
        self.assertEqual(glossunits._AR_SOUND.get("و"), "v")

    def test_hagrid_heard(self):
        self.assertTrue(glossunits._heard("هاگرید", "Hagrid"))
        needs_dictionaries(self, "fa")
        u = [x for x in glossunits.units("fa", "آنگاه به سوی پروفسور مک‌گونگال و هاگرید بازگشت.",
                                          names=["Hagrid", "McGonagall", "Professor"]) if x["words"] == ["هاگرید"]]
        self.assertEqual((u[0]["kind"], u[0].get("name_by")), ("name", "names"))


class ShodanIsNoKardan(Base):
    """A form of شدن is never read as کردن (the reuse lane's 300 sentences: خاموش شد, مجبور شده, تقویت شود came out
    خاموش کردن, مجبور کردن, تقویت کردن, as the analyzer lemmatizes شد as کرد#کن): X شدن is one unit, the
    dictionary's where it has it, else X شدن with `passive_of` the X کردن entry and a note for the gloss; a word no
    dictionary has with either light verb stays itself."""

    def setUp(self):
        super().setUp()
        _add("fa", [(1201, "خاموش", "adj", "silent, extinguished", []),
                    (1202, "خاموش کردن", "verb", "to turn off", []),
                    (1203, "مجبور", "adj", "forced", []), (1204, "مجبور کردن", "verb", "to force", []),
                    (1205, "تقویت", "noun", "strengthening", []), (1206, "تقویت کردن", "verb", "to strengthen", []),
                    (1207, "شدن", "verb", "to become", ["شد", "شود"]), (1208, "بیدار", "adj", "awake", []),
                    (1209, "بیدار شدن", "verb", "to wake up", []), (1210, "معلم", "noun", "teacher", [])])

    def units(self, s, rows):
        return glossunits.units("fa", s, analysis=parsed("fa", s, rows))

    def test_the_three_of_the_reuse_lane(self):
        for s, rows, head in (
                ("خاموش شد", [("خاموش", "خاموش", "ADJ", None, "root"), ("شد", "کرد#کن", "AUX", 0, "cop")],
                 "خاموش"),
                ("مجبور شده", [("مجبور", "مجبور", "ADJ", None, "root"), ("شده", "کرد#کن", "AUX", 0, "cop")],
                 "مجبور"),
                ("تقویت شود", [("تقویت", "تقویت", "NOUN", None, "root"), ("شود", "کرد#کن", "AUX", 0, "cop")],
                 "تقویت")):
            us = self.units(s, rows)
            lemmas = [u["lemma"] for u in us]
            self.assertNotIn(head + " کردن", lemmas, s)
            u = next(u for u in us if u["lemma"] == head + " شدن")
            self.assertEqual((u["kind"], u["entry"], u["passive_of"]["headword"]),
                             ("compound-verb", None, head + " کردن"))
            self.assertIn("passive", u["note"])

    def test_the_dictionarys_own(self):
        us = self.units("بیدار شد", [("بیدار", "بیدار", "ADJ", None, "root"), ("شد", "کرد#کن", "AUX", 0, "cop")])
        self.assertEqual([(u["lemma"], (u["entry"] or {}).get("headword"), u.get("passive_of")) for u in us],
                         [("بیدار شدن", "بیدار شدن", None)])

    def test_become_stays(self):
        us = self.units("معلم شد", [("معلم", "معلم", "NOUN", None, "root"), ("شد", "کرد#کن", "AUX", 0, "cop")])
        self.assertEqual([u["lemma"] for u in us], ["معلم", "شدن"])


class LightVerbNounWithItsOwnWord(Base):
    """The parse's light verb (rule 3) is no compound when the noun's own modifier stands between it and the verb:
    «دست بالا می کنیم» is دست بالا کردن, a phrase of three words no dictionary has, never دست کردن (dict's tally,
    126 uses); a noun right before its verb still joins."""

    def lemmas(self, s, rows):
        return [u["lemma"] for u in glossunits.units("fa", s, analysis=parsed("fa", s, rows))]

    def test_a_modifier_of_the_noun_between(self):
        s = "دست بالا می کنیم"
        rows = [("دست", "دست", "NOUN", 3, "compound:lvc"), ("بالا", "بالا", "ADV", 0, "amod"),
                ("می", "می", "NOUN", 0, "nmod:poss"), ("کنیم", "کرد#کن", "VERB", None, "root")]
        self.assertNotIn("دست کردن", self.lemmas(s, rows))

    def test_its_complement_between_stands(self):
        # (the real «تسلیم وی کنم», surrender to him, in the fixture's words)
        s = "دست وی کنم"
        rows = [("دست", "دست", "NOUN", 2, "compound:lvc"), ("وی", "وی", "PRON", 0, "nmod"),
                ("کنم", "کرد#کن", "VERB", None, "root")]
        self.assertIn("دست کردن", self.lemmas(s, rows))

    def test_side_by_side_stands(self):
        s = "دست کردیم"
        rows = [("دست", "دست", "NOUN", 1, "compound:lvc"), ("کردیم", "کرد#کن", "VERB", None, "root")]
        self.assertIn("دست کردن", self.lemmas(s, rows))


class UnjoinedRefused(Base):
    """With the analyzer, a match its parse does not join (no compound, light verb or fixed arc between the pieces)
    is refused when it has a gap or a piece in another shape than the entry's (core's turn 3: «gözleri bana döndü»
    is no gözü dönmek); a pronoun's clitic or a possessive of another person is the entry's own shape."""

    def lemmas(self, code, s, rows):
        return [u["lemma"] for u in glossunits.units(code, s, analysis=parsed(code, s, rows))]

    def test_another_number_and_a_gap_are_refused(self):
        s = "gözleri bana döndü"
        rows = [("gözleri", "göz", "NOUN", 2, "nsubj"), ("bana", "ben", "PRON", 2, "obl"),
                ("döndü", "dön", "VERB", None, "root")]
        self.assertNotIn("gözü dönmek", self.lemmas("tr", s, rows))

    def test_the_entrys_own_shape_side_by_side_stands(self):
        s = "gözü döndü"
        rows = [("gözü", "göz", "NOUN", 1, "nsubj"), ("döndü", "dön", "VERB", None, "root")]
        self.assertIn("gözü dönmek", self.lemmas("tr", s, rows))

    def test_a_possessive_of_another_person_is_the_same_shape(self):
        L = glossunits.languages.get_or_default("tr")
        R = glossunits.recipe("tr")
        self.assertTrue(glossunits._same_piece(L, R, {"fold": "ödümüz", "lemmas": ["öd"]}, "ödü"))
        self.assertTrue(glossunits._same_piece(L, R, {"fold": "hoşumuza", "lemmas": []}, "hoşuna"))
        self.assertFalse(glossunits._same_piece(L, R, {"fold": "gözleri", "lemmas": ["göz"]}, "gözü"))
        self.assertFalse(glossunits._same_piece(L, R, {"fold": "önüne", "lemmas": ["ön"]}, "öne"))

    def test_a_persian_clitic_is_the_same_shape(self):
        L = glossunits.languages.get_or_default("fa")
        R = glossunits.recipe("fa")
        for word, piece in (("خوابم", "خواب"), ("اسمشو", "اسم"), ("صدام", "صدا")):
            self.assertTrue(glossunits._same_piece(L, R, {"fold": word, "lemmas": [], "_hits": []}, piece), word)
        self.assertFalse(glossunits._same_piece(L, R, {"fold": "مسافران", "lemmas": [], "_hits": []}, "مسافر"))


def hi_parse(sentence, rows):
    """A Hindi parse by hand: rows (word, lemma, upos, head row or None, relation, feats)."""
    toks, at = [], 0
    for n, (word, lemma, upos, head, rel, feats) in enumerate(rows):
        a = sentence.index(word, at)
        at = a + len(word)
        w = analyzer.Word(id="s0.w%d" % n, token="t%d" % n, source="udpipe", lemma=lemma, upos=upos, feats=feats,
                          head=("s0.w%d" % head) if head is not None else None, relation=rel, start=a, end=at,
                          surface=word)
        toks.append(analyzer.Token(id="t%d" % n, start=a, end=at, surface=word, sentence="s0", words=(w,)))
    return analyzer.Result(language="hi", text=sentence, outcome=analyzer.OK, backend="hand",
                           sentences=(("s0", 0, len(sentence)),), tokens=tuple(toks))


class Hindi(Base):
    """Hindi (step 5): the verb group's tense named once on its verb (करता है present, करता था past habitual, जा
    रहा था past progressive, किया था pluperfect), the auxiliaries naming nothing; a noun's plural and oblique, a
    pronoun's possessive and agent; a conjunct verb the parse joins (समाप्त हो); a pronoun is never a name."""

    def names(self, s, analysis=None):
        return [[e["name"] for e in glossendings.endings("hi", "en", u, analysis=analysis, sentence=s)]
                for u in glossunits.units("hi", s, analysis=analysis)]

    def test_the_verb_groups_tense_is_named_once(self):
        self.assertEqual(self.names("काम करता है"), [[], ["present"], []])
        self.assertEqual(self.names("काम करता था"), [[], ["past habitual"], []])
        self.assertEqual(self.names("काम किया था"), [[], ["pluperfect"], []])
        self.assertEqual(self.names("जा रहा था"), [["past progressive"], [], []])
        self.assertEqual([g["kind"] for g in glossunits.groups("hi", "काम करता था")], ["verb-group"])

    def test_a_verb_alone(self):
        self.assertEqual(self.names("किया"), [["past"]])
        self.assertEqual(self.names("करके"), [["having …"]])
        self.assertEqual(self.names("करेगा"), [["fut."]])

    def test_a_nouns_and_a_pronouns_endings(self):
        self.assertEqual(self.names("पुस्तकें"), [["plural"]])
        self.assertEqual(self.names("लड़कों से"), [["plural", "oblique"], []])
        self.assertEqual(self.names("मेरा"), [["my"]])
        self.assertEqual(self.names("तुमने"), [["agent (ने)"]])

    def test_a_conjunct_verb_the_parse_joins(self):
        s = "समय समाप्त हुई"
        a = hi_parse(s, [("समय", "समय", "NOUN", 2, "nsubj", {}), ("समाप्त", "समाप्त", "ADJ", 2, "compound", {}),
                         ("हुई", "हो", "VERB", None, "root", {})])
        self.assertIn("समाप्त होना", [u["lemma"] for u in glossunits.units("hi", s, analysis=a)])

    def test_but_a_noun_object_the_parse_calls_compound_is_no_conjunct_verb(self):
        s = "किताब दे दी"
        a = hi_parse(s, [("किताब", "किताब", "NOUN", 1, "compound", {}), ("दे", "दे", "VERB", None, "root", {}),
                         ("दी", "दे", "AUX", 1, "aux", {})])
        self.assertNotIn("किताब देना", [u["lemma"] for u in glossunits.units("hi", s, analysis=a)])

    def test_a_pronoun_the_parse_calls_a_name_is_no_name(self):
        s = "मेरी केन से"
        a = hi_parse(s, [("मेरी", "मेरी", "PROPN", 1, "flat", {}), ("केन", "केन", "PROPN", None, "root", {}),
                         ("से", "से", "ADP", 1, "case", {})])
        self.assertEqual([u["words"] for u in glossunits.units("hi", s, analysis=a)][:2], [["मेरी"], ["केन"]])

    def test_a_possessive_the_dictionary_lacks_is_its_pronoun(self):
        s = "मेरी केन से"
        a = hi_parse(s, [("मेरी", "मेरी", "PROPN", 1, "compound", {}), ("केन", "केन", "PROPN", None, "root", {}),
                         ("से", "से", "ADP", 1, "case", {})])
        us = glossunits.units("hi", s, analysis=a)
        self.assertEqual((us[0]["words"], us[0]["lemma"]), (["मेरी"], "मैं"))
        self.assertEqual(self.names(s, a)[0], ["my"])

    def test_a_stem_and_its_vector_verb_are_one_compound_verb(self):
        us = glossunits.units("hi", "जला दी")
        self.assertEqual([(u["words"], u["lemma"], u["kind"]) for u in us], [(["जला", "दी"], "जलाना", "compound-verb")])
        self.assertEqual(self.names("जला दी"), [["past"]])

    def test_a_bare_stem_names_nothing_and_sakna_is_can(self):
        self.assertEqual(self.names("जा सकता है"), [["can"], [], []])
        self.assertEqual(self.names("जा सकता था"), [["could"], [], []])

    def test_more_of_the_verb_group(self):
        self.assertEqual(self.names("काम हुई थी"), [[], ["pluperfect"], []])
        self.assertEqual(self.names("ले कर"), [["having …"], []])
        self.assertEqual(self.names("जा कर"), [["having …"], []])
        self.assertEqual(self.names("चाहिए"), [["should"]])

    def test_a_noun_and_the_copula_is_no_compound_verb(self):
        self.assertNotIn("समाप्त होना", [u["lemma"] for u in glossunits.units("hi", "समाप्त है")])

    def test_a_postposition_phrase_names_nothing(self):
        self.assertEqual(self.names("काम के लिए"), [[], []])

    def test_the_anusvara_for_the_candrabindu(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("hi", "जाएंगे")], ["जाना"])

    def test_what_the_reader_found(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("hi", "जन्म से")], ["जन्म", "से"])
        self.assertEqual(self.names("पढ़ो"), [["imperative"]])
        self.assertEqual(self.names("कि पढ़ो"), [[], ["subjunctive"]])
        self.assertEqual(self.names("हैं"), [[]])
        self.assertEqual(self.names("लड़के से"), [["oblique"], []])
        self.assertEqual(self.names("लड़के आए"), [["plural"], ["past"]])
        self.assertEqual([u["lemma"] for u in glossunits.units("hi", "फ़ाहिमा की है")][1], "का")

    def test_a_stative_perfect_with_hua(self):
        self.assertEqual(self.names("बसे हुए हैं"), [["perfect"], [], []])



class Arabic(Base):
    """Arabic (step 5): what the look-up took off named (و and, ب with, لل for + the, ال the, the pronoun after a noun
    her, after a verb him), a verb's tense and every person its unvowelled spelling can be, the mood by the word
    before (لم: the past, أن: subjunctive), the dual; a noun spelled as the word before a verb form of another
    headword (يد is no ودى)."""

    def names(self, s):
        return [[e["name"] for e in glossendings.endings("ar", "en", u, sentence=s)] for u in glossunits.units("ar", s)]

    def test_the_pieces_taken_off(self):
        self.assertEqual(self.names("وكتبوا"), [["and", "they, past"]])
        self.assertEqual(self.names("يدها"), [["her"]])
        self.assertEqual(self.names("الرسالة"), [["the"]])
        self.assertEqual(self.names("بيتها"), [["her"]])
        self.assertEqual(self.names("وبيت"), [["and"]])

    def test_li_before_the_article(self):
        us = glossunits.units("ar", "للسياسة")
        self.assertEqual(us[0]["lemma"], "سياسة")
        self.assertEqual(self.names("للسياسة"), [["for, to", "the"]])

    def test_the_mood_by_the_word_before(self):
        self.assertEqual(self.names("لم يكتب"), [[], ["he, past (لم)"]])
        self.assertEqual(self.names("أن يكتب"), [[], ["he, subjunctive"]])
        self.assertEqual(self.names("يكتب"), [["he, present"]])

    def test_what_the_reader_found(self):
        # an active present the note lists only as a passive indicative; a preposition with its pronoun; she
        self.assertEqual(self.names("يحب"), [["he, present"]])
        self.assertEqual(self.names("عليه"), [["him"]])
        self.assertEqual(self.names("وجدت"), [["I, you, she, past"]])

    def test_every_person_of_the_spelling(self):
        self.assertEqual(self.names("كتبت"), [["I, you, she, past"]])

    def test_will_and_the_dual(self):
        self.assertEqual(self.names("سيذهب"), [["will", "he, present"]])
        self.assertEqual(self.names("كتابين"), [["two (dual)"]])

    def test_a_variety_finds_the_standard_words_too(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("ar", "عايز الرسالة", variety="egy")],
                         ["عايز", "رسالة"])

    def test_a_varietys_forms_listed_whole(self):
        for note, form in (("Egyptian Arabic; first-person future masculine singular", "I, fut."),
                           ("Egyptian Arabic; indicative masculine present singular third-person", "he, present")):
            w = {"word": "هقول", "fold": "هقول", "_via": "as written",
                 "_hits": [{"headword": "قال", "pos": "verb", "note": note}]}
            self.assertEqual(glossendings.of_word("ar.egy", w)["form"], form)

    def test_a_varietys_pieces_at_their_place(self):
        w = {"word": "مابيكتبش", "fold": "مابيكتبش", "_hits": [{"headword": "كتب", "pos": "verb", "note": ""}],
             "_via": "the ما of a negation written onto the verb, then the -š of a negation (ما…ش) taken off"}
        got = glossendings.of_word("ar.egy", w)
        self.assertEqual([(p["key"], p.get("written")) for p in got["pieces"]], [("not", "ما"), ("not-š", "ش")])
        m = dict(w, word="كيكتب", fold="كيكتب", _via="the present's ka- taken off: كيكتب is يكتب")
        self.assertEqual([(p["key"], p.get("written")) for p in glossendings.of_word("ar.mor", m)["pieces"]],
                         [("present-b", "ك")])
        w = dict(w, word="حيكتب", fold="حيكتب", _via="the future's حي- taken off a verb: حيكتب")
        self.assertEqual([(p["key"], p.get("written")) for p in glossendings.of_word("ar.egy", w)["pieces"]],
                         [("will", "حي")])

    def test_a_varietys_ta_marbuta_written_ha(self):
        us = glossunits.units("ar", "حاجه", variety="egy")
        self.assertEqual(us[0]["lemma"], "حاجة")
        self.assertEqual([e["name"] for e in glossendings.endings("ar", "en", us[0], sentence="حاجه", variety="egy")],
                         [])

    def test_a_verbs_prefix_on_a_noun_is_the_preposition(self):
        w = {"word": "بشكل", "fold": "بشكل", "_hits": [{"headword": "شكل", "pos": "noun", "note": ""}],
             "_via": "the present's ب- taken off a verb: بكتب is أكتب"}
        got = glossendings.of_word("ar", w)
        self.assertEqual([p["key"] for p in got["pieces"]], ["with"])

    def test_a_noun_spelled_as_the_word_is_not_another_verbs_form(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("ar", "يد")], ["يد"])



class OtherLanguages(Base):
    """Step 5, Catalan, French, Spanish, German: Italian's endings (the parse's features, else the dictionary's form
    note); German writes its nouns with a capital, so a capital is no name's witness there; a grammar word is never
    a name the dictionary lists first (die is no CIA); a set phrase ending on a preposition takes its contraction
    (al lado del: al lado de)."""

    def names(self, code, s):
        return [[e["name"] for e in glossendings.endings(code, "en", u, sentence=s)] for u in glossunits.units(code, s)]

    def test_a_german_noun_is_no_name(self):
        us = glossunits.units("de", "Das Haus ist rot")
        self.assertEqual([u["kind"] for u in us if u["words"] == ["Haus"]], ["word"])
        self.assertEqual([u["kind"] for u in glossunits.units("de", "Ich sehe Maria") if u["words"] == ["Maria"]],
                         ["name"])

    def test_a_grammar_word_is_no_name(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("de", "die")], ["der"])

    def test_the_form_notes(self):
        self.assertEqual(self.names("de", "kratzt"), [["3sg pres."]])
        self.assertEqual(self.names("de", "Häuser"), [["plural"]])
        self.assertEqual(self.names("es", "hablábamos"), [["1pl imperfect"]])
        self.assertEqual(self.names("es", "casas"), [["plural"]])

    def test_what_the_reader_found(self):
        # a noun spelled as the word before another headword's verb form; the first indicative reading, every
        # person of it; an auxiliary takes its verb
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "casa")], ["casa"])
        w = {"word": "tenía", "fold": "tenía", "_hits": [{"headword": "tener", "pos": "verb", "note":
             "first-person imperfect indicative singular, imperfect indicative singular third-person"}]}
        self.assertEqual(glossendings.of_word("es", w)["form"], "1sg/3sg imperfect")
        w = {"word": "dubta", "fold": "dubta", "_hits": [{"headword": "dubtar", "pos": "verb", "note":
             "imperative second-person singular, indicative present singular third-person"}]}
        self.assertEqual(glossendings.of_word("ca", w)["form"], "3sg pres.")
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "es")], ["ser"])

    def test_the_second_reading(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("de", "ist gebaut")][-1], "bauen")
        self.assertEqual([u["lemma"] for u in glossunits.units("de", "gebaut")], ["gebaut"])   # no auxiliary
        self.assertEqual([u["lemma"] for u in glossunits.units("de", "eine")], ["ein"])
        self.assertEqual([u["lemma"] for u in glossunits.units("de", "mich")], ["ich"])
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "los")], ["los"])
        w = {"word": "va", "fold": "va", "_hits": [{"headword": "anar", "pos": "verb", "note": "present third-person"}],
             "_after": {"word": "dir", "_hits": [{"headword": "dir", "pos": "verb", "note": ""}]}}
        self.assertEqual(glossendings.of_word("ca", w)["form"], "3sg past")
        w = {"word": "hielt", "fold": "hielt",
             "_hits": [{"headword": "halten", "pos": "verb", "note": "past, first-person, preterite, singular, third-person"}]}
        self.assertEqual(glossendings.of_word("de", w)["form"], "1sg/3sg p.r.")
        w = {"word": "deine", "fold": "deine",
             "_hits": [{"headword": "dein", "pos": "det", "note": "feminine, plural, accusative, nominative, singular"}]}
        self.assertEqual(glossendings.of_word("de", w), {})
        for word, note, form in (("volví", "first-person preterite singular", "1sg p.r."),
                                 ("tuvieran", "imperfect plural subjunctive third-person", "3pl subj. imperfect")):
            w = {"word": word, "fold": word, "_hits": [{"headword": "x", "pos": "verb", "note": note}]}
            self.assertEqual(glossendings.of_word("es", w)["form"], form)

    def test_english_from_the_reader(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("en", "snakes")], ["snake"])
        self.assertEqual([u["lemma"] for u in glossunits.units("en", "was")], ["be"])
        self.assertEqual([e["name"] for e in glossendings.endings("en", "en", glossunits.units("en", "was")[0],
                                                                   sentence="was")], ["1sg past"])
        w = {"word": "waiting", "fold": "waiting", "_hits": [{"headword": "wait", "pos": "verb", "note": "gerund"}]}
        self.assertEqual(glossendings.of_word("en", w), {})

    def test_catalans_periphrastic_past_with_the_analyzer(self):
        class P:
            upos, lemma, feats = "AUX", "anar", {"Mood": "Ind", "Tense": "Pres", "Person": "3", "Number": "Sing"}

        class I:
            upos, lemma, feats = "VERB", "dir", {"VerbForm": "Inf"}
        w = {"word": "va", "fold": "va", "_parse": [P()], "_token": None, "_hits": [],
             "_after": {"word": "dir", "_parse": [I()], "_hits": []}}
        self.assertEqual(glossendings.of_word("ca", w)["form"], "3sg past")

    def test_germans_parse_plural_on_a_headword(self):
        class P:
            upos, lemma, feats = "NOUN", "Hinter", {"Number": "Plur", "Case": "Dat"}
        w = {"word": "Haus", "fold": "haus", "_parse": [P()], "_token": None,
             "_hits": [{"headword": "Haus", "pos": "noun", "note": ""}]}
        self.assertEqual(glossendings.of_word("de", w), {})

    def test_a_participle_after_its_auxiliary(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "he escrito")], ["haber", "escribir"])
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "un escrito")], ["un", "escrito"])

    def test_an_elided_word_is_its_own(self):
        words = [w["word"] for w in glossunits._words_of("fr", "Je n'ai pas l'homme qu'il jusqu'à")]
        self.assertEqual(words, ["Je", "n'", "ai", "pas", "l'", "homme", "qu'", "il", "jusqu'", "à"])
        # (a whole the dictionary lists as a verb's form stays one: c'è, esserci; v'era is cut)
        self.assertEqual([w["word"] for w in glossunits._words_of("it", "c'è dell'anno v'era")],
                         ["c'è", "dell'", "anno", "v'", "era"])
        self.assertEqual([w["word"] for w in glossunits._words_of("ca", "l'home")], ["l'", "home"])
        self.assertEqual(glossunits._looked_up("fr", "n'", None).get("via"), "elided (ne)")

    def test_english_from_the_third_reading(self):
        lemmas = lambda s: [u["lemma"] for u in glossunits.units("en", s)]
        self.assertEqual(lemmas("the cat"), ["the", "cat"])                         # no thee
        self.assertEqual(lemmas("I saw"), ["I", "see"])                             # a past after its subject
        self.assertEqual(glossunits.units("en", "Mary")[0]["kind"], "name")         # no marry
        self.assertEqual(lemmas("did you see"), ["do", "you", "see"])               # no «you see» in a question
        self.assertEqual(lemmas("you see, the cat"), ["you see", "the", "cat"])
        self.assertEqual(lemmas("I am"), ["I", "be"])                               # no «I am»
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "a la casa")], ["a", "la", "casa"])
        self.assertEqual([u["lemma"] for u in glossunits.units("es", "a casa")], ["a casa"])

    def test_a_headword_as_written_is_no_plural(self):
        w = {"word": "casa", "fold": "casa", "_hits": [{"headword": "casa", "pos": "noun", "note": "plural"}]}
        self.assertEqual(glossendings.of_word("es", w), {})

    def test_an_auxiliary_written_onto_a_word_names_nothing_of_it(self):
        mk = lambda n, surf, lemma, upos, feats: analyzer.Word(
            id="s0.w%d" % n, token="t0", source="udpipe", lemma=lemma, upos=upos, feats=feats, head=None,
            relation="", start=0, end=4, surface=surf)
        w = {"word": "I've", "fold": "i've", "_hits": [{"headword": "I've", "pos": "pron", "note": ""}],
             "_parse": [mk(0, "I", "I", "PRON", {}), mk(1, "'ve", "have", "AUX", {"Mood": "Ind", "Tense": "Pres"})],
             "_token": None}
        self.assertEqual(glossendings.of_word("en", w), {})

    def test_a_phrase_ending_on_a_preposition_takes_its_contraction(self):
        self.assertIn("al lado de", [u["lemma"] for u in glossunits.units("es", "al lado del río")])



class Japanese(Base):
    """Japanese (step 5): the sentence cut into words as the look-up cuts it (no spaces to go by), a verb's form by
    its ending and the look-up's tag."""

    def test_the_words_of_an_unspaced_sentence(self):
        self.assertEqual([u["words"] for u in glossunits.units("ja", "昨日本を読んだ。")],
                         [["昨日"], ["本"], ["を"], ["読んだ"]])

    def test_a_particle_is_not_glued_to_the_next_word(self):
        self.assertEqual([u["words"] for u in glossunits.units("ja", "鍵はかかっていなかった")],
                         [["鍵"], ["は"], ["かかっていなかった"]])

    def test_latin_letters_and_figures_are_one_word(self):
        self.assertEqual([u["words"][0] for u in glossunits.units("ja", "Tomは250本")][:3], ["Tom", "は", "250"])
        self.assertEqual(glossunits.units("ja", "Tomは本")[0]["lemma"], "Tom")       # no T
        self.assertEqual(glossunits.units("ja", "Tomは本")[0]["kind"], "name")

    def test_a_verbs_form(self):
        names = lambda s: [[e["name"] for e in glossendings.endings("ja", "en", u, sentence=s)]
                           for u in glossunits.units("ja", s)]
        self.assertEqual(names("読んだ"), [["past"]])
        self.assertEqual(names("食べました"), [["polite (-masu), past"]])
        self.assertEqual(names("してない"), [["not"]])


    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_the_lines_cutter_where_installed(self):
        # SudachiPy cuts where longest match cannot, and a name it tags stays one word
        got = glossunits.units("ja", "ブルックは本を読んだ")
        self.assertEqual([u["words"] for u in got], [["ブルック"], ["は"], ["本"], ["を"], ["読んだ"]])
        self.assertEqual(got[0]["kind"], "name")

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_the_cutters_lemma(self):
        # a page that is only the form's own («past tense of 言う») gives way to the verb the cutter names
        make_dict(lookup.path_for("ja"), [(1, "言った", "verb", "past tense of 言う", []), (2, "言う", "verb", "to say", []),
                                          (3, "彼", "pron", "he", []), (4, "が", "particle", "(subject)", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        got = glossunits.units("ja", "彼が言った")
        self.assertEqual([u["lemma"] for u in got], ["彼", "が", "言う"])

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_a_word_in_kana_is_no_kanji_homograph(self):
        make_dict(lookup.path_for("ja"), [(1, "宵", "noun", "evening", ["よい"]), (2, "良い", "adj", "good", ["よい"]),
                                          (3, "天気", "noun", "weather", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        self.assertEqual([u["lemma"] for u in glossunits.units("ja", "よい天気")], ["良い", "天気"])

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_a_cutters_name_the_dictionary_has_only_by_a_prefix(self):
        # ジョルジョ, カルロッタ: the cutter tags each 固有名詞 and keeps it whole; the look-up's longest prefix
        # (ジョ «the syllable jo», カル «cal») is no lemma of it: a name, its lemma the word itself
        make_dict(lookup.path_for("ja"), [(1, "ジョ", "syllable", "The katakana syllable ジョ (jo).", []),
                                          (2, "カル", "noun", "cal (calorie)", []), (3, "走る", "verb", "to run", []),
                                          (4, "が", "particle", "(subject)", []), (5, "と", "particle", "and", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        got = glossunits.units("ja", "ジョルジョとカルロッタが走った")
        self.assertEqual([(u["lemma"], u["kind"]) for u in got if u["words"][0] in ("ジョルジョ", "カルロッタ")],
                         [("ジョルジョ", "name"), ("カルロッタ", "name")])

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_a_figure_opens_no_name(self):
        # the cutter tags 二十歩 «twenty steps» a surname: a word that opens on a figure stays its figure's word
        make_dict(lookup.path_for("ja"), [(1, "二十", "num", "twenty", []), (2, "庭", "noun", "garden", []),
                                          (3, "に", "particle", "to", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        got = glossunits.units("ja", "庭に二十歩")
        self.assertEqual([(u["lemma"], u["kind"]) for u in got if u["words"][0] == "二十歩"], [("二十", "word")])

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_a_cutters_word_is_kept_where_its_lemma_is_known(self):
        # ありません has no form row; its pieces by longest match are each a word (ありま «Arima», a name; せん «battle»)
        # but the cutter's lemma ある is known: the cutter's word, never a name made of its piece
        make_dict(lookup.path_for("ja"), [(1, "ある", "verb", "to be, to exist", []),
                                          (2, "有馬", "name", "Arima (a surname)", ["ありま"]),
                                          (3, "戦", "noun", "battle", ["せん"]), (4, "本", "noun", "book", []),
                                          (5, "が", "particle", "(subject)", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        got = glossunits.units("ja", "本がありません")
        self.assertEqual([u["words"] for u in got], [["本"], ["が"], ["ありません"]])
        self.assertEqual(got[-1]["lemma"], "ある")

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_a_name_and_its_title_stay_two_words(self):
        # 古賀君: the cutter's morphemes are 古賀 | 君, so the name piece follows them and the title keeps its entry
        # (fresh ja draw: 古賀君 made one name, 君 «-kun» lost from the vocabulary)
        make_dict(lookup.path_for("ja"), [(1, "古賀", "name", "Koga (a surname)", []), (2, "君", "suffix", "-kun", []),
                                          (3, "は", "particle", "(topic)", []), (4, "笑う", "verb", "to laugh", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        self.assertEqual([u["words"] for u in glossunits.units("ja", "古賀君は笑った")][:2], [["古賀"], ["君"]])

    @unittest.skipUnless(__import__("segmenter").available("ja"), "SudachiPy is not installed here")
    def test_the_books_names_by_their_script(self):
        # a katakana run no entry has, in two sentences: a name for the book; a loanword met once is none; a run that
        # is a headword (ラップ) only with a title after it once
        make_dict(lookup.path_for("ja"), [(1, "ラップ", "noun", "wrap; rap", []), (2, "犬", "noun", "dog", []),
                                          (3, "が", "particle", "(subject)", []), (4, "は", "particle", "(topic)", [])])
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        book = ["ペルッチは犬を見た。", "ある日ペルッチが来た。", "ソオダを飲んだ。", "ラップさんが来た。", "ラップは笑った。",
                "ルピタは歩いた。"]
        self.assertEqual(glossunits.book_names("ja", book, analysis=None), ["ペルッチ", "ラップ"])
        self.assertEqual(glossunits.book_names("ja", book[:3] + book[4:], analysis=None), ["ペルッチ"])

    def test_longest_match_without_the_cutter(self):
        old = lookup._cutter_words
        lookup._cutter_words = lambda text, L: []
        try:
            self.assertEqual([u["words"] for u in glossunits.units("ja", "昨日本を読んだ。")],
                             [["昨日"], ["本"], ["を"], ["読んだ"]])
        finally:
            lookup._cutter_words = old


class SpellingOfSeveralPages(Base):
    """A simplified spelling of several traditional pages (发: 發, 髮): the commoner first -- by the frequency list
    where one is installed, else by how much each page says -- never by entry id."""

    def setUp(self):
        super().setUp()
        make_dict(lookup.path_for("zh"), [(1, "髮", "noun", "hair", ["发"]),
                                          (2, "發", "verb", "to send\nto issue\nto develop\nto feel", ["发"]),
                                          (3, "后", "noun", "queen", []), (4, "後", "noun", "behind", ["后"])])
        db = sqlite3.connect(lookup.path_for("zh"))
        db.execute("UPDATE form SET note = 'Simplified-Chinese' WHERE form IN ('发', '后') AND entry_id IN (1, 2, 4)")
        db.commit()
        db.close()
        import corpus
        p = mock.patch.object(corpus, "CORPUS_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)

    def heads(self, w):
        return [h["headword"] for h in lookup.look_up("zh", w)["words"][0]["hits"]]

    def test_by_what_each_page_says_without_a_list(self):
        self.assertEqual(self.heads("发")[:2], ["發", "髮"])




class OtherLanguagesFromTheReview(Base):
    """core's readers on French, Catalan, Arabic and German: the French verb with no subject is the imperative (Ne
    touche pas: never «3sg»), the Catalan personal article is its name's (en Joan, never «in»; en Barcelona is the
    preposition), quina in a question is quin «which», an Arabic jussive only after its particle (تخطط: خطط «to
    plan», no خط), a 1sg imperfective before a form IV spelled the same (أكتب: كتب), werden named by what it does."""

    def setUp(self):
        super().setUp()
        import sqlite3
        make_dict(lookup.path_for("fr"), [(1, "toucher", "verb", "to touch", ["touche", "touchez"]),
                                          (2, "touche", "noun", "key", []), (3, "il", "pron", "he", []),
                                          (4, "pas", "adv", "not", [])])
        make_dict(lookup.path_for("ca"), [(1, "quina", "noun", "fivesome", []),
                                          (2, "quin", "adj", "which, what", ["quina"]),
                                          (3, "Joan", "name", "a male given name, equivalent to English John", []),
                                          (4, "Girona", "name", "Girona (a city of Catalonia)", []),
                                          (5, "ser", "verb", "to be", ["és"]), (6, "viure", "verb", "to live", ["viu"]),
                                          (7, "parlar", "verb", "to speak", ["parla"])])
        db = sqlite3.connect(lookup.path_for("fr"))
        db.execute("UPDATE form SET note = 'first-person indicative present singular, indicative present singular "
                   "third-person' WHERE form = 'touche' AND entry_id = 1")
        db.execute("UPDATE form SET note = 'indicative plural present second-person, imperative plural second-person'"
                   " WHERE form = 'touchez'")
        db.commit()
        db = sqlite3.connect(lookup.path_for("ca"))
        db.execute("UPDATE form SET note = 'feminine, singular' WHERE form = 'quina' AND entry_id = 2")
        db.commit()
        db = sqlite3.connect(lookup.path_for("ar"))
        for eid, head, pos, sense in ((14, "خط", "verb", "to draw a line"), (15, "خطط", "verb", "to plan"),
                                      (16, "أكتب", "verb", "to dictate")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        for form, eid, note in (("تخطط", 14, "active jussive masculine second-person singular, active feminine "
                                              "jussive singular third-person"),
                                ("تخطط", 15, "active imperfective indicative masculine non-past second-person "
                                              "singular, active feminine imperfective indicative non-past singular "
                                              "third-person"),
                                ("أكتب", 1, "active first-person imperfective indicative masculine non-past singular")):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
        db.commit()
        db.close()

    def forms(self, code, s):
        return [(u["lemma"], [e["name"] for e in glossendings.endings(code, "en", u, sentence=s)])
                for u in glossunits.units(code, s, analysis=False)]

    def test_the_french_verb_with_no_subject_is_the_imperative(self):
        self.assertEqual(self.forms("fr", "Ne touche pas.")[1], ("toucher", ["2sg imper."]))
        self.assertEqual(self.forms("fr", "Touchez.")[0], ("toucher", ["2pl imper."]))
        self.assertNotIn("imper.", str(self.forms("fr", "Il touche.")))

    def test_the_catalan_personal_article_is_the_names(self):
        us = glossunits.units("ca", "Parla amb en Joan.", analysis=False)
        self.assertIn(("name", ["en", "Joan"]), [(u["kind"], u["words"]) for u in us])
        us = glossunits.units("ca", "Viu en Girona.", analysis=False)
        self.assertNotIn(["en", "Girona"], [u["words"] for u in us])

    def test_quina_in_a_question_is_which(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("ca", "Quina és?", analysis=False)][0], "quin")

    def test_an_arabic_jussive_only_after_its_particle(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("ar", "تخطط", analysis=False)], ["خطط"])
        self.assertEqual([u["lemma"] for u in glossunits.units("ar", "لم أكتب", analysis=False)][-1], "كتب")

    def test_werden_named_by_what_it_does(self):
        import sqlite3
        db = sqlite3.connect(lookup.path_for("de"))
        db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (20, 'werden', 'verb', 'to become')")
        db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (21, 'kommen', 'verb', 'to come')")
        db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (22, 'kalt', 'adj', 'cold')")
        for form, eid, note in (("werden", 20, ""), ("wird", 20, "present singular third-person"),
                                ("wurde", 20, "first-person past singular, past singular third-person"),
                                ("kommen", 21, ""), ("kalt", 22, "")):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
        db.commit()
        db.close()
        werden = lambda s: next(n for lem, n in self.forms("de", s) if lem == "werden")
        self.assertIn("passive", " ".join(werden("Das Haus wurde gebaut.")))
        self.assertIn("fut.", " ".join(werden("Er wird kommen.")))
        self.assertNotIn("passive", " ".join(werden("Es wird kalt.")))
        self.assertNotIn("fut.", " ".join(werden("Es wird kalt.")))


class PersianLemmasTurn9(Base):
    """From the readers of turn 8: می or نمی written apart from its verb gives the verb its tense (می نویسم: the
    present, never the subjunctive نویسم says alone, and نمی is no نم + «a»); a name the translation gives is the
    name, matched by its sound (Tom: تام), and a letter of the alphabet is no stem; the ی that makes a noun of an
    adjective (با خوشحالی: with happiness) is no «a, one»."""

    def setUp(self):
        Base.setUp(self)
        db = sqlite3.connect(lookup.path_for("fa"))
        for eid, head, pos, sense in ((100, "نوشتن", "verb", "to write"), (101, "تا", "noun", "fold"),
                                      (102, "ت", "character", "the letter te"), (103, "تمام", "adj", "all"),
                                      (104, "خوشحال", "adj", "happy"), (105, "با", "prep", "with"),
                                      (106, "مرد", "noun", "man"), (107, "نم", "noun", "damp"),
                                      (108, "پارک", "noun", "park"), (109, "به", "prep", "to"),
                                      (110, "مار", "noun", "snake")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        for form, eid, note in (("نویسم", 100, "first-person singular subjunctive"),
                                ("نوشتند", 100, "past third-person plural"), ("رفت", 32, "past third-person singular")):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()

    def names(self, s, **kw):
        return [[e["name"] for e in glossendings.endings("fa", "en", u, sentence=s)]
                for u in glossunits.units("fa", s, **kw)]

    def test_a_prefix_written_apart_gives_the_tense(self):
        self.assertEqual(self.names("می نویسم"), [["I, present"]])
        self.assertEqual(self.names("می نوشتند"), [["they, past continuous"]])
        got = self.names("نمی نویسم")
        self.assertEqual(len(got), 1)
        self.assertIn("not", got[0])
        self.assertIn("I, present", got[0])
        self.assertNotIn("a, one", got[0])

    def test_a_name_of_the_translation_by_its_sound(self):
        us = glossunits.units("fa", "تام به پارک رفت", names=["Tom"])
        self.assertEqual((us[0]["kind"], us[0]["lemma"]), ("name", "تام"))
        self.assertEqual(self.names("تام به پارک رفت", names=["Tom"])[0], [])
        us = glossunits.units("fa", "ماری به پارک رفت", names=["Tom", "Mary"])
        self.assertEqual((us[0]["kind"], us[0]["lemma"]), ("name", "ماری"))
        # a word that only looks like it is not the name: تمام has two م
        self.assertNotEqual(glossunits.units("fa", "تمام به پارک رفت", names=["Tom"])[0]["kind"], "name")

    def test_a_letter_is_no_stem(self):
        self.assertNotEqual(glossunits.units("fa", "تام به پارک رفت")[0]["lemma"], "ت")

    def test_the_i_that_makes_a_noun_of_an_adjective(self):
        got = self.names("با خوشحالی رفت")
        self.assertNotIn("a, one", got[1])
        self.assertIn("-ness", got[1])
        # after a noun it is the indefinite: مرد خوشحالی, a happy man
        self.assertIn("a, one", self.names("مرد خوشحالی رفت")[1])


def _fa_parse(text, rows):
    """An analyzer.Result made by hand for `text` split at its spaces: rows of (upos, lemma, relation, head index or
    None), one per word, the parse UDPipe would give (its ids s0.w1 …)."""
    toks, at = [], 0
    for n, (surface, (upos, lemma, rel, head)) in enumerate(zip(text.split(" "), rows)):
        start = text.index(surface, at)
        at = start + len(surface)
        pw = analyzer.Word(id="s0.w%d" % (n + 1), token="t%d" % n, source="udpipe", status="contextual",
                           lemma=lemma, upos=upos, relation=rel, head=None if head is None else "s0.w%d" % (head + 1),
                           start=start, end=at, surface=surface)
        toks.append(analyzer.Token(id="t%d" % n, start=start, end=at, surface=surface, sentence="s0", words=(pw,)))
    return analyzer.Result(language="fa", text=text, outcome=analyzer.OK, backend="udpipe",
                           sentences=(("s0", 0, len(text)),), tokens=tuple(toks))


class PersianLemmasTurn9More(Base):
    """The rest of turn 9's Persian classes: a past's person is its ending; a bare stem and a word after a
    preposition are no verb; an adjective with the indefinite after its noun is no noun of its own; the parse's
    light verb believed only with a noun the dictionary knows with it; two nouns the parse makes one, and the light
    verb after them, one compound verb; the parse's ezafe believed only where the word after hangs from this one;
    a word the parse keeps whole that the look-up reads only as a conjunction and a spoken clitic, a name."""

    names = PersianLemmasTurn9.names

    def setUp(self):
        PersianLemmasTurn9.setUp(self)
        db = sqlite3.connect(lookup.path_for("fa"))
        for eid, head, pos, sense in ((120, "رنگ", "noun", "colour"), (121, "رنگیدن", "verb", "to dye"),
                                      (122, "دید", "noun", "sight"), (123, "بدی", "noun", "badness"),
                                      (124, "بد", "adj", "bad"), (125, "سفر", "noun", "journey"),
                                      (126, "کار", "noun", "work"), (127, "نام", "noun", "name"),
                                      (128, "ثبت", "noun", "record"), (129, "شدن", "verb", "to become"),
                                      (130, "دست", "noun", "hand"), (131, "که", "conj", "that"),
                                      (132, "تو", "pron", "you"), (133, "خانه", "noun", "house"),
                                      (134, "خرید", "noun", "purchase"), (135, "سیب", "noun", "apple")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        for form, eid, note in (("نوشت", 100, "second-person plural imperative, past third-person singular"),
                                ("رنگ", 121, "present stem"), ("دید", 53, "past stem, past third-person singular"),
                                ("شد", 129, "past third-person singular"), ("کرد", 28, "past third-person singular"),
                                ("خرید", 134, "")):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()

    def test_the_past_person_is_its_ending(self):
        self.assertEqual(self.names("او نوشت")[-1], ["he, she, past"])

    def test_a_bare_stem_and_a_word_after_a_preposition_are_no_verb(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "رنگ خانه")][0], "رنگ")
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "به دید من")][1], "دید")

    def test_an_adjective_and_the_indefinite_after_its_noun(self):
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "مرد بدی آمد")][1], "بد")
        self.assertIn("a, one", self.names("مرد بدی آمد")[1])
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "بدی آمد")][0], "بدی")

    def test_the_parse_light_verb_only_with_a_known_noun(self):
        s = "سفر شد"
        a = _fa_parse(s, [("NOUN", "سفر", "compound:lvc", 1), ("VERB", "شد#شو", "root", None)])
        self.assertNotIn("compound-verb", [u["kind"] for u in glossunits.units("fa", s, analysis=a)])
        s = "کار کرد"
        a = _fa_parse(s, [("NOUN", "کار", "compound:lvc", 1), ("VERB", "کرد#کن", "root", None)])
        self.assertEqual([u["kind"] for u in glossunits.units("fa", s, analysis=a)], ["compound-verb"])

    def test_two_nouns_the_parse_makes_one_and_their_light_verb(self):
        s = "دست خرید کرد"
        a = _fa_parse(s, [("NOUN", "دست", "obj", 2), ("NOUN", "خرید", "fixed", 0), ("VERB", "کرد#کن", "root", None)])
        us = glossunits.units("fa", s, analysis=a)
        self.assertEqual([(u["kind"], u["lemma"]) for u in us], [("compound-verb", "دست\u200cخرید کردن")])

    def test_the_parse_ezafe_only_where_the_next_word_hangs_from_this_one(self):
        s = "خانه سیب نوشت"
        held = _fa_parse(s, [("NOUN", "خانه", "nsubj", 2), ("NOUN", "سیب", "nmod:poss", 0), ("VERB", "نوشت", "root", None)])
        apart = _fa_parse(s, [("NOUN", "خانه", "nsubj", 2), ("NOUN", "سیب", "obj", 2), ("VERB", "نوشت", "root", None)])
        kinds = lambda a: [g["kind"] for g in glossunits.groups("fa", s, analysis=a)]
        with mock.patch("wordezafe.ezafe_ends", lambda res: [len("خانه")]):
            self.assertIn("ezafe", kinds(held))
            self.assertNotIn("ezafe", kinds(apart))

    def test_a_conjunction_with_a_spoken_clitic_kept_whole_by_the_parse_is_a_name(self):
        s = "کهم رفت"
        a = _fa_parse(s, [("NOUN", "کهم", "nsubj", 1), ("VERB", "رفت#رو", "root", None)])
        orig = glossunits._looked_up

        def fake(code, word, register):
            if word != "کهم":
                return orig(code, word, register)
            return {"word": word, "via": "by reading it as spoken Persian: -م written straight on a word that ends "
                                         "in a vowel", "kind": "spoken",
                    "hits": [{"headword": "که", "pos": "conj", "note": "", "entry": 131,
                              "spoken": {"kind": "rule", "as": "کهیم", "parts": ["که", "م"]}}]}
        with mock.patch.object(glossunits, "_looked_up", fake):
            us = glossunits.units("fa", s, analysis=a)
        self.assertEqual((us[0]["kind"], us[0]["lemma"]), ("name", "کهم"))
        # پام, a noun and its clitic, stays پا + م
        with mock.patch.object(glossunits, "_looked_up", lambda c, wd, r: dict(fake(c, "کهم", r), word=wd, hits=[
                {"headword": "پا", "pos": "noun", "note": "", "entry": 130,
                 "spoken": {"kind": "rule", "as": "پایم", "parts": ["پا", "م"]}}]) if wd == "پام" else orig(c, wd, r)):
            us = glossunits.units("fa", "پام رفت", analysis=_fa_parse("پام رفت", [("NOUN", "پام", "nsubj", 1),
                                                                                  ("VERB", "رفت#رو", "root", None)]))
        self.assertNotEqual(us[0]["kind"], "name")


class TurkishTurn9(Base):
    """From the readers of turn 8: a noun the dictionary gives as its own nominative is no possessive of a shorter
    word (boyun: neck, no boy + «your») and no verb's form before its clause's end (Sandık geldi: the chest; Öyle
    sandık: we thought); a compound verb's noun is the entry's own (kelam etmek: no kela + «my»); a vowel root
    before -Iyor (bekle: bekl-iyor); -mAdAn «without» one piece; -DIk alone the past's «we»; a pronoun with -lA
    (bununla: bu + with); a postposition spelled as the word (yüzünden); -In before a case in a sentence with no
    «you» the third person's; -mA where the parse has a noun the verbal noun."""

    def setUp(self):
        super().setUp()
        db = sqlite3.connect(lookup.path_for("tr"))
        for eid, head, pos, sense in ((200, "boyun", "noun", "neck"), (201, "boy", "noun", "height"),
                                      (202, "sandık", "noun", "chest"), (203, "sanmak", "verb", "to suppose"),
                                      (204, "gelmek", "verb", "to come"), (205, "kelam", "noun", "word"),
                                      (206, "kela", "noun", "baldness"), (207, "kelam etmek", "verb", "to speak"),
                                      (208, "etmek", "verb", "to do"), (209, "beklemek", "verb", "to wait"),
                                      (210, "gülmek", "verb", "to laugh"), (211, "bu", "det", "this"),
                                      (212, "yüzünden", "postp", "because of"), (213, "yüz", "noun", "face"),
                                      (214, "öyle", "adv", "so")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        for form, eid, note in (("boyun", 201, "nominative possessed-single possessive second-person"),
                                ("sandık", 203, "past plural first-person"), ("geldi", 204, "past third-person singular"),
                                ("kelam", 206, "first-person nominative possessed-single"),
                                ("etti", 208, "past third-person singular"),
                                ("bekliyoruz", 209, "continuative plural first-person"),
                                ("gülmeden", 210, ""), ("güldük", 210, "past plural first-person"),
                                ("yüzünden", 213, "ablative possessed third-person")):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
        db.execute("UPDATE form SET note = 'nominative singular' WHERE form IN ('boyun', 'sandık', 'kelam') AND "
                   "entry_id IN (200, 202, 205)")
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()

    def ends(self, s):
        return [(u["lemma"], [e["name"] for e in glossendings.endings("tr", "en", u, sentence=s)])
                for u in glossunits.units("tr", s)]

    def test_a_nominative_noun_is_no_possessive_and_no_verb_before_the_end(self):
        self.assertEqual(self.ends("boyun ağrıyor")[0], ("boyun", []))
        self.assertEqual(self.ends("Sandık geldi")[0][0], "sandık")
        self.assertEqual(self.ends("öyle sandık")[-1][0], "sanmak")

    def test_the_noun_of_a_compound_verb_is_the_entrys(self):
        self.assertEqual(self.ends("kelam etti"), [("kelam etmek", ["past"])])

    def test_a_vowel_root_before_the_progressive(self):
        self.assertEqual(self.ends("bekliyoruz")[0][1], ["-ing", "we"])

    def test_without_is_one_piece_and_dik_alone_is_the_past(self):
        self.assertEqual(self.ends("gülmeden")[0][1], ["without"])
        self.assertEqual(self.ends("güldük")[0][1], ["past", "we"])

    def test_a_pronoun_with_la_and_a_postposition_as_written(self):
        self.assertEqual(self.ends("bununla"), [("bu", ["with"])])
        self.assertEqual(self.ends("bu yüzünden")[-1], ("yüzünden", []))

    def test_n_before_a_case_with_no_you_is_the_third_person(self):
        table, _n = glossendings.names("en")
        out = {"pieces": [glossendings._piece("-ın", "your", table), glossendings._piece("-da", "in", table)]}
        alone = {"word": "altında", "fold": "altında", "_before": {"word": "su", "fold": "su"}}
        self.assertEqual([p["key"] for p in glossendings._tr_no_you(alone, out, table)["pieces"]], ["his", "in"])
        you = {"word": "altında", "fold": "altında", "_before": {"word": "sen", "fold": "sen"}}
        self.assertEqual([p["key"] for p in glossendings._tr_no_you(you, out, table)["pieces"]], ["your", "in"])

    def test_ma_where_the_parse_has_a_noun_is_the_verbal_noun(self):
        from analyzer_starlang import candidate
        L = glossunits.languages.get_or_default("tr")
        table, _n = glossendings.names("en")
        cands = [candidate(0, "gül", "gül+VERB+NEG+IMP+A2SG", "VERB")]
        noun = analyzer.Word(id="s0.w1", token="t0", source="udpipe", lemma="gül", upos="NOUN", relation="nsubj")
        got = glossendings._tr_analyzed(L, "gülme", cands, noun, table)
        self.assertEqual([p["key"] for p in got["pieces"]], ["verbal noun"])


class SimplifiedCharacters(Base):
    """A simplified character whose page is its traditional one (买: 買, 书: 書): the dictionary's own form row pairs
    them, and letters.variants (the one place for script spellings) says it is that character's other spelling, so the
    page is the character's entry.  Where the character stands for several (发: 發 «to send», 髮 «hair»), every
    candidate is kept and none is certain (eval-b's zh development row: 买, 书, 说 had no entry)."""

    def setUp(self):
        super().setUp()
        make_dict(lookup.path_for("zh"), [(1, "買", "character", "to buy", []), (2, "書", "character", "book", []),
                                          (3, "我", "character", "I", []), (4, "了", "character", "(done)", []),
                                          (5, "發", "character", "to send out", []), (6, "髮", "character", "hair", []),
                                          (7, "他", "character", "he", [])])
        db = sqlite3.connect(lookup.path_for("zh"))
        for form, eid in (("买", 1), ("书", 2), ("发", 5), ("发", 6)):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, "Simplified-Chinese"))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()

    def test_a_simplified_character_has_its_traditional_page(self):
        got = {u["words"][0]: u for u in glossunits.units("zh", "我买了书")}
        self.assertEqual((got["买"]["lemma"], got["买"].get("other_script"), got["买"]["certainty"] != "guessed"),
                         ("买", "買", True))
        self.assertEqual((got["书"]["lemma"], got["书"].get("other_script")), ("书", "書"))

    def test_the_entry_says_the_sound_of_its_other_spelling(self):
        # the headword is the text's 买, the dictionary's sound is the page's 買 (mǎi): the vocabulary line says it
        # (eval-b's zh development row: 说 20 times, 来 18, 问 12 ... with no sound)
        import glossing
        db = sqlite3.connect(lookup.path_for("zh"))
        db.execute("UPDATE entry SET translit = 'mǎi' WHERE id = 1")
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        u = [x for x in glossunits.units("zh", "我买了书") if x["words"][0] == "买"][0]
        self.assertEqual(glossing._word_sound("zh", {"lemma": u["lemma"], "unit": u, "said": ""}), "mǎi")

    def test_a_character_of_several_is_never_sure(self):
        u = [x for x in glossunits.units("zh", "他发") if x["words"][0] == "发"][0]
        self.assertEqual(u["certainty"], "guessed")
        self.assertEqual(set(u.get("candidates") or ()), {"發", "髮"})

    def test_a_page_with_no_meaning_is_no_candidate_and_the_several_are_unsure(self):
        # 远's own page is Wiktionary's "The meaning of this term is uncertain.": 远 is 遠 «far», sure as a form;
        # 叹 / 嘆 is one-to-one (letters says no "one of several"); 后 is 後 «after» or 后 «queen»: unsure
        db = sqlite3.connect(lookup.path_for("zh"))
        for eid, head, sense, simp in ((40, "远", "The meaning of this term is uncertain.", None), (41, "遠", "far", "远"),
                                       (42, "叹", "The meaning of this term is uncertain.", None), (43, "嘆", "to sigh", "叹"),
                                       (44, "后", "queen", None), (45, "後", "after", "后")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, "character", sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
            if simp:
                db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (simp, eid, "Simplified-Chinese"))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        got = {u["words"][0]: u for u in glossunits.units("zh", "他远")}
        self.assertEqual((got["远"]["lemma"], got["远"].get("other_script"), got["远"]["certainty"],
                          got["远"].get("candidates")), ("远", "遠", "form", None))
        got = {u["words"][0]: u for u in glossunits.units("zh", "他叹")}
        self.assertEqual((got["叹"]["lemma"], got["叹"].get("other_script"), got["叹"].get("candidates")),
                         ("叹", "嘆", None))
        got = {u["words"][0]: u for u in glossunits.units("zh", "他后")}
        self.assertEqual((got["后"]["lemma"], got["后"]["certainty"], got["后"].get("candidates")),
                         ("后", "guessed", ["後", "后"]))      # the page shown is the look-up's, made unsure

    @unittest.skipUnless(__import__("segmenter").available("zh"), "the Chinese cutter is not installed here")
    def test_a_verb_and_its_complement_across_bu_or_de_are_one_word(self):
        # the cutter parts 说|不|清, 听|得|懂, 看|不见; the dictionary has each whole (zh.lookup.json "infix_joins");
        # a whole the dictionary has without 不 or 得 between is not this (一个|人 stays two), nor one that crosses
        # a cutter's word (说不清|楚 of 说|不|清楚)
        db = sqlite3.connect(lookup.path_for("zh"))
        for eid, head, simp, sense in ((20, "說不清", "说不清", "cannot say clearly"), (21, "聽得懂", "听得懂", "to understand"),
                                       (22, "看不見", "看不见", "cannot see"), (23, "一個人", "一个人", "alone"),
                                       (24, "說", "说", "to say"), (25, "清楚", "清楚", "clear"), (26, "一個", "一个", "a"),
                                       (27, "人", "人", "person"), (28, "聽", "听", "to listen"), (29, "懂", "懂", "to understand"),
                                       (30, "看", "看", "to look"), (31, "不見", "不见", "not to see"), (32, "不", "不", "not"),
                                       (33, "清", "清", "clear"), (34, "得", "得", "(able)"), (35, "去", "去", "to go")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, "verb", sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
            if simp != head:
                db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (simp, eid, "Simplified-Chinese"))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        words = lambda s: ["".join(u["words"]) for u in glossunits.units("zh", s)]
        self.assertIn("说不清", words("我说不清。"))
        self.assertIn("听得懂", words("你听得懂吗？"))
        self.assertIn("看不见", words("他看不见。"))
        self.assertNotIn("一个人", words("我们一个人去。"))
        self.assertIn("清楚", words("我说不清楚。"))

    def test_the_headword_is_written_as_the_text_writes_it(self):
        # (the coordinator, 12-25) a learner reading simplified text sees 说 as the entry's word, with 說 beside it as
        # its other-script spelling; a character of several keeps the text's spelling, each candidate its own form
        got = {u["words"][0]: u for u in glossunits.units("zh", "我买了书")}
        self.assertEqual((got["买"]["lemma"], got["买"].get("other_script")), ("买", "買"))
        self.assertIsNotNone(got["买"].get("entry"))
        u = [x for x in glossunits.units("zh", "他发") if x["words"][0] == "发"][0]
        self.assertEqual((u["lemma"], u["certainty"], u.get("candidates")), ("发", "guessed", ["發", "髮"]))

    def test_a_grammar_word_and_an_unconfirmed_pair_stay_as_they_were(self):
        db = sqlite3.connect(lookup.path_for("zh"))
        for eid, head, sense in ((8, "瞭", "to understand"), (9, "都", "all"), (10, "嘟", "toot")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, "character", sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", ("都", 10, "Simplified-Chinese"))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        got = {u["words"][0]: u for u in glossunits.units("zh", "他都买了")}
        self.assertNotEqual(got["了"]["certainty"], "guessed")     # 了 the grammar word, never 瞭 «to understand»
        self.assertIsNone(got["都"].get("candidates"))             # 嘟: a pair Unihan does not make


class GrammarWordsNamed(Base):
    """Chinese and Japanese grammar words named by what they do, from the look-up's table (lib/lang/zh.lookup.json,
    ja.lookup.json `grammar`): 把 «(object)», 在 before a verb «-ing (now)», 给 a coverb only with a verb after its
    noun; は «(topic)», を «(object)», an auxiliary only after its verb (読んで いる: -ing); a name in characters
    takes the translation's spelling (汤姆: Tom)."""

    def setUp(self):
        super().setUp()
        make_dict(lookup.path_for("zh"), [(1, "他", "character", "he", []), (2, "在", "character", "at; to exist", []),
                                          (3, "看", "character", "to look", []), (4, "书", "character", "book", []),
                                          (5, "给", "character", "to give", []), (6, "打电话", "character",
                                                                                    "to make a phone call", []),
                                          (7, "我", "character", "I", []), (8, "把", "character", "to hold", []),
                                          (9, "家", "character", "home", []), (10, "唐", "character", "Tang", []),
                                          (11, "木", "character", "tree", [])])
        db = sqlite3.connect(lookup.path_for("zh"))
        db.execute("UPDATE entry SET translit = 'táng' WHERE id = 10")
        db.execute("UPDATE entry SET translit = 'mù' WHERE id = 11")
        db.commit()
        db.close()
        db = sqlite3.connect(lookup.path_for("ja"))
        for eid, head, pos, sense in ((40, "いる", "verb", "to be (animate)"), (41, "猫", "noun", "cat"),
                                      (42, "が", "particle", "but"), (43, "憎い", "adj", "hateful"),
                                      (44, "書く", "verb", "to write")):
            db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
            db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        for form, eid, note in (("読んで", 1, "conjunctive"), ("にくい", 43, "kana spelling"), ("書き", 44, "stem")):
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()

    def named(self, code, s, **kw):
        return [(u["words"][0], [e["name"] for e in glossendings.endings(code, "en", u, sentence=s)])
                for u in glossunits.units(code, s, **kw)]

    def test_chinese_grammar_words(self):
        got = dict(self.named("zh", "我把书"))
        self.assertEqual(got["把"], ["(object)"])
        self.assertEqual(dict(self.named("zh", "他在看书"))["在"], ["-ing (now)"])
        self.assertEqual(dict(self.named("zh", "他在家"))["在"], ["at"])
        self.assertEqual(dict(self.named("zh", "我给他打电话"))["给"], ["to, for"])
        self.assertEqual(dict(self.named("zh", "他给我书"))["给"], [])

    def test_japanese_particles_and_an_auxiliary_after_its_verb(self):
        got = self.named("ja", "猫が本を読んでいる")
        self.assertIn(("が", ["(subject)"]), got)
        self.assertIn(("を", ["(object)"]), got)
        self.assertEqual(got[-1], ("いる", ["-ing, has …"]))
        us = glossunits.units("ja", "書きにくい")
        self.assertEqual(us[-1]["lemma"], "にくい")

    def test_a_name_in_characters_takes_the_translations_spelling(self):
        us = glossunits.units("zh", "唐木看书", names=["Tom"])
        self.assertIn("Tom", [u["lemma"] for u in us])

    def test_to_and_no_after_a_verb_and_a_traditional_character(self):
        verb = {"word": "書く", "fold": "書く", "pos": "verb", "_hits": [{"headword": "書く", "pos": "verb"}]}
        noun = {"word": "猫", "fold": "猫", "pos": "noun", "_hits": [{"headword": "猫", "pos": "noun"}]}
        to = lambda before: glossendings.of_word("ja", {"word": "と", "fold": "と", "_before": before}).get("grammar")
        self.assertEqual(to(verb), "that (quoting); when, if")
        self.assertEqual(to(noun), "and, with")
        self.assertEqual(dict(self.named("zh", "我把書"))["把"], ["(object)"])
        self.assertEqual(dict(self.named("zh", "他嗎"))["嗎"], ["? (yes or no)"])


class TurkishNamesNoDictionaryHas(Base):
    """A capital no dictionary has at all is a name even opening the sentence (Kemal gitti), and Turkish writes a
    name's endings after an apostrophe (Kemal'in: a name, never a suffix chain); a title is none (Sayın, Bey'e)."""

    def test_a_capital_no_dictionary_has(self):
        us = glossunits.units("tr", "Kemal'in kitabı")
        self.assertEqual((us[0]["kind"], us[0]["lemma"]), ("name", "Kemal"))
        us = glossunits.units("tr", "Kemal kitap")
        self.assertEqual(us[0]["kind"], "name")


def _add(code, rows):
    """Rows (id, headword, pos, sense, [forms], note of the forms) into a fixture's dictionary."""
    db = sqlite3.connect(lookup.path_for(code))
    for eid, head, pos, sense, forms, *note in rows:
        db.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
        db.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
        for f in forms:
            db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (f, eid, (note or [""])[0]))
    db.commit()
    db.close()
    lookup._CONNS.__dict__.clear()
    glossunits._LOOKED.clear()


class ACapitalOpeningTheSentence(Base):
    """A word whose only capital is the sentence's is a name only where no dictionary has it in any form: Turkish by
    its lowercase (I ı, İ i), its stem and endings (Zavallının: zavallı + nın) and its circumflexes (Pekala: pekâlâ);
    a word in parts the dictionary has is none (Parlaient-ils); German says nothing by a capital (Kowalczyk)."""

    def setUp(self):
        super().setUp()
        _add("tr", [(300, "zavallı", "adj", "poor", []), (301, "pekâlâ", "adv", "all right", []),
                    (302, "çiftlik", "noun", "farm", [])])
        make_dict(lookup.path_for("fr"), [(1, "parler", "verb", "to speak", ["parlaient"]),
                                          (2, "ils", "pron", "they", []), (3, "dormir", "verb", "to sleep", ["dort"])])
        _add("de", [(300, "schlafen", "verb", "to sleep", ["schläft"])])
        make_dict(lookup.path_for("ca"), [(1, "dormir", "verb", "to sleep", ["dorm"])])
        lookup._CONNS.__dict__.clear()

    def kinds(self, code, s):
        return [(u["words"][0], u["kind"], u["lemma"]) for u in glossunits.units(code, s)]

    def test_turkish_stem_endings_and_circumflex(self):
        self.assertNotEqual(self.kinds("tr", "Zavallının kitap")[0][1], "name")
        self.assertNotEqual(self.kinds("tr", "Çiftlikteki kitap")[0][1], "name")
        self.assertEqual(self.kinds("tr", "Pekala kitap")[0][1:], ("word", "pekâlâ"))
        self.assertEqual(self.kinds("tr", "Kemal kitap")[0][1], "name")

    def test_other_languages_with_capitals(self):
        self.assertNotEqual(self.kinds("fr", "Parlaient-ils")[0][1], "name")
        self.assertEqual(self.kinds("fr", "Kowalczyk dort")[0][1], "name")
        self.assertEqual(self.kinds("ca", "Kowalczyk dorm")[0][1], "name")
        self.assertEqual(self.kinds("ca", "Dorm")[0][1], "word")
        self.assertNotEqual(self.kinds("de", "Kowalczyk schläft")[0][1], "name")

    def test_a_word_only_the_own_dictionary_has_is_no_name(self):
        import owndict
        own = {"kuşpalazı": [{"id": "tr.wiktionary:5", "headword": "kuşpalazı", "pos": "noun", "via": ""}],
               "ankara": [{"id": "tr.wiktionary:6", "headword": "Ankara", "pos": "name", "via": ""}]}
        with mock.patch.object(owndict, "available", lambda code: True), \
                mock.patch.object(owndict, "entries", lambda code, word, **kw: own.get(owndict.fold(word, code), [])):
            glossunits._LOOKED.clear()
            self.assertNotEqual(self.kinds("tr", "Kuşpalazı kitap")[0][1], "name")
            self.assertEqual(self.kinds("tr", "Ankara kitap")[0][1], "name")
            self.assertEqual(self.kinds("tr", "Kemal kitap")[0][1], "name")
            # the translation writes it as a name: a name
            self.assertEqual(glossunits.units("tr", "Kuşpalazı kitap", names=["Kuşpalazı"])[0]["kind"], "name")
        glossunits._LOOKED.clear()


class CoresListTurn10(Base):
    """Core's list: بالای is بالا and its ezafe (no پالاد's alternative spelling); چپش is چپ + his (no page of the
    language's own dictionary for it); an obsolete reading never beside a living one (بهتر: خوب); before another
    verb a noun spelled as the word is it (درود فرستاد); باشند is بودن's subjunctive; کُندی before a verb is کند + a;
    a name the translation gives is no two words written together; ですか is です + か; می خورم is a word."""

    def setUp(self):
        super().setUp()
        _add("fa", [(400, "بالا", "adv", "up", []), (401, "پالاد", "noun", "a hut", ["بالای"], "alternative"),
                    (402, "خوب", "adj", "good", ["بهتر"], "comparative"),
                    (403, "به", "adj", "good (obsolete)", ["بهتر"], "comparative, obsolete"),
                    (404, "درود", "noun", "greeting", []),
                    (405, "درودن", "verb", "to reap", ["درود"], "past stem, indicative past singular third-person"),
                    (406, "فرستادن", "verb", "to send", ["فرستاد"], "indicative past singular third-person"),
                    (407, "بودن", "verb", "to be", ["باشند"], "past"), (408, "کوه", "noun", "mountain", []),
                    (409, "کند", "adj", "slow", []), (410, "کندن", "verb", "to dig", ["کندی"],
                                                        "indicative past second-person singular"),
                    (411, "داشتن", "verb", "to have", ["داشت"], "indicative past singular third-person"),
                    (412, "رفتار", "noun", "behaviour", [])])
        _add("ja", [(60, "です", "verb", "to be (polite)", []), (61, "か", "particle", "(question)", [])])

    def lemma(self, code, s, k, **kw):
        return glossunits.units(code, s, **kw)[k]["lemma"]

    def test_persian(self):
        self.assertEqual(self.lemma("fa", "بالای کوه", 0), "بالا")
        self.assertEqual(self.lemma("fa", "این بهتر", 1), "خوب")
        self.assertEqual(self.lemma("fa", "او درود فرستاد", 1), "درود")
        self.assertEqual(self.lemma("fa", "رفتار کُندی داشت", 1), "کند")
        u = glossunits.units("fa", "آنجا باشند")[-1]
        self.assertEqual([e["name"] for e in glossendings.endings("fa", "en", u, sentence="آنجا باشند")],
                         ["they, subjunctive"])

    def test_japanese_polite_copula_and_question(self):
        self.assertEqual([u["words"][0] for u in glossunits.units("ja", "本ですか")], ["本", "です", "か"])


class Clauses(Base):
    """glossunits.clauses: the sentence cut into stretches a translator can take alone, as character ranges covering
    it in order; by the parse (an embedded clause stays inside the one around it), by punctuation and conjunctions at
    the dictionary level; only at a chunk boundary where `cuts` gives them; a stretch with no verb, or of one or two
    words, joins its neighbour; one clause answers the whole sentence."""

    def setUp(self):
        super().setUp()
        _add("fa", [(500, "مرد", "noun", "man", []), (501, "آمدن", "verb", "to come", ["آمد"], "past"),
                    (502, "رفتن", "verb", "to go", ["رفت"], "past"), (503, "خانه", "noun", "house", []),
                    (504, "دیروز", "adv", "yesterday", []), (505, "امروز", "adv", "today", []),
                    (506, "دوست", "noun", "friend", []), (507, "مدرسه", "noun", "school", []),
                    (508, "بودن", "verb", "to be", ["است"], "present")])
        make_dict(lookup.path_for("zh"), [(1, "下雨", "character", "to rain", []), (2, "我们", "character", "we", []),
                                          (3, "去", "character", "to go", []), (4, "公园", "character", "park", []),
                                          (5, "他", "character", "he", []), (6, "没", "character", "not", [])])
        lookup._CONNS.__dict__.clear()

    def text_of(self, code, s, **kw):
        cs = glossunits.clauses(code, s, analysis=kw.pop("analysis", False), **kw)
        self.assertEqual(cs[0][0], 0)
        self.assertEqual(cs[-1][1], len(s))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(cs, cs[1:])))
        return [s[a:b].strip() for a, b in cs]

    def test_the_dictionary_level_by_punctuation_and_conjunctions(self):
        s = "مرد دیروز به خانه آمد، ولی دوست امروز به مدرسه رفت."
        self.assertEqual(self.text_of("fa", s), ["مرد دیروز به خانه آمد،", "ولی دوست امروز به مدرسه رفت."])

    def test_only_at_a_chunk_boundary(self):
        s = "مرد دیروز به خانه آمد، ولی دوست امروز به مدرسه رفت."
        self.assertEqual(len(self.text_of("fa", s, cuts=[0, 9, 40])), 1)
        self.assertEqual(len(self.text_of("fa", s, cuts=[0, s.index("ولی")])), 2)

    def test_short_or_verbless_stretches_join(self):
        self.assertEqual(self.text_of("fa", "مرد و دوست آمد."), ["مرد و دوست آمد."])
        self.assertEqual(glossunits.clauses("fa", "مرد آمد.", analysis=False), [(0, len("مرد آمد."))])

    def test_the_parse_keeps_an_embedded_clause_inside(self):
        s = "مرد که دیروز آمد، امروز دوست است."
        a = _fa_parse(s, [("NOUN", "مرد", "nsubj", 5), ("SCONJ", "که", "mark", 3), ("ADV", "دیروز", "advmod", 3),
                          ("VERB", "آمد#آ", "acl:relcl", 0), ("ADV", "امروز", "advmod", 5),
                          ("NOUN", "دوست", "root", None), ("AUX", "است#هست", "cop", 5)])
        self.assertEqual(len(self.text_of("fa", s, analysis=a)), 1)
        self.assertEqual(len(self.text_of("fa", s, analysis=False)), 2)

    def test_chinese_by_its_punctuation(self):
        self.assertEqual(self.text_of("zh", "我们没去公园，他去公园。"), ["我们没去公园，", "他去公园。"])

    def test_a_quotation_apart_and_whole(self):
        _add("fa", [(509, "گفتن", "verb", "to say", ["گفت"], "past")])
        s = "مرد امروز به دوست گفت: «دوست دیروز به مدرسه رفت، و به خانه آمد.»"
        self.assertEqual(self.text_of("fa", s), ["مرد امروز به دوست گفت:", "«دوست دیروز به مدرسه رفت، و به خانه آمد.»"])

    def test_a_participle_and_a_needed_infinitive_stay(self):
        def parse(text, rows, lang):
            a = _fa_parse(text, [r[:4] for r in rows])
            toks = []
            for t, r in zip(a.tokens, rows):
                w = t.words[0]
                toks.append(analyzer.Token(id=t.id, start=t.start, end=t.end, surface=t.surface, sentence="s0",
                                           words=(analyzer.Word(id=w.id, token=w.token, source="udpipe",
                                                                status="contextual", lemma=w.lemma, upos=w.upos,
                                                                relation=w.relation, head=w.head, start=w.start,
                                                                end=w.end, surface=w.surface, feats=r[4]),)))
            return analyzer.Result(language=lang, text=text, outcome=analyzer.OK, backend="udpipe",
                                   sentences=a.sentences, tokens=tuple(toks))
        s = "mi piace molto di andare spesso al mare"
        a = parse(s, [("PRON", "mi", "iobj", 1, {}), ("VERB", "piacere", "root", None, {}),
                      ("ADV", "molto", "advmod", 1, {}), ("ADP", "di", "mark", 4, {}),
                      ("VERB", "andare", "csubj", 1, {"VerbForm": "Inf"}), ("ADV", "spesso", "advmod", 4, {}),
                      ("ADP", "al", "case", 7, {}), ("NOUN", "mare", "obl", 4, {})], "it")
        self.assertEqual(len(glossunits.clauses("it", s, analysis=a)), 1)
        s = "mangio molto spesso la sera per dormire bene la notte"
        a = parse(s, [("VERB", "mangiare", "root", None, {}), ("ADV", "molto", "advmod", 2, {}),
                      ("ADV", "spesso", "advmod", 0, {}), ("DET", "la", "det", 4, {}), ("NOUN", "sera", "obl", 0, {}),
                      ("ADP", "per", "mark", 6, {}), ("VERB", "dormire", "advcl", 0, {"VerbForm": "Inf"}),
                      ("ADV", "bene", "advmod", 6, {}), ("DET", "la", "det", 9, {}), ("NOUN", "notte", "obl", 6, {})],
                  "it")
        self.assertEqual(len(glossunits.clauses("it", s, analysis=a)), 2)
        s = "dün gördüğüm adam bugün yine buraya geldi"
        a = parse(s, [("ADV", "dün", "advmod", 1, {}), ("VERB", "gör", "acl", 2, {"VerbForm": "Part"}),
                      ("NOUN", "adam", "nsubj", 6, {}), ("ADV", "bugün", "advmod", 6, {}),
                      ("ADV", "yine", "advmod", 6, {}), ("ADV", "bura", "obl", 6, {}), ("VERB", "gel", "root", None, {})],
                  "tr")
        self.assertEqual(len(glossunits.clauses("tr", s, analysis=a)), 1)

    def test_converbs_and_a_finite_verb_before_a_comma_close_a_clause(self):
        _add("tr", [(600, "gelmek", "verb", "to come", ["gelince"]), (601, "okumak", "verb", "to read", ["okudum"]),
                    (602, "çıkmak", "verb", "to go out", ["çıktım"]), (603, "ev", "noun", "house", ["eve"]),
                    (604, "bahçe", "noun", "garden", ["bahçeye"]), (605, "sonra", "adv", "then", []),
                    (606, "gitmek", "verb", "to go", ["gittikten"]), (607, "okul", "noun", "school", ["okula"]),
                    (608, "kitap", "noun", "book", [])])
        self.assertEqual(self.text_of("tr", "eve gelince kitap okudum, sonra bahçeye çıktım"),
                         ["eve gelince", "kitap okudum,", "sonra bahçeye çıktım"])
        self.assertEqual(self.text_of("tr", "okula gittikten sonra kitap okudum"),
                         ["okula gittikten sonra", "kitap okudum"])
        _add("fa", [(510, "رسیدن", "verb", "to arrive", ["رسیدم"], "past"),
                    (511, "گفتن", "verb", "to say", ["گفت"], "past")])
        self.assertEqual(self.text_of("fa", "وقتی به خانه رسیدم، دوست گفت که مرد امروز آمد"),
                         ["وقتی به خانه رسیدم،", "دوست گفت", "که مرد امروز آمد"])


class CoresWrongReadings(Base):
    """Core's step-4 readings: Italian clitics climbed over the auxiliaries belong to their verb (se ne sarebbe dovuto
    andare: andarsene); a Persian word and its ezafe is no two words written together (بنای: بنا, never به + نای);
    هر glued to a word no dictionary has it with is no «every» (هرمیون); the future's verb takes the auxiliary's
    person and tense (خواهند ماند); دیگر before a negated verb is «any more», glossed."""

    def setUp(self):
        super().setUp()
        _add("it", [(400, "andarsene", "verb", "to go away", []), (401, "andare", "verb", "to go", ["andato"]),
                    (402, "dovere", "verb", "must", ["dovuto"]), (403, "presto", "adv", "early", [])])
        _add("fa", [(600, "بنا", "noun", "building", []), (601, "نای", "noun", "reed", []),
                    (602, "میون", "noun", "muon", []), (603, "ماندن", "verb", "to remain", ["ماند"], "past"),
                    (604, "دیدن", "verb", "to see", ["ندیدم"], "past"), (605, "دیگر", "adv", "other; any more", []),
                    (606, "خواستن", "verb", "to want", ["خواهند"], "present")])

    def test_italian_clitics_climbed(self):
        for an in (False,):
            us = glossunits.units("it", "Tom se ne sarebbe dovuto andare presto", analysis=an)
            u = next(u for u in us if "andare" in u["words"])
            self.assertEqual((u["words"], u["lemma"]), (["se", "ne", "andare"], "andarsene"))
        self.assertNotIn("andarsene", [u["lemma"] for u in glossunits.units("it", "se ne parli presto")])

    def test_persian_ezafe_and_her_glued(self):
        us = glossunits.units("fa", "بنای نای", analysis=False)
        self.assertEqual(us[0]["lemma"], "بنا")
        # هر glued to a word is «every» (هربار, هردم); a name only where the translation gives it (هرمیون)
        _add("fa", [(607, "بار", "noun", "time", [])])
        self.assertEqual([u["lemma"] for u in glossunits.units("fa", "هربار آمد", analysis=False)][:2], ["هر", "بار"])
        us = glossunits.units("fa", "هرمیون آمد", analysis=False, names=["Hermione"])
        self.assertEqual((us[0]["words"], us[0]["kind"]), (["هرمیون"], "name"))

    def test_the_future_and_digar(self):
        r = glossunits.read("fa", "آنها خواهند ماند", analysis=False)
        self.assertEqual(r["words"][2]["endings"]["form"], r["words"][1]["endings"]["form"])
        self.assertIn("fut", r["words"][2]["endings"]["form"])
        r = glossunits.read("fa", "دیگر او را ندیدم", analysis=False)
        self.assertFalse(r["words"][0]["never_gloss"])

    def test_an_adverbs_own_entry_over_a_participle(self):
        _add("it", [(410, "subito", "adv", "at once", []), (411, "subire", "verb", "to suffer", ["subito"],
                     "participle, past"), (412, "venire", "verb", "to come", ["vieni"])])
        self.assertEqual(glossunits.units("it", "vieni subito", analysis=False)[-1]["lemma"], "subito")

    def test_no_parse_ezafe_on_an_unknown_name(self):
        s = "گرنجر کتاب را برد"
        a = _fa_parse(s, [("PROPN", "گرنجر", "nsubj", 3), ("NOUN", "کتاب", "nmod", 0), ("ADP", "را", "case", 1),
                          ("VERB", "بردن", "root", None)])
        _add("fa", [(620, "کتاب", "noun", "book", [])])
        import wordezafe
        with mock.patch.object(wordezafe, "ezafe_ends", lambda res: [4, 5]):   # the tagger's ezafe after گرنجر, after کتاب
            r = glossunits.read("fa", s, analysis=a)
            self.assertEqual([u["words"] for u in r["units"] if u["kind"] == "ezafe group"], [])
            # a known noun keeps the tagger's ezafe (کتاب دوست: the friend's book)
            r = glossunits.read("fa", "کتاب کتاب را برد", analysis=_fa_parse("کتاب کتاب را برد", [
                ("NOUN", "کتاب", "obj", 3), ("NOUN", "کتاب", "nmod", 0), ("ADP", "را", "case", 1),
                ("VERB", "بردن", "root", None)]))
            self.assertEqual([u["words"] for u in r["units"] if u["kind"] == "ezafe group"], [["کتاب", "کتاب"]])

    def test_a_stem_guessed_by_an_ending_off_yields_to_the_own_word(self):
        import owndict
        own = {"دایم": [{"id": "fa.wiktionary:7", "headword": "دایم", "pos": "adv", "via": ""}]}
        _add("fa", [(630, "دانستن", "verb", "to know", ["دا"], "present stem, present, stem")])
        real = lookup.look_up

        def look(code, text, **kw):
            if text == "دایم":
                return {"words": [{"word": "دایم", "via": "the past -im taken off, the infinitive put back",
                                   "hits": [{"headword": "دانستن", "pos": "verb", "note": "present stem, present, stem",
                                             "entry": 630}]}]}
            return real(code, text, **kw)
        with mock.patch.object(owndict, "entries", lambda code, word, **kw: own.get(word, [])), \
                mock.patch.object(lookup, "look_up", look):
            glossunits._LOOKED.clear()
            self.assertEqual(glossunits.units("fa", "دایم آمد", analysis=False)[0]["lemma"], "دایم")
        glossunits._LOOKED.clear()


class DictionaryPhrasesJoined(Base):
    """A dictionary's phrase in the sentence however its pieces are spelled: a headword written with a space, a
    zero-width joiner or joined matches the text written another of the three ways (چشم به راه: چشم به‌راه;
    hiç bir şey: hiçbir şey); a compound verb «X-e … rā V» with X's complement between, by the ezafe X carries
    (بنای التماس و تضرع را گذاشت: بنا گذاشتن); a grammar word and که written apart are the word written together
    (مثل این که: اینکه, as مثل اینکه)."""

    def own(self, rows):
        own = mock.MagicMock()
        own.available.return_value = True
        own.multiword.side_effect = lambda code: iter(rows if code == "fa" else [])
        p = mock.patch.dict(sys.modules, {"owndict": own})
        p.start()
        self.addCleanup(p.stop)
        glossunits._ENTRIES.clear()

    def lexical_heads(self, code, s, analysis=False):
        return [(u["head"], u["words"]) for u in glossunits.read(code, s, analysis=analysis)["units"]
                if u["layer"] == "lexical"]

    def test_a_headword_across_a_joiner_a_space_or_joined(self):
        _add("fa", [(640, "چشم", "noun", "eye", []), (641, "راه", "noun", "way", []), (642, "به", "prep", "to", []),
                    (643, "زیر", "prep", "under", []), (644, "سر", "noun", "head", []),
                    (645, "سر به\u200cزیر", "adj", "meek", [])])
        self.own([("o1", "چشم به راه", "idiom")])
        for s in ("دایم چشم به\u200cراه بود", "دایم چشم بهراه بود", "دایم چشم به راه بود"):
            self.assertIn(("چشم به راه", s.split()[1:-1]), self.lexical_heads("fa", s), s)
        # the bilingual dictionary's headword written with a joiner, the text with a space
        self.assertIn(("سر به\u200cزیر", ["سر", "به", "زیر"]), self.lexical_heads("fa", "پسری سر به زیر بود"))
        _add("tr", [(310, "hiç bir şey", "pron", "nothing", []), (311, "şey", "noun", "thing", [])])
        glossunits._ENTRIES.clear()
        self.assertIn(("hiç bir şey", ["hiçbir", "şey"]), self.lexical_heads("tr", "hiçbir şey görmedim"))

    def test_a_compound_verb_across_the_ezafe_and_the_object(self):
        _add("fa", [(650, "بنا", "noun", "foundation", []), (651, "گذاشتن", "verb", "to put", ["گذاشت"], "past"),
                    (652, "التماس", "noun", "plea", []), (653, "تضرع", "noun", "supplication", []),
                    (654, "کتاب", "noun", "book", []), (655, "خواندن", "verb", "to read", ["خواند"], "past"),
                    (656, "خانه", "noun", "house", [])])
        self.own([("o2", "بنا گذاشتن", "compound-verb"), ("o3", "کتاب خواندن", "compound-verb")])
        s = "بنای التماس و تضرع را گذاشت"
        self.assertIn(("بنا گذاشتن", ["بنای", "گذاشت"]), self.lexical_heads("fa", s))
        a = _fa_parse(s, [("NOUN", "بنا", "obj", 5), ("NOUN", "التماس", "nmod", 0), ("CCONJ", "و", "cc", 3),
                          ("NOUN", "تضرع", "conj", 1), ("ADP", "را", "case", 0), ("VERB", "گذاشتن", "root", None)])
        self.assertIn(("بنا گذاشتن", ["بنای", "گذاشت"]), self.lexical_heads("fa", s, a))
        # the noun no dictionary lists alone: no key of the word carries it, and the entry is asked by its verb
        _add("fa", [(659, "کردن", "verb", "to do", ["کرد"], "past")])
        self.own([("o7", "بیتوته کردن", "compound-verb")])
        self.assertIn(("بیتوته کردن", ["بیتوته\u200cی", "کرد"]), self.lexical_heads("fa", "بیتوته\u200cی کتاب را کرد"))
        # a person after the ezafe owns the noun: دستِ رون را کشید is «pulled Ron's hand», no دست کشیدن
        _add("fa", [(657, "دست", "noun", "hand", []), (658, "کشیدن", "verb", "to pull", ["کشید"], "past")])
        self.own([("o2", "بنا گذاشتن", "compound-verb"), ("o4", "دست کشیدن", "compound-verb")])
        self.assertNotIn("دست کشیدن", [h for h, _ in self.lexical_heads("fa", "دستِ او را کشید")])
        # no ezafe written on the noun, and none the parse gives: an object, no compound verb
        self.assertNotIn("کتاب خواندن", [h for h, _ in self.lexical_heads("fa", "کتاب خانه را خواند")])

    def test_a_grammar_word_and_ke_written_apart(self):
        _add("fa", [(660, "اینکه", "conj", "that", []), (661, "چیزیکه", "pron", "what", [])])
        joined = [(u["lemma"], u["words"]) for u in glossunits.units("fa", "مثل اینکه رفت", analysis=False)]
        apart = [(u["lemma"], u["words"]) for u in glossunits.units("fa", "مثل این که رفت", analysis=False)]
        self.assertEqual([x for x, _ in apart], [x for x, _ in joined])
        self.assertIn(("اینکه", ["این", "که"]), apart)
        # a pronoun and its relative که stay two words: چیزی که is «the thing that»
        self.assertEqual([u["words"] for u in glossunits.units("fa", "چیزی که دید", analysis=False)][:2],
                         [["چیزی"], ["که"]])


class ModelsSenseFaults(Base):
    """The units models misread in fa-en's written glosses (2026-12-23): a presentative's clitic is the thing shown,
    never a possessor (ایناهاش: here it is, no «his»); a compound verb whose noun the parse makes a preposition
    holding its complement (پی خیالات خود را گرفته: پی گرفتن), the ezafe a preposition-like noun carries unwritten."""

    own = DictionaryPhrasesJoined.own
    lexical_heads = DictionaryPhrasesJoined.lexical_heads

    def test_a_presentatives_clitic_is_the_thing_shown(self):
        _add("fa", [(670, "ایناها", "adv", "here it is", []), (671, "کتاب", "noun", "book", [])])
        here = glossunits.read("fa", "ایناهاش رسیدیم", analysis=False)["words"][0]["endings"]
        self.assertEqual([p["key"] for p in here["pieces"]], ["obj-him"])
        self.assertEqual(here["pieces"][0]["name"], "him, her, it")
        # a noun's -ش is still its possessor
        book = glossunits.read("fa", "کتابش", analysis=False)["words"][0]["endings"]
        self.assertEqual([p["key"] for p in book["pieces"]], ["his"])

    def test_a_compound_verb_whose_noun_the_parse_makes_a_preposition(self):
        _add("fa", [(672, "پی", "noun", "track", []), (673, "خیالات", "noun", "fancies", []),
                    (674, "خود", "pron", "self", []), (675, "گرفتن", "verb", "to take", ["گرفته"], "past")])
        self.own([("o5", "پی گرفتن", "compound-verb")])
        s = "پی خیالات خود را گرفته"
        a = _fa_parse(s, [("ADP", "پی", "case", 1), ("NOUN", "خیالات", "obj", 4), ("PRON", "خود", "nmod", 1),
                          ("PART", "را", "case", 1), ("VERB", "گرفتن", "root", None)])
        self.assertIn(("پی گرفتن", ["پی", "گرفته"]), self.lexical_heads("fa", s, a))
        # a true preposition before its noun takes no ezafe: با خیالات خود را گرفته holds no با گرفتن
        _add("fa", [(676, "با", "prep", "with", [])])
        self.own([("o6", "با گرفتن", "compound-verb")])
        s = "با خیالات خود را گرفته"
        a = _fa_parse(s, [("ADP", "با", "case", 1), ("NOUN", "خیالات", "obj", 4), ("PRON", "خود", "nmod", 1),
                          ("PART", "را", "case", 1), ("VERB", "گرفتن", "root", None)])
        self.assertNotIn("با گرفتن", [h for h, _ in self.lexical_heads("fa", s, a)])


class VocabularyLineFaults(Base):
    """The vocabulary line's faults the first plain read of fa-en found that are a reading or an ending's name
    (2026-12-23): a present written without می the dictionary calls the aorist (دارند: they have, no «past»); -هایی
    two pieces of two sounds; the progressive's داشتن across its object (داشت نامه را باز می‌کرد); a written shadda
    choosing its homograph (سرّ: secret); a noun with its ezafe's glide before its complement, not the dictionary's
    word spelt the same (پای او: foot, no «pie»)."""

    own = DictionaryPhrasesJoined.own

    def test_a_present_without_mi_is_a_present(self):
        _add("fa", [(680, "داشتن", "verb", "to have", ["دارند", "دارن"],
                     "aorist indicative plural third-person, indicative past")])
        for s in ("دارند",):
            self.assertEqual(glossunits.read("fa", s, analysis=False)["words"][0]["endings"]["form"],
                             "they, present")

    def test_hayi_is_two_pieces_of_two_sounds(self):
        _add("fa", [(681, "کتاب", "noun", "book", [])])
        e = glossunits.read("fa", "کتاب‌هایی", analysis=False)["words"][0]["endings"]
        self.assertEqual([(p["text"], p["key"]) for p in e["pieces"]], [("-hā", "plural"), ("-yi", "indefinite")])

    def test_the_progressive_across_its_object(self):
        _add("fa", [(682, "داشتن", "verb", "to have", ["داشت"], "indicative past singular third-person"),
                    (683, "کردن", "verb", "to do", ["می‌کرد"], "imperfect indicative singular third-person"),
                    (684, "نامه", "noun", "letter", []), (685, "باز", "adj", "open", [])])
        groups = [(u["words"], u["note"]) for u in glossunits.read("fa", "داشت نامه را باز می‌کرد",
                                                                    analysis=False)["units"]
                  if u["kind"] == "verb group"]
        self.assertEqual(groups, [(["داشت", "می‌کرد"], "past progressive")])
        # a clause's end between: no progressive
        self.assertEqual([u for u in glossunits.read("fa", "کتاب داشت و می‌کرد", analysis=False)["units"]
                          if u["kind"] == "verb group"], [])

    def test_a_written_shadda_chooses_its_homograph(self):
        _add("fa", [(686, "سر", "noun", "head", []), (687, "سر", "noun", "secret", [])])
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("UPDATE entry SET translit = 'sar' WHERE id = 686")
        db.execute("UPDATE entry SET translit = 'sirr' WHERE id = 687")
        db.commit(); db.close()
        lookup._CONNS.__dict__.clear(); glossunits._LOOKED.clear()
        self.assertEqual(lookup.look_up("fa", "سرّ")["words"][0]["hits"][0]["entry"], 687)
        self.assertEqual(lookup.look_up("fa", "سر")["words"][0]["hits"][0]["entry"], 686)

    def test_a_noun_and_its_glide_before_its_complement(self):
        _add("fa", [(689, "پای", "noun", "pie", []), (690, "پا", "noun", "foot", []),
                    (693, "تای", "noun", "", []), (694, "تا", "noun", "fold", []), (695, "نامه", "noun", "letter", []),
                    (691, "او", "pron", "he, she", []), (692, "خوردن", "verb", "to eat", ["خورد"], "past")])
        own = mock.MagicMock()
        own.available.return_value = True
        own.multiword.side_effect = lambda code: iter([])
        own.entries.side_effect = lambda code, word, **k: [{"senses": [{"definition": "پا."}]}] if word == "پای" else []
        p = mock.patch.dict(sys.modules, {"owndict": own})
        p.start()
        self.addCleanup(p.stop)
        glossunits._ENTRIES.clear()
        w = glossunits.read("fa", "پای او", analysis=False)["words"][0]
        self.assertEqual(w["lemmas"][0], "پا")
        self.assertEqual([p["key"] for p in w["endings"]["pieces"]], ["ezafe"])
        # no meaning of its own in the learner's language: the noun's (تایِ نامه: the fold of the letter)
        self.assertEqual(glossunits.read("fa", "تایِ نامه", analysis=False)["words"][0]["lemmas"][0], "تا")
        # before a verb it is the word itself: او پای خورد (he ate pie)
        self.assertEqual(glossunits.read("fa", "او پای خورد", analysis=False)["words"][1]["lemmas"][0], "پای")

    def test_a_spoken_possessive_is_named_on_a_written_page(self):
        _add("fa", [(696, "کتاب", "noun", "book", [])])
        e = glossunits.read("fa", "کتابشون", analysis=False)["words"][0]["endings"]
        self.assertEqual([(p["text"], p["key"]) for p in e["pieces"]], [("-ešun", "their")])
        # the spoken pass's pieces are said, never written in Persian letters
        e = glossunits.read("fa", "کتابشون", analysis=False, register="spoken")["words"][0]["endings"]
        self.assertTrue(all(not any("\u0600" <= c <= "\u06ff" for c in p["text"]) for p in e["pieces"]), e["pieces"])

    def test_core_rows_tenses(self):
        # 73: a form without می the note calls aorist and present is the subjunctive (بلند شوم: that I get up)
        _add("fa", [(700, "شدن", "verb", "to become", ["شوم"],
                     "aorist first-person indicative singular, first-person, present")])
        self.assertEqual(glossunits.read("fa", "شوم", analysis=False)["words"][0]["endings"]["form"],
                         "I, subjunctive")

    def test_core_row_138_be_quick(self):
        # 138: بودن's imperative, where nothing before it asks for a subjunctive
        _add("fa", [(701, "بودن", "verb", "to be", ["باشین", "باشید"], "past"), (702, "زود", "adj", "quick", []),
                    (703, "باید", "verb", "must", [])])
        self.assertEqual(glossunits.read("fa", "زود باشین", analysis=False)["words"][1]["endings"]["form"],
                         "you (pl.), imperative")
        self.assertEqual(glossunits.read("fa", "باید باشید", analysis=False)["words"][1]["endings"]["form"],
                         "you (pl.), subjunctive")

    def test_core_rows_progressive_and_ezafe(self):
        # 121: داشتن a compound's light verb, and a conjunction between: no progressive
        _add("fa", [(704, "دوست", "noun", "friend", []), (705, "دوست داشتن", "verb", "to love", []),
                    (706, "داشتن", "verb", "to have", ["دارن"], "aorist indicative plural third-person"),
                    (707, "کردن", "verb", "to do", ["می‌کنن"], "present plural third-person"),
                    (708, "شوخی", "noun", "joke", []), (709, "چون", "conj", "because", [])])
        glossunits._ENTRIES.clear()
        r = glossunits.read("fa", "دوست دارن چون شوخی می‌کنن", analysis=False)
        self.assertEqual([u for u in r["units"] if u["kind"] == "verb group"], [])
        self.assertTrue(r["words"][1]["endings"]["form"].endswith("present"), r["words"][1]["endings"])

    def test_core_row_90_no_ezafe_after_a_possessive(self):
        # 90: a possessive ending closes the noun: no ezafe after it, whatever the parse says
        _add("fa", [(710, "پسر", "noun", "son", [])])
        s = "پسرشون هری"
        a = _fa_parse(s, [("NOUN", "پسر", "root", None), ("PROPN", "هری", "nmod", 0)])
        r = glossunits.read("fa", s, analysis=a, names=["Harry"])
        self.assertEqual([u for u in r["units"] if u["kind"] == "ezafe group"], [])
        self.assertNotIn("ezafe", [p["key"] for p in r["words"][0]["endings"]["pieces"]])

    def test_core_rows_a_noun_the_parse_takes_for_a_preposition(self):
        # 74: پی, the parse's ADP, stays پی (no پا «with», reached by its spelling)
        _add("fa", [(711, "پی", "noun", "track, trace", []), (712, "پا", "prep", "with", ["پی"]),
                    (713, "خیال", "noun", "fancy", [])])
        s = "پی خیال"
        a = _fa_parse(s, [("ADP", "پی", "case", 1), ("NOUN", "خیال", "root", None)])
        self.assertEqual(glossunits.read("fa", s, analysis=a)["words"][0]["lemmas"][0], "پی")

    def test_core_row_59_the_future_named_on_its_verb(self):
        # 59: the future's verb is its past stem; core shows it on its own line, so it carries the future's name
        _add("fa", [(720, "خواستن", "verb", "to want", ["خواهند"], "future plural third-person"),
                    (721, "ماندن", "verb", "to remain", ["ماند"], "past singular third-person")])
        s = "خواهند ماند"
        us = glossunits.units("fa", s, analysis=False)
        u = [u for u in us if u["lemma"] == "ماندن"][0]
        e = glossendings.endings("fa", "en", u, sentence=s)
        self.assertEqual([x["name"] for x in e if x["key"] == "form"], ["they, fut."])

    def test_core_row_73_a_counted_noun_is_no_compounds(self):
        # 73: چندین بار خواستم is «several times I wanted», no بار خواستن
        _add("fa", [(722, "بار", "noun", "time", []), (723, "بار خواستن", "verb", "to ask leave", []),
                    (724, "خواستن", "verb", "to want", ["خواستم"], "past singular first-person")])
        glossunits._ENTRIES.clear()
        self.assertNotIn("بار خواستن", [u["lemma"] for u in glossunits.units("fa", "چندین بار خواستم",
                                                                             analysis=False)])

    def test_possessive_on_a_noun_before_ra(self):
        # «جلوی پاتون را نگاه کنید»: پا + تان «your (pl.)», never the dialect's preposition پا with an object
        _add("fa", [(725, "پا", "noun", "foot", []), (726, "پا", "prep", "with", []),
                    (727, "جلو", "noun", "front", ["جلوی"])])
        r = glossunits.read("fa", "جلوی پاتون را", analysis=False)
        w = r["words"][1]
        self.assertEqual(w["pos"], "noun")
        self.assertEqual([p["key"] for p in w["endings"]["pieces"]], ["your-pl"])

    def test_both_is_no_count(self):
        # هر دو is «both», a pronoun: جا خوردن in «هر دو جا بخورند» stays a compound (they were both startled)
        _add("fa", [(730, "جا", "noun", "place", []), (731, "جا خوردن", "verb", "to be startled", []),
                    (732, "خوردن", "verb", "to eat", ["بخورند"], "subjunctive plural third-person")])
        glossunits._ENTRIES.clear()
        self.assertIn("جا خوردن", [u["lemma"] for u in glossunits.units("fa", "هر دو جا بخورند", analysis=False)])
        self.assertNotIn("جا خوردن", [u["lemma"] for u in glossunits.units("fa", "دو جا بخورند", analysis=False)])

    def test_a_benefactive_between_a_compounds_noun_and_verb(self):
        # «اتفاقی برام افتاد», «نگاهی به او انداخت»: one benefactive or addressee between keeps the compound whole
        _add("fa", [(740, "اتفاق", "noun", "event", ["اتفاقی"]), (741, "افتادن", "verb", "to fall", ["افتاد"], "past"),
                    (742, "اتفاق افتادن", "verb", "to happen", []), (743, "برای", "prep", "for", ["برام"]),
                    (744, "نگاه", "noun", "look", ["نگاهی"]), (745, "انداختن", "verb", "to throw", ["انداخت"], "past"),
                    (746, "نگاه انداختن", "verb", "to glance", []), (747, "او", "pron", "he", [])])
        glossunits._ENTRIES.clear()
        for s, head in (("اتفاقی برام افتاد", "اتفاق افتادن"), ("نگاهی به او انداخت", "نگاه انداختن")):
            self.assertIn(head, [u["lemma"] for u in glossunits.units("fa", s, analysis=False)], s)
        # two phrases between, or a noun: no join
        self.assertNotIn("نگاه انداختن", [u["lemma"] for u in glossunits.units("fa", "نگاهی به او برام انداخت",
                                                                               analysis=False)])

    def test_core_row_142_the_glide_without_the_own_dictionary(self):
        # 142 «هم پای چاشت من»: where no own dictionary is installed, the bilingual one's «alternative» form of پا
        # tells the noun's ezafe from «pie»
        _add("fa", [(750, "پای", "noun", "pie", []), (751, "پا", "noun", "foot", ["پای"], "alternative archaic"),
                    (752, "چاشت", "noun", "breakfast", [])])
        own = mock.MagicMock()
        own.available.return_value = False
        p = mock.patch.dict(sys.modules, {"owndict": own})
        p.start()
        self.addCleanup(p.stop)
        glossunits._ENTRIES.clear()
        self.assertEqual(glossunits.read("fa", "پای چاشت", analysis=False)["words"][0]["lemmas"][0], "پا")

    def test_core_row_147_the_spoken_participle_and_its_pluperfect(self):
        # 147 «به اینجا اومده بود»: اومده, the dictionary's spoken participle, with بود is the pluperfect; اینجا
        # fills no «کسی» (به کسی آمدن: to suit someone)
        _add("fa", [(753, "آمدن", "verb", "to come", ["اومده"], "participle past, indicative perfect present singular"
                                                               " third-person"),
                    (754, "بودن", "verb", "to be", ["بود"], "past"), (755, "اینجا", "adv", "here", []),
                    (756, "به کسی آمدن", "phrase", "to suit someone", [])])
        glossunits._ENTRIES.clear()
        r = glossunits.read("fa", "به اینجا اومده بود", analysis=False)
        self.assertNotIn("به کسی آمدن", [u.get("lemma") or u.get("head") for u in r["units"]])
        self.assertEqual(r["words"][2]["endings"]["form"], "he, she, pluperfect")

    def test_core_row_67_a_participle_written_onto_its_noun(self):
        # 67 «دندان کرم‌خورده»: the participle of a compound adjective, no «he, she, perfect»
        _add("fa", [(757, "کرم", "noun", "worm", []),
                    (758, "خوردن", "verb", "to eat", ["خورده"], "participle past, indicative perfect present singular"
                                                               " third-person")])
        glossunits._ENTRIES.clear()
        r = glossunits.read("fa", "کرم\u200cخورده", analysis=False)
        self.assertEqual(r["words"][1]["endings"]["form"], "participle")
        self.assertEqual(glossunits.read("fa", "او خورده", analysis=False)["words"][1]["endings"]["form"],
                         "he, she, perfect")

    def test_core_row_20_a_joined_head_keeps_its_verbs_endings(self):
        # 20 «چندان بهتر نبود»: the compound's verb is نبود, which the look-up reads as a word of its own; in the
        # joined unit it is بودن's past with its «not» (wasn't better)
        _add("fa", [(760, "بهتر", "adj", "better", []), (761, "بودن", "verb", "to be", ["بود"], "past stem"),
                    (762, "نبود", "noun", "absence", []), (763, "بهتر بودن", "verb", "to be better", [])])
        glossunits._ENTRIES.clear()
        s = "بهتر نبود"
        a = _fa_parse(s, [("ADJ", "بهتر", "root", None), ("AUX", "بود#باش", "cop", 0)])
        u = [u for u in glossunits.units("fa", s, analysis=a) if u["lemma"] == "بهتر بودن"][0]
        e = glossendings.endings("fa", "en", u, sentence=s)
        self.assertEqual([(x["key"], x["piece"]) for x in e if x["key"] == "negative"], [("negative", "ن")])

    def test_a_negative_takes_the_positive_forms_note(self):
        # «نمی‌رسید»: the dictionary lists می‌رسید (imperfect, he), not the negative: he wasn't arriving, never «you»
        _add("fa", [(764, "رسیدن", "verb", "to arrive", ["رسید"], "aorist indicative plural second-person, "
                                                                  "indicative past singular third-person")])
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", ("می\u200cرسید", 764,
                                                                              "imperfect, indicative, singular, "
                                                                              "third-person"))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        self.assertEqual(glossunits.read("fa", "نمی\u200cرسید", analysis=False)["words"][0]["endings"]["form"],
                         "he, she, past continuous")

    def test_a_shape_of_two_tenses_takes_the_nearest_verbs(self):
        # نمی‌خورد: «he does not eat» and «he was not eating» (خور + د is خورد): the nearest verb of one shape in the
        # sentence decides; with none, both
        _add("fa", [(770, "خوردن", "verb", "to eat", ["خور"], "present stem"), (771, "تکان", "noun", "shake", []),
                    (772, "آمدن", "verb", "to come", ["آمد"], "past singular third-person"),
                    (773, "رفتن", "verb", "to go", ["می\u200cرود"], "present singular third-person")])
        glossunits._ENTRIES.clear()
        form = lambda s: [w["endings"].get("form") for w in glossunits.read("fa", s, analysis=False)["words"]
                          if w["word"] == "نمی\u200cخورد"][0]
        self.assertEqual(form("آمد تکان نمی\u200cخورد"), "he, she, past continuous")
        self.assertEqual(form("می\u200cرود تکان نمی\u200cخورد"), "he, she, present")
        self.assertEqual(form("تکان نمی\u200cخورد"), "he, she, past continuous or present")

    def test_a_bare_call_joins_no_translation_table_head(self):
        # a table head is kept only where the caller confirms it against a translation (core's guard): a bare call
        # joins none, whatever tableheads.READ says
        import sys
        import types
        try:
            import tableheads
        except ImportError:                 # lane dict's file, absent from this branch: a stand-in that is on
            tableheads = sys.modules["tableheads"] = types.ModuleType("tableheads")
            tableheads.heads = tableheads.stamp = None
        _add("fa", [(780, "نظر", "noun", "view", []), (781, "رسیدن", "verb", "to arrive", ["می\u200cرسید"],
                                                              "imperfect, third-person singular")])
        old = (tableheads.heads, tableheads.stamp, getattr(tableheads, "on", None))
        tableheads.heads = lambda code: {"به نظر رسیدن": [{"head": "به نظر رسیدن", "pos": "verb"}]} \
            if code == "fa" else {}
        tableheads.stamp = lambda code: "test-on" if code == "fa" else ""
        try:
            glossunits._ENTRIES.clear()
            glossunits._READS.clear()
            s = "به نظر می\u200cرسید"
            joined = lambda **k: [u["lemma"] for u in glossunits.units("fa", s, analysis=None, **k)
                                  if len(u["pieces"]) > 1]
            self.assertEqual(joined(), [])
            self.assertEqual(joined(translation_guard=True), ["به نظر رسیدن"])
        finally:
            tableheads.heads, tableheads.stamp = old[0], old[1]
            glossunits._ENTRIES.clear()
            glossunits._READS.clear()


class NameWitnesses(Base):
    """A name unit says why it is one (name_by): the dictionary's name entry, a title, the analyzer, beside another
    name, the caller's names (the translation's capitals), or a guess."""

    def test_name_by(self):
        _add("tr", [(792, "Ankara", "name", "Ankara", [])])
        glossunits._LOOKED.clear()
        glossunits._READS.clear()
        by = lambda code, s, **k: [(u["lemma"], u.get("name_by")) for u in glossunits.units(code, s, **k)
                                   if u["kind"] == "name"]
        self.assertEqual(by("tr", "Ankara kitap"), [("Ankara", "entry")])
        self.assertEqual(by("tr", "Kemal kitap"), [("Kemal", "guess")])
        self.assertEqual(by("fa", "تام به پارک رفت", names=["Tom"]), [("تام", "names")])

    def test_a_word_the_own_dictionary_has_whole_is_no_spoken_name(self):
        # «نقشه یا تابلو بخونن»: the parse keeps تابلو whole, the look-up reads it only as spoken تا + بلو; the own
        # dictionary has it whole (signboard): that word, never a name
        import owndict
        _add("fa", [(790, "تا", "conj", "until", []), (791, "بلو", "noun", "blue", [])])
        own = {"تابلو": [{"id": "fa.wiktionary:14222", "headword": "تابلو", "pos": "noun", "via": ""}]}
        s = "یا تابلو"
        a = _fa_parse(s, [("CCONJ", "یا", "cc", 1), ("NOUN", "تابلو", "conj", None)])
        with mock.patch.object(owndict, "available", lambda code: True), \
                mock.patch.object(owndict, "entries", lambda code, word, **kw: own.get(owndict.fold(word, code), [])):
            glossunits._LOOKED.clear()
            glossunits._READS.clear()
            glossunits._ENTRIES.clear()
            us = glossunits.units("fa", s, analysis=a)
        glossunits._LOOKED.clear()
        glossunits._READS.clear()
        self.assertNotEqual([u["kind"] for u in us if u["lemma"] == "تابلو"], ["name"])

    def test_core_row_122_a_past_before_a_subjunctive_of_the_same_spelling(self):
        # «هری دستش را بالا برد»: برد is بردن's past (he raised it), never رفتن's subjunctive, nor بالا رفتن (to rise)
        # (made-up verbs in the dictionary's notes: the fixture's رفتن lists برد with no note)
        _add("fa", [(793, "زلیدن", "verb", "to go", ["بزلد"], "present singular subjunctive third-person"),
                    (794, "بزلدن", "verb", "to carry", ["بزلد"], "indicative past singular third-person"),
                    (795, "فراز", "adv", "up", []), (796, "فراز زلیدن", "verb", "to rise", [])])
        glossunits._ENTRIES.clear()
        glossunits._LOOKED.clear()
        glossunits._READS.clear()
        us = glossunits.units("fa", "فراز بزلد")
        self.assertNotIn("فراز زلیدن", [u["lemma"] for u in us])
        self.assertEqual(us[-1]["lemma"], "بزلدن")


class PersianWordForms(Base):
    """The coordinator's read of Persian's wrong glosses: two words run together, a prefix and a noun composed, a
    verb the dictionary lists under a second verb without its joiner."""

    def test_two_words_run_together(self):
        # 128 «کندشده می‌داشتم»: کند + شده written without a space, no source knows the word
        _add("fa", [(800, "کند", "adj", "blunt", []), (801, "شدن", "verb", "to become", ["شده"], "participle past")])
        glossunits._ENTRIES.clear()
        ws = glossunits.read("fa", "کندشده", analysis=False)["words"]
        self.assertEqual([w["word"] for w in ws], ["کند", "شده"])
        # a head the dictionary has whole is never cut
        _add("fa", [(802, "کندشده", "adj", "blunted", [])])
        glossunits._LOOKED.clear()
        self.assertEqual([w["word"] for w in glossunits.read("fa", "کندشده", analysis=False)["words"]], ["کندشده"])

    def test_a_prefix_and_a_noun_composed(self):
        # 126 «آهنگ پرمعنی»: پر + معنی, full of meaning, composed, never an entry
        _add("fa", [(803, "معنی", "noun", "meaning", []), (804, "سن", "noun", "age", []),
                    (805, "سال", "noun", "year", [])])
        w = glossunits.read("fa", "پرمعنی", analysis=False)["words"][0]
        self.assertEqual((w["lemmas"][:1], [p["key"] for p in w["endings"]["pieces"]]), (["معنی"], ["full of"]))
        self.assertTrue(w["endings"].get("composed"))
        w = glossunits.read("fa", "کم\u200cسن\u200cوسال\u200cترین", analysis=False)["words"][0]
        self.assertEqual([p["key"] for p in w["endings"]["pieces"]], ["little", "superlative"])
        self.assertEqual(w["endings"]["base"], "سن و سال")

    def test_a_verb_listed_under_a_second_verb_without_its_joiner(self):
        # 38 «برات می‌کنم»: the dictionary lists می‌کنم under کردن, میکنم under کردن and کندن (to dig)
        _add("fa", [(806, "کندن", "verb", "to dig", ["میکنم"], "first-person indicative present singular"),
                    (807, "کردن", "verb", "to do", ["می\u200cکنم", "میکنم"], "first-person indicative present singular")])
        glossunits._ENTRIES.clear()
        self.assertEqual(glossunits.read("fa", "می\u200cکنم", analysis=False)["words"][0]["lemmas"][:2],
                         ["کردن", "کندن"])

    def test_an_unreal_condition(self):
        # 128 «می‌داشتم»: a past continuous in a sentence with اگر or کاش is the unreal condition's (I would …), in
        # both clauses; without them nothing changes
        _add("fa", [(810, "دانستن", "verb", "to know", ["می\u200cدانستم"], "first-person imperfect singular"),
                    (811, "گفتن", "verb", "to say", ["می\u200cگفتم"], "first-person imperfect singular"),
                    (812, "اگر", "conj", "if", [])])
        glossunits._ENTRIES.clear()
        forms = lambda s: [(w.get("endings") or {}).get("form") for w in glossunits.read("fa", s, analysis=False)["words"]
                           if w["word"].startswith("می")]
        self.assertEqual(forms("اگر می\u200cدانستم، می\u200cگفتم"), ["I, past continuous; here: would …"] * 2)
        self.assertEqual(forms("می\u200cدانستم، می\u200cگفتم"), ["I, past continuous"] * 2)

    def test_a_spoken_past_stem_after_mi(self):
        # spoken می‌اومدم is می‌آمدم, «I was coming» (the spoken stem اومد for آمد), never «I, present»
        _add("fa", [(815, "آمدن", "verb", "to come", ["آمدم"], "first-person indicative past singular")])
        import lookup as _lk
        db = sqlite3.connect(_lk.path_for("fa"))
        db.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)",
                   ("می\u200cاومدم", 815, "first-person indicative past singular"))
        db.commit()
        db.close()
        _lk._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        w = glossunits.read("fa", "می\u200cاومدم", analysis=False)["words"][0]
        self.assertTrue(w["endings"]["form"].startswith("I, past continuous"))

    def test_a_perfect_with_its_ending_apart(self):
        # 25 «انداخته اند»: one verb form, they have thrown; a joiner (رفته‌م, spoken اومده‌ن) names the ending's person
        _add("fa", [(820, "رفتن", "verb", "to go", ["رفته", "رفته\u200cم"], "participle past, indicative perfect present "
                                                                       "singular third-person")])
        glossunits._ENTRIES.clear()
        self.assertEqual(glossunits.read("fa", "رفته\u200cم", analysis=False)["words"][0]["endings"]["form"],
                         "I, perfect")
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("DELETE FROM form WHERE form = ?", ("رفته\u200cم",))
        db.commit()
        db.close()
        lookup._CONNS.__dict__.clear()
        glossunits._LOOKED.clear()
        w = glossunits.read("fa", "رفته\u200cن", analysis=False)["words"][0]
        self.assertEqual((w["lemmas"][:1], w["endings"]["form"]), (["رفتن"], "they, perfect"))

    def test_a_cut_adjective_keeps_its_headword_under_a_parse(self):
        # 128 کندشده: کند (blunt) + شده, also where the parse reads the first piece as a form of کردن
        _add("fa", [(800, "کند", "adj", "blunt", []), (801, "شدن", "verb", "to become", ["شده"], "participle past"),
                    (803, "کردن", "verb", "to do", ["کند"], "third-person present subjunctive singular")])
        a = _fa_parse("کندشده", [("VERB", "کردن", "root", None)])
        us = glossunits.units("fa", "کندشده", analysis=a)
        self.assertEqual(us[0]["lemma"], "کند")


class LongSentences(Base):
    """A sentence of any length is read whole (it-en 80: Pirandello's 942 characters lost their last 12 chunks)."""

    def test_a_long_sentence_is_read_to_its_end(self):
        s = " ".join(["la casa"] * 200) + " la fine"
        us = glossunits.units("it", s)
        self.assertEqual(max(u["span"][1] for u in us), len(s))


class Elision(Base):
    """An elided clitic, article or conjunction written onto the next word is a word of its own, in every language
    whose recipe lists elisions (it-en 37 «m'ero» read as ero "heroin", 40 «c'era» as era "age")."""

    def test_an_elided_clitic_and_its_verb_are_two_words(self):
        for s, want in (("non m'ero sentito", ["non", "m'", "ero", "sentito"]),
                        ("v'era l\u2019ombra", ["v'", "era", "l\u2019", "ombra"]),
                        ("ch'io sappia", ["ch'", "io", "sappia"])):
            self.assertEqual([w["word"] for w in glossunits.read("it", s, analysis=False)["words"]], want)

    def test_a_curly_apostrophe_is_the_closed_lists_straight_one(self):
        self.assertEqual(glossunits._words_of("it", "l\u2019ombra")[0]["fold"], "l'")
        self.assertEqual(glossunits.units("it", "l\u2019ombra")[0]["kind"], "grammar")


class PersianGlued(Base):
    """A preposition or و written onto its word that no source knows whole (dict's single-word measure)."""

    def test_a_preposition_glued_to_its_noun(self):
        # dict's forty: به‌حلق, بپایش, هزارو (یک) are two words; a word of the dictionary and a verb stay whole
        _add("fa", [(830, "حلق", "noun", "throat", []), (831, "پا", "noun", "foot", ["پایش"], "possessive"),
                    (832, "هزار", "noun", "thousand", []), (833, "بردار", "noun", "vector", [])])
        glossunits._LOOKED.clear()
        self.assertEqual([w["word"] for w in glossunits._words_of("fa", "به\u200cحلق")], ["به", "حلق"])
        self.assertEqual([(w["word"], w["fold"]) for w in glossunits._words_of("fa", "بپایش")],
                         [("ب", "به"), ("پایش", "پایش")])
        self.assertEqual([w["word"] for w in glossunits._words_of("fa", "هزارو یک")], ["هزار", "و", "یک"])
        self.assertEqual([w["word"] for w in glossunits._words_of("fa", "بردار")], ["بردار"])


class TurkishForms(Base):
    """tr-en group D: a case ending is no verb's wish (taşına: taş), an aorist closing its clause no noun (derdi:
    demek), a negative aorist the dictionary has as an adjective before a noun is the adjective (utanmaz yalancı)."""

    def test_the_listed_form_before_the_longest_stem(self):
        _add("tr", [(840, "taş", "noun", "stone", ["taşına"], "dative possessed-single possessive third-person"),
                    (841, "taşınmak", "verb", "to move", ["taşına"], "optative singular third-person"),
                    (842, "demek", "verb", "to say", ["derdi"], "aorist past singular third-person"),
                    (843, "dert", "noun", "trouble", ["derdi"], "accusative definite"),
                    (844, "utanmaz", "adj", "shameless", []),
                    (845, "utanmak", "verb", "to be ashamed", ["utanmaz"], "aorist negative singular third-person"),
                    (846, "yalancı", "noun", "liar", [])])
        glossunits._LOOKED.clear()
        glossunits._ENTRIES.clear()
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "taşına koydum")][:1], ["taş"])
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "hadi derdi.")][-1:], ["demek"])
        self.assertEqual([u["lemma"] for u in glossunits.units("tr", "Utanmaz yalancı!")], ["utanmaz", "yalancı"])


class EnglishAsTheText(Base):
    """en-AS-THE-TEXT G4 and G6: a past after its subject is the verb, an entry's ellipsis of its own words is no
    unit, and English's simple past is «past», never Italian's «p.r.»."""

    def test_a_past_after_its_subject_is_the_verb(self):
        _add("en", [(850, "opened", "adj", "having undergone opening", []),
                    (851, "open", "verb", "to open", ["opened"], "participle past, past"),
                    (852, "man", "noun", "man", []), (853, "door", "noun", "door", [])])
        glossunits._LOOKED.clear()
        ws = glossunits.read("en", "the man opened the door", analysis=False)["words"]
        self.assertEqual([w["lemmas"][0] for w in ws if w["word"] == "opened"], ["open"])
        ws = glossunits.read("en", "the opened door", analysis=False)["words"]
        self.assertEqual([w["lemmas"][0] for w in ws if w["word"] == "opened"], ["opened"])

    def test_an_ellipsis_is_no_unit(self):
        _add("en", [(854, "the house down", "adv", "very much", ["the house"], "abbreviation, ellipsis"),
                    (855, "house", "noun", "house", [])])
        glossunits._LOOKED.clear()
        glossunits._ENTRIES.clear()
        self.assertNotIn("the house down", [u["lemma"] for u in glossunits.units("en", "leave the house")])

    def test_the_english_past_is_past(self):
        import languages
        L = languages.get_or_default("en")
        self.assertEqual(glossendings._simple_past(L, "3sg p.r.", glossendings.NAMES["en"]), "3sg past")
        self.assertEqual(glossendings._simple_past(languages.get_or_default("it"), "3sg p.r.",
                                                   glossendings.NAMES["en"]), "3sg p.r.")


class ItalianObjectClitics(Base):
    """Each object clitic its own table (ti is tu's, never si's), and the article or the pronoun by the word after it
    (it-en 86 «lo avrebbe fatto», 87 «come gli stava»: no article before a verb)."""

    def test_ti_is_tus(self):
        _add("it", [(860, "si", "pron", "oneself", ["ti"], "second-person, singular"),
                    (861, "tu", "pron", "you", ["ti"], "accusative, dative")])
        glossunits._LOOKED.clear()
        self.assertEqual(glossunits.units("it", "ti")[0]["lemma"], "tu")

    def test_no_article_before_a_verb(self):
        _add("it", [(862, "gli", "pron", "to him", []), (863, "la", "article", "the", ["gli"], "masculine plural"),
                    (864, "stare", "verb", "to stay", ["stava"], "third-person imperfect singular"),
                    (865, "occhio", "noun", "eye", ["occhi"], "plural")])
        glossunits._LOOKED.clear()
        glossunits._ENTRIES.clear()
        pos = lambda s: [(w["word"], w["_hits"][0]["pos"]) for w in glossunits.read("fa" if 0 else "it", s,
                                                                                    analysis=False, _keep=True)["words"]]
        self.assertEqual(pos("gli stava")[0], ("gli", "pron"))
        self.assertEqual(pos("gli occhi")[0], ("gli", "article"))


class CurlyApostrophe(Base):
    """A curly apostrophe, as books are typeset, reads as the straight one in every language (don’t, the man’s)."""

    def test_english_contractions(self):
        _add("en", [(870, "don't", "verb", "do not", []), (871, "man", "noun", "man", ["man's"], "possessive")])
        glossunits._LOOKED.clear()
        for a, b in (("don't", "don\u2019t"), ("man's", "man\u2019s")):
            self.assertEqual([u["lemma"] for u in glossunits.units("en", a)],
                             [u["lemma"].replace("\u2019", "'") for u in glossunits.units("en", b)])


class PersianVowelMarks(Base):
    """A Persian word with its vowels written (a vocalised book) is read as the word without them: the dictionary
    keeps marks on a verb's inflected forms only (بَر: بردن's stem, never the preposition), and a final zir is the
    ezafe, never the spoken copula (زَنِ: زن)."""

    def test_a_marked_word_is_the_unmarked_one(self):
        _add("fa", [(880, "بر", "prep", "on", []), (881, "بردن", "verb", "to carry", ["بَر"], "present stem"),
                    (882, "زن", "noun", "woman", []), (883, "زدن", "verb", "to hit", ["زَن"], "present stem")])
        glossunits._LOOKED.clear()
        for marked, bare in (("بَر", "بر"), ("زَن", "زن"), ("زَنِ", "زن")):
            self.assertEqual(glossunits.units("fa", marked)[0]["lemma"], bare, marked)

    def test_a_dialects_spelling_stands_behind(self):
        _add("fa", [(884, "کلید", "noun", "key", ["کلیک"], "alternative Kabuli dialectal"),
                    (885, "کلیکی", "adj", "clicky", ["کلیک"], "singular")])
        glossunits._LOOKED.clear()
        self.assertEqual(glossunits.units("fa", "کلیک")[0]["lemma"], "کلیکی")


class GermanFormTable(Base):
    """de-en group B: the dictionary's inflection rows never overrule what the word is. A row the dump marks its own
    error or obsolete stands behind a clean one (unsere: unser), a personal pronoun's form is its pronoun (euch: ihr,
    never ich), a capital at a sentence's start whose rows are another word's old spelling is the small word (Man:
    man)."""

    def test_the_form_table_stands_behind(self):
        _add("de", [(890, "sein", "det", "his", ["unsere"], "error-unrecognized-form feminine first-person"),
                    (891, "unser", "det", "our", ["unsere"], "feminine nominative singular"),
                    (892, "ich", "pron", "I", ["euch"], "dative error-unrecognized-form personal plural pronoun"),
                    (893, "ihr", "pron", "you", []),
                    (894, "Mann", "noun", "man", ["Man"], "alternative obsolete"),
                    (895, "man", "pron", "one", [])])
        glossunits._LOOKED.clear()
        lem = lambda s: [u["lemma"] for u in glossunits.units("de", s)]
        self.assertEqual(lem("unsere"), ["unser"])
        self.assertEqual(lem("euch"), ["ihr"])
        self.assertEqual(lem("Man")[0], "man")


class OwnDictionaryForAnyWord(Base):
    """A word no bilingual dictionary has that the language's own has (as itself or a form of its lemma): its page, in
    every language with one (de-en group D: entrungen: entringen); a proper name there stays out."""

    def test_a_form_only_the_own_dictionary_has(self):
        import owndict
        own = {"rimasta": [{"id": "it.wiktionary:1", "headword": "rimanere", "pos": "verb", "via": "form",
                            "of": "rimanere"}],
               "Mendelo": [{"id": "it.wiktionary:2", "headword": "Mendelo", "pos": "propn", "via": ""}]}
        with mock.patch.object(owndict, "available", lambda code: True), \
                mock.patch.object(owndict, "entries", lambda code, word, **kw: own.get(word, [])):
            glossunits._LOOKED.clear()
            self.assertEqual(glossunits.units("it", "rimasta")[0]["lemma"], "rimanere")
            self.assertEqual(glossunits._own_whole("it", "Mendelo", {}), {})


class EnglishContractions(Base):
    """en-tr group D (113 «I couldn't hold myself», 123 «But he'd fallen»): a contraction standing as a unit of its own
    is its two words, the negation and the modal kept; inside a longer entry it stays that entry's."""

    def test_two_words(self):
        _add("en", [(900, "couldn't", "verb", "could not", []), (901, "he'd", "contraction", "he had; he would", []),
                    (902, "fall", "verb", "to fall", ["fallen"], "participle past, past"),
                    (903, "hold", "verb", "to hold", []), (904, "not", "adv", "not", []),
                    (905, "man", "noun", "man", ["man's"], "possessive")])
        glossunits._LOOKED.clear()
        lem = lambda s: [(u["words"][0], u["lemma"]) for u in glossunits.units("en", s)]
        self.assertEqual(lem("I couldn't hold")[1:3], [("could", "could"), ("n't", "not")])
        self.assertEqual(lem("but he'd fallen")[1:], [("he", "he"), ("'d", "have"), ("fallen", "fall")])
        self.assertEqual(lem("he\u2019d go")[:2], [("he", "he"), ("\u2019d", "would")])
        self.assertEqual(lem("the man's hat")[1], ("man's", "man"))

    def test_a_piece_has_its_citation_form(self):
        # the lemma a learner looks up (isn't: be + not; he'd gone: have), the form spelled out beside it
        _add("en", [(906, "be", "verb", "to be", ["is", "am"], "present"), (907, "have", "verb", "to have", ["had"], "past"),
                    (908, "go", "verb", "to go", ["gone"], "participle past"), (909, "not", "adv", "not", []),
                    (919, "I", "pron", "I", []), (918, "I'm", "contraction", "I am", [])])
        glossunits._LOOKED.clear()
        got = lambda s: [(u["words"][0], u["lemma"], u.get("expanded")) for u in glossunits.units("en", s)]
        self.assertEqual(got("it isn't")[1:], [("is", "be", "is"), ("n't", "not", "not")])
        self.assertEqual(got("I'm here")[:2], [("I", "I", "I"), ("'m", "be", "am")])
        self.assertEqual(got("he'd gone")[1:], [("'d", "have", "had"), ("gone", "go", None)])


class EnglishCommonCapitals(Base):
    """en-tr group E (55 «Said there was nothing», 58 «in the War?», 135 «The Black»): an English capital that is an
    ordinary word at a sentence's start is that word, where the dictionary's name came first and the small word is no
    noun; after an article, the capital's own common entry (the German language)."""

    def test_said_opening_a_sentence(self):
        _add("en", [(910, "Said", "name", "Said", []), (911, "say", "verb", "to say", ["said"], "past, participle past"),
                    (912, "German", "adj", "of Germany", []), (913, "German", "name", "Germany's", []),
                    (914, "language", "noun", "language", [])])
        glossunits._LOOKED.clear()
        us = glossunits.units("en", "Said there was nothing")
        self.assertEqual((us[0]["kind"], us[0]["lemma"]), ("word", "say"))
        us = glossunits.units("en", "the German language")
        self.assertNotEqual(us[1]["kind"], "name")


class FunctionWords(Base):
    """The closed classes of fr, es, ca, de, hi, ar, ja, zh in lib/lang/<code>.grammar.json (counted from the analyzer's
    tags, struck by hand): an auxiliary, an article, a possessive, a preposition is grammar, not a word to learn
    (models' «va anar a casa seva», «ist zu seinem Haus gegangen»); and an idiom a French ça or il y, a Spanish
    clitic opens is still a unit (il y a, lo que), as before the lists."""

    def test_every_language_has_its_closed_classes(self):
        for code in ("fr", "es", "ca", "de", "hi", "ar", "ja", "zh"):
            g = glossunits.grammar_words(code)
            classes = {v["class"] for v in g.values()}
            self.assertTrue({"PRON", "ADP", "CONJ"} <= classes, (code, classes))

    def test_the_chunker_never_reads_them(self):
        import chunker
        for code in ("fr", "es", "ca", "de", "hi", "ar", "ja", "zh"):
            chunker._LEXICONS.pop(code, None)
            self.assertEqual(chunker._lexicon(code), {}, code)      # lib/lang/<code>.grammar.json is the units' alone

    def test_models_sentences(self):
        for code, s, meant in (("ca", "va anar a casa seva", {"anar", "casa"}),
                               ("de", "ist zu seinem Haus gegangen", {"haus", "gegangen"}),
                               ("fr", "il a vu sa mère", {"vu", "mère"}),
                               ("es", "ha ido a su casa", {"ido", "casa"})):
            g = glossunits.grammar_words(code)
            self.assertEqual({w.lower() for w in s.split() if w.lower() not in g}, meant, code)

    def test_idioms_of_grammar_words_stay_units(self):
        for code in ("fr", "es"):
            make_dict(lookup.path_for(code), [])
        _add("fr", [(920, "il y a", "phrase", "there is", []), (921, "chat", "noun", "cat", []),
                    (922, "un", "article", "a", [])])
        _add("es", [(930, "lo que", "pron", "what", []), (931, "dices", "verb", "you say", [])])
        glossunits._LOOKED.clear()
        us = glossunits.units("fr", "Il y a un chat")
        self.assertEqual(us[0]["words"], ["Il", "y", "a"])
        us = glossunits.units("es", "lo que dices")
        self.assertEqual(us[0]["words"], ["lo", "que"])


class EnglishPossessiveSlot(Base):
    """An entry's «one's», «someone's» is any possessive (my, your, his, her, its, our, their), its «oneself» any
    reflexive (myself ... themselves): «made up their mind» is make up one's mind, «behaved herself» behave oneself.
    A plain placeholder (someone, something) still takes no determiner: «change the mind» is no change one's mind."""

    def setUp(self):
        super().setUp()
        _add("en", [(960, "make up one's mind", "verb", "to decide", []), (961, "make", "verb", "to make", ["made"],
                     "past"), (962, "up", "adv", "up", []), (963, "mind", "noun", "mind", []),
                    (964, "change one's mind", "verb", "to change opinion", []),
                    (965, "change", "verb", "to change", ["changed"], "past"),
                    (966, "behave oneself", "verb", "to behave well", []),
                    (967, "behave", "verb", "to behave", ["behaved"], "past"),
                    (971, "get one's", "verb", "to get one's comeuppance", []), (972, "get", "verb", "to get",
                     ["got"], "past"), (973, "present", "noun", "present", []),
                    (968, "pull someone's leg", "verb", "to tease", []), (969, "pull", "verb", "to pull", ["pulled"],
                     "past"), (970, "leg", "noun", "leg", [])])
        glossunits._ENTRIES.clear()
        glossunits._LOOKED.clear()

    def joined(self, s):
        return [(u["words"], u["lemma"]) for u in glossunits.units("en", s) if len(u["words"]) > 1]

    def test_any_possessive_for_ones(self):
        for s, words, lemma in (("They made up their mind.", ["made", "up", "their", "mind"], "make up one's mind"),
                                ("She changed her mind.", ["changed", "her", "mind"], "change one's mind"),
                                ("I changed my mind.", ["changed", "my", "mind"], "change one's mind"),
                                ("He pulled my leg.", ["pulled", "my", "leg"], "pull someone's leg")):
            self.assertIn((words, lemma), self.joined(s), s)

    def test_any_reflexive_for_oneself(self):
        self.assertIn((["behaved", "herself"], "behave oneself"), self.joined("She behaved herself."))
        self.assertIn((["Behave", "yourselves"], "behave oneself"), self.joined("Behave yourselves!"))

    def test_a_possessive_needs_its_noun(self):
        # «her» in «get her a present» is no «one's» of «get one's»: the entry ends with the slot, and a possessive
        # there is the determiner of the next noun
        self.assertNotIn("get one's", [l for _w, l in self.joined("I've got to get her a present.")])
        self.assertNotIn("get one's", [l for _w, l in self.joined("He got her to eat.")])

    def test_no_article_for_ones(self):
        self.assertNotIn("change one's mind", [l for _w, l in self.joined("They changed the mind of the voters.")])


class EnglishPeriphrastic(Base):
    """The second engine lane's English auxiliaries of several words (glossphrase.PERIPHRASTIC): before a bare
    infinitive, the auxiliary with its own form is ONE unit, kind grammar, its lemma the table's key (be going to, have
    to, used to, be able to, ought to, would rather, be about to), the verb after it a unit of its own; the contraction
    split feeds it ('d rather, 'm gonna, gotta).  «I am used to it», «has to do with», «going to the station» stay."""

    def setUp(self):
        super().setUp()
        _add("en", [(940, "play", "verb", "to play", []), (941, "go", "verb", "to go", ["going"], "participle present"),
                    (942, "have", "verb", "to have", ["had", "has"], "past"), (943, "be", "verb", "to be",
                     ["are", "were", "am", "is"], "present"), (944, "stay", "verb", "to stay", []),
                    (945, "leave", "verb", "to leave", []), (946, "win", "verb", "to win", []),
                    (947, "see", "verb", "to see", []), (948, "station", "noun", "station", []),
                    (949, "to do with", "phrase", "to concern", []), (950, "money", "noun", "money", []),
                    (951, "use", "verb", "to use", ["used"], "past"), (952, "swim", "verb", "to swim", []),
                    (953, "it", "pron", "it", []), (954, "rather", "adv", "rather", []),
                    (955, "about", "prep", "about", []), (956, "I", "pron", "I", []),
                    (957, "I'm", "contraction", "I am", []), (958, "I'd", "contraction", "I would", [])])
        glossunits._LOOKED.clear()

    def got(self, s):
        return [(u["words"], u["lemma"], u["kind"]) for u in glossunits.units("en", s)]

    def test_one_unit_before_a_bare_infinitive(self):
        for s, words, key, verb in (("they are going to play", ["are", "going", "to"], "be going to", "play"),
                                    ("I had to go", ["had", "to"], "have to", "go"),
                                    ("I'd rather stay", ["'d", "rather"], "would rather", "stay"),
                                    ("they were about to leave", ["were", "about", "to"], "be about to", "leave"),
                                    ("I'm gonna win", ["'m", "gonna"], "be going to", "win"),
                                    ("you gotta see", ["gotta"], "have to", "see"),
                                    ("we used to swim", ["used", "to"], "used to", "swim"),
                                    ("he isn't going to play", ["is", "going", "to"], "be going to", "play")):
            us = self.got(s)
            k = next((i for i, u in enumerate(us) if u[0] == words), None)
            self.assertIsNotNone(k, (s, us))
            self.assertEqual(us[k][1:], (key, "grammar"), s)
            self.assertEqual(us[k + 1][0] if us[k + 1][0] != ["n't"] else us[k + 2][0], [verb], s)

    def test_before_a_phrasal_verb(self):
        # (en-de row 143: «had to go back to the brewery»; the verb opens a unit of its own, which stays whole)
        _add("en", [(959, "go back", "verb", "to return", []), (960, "back", "adv", "back", [])])
        s = "he had to go back"
        rows = [("he", "he", "PRON", 1, "nsubj"), ("had", "have", "VERB", None, "root"), ("to", "to", "PART", 3, "mark"),
                ("go", "go", "VERB", 1, "xcomp"), ("back", "back", "ADV", 3, "advmod")]
        us = [(u["words"], u["lemma"], u["kind"]) for u in glossunits.units("en", s, analysis=parsed("en", s, rows))]
        self.assertIn((["had", "to"], "have to", "grammar"), us)
        self.assertIn((["go", "back"], "go back", "compound-verb"), us)

    def test_what_stays(self):
        for s in ("I am used to it", "it has to do with money", "she's going to the station", "I'd rather"):
            self.assertFalse([u for u in self.got(s) if u[2] == "grammar" and len(u[0]) > 1 or u[0] == ["gonna"]],
                             (s, self.got(s)))


class FormOfAnotherPhrase(Base):
    """en-de row 44: en.db files «for a moment» as an alternative form of «for a minute» (Wiktionary's line), and the
    unit was named «for a minute», leaving «einen» of the translation unglossed.  A form of several words whose content
    words are not the headword's is named as written, the entry it is filed under kept for its senses and said in the
    note; a misspelling (do to: due to) gives no entry; «went to bed» is still go to bed.  (The readers: 14 of 20
    changed places were «for a moment», whose sense «briefly» fits: the join stays, only the name changes.)"""

    def setUp(self):
        super().setUp()
        _add("en", [(1301, "for a minute", "prep_phrase", "briefly", ["for a moment"], "alternative"),
                    (1302, "moment", "noun", "moment", []), (1303, "go to bed", "verb", "to retire", ["went to bed"]),
                    (1304, "go", "verb", "to go", ["went"], "past"), (1305, "bed", "noun", "bed", []),
                    (1306, "due to", "prep", "because of", ["do to"], "misspelling"),
                    (1307, "rain", "noun", "rain", [])])
        glossunits._LOOKED.clear()

    def test_named_as_written(self):
        u = next(u for u in glossunits.units("en", "she lingered for a moment") if len(u["words"]) > 1)
        self.assertEqual((u["lemma"], u["entry"]["headword"], u["entry"]["id"]), ("for a moment", "for a minute", 1301))
        self.assertIn("for a minute", u["note"])

    def test_a_misspelling_gives_no_entry(self):
        self.assertNotIn("due to", [u["lemma"] for u in glossunits.units("en", "do to rain")])

    def test_an_inflected_form_still_matches(self):
        us = [u["lemma"] for u in glossunits.units("en", "he went to bed")]
        self.assertIn("go to bed", us)


class GermanCitationOverParse(Base):
    """Coordinator, after 73e1d17a: the lemma a learner sees is the dictionary's citation form, the parse's lemma for a
    pronoun or determiner taken only where the dictionary has a page of it.  de.db has no page «dies», so «diesem»
    stays dieser (163 of 163 in 966 German sentences); a stricter rule, the parse's lemma only where the form is filed
    under it, read worse (allen, allem: pages of inflected forms; reader 10 right, 8 wrong of 20) and was not kept."""

    def test_the_dictionary_headword_stands(self):
        make_dict(lookup.path_for("de"), [])
        _add("de", [(960, "dieser", "pron", "this", ["diesem", "diese"]), (964, "Haus", "noun", "house", []),
                    (962, "sein", "det", "his", ["seinem"]), (965, "seiner", "pron", "of him", [])])
        glossunits._LOOKED.clear()
        s = "in diesem Haus"
        us = glossunits.units("de", s, analysis=parsed("de", s, [("in", "in", "ADP", 2, "case"),
                                                                ("diesem", "dies", "DET", 2, "det"),
                                                                ("Haus", "Haus", "NOUN", None, "root")]))
        self.assertEqual(us[1]["lemma"], "dieser")
        s = "in seiner Haus"
        us = glossunits.units("de", s, analysis=parsed("de", s, [("in", "in", "ADP", 2, "case"),
                                                                ("seiner", "sein", "DET", 2, "det:poss"),
                                                                ("Haus", "Haus", "NOUN", None, "root")]))
        self.assertEqual(us[1]["lemma"], "sein")


class GrammarFilesSwitch(Base):
    """Coordinator, after c410d177: the eight languages' lists (lib/lang/<code>.grammar.json) change a unit's KIND only
    behind glossunits.GRAMMAR_FILE_KINDS, default off (grammar_words(code) holds them either way, for models' check);
    and they never refuse an entry: a phrase the dictionary lists is a unit whatever its words' classes (ein paar,
    rien que, lo cual, los cuales, अपने आप, हर कोई), while «i suoi» (Italian's own list) stays out.  (Il y avait is a
    unit through the own dictionary's page «il y avait»; the bilingual «il y a» is a preposition, "ago", which no
    other tense of the verb is read through.)"""

    def setUp(self):
        super().setUp()
        for code, rows in (("de", [(970, "ein paar", "det", "a few", []), (971, "Leute", "noun", "people", [])]),
                           ("fr", [(972, "rien que", "adv", "only", []), (973, "il y a", "phrase", "there is", []),
                                   (974, "avoir", "verb", "to have", ["avait", "a"], "imperfect"),
                                   (975, "chat", "noun", "cat", []), (976, "ça", "pron", "that", [])]),
                           ("es", [(977, "lo cual", "pron", "which", []), (978, "los cuales", "pron", "which", []),
                                   (979, "dijo", "verb", "said", [])]),
                           ("hi", [(980, "अपने आप", "adv", "by oneself", []), (981, "हर कोई", "pron", "everyone", []),
                                   (982, "आया", "verb", "came", [])])):
            make_dict(lookup.path_for(code), [])
            _add(code, rows)
        glossunits._LOOKED.clear()

    def units(self, code, s, on):
        with mock.patch.object(glossunits, "GRAMMAR_FILE_KINDS", on):
            glossunits._LOOKED.clear()
            return glossunits.units(code, s)

    def test_listed_entries_are_units(self):
        for on in (False, True):
            for code, s, words in (("de", "ein paar Leute", ["ein", "paar"]), ("fr", "rien que ça", ["rien", "que"]),
                                   ("es", "lo cual dijo", ["lo", "cual"]), ("es", "los cuales dijo", ["los", "cuales"]),
                                   ("hi", "अपने आप आया", ["अपने", "आप"]), ("hi", "हर कोई आया", ["हर", "कोई"]),
                                   ("fr", "il y a un chat", ["il", "y", "a"])):
                self.assertIn(words, [u["words"] for u in self.units(code, s, on)], (on, code, s))

    def test_the_switch_and_the_kind(self):
        self.assertIn("ist", glossunits.grammar_words("de"))           # models' check, either way
        k = lambda on: [u["kind"] for u in self.units("de", "ist Leute", on)][0]
        self.assertNotEqual(k(False), "grammar")
        self.assertEqual(k(True), "grammar")
        self.assertFalse(glossunits.GRAMMAR_FILE_KINDS)

    def test_i_suoi_stays_out(self):
        make_dict(lookup.path_for("it"), [])
        _add("it", [(983, "i suoi", "pron", "his own", []), (984, "il", "article", "the", ["i"]),
                    (985, "suo", "det", "his", ["suoi"])])
        glossunits._LOOKED.clear()
        self.assertNotIn(["i", "suoi"], [u["words"] for u in glossunits.units("it", "i suoi")])


class SameSpelling(unittest.TestCase):
    """A light verb's noun written another way is still its bare noun (the recipe's same_spelling): دلجوئی می‌کرد is
    دلجویی کردن.  Development row fa-en 15 (diag-c)."""

    def test_the_hamza_seat_is_the_same_noun(self):
        s = "تنها چیزی که از من دلجوئی می‌کرد امید نیستی پس از مرگ بود."
        a = analyzer.analyze("fa", s, syntax=True)
        if not (a.ok and any(w.relation == "compound:lvc" for t in a.tokens for w in t.parsed())):
            self.skipTest("no Persian syntax here")
        got = [u for u in glossunits.units("fa", s, analysis=a) if u["kind"] == "compound-verb"]
        self.assertEqual([[s[p:q] for p, q in u["pieces"]] for u in got], [["دلجوئی", "می‌کرد"]])


class UnitLinks(unittest.TestCase):
    """unit_links: a sure unit the cut parted, with its head's chunk and the others' (lane A's division)."""

    def test_a_compound_verb_over_two_chunks(self):
        s = "Non posso fare a meno di pensare a lei."
        a = analyzer.analyze("it", s, syntax=True)
        if not (a.ok and any(w.relation for t in a.tokens for w in t.parsed())):
            self.skipTest("no Italian syntax here")
        spans = [[0, 14], [15, 21], [22, 32], [33, 39]]
        got = glossunits.unit_links("it", s, spans, analysis=a)
        self.assertEqual([(x["lemma"], x["head"]["chunk"], [o["chunk"] for o in x["others"]]) for x in got],
                         [("fare a meno", 0, [1, 1])])
        self.assertIn(got[0]["certainty"], ("exact", "parse", "form", "guessed"))

    def test_nothing_where_the_cut_parts_no_unit(self):
        s = "Non posso fare a meno di pensare a lei."
        a = analyzer.analyze("it", s, syntax=True)
        self.assertEqual(glossunits.unit_links("it", s, [[0, 21], [22, 39]], analysis=a), [])

    def test_a_bound_word_cut_from_its_head(self):
        s = "Obwohl sie sich im düstern Schatten der hohen Mauern hielten, glühte die Hitze."
        a = analyzer.analyze("de", s, syntax=True)
        if not (a.ok and any((w.feats or {}).get("Reflex") == "Yes" for t in a.tokens for w in t.parsed())):
            self.skipTest("no German reflexive in this parse")
        cut = ["Obwohl sie sich", "im düstern Schatten", "der hohen Mauern hielten,", "glühte die Hitze."]
        spans, at = [], 0
        for c in cut:
            i = s.index(c, at)
            spans.append([i, i + len(c)])
            at = i + len(c)
        got = [(x["kind"], x["relation"], x["head"]["word"], x["head"]["chunk"], [o["chunk"] for o in x["others"]])
               for x in glossunits.unit_links("de", s, spans, analysis=a)]
        self.assertIn(("bound", "reflexive", "hielten", 2, [0]), got)


class FormsNoDictionaryLists(unittest.TestCase):
    """_unlisted: a word no dictionary lists, read as a form of a listed one by the language's data ("unlisted" in
    lib/lang/<code>.lookup.json), after every other reading; and `voice` where the word is a passive."""

    def one(self, code, s, word):
        needs_dictionaries(self, code)
        a = analyzer.analyze(code, s, syntax=True)
        return next(u for u in glossunits.units(code, s, analysis=a) if word in u["words"])

    def test_a_feminine_of_a_base_listed_only_as_itself(self):
        import owndict
        if not owndict.entries("es", "hospiciano", via_forms=False):
            self.skipTest("no hospiciano in the Spanish own dictionary here")
        u = self.one("es", "La niña hospiciana lloraba.", "hospiciana")
        self.assertEqual(u["lemma"], "hospiciano")

    def test_a_separable_prefix_on_a_listed_verb(self):
        import owndict
        if not owndict.entries("de", "jazzen", via_forms=False):
            self.skipTest("no jazzen in the German own dictionary here")
        u = self.one("de", "Er wollte herüberjazzen.", "herüberjazzen")
        self.assertEqual((u["lemma"], u.get("parts")), ("jazzen", ["herüber-", "jazzen"]))

    def test_a_compound_of_listed_words(self):
        u = self.one("de", "Das war ein Hinhaltezug des Gegners.", "Hinhaltezug")
        self.assertEqual((u["lemma"], u.get("parts")), ("Zug", ["hinhalten", "Zug"]))
        self.assertNotEqual(u["kind"], "name")

    def test_a_listed_compound_is_itself(self):
        u = self.one("de", "Die Tageszeit war spät.", "Tageszeit")
        self.assertEqual((u["lemma"], u.get("parts")), ("Tageszeit", None))

    def test_the_passive_reaches_the_unit(self):
        # the passive is the parse's (the analyzer's syntax): a test of the full set-up (tests/setups.py)
        needs_analyzer(self, "ar", syntax=True)
        needs_analyzer(self, "de", syntax=True)
        self.assertEqual(self.one("ar", "ومن ذلك اسْتُطِيرَ قلبها.", "اسْتُطِيرَ").get("voice"), "passive")
        self.assertIsNone(self.one("ar", "كَتَبَ الرجل رسالة.", "كَتَبَ").get("voice"))
        self.assertEqual(self.one("de", "Das Haus wurde im Jahr 1900 gebaut.", "gebaut").get("voice"), "passive")
        self.assertIsNone(self.one("de", "Das Haus wurde im Jahr 1900 gebaut.", "wurde").get("voice"))
        self.assertIsNone(self.one("de", "Ich habe das Haus gebaut.", "gebaut").get("voice"))

    def test_a_language_whose_parse_passive_was_measured_wrong(self):
        # (Italian: passive_parse false in it.lookup.json; «dicevo» came out passive)
        self.assertIsNone(self.one("it", "La casa fu costruita nel 1900.", "costruita").get("voice"))


class SplitVerbHeadword(unittest.TestCase):
    """A separable verb the parse joins (compound:prt) is looked up under the headword its language's dictionary
    writes (German: the particle and the infinitive joined, anfauchen; "split_verb" in lib/lang/<code>.lookup.json),
    and where the parse itself gives the particle to its verb, no count of words between parts them (the span lane's
    class B4 and D: fauchte … an found no entry; gab … zurück six words apart made no unit)."""

    def one(self, s, word):
        needs_dictionaries(self, "de")
        if not analyzer.available("de", syntax=True):
            self.skipTest("no German analyzer here")
        a = analyzer.analyze("de", s, syntax=True)
        return next(u for u in glossunits.units("de", s, analysis=a) if word in u["words"])

    def test_the_particle_and_the_infinitive_joined(self):
        for s, verb, prt, head in (
                ("Erst als Czentovic wieder endlos überlegte, fauchte er ihn plötzlich an.", "fauchte", "an",
                 "anfauchen"),
                ("Er gab mir das Buch zurück.", "gab", "zurück", "zurückgeben")):
            with self.subTest(head=head):
                u = self.one(s, verb)
                self.assertEqual((u["kind"], u["lemma"], (u.get("entry") or {}).get("headword")),
                                 ("split-verb", head, head))
                self.assertIn(prt, u["words"])

    def test_no_count_of_words_parts_what_the_parse_joins(self):
        s = ("Gerade die Regelmäßigkeit meiner Exerzitien gab meiner Denkfähigkeit die schon erschütterte "
             "Sicherheit zurück.")
        u = self.one(s, "gab")
        self.assertEqual((u["lemma"], u["words"]), ("zurückgeben", ["gab", "zurück"]))

class EndingsReadTheSameRead(unittest.TestCase):
    """endings() takes a word from the read of the sentence made with ITS names and register, never the last read
    kept whatever its names: a sentence read twice in one process ends the same both times (core, fa 1442.0, where
    تام had «-am my» on a first read and none on every later one)."""

    S = "پلیسها ساعتها اقامتگاه تام را گشتند، امّا نتوانستند چیزی بیابند."

    def setUp(self):
        needs_dictionaries(self, "fa")
        with glossunits._READS_LOCK:
            glossunits._READS.clear()

    def tam(self, names=None):
        return [u for u in glossunits.units("fa", self.S, names=names) if u.get("words") == ["تام"]][0]

    def keys(self, u, **kw):
        return [e["key"] for e in glossendings.endings("fa", "en", u, sentence=self.S, **kw)]

    def test_a_name_has_no_ending_whatever_was_read_before(self):
        plain, named = self.tam(), self.tam(("Tom",))
        self.assertEqual(self.keys(named, names=("Tom",)), [])
        self.assertEqual(self.keys(plain, names=()), ["my"])   # read without the name, the word peels as before
        self.assertEqual(self.keys(named, names=("Tom",)), [])

    def test_the_same_answer_first_and_after(self):
        u = self.tam()
        first = self.keys(u)
        glossunits.units("fa", self.S, names=("Tom",))         # a read with the name kept after it (unit_links)
        self.assertEqual(self.keys(u), first)                   # names not given: the read with none, not the last
        self.assertEqual(self.keys(u, names=()), first)
        self.assertEqual(self.keys(u, names=(), register=""), first)

    def test_no_sentence_given_the_read_with_these_names(self):
        u = self.tam()
        glossunits.units("fa", self.S, names=("Tom",))         # the last read kept has the name
        keys = lambda **kw: [e["key"] for e in glossendings.endings("fa", "en", u, **kw)]
        self.assertEqual(keys(), ["my"])
        self.assertEqual(keys(names=("Tom",)), [])

    def test_the_chunks_it_was_read_with(self):
        # an ezafe is put on a word by its group, and no group crosses a chunk: a read of the whole sentence kept in
        # between (unit_links, a re-gloss) gave the chunk's last word an «-e of» it had not the first time
        s = "کتابِ علی گم شد."
        cut = [(0, 5), (6, len(s))]
        keys = lambda u, **kw: [e["key"] for e in glossendings.endings("fa", "en", u, sentence=s, **kw)]
        u = glossunits.units("fa", s, bounds=cut)[0]
        self.assertEqual(u["words"], ["کتابِ"])
        first = keys(u, bounds=cut)
        self.assertNotIn("ezafe", first)
        whole = glossunits.units("fa", s)[0]
        self.assertIn("ezafe", keys(whole))                     # the whole sentence's read has it
        self.assertEqual(keys(u, bounds=cut), first)            # and the chunks' read is still the one asked
        other = [(0, 9), (10, len(s))]                          # the same sentence cut elsewhere
        self.assertIn("ezafe", keys(glossunits.units("fa", s, bounds=other)[0], bounds=other))
        self.assertEqual(keys(u, bounds=cut), first)


class ParseNameNeverACommonWord(unittest.TestCase):
    """A parse's PROPN is a name's witness only where neither the word nor any lemma the look-up gives it (the form
    table's, the analyzer's) is a common word of the dictionary: Johannisbeeren, Stachelbeeren, Himbeeren are the
    plurals of nouns, whatever UDPipe calls them (core's table of names' entries, 2026-12-25).  A name written onto
    another of the parse's names with a hyphen keeps it (Hohen-Cremmen: no «hoch»)."""

    def setUp(self):
        needs_dictionaries(self, "de")
        if not analyzer.available("de"):
            self.skipTest("needs the German analyzer")

    def test_a_plural_of_a_noun_is_no_name(self):
        us = glossunits.units("de", "Im Garten wuchsen Johannisbeeren, Stachelbeeren und Himbeeren.", analysis="auto")
        got = [(u["words"][0], u["kind"], u["lemma"]) for u in us if u["words"][0].endswith("beeren")]
        self.assertEqual(got, [("Johannisbeeren", "word", "Johannisbeere"), ("Stachelbeeren", "word", "Stachelbeere"),
                               ("Himbeeren", "word", "Himbeere")])

    def test_a_name_no_dictionary_has_stays_the_parses(self):
        us = glossunits.units("de", "Holmes sah mich an.", analysis="auto")
        self.assertEqual([(u["kind"], u.get("name_by")) for u in us if u["words"] == ["Holmes"]], [("name", "propn")])

    def test_a_hyphened_name_keeps_its_common_piece(self):
        us = glossunits.units("de", "In Hohen-Cremmen sagten wir immer, das sei das Eitelste.", analysis="auto")
        self.assertIn("name", [u["kind"] for u in us if "Hohen" in u["words"]])


class ParseNameSureOnlyWithACapital(unittest.TestCase):
    """In a cased script the capital is the witness: inside a sentence it beats a common word (Nuto), opening a
    sentence it stays one where the word is no common word (Effi: of the parse-only names opening a sentence on own
    sentences 20 right, 4 wrong), a heading in capitals is none.  With no capitals the parse's name stands as before
    the mend (held back: 9 right to 7 wrong)."""

    def names(self, code, s):
        if not analyzer.available(code):
            self.skipTest("needs the analyzer for " + code)
        return [(" ".join(u["words"]), u.get("sure")) for u in glossunits.units(code, s, analysis="auto")
                if u["kind"] == "name"]

    def test_inside_a_cased_sentence_sure(self):
        needs_dictionaries(self, "es")
        self.assertIn(("Tirafogo", True), self.names("es", "Durante largo tiempo Tirafogo quedó tendido de cara."))

    def test_opening_a_cased_sentence_still_sure(self):
        needs_dictionaries(self, "de")
        self.assertIn(("Effi", True), self.names("de", "Effi hatte damals keine Zeit für ihn."))

    def test_inside_a_cased_sentence_a_capital_beats_a_common_word(self):
        # (nuto, «naked», is a common word; inside a sentence its capital is the witness: Nuto, 15 times in a book)
        needs_dictionaries(self, "it")
        self.assertIn(("Nuto", True), self.names("it", "Quella sera Nuto mi disse che era tardi."))

    def test_a_heading_in_capitals_is_no_witness(self):
        needs_dictionaries(self, "ca")
        self.assertNotIn(("JUTGE", True), self.names("ca", "L'EGUA ÉS PRESENTADA A LA FAMÍLIA DEL JUTGE."))

    def test_no_capitals_the_parse_as_before(self):
        # (held back by the coordinator, 2026-12-25: with no capitals the parse alone stays sure, 9 right to 7
        # wrong was under the bar; कलुआ is a name the readers wanted)
        needs_dictionaries(self, "hi")
        got = self.names("hi", "तब भी करवट बदलकर अंगड़ाई लेते हुए कलुआ ने केवल एक जम्भाई ली।")
        self.assertIn(("कलुआ", True), got)


class ClassNeverTakesAnotherWordsSpelling(unittest.TestCase):
    """A grammar word takes its class's reading first, but never another headword the dictionary reaches only as
    an alternative spelling of it where the word's own rows are a character's, with no part of speech: 才 «only
    then» (ADV in zh's closed list) stays 才, never 儕 chái, whose Wu adverb «all» Wiktionary also writes 才
    (grammar lane, zh 64886.5).  Of the 1,299 closed-list words of every language, only 才 changes."""

    def setUp(self):
        needs_dictionaries(self, "zh")

    def test_cai_stays_cai(self):
        for s in ("鲟鱼的寿命有时能超过50年，长得大到少数的捕食者才会去猎。", "捕食者才会去猎。"):
            got = [w["lemmas"][:1] for w in glossunits.read("zh", s, analysis=False, _keep=True)["words"]
                   if w["word"] == "才"]
            self.assertEqual(got, [["才"]], s)


class WrittenEntryPos(unittest.TestCase):
    """A written entry's part of speech as lib/written.py writes it, a UD tag (VERB, ADV), is the dictionary's (verb,
    adv): a compound verb from it is a verb to the joiner (dict, hi जान बचाना)."""

    def setUp(self):
        needs_dictionaries(self, "hi")

    def test_ud_tags(self):
        rows = [("जान बचाना", "VERB"), ("अच्छी तरह", "ADV"), ("काम करना", "verb"), ("एक दम", "")]
        with mock.patch.object(glossunits, "_written_multiword", lambda code, gloss: rows):
            glossunits._ENTRIES.clear()
            token = glossunits._GUARD.set(glossunits.Guard("en", frozenset()))
            try:
                e = glossunits._entries("hi").entry
            finally:
                glossunits._GUARD.reset(token)
                glossunits._ENTRIES.clear()
        got = {k[1]: e[k][1] for k in e if isinstance(k, tuple) and k[0] == "written"}
        self.assertEqual({h: got.get(h) for h, _p in rows if h in got},
                         {h: want for h, want in (("जान बचाना", "verb"), ("अच्छी तरह", "adv"), ("काम करना", "verb"),
                                                  ("एक दम", "phrase")) if h in got})
        self.assertIn("जान बचाना", got)


class OwnTransliterationNoName(unittest.TestCase):
    """A sentence in another script that writes Latin words itself (Tatoeba's own transliteration in brackets) hears
    none of them as a name: «(Bastani …)» is the sentence's بستنی, ice cream, never the translation's name
    Bastani (core, 2026-12-25).  A name the sentence does not write in Latin is heard as before (Tom: تام)."""

    def setUp(self):
        needs_dictionaries(self, "fa")

    def test_bastani(self):
        s = "بستنی خوراکی مورد علاقۀ من است. (Bastani xorāki ye mored e alāqe ye man ast)"
        us = glossunits.units("fa", s, names=["Bastani"])
        self.assertEqual([u["kind"] for u in us if u["words"] == ["بستنی"]], ["word"])

    def test_tom_still_heard(self):
        s = "پلیسها ساعتها اقامتگاه تام را گشتند، امّا نتوانستند چیزی بیابند."
        us = glossunits.units("fa", s, names=["Tom"])
        self.assertEqual([(u["kind"], u.get("name_by")) for u in us if u["words"] == ["تام"]], [("name", "names")])


class CharacterTwinIsTheWord(unittest.TestCase):
    """A Chinese character the dictionary lists only under its traditional twin (说: 說, "another spelling") is the
    word, never "a word no dictionary has": its entry is the twin's (core, 2026-12-25: 说 让 会 with entry None)."""

    def setUp(self):
        needs_dictionaries(self, "zh")

    def test_twins_have_their_entry(self):
        us = glossunits.units("zh", "他说你会来。")
        for word in ("说", "会"):
            got = [u for u in us if u["words"] == [word]]
            self.assertEqual(len(got), 1, word)
            self.assertIsNotNone(got[0].get("entry"), word)


class GrammarCompounds(unittest.TestCase):
    """The grammar lane's compound prepositions (glossgrammar.compounds) are one more list of heads behind
    GRAMMAR_COMPOUNDS: on, «به صورت» before its object is one unit and its object stays out; off, two words."""

    ROWS = [{"head": "به صورت", "pieces": ["به", "صورت"], "pos": "prep", "gloss": "in the form of", "ezafe": True,
             "governs": None}]
    S = "او به صورت رسمی آمد."

    def setUp(self):
        needs_dictionaries(self, "fa")

    def units(self, on):
        import glossgrammar
        with mock.patch.object(glossgrammar, "compounds", lambda code: self.ROWS if code == "fa" else [], create=True), \
                mock.patch.object(glossunits, "GRAMMAR_COMPOUNDS", on):
            glossunits._ENTRIES.clear()
            try:
                us = glossunits.units("fa", self.S, analysis=False)
                self.entries = [u.get("entry") for u in us if len(u["words"]) > 1]
                return [(u["words"], u["kind"]) for u in us]
            finally:
                glossunits._ENTRIES.clear()

    def test_on(self):
        got = self.units(True)
        self.assertIn((["به", "صورت"], "phrase"), got)
        self.assertEqual([(e or {}).get("dict") for e in self.entries], ["grammar"])     # (never "own": core reads it)
        self.assertNotIn("رسمی", [w for ws, _k in got if len(ws) > 1 for w in ws])

    def test_a_compound_preposition_ending_in_a_preposition(self):
        # (its last piece is a grammar word by construction: the own entries' edge rule refused every one, and in
        # Catalan, Italian, French and German none became a unit; grammar lane, 2026-12-25)
        import glossgrammar
        rows = {"ca": [{"head": "davant de", "pieces": ["davant", "de"], "pos": "prep"}],
                "it": [{"head": "invece di", "pieces": ["invece", "di"], "pos": "prep"}]}
        for code, s, want in (("ca", "Ens vam trobar davant de la casa.", ["davant", "de"]),
                              ("it", "Prese il treno invece di la macchina.", ["invece", "di"])):
            needs_dictionaries(self, code)
            with mock.patch.object(glossgrammar, "compounds", lambda c: rows.get(c, []), create=True), \
                    mock.patch.object(glossunits, "GRAMMAR_COMPOUNDS", True):
                glossunits._ENTRIES.clear()
                try:
                    got = [u["words"] for u in glossunits.units(code, s, analysis=False) if len(u["words"]) > 1]
                finally:
                    glossunits._ENTRIES.clear()
            self.assertIn(want, got, code)

    def test_off_no_unit_of_several_words(self):
        self.assertEqual([ws for ws, _k in self.units(False) if len(ws) > 1], [])
        self.assertTrue(glossunits.GRAMMAR_COMPOUNDS, "on since its measure (a0.8.11)")


class NounUnderAVerbForm(unittest.TestCase):
    """A Persian noun or adjective + ی that the form table reads as a verb form (کاری: کشتن's «you kill»), where the
    parse says noun or adjective, is that noun with its ending: کار + the indefinite (core's کتاب page, 2026-12-25);
    a verb the parse reads as one stays its verb (بدهی: دادن)."""

    def setUp(self):
        needs_dictionaries(self, "fa")
        if not analyzer.available("fa", syntax=True):
            self.skipTest("needs the Persian analyzer")

    def read(self, s):
        A = analyzer.analyze("fa", s, syntax=True)
        return [(u["words"][0], u["lemma"], [e["key"] for e in glossendings.endings("fa", "en", u, analysis=A, sentence=s)])
                for u in glossunits.units("fa", s, analysis=A) if u["words"][-1].endswith("ی") and u["kind"] != "grammar"]

    def test_the_noun_and_its_indefinite(self):
        self.assertEqual(self.read("او چنین کاری نکرد."), [("کاری", "کار", ["indefinite"])])
        self.assertEqual(self.read("بخشی از کتاب گم شد."), [("بخشی", "بخش", ["indefinite"])])
        self.assertEqual([x[1] for x in self.read("این کتاب چاپی است.")], ["چاپ"])

    def test_an_adjective_made_a_noun_by_its_ye(self):
        # (grammar's case: the parse's NOUN, lemma the whole word, of an adjective's head: «-ness», no «a, one»;
        # an adjective after its noun keeps the indefinite)
        self.assertEqual(self.read("از سلامتی و برخورداری از نعمت شکر کرد.")[-1], ("برخورداری", "برخوردار", ["ness"]))
        self.assertEqual(self.read("او مرد خاصی بود."), [("خاصی", "خاص", ["indefinite"])])

    def test_after_a_written_ezafe(self):
        # (the owner's own example: after a noun's ezafe a modifier or a noun, never a finite verb)
        self.assertEqual([x[1] for x in self.read("این اثرِ چاپی را خواندم.")], ["چاپ"])
        self.assertEqual([x[1] for x in self.read("نسخهٔ چاپی کتاب گم شد.")], ["چاپ"])

    def test_a_verb_stays(self):
        self.assertEqual([x[1] for x in self.read("تو به من پول بدهی.")], ["دادن"])


class PrefixApartInACompound(unittest.TestCase):
    """می / نمی written apart from the light verb is no gap in the compound: «تلاش می کنی» is تلاش کردن as «تلاش
    می‌کنی» is, whether or not the form table lists the whole form (core, 2026-12-25: four misses of 56)."""

    def setUp(self):
        needs_dictionaries(self, "fa")

    def test_space_or_joiner_the_same(self):
        for s, head in (("تو خیلی پیشرفت می کنی.", "پیشرفت کردن"), ("تو تلاش می کنی.", "تلاش کردن"),
                        ("او فکر نمی کرد که بیاید.", "فکر کردن"), ("ما را دعوت نمی کرد.", "دعوت کردن")):
            for an in (False, "auto"):
                got = [(u["lemma"], u["kind"]) for u in glossunits.units("fa", s, analysis=an) if u["lemma"] == head]
                self.assertEqual(got, [(head, "compound-verb")], (s, an))

    def test_the_prefix_alone_is_still_its_verbs(self):
        us = glossunits.units("fa", "او نمی داند.", analysis=False)
        self.assertEqual([(u["words"], u["lemma"]) for u in us if "داند" in u["words"]], [(["نمی", "داند"], "دانستن")])


class APerfectsPersonEndingApart(unittest.TestCase):
    """The person ending of a Persian perfect written apart from its participle (گم کرده ام, بوده ای, رفته اند) is
    بودن's, where it ends its clause: never آمدن's ام nor the vocative ای; after an adjective in ‑ه inside a clause
    the ای is the indefinite (تحسین شده ای بود), coordinator 2026-12-25."""

    def setUp(self):
        needs_dictionaries(self, "fa")
        if not analyzer.available("fa", syntax=True):
            self.skipTest("needs the Persian analyzer")

    def last(self, s):
        return [(u["words"], u["lemma"]) for u in glossunits.units("fa", s, analysis="auto")][-1]

    def test_the_ending_is_be(self):
        self.assertEqual(self.last("من عینکم را گم کرده ام."), (["ام"], "بودن"))
        self.assertEqual(self.last("تو پسر بدی بوده ای."), (["ای"], "بودن"))
        self.assertEqual(self.last("آنها رفته اند."), (["اند"], "بودن"))

    def test_inside_its_clause_not(self):
        us = [(u["words"], u["lemma"]) for u in glossunits.units("fa", "او دوک تحسین شده ای بود.", analysis="auto")]
        self.assertNotIn((["ای"], "بودن"), us)


class APeelTheParseContests(unittest.TestCase):
    """A word the look-up reached only by taking an ending off, which the parse reads whole as its own lemma, is no
    piece of an entry by the peeled word: «گروه مراقبت بود» is no مراقب بودن (مراقبت, «care», is no مراقب + -at;
    the database lane's measure of the written entries, 2026-12-25); مراقب itself still is."""

    def setUp(self):
        needs_dictionaries(self, "fa")
        if not analyzer.available("fa", syntax=True):
            self.skipTest("needs the Persian analyzer")
        import tempfile, written
        self.dir = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, self.dir, True)
        written.write(os.path.join(self.dir, "fa-en.written.tsv"),
                      [{"head": "مراقب بودن", "pos": "verb", "meanings": ["to look after"]}])
        for k, v in (("WRITTEN_ENTRIES", True), ("DIR", self.dir)):
            p = mock.patch.object(written, k, v)
            p.start()
            self.addCleanup(p.stop)
        glossunits._ENTRIES.clear()
        self.addCleanup(glossunits._ENTRIES.clear)

    def joined(self, s):
        return [u["lemma"] for u in glossunits.units("fa", s, analysis="auto", translation_guard=glossunits.Guard("en", frozenset()))
                if len(u["words"]) > 1]

    def test_a_noun_is_no_peeled_piece(self):
        self.assertEqual(self.joined("او در گروه مراقبت بود."), [])

    def test_the_piece_itself_still_joins(self):
        self.assertEqual(self.joined("او همیشه مراقب بود."), ["مراقب بودن"])


class CharacterTwinIsTheWord(unittest.TestCase):
    """A Chinese character the dictionary lists only under its traditional twin (说: 說, "another spelling") is the
    word, never "a word no dictionary has": its entry is the twin's (core, 2026-12-25: 说 让 会 with entry None)."""

    def setUp(self):
        needs_dictionaries(self, "zh")

    def test_twins_have_their_entry(self):
        us = glossunits.units("zh", "他说你会来。")
        for word in ("说", "会"):
            got = [u for u in us if u["words"] == [word]]
            self.assertEqual(len(got), 1, word)
            self.assertIsNotNone(got[0].get("entry"), word)


class ADialogueDashOpensAsAQuoteDoes(unittest.TestCase):
    """A dash before a word, after a space or opening the sentence, is the dialogue's: it opens what follows as a
    quote or ¡ does, so a capital there says nothing (-Mireu.-: mirar's «look», no name), and a name never runs on
    across it or any opening sign to the next capital (en València- ¡Mireu: València alone).  A hyphen inside a
    word is not one (Hohen-Cremmen).  Pinya de rosa, eval-b's Catalan row, 2026-12-25."""

    def names(self, s):
        needs_dictionaries(self, "ca")
        if not (glossunits._looked_up("ca", "mireu", None) or {}).get("hits"):
            self.skipTest("no mireu in the Catalan dictionaries here")
        return [" ".join(u["words"]) for u in glossunits.units("ca", s, analysis="auto") if u["kind"] == "name"]

    def test_after_a_dialogue_dash_no_name(self):
        self.assertNotIn("Mireu", self.names("Vaig fer un surt, però no vaig pas tenir temps de dir -Mireu.- Ja en "
                                             "Volivarda havia cobrat."))

    def test_a_name_runs_on_across_no_opening_sign(self):
        got = self.names("- va dir-nos en València- ¡Mireu, que alegroia que està!")
        self.assertNotIn("València Mireu", got)
        self.assertNotIn("Mireu", got)


class ABookNameTheBookWritesWithACapital(unittest.TestCase):
    """In a cased script a book's name is one the book itself writes with a capital away from a sentence's start at
    least once: a common word the translation capitalises (l'oncle Ventura: «Uncle Ventura») is none, however often
    it is heard; the name beside it is.  No capitals in the script: as before."""

    def test_the_translations_capital_alone_names_no_common_word(self):
        book = [("Era el dia d'anar a pescar amb l'oncle Ventura.", "It was the day to go fishing with Uncle Ventura."),
                ("L'èxtasi del oncle Ventura.", "The ecstasy of Uncle Ventura."),
                ("Jo no sé quin parentiu tenia amb mi, l'oncle Ventura.", "I don't know what kin he was to me, Uncle Ventura."),
                ("Va riure l'oncle Ventura.", "Uncle Ventura laughed."),
                ("Quan va tornar l'oncle Ventura, plovia.", "When Uncle Ventura came back, it was raining.")]
        if not analyzer.available("ca"):
            self.skipTest("needs the analyzer for ca (it cuts l'oncle)")
        got = glossunits.book_names("ca", book, analysis="auto")
        self.assertNotIn("oncle", got)
        self.assertIn("ventura", got)


class AWordNoEntryTheParseReadsCommon(unittest.TestCase):
    """A word no look-up finds whose parse reads a common class (a noun, an adjective, a verb, an adverb; no PROPN)
    with a lemma the dictionary has is a common word whose entry was not found, `common` on its unit: no name for
    the book's names pass to count (الفضائل: فضيلة, «virtue», a broken plural; نابليون, no parse lemma the
    dictionary has, stays a word nothing reads).  Zaydan's Rihla, the no-harm check for eval-b's Catalan row."""

    def test_a_broken_plural_the_parse_lemmatises(self):
        needs_dictionaries(self, "ar")
        if not analyzer.available("ar"):
            self.skipTest("needs the analyzer for ar")
        us = {u["words"][0]: u for u in glossunits.units("ar", "وكان الفرنساويون يحبون الفضائل ويكرهون نابليون.",
                                                           analysis="auto")}
        if us["الفضائل"].get("entry"):
            self.skipTest("the dictionary here has الفضائل")
        self.assertTrue(us["الفضائل"].get("common"))
        self.assertFalse(us["نابليون"].get("common"))


if __name__ == "__main__":
    unittest.main()
