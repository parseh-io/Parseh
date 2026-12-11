# SPDX-License-Identifier: GPL-3.0-or-later
"""A word taught only with the meanings its sentences have (a0.8.1, workstream 3; lib/wordpack.py,
docs/words.md "A sentence goes to a meaning only when its translation supports it").

    python3 -m unittest tests.test_wordpack_meaning

Each case is one the owner met in his Persian pack, or the like in another language, built here from a
fixture corpus and dictionary in a temporary tree (tests/test_wordpack.py's Tree): nothing downloaded, no
real corpus read.  Every test failed on the builder before the change (a0.8.0, 77f26918).
"""
import json
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from test_wordpack import FA, OLD_SORTER, Tree      # noqa: E402
import lookup                            # noqa: E402
import wordpack                          # noqa: E402


def tag_lines(code, head, tags):
    """Give a fixture entry its sense lines' tags (make_dict leaves them empty)."""
    c = sqlite3.connect(lookup.path_for(code))
    c.execute("UPDATE entry SET sense_tags = ? WHERE headword = ?", (tags, head))
    c.commit()
    c.close()


# باشه: "OK" on its own page, and in a form row the spoken form of باشد (بودن "to be")
BASHE_REPLY = [("باشه، من فردا صبح به خانه شما می‌آیم.", "OK, I will come to your house tomorrow morning."),
               ("باشه، این کار را امشب برای تو انجام می‌دهم.", "OK, I will do this work for you tonight."),
               ("باشه، ما بعد از مدرسه با هم حرف می‌زنیم.", "OK, we will talk together after school."),
               ("باشه، من کتاب را فردا به کتابخانه می‌برم.", "OK, I will take the book to the library tomorrow.")]
BASHE_VERB = [("فکر نمی‌کنم که او این کار را کرده باشه.", "I do not think that he has done this work."),
              ("شاید او کتاب را دیروز خوانده باشه.", "Maybe he read the book yesterday."),
              ("امیدوارم که تو به موقع رسیده باشه.", "I hope that you arrived on time."),
              ("ممکن است که او خانه را فروخته باشه.", "It is possible that he sold the house.")]
BASHE_DICT = [(10, "باشه", "intj", "Used to indicate acknowledgement or acceptance. OK", []),
              (11, "بودن", "verb", "to be", ["باشه", "باشد", "بود", "است"]),
              (12, "کتاب", "noun", "book", []),
              (13, "کار", "noun", "work", [])]

# شدن "to become" (and "to be", the passive's); باز شدن "to open" (of itself), a compound verb
SHODAN = [("در خانه دیروز ناگهان باز شد.", "The door of the house suddenly opened yesterday."),
          ("پنجره اتاق من با باد باز شد.", "The window of my room opened with the wind."),
          ("مغازه جدید در خیابان ما باز شد.", "The new shop on our street opened."),
          ("هوا امروز بعد از ظهر خیلی سرد شد.", "The weather became very cold this afternoon."),
          ("او بعد از آن سال یک معلم خوب شد.", "He became a good teacher after that year."),
          ("پسر کوچک ما خیلی زود بزرگ شد.", "Our little boy became big very quickly."),
          ("این نامه دیروز در دفتر نوشته شد.", "This letter was written in the office yesterday."),
          ("آن خانه پارسال به یک مرد فروخته شد.", "That house was sold to a man last year.")]
SHODAN_DICT = [(20, "شدن", "verb", "to become; a light verb used in a large number of intransitive compound verbs\n"
                "to be", ["شد", "شود"]),
               (21, "باز", "adj", "open", []),
               (22, "باز شدن", "verb", "to open", ["باز شُدَن", "baz shodan", "باز شو", "باز شد", "باز شود"]),
               (23, "سرد", "adj", "cold", []),
               (24, "بزرگ", "adj", "big", [])]

