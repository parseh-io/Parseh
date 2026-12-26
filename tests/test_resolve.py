# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the one resolver (lib/resolve.py): a written form -> the entries it may belong to, in every dictionary of
the language, each with how it was found.  The owner's order of 12-25: inflected verbs, variant spellings and the
like must be found by our software for every language, the Dictionary door's search included."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
import owndict                                                  # noqa: E402
import resolve                                                  # noqa: E402
from test_owndict import Own                                    # noqa: E402

ZW = "\u200c"


def sense(gloss):
    return {"gloss": gloss, "labels": [], "examples": []}


class Persian(Own):
    """An own dictionary written row by row, as the builders write it."""

    def setUp(self):
        super().setUp()
        # these tests read the dictionary's own steps: an analyzer installed on the computer would answer first
        # (via 'analyzer', not 'peel'; core, 12-25), so none is asked here unless a test brings its own
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, gloss in (("کتاب", "نوشته‌ای صحافی‌شده."), ("قانون", "قاعده، دستور."),
                            ("قوانین", "جِ قانون."), ("آسان", "بی‌دشواری."), ("آس", "درختی."),
                            ("نگه", "مخفف نگاه."), ("نگاه", "نظر انداختن."), ("دادن", "بخشیدن.")):
            w.add({"word": word, "pos": "noun", "senses": [sense(gloss)]})
        w.form("می" + ZW + "دهد", "دادن", ["present"])
        w.form("نگاهی", "نگاه", ["indefinite"])
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})

    def found(self, form, **kw):
        return [(c["source"], c["headword"], c["depth"], [h["step"] for h in c["how"]])
                for c in resolve.find("fa", form, **kw)]

    def test_as_written_and_by_the_languages_fold(self):
        self.assertEqual(self.found("کتاب"), [("fa.wiktionary", "کتاب", 0, ["as-written"])])
        # the Arabic kaf: the same word, found by the spelling, and the answer says so
        self.assertEqual(self.found("كتاب"), [("fa.wiktionary", "کتاب", 0, ["spelling"])])

    def test_a_form_row_leads_to_its_entry_and_says_whose_form_it_is(self):
        got = resolve.find("fa", "می" + ZW + "دهد")
        self.assertEqual([(c["headword"], c["how"][0]["step"]) for c in got], [("دادن", "form-row")])
        self.assertIn("دادن", got[0]["how"][0]["detail"])

    def test_a_bilingual_form_rows_headword_may_be_only_a_form_here(self):
        # Arabic لديه: the engine dictionary's form row names لدى, which the own dictionary holds only as a form row
        # of another word -- the head is followed through this source's own form rows too (ar 83 forms lost, 12-25)
        engine = mock.MagicMock()
        engine.execute.return_value.fetchone.return_value = ("",)   # a head of no stated part of speech
        with mock.patch.object(resolve, "_engine_form_heads",
                               side_effect=lambda c, w: [(1, "نگاهی", "")] if w == "نگاهیش" else []), \
             mock.patch.object(resolve, "_sources", side_effect=lambda code, s: [
                 x for x in [("fa", "engine", None, engine)] + [
                     ("fa." + x["key"], "own", x, c) for x, c in owndict._open("fa")] if s is None or x[0] in s]), \
             mock.patch.object(resolve, "_engine_heads", return_value=[]):
            got = resolve.find("fa", "نگاهیش", sources=["fa.wiktionary"], analyze=False)
        self.assertEqual([(c["headword"], c["how"][-1]["step"]) for c in got], [("نگاه", "bilingual-form")])

    def test_a_bilingual_form_rows_headword_is_looked_for_in_its_spellings(self):
        # Hindi मंज़िलें: the engine's form row names मंज़िल, which the own dictionary spells मंजिल (the forms lane,
        # 12-25): the head's letters variants are asked, and the answer says which spelling it took
        engine = mock.MagicMock()
        engine.execute.return_value.fetchone.return_value = ("",)   # a head of no stated part of speech
        with mock.patch.object(resolve, "_engine_form_heads",
                               side_effect=lambda c, w: [(1, "کتیب", "")] if w == "کتیبها" else []), \
             mock.patch.object(resolve, "_variants",
                               side_effect=lambda code, w: [("کتاب", "a test spelling")] if w == "کتیب" else []), \
             mock.patch.object(resolve, "_sources", side_effect=lambda code, s: [
                 x for x in [("fa", "engine", None, engine)] + [
                     ("fa." + x["key"], "own", x, c) for x, c in owndict._open("fa")] if s is None or x[0] in s]), \
             mock.patch.object(resolve, "_marks_only", return_value=True), \
             mock.patch.object(resolve, "_engine_heads", return_value=[]):
            got = resolve.find("fa", "کتیبها", sources=["fa.wiktionary"], analyze=False)
        self.assertEqual([(c["headword"], c["how"][-1]["step"], c["depth"]) for c in got],
                         [("کتاب", "bilingual-form", resolve.FORM)])
        self.assertIn("a test spelling", got[0]["how"][-1]["detail"])

    def test_only_a_spelling_that_differs_in_its_marks(self):
        # Hindi मंज़िल -> मंजिल (the nukta) is the same letters; Arabic سيد -> سئد (ئ for ي) or Chinese 路 -> 𰉣 is not
        self.assertTrue(resolve._marks_only("मंज़िल", "मंजिल"))
        self.assertTrue(resolve._marks_only("इंतज़ार", "इंतजार"))
        self.assertFalse(resolve._marks_only("سيد", "سئد"))
        self.assertFalse(resolve._marks_only("路", "𰉣"))

    def test_the_engine_dictionary_answers_exactly_what_look_up_finds(self):
        # step 2: the engine's candidates are look_up's own hits, in its order, each with how look_up reached it
        answers = {"کتاب‌ها": {"words": [{"hits": [{"entry": 7, "headword": "کتاب", "note": ""}],
                                          "via": "without the plural ها", "kind": "affix"}]},
                   "کتاب": {"words": [{"hits": [{"entry": 7, "headword": "کتاب", "note": ""}],
                                       "via": "as written", "kind": "surface"}]},
                   "میدهد": {"words": [{"hits": [{"entry": 9, "headword": "دادن", "note": "present"}],
                                        "via": "as written", "kind": "surface"}]}}
        with mock.patch.object(resolve, "_sources", return_value=[("fa", "engine", None, mock.MagicMock())]), \
             mock.patch.object(resolve.lookup, "look_up", side_effect=lambda c, w, **k: answers.get(w, {"words": []})):
            got = lambda w: [(c["id"], c["headword"], c["depth"], c["how"][0]["step"]) for c in resolve.find("fa", w)]
            self.assertEqual(got("کتاب"), [(7, "کتاب", 0, "as-written")])
            self.assertEqual(got("کتاب‌ها"), [(7, "کتاب", 4, "peel")])
            self.assertEqual(got("میدهد"), [(9, "دادن", 2, "form-row")])
            self.assertEqual(got("هیچ"), [])

    def test_a_derived_head_puts_the_word_it_comes_from_first_and_says_so(self):
        # the coordinator's ruling 4 (Turkish -mA): a head that ends as the data says and whose base (+ "add") is an
        # entry of the same source gives that entry first, labelled, and keeps its own second; data, not a word list
        rows = [{"ends": "ن", "add": "ی", "label": "a verbal noun of {to}"}]
        with mock.patch.object(resolve, "derived", return_value=rows):
            got = resolve.find("fa", "می" + ZW + "دهد", analyze=False)       # a form row of دادن
            # دادن + ی is no entry: nothing is added
            self.assertEqual([c["headword"] for c in got], ["دادن"])
        os.remove(owndict.path_for("fa.wiktionary"))
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word in ("خوردن", "خوردنی"):
            w.add({"word": word, "pos": "noun", "senses": [sense("خوراک.")]})
        w.form("خوردنش", "خوردن", ["possessive"])
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        resolve._LEMMAS.clear()
        with mock.patch.object(resolve, "derived", return_value=rows):
            got = resolve.find("fa", "خوردنش", analyze=False)
        self.assertEqual([(c["headword"], c["how"][-1]["step"], c["how"][-1]["detail"]) for c in got],
                         [("خوردنی", "derived", "a verbal noun of خوردنی"), ("خوردن", "form-row",
                                                                             got[1]["how"][-1]["detail"])])

    def test_a_safe_reduction_is_tried_where_another_dictionary_holds_the_word_and_says_so(self):
        # the coordinator's ruling (12-25): another dictionary holds کتابها as written, so the guarded peel stops; a rule
        # marked safe in the data is still tried in this source, and its candidate carries the rule's label
        def rules(L, safe):
            return {"affixes": [{"suffix": "ها", "note": "the plural ها taken off", "safe": safe,
                                 "label": "{stem}, with {affix}"}]}
        for safe, want in ((True, [("کتاب", "کتاب, with ها")]), (False, [])):
            with mock.patch.object(resolve, "_sources", side_effect=lambda code, s: [
                     ("fa", "engine", None, mock.MagicMock())] + [
                     ("fa." + x["key"], "own", x, c) for x, c in owndict._open("fa")]), \
                 mock.patch.object(resolve, "_engine", return_value=[]), \
                 mock.patch.object(resolve, "_engine_heads", return_value=[(1, "کتابها")]), \
                 mock.patch.object(resolve, "_engine_form_heads", return_value=[]), \
                 mock.patch.object(resolve.lookup, "rules", side_effect=lambda L: rules(L, safe)):
                got = resolve.find("fa", "کتابها", analyze=False)
            self.assertEqual([(c["headword"], c.get("label")) for c in got], want)

    def test_a_rule_listed_unsafe_and_safe_is_safe(self):
        # M8 (round one of the owner's order, 12-25 evening): a language may list the same ending twice, once in its
        # unsafe group and once in its safe one (Italian -mi, -lo, -vi); the routes keep the first rule that makes a
        # form, so the safe one was never seen and trovarmi found nothing where the bilingual dictionary holds it
        def rules(L):
            r = {"suffix": "ها", "note": "the plural ها taken off", "label": "{stem}, with {affix}"}
            return {"affixes": [dict(r, safe=False), dict(r, safe=True)]}
        with mock.patch.object(resolve, "_sources", side_effect=lambda code, s: [
                 ("fa", "engine", None, mock.MagicMock())] + [
                 ("fa." + x["key"], "own", x, c) for x, c in owndict._open("fa")]), \
             mock.patch.object(resolve, "_engine", return_value=[]), \
             mock.patch.object(resolve, "_engine_heads", return_value=[(1, "کتابها")]), \
             mock.patch.object(resolve, "_engine_form_heads", return_value=[]), \
             mock.patch.object(resolve.lookup, "rules", side_effect=rules):
            got = resolve.find("fa", "کتابها", analyze=False)
        self.assertEqual([(c["headword"], c.get("label")) for c in got], [("کتاب", "کتاب, with ها")])

    def test_a_spelling_that_is_one_of_several_is_a_guess_and_says_so(self):
        # a variant whose why says "one of several" (a merged Chinese character) sits at the peel's depth, labelled
        with mock.patch.object(resolve, "_variants",
                               return_value=[("کتاب", "script: the simplified spelling, one of several: X Y")]):
            got = resolve.find("fa", "کتیب", analyze=False)
        self.assertEqual([(c["headword"], c["depth"], c.get("label")) for c in got],
                         [("کتاب", resolve.PEEL, "script: the simplified spelling, one of several: X Y")])

    def test_a_page_that_sends_to_several_is_one_of_several(self):
        # zh.wiktionary's soft redirect 还 -> 還, 不, 否 ...: not one redirect but several guesses, each labelled
        owndict_path = owndict.path_for("fa.wiktionary")
        os.remove(owndict_path)
        w = owndict.Writer(owndict_path, "fa")
        for word in ("قانون", "قاعده", "دستور"):
            w.add({"word": word, "pos": "noun", "senses": [sense("x.")]})
        w.redirect("نامه", "قانون")
        w.redirect("قانونی", "قاعده")
        w.redirect("قانونی", "دستور")
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        one = resolve.find("fa", "نامه", analyze=False)
        self.assertEqual([(c["headword"], c["depth"], c.get("label")) for c in one], [("قانون", resolve.AS_WRITTEN, None)])
        got = resolve.find("fa", "قانونی", analyze=False)
        self.assertEqual(sorted((c["headword"], c["depth"]) for c in got),
                         [("دستور", resolve.PEEL), ("قاعده", resolve.PEEL)])
        self.assertTrue(all(c["label"].startswith("one of several:") for c in got))
        # the reader asked for the word as written (via_forms=False) still gives the pages it redirects to, labelled
        # (the present reader gives them; zh 你们 -> 你們, 妳們 was lost, 12-25)
        with mock.patch.object(resolve, "OWN_READER", True):
            es = owndict.entries("fa", "قانونی", via_forms=False)
        self.assertEqual(sorted(e["headword"] for e in es), ["دستور", "قاعده"])
        self.assertTrue(all(e["how"][-1]["step"] == "redirect" for e in es))

    def test_a_pointer_leads_to_the_entry_it_names_and_keeps_its_own(self):
        # «جِ قانون»: the plural's own line stays, and قانون is reached from it
        self.assertEqual(self.found("قوانین"), [("fa.wiktionary", "قوانین", 0, ["as-written"]),
                                                ("fa.wiktionary", "قانون", 0, ["as-written", "pointer"])])
        self.assertEqual(self.found("نگه")[1][1], "نگاه")

    def test_the_peel_finds_an_inflected_form_and_never_peels_a_known_word(self):
        got = self.found("کتاب" + ZW + "ها")
        self.assertEqual([(h, s[-1]) for _src, h, _d, s in got], [("کتاب", "peel")])
        # آسان is a word as written: it is not explained away as آس with an ending
        self.assertEqual([h for _src, h, _d, _s in self.found("آسان")], ["آسان"])

    def test_the_peel_asks_a_rules_part_of_speech_as_lookup_does(self):
        # the forms lane's glide row for بیاموزید (pos verb) also took بی‌انگیزه -> انگیزه, a noun (12-25): a rule
        # that names its parts of speech lands only on an entry of one of them
        import lookup
        for pos, want in ((["verb"], []), (["noun"], ["کتاب"]), ([], ["کتاب"])):
            route = lookup.Route("کتاب", "a test ending", "suffix", {"suffix": "زز", "pos": pos}, "کتابزز")
            with mock.patch.object(lookup, "_routes", side_effect=lambda f, L, route=route: [route] if f == "کتابزز" else []):
                self.assertEqual([h for _s, h, _d, _st in self.found("کتابزز", analyze=False)], want, pos)

    def test_a_peel_refused_as_written_tries_the_form_rows(self):
        # بینداز -> انداز: a noun entry as written, refused by the verb's rule, and a form row of the verb انداختن
        # (the forms lane, 12-25): the form rows are tried once the part of speech empties the written hits
        import lookup
        route = lookup.Route("کتاب", "a test ending", "suffix", {"suffix": "زز", "pos": ["verb"]}, "کتابزز")
        verb = resolve._cand("fa.wiktionary", "fa.wiktionary:9", "دادن", [{"step": "form-row", "detail": ""}], 2)
        with mock.patch.object(lookup, "_routes", side_effect=lambda f, L: [route] if f == "کتابزز" else []), \
             mock.patch.object(resolve, "_forms", side_effect=lambda code, key, kind, x, c, form, engine, how0:
                               [dict(verb)] if form == "کتاب" else []), \
             mock.patch.object(resolve, "_pos_of", side_effect=lambda kind, c, cd, engine:
                               "verb" if cd["headword"] == "دادن" else "noun"):
            self.assertEqual([h for _s, h, _d, _st in self.found("کتابزز", analyze=False)], ["دادن"])

    def test_nothing_found_is_an_empty_answer(self):
        self.assertEqual(resolve.find("fa", "زززز"), [])
        self.assertEqual(resolve.find("fa", ""), [])

    def test_the_present_reader_is_unchanged_while_the_switch_is_off(self):
        self.assertFalse(resolve.new_lookup("fa"))
        self.assertEqual([e["headword"] for e in owndict.entries("fa", "کتاب" + ZW + "ها")], [])
        with mock.patch.object(resolve, "OWN_READER", True):
            self.assertEqual([(e["headword"], e["via"]) for e in owndict.entries("fa", "کتاب" + ZW + "ها")],
                             [("کتاب", "peel")])



