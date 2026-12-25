# SPDX-License-Identifier: GPL-3.0-or-later
"""A pair without English, helped by English (a0.8.4, TODOs/PROMPT-a0.8.4-words-alignment-and-compounds.md B, C and E;
docs/words.md "A pair without English: English's material", "Which word went where", "The pack checks itself").

    python3 -m unittest tests.test_words_bridge

A Persian-Italian pack built by the real builder from fixtures in a temporary tree: a fa-it corpus of a few direct pairs
and pivoted pairs through English, the fa-en and en-it corpora (Tatoeba's numbers shared with fa-it's), Persian's
dictionary (glossed in English) and English's with its translation tables naming Persian and Italian words.  The
owner's screenshot sentence is in it, with سفارش's other sentences all saying "non", as in his pack.

- B: the screenshot's direct pair is aligned through the English sentence Tatoeba's numbers find, a pivoted pair
  through its own English middle sentence, and a pair with no English by the pair's own model, seeded through English;
  the pivots count with the direct pairs against ALIGN_MIN_PAIRS.
- C: the senses come from English's tables (سفارش ordine, دادن dare, سفارش دادن ordinare, آماده pronto).
- E: no meaning is one of Italian's function words ("non"); a help's meaning is the one its sentence gives.
- the pack says what it had (meta `bridge`) and measures itself (meta `check`).

Each test failed on main before the change (2cb0b6c2): the raw lines are in the hand-over.
"""
import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import Tree, make_corpus, make_dict         # noqa: E402
import corpus                                                  # noqa: E402
import lookup                                                  # noqa: E402
import wordpack                                                # noqa: E402
import wordsense                                               # noqa: E402

PARSEH_TIER = "full"   # PROVISIONAL (the coordinator, 2026-12-25): past the gate's minutes, at the runner's 900 s
                       # under load ~30 while every test passed; the quiet run's time confirms or returns it

# (Persian, English, Italian) of the nouns, and the verbs of the templates: (Persian, Persian negated, English,
# English negated, Italian, Italian negated)
NOUNS = [("کتاب", "book", "libro"), ("غذا", "food", "cibo"), ("قهوه", "coffee", "caffè"),
         ("نامه", "letter", "lettera"), ("آب", "water", "acqua"), ("پول", "money", "denaro")]
VERBS = [("سفارش دادم", "سفارش ندادم", "ordered", "did not order", "ho ordinato", "non ho ordinato"),
         ("دادم", "ندادم", "gave", "did not give", "ho dato", "non ho dato"),
         ("خواستم", "نخواستم", "wanted", "did not want", "ho voluto", "non ho voluto")]
SCREENSHOT = ("آن چیزی نیست که من سفارش دادم.", "Questo non è quello che ho ordinato.")
SCREENSHOT_EN = "That is not what I ordered."
PIVOT = ("برای سفارش دادن هنوز آماده نیستیم.", "Non siamo ancora pronti per ordinare.",
         "We are not ready to order yet.")
NO_ENGLISH = ("من قهوه را امروز سفارش ندادم.", "Non ho ordinato il caffè oggi.")
# E: a word every sentence of which says "non", in a corpus where "non" is rarer (as سفارش in the owner's pack):
# its corpus meaning was "non"
TICKET = ("بلیط", "biglietto")
DENIED = [("من بلیط را امروز %s." % fa, "Oggi %s %s." % (it, said))
          for fa, it, said in (("سفارش ندادم", "non ho ordinato", "il biglietto"), ("ندادم", "non ho dato", "il ticket"),
                               ("نخواستم", "non ho voluto", "il tagliando"),
                               ("نخریدم", "non ho comprato", "il titolo di viaggio"),
                               ("نیاوردم", "non ho portato", "la tessera"), ("ندیدم", "non ho visto", "il buono"))]
