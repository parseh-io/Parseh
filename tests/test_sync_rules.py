# SPDX-License-Identifier: GPL-3.0-or-later
"""The rules of sync (lib/syncrules.py, lane C; docs/sync.md).

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_rules.py

Two temporary installs (tests/syncfake.py) in one process, written through the
real modules, synced through the real exchange with the rules installed:

  * never asked: a personal setting and a reading place (the most recent wins),
    an exercise's progress (the newest latest answer wins, different exercises
    combine), the Anki store's seen.json (the union), a clip edited on both;
  * a document changed on both -> never asked (a0.8.0): the newest change wins,
    whichever computer pulls first; the older version kept for a day and as a
    diff file where it was replaced, with one line of "settled by sync";
  * a deletion of a unit untouched since goes everywhere, unasked; a deletion
    against an edit: the edit wins and the whole thing comes back (a deck
    deleted on one computer while studied on the other: whole, one line);
  * an older partner's questions are heard and ignored; stored ones dropped;
  * another version offered as an editor opens, and taken;
  * make this computer identical: the summary, then the run; the partner unchanged;
  * out of date: a build made before its source came through sync, cleared by
    a newer build; kept() / put_back(), diffs() / diff_path() / delete_diff().
"""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from syncfake import World, logged_at      # noqa: E402
import clips                    # noqa: E402
import decks                    # noqa: E402
import prefs                    # noqa: E402
import store                    # noqa: E402
import syncexchange as X        # noqa: E402
import synckeep                 # noqa: E402
import synclog                  # noqa: E402
import syncrules as R           # noqa: E402
import syncbuilds               # noqa: E402

FLASH = ":::exercise flashcard\nfront: [گربه]{tl}\nback: cat\n:::"
DOC = "---\nlang: fa\ntitle: Doc\n---\n# Doc\n\nline one\nline two\n"


def clip(inst, name="c.mp3", data=b"sound", rec=None):
    with inst.world.on(inst):
        with open(os.path.join(clips.DIR, name), "wb") as fh:
            fh.write(data)
        clips._write_json(os.path.join(clips.DIR, name + ".json"), rec or {"lang": "fa"})
    return "clip:" + name


