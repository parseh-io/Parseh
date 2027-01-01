#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossgrammar.py and lib/lang/<code>.gloss.json: every text language's grammar words said in English by their
use (a0.8.7, lane grammar).

The red rows are the grammar-word census of the diagnosis lanes (every grammar word of the 150 read chunks of a pair,
judged in its chunk by a reader), kept with the parse UDPipe gave each word in its whole sentence in
tests/fixtures/glossgrammar/census-<pair>.json, so these tests need no analyzer.  A row's `state`: `mended` (said
wrongly or not at all before, the table says it rightly now: it must stay so), `kept` (said rightly before, the table
agrees: it must stay so), `open` / `changed` (the table does not say it rightly: listed, not asserted)."""
import glob
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
import glossgrammar as G  # noqa: E402
import glossphrase  # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer


def setUpModule():
    G.WHOLE = True          # the tables as written; the rule in use ("sure", "off") is tested in Sure below


def tearDownModule():
    G.WHOLE = False

FIX = os.path.join(HERE, "fixtures", "glossgrammar")
LANG = os.path.join(os.path.dirname(HERE), "lib", "lang")


def _same(a, b):
    """The table's word is the census's: the same, a/an, or the short full form that holds it (he/it for he: a
    reading must not narrow the word where no frame chooses the person)."""
    a, b = (a or "").casefold().strip(), (b or "").casefold().strip()
    return a == b or {a, b} == {"a", "an"} or ("/" in a and b in a.split("/"))


def _census(pair):
    with open(os.path.join(FIX, "census-%s.json" % pair), encoding="utf-8") as f:
        return json.load(f)


class Files(unittest.TestCase):
    def test_every_file_reads_and_every_row_is_whole(self):
        for path in glob.glob(os.path.join(LANG, "*.gloss.json")):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            for r in data["rows"]:
                self.assertIn(r.get("class"), G.CLASSES, "%s %s" % (path, r["word"]))
                for rd in r.get("say") or ():
                    self.assertTrue(rd.get("en") or rd.get("unsaid") or rd.get("label") is not None or rd.get("none"),
                                    "%s %s: a reading says nothing and is not marked unsaid" % (path, r["word"]))
                    if rd.get("unsaid"):
                        self.assertTrue(rd.get("note"), "%s %s: unsaid without the note the line shows" % (path, r["word"]))

    def test_every_condition_is_one_the_loader_knows(self):
        known = {"none_of", "cmp_before", "cmp_after", "phrase_prev", "neg_prefix", "lemma", "verb_lemma_ends", "subj_upos", "after_punct", "next_cap", "ante_person", "upos", "native", "tag", "next_tag", "prev_tag", "proclitic", "next_pre", "next_ends", "head_upos", "prev_upos", "next_upos", "rel", "head_rel", "feats", "verb_feats",
                 "next_feats", "prev_feats", "head_feats", "subj", "gov", "head_lemma", "verb_lemma", "prev", "next",
                 "subj_lemma", "reflexive", "passive", "first", "cap", "question", "under_prep", "imperative",
                 "phrase_next", "not", "fin", "fin_ends", "later", "not_later", "prev_any", "head2_lemma", "subj_word", "ante_upos",
                 "clause_any", "clause_first"}

        def walk(when, where):
            for k, v in (when or {}).items():
                self.assertIn(k, known, where)
                if k == "not":
                    walk(v, where)
                if k == "none_of":
                    for x in v:
                        walk(x, where)
        for path in glob.glob(os.path.join(LANG, "*.gloss.json")):
            for r in G.table(os.path.basename(path).split(".")[0])["rows"]:
                for rd in r.get("say") or ():
                    walk(rd.get("when"), "%s %s" % (path, r["word"]))


class ByteEqual(unittest.TestCase):
    """Without a parse the tables answer what glossphrase.GRAMMAR answers, key by key (fa, tr, hi, it, fr)."""

    def test_present_keys(self):
        n = 0
        for code, tab in glossphrase.GRAMMAR.items():
            if code == "en":
                continue
            for k, v in tab.items():
                self.assertEqual(G.grammar(code, "en", k, k), v, "%s %r" % (code, k))
                self.assertEqual(G.grammar(code, "en", k, None), v, "%s %r" % (code, k))
                rows = G.table(code)["by"].get(G.fold(k), [])
                if rows and all(r.get("class") in G.UNINFLECTED for r in rows):   # an uninflected word: its lemma reaches it
                    self.assertEqual(G.grammar(code, "en", "\u2063", k), v, "%s %r by its lemma" % (code, k))
                elif not any(r.get("class") in G.UNINFLECTED for r in rows):  # an inflected one: never by its lemma alone
                                                                                # (a key of both kinds, fa تو you/in: either)
                    self.assertIsNone(G.grammar(code, "en", "\u2063", k), "%s %r by its lemma" % (code, k))
                self.assertEqual(G.grammar(code, "en", k, k), glossphrase.grammar(code, "en", k, k))
                n += 1
        self.assertGreater(n, 290)

    def test_another_gloss_and_english_as_the_text_are_not_these_tables(self):
        self.assertIsNone(G.grammar("de", "fa", "der", "der"))
        self.assertIsNone(G.grammar("en", "en", "the", "the"))
        self.assertIsNone(G.grammar("de", "en", "Haus", "Haus"))


class Census(unittest.TestCase):
    """Each wrong or unsaid word of a census that the table mends, and each right word it keeps, stays so."""

    def _check(self, pair):
        code = pair.split("-")[0]
        rows = _census(pair)
        mended = kept = 0
        for x in rows:
            if x["state"] not in ("mended", "kept"):
                continue
            rd = G.reading(code, x["word"], x["lemma"], x["ctx"].get("upos"), x["ctx"])
            where = "%s %s «%s» %s (said %r, right %r)" % (pair, x["chunk"], x["text"], x["word"], x["said"], x["right"])
            if rd is None and x["state"] == "kept":     # left as it was ("sure"): the engine's own right word stands
                kept += 1
                continue
            self.assertIsNotNone(rd, where)
            if x["state"] == "kept":
                self.assertTrue(_same(rd["say"], x["said"]) or any(_same(rd["say"], a) for a in x["allowed"]) or
                                (rd["unsaid"] and x["unsaid_ok"]), where + ": table %r" % rd["say"])
                kept += 1
            elif rd["unsaid"]:
                self.assertTrue(x["unsaid_ok"], where + ": the table leaves it unsaid")
                self.assertTrue(rd["note"], where)
                mended += 1
            else:
                self.assertTrue(any(_same(rd["say"], a) for a in x["allowed"]), where + ": table %r" % rd["say"])
                mended += 1
        return mended, kept

    def test_fr_en(self):
        mended, kept = self._check("fr-en")
        self.assertGreaterEqual(mended, 45)
        self.assertGreaterEqual(kept, 136)

    def test_de_en(self):
        mended, kept = self._check("de-en")
        self.assertGreaterEqual(mended, 47)
        self.assertGreaterEqual(kept, 124)


class French(unittest.TestCase):
    """The rows the brief names (fr-en, TODOs/a0.8.7-eval/fr-en/REPORT.md and diag-c's census)."""

    def say(self, word, lemma=None, **ctx):
        return G.grammar("fr", "en", word, lemma or word, ctx.get("upos"), ctx)

    def test_de_is_of_unless_it_says_otherwise(self):           # census: de 14 times "from"
        self.assertEqual(self.say("de", upos="ADP", rel="case", prev_upos="NOUN"), "of")
        self.assertEqual(self.say("de", upos="ADP", rel="mark"), "to")                     # 19.1 libre de + inf.
        self.assertEqual(self.say("d'", "de", upos="ADP", head_lemma="façon"), "in")        # 44.2 d'une façon
        self.assertEqual(self.say("de", upos="ADP", verb_lemma="sortir", head2_lemma="sortir"), "from")
        self.assertTrue(G.reading("fr", "d'", "de", "ADP", {"upos": "ADP", "next": "après"})["unsaid"])   # 27.0

    def test_des_and_du_partitive_are_some(self):               # 20.2, 33.9 des "an"; REPORT: de l' "some"
        self.assertEqual(self.say("des", "un", upos="DET"), "some")
        self.assertEqual(self.say("des", "de", upos="ADP", prev_upos="NOUN"), "of the")

    def test_le_la_as_object_pronouns(self):                    # 107.0, 122.2 l' "the"; REPORT: la "him"
        self.assertEqual(self.say("la", "le", upos="PRON"), "her")
        self.assertEqual(self.say("l’", "le", upos="DET", prev="ne"), "him")
        self.assertEqual(self.say("le", upos="DET", next_upos="NOUN"), "the")

    def test_que_by_its_place(self):                            # que "no sooner" 8 times
        self.assertEqual(self.say("que", upos="SCONJ"), "that")                              # 122.2
        self.assertEqual(self.say("qu’", "que", upos="SCONJ", before=["plus", "bas"], prev_upos="ADJ"), "than")   # 31.3
        self.assertTrue(G.reading("fr", "que", "que", "SCONJ", {"prev": "faut"})["unsaid"])   # 103.1 il faut que
        self.assertEqual(self.say("n'", "ne", upos="ADV", later=["voit", "que", "lui"]), "only")  # 24.3 ne … que

    def test_ce_is_never_ec(self):                              # 49.0, 53.0, 55.0, 74.0 C' "EC"
        self.assertEqual(self.say("C’", "ce", upos="PRON"), "it")
        self.assertEqual(self.say("ce", upos="PRON", next="que"), "what")                    # 93.0 ce que
        self.assertEqual(self.say("ces", "ce", upos="DET"), "these")                         # 12.1

    def test_ne_pas_is_the_verbs_and_ne_alone_is_not(self):
        self.assertTrue(G.reading("fr", "ne", "ne", "ADV", {"later": ["sais", "pas"]})["unsaid"])
        self.assertTrue(G.reading("fr", "pas", "pas", "ADV", {"before": ["je", "ne", "sais"]})["unsaid"])
        self.assertEqual(self.say("ne", upos="ADV", first=False, later=["puis", "dire"]), "not")
        self.assertEqual(G.grammar("fr", "en", "ne", "ne"), "")                              # no parse: as before

    def test_impersonal_il(self):                               # 9.1 il s'agit, 94.2 il sera temps
        self.assertEqual(self.say("il", upos="PRON", verb_lemma="agir", next="s'"), "it")
        self.assertEqual(self.say("il", upos="PRON", next="sera", later=["sera", "temps"]), "it")
        self.assertEqual(self.say("il", upos="PRON", next="y"), "there")

    def test_the_readers_rows(self):                            # the French reader, 2026-12-24
        self.assertTrue(G.reading("fr", "ne", "ne", "ADV", {"before": ["personne"], "later": ["vient"]})["unsaid"])
        self.assertEqual(self.say("rien", upos="PRON", before=["il", "ne"]), "anything")    # the verb says "not"
        self.assertEqual(self.say("plus", upos="ADV", prev="non"), "either")
        self.assertTrue(G.reading("fr", "de", "de", "ADP", {"prev": "beaucoup"})["unsaid"])
        self.assertEqual(self.say("pour", upos="ADP", next="que"), "so that")
        self.assertEqual(self.say("elle", upos="PRON", prev_upos="ADP"), "her")

    def test_sa_by_the_subject(self):                           # 21.1 sa "his" for elle's
        self.assertEqual(self.say("sa", "son", upos="DET", subj_word="elle"), "her")


class German(unittest.TestCase):
    """The diagnosis rows the brief names (de-en, diag-c's rows_de.py and the census), by a parse written out."""

    def say(self, word, lemma=None, **ctx):
        return G.grammar("de", "en", word, lemma or word, ctx.get("upos"), ctx)

    def test_aber_is_but(self):                                     # de-en 18.4, 45.0, 120.0: "rather"
        self.assertEqual(self.say("aber", upos="ADV", first=False), "but")

    def test_doch_opening_is_but(self):                             # de-en 69.0 «Doch nun ereignete sich»: "just"
        self.assertEqual(self.say("Doch", "doch", upos="ADV", first=True), "but")

    def test_nur_is_only_and_just_with_an_imperative(self):         # de-en 25.5, 43.19: "ever"; 134.0 «Habt nur»
        self.assertEqual(self.say("nur", upos="ADV"), "only")
        self.assertEqual(self.say("nur", upos="ADV", imperative=True), "just")

    def test_noch_is_still_and_yet_before_nicht(self):              # de-en 129.0: "yet"
        self.assertEqual(self.say("noch", upos="ADV", next="genauso"), "still")
        self.assertEqual(self.say("noch", upos="ADV", next="nicht"), "yet")

    def test_wie_compares(self):                                    # de-en 108.3 «wie Engel»: "how"
        self.assertEqual(self.say("wie", upos="ADP", next_upos="PROPN", question=False), "like")
        self.assertEqual(self.say("wie", upos="ADV", question=True), "how")
        self.assertEqual(self.say("wie", upos="ADV", prev="genauso"), "as")

    def test_in_by_its_case(self):                                  # de-en 1.2 «in die Küche»: "inside"
        self.assertEqual(self.say("in", upos="ADP", rel="case", gov="Acc"), "into")
        self.assertEqual(self.say("in", upos="ADP", rel="case", gov="Dat"), "in")

    def test_contractions_say_their_article(self):                  # de-en 27.6, 62.7 vom: never said
        self.assertEqual(self.say("vom", upos="ADP"), "from the")
        self.assertEqual(self.say("vom", upos="ADP", passive=True), "by the")
        self.assertEqual(self.say("zum", upos="ADP"), "to the")
        r = G.reading("de", "vom", "von", "ADP", {})
        self.assertEqual(r["voc"], {"base": "von + dem", "label": "contraction"})

    def test_um_so(self):                                           # de-en 83.0 «Um so heftiger»
        self.assertEqual(self.say("Um", "um", upos="ADP", after="so heftiger wuchs"), "all the")
        r = G.reading("de", "so", "so", "ADV", {"upos": "ADV", "prev": "um"})
        self.assertTrue(r["unsaid"])

    def test_der_by_its_use(self):                                  # de-en 0.9, 73.0, 101.5, 143.10
        self.assertEqual(self.say("die", "der", upos="DET", feats={"PronType": "Art", "Case": "Nom"}), "the")
        self.assertEqual(self.say("der", "der", upos="PRON", feats={"PronType": "Rel", "Case": "Nom",
                                                                     "Gender": "Masc", "Number": "Sing"}), "that")
        self.assertEqual(self.say("der", "der", upos="PRON", feats={"PronType": "Rel"}, ante_upos="PROPN"), "who")
        self.assertEqual(self.say("das", "der", upos="PRON", feats={"PronType": "Rel", "Gender": "Neut"}), "which")
        self.assertEqual(self.say("das", "der", upos="PRON", feats={"PronType": "Dem", "Gender": "Neut",
                                                                     "Number": "Sing"}), "that")
        self.assertEqual(self.say("der", "der", upos="DET", feats={"PronType": "Art", "Case": "Gen"},
                                  head_rel="nmod", under_prep=False), "of the")
        self.assertEqual(self.say("der", "der", upos="DET", feats={"PronType": "Art", "Case": "Gen"},
                                  head_rel="nmod", under_prep=True), "the")       # wegen der Häuser

    def test_welche_is_which_unless_indefinite(self):               # brief: welche "some"
        self.assertEqual(self.say("welche", "welch", upos="DET", feats={"PronType": "Int"}), "which")
        self.assertEqual(self.say("welche", "welch", upos="PRON", feats={"PronType": "Ind"}), "some")

    def test_ihn_is_him(self):                                      # brief: ihn against er's he / it / she
        self.assertEqual(self.say("ihn", "er", upos="PRON", feats={"Case": "Acc"}), "him/it")
        self.assertEqual(G.reading("de", "ihn", "er", "PRON", {"upos": "PRON", "feats": {"Case": "Acc"}})["voc"],
                         {"base": "er", "label": "acc."})

    def test_sich_rightly_unsaid_with_an_always_reflexive_verb(self):   # de-en 8.18, 10.4, 69.0, 124.0; ruling 2
        r = G.reading("de", "sich", "sich", "PRON", {"upos": "PRON", "verb_lemma": "erinnern"})
        self.assertTrue(r["unsaid"])
        self.assertEqual(r["say"], "")
        self.assertIn("reflexive", r["note"])
        self.assertIsNone(self.say("sich", upos="PRON", verb_lemma="waschen", fin="wuschen"))   # by the ending alone: not sure, left as it was
        self.assertEqual(self.say("sich", upos="PRON", verb_lemma="waschen", fin="wusch"), "himself/herself/itself/themselves")

    def test_sie_by_its_verb_and_formal_sie(self):                  # de-en 118.5, 124.0: "she"; 23.2 Ihnen "them"
        self.assertEqual(self.say("sie", upos="PRON", rel="nsubj", fin="hörten"), "they")
        self.assertEqual(self.say("sie", upos="PRON", rel="nsubj", fin="hörte"), "she/it/they")
        self.assertEqual(self.say("Ihnen", "sie", upos="PRON", cap=True), "you")
        self.assertEqual(self.say("ihnen", "sie", upos="PRON", cap=False), "them")

    def test_es_waren_is_there(self):                               # de-en 114.0
        self.assertEqual(self.say("Es", "es", upos="PRON", verb_lemma="sein", fin="waren"), "there")
        self.assertEqual(self.say("es", "es", upos="PRON", verb_lemma="geben", rel="expl"), "there")

    def test_sein_the_verb_is_not_this_table(self):                 # de-en 7.0 «sein Waschen»: "to be"
        self.assertEqual(self.say("sein", upos="DET"), "his/its")
        self.assertIsNone(self.say("sein", upos="VERB"))
        self.assertIsNone(self.say("sein", upos="DET", next="muss"))           # held-out: «wenn es sein muß»
        self.assertIsNone(self.say("meinen", "mein", upos="PRON", prev="zu"))  # held-out: «zu meinen» the verb

    def test_a_separable_particle_is_the_verbs(self):              # held-out: «nehmen wir das Angebot an»
        r = G.reading("de", "an", "an", "ADP", {"upos": "ADP", "rel": "compound:prt"})
        self.assertTrue(r["unsaid"])

    def test_a_determiner_tagged_pronoun_before_its_noun(self):    # held-out: «dieser Mann», «jede eigene»
        self.assertEqual(self.say("dieser", upos="PRON", next_upos="NOUN"), "this")
        self.assertEqual(self.say("jede", "jeder", upos="PRON", next_upos="ADJ"), "every")
        self.assertEqual(self.say("als", upos="SCONJ", next_upos="VERB"), "as if")       # «als schüttle er»

    def test_claims_are_the_frames(self):                           # the division's vote: this frame's words, not the row's
        G.WHOLE = False
        try:
            rd = G.reading("fr", "que", "que", "SCONJ", {"prev": "plus", "upos": "SCONJ"})
            self.assertIsNotNone(rd)
            self.assertNotIn("only", rd["claims"])                 # que after plus: than, never ne … que's only
            self.assertTrue(set(rd["claims"]) < set(rd["row_claims"]) | set(rd["claims"]) and
                            len(rd["row_claims"]) > len(rd["claims"]))       # the row's are wider, kept apart
            un = G.reading("fr", "que", "que", "SCONJ", {"prev": "parce", "upos": "SCONJ"})
            self.assertTrue(un["unsaid"])
            self.assertEqual(un["claims"], [])                      # parce que: que says nothing in English
        finally:
            G.WHOLE = True

    def test_claims(self):                                          # the brief's examples
        self.assertTrue({"in", "into", "inside", "at"} <= G.claims("de", "in"))
        self.assertTrue({"at", "with", "near", "by"} <= G.claims("de", "bei"))
        self.assertTrue({"is", "was", "are"} <= G.claims("de", "ist", "sein"))

    def test_checklist_has_no_gap(self):
        c = G.checklist("de")
        for cls in ("article", "contraction", "personal", "reflexive", "possessive", "demonstrative", "interrogative",
                    "indefinite", "preposition", "coordinating", "subordinating", "particle", "negation", "auxiliary",
                    "copula", "question", "numeral"):
            self.assertGreater(c[cls], 0, cls)


class Arabic(unittest.TestCase):
    """The ar-en census rows (diag-b) by a parse written out: whole grammar words; the clitics are glossendings'."""

    def say(self, word, lemma=None, **ctx):
        return G.grammar("ar", "en", word, lemma or word, ctx.get("upos"), ctx)

    def test_inna_and_in_by_the_next_word(self):                    # ar-en 53.0 «إِن الدموعَ», 146.0: read "if"
        self.assertEqual(self.say("إِن", "إِنَّ", upos="CCONJ", next_tag="N------S4D", next_upos="NOUN"), "indeed")
        self.assertEqual(self.say("إن", upos="CCONJ", next_tag="VP-A-3MS--", next_upos="VERB"), "if")
        self.assertEqual(self.say("إن", upos="CCONJ", prev="قال", next_upos="NOUN"), "that")
        self.assertEqual(self.say("وإن", "إن", upos="CCONJ", proclitic=["و"], next_tag="VP-A-3MS--"), "even if")

    def test_an_before_a_present_verb_is_to(self):                  # ar-en «أن يناما»: "to"
        self.assertEqual(self.say("أن", upos="CCONJ", next_tag="VISA-3MD--"), "to")
        self.assertTrue(G.reading("ar", "أن", "أن", "CCONJ", {"upos": "CCONJ", "prev": "قبل", "next_tag": "VISP-3MS--"})["unsaid"])

    def test_lamma_after_law_is_would_not(self):                    # ar-en 57.3 «لو ضربوا عنزاً لما قالت»: "what"
        self.assertEqual(self.say("لما", upos="DET", before=["لو", "ضربوا", "عنزا"], next_tag="VP-A-3FS--"), "would not")
        self.assertEqual(self.say("لما", upos="DET", before=["ثم"], next_tag="VP-A-3MS--"), "when")

    def test_ma_by_its_place(self):                                 # ar-en 129.0 «وما العاجز إلا جسمه»: "as long as"
        self.assertEqual(self.say("وما", "ما", upos="DET", proclitic=["و"], later=["العاجز", "إلا", "جسمه"]), "not")
        self.assertEqual(self.say("ما", upos="DET", prev_upos="ADP"), "what")

    def test_alladhi_is_never_whose(self):                          # ar-en: all three relatives read "whose"
        self.assertEqual(self.say("التي", "الذي", upos="DET"), "that")

    def test_qad_has_and_may(self):                                 # ar-en 32.3 «قد سرقت»: "to cut into strips"
        self.assertEqual(self.say("قد", upos="PART", next_tag="VP-P-3FS--", before=["إذا", "كانت", "السيارة"]), "had")
        self.assertEqual(self.say("قد", upos="PART", next_tag="VIIA-3MS--"), "may")

    def test_min_is_from_and_than_after_an_elative(self):           # ar-en 21.0, 22.1: "than" for "from"
        self.assertEqual(self.say("من", upos="ADP", rel="case"), "from")
        self.assertEqual(self.say("من", upos="ADP", prev="أكثر"), "than")

    def test_a_preposition_with_its_pronoun_and_the_clitic_before_it(self):   # ar-en 110.1, 128.1: "in"
        self.assertEqual(self.say("وفيه", "في", upos="ADP"), "in it")
        rd = G.reading("ar", "فيه", "في", "ADP", {"upos": "ADP"})
        self.assertEqual(rd["voc"], {"base": "في", "label": "+ -ه"})
        self.assertEqual(self.say("عنده", "عند", upos="ADP"), "he has")
        self.assertEqual(self.say("له", "ل", upos="ADP", prev="كان"), "he had")

    def test_a_word_the_units_lemmatised_as_a_particle_is_not_its_row(self):   # ar-en 75.1 ألمَ "pain" read lam
        self.assertIsNone(self.say("ألمَ", "لم", upos="NOUN"))

    def test_short_vowels_fold_away(self):
        self.assertEqual(G.fold("إِنَّ"), "إن")


class Japanese(unittest.TestCase):
    """No syntax parse: SudachiPy's tags and the words around (held-out rows of eval-b's draw-ja)."""

    def say(self, word, **ctx):
        return G.grammar("ja", "en", word, word, None, ctx)

    def test_ni_by_what_follows(self):
        self.assertEqual(self.say("に", native="助詞,格助詞", next="行きました"), "to")
        self.assertEqual(self.say("に", native="助詞,格助詞", next="いる"), "in")
        self.assertEqual(self.say("に", native="助詞,格助詞", next="叱られた"), "by")
        self.assertEqual(self.say("に", native="助詞,格助詞", prev_tag="名詞,普通名詞,副詞可能"), "at")
        self.assertEqual(self.say("に", native="助詞,格助詞", next="なる"), "")          # unsaid: become
        self.assertEqual(self.say("に", native="助詞,格助詞", prev_tag="形状詞,一般"), "")  # 静かに: quietly

    def test_the_case_particles_english_leaves_unsaid(self):
        for w in ("は", "を"):
            self.assertTrue(G.reading("ja", w, w, None, {"native": "助詞"})["unsaid"])
        self.assertEqual(self.say("が", native="助詞,接続助詞"), "but")

    def test_a_pronoun_by_the_particle_after_it(self):
        self.assertEqual(self.say("私", next="は"), "I")
        self.assertEqual(self.say("私", next="を"), "me")
        self.assertEqual(self.say("私", next="の"), "my")

    def test_question_word_and_ka(self):                            # draw-ja 42: いつか "when"
        self.assertEqual(self.say("いつ", next="か"), "sometime")
        self.assertEqual(self.say("何", next="か"), "something")


class Chinese(unittest.TestCase):
    """No syntax parse: jieba's tags and the words around."""

    def say(self, word, **ctx):
        return G.grammar("zh", "en", word, word, None, ctx)

    def test_de_after_a_pronoun_and_an_adjective_is_unsaid_and_otherwise_s(self):
        self.assertEqual(self.say("我", next="的"), "my")
        self.assertEqual(self.say("的", prev="我"), "")
        self.assertEqual(self.say("的", prev_tag="a"), "")
        self.assertEqual(self.say("的", prev_tag="nr", next_tag="n"), "'s")            # after a name
        self.assertIsNone(self.say("的", prev_tag="n", next_tag="n"))                 # 压缩数据的算法: not sure, left as it was
        self.assertEqual(self.say("的", prev_tag="r", next_tag="n"), "")          # 这样的人: such a person

    def test_aspect_le_is_unsaid_and_bei_is_by(self):
        self.assertTrue(G.reading("zh", "了", "了", None, {"prev_tag": "v"})["unsaid"])
        self.assertEqual(self.say("被"), "by")
        self.assertEqual(self.say("在", next_tag="v"), "")             # 他在看书: is reading
        self.assertEqual(self.say("在", next_tag="n"), "at")


class HindiTurkish(unittest.TestCase):
    """Readings by place put before the byte-equal rows (hi-en census of diag-b, tr-en census of diag-a)."""

    def test_hindi_postpositions_by_place(self):
        self.assertEqual(G.grammar("hi", "en", "से", "से", "ADP", {"prev": "दिन"}), "for")
        self.assertEqual(G.grammar("hi", "en", "से", "से", "ADP", {}), "from")            # the no-parse reading, byte-equal
        self.assertEqual(G.grammar("hi", "en", "के", "का", "ADP", {"next": "लिए"}), "")
        self.assertEqual(G.grammar("hi", "en", "में", "में", "ADP", {"prev": "बारे"}), "")
        self.assertEqual(G.grammar("hi", "en", "मेरे", "मैं", "PRON", {"next": "पास", "later": ["है"]}), "I")

    def test_turkish_by_place(self):
        self.assertEqual(G.grammar("tr", "en", "önce", "önce", None, {"prev": "hafta"}), "ago")
        self.assertEqual(G.grammar("tr", "en", "önce", "önce", None, {}), "before")
        self.assertEqual(G.grammar("tr", "en", "değil", "değil", None, {}), "not")


class Negates(unittest.TestCase):
    """The negation column, for core's guard: does the word make its clause negative in this frame?"""

    def test_french_frames(self):
        self.assertTrue(G.negates("fr", "ne", "ne", "ADV", {"later": ["pas"]}))
        self.assertFalse(G.negates("fr", "ne", "ne", "ADV", {"later": ["que"]}))                  # ne … que: only
        self.assertFalse(G.negates("fr", "ne", "ne", "ADV", {"before": ["avant", "que"]}))             # expletive
        self.assertTrue(G.negates("fr", "ne", "ne", "ADV", {"later": ["rien"]}))
        r = G.reading("fr", "n'", "ne", "ADV", {"next": "est", "later": ["-ce", "pas"]})
        self.assertEqual((r["negates"], r["frame"]), (False, "tag"))
        self.assertFalse(G.negates("fr", "pas", "pas", "ADV", {"prev": "-ce"}))
        self.assertFalse(G.negates("fr", "plus", "plus", "ADV", {}))                               # 'more'

    def test_other_languages(self):
        self.assertFalse(G.negates("de", "nicht", "nicht", "PART", {"next": "nur"}))
        self.assertTrue(G.negates("de", "nicht", "nicht", "PART", {}))
        self.assertFalse(G.negates("it", "non", "non", "ADV", {"next": "solo"}))
        self.assertTrue(G.negates("ar", "ما", "ما", None, {"later": ["إلا"]}))
        self.assertFalse(G.negates("ar", "ما", "ما", None, {"next": "زال"}))
        self.assertFalse(G.negates("hi", "नहीं", "नहीं", "PART", {"next": "तो"}))
        self.assertIsNone(G.negates("de", "und", "und", "CCONJ", {}))


class Who(unittest.TestCase):
    """A relative's 'who' where the antecedent is a person: a name, a pronoun, or a noun on the table's persons list."""

    def test_person_nouns(self):
        rel = {"upos": "PRON", "feats": {"PronType": "Rel", "Case": "Nom", "Gender": "Masc"}}
        self.assertEqual(G.grammar("de", "en", "der", "der", "PRON", dict(rel, ante_upos="NOUN", ante_lemma="mann")), "who")
        self.assertEqual(G.grammar("de", "en", "der", "der", "PRON", dict(rel, ante_upos="NOUN", ante_lemma="tisch")), "that")
        self.assertEqual(G.grammar("fr", "en", "qui", "qui", "PRON", {"ante_upos": "NOUN", "ante_lemma": "femme"}), "who")
        self.assertEqual(G.grammar("fr", "en", "qui", "qui", "PRON", {"ante_upos": "NOUN", "ante_lemma": "maison"}), "that")


class ArticleBeforeAName(unittest.TestCase):
    def test_personal_article_unsaid_only_before_a_capital(self):
        self.assertEqual(G.grammar("ca", "en", "la", "el", "DET", {"upos": "DET", "next_upos": "PROPN", "next_as_written": "Maria"}), "")
        self.assertEqual(G.grammar("fr", "en", "le", "le", "DET", {"upos": "DET", "next_upos": "PROPN", "next_as_written": "conservatoire"}), "the")


class Sure(unittest.TestCase):
    """In use (WHOLE false): a row of several readings speaks only where a condition holds; Japanese is off."""

    def setUp(self):
        G.WHOLE = False

    def tearDown(self):
        G.WHOLE = True

    def test_default_reading_is_left_to_the_engine(self):
        self.assertIsNone(G.grammar("fr", "en", "le", "le", "DET", {"upos": "DET"}))                       # was 'the'
        self.assertEqual(G.grammar("fr", "en", "le", "le", "PRON", {"upos": "PRON"}), "him/it")                # a condition holds
        self.assertEqual(G.grammar("de", "en", "dass", "dass", "SCONJ", {}), "that")                         # one reading
        self.assertIsNone(G.grammar("ja", "en", "に", "に", None, {"native": "助詞,格助詞", "next": "行きました"}))  # off

    def test_single_reading_rows_speak_only_in_their_frame(self):
        self.assertIsNone(G.grammar("es", "en", "le", "le", "PRON", {"upos": "PRON", "rel": "obj", "later": ["a", "maría"]}))   # doubled
        self.assertEqual(G.grammar("es", "en", "le", "le", "PRON", {"upos": "PRON", "rel": "iobj"}), "him/her/it/you")
        self.assertIsNone(G.grammar("es", "en", "le", "él", "PRON", {"upos": "PRON", "rel": "iobj", "verb_lemma": "gustar"}))
        self.assertIsNone(G.grammar("es", "en", "en", "en", "ADP", {"upos": "ADP", "rel": "mark"}))                         # no frame
        self.assertIsNone(G.grammar("es", "en", "en", "en", "ADP", {"upos": "ADP", "rel": "case", "verb_lemma": "confiar"}))  # governed
        self.assertEqual(G.grammar("es", "en", "en", "en", "ADP", {"upos": "ADP", "rel": "case", "verb_lemma": "vivir"}), "in")
        self.assertIsNone(G.grammar("fr", "en", "à", "à", "ADP", {"upos": "ADP", "rel": "case", "verb_lemma": "apprendre"}))

    def test_an_inflected_form_does_not_speak_by_its_lemma(self):
        self.assertIsNone(G.grammar("ca", "en", "es", "ell", "PRON", {"upos": "PRON", "rel": "obj"}))   # not 'he'
        self.assertIsNone(G.grammar("es", "en", "Nosotros", "yo", "PRON", {"upos": "PRON", "rel": "nsubj"}))

    def test_byte_equal_tables_keep_their_default(self):
        self.assertEqual(G.grammar("fa", "en", "از", "از", "ADP", {}), glossphrase.grammar("fa", "en", "از", "از", "ADP"))
        self.assertEqual(G.grammar("hi", "en", "से", "से", "ADP", {}), "from")


class Context(unittest.TestCase):
    """glossgrammar.context over a parse made here (the shape of analyzer.Result)."""

    def test_a_preposition_governs_its_nouns_case(self):
        from analyzer import Result, Token, Word
        s = "Er lief in die Küche."
        spans = [(0, 2), (3, 7), (8, 10), (11, 14), (15, 20), (20, 21)]
        parse = [("er", "PRON", {"Case": "Nom"}, "s0.w2", "nsubj"), ("laufen", "VERB", {"VerbForm": "Fin"}, None, "root"),
                 ("in", "ADP", {}, "s0.w5", "case"), ("der", "DET", {"Case": "Acc", "PronType": "Art"}, "s0.w5", "det"),
                 ("Küche", "NOUN", {}, "s0.w2", "obl"), (".", "PUNCT", {}, "s0.w2", "punct")]
        toks = []
        for i, ((a, b), (lem, upos, feats, head, rel)) in enumerate(zip(spans, parse)):
            w = Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="t", lemma=lem, upos=upos, feats=feats, head=head,
                     relation=rel, start=a, end=b, surface=s[a:b])
            toks.append(Token(id="t%d" % i, start=a, end=b, surface=s[a:b], sentence="s0", words=(w,)))
        r = Result(language="de", text=s, outcome="ok", context="", backend="t", resources=(), diagnostics=(),
                   sentences=(("s0", 0, len(s)),), tokens=tuple(toks), schema=1)
        ctx = G.context(r, (8, 10), s)
        self.assertEqual(ctx["gov"], "Acc")
        self.assertEqual(ctx["verb_lemma"], "laufen")
        self.assertEqual(ctx["fin"], "lief")
        self.assertEqual(G.grammar("de", "en", "in", "in", ctx["upos"], ctx), "into")
        self.assertEqual(G.context(None, (8, 10), s), {})



