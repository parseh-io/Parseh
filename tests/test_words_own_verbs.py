# SPDX-License-Identifier: GPL-3.0-or-later
"""A VERB IN A PACK IS TAUGHT BY ITS OWN MEANING AND ON ITS OWN SENTENCES (a0.8.11): "to go" is go (lib/wordsense.py RULE_ALONE_TO),
and a tense whose participle is another word here is the verb's only where the translation names the verb (lib/wordpack.py
RULE_OWN_TENSE)."""
import unittest

from test_written_words import Tree
import wordpack
import wordsense


class OwnMeaning(Tree):
    """Turkish gitmek "to go" was taught as "lead" and "pass away", Hindi जाना as "be lost": go is among English's commonest
    words, and a line that opens with "to go" was not one word alone."""
    SENSES = "to go, leave, depart\nto be lost"
    PAIRS = [("मैं घर जाना चाहता हूँ।", "I want to go home."), ("वह स्कूल जाना चाहता है।", "He wants to go to school."),
             ("हम बाज़ार जाना चाहते हैं।", "We want to go to the market."), ("राम वहाँ जाना चाहता है।", "Ram wants to go there."),
             ("रास्ते में जाना बुरा है।", "It is bad to be lost on the way.")]

    def meanings(self):
        self.dictionary("hi", [(1, "जाना", "verb", self.SENSES, []), (2, "घर", "noun", "home", []), (3, "स्कूल", "noun", "school", []),
                               (4, "बाज़ार", "noun", "market", []), (5, "रास्ता", "noun", "way", ["रास्ते"]), (6, "बुरा", "adj", "bad", [])])
        self.corpus("hi", "en", self.PAIRS)
        c = self.build("hi", "en", sentence_model=False)
        return [r[0] for r in c.execute("SELECT shown FROM trans WHERE key = 'जाना' ORDER BY n DESC")]

    def test_a_verb_is_taught_by_the_first_word_of_its_line(self):
        self.assertEqual(self.meanings()[:1], ["go"])

    def test_which_lines_open_with_one_word_alone(self):
        gx = wordsense.GlossIndex("en")
        alone = lambda t: (wordsense.alone_word(t, gx) or ("",))[0]
        self.assertEqual([alone(t) for t in ("to go", "go", "a little", "to go home", "to", "a")], ["go", "go", "littl", "", "", ""])
        self.assertEqual([wordsense.alone_list(t, gx) for t in ("to come, move closer", "to get, receive", "some, a little; small", "like this, such", "move closer, to come")],
                         [("come",), ("get", "receiv"), ("some", "littl"), (), ()])
        it = wordsense.GlossIndex("it")
        self.assertEqual(wordsense.alone_list("to come, move closer", it), ())


class NamedByTheGloss(unittest.TestCase):
    """What a dictionary's line names where it has a colon, or an "or" before its last word."""

    def test_what_a_line_names(self):
        gx = wordsense.GlossIndex("en")
        for line, names in (("we: first-person plural personal pronoun, plural of मैं (ma͠i)", ["we"]),      # was "plural of मैं"
                            ("through, via: used in indicating the medium through which passage occurs", ["through", "via"]),
                            ("校長: principal", ["principal"]), ("触れる, 觸れる: to infringe, contravene (a rule)", ["infringe", "contravene"]),
                            ("marks the intended purpose: for, to travel", ["travel"]), ("Of hair: to separate", ["separate"]),
                            ("to employ a means, method, or trick", ["method", "trick"])):
            got = list(wordsense.line_names(line, gx)[3].values())
            self.assertEqual([x for x in got if x in names], names, (line, got))
            self.assertFalse([x for x in got if "plural" in x or x.startswith("or ") or "長" in x or "れる" in x], (line, got))


class FirstGloss(unittest.TestCase):
    """Turkish şey, "thing" and "uh, you know", was shown as "uh, you know": every other sentence has a "you"."""

    def test_common_words_say_a_gloss_only_together(self):
        import types
        b = types.SimpleNamespace(gx=wordsense.GlossIndex("en"), line_tier={}, base_of=lambda t: None)
        b.gx.set_function_words("you know thing to go me it".split())
        b.first_gloss = types.MethodType(wordpack._Builder.first_gloss, b)
        self.assertEqual(b.first_gloss([(0, "thing"), (1, "uh, you know")], ["Do you like this?", "Are you there?", "You did it.", "A good thing."]), "thing")
        # the dictionary's first line too (Arabic رجل; an infinitive's "to" is not asked of a sentence)
        men = ["The man has to go.", "A man came on Monday.", "That man has to sleep.", "Who is the man?"]
        self.assertEqual(b.first_gloss([(0, "to go on foot, to walk"), (1, "man (adult male)")], men), "man")
        self.assertEqual(b.first_gloss([(0, "to want, desire"), (1, "to ask for")], ["I want it.", "They want tea.", "He asked for tea.", "We want you."]), "to want, desire")
        # "be" is in every other sentence and pushes no first line out (Persian شدن)
        self.assertEqual(b.first_gloss([(0, "to become"), (1, "to be")], ["He is old.", "It was dark.", "They are here.", "It became late."]), "to become")
        # a line counts by its best part (Hindi देना: a "lie" here and a "give" there made two of one)
        give = ["Give it to me.", "Who can give it?", "They lie there."] + ["It is late now."] * 9
        self.assertEqual(b.first_gloss([(0, "to give, grant"), (1, "to lay (eggs), give birth to")], give), "to give, grant")
        self.assertEqual(b.first_gloss([(0, "quince"), (1, "to")], ["I go to school.", "Give it to me.", "To you."]), "to")


