#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE REVIEW OF THE DOUBTFUL PASSAGES BY AN AI ASSISTANT (a0.8.7; lib/glossreview.py, docs/glossing.md "The review by
an AI assistant").

    python3 -m unittest discover -s tests -p test_glossreview.py

SET-UP: no dictionary, no analyzer, no model installed (dict/ empty: the dictionary lines are mocked where a test is
about them).  On scratch copies of the Persian fixture book and video, glossing.json written in the stored doubt's
form (test_glossdoubt's own records), and a synthetic text on the Texts shelf in a temporary store: the selection,
the folder, the checks of an answer, the write through the parseh-gloss door, the reviewed mark (never offered
again, never overwritten by a re-gloss), the take back, and the "derive": false rule.  Standard library only.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glossing                   # noqa: E402
import glossjob                   # noqa: E402
import glossland                  # noqa: E402
import glossreview                # noqa: E402
import tasks                      # noqa: E402
import texts                      # noqa: E402
import test_glossdoubt as D       # noqa: E402

import modtemp                     # noqa: E402  its own stores, removed when it ends
glossjob.PACE_STORE = os.path.join(modtemp.folder("parseh-pace-"), "glosspace.json")
tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")


def answers(where_surface, lines):
    surface, where = where_surface
    p = glossreview._answers_path(surface, where)
    with open(p, "w", encoding="utf-8") as f:
        for l in lines:
            f.write((l if isinstance(l, str) else json.dumps(l, ensure_ascii=False)) + "\n")


class _Store(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="parseh-review-")
        self.addCleanup(shutil.rmtree, self.td, True)
        p = mock.patch.object(glossreview, "STORE", os.path.join(self.td, "review"))
        p.start()
        self.addCleanup(p.stop)
        r = mock.patch.object(glossjob, "REBUILD", None)
        r.start()
        self.addCleanup(r.stop)


class Book(_Store):
    def setUp(self):
        super().setUp()
        self.d = os.path.join(self.td, "mini-fa")
        shutil.copytree(D.FA, self.d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
        first, last = glossjob.whole("book", self.d)
        _ctx, units = glossland._units("book", self.d, first, last)
        self.chunks = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
        ch = self.chunks
        self.doc = {"v": 1, "chapters": {}, "chunks": {}, "names": {"v": glossjob.NAMES_V, "names": ["ایران"],
                                                                     "book_names": {"ایران": "Iran"}}}
        recs = [(ch[0], D.record(ch[0][1], D.doubt(silent=True))),
                (ch[1], D.record(ch[1][1], D.doubt(outcome="refuse"))),
                (ch[2], D.record(ch[2][1], D.doubt(strength=0.95))),           # sure enough: never offered
                (ch[3], D.record(ch[3][1], D.doubt(strength=0.1, silent=True), reviewed="kept")),      # the fifth is its own
                (ch[4], D.record(ch[4][1], D.doubt(unexpressed=True)))]
        d = D.doubt(strength=0.6)
        d["share"]["translators"] = "disagree"
        d["share"]["cands"] = {"nllb": {"text": "the wet", "strength": 0.6}, "opus": {"text": "and dry", "strength": 0.5}}
        d["tl"] = {"nllb": "Nowhere in the world the wet and the dry", "opus": "Nowhere, wet and dry, like Iran"}
        recs.append((ch[5], D.record(ch[5][1], d)))
        for (u, c), rec in recs:
            self.doc["chunks"]["%s#%s" % (u["key"], c["j"])] = rec
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(self.doc, f, ensure_ascii=False)
        self.S = ("book", self.d)

    def test_selection_is_ranked_and_never_the_whole_text(self):
        got = glossreview.select("book", self.d, count=50)
        fas = [c["chunk"]["fa"] for c in got["chunks"]]
        ch = self.chunks
        # the refused share first, then a silent one, unexpressed; never the sure one, never the reviewed one
        self.assertEqual(fas[0], ch[1][1]["fa"])
        self.assertEqual(set(fas), {ch[0][1]["fa"], ch[1][1]["fa"], ch[4][1]["fa"]})
        self.assertEqual(got["doubtful"], 3)
        self.assertGreater(got["glossed"], got["doubtful"])
        # the two numbers the dialog says: what the page marks, and what the review alone reads beside it
        import glossdoubt
        page = glossdoubt.marks("book", self.d)["chunks"]
        self.assertEqual((got["marked"], len(page)), (3, 3), "the dialog's number is the page's")
        for part in ({"first": ch[0][1]["n"], "last": ch[1][1]["n"]}, {"first": ch[4][1]["n"], "last": ch[5][1]["n"]}):
            mine = [n for n in page if part["first"] <= int(n) <= part["last"]]
            self.assertEqual(glossreview.select("book", self.d, count=50, part=part)["marked"], len(mine), part)
        # the disagreeing translators are a smaller sign, read from the second level on
        odd = glossreview.select("book", self.d, count=50, level="odd")
        five = next(c for c in odd["chunks"] if c["chunk"]["fa"] == ch[5][1]["fa"])
        self.assertIn("disagree", [k for k, _w in five["why"]])
        # a share of the text: a tenth of the glossed chunks, at least one, at most the doubtful
        one = glossreview.select("book", self.d, share=0.01)
        self.assertEqual(len(one["chunks"]), min(3, max(1, round(one["glossed"] * 0.01))))
        self.assertEqual(len(glossreview.select("book", self.d, count=1)["chunks"]), 1)
        self.assertGreater(one["tokens"], 0)
        with self.assertRaises(glossreview.Refused):
            glossreview.select("book", self.d, share=0)

    def test_the_folder(self):
        r = glossreview.prepare("book", self.d, count=10, level="odd")
        self.assertEqual(r["chunks"], 5)                    # with the one kept before there were levels
        folder = r["folder"]
        self.assertTrue(folder.startswith(os.path.join(self.td, "review")))
        names = sorted(os.listdir(folder))
        self.assertEqual(names, ["REVIEW.md", "answers.jsonl", "chunks.jsonl", "skill"])
        md = open(os.path.join(folder, "REVIEW.md"), encoding="utf-8").read()
        self.assertTrue(md.startswith("Parseh request · parseh-review · "), md[:80])
        self.assertIn("ایران = Iran", md)                                       # the book's names list
        lines = [json.loads(l) for l in open(os.path.join(folder, "chunks.jsonl"), encoding="utf-8")]
        five = next(l for l in lines if l["fa"] == self.chunks[5][1]["fa"])
        self.assertIn("⟦%s⟧" % five["fa"], five["s"])
        self.assertEqual(five["now"]["en"], self.chunks[5][1]["vals"]["en"])
        first = next(l for l in lines if l["fa"] == self.chunks[4][1]["fa"])      # the sentence's first passage asked
        self.assertIn("nllb", first["tl"])
        self.assertNotIn("tl", five, "said once a sentence")
        self.assertEqual(five["shares"]["nllb"], "the wet (0.60)")
        # NOTHING TWICE: a reason is its name, said in words once in REVIEW.md; a neighbour asked too is its id
        self.assertIn("disagree", five["why"])
        self.assertEqual(md.count("- `disagree`: the two translations give it different words."), 1)
        for w in {w for l in lines for w in l.get("why") or ()}:
            self.assertIn("- `%s`: " % w, md)
        self.assertEqual((five["before"], first["after"]), (first["id"], five["id"]))
        self.assertTrue(any(" = " in l.get("before", "") + l.get("after", "") for l in lines), "one not asked is said")
        with open(os.path.join(folder, "skill", "SKILL.md"), encoding="utf-8") as f:
            sk = f.read()
        self.assertTrue(sk.startswith("---\nname: parseh-review\n"))
        # Parseh's own copy of what it asked is outside the folder
        st = glossreview._read_state("book", self.d)
        self.assertEqual(sorted(st["asked"]), sorted(l["id"] for l in lines))
        self.assertFalse(os.path.exists(os.path.join(folder, "state.json")))

    def _prepared(self):
        glossreview.prepare("book", self.d, count=10, level="odd")
        lines = [json.loads(l) for l in open(os.path.join(glossreview.folder_of("book", self.d), "chunks.jsonl"),
                                             encoding="utf-8")]
        return {l["fa"]: l for l in lines}

    def test_answers_checked_written_marked_and_taken_back(self):
        by = self._prepared()
        ch = self.chunks
        a0, a1, a4, a5 = (by[ch[k][1]["fa"]] for k in (0, 1, 4, 5))
        answers(self.S, [
            {"id": a1["id"], "fa": a1["fa"], "en": "a corrected meaning", "class": "choice", "why": "the other share"},
            {"id": a0["id"], "keep": True},
            {"id": a4["id"], "fa": "other words", "en": "x"},                  # not what was asked
            {"id": "r99", "fa": "x", "en": "y"},                               # not asked
            {"id": a5["id"], "fa": a5["fa"], "en": "two\nlines"},              # not one line
            "not json",
        ])
        r = glossreview.take("book", self.d)
        self.assertEqual([c["fa"] for c in r["changed"]], [a1["fa"]], r)
        self.assertEqual([k["id"] for k in r["kept"]], [a0["id"]])
        self.assertEqual(len(r["dropped"]), 4, r["dropped"])
        # written through the door: the chapter file holds it
        _c, units = glossland._units("book", self.d, *glossjob.whole("book", self.d))
        now = {c["fa"]: c["vals"] for u in units for c in u["chunks"]}
        self.assertEqual(now[a1["fa"]]["en"], "a corrected meaning")
        self.assertEqual(now[a1["fa"]]["tr"], ch[1][1]["vals"]["tr"])           # a field left out stays
        self.assertEqual(now[a0["fa"]]["en"], ch[0][1]["vals"]["en"])
        # the reviewed mark: neither the changed nor the kept one is offered again
        again = {c["chunk"]["fa"] for c in glossreview.select("book", self.d, count=50)["chunks"]}
        self.assertNotIn(a1["fa"], again)
        self.assertNotIn(a0["fa"], again)
        self.assertIn(a4["fa"], again)
        rec = glossjob.read_record(self.d)["chunks"]["%s#%s" % (ch[1][0]["key"], ch[1][1]["j"])]
        self.assertEqual(rec["evidence"]["en"]["reviewed"]["outcome"], "changed")
        self.assertNotIn("doubt", rec["evidence"]["en"])
        # take it back: the old gloss, and its doubt marked again
        n = r["changed"][0]["n"]
        glossreview.take_back("book", self.d, n)
        _c, units = glossland._units("book", self.d, *glossjob.whole("book", self.d))
        now = {c["fa"]: c["vals"] for u in units for c in u["chunks"]}
        self.assertEqual(now[a1["fa"]]["en"], ch[1][1]["vals"]["en"])
        self.assertIn(a1["fa"], {c["chunk"]["fa"] for c in glossreview.select("book", self.d, count=50)["chunks"]})
        self.assertTrue(glossreview.state("book", self.d)["applied"][0]["undone"])
        with self.assertRaises(glossreview.Refused):
            glossreview.take_back("book", self.d, n)

    def test_a_gloss_edited_since_the_folder_is_left_alone(self):
        by = self._prepared()
        u, c = self.chunks[1]
        import texwrite
        texwrite.edit_chunk(u["path"], c["local"], {"en": "a person's own line"})
        answers(self.S, [{"id": by[c["fa"]]["id"], "fa": c["fa"], "en": "the agent's line"}])
        r = glossreview.take("book", self.d)
        self.assertEqual(r["changed"], [])
        self.assertIn("changed since", r["dropped"][0]["why"])

    def test_a_regloss_by_the_engine_keeps_a_reviewed_chunk(self):
        by = self._prepared()
        u, c = self.chunks[1]
        answers(self.S, [{"id": by[c["fa"]]["id"], "fa": c["fa"], "en": "the reviewed line"}])
        glossreview.take("book", self.d)
        first, last = u["chunks"][0]["n"], u["chunks"][-1]["n"]
        before = glossland.region("book", self.d, first, last, "regloss")
        glossed = [{"key": x["key"], "address": x["address"], "chunks": [dict(fa=k["fa"], en="ENGINE", tr=k["vals"]["tr"], voc=k["vals"]["voc"],
                                                      kana="", j=k["j"]) for k in x["chunks"]]} for x in before]
        t = mock.Mock(record={"code": "fa"}, id="t-review-test")
        glossjob._land(t, "book", self.d, {"first": first, "last": last}, "regloss", glossed, [], confirm=True)
        _c, units = glossland._units("book", self.d, *glossjob.whole("book", self.d))
        now = {k["fa"]: k["vals"]["en"] for x in units for k in x["chunks"]}
        self.assertEqual(now[c["fa"]], "the reviewed line")
        kept_before = self.chunks[3][1]["fa"]          # reviewed "kept" in setUp: held as well
        self.assertNotEqual(now[kept_before], "ENGINE")
        others = [k["fa"] for k in u["chunks"] if k["j"] != c["j"] and k["fa"].strip() and k["fa"] != kept_before]
        self.assertTrue(others and all(now[f] == "ENGINE" for f in others), now)

    def test_a_persons_own_edit_wins_over_the_reviewed_mark(self):
        by = self._prepared()
        u, c = self.chunks[1]
        answers(self.S, [{"id": by[c["fa"]]["id"], "fa": c["fa"], "en": "the reviewed line"}])
        glossreview.take("book", self.d)
        import texwrite
        texwrite.edit_chunk(u["path"], c["local"], {"en": "the person's line"})
        first, last = u["chunks"][0]["n"], u["chunks"][-1]["n"]
        before = glossland.region("book", self.d, first, last, "regloss")
        glossed = [{"key": x["key"], "address": x["address"], "chunks": [dict(fa=k["fa"], en="ENGINE", j=k["j"])
                                                                         for k in x["chunks"]]} for x in before]
        held = glossreview.held("book", self.d, glossed, before)
        mine = next(k for x in held for k in x["chunks"] if k["fa"] == c["fa"])
        self.assertEqual(mine["en"], "ENGINE")      # no longer the reviewed line: the mark holds nothing now

    def test_the_request_line_and_removing_the_folder(self):
        r = glossreview.prepare("book", self.d, count=3)
        st = glossreview.state("book", self.d)
        import skills
        head = skills.parse_header(st["request"])
        self.assertEqual(head["skill"], "parseh-review")
        self.assertEqual(head["folder"], r["folder"])
        glossreview.remove("book", self.d)
        self.assertFalse(os.path.exists(r["folder"]))
        self.assertIsNone(glossreview.state("book", self.d)["folder"])

    def test_derive_false_entries_go_whole_and_credited_or_not_at_all(self):
        # ITS OWN CONDITION: the language's own dictionaries alone (owndict, mocked); the bilingual lexicon gives
        # nothing here (an installed dict/zh.db would add a "senses:" line, which is right: it is not derive:false)
        import glosslexicon
        p = mock.patch.object(glosslexicon, "senses", return_value=[])
        p.start()
        self.addCleanup(p.stop)
        import owndict
        entry_moe = {"headword": "雨", "pos": "noun", "source": "zh.moe",
                     "senses": [{"definition": "從雲層中降落的水滴。" * 12, "examples": ["下雨了"]},
                                {"definition": "比喻眾多。"}]}
        entry_wk = {"headword": "雨", "pos": "noun", "source": "zh.wiktionary",
                    "senses": [{"definition": "rain " * 40}]}
        with mock.patch.object(owndict, "entries", return_value=[entry_moe, entry_wk]), \
                mock.patch.object(owndict, "whole_only", side_effect=lambda k: k == "zh.moe"), \
                mock.patch.object(owndict, "credit", side_effect=lambda k: {"key": k, "name": "Ministry",
                                                                             "licence": "CC BY-ND 3.0 TW"}):
            got = glossreview._dict_lines("zh", "en", None, [{"lemma": "雨"}], "雨", glossreview.languages.get("zh"))
        self.assertEqual(got["whole"][0]["entry"]["senses"], [s["definition"] for s in entry_moe["senses"]])
        self.assertEqual(got["whole"][0]["credit"]["licence"], "CC BY-ND 3.0 TW")
        self.assertNotIn("從雲層", json.dumps(got["lines"], ensure_ascii=False))     # never cut into a line
        self.assertIn("…", got["lines"][0])                                         # the other one is cut short
        with mock.patch.object(owndict, "entries", return_value=[entry_moe]), \
                mock.patch.object(owndict, "whole_only", return_value=True), \
                mock.patch.object(owndict, "credit", return_value=None):
            got = glossreview._dict_lines("zh", "en", None, [{"lemma": "雨"}], "雨", glossreview.languages.get("zh"))
        self.assertEqual(got, {"lines": [], "whole": []})                           # no credit: not at all

    def said(self, code, senses, own, whole=()):
        """What the dictionaries say, mocked: {lemma: [equivalents of a sense]}, {lemma: [definitions]}, and the words an
        entry never derived from has.  -> _dict_lines for a passage, one folder's memory between the calls."""
        import glosslexicon
        import owndict
        entry = {k: [{"headword": k, "pos": "noun", "source": "own", "senses": [{"definition": d} for d in ds]}] for k, ds in own.items()}
        for k in whole:
            entry.setdefault(k, []).append({"headword": k, "pos": "noun", "source": "whole", "senses": [{"definition": "從雲層中降落的水滴。" * 12}]})
        for p in (mock.patch.object(glosslexicon, "senses", side_effect=lambda c, g, lemma, v: [
                      {"equivalents": [{"text": x} for x in s]} for s in senses.get(lemma, ())]),
                  mock.patch.object(owndict, "entries", side_effect=lambda c, lemma, quoted: entry.get(lemma, [])),
                  mock.patch.object(owndict, "whole_only", side_effect=lambda k: k == "whole"),
                  mock.patch.object(owndict, "credit", return_value={"name": "Ministry"})):
            p.start()
            self.addCleanup(p.stop)
        seen, L = {}, glossreview.languages.get(code)
        return lambda rid, words, fa: glossreview._dict_lines(code, "en", None, words, fa, L, seen, rid)

    def test_a_definition_stands_only_where_the_dictionary_of_the_pair_has_no_sense_and_once_a_folder(self):
        line = self.said("zh", {"雨": [["rain"], ["a great many"]]}, {"雨": ["水滴"], "霏": ["雨雪盛貌"]}, whole=("雨", "霏"))
        rain = {"lemma": "雨", "upos": "NOUN", "equivalent": "rain"}
        for rid in ("r1", "r2"):
            self.assertEqual(line(rid, [rain], "雨"), {"lines": ["雨 (noun): kept: rain — senses: rain; a great many"], "whole": []},
                             "its senses each time, no definition, no entry of its own dictionary")
        one, two = line("r3", [{"lemma": "霏"}], "霏"), line("r7", [{"lemma": "霏"}], "霏")
        self.assertEqual(one["lines"], ["霏: own dictionary: 霏 (noun): 雨雪盛貌"])
        self.assertEqual(one["whole"][0]["entry"]["senses"], ["從雲層中降落的水滴。" * 12], "whole")
        self.assertEqual((two["lines"], two["whole"]), (["霏: own dictionary: at r3"], [{"headword": "霏", "at": "r3"}]),
                         "or not at all: never a piece of it")

    def test_two_passages_left_wrong_without_definitions_have_what_they_need(self):
        """The test of 2026-12-28 (docs/glossing.md): of 164 passages these two stayed WRONG in the folder without
        definitions.  به این در became "one way": its line said only where its words had been met ("the rest at r17"),
        with definitions or without.  しなかったが became "tried, but": the negation stood in both folders."""
        line = self.said("fa", {"به": [["to", "for"]], "این": [["this", "the"]], "در": [["in", "at"], ["on", "in"], ["by", "per"], ["door"]]},
                         {"در": ["آنچه از چوب یا آهن سازند"]})
        line("r17", [], "در را")
        self.assertEqual(line("r43", [], "به این در")["lines"],
                         ["به: senses: to, for", "این: senses: this, the", "در: senses: in, at; on, in; by, per; door"], "door, in its place")
        line = self.said("ja", {"する": [["to do"]], "が": [["'s", "of"]]}, {"が": ["（逆接）しかし。けれども。"]})
        self.assertEqual(line("r8", [{"lemma": "する", "equivalent": "to do"}, {"lemma": "が"}], "しなかったが、")["lines"],
                         ["する: kept: to do — senses: to do", "が: senses: 's, of"])
        L = glossreview.languages.get("ja")
        now = glossreview._gloss_of({"vals": {"en": "did not do (subject)", "voc": "\\dw{する}{suru} to do (not, past)"}}, L)
        self.assertIn("(not, past)", now["voc"], "the negation Parseh knows is given with the gloss")
        import skills
        sk = skills.build("parseh-review").files["SKILL.md"]
        self.assertIn("What the chunk's own words say stays in its gloss: a negation or a tense", sk)

    def test_the_estimate_is_what_is_read_and_what_is_written(self):
        got = glossreview.select("book", self.d, share=1, level="odd")
        read = sum(len(json.dumps(l, ensure_ascii=False).encode("utf-8")) for l in got["lines"]) / glossreview.BYTES_PER_TOKEN
        self.assertAlmostEqual(glossreview.tokens(got["lines"]) - glossreview.tokens([]),
                               read + glossreview.WRITTEN_PER * len(got["lines"]), delta=1)
        self.assertGreater(glossreview.tokens([]), glossreview.WRITTEN_ONCE, "and the skill")


class Part(Book):
    """A PART (the owner, 2026-12-26): the review counts, ranks and budgets inside the stretch asked, never outside;
    one part at a time in the folder."""
    def part(self, a, b, said=""):
        return {"first": self.chunks[a][1]["n"], "last": self.chunks[b][1]["n"], "said": said}

    def test_a_part_s_selection_never_names_a_chunk_outside_it(self):
        whole = glossreview.select("book", self.d, count=50)
        got = glossreview.select("book", self.d, count=50, part=self.part(0, 1))
        ch = self.chunks
        self.assertEqual({c["chunk"]["fa"] for c in got["chunks"]}, {ch[0][1]["fa"], ch[1][1]["fa"]})
        self.assertEqual(got["doubtful"], 2)
        lo, hi = ch[0][1]["n"], ch[1][1]["n"]
        self.assertTrue(all(lo <= c["chunk"]["n"] <= hi for c in got["chunks"]))
        # the part's sentences are read whole (the context), its own chunks alone counted
        us = glossreview.units("book", self.d, self.part(0, 1))[0]
        inside = [c for u in us for c in u["chunks"] if c["inside"]]
        self.assertTrue(inside and all(lo <= c["n"] <= hi for c in inside))
        self.assertEqual(got["glossed"], sum(1 for c in inside if c["vals"].get("en", "").strip()))
        self.assertLessEqual(got["glossed"], hi - lo + 1, "the glossed chunks are the part's")
        self.assertLess(got["glossed"], whole["glossed"])
        self.assertLess(got["tokens"], whole["tokens"], "the tokens are the part's")
        # the share is a share of the part
        one = glossreview.select("book", self.d, share=0.5, part=self.part(0, 1))
        self.assertEqual(len(one["chunks"]), min(2, max(1, round(one["glossed"] * 0.5))))
        # a part holding none of the doubtful: nothing, and said so by prepare
        self.assertEqual(glossreview.select("book", self.d, count=50, part=self.part(2, 2))["chunks"], [])
        with self.assertRaises(glossreview.Refused):
            glossreview.select("book", self.d, part={"first": 5, "last": 2})

    def test_two_parts_in_turn(self):
        r = glossreview.prepare("book", self.d, count=50, part=self.part(0, 1, "chapter 1"))
        self.assertEqual(r["chunks"], 2)
        md = open(os.path.join(r["folder"], "REVIEW.md"), encoding="utf-8").read()
        self.assertIn("Part of the book asked: chapter 1 (chunks", md)
        asked = [json.loads(l) for l in open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8")]
        self.assertEqual({a["fa"] for a in asked}, {self.chunks[0][1]["fa"], self.chunks[1][1]["fa"]})
        # another part while this one waits: refused in words, the first part's folder as it was
        with self.assertRaises(glossreview.Refused) as e:
            glossreview.prepare("book", self.d, count=50, part=self.part(4, 5, "chapter 2"), replace=True)
        self.assertIn("chapter 1", str(e.exception))
        self.assertIn("chapter 2", str(e.exception))
        self.assertEqual(len(open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8").readlines()), 2)
        # the same part again: allowed, as before
        glossreview.prepare("book", self.d, count=50, part=self.part(0, 1, "chapter 1"))
        # its answers taken in: the next part may be prepared, and the changes made stay listed
        asked = [json.loads(l) for l in open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8")]
        answers(self.S, [{"id": a["id"], "keep": True} for a in asked])
        glossreview.take("book", self.d)
        r2 = glossreview.prepare("book", self.d, count=50, part=self.part(4, 5, "chapter 2"), level="odd")
        asked2 = [json.loads(l) for l in open(os.path.join(r2["folder"], "chunks.jsonl"), encoding="utf-8")]
        self.assertEqual({a["fa"] for a in asked2}, {self.chunks[4][1]["fa"], self.chunks[5][1]["fa"]})
        self.assertEqual(glossreview.state("book", self.d)["asked_part"].split(" (")[0], "chapter 2")
        # the first part's chunks, kept by the review, are never offered again
        again = glossreview.select("book", self.d, count=50, part=self.part(0, 1))
        self.assertEqual(again["chunks"], [])

    def test_removing_the_folder_lets_another_part_in(self):
        glossreview.prepare("book", self.d, count=50, part=self.part(0, 1))
        glossreview.remove("book", self.d)
        self.assertEqual(glossreview.prepare("book", self.d, count=50, part=self.part(4, 5), level="odd")["chunks"], 2)


class Levels(Book):
    """HOW MUCH THE ASSISTANT READS (a0.8.8): what each level selects, what it says to the assistant, and the mark that
    keeps it."""
    def fas(self, level, **kw):
        return [c["chunk"]["fa"] for c in glossreview.select("book", self.d, share=1, level=level, **kw)["chunks"]]

    def test_each_level_reads_the_one_below_it_and_more(self):
        ch = [c["fa"] for _u, c in self.chunks]
        sets = {k: self.fas(k) for k in glossreview.LEVELS}
        self.assertEqual(set(sets["doubted"]), {ch[0], ch[1], ch[4]}, "the ones the page marks")
        self.assertEqual(set(sets["odd"]), {ch[0], ch[1], ch[3], ch[4], ch[5]}, "a smaller sign, and one kept lower")
        self.assertEqual(sets["all"], ch[:6], "every chunk Parseh glossed (the rest has no record), in the text's order")
        self.assertLess(glossreview.select("book", self.d, count=1, level="odd")["tokens"],
                        glossreview.select("book", self.d, level="all")["tokens"])
        self.assertEqual(self.fas("doubted"), [c["chunk"]["fa"] for c in glossreview.select("book", self.d, share=1)["chunks"]],
                         "no level asked: the first")
        with self.assertRaises(glossreview.Refused):
            glossreview.select("book", self.d, level="harsh")

    def test_a_review_of_the_doubted_ones_leaves_none_doubted(self):
        """The weakest fifth stays the one drawn before the review: drawn again over the rest, it marked new ones each
        time, and the lowest level never ended."""
        path = os.path.join(self.d, glossjob.RECORD)
        doc = {"v": 1, "chapters": {}, "chunks": {}}
        for k, (u, c) in enumerate(self.chunks[:20]):
            doc["chunks"]["%s#%s" % (u["key"], c["j"])] = D.record(c, D.doubt(strength=0.3 + k / 50.0))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        import glossdoubt
        self.assertEqual(len(self.fas("doubted")), 4)
        self.assertEqual(len(glossdoubt.marks("book", self.d)["chunks"]), 4)
        made = glossreview.prepare("book", self.d, share=1)
        asked = [json.loads(l) for l in open(os.path.join(made["folder"], "chunks.jsonl"), encoding="utf-8")]
        with open(os.path.join(made["folder"], "answers.jsonl"), "w", encoding="utf-8") as f:
            for i, q in enumerate(asked):
                f.write(json.dumps({"id": q["id"], "keep": True} if i % 2 else
                                   {"id": q["id"], "fa": q["fa"], "en": "another gloss %d" % i, "class": "choice", "why": "w"},
                                   ensure_ascii=False) + "\n")
        got = glossreview.take("book", self.d)
        self.assertEqual((len(got["changed"]), len(got["kept"])), (2, 2), got)
        self.assertEqual(self.fas("doubted"), [], "one kept, one changed: neither lets another in")
        self.assertEqual(glossdoubt.marks("book", self.d)["chunks"], {}, "the page draws the same")

    def test_a_record_with_no_doubt_is_read_by_its_other_signs_or_by_everything(self):
        path = os.path.join(self.d, glossjob.RECORD)
        doc = json.load(open(path, encoding="utf-8"))
        for (u, c), ev in zip(self.chunks[6:9], ({"weak": True}, {"en": {"from": "composed"}}, {})):
            rec = dict(D.record(c), en=c["vals"]["en"])
            rec["evidence"] = dict(rec["evidence"], **ev)
            doc["chunks"]["%s#%s" % (u["key"], c["j"])] = rec
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        fas = [c["fa"] for _u, c in self.chunks[6:9]]
        self.assertEqual([f in self.fas("odd") for f in fas], [True, True, False])
        self.assertEqual([f in self.fas("all") for f in fas], [True, True, True])
        self.assertEqual([f in self.fas("doubted") for f in fas], [False, False, False])

    def write(self, recs):
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump({"v": 1, "chapters": {}, "chunks": {"%s#%s" % (u["key"], c["j"]): r for (u, c), r in
                                                          zip(self.chunks, recs)}}, f, ensure_ascii=False)

    def test_a_sign_on_most_of_the_text_brings_nothing_in_by_itself_and_a_review_does_not_bring_it_back(self):
        """12 glosses: "composed" on 8 (more than half), "little" on 3 of the others and on one of the 8."""
        recs = []
        for k, (_u, c) in enumerate(self.chunks[:12]):
            r = dict(D.record(c), en=c["vals"]["en"])
            r["evidence"] = dict(r["evidence"], en={"from": "composed" if k < 8 else "span"}, **({"weak": True} if k in (0, 8, 9, 10) else {}))
            recs.append(r)
        self.write(recs)
        ch = [c["fa"] for _u, c in self.chunks[:12]]
        self.assertEqual(set(self.fas("odd")), {ch[0], ch[8], ch[9], ch[10]})
        self.assertEqual(self.fas("all"), ch)
        got = glossreview.select("book", self.d, share=1, level="odd")["chunks"]
        self.assertIn("composed", [k for k, _w in next(c for c in got if c["chunk"]["fa"] == ch[0])["why"]], "still said")
        made = glossreview.prepare("book", self.d, share=1, level="all")
        asked = [json.loads(l) for l in open(os.path.join(made["folder"], "chunks.jsonl"), encoding="utf-8")]
        answers(self.S, [{"id": a["id"], "fa": a["fa"], "en": "made better"} for a in asked[1:7]])      # six of the eight
        self.assertEqual(len(glossreview.take("book", self.d)["changed"]), 6)
        self.assertEqual(set(self.fas("odd")), {ch[0], ch[8], ch[9], ch[10]}, "2 composed of 6 left: still common here")

    def test_a_gloss_whose_line_was_not_kept_is_left_out_said_and_included_only_when_asked(self):
        """Glossed before a0.8.8: nobody can tell an edited one, so the person says."""
        self.write([D.record(c) if k < 4 else dict(D.record(c), en=c["vals"]["en"]) for k, (_u, c) in enumerate(self.chunks[:6])]
                   + [dict(D.record(self.chunks[6][1]), en="what Parseh wrote before a person changed it")])
        ch = [c["fa"] for _u, c in self.chunks[:6]]
        got = glossreview.offer("book", self.d)
        self.assertEqual((got["older"], got["older_in"], got["wrote"], got["levels"][2]["chunks"]), (4, False, 2, 2))
        self.assertEqual(self.fas("all"), ch[4:])
        got = glossreview.offer("book", self.d, older=True)
        self.assertEqual((got["older"], got["older_in"], got["wrote"], got["levels"][2]["chunks"]), (4, True, 6, 6),
                         "the edited one stays out")
        made = glossreview.prepare("book", self.d, level="all", older=True)
        self.assertEqual(made["chunks"], 6)
        asked = [json.loads(l) for l in open(os.path.join(made["folder"], "chunks.jsonl"), encoding="utf-8")]
        answers(self.S, [{"id": asked[0]["id"], "fa": ch[0], "en": "made better"}] + [{"id": a["id"], "keep": True} for a in asked[1:]])
        self.assertEqual(len(glossreview.take("book", self.d)["changed"]), 1)
        got = glossreview.offer("book", self.d)
        self.assertEqual((got["older"], got["corrected"], got["wrote"], got["levels"][2]["kept"], got["levels"][2]["of"]),
                         (0, 1, 5, 5, 0), "read now, each has its line")
        self.assertEqual(got["glossed"] - got["wrote"] - got["corrected"] - got["older"],
                         sum(1 for _u, c in self.chunks if c["fa"] not in ch), "the rest is nobody Parseh knows")

    def test_a_folder_s_ceiling_offers_the_rest_at_the_same_level(self):
        with mock.patch.object(glossreview, "COUNT_MOST", 4):
            seen = []
            for left in (6, 2):
                one = glossreview.offer("book", self.d, share=1, level="all")
                self.assertEqual((one["most"], one["levels"][2]["of"], one["levels"][2]["chunks"]), (4, left, min(4, left)))
                made = glossreview.prepare("book", self.d, share=1, level="all")
                asked = [json.loads(l) for l in open(os.path.join(made["folder"], "chunks.jsonl"), encoding="utf-8")]
                seen += [a["fa"] for a in asked]
                answers(self.S, [{"id": a["id"], "keep": True} for a in asked])
                glossreview.take("book", self.d)
                self.assertEqual(glossreview.state("book", self.d)["asked_at"], "all")
            self.assertEqual(seen, [c["fa"] for _u, c in self.chunks[:6]])

    def test_the_offer_counts_every_level(self):
        got = glossreview.offer("book", self.d, share=1)
        self.assertEqual([(l["id"], l["chunks"]) for l in got["levels"]], [("doubted", 3), ("odd", 5), ("all", 6)])
        for l in got["levels"]:
            self.assertEqual(l["tokens"], glossreview.select("book", self.d, share=1, level=l["id"])["tokens"], l["id"])
        self.assertEqual((got["marked"], got["read"]), (3, 1))
        self.assertEqual((got["level"], got["chunks"]), ("doubted", 3))
        self.assertEqual(glossreview.offer("book", self.d, count=1)["levels"][1]["chunks"], 1, "the limit holds")
        self.assertEqual(glossreview.offer("book", self.d, count=1)["levels"][2]["chunks"], 6, "everything has none")
        with mock.patch.object(glossreview, "COUNT_MOST", 2):
            last = glossreview.offer("book", self.d)["levels"][2]
        self.assertEqual((last["chunks"], last["of"]), (2, 6))

    def test_a_chunk_kept_is_read_again_only_higher_and_one_changed_never(self):
        ch = [c["fa"] for _u, c in self.chunks]

        def review(level, change=()):
            r = glossreview.prepare("book", self.d, share=1, level=level, replace=True)
            asked = [json.loads(l) for l in open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8")]
            answers(self.S, [{"id": a["id"], "fa": a["fa"], "en": "made better"} if a["fa"] in change else
                             {"id": a["id"], "keep": True} for a in asked])
            return glossreview.take("book", self.d)
        review("doubted", {ch[0]})
        self.assertEqual(self.fas("doubted"), [])
        self.assertEqual(set(self.fas("odd")), {ch[1], ch[3], ch[4], ch[5]}, "kept lower: read again; changed: never")
        got = review("odd", {ch[5]})
        self.assertEqual((self.fas("doubted"), self.fas("odd")), ([], []))
        self.assertEqual(self.fas("all"), [ch[1], ch[2], ch[3], ch[4]])
        rec = glossjob.read_record(self.d)["chunks"]["%s#%s" % (self.chunks[1][0]["key"], self.chunks[1][1]["j"])]
        self.assertEqual(rec["evidence"]["en"]["reviewed"]["level"], "odd")
        # taken back, the chunk is as the lower review left it: to be read again at this level
        glossreview.take_back("book", self.d, got["changed"][0]["n"])
        self.assertEqual(self.fas("odd"), [ch[5]])
        review("all")
        self.assertEqual([self.fas(k) for k in glossreview.LEVELS], [[], [], []])
        with self.assertRaises(glossreview.Refused):
            glossreview.prepare("book", self.d, level="all")

    def test_a_gloss_a_person_wrote_over_is_never_read(self):
        import texwrite
        path = os.path.join(self.d, glossjob.RECORD)
        u, c = self.chunks[2]
        self.assertIn(c["fa"], self.fas("all"))
        texwrite.edit_chunk(u["path"], c["local"], {"en": "a person's own line"})
        self.assertNotIn(c["fa"], self.fas("all"))
        self.assertTrue(os.path.isfile(path))

    def test_the_folder_says_its_level(self):
        import skills
        for level in glossreview.LEVELS:
            r = glossreview.prepare("book", self.d, share=1, level=level)
            self.assertEqual((r["level"], r["level_name"]), (level, glossreview.LEVEL_NAME[level]))
            md = open(os.path.join(r["folder"], "REVIEW.md"), encoding="utf-8").read()
            said, asks = skills.REVIEW_LEVELS[level]
            self.assertEqual(skills.parse_header(md)["level"], said)
            self.assertIn(asks, md)
            self.assertEqual(skills.parse_header(glossreview.state("book", self.d)["request"])["level"], said)
            self.assertEqual(glossreview.state("book", self.d)["asked_level"], glossreview.LEVEL_NAME[level])
        lines = [json.loads(l) for l in open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8")]
        self.assertEqual([l["fa"] for l in lines], [c["fa"] for _u, c in self.chunks[:6]])
        self.assertNotIn("why", lines[2], "no sign of trouble: none is claimed")


for _n in [n for n in dir(Book) if n.startswith("test_") and n not in Levels.__dict__]:
    setattr(Levels, _n, None)


class Video(_Store):
    def setUp(self):
        super().setUp()
        self.d = os.path.join(self.td, "vid")
        shutil.copytree(D.FA_VIDEO, self.d)
        first, last = glossjob.whole("video", self.d)
        _ctx, units = glossland._units("video", self.d, first, last)
        self.chunks = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
        doc = {"v": 1, "captions": {}, "chunks": {}}
        for (u, c) in self.chunks[:2]:
            doc["chunks"]["%s#%s" % (u["key"], c["j"])] = D.record(c, D.doubt(silent=True))
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)

    def test_a_video_round_trip(self):
        glossreview.prepare("video", self.d, count=5)
        lines = [json.loads(l) for l in open(os.path.join(glossreview.folder_of("video", self.d), "chunks.jsonl"),
                                             encoding="utf-8")]
        self.assertEqual(len(lines), 2)
        a = lines[0]
        answers(("video", self.d), [{"id": a["id"], "fa": a["fa"], "en": "greetings,", "class": "choice"}])
        r = glossreview.take("video", self.d)
        self.assertEqual(len(r["changed"]), 1, r)
        import annwrite
        segs = annwrite.read(self.d)["segments"]
        self.assertIn("greetings,", [c.get("en") for s in segs for c in s.get("chunks") or ()])
        glossreview.take_back("video", self.d, r["changed"][0]["n"])
        segs = annwrite.read(self.d)["segments"]
        self.assertNotIn("greetings,", [c.get("en") for s in segs for c in s.get("chunks") or ()])


class Text(_Store):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(texts, "STORE", os.path.join(self.td, "texts"))
        p.start()
        self.addCleanup(p.stop)
        with mock.patch.object(texts, "_paras", return_value=[]):
            self.t = texts.new_text("Il gatto dorme. Il cane abbaia.", "it", "en")
        self.folder = texts.folder_of("it", None)
        self.where = "%s/%s" % (self.folder, self.t["id"])
        d = D.doubt(silent=True)
        texts.keep_sentence("it", "en", "Il gatto dorme.", {
            "chunks": [{"fa": "Il gatto", "en": "the cat"}, {"fa": "dorme.", "en": "is asleep", "doubt": d}],
            "by": "parseh", "made": {"levels": ["dictionary"]}, "translation": {"text": "The cat sleeps.", "by": "opus"}},
            None)
        texts.keep_sentence("it", "en", "Il cane abbaia.", {
            "chunks": [{"fa": "Il cane", "en": "the dog"}, {"fa": "abbaia.", "en": "barks"}], "by": "parseh"}, None)

    def test_a_text_s_part_is_its_sentences(self):
        self.assertEqual(glossreview.select("text", self.where, count=5, part={"first": 1, "last": 1})["chunks"], [])
        got = glossreview.select("text", self.where, count=5, part={"first": 0, "last": 0})
        self.assertEqual([c["chunk"]["fa"] for c in got["chunks"]], ["dorme."])
        self.assertEqual(glossreview.part_said("text", {"first": 0, "last": 1}), "sentences 1 to 2")

    def test_a_text_round_trip_and_gloss_again_leaves_it(self):
        r = glossreview.prepare("text", self.where, count=5)
        self.assertEqual(r["chunks"], 1)
        line = json.loads(open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8").readline())
        self.assertEqual(line["fa"], "dorme.")
        self.assertEqual(line["tl"], {"opus": "The cat sleeps."})
        answers(("text", self.where), [{"id": line["id"], "fa": "dorme.", "en": "sleeps", "class": "free"}])
        got = glossreview.take("text", self.where)
        self.assertEqual(len(got["changed"]), 1, got)
        rec = texts.sentence("it", "en", "Il gatto dorme.")
        self.assertEqual(rec["chunks"][1]["en"], "sleeps")
        self.assertEqual(rec["chunks"][1]["reviewed"]["outcome"], "changed")
        self.assertNotIn("doubt", rec["chunks"][1])
        # Gloss again never writes over a sentence an AI assistant reviewed
        self.assertFalse(texts._wanted(rec, True))
        self.assertEqual(texts.better("it", "en", rec, now=(["dictionary", "translator"], "x", True)), [])
        self.assertEqual(glossreview.select("text", self.where, count=5)["chunks"], [])
        glossreview.take_back("text", self.where, got["changed"][0]["n"])
        rec = texts.sentence("it", "en", "Il gatto dorme.")
        self.assertEqual(rec["chunks"][1]["en"], "is asleep")
        self.assertIn("doubt", rec["chunks"][1])
        self.assertEqual(rec["by"], "parseh", "the review's only change taken back: the sentence is Parseh's again")

    def test_everything_of_a_text_after_one_of_its_chunks_was_changed(self):
        r = glossreview.prepare("text", self.where, share=1)
        line = json.loads(open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8").readline())
        answers(("text", self.where), [{"id": line["id"], "fa": "dorme.", "en": "sleeps"}])
        glossreview.take("text", self.where)
        got = glossreview.select("text", self.where, level="all")
        self.assertEqual([c["chunk"]["fa"] for c in got["chunks"]], ["Il gatto", "Il cane", "abbaia."])
        self.assertEqual([("tl" in l) for l in got["lines"]], [True, False, False])
        self.assertEqual(texts.sentence("it", "en", "Il gatto dorme.")["chunks"][1]["reviewed"]["level"], "doubted")

    def test_a_text_s_record_keeps_the_smaller_signs(self):
        g = {"chunks": [{"fa": "Il gatto", "en": "the cat", "evidence": {"weak": True, "words": [], "en": {"from": "composed"}}},
                        {"fa": "dorme.", "en": "sleeps", "evidence": {"weak": False, "words": [], "en": {"from": "span"}}}]}
        chs = texts._record_of(g, {"dictionary"}, "x", "")["chunks"]
        self.assertEqual(chs[0]["signs"], {"weak": True, "from": "composed"})
        self.assertEqual(chs[1]["signs"], {}, "none, and said: a chunk without the key was glossed before a0.8.8")

    def test_a_text_glossed_before_the_signs_were_kept_is_counted(self):
        self.assertEqual(glossreview.offer("text", self.where)["signless"], 4)


class Entry(_Store):
    """A DICTIONARY ENTRY at the Dictionary door (a0.8.7, the coordinator's order of 12-26): its texts glossed into the
    sentence store under "dictionary:<entry id>" are a surface like a text's -- the folder, the way back, take back."""
    def setUp(self):
        super().setUp()
        import dictdoor
        import dictdoor_harness
        import lookup
        p = mock.patch.object(texts, "STORE", os.path.join(self.td, "texts"))
        p.start()
        self.addCleanup(p.stop)
        dictdoor_harness.fixture(os.path.join(self.td, "dict"))
        for mod, name, val in ((lookup, "DICT_DIR", os.path.join(self.td, "dict")),
                               (dictdoor, "STORE", os.path.join(self.td, "kept"))):
            q = mock.patch.object(mod, name, val)
            q.start()
            self.addCleanup(q.stop)
        self.eid = next(g for g in dictdoor.search("it", "casa")["groups"] if g["source"] == "it.wiktionary")["entries"][0]["id"]
        self.where = "it/en/%s" % self.eid
        d = D.doubt(silent=True)
        texts.keep_sentence("it", "en", "Edificio destinato ad abitazione.", {
            "chunks": [{"fa": "Edificio", "en": "building"}, {"fa": "destinato ad abitazione.", "en": "for a dwelling",
                                                              "doubt": d}],
            "by": "parseh", "made": {"levels": ["dictionary"]}}, "dictionary:%s" % self.eid)
        texts.keep_sentence("it", "en", "Torno a casa.", {
            "chunks": [{"fa": "Torno", "en": "I go back"}, {"fa": "a casa.", "en": "home"}], "by": "parseh"},
            "dictionary:%s" % self.eid)

    def test_an_entry_round_trip(self):
        r = glossreview.prepare("entry", self.where, count=5)
        self.assertEqual(r["chunks"], 1)
        self.assertIn(" · the glosses of a dictionary entry · ", glossreview.state("entry", self.where)["request"])
        line = json.loads(open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8").readline())
        self.assertEqual(line["fa"], "destinato ad abitazione.")
        answers(("entry", self.where), [{"id": line["id"], "fa": "destinato ad abitazione.", "en": "meant to be lived in",
                                         "class": "free"}])
        got = glossreview.take("entry", self.where)
        self.assertEqual(len(got["changed"]), 1, got)
        rec = texts.sentence("it", "en", "Edificio destinato ad abitazione.")
        self.assertEqual(rec["chunks"][1]["en"], "meant to be lived in")
        self.assertEqual(rec["chunks"][1]["reviewed"]["outcome"], "changed")
        self.assertEqual(glossreview.select("entry", self.where, count=5)["chunks"], [])
        self.assertEqual([x["n"] for x in glossreview.state("entry", self.where)["applied"]], [1])
        glossreview.take_back("entry", self.where, got["changed"][0]["n"])
        rec = texts.sentence("it", "en", "Edificio destinato ad abitazione.")
        self.assertEqual(rec["chunks"][1]["en"], "for a dwelling")
        self.assertIn("doubt", rec["chunks"][1])

    def test_an_entry_is_one_more_surface_of_the_part(self):
        # the merge with pages' part (12-26): an entry's part is a stretch of its sentences, counted from 0, as a text's
        import dictdoor
        sents = glossreview._entry_sentences(self.where)[2]
        k = sents.index("Edificio destinato ad abitazione.")
        self.assertEqual(glossreview.select("entry", self.where, count=5, part={"first": k, "last": k})["doubtful"], 1)
        other = 0 if k else 1
        self.assertEqual(glossreview.select("entry", self.where, count=5, part={"first": other, "last": other})["doubtful"], 0)
        self.assertEqual(glossreview.part_said("entry", None), "the whole entry")
        self.assertEqual(glossreview.part_said("entry", {"first": 0, "last": 1}), "sentences 1 to 2")
        r = glossreview.prepare("entry", self.where, count=5, part={"first": k, "last": k, "said": "the first sense"})
        self.assertIn("Part of the entry asked: the first sense", open(os.path.join(r["folder"], "REVIEW.md"), encoding="utf-8").read())
        self.assertEqual(glossreview.state("entry", self.where)["asked_part"], "the first sense (sentence %d)" % (k + 1))
        self.assertIn("recorded", glossreview.line_said("entry", self.where))

    def test_on_a_device_the_button_is_drawn(self):
        # as a book's and a video's pages: the button from the records sync brought (its dialog: test_glossreview_sent)
        import dictdoor
        with mock.patch.object(dictdoor, "on_device", lambda: True):
            self.assertEqual(dictdoor.review_state("it", "en", self.eid)["chunks"], 1)

    def test_an_entry_of_a_dictionary_never_derived_from_is_not_reviewed(self):
        import owndict
        with mock.patch.object(owndict, "whole_only", return_value=True):
            with self.assertRaises(glossreview.Refused):
                glossreview.prepare("entry", self.where, count=5)


class StoredDoubt(unittest.TestCase):
    def test_the_stored_doubt_keeps_the_shares_and_the_translations(self):
        memory = {"joint": "whole", "spoke": "share",
                  "share": {"provider": "nllb", "strength": 0.4, "text": "the wet", "doubt": {"translators": "disagree"}},
                  "cands": {"nllb": {"text": "the wet", "strength": 0.41234}, "opus": {"text": "and dry", "strength": 0.3}},
                  "tl": {"nllb": "Nowhere the wet", "opus": "and dry nowhere"}}
        got = glossing.doubt_stored(memory, [0])
        self.assertEqual(got["share"]["cands"], {"nllb": {"text": "the wet", "strength": 0.4123},
                                                 "opus": {"text": "and dry", "strength": 0.3}})
        self.assertEqual(got["tl"], {"nllb": "Nowhere the wet", "opus": "and dry nowhere"})
        # nothing where there is nothing: no empty cands, no empty tl
        bare = glossing.doubt_stored(dict(memory, cands={}, tl={}), [0])
        self.assertNotIn("cands", bare["share"])
        self.assertNotIn("tl", bare)

    def test_the_translations_once_per_sentence(self):
        import inspect
        src = inspect.getsource(glossing._joint_chunk)
        self.assertIn('if j == 0', src)          # the chunk loop hands tl to the sentence's first chunk alone

    def test_the_folder_reads_the_translations_from_the_first_chunk(self):
        u = {"key": "ch1:1.1", "chunks": [{"j": 0, "fa": "a", "vals": {"en": "x"}}, {"j": 1, "fa": "b", "vals": {"en": "y"}}]}
        recs = {"ch1:1.1#0": {"evidence": {"en": {"doubt": {"tl": {"nllb": "AB"}}}}}}
        self.assertEqual(glossreview._sentence_tl(u, recs), {"nllb": "AB"})


class TheStore(unittest.TestCase):
    def test_kept_by_an_update_never_shipped_never_in_the_book(self):
        import release
        import updater
        import sandbox                  # the install folder's review/, where the runner's sandbox shows it
        self.assertEqual(os.path.realpath(glossreview.STORE), os.path.realpath(str(sandbox.place("review"))))
        self.assertIn("review/", updater.PERSONAL)      # an update never touches it
        self.assertIn("review/", release.CONTENT)       # a release never carries it
        # nothing of it is in a book's or a video's own folder, so neither sync nor a bundle carries it
        self.assertFalse(glossreview.folder_of("book", "/x/books/b").startswith("/x/books/b"))


class Skill(unittest.TestCase):
    def test_the_skill_is_built_valid_and_listed(self):
        import skills
        sk = skills.build("parseh-review")
        self.assertEqual(skills.validate(sk), [])
        self.assertEqual(skills.check_zip("parseh-review", sk.zip_bytes()), [])
        self.assertIn("parseh-review", [c["name"] for c in skills.catalog()])
        body = sk.files["SKILL.md"]
        for k, _s in skills.REVIEW_CLASSES:
            self.assertIn("`%s`" % k, body)
        for level in glossreview.LEVELS:
            for words in skills.REVIEW_LEVELS[level]:
                self.assertIn(words, body)
        self.assertIn("`clumsy`, `other`;", body)
        self.assertGreaterEqual(len({x[0] for x in skills.REVIEW_EXAMPLES}), 3, "examples of several pairs")
        self.assertIn("never the whole sentence's translation", body)
        self.assertIn("answers.jsonl", body)


if __name__ == "__main__":
    unittest.main()
