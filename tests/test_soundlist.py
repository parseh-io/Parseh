# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.5, more Persian sounds (TODOs/PROMPT-a0.8.5-seven-line-persian-sounds.md, Part 1): a list of sounds
(lib/soundlist.py, KaamelDict for Persian) asked where nothing else gives a word a sound.

The list is made here from a few rows written as KaamelDict writes them (its symbols, its POS and likelihood columns);
the dictionary is test_words_line_ezafe's.  No test reads the network: a refused file is fetched from a file:// address."""
import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

import test_words_line_ezafe as T                              # noqa: E402  (its Dict sets up DICT_DIR and fa.db)
import languages                                               # noqa: E402
import lookup                                                  # noqa: E402
import soundlist                                               # noqa: E402
import wordgen                                                 # noqa: E402

ZW = "\u200c"
CSV = "\n".join([
    "grapheme,phoneme,nodiff,POS,prob",
    'ادوارد,"[(\'?\', \'e\', \'d\', \'v\', \'A\', \'r\', \'d\')]",False,[],[]',
    'اتومبیل,"[(\'?\', \'o\', \'t\', \'o\', \'m\', \'o\', \'b\', \'i\', \'l\')]",False,[],[]',
    'شیکاگو,"[(\'S\', \'i\', \'k\', \'A\', \'g\', \'o\')]",False,[],[]',
    'ده,"[(\'d\', \'a\', \'h\'), (\'d\', \'e\', \'h\')]",False,"[\'NUM\', \'NOUN\']","[10.0, 90.0]"',
    'قول,"[(\'q\', \'o\', \'u\', \'l\'), (\'q\', \'o\', \'l\')]",True,[],[]',
    'حیفا,"[(\'h\', \'a\', \'i\', \'f\', \'A\')]",False,[],[]',
    'متاسف,"[(\'m\', \'o\', \'t\', \'a\', \'?\', \'a\', \'s\', \'s\', \'e\', \'f\')]",False,[],[]',
    'خانه,"[(\'x\', \'A\', \'n\', \'e\', \'y\', \'e\')]",False,"[\'N,EZ\']",[]',
    'سال,"[(\'s\', \'A\', \'l\', \'l\')]",False,[],[]',
    'دهکده,"[(\'d\', \'e\', \'h\', \'k\', \'a\', \'d\', \'e\')]",False,[],[]',
    'سیلندر,"[(\'s\', \'i\', \'l\', \'a\', \'n\', \'d\'), (\'s\', \'i\', \'l\', \'a\', \'n\', \'d\', \'r\')]",False,[],[]',
    'تشعشع,"[(\'t\', \'a\', \'S\', \'a\', \'?\', \'S\', \'o\', \'?\')]",False,[],[]',
    'کاره,"[(\'k\', \'A\', \'r\', \'e\')]",False,[],[]',
    'کلی,"[(\'k\', \'o\', \'l\', \'l\', \'i\')]",False,[],[]',
    'کوین,"[(\'k\', \'e\', \'v\', \'i\', \'n\')]",False,[],[]',
    'فلفل قرمز,"[(\'f\', \'e\', \'l\', \'f\', \'e\', \'l\', \'q\', \'e\', \'r\', \'m\', \'e\', \'z\')]",False,[],[]',
]) + "\n"


class Listed(T.Dict):
    def setUp(self):
        super().setUp()
        self.x = soundlist.declared("fa.kaamel")[1]
        self.install(CSV)

    def install(self, text):
        with open(soundlist._download("fa.kaamel"), "w", encoding="utf-8") as fh:
            fh.write(text)
        soundlist.build("fa.kaamel", say=lambda *_: None)
        self.addCleanup(soundlist._CONNS.__dict__.clear)