# داشتن "to have", and the progressive's helper ("دارم می‌روم", "I am going")
DASHTAN = [("من الان دارم به خانه خودم می‌روم.", "I am going to my house now."),
           ("ما داریم با دوستان خودمان غذا می‌خوریم.", "We are eating food with our friends."),
           ("او دارد در اتاقش یک نامه می‌نویسد.", "He is writing a letter in his room."),
           ("من یک کتاب خیلی خوب درباره ایران دارم.", "I have a very good book about Iran."),
           ("او در شهر ما یک خانه بزرگ دارد.", "He has a big house in our city."),
           ("ما در این مدرسه معلم‌های خوبی داریم.", "We have good teachers in this school.")]
DASHTAN_DICT = [(30, "داشتن", "verb", "to have; to possess, to own\nto be (doing something)\nto keep, to hold",
                 ["دارم", "داری", "دارد", "داریم", "دارند", "ندارم", "داشتم"]),
                (31, "رفتن", "verb", "to go", ["می‌روم", "میروم"]),
                (32, "کتاب", "noun", "book", []),
                (33, "خانه", "noun", "house", [])]

# دوست "friend", and دوست داشتن "to like, to love": دوستت دارم, دوست ندارم
DUST = [("من تو را خیلی زیاد دوست دارم.", "I love you very much."),
        ("دوستت دارم و همیشه با تو هستم.", "I love you and I am always with you."),
        ("من این نوع موسیقی را اصلا دوست ندارم.", "I do not like this kind of music at all."),
        ("او غذای ایرانی را خیلی دوست دارد.", "She likes Persian food very much."),
        ("علی دوست خیلی خوب من است.", "Ali is my very good friend."),
        ("من دیروز با یک دوست قدیمی حرف زدم.", "I talked with an old friend yesterday."),
        ("دوست من در یک شهر بزرگ زندگی می‌کند.", "My friend lives in a big city.")]
DUST_DICT = [(40, "دوست", "noun", "friend", ["دوستت"]),
             (41, "داشتن", "verb", "to have; to possess, to own\nto be (doing something)",
              ["دارم", "دارد", "ندارم", "داری"]),
             # the forms in the order the real dictionary lists them: its spellings with marks, its
             # romanization and its stems before any inflected form
             (42, "دوست داشتن", "verb", "to like\nto love",
              ["دوسْت دَاشْتَن", "dust dashtan", "دوست دار", "دوست داشت", "دوست دارم", "دوست دارد"])]


class TwoReadings(Tree):
    def test_bashe_is_ok_only_in_its_replies(self):
        self.corpus("fa", "en", BASHE_REPLY + BASHE_VERB + FA)
        self.dictionary("fa", BASHE_DICT)
        c = self.build("fa", "en")
        got = self.sents(c, "باشه")
        self.assertTrue(got)
        for s in got:
            self.assertIn("OK", s["dst"], s["src"])
            self.assertEqual(s["trans"], "ok")
        self.assertFalse([s for s in got if "باشه." in s["src"]])
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertGreaterEqual(has["left_to_meaning"].get("another word's form", 0), 1)

    def test_a_pack_says_its_rules(self):
        self.corpus("fa", "en", BASHE_REPLY + FA)
        self.dictionary("fa", BASHE_DICT)
        c = self.build("fa", "en")
        meta = dict(c.execute("SELECT key, value FROM meta"))
        self.assertEqual(wordpack.rules_of(meta), wordpack.PACK_RULES)
        self.assertEqual(wordpack.rules_of({}), 0)