class PosOfTheGloss(Tree):
    """Arabic رجل, shown as "man", was written "verb": its first entry's part of speech ("to go on foot")."""

    def test_the_part_of_speech_is_the_shown_meanings(self):
        self.dictionary("ar", [(1, "رجل", "verb", "to go on foot, to walk", []), (2, "رجل", "noun", "man (adult male)", []), (3, "ذهب", "verb", "to go", []),
                               (4, "ذهب", "noun", "gold", [])])
        self.corpus("ar", "en", [("هذا رجل طيب في البيت.", "This is a good man at home."), ("جاء رجل أمس من هناك.", "A man came from there yesterday."),
                                 ("هناك رجل في المدينة اليوم.", "There is a man in the city today."), ("أريد كتاب رجل كبير هنا.", "I want the book of an old man."),
                                 ("ذهب سامي إلى البيت أمس.", "Sami had to go home yesterday."), ("ذهب الولد إلى المدرسة اليوم.", "The boy had to go to school today."),
                                 ("ذهب أبي إلى المدينة معي.", "My father wants to go to the city with me.")])
        c = self.build("ar", "en", sentence_model=False)
        got = {k: (p, g) for k, p, g in c.execute("SELECT key, pos, gloss FROM word")}
        self.assertEqual(got["رجل"], ("noun", "man"))
        self.assertEqual(got["ذهب"], ("verb", "to go"))


class LettersPage(Tree):
    """Turkish ve, "and", was headed by the page of the letter V, which comes first in the dictionary."""

    def test_it_heads_no_word_that_has_another_page(self):
        self.dictionary("tr", [(1, "ve", "noun", "The name of the Latin script letter V/v.", []), (2, "ve", "conj", "and", []),
                               (3, "te", "noun", "The name of the Latin script letter T/t.", []),
                               (4, "ce", "noun", "The name of the Latin script letter C/c.\npeekaboo", []), (5, "ce", "intj", "boo", []),
                               (6, "ev", "noun", "house", []), (7, "su", "noun", "water", [])])
        self.corpus("tr", "en", [("Ev ve su ve te ve ce, %s." % n, "House and water and tee and peekaboo, %s." % n) for n in ("Ali", "Can", "Tom")])
        c = self.build("tr", "en", sentence_model=False)
        got = {k: (p, g) for k, p, g in c.execute("SELECT key, pos, gloss FROM word WHERE key IN ('ve', 'te', 'ce')")}
        self.assertEqual(got["ve"], ("conj", "and"))
        self.assertEqual((got["te"][0], got["ce"][0]), ("noun", "noun"))      # (the only page; a page that says more)


class AFormsPage(Tree):
    """Japanese いた, "past tense and perfective aspect of いる", was a word of the deck, its "meaning" to be typed; so was Turkish
    dilinde, "on your tongue"."""
    YOUR = "second-person singular (“your”) possessive form of dil in the locative case."

    def test_which_lines_say_only_a_form(self):
        for line, of in (("past tense and perfective aspect of いる (iru)", "いる"), ("volitional of する (suru, “to do”)", "する"),
                         ("imperfective and stem (or continuative) forms of くれる (kureru)", "くれる"), ("past/perfective of ない (nai, “no”)", "ない"),
                         ("-te iru form of する (suru): is doing", "する"), (self.YOUR, "dil"),
                         ("second-person plural present indicative/imperative of guider", "guider"),
                         ("plural of Madam", ""), ("Indicative of wrenching", ""), ("Resembling a possum or some aspect of it.", ""),
                         ("passive participle of سَعَدَ", ""), ("Any of several electrochemical forms of analysis", ""), ("contraction of とは (to wa)", "")):
            self.assertEqual(wordpack._only_a_form(line), of, line)

    def test_it_is_no_word_apart(self):
        self.dictionary("tr", [(1, "dil", "noun", "tongue, language", []), (2, "dilinde", "noun", self.YOUR, [])])
        self.corpus("tr", "en", [("Türk dilinde yeni kelimeler var.", "There are new words in the Turkish language."),
                                 ("Arap dilinde bir kitap okudu.", "He read a book in the Arabic language."),
                                 ("Alman dilinde çok zor sesler var.", "There are very hard sounds in the German language."),
                                 ("Yeni bir dil öğrenmek istiyorum.", "I want to learn a new language.")])
        c = self.build("tr", "en", sentence_model=False)
        words = {k for k, in c.execute("SELECT key FROM word")}
        self.assertIn("dil", words)
        self.assertNotIn("dilinde", words)
        self.assertIn("dilinde", {f for f, in c.execute("SELECT form FROM sent WHERE key = 'dil'")})