class NotJoined(unittest.TestCase):
    """a0.8.7: KaamelDict writes چشم's two readings as one tuple (CeSmCaSm): the joined sound is left out."""

    def test_two_sounds_run_together(self):
        rows = [("چشم", 0, "češmčašm", "NOUN", 50.0, 0), ("چشم", 1, "čašm", "", None, 0), ("چشم", 2, "češm", "", None, 0),
                ("فوج‌فوج", 0, "fojfoj", "", None, 0), ("فوج‌فوج", 1, "foj", "", None, 0)]
        self.assertEqual([r[2] for r in soundlist._not_joined(rows)], ["čašm", "češm", "fojfoj", "foj"])

    def test_the_stored_form_is_rebuilt(self):
        self.assertGreaterEqual(soundlist.LIST_RULES, 2)


class Declared(unittest.TestCase):
    """A3: a kind, declared in the registry: Persian has a list, pinned and credited; no other language has one."""

    def test_persian_has_one_list_pinned(self):
        x = soundlist.declared("fa.kaamel")[1]
        self.assertEqual(x["name"], "KaamelDict")
        self.assertIn("/resolve/" + x["revision"] + "/", x["url"])
        self.assertEqual(len(x["sha256"]), 64)
        self.assertEqual(x["size"], 9519631)
        for k in ("by", "paper", "home", "licence", "said"):
            self.assertTrue(x["credit"].get(k), k)
        self.assertEqual(soundlist.languages_with(), ["fa"])

    def test_notation(self):
        """B2: the source's symbols into Parseh's, and its habits settled (ou → ow, ai → ay), a glottal stop at the
        start of a word left out and kept inside one."""
        x = soundlist.declared("fa")[1]
        rows = {w: [r[2] for r in rows] for w, rows in _by_word(soundlist.rows_of(CSV, x)).items()}
        self.assertEqual(rows["ادوارد"], ["edvārd"])
        self.assertEqual(rows["شیکاگو"], ["šikāgo"])
        self.assertEqual(rows["قول"], ["qowl", "qol"])
        self.assertEqual(rows["حیفا"], ["hayfā"])
        self.assertEqual(rows["متاسف"], ["mota'assef"])
        self.assertNotIn("خانه", rows)                                 # B3: "N,EZ" carries its ezafe: never the plain sound


def _by_word(rows):
    out = {}
    for r in rows:
        out.setdefault(r[0], []).append(r)
    return out


class Fetch(T.Dict):
    """A2: a file that is not the one pinned is refused, and nothing is installed."""

    def test_refused(self):
        src = os.path.join(self.tmp, "other.csv")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(CSV)
        x = soundlist.declared("fa.kaamel")[1]
        with mock.patch.dict(x, {"url": "file://" + src, "size": os.path.getsize(src)}):
            with self.assertRaises(SystemExit) as e:
                soundlist.build("fa.kaamel", say=lambda *_: None)
        self.assertIn("not the file Parseh knows", str(e.exception))
        self.assertFalse(soundlist.installed("fa.kaamel"))
        self.assertFalse(soundlist.about("fa.kaamel")["have"])
        self.assertIsNone(soundlist.listed("fa", "ادوارد"))


class Reading(Listed):
    def test_one_sound_is_no_guess(self):
        got = soundlist.listed("fa", "ادوارد")
        self.assertEqual((got["sound"], got["alts"], got["several"]), ("edvārd", [], False))
        self.assertEqual(got["source"], {"key": "kaamel", "name": "KaamelDict"})

    def test_several_in_the_source_order(self):
        """B3: the first sound, not the likelihood column (KaamelDict's misplaces it: soundlist._ordered)."""
        got = soundlist.listed("fa", "ده")
        self.assertEqual(got["sound"], "dah")
        self.assertEqual([a["sound"] for a in got["alts"]], ["deh"])
        self.assertTrue(got["several"])
        self.assertEqual(soundlist.listed("fa", "ده", upos="NOUN")["sound"], "deh")     # a parse's part of speech

    def test_one_word_said_two_ways_is_no_guess(self):
        got = soundlist.listed("fa", "قول")
        self.assertEqual((got["sound"], got["several"]), ("qowl", False))

    def test_through_an_ending(self):
        """B1: the stems and endings the look-up reads (ها with and without its joiner)."""
        self.assertEqual(soundlist.listed("fa", "اتومبیل" + ZW + "ها")["sound"], "otomobilhā")
        self.assertEqual(soundlist.listed("fa", "اتومبیل" + ZW + "ها")["stem"], "اتومبیل")

    def test_a_stem_of_several_sounds(self):
        """The 150 words read: سیلندرهایی took the stem's first sound alone (siland, a fault of the file) with no other
        offered and no guess; every sound of the stem goes through, so the line marks it and offers silandr."""
        got = soundlist.listed("fa", "سیلندرها")
        self.assertEqual(got["stem"], "سیلندر")
        self.assertEqual([got["sound"]] + [a["sound"] for a in got["alts"]], ["silandhā", "silandrhā"])
        self.assertTrue(got["several"])

    def test_not_through_at(self):
        """The table's ات is the possessive -at; written onto a stem it is the plural -āt the table lacks."""
        self.assertIsNone(soundlist.listed("fa", "تشعشعات"))

    def test_never_two_words(self):
        self.assertIsNone(soundlist.listed("fa", "فلفل قرمز"))
        self.assertIsNone(soundlist.listed("fa", "ده نفر"))


