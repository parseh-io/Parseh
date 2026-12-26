# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.5, the seven points 1, 2 and the colloquial تو (TODOs/PROMPT-a0.8.5-seven-line-ezafe-pos.md, A).

The transliteration line of a Persian sentence: one function for the count and the line, and no sound from another
spelling (A1); the ی endings (A2); the prepositions that take the ezafe, and a dictionary entry's own ezafe (A3); the
parse's ezafe said, marked as a guess (A4); the text normalised (A5: letters, می/نمی with a space, a word split by
the source); a short hand list (A6); the colloquial تو "in".  The owner's three examples are the first tests.

The dictionary is made by lookup.create and INSERTs, shaped as the owner's real fa.db holds these words (copied by
hand from ~/.cache/parseh-a085-investigate: پشت's preposition is `pušt-i` with the IPA [poʃt], «پشت سر گذاشتن» says
the ezafe in its IPA, خونه is خانه's colloquial form `xune`).  No test reads a real pack or the network."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import lookup                                                  # noqa: E402
import wordgen                                                 # noqa: E402

ZW = "\u200c"
KASRA = "\u0650"

# (headword, translit, pos, sense, ipa, [(form, note, roman)])
FA = [
    ("فکر", "fekr", "noun", "thought", "", []),
    ("کردن", "kardan", "verb", "to do", "", [("می‌کردیم", "past progressive first-person plural", "mi-kardim"),
                                            ("کردم", "past first-person singular", "kardam")]),
    ("همه", "hame", "pron", "all", "[hæ.mé]", []),
    ("همه", "hame-ye", "adj", "all, every", "[hæ.mé.je]", []),
    ("دردسر", "dardesar", "noun", "trouble", "", []),
    ("را", "rā", "particle", "object marker", "", []),
    ("پشت", "pušt", "noun", "back", "[pʰoʃt̪ʰ]", []),
    ("پشت", "pušt-i", "prep", "behind", "[pʰoʃt̪ʰ]", []),
    ("سر", "sar", "noun", "head", "[sæɹ]", []),
    ("سر", "sar", "prep", "on top, on", "[sæɹ]", []),
    ("گذاشتن", "gozāštan", "verb", "to put", "", [("گذاشته‌ایم", "present perfect first-person plural",
                                                   "gozāšte-im")]),
    ("پشت سر گذاشتن", "pušt-i sar guzāštan", "verb", "to pass through, to overcome",
     "[pʰoʃ.t̪ʰe sǽɹ ɡ̥o.zɒːʃ.t̪ʰæn]", []),
    ("شدن", "šodan", "verb", "to become", "", [("نمی‌شه", "colloquial", "nemi-še"), ("شه", "colloquial", "še")]),
    ("تو", "to", "pron", "you", "[t̪ʰo]", []),
    ("تو", "tu", "noun", "inside; interior", "/tuː/", []),
    ("تو", "tu", "prep", "in; inside", "/tuː/", []),
    ("تو", "tu", "adv", "inside", "/tuː/", []),
    ("خانه", "xāne", "noun", "house", "", [("خونه", "alternative Tehrani colloquial", "xune")]),
    ("خو", "xō", "noun", "temper, disposition", "[xuː]", []),
    ("نه", "na", "adv", "not", "[næ]", []),
    ("پیش", "pēš", "noun", "front", "[pʰiːʃ]", []),
    ("پیش", "pēš", "adv", "ago, before", "[pʰiːʃ]", []),
    ("پیش", "pēš", "prep", "in front of, with", "[pʰiːʃ]", []),
    ("بودن", "budan", "verb", "to be", "", [("باشم", "subjunctive first-person singular", "bāšam"),
                                           ("بوده", "past participle", ""), ("هست", "present", "hast")]),
    ("من", "man", "pron", "I", "", []),
    ("حس", "hes", "noun", "feeling", "", []),
    ("چیز", "čiz", "noun", "thing", "", []),
    ("بین", "bayn", "noun", "separation", "[bejn]", []),
    ("بین", "bayn", "prep", "between", "[bejn]", []),
    ("ما", "mā", "pron", "we", "", []),
    ("سال", "sāl", "noun", "year", "", []),
    ("دو", "do", "num", "two", "", []),
    ("صدا", "sedā", "noun", "voice", "", []),
    ("مرد", "mard", "noun", "man", "", []),
    ("کار", "kār", "noun", "work", "", []),
    ("خوب", "xub", "adj", "good", "", []),
    ("لحظه", "lahze", "noun", "moment", "", []),
    ("زندگی", "zendegi", "noun", "life", "", []),
    ("گلو", "galu", "noun", "throat", "", []),
    ("سیب زمینی", "sib-zamini", "noun", "potato", "", []),
    ("سیب", "sib", "noun", "apple", "", []),
    ("زمینی", "zamini", "adj", "earthly", "", []),
    ("در", "dar", "prep", "in", "", []),
    ("در", "dar", "noun", "door", "", []),
    ("اتاق", "otāq", "noun", "room", "", []),
    ("دیدن", "didan", "verb", "to see", "", [("دیدی", "past second-person singular", "didi")]),
    ("رفتن", "raftan", "verb", "to go", "", [("رفتم", "past first-person singular", "raftam")]),
    ("که", "ke", "conj", "that", "", []),
    ("و", "va", "conj", "and", "", []),
    ("تکان", "tekān", "noun", "shake", "", []),
    ("دادن", "dādan", "verb", "to give", "", [("داد", "past third-person singular", "dād")]),
    ("حاوی", "hāvi", "adj", "containing", "", []),
    ("مجسمه", "mojassame", "noun", "statue", "", []),
    ("رو", "row", "noun", "going", "", []),
    ("روی", "ruy", "prep", "on", "", []),
    ("آقا", "āqā", "noun", "sir", "", []),
    ("آقای", "āqāy", "noun", "Mr", "", []),
    ("به", "be", "prep", "to", "", []),
    ("آنکه", "ānke", "conj", "that which", "", []),
    ("طرح", "tarh, tarah", "noun", "design", "", [("طرح‌ها", "plural", "tarh-hā, tarah-hā")]),
]