class Seam(unittest.TestCase):
    """The seam in glossing._choose: with PARSEH_GLOSSGRAMMAR=1 read_sentence asks the tables for a grammar word's mark;
    unset, it asks glossphrase as before and the tables are never called.  The Persian fixture of test_glossing.py."""

    def setUp(self):
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import test_glossing
        self.fix = test_glossing.Chooser("test_with_nothing_to_tell_the_first_sense_and_weak")
        self.fix.setUp()
        self.addCleanup(self.fix.doCleanups)
        import glossing
        self.glossing = glossing

    def read(self, env):
        from unittest import mock
        calls = []

        def table(code, gloss, word, lemma, upos=None, ctx=None):
            calls.append(word)
            return "TABLE" if word == "در" else None
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(G, "grammar", side_effect=table):
            if not env:
                os.environ.pop("PARSEH_GLOSSGRAMMAR", None)
            r = self.glossing.read_sentence("fa", "en", "شیر در جنگل")
        said = {w["unit"]["words"][0] if w["unit"].get("words") else w["lemma"]: w.get("marker") for w in r["words"]}
        return calls, said

    def test_on_the_tables_speak(self):
        calls, said = self.read({"PARSEH_GLOSSGRAMMAR": "1"})
        self.assertIn("در", calls)
        self.assertEqual(said.get("در"), "TABLE")

    def test_off_the_tables_are_never_called(self):
        calls, said = self.read({})
        self.assertEqual(calls, [])
        self.assertNotEqual(said.get("در"), "TABLE")