class AWordThatIsAlsoAForm(Own):
    """French est is a word (east) and a form row of être; the present reader gives both (via_forms), and the
    resolver must too: a form row is the dictionary's own statement, not a guess, so a word found as written keeps
    the lemmas its source says it is a form of where the caller asks for forms (forms_too; owndict.entries with
    via_forms, 12-25: est -> être, ist -> sein, ha -> avere, sono -> essere were lost under the stop rule)."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        w = owndict.Writer(owndict.path_for("fr.wiktionary"), "fr")
        for word, gloss in (("est", "Point cardinal."), ("être", "Exister."), ("maison", "Bâtiment.")):
            w.add({"word": word, "pos": "noun" if word != "être" else "verb", "senses": [sense(gloss)]})
        w.form("est", "être", ["third-person", "singular", "present"])
        w.form("maisons", "maison", ["plural"])
        w.close({"name": "French Wiktionary", "rules": "3", "language": "fr"})

    def heads(self, form, **kw):
        return sorted((c["headword"], c["how"][-1]["step"]) for c in resolve.find("fr", form, analyze=False, **kw))

    def test_the_form_rows_come_beside_the_word_when_asked(self):
        self.assertEqual(self.heads("est"), [("est", "as-written")])
        self.assertEqual(self.heads("est", forms_too=True), [("est", "as-written"), ("être", "form-row")])
        self.assertEqual(self.heads("maisons", forms_too=True), [("maison", "form-row")])
        self.assertEqual(self.heads("maison", forms_too=True), [("maison", "as-written")])
        # beside a word, the source's own form rows only: never the engine's tables (haben, a form of 8,466 verbs)
        with mock.patch.object(resolve, "_engine_form_heads", return_value=[(1, "maison", "")]):
            self.assertEqual(self.heads("est", forms_too=True), [("est", "as-written"), ("être", "form-row")])

    def test_the_reader_through_the_resolver_gives_what_the_present_reader_gives(self):
        for vf in (True, False):
            present = sorted((e["headword"], e["via"]) for e in owndict.entries("fr", "est", via_forms=vf))
            with mock.patch.object(resolve, "OWN_READER", True):
                through = sorted((e["headword"], e["via"]) for e in owndict.entries("fr", "est", via_forms=vf))
            self.assertEqual(through, present, vf)


class TheAnalyzersLemmaIsOfOneToken(unittest.TestCase):
    """The analyzer's lemma is the form's only where it reads the form as ONE token: a form it cuts into several is
    several words, and no piece's lemma is its own (the read of 12-25: Japanese 前妻殺し -> 前, 大嘘つきだ -> だ, Chinese
    不可能 -> 不, 那次 -> 次: 29 of the 37 wrong).  One token keeps its readings and its syntactic words (Arabic
    وبكتابه: و + كتاب + ه)."""

    def lemmas(self, tokens):
        import analyzer
        resolve._LEMMAS.clear()
        with mock.patch.object(analyzer, "available", return_value=True), \
             mock.patch.object(analyzer, "analyze", return_value=None), \
             mock.patch.object(analyzer, "to_plain", return_value={"tokens": tokens}):
            return resolve._lemmas("ja", "前妻殺し")

    def test_several_tokens_are_several_words(self):
        self.assertEqual(self.lemmas([{"candidates": [{"lemma": "前"}]}, {"candidates": [{"lemma": "妻"}]},
                                      {"candidates": [{"lemma": "殺す"}]}]), [])

    def test_one_token_keeps_its_readings_and_its_words(self):
        self.assertEqual(self.lemmas([{"candidates": [{"lemma": "殺す"}, {"lemma": "殺し"}]}]), ["殺す", "殺し"])
        self.assertEqual(self.lemmas([{"candidates": [], "words": [{"lemma": "و"}, {"lemma": "كتاب"}]}]),
                         ["و", "كتاب"])

    def test_the_analyzers_own_choice_comes_first(self):
        # Arabic عمره: the candidates list عَمَرَ (a verb) first, the analyzer SELECTS عُمْر (age) -- the read of 12-25
        # found the selection right in 7 of 8 Arabic forms whose first candidate was wrong (يَد, رَأَى, قَلْم, لَعْق ...)
        self.assertEqual(self.lemmas([{"candidates": [{"lemma": "عَمَرَ"}, {"lemma": "عَمَّرَ"}], "words": [{"lemma": "عُمْر"}],
                                       "selection": {"lemma": "عُمْر"}}])[:1], ["عُمْر"])
        self.assertEqual(self.lemmas([{"candidates": [{"lemma": "بَيْد"}], "words": [{"lemma": "يَد"}]}])[:1], ["يَد"])


class TheEnginesFormRowKeepsItsPartOfSpeech(Own):
    """The engine's form row says which word a form is, part of speech and all: النمر is a form of نمر, a NOUN; the own
    source reached from it through an unvowelled fold must be that word, never a verb whose form folds the same (نَمُرُّ
    "we pass", of أَمَرَّ).  The read of 12-25: Arabic 10 of 28 wrong landings by this step (قال -> قِلْي, عالية -> عَالَ)."""

    def setUp(self):
        super().setUp()
        import sqlite3
        w = owndict.Writer(owndict.path_for("ar.wiktionary"), "ar")
        w.add({"word": "أَمَرَّ", "pos": "verb", "senses": [sense("جعله يمر.")]})
        w.add({"word": "كِتَاب", "pos": "noun", "senses": [sense("مجموعة صحف.")]})
        w.form("نَمُرُّ", "أَمَرَّ", ["first-person", "plural"])
        w.form("كِتَابٌ", "كِتَاب", ["nominative"])
        w.close({"name": "Arabic Wiktionary", "rules": "3", "language": "ar"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'نمر', 'noun'), (2, 'كتابة', 'noun'), (3, 'كتابٌ', '');"
            "INSERT INTO form VALUES ('النمر', 1, 'definite'), ('الكتاب', 3, 'definite');")
        self.own = sqlite3.connect(owndict.path_for("ar.wiktionary"))
        self.x = owndict.declared("ar.wiktionary")[1]

    def heads(self, form):
        return [c["headword"] for c in resolve._forms("ar", "ar.wiktionary", "own", self.x, self.own, form, self.engine, [])]

    def test_a_verb_never_answers_for_the_engines_noun(self):
        self.assertEqual(self.heads("النمر"), [])

    def test_a_head_of_no_stated_part_of_speech_is_not_refused(self):
        self.assertEqual(self.heads("الكتاب"), ["كِتَاب"])


class AWordWrittenBareIsTheEntryWrittenSo(Own):
    """A step that reaches a word written bare -- the stem the peel leaves, the head a bilingual form row names -- meets,
    through the fold, every entry of the same letters: the one written exactly so and those that carry marks the word
    does not (vowel signs, a sukun).  Where one is written exactly so, the marked ones are other words: Persian دلمان
    is دل, heart, never دُل, bucket; رفتم, a form of رفتن, to go, never رُفْتَن, to sweep (Persian's record, open causes of
    12-25).  Where none is written so, the marked ones answer, as before; the form itself as written is not touched."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("دل", "noun"), ("دُل", "noun"), ("سَر", "noun"), ("رفتن", "verb"), ("رُفْتَن", "verb"),
                          ("خُفْتَن", "verb")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'رفتن', 'verb'), (2, 'خفتن', 'verb');"
            "INSERT INTO form VALUES ('رفتم', 1, 'first-person past'), ('خفتم', 2, 'first-person past');")
        self.own = sqlite3.connect(owndict.path_for("fa.wiktionary"))
        self.x = owndict.declared("fa.wiktionary")[1]

    def heads(self, form):
        return sorted(c["headword"] for c in resolve.find("fa", form, analyze=False, sources=["fa.wiktionary"]))

    def test_the_stem_the_peel_leaves(self):
        self.assertEqual(self.heads("دلمان"), ["دل"])
        self.assertEqual(self.heads("سرمان"), ["سَر"])          # none written so: the marked one answers

    def test_the_head_a_bilingual_form_row_names(self):
        got = lambda f: [c["headword"] for c in resolve._forms("fa", "fa.wiktionary", "own", self.x, self.own, f,
                                                                 self.engine, [])]
        self.assertEqual(got("رفتم"), ["رفتن"])
        self.assertEqual(got("خفتم"), ["خُفْتَن"])            # none written so: the marked one answers

    def test_the_form_itself_as_written_is_not_touched(self):
        self.assertEqual(self.heads("دل"), ["دل", "دُل"])

    def test_only_where_the_editions_data_says_its_titles_are_bare(self):
        # lib/lang/fa.ownwiki.json "bare_title_is_its_word"; an edition that titles words with their marks (Arabic)
        # says nothing, and its lookup is unchanged
        self.assertTrue(resolve.written_so("fa"))
        for code in ("ar", "hi", "ca", "zh", "it"):
            self.assertFalse(resolve.written_so(code), code)
        with mock.patch.dict(resolve._WRITTEN_SO, {"fa": False}):
            self.assertEqual(self.heads("دلمان"), ["دل", "دُل"])


class TheBilingualDictionaryAndTheAnalyzerSayWhichWord(Own):
    """Persian's first fresh read in sentences (seed 1227, 2026-12-25): 8 of 60 wrong for both readers. Four of
    them by properties the data names (lib/lang/fa.lookup.json "resolve"):
    - the bilingual dictionary holds the form as a word of its own (کمان, bow): in an own source that lacks it, the
      analyzer's lemma of another word (کم) does not answer; its form rows, and the bilingual one's, still do;
    - a bilingual form row that is no word written alone (a present stem: سرش -> سرشتن) is not followed;
    - where the form rows lead to several words, the analyzer's lemma, written as the dictionary writes its words
      (UDPipe's کشید#کش is کشیدن), says which (کشید is کشیدن, never کشتن); a lemma that names none changes nothing;
    - a pointer is followed only from an entry titled as the form is, where there is one (اگر, if: never آگر's
      pointer to آگور, brick)."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos, gloss in (("خواندن", "verb", "قرائت کردن."), ("کم", "adj", "اندک."), ("سرشتن", "verb", "آغشتن."),
                                 ("توانستن", "verb", "قادر بودن."), ("رفتن", "verb", "شدن."),
                                 ("کشتن", "verb", "بی جان کردن."), ("کشیدن", "verb", "بردن به سوی خود."),
                                 ("کردن", "verb", "انجام دادن."), ("اگر", "conj", "حرف شرط."),
                                 ("آگر", "noun", "نک آگور"), ("آگور", "noun", "خشت پخته.")):
            w.add({"word": word, "pos": pos, "senses": [sense(gloss)]})
        w.form("کمها", "کم", ["plural"])
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'خونین', 'adj'), (2, 'خواندن', 'verb'), (3, 'کمان', 'noun'),"
            " (4, 'سرشتن', 'verb'), (5, 'توانستن', 'verb'), (6, 'رفتن', 'verb'), (7, 'کشتن', 'verb'),"
            " (8, 'کشیدن', 'verb'), (9, 'کمها', 'noun');"
            "INSERT INTO form VALUES ('خونین', 2, 'aorist indicative plural second-person'), ('سرش', 4, 'present stem'),"
            " ('تونی', 5, 'error-unrecognized-form indicative'), ('رفت', 6, 'past stem'),"
            " ('رفت', 6, 'indicative past singular third-person'), ('کشید', 7, 'aorist indicative plural second-person'),"
            " ('کشید', 8, 'past stem'), ('کشید', 8, 'indicative past singular third-person');")
        own = [s for s in resolve._sources("fa", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("fa", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)
        e = mock.patch.object(resolve, "_engine", return_value=[])     # the engine's own answer is not read here
        e.start()
        self.addCleanup(e.stop)

    def heads(self, form, lemmas=None):
        with mock.patch.object(resolve, "_lemmas", return_value=resolve.as_written_lemmas("fa", lemmas or [], form)):
            return sorted(c["headword"] for c in resolve.find("fa", form, analyze=lemmas is not None,
                                                             sources=["fa.wiktionary"]))

    def test_a_word_of_the_bilingual_dictionary_takes_no_deeper_step(self):
        self.assertEqual(self.heads("کمان", ["کم"]), [])
        self.assertEqual(self.heads("کمها", ["کم"]), ["کم"])    # its own form rows still answer
        self.assertEqual(self.heads("خونین"), ["خواندن"])       # and the bilingual dictionary's: its own statement

    def test_a_form_row_that_is_no_word_written_alone(self):
        self.assertEqual(self.heads("سرش"), [])
        self.assertEqual(self.heads("رفت"), ["رفتن"])           # its other row is a word: it answers

    def test_the_analyzers_lemma_says_which_of_the_form_rows(self):
        self.assertEqual(self.heads("کشید"), ["کشتن", "کشیدن"])
        self.assertEqual(self.heads("کشید", ["کشید#کش"]), ["کشیدن"])
        self.assertEqual(self.heads("کشید", ["نوشید#نكش"]), ["کشتن", "کشیدن"])   # naming none of them: no change

    def test_a_pointer_only_from_the_entry_titled_as_the_form(self):
        self.assertEqual(self.heads("اگر"), ["آگر", "اگر"])     # the form as written: both titles, as before


class TheAnalyzersLemmaAsTheDictionaryHeadsIt(Own):
    """UDPipe writes a Persian verb's lemma as its two stems joined by # (کرد#کن); the dictionaries head a verb by its
    infinitive, the past stem with -ن (کردن).  The analyzer's step derives the head from the lemma before it looks
    (lib/lang/fa.lookup.json "analyzer_lemma"): نکن, می‌کردم, a prefixed verb (برگشتم), a light verb (کردم of صحبت
    کردم) meet کردن, برگشتن.  A lemma none of whose stems the form holds is the analyzer's misreading out of its
    sentence (شوند read as کرد#کن) and gives nothing; so does one whose past stem the form lacks and whose present
    stem the bilingual dictionary does not name as that verb's (نکشید read as نوشید#نكش)."""

    READ = {"نکن": "کرد#کن", "می" + ZW + "کردم": "کرد#کن", "برگشتم": "برگشت#برگرد", "کردم": "کرد#کن",
            "شوند": "کرد#کن", "نکشید": "نوشید#نكش", "بذارید": "داشت#بذار"}

    def setUp(self):
        super().setUp()
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        self.addCleanup(resolve._LEMMAS.clear)
        self.addCleanup(resolve._UPOS.clear)
        for name, f in (("available", lambda code: True), ("analyze", lambda code, form: form),
                        ("to_plain", lambda form: {"tokens": [{"selection": {"lemma": self.READ.get(form)},
                                                               "words": [{"lemma": self.READ.get(form), "upos": "VERB"}],
                                                               "candidates": []}]})):
            p = mock.patch.object(analyzer, name, side_effect=f)
            p.start()
            self.addCleanup(p.stop)
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word in ("کردن", "برگشتن"):
            w.add({"word": word, "pos": "verb", "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        import sqlite3
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'کردن', 'verb'), (2, 'کشیدن', 'verb');"
            "INSERT INTO form VALUES ('کن', 1, 'present stem'), ('کش', 2, 'present stem');")
        own = [x for x in resolve._sources("fa", None) if x[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            x for x in [("fa", "engine", None, self.engine)] + own if sources is None or x[0] in sources])
        q.start()
        self.addCleanup(q.stop)
        e = mock.patch.object(resolve, "_engine", return_value=[])
        e.start()
        self.addCleanup(e.stop)

    def heads(self, form):
        return [(c["headword"], c["how"][0]["step"]) for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_the_lemma_is_derived_as_the_dictionary_heads_it(self):
        for form in ("نکن", "می" + ZW + "کردم", "کردم"):
            self.assertEqual(self.heads(form), [("کردن", "analyzer")], form)
        self.assertEqual(self.heads("برگشتم"), [("برگشتن", "analyzer")])

    def test_a_lemma_whose_stems_the_form_does_not_hold_gives_nothing(self):
        for form in ("شوند", "نکشید", "بذارید"):        # nor its past stem, nor a present stem of that head
            self.assertEqual(resolve._lemmas("fa", form), [], form)


class TheAnalyzersReadingChoosesAmongHomographs(Own):
    """Where a step reaches several homographs -- a form row's head (Italian hai -> avere, the verb and the noun), the
    word left after an elision or a clitic (French j'achète -> achète, the insect, and acheter), a variant spelling's
    entry and its form rows (Spanish fria -> fría, a beer, and frío) -- the analyzer's reading of that word keeps the
    entries of the lemma it names, of its part of speech.  Where it names as a determiner a lemma whose only entries
    here are nouns (Spanish mis read as the determiner mi, the entry the note mi), those entries are another word and
    give way; a pronoun says nothing (out of its sentence UDPipe reads Italian dorsi as the pronoun dorso).  Where it names nothing that
    fits, nothing changes.  The language's data switches it on (lib/lang/<code>.lookup.json "resolve":
    "analyzer_chooses"): the reads of 12-25, French, Italian, Spanish, Catalan, Turkish, German."""

    READ = {"hai": [("avere", "AUX")], "achète": [("acheter", "VERB")], "mis": [("mi", "DET")],
            "fría": [("frío", "ADJ")], "yemem": [("yemek", "VERB"), ("yeme", "NOUN")]}

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        self.addCleanup(resolve._LEMMAS.clear)
        self.addCleanup(resolve._UPOS.clear)
        read = lambda form: {"tokens": [{"selection": {"lemma": (self.READ.get(form) or [(None, "")])[0][0]},
                                         "words": [{"lemma": l, "upos": u} for l, u in self.READ.get(form, [])[:1]],
                                         "candidates": [{"lemma": l, "upos": u} for l, u in self.READ.get(form, [])[1:]]}]}
        for name, f in (("available", lambda code: True), ("analyze", lambda code, form: form), ("to_plain", read)):
            p = mock.patch.object(analyzer, name, side_effect=f)
            p.start()
            self.addCleanup(p.stop)
        for code, rows, forms in (
                ("it", (("avere", "noun"), ("avere", "verb")), (("hai", "avere"),)),
                ("fr", (("achète", "noun"), ("acheter", "verb")), (("achète", "acheter"),)),
                ("es", (("mi", "noun"), ("fría", "noun"), ("frío", "adj")), (("fría", "frío"),)),
                ("tr", (("yemek", "noun"), ("yemek", "verb"), ("yeme", "noun")), (("yemem", "yemek"), ("yemem", "yeme")))):
            w = owndict.Writer(owndict.path_for("%s.wiktionary" % code), code)
            for row in rows:
                word, pos = row[:2]
                w.add({"word": word, "pos": pos, "senses": [sense(row[2] if len(row) > 2 else "%s, %s." % (word, pos))]})
            for f, lemma in forms:
                w.form(f, lemma, [])
            w.close({"name": "Wiktionary", "rules": "2", "language": code})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'mi', 'noun');"
            "INSERT INTO form VALUES ('mis', 1, 'plural');")
        real = resolve._sources
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            x for x in [(code, "engine", None, self.engine)] + [y for y in real(code, None) if y[1] == "own"]
            if sources is None or x[0] in sources])
        q.start()
        self.addCleanup(q.stop)
        e = mock.patch.object(resolve, "_engine", return_value=[])
        e.start()
        self.addCleanup(e.stop)

    def pos(self, code, form, **kw):
        got = resolve.find(code, form, sources=["%s.wiktionary" % code], forms_too=True, **kw)
        own = dict(owndict._open(code) and [("%s.%s" % (code, x["key"]), c) for x, c in owndict._open(code)])
        return sorted((c["headword"], own[c["source"]].execute("SELECT pos FROM entry WHERE id = ?", (
            int(str(c["id"]).rsplit(":", 1)[1]),)).fetchone()[0]) for c in got)

    def test_a_form_rows_homographs(self):
        self.assertEqual(self.pos("it", "hai"), [("avere", "verb")])
        self.assertEqual(self.pos("tr", "yemem"), [("yeme", "noun"), ("yemek", "verb")])

    def test_the_word_left_after_an_elision(self):
        self.assertEqual(self.pos("it", "l'hai"), [("avere", "verb")])
        self.assertEqual(self.pos("fr", "j'achète"), [("acheter", "verb")])

    def test_a_variant_spelling_and_its_form_rows(self):
        with mock.patch.object(resolve, "_variants", side_effect=lambda code, w: [("fría", "accent")] if w == "fria" else []):
            self.assertEqual(self.pos("es", "fria"), [("frío", "adj")])

    def test_a_lemma_of_the_other_class_is_another_word(self):
        self.assertEqual(self.pos("es", "mis"), [])
        with mock.patch.dict(self.READ, {"mis": [("mi", "PRON")]}):
            resolve._LEMMAS.clear()
            resolve._UPOS.clear()
            self.assertEqual(self.pos("es", "mis"), [("mi", "noun")])

    def test_without_the_analyzer_nothing_changes(self):
        self.assertEqual(self.pos("it", "hai", analyze=False), [("avere", "noun"), ("avere", "verb")])

    def test_only_where_the_languages_data_says_so(self):
        for code in ("ar", "hi", "zh", "ja"):
            self.assertFalse(resolve.rules(code).get("analyzer_chooses"), code)


