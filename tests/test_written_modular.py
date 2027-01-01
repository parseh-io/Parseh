# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WRITTEN DATABASE GROWS WITHOUT CODE (a0.8.7, lane written-use; the owner, 2026-12-26: "we are building it so
that data can be increased in the future, so it must be modular"; docs/written-database.md "Enlarging one language").

    python3 -m unittest tests.test_written_modular

1. A file is the whole declaration: a made-up file for a language with none today (German, written with spaces;
   Chinese, without) in a temporary data folder reaches the Dictionary door, the readers' panel and the Vocabulary
   list, and a pack build, with no line of code; its gloss language is read from its name (a made-up fa-it file is
   read for Italian glosses and never for English ones).
2. An entry's id is what the row is, not where it stands: ten rows inserted before it leave it as it was, and a pack
   line made before still finds its entry; no two entries of a shipped file share an id.
3. A pack records the file it read (has.written: digest, rows); the file grown, the pack is behind, by the reason
   wordjobs gives for any other part.
4. Every shipped file compiles with no row dropped; a language with no file has no source, no rows, no request.
"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import lookup                            # noqa: E402
import owndict                           # noqa: E402
import writtensource                     # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SHIPPED = os.path.join(REPO, "data", "written")
HEADER = ["head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach",
          "example", "rank", "batch"]


def row(head, meanings, rank, batch="x-b01", kind="word", pos="NOUN", **kw):
    r = {"head": head, "kind": kind, "parts": head, "pos": pos, "meanings": meanings, "rank": str(rank),
         "batch": batch, "proof": json.dumps({"check": "kept"})}
    r.update(kw)
    return r


def write(folder, name, rows):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
        fh.write("\t".join(HEADER) + "\n")
        for r in rows:
            fh.write("\t".join(r.get(k, "") for k in HEADER) + "\n")


# made-up entries for languages with no file today: test data, read by no code
DE = [row("Feierabend", "the end of the working day; time off after work", 10, "de-b01"),
      row("auf jeden Fall", "in any case; definitely", 11, "de-b01", kind="phrase", pos="ADV")]
ZH = [row("加油", "come on!; keep it up", 5, "zh-b01", kind="phrase", pos="INTJ"),
      row("马马虎虎", "so-so; careless", 6, "zh-b01", pos="ADJ")]


