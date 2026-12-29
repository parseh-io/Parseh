#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossforms.py: the learner's language written correctly in a composed gloss (a0.8.7, lane forms).

Every case names the diagnosis chunk it comes from (lane a087-diag-d's rows: «en-tr 40» is chunk 40 of the English
text glossed in Turkish), today's line and the form it lacked.  The rules need no dictionary; the table languages
read a fixture of rows copied from the computer's dictionaries (tests/fixtures/glossforms_rows.json); a last class
runs the same chunks against the set-up's own dictionaries (or those of the folder PARSEH_FORMS_DICT names)."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from types import SimpleNamespace as W
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
import glossforms as G  # noqa: E402
import installed  # noqa: E402
import lookup  # noqa: E402

Z = "\u200c"


def F(tense, person, number, **k):
    d = dict(tense=tense, person=person, number=number, aspect="simple", mood="ind", neg=False, modal=None,
             voice="act")
    d.update(k)
    return d


SCHEMA = """CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT NOT NULL, translit TEXT NOT NULL DEFAULT '',
  ipa TEXT NOT NULL DEFAULT '', reading TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '',
  sense TEXT NOT NULL DEFAULT '', sense_tags TEXT NOT NULL DEFAULT '', head TEXT NOT NULL DEFAULT '');
CREATE TABLE form (form TEXT NOT NULL, entry_id INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
  roman TEXT NOT NULL DEFAULT '', ipa TEXT NOT NULL DEFAULT '');
CREATE TABLE translation (entry_id INTEGER NOT NULL, line INTEGER NOT NULL, heading INTEGER NOT NULL,
  sense TEXT NOT NULL, lang TEXT NOT NULL, word TEXT NOT NULL, folded TEXT NOT NULL, roman TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '');
CREATE INDEX form_entry_ix ON form(entry_id);
CREATE INDEX entry_ix ON entry(headword);"""

# Turkish verbs tr.db tags transitive (a passive is built only for them)
TR_TRANSITIVE = ("çekmek", "yazmak", "atmak", "germek")

# Persian verbs: the head line's stems as fa.db writes them (lib/getdict.py _head)
FA_HEADS = [("گشتن", {"prs": "گرد", "prs_tr": "gard", "ps": "گشت"}),
            ("شنیدن", {"prs": "شنو", "prs_tr": "šenav", "ps": "شنید"}),
            ("اندیشیدن", {"prs": "اندیش", "prs_tr": "andiš", "ps": "اندیشید"}),
            ("چسباندن", {"prs": "چسبان", "prs_tr": "časbân", "ps": "چسباند"}),
            ("ایستادن", {"prs": "ایست", "prs_tr": "ist", "ps": "ایستاد"}),
            ("نوشتن", {"prs": "نویس", "prs_tr": "nevis", "ps": "نوشت"}),
            ("دوست داشتن", {"prs": "دوست دار", "prs_tr": "dust dâr", "ps": "دوست داشت"}),
            ("نواختن", {"prs": "نواز", "prs_tr": "navâz", "ps": "نواخت"})]


