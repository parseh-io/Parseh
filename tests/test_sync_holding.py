# SPDX-License-Identifier: GPL-3.0-or-later
"""What a device holds (a0.7.1, lane 4A; docs/sync.md "What a device holds", "The tests 4A writes").

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_holding.py

Two installs in one process (tests/syncfake.py): C, a computer, and D, a device that only calls and holds little.
D takes books, videos and documents WITHOUT their heavy files (their narrations, films, recordings), fetches them
one by one, frees them, removes whole things while they stay on C -- and C never hears of any of it as a change or a
deletion.  Every test ends by checking that nothing ever called D.

Numbers are the design's (sync.md); 18 (a job's input taken by content, syncjobs.input_of) and 19 (a shelf
backup of a light device, the manifests' held_without, HoldingBackup) were built by fix A (a0.7.1).
"""
import json
import os
import sys
import unittest
from unittest.mock import patch

from syncfake import World      # noqa: E402
import store                    # noqa: E402
import syncexchange as X        # noqa: E402
import syncheavy as H           # noqa: E402
import syncid                   # noqa: E402
import synckeep                 # noqa: E402
import synclock                 # noqa: E402
import synclog                  # noqa: E402
import syncunits                # noqa: E402

PARSEH_TIER = "full"   # PROVISIONAL (the coordinator, 2026-12-25): past the gate's minutes, at the runner's 900 s
                       # under load ~30 while every test passed; the quiet run's time confirms or returns it

BOOK = "book:en/b1"
VIDEO = "video:en/v1"
SND1, SND2 = bytes(range(256)) * 12, b"\x01\x02" * 1700          # 3072 and 3400 bytes
FILM = b"\x00film" * 2000                                         # 10000 bytes
DOC = "---\nlang: en\ntitle: Doc\n---\n# Doc\n\nline one\n"


def put_book(inst, slug="b1", snd=(SND1, SND2)):
    inst.w("books/en/%s/book.json" % slug, json.dumps({"title": "Three Men", "title_latin": "Jerome",
                                                        "language": "en", "main": "main.tex"}))
    inst.w("books/en/%s/main.tex" % slug, "\\chapter{One}\nHello.\n")
    for i, b in enumerate(snd, 1):
        inst.w("books/en/%s/audio/ch%d.mp3" % (slug, i), b)


def put_video(inst):
    inst.w("youtube/videos/en/v1/video.json", json.dumps({"id": "v1-abc123", "title": "At the bakery"}))
    inst.w("youtube/videos/en/v1/annotations.json", json.dumps({"lines": ["one"]}))
    inst.w("youtube/videos/en/v1/media.mp4", FILM)


class _Base(unittest.TestCase):
    def setUp(self):
        self.w = World("C", "D").__enter__()
        self.C, self.D = self.w.C, self.w.D
        for inst in (self.C, self.D):
            with self.w.on(inst):
                syncid.set_name("Desk computer" if inst is self.C else "Phone")
        self.w.device(self.D, calls_only=True, holds_little=True)
        self._was = (H.INLINE, H.FETCH_CUT, list(H._Q))
        H.INLINE = True
        H._Q[:] = []
        H._WAITING.clear()

    def tearDown(self):
        H.INLINE, H.FETCH_CUT = self._was[0], self._was[1]
        H._Q[:] = self._was[2]
        H._WAITING.clear()
        calls = list(self.w.to_calls_only)
        self.w.__exit__(None, None, None)
        self.assertEqual(calls, [], "something called the device that only calls")

    # -- helpers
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

    def changes(self, inst, uid, install=None):
        with self.w.on(inst):
            return [c for c in synclog.changes_since(0, 100000) if c["unit"] == uid
                    and (install is None or c["install"] == install)]

    def light_book(self):
        put_book(self.C)
        self.dsync()
        self.assertTrue(os.path.isfile(self.D.p("books/en/b1/book.json")))
        return self.row(self.D, BOOK)