class ACompoundIsNotAFormOfItsLastPart(Own):
    """German hiervon is hier + von: the bilingual dictionary holds it as a word (an adverb) and also gives a form row
    naming von, its last part.  Where the dictionary holds the form as a word, a form row whose head is the form's own
    tail, the rest a word before it, is the compound's last part, not the word it is a form of (lib/lang/de.lookup.json
    "resolve": "compound_tail_is_no_form"; the read of 12-25)."""

    def setUp(self):
        super().setUp()
        import sqlite3
        w = owndict.Writer(owndict.path_for("de.wiktionary"), "de")
        for word, pos in (("von", "prep"), ("hier", "adv"), ("Haus", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("%s." % word)]})
        w.close({"name": "Wiktionary", "rules": "2", "language": "de"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'von', 'prep'), (2, 'hiervon', 'adv'), (3, 'Haus', 'noun');"
            "INSERT INTO form VALUES ('hiervon', 1, 'error-unrecognized-form'), ('Hauses', 3, 'genitive');")
        self.own = sqlite3.connect(owndict.path_for("de.wiktionary"))
        self.x = owndict.declared("de.wiktionary")[1]

    def heads(self, form):
        return [c["headword"] for c in resolve._forms("de", "de.wiktionary", "own", self.x, self.own, form, self.engine, [])]

    def test_the_last_part_is_not_the_word(self):
        self.assertEqual(self.heads("hiervon"), [])
        self.assertEqual(self.heads("Hauses"), ["Haus"])      # an ending is no word: the form row answers


class TheAnalyzersReadingOfTheWordAsItselfChooses(Own):
    """The analyzer's reading of a word as ITSELF chooses among the homographs a step reached, as its reading of it as
    another lemma does (TheAnalyzersReadingChoosesAmongHomographs): French équipe, left by l'équipe, is a noun of
    its own and a form of the verb équiper; read as the noun équipe, that entry alone answers (the reads of seed
    1229: l'équipe -> équiper, l'origine -> originer, l'armée -> armer and armé, Catalan l'estat -> estar, Italian
    l'attesa -> atteso).  Where it reads the word as another lemma (ai: avoir, the auxiliary), that one's entries
    alone.  Only after a peel rule of a class the language names (rules' "analyzer_itself_after": French, Catalan,
    Italian, "elision"): a pronoun after a hyphen marks a verb, which the word read alone takes for a noun
    (téléphone-moi, read téléphone, never loses téléphoner)."""

    READ = {"équipe": [("équipe", "NOUN")], "ai": [("avoir", "AUX")],
            "Lane": [("Lan", "ADJ")], "LAN": [("LAN", "PROPN")]}
    ROWS = (("fr", (("équipe", "noun"), ("équiper", "verb"), ("avoir", "noun"), ("avoir", "verb"), ("ai", "noun")),
             (("équipe", "équiper"), ("ai", "avoir"))),
            ("de", (("LAN", "abbrev"),), ()))

    def setUp(self):
        super().setUp()
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        self.addCleanup(resolve._LEMMAS.clear)
        self.addCleanup(resolve._UPOS.clear)
        read = lambda form: {"tokens": [{"selection": {"lemma": l}, "words": [{"lemma": l, "upos": u}]}
                                        for l, u in self.READ.get(form, [])]}
        for name, f in (("available", lambda code: True), ("analyze", lambda code, form: form), ("to_plain", read)):
            p = mock.patch.object(analyzer, name, side_effect=f)
            p.start()
            self.addCleanup(p.stop)
        for code, rows, forms in self.ROWS:
            w = owndict.Writer(owndict.path_for("%s.wiktionary" % code), code)
            for row in rows:
                word, pos = row[:2]
                w.add({"word": word, "pos": pos, "senses": [sense(row[2] if len(row) > 2 else "%s, %s." % (word, pos))]})
            for f, lemma in forms:
                w.form(f, lemma, [])
            w.close({"name": "Wiktionary", "rules": "2", "language": code})
        e = mock.patch.object(resolve, "_engine", return_value=[])
        e.start()
        self.addCleanup(e.stop)

    def pos(self, code, form, **kw):
        got = resolve.find(code, form, sources=["%s.wiktionary" % code], forms_too=True, **kw)
        own = dict(("%s.%s" % (code, x["key"]), c) for x, c in owndict._open(code))
        return sorted((c["headword"], own[c["source"]].execute("SELECT pos FROM entry WHERE id = ?", (
            int(str(c["id"]).rsplit(":", 1)[1]),)).fetchone()[0]) for c in got)

    def test_the_word_read_as_itself(self):
        self.assertEqual(self.pos("fr", "l'équipe"), [("équipe", "noun")])

    def test_the_word_read_as_another_lemma(self):
        self.assertEqual(self.pos("fr", "l'ai"), [("avoir", "verb")])

    def test_never_after_a_pronoun_after_a_hyphen(self):
        self.assertEqual(self.pos("fr", "équipe-moi"), [("équipe", "noun"), ("équiper", "verb")])

    def test_without_the_analyzer_nothing_changes(self):
        self.assertEqual(self.pos("fr", "l'équipe", analyze=False), [("équipe", "noun"), ("équiper", "verb")])


