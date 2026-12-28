#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DOUBT RECORD ON THE PAGES (a0.8.7, workstream I, second round; TODOs/a0.8.7-lanes/SEAM-joint-division.md,
"THE STORED FORM OF THE DOUBT RECORD", the pages lane's five duties and the reviewed mark).

    python3 -m unittest discover -s tests -p test_glossdoubt.py

On scratch copies of the Persian fixture book and video, glossing.json written in the contract's stored form:
which chunks carry the quiet mark (lib/glossdoubt.py) and which never do (no doubt, fell back, reviewed, edited since);
a landing keeps the line beside a doubt and drops the record of a chunk cut again (duty 2); a video's records follow
its captions when they move (duty 3); the book's own list of names made once, kept and reused across jobs; and the
record carried by sync and a bundle (duty 5).  Standard library only.
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glossing                   # noqa: E402
import glossjob                   # noqa: E402
import glossland                  # noqa: E402
import tasks                      # noqa: E402
import test_glossregion as T      # noqa: E402
# how long glossing took is kept in config/glosspace.json (a0.8.7): this module glosses, so its own temporary file
import modtemp                     # noqa: E402  its own stores, removed when it ends
glossjob.PACE_STORE = os.path.join(modtemp.folder("parseh-pace-"), "glosspace.json")
# the tasks it starts are kept in a folder of its own for the whole module: setUp points tasks.STORE per test and
# tearDown puts THIS back, so a job still writing its last line after a test lands here, never in the checkout's
# config/tasks/ (a0.8.7: records of 12-23 to 12-25 were found there)
tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")

FA = os.path.join(T.FIX, "books", "persian", "mini-fa")
FA_VIDEO = os.path.join(T.FIX, "videos", "persian", "fA6bK2mQ8sT")


def doubt(strength=0.9, silent=False, unexpressed=False, outcome="stand", joint="whole"):
    if joint != "whole":
        return {"dv": 1, "joint": "fell back", "fell": "no division"}
    return {"dv": 1, "joint": "whole", "spoke": "share",
            "share": {"by": "nllb", "strength": strength, "margin": 0.2, "stretches": 1, "unexpressed": unexpressed,
                      "translators": "agree", "sources": {"falls": 1.0}},
            "judge": {"outcome": outcome, "silent": silent, "repairs": [], "why": []},
            "certainty": {"0": "exact"}}


def record(c, d=None, en=None, reviewed=None, fa=None):
    ev = {"v": 1, "level": ["dictionary"], "words": [0], "en": {"from": "span"}}
    if d is not None:
        ev["en"]["doubt"] = d
    if reviewed:
        ev["en"]["reviewed"] = {"by": "a review", "outcome": reviewed, "dv": 1}
    out = {"fa": c["fa"] if fa is None else fa, "evidence": ev, "words": []}
    if d is not None:
        out["en"] = c["vals"].get("en", "") if en is None else en
    return out


