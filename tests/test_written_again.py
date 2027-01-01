# SPDX-License-Identifier: GPL-3.0-or-later
"""A head asked ONCE more (tools/written/bands.py --again): which ones, what the writer and the checker are shown, and
that the old entry stays.  On a made-up language in a temporary folder."""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools", "written")
KEYS = ("STATE", "DATA", "WORK", "DICT", "CORPUS")
MODS = ("common", "ledger", "bands", "intake", "record")


class Again(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="written-again-")
        self.env = {k: os.environ.get("PARSEH_WRITTEN_" + k) for k in KEYS}
        self.was = {m: sys.modules.pop(m) for m in MODS if m in sys.modules}
        for k in KEYS:
            os.makedirs(os.path.join(self.tmp, k))
            os.environ["PARSEH_WRITTEN_" + k] = os.path.join(self.tmp, k)
        sys.path[:0] = [os.path.join(ROOT, "lib"), TOOLS]
        import bands
        import intake
        import ledger
        import record
        self.bands, self.intake, self.ledger, self.record = bands, intake, ledger, record
        bands.use("ja")
        bands.bilingual = lambda code, words: [{"word": words[0], "pos": "noun", "definition": "of the dictionary", "equivalents": ["it"]}]
        bands.owndbs, bands.RESOLVE_FROM = (lambda code: []), {"ja": 99}
        bands.more_sentences = lambda *a: []
        # poor: 2 of 60 explained; rich: 30 of 60; few: under 50 gaps; thrown: no entry; new: over the ruler, low: under
        gaps = {"poor": 60, "rich": 60, "few": 20, "thrown": 60, "new": 15, "low": 2}
        heads = [{"head": h, "gaps": g, "occ": 2 * g, "forms": [h], "source": "alignment", "rank": n,
                  "examples": [{"id": "tatoeba:pair:%d" % n, "text": "text " + h, "trans": "its English"}]}
                 for n, (h, g) in enumerate(gaps.items(), 1)]
        ledger.add_count("ja", {"id": "ja-1", "pairs": 100000, "heads": 6, "band_end_gaps": []})
        with open(os.path.join(bands.B, "count-ja-1.json"), "w", encoding="utf-8") as f:
            json.dump({"heads": heads}, f)
        fate = {"poor": "kept", "rich": "kept", "few": "mended", "thrown": "thrown: adds nothing"}
        ledger.set_band("ja", 1, [{"count": "ja-1", "rank": n, "head": h, "gaps": gaps[h], "occ": 0, "band": 1, "fate": f, "entry_head": h}
                                  for n, (h, f) in enumerate(fate.items(), 1)])
        ledger.write_tsv(ledger.path("ja", "frontier.tsv"), ledger.FRONTIER_COLS,
                         [{"rank": n, "head": h, "gaps": gaps[h], "occ": 0, "per1000": "%.4f" % (gaps[h] / 100.0), "source": "alignment",
                           "forms": h} for n, h in ((5, "new"), (6, "low"))])
        with open(os.path.join(self.tmp, "DATA", "ja-en.written.tsv"), "w", encoding="utf-8") as f:
            f.write("\t".join(bands.COLS) + "\n")
            for h in ("poor", "rich", "few"):
                x = dict.fromkeys(bands.COLS, "")
                x.update(head=h, kind="word", pos="NOUN", meanings="one thing ; another", when="sometimes", batch="ja-b01")
                f.write("\t".join(x[c] for c in bands.COLS) + "\n")
        self.figures("ja-1")

    def figures(self, count):
        with open(self.ledger.path("ja", "coverage.json"), "w", encoding="utf-8") as f:
            json.dump({"count": count, "considered_before": {"poor": 60, "rich": 60, "few": 20, "thrown": 60},
                       "explained": {"poor": 2, "rich": 30, "few": 0}}, f)

    def tearDown(self):
        for k, v in self.env.items():
            os.environ.pop("PARSEH_WRITTEN_" + k) if v is None else os.environ.__setitem__("PARSEH_WRITTEN_" + k, v)
        for m in MODS:
            sys.modules.pop(m, None)
        sys.modules.update(self.was)
        for p in (os.path.join(ROOT, "lib"), TOOLS):
            sys.path.remove(p)
        shutil.rmtree(self.tmp)

    def load(self, name):
        with open(os.path.join(self.bands.B, name), encoding="utf-8") as f:
            return json.load(f)

    def test_which_heads_and_what_they_are_shown(self):
        self.bands.write("ja", 2, ruler=True, more=True)
        items = self.load("ja-b02.w0.in.json")["items"]
        self.assertEqual([x["head"] for x in items], ["new", "poor"])          # not rich, few, thrown; not low: under the ruler
        self.assertEqual([d["definition"] for d in items[1]["dictionary"]], ["one thing ; another; sometimes", "of the dictionary"])
        self.assertEqual(items[1]["dictionary"][0]["equivalents"], ["one thing", "another"])
        self.assertEqual(len(items[0]["dictionary"]), 1)
        self.assertNotIn("again", items[1])                                    # the writer is not told

    def test_figures_of_an_older_count_choose_nothing(self):
        self.figures("ja-0")
        with self.assertRaises(SystemExit):
            self.bands.again("ja")

    def test_taken_in_the_old_entry_stays_and_it_is_not_asked_a_third_time(self):
        self.bands.write("ja", 2, ruler=True, more=True)
        entry = {"kind": "word", "pos": "NOUN", "when": "", "own_sense": "", "tag": "", "example": 0, "adds": "yes", "skip": ""}
        with open(os.path.join(self.bands.B, "ja-b02.w0.out.json"), "w", encoding="utf-8") as f:
            json.dump({"entries": [dict(entry, n=n, head=h, meanings=["more"], teach="more") for n, h in enumerate(("new", "poor"))]}, f)
        self.bands.check("ja", 2)
        shown = self.load("ja-b02.c0.in.json")["items"]
        self.assertIn("one thing ; another; sometimes", [d["definition"] for x in shown if x["met"] == "poor" for d in x["dictionary"]])
        with open(os.path.join(self.bands.B, "ja-b02.c0.out.json"), "w", encoding="utf-8") as f:
            json.dump({"verdicts": [{"k": x["k"], "id": x["id"], "right": "yes", "adds": "yes", "invented": "no", "example_holds": "yes",
                                     "verdict": "kept", "cause": "", "mend": {}} for x in shown]}, f)
        self.record.save("ja", self.record.load("ja") if os.path.exists(self.ledger.path("ja", "record.json")) else
                         {"rule": {"ruler_gaps_per_1000_pairs": 0.05}, "bands": [{"band": 1}]})
        self.intake.take_in("ja", 2, quiet=True)
        rows = self.ledger.read_tsv(os.path.join(self.tmp, "DATA", "ja-en.written.tsv"))
        self.assertEqual([(r["head"], r["meanings"], r["batch"]) for r in rows if r["head"] == "poor"],
                         [("poor", "one thing ; another", "ja-b01"), ("poor", "more", "ja-b02")])
        self.assertEqual([r["band"] for r in self.ledger.ledger("ja") if r["head"] == "poor"], ["1", "2"])
        self.assertEqual(self.record.load("ja")["bands"][-1]["asked_again"], ["poor"])
        self.assertEqual(self.bands.again("ja"), [])


if __name__ == "__main__":
    unittest.main()