def dictionary(path, entries):
    c = lookup.create(path)
    for i, (head, tr, pos, sense, ipa, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense, ipa) VALUES (?,?,?,?,?,?)",
                  (i, head, tr, pos, sense, ipa))
        c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, i, "", ""))
        for form, note, roman in forms:
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


class Dict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordline-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        dictionary(lookup.path_for("fa"), FA)
        # the frequency list's ranks of the words the split join asks (the owner's fa.freq.txt has these)
        ranks = {"خونه": 86, "خو": 7932, "نه": 15, "من": 10, "تو": 7}
        p = mock.patch.object(wordgen, "headword_rank", lambda code, w: ranks.get(w, 0))
        p.start()
        self.addCleanup(p.stop)

    def constant(self, mod, name, value):
        old = getattr(mod, name)
        self.addCleanup(setattr, mod, name, old)
        setattr(mod, name, value)

    def said(self, text, ezafe=None, choice=None):
        return wordgen.sentence_reading("fa", text, None, None, ezafe, choice=choice)

    def line(self, text, ezafe=None):
        return self.said(text, ezafe)["translit"]

    def words(self, text, ezafe=None):
        """The line's words, each by the word as written (translit_words keeps none: zipped with the text's)."""
        ws = [w for w in self.said(text, ezafe).get("translit_words") or () if not w.get("p")]
        written = [x.strip(".,;:!?،؛؟") for x in text.split()]
        self.assertEqual(len(ws), len(written), ws)
        return dict(zip(written, ws))


class OwnersExamples(Dict):
    """The owner's three cards, as his screenshots drew them before and as they must read now."""

    def test_posht_e_sar(self):
        text = "فکر می‌کردیم همه" + ZW + "ی دردسرها را پشت سر گذاشته‌ایم."
        self.assertEqual(self.line(text), "fekr mi-kardim hame-ye dardesarhā rā pošt-e sar gozāšte-im.")

    def test_nemi_she_tu_xune_pish_e_to_basham(self):
        raw = "نمی شه تو خو نه پیش تو باشم؟"
        mended = wordgen.mend_text("fa", raw)
        self.assertEqual(len(mended), len(raw))                       # offsets kept: one letter for one
        self.assertEqual(mended, "نمی" + ZW + "شه تو خو" + ZW + "نه پیش تو باشم؟")
        self.assertEqual(self.line(mended), "nemi-še tu xune piš-e to bāšam?")
        self.assertEqual(self.line(raw), "nemi-še tu xune piš-e to bāšam?")   # the line mends what it reads

    def test_beyn_e_ma(self):
        self.assertEqual(self.line("من حس کردم چیزی بین ما هست."), "man hes kardam čizi beyn-e mā hast.")


