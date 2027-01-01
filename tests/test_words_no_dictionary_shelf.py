# SPDX-License-Identifier: GPL-3.0-or-later
"""A PERSIAN PACK BUILT WITH NO DICTIONARY OF PERSIAN AND A BOOK ON THE SHELF (a0.8.7, the tests reworked).

    python3 -m unittest tests.test_words_no_dictionary_shelf

a0.8.5 and a0.8.6 were released with this build failing: the learner's chunks are read as the reader reads them
(wordpack._Builder.joined_words, the function-words brief C), and a verb's prefix or a plural's ending written apart
(«می کنم», «کتاب ها») was looked up in the dictionary's connection, which a build with no dictionary does not have.
The build ended "The last build failed: 'NoneType' object has no attribute 'execute'", with or without the analyzer.
Every other test of the chunks builds with a dictionary.  A build with no dictionary is a supported one (a pair that is
not thin never fetches it; a thin one built offline goes on without it): it reads the chunks as they are written.

EVERY LANGUAGE WITH JOIN OR PEEL RULES (lib/lang/<code>.lookup.json `join_next`, `spoken.join.suffix_words`,
`affixes`) gets one such build here, its book's chunks written with the forms those rules read; a language that gains
rules without one here fails `test_every_language_with_rules_is_built_here`.
"""
import glob
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import FA, Tree                    # noqa: E402
import analyzer                                       # noqa: E402
import wordpack                                       # noqa: E402

PREFIX_APART = [(1, "من هر روز در خانه کار می کنم.", "I work at home every day.", True),
                (2, "او هر شب نامه می نویسد.", "He writes a letter every night.", True)]
ENDING_APART = [(1, "من کتاب ها را روی میز گذاشتم.", "I put the books on the table.", True),
                (2, "او خانه ها را دید.", "He saw the houses.", True)]


class NoDictionaryOfTheLanguage(Tree):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(analyzer, "available", lambda *_a, **_k: False)   # the fault is the analyzer's or not
        p.start()
        self.addCleanup(p.stop)
        self.corpus("fa", "en", FA)
        self.assertEqual(os.listdir(self.dirs["dict"]), [])

    def build_with_book(self, chunk):
        c = self.joined("fa", "en", chunk)
        # (nine lines of corpus and no dictionary: the pack may have no word; the chunks are read all the same)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM own.chunk").fetchone()[0], len(chunk))
        return c

    def test_a_book_with_a_verb_prefix_written_apart_is_built(self):
        self.build_with_book(PREFIX_APART)

    def test_a_book_with_a_plural_ending_written_apart_is_built(self):
        self.build_with_book(ENDING_APART)