class Vocabulary(unittest.TestCase):
    """THE RULE (docs/book-method/fields.md, docs/lang/<code>.md "## Never gloss"): a grammar word gets NO vocabulary
    entry if and only if it is on its language's Never gloss list (by its lemma: j' is je, فيها is في, kendini is kendi);
    any other keeps its entry, glossed by the table's reading where the table has one.  The list is read where the engine
    reads it (glossunits._never_gloss_block), nowhere else."""

    # per language: (a listed word, its lemma), (an unlisted grammar word the table holds, its lemma, the table's gloss)
    ROWS = {"fa": (("در", "در"), ("برای", "برای", "for")),
            "hi": (("का", "का"), ("लिए", "लिए", "for")),
            "it": (("il", "il"), ("senza", "senza", "without")),
            "ar": (("فيها", "في"), ("بينما", "بينما", "while")),
            "tr": (("kendini", "kendi"), ("şimdi", "şimdi", "now")),
            "de": (("und", "und"), ("niemand", "niemand", "nobody")),
            "fr": (("j'", "je"), ("souvent", "souvent", "often")),
            "es": (("y", "y"), ("nuestro", "nuestro", "our")),
            "ca": (("i", "i"), ("meu", "meu", "my")),
            "zh": (("这", "这"), ("连", "连", "even"))}

    def setUp(self):
        G.WHOLE = False
        self.addCleanup(setattr, G, "WHOLE", True)

    def test_a_listed_word_gets_no_entry_an_unlisted_one_keeps_the_tables_gloss(self):
        for code, ((lw, ll), (uw, ul, gloss)) in self.ROWS.items():
            with self.subTest(code=code):
                self.assertIsNone(G.vocabulary(code, "en", lw, ll, ctx={}), (code, lw))
                v = G.vocabulary(code, "en", uw, ul, ctx={})
                self.assertIsNotNone(v, (code, uw))
                self.assertEqual(v["gloss"], gloss, (code, uw))

    def test_a_word_the_table_does_not_hold_keeps_the_dictionarys_entry(self):
        v = G.vocabulary("de", "en", "Haus", "Haus", ctx={})
        self.assertEqual(v, {"gloss": None, "base": None, "label": ""})

    def test_into_another_language_the_dictionary_glosses(self):
        self.assertEqual(G.vocabulary("de", "fr", "niemand", "niemand", ctx={})["gloss"], None)
        self.assertIsNone(G.vocabulary("de", "fr", "und", "und", ctx={}))


