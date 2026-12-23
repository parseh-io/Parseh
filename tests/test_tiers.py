# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TIERS (a0.8.7, the tests reworked, section 4 and P3; tests/tiers.py, tests/tiers_table.py).

A module says its tier by a constant (PARSEH_TIER, PARSEH_PARTS), read from its text without importing it; a class
or a test says its own by the decorator `tiers.tier(...)`.  Where a module says nothing yet, the table beside the
runner (tests/tiers_table.py, stage 1's first tagging from the audit's inventory) says it; else "full".
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import tiers  # noqa: E402
import tiers_table  # noqa: E402


class Names(unittest.TestCase):
    def test_the_five_tiers_in_their_order(self):
        self.assertEqual(tiers.TIERS, ("lint", "gate", "full", "installed", "timing"))

    def test_full_holds_the_gate_and_the_others_only_themselves(self):
        self.assertEqual(tiers.runs("full"), {"gate", "full"})
        self.assertEqual(tiers.runs("gate"), {"gate"})
        self.assertEqual(tiers.runs("installed"), {"installed"})
        self.assertEqual(tiers.runs("timing"), {"timing"})
        self.assertEqual(tiers.runs("release"), {"gate", "full", "installed", "timing"})
        with self.assertRaises(ValueError):
            tiers.runs("smoke")


class Marker(unittest.TestCase):
    def test_the_decorator_marks_and_refuses_an_unknown_tier(self):
        @tiers.tier("installed", "dict:fa", "analysis:fa")
        class C(unittest.TestCase):
            def test_x(self):
                pass

            @tiers.tier("timing")
            def test_y(self):
                pass
        self.assertEqual(tiers.of_test(C("test_x")), ("installed", ("dict:fa", "analysis:fa")))
        self.assertEqual(tiers.of_test(C("test_y")), ("timing", ()))
        with self.assertRaises(ValueError):
            tiers.tier("quick")

    def test_a_test_with_no_mark_takes_its_module_s(self):
        class D(unittest.TestCase):
            def test_z(self):
                pass
        self.assertEqual(tiers.of_test(D("test_z"), default=("gate", ())), ("gate", ()))

    def test_a_module_s_constant_is_read_without_importing_it(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test_marked.py"
            p.write_text('PARSEH_TIER = "installed"\nPARSEH_PARTS = ("dict:fa",)\n'
                         'raise SystemExit("imported!")\n', encoding="utf-8")
            self.assertEqual(tiers.of_module(p), ("installed", ("dict:fa",), "marker"))

    def test_a_module_with_no_constant_takes_the_table_and_then_full(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test_nothing_said.py"
            p.write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(tiers.of_module(p, table={}), ("full", (), "default"))
            self.assertEqual(tiers.of_module(p, table={"test_nothing_said.py": ("gate", "pure")}),
                             ("gate", (), "table"))

    def test_a_wrong_constant_is_an_error_not_a_default(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test_wrong.py"
            p.write_text('PARSEH_TIER = "fast"\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                tiers.of_module(p)


class Table(unittest.TestCase):
    def test_every_entry_is_a_tier_with_a_reason(self):
        for name, (tier, why) in tiers_table.TABLE.items():
            self.assertIn(tier, tiers.TIERS, name)
            self.assertTrue(why.strip(), name)
            self.assertTrue(name.startswith("test_") and name.endswith(".py"), name)

    def test_it_covers_the_modules_of_its_day(self):
        # the audit's 283 modules of main 61640ed0; a module made since is "full" until it says otherwise
        self.assertGreaterEqual(len(tiers_table.TABLE), 283)
        here = {p.name for p in HERE.glob("test_*.py")}
        gone = sorted(set(tiers_table.TABLE) - here)
        self.assertEqual(gone, [], "the table names modules that are no longer here")

    def test_the_gate_holds_no_module_that_starts_a_process_or_sleeps(self):
        for name, (tier, why) in tiers_table.TABLE.items():
            if tier != "gate":
                continue
            text = (HERE / name).read_text(encoding="utf-8")
            for word in ("subprocess.", "time.sleep(", "serve_forever", "import serve\n"):
                self.assertNotIn(word, text, "%s is in the gate and has %r" % (name, word))

    def test_the_known_red_is_named_in_its_tier(self):
        tier, why = tiers_table.TABLE["test_sync_one_record.py"]
        self.assertEqual(tier, "full")
        self.assertIn("known red", why)


if __name__ == "__main__":
    unittest.main()