class Marks(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="parseh-doubt-")
        self.addCleanup(shutil.rmtree, self.td, True)
        self.d = os.path.join(self.td, "mini-fa")
        shutil.copytree(FA, self.d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
        first, last = glossjob.whole("book", self.d)
        _ctx, units = glossland._units("book", self.d, first, last)
        self.chunks = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip()]
        self.assertGreaterEqual(len(self.chunks), 9, "the fixture holds enough chunks")

    def write(self, recs):
        doc = {"v": 1, "chapters": {}, "chunks": {}}
        for (u, c), rec in recs:
            doc["chunks"]["%s#%s" % (u["key"], c["j"])] = rec
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)

    def marks(self):
        import glossdoubt
        return glossdoubt.marks("book", self.d)

    def test_what_is_marked_and_what_never_is(self):
        ch = self.chunks
        self.write([
            (ch[0], record(ch[0][1], doubt(silent=True))),                       # names none of its words
            (ch[1], record(ch[1][1], doubt(unexpressed=True))),                  # the translations do not say it
            (ch[2], record(ch[2][1], doubt(outcome="refuse"))),                  # the check refused it
            (ch[3], record(ch[3][1], doubt(silent=True), reviewed="kept")),      # reviewed: never again
            (ch[4], record(ch[4][1])),                                           # no doubt: nothing, never "sure"
            (ch[5], record(ch[5][1], doubt(joint="fell back"))),                 # fell back: from is the signal
            (ch[6], record(ch[6][1], doubt(silent=True), en="a line by hand")),  # its line edited since
            (ch[7], record(ch[7][1], doubt(silent=True), fa="other text")),      # its text changed
            (ch[8], record(ch[8][1], doubt(strength=0.95))),                     # a strong share
        ])
        got = self.marks()
        self.assertTrue(got["ok"], got)
        n = lambda k: str(ch[k][1]["n"])
        self.assertEqual(sorted(got["chunks"]), sorted([n(0), n(1), n(2)]))
        self.assertIn("name none of its words", got["chunks"][n(0)]["why"][0])
        self.assertIn("do not say it", got["chunks"][n(1)]["why"][0])
        self.assertIn("did not pass the check", got["chunks"][n(2)]["why"][0])
        # a review pass reads what has a doubt, belongs to its chunk and was not reviewed (glossing.review_pending)
        self.assertEqual(got["pending"], 5)

    def test_the_weakest_fifth_of_the_book(self):
        ch = self.chunks
        strengths = [0.30, 0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60]
        self.write([(ch[k], record(ch[k][1], doubt(strength=s))) for k, s in enumerate(strengths)])
        got = self.marks()
        self.assertEqual(list(got["chunks"]), [str(ch[0][1]["n"])])      # 9 shares: the weakest one is the fifth
        self.assertIn("least certain fifth", got["chunks"][str(ch[0][1]["n"])]["why"][0])
        # under five shares no fifth is drawn
        self.write([(ch[k], record(ch[k][1], doubt(strength=s))) for k, s in enumerate(strengths[:4])])
        self.assertEqual(self.marks()["chunks"], {})

    def test_a_reviewed_chunk_through_cores_mark(self):
        ch = self.chunks
        rec = record(ch[0][1], doubt(silent=True))
        self.write([(ch[0], rec)])
        self.assertEqual(list(self.marks()["chunks"]), [str(ch[0][1]["n"])])
        kept = glossing.reviewed(rec, "a review", "kept")
        self.write([(ch[0], kept)])
        self.assertEqual(self.marks(), {"ok": True, "chunks": {}, "pending": 0, "credits": []})
        changed = glossing.reviewed(rec, "a review", "changed")
        self.assertNotIn("doubt", changed["evidence"]["en"])
        self.write([(ch[0], changed)])
        self.assertEqual(self.marks()["chunks"], {})

    def test_a_higher_dv_and_an_unknown_key_are_read_as_far_as_known(self):
        ch = self.chunks
        d = doubt(silent=True)
        d["dv"], d["a key to come"] = 2, {"x": 1}
        d["judge"]["why"] = ["a reason never compared"]
        self.write([(ch[0], record(ch[0][1], d))])
        self.assertEqual(list(self.marks()["chunks"]), [str(ch[0][1]["n"])])

    def test_no_record_no_mark(self):
        self.assertEqual(self.marks(), {"ok": True, "chunks": {}, "pending": 0, "credits": []})

    def test_the_door_names_whose_dictionaries_the_glossing_took_from(self):
        # the line at the end of the book and under the transcript (lib/glosscredits.py) is read through this door
        import owndict
        ch = self.chunks
        rec = record(ch[0][1])
        rec["words"] = [{"lemma": "x", "equivalent": "x",
                         "sense": {"source": "fa.wiktionary", "entry": "fa.wiktionary:4", "line": 1}}]
        self.write([(ch[0], rec), (ch[1], record(ch[1][1]))])
        self.assertEqual(self.marks()["credits"], [owndict.credit("fa.wiktionary")])
        self.write([(ch[1], record(ch[1][1]))])                                 # no kept sense: no line
        self.assertEqual(self.marks()["credits"], [])