class Helpers(Tree):
    def test_shod_in_baz_shod_is_not_be_and_the_compound_is_open(self):
        self.corpus("fa", "en", SHODAN + FA)
        self.dictionary("fa", SHODAN_DICT)
        c = self.build("fa", "en")
        shodan = self.sents(c, "شدن")
        self.assertFalse([s for s in shodan if "باز شد" in s["src"]], [s["src"] for s in shodan])
        self.assertFalse([s for s in shodan if s["trans"] == "be"], [s["src"] for s in shodan])
        trans = [r[0] for r in c.execute("SELECT trans FROM trans WHERE key = 'شدن'")]
        self.assertEqual(trans[:1], ["becom"])
        self.assertNotIn("be", trans)
        # the compound is a word of its own, asked as "open", and both its words are the card's
        baz = self.sents(c, "باز شدن")
        self.assertGreaterEqual(len(baz), 3)
        for s in baz:
            self.assertEqual(s["trans"], "open")
            pieces = wordpack.spans(c, s["id"], s["at"], s["len"])
            self.assertEqual([s["src"][a:a + n] for a, n in pieces], ["باز", "شد"])

    @OLD_SORTER     # (a0.8.2's sorter: fixes.md 1's rules A, B, C off)
    def test_dashtan_is_have_and_the_progressive_teaches_nothing(self):
        self.corpus("fa", "en", DASHTAN + FA)
        self.dictionary("fa", DASHTAN_DICT)
        tag_lines("fa", "داشتن", "\nIran,auxiliary\nClassical-Persian")
        c = self.build("fa", "en")
        got = self.sents(c, "داشتن")
        self.assertTrue(got)
        self.assertFalse([s for s in got if "\u0645\u06cc\u200c" in s["src"]], [s["src"] for s in got])
        self.assertFalse([s for s in got if s["trans"] == "be"])
        trans = [r[0] for r in c.execute("SELECT trans FROM trans WHERE key = 'داشتن'")]
        self.assertEqual(trans[:1], ["have"])
        self.assertNotIn("be", trans)
        gloss = c.execute("SELECT gloss FROM word WHERE key = 'داشتن'").fetchone()[0]
        self.assertTrue(gloss.startswith("to have"), gloss)


class Compounds(Tree):
    def test_dustet_daram_is_like_with_both_words_marked(self):
        self.corpus("fa", "en", DUST + FA)
        self.dictionary("fa", DUST_DICT)
        tag_lines("fa", "داشتن", "\nIran,auxiliary")
        c = self.build("fa", "en")
        compound = self.sents(c, "دوست داشتن")
        self.assertGreaterEqual(len(compound), 3, "دوست داشتن found in its sentences")
        marked = {}
        for s in compound:
            self.assertIn(s["trans"], ("like", "love"))
            pieces = wordpack.spans(c, s["id"], s["at"], s["len"])
            marked[s["src"]] = [s["src"][a:a + n] for a, n in pieces]
        self.assertEqual(marked.get("دوستت دارم و همیشه با تو هستم."), ["دوستت", "دارم"])
        self.assertEqual(marked.get("من این نوع موسیقی را اصلا دوست ندارم."), ["دوست", "ندارم"])
        # and the sentence is not also taught as its parts: not "friend", not "have"
        for key in ("دوست", "داشتن"):
            for s in self.sents(c, key):
                self.assertNotIn("love", s["dst"], (key, s["src"]))
                self.assertNotIn("like", s["dst"], (key, s["src"]))
        self.assertTrue(all(s["trans"] == "friend" for s in self.sents(c, "دوست")))

    def test_a_separable_verb_is_found_apart_and_taken_from_its_stem(self):
        # German anrufen "rufe ... an": both pieces are the card's, and rufen does not teach it
        rows = [("Ich rufe dich morgen früh wieder an.", "I will call you again tomorrow morning."),
                ("Er ruft seine Mutter jeden Abend an.", "He calls his mother every evening."),
                ("Sie ruft mich heute leider nicht an.", "Unfortunately she does not call me today."),
                ("Das Kind ruft laut nach seiner Mutter.", "The child shouts loudly for his mother."),
                ("Er ruft den Hund laut im Garten.", "He shouts for the dog loudly in the garden."),
                ("Wir rufen die Kinder zum Essen herein.", "We shout for the children to come in to eat."),
                ("Heute ist das Wetter sehr schön und warm.", "Today the weather is very nice and warm."),
                ("Mein Bruder arbeitet in einer großen Stadt.", "My brother works in a big city.")]
        self.corpus("de", "en", rows)
        self.dictionary("de", [(50, "anrufen", "verb", "to call (on the telephone)",
                                ["rufe an", "ruft an", "rief an", "angerufen"]),
                               (51, "rufen", "verb", "to call, to shout", ["rufe", "ruft", "rief"]),
                               (52, "an", "prep", "at, on", []),
                               (53, "Mutter", "noun", "mother", [])])
        c = self.build("de", "en")
        an = self.sents(c, "anrufen")
        self.assertGreaterEqual(len(an), 2)
        for s in an:
            pieces = [s["src"][a:a + n] for a, n in wordpack.spans(c, s["id"], s["at"], s["len"])]
            self.assertEqual(len(pieces), 2, s["src"])
            self.assertEqual(pieces[1], "an")
            self.assertIn(pieces[0], ("rufe", "ruft"))
        self.assertFalse([s for s in self.sents(c, "rufen") if s["src"].rstrip(".").endswith(" an")])