class Holding(_Base):
    # ---------------------------------------------------------------- 1, 2, 3: absence is never a change
    def test_01_missing_heavy_file_never_changes_hash(self):
        r0 = self.light_book()
        j = self.on(self.D, H.fetch_file, BOOK, "audio/ch1.mp3")
        self.assertEqual(j["state"], "done", j)
        self.assertEqual(self.D.read("books/en/b1/audio/ch1.mp3"), SND1)
        r1 = self.row(self.D, BOOK)
        freed = self.on(self.D, H.drop_file, BOOK, "audio/ch1.mp3")
        self.assertEqual(freed, len(SND1))
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")))
        r2 = self.row(self.D, BOOK)
        self.assertEqual((r0["hash"], r0["vv"]), (r1["hash"], r1["vv"]))
        self.assertEqual((r1["hash"], r1["vv"], r1["files"]), (r2["hash"], r2["vv"], r2["files"]))
        self.assertEqual(self.changes(self.D, BOOK, self.D.id), [], "the device wrote a change of its own")

    def test_02_light_take_matches_partner_hash(self):
        r = self.light_book()
        self.assertEqual(r["hash"], self.row(self.C, BOOK)["hash"])
        self.assertEqual([c["op"] for c in self.changes(self.D, BOOK)], ["adopt"])
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")))
        rec = json.loads(self.D.read("books/en/b1/" + syncunits.HELD_WITHOUT))
        self.assertEqual(sorted(rec["files"]), ["audio/ch1.mp3", "audio/ch2.mp3"])
        self.assertEqual(rec["files"]["audio/ch2.mp3"]["size"], len(SND2), "the size the computer described")
        self.assertEqual(sorted(r["files"]), ["audio/ch1.mp3", "audio/ch2.mp3", "book.json", "main.tex"])

    def test_03_partner_keeps_film_when_device_lacks_it(self):
        put_video(self.C)
        for _ in range(4):
            self.dsync()
        self.assertFalse(os.path.exists(self.D.p("youtube/videos/en/v1/media.mp4")))
        self.assertEqual(self.C.read("youtube/videos/en/v1/media.mp4"), FILM)
        self.assertEqual(self.changes(self.C, VIDEO, self.D.id), [], "the computer took a change from the device")
        self.assertEqual(self.row(self.C, VIDEO)["hash"], self.row(self.D, VIDEO)["hash"])

    # ---------------------------------------------------------------- 4 - 9: remove from this device
    def test_04_computer_never_hears_of_removal_as_deletion(self):
        self.light_book()
        before = self.row(self.C, BOOK)
        got = self.on(self.D, X.remove_here, BOOK)
        self.assertTrue(got["ok"], got)
        self.assertFalse(os.path.exists(self.D.p("books/en/b1")))
        self.assertIsNone(self.row(self.D, BOOK))
        self.dsync()
        self.dsync()
        after = self.row(self.C, BOOK)
        self.assertFalse(after["deleted"], "a tombstone reached the computer")
        self.assertEqual((before["hash"], before["vv"]), (after["hash"], after["vv"]))
        self.assertEqual(self.on(self.C, X.pending), [], "a question was asked on the computer")
        self.assertEqual(self.changes(self.C, BOOK, self.D.id), [])
        self.assertTrue(os.path.isfile(self.C.p("books/en/b1/audio/ch1.mp3")))
        self.assertFalse(os.path.exists(self.D.p("books/en/b1")), "it came back by itself")
        es = self.on(self.D, X.elsewhere)
        card = next(e for e in es if e["unit"] == BOOK)
        self.assertEqual(card["partners"], [self.C.id])
        about = card["about"][self.C.id]
        self.assertEqual((about["title"], about["heavy"], about["heavy_n"]), ("Three Men", len(SND1) + len(SND2), 2))
        self.assertGreater(about["light"], 0)

    def test_05_remove_refused_when_only_copy(self):
        with self.w.on(self.D):
            store.create(DOC)
            synclog.scan()
            uid = next(r["unit"] for r in synclog.rows("doc:", deleted=False))
            got = X.remove_here(uid)
        self.assertFalse(got["ok"])
        self.assertTrue(got["would_delete"])
        self.assertIn("only copy", got["why"])
        self.assertIsNotNone(self.row(self.D, uid), "nothing was removed")

    def test_06_remove_refused_with_unsent_change(self):
        self.light_book()
        self.D.w("books/en/b1/main.tex", "\\chapter{One}\nHello, edited on the phone.\n")
        got = self.on(self.D, X.remove_here, BOOK, sync_first=False)
        self.assertFalse(got["ok"])
        self.assertEqual(got["reason"], "unsent")
        self.assertFalse(got["would_delete"])
        self.dsync()
        self.assertTrue(self.on(self.D, X.can_remove, BOOK)["ok"])

    def test_07_remove_with_partner_away(self):
        self.light_book()
        self.w.reachable[self.C.id] = False
        got = self.on(self.D, X.remove_here, BOOK)
        self.assertTrue(got["ok"], got)
        self.assertEqual(got["partners"][0]["id"], self.C.id)
        self.assertFalse(got["partners"][0]["reachable"])
        self.assertGreater(got["partners"][0]["at"], 0, "the card says 'as of its sync <when>'")

    def test_08_removed_then_partner_deletes(self):
        self.light_book()
        self.assertTrue(self.on(self.D, X.remove_here, BOOK)["ok"])
        import shutil
        shutil.rmtree(self.C.p("books/en/b1"))
        self.assertTrue(self.row(self.C, BOOK)["deleted"])
        self.dsync()
        self.assertNotIn(BOOK, [e["unit"] for e in self.on(self.D, X.elsewhere)])
        self.assertEqual(self.on(self.D, X.pending), [], "nothing is asked on the device")

    def test_09_fetch_again_after_remove(self):
        self.light_book()
        self.assertTrue(self.on(self.D, X.remove_here, BOOK)["ok"])
        got = self.on(self.D, X.fetch, BOOK, self.C.id)
        self.assertIn(BOOK, got["taken"])
        h = self.on(self.D, X.holding)
        self.assertNotIn(BOOK, h["leave_out"]["units"])
        self.assertTrue(self.on(self.D, X.holds, BOOK))
        self.assertEqual(self.row(self.D, BOOK)["hash"], self.row(self.C, BOOK)["hash"])
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")), "it comes light, as the first time")
        self.assertFalse(self.on(self.D, synclog.made_here, BOOK), "a new life, judged by its own first change")
        self.assertNotIn(BOOK, [e["unit"] for e in self.on(self.D, X.elsewhere)], "its card goes")

    # ---------------------------------------------------------------- 10, 11: made here, kept whole
    def test_10_made_here_kept_whole(self):
        put_book(self.D, "mine")
        uid = "book:en/mine"
        self.dsync()
        self.assertTrue(self.on(self.D, synclog.made_here, uid))
        self.assertEqual(self.C.read("books/en/mine/audio/ch1.mp3"), SND1)
        self.C.w("books/en/mine/audio/ch1.mp3", SND1[::-1])
        self.C.w("books/en/mine/main.tex", "\\chapter{One}\nChanged on the computer.\n")
        got = self.dsync()
        self.assertIn(uid, got["taken"])
        self.assertEqual(self.D.read("books/en/mine/audio/ch1.mp3"), SND1[::-1], "taken whole, recording included")
        with self.assertRaises(H.Refused):
            self.on(self.D, H.drop_file, uid, "audio/ch1.mp3")

    def test_11_note_made_here_in_light_book(self):
        self.light_book()
        note = "note:book/en/b1/notes/n1"
        self.D.w("books/en/b1/markdown/notes/n1/source.md", "# A note\n")
        self.D.w("books/en/b1/markdown/notes/n1/meta.json", json.dumps({"title": "A note"}))
        self.D.w("books/en/b1/markdown/notes/n1/audio/mine.mp3", SND2)
        self.dsync()
        self.C.w("books/en/b1/main.tex", "\\chapter{One}\nChanged on the computer.\n")
        self.D.w("books/en/b1/markdown/notes/n1/source.md", "# A note, edited\n")
        self.dsync()
        self.assertTrue(self.on(self.D, synclog.made_here, note))
        self.assertFalse(self.on(self.D, H.light, note))
        self.assertEqual(self.D.read("books/en/b1/markdown/notes/n1/audio/mine.mp3"), SND2)
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")))
        self.assertIn(b"Changed on the computer", self.D.read("books/en/b1/main.tex"))
        self.assertEqual(self.C.read("books/en/b1/markdown/notes/n1/audio/mine.mp3"), SND2)

    # ---------------------------------------------------------------- 12 - 14: fetching one file
    def test_12_fetch_one_file_resumes(self):
        self.light_book()
        X.CHUNK = 1000
        cut = {"n": 0}

        def cutter(sha, offset):
            if offset >= 1000 and cut["n"] == 0:
                cut["n"] += 1
                raise RuntimeError("the link was cut")
        H.FETCH_CUT = cutter
        j = self.on(self.D, H.fetch_file, BOOK, "audio/ch1.mp3")
        self.assertEqual(j["state"], "failed")
        with self.w.on(self.D):
            part = os.path.join(H._home(), j["sha"] + ".part")
        self.assertEqual(os.path.getsize(part), 1000)
        calls = len(self.w.calls)
        j = self.on(self.D, H.fetch_file, BOOK, "audio/ch1.mp3")
        self.assertEqual(j["state"], "done", j)
        self.assertEqual(len([c for c in self.w.calls[calls:] if c[2] == "sync.blob"]), 3, "1000 + 1000 + 1072")
        self.assertEqual(self.D.read("books/en/b1/audio/ch1.mp3"), SND1)
        self.assertEqual(self.changes(self.D, BOOK, self.D.id), [])

    def test_13_fetch_after_partner_changed_it(self):
        self.light_book()
        H.INLINE = False
        kicked = H._kick
        H._kick = lambda: None
        try:
            self.on(self.D, H.fetch_file, BOOK, "audio/ch1.mp3")
            self.on(self.D, H.fetch_file, BOOK, "audio/ch2.mp3")
            self.C.w("books/en/b1/audio/ch1.mp3", SND2 + b"new")
            os.unlink(self.C.p("books/en/b1/audio/ch2.mp3"))
            self.dsync()
            self.on(self.D, H._drain)
        finally:
            H._kick = kicked
        q = {j["inner"]: j for j in H.fetching()}
        self.assertEqual(q["audio/ch1.mp3"]["state"], "done", q)
        self.assertEqual(self.D.read("books/en/b1/audio/ch1.mp3"), SND2 + b"new", "its new version")
        self.assertEqual(q["audio/ch2.mp3"]["state"], "failed")
        self.assertIn("no longer part", q["audio/ch2.mp3"]["error"])

    def test_14_fetch_waits_for_editor(self):
        self.light_book()
        tok = synclock.open_editor(BOOK, "the editor")
        j = self.on(self.D, H.fetch_file, BOOK, "audio/ch1.mp3")
        self.assertEqual(j["state"], "editor")
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")))
        with self.w.on(self.D):
            synclock.close_editor(tok)
        self.assertEqual(self.D.read("books/en/b1/audio/ch1.mp3"), SND1)
        self.assertEqual(H.fetching()[0]["state"], "done")

    def test_fetched_file_stays_busy_during_placement_and_releases_an_editor_wait(self):
        self.light_book()
        copyfile = H.shutil.copyfile
        snapshots = []

        def observe_copy(source, target):
            snapshots.append(H.workstate.snapshot()["work"])
            return copyfile(source, target)

        with self.w.on(self.D), patch.object(H.shutil, "copyfile", observe_copy):
            first = H.fetch_file(BOOK, "audio/ch1.mp3")
            self.assertEqual(first["state"], "done")
            tok = synclock.open_editor(BOOK, "the editor")
            try:
                second = H.fetch_file(BOOK, "audio/ch2.mp3")
                self.assertEqual(second["state"], "editor")
                self.assertFalse(H.workstate.snapshot()["busy"], "an editor wait lets the engine sleep")
            finally:
                synclock.close_editor(tok)
            self.assertFalse(H.workstate.snapshot()["busy"])
        self.assertEqual(self.D.read("books/en/b1/audio/ch1.mp3"), SND1)
        self.assertEqual(self.D.read("books/en/b1/audio/ch2.mp3"), SND2)
        self.assertEqual([[(w["what"], w["phase"], w["partner"], w["file"], w["bytes_done"]) for w in work]
                          for work in snapshots],
                         [[("fetch", "saving", self.C.id, "audio/ch1.mp3", len(SND1))],
                          [("fetch", "saving", self.C.id, "audio/ch2.mp3", len(SND2))]])

    # ---------------------------------------------------------------- 15 - 17: edits on a light unit
    def test_15_edit_light_unit_sends_only_small_files(self):
        put_video(self.C)
        self.dsync()
        new = json.dumps({"lines": ["one", "a gloss written on the phone"]})
        self.D.w("youtube/videos/en/v1/annotations.json", new)
        got = self.dsync()
        self.assertEqual(got["sent"]["sent"], [VIDEO])
        self.assertEqual(got["sent"]["blobs"]["bytes"], len(new), "only the changed file travelled")
        self.assertEqual(self.C.read("youtube/videos/en/v1/annotations.json").decode(), new)
        self.assertEqual(self.C.read("youtube/videos/en/v1/media.mp4"), FILM)
        self.assertEqual(self.row(self.C, VIDEO)["hash"], self.row(self.D, VIDEO)["hash"])

    def test_16_delete_absent_recording_travels(self):
        with self.w.on(self.C):
            store.create(DOC)
            synclog.scan()
            uid = next(r["unit"] for r in synclog.rows("doc:", deleted=False))
        rel = "markdown/library/" + uid[4:]
        self.C.w(rel + "/audio/a.mp3", SND1)
        self.dsync()
        self.assertFalse(os.path.exists(self.D.p(rel + "/audio/a.mp3")))
        with self.w.on(self.D):
            p = store.audio_dir(uid[4:].split("/")[-1]) / "a.mp3"
            self.assertTrue(H.forget(p), "the writer's forget drops the entry")
        self.dsync()
        self.assertFalse(os.path.exists(self.C.p(rel + "/audio/a.mp3")), "the deletion reached the computer")
        self.assertEqual(self.row(self.C, uid)["hash"], self.row(self.D, uid)["hash"])

    def test_17_push_withholds_unit_with_missing_blob(self):
        put_video(self.C)
        self.dsync()
        film_sha = self.row(self.C, VIDEO)["files"]["media.mp4"]
        self.D.w("youtube/videos/en/v1/annotations.json", json.dumps({"lines": ["edited"]}))
        with self.w.on(self.D):
            store.create(DOC)
        real = X.local_file
        X.local_file = lambda sha: None if sha == film_sha else real(sha)
        try:
            got = self.dsync()
        finally:
            X.local_file = real
        self.assertIn(VIDEO, got["sent"]["withheld"])
        self.assertIn("fetch it here first", got["sent"]["withheld"][VIDEO])
        self.assertTrue(any(u.startswith("doc:") for u in got["sent"]["sent"]), "the others went")
        self.assertNotIn(b"edited", self.C.read("youtube/videos/en/v1/annotations.json"))
        self.assertEqual(got["sent"]["theirs"]["failed"], {}, "nothing failed on the computer")

    def test_05c_a_document_made_a_moment_ago_is_the_only_copy(self):
        with self.w.on(self.D):
            meta = store.create(DOC)
        uid = next(u for u in self.on(self.D, lambda: [x.id for x in syncunits._library()]) if u.endswith(meta["id"]))
        got = self.on(self.D, X.can_remove, uid)
        self.assertEqual((got["ok"], got.get("reason")), (False, "only-copy"), got)

    def test_05b_remove_a_thing_of_many_units(self):
        """fix A: a deck (its items), a book with notes -- an owner of several rows -- is weighed whole; can_remove
        used to fail with a NameError at its second row."""
        real = (X._owner_rows, X.agreed)
        rows = [{"unit": "deck:english/d", "hash": "h1"}, {"unit": "item:english/d/1", "hash": "h2"}]
        X._owner_rows = lambda owner: rows
        X.agreed = lambda uid, hsh=None: [(self.C.id, 100.0 if uid.startswith("deck") else 50.0)]
        try:
            got = self.on(self.D, X.can_remove, "deck:english/d")
        finally:
            X._owner_rows, X.agreed = real
        self.assertTrue(got["ok"], got)
        self.assertEqual([(p["id"], p["at"]) for p in got["partners"]], [(self.C.id, 50.0)], "as of its oldest unit")

    # ---------------------------------------------------------------- 18: a job's input taken by content
    def test_18_job_input_taken_by_content(self):
        import syncjobs as J
        from test_sync_jobs import fake_words
        was = (dict(J.RUNNERS), dict(J.CAPS_FORCE), J.INLINE, J.CHUNK)

        def undo():
            J.RUNNERS.clear()
            J.RUNNERS.update(was[0])
            J.CAPS_FORCE.clear()
            J.CAPS_FORCE.update(was[1])
            J.INLINE, J.CHUNK = was[2], was[3]
            J.forget()
        self.addCleanup(undo)
        J.forget()
        J.register()
        self.light_book()                                  # D holds the book without audio/ch1.mp3
        self.on(self.D, J.set_switches, send=True)
        self.on(self.C, J.set_switches, accept=True)
        J.INLINE, J.CHUNK = True, 1024
        J.CAPS_FORCE[self.C.id] = {"aligners": ["it"]}
        J.CAPS_FORCE[self.D.id] = {"aligners": []}
        J.RUNNERS["word-align"] = fake_words
        segs = self.D.w("tmp/segs.json", json.dumps([{"start": 0.0, "end": 1.5, "text": " uno due tre"}]))
        sound = self.on(self.D, J.input_of, BOOK, "audio/ch1.mp3")
        self.assertEqual(sound["size"], len(SND1), "named by its content: the record's sha and size")
        with self.w.on(self.D):
            jid = J.ask("word-align", {"lang": "it", "audio": "audio.pcm"}, "Exact word times", prefer=self.C.id,
                        inputs={"audio.pcm": sound, "segments.json": segs}, deliver=self.D.p("tmp/out"))["id"]
        n = len(self.w.calls)
        taken = []
        real = X.local_file

        def local_file(sha):
            got = real(sha)
            taken.append((sha, bool(got) and __import__("pathlib").Path(got).read_bytes() == SND1))
            return got
        X.local_file = local_file
        try:
            for _ in range(4):
                self.on(self.D, J.step)
        finally:
            X.local_file = real
        st = self.on(self.D, J.view, jid)
        self.assertEqual(st["state"], "done", st)
        self.assertIn((sound["sha"], True), taken, "C took the sound from its own shelf, by its content")
        puts = [c for c in self.w.calls[n:] if c[2] == "jobs.put"]
        self.assertEqual(len(puts), 1, "only segments.json is sent: the sound is taken from C's own shelf")
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")), "and never fetched to D")
        # neither has it: the job waits, saying so in words, and nothing is sent
        self.C.w("books/en/b1/audio/ch2.mp3", b"changed on the computer")
        self.on(self.C, synclog.scan)
        gone = self.on(self.D, J.input_of, BOOK, "audio/ch2.mp3")
        with self.w.on(self.D):
            jid2 = J.ask("word-align", {"lang": "it", "audio": "audio.pcm"}, "Exact word times", prefer=self.C.id,
                         inputs={"audio.pcm": gone}, deliver=self.D.p("tmp/out2"))["id"]
        n = len(self.w.calls)
        self.on(self.D, J.step)
        st = self.on(self.D, J.view, jid2)
        self.assertEqual(st["state"], "waiting", st)
        self.assertIn("fetch it to this device first", st["say"] + " " + str(st.get("note")), st)
        self.assertEqual([c for c in self.w.calls[n:] if c[2] == "jobs.put"], [])

    # ---------------------------------------------------------------- 20 - 22
    def test_20_put_back_light_unit(self):
        self.light_book()
        with self.w.on(self.D):
            e = synckeep.keep(BOOK, "incoming", self.C.id)
            self.assertNotIn("audio/ch1.mp3", e["files"])
            self.assertEqual(sorted(e["absent"]), ["audio/ch1.mp3", "audio/ch2.mp3"])
            was = synclog.get(BOOK)["hash"]
        self.D.w("books/en/b1/main.tex", "something else\n")
        with self.w.on(self.D):
            synckeep.put_back(e["id"])
            self.assertEqual(synclog.get(BOOK)["hash"], was, "the version put back has its own hash")

    def test_21_crash_mid_light_take(self):
        self.light_book()
        self.C.w("books/en/b1/main.tex", "\\chapter{One}\nNew on the computer.\n")
        crash = {}
        real = X._apply

        def boom(u, info, staged, partner, absent=None):
            crash["absent"] = absent
            raise KeyboardInterrupt("the power went")
        X._apply = boom
        try:
            with self.assertRaises(KeyboardInterrupt):
                self.on(self.D, X.sync_from, self.C.id)
        finally:
            X._apply = real
        with self.w.on(self.D):
            self.assertTrue(os.path.isfile(X._journal()))
            self.assertEqual(sorted(json.loads(open(X._journal()).read())["absent"]), ["audio/ch1.mp3", "audio/ch2.mp3"])
            X._PLOCKS.clear()
            self.assertEqual(X.recover(), BOOK)
        self.assertEqual(self.row(self.D, BOOK)["hash"], self.row(self.C, BOOK)["hash"])
        self.assertFalse(os.path.exists(self.D.p("books/en/b1/audio/ch1.mp3")))

    def test_22_computer_unchanged(self):
        put_book(self.D, "mine")
        self.dsync()
        with self.w.on(self.C):
            self.assertEqual(X.holding()["light"]["kinds"], {"book": False, "video": False, "doc": False})
            self.assertFalse(H.light("book:en/mine"))
        self.assertEqual(self.C.read("books/en/mine/audio/ch2.mp3"), SND2)
        self.assertFalse(os.path.exists(self.C.p("books/en/mine/" + syncunits.HELD_WITHOUT)))
        with self.w.on(self.D):
            self.assertEqual(X.holding()["light"]["kinds"], {"book": True, "video": True, "doc": True})

    # ---------------------------------------------------------------- streaming (decision 7)
    def test_stream_by_range_writes_nothing(self):
        put_video(self.C)
        self.dsync()
        got = []
        with self.w.on(self.D):
            n = H.stream(VIDEO, "media.mp4", 100, 2099, got.append)
            heavy_dir = H._home()
        self.assertEqual((n, b"".join(got)), (2000, FILM[100:2100]))
        self.assertEqual(os.listdir(heavy_dir), [], "nothing of the film was written on the device")
        self.assertFalse(os.path.exists(self.D.p("youtube/videos/en/v1/media.mp4")))
        self.w.reachable[self.C.id] = False
        with self.w.on(self.D):
            with self.assertRaises(X.Failed) as cm:
                H.stream(VIDEO, "media.mp4", 0, 99, got.append)
            self.assertTrue(cm.exception.transport)
            self.assertFalse(H.reach(VIDEO)["reachable"])
        self.w.reachable[self.C.id] = True
        with self.w.on(self.D):
            self.assertTrue(H.reach(VIDEO)["reachable"], "a refusal ('no such file') is an answer: it is there")

    def test_stream_door_passes_ranges(self):
        """The door itself (lib/appholds.py serve_stream), imported here and dropped after (a module-level import of
        a page module once broke other suites)."""
        put_video(self.C)
        self.dsync()
        import importlib
        appholds = importlib.import_module("appholds")
        try:
            class Hd:
                def __init__(self, rng):
                    self.headers = {"Range": rng} if rng else {}
                    self.out, self.status, self.head, self.json = [], None, {}, None
                    self.wfile = self
                    self.close_connection = False

                def write(self, b):
                    self.out.append(b)

                def send_response(self, code):
                    self.status = code

                def send_header(self, k, v):
                    self.head[k] = v

                def end_headers(self):
                    pass

                def send_json(self, obj, code=200):
                    self.status, self.json = code, obj
            uid, inner = appholds.parse_stream(appholds.stream_url(VIDEO, "media.mp4"))
            self.assertEqual((uid, inner), (VIDEO, "media.mp4"))
            h = Hd("bytes=10-19")
            with self.w.on(self.D):
                appholds.serve_stream(h, uid, inner)
            self.assertEqual((h.status, h.head["Content-Range"], b"".join(h.out)), (206, "bytes 10-19/%d" % len(FILM), FILM[10:20]))
            h = Hd("bytes=-5")
            with self.w.on(self.D):
                appholds.serve_stream(h, uid, inner)
            self.assertEqual(b"".join(h.out), FILM[-5:])
            self.w.reachable[self.C.id] = False
            h = Hd("bytes=0-")
            with self.w.on(self.D):
                appholds.serve_stream(h, uid, inner)
            self.assertEqual((h.status, h.json["away"]), (503, True), "away: said, never a half answer")
            self.assertIsNone(appholds.parse_stream("/m/holds/stream/video%3Aen%2Fv1/../x"))
        finally:
            sys.modules.pop("appholds", None)

    def test_heavy_is_offline_split(self):
        import offline
        self.assertEqual((H.SOUNDS, H.FILMS), (offline.SOUNDS, offline.FILMS))
        self.assertTrue(H.heavy(BOOK, "audio/x.MP3"))
        self.assertFalse(H.heavy("deck:en/d", "audio/x.mp3"), "a deck's recordings are never heavy")
        self.assertFalse(H.heavy(BOOK, "images/x.png"))


