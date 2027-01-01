# SPDX-License-Identifier: GPL-3.0-or-later
"""The written database's bookkeeping holds together (docs/written-database.md), for every language that has a record:
the data file and the ledger agree row for row; no head is considered twice; the record's sums are the ledger's; the
frontier and the ledger do not overlap; the stop the record names is the one its ruler gives on its newest count;
and a recount leaves the ledger and the data byte-equal while adding a count beside the old one."""
import collections
import csv
import glob
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools", "written")
STATE = os.path.join(TOOLS, "state")
DATA = os.path.join(ROOT, "data", "written")
csv.field_size_limit(10 ** 9)


def tsv(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def codes():
    return sorted(os.path.basename(p).split("-")[0] for p in glob.glob(os.path.join(STATE, "*-en.record.json")))


class Bookkeeping(unittest.TestCase):
    def test_there_is_a_record(self):
        self.assertIn("fa", codes())

    def each(self):
        for code in codes():
            rec = json.load(open(os.path.join(STATE, "%s-en.record.json" % code), encoding="utf-8"))
            L = tsv(os.path.join(STATE, "%s-en.ledger.tsv" % code))
            p = os.path.join(DATA, "%s-en.written.tsv" % code)
            D = tsv(p) if os.path.exists(p) else []
            F = tsv(os.path.join(STATE, "%s-en.frontier.tsv" % code))
            cs = json.load(open(os.path.join(STATE, "%s-en.counts.json" % code), encoding="utf-8"))["counts"]
            yield code, rec, L, D, F, cs

    def test_data_rows_are_the_ledgers_kept_rows(self):
        for code, _rec, L, D, _F, _cs in self.each():
            kept = collections.Counter(("%s-b%02d" % (code, int(r["band"])), r["entry_head"]) for r in L
                                       if r["fate"] in ("kept", "mended"))
            rows = collections.Counter((r["batch"].rstrip("e"), r["head"]) for r in D)
            with self.subTest(code=code):
                self.assertEqual(rows - kept, collections.Counter(), "rows the ledger has not kept")
                self.assertEqual(kept - rows, collections.Counter(), "kept heads with no row")

    def test_no_head_considered_twice(self):
        """but one the record names as asked again: its first entry was kept, and stays"""
        for code, rec, L, _D, _F, _cs in self.each():
            more = [(h, b["band"]) for b in rec["bands"] for h in b.get("asked_again", ())]
            first = {r["head"]: r for r in L if (r["head"], int(r["band"])) not in more}
            with self.subTest(code=code):
                self.assertEqual([h for h, n in collections.Counter(r["head"] for r in L).items() if n > 1 + (h in dict(more))], [])
                self.assertEqual(len(more), len(dict(more)), "asked a third time")
                # (or went since, unreleased, because another row of its word says all it said: takeout.py --repeats)
                self.assertEqual([h for h, _b in more if first[h]["fate"] not in ("kept", "mended") and
                                  not first[h]["fate"].startswith("taken out: repeats ")], [])

    def test_record_sums_are_the_ledgers(self):
        for code, rec, L, D, _F, _cs in self.each():
            with self.subTest(code=code):
                self.assertEqual(rec["totals"]["kept_or_mended"], sum(1 for r in L if r["fate"] in ("kept", "mended")))
                self.assertEqual(rec["totals"]["rows_in_data_file"], len(D))
                self.assertEqual(rec["stopped"]["heads_considered"], len(L))
                for b in rec["bands"]:
                    rows = [r for r in L if int(r["band"]) == b["band"]]
                    fates = collections.Counter(r["fate"] for r in rows)
                    self.assertEqual(b["heads"], len(rows), "band %d" % b["band"])
                    self.assertEqual(b["kept"], fates["kept"], "band %d" % b["band"])
                    self.assertEqual(b["mended"], fates["mended"], "band %d" % b["band"])
                    self.assertEqual(b["no_verdict"], fates["no verdict"], "band %d" % b["band"])
                    self.assertEqual(sum(b["thrown"].values()), sum(v for k, v in fates.items() if k.startswith("thrown")))
                    self.assertEqual(sum(b["skipped"].values()), sum(v for k, v in fates.items() if k.startswith("skipped")))
                    self.assertEqual(b.get("taken_out_since", 0), sum(v for k, v in fates.items() if k.startswith("taken out")))

    def test_ledger_rows_name_a_recorded_count(self):
        for code, _rec, L, _D, _F, cs in self.each():
            ids = {c["id"] for c in cs}
            with self.subTest(code=code):
                self.assertEqual({r["count"] for r in L} - ids, set())

    def test_frontier_and_ledger_do_not_overlap(self):
        for code, _rec, L, _D, F, _cs in self.each():
            with self.subTest(code=code):
                self.assertEqual({r["head"] for r in F} & {r["head"] for r in L}, set())
                ranks = [int(r["rank"]) for r in F]
                self.assertEqual(ranks, sorted(ranks), "the frontier is in its count's order")

    def test_stop_is_the_rulers_on_the_newest_count(self):
        sys.path.insert(0, TOOLS)
        import ledger
        for code, rec, L, _D, F, cs in self.each():
            c, st = cs[-1], rec["stopped"]
            ruler = rec["rule"]["ruler_gaps_per_1000_pairs"]
            want = ledger.ruler_stop(c["band_end_gaps"], c["pairs"], ruler)
            above = sum(1 for f in F if float(f["per1000"]) >= ruler)
            with self.subTest(code=code):
                self.assertEqual(st["ruler_on_newest_count"], {"count": c["id"], "ruler": ruler, "bands": want})
                self.assertEqual(st["frontier_heads_above_the_ruler"], above)
                self.assertEqual(st["finished_on_newest_count"], above == 0)
                if above or st["bands"] != want:
                    self.assertTrue(st.get("note"), "a stop elsewhere than the ruler says why in the record")


class TheListOfChinese(unittest.TestCase):
    """what makes a head a gap that is none: a word cut in the wrong place, two spellings held to be one word on a guess
    (an English word its own form does not meet: test_written_keys.py)"""

    def setUp(self):
        sys.path.insert(0, TOOLS)

    def test_a_cut_is_set_aside_and_a_word_is_not(self):
        import clean
        h = lambda w, gaps, occ, cut: {"head": w, "gaps": gaps, "occ": occ, "cut_gaps": cut, "forms": [w], "examples": []}  # noqa: E731
        with mock.patch.object(clean, "entries_of", lambda code: {"我每", "只要", "把握", "每", "我"}), \
                mock.patch.object(clean, "grammar_words", lambda code: set()):
            got, _steps = clean.clean("zh", [h("我每", 116, 116, 112), h("只要", 46, 60, 40), h("把握", 20, 20, 3), h("早点", 20, 20, 20)])
        # (早点 "early" is a word read and named, common.NOT_CUTS: its dictionary line says only "light breakfast")
        self.assertEqual([x["head"] for x in got], ["只要", "把握", "早点"])

    def test_the_other_script_only_where_it_is_sure(self):
        import letters
        import scripts
        said = {"喜欢": [("喜歡", "the traditional spelling of 喜欢")],
                "发": [("發", "script: the traditional spelling, one of several: 发: 發 髮"),
                      ("髮", "script: the traditional spelling, one of several: 发: 發 髮")],
                "關係": [("關系", "script: the traditional spelling"), ("关系", "the simplified spelling of 關係")]}
        with mock.patch.object(letters, "variants", lambda code, w: said.get(w, [])):
            self.assertEqual(scripts.of("喜欢"), {"scripts": {"traditional": "喜歡", "simplified": "喜欢"}})
            self.assertEqual(scripts.of("发"), {"scripts_guess": ["發", "髮"]})
            self.assertEqual(scripts.of("關係"), {"scripts": {"traditional": "關係", "simplified": "关系"}})
            self.assertEqual(scripts.of("人"), {})


class Recount(unittest.TestCase):
    """a recount on a toy collection: the ledger and the data stay byte-equal; a second count is added beside the
    first; the new frontier is the new count's heads the ledger does not hold, in the new count's order"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="written-recount-")
        for k in ("STATE", "DATA", "WORK", "CORPUS", "DICT"):
            os.makedirs(os.path.join(self.tmp, k))
        self.env = {k: os.environ.get(k) for k in ("PARSEH_WRITTEN_STATE", "PARSEH_WRITTEN_DATA", "PARSEH_WRITTEN_WORK",
                                                   "PARSEH_WRITTEN_CORPUS", "PARSEH_WRITTEN_DICT")}
        os.environ.update(PARSEH_WRITTEN_STATE=os.path.join(self.tmp, "STATE"), PARSEH_WRITTEN_DATA=os.path.join(self.tmp, "DATA"),
                          PARSEH_WRITTEN_WORK=os.path.join(self.tmp, "WORK"), PARSEH_WRITTEN_CORPUS=os.path.join(self.tmp, "CORPUS"),
                          PARSEH_WRITTEN_DICT=os.path.join(self.tmp, "DICT"))
        c = sqlite3.connect(os.path.join(self.tmp, "CORPUS", "xx-en.db"))
        c.executescript("CREATE TABLE pair (id INTEGER PRIMARY KEY, src TEXT, dst TEXT);"
                        "CREATE TABLE xpair (id INTEGER PRIMARY KEY, src TEXT, dst TEXT, coll TEXT);"
                        "CREATE TABLE coll (key TEXT, grp TEXT, name TEXT, licence TEXT, url TEXT, sha256 TEXT, fetched TEXT,"
                        " sentences INTEGER, kind TEXT, credit TEXT, left_out TEXT);"
                        "INSERT INTO pair VALUES (1, 'aa bb', 'one two');"
                        "INSERT INTO coll VALUES ('tatoeba', '', 'Tatoeba', 'CC BY 2.0 FR', '', '', '2026-12-25', 1, 'solo', '', '');")
        c.commit()
        c.close()
        for m in [m for m in sys.modules if m in ("common", "ledger", "clean", "record")]:
            del sys.modules[m]
        sys.path.insert(0, TOOLS)
        import ledger
        import clean
        self.ledger, self.clean = ledger, clean
        heads = [{"head": "h%d" % n, "gaps": 1000 - n, "occ": 2000, "forms": ["h%d" % n], "examples": []} for n in range(700)]
        self.clean.register("xx", {"pairs": 1000, "steps": []}, [dict(h) for h in heads], [], made="2026-12-25T10:00+01:00")
        rows = [{"count": "xx-20261225-1000", "rank": n + 1, "head": "h%d" % n, "gaps": 1000 - n, "occ": 2000, "band": 1,
                 "fate": "kept" if n % 2 else "thrown: adds nothing", "entry_head": "h%d" % n} for n in range(300)]
        ledger.set_band("xx", 1, rows)
        with open(os.path.join(self.tmp, "DATA", "xx-en.written.tsv"), "w", encoding="utf-8") as f:
            f.write("head\tbatch\n" + "".join("h%d\txx-b01\n" % n for n in range(1, 300, 2)))

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for m in [m for m in sys.modules if m in ("common", "ledger", "clean", "record")]:
            del sys.modules[m]
        shutil.rmtree(self.tmp)

    def test_recount_keeps_ledger_and_data(self):
        before = {n: open(os.path.join(self.tmp, *n), "rb").read() for n in (("STATE", "xx-en.ledger.tsv"), ("DATA", "xx-en.written.tsv"))}
        # the new count: the engine improved, h1..h9 are no gap any more, new heads came, the order changed
        new = [{"head": "n%d" % n, "gaps": 5000 - n, "occ": 9000, "forms": [], "examples": []} for n in range(50)]
        new += [{"head": "h%d" % n, "gaps": 900 - n, "occ": 2000, "forms": [], "examples": []} for n in range(10, 700)]
        self.clean.register("xx", {"pairs": 1200, "steps": []}, new, [], made="2026-12-26T09:00+01:00")
        after = {n: open(os.path.join(self.tmp, *n), "rb").read() for n in before}
        self.assertEqual(before, after)
        cs = self.ledger.counts("xx")
        self.assertEqual([c["id"] for c in cs], ["xx-20261225-1000", "xx-20261226-0900"])
        F = self.ledger.frontier("xx")
        self.assertEqual(F[0]["head"], "n0")                       # in the new count's order
        self.assertFalse({r["head"] for r in F} & {"h%d" % n for n in range(300)})
        self.assertEqual(len(F), 50 + 400)
        self.assertEqual(int(F[50]["rank"]), 50 + (300 - 10) + 1)   # h300 at its rank in the NEW count
        with self.assertRaises(SystemExit):                        # a count is never recorded twice
            self.clean.register("xx", {"pairs": 1200, "steps": []}, new, [], made="2026-12-26T09:00+01:00")

    def test_what_the_cleaning_said_of_a_head_comes_back_with_it(self):
        """Japanese cut_note, Chinese scripts: kept in the frontier, given back when the band is cut, and still there
        after a band is taken in; a list without any keeps its file as it was"""
        def header():
            with open(os.path.join(self.tmp, "STATE", "xx-en.frontier.tsv"), encoding="utf-8") as f:
                return f.readline().rstrip("\n").split("\t")
        self.assertEqual(header(), self.ledger.FRONTIER_COLS)
        two = {"traditional": "網絡", "simplified": "网络"}
        new = [{"head": "网络", "gaps": 90, "occ": 100, "forms": ["网络"], "examples": [], "scripts": two},
               {"head": "ねん", "gaps": 80, "occ": 100, "forms": [], "examples": [], "cut_note": "a cut"},
               {"head": "n3", "gaps": 70, "occ": 100, "forms": [], "examples": []}]
        self.clean.register("xx", {"pairs": 1200, "steps": []}, new, [], made="2026-12-27T09:00+01:00")
        self.assertEqual(header(), self.ledger.FRONTIER_COLS + ["facts"])
        L = {h["head"]: h for h in self.ledger.newest_count("xx")[1]}
        self.assertEqual((L["网络"]["scripts"], L["ねん"]["cut_note"]), (two, "a cut"))
        self.assertFalse({"scripts", "cut_note"} & set(L["n3"]))
        self.ledger.set_band("xx", 2, [{"count": "xx-20261227-0900", "rank": 1, "head": "网络", "gaps": 90, "occ": 100, "band": 2,
                                        "fate": "kept", "entry_head": "网络"}])
        L = {h["head"]: h for h in self.ledger.newest_count("xx")[1]}
        self.assertEqual((sorted(L), L["ねん"]["cut_note"]), (["n3", "ねん"], "a cut"))

    def test_the_own_dictionary_s_senses_are_never_the_bilingual_s(self):
        """a writer and a checker are told what the two-language dictionary gives; the language's own dictionary's words
        reach them as `own_dictionary`, and nowhere else"""
        import bands
        said = [{"origin": "bilingual", "definition": "work", "equivalents": [{"text": "work"}], "pos": "noun"},
                {"origin": "own", "definition": "کوشش", "equivalents": [], "pos": "noun"},
                {"origin": "en", "definition": "job", "equivalents": [{"text": "job"}], "pos": "noun"}]
        with mock.patch.object(bands.glosslexicon, "senses", lambda code, gloss, w: said):
            self.assertEqual([x["definition"] for x in bands.bilingual("fa", ["کار"])], ["work", "job"])


class Forms(unittest.TestCase):
    def test_an_expression_s_forms_come_back_whole(self):
        sys.path.insert(0, os.path.join(ROOT, "tools", "written"))
        try:
            import ledger
        finally:
            sys.path.pop(0)
        for forms in (["en línia", "en línies"], ["en solitari"], ["cop", "cops"], []):
            self.assertEqual(ledger.split_forms(ledger.join_forms(forms)), forms)


if __name__ == "__main__":
    unittest.main()