class Landing(unittest.TestCase):
    """Duty 2: a landing keeps the line Parseh wrote beside its doubt (so a hand edit of it ends the mark), keeps
    every record as it was where there is no doubt (JOINT off: the file as before), and drops the record of a chunk of
    a landed sentence that is no longer there or holds other text."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="parseh-doubt-")
        self.addCleanup(shutil.rmtree, self.d, True)

    def land(self, key, chunks):
        glossed = [{"key": key, "chunks": chunks, "words": [{"lemma": "x"}]}]
        glossjob.note_landing("book", self.d, [(key, c["j"]) for c in chunks if "evidence" in c], "parseh",
                              ["dictionary"], glossed, 1)
        return glossjob.read_record(self.d)["chunks"]

    def ev(self, d=None):
        e = {"v": 1, "level": ["dictionary"], "words": [0], "en": {"from": "span"}}
        if d is not None:
            e["en"]["doubt"] = d
        return e

    def test_the_line_beside_a_doubt_and_nothing_more_without_one(self):
        with mock.patch.object(glossing, "evidence_stored", lambda ev: ev):
            got = self.land("ch1:1", [{"j": 0, "fa": "a", "en": "line a", "evidence": self.ev(doubt(silent=True))},
                                      {"j": 1, "fa": "b", "en": "line b", "evidence": self.ev()}])
        self.assertEqual(got["ch1:1#0"]["en"], "line a")
        self.assertEqual(set(got["ch1:1#1"]), {"fa", "en", "evidence", "words"}, "no doubt: the line is kept too (the review reads every chunk, a0.8.8)")

    def test_a_chunk_cut_again_loses_its_record_when_its_sentence_lands(self):
        with mock.patch.object(glossing, "evidence_stored", lambda ev: ev):
            self.land("ch1:1", [{"j": 0, "fa": "a", "en": "1", "evidence": self.ev(doubt(silent=True))},
                                {"j": 1, "fa": "b", "en": "2", "evidence": self.ev(doubt(silent=True))},
                                {"j": 2, "fa": "c", "en": "3", "evidence": self.ev(doubt(silent=True))}])
            self.land("ch1:2", [{"j": 0, "fa": "z", "en": "9", "evidence": self.ev()}])
            # cut again by hand: "a b" is one chunk now, "c" the second; only the first is landed again
            got = self.land("ch1:1", [{"j": 0, "fa": "a b", "en": "1+2", "evidence": self.ev()},
                                      {"j": 1, "fa": "c"}])
        self.assertEqual(sorted(got), ["ch1:1#0", "ch1:2#0"], "the old #1 held other text, #2 is no chunk now")


FAT = {"lemma": "جا", "upos": "NOUN", "span": [4, 8], "said": "jā", "code": "fa", "confirmed": False, "how": "dictionary",
       "sense": {"definition": "place", "id": 2646, "labels": "", "source": "bilingual"}, "equivalent": "place",
       "explanation": "", "label": False, "marker": "", "neg": False, "deprel": "nmod",
       "senses_any": [{"sense": 2646, "source": "bilingual", "text": "place"}] * 12,
       "alts": [{"equivalent": "seat", "sense": 2649, "votes": 2.6}], "endings": [{"key": "ezafe", "span": [4, 8]}],
       "_ud": [["s0.w2"]], "feats": "Number=Sing",
       "evidence": {"agree": 2, "chose": "votes", "margin": 0.4, "proofs": ["a long proof"], "trust": 0.8, "v": 1,
                    "weak": False, "witnesses": ["a sentence of the corpus"]},
       "unit": {"attested": True, "certainty": "parse", "checked": "parse", "kind": "word", "lemma": "جا",
                "entry": {"dict": "bilingual", "headword": "جا", "id": 6694}, "pieces": [[4, 8]], "relation": "",
                "senses_one": False, "sort": "word", "source": "dictionary", "span": [4, 8], "sure": True,
                "words": ["جا"]}}


class Slim(unittest.TestCase):
    """The coordinator's answer to the report's question 6 (12-25): glossing.json keeps a word slim. What is made again
    from the dictionaries and the analyzer at the next look-up goes (senses_any, alts, endings, the unit's details, the
    word's own proofs); what the pages and a review read stays (the doubt record whole, the line Parseh wrote, the
    names, and of each word what it was taken as).  A file written before is still read, and slimmed when it is next
    written."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="parseh-doubt-")
        self.addCleanup(shutil.rmtree, self.d, True)

    def land(self, key, chunks, words):
        glossed = [{"key": key, "chunks": chunks, "words": words}]
        with mock.patch.object(glossing, "evidence_stored", lambda ev: ev):     # the doubt given is the stored one
            glossjob.note_landing("book", self.d, [(key, c["j"]) for c in chunks], "parseh", ["dictionary"], glossed, 1)
        return glossjob.read_record(self.d)

    def ev(self, d=None):
        e = {"v": 1, "level": ["dictionary"], "words": [1, 0], "en": {"from": "span"}}
        if d is not None:
            e["en"]["doubt"] = d
        return e

    def test_a_word_is_kept_slim_in_the_order_the_certainty_counts(self):
        d = dict(doubt(silent=True), certainty={"0": "parse", "1": "exact"})
        rec = self.land("ch1:1", [{"j": 0, "fa": "a", "en": "line", "evidence": self.ev(d)}],
                        [dict(FAT, lemma="هیچ"), dict(FAT, voc="a voc")])
        c = rec["chunks"]["ch1:1#0"]
        self.assertEqual([w["lemma"] for w in c["words"]], ["جا", "هیچ"], "one word a kept index, in its order")
        w = c["words"][0]
        for gone in ("senses_any", "alts", "endings", "_ud", "voc"):
            self.assertNotIn(gone, w)
        # the tight keep-list (the coordinator and core, 12-25): what the engine CHOSE; the rest is read anew
        self.assertEqual(set(w), {"lemma", "upos", "span", "said", "equivalent", "sense", "unit", "evidence"})
        self.assertEqual(w["unit"], {"certainty": "parse", "kind": "word",
                                     "entry": {"dict": "bilingual", "headword": "جا", "id": 6694}})
        self.assertEqual(w["evidence"], {"chose": "votes", "weak": False})
        self.assertEqual(w["sense"], {"source": "bilingual", "definition": "place"},
                         "no lexicon row id: it is renumbered at a compile and differs on every install")
        for kept in ("lemma", "upos", "span", "said", "equivalent"):
            self.assertEqual(w[kept], FAT[kept], kept)
        self.assertEqual(c["evidence"]["en"]["doubt"], d, "the doubt record whole")
        self.assertEqual(c["en"], "line")
        fat = len(json.dumps([FAT, FAT], ensure_ascii=False))
        self.assertLess(len(json.dumps(c["words"], ensure_ascii=False)), fat * 0.25, "under a quarter of the bytes")

    def test_a_sense_with_its_place_keeps_the_place_and_not_its_text(self):
        # core 0553492c: a chosen sense carries "entry" and "line" (where in which dictionary) beside "source"
        w = glossjob.slim_word(dict(FAT, sense={"definition": "place", "id": 2646, "labels": "", "source":
                                                "bilingual", "entry": "fa.wiktionary:5344", "line": 2}))
        self.assertEqual(w["sense"], {"source": "bilingual", "entry": "fa.wiktionary:5344", "line": 2})
        self.assertEqual(glossjob.slim_word(w), w, "slimming twice is once")

    def test_a_file_written_before_is_read_and_slimmed_when_next_written(self):
        old = {"v": 1, "chapters": {"ch1": {"by": "parseh"}}, "names": {"ایران": "Iran"},
               "chunks": {"ch1:9#0": {"fa": "z", "evidence": self.ev(doubt(silent=True)), "en": "old line",
                                      "words": [dict(FAT), dict(FAT)]}}}
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False)
        self.assertEqual(glossjob.read_record(self.d)["chunks"]["ch1:9#0"]["words"][0]["senses_any"],
                         FAT["senses_any"], "read as it is: nothing is lost by reading")
        rec = self.land("ch1:1", [{"j": 0, "fa": "a", "en": "x", "evidence": self.ev()}], [dict(FAT), dict(FAT)])
        old_now = rec["chunks"]["ch1:9#0"]
        self.assertNotIn("senses_any", old_now["words"][0], "the older chunk is slimmed at the next write")
        self.assertEqual(old_now["en"], "old line")
        self.assertEqual(old_now["evidence"], old["chunks"]["ch1:9#0"]["evidence"])
        self.assertEqual(rec["names"], {"ایران": "Iran"})
        again = json.dumps(glossjob.read_record(self.d)["chunks"], sort_keys=True)
        self.land("ch1:1", [{"j": 0, "fa": "a", "en": "x", "evidence": self.ev()}], [dict(FAT), dict(FAT)])
        self.assertEqual(json.dumps(glossjob.read_record(self.d)["chunks"], sort_keys=True), again,
                         "slimming twice is once")