class OwnersExamplesHisDictionary(Dict):
    """The owner's lines with HIS dictionary's shape (the integration, a0.8.5; found on a fresh fa-en build of his
    material): تو has no preposition entry, its "inside" tu is marked archaic, and بین is a noun and a verb bin
    before the preposition beyn.  The rule's tu stands, and a preposition taking the ezafe is said as one."""

    def setUp(self):
        super().setUp()
        lookup._CONNS.__dict__.clear()
        path = lookup.path_for("fa")
        os.remove(path)
        drop = {("تو", "prep"), ("تو", "adv"), ("بین", "noun"), ("بین", "prep")}
        dictionary(path, [e for e in FA if (e[0], e[2]) not in drop] + [
            ("بین", "bin", "noun", "sight", "", []), ("بین", "beyn", "prep", "between", "[bejn]", []),
            ("بین", "bin", "verb", "see!", "", [])])
        c = sqlite3.connect(path)
        cols = [r[1] for r in c.execute("PRAGMA table_info(entry)")]
        self.assertIn("sense_tags", cols)
        c.execute("UPDATE entry SET sense_tags = 'archaic' WHERE headword = 'تو' AND translit = 'tu'")
        c.commit()
        c.close()
        lookup._CONNS.__dict__.clear()
        wordgen._STALE.clear()
        wordgen._FACTS.clear()

    def test_tu_xune(self):
        self.assertEqual(self.line("نمی شه تو خو نه پیش تو باشم؟"), "nemi-še tu xune piš-e to bāšam?")

    def test_to_where_the_rule_says_the_pronoun(self):
        self.assertEqual(self.said("تو خونه را دیدی؟")["translit_words"][0]["t"], "to")      # را after: "you"

    def test_beyn_e_ma(self):
        self.assertEqual(self.line("من حس کردم چیزی بین ما هست."), "man hes kardam čizi beyn-e mā hast.")

    def test_the_analyzers_choice_stays(self):
        text = "من حس کردم چیزی بین ما هست."
        at = text.index("بین")
        said = self.said(text, choice={at: {"sound": "bin", "how": "the analyzer", "pos": "verb", "alts": [],
                                            "full": ""}})
        self.assertIn(" bin", said["translit"])

class FourCommonWords(Dict):
    """Four common words the line read wrongly on his cards after rc2 (the integration, a0.8.5), each with the shape
    his dictionary has: بدون's preposition writes its ezafe in its own sound ([be.d̪úː.ne], romanised bedun-e); خودتان
    has two sounds of its own and the list of sounds says which; تون written apart is the spoken ending -تون, which
    the dictionary also reads as توان tavun; رو after a word is the colloquial را."""

    def setUp(self):
        super().setUp()
        lookup._CONNS.__dict__.clear()
        path = lookup.path_for("fa")
        os.remove(path)
        dictionary(path, [e for e in FA if e[0] != "را"] + [
            ("بدون", "bidūn-i", "prep", "without", "[be.d̪úː.ne]", [("bedun-e", "romanization", "")]),
            ("کمک", "komak", "noun", "help", "", []),
            ("خودتان", "xuditān", "pron", "yourselves", "", []),
            ("خودتان", "xodetān", "pron", "yourselves", "", []),
            ("توان", "tavān", "noun", "power", "", [("تون", "colloquial", "tavun")]),
            ("را", "rā", "particle", "object marker", "", [("رو", "alternative", "ro")]),
            ("درست", "dorost", "adj", "right", "", []),
            ("این", "in", "pron", "this", "", [])])
        lookup._CONNS.__dict__.clear()
        wordgen._STALE.clear()
        wordgen._FACTS.clear()

    def test_bedun_e(self):
        self.assertEqual(self.words("بدون کمک")["بدون"]["t"], "bedun-e")

    def test_the_list_says_which_of_its_own_sounds(self):
        said = {"sound": "xodetān", "alts": [], "several": False, "stem": "",
                "source": {"key": "kaamel", "name": "KaamelDict"}}
        with mock.patch.object(wordgen, "list_sound", lambda *a, **k: dict(said)):
            w = self.words("خودتان")["خودتان"]
        self.assertEqual(w["t"], "xodetān")
        with mock.patch.object(wordgen, "list_sound", lambda *a, **k: dict(said, several=True)):
            self.assertEqual(self.words("خودتان")["خودتان"]["t"], "xuditān")      # the list hesitates: the first

    def test_a_spoken_ending_written_apart(self):
        self.assertIn("xāne-tun", self.line("خانه تون"))
        self.assertIn("xune-tun", self.line("خونه تون"))

    def test_the_build_with_the_analyzer_passes_a_spoken_ending(self):
        """a0.8.6: the pass that keeps the analyzer's choices read the place of every sound "chosen by the sentence";
        the spoken ending's sound is one, made by the line's own rule with no place of its own, and every Persian
        build on a computer with the analyzer failed with the bare word 'at'.  It is passed over: no choice kept."""
        import wordpack
        for text in ("خونه تون", "خانه تون درست", "این خونه تون"):
            toks = wordgen.sentence_tokens("fa", text, parse={})
            self.assertTrue(any(len(t) > 4 and t[4].get("how") == "sentence" and "at" not in t[4] for t in toks),
                            (text, toks))                        # the case is the one the build met
            self.assertEqual(wordpack._Builder._choices_by_parse("fa", text, {}), {}, text)

    def test_ro_after_a_word(self):
        self.assertEqual(self.line("این دردسر رو درست کردم."), "in dardesar ro dorost kardam.")