class AParticlesUse(Tree):
    """Turkish mı, "used to form interrogatives", was a card of its own: "once", a colloquial sense one sentence had."""

    def deck(self, sense):
        self.dictionary("tr", [(1, "mı", "particle", sense, []), (2, "ev", "noun", "house", []), (3, "su", "noun", "water", []), (4, "var", "adj", "there is", [])])
        self.corpus("tr", "en", [("Ev mı var su mı %s?" % n, "Is there a house or water, %s?" % n) for n in ("Ali", "Can", "Tom", "Ece", "Ada")]
                    + [("Ev var mı su var Efe.", "Once there is a house there is water, Efe.")])
        return self.build("tr", "en", sentence_model=False)

    def test_a_stray_sense_makes_no_card_of_it(self):
        c = self.deck("Used to form interrogatives.\nonce, as soon as")
        self.assertEqual(c.execute("SELECT count(*) FROM word WHERE key = 'mı'").fetchone()[0], 0)
        self.assertEqual(c.execute("SELECT count(*) FROM word WHERE key = 'ev'").fetchone()[0], 1)

    def test_its_first_meaning_does(self):
        c = self.deck("once, as soon as\nUsed to form interrogatives.")
        self.assertEqual(c.execute("SELECT count(*) FROM word WHERE key = 'mı'").fetchone()[0], 1)


class NounsOfEachOther(Tree):
    """German Lieb and Liebe here are each the noun of the other's spelling, never written small: the first to leave took the
    word the second needed, and the build ended with a KeyError (Scheiß, Scheiße; one sixth of Tatoeba's German)."""

    def test_each_keeps_its_own_sentences(self):
        self.dictionary("de", [(3, "lieb", "adj", "nice", []), (4, "liebe", "adj", "nice one", []),
                               (1, "Liebe", "noun", "love", ["lieb"]), (2, "Lieb", "noun", "darling", ["liebe"]),
                               (5, "die", "det", "the", ["das"]), (6, "mein", "det", "my", []), (7, "sein", "verb", "to be", ["ist"])])
        self.corpus("de", "en", [("Das ist mein Lieb, %s." % n, "That is my darling, %s." % n) for n in ("Tom", "Maria", "Anna")]
                    + [("Das ist die Liebe, %s." % n, "That is love, %s." % n) for n in ("Tom", "Maria", "Anna")])
        c = self.build("de", "en", sentence_model=False)
        self.assertEqual(sorted(tuple(r) for r in c.execute("SELECT key, form, count(*) FROM sent WHERE key LIKE 'lieb%' GROUP BY 1, 2")),
                         [("lieb", "Lieb", 3), ("liebe", "Liebe", 3)])


class OwnTense(Tree):
    """Hindi गाड़ी is "car", and a participle of गाड़ना "to bury"; सोच is "thought", and the stem of सोचना "to think"."""
    PAIRS = [("यह मेरी एक गाड़ी है।", "This is a car of mine."), ("मेरी नई गाड़ी लाल है।", "My new car is red."),
             ("वह लाल गाड़ी नई है।", "That red car is new."), ("उसकी नई गाड़ी घर में है।", "Her new car is at home."),
             ("मेरी लाल गाड़ी बहुत तेज़ है।", "My red car is very fast."),
             ("मैं घर में यह सोच रहा हूँ।", "I am thinking this at home."), ("मैं लाल गाड़ी की सोच रहा हूँ।", "I am thinking of a red car."),
             ("यह मेरी नई सोच है।", "This is my new thought."), ("वह नई सोच अच्छी है।", "That new thought is good.")]

    def sentences(self):
        self.dictionary("hi", [(1, "गाड़ी", "noun", "car", []), (2, "गाड़ना", "verb", "to bury", ["गाड़ी", "गाड़ी है"]),
                               (3, "सोच", "noun", "thought", []), (4, "सोचना", "verb", "to think", ["सोच", "सोच रहा हूँ"]),
                               (5, "लाल", "adj", "red", []), (6, "घर", "noun", "home", [])])
        self.corpus("hi", "en", self.PAIRS)
        c = self.build("hi", "en", sentence_model=False)
        self.words = {r[0] for r in c.execute("SELECT key FROM word")}
        return {k: {r[0] for r in c.execute("SELECT dst FROM sent WHERE key = ?", (k,))} for k in ("गाड़ना", "गाड़ी", "सोचना")}

    def test_a_tense_is_the_verbs_where_the_translation_names_it(self):
        got = self.sentences()
        self.assertNotIn("गाड़ना", self.words, "no sentence here is about burying")
        self.assertEqual(got["गाड़ना"], set())
        self.assertIn("My red car is very fast.", got["गाड़ी"])
        self.assertIn("I am thinking this at home.", got["सोचना"])


if __name__ == "__main__":
    unittest.main()