class TracedMends(unittest.TestCase):
    """The three classes traced on the third fresh sample (seamrun4/TRACES.md), mended."""

    def setUp(self):
        G.WHOLE = False
        self.addCleanup(setattr, G, "WHOLE", True)

    def test_the_comparative_earlier_in_the_phrase_stops_at_a_relative_clause_in_every_language(self):
        for code, more, que in (("ca", "més", "que"), ("fr", "plus", "que"), ("es", "más", "que")):
            with self.subTest(code=code):
                ctx = {"upos": "SCONJ", "before": [more, "cura", "amb", "coses"], "prev": "coses", "prev_upos": "NOUN"}
                self.assertEqual(G.grammar(code, "en", que, que, "SCONJ", dict(ctx, head_upos="VERB", head_rel="advcl")), "than")
                self.assertNotEqual(G.grammar(code, "en", que, que, "SCONJ", dict(ctx, head_upos="VERB", head_rel="acl:relcl")), "than")
                self.assertNotEqual(G.grammar(code, "en", que, que, "PRON", dict(ctx, feats={"PronType": "Rel"})), "than")

    def test_a_fixed_phrase_is_no_comparison(self):
        self.assertEqual(G.grammar("it", "en", "di", "di", "ADP", {"prev": "più", "before": ["è", "più"]}), "than")
        self.assertNotEqual(G.grammar("it", "en", "di", "di", "ADP", {"prev": "meno", "before": ["fare", "a", "meno"]}), "than")
        self.assertNotEqual(G.grammar("ca", "en", "que", "que", "SCONJ", {"prev": "menys", "before": ["a", "menys"]}), "than")

    def test_persian_negation_is_read_from_the_written_verb(self):
        def say(verbs, feats=None):
            return G.grammar("fa", "en", "چیزی", "چیزی", "NOUN", {"verb_feats": feats or {}, "rel": "obj", "verbs_written": verbs})
        self.assertEqual(say([("ندیدم", ["دید", "بین"])]), "anything")                     # the parse misses its Neg
        self.assertEqual(say([("نمی‌توانی", ["توانست", "توان"]), ("ببینی", ["دید", "بین"])]), "anything")
        self.assertNotEqual(say([("ببینی", ["دید", "بین"])], {"Polarity": "Neg"}), "anything")   # the parse's false Neg
        self.assertNotEqual(say([("نوشتم", ["نوشت", "نویس"])]), "anything")                # its own stem begins with ن
        self.assertEqual(say([("نگفت", ["نگفت", "گو"])]), "anything")                       # the lemma copies the negated form
        self.assertEqual(say([("نیامد", [])]), "anything")                                  # no lemma at all
        self.assertNotEqual(say([("نوشتم", [])]), "anything")                               # no lemma: the "not" stems

    def test_a_none_reading_keeps_glossphrases_mark_unless_it_names_another_word(self):
        import glossphrase
        ctx = {"verb_lemma": "piacere", "upos": "ADP"}
        self.assertEqual(G.grammar("it", "en", "A", "autostrada", "ADP", ctx), glossphrase.grammar("it", "en", "A", "autostrada"))
        self.assertIsNotNone(G.grammar("it", "en", "A", "autostrada", "ADP", ctx))
        self.assertIsNone(G.grammar("hi", "en", "की", "करना", "VERB", {"upos": "VERB"}))   # the verb करना: the dictionary's