class _Dicts(unittest.TestCase):
    """A dict/ folder made here: the fixture's rows, the Persian heads; nothing else."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="glossforms-")
        rows = json.load(open(os.path.join(HERE, "fixtures", "glossforms_rows.json"), encoding="utf-8"))
        rows["fa"] = [[w, "verb", json.dumps(h, ensure_ascii=False), [], ""] for w, h in FA_HEADS]
        rows["tr"] = [[w, "verb", "", [], "transitive"] for w in TR_TRANSITIVE]     # tr.db's sense tags
        for code, ents in rows.items():
            c = sqlite3.connect(os.path.join(cls.tmp, code + ".db"))
            c.executescript(SCHEMA)
            for w, pos, head, forms, tags in ents:
                eid = c.execute("INSERT INTO entry (headword, pos, head, sense_tags) VALUES (?, ?, ?, ?)",
                                (w, pos, head or "", tags or "")).lastrowid
                c.execute("INSERT INTO form (form, entry_id, note) VALUES (?, ?, '')", (w, eid))
                c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)",
                              [(f, eid, n) for f, n in forms])
            c.commit()
            c.close()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        G._ENTRY_CACHE.clear()
        G._FORMS_CACHE.clear()
        G._FORMSET_CACHE.clear()
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(G._ENTRY_CACHE.clear)
        self.addCleanup(G._FORMS_CACHE.clear)
        self.addCleanup(G._FORMSET_CACHE.clear)
        k = mock.patch.object(G, "MARKER_KEY", "marker")   # the forms as apply chooses them (FormedApart: the key)
        k.start()
        self.addCleanup(k.stop)

    def assertForm(self, got, want, sure=True):
        self.assertEqual(got.form, want, got)
        self.assertEqual(got.sure, sure, got)


class TurkishVerb(_Dicts):
    """S-tr-finite: the verb stayed an infinitive in English order."""

    def test_en_tr_40_the_orchestra_left(self):          # «Orkestra bırakmak yarım»
        self.assertForm(G.finite("tr", "bırakmak", F("past", 3, "sg")), "bıraktı")
        self.assertForm(G.finite("tr", "ayrılmak", F("past", 3, "sg")), "ayrıldı")

    def test_en_tr_43_tightened_abruptly(self):          # «sıkmak aniden»
        self.assertForm(G.finite("tr", "sıkmak", F("past", 3, "sg")), "sıktı")
        self.assertForm(G.finite("tr", "dönüşmek", F("past", 3, "sg")), "dönüştü")

    def test_en_tr_47_she_repeated(self):                # «o tekrarlamak ayrı ayrı»
        self.assertForm(G.finite("tr", "tekrarlamak", F("past", 3, "sg")), "tekrarladı")

    def test_en_tr_66_sir_william_murmured(self):        # «Sir William homurdanma»
        self.assertForm(G.finite("tr", "mırıldanmak", F("past", 3, "sg")), "mırıldandı")

    def test_en_tr_69_rezia_assured_a_compound(self):    # «Rezia temin etmek doktora»: et- conjugated, softened
        self.assertForm(G.finite("tr", "temin etmek", F("past", 3, "sg")), "temin etti")
        self.assertForm(G.finite("tr", "güvence vermek", F("past", 3, "sg")), "güvence verdi")
        self.assertForm(G.finite("tr", "temin etmek", F("pres", 1, "sg")), "temin ediyorum")
        self.assertForm(G.finite("tr", "temin etmek", F("fut", 1, "sg")), "temin edeceğim")

    def test_en_tr_74_he_did(self):                      # «o yapmak»
        self.assertForm(G.finite("tr", "yapmak", F("past", 3, "sg")), "yaptı")

    def test_en_tr_113_i_could_not_hold_myself(self):    # «ben tutmak kendim»: -ama + past + person
        self.assertForm(G.finite("tr", "tutmak", F("past", 1, "sg", neg=True, modal="can")), "tutamadım")
        self.assertForm(G.finite("tr", "tutmak", F("pres", 1, "sg", modal="can")), "tutabiliyorum")

    def test_en_tr_4_the_letter_you_sent(self):          # FORMS-TESTS en-tr 4: a relative clause's verb, -DIK + possessive
        self.assertForm(G.finite("tr", "göndermek", F("past", 2, "sg", clause="rel-obj")), "gönderdiğin")

    def test_en_tr_36_that_i_spent(self):                # FORMS-TESTS en-tr 36: a complement clause, -DIK + poss + acc
        self.assertForm(G.finite("tr", "geçirmek", F("past", 1, "sg", clause="comp")), "geçirdiğimi")

    def test_en_tr_138_that_he_would_say(self):          # FORMS-TESTS en-tr 138: -AcAK + poss + acc
        self.assertForm(G.finite("tr", "söylemek", F("fut", 3, "sg", clause="comp")), "söyleyeceğini")

    def test_en_tr_10_who_pulls(self):                   # FORMS-TESTS en-tr 10: a subject relative, -An
        self.assertForm(G.finite("tr", "çekmek", F("pres", 3, "sg", clause="rel-subj")), "çeken")

    def test_en_tr_19_he_used_to_walk(self):             # FORMS-TESTS en-tr 19: used to = the aorist's past
        self.assertForm(G.finite("tr", "yürümek", F("past", 3, "sg", aspect="hab")), "yürürdü")

    def test_en_tr_6_you_must_not_open(self):            # FORMS-TESTS en-tr 6: -mAmAlI + person
        self.assertForm(G.finite("tr", "açmak", F("pres", 2, "sg", modal="must", neg=True)), "açmamalısın")

    def test_en_tr_116_yelled_sid(self):                 # «Sıçanlar bağırmak Sid»
        self.assertForm(G.finite("tr", "bağırmak", F("past", 3, "sg")), "bağırdı")

    def test_en_tr_123_he_had_fallen(self):              # «ama hid düşmek»: -mIştI
        self.assertForm(G.finite("tr", "düşmek", F("past", 3, "sg", aspect="perf")), "düşmüştü")

    def test_en_tr_124_joe_flung_himself(self):          # «Joe fırlatmak o»
        self.assertForm(G.finite("tr", "fırlatmak", F("past", 3, "sg")), "fırlattı")
        self.assertForm(G.finite("tr", "atmak", F("past", 3, "sg")), "attı")

    def test_en_tr_9_are_going_to_play(self):            # «kalkış oyun»: the future, -AcAk + person
        self.assertForm(G.finite("tr", "çalmak", F("fut", 1, "pl")), "çalacağız")

    def test_en_tr_138_was_going_to_tell(self):          # «ve kalkış söylemek»: the future in the past
        self.assertForm(G.finite("tr", "söylemek", F("futpast", 3, "sg")), "söyleyecekti")

    def test_en_tr_15_was_drawn(self):                   # «çekmek …»: the passive, -Il
        self.assertForm(G.finite("tr", "çekmek", F("past", 3, "sg", voice="pass")), "çekildi")

    def test_harmony_and_the_falling_vowel(self):
        self.assertForm(G.finite("tr", "söylemek", F("pres", 3, "sg")), "söylüyor")
        self.assertForm(G.finite("tr", "aramak", F("pres", 1, "sg")), "arıyorum")
        self.assertForm(G.finite("tr", "demek", F("pres", 3, "sg")), "diyor")
        self.assertForm(G.finite("tr", "gitmek", F("pres", 1, "pl")), "gidiyoruz")
        self.assertForm(G.finite("tr", "bakmak", F("past", 3, "pl", neg=True)), "bakmadılar")
        self.assertForm(G.finite("tr", "okumak", F("past", 3, "sg", aspect="prog")), "okuyordu")
        self.assertForm(G.finite("tr", "sevmek", F("pres", 1, "sg")), "seviyorum")
        self.assertForm(G.finite("tr", "gelmek", F("pres", 3, "sg", mood="cond")), "gelirdi")

    def test_the_second_readers_faults(self):            # sample 2: 4 wrong of 100
        self.assertForm(G.finite("tr", "takas etmek", F("pres", 2, "sg")), "takas ediyorsun")
        self.assertForm(G.finite("tr", "beyan etmek", F("past", 3, "pl", aspect="perf")), "beyan etmişlerdi")
        self.assertForm(G.finite("tr", "okumak", F("past", 3, "pl", aspect="prog")), "okuyorlardı")
        self.assertForm(G.finite("tr", "söylemek", F("futpast", 3, "pl")), "söyleyeceklerdi")
        self.assertForm(G.finite("tr", "okumak", F("past", 2, "sg", aspect="prog")), "okuyordun")
        self.assertFalse(G.finite("tr", "ilaç yazmak", F("past", 3, "pl", voice="pass")))

    def test_a_monosyllable_off_the_list_is_unsure_without_its_table(self):
        # the aorist of a monosyllable is -Ar except thirteen verbs: without the table it is not said as sure
        got = G.finite("tr", "yapmak", F("pres", 3, "sg", mood="cond"))
        self.assertEqual(got.form, "yapardı")
        self.assertFalse(got.sure)

    def test_not_an_infinitive_is_unsure(self):
        self.assertFalse(G.finite("tr", "ev", F("past", 3, "sg")))


class TurkishNoun(_Dicts):
    """S-tr-case-suffix: an English preposition the table left unsaid becomes its case suffix."""

    def test_en_tr_6_of_the_orchestra(self):             # «orkestra»: the genitive after a vowel, -nIn
        self.assertForm(G.noun("tr", "orkestra", {"case": "gen"}), "orkestranın")

    def test_en_tr_49_in_my_face(self):                  # «içinde benim yüz»: the possessive, then the case
        self.assertForm(G.noun("tr", "yüz", {"case": "dat", "possessor": (1, "sg")}), "yüzüme")
        self.assertForm(G.noun("tr", "yüz", {"case": "loc", "possessor": (1, "sg")}), "yüzümde")

    def test_en_tr_86_in_bed(self):                      # «yatağa»: the locative, -DA after a voiceless k
        self.assertForm(G.noun("tr", "yatak", {"case": "loc"}), "yatakta")

    def test_en_tr_81_of_madness(self):                  # «delilik»»: the ablative, -DAn
        self.assertForm(G.noun("tr", "delilik", {"case": "abl"}), "delilikten")

    def test_en_tr_139_of_the_wallops(self):             # «yumruk»: plural then genitive
        self.assertForm(G.noun("tr", "yumruk", {"case": "gen", "number": "pl"}), "yumrukların")

    def test_en_tr_20_in_surprise(self):                 # «içinde sürpriz»: the instrumental, -lA
        self.assertForm(G.noun("tr", "şaşkınlık", {"case": "ins"}), "şaşkınlıkla")

    def test_possessive_and_softening(self):
        self.assertForm(G.noun("tr", "ev", {"number": "pl", "possessor": (1, "sg")}), "evlerim")
        self.assertForm(G.noun("tr", "çocuk", {"case": "acc"}), "çocuğu")
        self.assertForm(G.noun("tr", "ev", {"case": "dat", "possessor": (3, "sg")}), "evine")

    def test_a_compound_ending_in_its_possessive(self):  # reader's 4 wrong of 40: the buffer n
        with mock.patch.object(G, "_entries", lambda code, w, pos: [(1, "")] if w in ("merkez", "iz", "sahip")
                               else []):
            self.assertForm(G.noun("tr", "alışveriş merkezi", {"case": "loc"}), "alışveriş merkezinde")
            self.assertForm(G.noun("tr", "ev sahibi", {"case": "abl"}), "ev sahibinden")
            self.assertForm(G.noun("tr", "ayak izi", {"case": "gen", "number": "pl"}), "ayak izlerinin")
            self.assertForm(G.noun("tr", "ayak izi", {"possessor": (3, "sg")}), "ayak izi")
            self.assertFalse(G.noun("tr", "ayak izi", {"possessor": (1, "sg")}))

    def test_a_softening_no_table_decides_is_unsure(self):
        # kitap: kitabı, but saat: saati: a final p ç t is the table's to decide
        got = G.noun("tr", "kitap", {"case": "acc"})
        self.assertEqual(got.form, "kitabı")
        self.assertFalse(got.sure)

    def test_case_of_the_english_preposition(self):
        self.assertEqual([G.case_of("tr", p) for p in ("of", "in", "on", "to", "from", "with", "about")],
                         ["gen", "loc", "loc", "dat", "abl", "ins", None])

    def test_en_tr_99_he_was_quite_certain(self):        # «o tam emin»: be on the predicate
        self.assertForm(G.copula("tr", "emin", F("past", 3, "sg")), "emindi")
        self.assertForm(G.copula("tr", "hasta", F("pres", 1, "sg")), "hastayım")
        self.assertForm(G.copula("tr", "emin", F("past", 1, "sg", neg=True)), "emin değildim")


class PersianVerb(_Dicts):
    """S-fa-finite: present stem + می + ending, past stem + ending, ن, the light verb of a compound conjugated."""

    def test_en_fa_4_i_like(self):                       # «و من دوست داشتن بزرگ مهمانی»
        self.assertForm(G.finite("fa", "دوست داشتن", F("pres", 1, "sg")), "دوست دارم")

    def test_en_fa_28_she_filled_it(self):               # «او وارد کردن»
        self.assertForm(G.finite("fa", "پر کردن", F("past", 3, "sg")), "پر کرد")
        self.assertForm(G.finite("fa", "پر کردن", F("past", 3, "sg", aspect="prog")), "پر می" + Z + "کرد")

    def test_en_fa_37_never_heard(self):                 # «هیچ‌وقت شنیدن کردن»: the pluperfect, negative
        self.assertForm(G.finite("fa", "شنیدن", F("past", 1, "sg", aspect="perf", neg=True)), "نشنیده بودم")

    def test_en_fa_56_thought_sir_william(self):         # «اندیشیدن Sər ˈwɪliəm»
        self.assertForm(G.finite("fa", "اندیشیدن", F("past", 3, "sg")), "اندیشید")
        self.assertForm(G.finite("fa", "فکر کردن", F("past", 3, "sg")), "فکر کرد")

    def test_en_fa_82_he_would_refuse(self):             # «او رفتن امتناع آنجا»: would, the past continuous
        self.assertForm(G.finite("fa", "امتناع کردن", F("pres", 3, "sg", mood="cond")), "امتناع می" + Z + "کرد")

    def test_en_fa_113_i_could_not_hold_myself(self):    # «خود نتوانستن نگه دارم خودم»
        self.assertForm(G.finite("fa", "نگه داشتن", F("past", 1, "sg", modal="can", neg=True)),
                        "نمی‌توانستم نگه دارم")      # could: the past of توانستن is imperfective

    def test_remember_person_on_the_first_piece(self):  # recount 035c2122 fa 111: «مَن یاد می‌آیم», I come to mind
        self.assertForm(G.finite("fa", "یاد آمدن", F("pres", 1, "sg")), "یادم می" + Z + "آید")
        self.assertForm(G.finite("fa", "یاد آمدن", F("pres", 3, "sg")), "یادش می" + Z + "آید")
        self.assertForm(G.finite("fa", "یاد آمدن", F("past", 1, "sg", neg=True)), "یادم نیامد")
        self.assertForm(G.finite("fa", "خوش آمدن", F("pres", 2, "pl")), "خوشتان می" + Z + "آید")
        self.assertForm(G.finite("fa", "آمدن", F("pres", 1, "sg")), "می" + Z + "آیم")     # a plain verb: its own person
        self.assertForm(G.finite("fa", "خنده گرفتن", F("past", 1, "sg")), "خنده" + Z + "ام گرفت")   # after a silent ه
        self.assertIn("حوصله سر رفتن", G.FA_EXPERIENCER)          # the class is fa.forms.json's, not the code's

    def test_en_fa_7_he_comes_back(self):                # FORMS-TESTS en-fa 7: the preverb before می (برمی‌گردد)
        self.assertForm(G.finite("fa", "برگشتن", F("pres", 3, "sg")), "برمی‌گردد")
        self.assertForm(G.finite("fa", "برگشتن", F("pres", 3, "sg", neg=True)), "برنمی‌گردد")
        self.assertForm(G.finite("fa", "برگشتن", F("pres", 3, "sg", modal="must")), "باید برگردد")
        self.assertForm(G.finite("fa", "برگشتن", F("past", 3, "sg", aspect="perf")), "برگشته بود")

    def test_en_fa_reported_speech_keeps_its_tense(self):   # FORMS-TESTS en-fa 70, 105, 138
        self.assertForm(G.finite("fa", "رفتن", F("pres", 3, "sg", mood="cond", clause="comp")), "خواهد رفت")
        self.assertForm(G.finite("fa", "رفتن", F("futpast", 3, "sg", clause="comp")), "می‌خواهد برود")
        self.assertForm(G.finite("fa", "رفتن", F("past", 3, "pl", aspect="perf", clause="comp")), "رفته‌اند")

    def test_en_fa_7_until_he_comes_back(self):          # FORMS-TESTS en-fa 7: تا برگردد
        self.assertForm(G.finite("fa", "برگشتن", F("pres", 3, "sg", clause="until")), "برگردد")

    def test_en_fa_26_stood_is_unsure(self):              # FORMS-TESTS en-fa 26: rose or was standing
        self.assertFalse(G.finite("fa", "ایستادن", F("past", 3, "sg")).sure)

    def test_en_fa_must_and_used_to(self):
        self.assertForm(G.finite("fa", "رفتن", F("pres", 2, "sg", modal="must")), "باید بروی")
        self.assertForm(G.finite("fa", "رفتن", F("past", 3, "sg", aspect="hab")), "می‌رفت")

    def test_en_fa_116_yelled_sid(self):                 # «موش فریاد کردن Sid»
        self.assertForm(G.finite("fa", "فریاد زدن", F("past", 3, "sg")), "فریاد زد")

    def test_en_fa_114_i_yelled(self):                   # «من فریاد کردن»
        self.assertForm(G.finite("fa", "فریاد زدن", F("past", 1, "sg")), "فریاد زدم")

    def test_en_fa_123_he_had_fallen(self):              # «که hid افتادن»
        self.assertForm(G.finite("fa", "افتادن", F("past", 3, "sg", aspect="perf")), "افتاده بود")

    def test_en_fa_83_he_had_threatened(self):           # «او تهدید کرده کشتن او»
        self.assertForm(G.finite("fa", "تهدید کردن", F("past", 3, "sg", aspect="perf")), "تهدید کرده بود")

    def test_en_fa_93_sneered_septimus(self):            # «دهنکجی کردن Septimus»
        self.assertForm(G.finite("fa", "پوزخند زدن", F("past", 3, "sg")), "پوزخند زد")

    def test_en_fa_18_was_suddenly_standing(self):       # «ناگهان ایستادن»: a posture's continuous is its perfect
        self.assertForm(G.finite("fa", "ایستادن", F("past", 3, "sg", aspect="prog")), "ایستاده بود")

    def test_en_fa_60_he_was_attaching(self):            # «او بستن معنی»
        self.assertForm(G.finite("fa", "چسباندن", F("past", 3, "sg", aspect="prog")), "می" + Z + "چسباند")

    def test_en_fa_65_they_have(self):                   # «و آن‌ها داشتن خیلی»: داشتن takes no می
        self.assertForm(G.finite("fa", "داشتن", F("pres", 3, "pl")), "دارند")

    def test_en_fa_9_are_going_to_play(self):            # «عزیمت بازی کردن»: the future
        self.assertForm(G.finite("fa", "نواختن", F("fut", 1, "pl")), "خواهیم نواخت")

    def test_stems_prefixes_and_endings(self):
        self.assertForm(G.finite("fa", "رفتن", F("pres", 1, "sg")), "می" + Z + "روم")
        self.assertForm(G.finite("fa", "گفتن", F("pres", 3, "sg")), "می" + Z + "گوید")       # گو + ید
        self.assertForm(G.finite("fa", "آمدن", F("past", 3, "sg", neg=True)), "نیامد")
        self.assertForm(G.finite("fa", "آمدن", F("pres", 1, "sg")), "می" + Z + "آیم")
        self.assertForm(G.finite("fa", "رفتن", F("pres", 3, "sg", aspect="perf")), "رفته است")
        self.assertForm(G.finite("fa", "نوشتن", F("past", 3, "sg", voice="pass")), "نوشته شد")
        # the reader's 2 wrong of 100: a کردن compound's passive is its شدن (محکوم نمی‌شوند)
        self.assertForm(G.finite("fa", "محکوم کردن", F("pres", 3, "pl", voice="pass", neg=True)),
                        "محکوم نمی" + Z + "شوند")
        self.assertForm(G.finite("fa", "گفتن", F("futpast", 3, "sg")), "می" + Z + "خواست بگوید")

    def test_a_verb_with_no_stems_is_unsure(self):
        self.assertFalse(G.finite("fa", "نوشیدن", F("past", 3, "sg")))

    def test_copula(self):
        self.assertForm(G.copula("fa", "خسته", F("past", 1, "sg")), "خسته بودم")
        self.assertForm(G.copula("fa", "خسته", F("pres", 3, "sg", neg=True)), "خسته نیست")


class PersianNoun(_Dicts):
    def test_en_fa_possessive_suffix(self):              # her husband: شوهرش, never «شوهر او»
        self.assertForm(G.noun("fa", "شوهر", {"possessor": (3, "sg")}), "شوهرش")
        self.assertForm(G.noun("fa", "خانه", {"possessor": (1, "sg")}), "خانه" + Z + "ام")
        self.assertForm(G.noun("fa", "مو", {"number": "pl", "possessor": (3, "sg")}), "مو" + Z + "هایش")

    def test_en_fa_4_large_parties(self):                # «بزرگ مهمانی»: the plural
        self.assertForm(G.noun("fa", "مهمانی", {"number": "pl"}), "مهمانی" + Z + "ها")
        self.assertForm(G.noun("fa", "مهمانی", {"number": "pl", "case": "acc"}), "مهمانی" + Z + "ها را")

    def test_a_case_persian_says_with_a_preposition(self):
        self.assertFalse(G.noun("fa", "خانه", {"case": "loc"}))


class French(_Dicts):
    """S-finite-fr-es, S-article-agree: from fr.db's rows."""

    def test_en_fr_124_131_reflexive_and_proverb(self):  # FORMS-TESTS en-fr 124 se jeta, 131 s'était rasé; l'a fait
        self.assertForm(G.finite("fr", "jeter", F("past", 3, "sg", refl=True, narrative=True)), "se jeta", sure=False)
        self.assertForm(G.finite("fr", "raser", F("past", 3, "sg", aspect="perf", refl=True, gender="m")),
                        "s'était rasé")
        self.assertForm(G.finite("fr", "faire", F("pres", 3, "sg", aspect="perf", proverb=True)), "l'a fait")

    def test_the_past_the_translation_gives(self):       # FORMS-TESTS fr 57 prenait, 17 a donné, 69 assura
        self.assertEqual(G.past_in_translation("fr", "assurer", "Rezia assura le médecin"), "ps")
        self.assertEqual(G.past_in_translation("fr", "assurer", "Rezia a assuré le médecin"), "pc")
        self.assertIsNone(G.past_in_translation("fr", "assurer", "Rezia dit au médecin"))
        f = F("past", 3, "sg", past_kind="ps")
        self.assertForm(G.finite("fr", "assurer", f), "assura")
        self.assertForm(G.finite("fr", "assurer", F("past", 3, "sg", past_kind="pc")), "a assuré")

    def test_en_fr_40_the_orchestra_left(self):          # «les orchestre partir demi»: être, agreeing
        self.assertForm(G.finite("fr", "partir", F("past", 3, "sg", gender="m")), "est parti", sure=False)
        self.assertForm(G.finite("fr", "partir", F("past", 3, "sg", gender="f")), "est partie", sure=False)

    def test_a_participle_after_etre_with_no_gender_is_unsure(self):
        self.assertFalse(G.finite("fr", "partir", F("past", 1, "sg")))

    def test_en_fr_69_rezia_assured(self):               # «Rezia assuré les docteur»: the narrative's passé simple
        self.assertForm(G.finite("fr", "assurer", F("past", 3, "sg", narrative=True)), "assura", sure=False)
        self.assertForm(G.finite("fr", "assurer", F("past", 3, "sg")), "a assuré", sure=False)

    def test_en_fr_4_i_like(self):                       # «et je jouir de grandes fêtes»
        self.assertForm(G.finite("fr", "aimer", F("pres", 1, "sg")), "aime")
        self.assertForm(G.finite("fr", "aimer", F("pres", 1, "sg", neg=True)), "n'aime pas")

    def test_en_fr_28_she_filled(self):                  # «elle remplie il»
        self.assertForm(G.finite("fr", "remplir", F("past", 3, "sg")), "a rempli", sure=False)

    def test_en_fr_56_76_thought_said(self):             # «pensé Sir William», «dire Sir William»
        self.assertForm(G.finite("fr", "penser", F("past", 3, "sg", narrative=True)), "pensa", sure=False)
        self.assertForm(G.finite("fr", "dire", F("past", 3, "sg", narrative=True)), "dit", sure=False)

    def test_en_fr_113_i_could_not_hold_myself(self):    # «je retenir je»: pouvoir, the reflexive's pronoun
        self.assertForm(G.finite("fr", "se retenir", F("past", 1, "sg", modal="can", neg=True)),
                        "ne pouvais pas me retenir", sure=False)

    def test_en_fr_124_joe_flung_himself(self):          # «Joe jeté lui-même»
        self.assertForm(G.finite("fr", "se jeter", F("past", 3, "sg", narrative=True)), "se jeta", sure=False)

    def test_en_fr_128_had_fallen(self):                 # «tombait»
        self.assertForm(G.finite("fr", "tomber", F("past", 3, "sg", aspect="perf", gender="m")), "était tombé")

    def test_en_fr_15_was_drawn(self):                   # «être tirer serré»: the passive
        self.assertForm(G.finite("fr", "tirer", F("past", 3, "sg", aspect="prog", voice="pass", gender="f")),
                        "était tirée")

    def test_conditional(self):                          # en-fr 70 «il modal parlerait» (entext mended it)
        self.assertForm(G.finite("fr", "parler", F("pres", 3, "sg", mood="cond")), "parlerait")

    def test_en_fr_6_140_articles(self):                 # «de le orchestre», «à les deuxième»
        self.assertForm(G.article("fr", "orchestre", {"after": "de"}), "de l'")
        self.assertForm(G.article("fr", "monde", {"after": "de"}), "du")
        self.assertForm(G.article("fr", "coup", {"number": "pl", "after": "de"}), "des")
        self.assertForm(G.article("fr", "souris", {"definite": False}), "une")       # en-fr 107 «un souris»
        self.assertForm(G.article("fr", "salle", {}), "la")                          # en-fr 34 «le salle»

    def test_plural(self):
        self.assertForm(G.noun("fr", "fête", {"number": "pl"}), "fêtes")