class AnAbbreviationIsReachedOnlyAsWritten(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """An abbreviation, a symbol, a letter or an interjection does not inflect: the analyzer's lemma reaches one only
    where the lemma is the form itself.  Out of its sentence UDPipe takes German Lane for an adjective Lan, and the
    entry LAN, a local network, was offered for it (the reads of seed 1229: Lane -> LAN, Pen -> P, Khem -> KH, Abes
    -> AB, Amer -> am, Spanish RMS -> RM).  A closed class of the dictionaries' parts of speech, switched on with
    "analyzer_chooses"."""

    def test_no_abbreviation_through_another_lemma(self):
        self.assertEqual(self.pos("de", "Lane"), [])

    def test_the_abbreviation_as_written_stays(self):
        self.assertEqual(self.pos("de", "LAN"), [("LAN", "abbrev")])

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = None
    test_without_the_analyzer_nothing_changes = None


class ANameIsItsOwnLemma(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """A name is its own lemma: out of its sentence the analyzer reads German Jane as the name Jan, and Times as an
    adjective Tim, whose only entry is a name; neither answers (the reads of seed 1229: Jane -> Jan, Leone -> Leon,
    Italian Line -> Lina, Times -> Tim).  A common word's lemma still answers (Häusern -> Haus).  NOT mended by it: a
    name the analyzer reads as a verb (Spanish Iran -> ir), since a verb opening a sentence is written so too, and
    the analyzer alone answers for it (Italian Stava -> stare).  The language's data switches it on (rules'
    "analyzer_name_is_itself": French, Italian, Spanish, Catalan, German)."""

    READ = {"Iran": [("ir", "VERB")], "Jane": [("Jan", "PROPN")], "Times": [("Tim", "ADJ")],
            "Häusern": [("Haus", "NOUN")]}
    ROWS = (("es", (("ir", "verb"),), ()), ("de", (("Jan", "name"), ("Tim", "name"), ("Haus", "noun")), ()))

    def test_the_analyzers_name_is_no_lemma_of_another(self):
        self.assertEqual(self.pos("de", "Jane"), [])

    def test_no_names_entry_through_another_lemma(self):
        self.assertEqual(self.pos("de", "Times"), [])

    def test_a_common_words_lemma_answers(self):
        self.assertEqual(self.pos("de", "Häusern"), [("Haus", "noun")])

    def test_a_name_read_as_a_verb_is_not_mended(self):
        self.assertEqual(self.pos("es", "Iran"), [("ir", "verb")])

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = test_without_the_analyzer_nothing_changes = None


class TheEndingAfterANamesApostropheLeavesTheName(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """Turkish writes a name's ending after an apostrophe (Sisi'ye, to Sisi): the word left is the name itself, and it
    answers only as written, never through a form row (sisi, the accusative of sis, fog: the read of seed 1229).
    The language's data names the class of rules (rules' "peel_as_written": Turkish "name")."""

    READ = {}
    ROWS = (("tr", (("sis", "noun"), ("Ankara", "name")), (("sisi", "sis"),)),)

    def test_no_form_row_for_the_name(self):
        self.assertEqual(self.pos("tr", "Sisi'ye"), [])

    def test_the_name_as_written(self):
        self.assertEqual(self.pos("tr", "Ankara'ya"), [("Ankara", "name")])

    def test_the_word_without_an_apostrophe_keeps_its_form_rows(self):
        self.assertEqual(self.pos("tr", "sisi"), [("sis", "noun")])

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = test_without_the_analyzer_nothing_changes = None


class TheDoorShowsTheWordAsItsClassReadsIt(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """THE ORDER THE DICTIONARY DOOR SHOWS (quoted=True, the new lookup): the same entries, nothing lost, in an order a
    property gives (the read of seed 1231: 21 function words and auxiliaries answered by a homograph first, the right
    entry in the list).  Where the analyzer reads the typed word as a word of a CLOSED class (ADP, CCONJ, SCONJ, DET,
    PRON, AUX, PART), the entries of that lemma and class first (Spanish y: the conjunction before the letter; Italian
    sono: essere, the verb, before sono, the noun).  A letter's or a symbol's entry after every word's.  An entry
    written as the word before one reached through a spelling (Persian از before آز).  The lexicon (quoted=False, the
    glossing's) and the established lookup keep the dictionary's order."""

    READ = {"y": [("y", "CCONJ")], "sono": [("essere", "AUX")]}
    ROWS = (("es", (("y", "sym"), ("y", "cconj"), ("y", "adv")), ()),
            ("it", (("sono", "noun"), ("essere", "noun"), ("essere", "verb"), ("sapere", "noun"), ("sapere", "verb")),
             (("sono", "essere"),)),
            ("fa", (("آز", "noun"), ("از", "adp"), ("اگر", "sym"), ("آگر", "noun"), ("آما", "noun"), ("امّا", "sym")),
             ()),
            ("de", (("Schule", "noun"), ("schulen", "verb")), (("schule", "schulen"),)))

    def door(self, code, form, on=True, quoted=True):
        with resolve.reader(code, on):
            return [(e["headword"], e["pos"]) for e in owndict.entries(code, form, quoted=quoted)]

    def test_a_conjunction_before_the_letter(self):
        self.assertEqual(self.door("es", "y"), [("y", "cconj"), ("y", "adv"), ("y", "sym")])

    def test_an_auxiliary_by_its_verb(self):
        self.assertEqual(self.door("it", "sono")[0], ("essere", "verb"))

    def test_as_written_before_a_spelling(self):
        self.assertEqual(self.door("fa", "از"), [("از", "adp"), ("آز", "noun")])

    def test_a_spelling_of_marks_alone_before_one_that_changes_a_letter(self):
        # M17 (the read of seed 1233): اما typed alone, امّا (the same letters, a shadda added) before آما (the madda
        # fold: another letter)
        self.assertEqual(self.door("fa", "اما"), [("امّا", "sym"), ("آما", "noun")])

    def test_a_capital_is_no_spelling_the_door_can_tell(self):
        # schule typed in lower case: Schule (its capital folded) keeps its place before a form row
        self.assertEqual(self.door("de", "schule"), [("Schule", "noun"), ("schulen", "verb")])

    def test_a_word_tagged_as_a_symbol_is_no_letter(self):
        # Persian tags حرف, its function words, sym: اگر is no letter, and keeps its place
        self.assertEqual(self.door("fa", "اگر"), [("اگر", "sym"), ("آگر", "noun")])

    def test_a_content_word_keeps_the_dictionarys_order(self):
        self.assertEqual(self.door("it", "sapere"), [("sapere", "noun"), ("sapere", "verb")])

    def test_nothing_is_lost(self):
        for code, w in (("es", "y"), ("it", "sono"), ("fa", "از")):
            self.assertEqual(sorted(self.door(code, w)), sorted(self.door(code, w, quoted=False)))

    def test_the_lexicon_and_the_established_lookup_keep_the_order(self):
        self.assertEqual(self.door("es", "y", quoted=False), [("y", "sym"), ("y", "cconj"), ("y", "adv")])
        self.assertEqual(self.door("es", "y", on=False)[0], ("y", "sym"))

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = test_without_the_analyzer_nothing_changes = None


class AnAbbreviationOrALettersNameAfterEveryWord(TheDoorShowsTheWordAsItsClassReadsIt):
    """M12 (round one of the owner's order, 12-25 evening): typed alone, Italian ha showed the hectare's symbol before
    avere, Spanish ve the letter's name before ir and ver.  An abbreviation's entry, and one whose first sense the
    language's data names a letter's name (rules' "letter_name"), go after every word's, as a letter's already did."""

    READ = {}
    ROWS = (("it", (("ha", "abbrev"), ("avere", "verb")), (("ha", "avere"),)),
            ("es", (("ve", "noun", "Nombre de la letra v."), ("ir", "verb"), ("ver", "verb")),
             (("ve", "ir"), ("ve", "ver"))))

    def test_the_abbreviation_after_the_verb(self):
        self.assertEqual(self.door("it", "ha"), [("avere", "verb"), ("ha", "abbrev")])

    def test_the_letters_name_after_the_verbs(self):
        self.assertEqual(self.door("es", "ve"), [("ir", "verb"), ("ver", "verb"), ("ve", "noun")])

    def test_nothing_is_lost(self):
        for code, w in (("it", "ha"), ("es", "ve")):
            self.assertEqual(sorted(self.door(code, w)), sorted(self.door(code, w, quoted=False)))

    test_a_conjunction_before_the_letter = test_an_auxiliary_by_its_verb = test_as_written_before_a_spelling = None
    test_a_capital_is_no_spelling_the_door_can_tell = test_a_word_tagged_as_a_symbol_is_no_letter = None
    test_a_spelling_of_marks_alone_before_one_that_changes_a_letter = None
    test_a_content_word_keeps_the_dictionarys_order = test_the_lexicon_and_the_established_lookup_keep_the_order = None


class AWordTypedAloneLosesNoReading(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """A WORD TYPED ALONE AT THE DOOR LOSES NO READING (M6, the read of seed 1232 judged as a word typed alone): where
    a form's rows lead to several entries, the analyzer's reading of the BARE word is a guess, so it ORDERS them (its
    reading first) and removes none -- suis keeps suivre beside etre, pots the verb and pot beside the noun,
    innocents the noun beside the adjective, fueron ir beside ser, stata stare beside essere.  Inside a sentence
    (resolve.in_sentence: the caller gives the word's token) the reading chooses as before.  A caller that composes
    (quoted=False) and the established lookup are unchanged."""

    READ = {"suis": [("être", "AUX")], "pots": [("poder", "NOUN")], "innocents": [("innocent", "ADJ")],
            "fueron": [("ser", "AUX")], "stata": [("essere", "AUX")]}
    ROWS = (("fr", (("suivre", "verb"), ("être", "verb"), ("être", "noun"), ("innocent", "adj"),
                    ("innocent", "noun")),
             (("suis", "suivre"), ("suis", "être"), ("innocents", "innocent"))),
            ("ca", (("poder", "verb"), ("poder", "noun"), ("poder", "adv"), ("pot", "noun")),
             (("pots", "poder"), ("pots", "pot"))),
            ("es", (("ir", "verb"), ("irse", "verb"), ("ser", "verb")),
             (("fueron", "ir"), ("fueron", "ser"), ("fueron", "irse"))),
            ("it", (("essere", "verb"), ("stare", "verb")), (("stata", "essere"), ("stata", "stare"))))

    def door(self, code, form, on=True, quoted=True, token=None):
        with resolve.reader(code, on):
            return [(e["headword"], e["pos"]) for e in owndict.entries(code, form, quoted=quoted, token=token)]

    def test_every_reading_stays(self):
        for code, form in (("fr", "suis"), ("ca", "pots"), ("fr", "innocents"), ("es", "fueron"), ("it", "stata")):
            with self.subTest(form=form):
                self.assertEqual(sorted(self.door(code, form)), sorted(self.door(code, form, on=False)))

    def test_the_analyzers_reading_first(self):
        self.assertEqual(self.door("fr", "suis")[0], ("être", "verb"))
        self.assertEqual(self.door("fr", "innocents")[0], ("innocent", "adj"))
        self.assertEqual(self.door("es", "fueron")[0], ("ser", "verb"))
        self.assertEqual(self.door("it", "stata")[0], ("essere", "verb"))
        self.assertEqual(self.door("ca", "pots")[0], ("poder", "noun"))

    def test_in_its_sentence_the_reading_chooses(self):
        tok = {"text": "suis", "selection": {"lemma": "être"},
               "words": [{"surface": "suis", "lemma": "être", "upos": "AUX"}]}
        self.assertEqual(self.door("fr", "suis", token=tok), [("être", "verb")])

    def test_a_caller_that_composes_is_unchanged(self):
        with resolve.reader("fr", True):
            got = [(e["headword"], e["pos"]) for e in owndict.entries("fr", "suis")]
        self.assertEqual(got, [("être", "verb")])

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = test_without_the_analyzer_nothing_changes = None


class ACapitalWithoutItsApostropheIsNotPeeled(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """TURKISH WRITES A NAME'S ENDING AFTER AN APOSTROPHE (İstanbul'da, Suriye'de), so a word typed with a capital and
    no apostrophe that no dictionary holds is a name it lacks, never a common word with an ending: it is not peeled
    (rules' "peel_capital_needs_apostrophe", Turkish; the read of seed 1231 at the door: Kabila -> kabil, Anna -> an).
    The same word typed in lower case is peeled as before.  The ending after the apostrophe is peeled as before.
    Where the caller gives the sentence, the sentence's reading decides, not this rule."""

    READ = {}
    ROWS = (("tr", (("kabil", "adj"),), ()),)

    def test_a_capital_without_an_apostrophe(self):
        self.assertEqual(self.pos("tr", "Kabila"), [])

    def test_the_same_word_in_lower_case(self):
        self.assertEqual(self.pos("tr", "kabila"), [("kabil", "adj")])

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = test_without_the_analyzer_nothing_changes = None


class TheWordReadInItsSentence(TheAnalyzersReadingOfTheWordAsItselfChooses):
    """WHERE THE CALLER HAS THE WORD'S SENTENCE (the glossing: w["_token"], the analyzer's Token over the word in the
    analysis of its sentence), the lookup reads the word as the sentence does, through the same rules
    (resolve.in_sentence; owndict.entries(token=)).  Read alone, Spanish Nega is negar, Turkish Obama is oba, French
    idée is the verb idéer; in their sentences they are a name, a name and the noun idée (the reads of seeds 1229 and
    1230).  Without a token, the bare word is read as before: the Dictionary door's box."""

    READ = {"Nega": [("negar", "VERB")], "Obama": [("oba", "NOUN")], "idée": [("idéer", "VERB")]}
    ROWS = (("es", (("negar", "verb"),), ()), ("tr", (("oba", "noun"),), ()),
            ("fr", (("idée", "noun"), ("idéer", "verb")), (("idée", "idéer"),)))

    def tok(self, *words):
        return {"selection": {"lemma": words[-1][1]},
                "words": [{"surface": f, "lemma": l, "upos": u} for f, l, u in words]}

    def in_sentence(self, code, form, token):
        with resolve.in_sentence(code, form, token):
            return self.pos(code, form)

    def test_a_name_in_its_sentence(self):
        self.assertEqual(self.in_sentence("es", "Nega", self.tok(("Nega", "Nega", "PROPN"))), [])

    def test_a_name_in_its_sentence_turkish(self):
        self.assertEqual(self.in_sentence("tr", "Obama", self.tok(("Obama", "Obama", "PROPN"))), [])

    def test_the_word_left_after_an_elision_as_the_sentence_reads_it(self):
        self.assertEqual(self.in_sentence("fr", "l'idée", self.tok(("l'", "le", "DET"), ("idée", "idée", "NOUN"))),
                         [("idée", "noun")])

    def test_without_its_sentence_the_bare_word_as_before(self):
        self.assertEqual(self.pos("es", "Nega"), [("negar", "verb")])
        self.assertEqual(self.pos("fr", "l'idée"), [("idéer", "verb")])      # idée read alone: the verb

    def test_the_sentence_never_outlives_its_word(self):
        self.in_sentence("es", "Nega", self.tok(("Nega", "Nega", "PROPN")))
        self.assertEqual(self.pos("es", "Nega"), [("negar", "verb")])

    def test_owndict_entries_takes_the_token(self):
        with resolve.reader("es", True):
            got = owndict.entries("es", "Nega", token=self.tok(("Nega", "Nega", "PROPN")))
            bare = owndict.entries("es", "Nega")
        self.assertEqual([e["headword"] for e in got], [])
        self.assertEqual([e["headword"] for e in bare], ["negar"])

    test_the_word_read_as_itself = test_the_word_read_as_another_lemma = None
    test_never_after_a_pronoun_after_a_hyphen = test_without_the_analyzer_nothing_changes = None


class TheAnalyzersLemmaThatCoversMostOfTheForm(Own):
    """Turkish karşılaştığımı: the analyzer selects karşı (opposite) and lists karşılamak and karşılaşmak among its
    readings.  A language that builds words by endings (lib/lang/tr.lookup.json "resolve": "analyzer_longest_stem",
    with the infinitive's ending to take off) takes first the lemma whose stem covers most of the form's beginning:
    karşılaş-, to meet -- among the readings of the part of speech the analyzer chose (bunun is bu's case, never
    bunmak).  A lemma whose stem does not begin the form keeps its place after them."""

    def setUp(self):
        super().setUp()
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        self.addCleanup(resolve._LEMMAS.clear)
        self.addCleanup(resolve._UPOS.clear)
        read = {"tokens": [{"selection": {"lemma": "karşı"}, "words": [{"lemma": "karşı", "upos": "NOUN"}],
                            "candidates": [{"lemma": "karşılamak", "upos": "NOUN"},
                                           {"lemma": "karşılaşmak", "upos": "NOUN"}]}]}
        for name, f in (("available", lambda code: True), ("analyze", lambda code, form: form),
                        ("to_plain", lambda form: read)):
            p = mock.patch.object(analyzer, name, side_effect=f)
            p.start()
            self.addCleanup(p.stop)
        w = owndict.Writer(owndict.path_for("tr.wiktionary"), "tr")
        for word, pos in (("karşı", "noun"), ("karşılamak", "verb"), ("karşılaşmak", "verb")):
            w.add({"word": word, "pos": pos, "senses": [sense("%s." % word)]})
        w.close({"name": "Wiktionary", "rules": "2", "language": "tr"})

    def test_only_among_readings_of_the_same_part_of_speech(self):
        import analyzer
        read = {"tokens": [{"selection": {"lemma": "bu"}, "words": [{"lemma": "bu", "upos": "PRON"}],
                            "candidates": [{"lemma": "bunmak", "upos": "VERB"}]}]}
        with mock.patch.object(analyzer, "to_plain", side_effect=lambda form: read):
            self.assertEqual(resolve._lemmas("tr", "bunun"), ["bu", "bunmak"])

    def test_the_lemma_covering_most_of_the_form_first(self):
        self.assertEqual(resolve._lemmas("tr", "karşılaştığımı"), ["karşılaşmak", "karşılamak", "karşı"])
        got = resolve.find("tr", "karşılaştığımı", sources=["tr.wiktionary"])
        self.assertEqual([(c["headword"], c["how"][0]["step"]) for c in got], [("karşılaşmak", "analyzer")])


class ALowercaseFormPrefersLowercaseHeadwords(Own):
    """French c'est is est, never the abbreviation EST; qu'on is on, never ON; n'as-tu is as, never the commune As (the
    read of 12-25: 21 of 21 French wrong, every one a capitalised entry reached by the fold).  A form written without
    capitals prefers, among the entries its fold meets, those written without capitals; where it meets none (paris),
    the capitalised ones stay.  The rule is the present reader's and the resolver's, in every cased language."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        w = owndict.Writer(owndict.path_for("fr.wiktionary"), "fr")
        for word, pos, gloss in (("est", "noun", "Point cardinal."), ("EST", "noun", "Sigle."),
                                 ("as", "noun", "Carte à jouer."), ("As", "propn", "Commune de Belgique."),
                                 ("Paris", "propn", "Capitale de la France."), ("être", "verb", "Exister.")):
            w.add({"word": word, "pos": pos, "senses": [sense(gloss)]})
        w.form("est", "être", ["third-person", "singular", "present"])
        w.close({"name": "French Wiktionary", "rules": "3", "language": "fr"})

    def heads(self, form):
        return sorted(c["headword"] for c in resolve.find("fr", form, analyze=False))

    def test_the_resolver_as_written_and_after_the_peel(self):
        self.assertEqual(self.heads("est"), ["est"])
        self.assertEqual(self.heads("c'est"), ["est"])
        self.assertEqual(self.heads("n'as"), ["as"])
        self.assertEqual(self.heads("paris"), ["Paris"])
        self.assertEqual(self.heads("Est"), ["EST", "est"])      # a capital written: every case the fold meets

    def test_the_peeled_word_keeps_its_own_form_rows_when_asked(self):
        # c'est is est AND a form of être, as the word est itself is with forms_too (the present reader's via_forms)
        got = sorted(c["headword"] for c in resolve.find("fr", "c'est", analyze=False, forms_too=True))
        self.assertEqual(got, ["est", "être"])

    def test_the_present_reader(self):
        got = lambda w: sorted(e["headword"] for e in owndict.entries("fr", w, via_forms=False))
        self.assertEqual(got("est"), ["est"])
        self.assertEqual(got("paris"), ["Paris"])
        self.assertEqual(got("Est"), ["EST", "est"])


class TheAnalyzersLemmaAsItWritesIt(Own):
    """The analyzer's lemma is a word as the analyzer writes it, marks and part of speech: Arabic الباب read as the
    noun بَاب lands on بَاب, never on the verb بَابَ that folds the same; a lemma written with its marks meets the entry
    that writes them where there is one (وَجَّهَ, not وَجْه or وَجُهَ); a lemma read as a verb never lands on a noun and a
    noun never on a verb, where both say which (the read of 12-25: Arabic 24 of 35 wrong by the analyzer's step)."""

    def setUp(self):
        super().setUp()
        w = owndict.Writer(owndict.path_for("ar.wiktionary"), "ar")
        for word, pos in (("بَاب", "noun"), ("بَابَ", "verb"), ("خَطَرَ", "verb"), ("خَطِر", "adj"),
                          ("وَجْه", "noun"), ("وَجُهَ", "verb"), ("وَجَّهَ", "verb"), ("كُلّ", "")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنى.")]})
        w.close({"name": "Arabic Wiktionary", "rules": "3", "language": "ar"})
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()

    def heads(self, form, lemma, upos):
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        tok = {"selection": {"lemma": lemma}, "words": [dict({"lemma": lemma}, **({"upos": upos} if upos else {}))],
               "candidates": []}
        with mock.patch.object(analyzer, "available", return_value=True), \
             mock.patch.object(analyzer, "analyze", return_value=None), \
             mock.patch.object(analyzer, "to_plain", return_value={"tokens": [tok]}), \
             mock.patch.object(resolve, "_engine_form_heads", return_value=[]):
            return sorted(c["headword"] for c in resolve.find("ar", form, sources=["ar.wiktionary"]))

    def test_the_lemmas_marks_first(self):
        self.assertEqual(self.heads("الباب", "بَاب", "NOUN"), ["بَاب"])
        self.assertEqual(self.heads("وجهها", "وَجَّهَ", "VERB"), ["وَجَّهَ"])

    def test_the_lemmas_part_of_speech(self):
        # خَطَر, the noun, is not written here: its fold meets the verb خَطَرَ and the adjective خَطِر, and the noun's
        # reading keeps the one that is no verb
        self.assertEqual(self.heads("الأخطار", "خَطَر", "NOUN"), ["خَطِر"])
        # an entry of no stated part of speech is never refused; a lemma of none refuses nothing
        self.assertEqual(self.heads("كلهم", "كُلّ", "DET"), ["كُلّ"])
        self.assertEqual(self.heads("الأخطار", "خَطَر", ""), ["خَطَرَ", "خَطِر"])


class AContentWordBeforeItsClitics(Own):
    """Italian insegnarvi is insegnare with the clitic vi, never vi; Catalan etiquetar-hi is etiquetar, never hi (the
    read of 12-25).  Where the analyzer reads one token as several syntactic words and one of them is a content word
    (a verb, a noun, an adjective, an adverb, a name), the function words beside it are not the form's lemma; and
    among the entries the lemma meets, those of the analyzer's own part of speech come first (datemi: the verb dare,
    not the noun; glielo: the pronoun gli, not the article)."""

    def setUp(self):
        super().setUp()
        w = owndict.Writer(owndict.path_for("it.wiktionary"), "it")
        for word, pos in (("vi", "adv"), ("vi", "pron"), ("gli", "det"), ("gli", "pron"), ("dare", "noun"),
                          ("dare", "verb"), ("mi", "pron")):
            w.add({"word": word, "pos": pos, "senses": [sense("Senso.")]})
        w.close({"name": "Italian Wiktionary", "rules": "3", "language": "it"})

    def found(self, form, words):
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        tok = {"selection": None, "candidates": [], "words": [{"lemma": l, "upos": u} for l, u in words]}
        with mock.patch.object(analyzer, "available", return_value=True), \
             mock.patch.object(analyzer, "analyze", return_value=None), \
             mock.patch.object(analyzer, "to_plain", return_value={"tokens": [tok]}), \
             mock.patch.object(resolve, "_engine_form_heads", return_value=[]):
            return [(c["headword"], resolve._pos_of("own", owndict._open("it")[0][1], c, None))
                    for c in resolve.find("it", form, sources=["it.wiktionary"])
                    if c["how"][0]["step"] == "analyzer"]

    def test_the_clitic_is_not_the_forms_lemma(self):
        self.assertEqual(self.found("insegnarvi", [("insegnarre", "VERB"), ("vi", "PRON")]), [])

    def test_a_piece_without_a_lemma_beside_the_clitic(self):
        # the analyzer cuts the token into a word whose lemma it does not give and a clitic: the clitic's lemma is
        # still not the form's (Persian همه‌اش, سوزانش: never او, the pronoun ـش writes; the read of seed 1231)
        self.assertEqual(self.found("vista", [(None, "NOUN"), ("vi", "PRON")]), [])
        self.assertEqual(self.found("vista", [(None, "PRON"), ("vi", "PRON")]), [])

    def test_the_analyzers_part_of_speech_first(self):
        self.assertEqual(self.found("datemi", [("dare", "VERB"), ("mi", "PRON")]), [("dare", "verb")])
        self.assertEqual(self.found("glielo", [("gli", "PRON"), ("lo", "PRON")]), [("gli", "pron")])


class TheLookupIsChosenPerLanguage(Own):
    """The new lookup is a person's choice, per language (the owner's ruling of 12-25): Settings stores
    dict_lookup:<code> = "established" | "new" (lib/prefs.py); with none chosen, the language's registry row's
    "new_lookup" decides (off for every language in a0.8.7).  A language switched on takes the resolver; its
    neighbour does not."""

    def setUp(self):
        super().setUp()
        import tempfile
        import prefs
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        p = mock.patch.object(prefs, "STORE", os.path.join(d, "prefs.json"))
        p.start()
        self.addCleanup(p.stop)
        for code, word in (("fa", "کتاب"), ("ar", "كِتَاب")):
            w = owndict.Writer(owndict.path_for("%s.wiktionary" % code), code)
            w.add({"word": word, "pos": "noun", "senses": [sense("نوشته.")]})
            w.close({"name": "Wiktionary", "rules": "3", "language": code})

    def heads(self, code, form):
        return [(e["headword"], e["via"]) for e in owndict.entries(code, form)]

    def test_on_by_default_only_where_its_record_says(self):
        # a0.8.7: French, German, Italian and Turkish, by the four-way reads of 12-25 (Turkish by seed 1232); Spanish and
        # Catalan by the read of seed 1233 (tools/lookup/state/<code>.record.json;
        # tests/test_lookup_by_language.py holds each row to its record); every other language off
        # Turkish ON ONLY WHERE ITS ANALYZER IS INSTALLED (the coordinator's ruling of 12-26: without it the new
        # lookup loses KeNet's sen for senin, ben for benim, which the established one gave)
        import analyzer
        import languages
        for code, L in languages.LANGS.items():
            self.assertEqual(L.new_lookup, code in ("fr", "de", "it", "tr", "ca"), code)
            self.assertEqual(resolve.new_lookup(code), code in ("fr", "de", "it", "ca"), code)   # no analyzer
            self.assertEqual(resolve.default_rule(code), "with analyzer" if code == "tr" else
                             "on" if code in ("fr", "de", "it", "ca") else "off", code)
        with mock.patch.object(analyzer, "available", side_effect=lambda code, *a, **k: code == "tr"):
            self.assertTrue(resolve.new_lookup("tr"))
            self.assertEqual(resolve.default_lookup("tr"), "new")

    def test_a_choice_overrules_the_analyzer_rule(self):
        import prefs
        self.assertFalse(resolve.new_lookup("tr"))                 # no analyzer here
        prefs.set_settings({"dict_lookup:tr": {"v": "new"}}, "test")
        self.assertTrue(resolve.new_lookup("tr"))

    def test_a_language_switched_on_takes_the_resolver_and_its_neighbour_does_not(self):
        import prefs
        self.assertEqual(self.heads("fa", "کتاب" + ZW + "ها"), [])
        prefs.set_settings({"dict_lookup:fa": {"v": "new"}}, "test")
        self.assertTrue(resolve.new_lookup("fa"))
        self.assertEqual(self.heads("fa", "کتاب" + ZW + "ها"), [("کتاب", "peel")])
        self.assertFalse(resolve.new_lookup("ar"))
        self.assertEqual(self.heads("ar", "الكتاب"), [])          # the established reader: no peel of ال‑
        prefs.set_settings({"dict_lookup:fa": {"v": "established"}}, "test")
        self.assertEqual(self.heads("fa", "کتاب" + ZW + "ها"), [])

    def test_the_registry_row_is_the_default_and_a_choice_overrules_it(self):
        import languages
        import prefs
        with mock.patch.object(languages.LANGS["ar"], "new_lookup", True):
            self.assertTrue(resolve.new_lookup("ar"))
            prefs.set_settings({"dict_lookup:ar": {"v": "established"}}, "test")
            self.assertFalse(resolve.new_lookup("ar"))

    def test_another_devices_settings_say_the_same_per_language(self):
        # the phone's Settings -> Languages (served only in the app's own mode): its levels() carries the choice
        import appsettings
        import prefs
        prefs.set_settings({"dict_lookup:fa": {"v": "new"}}, "test")
        got = {L["code"]: (L["own"], L["lookup"]) for L in appsettings.levels()["languages"]}
        self.assertEqual(got["fa"], (True, "new"))
        self.assertEqual(got["ar"], (True, "established"))
        self.assertEqual(got["en"], (False, "established"))
        rule = {L["code"]: L["lookup_rule"] for L in appsettings.levels()["languages"]}
        self.assertEqual(rule["tr"], {"rule": "with analyzer", "default": "established"})    # no analyzer here
        self.assertEqual(rule["fr"], {"rule": "on", "default": "new"})
        self.assertEqual(rule["fa"], {"rule": "off", "default": "established"})

    def test_only_the_two_values_are_kept(self):
        import prefs
        prefs.set_settings({"dict_lookup:fa": {"v": "maybe"}, "dict_lookup:fa:x": {"v": "new"}}, "test")
        self.assertEqual(prefs.lookup_choice("fa"), "")
        self.assertNotIn("dict_lookup:fa:x", prefs.settings())


class WhereNoOwnSourceAnswersTheBilingualsWord(Own):
    """M42 (the coordinator's ruling of 12-26, the count without the analyzer): the door asks the own sources alone;
    the bilingual dictionary's form row (nedir, a form of ne) stops their peel all the same, so the word it reaches is
    asked of them: Turkish Wiktionary's ne.  Only where no own source answers (the bilingual's paradigm tables make
    German ich a "form" of er), never its peel, never the pieces it cuts a form into."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("tr.wiktionary"), "tr")
        # the own dictionary's ne an adverb, the bilingual's a pronoun: its form-row step refuses another part of
        # speech (Arabic's noun and verb), so only the word asked as written answers
        for word, pos in (("ne", "adv"), ("ben", "pron"), ("biz", "pron"), ("ev", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("Bir söz.")]})
        w.close({"name": "Turkish Wiktionary", "rules": "3", "language": "tr"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'ne', 'pron'), (2, 'biz', 'pron'), (3, 'ev', 'noun');"
            "INSERT INTO form VALUES ('nedir', 1, 'singular third-person'), ('qqne', 1, 'a made-up form'), ('ben', 2, 'singular');")
        own = [s for s in resolve._sources("tr", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("tr", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)

    def heads(self, form, cands):
        with mock.patch.object(resolve, "_engine_whole", return_value=cands, create=True), \
                mock.patch.object(resolve, "_engine", return_value=cands):
            return [c["headword"] for c in resolve.find("tr", form, sources=["tr.wiktionary"])]

    def test_the_bilinguals_form_row_names_the_word(self):
        self.assertEqual(self.heads("qqne", [resolve._cand("tr", 1, "ne", [resolve._step("form-row", "")], 2)]),
                         ["ne"])

    def test_never_where_an_own_source_answers(self):
        self.assertEqual(self.heads("ben", [resolve._cand("tr", 2, "biz", [resolve._step("form-row", "")], 2)]),
                         ["ben"])

    def test_never_its_peel(self):
        self.assertEqual(self.heads("qqev", [resolve._cand("tr", 3, "ev", [resolve._step("peel", "")], 4)]),
                         [])


class TheAnalyzersLemmaThatIsAFormRow(Own):
    """M44 (the count with the analyzer, 12-26): UDPipe reads Catalan menjem as menj, which Catalan Wiktionary holds
    only as a form row of menjar; the established door followed it, the new lookup asked menj as written only.  The
    analyzer's FIRST lemma, held only as a form row, answers by the source's own row; a later reading's never
    (Arabic's candidate lemmas)."""

    def setUp(self):
        super().setUp()
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("ca.wiktionary"), "ca")
        for word in ("menjar", "beure"):
            w.add({"word": word, "pos": "verb", "senses": [sense("Ingerir.")]})
        w.form("menj", "menjar", ["dialectal"])
        w.form("beg", "beure", ["dialectal"])
        w.close({"name": "Catalan Wiktionary", "rules": "3", "language": "ca"})

    def heads(self, form, lemmas):
        with mock.patch.object(resolve, "_lemmas", return_value=lemmas), \
                mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("ca", form, sources=["ca.wiktionary"])]

    def test_the_first_lemma_by_its_form_row(self):
        self.assertEqual(self.heads("menjem", ["menj"]), ["menjar"])

    def test_never_a_later_reading(self):
        self.assertEqual(self.heads("qqzz", ["xyz", "beg"]), [])


class TheBaseOfADerivedWord(Own):
    """M46 (the coordinator's ruling of 12-26): where a source has no entry for the form, an ending of the language's
    derivational list (Persian -ی, -یت) taken off leaves a base written exactly there, of at least three letters and
    of a part of speech the ending makes words from: shown as the base of the derived word."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("چوب", "noun"), ("موفق", "adj"), ("رو", "noun"), ("رفتن", "verb"), ("شورو", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        import sqlite3
        # the bilingual holds each typed form as a word of its own: the stop rule refuses the ordinary peel
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'چوبی', 'adj', 'wooden'), (2, 'موفقیت', 'noun', 'success'),"
            " (3, 'روی', 'noun', 'face'), (4, 'رفتنی', 'adj', 'going'), (5, 'چوب', 'noun', 'wood'),"
            " (6, 'موفق', 'adj', 'successful'), (7, 'شوروی', 'name', 'Soviet');")
        own = [s for s in resolve._sources("fa", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("fa", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]), \
                mock.patch.object(resolve, "_engine_whole", return_value=[]):
            return [(c["headword"], c["how"][0]["step"]) for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_the_base(self):
        self.assertEqual(self.heads("چوبی"), [("چوب", "base")])
        self.assertEqual(self.heads("موفقیت"), [("موفق", "base")])

    def test_never_a_short_base_nor_another_class(self):
        self.assertEqual(self.heads("روی"), [])          # رو: two letters
        self.assertEqual(self.heads("رفتنی"), [])        # a verb is no base of -ی here
        self.assertEqual(self.heads("شوروی"), [])        # شورو: a word the bilingual does not know


class TheJoinedWordsReadAsTwo(Own):
    """M47 (the coordinator's ruling (3) of 12-26): where no dictionary answers the typed form by any step, the form
    split in two where both parts answer in their own right: a punctuation mark the language does not write inside a
    word first, else the leftmost-longest first part, each part of at least three letters, the language's linking
    elements between them; a language without "split" in its rules never does."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("de.wiktionary"), "de")
        for word, pos in (("Land", "noun"), ("Erlaubnis", "noun"), ("Haus", "noun"), ("Tür", "noun"),
                          ("ich", "pron"), ("komme", "verb")):
            w.add({"word": word, "pos": pos, "senses": [sense("Wort.")]})
        w.close({"name": "German Wiktionary", "rules": "2", "language": "de"})
        e = mock.patch.object(resolve, "_engine", return_value=[])
        e.start()
        self.addCleanup(e.stop)
        real = resolve.rules
        r = mock.patch.object(resolve, "rules", side_effect=lambda code: dict(
            real(code), split={"links": ["s", "es", "n", "en"], "min": 3}))
        r.start()
        self.addCleanup(r.stop)

    def two(self, form):
        return resolve.read_as_two("de", form, sources=["de.wiktionary"])

    def test_two_words_with_a_link(self):
        self.assertEqual(self.two("Landeserlaubnis"), ["Land", "erlaubnis"])     # each part as typed
        self.assertEqual(self.two("Haustür"), ["Haus", "tür"])

    def test_a_mark_the_writer_left(self):
        self.assertEqual(self.two("ich,komme"), ["ich", "komme"])

    def test_never_where_a_dictionary_answers_nor_a_short_part(self):
        self.assertIsNone(self.two("Haus"))
        self.assertIsNone(self.two("Hausüb"))           # a part of three letters at least
        self.assertIsNone(self.two("Hausqqq"))


class AWordOneDictionaryNamesIsAskedOfTheOthers(Own):
    """M48 (Turkish without the analyzer, 12-26): Turkish Wiktionary's page endişelendiriyor says only "endişelendirmek
    fiilinin ... şahıs ... çekimi", and Wiktionary has no endişelendirmek; KeNet has it.  A word a dictionary names
    by its pointer, where it lacks the word itself, is asked of the others; never one it does not name."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("tr.wiktionary"), "tr")
        w.add({"word": "endişelendiriyor", "pos": "verb",
               "senses": [sense("endişelendirmek fiilinin bildirme kipi şimdiki zaman 3. teklik şahıs olumlu çekimi")]})
        w.add({"word": "güzel", "pos": "adj", "senses": [sense("Hoş olan.")]})
        w.close({"name": "Turkish Wiktionary", "rules": "3", "language": "tr"})
        w = owndict.Writer(owndict.path_for("tr.kenet"), "tr")
        for word in ("endişelendirmek", "hoş"):
            w.add({"word": word, "pos": "verb", "senses": [sense("Bir şey.")]})
        w.close({"name": "KeNet", "rules": "3", "language": "tr"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [(c["source"], c["headword"]) for c in resolve.find("tr", form, sources=["tr.wiktionary", "tr.kenet"])]

    def test_the_named_word_in_the_other(self):
        got = self.heads("endişelendiriyor")
        self.assertIn(("tr.kenet", "endişelendirmek"), got)
        self.assertEqual(got[0], ("tr.wiktionary", "endişelendiriyor"))

    def test_never_a_word_not_named(self):
        self.assertEqual(self.heads("güzel"), [("tr.wiktionary", "güzel")])


class TheStopRulePerDictionary(Own):
    """M49 (the coordinator's ruling of 12-26): where the bilingual holds the form as a word of its own, a dictionary
    that does not is still peeled -- the safe routes first, then the others, each only onto a base whose bilingual
    senses share a word with the form's (متشکرم "thanks": متشکر "thankful"; never ایده "idea": آید, eternal)."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("متشکر", "adj"), ("آید", "adj")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'متشکرم', 'intj', 'thanks, thank you'), (2, 'متشکر', 'adj', 'thankful'),"
            " (3, 'ایده', 'noun', 'idea'), (4, 'آید', 'adj', 'eternal\nperpetual');")
        own = [s for s in resolve._sources("fa", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("fa", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]), \
                mock.patch.object(resolve, "_engine_whole", return_value=[]):
            return [c["headword"] for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_a_base_that_shares_the_meaning(self):
        self.assertEqual(self.heads("متشکرم"), ["متشکر"])

    def test_never_a_base_of_another_meaning(self):
        self.assertEqual(self.heads("ایده"), [])


class TheCommonerWordFirst(unittest.TestCase):
    """The UI review of 2026-12-26: Persian می‌روم listed رُفتن (to sweep) before رفتن (to go).  A page shows the
    commoner of several lemmas first, by what two installed readings agree on and, between twins that differ only in
    marks, by the sound of the bilingual dictionary's first entry (resolve.commoner_first)."""

    def order(self, code, form, heads, read=(), told=(), sounds=(), rank=None):
        import glossing
        with mock.patch.object(resolve, "_sounds", lambda c, h: list(sounds)), \
                mock.patch.object(glossing, "_rank", lambda c, w: (rank or {}).get(w)):
            got = resolve.commoner_first(code, form, [{"headword": h, "n": n} for n, h in enumerate(heads)],
                                         (list(read), list(told)))
        self.assertEqual(sorted(e["n"] for e in got), list(range(len(heads))), "an entry was added or lost")
        return [e["headword"] for e in got]

    def test_to_go_before_to_sweep(self):
        self.assertEqual(self.order("fa", "می‌روم", ["رُفْتَن", "رفتن"], told=["رفتن"], sounds=["raftan", "ruftan"]),
                         ["رفتن", "رُفْتَن"])

    def test_marks_the_sound_bears_out_stay_first(self):
        self.assertEqual(self.order("fa", "وی", ["وَی", "وی"], ["وی"], ["وی"], ["vey", "vi"]), ["وَی", "وی"])
        self.assertEqual(self.order("fa", "زر", ["زِر", "زَر", "زر"], ["زر"], ["زر"], ["zar"]), ["زَر", "زِر", "زر"])

        # "all", which four entries bear out, not the bald man the dictionary happens to list first
        self.assertEqual(self.order("fa", "کل", ["کُل", "کل"], ["کل"], ["کل"], ["kal", "kull", "kull", "kull"]),
                         ["کُل", "کل"])

    def test_a_lemma_far_rarer_than_the_word_never_passes_the_word_itself(self):
        heads = ["Garten", "garen"]
        self.assertEqual(self.order("de", "garten", heads, ["garen"], ["garen"], rank={"garten": 1878}), heads)
        self.assertEqual(self.order("de", "hast", ["Hast", "haben"], ["haben"], ["haben"],
                                    rank={"hast": 49, "haben": 60}), ["haben", "Hast"])

    def test_two_readings_that_agree(self):
        self.assertEqual(self.order("tr", "geldi", ["geldi", "gelmek"], ["gelmek"], ["gelmek"]), ["gelmek", "geldi"])
        self.assertEqual(self.order("fr", "aimes", ["Aimes", "aime", "aimer"], ["aimer"], ["aimer"]),
                         ["aimer", "Aimes", "aime"])
        # Arabic: the analyzer writes the vowels, the bilingual dictionary does not
        self.assertEqual(self.order("ar", "يمرضون", ["أَمْرَضَ", "مَرَّضَ", "مَرِضَ"], ["مَرِضَ", "مَرَّضَ"], ["مرض"]),
                         ["مَرِضَ", "أَمْرَضَ", "مَرَّضَ"])

    def test_one_reading_alone_or_two_that_differ_move_nothing(self):
        heads = ["gioco", "giocare"]
        self.assertEqual(self.order("it", "gioco", heads), heads)
        self.assertEqual(self.order("it", "gioco", heads, ["giocare"]), heads)
        self.assertEqual(self.order("it", "gioco", heads, ["giocare"], ["gioco", "giocare"]), heads)

    def test_a_language_whose_rules_say_no(self):
        self.assertEqual(self.order("hi", "करो", ["करना", "कर"], ["कर"], ["कर"]), ["करना", "कर"])

    def test_the_engines_order_never_asks(self):
        with mock.patch.object(resolve, "commoner_first", side_effect=AssertionError("a page's order, asked by the engine")):
            owndict.entries("fa", "می‌روم")
            owndict.entries("fa", "می‌روم", quoted=True)
            resolve.find("fa", "می‌روم")


if __name__ == "__main__":
    unittest.main()


class TheElidedWordsOfItalian(unittest.TestCase):
    """M9 (round one of the owner's order, 12-25 evening): an elided word before a form of essere or avere (dov'è,
    com'è, cos'hai, dev'essere) had no answer at the door where the bilingual dictionary holds the whole form.  The
    word typed is the elided one: it gets its vowel back, as Italian's rules already did before erano; a closed
    class (the forms of essere and avere that follow the apostrophe), marked safe."""

    def routes(self, form):
        import languages
        return [r.form for r in resolve._safe_routes(form, languages.get_or_default("it"))]

    def test_the_elided_word_with_its_vowel_back(self):
        for form, word in (("dov'è", "dove"), ("com’è", "come"), ("cos'hai", "cosa"), ("dev'essere", "deve"),
                           ("quand'era", "quando"), ("dov'ero", "dove")):
            self.assertIn(word, self.routes(form), form)

    def test_no_word_without_the_apostrophe_is_taken_apart(self):
        self.assertEqual(self.routes("dove"), [])


class AFormRowOfTheWordAsWrittenBeforeASpelling(Own):
    """M10 (round one of the owner's order, 12-25 evening): اون is written as it is said; the bilingual dictionary
    lists it as a form of آن, the own dictionary holds only آون (an oven), reached through the madda fold.  The
    dictionary's statement about the word as written comes first, the spelling after it; nothing is taken away."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        w.add({"word": "آون", "pos": "noun", "senses": [sense("تنور.")]})
        w.add({"word": "آن", "pos": "pron", "senses": [sense("اشاره به دور.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})

    def found(self, form, rows, pos=None):
        engine = mock.MagicMock()
        engine.execute.side_effect = lambda q, a=(): mock.MagicMock(
            fetchone=mock.MagicMock(return_value=((pos or {}).get(a[0] if a else None, "pron"),)))
        with mock.patch.object(resolve, "_sources", side_effect=lambda code, s: [
                 ("fa", "engine", None, engine)] + [
                 ("fa." + x["key"], "own", x, c) for x, c in owndict._open("fa")]), \
             mock.patch.object(resolve, "_engine", return_value=[]), \
             mock.patch.object(resolve, "_engine_heads", return_value=[]), \
             mock.patch.object(resolve, "_engine_form_heads", side_effect=lambda c, f: rows.get(f, [])):
            return [(c["headword"], c["how"][0]["step"]) for c in resolve.find("fa", form, analyze=False)]

    def test_the_form_row_first_the_spelling_after(self):
        self.assertEqual(self.found("اون", {"اون": [(7, "آن", "colloquial")]}),
                         [("آن", "bilingual-form"), ("آون", "spelling")])

    def test_a_language_whose_rules_say_nothing_keeps_the_spelling_alone(self):
        # Arabic: the unvowelled form is the word as written, its "spelling" only the marks
        with mock.patch.object(resolve, "rules", return_value={}):
            self.assertEqual(self.found("اون", {"اون": [(7, "آن", "colloquial")]}), [("آون", "spelling")])

    def test_without_a_form_row_the_spelling_alone(self):
        self.assertEqual(self.found("اون", {}), [("آون", "spelling")])

    def test_a_word_of_the_bilingual_dictionary_keeps_its_spelling_first(self):
        # آخر is a word of the bilingual dictionary AND a form of آخور there: the spelling here is that word
        engine = mock.MagicMock()
        engine.execute.return_value.fetchone.return_value = ("pron",)
        with mock.patch.object(resolve, "_sources", side_effect=lambda code, s: [
                 ("fa", "engine", None, engine)] + [
                 ("fa." + x["key"], "own", x, c) for x, c in owndict._open("fa")]), \
             mock.patch.object(resolve, "_engine", return_value=[]), \
             mock.patch.object(resolve, "_engine_heads", side_effect=lambda c, f: [(3, f)] if f == "اون" else []), \
             mock.patch.object(resolve, "_engine_form_heads",
                               side_effect=lambda c, f: [(7, "آن", "colloquial")] if f == "اون" else []):
            got = [(c["headword"], c["how"][0]["step"]) for c in resolve.find("fa", "اون", analyze=False)]
        self.assertEqual(got, [("آون", "spelling")])

    def test_a_word_as_written_takes_no_form_row(self):
        self.assertEqual(self.found("آون", {"آون": [(7, "آن", "")]}), [("آون", "as-written")])

    def test_a_row_that_names_another_spelling_is_no_form(self):
        # آشکار: آشکارا, "alternative": a spelling of the word, and the spelling here is as good
        for note in ("alternative", "alternative spelling", "", "canonical"):
            self.assertEqual(self.found("اون", {"اون": [(7, "آن", note)]}), [("آون", "spelling")], note)

    def test_rows_that_lead_to_the_spellings_own_entry_keep_it_first(self):
        # آنها: the rows lead to آن‌ها, which the spelling reached, and to آن (plural): the spelling stands
        self.assertEqual(self.found("اون", {"اون": [(5, "آون", "colloquial"), (7, "آن", "plural")]},
                                    pos={5: "noun"}), [("آون", "spelling")])


class TheComparativeOfAnAdjective(Own):
    """M20 (the read of seed 1233 and its 2,000 forms): Persian -تر and -ترین come off an adjective or an adverb only:
    پیتر (Peter) is no comparative of پی, a noun, nor جتر of ج, a letter; بدتر is بد's and بدترین too."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("پی", "noun"), ("ج", "sym"), ("بد", "adj"), ("کم", "adv")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_no_comparative_of_a_noun_or_a_letter(self):
        self.assertEqual(self.heads("پیتر"), [])
        self.assertEqual(self.heads("جتر"), [])

    def test_the_comparative_and_superlative_of_an_adjective_or_an_adverb(self):
        self.assertEqual(self.heads("بدتر"), ["بد"])
        self.assertEqual(self.heads("بدترین"), ["بد"])
        self.assertEqual(self.heads("کمتر"), ["کم"])


class TheShortImperativesOfItalian(Own):
    """M22 (the fresh unanswered sample of seed 1233): Italian da', di', fa', sta', va' double the consonant of the
    clitic they take, and the doubled clitic comes off with the verb put back: dille dire, dacci dare, fattene fare,
    stammi stare, vattene andare (through va', a form row).  A word written so that is a word of its own is found as
    itself first: dalle, valle."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("it.wiktionary"), "it")
        for word, pos in (("dire", "verb"), ("dare", "noun"), ("dare", "verb"), ("fare", "noun"), ("fare", "verb"), ("stare", "verb"),
                          ("andare", "verb"), ("dalle", "adp"), ("valle", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("Senso.")]})
        w.form("va'", "andare", ["imperative"])
        w.close({"name": "Italian Wiktionary", "rules": "3", "language": "it"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("it", form, sources=["it.wiktionary"])][:1]

    def test_the_verb_not_its_homograph_noun(self):
        # dare and fare are nouns too (il dare e l'avere): the imperative's clitic leaves the verb only
        with mock.patch.object(resolve, "_engine", return_value=[]):
            got = [resolve._pos_of("own", owndict._open("it")[0][1], c, None)
                   for c in resolve.find("it", "dacci", sources=["it.wiktionary"])]
        self.assertEqual(set(got), {"verb"})

    def test_the_doubled_clitic_off_and_the_verb_back(self):
        for form, verb in (("dille", "dire"), ("dacci", "dare"), ("fattene", "fare"), ("stammi", "stare"),
                           ("vattene", "andare"), ("digli", "dire"), ("fallo", "fare")):
            self.assertEqual(self.heads(form), [verb], form)

    def test_a_word_of_its_own_first(self):
        self.assertEqual(self.heads("dalle"), ["dalle"])
        self.assertEqual(self.heads("valle"), ["valle"])


class APrefixWrittenApartIsNotPeeled(Own):
    """M25 (round three: the peels the frequency pass listed): Persian نمی, typed alone, is the negative continuous
    prefix written apart from its verb (نمی دانم; the language's join_next); the peel read it as نم + the indefinite
    ی, the noun damp (220 occurrences of the 2,000 forms).  A word the language joins to the next is not peeled."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word in ("نم", "کتاب"):
            w.add({"word": word, "pos": "noun", "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_the_prefix_alone_is_not_peeled(self):
        self.assertEqual(self.heads("نمی"), [])

    def test_another_word_is(self):
        self.assertEqual(self.heads("کتابی"), ["کتاب"])


class ALowerCaseWordByHowTheCorpusWritesIt(Own):
    """M18 (round three, the coordinator's point 3): German typed in lower case.  neue is a form of neu, and Neue, the
    noun, is reached through the capital; schule is Schule, and also a form of schulen.  What tells them apart is how
    the language's own sentences write the word in the middle of a sentence: neue with a small letter (0 of 298 in
    the Words door's German sentences), schule with a capital (301 of 301).  Where a pair database of the language
    is installed and the language's rules say case_by_corpus, a word typed in lower case that the sentences write in
    lower case more often than not shows its lower-case headwords first; else, and with no database, as before."""

    def setUp(self):
        super().setUp()
        import analyzer, corpus, sqlite3, tempfile
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        resolve._CASE.clear()
        self.corpus = tempfile.mkdtemp(prefix="corpus-", dir=self.tmp)
        q = mock.patch.object(corpus, "CORPUS_DIR", self.corpus)
        q.start()
        self.addCleanup(q.stop)
        w = owndict.Writer(owndict.path_for("de.wiktionary"), "de")
        for word, pos in (("Neue", "noun"), ("neu", "adj"), ("Schule", "noun"), ("schulen", "verb")):
            w.add({"word": word, "pos": pos, "senses": [sense("Sinn.")]})
        w.form("neue", "neu", ["feminine"])
        w.form("schule", "schulen", ["imperative"])
        w.close({"name": "German Wiktionary", "rules": "3", "language": "de"})

    def install(self):
        import sqlite3
        db = sqlite3.connect(os.path.join(self.corpus, "de-en.db"))
        db.execute("CREATE TABLE pair (id INTEGER PRIMARY KEY, src TEXT NOT NULL, dst TEXT NOT NULL)")
        db.execute("CREATE TABLE tok (word TEXT NOT NULL, pair_id INTEGER NOT NULL)")
        for i, (s, ws) in enumerate((("Das ist eine neue Idee.", ("das", "ist", "eine", "neue", "idee")),
                                     ("Wir haben eine neue Wohnung.", ("wir", "haben", "eine", "neue", "wohnung")),
                                     ("Ich gehe in die Schule.", ("ich", "gehe", "in", "die", "schule")),
                                     ("Die Kinder sind in der Schule.", ("die", "kinder", "sind", "in", "der", "schule")),
                                     ("Neue Schule!", ("neue", "schule"))), 1):
            db.execute("INSERT INTO pair VALUES (?, ?, '')", (i, s))
            db.executemany("INSERT INTO tok VALUES (?, ?)", [(x, i) for x in ws])
        db.commit()
        db.close()

    def heads(self, form):
        resolve._CASE.clear()
        with mock.patch.object(resolve, "_engine", return_value=[]), resolve.reader("de", True):
            return [e["headword"] for e in owndict.entries("de", form, quoted=True)][:2]

    def test_no_corpus_as_before(self):
        self.assertEqual(self.heads("neue")[0], "Neue")
        self.assertEqual(self.heads("schule")[0], "Schule")

    def test_the_corpus_says_how_the_word_is_written(self):
        self.install()
        self.assertEqual(self.heads("neue")[0], "neu")
        self.assertEqual(self.heads("schule")[0], "Schule")

    def test_a_word_typed_with_its_capital_is_left_as_it_is(self):
        self.install()
        self.assertEqual(self.heads("Neue")[0], "Neue")


class AVerbLemmaThatMeetsNoVerb(Own):
    """M26 (round three, the coordinator's point 4; M16 reverted): Turkish alınmıştır, the analyzer's lemma alın (a
    VERB: the passive stem), met only alın, the forehead.  A verb lemma that meets no verb entry and ends in one of
    the language's voice endings (rules' verb_voice: the passive -ıl/-ın, the causative -dır/-t, the reciprocal -ış)
    is the derived verb with its infinitive (alınmak) where an entry has it, then its base less the ending (almak).
    vardır (var, existence, read as a verb) ends in none: it stays var, never varmak."""

    def setUp(self):
        super().setUp()
        w = owndict.Writer(owndict.path_for("tr.wiktionary"), "tr")
        for word, pos in (("alın", "noun"), ("alınmak", "verb"), ("almak", "verb"), ("var", "adj"), ("varmak", "verb"),
                          ("yazdır", "noun"), ("yazmak", "verb"), ("yayın", "noun"), ("yayınlanmak", "verb"),
                          ("yaymak", "verb"), ("için", "adp"), ("içmek", "verb"), ("tanımak", "verb"),
                          ("tanıtmak", "verb")):
            w.add({"word": word, "pos": pos, "senses": [sense("Anlam.")]})
        w.close({"name": "Turkish Wiktionary", "rules": "3", "language": "tr"})

    def found(self, form, lemma):
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        tok = {"selection": None, "candidates": [], "words": [{"lemma": lemma, "upos": "VERB"}]}
        with mock.patch.object(analyzer, "available", return_value=True), \
             mock.patch.object(analyzer, "analyze", return_value=None), \
             mock.patch.object(analyzer, "to_plain", return_value={"tokens": [tok]}), \
             mock.patch.object(resolve, "_engine", return_value=[]), \
             mock.patch.object(resolve, "_engine_form_heads", return_value=[]):
            return list(dict.fromkeys(c["headword"] for c in resolve.find("tr", form, sources=["tr.wiktionary"])))

    def test_the_derived_verb_then_its_base(self):
        self.assertEqual(self.found("alınmıştır", "alın")[:2], ["alınmak", "almak"])

    def test_only_its_base_where_the_derived_has_no_entry(self):
        self.assertEqual(self.found("yazdırılmış", "yazdır")[:1], ["yazmak"])

    def test_a_lemma_of_no_voice_ending_stays(self):
        self.assertEqual(self.found("vardır", "var"), ["var"])

    def test_a_later_lemma_that_meets_a_verb_answers_first(self):
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        tok = {"selection": None, "candidates": [], "words": [{"lemma": "yayın", "upos": "VERB"}]}
        with mock.patch.object(analyzer, "available", return_value=True), \
             mock.patch.object(analyzer, "analyze", return_value=None), \
             mock.patch.object(analyzer, "to_plain", return_value={"tokens": [tok]}), \
             mock.patch.object(resolve, "_lemmas", return_value=["yayın", "yayınlanmak"]), \
             mock.patch.object(resolve, "_upos", return_value="verb"), \
             mock.patch.object(resolve, "_engine", return_value=[]), \
             mock.patch.object(resolve, "_engine_form_heads", return_value=[]):
            got = [c["headword"] for c in resolve.find("tr", "yayınlanmamış", sources=["tr.wiktionary"])]
        self.assertEqual(got[:1], ["yayınlanmak"])

    def test_a_closed_class_lemma_stays(self):
        self.assertEqual(self.found("içinse", "için"), ["için"])

    def test_the_derived_verb_the_form_begins_with_leads(self):
        import analyzer
        resolve._LEMMAS.clear()
        resolve._UPOS.clear()
        tok = {"selection": None, "candidates": [], "words": [{"lemma": "tanımak", "upos": "NOUN"}]}
        with mock.patch.object(analyzer, "available", return_value=True), \
             mock.patch.object(analyzer, "analyze", return_value=None), \
             mock.patch.object(analyzer, "to_plain", return_value={"tokens": [tok]}), \
             mock.patch.object(resolve, "_engine", return_value=[]), \
             mock.patch.object(resolve, "_engine_form_heads", return_value=[]):
            got = list(dict.fromkeys(c["headword"] for c in resolve.find("tr", "tanıtmakla", sources=["tr.wiktionary"])))
        self.assertEqual(got[:2], ["tanıtmak", "tanımak"])


class AnAbbreviationTypedWithoutItsFullStop(Own):
    """M27 (round three; the read of seed 1233: Ud, usted's abbreviation, answered by ud, the oud): a word typed with
    its capital that no entry writes so, whose spelling with a full stop is an abbreviation's entry (Ud.), shows that
    abbreviation first; a word an entry writes exactly as typed (Japan) adds none."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("es.wiktionary"), "es")
        for word, pos in (("ud", "noun"), ("Ud.", "abbrev"), ("Sr.", "abbrev"), ("Sol", "propn"), ("Sol.", "abbrev"),
                          ("de", "adp"), ("de.", "abbrev")):
            w.add({"word": word, "pos": pos, "senses": [sense("Sentido.")]})
        w.close({"name": "Spanish Wiktionary", "rules": "3", "language": "es"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("es", form, sources=["es.wiktionary"])]

    def test_the_abbreviation_first(self):
        self.assertEqual(self.heads("Ud")[:2], ["Ud.", "ud"])
        self.assertEqual(self.heads("Sr"), ["Sr."])

    def test_at_the_door_too(self):
        with mock.patch.object(resolve, "_engine", return_value=[]), resolve.reader("es", True):
            self.assertEqual([e["headword"] for e in owndict.entries("es", "Ud", quoted=True)][:1], ["Ud."])

    def test_none_where_an_entry_writes_the_word_so(self):
        self.assertNotIn("Sol.", self.heads("Sol"))
        self.assertNotIn("de.", self.heads("de"))


class AWordOfTheBilingualThatMeansItsLemma(Own):
    """M28 (round three, the coordinator's point 5: the door's own ways answered چیزی چیز, بعدی بعد, the lookup
    nothing): where the bilingual dictionary holds the form as a word of its own (bilingual_word_stops: کمان, bow, is
    no form of کم, little), the analyzer's lemma still answers when the bilingual's senses of the two share a word
    (چیزی "something" and چیز "thing, something"; معلمی "teaching" and معلم "teacher": an English word's first four
    letters, a word of four or more, the common ones aside)."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("چیز", "noun"), ("کم", "adj"), ("معلم", "noun"), ("جهان", "noun"), ("کلید", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'چیزی', 'pron', 'something'), (2, 'چیز', 'noun', 'thing\nmatter\nsomething'),"
            " (3, 'کمان', 'noun', 'bow\narch\narc'), (4, 'کم', 'adj', 'few, little\nscarce, rare, lacking'),"
            " (5, 'معلمی', 'noun', 'tutorship\nteaching'), (6, 'معلم', 'noun', 'teacher'),"
            " (7, 'جهانی', 'adj', 'a male or female given name'), (8, 'جهان', 'noun', 'world\na male given name'),"
            " (9, 'کلیدی', 'adj', 'key (important, critical)'), (10, 'کلید', 'noun', 'key\nclef'),"
            " (11, 'کمی', 'adv', 'a bit, the one'), (12, 'کمک', 'noun', 'help, the one');")
        own = [s for s in resolve._sources("fa", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("fa", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)
        e = mock.patch.object(resolve, "_engine", return_value=[])
        e.start()
        self.addCleanup(e.stop)

    def heads(self, form, lemmas):
        with mock.patch.object(resolve, "_lemmas", return_value=lemmas):
            return [c["headword"] for c in resolve.find("fa", form, analyze=True, sources=["fa.wiktionary"])]

    def test_a_word_that_means_its_lemma(self):
        self.assertEqual(self.heads("چیزی", ["چیز"])[:1], ["چیز"])
        self.assertEqual(self.heads("معلمی", ["معلم"])[:1], ["معلم"])
        self.assertEqual(self.heads("کلیدی", ["کلید"])[:1], ["کلید"])       # a word of three letters, key

    def test_a_word_that_does_not(self):
        self.assertEqual(self.heads("کمان", ["کم"]), [])
        # a given name is no meaning shared: never the analyzer's lemma; since M46 (the coordinator's ruling of
        # 12-26) the base of a derived word in -ی, shown as such, whether or not the bilingual holds the form
        with mock.patch.object(resolve, "_lemmas", return_value=["جهان"]):
            got = resolve.find("fa", "جهانی", analyze=True, sources=["fa.wiktionary"])
        self.assertEqual([(c["headword"], c["how"][0]["step"]) for c in got], [("جهان", "base")])
        self.assertEqual(self.heads("کمی", ["کم"]), [])          # nor the commonest words (bit, the, one)


class PersianTypedWithTheArabicLetters(Own):
    """M29 (round three, the fresh page sample of seed 1234: 9 of 60 Persian forms the lookup left unanswered were
    typed with the Arabic ي and ك, as an Arabic keyboard writes them: دزديدين, ميرفتي, مامورين): the form is read in
    the language's own letters (lib/letters.json "same": ي is ی, ك is ک) before any step, so that the bilingual
    dictionary's form rows (written in Persian letters, never folded) and the endings meet it as they meet دزدیدین."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("دزدیدن", "verb"), ("کارمند", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'دزدیدن', 'verb');"
            "INSERT INTO form VALUES ('دزدیدین', 1, 'indicative past plural second-person');")
        own = [s for s in resolve._sources("fa", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("fa", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_the_arabic_letters_read_as_persian(self):
        self.assertEqual(self.heads("دزدیدین")[:1], ["دزدیدن"])
        self.assertEqual(self.heads("دزديدين")[:1], ["دزدیدن"])
        self.assertEqual(self.heads("كارمندها")[:1], ["کارمند"])


class AnItalianCompoundTheBilingualStates(Own):
    """M31 (round three, the fresh page sample of seed 1234: mettila, bevilo, ditele, which only the door's own
    temporary ways answered): the bilingual dictionary's own statement that a form is "compound of metti, the
    second-person singular imperative form of mettere, with la" (rules' bilingual_compound, it.lookup.json) is a
    form row like any other: the own entry of mettere, a verb, answers; a word the own source holds as written
    (aprile, April, which the bilingual also gives as apri + le) is never so read."""

    def setUp(self):
        super().setUp()
        import analyzer
        import sqlite3
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("it.wiktionary"), "it")
        for word, pos in (("mettere", "verb"), ("aprile", "noun"), ("aprire", "verb"), ("bere", "noun"), ("bere", "verb")):
            w.add({"word": word, "pos": pos, "senses": [sense("Senso.")]})
        w.close({"name": "Italian Wiktionary", "rules": "3", "language": "it"})
        self.engine = sqlite3.connect(":memory:")
        self.engine.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);"
            "INSERT INTO entry VALUES (1, 'mettila', 'verb', 'compound of metti, the second-person singular imperative"
            " form of mettere, with la'), (2, 'aprile', 'verb', 'compound of apri, the second-person singular"
            " imperative form of aprire, with le'), (3, 'bevilo', 'verb', 'compound of bevi, the second-person"
            " singular imperative form of bere, with lo');")
        own = [s for s in resolve._sources("it", None) if s[1] == "own"]
        q = mock.patch.object(resolve, "_sources", side_effect=lambda code, sources: [
            s for s in [("it", "engine", None, self.engine)] + own if sources is None or s[0] in sources])
        q.start()
        self.addCleanup(q.stop)

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [(c["headword"], c.get("pos") or "") for c in resolve.find("it", form, sources=["it.wiktionary"])]

    def test_the_compounds_verb(self):
        self.assertEqual([h for h, _p in self.heads("mettila")], ["mettere"])
        self.assertEqual([h for h, _p in self.heads("bevilo")], ["bere"])      # the verb only, not the noun

    def test_a_word_held_as_written(self):
        self.assertEqual([h for h, _p in self.heads("aprile")], ["aprile"])


class ThePersianSpokenReading(Own):
    """M30 (round three, the coordinator's point 5: مگه مگر stays): the spoken pass (lib/spoken.py, reached through
    the bilingual dictionary's look-up) is the own source's last step: its formal word, or the words a join is
    written for (اینکه: این, که), or the host its clitics were taken off (چطوره: چطور), each looked for in the own
    source.  A reading of the pass's table or of the dictionary's own colloquial page is taken; one of its rules
    only where no other reading of the form competes; one the rules' "refuse" names a guess ("every piece is a
    word": استراحتی is no است را حتی) never."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("مگر", "conj"), ("این", "pron"), ("که", "conj"), ("چطور", "adv"), ("است", "verb"),
                          ("را", "part"), ("حتی", "adv"), ("گرچ", "noun"), ("فراوان", "adj"), ("ی", "letter"),
                          ("بَه", "intj"), ("به", "adp"), ("عنوان", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})
        said = {
            "مگه": [{"headword": "مگر", "spoken": {"kind": "table", "as": "مگر", "why": "spoken for مگر"}},
                    {"headword": "مگ"}],
            "اینکه": [{"headword": "این", "spoken": {"kind": "rule", "as": "این که", "why": "این که written together",
                                                     "parts": ["این", "که"]}}],
            "چطوره": [{"headword": "چطور", "spoken": {"kind": "rule", "as": "چطور است", "parts": ["چطور", "است"],
                                                      "pieces": [{"text": "ه", "role": "copula"}],
                                                      "why": "spoken -ه for است: the copula"}}],
            "استراحتی": [{"headword": "است", "spoken": {"kind": "rule", "as": "است را حتی", "parts": ["است", "را", "حتی"],
                                                        "why": "است را حتی written together: every piece is a word"}}],
            "گرچه": [{"headword": "گرچ", "spoken": {"kind": "rule", "as": "گرچ است", "parts": ["گرچ", "است"],
                                                    "pieces": [{"text": "ه", "role": "copula"}],
                                                    "why": "spoken -ه for است: the copula"}},
                     {"headword": "اگرچه"}],
            "فراونی": [{"headword": "فراوان", "spoken": {"kind": "rule", "as": "فراوانی", "parts": ["فراوان", "ی"],
                                                        "why": "spoken for فراوان (ā said u before a nasal)"}}],
            "بعنوان": [{"headword": "به عنوان", "spoken": {"kind": "rule", "as": "به عنوان",
                                                          "why": "به عنوان written together"}}],
        }
        q = mock.patch.object(resolve, "_spoken_look_up", side_effect=lambda code, form: said.get(form, []))
        q.start()
        self.addCleanup(q.stop)

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return list(dict.fromkeys(c["headword"] for c in resolve.find("fa", form, sources=["fa.wiktionary"])))

    def test_a_reading_taken(self):
        self.assertEqual(self.heads("مگه"), ["مگر"])
        self.assertEqual(self.heads("اینکه"), ["این", "که"])
        self.assertEqual(self.heads("چطوره"), ["چطور"])
        self.assertEqual(self.heads("فراونی"), ["فراوان"])          # never the letter ی
        self.assertEqual(self.heads("بعنوان"), ["به", "عنوان", "بَه"])   # each word's own spelling first

    def test_a_reading_refused(self):
        self.assertEqual(self.heads("استراحتی"), [])
        with mock.patch.object(resolve, "_affix_routes", return_value=[]):     # the copula's peel aside
            self.assertEqual(self.heads("گرچه"), [])     # a rule's reading, another reading beside it


class ThePersianAdverbialEnding(Own):
    """M32 (round three, the read of the page, seed 1234: جوانمردانه lost جوانمرد when the door's unguarded ways
    went): the adverbial and adjectival -انه (-āne: جوانمردانه, غمگینانه, دوستانه) is a rule of the language's
    endings (lib/lang/fa.lookup.json), its stem an adjective or a noun; a word the source holds as written stays."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        for word, pos in (("جوانمرد", "adj"), ("غمگین", "adj"), ("خانه", "noun"), ("خ", "letter")):
            w.add({"word": word, "pos": pos, "senses": [sense("معنی.")]})
        w.close({"name": "Persian Wiktionary", "rules": "2", "language": "fa"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("fa", form, sources=["fa.wiktionary"])]

    def test_the_stem(self):
        self.assertEqual(self.heads("جوانمردانه")[:1], ["جوانمرد"])
        self.assertEqual(self.heads("غمگینانه")[:1], ["غمگین"])
        self.assertEqual(self.heads("خانه"), ["خانه"])


class ALemmaThatMeetsNoEntry(Own):
    """M33 (round four, point 1a; the read of the page, seed 1234: candeline lost candela, rosats lost rosar): an
    analyzer lemma that meets NO entry is reduced by the language's derivational endings, a closed class as data
    (rules' lemma_reduce: Italian diminutives -ina -> -a, a participle -ato -> -are; Catalan -at -> -ar), to a word
    that has an entry of the part of speech the rule names; a lemma that meets an entry, or a reduction to no such
    entry (kate, the analyzer's kata), gives nothing new."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("it.wiktionary"), "it")
        for word, pos in (("candela", "noun"), ("scremare", "verb"), ("casino", "noun"), ("caso", "noun"),
                          ("kat", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("Senso.")]})
        w.close({"name": "Italian Wiktionary", "rules": "3", "language": "it"})

    def heads(self, form, lemmas):
        with mock.patch.object(resolve, "_engine", return_value=[]), \
                mock.patch.object(resolve, "_lemmas", return_value=lemmas):
            return [c["headword"] for c in resolve.find("it", form, sources=["it.wiktionary"])]

    def test_reduced_to_the_word_with_an_entry(self):
        self.assertEqual(self.heads("candeline", ["candelina"]), ["candela"])
        self.assertEqual(self.heads("scremati", ["scremato"]), ["scremare"])

    def test_nothing_new(self):
        self.assertEqual(self.heads("casini", ["casino"]), ["casino"])      # its lemma has an entry: never caso
        self.assertEqual(self.heads("kate", ["kata"]), [])

    def test_after_the_peel(self):
        self.assertEqual(self.heads("scrematelo", ["scremato"])[:1], ["scremare"])


class AFormCleanedAtItsEdges(Own):
    """M34 (round four, point 1b; the read of the page, seed 1234: ben- lost ben): a typed form that nothing
    answers as typed is looked up again without what is not a letter at its edges (a hyphen, a full stop, a
    quote), except what the language writes at a word's edge (rules' edge_keep: the apostrophe of Italian po',
    French l'): ba' is no ba."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        for code, words in (("tr", ("ben", "-ben")), ("fr", ("ba", "l'"))):
            w = owndict.Writer(owndict.path_for("%s.wiktionary" % code), code)
            for word in words:
                w.add({"word": word, "pos": "noun", "senses": [sense("Sens.")]})
            w.close({"name": "Wiktionary", "rules": "3", "language": code})

    def heads(self, code, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find(code, form, sources=["%s.wiktionary" % code])]

    def test_cleaned(self):
        self.assertEqual(self.heads("tr", "ben-"), ["ben"])
        self.assertEqual(self.heads("tr", "«ben»"), ["ben"])
        self.assertEqual(self.heads("tr", "-ben"), ["-ben"])          # as typed first

    def test_kept(self):
        self.assertEqual(self.heads("fr", "ba'"), [])
        self.assertEqual(self.heads("fr", "l'"), ["l'"])


class AnAbbreviationsPlural(Own):
    """M35 (round four, point 1c; the read of the page, seed 1234: cds lost CD): where nothing else answers, a form
    whose stem before the language's plural ending of an abbreviation (rules' abbrev_plural: -s), written in
    capitals, is an all-capital abbreviation's headword (cds: CD, dvds: DVD) is answered by it; a stem of one
    letter, or a headword not all capitals, never."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("es.wiktionary"), "es")
        for word, pos in (("CD", "abbrev"), ("DVD", "abbrev"), ("A", "abbrev"), ("Kd", "abbrev")):
            w.add({"word": word, "pos": pos, "senses": [sense("Sentido.")]})
        w.close({"name": "Spanish Wiktionary", "rules": "3", "language": "es"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find("es", form, sources=["es.wiktionary"])]

    def test_the_plural(self):
        self.assertEqual(self.heads("cds"), ["CD"])
        self.assertEqual(self.heads("DVDs"), ["DVD"])

    def test_never(self):
        self.assertEqual(self.heads("as"), [])
        self.assertEqual(self.heads("kds"), [])


class AFormRowTypedWithoutItsAccents(Own):
    """M36 (round four, point 2: the page's "an entry exists" forms sorted against the raw records: numero,
    problemes, avro, sabeis, işığa, bakalim have no record as typed; the form written with its accents is a form row
    the source holds): where nothing else answers, a form row of the language's sources whose letters agree once
    the accents are set aside (lib/letters.py accented_forms; Turkish also ı ş ç ğ ö ü typed i s c g o u) answers by
    its lemma."""

    def setUp(self):
        super().setUp()
        import analyzer
        import letters
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        for code, words, forms in (("fr", ("problème",), (("problèmes", "problème"),)),
                                   ("tr", ("ışık", "bakmak"), (("ışığa", "ışık"), ("bakalım", "bakmak")))):
            w = owndict.Writer(owndict.path_for("%s.wiktionary" % code), code)
            for word in words:
                w.add({"word": word, "pos": "noun" if code == "fr" or word == "ışık" else "verb",
                       "senses": [sense("Sens.")]})
            for f, l in forms:
                w.form(f, l, [])
            w.close({"name": "Wiktionary", "rules": "3", "language": code})

    def heads(self, code, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find(code, form, sources=["%s.wiktionary" % code])]

    def test_the_accents(self):
        self.assertEqual(self.heads("fr", "problemes"), ["problème"])
        self.assertEqual(self.heads("tr", "işığa"), ["ışık"])
        self.assertEqual(self.heads("tr", "bakalim"), ["bakmak"])


class AWordTypedWithoutItsEdgeMark(Own):
    """M37 (round four, point 2: dra and dell have no record as typed; dra., an abbreviation, and dell', an elided
    preposition, have): where nothing else answers, the entry written as the form with a full stop (an
    abbreviation's) or with the apostrophe the language writes at a word's edge (rules' edge_keep), answers."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        for code, words in (("es", (("dra.", "abbrev"), ("casa.", "noun"))), ("it", (("dell'", "prep"),))):
            w = owndict.Writer(owndict.path_for("%s.wiktionary" % code), code)
            for word, pos in words:
                w.add({"word": word, "pos": pos, "senses": [sense("Senso.")]})
            w.close({"name": "Wiktionary", "rules": "3", "language": code})

    def heads(self, code, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find(code, form, sources=["%s.wiktionary" % code])]

    def test_the_mark(self):
        self.assertEqual(self.heads("es", "dra"), ["dra."])
        self.assertEqual(self.heads("it", "dell"), ["dell'"])

    def test_not_an_abbreviation(self):
        self.assertEqual(self.heads("es", "casa"), [])
        self.assertEqual(self.heads("es", "dell"), [])          # Spanish keeps no apostrophe at an edge


class AVerbWithItsEnclitics(Own):
    """M38 (round four, point 2: decírtelo, dármelo, déme have no record as typed; decir, dar have): where nothing
    else answers, one or two enclitic pronouns are taken off the end (rules' enclitics: Spanish with no joiner, the
    stem's written accent then set aside; Catalan after a hyphen), and the stem answers where it reaches a VERB, as
    written or by its form rows; a stem that reaches no verb (calle: no verb cal) gives nothing."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()
        w = owndict.Writer(owndict.path_for("es.wiktionary"), "es")
        for word, pos in (("decir", "verb"), ("dar", "verb"), ("cal", "noun")):
            w.add({"word": word, "pos": pos, "senses": [sense("Sentido.")]})
        w.form("dé", "dar", [])
        w.close({"name": "Spanish Wiktionary", "rules": "3", "language": "es"})
        w = owndict.Writer(owndict.path_for("ca.wiktionary"), "ca")
        w.add({"word": "etiquetar", "pos": "verb", "senses": [sense("Sentit.")]})
        w.close({"name": "Catalan Wiktionary", "rules": "3", "language": "ca"})

    def heads(self, code, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [c["headword"] for c in resolve.find(code, form, sources=["%s.wiktionary" % code])]

    def test_the_verb(self):
        self.assertEqual(self.heads("es", "decírtelo"), ["decir"])
        self.assertEqual(self.heads("es", "dármelo"), ["dar"])
        self.assertEqual(self.heads("es", "déme"), ["dar"])
        self.assertEqual(self.heads("ca", "etiquetar-hi"), ["etiquetar"])

    def test_no_verb(self):
        self.assertEqual(self.heads("es", "calle"), [])


class AFormKnownInOneDictionaryIsPeeledInAnother(Own):
    """M41 (the dictdoor lane, 2026-12-26: test_dictdoor_sources' evler, red without the Turkish analyzer; the
    coordinator's ruling: every dictionary in its own right): Wiktionary lists evler as a form of ev; KeNet has ev and
    no form rows.  The form being known, the stop rule peeled KeNet by the safe rules only, so KeNet answered nothing.
    A word any dictionary reached for the form is asked of every other (ev in KeNet); a word none reached is not."""

    def setUp(self):
        super().setUp()
        import analyzer
        p = mock.patch.object(analyzer, "available", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        resolve._LEMMAS.clear()

    def build(self, kenet):
        w = owndict.Writer(owndict.path_for("tr.wiktionary"), "tr")
        w.add({"word": "ev", "pos": "noun", "senses": [sense("İçinde oturulan yapı.")]})
        w.form("evler", "ev", ["plural"])
        w.close({"name": "Turkish Wiktionary", "rules": "3", "language": "tr"})
        w = owndict.Writer(owndict.path_for("tr.kenet"), "tr")
        for word in kenet:
            w.add({"word": word, "pos": "noun", "senses": [sense("Bir yer.")]})
        w.close({"name": "KeNet", "rules": "3", "language": "tr"})

    def heads(self, form):
        with mock.patch.object(resolve, "_engine", return_value=[]):
            return [(c["source"], c["headword"]) for c in resolve.find("tr", form, sources=["tr.wiktionary", "tr.kenet"])]

    def test_the_same_word_in_the_other(self):
        self.build(["ev"])
        self.assertEqual(sorted(self.heads("evler")), [("tr.kenet", "ev"), ("tr.wiktionary", "ev")])

    def test_never_another_word(self):
        self.build(["evle"])
        self.assertEqual(self.heads("evler"), [("tr.wiktionary", "ev")])


class ALonePronounKeepsItsAdjective(unittest.TestCase):
    """M50 (the four-way read of seed 1235): a word typed alone that the analyzer reads as a pronoun keeps the same
    word's adjective -- the determiner, as these dictionaries write it -- in its dictionary place, where the
    language's rules say so (Spanish, French, Catalan); elsewhere the pronoun leads, as before."""

    ENTRIES = [{"headword": "aquest", "pos": "adj", "senses": [{"definition": "Demostratiu"}]},
               {"headword": "aquest", "pos": "pron", "senses": [{"definition": "Aquesta cosa."}]}]

    def shown(self, rule):
        with mock.patch.object(resolve, "_lemmas", return_value=["aquest"]), \
             mock.patch.object(resolve, "_upos", return_value="PRON"), \
             mock.patch.object(resolve, "rules", return_value={"lone_pronoun_keeps_adjective": True} if rule else {}):
            return [e["pos"] for e in resolve.shown_order("ca", "aquest", [dict(e) for e in self.ENTRIES])]

    def test_the_adjective_keeps_its_place(self):
        self.assertEqual(self.shown(True), ["adj", "pron"])

    def test_without_the_rule_the_pronoun_leads(self):
        self.assertEqual(self.shown(False), ["pron", "adj"])

    def test_a_word_with_no_pronoun_entry_is_not_reordered(self):
        es = [{"headword": "prune", "pos": "noun", "senses": []}, {"headword": "prune", "pos": "adj", "senses": []}]
        with mock.patch.object(resolve, "_lemmas", return_value=["prune"]), \
             mock.patch.object(resolve, "_upos", return_value="PRON"), \
             mock.patch.object(resolve, "rules", return_value={"lone_pronoun_keeps_adjective": True}):
            self.assertEqual([e["pos"] for e in resolve.shown_order("fr", "prunes", es)], ["noun", "adj"])

    def test_the_languages_that_take_it(self):
        self.assertEqual(sorted(c for c in ("ar", "ca", "de", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh")
                                if resolve.rules(c).get("lone_pronoun_keeps_adjective")), ["ca", "es", "fr"])