class NoNarrowing(unittest.TestCase):
    """A table's reading must not narrow the word: where no frame chooses the person, the short full form."""

    def setUp(self):
        G.WHOLE = False
        self.addCleanup(setattr, G, "WHOLE", True)

    def test_the_full_form_where_nothing_chooses(self):
        for code, w, upos, want in (("es", "su", "DET", "his/her/its/their/your"), ("ca", "seu", "DET", "his/her/its/their/your"),
                                    ("fr", "son", "DET", "his/her/its"), ("de", "sein", "DET", "his/its"),
                                    ("it", "sé", "PRON", "himself/herself/itself/themselves"), ("zh", "其", "PRON", "his/her/its/their")):
            with self.subTest(code=code, w=w):
                G.WHOLE = True          # an unconditioned last reading speaks only in the tables as written ("sure")
                rd = G.reading(code, w, w, upos, {"upos": upos})
                G.WHOLE = False
                self.assertIsNotNone(rd)
                self.assertEqual(rd["say"], want)

    def test_a_frame_that_chooses_still_chooses(self):
        self.assertEqual(G.grammar("es", "en", "mismo", "mismo", "ADJ", {"prev": "él"}), "himself")
        self.assertEqual(G.grammar("ca", "en", "mateix", "mateix", "ADJ", {"prev": "ell"}), "himself")
        G.WHOLE = True
        self.assertEqual(G.grammar("ca", "en", "mateix", "mateix", "ADJ", {}), "same")

    def test_every_before_a_bare_singular_noun_all_before_its_article(self):
        for code, w in (("es", "todo"), ("ca", "tot"), ("fr", "tout")):
            with self.subTest(code=code):
                self.assertEqual(G.grammar(code, "en", w, w, "DET", {"next_upos": "NOUN", "feats": {"Number": "Sing"}}), "every")
                self.assertEqual(G.grammar(code, "en", w, w, "DET", {"next_upos": "DET", "feats": {"Number": "Sing"}}), "all")


class SeamSpeaksFirst(unittest.TestCase):
    """The coordinator's ruling: glossphrase and glossing.py stay as they are (the seam off is byte-equal); with the seam
    on the TABLE speaks for it suo and tr o, before glossphrase's key and before glossing.py's tr "he/she"."""

    def setUp(self):
        G.WHOLE = False
        self.addCleanup(setattr, G, "WHOLE", True)

    def test_italian_suo_the_full_form_or_the_possessor_the_sentence_gives(self):
        for w in ("suo", "sua", "suoi", "sue"):
            with self.subTest(w=w):
                self.assertEqual(G.grammar("it", "en", w, "suo", "DET", {"upos": "DET"}), "his/her/its/your")
                self.assertEqual(G.grammar("it", "en", w, "suo", "DET", {"upos": "DET", "subj_word": "lei"}), "her")
                self.assertEqual(G.grammar("it", "en", w, "suo", "DET", {"upos": "DET", "subj_word": "lui"}), "his")

    def test_italian_suo_with_no_parse_is_glossphrases(self):
        import glossphrase
        G.WHOLE = True
        self.assertEqual(G.grammar("it", "en", "suo", "suo"), glossphrase.grammar("it", "en", "suo", "suo"))

    def test_turkish_o_the_pronoun_he_she_it_the_determiner_that(self):
        self.assertEqual(G.grammar("tr", "en", "o", "o", "PRON", {"upos": "PRON", "feats": {"Case": "Nom"}}), "he/she/it")
        self.assertEqual(G.grammar("tr", "en", "o", "o", "DET", {"upos": "DET", "next_upos": "NOUN"}), "that")


class DetachedEndings(unittest.TestCase):
    """A detached ending of the language's data (glossunits' recipe: endings and prefixes written apart, fa های, می) is never a
    vocabulary word: the word it belongs to names it (-hā plural), so it gets no entry of its own."""

    def test_fa_plural_written_apart_has_no_entry(self):
        for w in ("های", "ها", "هایی", "ترین", "می"):
            with self.subTest(w=w):
                self.assertIsNone(G.vocabulary("fa", "en", w, w, "NOUN", {}))

    def test_a_word_is_still_a_word(self):
        self.assertIsNotNone(G.vocabulary("fa", "en", "برای", "برای", "ADP", {}))
        self.assertIsNotNone(G.vocabulary("tr", "en", "şimdi", "şimdi", "ADV", {}))      # (için is on tr's list)


class WidenedKeepsCase(unittest.TestCase):
    """A widened reading keeps the case its form carries: the person widened, the case said (tr ona dative, onunla with)."""

    def test_turkish_o_forms(self):
        G.WHOLE = True
        self.addCleanup(setattr, G, "WHOLE", True)
        for w, want in (("ona", "to him/her/it"), ("onunla", "with him/her/it"), ("onu", "him/her/it")):
            with self.subTest(w=w):
                self.assertEqual(G.grammar("tr", "en", w, "o", "PRON", {"upos": "PRON"}), want)
        self.assertEqual(G.grammar("tr", "en", "ona", "o", "PRON", {"upos": "PRON", "verb_lemma": "söyle"}), "to him/her/it")


class ChineseEntries(unittest.TestCase):
    """An unlisted Chinese grammar word gets the table's entry, never the dictionary's sense (把 'have', 在 'be', 個 'this',
    嗎 'what' in sample 4): what a reading rightly unsaid in the line does is still told in the entry (docs/lang/zh.md)."""

    def setUp(self):                    # as in use: WHOLE off, the tables "sure"
        old = G.WHOLE
        G.WHOLE = False
        self.addCleanup(setattr, G, "WHOLE", old)

    def test_the_default_reading_gives_the_entry_where_no_frame_holds(self):
        self.assertEqual(self.g("把", {}), "puts the object before the verb, of doing something to it")
        self.assertEqual(self.g("被", {}), "by")         # its said reading; the entry is for its unsaid passive
        self.assertEqual(G.grammar("zh", "en", "把", "把", None, {}), None)     # the line: "sure" as before, the default unsaid

    def g(self, w, ctx=None):
        v = G.vocabulary("zh", "en", w, w, None, ctx or {})
        return v and v["gloss"]

    def test_measure_words_named_never_a_number(self):
        self.assertEqual(self.g("个", {"prev_tag": "m"}), "measure word, the general one")
        self.assertEqual(self.g("個", {"prev_tag": "m"}), "measure word, the general one")
        self.assertEqual(self.g("本", {"prev_tag": "m"}), "measure word for books")
        self.assertEqual(self.g("张", {"prev_tag": "m"}), "measure word for flat things (tables, paper, tickets)")

    def test_coverbs_and_aspect(self):
        self.assertEqual(self.g("把", {"next_tag": "n"}), "puts the object before the verb, of doing something to it")
        self.assertEqual(self.g("被", {"next_tag": "v"}), "by, marks the doer of something suffered")
        self.assertEqual(self.g("在", {"next_tag": "v"}), "is …-ing: the action going on")
        self.assertEqual(self.g("着", {"prev_tag": "v"}), "the state goes on")
        self.assertEqual(self.g("过", {"prev_tag": "v"}), "has done it at some time")

    def test_listed_in_traditional_characters_has_no_entry(self):
        self.assertIsNone(G.vocabulary("zh", "en", "們", "們", None, {}))
        self.assertIsNone(G.vocabulary("zh", "en", "嗎", "嗎", None, {}))


class NameNoEntry(unittest.TestCase):
    """The vocabulary rule never speaks for a word the engine's own name detection calls a name (glossing._name_said:
    units' kind or sort, the choice "name", a name sign, a spelling as a name), whatever the tagger says: ca «si en
    Tom» (the vocabulary sample, 782.1), the personal article en + Tom tagged a function word, took the dictionary's
    "tome" under GRAMMAR_VOC.  The word as the engine left it for _voc; a function word that is no name keeps the
    rule's entry (the control)."""

    def _w(self, chose):
        u = {"kind": "word", "lemma": "Tom", "words": ["en", "Tom"], "span": [9, 15]}
        return {"unit": u, "lemma": "Tom", "upos": "DET", "equivalent": "", "endings": [], "sound": "",
                "senses_any": [{"text": "tome"}], "voc_rule": {"gloss": None, "base": None, "label": ""},
                "evidence": {"chose": chose}}

    def test_name_has_no_entry(self):
        import glossing
        self.assertEqual(glossing._voc("ca", self._w("name"), ""), "")

    def test_function_word_keeps_the_rule(self):
        import glossing
        self.assertEqual(glossing._voc("ca", self._w("none"), ""), "\\dw{Tom}{} tome")


class Compounds(unittest.TestCase):
    """glossgrammar.compounds(code): the compound prepositions units reads as entries of several words (route agreed
    with units, 2026-12-25): the pieces as written, no placeholder, governs and ezafe as their own fields."""

    def tearDown(self):
        G.clear()

    def test_the_rows_as_units_read_them(self):
        G.clear()
        rows = [{"word": "به صورت", "class": "phrase", "compound": {"pos": "prep", "ezafe": True},
                 "say": [{"en": ["in the form of"]}]},
                {"word": "göre", "class": "postposition", "compound": {"pos": "postp", "governs": "Dat"},
                 "say": [{"en": ["according to"], "entry": "according to (+ dative)"}]},
                {"word": "von … an", "class": "phrase", "compound": {"pos": "prep"}, "say": [{"en": ["from … on"]}]},
                {"word": "در", "class": "preposition", "say": [{"en": ["in"]}]}]
        G._TABLES["xx"] = {"rows": rows, "by": {}, "reflexive_verbs": set(), "data": {}}
        got = G.compounds("xx")
        self.assertEqual(got[0], {"head": "به صورت", "pieces": ["به", "صورت"], "pos": "prep", "gloss": "in the form of",
                                  "ezafe": True, "governs": None})
        self.assertEqual(got[1]["governs"], "Dat")
        self.assertEqual(got[1]["gloss"], "according to (+ dative)")
        self.assertEqual(got[2]["pieces"], ["von", "an"])                  # no placeholder piece
        self.assertEqual(len(got), 3)                                        # a row with no "compound" is none
        got.append("x")
        self.assertEqual(len(G.compounds("xx")), 3)                          # the cache is not handed out

    def test_none_where_there_are_none_and_never_raises(self):
        G.clear()
        self.assertEqual(G.compounds("no-such-language"), [])
        G._TABLES["yy"] = {"rows": None, "by": {}}
        self.assertEqual(G.compounds("yy"), [])