class Prepositions(Dict):
    """A3: a closed list of prepositions takes the ezafe before a noun or a pronoun, by the word and the next."""

    def test_before_a_noun_or_a_pronoun_not_before_a_verb_or_a_stop(self):
        self.assertEqual(self.line("پیش ما"), "piš-e mā")
        self.assertEqual(self.line("بین صدا و کار"), "beyn-e sedā va kār")
        self.assertEqual(self.line("من پیش رفتم"), "man piš raftam")                 # before a verb: none
        self.assertEqual(self.line("بین، ما"), "beyn, mā")                           # punctuation: none
        self.assertEqual(self.line("ما بین"), "mā beyn")                             # at the end: none

    def test_pish_after_a_time_word_is_ago(self):
        self.assertEqual(self.line("دو سال پیش من"), "do sāl piš man")

    def test_sar_before_a_light_verb(self):
        self.assertEqual(self.line("سر تکان داد"), "sar tekān dād")               # shook his head: no ezafe
        self.assertEqual(self.line("سر کار من"), "sar-e kār man")

    def test_a_longer_entry_says_its_own_ezafe(self):
        # «پشت سر» by the rule, and «پشت سر گذاشتن»'s IPA [poʃ.tʰe sær …] says it too: one ezafe, never two
        w = self.words("پشت سر گذاشته‌ایم")
        self.assertEqual(w["پشت"]["t"], "pošt-e")
        self.assertFalse(w["پشت"].get("guess"))

    def test_sure_ezafe_is_no_guess(self):
        w = self.words("بین ما")
        self.assertEqual(w["بین"]["t"], "beyn-e")
        self.assertFalse(w["بین"].get("guess"))


class YeEndings(Dict):
    """A2: ه‌ی is a written ezafe, ‌ای and یی the indefinite; ا/و + ی and های by the parse, the other kept."""

    def test_heh_zwnj_ye_is_the_ezafe(self):
        self.assertEqual(self.line("همه" + ZW + "ی کار"), "hame-ye kār")
        w = self.words("همه" + ZW + "ی کار")
        self.assertFalse(w["همه" + ZW + "ی"].get("guess"))

    def test_zwnj_ay_and_yi_are_the_indefinite(self):
        self.assertEqual(self.line("لحظه" + ZW + "ای کار"), "lahze-i kār")
        self.assertEqual(self.line("صدایی کار"), "sedāyi kār")

    def test_glide_after_a_vowel_is_a_guess_with_the_other_reading(self):
        w = self.words("صدای مرد")
        self.assertEqual(w["صدای"]["t"], "sedā-ye")
        self.assertTrue(w["صدای"].get("guess"))
        self.assertIn("sedāyi", [a["sound"] for a in w["صدای"].get("alts") or ()])
        w = self.words("کارهای خوب")
        self.assertEqual(w["کارهای"]["t"], "kārhā-ye")
        self.assertTrue(w["کارهای"].get("guess"))

    def test_the_parse_decides_and_the_mark_is_kept(self):
        text = "صدای مرد"
        w = self.words(text, {text.index("صدای") + 4})
        self.assertEqual(w["صدای"]["t"], "sedā-ye")
        self.assertTrue(w["صدای"].get("guess"))