class HoldingBackup(_Base):
    """19: a shelf backup made on a device that holds light, restored on a fresh tree (E, a device too)."""
    def setUp(self):
        self.w = World("C", "D", "E").__enter__()
        self.C, self.D, self.E = self.w.C, self.w.D, self.w.E
        for inst, name in ((self.C, "Desk computer"), (self.D, "Phone"), (self.E, "New phone")):
            with self.w.on(inst):
                syncid.set_name(name)
        self.w.device(self.D, calls_only=True, holds_little=True)
        self.w.device(self.E, calls_only=True, holds_little=True)
        self._was = (H.INLINE, H.FETCH_CUT, list(H._Q))
        H.INLINE = True
        H._Q[:] = []
        H._WAITING.clear()

    def test_19_backup_of_light_device_restores_same_hash(self):
        import zipfile
        import shelf
        uid = "book:english/b9"
        self.C.w("books/english/b9/book.json", json.dumps({"title": "Three Men", "title_latin": "Jerome",
                                                           "language": "en", "main": "main.tex"}))
        self.C.w("books/english/b9/main.tex", "\\chapter{One}\nHello.\n")
        self.C.w("books/english/b9/audio/ch1.mp3", SND1)
        self.C.w("books/english/b9/audio/ch2.mp3", SND2)
        self.dsync()
        j = self.on(self.D, H.fetch_file, uid, "audio/ch1.mp3")   # one recording fetched, one not
        self.assertEqual(j["state"], "done", j)
        c_hash = self.row(self.C, uid)["hash"]
        self.assertEqual(self.row(self.D, uid)["hash"], c_hash)
        with self.w.on(self.D):
            path, _name = shelf.pack("book", root=self.D.root)
        with zipfile.ZipFile(path) as zf:
            man = json.loads(zf.read(shelf.MANIFEST))
            inner = [n for n in zf.namelist() if n != shelf.MANIFEST]
            self.assertEqual(len(inner), 1)
            bundle_bytes = zf.read(inner[0])
        self.assertEqual(sorted(man["held_without"][uid]), ["audio/ch1.mp3", "audio/ch2.mp3"],
                         "the shelf's manifest says what it was made without, by unit")
        self.assertEqual(man["held_without"][uid]["audio/ch2.mp3"]["size"], len(SND2))
        self.assertNotIn(SND1[:64], bundle_bytes, "no recording travels in a device's backup")
        self.assertEqual(sorted(shelf.held_without(path)), [uid])
        with self.w.on(self.E):
            got = shelf.restore("book", path, root=self.E.root)
        self.assertEqual((got["restored"], got["warnings"]), (["b9"], []), got)
        rec = json.loads(self.E.read("books/english/b9/" + syncunits.HELD_WITHOUT))
        self.assertEqual(sorted(rec["files"]), ["audio/ch1.mp3", "audio/ch2.mp3"], "the record is rebuilt")
        self.assertFalse(os.path.exists(self.E.p("books/english/b9/audio/ch1.mp3")))
        self.assertEqual(self.row(self.E, uid)["hash"], c_hash, "the full unit's hash, before any sync")
        got = self.on(self.E, X.sync_with, self.C.id)
        self.assertTrue(got.get("complete"), got)
        with self.w.on(self.E):
            self.assertEqual(X.pending(), [], "nothing is asked")
        self.assertEqual(self.row(self.E, uid)["hash"], c_hash)
        theirs = self.changes(self.C, uid, self.E.id)
        self.assertTrue(all(c["op"] == "adopt" and c["hash"] == c_hash for c in theirs),
                        "the computer took no change of content from the device: %r" % theirs)
        self.assertEqual(self.row(self.C, uid)["hash"], c_hash)
        self.assertEqual(self.C.read("books/english/b9/audio/ch2.mp3"), SND2)
        self.assertNotEqual([c["op"] for c in self.changes(self.E, uid)], [], "E's log knows the unit")

    def test_19b_a_computer_backup_is_what_it_always_was(self):
        import zipfile
        import shelf
        self.C.w("books/english/b9/book.json", json.dumps({"title": "T", "language": "en", "main": "main.tex"}))
        self.C.w("books/english/b9/main.tex", "\\chapter{One}\nHello.\n")
        self.C.w("books/english/b9/audio/ch1.mp3", SND1)
        with self.w.on(self.C):
            path, _name = shelf.pack("book", root=self.C.root)
        with zipfile.ZipFile(path) as zf:
            man = json.loads(zf.read(shelf.MANIFEST))
            b = zf.read([n for n in zf.namelist() if n != shelf.MANIFEST][0])
        self.assertNotIn("held_without", man)
        self.assertEqual(man["shape"], "full")
        self.assertIn(SND1[:64], b, "a computer's backup carries its recordings")


if __name__ == "__main__":
    unittest.main()