class Spanish(_Dicts):
    def test_en_es_40_the_orchestra_left(self):          # «el orquesta dejar media»
        self.assertForm(G.finite("es", "salir", F("past", 3, "sg")), "salió", sure=False)

    def test_en_es_113_i_could_not_hold_myself(self):    # «yo contenerme mismo»
        self.assertForm(G.finite("es", "contenerse", F("past", 1, "sg", modal="can", neg=True)),
                        "no podía contenerme", sure=False)

    def test_en_es_82_he_would_refuse(self):             # «él conditional tense rehusarse»
        self.assertForm(G.finite("es", "negarse", F("pres", 3, "sg", mood="cond")), "se negaría")

    def test_en_es_94_made(self):                        # «construir uno impresión»
        self.assertForm(G.finite("es", "causar", F("past", 3, "sg")), "causó", sure=False)

    def test_en_es_37_never_heard(self):                 # «nunca oír»
        self.assertForm(G.finite("es", "oír", F("past", 1, "sg")), "oí", sure=False)

    def test_en_es_146_we_had_our_dinner(self):          # «nosotros tener de cena»
        self.assertForm(G.finite("es", "cenar", F("past", 1, "pl")), "cenamos", sure=False)

    def test_en_es_77_would_be_looked_after(self):       # «conditional tense ser cuidado»
        self.assertForm(G.finite("es", "cuidar", F("pres", 3, "sg", mood="cond", voice="pass", gender="m")),
                        "sería cuidado")

    def test_perfect(self):
        self.assertForm(G.finite("es", "caer", F("past", 3, "sg", aspect="perf")), "había caído")

    def test_en_es_articles(self):                       # en-es 12 «de el mundo», 30 «con uno hombre», 104
        self.assertForm(G.article("es", "mundo", {"after": "de"}), "del")
        self.assertForm(G.article("es", "hombre", {"definite": False}), "un")
        self.assertForm(G.article("es", "golpe", {"number": "pl"}), "los")           # en-es 139 «de el zurra»
        self.assertForm(G.noun("es", "golpe", {"number": "pl"}), "golpes")


class SpanishMore(_Dicts):
    def test_en_es_74_131_proverb_and_reflexive(self):   # FORMS-TESTS en-es 74 lo hizo, 131 se había afeitado
        self.assertForm(G.finite("es", "hacer", F("past", 3, "sg", proverb=True)), "lo hizo", sure=False)
        self.assertForm(G.finite("es", "afeitar", F("past", 3, "sg", aspect="perf", refl=True)), "se había afeitado")


class German(_Dicts):
    """S-de-finite, S-de-case: from de.db's rows."""

    def test_en_de_reflexive_yet_proverb_must(self):     # FORMS-TESTS en-de 131, 5, 143; tat es
        self.assertForm(G.finite("de", "rasieren", F("past", 3, "sg", aspect="perf", refl=True)), "hatte sich rasiert")
        self.assertForm(G.finite("de", "tun", F("past", 3, "sg", proverb=True)), "tat es")
        self.assertForm(G.finite("de", "ankommen", F("pres", 3, "sg", aspect="perf", neg=True, yet=True)),
                        "ist noch nicht angekommen")
        self.assertForm(G.finite("de", "gehen", F("past", 3, "sg", modal="must")), "musste gehen")

    def test_en_de_2_if_i_had_known_is_unsure(self):
        self.assertFalse(G.finite("de", "haben", F("past", 1, "sg", aspect="perf", clause="if")).sure)

    def test_en_de_64_the_case_a_verb_or_preposition_governs(self):   # entext: «der Ärztin» is mine
        self.assertEqual(G.de_case(verb="versichern", relation="obj"), "dat")
        self.assertEqual(G.de_case(after="mit"), "dat")
        self.assertEqual(G.de_case(after="für"), "acc")
        self.assertEqual(G.de_case(relation="nsubj"), "nom")
        self.assertForm(G.article("de", "Welt", {"after": "mit"}), "mit der")
        self.assertForm(G.article("de", "Welt", {"verb": "versichern", "relation": "obj"}), "der")
        self.assertForm(G.article("de", "Mann", {"after": "zu"}), "zum")
        self.assertFalse(G.article("de", "Welt", {"after": "in"}).sure)                  # place or direction
        self.assertFalse(G.article("fr", "orchestre", {"gender": "m", "gender_guessed": True}).sure)

    def test_spoken_past_is_the_perfekt(self):           # in speech (narrative False) the past is the Perfekt
        self.assertForm(G.finite("de", "schwören", F("past", 1, "sg", narrative=False)), "habe geschworen")

    def test_en_de_28_she_filled(self):                  # «sie füllen es»: the Präteritum
        self.assertForm(G.finite("de", "füllen", F("past", 3, "sg")), "füllte")

    def test_en_de_48_i_swore(self):                     # «aber nicht ich schwören»: a strong verb's row
        self.assertForm(G.finite("de", "schwören", F("past", 1, "sg")), "schwor")

    def test_en_de_70_he_would_speak(self):              # «er werden sprechen»
        self.assertForm(G.finite("de", "sprechen", F("pres", 3, "sg", mood="cond")), "würde sprechen")

    def test_en_de_94_made(self):                        # «machen unangenehmen Eindruck»
        self.assertForm(G.finite("de", "machen", F("past", 3, "sg")), "machte")

    def test_en_de_112_when_you_twitch(self):            # «wenn man zucken»
        self.assertForm(G.finite("de", "zucken", F("pres", 3, "sg")), "zuckt")

    def test_en_de_113_i_could_not_hold(self):           # «ich nicht können halten mich»
        got = G.finite("de", "halten", F("past", 1, "sg", modal="can", neg=True))
        self.assertForm(got, "konnte nicht halten")
        self.assertEqual([r for _w, r in got.parts], ["finite", "neg", "infinitive"])

    def test_en_de_40_the_orchestra_left(self):          # «Orchester lassen halben»: Perfekt with sein
        self.assertForm(G.finite("de", "gehen", F("pres", 3, "sg", aspect="perf")), "ist gegangen")
        self.assertForm(G.finite("de", "fallen", F("past", 3, "sg", aspect="perf")), "war gefallen")

    def test_a_separable_verb_gives_its_particle_last(self):
        got = G.finite("de", "anfangen", F("pres", 3, "sg"))
        self.assertForm(got, "fängt an")
        self.assertEqual(got.parts[-1], ("an", "particle"))

    def test_en_de_6_104_85_the_genitive(self):          # «über Orchester», «seitdem Pfütze», «Frage von Gesetz»
        self.assertForm(G.noun("de", "Orchester", {"case": "gen"}), "Orchesters")
        self.assertForm(G.noun("de", "Teich", {"case": "gen"}), "Teichs")
        self.assertForm(G.article("de", "Orchester", {"case": "gen"}), "des")
        self.assertForm(G.article("de", "Welt", {"case": "gen"}), "der")             # en-de 12 «Geschichte von Erde»

    def test_en_de_64_69_the_dative(self):               # «Rezia versicherte Doktor»
        self.assertForm(G.article("de", "Mann", {"case": "dat"}), "dem")
        self.assertForm(G.noun("de", "Mann", {"case": "dat", "number": "pl"}), "Männern")

    def test_en_de_86_in_bed(self):                      # «in Bett»: im
        self.assertForm(G.article("de", "Bett", {"case": "dat", "after": "in"}), "im")

    def test_degree(self):
        self.assertForm(G.degree("de", "schön", "cmp"), "schöner")


