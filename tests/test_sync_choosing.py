# SPDX-License-Identifier: GPL-3.0-or-later
"""Choosing what a device holds (a0.8.1, workstream 2; docs/sync.md "Choosing what a device holds").

    ~/.cache/parseh-tests-tmp/suite-run.sh python3 -m unittest tests.test_sync_choosing

Two installs in one process (tests/syncfake.py): C, a computer with a library of thirty-odd things in three
languages, and D, a device that only calls and holds little.  D is set to "only what I choose" (or asked at
pairing), takes one thing, a rule, leaves things on C -- and C never hears of any of it as a change or a deletion,
and nothing ever calls D.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from syncfake import World      # noqa: E402
import decks                    # noqa: E402
import syncexchange as X        # noqa: E402
import syncheavy as H           # noqa: E402
import syncid                   # noqa: E402
import synclog                  # noqa: E402

SND = bytes(range(256)) * 40                                   # 10240 bytes: a narration
FILM = b"\x00film" * 3000                                      # 15000 bytes


def put_book(inst, lang, slug, snd=True, title=None):
    base = "books/%s/%s/" % (lang, slug)
    inst.w(base + "book.json", json.dumps({"title": title or slug, "language": lang, "main": "main.tex"}))
    inst.w(base + "main.tex", "\\chapter{One}\nHello %s.\n" % slug)
    if snd:
        inst.w(base + "audio/ch1.mp3", SND + slug.encode())
    return "book:%s/%s" % (lang, slug)


def put_video(inst, lang, vid):
    base = "youtube/videos/%s/%s/" % (lang, vid)
    inst.w(base + "video.json", json.dumps({"id": vid, "title": vid}))
    inst.w(base + "annotations.json", json.dumps({"lines": ["one"]}))
    inst.w(base + "media.mp4", FILM + vid.encode())
    return "video:%s/%s" % (lang, vid)


def put_doc(inst, lang, did):
    base = "markdown/library/%s/%s/" % (lang, did)
    inst.w(base + "source.md", "---\ntitle: %s\nlang: en\n---\n\nText.\n" % did)
    inst.w(base + "meta.json", json.dumps({"id": did, "title": did}))
    return "doc:%s/%s" % (lang, did)


class _Base(unittest.TestCase):
    def setUp(self):
        self.w = World("C", "D").__enter__()
        self.C, self.D = self.w.C, self.w.D
        for inst in (self.C, self.D):
            with self.w.on(inst):
                syncid.set_name("Desk computer" if inst is self.C else "Phone")
        self.w.device(self.D, calls_only=True, holds_little=True)
        self._was = H.INLINE
        H.INLINE = True

    def tearDown(self):
        H.INLINE = self._was
        calls = list(self.w.to_calls_only)
        self.w.__exit__(None, None, None)
        self.assertEqual(calls, [], "something called the device that only calls")

    def on(self, inst, fn, *a, **kw):
        with self.w.on(inst):
            return fn(*a, **kw)

    def dsync(self):
        got = self.on(self.D, X.sync_with, self.C.id)
        self.assertTrue(got.get("complete"), got)
        return got

    def row(self, inst, uid):
        with self.w.on(inst):
            synclog.flush()
            synclog.scan()
            return synclog.get(uid)

    def has(self, inst, rel):
        return os.path.exists(inst.p(rel))

    def library(self):
        """Thirty-three things on C: 12 books, 9 videos, 9 documents, 3 decks, in Persian, Italian and English."""
        out = []
        for lang in ("persian", "italian", "english"):
            for i in range(4):
                out.append(put_book(self.C, lang, "b%d" % i, snd=i % 2 == 0))
            for i in range(3):
                out.append(put_video(self.C, lang, "v%d-%s" % (i, lang)))
                out.append(put_doc(self.C, lang, "d%d" % i))
            with self.w.on(self.C):
                d = decks.create_deck("Deck " + lang, {"persian": "fa", "italian": "it", "english": "en"}[lang])
                decks.add_item(d["folder"], d["slug"], ":::exercise flashcard\nfront: [w]{tl}\nback: m\n:::")
            out.append("deck:%s/%s" % (d["folder"], d["slug"]))
        return out

    def shelf_things(self, inst):
        """Every whole thing on `inst`'s shelves now."""
        with self.w.on(inst):
            synclog.flush()
            synclog.scan()
            return sorted(X.present_owners() & {r["unit"] for r in synclog.rows(deleted=False)
                                                if r["kind"] in ("book", "video", "doc", "deck")})