class MadeUp(unittest.TestCase):
    """A temporary data folder holding the shipped record and made-up files; no dictionary installed."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="writtenmod-")
        self.data = os.path.join(self.tmp, "written")
        os.makedirs(self.data)
        shutil.copy(os.path.join(SHIPPED, "source.json"), self.data)
        os.makedirs(os.path.join(self.tmp, "dict"))
        for p in (mock.patch.object(writtensource, "SHIPPED", self.data),
                  mock.patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def answer(self, code, body, gloss="en"):
        import serve
        h = serve.Handler.__new__(serve.Handler)
        return h._lookup_answer(code, body, gloss)


class AFileIsTheWholeDeclaration(MadeUp):
    def test_german_and_chinese_reach_every_place(self):
        write(self.data, "de-en.written.tsv", DE)
        write(self.data, "zh-en.written.tsv", ZH)
        self.assertEqual(writtensource.languages_with(), ["de", "zh"])
        for code, rows, text in (("de", DE, "Nach dem Feierabend gehe ich auf jeden Fall nach Hause."),
                                 ("zh", ZH, "我们一起加油吧")):
            # the source, as the door lists it
            got = [x for x in owndict.sources(code, written=True) if x["format"] == "written"]
            self.assertEqual([(x["id"], x["entries"], x["explained_in"]) for x in got],
                             [("%s.written-en" % code, len(rows), "en")], code)
            # an entry by its head
            e = owndict.entries(code, rows[0]["head"], written=True)
            self.assertEqual([x["headword"] for x in e], [rows[0]["head"]], code)
            # the panel: no dictionary installed, the written entries alone
            a = self.answer(code, {"text": text, "sentence": text})
            self.assertTrue(a["help"] and a["written_available"], code)
            heads = {w["headword"] for r in a.get("written_rows") or [] for w in r["written"]}
            self.assertIn(rows[0]["head"], heads, (code, a.get("written_rows")))
            # the Vocabulary list
            v = self.answer(code, {"written": [r["head"] for r in rows]})
            self.assertEqual(sorted(v["written"]), sorted(r["head"] for r in rows), code)

    def test_a_chinese_entry_is_found_by_either_script(self):
        """The row's proof names the word in the two scripts: the one it is not written in finds it too, in the
        source, the panel and the Vocabulary list; a row that names none answers to its head alone."""
        two = json.dumps({"scripts": {"traditional": "看不慣", "simplified": "看不惯"}}, ensure_ascii=False)
        write(self.data, "zh-en.written.tsv", [dict(row("看不惯", "cannot stand the sight of", 7, "zh-b01", pos="VERB"),
                                                    proof=two)] + ZH)
        for w in ("看不惯", "看不慣"):
            got = owndict.entries("zh", w, written=True)
            self.assertEqual([x["headword"] for x in got], ["看不惯"], w)
            a = self.answer("zh", {"text": "我" + w + "他", "sentence": "我" + w + "他"})
            self.assertEqual([(r["word"], r["written"][0]["headword"]) for r in a["written_rows"]], [(w, "看不惯")])
            self.assertEqual(sorted(self.answer("zh", {"written": [w]})["written"]), [w])
        self.assertEqual(owndict.entries("zh", "馬馬虎虎", written=True), [])

    def test_the_door_lists_it(self):
        import dictdoor
        write(self.data, "de-en.written.tsv", DE)
        self.assertIn("de.written-en", [s["id"] for s in dictdoor.sources("de")])
        self.assertNotIn("written", " ".join(s["id"] for s in dictdoor.sources("fr")))

    def test_the_gloss_language_is_the_file_s_name(self):
        write(self.data, "fa-it.written.tsv", [row("جرئت داشتن", "osare; avere il coraggio", 3, "fa-b01",
                                                   kind="compound-verb", pos="VERB")])
        self.assertEqual(writtensource.glosses("fa"), ["it"])
        x = [x for x in owndict.sources("fa", written=True) if x["format"] == "written"]
        self.assertEqual([(s["id"], s["explained_in"]) for s in x], [("fa.written-it", "it")])
        # a reader glossed in Italian has it, one glossed in English nothing
        self.assertTrue(self.answer("fa", {"text": "جرئت"}, "it")["written_available"])
        a = self.answer("fa", {"text": "جرئت"}, "en")
        self.assertFalse(a["written_available"])
        self.assertNotIn("written_rows", a)
        self.assertEqual(self.answer("fa", {"written": ["جرئت داشتن"]}, "en")["written"], {})
        self.assertEqual(sorted(self.answer("fa", {"written": ["جرئت داشتن"]}, "it")["written"]), ["جرئت داشتن"])

    def test_a_language_with_no_file_is_as_before(self):
        write(self.data, "de-en.written.tsv", DE)
        for code in ("fr", "es", "it", "ca", "zh", "en", "fa"):
            self.assertEqual([x for x in owndict.sources(code, written=True) if x["format"] == "written"], [], code)
            a = self.answer(code, {"text": "casa", "sentence": "casa"})
            self.assertFalse(a["written_available"], code)
            self.assertNotIn("written_rows", a, code)
            self.assertNotIn("written_source", a, code)
            self.assertEqual(self.answer(code, {"written": ["casa"]})["written"], {}, code)


class AnIdSurvivesGrowth(MadeUp):
    def ids(self, code="de"):
        c = writtensource.connection(code, "en")
        return {w: i for i, w in c.execute("SELECT id, word FROM entry")}

    def test_rows_inserted_before_and_a_mended_meaning_leave_every_id(self):
        write(self.data, "de-en.written.tsv", DE)
        before = self.ids()
        old = "de.written-en:%d" % before["Feierabend"]
        more = [row("Wort%d" % k, "word %d" % k, 100 + k, "de-b02") for k in range(10)]
        mended = [dict(DE[0], meanings="the end of the working day"), DE[1]]
        write(self.data, "de-en.written.tsv", more + list(reversed(mended)))
        after = self.ids()
        self.assertEqual({w: after[w] for w in before}, before)
        # a reference made before (a pack's wentry, a kept gloss at the door) still finds its entry
        e = owndict.entry("de", old)
        self.assertEqual((e["headword"], e["senses"][0]["definition"]), ("Feierabend", "the end of the working day"))

    def test_one_head_of_two_kinds_has_two_ids(self):
        write(self.data, "de-en.written.tsv", [row("Feierabend", "the end of the working day", 10, "de-b01"),
                                               row("Feierabend", "time to stop!", 10, "de-b01", kind="phrase",
                                                   pos="INTJ")])
        got = owndict.entries("de", "Feierabend", written="en")
        self.assertEqual(sorted(e["kind"] for e in got), ["phrase", "word"])
        self.assertEqual(len({e["id"] for e in got}), 2)

    def test_no_two_entries_of_a_shipped_file_share_an_id(self):
        with mock.patch.object(writtensource, "SHIPPED", SHIPPED):
            for code in writtensource.languages_with():
                rows = writtensource.rows(code, "en")
                ids = [writtensource.entry_id(r) for r in rows]
                self.assertEqual(len(ids), len(set(ids)), code)


class EveryShippedFile(unittest.TestCase):
    def test_compiled_whole_count_in_count_out(self):
        self.assertIn("fa", writtensource.languages_with())     # which there are: tests/test_written_source.py
        for code in writtensource.languages_with():
            p = writtensource.path_for(code, "en")
            with open(p, encoding="utf-8") as fh:
                n_in = sum(1 for _ in fh) - 1
            c = writtensource.connection(code, "en")
            n_out = c.execute("SELECT COUNT(*) FROM entry").fetchone()[0]
            self.assertEqual(writtensource.dropped(code, "en"), [], code)
            self.assertEqual(n_out, n_in, code)
            self.assertEqual(writtensource.stamp(code, "en")["rows"], n_in, code)


class AHeadAsATextWritesIt(unittest.TestCase):
    """Over the real shipped files, no dictionary installed: each head is drawn from the file, never named here."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="writtenreal-")
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def heads(self, code, q):
        return [e["headword"] for e in owndict.entries(code, q, written="en")]

    def test_arabic_with_and_without_its_marks(self):
        import unicodedata

        def bare(t):
            # the marks a text may leave out (vowels, shadda), never a letter's own part (the hamza of ئ)
            return "".join(ch for ch in unicodedata.normalize("NFC", t) if unicodedata.category(ch) != "Mn")
        marked = [r for r in writtensource.rows("ar", "en") if bare(r["head"]) != r["head"]]
        self.assertGreater(len(marked), 20)
        missed = [r["head"] for r in marked if r["head"] not in self.heads("ar", bare(r["head"]))]
        self.assertEqual(missed, [])
        r = marked[0]
        self.assertIn(r["head"], self.heads("ar", r["head"]))

    def test_every_head_of_every_file_is_found_as_written(self):
        for code in writtensource.languages_with():
            missed = [r["head"] for r in writtensource.rows(code, "en") if r["head"] not in self.heads(code, r["head"])]
            self.assertEqual(missed, [], code)

    def test_a_language_without_spaces_finds_its_heads_inside_a_text(self):
        import lookupwritten
        for code in writtensource.languages_with():
            import languages
            if languages.get_or_default(code).spaced:
                continue
            rows = [r for r in writtensource.rows(code, "en") if len(r["head"]) > 1][:40]
            for r in rows:
                text = "\u3002" + r["head"] + "\u3002"        # the head between two full stops, nothing else
                got = [x["word"] for x in lookupwritten.rows_alone(code, "en", text)]
                self.assertIn(r["head"], got, (code, r["head"]))

    def test_an_inflected_form_through_the_dictionary_s_reading(self):
        # the panel's own path: the dictionary's first hit reads the inflected word as its lemma, and the written
        # entries of the lemma are shown (lookupwritten.rows); with no dictionary an inflected form finds nothing,
        # and the page's own help says the dictionary is what reads inflections
        import lookupwritten
        for code in ("tr", "hi", "ar", "fa"):
            r = next(r for r in writtensource.rows(code, "en") if r["kind"] == "word" and " " not in r["head"])
            form = r["head"] + "\u0000x"                   # a stand-in spelling no file holds
            result = {"words": [{"word": form, "i": 0, "hits": [{"headword": r["head"]}]}]}
            got = lookupwritten.rows(code, "en", result, form)
            self.assertIn(r["head"], [e["headword"] for x in got for e in x["written"]], code)


class APackSaysWhatItReadAndFallsBehind(MadeUp):
    def test_the_stamp_and_the_reason(self):
        import wordjobs
        import wordpack
        write(self.data, "de-en.written.tsv", DE)
        st = writtensource.stamp("de", "en")
        meta = {"has": json.dumps({"written": dict(st, source="x")})}
        with mock.patch.object(wordpack, "RULE_WRITTEN_SENSES", True):
            self.assertEqual(wordjobs._written_behind("de", "en", meta), "")
            write(self.data, "de-en.written.tsv", DE + [row("Weltschmerz", "world-weariness", 12, "de-b02")])
            self.assertIn("enlarged or changed", wordjobs._written_behind("de", "en", meta))
            self.assertIn("came with Parseh", wordjobs._written_behind("de", "en", {"has": "{}"}))
            self.assertEqual(wordjobs._written_behind("fr", "en", {"has": "{}"}), "")
        with mock.patch.multiple(wordpack, RULE_WRITTEN_SENSES=False, RULE_WRITTEN_UNITS=False):
            self.assertEqual(wordjobs._written_behind("de", "en", {"has": "{}"}), "")


if __name__ == "__main__":
    unittest.main()
