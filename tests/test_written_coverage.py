# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/written/coverage.py on a made-up language: every figure worked out by hand, from files of a temporary folder."""
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "written")
MODS = ("common", "ledger", "keys", "record", "takeout")
KEYS = ("STATE", "DATA", "WORK", "DICT")


class Coverage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="written-coverage-")
        self.env = {k: os.environ.get("PARSEH_WRITTEN_" + k) for k in KEYS}
        for k in KEYS:
            os.makedirs(os.path.join(self.tmp, k))
            os.environ["PARSEH_WRITTEN_" + k] = os.path.join(self.tmp, k)
        for m in MODS:
            sys.modules.pop(m, None)
        sys.path.insert(0, TOOLS)
        import ledger
        spec = importlib.util.spec_from_file_location("written_coverage", os.path.join(TOOLS, "coverage.py"))   # not the package of that name
        coverage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(coverage)
        self.cov, self.led = coverage, ledger
        # the count: a..d listed, "the" noise, few/low/Nm left out by the rule, "g" taken out by the cleaning, "x y" an
        # expression counted beside the words
        gap = {"a": 40, "b": 30, "c": 20, "d": 10, "g": 7, "the": 5, "few": 2, "low": 4, "Nm": 6}
        occ = {"a": 50, "b": 40, "c": 30, "d": 20, "g": 9, "the": 9, "few": 2, "low": 100, "Nm": 6}
        self.english = {"a": {"used": 25, "even so": 15}, "b": {"cities": 20, "the city": 4, "village": 6}, "c": {"x": 20}}
        heads = [{"head": h, "gaps": gap[h], "source": "alignment"} for h in "abcdg"] + [{"head": "x y", "gaps": 8, "source": "expression"}]
        w = os.path.join(self.tmp, "WORK", "xx")
        os.makedirs(w)
        self.count = {"id": "xx-2", "pairs": 2000, "heads": 5, "band_end_gaps": []}
        for name, v in (("count-xx.json", {"pairs": 2000, "closed_noise": ["the"], "heads": heads}),
                        ("count-xx.stats.json", {"gap_by_head": gap, "occ_by_head": occ, "listed": list("abcdg"), "english_by_head": self.english}),
                        ("count-xx-2.json", {"id": "xx-2", "heads": [h for h in heads if h["head"] != "g"]})):
            with open(os.path.join(w, name), "w", encoding="utf-8") as f:
                json.dump(v, f)
        ledger.add_count("xx", {"id": "xx-1", "pairs": 1000, "heads": 9, "band_end_gaps": []})
        ledger.add_count("xx", self.count)
        # band 1 of the OLD count: a kept (40 now, 99 then), old kept but no gap any more, c thrown; band 2 of the new: b
        L = [("xx-1", 1, "a", 99, 1, "kept", "a b"), ("xx-1", 2, "old", 50, 1, "mended", "old"),
             ("xx-1", 3, "c", 30, 1, "thrown: adds nothing", "c"), ("xx-2", 2, "b", 30, 2, "kept", "b")]
        with open(os.path.join(self.tmp, "DATA", "xx-en.written.tsv"), "w", encoding="utf-8") as f:
            f.write("head\tpos\tmeanings\trank\tbatch\na b\tVERB\tto use ; to employ\t1\txx-b01\nold\tNOUN\tvillage\t2\txx-b01\n"
                    "b\tNOUN\ttown ; city\t2\txx-b02\n")
        en = sqlite3.connect(os.path.join(self.tmp, "DICT", "en.db"))
        en.executescript("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT); CREATE TABLE form (entry_id INTEGER, form TEXT,"
                         " note TEXT); INSERT INTO entry VALUES (1, 'use'), (2, 'city'); INSERT INTO form VALUES (1, 'used', 'past'),"
                         " (2, 'cities', 'plural');")
        en.commit()
        en.close()
        ledger.write_tsv(ledger.path("xx", "ledger.tsv"), ledger.LEDGER_COLS,
                         [dict(zip(("count", "rank", "head", "gaps", "band", "fate", "entry_head"), r)) for r in L])
        ledger.write_tsv(ledger.path("xx", "frontier.tsv"), ledger.FRONTIER_COLS,
                         [{"rank": 4, "head": "d", "gaps": 10, "source": "alignment"}, {"rank": 5, "head": "x y", "gaps": 8, "source": "expression"}])

    def tearDown(self):
        for k, v in self.env.items():
            os.environ.pop("PARSEH_WRITTEN_" + k) if v is None else os.environ.__setitem__("PARSEH_WRITTEN_" + k, v)
        for m in MODS:
            sys.modules.pop(m, None)
        sys.path.remove(TOOLS)
        shutil.rmtree(self.tmp)

    def figures(self):
        self.cov.keep("xx")
        for k in ("WORK", "DICT"):
            shutil.rmtree(os.path.join(self.tmp, k))        # from here on the state files alone
        return self.cov.figures("xx")

    def test_each_rule_says_what_it_left_out(self):
        x = self.figures()
        self.assertEqual(x["words_with_a_gap"], {"heads": 9, "gaps": 124})
        self.assertEqual({k: (v["heads"], v["gaps"]) for k, v in x["left_out"].items()},
                         {"fewer than 3 gaps": (1, 2), "gap share under 0.15": (1, 4), "a name": (1, 6), "grammar words": (1, 5),
                          "cleaning": (1, 7)})
        self.assertEqual((x["listed"], x["expressions"]), ({"heads": 5, "gaps": 108}, {"heads": 1, "gaps": 8}))

    def test_covered_is_by_the_newest_count(self):
        """a's gaps are the new count's 40, not the 99 it was ranked with; `old`, no gap any more, covers nothing"""
        x = self.figures()
        self.assertEqual(x["entries"], 3)
        self.assertEqual(x["covered"], {"gaps": 70, "per_1000_pairs": 35.0, "share_of_the_list": round(70 / 108, 4),
                                        "share_of_all": round(70 / 132, 4), "heads": 2})
        self.assertEqual(x["no_longer_a_gap"], {"heads": 1, "with_an_entry": 1})
        self.assertEqual((x["considered"], x["rank_reached"]), (4, 3))

    def test_explained_is_the_entrys_own_meaning_met(self):
        """a: "used" 25 of 40 by "to use"; b: "cities" and "the city" 24 of 30; the thrown c and the gone `old` nothing"""
        self.assertEqual(self.figures()["explained"]["gaps"], 49)

    def test_an_entry_the_look_up_made_needless_is_taken_out(self):
        """a's entry explained 25 gaps and now explains 2: out, its ledger row and the band's record say so.  b's still
        explains 24 and `old` was never seen to explain any: both stay.  Run twice, the files are the same"""
        with mock.patch.dict(sys.modules, coverage=self.cov):       # the file of this folder, not the package of that name
            import takeout
        F = self.led.frontier("xx")
        self.led.write_tsv(self.led.path("xx", "frontier.tsv"), self.led.FRONTIER_COLS, [dict(r, per1000="1") for r in F])
        self.cov.keys.load_english(os.path.join(self.tmp, "DICT", "en.db"))
        now = dict(self.english, a={"used": 2, "even so": 15})
        got = takeout.which("xx", self.english, now)
        self.assertEqual([(r["head"], a, b) for r, a, b in got], [("a", 25, 2)])
        # b's meanings, "town" and "city": one is in the dictionary before the mend, both after: out, its gaps or not
        lex = []
        for k, says in enumerate((["town"], ["town", "a city"])):
            lex.append(os.path.join(self.tmp, "lex%d.db" % k))
            c = sqlite3.connect(lex[-1])
            c.executescript("CREATE TABLE head (id INTEGER PRIMARY KEY, text TEXT, kind TEXT); CREATE TABLE sense (id INTEGER PRIMARY"
                            " KEY, head_id INTEGER, origin TEXT, definition TEXT); CREATE TABLE equivalent (sense_id INTEGER, text"
                            " TEXT); INSERT INTO head VALUES (1, 'b', 'word'); INSERT INTO sense VALUES (9, 1, 'own', 'town ; city');")
            c.executemany("INSERT INTO sense VALUES (?, 1, 'bilingual', ?)", list(enumerate(says)))
            c.commit()
            c.close()
        self.assertEqual([r["head"] for r, _a, _b in takeout.which("xx", self.english, self.english, lex)], ["b"])
        self.assertEqual(takeout.which("xx", self.english, self.english, lex[:1] * 2), [])
        import record
        for b in (1, 2):
            record.set_band("xx", {"band": b, "heads": 3 if b == 1 else 1, "kept": 1, "mended": 2 - b, "kept_share": 0.5})
        self.assertEqual(takeout.take_out("xx", {"a"}, "the look-up shows it"), 1)
        data = os.path.join(self.tmp, "DATA", "xx-en.written.tsv")
        with open(data, encoding="utf-8") as f:
            once = f.read()
        self.assertEqual([x.split("\t")[0] for x in once.splitlines()], ["head", "old", "b"])
        self.assertEqual([r["fate"] for r in self.led.ledger("xx")],
                         ["taken out: the look-up shows it", "mended", "thrown: adds nothing", "kept"])
        b1 = record.load("xx")["bands"][0]
        self.assertEqual((b1["kept"], b1["mended"], b1["kept_share"], b1["taken_out_since"]), (0, 1, 0.5, 1))
        self.assertEqual(takeout.which("xx", self.english, now), [])
        self.assertEqual(takeout.take_out("xx", {"a"}, "again"), 0)
        with open(data, encoding="utf-8") as f:
            self.assertEqual(f.read(), once)

    def test_an_entry_that_repeats_another_of_its_word_is_taken_out(self):
        """not released, and another row of the word as the page folds it, of its part of speech, has its every meaning"""
        with mock.patch.dict(sys.modules, coverage=self.cov):
            import takeout
        import record
        data = os.path.join(self.tmp, "DATA", "xx-en.written.tsv")
        released = os.path.join(self.tmp, "released.tsv")
        shutil.copyfile(data, released)                             # bands 1 and 2 are out already
        D, L = self.led.read_tsv(data), self.led.ledger("xx")
        new = [("d", 4, 3, "ab", "VERB", "to employ"),              # the released "a b" says it
               ("b", 5, 3, "b", "VERB", "town"),                    # another part of speech: stays
               ("e", 6, 3, "f", "NOUN", "fee"), ("f", 7, 3, "f", "NOUN", "fee ; charge"), ("b", 8, 4, "F", "NOUN", "Charge"),
               ("h", 9, 4, "f", "NOUN", "charge ; cost")]           # a meaning of its own: stays
        for head, rank, band, entry, pos, says in new:
            D.append({"head": entry, "pos": pos, "meanings": says, "rank": str(rank), "batch": "xx-b%02d" % band})
            L.append({"count": "xx-2", "rank": str(rank), "head": head, "gaps": "10", "band": str(band), "fate": "kept", "entry_head": entry})
        self.led.write_tsv(data, ["head", "pos", "meanings", "rank", "batch"], D)
        self.led.write_tsv(self.led.path("xx", "ledger.tsv"), self.led.LEDGER_COLS, L)
        F = self.led.frontier("xx")
        self.led.write_tsv(self.led.path("xx", "frontier.tsv"), self.led.FRONTIER_COLS, [dict(r, per1000="1") for r in F])
        for b, n, k in ((1, 3, 1), (2, 1, 1), (3, 4, 4), (4, 2, 2)):
            record.set_band("xx", {"band": b, "heads": n, "kept": k, "mended": int(b == 1), "kept_share": 0.5})
        got = takeout.repeats("xx", released)
        self.assertEqual(got, {("d", 3): "repeats xx-b01 a b", ("e", 3): "repeats xx-b03 f", ("b", 4): "repeats xx-b03 f"})
        self.assertEqual(takeout.take_out("xx", set(got), got), 3)
        self.assertEqual([(r["head"], r["rank"]) for r in self.led.read_tsv(data)],
                         [("a b", "1"), ("old", "2"), ("b", "2"), ("b", "5"), ("f", "7"), ("f", "9")])
        self.assertEqual([r["fate"] for r in self.led.ledger("xx")[4:]], ["taken out: repeats xx-b01 a b", "kept",
                         "taken out: repeats xx-b03 f", "kept", "taken out: repeats xx-b03 f", "kept"])
        self.assertEqual(takeout.repeats("xx", released), {})
        # the gaps of "d" are answered by the row that stays, so they are still covered
        self.cov.keys.load_english(os.path.join(self.tmp, "DICT", "en.db"))
        self.assertEqual(self.cov.explained("xx", dict(self.english, d={"used": 9}))["d"], 9)

    def test_a_count_that_takes_the_entries_as_known_is_measured_without_them(self):
        """its list gives b 6 gaps, what its entry does not say; the file counted by the dictionary alone its 30"""
        p = os.path.join(self.tmp, "WORK", "xx", "count-xx.json")
        with open(p, encoding="utf-8") as f:
            raw = json.load(f)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(dict(raw, cleaned=True), f)
        with self.assertRaises(SystemExit):
            self.cov.keep("xx")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(dict(raw, cleaned=True, by_dictionary=True), f)
        rows = self.led.ledger("xx")
        rows[3]["gaps"] = 6
        self.led.write_tsv(self.led.path("xx", "ledger.tsv"), self.led.LEDGER_COLS, rows)
        x = self.figures()
        self.assertEqual((x["covered"]["gaps"], x["explained"]["gaps"]), (70, 49))

    def test_a_head_asked_again_is_counted_once_with_both_its_entries(self):
        """a's second entry says "even so": its 15 gaps more are explained, its 40 covered as before"""
        self.led.write_tsv(self.led.path("xx", "ledger.tsv"), self.led.LEDGER_COLS, self.led.ledger("xx") + [
            {"count": "xx-2", "rank": 1, "head": "a", "gaps": 40, "band": 3, "fate": "kept", "entry_head": "a"}])
        with open(os.path.join(self.tmp, "DATA", "xx-en.written.tsv"), "a", encoding="utf-8") as f:
            f.write("a\tADV\teven so\t1\txx-b03\n")
        x = self.figures()
        self.assertEqual((x["covered"]["gaps"], x["covered"]["heads"], x["explained"]["gaps"]), (70, 2, 64))

    def test_an_entry_taken_in_after_the_figures_is_not_passed_over(self):
        self.cov.keep("xx")
        rows = self.led.ledger("xx")
        rows[2]["fate"] = "kept"
        self.led.write_tsv(self.led.path("xx", "ledger.tsv"), self.led.LEDGER_COLS, rows)
        with self.assertRaises(SystemExit):
            self.cov.figures("xx")

    def test_what_comes_next_is_at_its_own_kept_share(self):
        x = self.figures()
        self.assertEqual(len(x["ahead"]), 1, "the list ends within five bands: no second row says the same again")
        a = x["ahead"][0]
        self.assertEqual((a["heads"], a["through_rank"], a["entries"]), (2, 5, 2))      # 2 heads at 3 kept of 4
        self.assertEqual((a["adds"]["gaps"], a["covered_then"]["gaps"]), (14, 84))      # 0.75 x 18 = 13.5
        self.assertEqual(a["explained_then"]["gaps"], 58)                                # 49 x (1 + 13.5 / 70) = 58.45
        self.assertIn("5 bands more (2 heads, to rank 5): about 2 entries", self.cov.text(x))

    def test_a_newer_count_without_its_figures_says_nothing(self):
        self.cov.keep("xx")
        self.led.add_count("xx", dict(self.count, id="xx-3"))
        self.assertIsNone(self.cov.figures("xx"))


if __name__ == "__main__":
    unittest.main()