class Catalan(_Dicts):
    def test_the_periphrastic_past(self):
        self.assertForm(G.finite("ca", "sortir", F("past", 3, "sg")), "va sortir", sure=False)
        self.assertForm(G.finite("ca", "llançar-se", F("past", 3, "sg")), "es va llançar", sure=False)


class NotBuilt(_Dicts):
    """A language not built answers unsure, so its line stays byte-equal; Chinese has no finite form."""

    def test_unbuilt_languages_answer_unsure(self):
        for code in ("ja", "ar", "hi", "it", "ko"):
            self.assertFalse(G.finite(code, "x", F("past", 3, "sg")), code)
            self.assertFalse(G.noun(code, "x", {"case": "gen"}), code)

    def test_chinese_has_no_finite_form(self):
        got = G.finite("zh", "去", F("past", 3, "sg"))
        self.assertEqual((got.form, got.sure, got.source), ("去", True, "invariant"))

    def test_italian_article(self):
        self.assertEqual(G._it_article("zio", "m", "sg", True, "zio").form, "lo")
        self.assertEqual(G._it_article("amica", "f", "sg", True, "amica").form, "l'")
        self.assertEqual(G._contracted("it", "il", "di").form, "del")

    def test_the_switch(self):
        with mock.patch.object(G, "FORMS", False):
            self.assertFalse(G.finite("tr", "yapmak", F("past", 3, "sg")))
            self.assertFalse(G.noun("tr", "orkestra", {"case": "gen"}))
            self.assertFalse(G.article("fr", "salle", {}))
            self.assertFalse(G.degree("fa", "بزرگ", "cmp"))


def _w(i, lemma, upos, rel, head, **feats):
    return W(id="1.%d" % i, lemma=lemma, upos=upos, relation=rel, head="1.%d" % head if head else None,
             feats=feats)


def _sent(*words):
    P = {w.id: w for w in words}
    kids = {}
    for w in words:
        kids.setdefault(w.head, []).append(w)
    return P, kids


class EnglishParse(unittest.TestCase):
    """en_features: the bundle an English verb's parse asks for (UD words as lib/analyzer.py gives them)."""

    def test_en_tr_113_i_could_not_hold(self):
        P, k = _sent(_w(1, "I", "PRON", "nsubj", 4), _w(2, "could", "AUX", "aux", 4, VerbForm="Fin"),
                     _w(3, "not", "PART", "advmod", 4), _w(4, "hold", "VERB", "root", 0, VerbForm="Inf"))
        f = G.en_features(P["1.4"], P, k)
        self.assertEqual((f["tense"], f["person"], f["number"], f["neg"], f["modal"]), ("past", 1, "sg", True, "can"))

    def test_en_fa_123_he_had_fallen(self):
        P, k = _sent(_w(1, "he", "PRON", "nsubj", 3), _w(2, "have", "AUX", "aux", 3, VerbForm="Fin", Tense="Past"),
                     _w(3, "fall", "VERB", "root", 0, VerbForm="Part", Tense="Past"))
        f = G.en_features(P["1.3"], P, k)
        self.assertEqual((f["tense"], f["aspect"], f["gender"]), ("past", "perf", "m"))

    def test_en_fa_18_was_standing(self):
        P, k = _sent(_w(1, "butler", "NOUN", "nsubj", 3, Number="Sing"),
                     _w(2, "be", "AUX", "aux", 3, VerbForm="Fin", Tense="Past"),
                     _w(3, "stand", "VERB", "root", 0, VerbForm="Part", Tense="Pres"))
        f = G.en_features(P["1.3"], P, k)
        self.assertEqual((f["tense"], f["aspect"], f["person"], f["number"]), ("past", "prog", 3, "sg"))

    def test_they_d_found_is_had(self):     # recount 035c2122 tr 123: «They'd found» built bulurlardı (would find)
        forms = {"find": {"find", "finds", "finding", "found"}, "swing": {"swing", "swings", "swinging", "swung"}}
        def sent(vs, ls, d="'d", be=None, nxt=None):
            ws = [_w(1, "they", "PRON", "nsubj", 4), _w(2, "would", "AUX", "aux", 4, VerbForm="Fin")]
            if be:
                ws.append(_w(3, "be", "AUX", "aux", 4))
            if nxt:
                ws.append(_w(3, nxt, "ADP", "case", 4))
            ws.append(_w(4, ls, "VERB", "root", 0, VerbForm="Inf"))
            for n, (x, sf) in enumerate(zip(ws, ["they", d] + ([be] if be else []) + ([nxt] if nxt else []) + [vs])):
                x.surface, x.start = sf, n * 10
            P, k = _sent(*ws)
            with mock.patch.object(G, "_formset", lambda c, l, p: forms.get(l, set())):
                return G.en_features(P["1.4"], P, k)
        f = sent("found", "find")           # the parse: 'd would, found an infinitive of find
        self.assertEqual((f["tense"], f["aspect"], f.get("mood")), ("past", "perf", "ind"))
        self.assertEqual(sent("go", "go")["mood"], "cond")                     # they'd go: would
        self.assertEqual(sent("found", "find", "would")["mood"], "cond")       # written would: the parse's
        self.assertEqual(sent("swing", "sw")["mood"], "cond")                  # «sw»: no form of it, would
        self.assertEqual(sent("passing", "pass", be="be")["mood"], "cond")     # they'd be passing: would
        self.assertEqual(sent("found", "find", nxt="of")["mood"], "cond")      # you'd of found: would have

    def test_en_fa_82_he_would_refuse(self):
        P, k = _sent(_w(1, "he", "PRON", "nsubj", 3), _w(2, "would", "AUX", "aux", 3, VerbForm="Fin"),
                     _w(3, "refuse", "VERB", "root", 0, VerbForm="Inf"))
        self.assertEqual(G.en_features(P["1.3"], P, k)["mood"], "cond")

    def test_en_tr_9_are_going_to_play(self):
        P, k = _sent(_w(1, "we", "PRON", "nsubj", 3), _w(2, "be", "AUX", "aux", 3, VerbForm="Fin", Tense="Pres"),
                     _w(3, "go", "VERB", "root", 0, VerbForm="Ger"), _w(4, "to", "PART", "mark", 5),
                     _w(5, "play", "VERB", "xcomp", 3, VerbForm="Inf"))
        self.assertIsNone(G.en_features(P["1.3"], P, k))                    # going says nothing of its own
        f = G.en_features(P["1.5"], P, k)
        self.assertEqual((f["tense"], f["person"], f["number"]), ("fut", 1, "pl"))

    def test_en_de_143_had_to_go_back(self):             # FORMS-TESTS en-de 143: had to = must, in have's tense
        P, k = _sent(_w(1, "he", "PRON", "nsubj", 2), _w(2, "have", "VERB", "root", 0, VerbForm="Fin", Tense="Past"),
                     _w(3, "to", "PART", "mark", 4), _w(4, "go", "VERB", "xcomp", 2, VerbForm="Inf"))
        self.assertIsNone(G.en_features(P["1.2"], P, k))
        f = G.en_features(P["1.4"], P, k)
        self.assertEqual((f["tense"], f["modal"], f["person"]), ("past", "must", 3))

    def test_en_fr_124_flung_himself(self):              # FORMS-TESTS en-fr 124: the object is the subject
        P, k = _sent(_w(1, "Joe", "PROPN", "nsubj", 2, Number="Sing"),
                     _w(2, "fling", "VERB", "root", 0, VerbForm="Fin", Tense="Past"),
                     _w(3, "himself", "PRON", "obj", 2, Reflex="Yes"))
        self.assertTrue(G.en_features(P["1.2"], P, k)["refl"])

    def test_en_de_5_not_yet(self):                      # FORMS-TESTS en-de 5: noch nicht
        P, k = _sent(_w(1, "letter", "NOUN", "nsubj", 4, Number="Sing"),
                     _w(2, "have", "AUX", "aux", 4, VerbForm="Fin", Tense="Pres", Person="3", Number="Sing"),
                     _w(3, "not", "PART", "advmod", 4), _w(4, "arrive", "VERB", "root", 0, VerbForm="Part", Tense="Past"),
                     _w(5, "yet", "ADV", "advmod", 4))
        f = G.en_features(P["1.4"], P, k)
        self.assertEqual((f["aspect"], f["neg"], f["yet"]), ("perf", True, True))

    def test_en_es_74_he_did(self):                      # FORMS-TESTS en-es 74: do standing for a verb
        P, k = _sent(_w(1, "he", "PRON", "nsubj", 2), _w(2, "do", "VERB", "root", 0, VerbForm="Fin", Tense="Past"))
        self.assertTrue(G.en_features(P["1.2"], P, k)["proverb"])

    def test_en_tr_116_a_quoted_word_is_no_subject(self):  # 'Rats!' yelled Sid: the parse's nsubj is the quote
        P, k = _sent(_w(1, "'Rat", "NOUN", "nsubj", 2, Number="Plur"),
                     _w(2, "yell", "VERB", "root", 0, VerbForm="Fin", Tense="Past"),
                     _w(3, "Sid", "PROPN", "obj", 2, Number="Sing"))
        f = G.en_features(P["1.2"], P, k)
        self.assertEqual((f["person"], f["number"]), (3, "sg"))

    def test_en_fa_7_until_and_if(self):                 # FORMS-TESTS en-fa 7 «until he comes back», en-de 2 «if»
        P, k = _sent(_w(1, "until", "SCONJ", "mark", 3), _w(2, "he", "PRON", "nsubj", 3),
                     _w(3, "come", "VERB", "advcl", 0, VerbForm="Fin", Tense="Pres", Person="3", Number="Sing"))
        self.assertEqual(G.en_features(P["1.3"], P, k)["clause"], "until")
        P, k = _sent(_w(1, "if", "SCONJ", "mark", 4), _w(2, "I", "PRON", "nsubj", 4),
                     _w(3, "have", "AUX", "aux", 4, VerbForm="Fin", Tense="Past"),
                     _w(4, "know", "VERB", "advcl", 0, VerbForm="Part", Tense="Past"))
        self.assertEqual(G.en_features(P["1.4"], P, k)["clause"], "if")

    def test_en_tr_138_a_conjunct_of_a_report_reports(self):  # FORMS-TESTS en-tr 138: söyleyeceğini
        P, k = _sent(_w(1, "yell", "VERB", "root", 0, VerbForm="Fin", Tense="Past"),
                     _w(2, "that", "SCONJ", "mark", 4), _w(3, "he", "PRON", "nsubj", 4),
                     _w(4, "know", "VERB", "ccomp", 1, VerbForm="Fin", Tense="Past"),
                     _w(5, "and", "CCONJ", "cc", 7), _w(6, "be", "AUX", "aux", 7, VerbForm="Fin", Tense="Past"),
                     _w(7, "go", "VERB", "conj", 4, VerbForm="Part", Tense="Pres"), _w(8, "to", "PART", "mark", 9),
                     _w(9, "tell", "VERB", "xcomp", 7, VerbForm="Inf"))
        f = G.en_features(P["1.9"], P, k)
        self.assertEqual((f["tense"], f["clause"], f["person"]), ("futpast", "comp", 3))

    def test_en_tr_27_28_a_gapless_relative_is_doubtful(self):  # she filled it; she had decided … that
        P, k = _sent(_w(1, "pause", "NOUN", "root", 0, Number="Sing"), _w(2, "she", "PRON", "nsubj", 3),
                     _w(3, "fill", "VERB", "acl:relcl", 1, VerbForm="Fin", Tense="Past"),
                     _w(4, "it", "PRON", "obj", 3))
        self.assertEqual(G.en_features(P["1.3"], P, k)["clause"], "?")
        self.assertFalse(G.finite("tr", "doldurmak", G.en_features(P["1.3"], P, k)).sure)
        P, k = _sent(_w(1, "letter", "NOUN", "root", 0, Number="Sing"), _w(2, "you", "PRON", "nsubj", 3),
                     _w(3, "send", "VERB", "acl:relcl", 1, VerbForm="Fin", Tense="Past"))
        self.assertEqual(G.en_features(P["1.3"], P, k)["clause"], "rel-obj")      # the letter you sent

    def test_en_es_77_be_as_cop_on_a_verb_is_passive(self):  # would be looked after: the parse's cop
        P, k = _sent(_w(1, "husband", "NOUN", "nsubj", 4, Number="Sing"), _w(2, "would", "AUX", "aux", 4, VerbForm="Fin"),
                     _w(3, "be", "AUX", "cop", 4, VerbForm="Inf"),
                     _w(4, "look", "VERB", "root", 0, VerbForm="Fin", Tense="Past"))
        f = G.en_features(P["1.4"], P, k)
        self.assertEqual((f["voice"], f["mood"]), ("pass", "cond"))

    def test_en_tr_89_a_participle_is_not_finite(self):  # «the victim exposed»: no finite form is asked
        P, k = _sent(_w(1, "victim", "NOUN", "root", 0, Number="Sing"),
                     _w(2, "expose", "VERB", "acl", 1, VerbForm="Part", Tense="Past"))
        self.assertIsNone(G.en_features(P["1.2"], P, k))

    def test_a_conjunct_takes_the_first_verbs_subject(self):
        P, k = _sent(_w(1, "something", "PRON", "nsubj", 2),
                     _w(2, "remind", "VERB", "root", 0, VerbForm="Fin", Tense="Past"),
                     _w(3, "have", "VERB", "conj", 2, VerbForm="Fin", Tense="Past"))
        f = G.en_features(P["1.3"], P, k)
        self.assertEqual((f["tense"], f["person"], f["number"]), ("past", 3, "sg"))

    def test_a_passive(self):                            # en-tr 15 «was drawn»
        P, k = _sent(_w(1, "skin", "NOUN", "nsubj:pass", 3, Number="Sing"),
                     _w(2, "be", "AUX", "aux:pass", 3, VerbForm="Fin", Tense="Past"),
                     _w(3, "draw", "VERB", "root", 0, VerbForm="Part", Tense="Past"))
        f = G.en_features(P["1.3"], P, k)
        self.assertEqual((f["tense"], f["voice"]), ("past", "pass"))