class CompoundUnitGloss(unittest.TestCase):
    """A compound preposition units joins from the grammar data (glossunits.GRAMMAR_COMPOUNDS, key ("grammar", head))
    takes its meaning and its vocabulary entry from the grammar table's row (core's line in glossing._choose): «او به
    صورت رسمی آمد», به صورت "in the form of", never صورت "face".  The engine's real path with the dictionary and the
    analyzer only; skipped where the Persian dictionary or analyzer is not installed."""

    S = "او به صورت رسمی آمد."

    def setUp(self):
        import glossunits, glossing
        self.U, self.g = glossunits, glossing
        self._sw = getattr(glossunits, "GRAMMAR_COMPOUNDS", None)
        if self._sw is None:
            self.skipTest("units' GRAMMAR_COMPOUNDS is not in this tree")
        glossunits.GRAMMAR_COMPOUNDS = True
        self._env = os.environ.get("PARSEH_GRAMMAR_VOC")
        os.environ["PARSEH_GRAMMAR_VOC"] = "1"
        G.clear()
        if not glossunits.units("fa", self.S):
            self.skipTest("no Persian dictionary installed")
        G.clear()
        t = G.table("fa")              # the row, made here: the test stands whether or not the table has it yet
        row = {"word": "به صورت", "class": "preposition", "compound": {"pos": "prep", "ezafe": True},
               "say": [{"en": ["in the form of"]}], "claims": ["in the form of"]}
        rows = [r for r in t["rows"] if r["word"] != "به صورت"] + [row]
        by = dict(t["by"]); by[G.fold("به صورت")] = [row]
        G._TABLES["fa"] = dict(t, rows=rows, by=by)

    def tearDown(self):
        self.U.GRAMMAR_COMPOUNDS = self._sw
        if self._env is None:
            os.environ.pop("PARSEH_GRAMMAR_VOC", None)
        else:
            os.environ["PARSEH_GRAMMAR_VOC"] = self._env
        G.clear()

    def test_the_unit_is_glossed_by_its_row(self):
        g = self.g.read_sentence("fa", "en", self.S, [[0, len(self.S)]], levels=["dictionary", "analyzer"])
        c = g["chunks"][0]
        self.assertIn("\\dw{به صورت}{be surat} in the form of", c.get("voc") or "")   # the sound, as every fa entry
        self.assertNotIn("face", c.get("voc") or "")
        self.assertIn("in the form of", c["en"])


class OneWordTakesTheTable(unittest.TestCase):
    """A function word that is ONE word takes the table's reading for its entry even where its unit has a dictionary
    equivalent (core's guard, 2026-12-25): the new rows' measure showed hi इतना "so" and de inmitten never reaching
    the entry, because the unit had an equivalent (as_before).  A unit of several pieces whose first piece is a
    clitic or prefix (ar ب جريمة) keeps its dictionary entry: the rule may answer for the piece, not the unit."""

    def _w(self, lemma, words, upos, equivalent, gloss):
        u = {"kind": "word", "lemma": lemma, "words": words, "span": [0, len(" ".join(words))]}
        return {"unit": u, "lemma": lemma, "upos": upos, "equivalent": equivalent, "endings": [], "sound": "",
                "senses_any": [{"text": equivalent}], "voc_rule": {"gloss": gloss, "base": None, "label": ""},
                "evidence": {"chose": "none"}}

    def test_one_word_takes_the_tables_reading(self):
        import glossing
        got = glossing._voc("hi", self._w("इतना", ["इतना"], "DET", "so much", "so"), "")
        self.assertTrue(got.startswith("\\dw{इतना}{") and got.endswith("} so"), got)

    def test_a_unit_of_several_pieces_keeps_its_dictionary_entry(self):
        import glossing
        got = glossing._voc("ar", self._w("جريمة", ["ب", "جريمة"], "ADP", "crime", "with"), "")
        self.assertIn("crime", got)
        self.assertNotIn("with", got)


def _parsed(code, s, rows):
    """A parse made here, in the shape of analyzer.Result, from (surface, lemma, upos, native, feats, head, rel) rows
    as the analyzer gave them for sentences written for these tests (never a draw's)."""
    from analyzer import Result, Token, Word
    toks, at = [], 0
    for i, (sf, lem, upos, nat, feats, head, rel) in enumerate(rows):
        a = s.index(sf, at); b = a + len(sf); at = b
        w = Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="t", lemma=lem, upos=upos, native=nat, feats=feats,
                 head=head, relation=rel, start=a, end=b, surface=sf)
        toks.append(Token(id="t%d" % i, start=a, end=b, surface=sf, sentence="s0", words=(w,)))
    return Result(language=code, text=s, outcome="ok", context="", backend="t", resources=(), diagnostics=(),
                  sentences=(("s0", 0, len(s)),), tokens=tuple(toks), schema=1)


class ClassConditions(unittest.TestCase):
    """The conditions by class (after the vocabulary sample; red first, each on a sentence written here): the tables in
    use (WHOLE False), the vocabulary's entry as glossing asks it."""

    def setUp(self):
        self._whole = G.WHOLE
        G.WHOLE = False
        G.clear()

    def tearDown(self):
        G.WHOLE = self._whole
        G.clear()

    def _voc(self, code, s, rows, word, lemma=None):
        r = _parsed(code, s, rows)
        i = s.index(word)
        ctx = G.context(r, (i, i + len(word)), s, lemma=lemma)
        return (G.vocabulary(code, "en", word, lemma or ctx.get("lemma"), ctx.get("upos"), ctx) or {}).get("gloss")

    def test_a_plural_quantifier_pronoun_counts(self):
        rows = [("Molti", "molto", "PRON", "PI", {"Gender": "Masc", "Number": "Plur", "PronType": "Ind"}, "s0.w3", "nsubj"),
                ("sono", "essere", "AUX", "VA", {"VerbForm": "Fin"}, "s0.w3", "aux"),
                ("rimasti", "rimanere", "VERB", "V", {"VerbForm": "Part"}, None, "root"),
                ("a", "a", "ADP", "E", {}, "s0.w5", "case"), ("casa", "casa", "NOUN", "S", {}, "s0.w3", "obl"),
                (".", ".", "PUNCT", "FS", {}, "s0.w3", "punct")]
        self.assertEqual(self._voc("it", "Molti sono rimasti a casa.", rows, "Molti"), "many")
        rows = [("Ho", "avere", "AUX", "VA", {"VerbForm": "Fin"}, "s0.w2", "aux"),
                ("salutato", "salutare", "VERB", "V", {"VerbForm": "Part"}, None, "root"),
                ("tutti", "tutto", "PRON", "PI", {"Gender": "Masc", "Number": "Plur", "PronType": "Ind"}, "s0.w2", "obj"),
                ("alla", "a il", "ADP", "E_RD", {}, "s0.w5", "case"), ("festa", "festa", "NOUN", "S", {}, "s0.w2", "obl"),
                (".", ".", "PUNCT", "FS", {}, "s0.w2", "punct")]
        self.assertEqual(self._voc("it", "Ho salutato tutti alla festa.", rows, "tutti", "tutto"), "everyone")

    def test_a_negative_concord_word_licensed_from_far_back(self):
        rows = [("Non", "non", "ADV", "BN", {"PronType": "Neg"}, "s0.w4", "advmod"),
                ("ho", "avere", "AUX", "VA", {"VerbForm": "Fin"}, "s0.w4", "aux"), ("mai", "mai", "ADV", "B", {}, "s0.w4", "advmod"),
                ("visto", "vedere", "VERB", "V", {"VerbForm": "Part"}, None, "root"), ("in", "in", "ADP", "E", {}, "s0.w6", "case"),
                ("vita", "vita", "NOUN", "S", {}, "s0.w4", "obl"), ("mia", "mio", "DET", "AP", {"Poss": "Yes"}, "s0.w6", "det:poss"),
                ("nessuno", "nessuno", "PRON", "PI", {"Number": "Sing", "PronType": "Ind"}, "s0.w4", "obj"),
                ("così", "così", "ADV", "B", {}, "s0.w10", "advmod"), ("alto", "alto", "ADJ", "A", {}, "s0.w8", "amod"),
                (".", ".", "PUNCT", "FS", {}, "s0.w4", "punct")]
        self.assertEqual(self._voc("it", "Non ho mai visto in vita mia nessuno così alto.", rows, "nessuno"), "anyone")
        rows = [("No", "no", "ADV", "ADV", {"Polarity": "Neg"}, "s0.w3", "advmod"), ("he", "haber", "AUX", "AUX", {}, "s0.w3", "aux"),
                ("visto", "ver", "VERB", "VERB", {}, None, "root"), ("en", "en", "ADP", "ADP", {}, "s0.w7", "case"),
                ("toda", "todo", "DET", "DET", {"Number": "Sing"}, "s0.w6", "det"), ("mi", "mi", "DET", "DET", {}, "s0.w7", "det"),
                ("vida", "vida", "NOUN", "NOUN", {}, "s0.w3", "obl"), ("a", "a", "ADP", "ADP", {}, "s0.w9", "case"),
                ("nadie", "nadie", "PRON", "PRON", {"Number": "Sing", "PronType": "Neg"}, "s0.w3", "obj"),
                ("tan", "tanto", "ADV", "ADV", {}, "s0.w11", "advmod"), ("alto", "alto", "ADJ", "ADJ", {}, "s0.w3", "amod"),
                (".", ".", "PUNCT", "PUNCT", {}, "s0.w3", "punct")]
        self.assertEqual(self._voc("es", "No he visto en toda mi vida a nadie tan alto.", rows, "nadie"), "anyone")
        # a coordinator ends the clause: «Non lo so e nessuno lo sa», nobody
        rows = [("Non", "non", "ADV", "BN", {"PronType": "Neg"}, "s0.w3", "advmod"), ("lo", "lo", "PRON", "PC", {}, "s0.w3", "obj"),
                ("so", "sapere", "VERB", "V", {}, None, "root"), ("e", "e", "CCONJ", "CC", {}, "s0.w7", "cc"),
                ("nessuno", "nessuno", "PRON", "PI", {"Number": "Sing", "PronType": "Ind"}, "s0.w7", "nsubj"),
                ("lo", "lo", "PRON", "PC", {}, "s0.w7", "obj"), ("sa", "sapere", "VERB", "V", {}, "s0.w3", "conj"),
                (".", ".", "PUNCT", "FS", {}, "s0.w3", "punct")]
        self.assertEqual(self._voc("it", "Non lo so e nessuno lo sa.", rows, "nessuno"), "nobody")

    def test_a_question_word_first_in_its_clause(self):
        rows = [("Grazie", "grazie", "NOUN", "S", {}, "s0.w6", "nsubj"), ("mille", "mille", "NUM", "N", {}, "s0.w1", "nummod"),
                (",", ",", "PUNCT", "FF", {}, "s0.w1", "punct"), ("come", "come", "ADV", "B", {}, "s0.w6", "advmod"),
                ("posso", "potere", "AUX", "VM", {"VerbForm": "Fin"}, "s0.w6", "aux"),
                ("aiutarti", "aiutare", "VERB", "V", {}, None, "root"), ("?", "?", "PUNCT", "FS", {}, "s0.w6", "punct")]
        self.assertEqual(self._voc("it", "Grazie mille, come posso aiutarti?", rows, "come"), "how")

    def test_a_localiser_later_before_the_progressive(self):
        rows = [("在", "在", None, "p", {}, None, None), ("学习", "学习", None, "v", {}, None, None), ("中", "中", None, "f", {}, None, None),
                ("，", "，", None, "w", {}, None, None), ("他", "他", None, "r", {}, None, None), ("遇到", "遇到", None, "v", {}, None, None),
                ("了", "了", None, "u", {}, None, None), ("困难", "困难", None, "n", {}, None, None), ("。", "。", None, "w", {}, None, None)]
        self.assertEqual(self._voc("zh", "在学习中，他遇到了困难。", rows, "在"), "in")
        rows = [("他", "他", None, "r", {}, None, None), ("在", "在", None, "p", {}, None, None), ("看", "看", None, "v", {}, None, None),
                ("书", "书", None, "n", {}, None, None), ("。", "。", None, "w", {}, None, None)]
        self.assertEqual(self._voc("zh", "他在看书。", rows, "在"), "is …-ing: the action going on")

    def test_with_first_where_no_noun_stands_before(self):
        rows = [("我", "我", None, "r", {}, None, None), ("想", "想", None, "v", {}, None, None), ("与", "与", None, "p", {}, None, None),
                ("你", "你", None, "r", {}, None, None), ("谈谈", "谈谈", None, "v", {}, None, None), ("。", "。", None, "w", {}, None, None)]
        self.assertEqual(self._voc("zh", "我想与你谈谈。", rows, "与"), "with")

    def test_and_after_a_noun_with_elsewhere(self):
        # the conditions' measure (condcmp1, both readers, 8 of 8): a noun before 与 joins two nouns, "and", whatever
        # the word after is tagged; a pronoun or anything else before it, "with"
        rows = [("勇气", "勇气", None, "n", {}, None, None), ("与", "与", None, "c", {}, None, None),
                ("坚持", "坚持", None, "v", {}, None, None), ("很", "很", None, "d", {}, None, None),
                ("重要", "重要", None, "a", {}, None, None), ("。", "。", None, "w", {}, None, None)]
        self.assertEqual(self._voc("zh", "勇气与坚持很重要。", rows, "与"), "and")
        rows = [("这里", "这里", None, "r", {}, None, None), ("与", "与", None, "p", {}, None, None),
                ("北京", "北京", None, "ns", {}, None, None), ("联系", "联系", None, "v", {}, None, None),
                ("很多", "很多", None, "m", {}, None, None), ("。", "。", None, "w", {}, None, None)]
        self.assertEqual(self._voc("zh", "这里与北京联系很多。", rows, "与"), "with")

    def test_hindi_aspect_units_have_their_entry(self):
        # units' auxiliary after a verb's stem (glossunits.HI_AUXILIARIES), reached by its own lemma, whatever its form
        self.assertEqual(G.vocabulary("hi", "en", "रहे", "रहा (progressive)", "AUX", {})["gloss"],
                         "is …-ing: the action going on")
        self.assertEqual(G.vocabulary("hi", "en", "रहा", "-ता रहना", "AUX", {})["gloss"], "keeps on …-ing: the action goes on and on")
        self.assertIsNone(G.vocabulary("hi", "en", "रहा", "रहना", "VERB", {})["gloss"])     # the verb to stay: the dictionary's
        self.assertIsNone(G.vocabulary("hi", "en", "सकते", "सकना", "AUX", {})["gloss"])     # the modal: the dictionary's