class Captions(unittest.TestCase):
    """Duty 3: a video's records follow its captions to their new numbers when the text moves between them, and
    every record of a caption that is not the same any more goes."""

    def setUp(self):
        td = tempfile.mkdtemp(prefix="parseh-doubt-")
        self.addCleanup(shutil.rmtree, td, True)
        self.d = os.path.join(td, "v")
        shutil.copytree(FA_VIDEO, self.d)

    def test_records_follow_a_caption_taken_out(self):
        import annwrite
        ann = annwrite.read(self.d)
        segs = ann["segments"]
        live = [i for i, sg in enumerate(segs) if isinstance(sg.get("chunks"), list) and sg["chunks"]]
        self.assertGreaterEqual(len(live), 3)
        a, b, c = live[:3]
        doc = {"v": 1, "captions": {str(i): {"by": "parseh"} for i in (a, b, c)},
               "chunks": {"%d#0" % i: {"fa": segs[i]["chunks"][0]["fa"], "evidence": {"en": {}}, "words": []}
                          for i in (a, b, c)}}
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        # the first caption taken out, the second's first chunk given other text: written through annwrite
        new = json.loads(json.dumps(ann))
        del new["segments"][a]
        new["segments"][b - 1]["chunks"][0]["fa"] = "متن دیگر"
        annwrite.write(self.d, new)
        rec = glossjob.read_record(self.d)
        self.assertEqual(sorted(rec["chunks"]), ["%d#0" % (c - 1)], rec["chunks"].keys())
        self.assertEqual(rec["chunks"]["%d#0" % (c - 1)]["fa"], segs[c]["chunks"][0]["fa"])
        self.assertEqual(sorted(rec["captions"]), [str(c - 1)])

    def test_a_write_that_moves_nothing_leaves_the_record_as_it_is(self):
        import annwrite
        ann = annwrite.read(self.d)
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            f.write('{"v": 1, "chunks": {"0#0": {"fa": "x"}}}')
        with open(os.path.join(self.d, glossjob.RECORD), "rb") as f:
            before = f.read()
        annwrite.write(self.d, ann)
        with open(os.path.join(self.d, glossjob.RECORD), "rb") as f:
            self.assertEqual(f.read(), before)


