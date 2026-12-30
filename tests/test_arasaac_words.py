#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ARASAAC as the Words door needs it (a0.8.0): the API's categories kept (`c`), an install
fetched before gaining them from an update without a picture fetched again, and
getarasaac.get_pictures -- the pictures of a list of pictograms only, the mode a device uses for
its practice pack's words.

    python3 -m unittest tests.test_arasaac_words

Against tests/arasaac_fake.py on 127.0.0.1, as tests/test_getarasaac.py runs; nothing reaches a
network.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
from test_getarasaac import Tree, ga, settle_tasks      # noqa: E402


def pictures_asked(fake):
    return sorted(int(p.split("/")[2]) for _m, p, _h in fake.requests if p.startswith("/pictograms/"))


class Categories(Tree):
    n = 6

    def test_categories_are_kept_and_read(self):
        ids = sorted(self.world.dates)
        self.world.categories[ids[0]] = ["food", "basic needs", "food", 7]
        self.build(("en",), 300)
        self.assertEqual(ga.categories(ids[0]), ["food", "basic needs"], "once each, text only")
        self.assertEqual(ga.categories(ids[1]), ["a category"])
        self.assertEqual(ga.categories(424242), [])
        self.assertEqual(set(ga.categories()), set(ids))

    def test_an_install_fetched_before_gains_them_from_an_update_with_no_picture_again(self):
        self.build(("en",), 300)
        # as a0.7 wrote it: no `c` in any record
        doc = json.loads((self.dir / "pictograms.json").read_text())
        for rec in doc["pictograms"].values():
            rec.pop("c", None)
        (self.dir / "pictograms.json").write_text(json.dumps(doc))
        ga._FACTS.clear()
        self.assertEqual(ga.categories(), {})
        self.fake.requests.clear()
        self.build(("en",), 300, update=True)
        self.assertEqual(pictures_asked(self.fake), [], "the lists only")
        self.assertEqual(len(ga.categories()), self.n)
        self.assertEqual(ga.status()["state"], "installed")


class SomeOnly(Tree):
    n = 12

    def test_only_those_pictures_records_and_words(self):
        ids = sorted(self.world.dates)
        want = ids[2:5]
        self.assertEqual(ga.get_pictures(want + [424242], ("en", "fr"), say=self.say), 3,
                         "an id ARASAAC has not is skipped")
        self.assertEqual(self.files(), want)
        self.assertEqual(self.fake.count(r"/all/"), 0, "no whole list")
        self.assertEqual(pictures_asked(self.fake), want)
        self.assertEqual(sorted(ga.facts()), want)
        self.assertEqual(sorted(ga.words("fr")), want)
        self.assertEqual(ga.words("en")[want[0]][0]["k"], "en-word-%d" % want[0])
        self.assertEqual(ga.categories(want[0]), ["a category"])
        st = ga.status()
        self.assertEqual((st["state"], st["subset"], sorted(st["partial"])), ("partial", True, ["en", "fr"]))
        self.assertFalse(ga.installed(), "some pictures are not the pictograms installed")
        self.assertTrue((self.dir / "LICENSE-ARASAAC.txt").is_file(), "the credit travels with them")

    def test_asked_again_nothing_is_fetched_twice(self):
        ids = sorted(self.world.dates)
        ga.get_pictures(ids[:3], say=self.say)
        self.fake.requests.clear()
        ga.get_pictures(ids[:4], say=self.say)
        self.assertEqual([p for _m, p, _h in self.fake.requests],
                         ["/v1/pictograms/en/%d" % ids[3], "/pictograms/%d/%d_300.png" % (ids[3], ids[3])])

    def test_an_update_asks_its_own_records_and_only_its_pictures(self):
        ids = sorted(self.world.dates)
        ga.get_pictures(ids[:3], say=self.say)
        self.world.touch(ids[1], picture=True)
        self.fake.requests.clear()
        self.build(("en",), 300, update=True)
        self.assertEqual(self.fake.count(r"/all/"), 0)
        self.assertEqual(self.fake.count(r"^/v1/pictograms/en/\d+$"), 3)
        asked = [(p, h) for _m, p, h in self.fake.requests if p.startswith("/pictograms/")]
        self.assertEqual([p for p, _h in asked], ["/pictograms/%d/%d_300.png" % (ids[1], ids[1])])
        self.assertIn("If-Modified-Since", asked[0][1])
        self.assertEqual(self.files(), ids[:3])
        self.assertTrue(ga.status()["subset"])

    def test_a_get_of_the_language_makes_it_whole(self):
        ids = sorted(self.world.dates)
        ga.get_pictures(ids[:3], say=self.say)
        self.assertEqual(ga.plan(("en",))["words"].keys(), {"en"}, "a partial list is still to come")
        self.build(("en",), 300)
        self.assertEqual(self.fake.count(r"/all/en"), 1)
        self.assertEqual(self.files(), ids)
        st = ga.status()
        self.assertEqual((st["state"], st["subset"], st["partial"]), ("installed", False, []))
        self.assertEqual(sorted(ga.words("en")), ids)

    def test_a_whole_install_fetches_no_record(self):
        ids = sorted(self.world.dates)
        self.build(("en",), 300)
        os.unlink(self.dir / "pictograms" / ("%d.png" % ids[0]))
        self.fake.requests.clear()
        ga.get_pictures(ids[:2], say=self.say)
        self.assertEqual([p for _m, p, _h in self.fake.requests], ["/pictograms/%d/%d_300.png" % (ids[0], ids[0])])
        st = ga.status()
        self.assertEqual((st["state"], st["subset"]), ("installed", False))

    def test_a_job_for_some_pictures(self):
        ids = sorted(self.world.dates)
        answer, code = ga.start(["en"], 300, ids=ids[:2])
        self.assertEqual((answer, code), ({"ok": True}, 200))
        settle_tasks()
        self.assertFalse(ga.running())
        self.assertEqual(self.files(), ids[:2])
        self.assertEqual(ga.start(["en"], 300, ids=["x"])[1], 400)


class Reader(Tree):
    n = 6

    def test_a_word_names_its_pictures(self):
        import arasaacsearch
        arasaacsearch.forget()
        ids = sorted(self.world.dates)
        self.world.add(ids[0] + 1, en=[{"keyword": "Cane", "type": 2, "plural": "canes"}])
        self.world.add(ids[0] + 2, en=[{"keyword": "cane", "type": 2}])
        self.build(("en",), 300)
        try:
            self.assertEqual(arasaacsearch.named("en", "cane"), [ids[0] + 1, ids[0] + 2])
            self.assertEqual(arasaacsearch.named("en", "CANES"), [ids[0] + 1])
            self.assertEqual(arasaacsearch.named("en", "nothing"), [])
            self.assertEqual(arasaacsearch.named("fr", "cane"), [], "a language not here")
            self.assertEqual(arasaacsearch.categories(ids[0]), ["a category"])
        finally:
            arasaacsearch.forget()


if __name__ == "__main__":
    unittest.main()