SEEN = [("من %s را دیروز دیدم." % fa, "Ieri ho visto il %s." % it) for fa, _en, it in NOUNS] + \
       [("تو %s را دیروز خریدی." % fa, "Ieri hai comprato il %s." % it) for fa, _en, it in NOUNS] + \
       [("ما %s را فردا می‌بینیم." % fa, "Domani vediamo il %s." % it) for fa, _en, it in NOUNS] + \
       [("او %s را فردا می‌خرد." % fa, "Domani compra il %s." % it) for fa, _en, it in NOUNS] + \
       [("او %s را دیروز آورد." % fa, "Ieri ha portato il %s." % it) for fa, _en, it in NOUNS] + \
       [("شما %s را فردا می‌آورید." % fa, "Domani portate il %s." % it) for fa, _en, it in NOUNS]

# (b): a modal with its subjunctive, as نمی‌توانم … بدهم in the owner's pack: the alignment alone gives دادن "posso"
CANNOT = [("من نمی‌توانم %s را به تو بدهم." % fa, "Non posso darti il %s." % it) for fa, _en, it in NOUNS]


def templates():
    """[(fa, en, it)] of every noun with every verb, said and denied: 'من کتاب را سفارش دادم.' 'I ordered the book.'
    'Ho ordinato il libro.'"""
    out = []
    for fa, en, it in NOUNS:
        for v in VERBS:
            out.append(("من %s را امروز %s." % (fa, v[0]), "I %s the %s today." % (v[2], en),
                        "Oggi %s il %s." % (v[4], it)))
            out.append(("من %s را امروز %s." % (fa, v[1]), "I %s the %s today." % (v[3], en),
                        "Oggi %s il %s." % (v[5], it)))
    return out


FA_DICT = [(1, "سفارش", "noun", "order, request", []),
           (2, "دادن", "verb", "to give", ["دادم", "داد", "ندادم", "نداد", "دادیم", "بدهم"]),
           (3, "سفارش دادن", "verb", "to order", ["سفارش دادم", "سفارش داد", "سفارش ندادم", "سفارش نداد"]),
           (4, "خواستن", "verb", "to want", ["خواستم", "نخواستم"]),
           (5, "من", "pron", "I", []), (6, "را", "postp", "(marks the direct object)", []),
           (7, "امروز", "adv", "today", []), (8, "آن", "pron", "that", []), (9, "چیزی", "pron", "something", []),
           (10, "نیست", "verb", "is not", ["نیستیم"]), (11, "که", "conj", "that, which", []),
           (12, "برای", "prep", "for", []), (13, "هنوز", "adv", "still, yet", []), (14, "آماده", "adj", "ready", [])]
FA_DICT += [(20 + i, fa, "noun", en, []) for i, (fa, en, _it) in enumerate(NOUNS)]
FA_DICT.append((30, TICKET[0], "noun", "ticket", []))

# English's entries and their translation tables: (entry id, headword, pos, sense, [(lang, word)])
EN_TABLES = [(1, "order", "verb", "to request some product or service", [("fa", "سفارش دادن"), ("it", "ordinare")]),
             (2, "order", "noun", "a request for goods", [("fa", "سفارش"), ("it", "ordine"), ("it", "ordinazione")]),
             (3, "give", "verb", "to transfer the possession of something", [("fa", "دادن"), ("it", "dare")]),
             (4, "ready", "adj", "prepared for immediate action", [("fa", "آماده"), ("it", "pronto")]),
             (5, "something", "pron", "an unspecified object", [("fa", "چیزی"), ("it", "qualcosa")]),
             (6, "want", "verb", "to wish for", [("fa", "خواستن"), ("it", "volere")])]
EN_TABLES.append((30, "ticket", "noun", "a pass for travel or entry", [("fa", TICKET[0]), ("it", TICKET[1])]))
EN_TABLES += [(10 + i, en, "noun", "a " + en, [("fa", fa), ("it", it)]) for i, (fa, en, it) in enumerate(NOUNS)]