class MissingRows(unittest.TestCase):
    """The missing rows (after today's entries of the words no row read, both readers against the dictionary's): each
    class on a sentence written here, its parse as the analyzer gave it; and the Never gloss list holding for a listed
    word's suffixed shapes where the analyzer leaves the form as its own lemma (tr miyim, müdür "director")."""

    def setUp(self):
        self._whole = G.WHOLE
        G.WHOLE = False
        G.clear()

    def tearDown(self):
        G.WHOLE = self._whole
        G.clear()

    _voc = ClassConditions._voc

    def test_a_listed_words_suffixed_shape_has_no_entry_whatever_its_lemma(self):
        self.assertIsNone(G.vocabulary("ar", "en", "كلها", None, "DET", {}))            # كل + ها, its row's form
        # not hi (coordinator, 2026-12-25): उसी's measure, an emphatic form with no entry helps nobody, one reader
        # preferred the entry "only that"
        self.assertIsNotNone(G.vocabulary("hi", "en", "उसी", "उसी", "PRON", {}))
        # not tr: "No suffix is on this list. A suffix is named inside the word it sits on, every time that word is
        # glossed" (docs/lang/tr.md); the new rows' measure: değilim lost "not; -im I", the noun Müdür lost "manager"
        self.assertIsNotNone(G.vocabulary("tr", "en", "değilim", "değilim", "VERB", {}))
        self.assertIsNotNone(G.vocabulary("tr", "en", "Müdür", "müdür", "NOUN", {}))
        self.assertIsNotNone(G.vocabulary("zh", "en", "如何", "如何", None, {}))         # zh: a form is a synonym, no suffix
        self.assertIsNotNone(G.vocabulary("tr", "en", "dair", "dair", "ADP", {}))       # an unlisted word keeps its entry

    def test_hindi_degree_and_quantity(self):
        rows = [('यह', 'यह', 'PRON', 'PRP', {'Case': 'Nom', 'Number': 'Sing', 'Person': '3', 'PronType': 'Prs'}, 's0.w4', 'nsubj'),
                ('इतना', 'इतना', 'DET', 'QF', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing'}, 's0.w4', 'det'),
                ('सुंदर', 'सुन्दर', 'ADJ', 'JJ', {'Case': 'Nom'}, 's0.w4', 'amod'),
                ('घर', 'घर', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, None, 'root'),
                ('है', 'है', 'AUX', 'VM', {'Mood': 'Ind', 'Tense': 'Pres', 'VerbForm': 'Fin'}, 's0.w4', 'cop'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w4', 'punct')]
        self.assertEqual(self._voc("hi", "यह इतना सुंदर घर है।", rows, "इतना"), "so")
        rows = [('बहुत', 'बहुत', 'ADV', 'INTF', {'AdvType': 'Deg'}, 's0.w2', 'advmod'),
                ('सारा', 'सारा', 'DET', 'QF', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing'}, 's0.w3', 'det'),
                ('पानी', 'पानी', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, 's0.w4', 'obj'),
                ('गिर', 'गिर', 'VERB', 'VM', {'Number': 'Sing', 'Voice': 'Act'}, None, 'root'),
                ('गया', 'जा', 'AUX', 'VAUX', {'Aspect': 'Perf', 'VerbForm': 'Part'}, 's0.w4', 'aux'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w4', 'punct')]
        self.assertEqual(self._voc("hi", "बहुत सारा पानी गिर गया।", rows, "सारा"), "a lot of")
        rows = [('उसके', 'वह', 'PRON', 'PRP', {'Case': 'Acc,Gen', 'Poss': 'Yes', 'PronType': 'Prs'}, 's0.w4', 'nmod'),
                ('पास', 'पास', 'ADP', 'NST', {'AdpType': 'Post'}, 's0.w1', 'case'), ('काफ़ी', 'काफी', 'DET', 'QF', {'PronType': 'Ind'}, 's0.w4', 'det'),
                ('पैसा', 'पैसा', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, None, 'root'),
                ('है', 'है', 'AUX', 'VM', {'Mood': 'Ind', 'Tense': 'Pres', 'VerbForm': 'Fin'}, 's0.w4', 'cop'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w4', 'punct')]
        self.assertEqual(self._voc("hi", "उसके पास काफ़ी पैसा है।", rows, "काफ़ी"), "quite a lot of")
        rows = [('कौन', 'कौन', 'PRON', 'WQ', {'PronType': 'Int'}, 's0.w5', 'nmod'),
                ('सा', 'सा', 'PART', 'RP', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing'}, 's0.w1', 'dep'),
                ('रंग', 'रंग', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, 's0.w5', 'nsubj'),
                ('तुम्हें', 'तुम्हें', 'PRON', 'PRP', {'Case': 'Acc,Dat', 'PronType': 'Prs'}, 's0.w5', 'nmod'),
                ('पसंद', 'पसंद', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Fem', 'Number': 'Sing', 'Person': '3'}, None, 'root'),
                ('है', 'है', 'AUX', 'VM', {'Mood': 'Ind', 'Tense': 'Pres', 'VerbForm': 'Fin'}, 's0.w5', 'cop'), ('?', '?', 'PUNCT', 'SYM', {}, 's0.w5', 'punct')]
        self.assertEqual(self._voc("hi", "कौन सा रंग तुम्हें पसंद है?", rows, "सा"), "which (कौन सा: which one)")

    def test_hindi_rows_after_their_measure(self):
        # the rows' measure on core's line (rowcmp2): "so many" stood where the noun is no plural count (इतने सारे पैसे,
        # so much money), सारा's "whole" first where "all" was meant, काफ़ी "quite a lot of" in «not enough»
        rows = [('पानी', 'पानी', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, 's0.w2', 'nsubj'),
                ('काफ़ी', 'काफी', 'DET', 'QF', {'PronType': 'Ind'}, None, 'root'),
                ('नहीं', 'नहीं', 'PART', 'NEG', {'Polarity': 'Neg', 'PronType': 'Neg'}, 's0.w2', 'advmod'),
                ('है', 'है', 'AUX', 'VM', {'Mood': 'Ind', 'Number': 'Sing', 'Person': '3', 'Tense': 'Pres', 'VerbForm': 'Fin', 'Voice': 'Act'}, 's0.w2', 'cop'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w2', 'punct')]
        self.assertEqual(self._voc("hi", "पानी काफ़ी नहीं है।", rows, "काफ़ी"), "enough")
        rows = [('उसने', 'वह', 'PRON', 'PRP', {'Case': 'Acc,Erg', 'Number': 'Sing', 'Person': '3', 'PronType': 'Prs'}, 's0.w5', 'nsubj'),
                ('सारा', 'सारा', 'DET', 'QF', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing'}, 's0.w4', 'det'),
                ('खाना', 'खाना', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, 's0.w5', 'obj'),
                ('खा', 'खा', 'VERB', 'VM', {}, None, 'root'), ('लिया', 'ले', 'AUX', 'VAUX', {'Aspect': 'Perf'}, 's0.w4', 'aux'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w4', 'punct')]
        self.assertEqual(self._voc("hi", "उसने सारा खाना खा लिया।", rows, "सारा"), "all")
        rows = [('इतने', 'इतना', 'DET', 'QF', {'Gender': 'Masc', 'Number': 'Plur'}, 's0.w3', 'det'),
                ('सारे', 'सारा', 'DET', 'QF', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Plur'}, 's0.w3', 'det'),
                ('लोग', 'लोग', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Plur', 'Person': '3'}, 's0.w4', 'nsubj'),
                ('आए', 'आ', 'VERB', 'VM', {'Aspect': 'Perf', 'Gender': 'Masc', 'Number': 'Plur', 'VerbForm': 'Part', 'Voice': 'Act'}, None, 'root'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w4', 'punct')]
        self.assertEqual(self._voc("hi", "इतने सारे लोग आए।", rows, "इतने"), "so much")
        self.assertEqual(self._voc("hi", "इतने सारे लोग आए।", rows, "सारे"), "much (इतने सारे: so much, so many)")
        rows = [('वे', 'वह', 'PRON', 'PRP', {'Case': 'Nom', 'Number': 'Plur', 'Person': '3', 'PronType': 'Prs'}, 's0.w3', 'nsubj'),
                ('इतने', 'इतना', 'DET', 'QF', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Plur'}, 's0.w3', 'det'),
                ('लोग', 'लोग', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Plur', 'Person': '3'}, None, 'root'),
                ('थे', 'था', 'AUX', 'VM', {'Gender': 'Masc', 'Mood': 'Ind', 'Number': 'Plur', 'Tense': 'Past', 'VerbForm': 'Fin', 'Voice': 'Act'}, 's0.w3', 'cop'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w3', 'punct')]
        self.assertEqual(self._voc("hi", "वे इतने लोग थे।", rows, "इतने"), "so many")
        # काफ़ी after के लिए / के लिये, "for": enough (the fresh draw worddraw3's live fault, «… दिनों के लिये काफ़ी खाना था»)
        rows = [('दो', 'दो', 'NUM', 'QC', {'NumType': 'Card'}, 's0.w2', 'nummod'),
                ('दिनों', 'दिन', 'NOUN', 'NN', {'Case': 'Acc', 'Gender': 'Masc', 'Number': 'Plur', 'Person': '3'}, 's0.w6', 'nmod'),
                ('के', 'के', 'ADP', 'PSP', {'AdpType': 'Post'}, 's0.w2', 'case'), ('लिए', 'लिए', 'ADP', 'PSP', {'AdpType': 'Post'}, 's0.w2', 'case'),
                ('काफ़ी', 'काफी', 'DET', 'QF', {'PronType': 'Ind'}, 's0.w6', 'det'),
                ('पानी', 'पानी', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, None, 'root'),
                ('है', 'है', 'AUX', 'VM', {'Mood': 'Ind', 'Number': 'Sing', 'Person': '3', 'Tense': 'Pres', 'VerbForm': 'Fin', 'Voice': 'Act'}, 's0.w6', 'cop'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w6', 'punct')]
        self.assertEqual(self._voc("hi", "दो दिनों के लिए काफ़ी पानी है।", rows, "काफ़ी"), "enough")
        rows = [('सफ़र', 'सफर', 'NOUN', 'NN', {'Case': 'Acc', 'Gender': 'Masc', 'Number': 'Sing', 'Person': '3'}, 's0.w5', 'nmod'),
                ('के', 'के', 'ADP', 'PSP', {'AdpType': 'Post'}, 's0.w1', 'case'), ('लिये', 'लिये', 'ADP', 'PSP', {'AdpType': 'Post'}, 's0.w1', 'case'),
                ('काफ़ी', 'काफी', 'DET', 'QF', {'PronType': 'Ind'}, 's0.w5', 'det'),
                ('पैसे', 'पैसा', 'NOUN', 'NN', {'Case': 'Nom', 'Gender': 'Masc', 'Number': 'Plur', 'Person': '3'}, None, 'root'),
                ('थे', 'था', 'AUX', 'VM', {'Gender': 'Masc', 'Mood': 'Ind', 'Number': 'Plur', 'Tense': 'Past', 'VerbForm': 'Fin', 'Voice': 'Act'}, 's0.w5', 'cop'), ('।', '।', 'PUNCT', 'SYM', {}, 's0.w5', 'punct')]
        self.assertEqual(self._voc("hi", "सफ़र के लिये काफ़ी पैसे थे।", rows, "काफ़ी"), "enough")

    def test_persian_object_pronoun_and_such(self):
        rows = [('من', 'من', 'PRON', 'PRO', {'Number': 'Sing', 'Person': '1', 'PronType': 'Prs'}, 's0.w4', 'nsubj'),
                ('وی', 'وی', 'PRON', 'PRO', {'Number': 'Sing', 'Person': '3', 'PronType': 'Prs'}, 's0.w4', 'obj'),
                ('را', 'را', 'PART', 'CLITIC', {}, 's0.w2', 'case'),
                ('دیدم', None, 'VERB', 'V_PA', {'Number': 'Sing', 'Person': '1', 'Tense': 'Past'}, None, 'root'), ('.', '.', 'PUNCT', 'DELM', {}, 's0.w4', 'punct')]
        self.assertEqual(self._voc("fa", "من وی را دیدم.", rows, "وی"), "him/her")
        rows = [('چنان', 'چنان', 'ADV', 'ADV', {}, 's0.w2', 'advmod'), ('خسته', 'خسته', 'ADJ', 'ADJ', {'Degree': 'Pos'}, None, 'root'),
                ('بود', 'بود#باش', 'AUX', 'V_PA', {'Number': 'Sing', 'Person': '3', 'Tense': 'Past'}, 's0.w2', 'cop'),
                ('که', 'که', 'SCONJ', 'CON', {}, 's0.w5', 'mark'),
                ('خوابید', None, 'VERB', 'V_PA', {'Number': 'Sing', 'Person': '3', 'Tense': 'Past'}, 's0.w2', 'ccomp'), ('.', '.', 'PUNCT', 'DELM', {}, 's0.w2', 'punct')]
        self.assertEqual(self._voc("fa", "چنان خسته بود که خوابید.", rows, "چنان"), "so")

    def test_turkish_and_german_relations(self):
        self.assertEqual(G.vocabulary("tr", "en", "ait", "ait", "ADP", {})["gloss"], "belonging to (+ dative)")
        rows = [('Ich', 'ich', 'PRON', 'PPER', {'Case': 'Nom', 'PronType': 'Prs'}, 's0.w5', 'nsubj'),
                ('habe', 'haben', 'AUX', 'VAFIN', {'Mood': 'Ind', 'VerbForm': 'Fin'}, 's0.w5', 'aux'),
                ('nichts', 'nichts', 'PRON', 'CARD', {'NumType': 'Card'}, 's0.w5', 'obj'),
                ('dergleichen', 'dergleichen', 'PRON', 'NN', {'Definite': 'Ind', 'PronType': 'Ind'}, 's0.w5', 'nsubj'),
                ('gesagt', 'gesagen', 'VERB', 'VVPP', {'VerbForm': 'Part'}, None, 'root'), ('.', '.', 'PUNCT', '$.', {}, 's0.w5', 'punct')]
        self.assertEqual(self._voc("de", "Ich habe nichts dergleichen gesagt.", rows, "dergleichen"), "of the kind")
        self.assertEqual(G.vocabulary("de", "en", "inmitten", "inmitten", "ADP", {})["gloss"], "in the midst of (+ gen.)")


class AVarietysOwnRows(unittest.TestCase):
    """ar.egy.gloss.json, where there is one, is read before ar.gloss.json and never in its place; none is there
    today, so the test writes one."""

    def test_its_rows_first_and_its_languages_after_them(self):
        with tempfile.TemporaryDirectory() as d:
            for name, rows in (("ar", [{"word": "هو", "readings": [{"say": "he"}]},
                                       {"word": "في", "readings": [{"say": "in"}]}]),
                               ("ar.egy", [{"word": "هو", "readings": [{"say": "it is"}]}])):
                with open(os.path.join(d, name + ".gloss.json"), "w", encoding="utf-8") as f:
                    json.dump({"rows": rows}, f)
            G.clear()
            self.addCleanup(G.clear)
            with mock.patch.object(G, "LANG", d):
                def first(code, word):
                    return G.table(code)["by"][G.fold(word)][0]["readings"][0]["say"]
                self.assertEqual([first("ar", "هو"), first("ar.egy", "هو"), first("ar.egy", "في")], ["he", "it is", "in"])

    def test_the_engine_asks_with_the_varietys_code(self):
        import glossing
        self.assertEqual([glossing._variety_key("ar", None), glossing._variety_key("ar", "egy"),
                          glossing._variety_key("fa", None)], ["ar", "ar.egy", "fa"])
        asked = []
        with mock.patch.object(G, "vocabulary", lambda code, *a, **k: asked.append(code) or None):
            glossing.read_sentence("ar", "en", "هو", variety="egy", levels=("dictionary",))
        self.assertEqual(set(asked), {"ar.egy"})
        self.assertEqual(G.never_gloss("ar.egy"), G.never_gloss("ar"), "the Never gloss list is the language's")


if __name__ == "__main__":
    unittest.main()