class Apply(_Dicts):
    """apply(): the seam's body, on words as glossing._read_bare holds them (equivalent, marker, _ud)."""

    @staticmethod
    def _analysis(*words):
        return W(tokens=[W(parsed=lambda w=w: [w]) for w in words])

    @staticmethod
    def _words(*pairs):
        return [{"unit": {"words": [en]}, "equivalent": eq, "_ud": [["1.%d" % i]], "confirmed": True}
                for i, (en, eq) in enumerate(pairs, 1)]

    def test_de_9_going_glossed_werden(self):           # FORMS-TESTS de 9: «werden werden»
        self.assertEqual(G.finite("de", "werden", F("fut", 1, "pl")).sure, False)

    def test_readers_s4(self):           # the fresh form readers' faults (read/verdict-*4.json)
        self.assertForm(G.finite("es", "hablar", F("pres", 2, "sg", mood="imp")), "habla")   # es v8, v9 (demuelas)
        self.assertForm(G.finite("es", "hablar", F("pres", 2, "sg", mood="imp", neg=True)), "no hables")
        self.assertEqual(G.finite("es", "causar", F("pres", 3, "pl", neg=True, voice="pass")).form,
                         "no son causados")                                                     # es v16: «no no»
        self.assertForm(G.finite("de", "Halt machen", F("pres", 3, "sg")), "macht Halt")
        self.assertEqual(G.finite("de", "Halt machen", F("pres", 3, "sg", aspect="perf")).form, "hat Halt gemacht")
        self.assertEqual(G.finite("de", "springen lassen", F("pres", 3, "sg", aspect="perf")).sure, False)

    def test_there_was(self):                           # eval-c: «there was» glossed oldu, «was» as olmak
        def run(g, tense="Past", neg=False, translation=None):
            ws = [_w(1, "there", "PRON", "expl", 2), _w(2, "be", "VERB", "root", 0,
                     Tense=tense, VerbForm="Fin", Mood="Ind", Number="Sing", Person="3"),
                  _w(4, "man", "NOUN", "nsubj", 2, Number="Sing")]
            if neg:
                ws.insert(2, _w(3, "not", "PART", "advmod", 2))
            a = self._analysis(*ws)
            pairs = [("There", "orada"), ("was", "olmak")] + ([("not", "değil")] if neg else []) + [("man", "adam")]
            words = self._words(*pairs)
            for x, wd in zip(ws, words):
                wd["_ud"] = [[x.id]]
            G.apply(g, words, a, translation=translation)
            return [w.get("marker") for w in words]
        self.assertEqual(run("tr"), ["", "vardı", None])
        self.assertEqual(run("tr", neg=True), ["", "yoktu", "", None])
        self.assertEqual(run("tr", "Pres"), ["", "var", None])
        self.assertEqual(run("fa"), ["", "بود", None])
        self.assertEqual(G.existential("es", {"tense": "past"}).sure, False)
        self.assertForm(G.existential("es", {"tense": "past"}, "Había un hombre."), "había")
        self.assertForm(G.existential("fr", {"tense": "past"}, "Il y eut un cri."), "il y eut")
        self.assertForm(G.existential("de", {"tense": "past"}), "es gab")
        self.assertEqual(G.existential("de", {"tense": "past", "neg": True}).sure, False)

    def test_lay_with_no_object_is_lie(self):    # recount 035c2122 tr 108: «who lay beneath them» took yerler (yemek)
        lay = _w(2, "lay", "VERB", "acl:relcl", 0, Tense="Pres", VerbForm="Fin", Mood="Ind")
        alone = [_w(1, "who", "PRON", "nsubj", 2), _w(3, "they", "PRON", "obl", 2)]
        self.assertEqual(G._en_verb_lemma(lay, alone, "lay"), "lie")
        self.assertEqual(G._en_verb_lemma(lay, alone, "laid"), "lay")      # laid: lay's own past, never lie's
        self.assertEqual(G._en_verb_lemma(lay, [_w(1, "she", "PRON", "nsubj", 2), _w(3, "table", "NOUN", "obj", 2)],
                                          "lay"), "lay")                 # an object: lay's own
        self.assertEqual(G.EN_PAST_IS_BASE.get("wound"), "wind")          # the class is en.forms.json's
        self.assertNotIn("found", G.EN_PAST_IS_BASE)                      # find needs an object too: undecided

    def test_there_was_after_agree(self):     # core 74685209: agree stands down and leaves be's marker ''
        ws = [_w(1, "there", "PRON", "expl", 2), _w(2, "be", "VERB", "root", 0, Tense="Past", VerbForm="Fin",
              Mood="Ind", Number="Sing", Person="3"), _w(3, "a", "DET", "det", 4), _w(4, "cat", "NOUN", "nsubj", 2,
              Number="Sing")]
        a = self._analysis(*ws)
        for g, eqs, want in (("fr", ("", "être", "un", "chat"), "il y avait"), ("tr", ("", "olmak", "bir", "kedi"),
                                                                                 "vardı"),
                             ("de", ("", "sein", "eine", "Katze"), "es gab"), ("es", ("", "ser", "un", "gato"), "había")):
            words = self._words(*zip(("There", "was", "a", "cat"), eqs))
            for x, wd in zip(ws, words):
                wd["_ud"] = [[x.id]]
            words[0]["marker"] = words[1]["marker"] = ""              # as agree leaves them
            G.apply(g, words, a)
            self.assertEqual(words[1]["marker"], want, g)
        self.assertEqual(G.existential("tr", {"tense": "past", "clause": "rel-subj"}).sure, False)

    def test_witness_an_unconfirmed_lemma_stays_bare(self):  # eval-c tr 10 «hangi onaran», tr 62 «diledi»
        a = self._analysis(_w(1, "I", "PRON", "nsubj", 4), _w(2, "could", "AUX", "aux", 4, VerbForm="Fin"),
                           _w(3, "not", "PART", "advmod", 4), _w(4, "hold", "VERB", "root", 0, VerbForm="Inf"))
        ws = self._words(("I", "ben"), ("could", "-ebil"), ("n't", "değil"), ("hold", "tutmak"))
        for w in ws:
            del w["confirmed"]
        self.assertEqual(G.apply("tr", ws, a), 0)                               # no translation, no witness
        self.assertEqual(G.apply("tr", ws, a, translation="Kendimi tutamadım."), 1)   # tut-: the translation's
        self.assertEqual(ws[3]["marker"], "tutamadım")
        ws = self._words(("I", "ben"), ("could", "-ebil"), ("n't", "değil"), ("hold", "tutmak"))
        ws[3]["confirmed"] = False          # core's vote says no: the translation's own verb, as it stands
        self.assertEqual(G.apply("tr", ws, a, translation="Kendimi tutamadım."), 1)
        self.assertEqual((ws[3]["marker"], ws[3]["equivalent"], ws[3]["formed"]["taken"]),
                         ("tutamadım", "tutmak", "tutamadım"))
        ws = self._words(("I", "ben"), ("could", "-ebil"), ("n't", "değil"), ("hold", "tutmak"))
        ws[3]["confirmed"] = False          # the translation has no verb for it: bare
        self.assertEqual(G.apply("tr", ws, a, translation="Kendime hakim olamadım."), 0)

    def test_dev_rows_tr_case_and_purpose(self):     # entext's fa-tr-still-lost (eval-c, development rows)
        self.assertEqual(G.tr_case_from_translation("şaşkınlık", "“Benimle mi?” diye şaşkınlıkla bağırdı.")[0],
                         "şaşkınlıkla")                                    # tr 20 in surprise: -la
        self.assertEqual(G.tr_case_from_translation("yüz", "O yüzüme esnedi.")[0], "yüzüme")   # tr 49 in my face
        self.assertEqual(G.tr_case_from_translation("savaş", "Savaşta mıydı?")[0], "savaşta")  # tr 58
        self.assertIsNone(G.tr_case_from_translation("su", "suyun üstünde"))  # tr 102: the postposition's
        a = self._analysis(_w(1, "go", "VERB", "root", 0, Tense="Past", VerbForm="Fin"),
                           _w(2, "to", "PART", "mark", 3), _w(3, "bait", "VERB", "advcl", 1, VerbForm="Inf"))
        ws = self._words(("went", "gitmek"), ("to", "-mak"), ("bait", "yemlemek"))
        ws[0]["marker"] = "gitti"
        G.apply("tr", ws, a)                                       # tr 108: after a verb of motion, -mAyA
        self.assertEqual([w.get("marker") for w in ws], ["gitti", "", "yemlemeye"])
        self.assertForm(G.infinitive("tr", "yemlemek", "purpose"), "yemlemek için")   # purpose elsewhere
        self.assertForm(G.infinitive("tr", "ağlamak", "xcomp-dat"), "ağlamaya")      # began to cry
        self.assertForm(G.infinitive("tr", "not etmek", "oblig", F("pres", 3, "sg", voice="pass")),
                        "not edilmeli")                                             # tr 61 is to be noted
        self.assertForm(G.infinitive("fa", "رفتن", "purpose"), "برای رفتن")
        self.assertForm(G.infinitive("fa", "رفتن", "oblig", F("pres", 3, "sg")), "باید برود")
        ws = self._words(("went", "gitmek"), ("to", "-mak"), ("bait", "yemlemek"))
        ws[0]["marker"] = "gitti"
        G.apply("tr", ws, a, translation="Oltamı yemlemeye gittim.")      # the translation's own form
        self.assertEqual([w.get("marker") for w in ws], ["gitti", "", "yemlemeye"])

    def test_noun_as_the_translation_writes_it(self):    # one mechanism for every gloss language
        N = lambda c, l, t: (G.noun_from_translation(c, l, t) or (None,))[0]
        self.assertEqual(N("de", "Mann", "Er gab dem alten Mann ein Buch."), "dem alten Mann")
        self.assertEqual(N("de", "Haus", "Sie war im Haus."), "im Haus")
        self.assertEqual(N("fr", "pain", "Il mange du pain."), "du pain")
        self.assertEqual(N("es", "mercado", "Fue al mercado."), "al mercado")
        self.assertEqual(N("ca", "mercat", "Va anar al mercat."), "al mercat")
        self.assertEqual(N("hi", "घर", "वह घर में था।"), "घर में")
        self.assertEqual(N("ar", "بيت", "ذهب إلى البيت."), "البيت")
        self.assertEqual(N("tr", "yüz", "O yüzüme esnedi."), "yüzüme")
        self.assertIsNone(N("de", "Mann", "Der Mann sah den Mann."))       # twice: no guess
        self.assertIsNone(N("fr", "pain", "Pain et vin."))                 # bare: today's line
        T = lambda c, l, t, **k: (G.noun_from_translation(c, l, t, **k) or (None,))[0]   # the fresh readers' faults
        self.assertIsNone(T("de", "Whisky", "die Whiskyflasche", prep="von"))           # a compound is no witness
        self.assertEqual(T("de", "Haus", "die Hälfte des Hauses", prep="von", det="the"), "des Hauses")
        self.assertIsNone(T("de", "Kerl", "an einen Kerl", prep="zu", det="a"))        # another preposition's case
        self.assertEqual(T("de", "Kerl", "zu einem Kerl", prep="zu", det="a"), "einem Kerl")
        self.assertIsNone(T("fr", "brouillard", "à travers le brouillard", prep="à travers", det="a"))  # a ≠ le
        self.assertEqual(T("fr", "pain", "Il mange du pain.", prep=None), "du pain")    # the partitive

    def test_no_copula_in_an_if_clause(self):          # a fresh reader's fault: «eğer sen gençtin»
        a = self._analysis(_w(1, "if", "SCONJ", "mark", 4), _w(2, "you", "PRON", "nsubj", 4),
                           _w(3, "be", "AUX", "cop", 4, Tense="Past", VerbForm="Fin"), _w(4, "young", "ADJ", "root", 0))
        ws = self._words(("If", "eğer"), ("you", "sen"), ("were", "olmak"), ("young", "genç"))
        G.apply("tr", ws, a)
        self.assertIsNone(ws[3].get("marker"))

    def test_taken_lemma_takes_the_english_form(self):  # «should care» never the translation's «umursadığını»
        a = self._analysis(_w(1, "I", "PRON", "nsubj", 4), _w(2, "could", "AUX", "aux", 4, VerbForm="Fin"),
                           _w(3, "not", "PART", "advmod", 4), _w(4, "hold", "VERB", "root", 0, VerbForm="Inf"))
        ws = self._words(("I", "ben"), ("could", "-ebil"), ("n't", "değil"), ("hold", "tutmak"))
        ws[3]["confirmed"] = False
        G.apply("tr", ws, a, translation="Onu tutamayacağımı biliyordum.")   # the translation's other tense
        self.assertEqual(ws[3]["marker"], "tutamadım")                      # English's form on its lemma

    def test_article_with_an_adjective_between(self):   # fresh es 120 «a público una escuela»
        a = self._analysis(_w(1, "to", "ADP", "case", 4), _w(2, "a", "DET", "det", 4),
                           _w(3, "public", "ADJ", "amod", 4), _w(4, "school", "NOUN", "obl", 0))
        ws = self._words(("to", "a"), ("a", "un"), ("public", "público"), ("school", "escuela"))
        keep = G.APPLY
        G.APPLY = keep | {"es"}             # es is off until measured: switched on for this test only
        try:
            G.apply("es", ws, a, translation="Fue a una escuela estatal.")   # «public» not in it: no crossing
        finally:
            G.APPLY = keep
        self.assertEqual([w.get("marker") for w in ws], [None, "una", None, "escuela"])
        # «una escuela pública»: the adjective crosses its noun, so the take leaves the four to the line, which
        # says them in the translation's order where it borrows them (es 79, 106: never «una pública escuela»)
        ws = self._words(("to", "a"), ("a", "un"), ("public", "público"), ("school", "escuela"))
        G.APPLY = keep | {"es"}
        try:
            G.apply("es", ws, a, translation="Fue a una escuela pública.")
        finally:
            G.APPLY = keep
        # (the adjective alone keeps the translation's agreeing form: core's 180, en-fr 2 15 34 45 53)
        self.assertEqual([w.get("marker") for w in ws], [None, None, "pública", None])

    def _take(self, code, ws_pairs, parse, tr):
        a = self._analysis(*[_w(*p) for p in parse])
        ws = self._words(*ws_pairs)
        keep = G.APPLY
        G.APPLY = keep | {code}
        try:
            G.apply(code, ws, a, translation=tr)
        finally:
            G.APPLY = keep
        return [w.get("marker") for w in ws]

    def test_noun_take_keeps_the_lines_order(self):  # es 79: «el solitario viajero» where the line said «viajero solitario»
        # a take never changes the order of the words the line has: an adjective English says before the noun and
        # the translation after it is left with its noun to the line (which says both in the translation's order)
        for code, pairs, tr in (
                ("es", (("the", "el"), ("solitary", "solitario"), ("traveller", "viajero")),
                 "¿A quién teme el viajero solitario?"),
                ("fr", (("the", "le"), ("solitary", "solitaire"), ("traveller", "voyageur")),
                 "Qui craint le voyageur solitaire ?")):
            got = self._take(code, pairs, ((1, "the", "DET", "det", 3), (2, "solitary", "ADJ", "amod", 3),
                                           (3, "traveller", "NOUN", "nsubj", 0)), tr)
            self.assertEqual(got, [None, None, None], code)
        # the same order in both (German's adjective before its noun): taken as before
        got = self._take("de", (("the", "der"), ("old", "alt"), ("man", "Mann")),
                         ((1, "the", "DET", "det", 3), (2, "old", "ADJ", "amod", 3), (3, "man", "NOUN", "obj", 0)),
                         "Sie sah den alten Mann.")
        self.assertNotIn("alten dem", " ".join(x or "" for x in got))

    def test_article_before_the_whole_noun_phrase(self):    # es 106: «con encrespado el pelo»
        # an article the take lays back, where English has none, goes before the noun's adjective, never between
        got = self._take("es", (("with", "con"), ("frizzed", "encrespado"), ("hair", "pelo")),
                         ((1, "with", "ADP", "case", 3), (2, "frizzed", "ADJ", "amod", 3),
                          (3, "hair", "NOUN", "obl", 0)), "Una mujer con el pelo rizado.")
        line = " ".join(x for x in (m if m is not None else e for m, e in
                                    zip(got, ("con", "encrespado", "pelo"))) if x)
        self.assertNotIn("encrespado el", line)
        self.assertIn("el encrespado pelo", line)

    def test_article_before_the_adjective_the_translation_puts_there(self):    # core's 180, en-fr 58 and 51
        # the article before the adjective only where the translation writes the adjective before its noun too, in
        # its agreeing form (une grande distinction, never «une grand»); written after the noun (la capacité pure),
        # the article stays with its noun (never «la pur»), whatever the parse calls the adjective
        got = self._take("fr", (("with", "avec"), ("great", "grand"), ("distinction", "distinction")),
                         ((1, "with", "ADP", "case", 3), (2, "great", "ADJ", "amod", 3),
                          (3, "distinction", "NOUN", "obl", 0)), "Vous avez servi avec une grande distinction ?")
        self.assertEqual(got[1:], ["une grande", "distinction"])
        got = self._take("fr", (("by", "par"), ("sheer", "pur"), ("ability", "capacité")),
                         ((1, "by", "ADP", "case", 3), (2, "sheer", "ADJ", "compound", 3),
                          (3, "ability", "NOUN", "obl", 0)), "Il avait gagné sa position par la capacité pure.")
        self.assertNotIn("la pur", " ".join(x or "" for x in got))

    def test_an_adjective_left_to_the_line_keeps_its_agreement(self):     # core's 180, en-fr 2 15 34 45 53
        # the noun take steps aside where the adjective crosses its noun (la ville provinciale), but the adjective
        # is still the translation's agreeing form, never the dictionary's «provincial»
        got = self._take("fr", (("the", "le"), ("provincial", "provincial"), ("town", "ville")),
                         ((1, "the", "DET", "det", 3), (2, "provincial", "ADJ", "amod", 3),
                          (3, "town", "NOUN", "obl", 0)), "Il habite la ville provinciale.")
        self.assertEqual(got, [None, "provinciale", None])

    def _zu(self, head, head_eq, inf="see", inf_eq="sehen"):
        a = self._analysis(_w(1, "I", "PRON", "nsubj", 2), _w(2, head, "VERB", "root", 0, VerbForm="Fin"),
                           _w(3, "to", "PART", "mark", 4), _w(4, inf, "VERB", "xcomp", 2, VerbForm="Inf"))
        ws = self._words(("I", "ich"), (head, head_eq), ("to", ""), (inf, inf_eq))
        ws[2]["marker"] = "zu"          # the grammar table's «to|PART»
        G.apply("de", ws, a)
        return ws[2]["marker"]

    def test_no_zu_after_a_bare_infinitive_verb(self):   # de 0: «ich will zu sehen»
        self.assertIn("wollen", G.DE_BARE_INFINITIVE)
        self.assertEqual(self._zu("want", "wollen"), "")
        self.assertEqual(self._zu("let", "lassen", "go", "gehen"), "")
        self.assertEqual(self._zu("try", "versuchen"), "zu")      # versuchen zu sehen: the zu stays
        self.assertEqual(self._zu("help", "helfen"), "zu")        # with or without: left as the table says

    def test_adjective_as_the_translation_writes_it(self):   # the adjective agrees with the taken noun
        A = G.adjective_from_translation
        def near(t, n):
            i = t.index(n)
            return (i, i + len(n))
        for code, lem, t, n, want in (
                ("es", "público", "Fue a una escuela pública.", "escuela", "pública"),
                ("fr", "public", "Il est allé dans une école publique.", "école", "publique"),
                ("fr", "blanc", "Une maison blanche.", "maison", "blanche"),
                ("ca", "públic", "Va anar a una escola pública.", "escola", "pública"),
                ("it", "pubblico", "È andato in una scuola pubblica.", "scuola", "pubblica"),
                ("de", "öffentlich", "Er ging auf eine öffentliche Schule.", "Schule", "öffentliche"),
                ("de", "öffentlich", "Er war in keiner öffentlichen Schule.", "Schule", "öffentlichen")):
            self.assertEqual(A(code, lem, t, near(t, n)), want, (code, t))
        self.assertIsNone(A("es", "rojo", "Fue a una escuela pública.", near("Fue a una escuela pública.", "escuela")))
        self.assertIsNone(A("tr", "genel", "genel okul", (6, 10)))       # Turkish adjectives do not agree

    def test_classes_from_the_second_fresh_set(self):   # six faults, mended as classes
        N = G.noun_from_translation
        # a case ending silences only a preposition whose meaning it says (tr 39: akıntıya says no «against»)
        t = "Akıntıya karşı kürek çeken kayıklar."
        self.assertFalse(N("tr", "akıntı", t, en_prep="against")[2]["prep"])
        self.assertTrue(N("tr", "akıntı", t, en_prep="to")[2]["prep"])
        self.assertTrue(N("tr", "kapı", "Kapıdan çıktı.", en_prep="from")[2]["prep"])
        self.assertFalse(N("tr", "kapı", "Kapıdan çıktı.", en_prep="into")[2]["prep"])
        self.assertFalse(G.case_says("hi", "में", "from"))
        self.assertTrue(G.case_says("hi", "में", "in"))
        # modal + perfect: the language's own form, as data (fa 3: باید رفته باشی, never «باید بروی»)
        f = {"tense": "pres", "aspect": "perf", "mood": "ind", "neg": False, "never": False, "modal": "must",
             "voice": "act", "person": 2, "number": "sg", "gender": None, "clause": None}
        self.assertEqual(G.finite("fa", "رفتن", f).form, "باید رفته باشی")
        self.assertEqual(G.finite("tr", "gitmek", f).form, "gitmiş olmalısın")
        self.assertEqual(G.finite("es", "ir", f).form, "debes haber ido")
        self.assertEqual(G.finite("de", "gehen", f).form, "musst gegangen sein")
        self.assertEqual(G.finite("fr", "manger", dict(f, transitive=True)).form, "dois avoir mangé")
        self.assertFalse(G.finite("fr", "aller", f).sure)              # être: the subject's gender unknown
        self.assertFalse(G.finite("fa", "رفتن", dict(f, modal="can")).sure)   # could have: not built
        # no object marker on a noun that is not the verb's object (fa 100)
        t = "او در گوشه میدان را دید."
        self.assertIsNone(N("fa", "میدان", t, role="nmod"))
        self.assertTrue(N("fa", "میدان", t, role="obj")[2]["det"])
        # an experiencer compound: English's person on its clitic, its verb third person (fa 111)
        self.assertTrue(G.experiencer("fa", "یاد آمدن", "یادم می‌آید"))
        self.assertFalse(G.experiencer("fa", "یاد گرفتن", "یاد گرفتم"))
        self.assertEqual(G._fa_clitic("یاد می‌آید", {"person": 1, "number": "sg"}), "یادم می‌آید")
        t = "من آبجو قديمي رو يادم مياد، آبجو خوب دره تمز"               # colloquial, Arabic letters
        self.assertEqual(G.from_translation("fa", "remember", "یاد آمدن", t)[0], "يادم مياد")
        self.assertTrue(G.experiencer("fa", "یاد آمدن", "يادم مياد"))
        self.assertFalse(G._fa_short_verb("آ", "آبجو"))                 # a short stem never inside a noun
        self.assertTrue(G._fa_short_verb("آ", "میاد"))
        self.assertTrue(G._fa_short_verb("آ", "می‌آید"))
        self.assertFalse(G._fa_short_verb("رو", "رو"))                  # the colloquial را
        # a determiner taken never beside a determiner kept (de 7; fr, es alike)
        self.assertIsNone(N("de", "Gesicht", "mit dem Gesicht nach unten", prep="mit", det="poss"))
        self.assertIsNone(N("fr", "visage", "avec le visage pressé", prep="avec", det="poss"))
        self.assertIsNone(N("es", "cara", "con la cara apretada", prep="con", det="poss"))
        self.assertEqual(N("de", "Gesicht", "mit seinem Gesicht", prep="mit", det="poss")[0], "seinem Gesicht")
        # an elided article keeps its apostrophe (fr 80; ca, it alike)
        got = N("fr", "infirmière", "Alors l'infirmière âgée", det="the")
        self.assertEqual(got[0], "l'infirmière")
        self.assertTrue(got[2].get("elided"))

    def test_elided_article_before_a_consonant(self):   # fr 80 «l vieux infirmière»
        a = self._analysis(_w(1, "the", "DET", "det", 3), _w(2, "elderly", "ADJ", "amod", 3),
                           _w(3, "nurse", "NOUN", "nsubj", 0))
        ws = self._words(("the", "le"), ("elderly", "vieux"), ("nurse", "infirmière"))
        with mock.patch.object(G, "gender", lambda code, lemma: "f"):
            G.apply("fr", ws, a, translation="Alors l'infirmière âgée est partie.")
        self.assertEqual([w.get("marker") for w in ws], ["la", None, "infirmière"])
        ws = self._words(("the", "le"), ("elderly", "vieux"), ("nurse", "infirmière"))
        with mock.patch.object(G, "gender", lambda code, lemma: None):     # gender unknown: back on its noun
            G.apply("fr", ws, a, translation="Alors l'infirmière âgée est partie.")
        self.assertEqual([w.get("marker") for w in ws], ["", None, "l'infirmière"])

    def test_italian_and_catalan(self):         # it.db as Italian writes it; the article before a possessive
        self.assertEqual(G._it_spelling("andàto"), "andato")
        self.assertEqual(G._it_spelling("vàdo"), "vado")
        self.assertEqual(G._it_spelling("andò"), "andò")
        self.assertEqual(G._it_spelling("và"), "va")
        self.assertEqual(G._it_spelling("può"), "può")
        self.assertEqual(G._it_spelling("andrébbe"), "andrebbe")
        N = G.noun_from_translation
        got = N("it", "libro", "Ha preso il suo libro.", prep=None, det="poss")
        self.assertEqual(got[0], "il suo libro")
        self.assertEqual(got[2]["art"], (9, 15))
        self.assertEqual(N("ca", "germà", "Volia anar amb el seu germà.", prep="amb", det="poss")[0], "el seu germà")
        self.assertEqual(N("it", "casa", "andare nella vecchia casa", prep="in", det="the")[0], "nella vecchia casa")
        f = {"tense": "pres", "neg": False, "number": "pl", "aspect": "simple"}
        self.assertEqual(G.existential("it", f).form, "ci sono")
        self.assertEqual(G.existential("it", dict(f, number="sg", neg=True)).form, "non c'è")
        self.assertFalse(G.existential("it", dict(f, number=None)).sure)
        g = {"tense": "past", "aspect": "prog", "mood": "ind", "neg": False, "never": False, "modal": None,
             "voice": "act", "person": 1, "number": "sg", "gender": "m", "clause": None}
        self.assertFalse(G.finite("it", "piacere a", g).sure)          # I liked: mi piaceva, never «piacevo»
        self.assertFalse(G.finite("es", "importar", g).sure)           # me importaba
        self.assertEqual(G._reflexive_base("it", "lavarsi"), None)     # no row in the test dictionary

    def test_japanese_and_chinese(self):        # written without spaces: found inside the text
        S = lambda c, l, t: [t[a:b] for a, b in G.witness_spans(c, l, t)]
        self.assertEqual(S("ja", "読む", "私は本を読みました。"), ["読みました"])
        self.assertEqual(S("ja", "勉強する", "彼は勉強しなかった。"), ["勉強しなかった"])
        self.assertEqual(S("ja", "食べる", "彼女は食べています。"), ["食べています"])
        self.assertEqual(S("zh", "去", "我昨天去了他家。"), ["去了"])
        self.assertEqual(S("zh", "来", "但他没有来。"), ["没有来"])
        N = G.noun_from_translation
        t = "彼は兄と一緒に古い家に行きたかった。"
        self.assertEqual(N("ja", "家", t, en_prep="to", role="obl")[0], "家に")
        self.assertTrue(N("ja", "家", t, en_prep="to", role="obl")[2]["prep"])
        self.assertFalse(N("ja", "家", t, en_prep="from", role="obl")[2]["prep"])   # に says no «from»
        self.assertEqual(N("ja", "本", "私は本を読みました。", role="obj")[0], "本を")
        self.assertIsNone(N("ja", "本", "私は本を読みました。", role="nsubj"))         # を on an object only

    def test_arabic_and_hindi_verbs(self):      # the take only: the translation's own form
        S = lambda c, l, t: [t[a:b] for a, b in G.witness_spans(c, l, t)]
        self.assertEqual(S("ar", "ذهب", "أراد أن يذهب إلى البيت."), ["يذهب"])        # the present's prefix
        self.assertEqual(S("ar", "عرف", "لم يعرف شيئا."), ["لم يعرف"])               # its negation
        self.assertEqual(S("hi", "खाना", "वह नहीं खाता है।"), ["नहीं खाता है"])      # negation, auxiliary
        self.assertEqual(S("hi", "जाना", "वह घर गया।"), ["गया"])                      # an irregular past
        self.assertEqual(S("hi", "करना", "उसने काम किया है।"), ["किया है"])
        self.assertEqual(G.from_translation("hi", "eat", "खाना", "वह खाना खा रहा था।")[0], "खा रहा था")

    def test_check_a_share(self):          # the distributed translation's share, checked by the sure fact
        f = {"tense": "past", "aspect": "simple", "mood": "ind", "neg": False, "never": False, "modal": None,
             "voice": "act", "person": 1, "number": "sg", "gender": None, "clause": None}
        self.assertTrue(G.check_verb("tr", "gitmek", f, "eve gittim")[0])
        self.assertFalse(G.check_verb("tr", "gitmek", f, "eve gidiyorum")[0])
        self.assertIsNone(G.check_verb("tr", "gitmek", f, "evde")[0])               # the lemma is not there

    def test_from_translation(self):        # eval-c tr 72 «dedi», fa 114 «فریاد زدم» (now a development set)
        self.assertEqual(G.from_translation("tr", "hold", "tutmak", "Onu tuttu, sonra tutmak istedi.")[:2],
                         ("tuttu", "tutmak"))             # the dictionary form itself is never the taken form
        self.assertIsNone(G.from_translation("tr", "hold", "tutmak", "Onu tuttu ve yine tuttu."))   # two: no guess

    def test_witnessed(self):
        self.assertTrue(G.witnessed("tr", "adam", "bir adamla kavga etti"))
        self.assertTrue(G.witnessed("tr", "almak", "bir ısırık aldıklarını"))
        self.assertFalse(G.witnessed("tr", "onarmak", "çok fazla ilgi çekti"))
        self.assertTrue(G.witnessed("fa", "شنیدن", "او صدا را نشنیده بود"))
        self.assertFalse(G.witnessed("fa", "رفتن", "ماهی ها رو جا گذاشتیم"))              # رو is the colloquial را

    def test_en_tr_113_i_could_not_hold_myself(self):
        a = self._analysis(_w(1, "I", "PRON", "nsubj", 4), _w(2, "could", "AUX", "aux", 4, VerbForm="Fin"),
                           _w(3, "not", "PART", "advmod", 4), _w(4, "hold", "VERB", "root", 0, VerbForm="Inf"))
        ws = self._words(("I", "ben"), ("could", "-ebil"), ("n't", "değil"), ("hold", "tutmak"))
        self.assertEqual(G.apply("tr", ws, a), 1)
        self.assertEqual([w.get("marker") for w in ws], [None, "", "", "tutamadım"])

    def test_en_tr_6_of_the_orchestra_and_49_my_face(self):
        a = self._analysis(_w(1, "leader", "NOUN", "root", 0, Number="Sing"), _w(2, "of", "ADP", "case", 4),
                           _w(3, "the", "DET", "det", 4), _w(4, "orchestra", "NOUN", "nmod", 1, Number="Sing"))
        ws = self._words(("leader", "lider"), ("of", ""), ("the", ""), ("orchestra", "orkestra"))
        G.apply("tr", ws, a)
        self.assertEqual([ws[0]["marker"], ws[3]["marker"]], ["lideri", "orkestranın"])   # orkestranın lideri
        a = self._analysis(_w(1, "question", "NOUN", "root", 0, Number="Sing"), _w(2, "of", "ADP", "case", 3),
                           _w(3, "law", "NOUN", "nmod", 1, Number="Sing"))
        ws = self._words(("question", "soru"), ("of", ""), ("law", "yasa"))
        G.apply("tr", ws, a)                                   # a question of law: no «yasanın» (hukuk sorusu)
        self.assertEqual([w.get("marker") for w in ws], [None, None, None])
        a = self._analysis(_w(1, "my", "PRON", "nmod:poss", 2), _w(2, "face", "NOUN", "root", 0, Number="Sing"))
        ws = self._words(("my", "benim"), ("face", "yüz"))
        G.apply("tr", ws, a)
        self.assertEqual([w.get("marker") for w in ws], ["", "yüzüm"])

    def test_en_tr_85_a_copula_in_another_chunk_stays(self):   # It was | a question of law: no «soruydu»
        a = self._analysis(_w(1, "it", "PRON", "nsubj", 4), _w(2, "be", "AUX", "cop", 4, VerbForm="Fin", Tense="Past"),
                           _w(3, "a", "DET", "det", 4), _w(4, "question", "NOUN", "root", 0, Number="Sing"))
        ws = self._words(("It", "o"), ("was", ""), ("a", "bir"), ("question", "soru"))
        for i, w in enumerate(ws):
            w["span"] = [[0, 3], [3, 7], [8, 9], [10, 18]][i]
        G.apply("tr", ws, a, chunks=[(0, 7), (8, 19)])
        self.assertIsNone(ws[3].get("marker"))
        ws = self._words(("It", "o"), ("was", ""), ("a", "bir"), ("question", "soru"))
        G.apply("tr", ws, a)                                       # one chunk: the copula goes on the predicate
        self.assertEqual(ws[3]["marker"], "soruydu")

    def test_en_tr_109_a_numerals_noun_is_singular(self):  # about two hours: iki saat, never «iki saatler»
        a = self._analysis(_w(1, "two", "NUM", "nummod", 2), _w(2, "hour", "NOUN", "root", 0, Number="Plur"))
        ws = self._words(("two", "iki"), ("hours", "saat"))
        G.apply("tr", ws, a)
        self.assertIsNone(ws[1].get("marker"))

    def test_en_fa_143_had_to_says_must_once(self):       # «باید باید برود»: the have is the form's
        a = self._analysis(_w(1, "he", "PRON", "nsubj", 2), _w(2, "have", "VERB", "root", 0, VerbForm="Fin", Tense="Past"),
                           _w(3, "to", "PART", "mark", 4), _w(4, "go", "VERB", "xcomp", 2, VerbForm="Inf"))
        ws = self._words(("he", "او"), ("had", "باید"), ("to", ""), ("go", "رفتن"))
        G.apply("fa", ws, a)
        self.assertEqual([w.get("marker") for w in ws], [None, "", "", "باید برود"])

    def test_en_fa_4_i_like_large_parties(self):
        a = self._analysis(_w(1, "I", "PRON", "nsubj", 2), _w(2, "like", "VERB", "root", 0, VerbForm="Fin",
                                                               Tense="Pres"),
                           _w(3, "large", "ADJ", "amod", 4), _w(4, "party", "NOUN", "obj", 2, Number="Plur"))
        ws = self._words(("I", "من"), ("like", "دوست داشتن"), ("large", "بزرگ"), ("parties", "مهمانی"))
        G.apply("fa", ws, a)
        self.assertEqual([w.get("marker") for w in ws], [None, "دوست دارم", None, "مهمانی" + Z + "ها"])

    def test_a_form_agree_wrote_and_a_language_not_applied_stay(self):
        a = self._analysis(_w(1, "he", "PRON", "nsubj", 2), _w(2, "do", "VERB", "root", 0, VerbForm="Fin",
                                                                Tense="Past"))
        ws = self._words(("he", "o"), ("did", "yapmak"))
        ws[1]["marker"] = "etti"
        G.apply("tr", ws, a)
        self.assertEqual(ws[1]["marker"], "etti")
        ws = self._words(("he", "il"), ("did", "faire"))
        self.assertEqual(G.apply("fr", ws, a), 0)
        self.assertNotIn("marker", ws[1])


