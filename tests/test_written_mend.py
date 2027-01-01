# SPDX-License-Identifier: GPL-3.0-or-later
"""A row already kept is mended by a checker's verdict (tools/written/mend.py), never by hand: what the checker is shown,
what changes and what does not.  On a made-up language in a temporary folder."""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools", "written")
KEYS = ("STATE", "DATA", "WORK", "DICT", "CORPUS")
MODS = ("common", "ledger", "bands", "mend", "record")
COLS = ["head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach", "example", "rank", "batch"]
SAID = [{"id": "tatoeba:pair:%d" % n, "text": "text %d" % n, "trans": "English %d" % n} for n in range(2)]


class Mend(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="written-mend-")
        self.addCleanup(shutil.rmtree, self.tmp)
        env = {k: os.environ.get("PARSEH_WRITTEN_" + k) for k in KEYS}
        was = {m: sys.modules.pop(m) for m in MODS if m in sys.modules}
        for k in KEYS:
            os.makedirs(os.path.join(self.tmp, k))
            os.environ["PARSEH_WRITTEN_" + k] = os.path.join(self.tmp, k)
        sys.path[:0] = [os.path.join(ROOT, "lib"), TOOLS]

        def back():
            for k, v in env.items():
                os.environ.pop("PARSEH_WRITTEN_" + k) if v is None else os.environ.__setitem__("PARSEH_WRITTEN_" + k, v)
            for m in MODS:
                sys.modules.pop(m, None)
            sys.modules.update(was)
            for p in (os.path.join(ROOT, "lib"), TOOLS):
                sys.path.remove(p)
        self.addCleanup(back)
        import common
        import ledger
        import mend
        import record
        self.ledger, self.mend, self.record, self.work = ledger, mend, record, common.work("ja")
        os.makedirs(self.work, exist_ok=True)
        rows = []
        for n, h in enumerate(("long ago", "other"), 1):
            rows.append(dict(dict.fromkeys(COLS, ""), head=h, kind="word", pos="ADV", meanings="formerly ; used to", teach="used to", rank=n, batch="ja-b01",
                             proof=json.dumps({"ref": "r", "check": "kept", "checker": "the first"}), example=json.dumps(SAID[1])))
        ledger.write_tsv(self.data(), COLS, rows)
        ledger.set_band("ja", 1, [{"count": "c", "rank": n, "head": h, "gaps": 9, "occ": 9, "band": 1, "fate": "kept", "entry_head": h}
                                  for n, h in enumerate(("long ago", "other"), 1)])
        record.save("ja", {"rule": {"ruler_gaps_per_1000_pairs": 0.05}, "bands": [{"band": 1, "heads": 2, "kept": 2, "mended": 0}]})
        with open(os.path.join(self.work, "ja-b01.c0.in.json"), "w", encoding="utf-8") as f:
            json.dump({"items": [{"id": "i%d" % n, "met": h, "forms": [h], "sentences": SAID, "dictionary": [], "own_dictionary": [], "entry": {}, "k": n}
                                 for n, h in enumerate(("other", "long ago"), 7)]}, f)
        mend.ask("ja", 1, "THE FAULT.", ["long ago"])

    def data(self):
        return os.path.join(self.tmp, "DATA", "ja-en.written.tsv")

    def answer(self, **v):
        with open(os.path.join(self.work, "ja-mend.out.json"), "w", encoding="utf-8") as f:
            json.dump({"verdicts": [dict({"k": 1, "id": "i8", "verdict": "mended", "cause": ""}, **v)]}, f)

    def test_the_checker_is_shown_the_row_as_it_is(self):
        with open(os.path.join(self.work, "ja-mend.in.json"), encoding="utf-8") as f:
            items = json.load(f)["items"]
        self.assertEqual([(x["met"], x["k"], x["entry"]["meanings"], x["entry"]["teach"], x["entry"]["example"]) for x in items],
                         [("long ago", 1, ["formerly", "used to"], "used to", 1)])
        with open(os.path.join(self.work, "ja-mend.txt"), encoding="utf-8") as f:
            self.assertIn("THE FAULT.", f.read())
        with self.assertRaises(SystemExit):
            self.mend.ask("ja", 1, "x", ["nobody"])

    def test_a_mend_changes_its_row_alone_and_twice_is_once(self):
        other = self.ledger.read_tsv(self.data())[1]
        self.answer(mend={"meanings": ["formerly", "long ago"]})
        self.assertEqual(self.mend.take("ja"), ["long ago"])
        row, left = self.ledger.read_tsv(self.data())
        self.assertEqual((row["meanings"], row["teach"], json.loads(row["example"])), ("formerly ; long ago", "formerly", SAID[1]))
        self.assertEqual([row[k] for k in ("head", "kind", "pos", "batch", "rank")], ["long ago", "word", "ADV", "ja-b01", "1"])        # its id
        proof = json.loads(row["proof"])
        self.assertEqual((proof["check"], proof["checker"], proof["mended_since"]["fault"]), ("mended", "the first", "THE FAULT."))
        self.assertEqual(left, other)
        self.assertEqual([r["fate"] for r in self.ledger.ledger("ja")], ["mended", "kept"])
        b = self.record.load("ja")["bands"][0]
        self.assertEqual((b["kept"], b["mended"], b["mended_since"]), (1, 1, ["long ago"]))
        with open(self.data(), encoding="utf-8") as f:
            once = f.read()
        self.mend.take("ja")
        with open(self.data(), encoding="utf-8") as f:
            self.assertEqual(f.read(), once)

    def test_no_other_verdict_touches_the_data_and_the_id_cannot_move(self):
        with open(self.data(), encoding="utf-8") as f:
            was = f.read()
        for v in ({"verdict": "kept"}, {"verdict": "thrown", "cause": "adds nothing"}, {"id": "another"}):
            self.answer(**v)
            self.assertEqual(self.mend.take("ja"), [])
        for m in ({"head": "ago"}, {"pos": "NOUN"}, {"meanings": []}):
            self.answer(mend=m)
            with self.assertRaises(SystemExit):
                self.mend.take("ja")
        with open(self.data(), encoding="utf-8") as f:
            self.assertEqual(f.read(), was)

    def test_a_published_row_loses_only_the_meaning_its_verdict_faults(self):
        with open(self.data(), encoding="utf-8") as f:
            was = f.read()
        free = {"verdict": "thrown", "cause": "too free", "right": "partly"}
        here = []
        self.mend.published = lambda code, row: here.append((code, row["head"])) or True
        for v, o in ((dict(free, cause="adds nothing"), "used to"), (dict(free, right="no"), "used to"), (dict(free, verdict="kept"), "used to"),
                     (free, "never said")):
            self.answer(**v)
            with self.assertRaises(SystemExit):
                self.mend.take("ja", ["long ago=" + o])
        self.answer(**free)
        self.assertEqual(self.mend.take("ja"), [], "nobody named the meaning")
        self.mend.published = lambda code, row: False
        with self.assertRaises(SystemExit):
            self.mend.take("ja", ["long ago=used to"])
        with open(self.data(), encoding="utf-8") as f:
            self.assertEqual(f.read(), was)
        self.mend.published = lambda code, row: here.append((code, row["head"])) or True
        with open(os.path.join(self.work, "ja-mend.in.json"), encoding="utf-8") as f:
            asked = json.load(f)
        asked["items"][0]["entry"]["when"] = "with a habit: used to"
        with open(os.path.join(self.work, "ja-mend.in.json"), "w", encoding="utf-8") as f:
            json.dump(asked, f)
        self.assertEqual(self.mend.take("ja", ["long ago=used to"]), ["long ago"])
        self.assertIn(("ja", "long ago"), here)
        row, left = self.ledger.read_tsv(self.data())
        self.assertEqual((row["meanings"], row["teach"], row["when"], json.loads(row["example"])), ("formerly", "formerly", "", SAID[1]))
        self.assertEqual([row[k] for k in ("head", "kind", "pos", "batch", "rank")], ["long ago", "word", "ADV", "ja-b01", "1"])        # its id
        self.assertEqual(left["meanings"], "formerly ; used to")
        gone = {"verdict": "thrown: too free", "taken_out": "used to"}
        self.assertLessEqual(gone.items(), json.loads(row["proof"])["mended_since"].items())
        self.assertEqual(self.record.load("ja")["bands"][0]["taken_out"], {"long ago": gone})

    def test_published_is_what_the_last_release_held(self):
        with open(os.path.join(ROOT, "data", "written", "tr-en.written.tsv"), encoding="utf-8") as f:
            cols, first = f.readline().rstrip("\n").split("\t"), f.readline().rstrip("\n").split("\t")
        row, seen = dict(zip(cols, first)), []

        class Git:
            def __init__(self, a, **_):
                seen.append(a[3])
                self.stdout = "a9.9.9\n" if a[3] == "describe" else "\t".join(cols) + "\n" + "\t".join(first) + "\n"
        real, self.mend.subprocess.run = self.mend.subprocess.run, Git
        self.addCleanup(setattr, self.mend.subprocess, "run", real)
        self.assertTrue(self.mend.published("tr", row))
        self.assertFalse(self.mend.published("tr", dict(row, batch="tr-b99")))
        self.assertEqual(seen, ["describe", "show"] * 2)


if __name__ == "__main__":
    unittest.main()