class Bridged(Tree):
    def material(self, english=True):
        """The fixture tree: fa-it, and (english) fa-en, en-it and English's dictionary with its tables."""
        tpl = templates()
        # fa-it: numbers 1000+ (Persian) and 5000+ (Italian); the first ten templates are direct pairs whose English is
        # found by number, the next ten pivots through English, the screenshot a direct pair found by number, and one
        # direct pair with no English anywhere
        direct = [(fa, it, 1000 + i, 5000 + i, "ann", "bob") for i, (fa, _en, it) in enumerate(tpl[:10])]
        direct.append(SCREENSHOT + (730816, 835407, "ann", "bob"))
        direct.append(NO_ENGLISH + (999, 9999, "ann", "bob"))
        direct += [(fa, it, 7000 + i, 8000 + i, "ann", "bob") for i, (fa, it) in enumerate(DENIED + SEEN + CANNOT)]
        pivots = [(fa, it, 2000 + i, 6000 + i, "eng", en, 3000 + i, 1) for i, (fa, en, it) in enumerate(tpl[10:20])]
        pivots.append((PIVOT[0], PIVOT[1], 2100, 6100, "eng", PIVOT[2], 3100, 1))
        make_corpus(corpus.path_for("fa", "it"), "fa", direct, numbers=True, pivots=pivots)
        self.dictionary("fa", FA_DICT)
        if not english:
            return
        fe = [(fa, en, 1000 + i, 4000 + i, "ann", "carla") for i, (fa, en, _it) in enumerate(tpl)]
        fe.append((SCREENSHOT[0], SCREENSHOT_EN, 730816, 4999, "ann", "carla"))
        make_corpus(corpus.path_for("fa", "en"), "fa", fe, numbers=True)
        ei = [(en, it, 4000 + i, 5000 + i, "carla", "bob") for i, (_fa, en, it) in enumerate(tpl)]
        ei.append((SCREENSHOT_EN, SCREENSHOT[1], 4999, 835407, "carla", "bob"))
        ei.append((PIVOT[2], PIVOT[1], 4998, 6100, "carla", "bob"))
        # English's own corpus says "to order" more often than the pair does (en-it: 726,668 pairs)
        ei += [("I want to order the %s." % en, "Voglio ordinare il %s." % it, 4500 + i, 5500 + i, "carla", "bob")
               for i, (_fa, en, it) in enumerate(NOUNS)]
        # ... and is larger than the pair: Italian's function words are counted there (E1)
        said = [("The %s is not here." % en, "Il %s non è qui." % it) for _fa, en, it in NOUNS] + \
               [("The %s is not new." % en, "Il %s non è nuovo." % it) for _fa, en, it in NOUNS] + \
               [("I do not see the %s." % en, "Non vedo il %s." % it) for _fa, en, it in NOUNS] + \
               [("We do not have the %s." % en, "Non abbiamo il %s." % it) for _fa, en, it in NOUNS] + \
               [("The %s is here." % en, "Il %s è qui." % it) for _fa, en, it in NOUNS] + \
               [("The %s is new." % en, "Il %s è nuovo." % it) for _fa, en, it in NOUNS]
        said += [("They are ready.", "Sono pronti."), ("Are you ready?", "Siete pronti?"),
                 ("The boys are ready.", "I ragazzi sono pronti."), ("We are here.", "Siamo qui."),
                 ("We are at home.", "Siamo a casa."), ("Not yet.", "Non ancora."), ("He is still here.", "È ancora qui."),
                 ("This is for you.", "Questo è per te."), ("A gift for my mother.", "Un regalo per mia madre.")]
        ei += [(en, it, 4600 + i, 5600 + i, "carla", "bob") for i, (en, it) in enumerate(said)]
        make_corpus(corpus.path_for("en", "it"), "en", ei, numbers=True)
        make_dict(lookup.path_for("en"), [(e, h, p, s, []) for e, h, p, s, _t in EN_TABLES])
        c = sqlite3.connect(lookup.path_for("en"))
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?,?,?,?,?,?,?)",
                      [(e, 0, 0, s, lang, word, lookup._fold(word, lookup.languages.get_or_default(lang)))
                       for e, _h, _p, s, t in EN_TABLES for lang, word in t])
        c.commit()
        c.close()

    def builder(self, english=True):
        """The fixture built by a builder kept for its models (a small corpus: the thresholds cut to it)."""
        self.material(english)
        b = wordpack._Builder("fa", "it", lambda *_a: None, None, None)
        b.missing = {} if english else {"sentences:fa-en": "no network", "sentences:en-it": "no network",
                                        "dictionary:en": "no network"}
        for p in (mock.patch.object(wordpack, "ALIGN_MIN_PAIRS", 8), mock.patch.object(wordpack, "ALIGN_MIN_FREE_MB", 0),
                  mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False),
                  mock.patch.object(wordsense, "FUNCTION_WORDS", 5)):
            p.start()
            self.addCleanup(p.stop)
        b.run(wordpack.path_for("fa", "it"))
        c = wordpack.open("fa", "it")
        self.addCleanup(c.close)
        return b, c

    def linked(self, b, src, dst, en, word):
        """The Italian words the builder's alignment links to `word` (a key) in this pair."""
        toks = b.sent_toks(src)
        got = b.align_sentence(toks, dst, en, b.cpd_finds(toks))
        self.assertIsNotNone(got, (src, dst, en))
        keys, dt, links = got
        return sorted({dt[j][0] for i, j in links if keys[i] == word})

    # -- B ------------------------------------------------------------------------------------------------------
    def test_b_a_direct_pair_through_the_english_sentence_found_by_number(self):
        b, c = self.builder()
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has.get("aligned_through"), "en", has)
        self.assertGreater(has["aligned"], 0, has)
        # the pivots trained the pair's model too: 12 direct pairs and 11 pivoted ones
        self.assertEqual(has.get("aligned_pivots"), 11, has)
        self.assertEqual(b.english_of({"ref": "tatoeba:730816-835407"}), SCREENSHOT_EN)
        self.assertEqual(self.linked(b, SCREENSHOT[0], SCREENSHOT[1], SCREENSHOT_EN, "سفارش دادن"), ["ordinato"])

    def test_b_a_pivoted_pair_through_its_middle_sentence(self):
        b, c = self.builder()
        self.assertEqual(self.linked(b, PIVOT[0], PIVOT[1], PIVOT[2], "سفارش دادن"), ["ordinare"])
        self.assertEqual(self.linked(b, PIVOT[0], PIVOT[1], PIVOT[2], "آماده"), ["pronti"])

    def test_b_a_pair_with_no_english_by_the_pairs_own_model_seeded_through_english(self):
        b, c = self.builder()
        self.assertIsNone(b.english_of({"ref": "tatoeba:999-9999"}))
        self.assertIsNotNone(b.model)
        self.assertGreater(json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"]).get("bridge_seeded", 0), 0)
        self.assertEqual(self.linked(b, NO_ENGLISH[0], NO_ENGLISH[1], None, "قهوه"), ["caffè"])

    # -- C ------------------------------------------------------------------------------------------------------
    def test_c_the_senses_come_from_englishs_tables(self):
        _b, c = self.builder()
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has["translation_tables"], "bridged", has)
        self.assertEqual(has["senses_by"], "tables+corpus", has)

        def meanings(key):
            g = c.execute("SELECT gloss FROM word WHERE key = ?", (key,)).fetchone()
            return ([g[0]] if g and g[0] else []) + [r[0] for r in c.execute(
                "SELECT shown FROM trans WHERE key = ? AND dict_sense >= 0 ORDER BY n DESC", (key,))]
        self.assertTrue({"ordine", "ordinazione"} & set(", ".join(meanings("سفارش")).split(", ")), meanings("سفارش"))
        self.assertIn("dare", ", ".join(meanings("دادن")), meanings("دادن"))
        self.assertIn("ordinare", ", ".join(meanings("سفارش دادن")), meanings("سفارش دادن"))
        self.assertIn("pronto", ", ".join(meanings("آماده")), meanings("آماده"))

    # -- C2 for a pair without English (the coordinator's follow-up b): fa-it's دادن had "posso" from نمی‌توانم …
    # بدهم, 23 sentences; where English's tables or a dictionary name senses, one only the alignment gave is none
    def test_a_meaning_only_the_alignment_gave_is_no_sense_where_tables_name_some(self):
        b, c = self.builder()
        trans = lambda k: [t for (t,) in c.execute("SELECT trans FROM trans WHERE key = ?", (k,))]
        # Non posso darti il libro: the alignment alone gave دادن "darti", which no table names (dare is named)
        self.assertNotIn("darti", trans("دادن"))
        self.assertIn(("دادن", "darti"), getattr(b, "unnamed_dropped", []))
        # a form of a named sense stays: سفارش دادن "ordinato" (ordinare)
        self.assertIn("ordinato", trans("سفارش دادن"))
        chk = json.loads(dict(c.execute("SELECT key, value FROM meta"))["check"])
        self.assertEqual(chk["unnamed"], len(b.unnamed_dropped), chk)
        self.assertTrue(wordpack.RULE_BRIDGED_NAMED_ONLY)

    # -- E ------------------------------------------------------------------------------------------------------
    def test_e_no_meaning_is_an_italian_function_word(self):
        b, c = self.builder()
        # E1: Italian's function words are known on a corpus of 75 sentences (the owner's 271): counted on the
        # largest corpus here that holds Italian (en-it), where before the list was empty under 2,000
        self.assertIn("non", b.gx.stop())
        has = json.loads(dict(c.execute("SELECT key, value FROM meta"))["has"])
        self.assertEqual(has.get("function_words"), "en-it", has)
        glue = {"non", "il", "che", "è", "ho", "di", "la", "lo", "un", "oggi"} - {"oggi"}
        bad = [(k, t) for k, t in c.execute("SELECT key, trans FROM trans WHERE dict_sense < 0") if t in glue]
        self.assertEqual(bad, [])
        ticket = [t for (t,) in c.execute("SELECT trans FROM trans WHERE key = ?", (TICKET[0],))]
        self.assertIn(TICKET[1], ticket)
        for k in ("سفارش", "دادن", "سفارش دادن", TICKET[0]):
            self.assertNotIn("non", [t for (t,) in c.execute("SELECT trans FROM trans WHERE key = ?", (k,))], k)

    def test_e_a_help_says_the_meaning_its_sentence_gives(self):
        _b, c = self.builder()
        chk = json.loads(dict(c.execute("SELECT key, value FROM meta"))["check"])
        self.assertEqual(chk["helps"]["unsaid"], 0, chk)
        self.assertNotIn("meanings", chk["over"], chk)
        for sent, help_ in c.execute("SELECT dst, help FROM sent WHERE help != ''"):
            for h in json.loads(help_):
                self.assertNotEqual(h["gloss"], "non", (sent, h))

    def test_the_screenshot_sentence(self):
        """§6 of the brief on the fixture: the help is سفارش دادم with an ordinare meaning, and no card asks دادن on
        it."""
        _b, c = self.builder()
        rows = [dict(r) for r in c.execute("SELECT * FROM sent WHERE src = ?", (SCREENSHOT[0],))]
        self.assertTrue(rows)
        self.assertNotIn("دادن", [r["key"] for r in rows])
        self.assertNotIn("سفارش", [r["key"] for r in rows])
        for r in rows:
            if r["key"] == "سفارش دادن":
                continue
            others = json.loads(r["others"])
            self.assertIn("سفارش دادن", others, r)
            for h in json.loads(r["help"] or "[]"):
                if h["key"] == "سفارش دادن":
                    self.assertEqual([SCREENSHOT[0][a:a + n] for a, n in h["pieces"]], ["سفارش", "دادم"])
                    self.assertEqual(h["gloss"], "ordinare")
                self.assertNotIn(h["key"], ("سفارش", "دادن"), r)

    # -- what the pack had -------------------------------------------------------------------------------------
    def test_the_pack_records_englishs_material(self):
        _b, c = self.builder()
        meta = dict(c.execute("SELECT key, value FROM meta"))
        br = json.loads(meta["bridge"])
        self.assertEqual(sorted(br), ["dictionary:en", "sentences:en-it", "sentences:fa-en"])
        self.assertEqual(br["sentences:fa-en"]["built"], "2026-12-01")
        self.assertGreater(br["sentences:fa-en"]["pairs"], 0)
        self.assertEqual(wordpack.bridge_behind(meta), [])
        self.assertTrue(json.loads(meta["check"])["through_english"])

    def test_without_englishs_material_the_pack_says_why_and_is_behind_once_it_is_here(self):
        _b, c = self.builder(english=False)
        meta = dict(c.execute("SELECT key, value FROM meta"))
        br = json.loads(meta["bridge"])
        self.assertEqual(br["sentences:fa-en"], {"missing": "no network"})
        self.assertEqual(wordpack.bridge_behind(meta), [])
        has = json.loads(meta["has"])
        self.assertNotIn("aligned_through", has)
        # the material arrives: the pack is behind for each piece it lacked
        self.material(english=True)
        self.assertEqual(sorted(wordpack.bridge_behind(meta)), ["dictionary:en", "sentences:en-it",
                                                                "sentences:fa-en"])
        # E holds without it: no meaning is "non"
        self.assertEqual([k for k, t in c.execute("SELECT key, trans FROM trans WHERE dict_sense < 0")
                          if t == "non"], [])

    def test_a_pair_with_english_has_no_bridge(self):
        self.assertEqual(wordpack.bridge_pieces("fa", "en"), [])
        self.assertEqual(wordpack.bridge_pieces("en", "it"), [])
        got = wordpack.bridge_pieces("ar.egy", "it")
        self.assertEqual([p["id"] for p in got], ["sentences:ar.egy-en", "sentences:en-it", "dictionary:en"])