class AgainstTheComputersDictionaries(unittest.TestCase):
    """The same chunks against dict/<code>.db as built on this computer: each rule's form is one the table holds."""

    def setUp(self):
        G._ENTRY_CACHE.clear()
        G._FORMS_CACHE.clear()
        G._FORMSET_CACHE.clear()
        p = mock.patch.object(lookup, "DICT_DIR", os.environ.get("PARSEH_FORMS_DICT") or installed.folder("dict"))
        p.start()
        self.addCleanup(p.stop)
        installed.needs_dictionaries(self, "fa", "tr")

    def test_turkish(self):
        for lemma, f, want in [("bırakmak", F("past", 3, "sg"), "bıraktı"), ("temin etmek", F("past", 3, "sg"),
                                                                             "temin etti"),
                               ("tutmak", F("past", 1, "sg", neg=True, modal="can"), "tutamadım"),
                               ("düşmek", F("past", 3, "sg", aspect="perf"), "düşmüştü"),
                               ("yazmak", F("past", 3, "sg", voice="pass"), "yazıldı"),
                               ("yapmak", F("pres", 3, "sg", mood="cond"), "yapardı")]:
            got = G.finite("tr", lemma, f)
            self.assertEqual((got.form, got.sure, got.source), (want, True, "rule+table"), lemma)
        for lemma, f, want in [("su", {"case": "gen"}, "suyun"), ("saat", {"case": "acc"}, "saati"),
                               ("kitap", {"case": "acc"}, "kitabı")]:
            got = G.noun("tr", lemma, f)
            self.assertEqual((got.form, got.sure), (want, True), lemma)

    def test_persian(self):
        for lemma, f, want in [("دوست داشتن", F("pres", 1, "sg"), "دوست دارم"),
                               ("رفتن", F("pres", 1, "sg"), "می" + Z + "روم"),
                               ("فریاد زدن", F("past", 3, "sg"), "فریاد زد")]:
            got = G.finite("fa", lemma, f)
            self.assertEqual((got.form, got.sure, got.source), (want, True, "rule+table"), lemma)