class Said(Dict):
    """A4: the parse's ezafe said, as a guess; never inside a two-word dictionary entry."""

    def test_the_parse_on_a_noun_is_said_as_a_guess(self):
        text = "کار خوب"
        w = self.words(text, {len("کار")})
        self.assertEqual(w["کار"]["t"], "kār-e")
        # the general guess mark: a reason, the sheet's other reading, and no key on a word nothing guessed
        self.assertEqual(w["کار"]["guess"], wordgen.GUESS_EZAFE_PARSE)
        self.assertEqual(w["کار"]["said"], wordgen.GUESS_EZAFE_PARSE)
        self.assertIn("kār", [a["sound"] for a in w["کار"]["alts"]])
        self.assertNotIn("guess", w["خوب"])
        # only the ezafe is the guess: the page draws -e lighter and kār as usual
        self.assertEqual(w["کار"]["guess_end"], "-e")

    def test_the_mark_is_any_language_s(self):
        word = wordgen.mark_guess({"t": "Tom", "alts": [{"sound": "Tum", "pos": "", "meaning": ""}]},
                                  "a name read through the alignment", [{"sound": "tom", "pos": "", "meaning": ""}])
        self.assertEqual(word["guess"], "a name read through the alignment")
        self.assertEqual([a["sound"] for a in word["alts"]], ["Tum", "tom"])
        self.assertEqual(wordgen.mark_guess({"t": "x"}, ""), {"t": "x"})

    def test_a_two_word_entry_is_read_as_itself(self):
        text = "سیب زمینی"
        self.assertEqual(self.line(text, {len("سیب")}), "sib zamini")

    def test_switched_on(self):
        self.assertTrue(wordgen.RULE_TRANSLIT_EZAFE_SAID)

    def test_a_function_word_takes_none_whatever_the_parse(self):
        self.assertEqual(self.line("به کار", {len("به")}), "be kār")
        self.assertEqual(self.line("آنکه کار", {len("آنکه")}), "ānke kār")

    def test_a_word_of_two_sounds_takes_its_first(self):
        self.assertEqual(self.line("طرح‌های من", {len("طرح‌های")}), "tarh-hā-ye man")

    def test_a_word_whose_yeh_is_its_own(self):
        # حاوی is no glide: without its ی nothing reads, so it keeps its sound and takes -ye
        self.assertEqual(self.line("حاوی مجسمه", {len("حاوی")}), "hāvi-ye mojassame")

    def test_the_line_s_own_glide_over_another_word(self):
        # روی `ruy` says ru + the glide: ru-ye, never رو's `row`
        self.assertEqual(self.line("روی مجسمه"), "ru-ye mojassame")
        self.assertEqual(self.line("آقای من"), "āqā-ye man")


class Colloquial(Dict):
    """تو "in" before a noun that is not a verb's subject; تو "you" otherwise; توی always "in"."""

    def test_tu_before_a_place(self):
        self.assertEqual(self.line("من تو اتاق رفتم"), "man tu otāq raftam")
        self.assertEqual(self.line("توی اتاق"), "tu-ye otāq")

    def test_to_you(self):
        self.assertEqual(self.line("پیش تو"), "piš-e to")
        self.assertEqual(self.line("تو کار را دیدی"), "to kār rā didi")         # you saw the work
        self.assertEqual(self.line("تو رفتم"), "to raftam")

    def test_the_line_chooses_the_preposition(self):
        w = self.words("من تو اتاق رفتم")
        self.assertEqual(w["تو"].get("pos"), "prep")


class OneFunction(Dict):
    """A1: the count is the line's own gaps, and a sound of another spelling never reaches the line."""

    def test_count_and_line_agree(self):
        for text in ("فکر می‌کردیم همه" + ZW + "ی دردسرها را پشت سر گذاشته‌ایم.", "من زززز کار", "صدای مرد"):
            said = self.said(text)
            ws = [w for w in said.get("translit_words") or () if not w.get("p")]
            gaps = [x.strip(".,;:!?،؛؟") for x, w in zip(text.split(), ws) if w.get("gap")]
            got = [text[a:b] for a, b in wordgen.unread_words("fa", text)]
            self.assertEqual(got, gaps, text)

    def test_no_sound_of_another_spelling(self):
        # a spoken-pass hit whose sound is the formal word's (توی → در "dar") is not this word's sound
        w = {"word": "توی", "kind": "spoken",
             "hits": [{"headword": "در", "translit": "dar", "of_form": "dar", "spelled": "", "pos": "prep",
                       "spoken": {"kind": "table", "as": "در", "sound": "dar", "sound_kind": "formal"}}]}
        self.assertEqual(wordgen.own_sound(w, w["hits"][0], "fa"), "")
        w["hits"][0]["spoken"]["sound_kind"] = "spoken"
        w["hits"][0]["spoken"]["sound"] = "tuy"
        self.assertEqual(wordgen.own_sound(w, w["hits"][0], "fa"), "tuy")

    def test_a_number_reads_as_itself(self):
        self.assertEqual(self.line("سال ۱۹۸۰ کار"), "sāl 1980 kār")