if __name__ == "__main__":
    unittest.main()


class NamedForms(Tree):
    """The coordinator's mend to (b): a meaning the alignment alone gave is kept where it is a form of a word a table
    or a dictionary names -- the gloss language's articles, elisions and articled prepositions peeled (l'acqua,
    dell'acqua, sul), its inflections read from its own dictionary's forms, else from a pack of that language's
    forms (it-en's) -- most of the 115 right meanings fa-it lost (mani, devo, so, libri)."""

    def bare(self, senses):
        import wordsense
        b = object.__new__(wordpack._Builder)
        b.gx, b.ws = wordsense.GlossIndex("it"), wordsense
        b.G, b.L = type("G", (), {"code": "it"})(), type("L", (), {"code": "fa"})()
        b.dict_gloss, b.bridged, b.tables, b.has, b.lookup = False, True, object(), {}, lookup
        b._cpd_named, b._cpd_first, b.form_key = {}, {"x": []}, {}
        b.bridged_senses_of = lambda keys: [(0, senses[keys[0]])]
        return b

    SENSES = {"دست": "mano", "باید": "dovere", "آب": "acqua", "روی": "su, sopra", "دادن": "dare"}

    def test_forms_through_the_gloss_languages_own_dictionary(self):
        self.dictionary("it", [(1, "mano", "noun", "hand", ["mani"]), (2, "dovere", "verb", "must", ["devo", "dobbiamo"]),
                               (3, "potere", "verb", "can", ["posso"])])
        b = self.bare(self.SENSES)
        self.assertTrue(b.named_form("دست", "mani"))
        self.assertTrue(b.named_form("باید", "dobbiamo"))
        self.assertFalse(b.named_form("دادن", "posso"))
        self.assertEqual(b.has.get("gloss_forms"), "dictionary")

    def test_forms_through_a_pack_of_the_gloss_language_where_its_dictionary_is_not_here(self):
        c = sqlite3.connect(os.path.join(self.dirs["corpus"], "it-en.words.db"))
        c.execute("CREATE TABLE form (form TEXT NOT NULL, key TEXT NOT NULL)")
        c.executemany("INSERT INTO form VALUES (?, ?)", [("devo", "dovere"), ("mani", "mano"), ("posso", "potere")])
        c.commit()
        c.close()
        b = self.bare(self.SENSES)
        self.assertTrue(b.named_form("باید", "devo"))
        self.assertTrue(b.named_form("دست", "mani"))
        self.assertFalse(b.named_form("دادن", "posso"))
        self.assertEqual(b.has.get("gloss_forms"), "pack:it-en")

    def test_articles_elisions_and_articled_prepositions_peeled(self):
        b = self.bare(self.SENSES)
        self.assertTrue(b.named_form("آب", "l'acqua"))
        self.assertTrue(b.named_form("آب", "dell’acqua"))
        self.assertTrue(b.named_form("روی", "sul"))
        self.assertFalse(b.named_form("آب", "l'amore"))
        self.assertIsNone(b.has.get("gloss_forms"))