class FormedApart(_Dicts):
    """core, 12-24: apply's forms go to w["formed_marker"]; w["marker"] stays as agree left it, so the span rules,
    the claims and the share see the words unformed (tr: «Gatsby'nin evini aradım» lost «aradım» when apply's
    marker made the verb a grammar word)."""

    def setUp(self):
        super().setUp()
        k = mock.patch.object(G, "MARKER_KEY", "formed_marker")
        k.start()
        self.addCleanup(k.stop)

    def test_marker_as_agree_left_it(self):
        ws = [_w(1, "there", "PRON", "expl", 2), _w(2, "be", "VERB", "root", 0, Tense="Past", VerbForm="Fin",
              Mood="Ind", Number="Sing", Person="3"), _w(3, "man", "NOUN", "nsubj", 2, Number="Sing")]
        a = Apply._analysis(*ws)
        words = Apply._words(("There", ""), ("was", "olmak"), ("man", "adam"))
        for x, wd in zip(ws, words):
            wd["_ud"] = [[x.id]]
        words[0]["marker"] = words[1]["marker"] = ""             # as agree leaves them
        G.apply("tr", words, a)
        self.assertEqual([w.get("marker") for w in words], ["", "", None])          # agree's, untouched
        self.assertEqual(words[1].get("formed_marker"), "vardı")
        self.assertEqual(words[1]["formed"], {"existential": "past"})
        self.assertNotIn("formed_marker", words[2])                                  # a word apply left alone

    def test_old_key(self):
        with mock.patch.object(G, "MARKER_KEY", "marker"):
            ws = [_w(1, "there", "PRON", "expl", 2), _w(2, "be", "VERB", "root", 0, Tense="Past", VerbForm="Fin",
                  Mood="Ind", Number="Sing", Person="3"), _w(3, "man", "NOUN", "nsubj", 2, Number="Sing")]
            a = Apply._analysis(*ws)
            words = Apply._words(("There", ""), ("was", "olmak"), ("man", "adam"))
            for x, wd in zip(ws, words):
                wd["_ud"] = [[x.id]]
            G.apply("tr", words, a)
            self.assertEqual(words[1]["marker"], "vardı")
            self.assertNotIn("formed_marker", words[1])