class OtherLanguages(Tree):
    def test_italian_sale_is_salt_and_not_salire(self):
        rows = [("Passami il sale per favore, la minestra è insipida.", "Pass me the salt please, the soup is bland."),
                ("Non mettere troppo sale nella pasta stasera.", "Do not put too much salt in the pasta tonight."),
                ("Il sale e il pepe sono sul tavolo della cucina.", "The salt and pepper are on the kitchen table."),
                ("Il prezzo della benzina sale ogni settimana.", "The price of petrol goes up every week."),
                ("Mio nonno sale le scale molto lentamente.", "My grandfather climbs the stairs very slowly."),
                ("La temperatura sale sempre nel mese di luglio.", "The temperature always rises in the month of July."),
                ] + [(a, b) for a, b in [
                    ("Oggi il tempo è molto bello e caldo.", "Today the weather is very nice and warm."),
                    ("Mio fratello lavora in una grande città.", "My brother works in a big city.")]]
        self.corpus("it", "en", rows)
        self.dictionary("it", [(60, "sale", "noun", "salt", ["sali"]),
                               (61, "salire", "verb", "to go up, to climb, to rise", ["sale", "salgo", "sali"])])
        c = self.build("it", "en")
        key = c.execute("SELECT key FROM form WHERE form = 'sale'").fetchone()[0]
        got = self.sents(c, key)
        self.assertTrue(got)
        for s in got:
            self.assertTrue(s["trans"], ("a sentence with no meaning of the word", s["src"]))
            if key == "sale":
                self.assertIn("salt", s["dst"])

    def test_turkish_yuz_keeps_face_and_hundred_and_not_swim(self):
        rows = [("Bu sabah okula yüz öğrenci geldi.", "A hundred students came to school this morning."),
                ("Bu kitap tam yüz lira değerinde.", "This book is worth exactly a hundred liras."),
                ("Salonda yüz kişi için sandalye var.", "There are chairs for a hundred people in the hall."),
                ("Onun yüz ifadesi çok üzgün görünüyordu.", "The expression on her face looked very sad."),
                ("Sabah kalkınca yüz ve ellerini yıkadı.", "When he got up in the morning he washed his face and hands."),
                ("Annemin yüz hatları çok yumuşak ve güzel.", "My mother's face is very soft and beautiful."),
                ("Korkma, denizde benimle birlikte biraz yüz.", "Do not be afraid, swim with me in the sea a little."),
                ("Haydi, havuzda karşı tarafa kadar yüz.", "Come on, swim to the other side in the pool.")]
        self.corpus("tr", "en", rows)
        self.dictionary("tr", [(70, "yüz", "num", "hundred", []),
                               (71, "yüz", "noun", "face", []),
                               (72, "yüzmek", "verb", "to swim", ["yüz", "yüzdü", "yüzer"])])
        c = self.build("tr", "en")
        got = self.sents(c, "yüz")
        self.assertTrue(got)
        self.assertFalse([s for s in got if "swim" in s["dst"]], [s["src"] for s in got])
        self.assertTrue({s["trans"] for s in got} <= {"hundr", "face"}, [(s["trans"], s["src"]) for s in got])


if __name__ == "__main__":
    unittest.main()