# a corpus and a book's chunks for each language with peel rules, the chunks holding forms its affixes take apart
RULED = {
    "ar": ([("ذهبت إلى المدرسة مع صديقي.", "I went to school with my friend."),
            ("كتابه على الطاولة.", "His book is on the table."),
            ("سيارتهم جديدة وكبيرة.", "Their car is new and big."),
            ("رأيت مدرستكم أمس.", "I saw your school yesterday."),
            ("والدي يعمل في المدينة.", "My father works in the city."),
            ("نحن نأكل في البيت كل يوم.", "We eat at home every day.")] * 3,
           [(1, "رأيت سيارتهم وكتابه في البيت.", "I saw their car and his book at home.", True),
            (2, "مدرستكم كبيرة وجميلة جدا.", "Your school is big and very beautiful.", True)]),
    "ca": ([("L'home menja pa cada dia.", "The man eats bread every day."),
            ("La casa d'en Joan és gran.", "Joan's house is big."),
            ("L'escola és a prop del riu.", "The school is near the river."),
            ("Vaig a l'escola amb el meu amic.", "I go to school with my friend."),
            ("El llibre és sobre la taula.", "The book is on the table."),
            ("D'on vens tu avui?", "Where do you come from today?")] * 3,
           [(1, "L'home va a l'escola cada dia.", "The man goes to school every day.", True),
            (2, "El llibre d'en Joan és sobre la taula.", "Joan's book is on the table.", True)]),
    "fr": ([("L'homme mange du pain chaque jour.", "The man eats bread every day."),
            ("Je vais à l'école avec mon ami.", "I go to school with my friend."),
            ("Lorsqu'il pleut, je reste à la maison.", "When it rains, I stay at home."),
            ("Le livre est sur la table.", "The book is on the table."),
            ("J'aime beaucoup cette ville.", "I like this city a lot."),
            ("Il travaille jusqu'au soir.", "He works until the evening.")] * 3,
           [(1, "Lorsqu'il fait beau, l'homme va à l'école.", "When the weather is fine, the man goes to school.", True),
            (2, "J'attends jusqu'au soir avec mon ami.", "I wait until the evening with my friend.", True)]),
    "it": ([("Le ragazze sono arrivate ieri sera.", "The girls arrived yesterday evening."),
            ("I libri sono stati comprati oggi.", "The books were bought today."),
            ("La porta è chiusa da ieri.", "The door has been closed since yesterday."),
            ("Andiamo a scuola ogni giorno.", "We go to school every day."),
            ("Il gatto dorme sul divano.", "The cat sleeps on the sofa."),
            ("Le finestre sono state aperte.", "The windows were opened.")] * 3,
           [(1, "Le ragazze sono arrivate e le finestre sono aperte.", "The girls arrived and the windows are open.",
             True),
            (2, "I libri comprati ieri sono sul tavolo.", "The books bought yesterday are on the table.", True)]),
    "hi": ([("मैं हर दिन स्कूल जाता हूँ।", "I go to school every day."),
            ("उसकी किताब मेज़ पर है।", "His book is on the table."),
            ("हमारा घर बहुत बड़ा है।", "Our house is very big."),
            ("वे शहर में काम करते हैं।", "They work in the city."),
            ("मेरी माँ रोज़ खाना बनाती है।", "My mother cooks every day."),
            ("बच्चे बगीचे में खेल रहे थे।", "The children were playing in the garden.")] * 3,
           [(1, "मेरी किताब और उसका घर बड़े हैं।", "My book and his house are big.", True),
            (2, "बच्चे स्कूल में खेल रहे हैं।", "The children are playing at school.", True)]),
    # (six words or more: the builder keeps sentences of `lengths` min 6, and a Turkish word carries what English
    # says in three)
    "tr": ([("Ben her gün sabah erkenden okula gidiyorum.", "I go to school early every morning."),
            ("Onun kitabı şimdi masanın üstünde duruyor ama.", "His book is now lying on the table."),
            ("Bizim evimiz bu sokakta çok büyük bir ev.", "Our house is a very big house on this street."),
            ("Onlar her gün şehirde birlikte çalışıyorlar ve yoruluyorlar.", "They work together in the city every day."),
            ("Annem her akşam yemekten sonra kitap okur.", "My mother reads a book every evening after dinner."),
            ("Küçük çocuklar dün bahçede uzun süre oynuyorlardı.", "The little children played in the garden for long.")] * 3,
           [(1, "Benim kitabım ve onların evleri gerçekten çok büyük.", "My book and their houses are really very big.",
             True),
            (2, "Çocuklar bugün okulda arkadaşlarıyla birlikte oynuyorlar.", "The children are playing with friends at "
             "school today.", True)]),
    "ja": ([("私は毎日学校に行きました。", "I went to school every day."),
            ("彼は本を読みませんでした。", "He did not read the book."),
            ("明日海に行きましょう。", "Let's go to the sea tomorrow."),
            ("母は毎晩本を読みます。", "My mother reads a book every night."),
            ("猫はソファで寝ました。", "The cat slept on the sofa."),
            ("私たちは家で食べました。", "We ate at home.")] * 3,
           [(1, "私は昨日本を読みませんでした。", "I did not read a book yesterday.", True),
            (2, "明日学校に行きましょう。", "Let's go to school tomorrow.", True)]),
}


def ruled_languages():
    """The languages whose lib/lang/<code>.lookup.json has join or peel rules, a variety's file (ar.egy) as its
    language's."""
    out = set()
    for path in glob.glob(os.path.join(os.path.dirname(HERE), "lib", "lang", "*.lookup.json")):
        name = os.path.basename(path)[:-len(".lookup.json")]
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("join_next") or ((d.get("spoken") or {}).get("join") or {}).get("suffix_words") or d.get("affixes"):
            out.add(name.split(".")[0])
    return out


class EveryLanguageWithRules(Tree):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(analyzer, "available", lambda *_a, **_k: False)
        p.start()
        self.addCleanup(p.stop)

    def test_every_language_with_rules_is_built_here(self):
        # every language that has rules is built here (a language may be built here before it has any: tr and hi
        # gained affixes in a0.8.7's forms rules, a branch without them builds them all the same)
        missing = ruled_languages() - (set(RULED) | {"fa"})
        self.assertEqual(missing, set(), "a language with join or peel rules has no build here")

    def built(self, code):
        rows, chunk = RULED[code]
        self.corpus(code, "en", rows)
        self.assertEqual(os.listdir(self.dirs["dict"]), [])
        c = self.joined(code, "en", chunk)
        # (corpora of a few lines: a pack may have no word at all; its book is read all the same, every chunk of it)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM own.chunk").fetchone()[0], len(chunk))
        return c.execute("SELECT (SELECT COUNT(*) FROM own.has) + (SELECT COUNT(*) FROM own.lacks)").fetchone()[0]

    def test_arabic(self):
        self.assertGreater(self.built("ar"), 0)

    def test_catalan(self):
        self.assertGreater(self.built("ca"), 0)

    def test_french(self):
        self.assertGreater(self.built("fr"), 0)

    def test_hindi(self):
        self.assertGreater(self.built("hi"), 0)

    def test_italian(self):
        self.assertGreater(self.built("it"), 0)

    def test_turkish(self):
        self.assertGreater(self.built("tr"), 0)

    def test_japanese(self):
        # built, and with no word: an unspaced language is cut by its dictionary's word list alone (lib/corpus.py
        # words_of), and with none its corpus and its chunks have no words to teach
        self.assertEqual(self.built("ja"), 0)


if __name__ == "__main__":
    unittest.main()