class Rules(unittest.TestCase):
    def setUp(self):
        self.w = World("A", "B").__enter__()
        self.A, self.B = self.w.A, self.w.B
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL))
        R.install()

    def tearDown(self):
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = self._hooks
        R.close()
        self.w.__exit__(None, None, None)

    # -- helpers
    def both(self, a, b):
        with self.w.on(a):
            return X.sync_with(b.id)

    def units(self, inst, prefix=""):
        with self.w.on(inst):
            synclog.scan()
            return {r["unit"]: r["hash"] for r in synclog.rows(prefix, deleted=False)}

    def on(self, inst, fn, *a, **kw):
        with self.w.on(inst):
            return fn(*a, **kw)

    def doc_apart(self):
        """A document both have, then edited on A and on B while apart."""
        A, B = self.A, self.B
        with self.w.on(A):
            meta = store.create(DOC)
        uid = next(iter(self.units(A, "doc:")))
        self.both(A, B)
        rel = "markdown/library/" + uid[4:] + "/source.md"
        self.assertEqual(A.read(rel), B.read(rel))
        A.w(rel, DOC.replace("line two", "line two, as A wrote it"))
        B.w(rel, DOC.replace("line one", "line one, as B wrote it"))
        return uid, rel, meta

    # ---------------------------------------------------------------- never asked
    def test_setting_and_place_most_recent_wins(self):
        A, B, w = self.A, self.B, self.w
        t = time.time()
        with w.on(A):
            prefs.set_settings({"bk_rate": {"v": 1.0, "at": t}}, by="t")
            prefs.set_place("/books/x/y/reader/", 3, at=t)
        self.both(A, B)
        with w.on(A):
            prefs.set_settings({"bk_rate": {"v": 1.5, "at": t + 10}}, by="t")
            prefs.set_place("/books/x/y/reader/", 7, at=t + 20)
        with w.on(B):
            prefs.set_settings({"bk_rate": {"v": 0.5, "at": t + 20}}, by="t")   # newer
            prefs.set_place("/books/x/y/reader/", 5, at=t + 10)                # older
        got = self.both(A, B)
        self.assertEqual(got["held"], [], got)
        self.both(B, A)
        for inst in (A, B):
            with w.on(inst):
                self.assertEqual(float(prefs.settings()["bk_rate"]["v"]), 0.5, inst.name)
                self.assertEqual(prefs.place("/books/x/y/reader/")["i"], 7, inst.name)
                self.assertEqual(X.pending(), [])
        self.assertEqual(self.units(A), self.units(B))

    def test_progress_newest_latest_answer_and_combine(self):
        A, B, w = self.A, self.B, self.w
        with w.on(A):
            deck = decks.create_deck("Words", "fa")
            i1 = decks.add_item(deck["folder"], deck["slug"], FLASH)
            i2 = decks.add_item(deck["folder"], deck["slug"], FLASH.replace("cat", "dog"))
        self.both(A, B)
        base = "exercises/%s/%s/schedule/" % (deck["folder"], deck["slug"])

        def sched(when, rating):
            return json.dumps({"state": {"reps": 1, "last_review": when},
                               "history": [{"at": when, "rating": rating}]})
        A.w(base + i1["id"] + ".json", sched("2026-11-24T10:00:00+00:00", "good"))
        B.w(base + i1["id"] + ".json", sched("2026-11-24T11:00:00+00:00", "again"))   # newer
        B.w(base + i2["id"] + ".json", sched("2026-11-24T09:00:00+00:00", "easy"))    # only on B
        got = self.both(A, B)
        self.assertEqual(got["held"], [], got)
        self.both(B, A)
        for inst in (A, B):
            self.assertIn(b"again", inst.read(base + i1["id"] + ".json"), inst.name)
            self.assertIn(b"easy", inst.read(base + i2["id"] + ".json"), inst.name)
        self.assertEqual(self.units(A), self.units(B))

    def test_additions_seen_union_and_clip_most_recent(self):
        A, B, w = self.A, self.B, self.w
        A.w("youtube/anki/seen.json", json.dumps({"g1": "2026-11-01"}))
        c = clip(A, "k.mp3", b"k", {"lang": "fa"})
        self.both(A, B)
        A.w("youtube/anki/seen.json", json.dumps({"g1": "2026-11-01", "gA": "2026-11-20"}))
        B.w("youtube/anki/seen.json", json.dumps({"g1": "2026-11-01", "gB": "2026-11-21"}))
        at = time.time() + 60
        for i, (inst, note) in enumerate(((A, "A"), (B, "B"))):   # B's change the newer, by its log's stamp
            with logged_at(at + i):
                with w.on(inst):
                    clips._write_json(os.path.join(clips.DIR, "k.mp3.json"), {"lang": "fa", "note": note})
                self.units(inst)
        got = self.both(A, B)
        self.assertEqual(got["held"], [], got)
        self.both(B, A)
        for inst in (A, B):
            seen = json.loads(inst.read("youtube/anki/seen.json"))
            self.assertEqual(sorted(seen), ["g1", "gA", "gB"], inst.name)
            self.assertEqual(json.loads(inst.read("clips/k.mp3.json"))["note"], "B", inst.name)
        self.assertEqual(self.units(A), self.units(B))
        self.assertIn(c, self.units(A))

    # ---------------------------------------------------------------- changed on both: the newest wins (a0.8.0)
    def _newest(self, newer, first):
        """A document edited on both while apart, `newer` ("A" or "B") edited last; `first` pulls first."""
        A, B, w = self.A, self.B, self.w
        with w.on(A):
            store.create(DOC)
        uid = next(iter(self.units(A, "doc:")))
        self.both(A, B)
        rel = "markdown/library/" + uid[4:] + "/source.md"
        order = (A, B) if newer == "B" else (B, A)
        at = time.time() + 60
        for i, inst in enumerate(order):                    # each change recorded in its own log, in this order:
            inst.w(rel, DOC.replace("line two", "line two, as %s wrote it" % inst.name))
            with logged_at(at + i):                         # its stamp set here, never the clock between two writes
                self.units(inst)
        a, b = (A, B) if first == "A" else (B, A)
        got = self.both(a, b)
        self.assertEqual(got["held"], [], got)              # never asked
        self.both(b, a)
        loser = A if newer == "B" else B
        for inst in (A, B):
            self.assertIn(("as %s wrote it" % newer).encode(), inst.read(rel), inst.name)
            with w.on(inst):
                self.assertEqual(X.pending(), [], inst.name)
                self.assertFalse(hasattr(R, "questions"))
        with w.on(loser):
            kept = [k for k in R.kept() if k["unit"] == uid and k["why"] == "newer"]
            self.assertEqual(len(kept), 1, "the older version is kept for a day where it was replaced")
            line = [e for e in R.settled() if e["unit"] == uid]
            self.assertEqual([(e["what"], e["here_won"]) for e in line], [("newer", False)])
            self.assertEqual(line[0]["kept"], kept[0]["id"])
            with open(R.diff_path(line[0]["diff"]), encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("as %s wrote it" % loser.name, text)     # what was replaced, as a diff file
            self.assertIn("@@", text)
        self.assertEqual(self.units(A), self.units(B))
        # and it stays settled
        self.assertEqual(self.both(a, b)["taken"], [])
        self.assertEqual(self.units(A), self.units(B))

    def test_changed_on_both_newest_wins_newer_pulls_first(self):
        self._newest("B", "B")

    def test_changed_on_both_newest_wins_older_pulls_first(self):
        self._newest("B", "A")

    def test_changed_on_both_newest_wins_the_other_way(self):
        self._newest("A", "B")

    # ---------------------------------------------------------------- deletions (a0.8.0)
    def test_a_deletion_of_an_untouched_unit_goes_everywhere_unasked(self):
        A, B, w = self.A, self.B, self.w
        c1, c2 = clip(A, "a.mp3", b"1"), clip(A, "b.mp3", b"2")
        self.both(A, B)
        with w.on(A):
            clips.delete("a.mp3")
            clips.delete("b.mp3")
        got = self.both(B, A)                                    # B meets the deletions
        self.assertEqual(got["held"], [], got)
        self.assertEqual(sorted(got["taken"]), sorted([c1, c2]))
        for inst in (A, B):
            self.assertEqual(sorted(os.listdir(inst.p("clips"))), [], inst.name)
            self.assertEqual(self.on(inst, X.pending), [], inst.name)
        with w.on(B):
            self.assertEqual(sorted(k["unit"] for k in R.kept() if k["why"] == "deletion"), sorted([c1, c2]))
            self.assertEqual(R.settled(), [])                    # nothing to say: it was asked where it was done
        self.assertEqual(self.units(A), self.units(B))

    def test_deleted_there_edited_here_the_edit_wins(self):
        A, B, w = self.A, self.B, self.w
        for first in ("A", "B"):
            with self.subTest(first=first):
                with w.on(A):
                    meta = store.create(DOC.replace("Doc", "Doc " + first))
                uid = [u for u in self.units(A, "doc:") if u.endswith(meta["id"])][0]
                rel = "markdown/library/" + uid[4:] + "/source.md"
                self.both(A, B)
                with w.on(A):
                    store.delete(meta["id"])
                B.w(rel, DOC + "\nedited on B\n")
                a, b = (A, B) if first == "A" else (B, A)
                got = self.both(a, b)
                self.assertEqual(got["held"], [], got)
                self.both(b, a)
                for inst in (A, B):
                    self.assertIn(b"edited on B", inst.read(rel), inst.name)
                    with w.on(inst):
                        self.assertEqual(X.pending(), [], inst.name)
                        # one line where it came back (A); on B too when B met it first
                        lines = [(e["what"], e["deleted_here"]) for e in R.settled() if e["unit"] == uid]
                        self.assertEqual(lines, [("back", inst is A)] if inst is A or first == "B" else [], inst.name)
                self.assertEqual(self.units(A), self.units(B))

    def _deck(self, n=3):
        with self.w.on(self.A):
            deck = decks.create_deck("Words", "fa")
            items = [decks.add_item(deck["folder"], deck["slug"], FLASH.replace("cat", "cat %d" % i))
                     for i in range(n)]
        self.both(self.A, self.B)
        return deck, items

    def test_a_deck_deleted_while_studied_elsewhere_comes_back_whole(self):
        """THE RESURRECTION OF 2026-12-04, as two real installs showed it: a deck deleted on A while B studied
        it.  The first answer of an exercise is a NEW progress unit; A took it alone, so A had a deck folder with
        a schedule file and nothing else, and every unit of the deck was asked about one by one.  Now the
        change wins and the whole deck comes back, with one line for the deck."""
        A, B, w = self.A, self.B, self.w
        for first in ("A", "B"):
            with self.subTest(first=first):
                deck, items = self._deck()
                base = "exercises/%s/%s/" % (deck["folder"], deck["slug"])
                with w.on(A):
                    decks.delete_deck(deck["folder"], deck["slug"])
                with w.on(B):
                    decks.review(deck["folder"], deck["slug"], items[0]["id"], "good")
                a, b = (A, B) if first == "A" else (B, A)
                got = self.both(a, b)
                self.assertEqual(got["held"], [], got)
                self.both(b, a)
                for inst in (A, B):
                    self.assertTrue(os.path.isfile(inst.p(base + "deck.json")), inst.name)
                    for it in items:
                        self.assertTrue(os.path.isfile(inst.p(base + "items/%s.json" % it["id"])), inst.name)
                    self.assertTrue(os.path.isfile(inst.p(base + "schedule/%s.json" % items[0]["id"])), inst.name)
                    with w.on(inst):
                        self.assertEqual(X.pending(), [], inst.name)
                        # ONE line for the deck, never one per exercise: where it came back (A), and on B when
                        # B met it first
                        lines = [e for e in R.settled() if e["unit"].endswith(deck["slug"])]
                        want = [("back", "deck:%s/%s" % (deck["folder"], deck["slug"]))]
                        self.assertEqual([(e["what"], e["unit"]) for e in lines],
                                         want if inst is A or first == "B" else [], inst.name)
                        for e in lines:
                            R.settled_drop(e["id"])
                self.assertEqual(self.units(A), self.units(B))
                with w.on(A):                                    # clean up for the next round
                    decks.delete_deck(deck["folder"], deck["slug"])
                self.both(A, B)
                self.assertFalse(os.path.exists(B.p(base + "deck.json")))

    def test_a_deck_deleted_untouched_elsewhere_is_one_deletion(self):
        A, B, w = self.A, self.B, self.w
        deck, items = self._deck(5)
        base = "exercises/%s/%s/" % (deck["folder"], deck["slug"])
        with w.on(A):
            decks.review(deck["folder"], deck["slug"], items[1]["id"], "good")   # studied BEFORE, both have it
        self.both(A, B)
        with w.on(A):
            decks.delete_deck(deck["folder"], deck["slug"])
        got = self.both(B, A)
        self.assertEqual(got["held"], [], got)
        for inst in (A, B):
            self.assertFalse(os.path.exists(inst.p(base + "deck.json")), inst.name)
            self.assertEqual(self.units(inst, "item:"), {}, inst.name)
            self.assertEqual(self.units(inst, "progress:"), {}, inst.name)
            with w.on(inst):
                self.assertEqual(X.pending(), [], inst.name)
                self.assertEqual(R.settled(), [], inst.name)
        with w.on(B):
            self.assertIn("deck:%s/%s" % (deck["folder"], deck["slug"]),
                          [k["unit"] for k in R.kept() if k["why"] == "deletion"])

    def test_an_exercise_deleted_while_answered_elsewhere_comes_back(self):
        A, B, w = self.A, self.B, self.w
        deck, items = self._deck(2)
        base = "exercises/%s/%s/" % (deck["folder"], deck["slug"])
        with w.on(A):
            decks.delete_item(deck["folder"], deck["slug"], items[0]["id"])
        with w.on(B):
            decks.review(deck["folder"], deck["slug"], items[0]["id"], "again")
        self.both(A, B)
        self.both(B, A)
        for inst in (A, B):
            self.assertTrue(os.path.isfile(inst.p(base + "items/%s.json" % items[0]["id"])), inst.name)
            self.assertTrue(os.path.isfile(inst.p(base + "schedule/%s.json" % items[0]["id"])), inst.name)
        self.assertEqual(self.units(A), self.units(B))

    # ---------------------------------------------------------------- an older partner, and the upgrade
    def test_an_older_partners_questions_are_heard_and_ignored(self):
        with self.w.on(self.A):
            self.assertEqual(R.op_ask(self.B.id, {"question": {"id": "q1", "units": []}}, None)[0],
                             {"ok": True, "ignored": True})
            self.assertEqual(R.op_decided(self.B.id, {"unit": "doc:x", "pair": "[]"}, None)[0]["winner"], None)
            self.assertTrue(R.op_drop(self.B.id, {"units": ["doc:x"]}, None)[0]["ok"])

    def test_questions_stored_before_are_dropped_on_upgrade(self):
        import sqlite3
        with self.w.on(self.A):
            R.close()
            path = os.path.join(synclog.home(), "rules.sqlite")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            c = sqlite3.connect(path)
            c.executescript("""CREATE TABLE questions (id TEXT PRIMARY KEY, kind TEXT, partner TEXT, units TEXT,
  mine TEXT, theirs TEXT, preview TEXT, origin TEXT, at REAL);
CREATE TABLE decisions (unit TEXT, partner TEXT, winner TEXT, pair TEXT, at REAL, PRIMARY KEY (unit, partner));
CREATE TABLE outbox (n INTEGER PRIMARY KEY AUTOINCREMENT, partner TEXT, op TEXT, payload TEXT, at REAL);
INSERT INTO questions VALUES ('q1', 'deletion-edited', 'p', '[]', '{}', '{}', '{}', 'here', 1);
INSERT INTO outbox (partner, op, payload, at) VALUES ('p', 'rules.ask', '{}', 1);""")
            c.commit()
            c.close()
            tables = {r[0] for r in R._db().execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertNotIn("questions", tables)
            self.assertNotIn("decisions", tables)
            self.assertEqual(R._db().execute("SELECT COUNT(*) FROM outbox").fetchone()[0], 0)

    # ---------------------------------------------------------------- another version, as an editor opens
    def test_another_version_offered_as_an_editor_opens(self):
        A, B, w = self.A, self.B, self.w
        with w.on(A):
            store.create(DOC)
        uid = next(iter(self.units(A, "doc:")))
        self.both(A, B)
        rel = "markdown/library/" + uid[4:] + "/source.md"
        self.assertEqual(self.on(B, R.other_versions, uid), [])          # the same everywhere: nothing to offer
        A.w(rel, DOC + "\nnewer on A\n")
        got = self.on(B, R.other_versions, uid)
        self.assertEqual([(o["partner"], o["state"]) for o in got], [(A.id, "newer")])
        B.w(rel, DOC + "\nand B too\n")
        got = self.on(B, R.other_versions, uid)
        self.assertEqual([(o["partner"], o["state"]) for o in got], [(A.id, "both")])
        # "Look at the difference" (UX review 16): the lines a take would replace here, and nothing written
        before = B.read(rel)
        diff = self.on(B, R.other_diff, uid, A.id)
        self.assertTrue(diff["ok"], diff)
        self.assertIn("\n-and B too\n", diff["text"])               # the line a take replaces here
        self.assertIn("\n+newer on A\n", diff["text"])              # the line it brings
        self.assertIn("# - here (", diff["text"])
        self.assertEqual(B.read(rel), before)
        out = self.on(B, R.take_version, uid, A.id)
        self.assertTrue(out["ok"], out)
        self.assertIn(b"newer on A", B.read(rel))
        with w.on(B):
            self.assertIn(uid, [k["unit"] for k in R.kept() if k["why"] == "newer"])
        self.assertEqual(self.on(B, R.other_versions, uid), [])
        w.reachable[A.id] = False                                        # silence: nothing offered, no wait
        A.w(rel, DOC + "\nlater on A\n")
        self.assertEqual(self.on(B, R.other_versions, uid), [])

    # ---------------------------------------------------------------- make identical
    def test_make_identical(self):
        A, B, w = self.A, self.B, self.w
        uid, rel, _ = self.doc_apart()
        self.units(A)
        self.units(B)                                   # B's change is the newer: it wins at the next sync
        c = clip(A, "only-a.mp3", b"mine")              # only here (A)
        with w.on(B):
            store.create(DOC.replace("Doc", "Only on B"))
        b_before = self.units(B)
        b_files = B.read(rel)
        s = self.on(A, R.identical_summary, B.id)
        self.assertEqual((s["replace"], s["add"], s["delete"]), (1, 1, 1), s)
        self.assertEqual(sorted(x["unit"] for x in s["lost"]), sorted([uid, c]))
        self.assertEqual(s["jobs"], [])
        out = self.on(A, R.make_identical, B.id)
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["diff_id"])
        self.assertEqual(A.read(rel), b_files)
        self.assertFalse(os.path.exists(A.p("clips/only-a.mp3")))
        self.assertEqual(self.units(A), b_before)
        self.assertEqual(self.units(B), b_before)              # the partner unchanged
        self.assertEqual(B.read(rel), b_files)
        with w.on(A):
            with open(R.diff_path(out["diff_id"]), encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("as A wrote it", text)
            self.assertIn(c, text)
            self.assertEqual({k["why"] for k in R.kept()}, {"identical"})
        # nothing comes back the other way afterwards
        got = self.both(A, B)
        self.assertEqual((got["held"], got["taken"]), ([], []), got)
        self.assertEqual(self.units(B), b_before)

    # ---------------------------------------------------------------- out of date, kept, diffs
    def test_out_of_date_kept_and_diffs(self):
        A, B, w = self.A, self.B, self.w
        A.w("books/english/three/main.tex", "\\chapter{One}\n")
        A.w("books/english/three/book.json", '{"title": "Three"}')
        self.both(A, B)
        uid = "book:english/three"
        A.w("books/english/three/main.pdf", b"%PDF built")
        old = time.time() - 60
        os.utime(A.p("books/english/three/main.pdf"), (old, old))
        B.w("books/english/three/main.tex", "\\chapter{One, changed on B}\n")
        self.both(A, B)
        with w.on(A):
            self.assertTrue(R.is_out_of_date(uid))
            self.assertEqual([(o["unit"], o["title"], o["what"]) for o in R.out_of_date()],
                             [(uid, "Three", ["the PDF"])])
        # (a build from before the records: marked as made from another source when B's came)
        A.w("books/english/three/main.pdf", b"%PDF rebuilt")      # a rebuild, recorded, clears it
        with w.on(A):
            self.assertTrue(R.is_out_of_date(uid))                 # a file newer is not a record
            syncbuilds.record(A.p("books/english/three"), ["pdf"])
            self.assertFalse(R.is_out_of_date(uid))
            self.assertEqual(R.out_of_date(), [])
            # the old main.tex was kept for a day: put it back
            k = [x for x in R.kept() if x["unit"] == uid]
            self.assertEqual(k[0]["title"], "Three")
            self.assertTrue(R.put_back(k[0]["id"])["ok"])
        self.assertEqual(A.read("books/english/three/main.tex"), b"\\chapter{One}\n")
        with w.on(A):
            d = R._write_diff(uid, "--- a\n+++ b\n", "Three")
            self.assertEqual([x["id"] for x in R.diffs()], [d])
            self.assertTrue(os.path.isfile(R.diff_path(d)))
            self.assertTrue(R.delete_diff(d)["ok"])
            self.assertEqual(R.diffs(), [])


class ThreeInstalls(unittest.TestCase):
    """A deck deleted on A, studied on B, and the deletion already taken by C: once A takes the deck back from
    B, C must take it back from A.  Found in test_sync_end_to_end (2026-12-05): A took B's versions back with
    no more than its own tombstone's vector, so a partner that had read A half-way through (or, as here, before)
    held a tombstone "the same" as A's live deck, and never took it back."""

    def setUp(self):
        self.w = World("A", "B", "C").__enter__()
        self.addCleanup(self.w.__exit__, None, None, None)
        rules, hooks = dict(X.RULES), (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL))

        def restore():
            X.RULES.clear()
            X.RULES.update(rules)
            X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = hooks
            R.close()
        R.install()
        self.addCleanup(restore)

    def sync(self, a, b):
        with self.w.on(a):
            got = X.sync_with(b.id)
        self.assertTrue(got.get("complete", True), got)
        return got

    def test_a_deck_taken_back_is_taken_back_by_a_partner_that_took_its_deletion(self):
        A, B, C, w = self.w.A, self.w.B, self.w.C, self.w
        with w.on(A):
            deck = decks.create_deck("Words", "fa")
            items = [decks.add_item(deck["folder"], deck["slug"], FLASH.replace("cat", "cat %d" % i))
                     for i in range(3)]
        self.sync(B, A)
        self.sync(C, A)
        base = "exercises/%s/%s/" % (deck["folder"], deck["slug"])
        with w.on(A):
            decks.delete_deck(deck["folder"], deck["slug"])
        self.sync(C, A)                                       # C takes the deletion: nothing of it was touched there
        self.assertFalse(os.path.exists(C.p(base + "deck.json")))
        with w.on(B):
            decks.review(deck["folder"], deck["slug"], items[0]["id"], "good")
        self.sync(A, B)                                       # the edit wins: A takes the deck back from B
        self.assertTrue(os.path.isfile(A.p(base + "deck.json")))
        uid = "deck:%s/%s" % (deck["folder"], deck["slug"])
        with w.on(A):
            live = synclog.get(uid)
        with w.on(C):
            tomb = synclog.get(uid)
        self.assertEqual(synclog.compare(live["vv"], tomb["vv"]), "ahead",
                         "the deck taken back is a version newer than the deletion: %s" % [live["vv"], tomb["vv"]])
        self.sync(C, A)
        self.sync(A, C)
        for inst in (A, B, C):
            self.assertTrue(os.path.isfile(inst.p(base + "deck.json")), inst.name)
            for it in items:
                self.assertTrue(os.path.isfile(inst.p(base + "items/%s.json" % it["id"])), inst.name)
        with w.on(A):
            synclog.scan()
            mine = {r["unit"]: r["hash"] for r in synclog.rows("", deleted=False)}
        with w.on(C):
            synclog.scan()
            self.assertEqual({r["unit"]: r["hash"] for r in synclog.rows("", deleted=False)}, mine)


if __name__ == "__main__":
    unittest.main(verbosity=2)