class Seam(Listed):
    """B: the look-up carries the list's answer on a word no hit says, never over the dictionary's."""

    def words(self, text):
        return {w["word"].strip(".,"): w for w in lookup.look_up("fa", text)["words"]}

    def test_a_word_the_dictionary_lacks(self):
        w = self.words("ادوارد سال")["ادوارد"]
        self.assertEqual(w["hits"], [])
        self.assertEqual(w["listed"]["sound"], "edvārd")

    def test_never_over_the_dictionary(self):
        self.assertNotIn("listed", self.words("ادوارد سال")["سال"])          # the list's sāll is not asked

    def test_nothing_without_the_list(self):
        soundlist.remove("fa.kaamel")
        self.assertNotIn("listed", self.words("ادوارد سال")["ادوارد"])


class Places(Listed):
    """The places a word's sound is shown, each saying whose a list's sound is (the reading of a card, the Words list,
    a tapped word's cloud, the prompt's context is llm.js's: tests/sound_list_pages.mjs drives the pages)."""

    def test_a_cards_reading(self):
        r = wordgen.reading_of("fa", "ادوارد")
        self.assertEqual((r.get("translit"), r.get("from")), ("edvārd", "KaamelDict"))
        self.assertNotIn("from", wordgen.reading_of("fa", "سال"))           # the dictionary's: no mark

    def test_the_words_lists_sound_column(self):
        import wordstore
        wordstore._SOUNDS.clear(); wordstore._SOUND_FROM.clear()
        self.assertEqual(wordstore._sound("fa", "ادوارد"), "edvārd")
        self.assertEqual(wordstore._SOUND_FROM.get((languages.get_or_default("fa").key, "ادوارد")), "KaamelDict")

    def test_a_tapped_word_the_dictionary_lacks(self):
        import wordspage
        d = wordspage.look_word("fa", "en", "ادوارد")
        self.assertEqual(d["state"], "none")
        self.assertEqual((d["listed"]["sound"], d["listed"]["from"]), ("edvārd", "KaamelDict"))
        d = wordspage.look_word("fa", "en", "سال")
        self.assertNotIn("listed", d)