class Mend(Dict):
    """A5: letters, the verb prefix written apart, a word the source split; one letter for one."""

    def test_letters(self):
        self.assertEqual(wordgen.mend_text("fa", "كار خوب ي"), "کار خوب ی")

    def test_what_the_reader_refused_is_left_apart(self):
        # the joins sample's refusals: a lone mark or a tatweel, a split onto و, the vocative ای after no ه
        self.assertEqual(wordgen.mend_text("fa", "کار\u06d5ای"), "کار\u06d5ای")   # ە before a letter: left
        self.assertEqual(wordgen.mend_text("fa", "خان\u06d5 من"), "خانه من")
        for text in ("\u064b در", "\u0640\u0640 خونه", "خو و", "با ای", "کار ای"):
            self.assertEqual(wordgen.mend_text("fa", text), text, text)
        self.assertEqual(wordgen.mend_text("en", "كار"), "كار")

    def test_prefix_apart(self):
        self.assertEqual(wordgen.mend_text("fa", "من نمی شه"), "من نمی" + ZW + "شه")
        self.assertEqual(wordgen.mend_text("fa", "می ناب"), "می ناب")                  # wine, not a verb

    def test_a_split_word_joined_only_where_sure(self):
        self.assertEqual(wordgen.mend_text("fa", "تو خو نه"), "تو خو" + ZW + "نه")
        self.assertEqual(wordgen.mend_text("fa", "من نه"), "من نه")                  # two words of their own

    def test_a_lone_ye_after_heh_is_joined(self):
        self.assertEqual(wordgen.mend_text("fa", "همه ی کار"), "همه" + ZW + "ی کار")


class HandList(Dict):
    """A6: a closed list of words written together and forms with no sound of their own."""

    def test_written_together_and_no_sound_forms(self):
        self.assertEqual(self.line("بوده"), "bude")
        self.assertEqual(self.line("اینکه کار"), "inke kār")


class Clitics(Dict):
    """A5: a clitic after a vowel is read; a name is not cut."""

    def test_after_a_vowel(self):
        self.assertEqual(self.line("زندگیش"), "zendegiš")
        self.assertEqual(self.line("گلویم"), "galuyam")


from test_wordpack import Tree, APART, FA as PACK_FA, FA_DICT      # noqa: E402
import wordpack                                                    # noqa: E402
import json                                                          # noqa: E402
import wordpack                                                      # noqa: E402


class MendAtBuild(Tree):
    """A5 at the build: the pack's sentence is the mended text (می کنم -> می‌کنم, کتاب ها -> کتاب‌ها, the same
    length), the text as written kept beside it in `origin.as_written`; the word stands where it did."""

    def test_the_pack_keeps_the_mended_text_and_the_written(self):
        self.corpus("fa", "en", APART + PACK_FA)
        self.dictionary("fa", FA_DICT)
        c = self.build("fa", "en")
        rows = [dict(r) for r in c.execute("SELECT * FROM sent WHERE key = 'کردن'")]
        self.assertTrue(rows)
        written = {s for s, _d in APART}
        for r in rows:
            o = json.loads(r["origin"] or "{}")
            if "\u200c" in r["src"] and o.get("as_written"):
                self.assertIn(o["as_written"], written)
                self.assertEqual(len(o["as_written"]), len(r["src"]))
                self.assertEqual(r["src"][r["at"]:r["at"] + r["len"]], "می\u200cکنم")
                break
        else:
            self.fail(rows)
        self.assertTrue([r for r in c.execute("SELECT src FROM sent WHERE key = 'کتاب'") if "کتاب\u200cها" in r[0]])
        # می ناب stays wine and pure: no verb after it
        self.assertTrue([r for r in c.execute("SELECT src FROM sent WHERE src LIKE '%می ناب%'")])
        self.assertEqual(json.loads(c.execute("SELECT value FROM meta WHERE key = 'rules'").fetchone()[0]),
                         wordpack.PACK_RULES)


if __name__ == "__main__":
    unittest.main()