class Names(unittest.TestCase):
    """The book's own list of names: made once over the job's whole stretch, kept in glossing.json, handed to every
    batch, and on a later job (chapters added, another stretch) reused and grown, a kept spelling never changed."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name
        old = (tasks.STORE, glossing.gloss_units, glossjob.installed, glossjob.REBUILD, glossjob.BATCH)
        tasks.STORE = os.path.join(self.td, "tasks")
        self.contexts = []
        seam = self

        def gloss_units(code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
            seam.contexts.append(dict(context or {}))
            out = []
            for u in units:
                out.append({"key": u["key"], "address": u["address"], "words": [],
                            "chunks": [dict({"j": c["j"], "fa": c["fa"]}, **({"tr": "t", "voc": "", "en": "e",
                                       "evidence": {"v": 1, "words": [], "en": {"from": "composed"}}}
                                       if c["todo"] else {})) for c in u["chunks"]]})
            return out
        glossing.gloss_units = gloss_units
        glossjob.installed = lambda code, gloss, variety=None: {"can": True, "say": "dictionaries"}
        glossjob.REBUILD = lambda d: {"ok": True}
        glossjob.BATCH = 1

        def back():
            tasks.STORE, glossing.gloss_units, glossjob.installed, glossjob.REBUILD, glossjob.BATCH = old
        self.addCleanup(back)
        self.d = os.path.join(self.td, "mini-fa")
        shutil.copytree(FA, self.d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))

    def blank(self):
        import texwrite as X
        p = os.path.join(self.d, "ch1.tex")
        recs = X.read_chunks(p)
        for k, r in enumerate(recs):
            if r["macro"] != "chp":
                X.edit_chunk(p, k, {f: "" for f in T.GLOSS if f in r["fields"]})
        return 0, len(recs) - 1

    def wait(self, tid):
        end = time.time() + 180         # a deadline, not a measure: the whole fixture under a loaded machine
        while time.time() < end:
            t = tasks.get(tid)
            if t and t.get("state") in ("done", "stopped", "failed"):
                return t
            time.sleep(0.02)
        raise AssertionError(tasks.get(tid))

    def test_made_once_kept_and_handed_to_every_batch(self):
        first, last = self.blank()
        asked = []

        def repeated(code, variety, units):
            asked.append(len(units))
            return ["هری", "هاگرید"]
        with mock.patch.object(glossing, "_repeated_names", repeated), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: ["دامبلدور"]), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary", "translator"})), \
                mock.patch.object(glossing, "book_names", lambda code, gloss, units, v, tr, region:
                                  {"هری": "Harry", "هاگرید": "Hagrid"}):
            t = self.wait(glossjob.start("book", self.d, first, last, "fill"))
        self.assertEqual(t["state"], "done", t)
        self.assertGreater(len(self.contexts), 1, "several batches")
        self.assertEqual(len(asked), 1, "the list is made once for the job, not once a batch")
        self.assertGreater(asked[0], 1, "over the job's whole stretch")
        for c in self.contexts:
            self.assertEqual(c["names"], sorted(["هری", "هاگرید", "دامبلدور"]))
            self.assertEqual(c["book_names"], {"هری": "Harry", "هاگرید": "Hagrid"})
        kept = glossjob.read_record(self.d)["names"]
        self.assertEqual(kept["book_names"], {"هری": "Harry", "هاگرید": "Hagrid"})

    def test_a_later_job_reuses_the_list_and_grows_it(self):
        first, last = self.blank()
        doc = glossjob.read_record(self.d)
        doc["names"] = {"v": glossjob.NAMES_V, "names": ["هری"], "book_names": {"هری": "Harry"}}
        glossjob._write_record(self.d, doc)
        with mock.patch.object(glossing, "_repeated_names", lambda *a: ["رون"]), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: []), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary", "translator"})), \
                mock.patch.object(glossing, "book_names", lambda *a: {"هری": "Hairy", "رون": "Ron"}):
            self.wait(glossjob.start("book", self.d, first, last, "fill"))
        for c in self.contexts:
            self.assertEqual(c["names"], ["رون", "هری"])
            self.assertEqual(c["book_names"], {"هری": "Harry", "رون": "Ron"}, "a kept spelling is never changed")
        self.assertEqual(glossjob.read_record(self.d)["names"]["names"], ["رون", "هری"])

    def test_without_a_translator_the_kept_spellings_still_go_to_every_batch(self):
        first, last = self.blank()
        doc = glossjob.read_record(self.d)
        doc["names"] = {"v": glossjob.NAMES_V, "names": ["هری"], "book_names": {"هری": "Harry"}}
        glossjob._write_record(self.d, doc)
        with mock.patch.object(glossing, "_repeated_names", lambda *a: []), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: []), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary"})):
            self.wait(glossjob.start("book", self.d, first, last, "fill"))
        self.assertTrue(self.contexts)
        self.assertTrue(all(c["book_names"] == {"هری": "Harry"} for c in self.contexts))


    def test_a_list_of_another_version_is_made_again_and_only_a_hand_spelling_stays(self):
        # core, 12-25: the names pass takes common words for names (ve "We", ne "Now"); until it is mended a book
        # must not keep its list for good -- a list from another version of the pass is rebuilt at the next gloss
        first, last = self.blank()
        doc = glossjob.read_record(self.d)
        doc["names"] = {"names": ["هری", "و"], "book_names": {"هری": "Hairy", "و": "We"},
                        "by_hand": {"هری": "Harry"}}
        glossjob._write_record(self.d, doc)
        with mock.patch.object(glossing, "_repeated_names", lambda *a: ["رون"]), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: []), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary", "translator"})), \
                mock.patch.object(glossing, "book_names", lambda *a: {"رون": "Ron"}):
            self.wait(glossjob.start("book", self.d, first, last, "fill"))
        for c in self.contexts:
            self.assertEqual(c["names"], ["رون", "هری"], "the old pass's names are gone, the hand-spelt one stays")
            self.assertEqual(c["book_names"], {"هری": "Harry", "رون": "Ron"})
        kept = glossjob.read_record(self.d)["names"]
        self.assertEqual(kept["v"], glossjob.NAMES_V)
        self.assertEqual(kept["by_hand"], {"هری": "Harry"})
        self.assertNotIn("و", kept["names"])


class Carried(unittest.TestCase):
    """Duty 5: glossing.json travels with the book or the video, by sync and in a bundle, as reading.json does."""

    def test_sync_carries_it(self):
        import syncunits
        with tempfile.TemporaryDirectory() as td:
            for kind in ("book", "video"):
                d = os.path.join(td, kind)
                os.makedirs(d)
                for name in ("glossing.json", "book.json" if kind == "book" else "annotations.json"):
                    with open(os.path.join(d, name), "w") as f:
                        f.write("{}")
                self.assertIn("glossing.json", syncunits._files_under(d, kind), kind)

    def test_a_bundle_carries_it_while_it_is_not_too_big(self):
        import bundle
        self.assertIn("glossing.json", bundle.SHAPE["book"]["files"])
        self.assertIn("glossing.json", bundle.SHAPE["video"]["files"])
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, "mini-fa")
            shutil.copytree(FA, d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
            with open(os.path.join(d, "glossing.json"), "w") as f:
                f.write("{}")
            take, _left = bundle._carried("book", d, "text")
            self.assertIn("glossing.json", take)
            with mock.patch.object(bundle, "GLOSSING_MOST", 1):
                take, left = bundle._carried("book", d, "text")
            self.assertNotIn("glossing.json", take)
            self.assertIn("glossing.json", left)



class FromTheStore(unittest.TestCase):
    def test_a_record_alone_and_a_reviewed_chunk_are_no_mark(self):
        import glossdoubt
        cs = [[{"fa": "a", "doubt": doubt()}, {"fa": "b", "doubt": doubt(silent=True)}],
              [{"fa": "c", "doubt": doubt(silent=True), "reviewed": {"by": "x", "outcome": "kept", "dv": 1}}, {"fa": "d"}]]
        got = glossdoubt.unsure(cs)
        self.assertEqual([[c.get("unsure") for c in x] for x in got], [[None, [glossdoubt.SAY["silent"]]], [None, None]])
        self.assertNotIn("unsure", cs[0][1], "the store's own chunks are not changed")


if __name__ == "__main__":
    unittest.main()