class Line(Listed):
    """C1, C3: the line reads the list's words; one sound is no guess and says whose it is; several is a guess."""

    def setUp(self):
        super().setUp()
        # the list's order, not the parse: the installed analyzer is pinned off (the release's full run, 12-25: with
        # UDPipe the line rightly takes the parse's ezafe between two nouns, sāl-e sālhā, otomobilhā-ye sāl, a guess)
        q = mock.patch("analyzer.available", return_value=False)
        q.start()
        self.addCleanup(q.stop)

    def test_read_and_credited(self):
        ws = self.words("حیفا در اتومبیل است.")
        self.assertEqual(ws["حیفا"]["t"], "hayfā")
        self.assertEqual(ws["حیفا"]["from"], "KaamelDict")
        self.assertNotIn("guess", ws["حیفا"])

    def test_several_is_a_guess(self):
        w = self.words("ده سال")["ده"]
        self.assertEqual(w["t"], "dah")
        self.assertEqual(w["guess"], wordgen.GUESS_SEVERAL)
        self.assertIn("deh", [a["sound"] for a in w["alts"]])

    def test_counted_as_read(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        self.assertEqual(wordgen.line_gaps("fa", "حیفا در اتومبیل")[0], [])
        self.assertEqual(wordgen.line_gaps("fa", "حیفا در اتومبیل", listed=wordgen.NO_LIST)[0], [(0, 4), (8, 15)])

    def test_order_dictionary_rules_then_the_list(self):
        """The order: the dictionary (سال sāl, not the list's sāll), the rules (the table of affix sounds through the
        dictionary: سال‌ها), the hand list of names (ادوارد, the Arabic lane's: the list's edvārd is not asked), then
        the list (حیفا)."""
        ws = self.words("سال سال" + ZW + "ها ادوارد حیفا")
        self.assertEqual(ws["سال"]["t"], "sāl")
        self.assertNotIn("from", ws["سال"])
        self.assertEqual(ws["سال" + ZW + "ها"]["t"], "sālhā")
        self.assertNotIn("from", ws["سال" + ZW + "ها"])
        self.assertEqual(ws["ادوارد"]["t"], "edvārd")
        self.assertNotIn("from", ws["ادوارد"])
        self.assertEqual(ws["حیفا"]["from"], "KaamelDict")

    def test_the_list_before_the_name_guess(self):
        """The order's end: a name the list holds takes the list's sound, no guess, though the other side writes it
        (Haifa would make the name guess); a name it does not hold is the name guess (هرمیون: Hermione)."""
        said = wordgen.sentence_reading("fa", "حیفا و هرمیون", other="Haifa and Hermione")
        ws = [w for w in said["translit_words"] if not w.get("p")]
        self.assertEqual((ws[0]["t"], ws[0].get("from"), ws[0].get("guess")), ("hayfā", "KaamelDict", None))
        self.assertNotEqual(ws[2].get("from"), "KaamelDict")
        self.assertTrue(ws[2].get("guess"))                                # the name guess, its own mark

    def test_the_vowels_decide_against_the_name(self):
        """The list's word as written against a name of the other side (a reader's 150 words: the list wrong 36 in 57
        where its vowels disagree with the name's, 20 in 93 where they agree). کلی kolli ("general") for Kelly: the
        vowels cannot be Kelly's, the name guess keli wins, kolli in alts, a guess. کوین kevin for Kevin: they can,
        the list's kevin stays, the name's kvin in alts, a guess all the same (the two differ)."""
        said = wordgen.sentence_reading("fa", "کلی و کوین", other="Kelly and Kevin")
        ws = [w for w in said["translit_words"] if not w.get("p")]
        self.assertEqual((ws[0]["t"], bool(ws[0].get("guess"))), ("keli", True))
        self.assertIn("kolli", [a["sound"] for a in ws[0].get("alts") or ()])
        self.assertEqual((ws[2]["t"], ws[2].get("from"), bool(ws[2].get("guess"))), ("kevin", "KaamelDict", True))
        self.assertIn("kvin", [a["sound"] for a in ws[2].get("alts") or ()])
        said = wordgen.sentence_reading("fa", "کلی و کوین", other="Nobody here")   # no name: the list's, no guess
        ws = [w for w in said["translit_words"] if not w.get("p")]
        self.assertEqual((ws[0]["t"], ws[0].get("guess")), ("kolli", None))

    def test_with_an_ending_is_a_guess(self):
        """A sound made of the list's word and an ending is a guess, even with one sound; as written it is none."""
        w = self.words("اتومبیل" + ZW + "ها سال")["اتومبیل" + ZW + "ها"]
        self.assertEqual((w["t"], w["from"], w["guess"]), ("otomobilhā", "KaamelDict", wordgen.GUESS_LIST_STEM))


    def test_the_ezafe_glide_before_the_list(self):
        """The rules come before the list, the line's ezafe glide too (a word ending in های read as its glide where
        the line leaves it a gap): on his pack the list read نامهای as nāme-i over the line's nām-hā-ye."""
        w = self.words("کارهای خوب")["کارهای"]                     # the list holds کاره kāre: کاره + ای kāre-i
        self.assertNotIn("from", w)
        self.assertTrue(w["t"].startswith("kār") and w["t"].endswith("-ye"), w)        # the glide: kārhā-ye

    def test_with_an_ending_gives_way_to_the_name_guess(self):
        """The coordinator's order: the list's word as written, the name guess, the list's word with an ending. A name
        of the other side whose consonants agree with the whole word wins over the stem reading, which goes to alts;
        the list's word as written still beats the name guess (test_the_list_before_the_name_guess, حیفا)."""
        w = "اتومبیل" + ZW + "ها"
        said = wordgen.sentence_reading("fa", w + " سال", other="Otomobilha is a year")
        ws = [x for x in said["translit_words"] if not x.get("p")]
        import wordnames
        self.assertEqual(ws[0].get("guess"), wordnames.GUESS_NAME)
        self.assertNotEqual(ws[0]["t"], "otomobilhā")
        self.assertIn("otomobilhā", [a["sound"] for a in ws[0].get("alts") or ()])
        said = wordgen.sentence_reading("fa", w + " سال", other="Nothing alike here")
        ws = [x for x in said["translit_words"] if not x.get("p")]
        self.assertEqual((ws[0]["t"], ws[0].get("guess")), ("otomobilhā", wordgen.GUESS_LIST_STEM))


class Pack(Listed):
    """C2: what the list said at the build is the pack's, so every device draws the same line."""

    def pack(self, rows):
        p = os.path.join(self.tmp, "p.db")
        c = sqlite3.connect(p)
        c.execute("CREATE TABLE listed (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL, "
                  "sound TEXT NOT NULL, alts TEXT NOT NULL DEFAULT '[]', several INTEGER NOT NULL DEFAULT 0, "
                  "source TEXT NOT NULL DEFAULT '', name TEXT NOT NULL DEFAULT '', stem TEXT NOT NULL DEFAULT '')")
        c.executemany("INSERT INTO listed VALUES (?,?,?,?,?,?,?,?,?)", rows)
        c.commit()
        return c

    def test_the_pack_without_the_list_here(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        text = "حیفا در اتومبیل"
        c = self.pack([(wordgen.sentence_hash(text), 0, 4, "hayfā", "[]", 0, "kaamel", "KaamelDict", "")])
        soundlist.remove("fa.kaamel")
        said = wordgen.sentence_reading("fa", text, None, None, None, listed=wordgen.pack_listed(c, text))
        self.assertEqual(said["translit"], "hayfā dar …")
        self.assertEqual(said["translit_words"][0].get("from"), "KaamelDict")
        self.assertNotIn("guess", said["translit_words"][0])            # held as written, one sound: no guess

    def test_the_pack_keeps_the_stem_guess(self):
        text = "حیفا در اتومبیل"
        c = self.pack([(wordgen.sentence_hash(text), 0, 4, "hayfā", "[]", 0, "kaamel", "KaamelDict", ""),
                       (wordgen.sentence_hash(text), 8, 7, "otomobil", "[]", 0, "kaamel", "KaamelDict", "اتوم")])
        soundlist.remove("fa.kaamel")
        said = wordgen.sentence_reading("fa", text, None, None, None, listed=wordgen.pack_listed(c, text))
        self.assertEqual(said["translit_words"][-1].get("guess"), wordgen.GUESS_LIST_STEM)

    def test_a_pack_that_read_nothing_asks_no_list_here(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        text = "حیفا در اتومبیل"
        c = self.pack([])
        said = wordgen.sentence_reading("fa", text, None, None, None, listed=wordgen.pack_listed(c, text))
        self.assertEqual(said["translit"], "")                           # two words in three unknown: no line
        self.assertIsNone(wordgen.pack_listed(sqlite3.connect(":memory:"), text))   # an older pack: asks this one's


class BuildCount(Listed):
    """The integration (a0.8.5): the builder's count of unread words (meta `line_words`) and the pair page's count of
    sentences with a gap (wordjobs._unread, the `reading` rows with no sound) agree with the card: a word the list
    read at the build is in `listed`, never a gap row too."""

    def test_the_page_counts_what_the_card_shows(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        import types
        import wordjobs
        import wordpack
        c = sqlite3.connect(":memory:")
        c.executescript(wordpack.SCHEMA)
        for i, (src, dst) in enumerate((("حیفا در اتومبیل", "Haifa in a car"),       # both read by the list
                                        ("در زرتشتیان", "among Zoroastrians"))):      # a gap nothing reads
            cols = [r[1] for r in c.execute("PRAGMA table_info(sent)")]
            row = {k: "" for k in cols}
            row.update(id=i + 1, key="در", src=src, dst=dst, at=0, len=2, form="در", origin="{}", source=1, level=1,
                       words=len(src.split()), whole=1, trans="in")
            c.execute("INSERT INTO sent (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))),
                      [row[k] if row[k] != "" or k in ("src", "dst") else 0 for k in cols])
        b = types.SimpleNamespace(L=languages.get_or_default("fa"), out=c, has={}, rule_counts={}, say=lambda *_: None,
                                  download=types.SimpleNamespace(check=lambda *_: None), cancel=None)
        wordpack._Builder.readings(b)
        lw = json.loads(c.execute("SELECT value FROM meta WHERE key = 'line_words'").fetchone()[0])
        self.assertEqual(lw["gaps"], 1)                                      # زرتشتیان alone
        self.assertEqual(c.execute("SELECT COUNT(*) FROM listed").fetchone()[0], 2)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM reading WHERE sound = ''").fetchone()[0], lw["gaps"])
        self.assertEqual(wordjobs._unread(c, "fa")["lines"], 1)             # one sentence keeps a gap, as the card

    def test_the_list_over_the_dictionarys_first_is_kept(self):
        """A word the line read by the dictionary's first sound, where the list says which of its own: the build keeps
        the list's in `listed`, so a card from the pack reads it on every device (list_over_first)."""
        import types
        from unittest import mock
        import wordpack
        c = sqlite3.connect(":memory:")
        c.executescript(wordpack.SCHEMA)
        cols = [r[1] for r in c.execute("PRAGMA table_info(sent)")]
        row = {k: "" for k in cols}
        row.update(id=1, key="خود", src="راز خودتان", dst="your secret", at=4, len=6, form="خودتان", origin="{}",
                   source=1, level=1, words=2, whole=1, trans="self")
        c.execute("INSERT INTO sent (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))),
                  [row[k] if row[k] != "" or k in ("src", "dst") else 0 for k in cols])

        def gaps(code, text, other=None, listed=None, firsts=None):
            firsts.append((4, 10, {"xodetān", "xudatān"}))
            return [], 2
        said = {"sound": "xodetān", "alts": [], "several": False, "stem": "", "source": {"key": "kaamel", "name": "KaamelDict"}}
        b = types.SimpleNamespace(L=languages.get_or_default("fa"), out=c, has={}, rule_counts={}, say=lambda *_: None,
                                  download=types.SimpleNamespace(check=lambda *_: None), cancel=None)
        with mock.patch.object(wordgen, "line_gaps", gaps), mock.patch.object(wordgen, "list_sound", lambda *a, **k: dict(said)):
            wordpack._Builder.readings(b)
        self.assertEqual(c.execute("SELECT at, len, sound FROM listed").fetchall(), [(4, 6, "xodetān")])
        self.assertEqual(c.execute("SELECT COUNT(*) FROM reading").fetchone()[0], 0)      # no gap: it was read

class Room(T.Dict):
    def test_the_room_asked_for_is_what_the_build_reaches(self):
        """The download stays until the new file is whole, and the VACUUM writes that file twice: 33.7 MB were reached on a
        device where the plan said 22.0 (a0.8.11)."""
        p = soundlist.plan("fa.kaamel")
        self.assertEqual(p["disk_peak"], p["download"] + 2 * p["kept"])
        self.assertGreaterEqual(p["disk_peak"], 33700000)


if __name__ == "__main__":
    unittest.main()