class FormedDriven(unittest.TestCase):
    """The forms never take a line from the translation (core 12-24, the coordinator): driven through
    glossing.read_sentence (dictionary, analyzer, translator, sentence), each row's chunk line is the same with FORMS
    on as off, its source included.  Red at c530a466, where apply's marker made a formed verb or noun a grammar word
    that claimed nothing («Gatsby'nin evini aradım» -> «Gatsby'nin evini»).  Rows: the second fresh draw.  Needs the
    engine's seam, the dictionaries, the analyzer and a translator (the full set-up); the lexicon it fills is the test's
    own, or the lex-<gloss> folders of PARSEH_FORMS_DRIVE_LEX, whose cached translations it then reads and adds to."""
    ROWS = [
        [
                "tr",
                1,
                "I called Gatsby’s house a few minutes later, but the line was busy.",
                [
                        "I called Gatsby’s house",
                        "a few minutes later,",
                        "but the line",
                        "was busy."
                ],
                0
        ],
        [
                "tr",
                78,
                "The solitary traveller, haunter of lanes, disturber of ferns, and devastator of great hemlock plants, looking up, suddenly sees the giant figure at the end of the ride.",
                [
                        "The solitary traveller,",
                        "haunter of lanes,",
                        "disturber of ferns,",
                        "and devastator",
                        "of great hemlock plants,",
                        "looking up,",
                        "suddenly sees the giant figure",
                        "at the end",
                        "of the ride."
                ],
                4
        ],
        [
                "tr",
                90,
                "Dalloway would marry Clarissa.",
                [
                        "Dalloway would marry Clarissa."
                ],
                0
        ],
        [
                "tr",
                111,
                "I remember the old beer, the good Thames Valley beer that used to have a bit of taste in it because it was made out of chalky water.",
                [
                        "I remember the old beer,",
                        "the good",
                        "Thames Valley beer",
                        "that used to have",
                        "a bit of taste",
                        "in it",
                        "because it was made out",
                        "of chalky water."
                ],
                0
        ],
        [
                "fa",
                1,
                "I called Gatsby’s house a few minutes later, but the line was busy.",
                [
                        "I called Gatsby’s house",
                        "a few minutes later,",
                        "but the line",
                        "was busy."
                ],
                0
        ],
        [
                "es",
                9,
                "His movements—he was on foot all the time—were afterward traced to Port Roosevelt and then to Gad’s Hill, where he bought a sandwich that he didn’t eat, and a cup of coffee.",
                [
                        "His movements—he was",
                        "on foot",
                        "all the time—were afterward traced",
                        "to Port Roosevelt",
                        "and then",
                        "to Gad’s Hill,",
                        "where he bought a sandwich",
                        "that he didn’t eat,",
                        "and a cup of coffee."
                ],
                0
        ],
        [
                "de",
                9,
                "His movements—he was on foot all the time—were afterward traced to Port Roosevelt and then to Gad’s Hill, where he bought a sandwich that he didn’t eat, and a cup of coffee.",
                [
                        "His movements—he was",
                        "on foot",
                        "all the time—were afterward traced",
                        "to Port Roosevelt",
                        "and then",
                        "to Gad’s Hill,",
                        "where he bought a sandwich",
                        "that he didn’t eat,",
                        "and a cup of coffee."
                ],
                0
        ],
        [
                "fr",
                1,
                "I called Gatsby’s house a few minutes later, but the line was busy.",
                [
                        "I called Gatsby’s house",
                        "a few minutes later,",
                        "but the line",
                        "was busy."
                ],
                0
        ]
]

    def test_rows(self):
        lex = os.environ.get("PARSEH_FORMS_DRIVE_LEX")
        if not lex:
            installed.needs_installed(self, "analysis", "corpus", "mt")
            lex = tempfile.mkdtemp(prefix="forms-lex-")
            self.addCleanup(shutil.rmtree, lex, ignore_errors=True)
        import glossing
        import glosslexicon
        if not getattr(glossing, "FORMS_SEAM", False):
            self.skipTest("the engine has no forms seam")
        old, old_dir = G.FORMS, glosslexicon.LEXICON_DIR
        try:
            for g, row, s, chunks, me in self.ROWS:
                if g not in G.APPLY:
                    continue
                glosslexicon.LEXICON_DIR = os.path.join(lex, "lex-" + g)
                spans, p = [], 0
                for c in chunks:
                    a = s.index(c, p)
                    spans.append([a, a + len(c)])
                    p = a + len(c)
                got = []
                for v in (False, True):
                    G.FORMS = v
                    c = glossing.read_sentence("en", g, s, spans, levels=["dictionary", "analyzer", "translator",
                                                                          "sentence"])["chunks"][me]
                    got.append((c["en"], c["evidence"]["en"]["from"]))
                self.assertEqual(got[1], got[0], (g, row, chunks[me]))
        finally:
            G.FORMS, glosslexicon.LEXICON_DIR = old, old_dir

class DrivenThere(unittest.TestCase):
    """there is / was DRIVEN through glossing.read_sentence (the engine's own seam, core e78b6c51): with FORMS on,
    agree stands down and apply must say it (74685209 said «un félin dans le jardin.»).  Needs the engine's seam
    and the real dictionaries, and the English parse; skipped where any is missing."""
    WANT = {"fr": ("il y avait", "il y a", "il y avait"), "de": ("es gab", "es gibt", "es gab"),
            "tr": ("vardı", "var", "vardı"), "es": ("había", "hay", "había"), "fa": ("بود", "هست", "بود")}
    S = ("There was a cat in the garden.", "There is a man at the door.", "There were no letters for him.")

    def test_driven(self):
        try:
            import glossing
        except Exception as e:                      # noqa: BLE001
            self.skipTest("no engine: %s" % e)
        if not getattr(glossing, "FORMS_SEAM", False):
            self.skipTest("the engine has no forms seam")
        import lookup
        if not os.path.exists(os.path.join(lookup.DICT_DIR, "en.db")):
            self.skipTest("no dictionaries")
        import analyzer
        if not analyzer.available("en", syntax=True):     # there-is is read off the English parse (expl there)
            self.skipTest("no English parse: Settings → Linguistic analysis")
        old = G.FORMS
        G.FORMS = True
        try:
            for g, want in self.WANT.items():
                if g not in G.APPLY:
                    continue
                for s, w in zip(self.S, want):
                    line = glossing.read_sentence("en", g, s, levels=["dictionary", "analyzer"])["chunks"][0]["en"]
                    self.assertTrue(line.startswith(w + " "), (g, s, line))
        finally:
            G.FORMS = old

if __name__ == "__main__":
    unittest.main()