class Choosing(_Base):
    def test_01_only_what_i_choose_holds_nothing_after_the_first_sync(self):
        things = self.library()
        self.C.w("config/prefs.json", json.dumps({"settings": {"bk_rate": {"v": 1.25, "at": 5}}}))
        self.on(self.D, X.set_holding, mode="chosen")
        self.dsync()
        self.assertEqual(self.shelf_things(self.D), [], "a thing of the library came by itself")
        with self.w.on(self.D):
            on_c = {e["unit"]: e for e in X.elsewhere() if e["unit"] == e["owner"]}
        self.assertEqual(sorted(on_c), sorted(things), "every thing is shown as on the computer")
        sized = [u for u, e in on_c.items() if (e["about"][self.C.id] or {}).get("light")]
        self.assertEqual(sorted(sized), sorted(things), "each with its size")
        self.assertEqual(self.on(self.D, synclog.get, "setting:bk_rate") is not None, True,
                         "the small things sync whatever is chosen")

    def test_02_asked_at_pairing_takes_nothing_until_answered(self):
        self.library()
        self.assertTrue(self.on(self.D, X.ask_at_pairing, self.C.id))
        self.assertFalse(self.on(self.C, X.ask_at_pairing, self.D.id), "a computer is never asked")
        self.assertEqual(self.on(self.D, X.holding)["mode"], "ask")
        self.dsync()
        self.assertEqual(self.shelf_things(self.D), [])
        self.on(self.D, X.set_holding, mode="all")
        self.dsync()
        self.assertEqual(len(self.shelf_things(self.D)), 33, "Everything: the whole library comes")

    def test_03_one_book_taken_light_and_its_progress_reaches_the_computer(self):
        self.library()
        self.on(self.D, X.set_holding, mode="chosen")
        self.dsync()
        got = self.on(self.D, X.fetch, "book:persian/b0", self.C.id)
        self.assertEqual(sorted(got["taken"]), ["book:persian/b0"])
        self.assertTrue(self.has(self.D, "books/persian/b0/main.tex"))
        self.assertFalse(self.has(self.D, "books/persian/b0/audio/ch1.mp3"), "a device takes it light")
        self.dsync()
        self.assertEqual(self.shelf_things(self.D), ["book:persian/b0"], "taken: held from then on, and alone")
        # a deck taken, studied on the device: its progress reaches the computer; another deck's does not come
        deck = [u for u in self.on(self.C, lambda: [r["unit"] for r in synclog.rows(deleted=False)])
                if u.startswith("deck:")]
        with self.w.on(self.C):
            folder, slug = deck[0][5:].split("/")
            item = sorted(os.listdir(self.C.p("exercises/%s/%s/items" % (folder, slug))))[0][:-5]
            self.C.w("exercises/%s/%s/schedule/%s.json" % (folder, slug, item), json.dumps({"state": {"due": 1}}))
        self.dsync()
        self.assertFalse(self.has(self.D, "exercises/%s/%s" % (folder, slug)), "a deck's progress goes with its deck")
        self.on(self.D, X.fetch, deck[0], self.C.id)
        self.assertTrue(self.has(self.D, "exercises/%s/%s/schedule/%s.json" % (folder, slug, item)),
                        "and comes with it")
        self.D.w("exercises/%s/%s/schedule/%s.json" % (folder, slug, item),
                 json.dumps({"state": {"due": 9}, "history": [{"at": 99}]}))
        self.dsync()
        self.assertIn(b'"due": 9', self.C.read("exercises/%s/%s/schedule/%s.json" % (folder, slug, item)))

    def test_04_all_persian_books_a_later_one_comes_an_italian_one_is_announced(self):
        self.library()
        self.on(self.D, X.set_holding, mode="chosen", rules=[{"lang": "persian", "kind": "book"}])
        self.dsync()
        self.on(self.D, X.mark_seen)
        self.assertEqual(self.shelf_things(self.D), ["book:persian/b%d" % i for i in range(4)])
        put_book(self.C, "persian", "later")
        put_book(self.C, "italian", "nuovo")
        self.dsync()
        self.assertIn("book:persian/later", self.shelf_things(self.D), "a later Persian book comes by the rule")
        self.assertNotIn("book:italian/nuovo", self.shelf_things(self.D))
        new = self.on(self.D, X.new_on_partners)
        self.assertEqual([e["unit"] for e in new], ["book:italian/nuovo"], "one new thing on the computer, said")
        self.on(self.D, X.mark_seen)
        self.assertEqual(self.on(self.D, X.new_on_partners), [])

    def test_05_left_on_the_computer_stays_there_unchanged(self):
        self.library()
        self.on(self.D, X.set_holding, mode="chosen", rules=[{"lang": "persian", "kind": "book"}])
        self.dsync()
        before = self.row(self.C, "book:persian/b1")
        got = self.on(self.D, X.remove_here, "book:persian/b1")
        self.assertTrue(got["ok"], got)
        for _ in range(2):
            self.dsync()                                     # a pull and a send: both directions
        self.assertFalse(self.has(self.D, "books/persian/b1"), "left: it does not come back by its rule")
        after = self.row(self.C, "book:persian/b1")
        self.assertEqual((before["hash"], before["vv"], before["deleted"]), (after["hash"], after["vv"], after["deleted"]))
        self.C.w("books/persian/b1/main.tex", "\\chapter{One}\nChanged on the computer.\n")
        self.dsync()
        self.dsync()
        self.assertFalse(self.has(self.D, "books/persian/b1"), "edited on the computer, it is not sent to the device")
        self.assertEqual(self.on(self.D, X.holding)["units"], {"book:persian/b1": "leave"})

    def test_06_a_rule_unticked_or_a_language_left_out_freezes_nothing(self):
        """The fault of a0.8.0 (lane B's 2.1): a language left out after its things arrived froze them."""
        put_book(self.C, "italian", "b1")
        self.dsync()                                          # everything, as a0.8.0 did
        self.on(self.D, X.set_holding, languages=["italian"])
        self.C.w("books/italian/b1/main.tex", "\\chapter{One}\nEdited on the computer.\n")
        put_book(self.C, "italian", "b2")
        self.dsync()
        self.assertIn(b"Edited on the computer", self.D.read("books/italian/b1/main.tex"),
                      "a thing on the device is kept up to date whatever is left out")
        self.assertFalse(self.has(self.D, "books/italian/b2"), "a new one of that language does not come")
        # the same with a rule unticked in "only what I choose"
        self.on(self.D, X.set_holding, mode="chosen", rules=[], languages=[])
        self.C.w("books/italian/b1/main.tex", "\\chapter{One}\nAgain.\n")
        self.dsync()
        self.assertIn(b"Again", self.D.read("books/italian/b1/main.tex"))

    def test_07_made_on_the_device_cannot_be_left(self):
        put_book(self.D, "persian", "mine")
        got = self.on(self.D, X.remove_here, "book:persian/mine")
        self.assertFalse(got["ok"])
        self.assertEqual(got["reason"], "only-copy")
        self.assertIn("only copy", got["why"])
        self.assertTrue(self.has(self.D, "books/persian/mine/book.json"))

    def test_08_format_one_is_read(self):
        os.makedirs(self.D.p("config/sync"), exist_ok=True)
        with self.w.on(self.D):
            path = X._holding_path()
        with open(path, "w") as fh:
            json.dump({"leave_out": {"languages": ["turkish"], "units": ["book:persian/b1"]},
                       "light": {"kinds": {"book": False}, "units": {}}}, fh)
        h = self.on(self.D, X.holding)
        self.assertEqual((h["mode"], h["languages"], h["units"]), ("all", ["turkish"], {"book:persian/b1": "leave"}))
        self.assertEqual(h["leave_out"], {"languages": ["turkish"], "units": ["book:persian/b1"]})
        self.assertFalse(h["light"]["kinds"]["book"])
        self.assertFalse(self.on(self.D, X.holds, "book:persian/b1"))
        self.assertFalse(self.on(self.D, X.holds, "book:turkish/x"))
        self.assertTrue(self.on(self.D, X.holds, "book:persian/b2"))

    def test_09_also_on_the_device_from_the_computer(self):
        things = self.library()
        self.on(self.D, X.set_holding, mode="chosen")
        self.dsync()
        self.on(self.C, X.wish, self.D.id, ["video:italian/v1-italian"])
        self.dsync()
        self.assertEqual(self.shelf_things(self.D), ["video:italian/v1-italian"], "taken at the device's next sync")
        self.assertEqual(self.on(self.C, X.wishes, self.D.id), [], "the wish is spent once the device holds it")
        said = self.on(self.C, X.device_holds, self.D.id)
        self.assertEqual((said["n"], said["owners"], said["mode"]), (1, ["video:italian/v1-italian"], "chosen"))
        self.assertGreater(len(things), 30)

    def test_10_what_the_device_says_it_holds_adds_up(self):
        self.library()
        self.on(self.D, X.set_holding, mode="chosen", rules=[{"lang": "*", "kind": "deck"}])
        self.dsync()
        said = self.on(self.D, X.holding_summary)
        total = 0
        for top in ("exercises",):
            for dp, _dn, fn in os.walk(self.D.p(top)):
                total += sum(os.path.getsize(os.path.join(dp, f)) for f in fn if not f.startswith("."))
        self.assertEqual(said["n"], 3)
        self.assertEqual(said["bytes"], total)


if __name__ == "__main__":
    unittest.main()
