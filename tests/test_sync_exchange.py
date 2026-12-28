# SPDX-License-Identifier: GPL-3.0-or-later
"""The exchange of sync (lib/syncexchange.py, lane B; docs/sync.md).

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_exchange.py

Two temporary installs (tests/syncfake.py) wired together in one process,
each with its own shelves, config stores and change log, written through the
real modules (the studio store, the decks, the clip tray, prefs):

  * one-side changes travel both ways, with no question, for a studio
    document with a picture, a deck's exercise, a video's files, a clip and a
    setting; a second sync moves nothing; the version replaced is kept for a day;
  * a file the receiver already has (in any unit) is never sent;
  * a transfer cut off halfway leaves the receiver untouched, and the next
    sync goes on from the chunk it reached; a write cut off by a crash is
    finished by recover(), recorded as the partner's version;
  * a unit an editor holds waits, and comes once the editor closes;
  * a change on both sides and a deletion are left untouched on both sides
    and listed in pending(); a rule given in RULES settles one;
  * a left-out book is listed by elsewhere() and fetched on demand;
  * the scheduler: at start, after a change here, when a partner comes
    back, never two syncs with one partner at once;
  * batched (a0.8.0): a deck of 250 new exercises comes in a handful of calls
    (sync.units, sync.blobs), and from an older partner that knows neither,
    one call per unit and per file, as before.
"""
import json
import os
import random
import sys
import threading
import time
import unittest

import syncfake                 # noqa: E402
from syncfake import World      # noqa: E402
import clips                    # noqa: E402
import decks                    # noqa: E402
import prefs                    # noqa: E402
import store                    # noqa: E402
import syncexchange as X        # noqa: E402
import synckeep                 # noqa: E402
import synclock                 # noqa: E402
import synclog                  # noqa: E402
import workstate                # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"a picture"
FLASH = ":::exercise flashcard\nfront: [گربه]{tl}\nback: cat\n:::"


def row(w, inst, uid):
    with w.on(inst):
        synclog.scan()
        return synclog.get(uid)


def units(w, inst, prefix=""):
    with w.on(inst):
        synclog.scan()
        return {r["unit"]: r["hash"] for r in synclog.rows(prefix, deleted=False)}


def video(inst, vid="v1", media=b"film" * 10, text="one\ntwo\n"):
    base = "youtube/videos/persian/%s/" % vid
    inst.w(base + "video.json", '{"title": "V"}')
    inst.w(base + "transcript.txt", text)
    inst.w(base + "annotations.json", "{}")
    inst.w(base + "media.mp4", media)
    return "video:persian/%s" % vid


def clip(inst, name="c.mp3", data=b"sound"):
    with inst.world.on(inst):
        with open(os.path.join(clips.DIR, name), "wb") as fh:
            fh.write(data)
        clips._write_json(os.path.join(clips.DIR, name + ".json"), {"lang": "fa"})
    return "clip:" + name


class Exchange(unittest.TestCase):
    def setUp(self):
        # THE BARE EXCHANGE: no rules, no hooks (lib/syncrules.py installs them in a server, and a suite run before
        # this one in the same process may have left them in: these tests are about what the exchange does alone)
        self._rules = (dict(X.RULES), list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), list(X.AFTER_PUSH))
        X.RULES.clear()
        X.RULES.update({s: X.hold for s in X.SITUATIONS})
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = [], [], [], []
        self.w = World("A", "B").__enter__()
        self.A, self.B = self.w.A, self.w.B

    def tearDown(self):
        self.w.__exit__(None, None, None)
        X.RULES.clear()
        X.RULES.update(self._rules[0])
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = self._rules[1:]

    def pull(self, into, frm, **kw):
        with self.w.on(into):
            return X.sync_from(frm.id, **kw)

    def both(self, a, b):
        with self.w.on(a):
            return X.sync_with(b.id)

    def test_something_new_here_is_told_even_in_the_partners_own_session(self):
        """A session the partner's nudge joined nudges nobody back: this side's pull is the answer.  A build made here
        (or a change) while it is still open is another matter: the partner is told, and pulls, though it has pulled in
        that session before -- else it never heard of it (test_sync_builds_end_to_end, 150 s)."""
        A, B, w = self.A, self.B, self.w
        alive, asked = threading.Event(), []
        dummy = threading.Thread(target=alive.wait, daemon=True)
        dummy.start()
        was, call = X._SCHED["thread"], X._call

        def heard(partner, op, payload=None, *a, **kw):
            if op == "sync.nudge":
                asked.append(dict(payload or {}))
                return {"ok": True, "queued": False}, None
            return call(partner, op, payload, *a, **kw)
        try:
            X._SCHED["thread"] = dummy
            X._call = heard
            for why, told in (("nudge", 0), ("sync now", 0), ("a build made here", 1), ("a change here", 1), ("nudge", 0)):
                with w.on(B):
                    s = X._open(A.id, "nudge", sid="ab" * 8, borrowed=True, started=True)
                    del asked[:]
                    X.request(A.id, why)
                    X._SCHED["wanted"].pop(A.id, None)
                    self.assertTrue(X.sync_with(A.id, why=why, session=s)["complete"])
                    self.assertEqual(len(asked), told, why)
                    if told:                                # and a partner that has pulled in this session pulls again
                        self.assertTrue(s.pulled)
                        ans, _ = X.op_nudge(A.id, dict(asked[0], session=s.sid), None)
                        self.assertTrue(ans["queued"], (why, ans))
                        self.assertFalse(X.op_nudge(A.id, {"session": s.sid}, None)[0]["queued"])
                        X._SCHED["wanted"].pop(A.id, None)
        finally:
            X._SCHED["thread"], X._call = was, call
            alive.set()
            with w.on(B):
                X.close_sessions()

    # ---------------------------------------------------------------- the order two sides' steps fall in
    def _first_sync(self, seed, older=False, build=False):
        """Two paired sides' first sync, each asking for it at once, their steps falling in the order `seed` picks: a
        side's step runs whole inside a call of the other's, as on two computers, but with no clock and no second
        process -> ({side: what it showed, one change after another}, the order, as lines)."""
        A, B, w = self.A, self.B, self.w
        pick, other = random.Random(seed), {A: B, B: A}
        shown, busy, order, asked, built = {A: [()], B: [()]}, set(), [], set(), []
        homes = {}
        for i in (A, B):
            with w.on(i):
                homes[i] = X._home()

        def look():
            for i in (A, B):
                now = {s.sid for (home, _), s in list(X._SESSIONS.items()) if home == homes[i] and not s.closed}
                now |= {f["id"] for k, (_, f) in list(workstate._remote.items()) if k[1] == other[i].id}
                if shown[i][-1] != tuple(sorted(now)):
                    shown[i].append(tuple(sorted(now)))
                    order.append("%s shows %s" % (i.name, [x[:3] for x in sorted(now)]))

        def ask(i, why):
            with w.on(i):
                X.request(other[i].id, why)
            order.append("%s asks: %s" % (i.name, why))
            look()

        def step(i):                                        # what the scheduler's worker does
            busy.add(i)
            with w.on(i):
                why = X._SCHED["wanted"].pop(other[i].id)
                order.append("%s steps: %s" % (i.name, why))
                s = X._open(other[i].id, why)
                X.sync_with(other[i].id, why=why, session=s)
                waits = [s.wait_partner] if hasattr(s, "wait_partner") else []      # as it was before
                if waits:
                    s.wait_partner = False
                X._settle(s, *waits)
            busy.discard(i)
            look()

        def wanted(i):
            return other[i].id in X._SCHED["wanted"]

        def meanwhile(caller=None, target=None, op=None, payload=None):
            if older and payload is not None:               # an older version numbers no pull back
                payload.pop("ask", None)
                payload.pop("answered", None)
            look()
            for i in pick.sample([A, B], 2):
                if i not in asked:
                    asked.add(i)
                    ask(i, "paired")
                elif wanted(i) and i not in busy and pick.random() < .35:
                    step(i)
            if build and not built and shown[A][-1] and shown[B][-1] and pick.random() < .2:
                built.append(1)
                ask(pick.choice([A, B]), "a build made here")
        alive = threading.Event()
        dummy = threading.Thread(target=alive.wait, daemon=True)
        dummy.start()
        try:
            X._SCHED.update(thread=dummy, wanted={})
            w.fail = meanwhile
            for _ in range(300):
                meanwhile()
                if not wanted(A) and not wanted(B):
                    break
        finally:
            w.fail = None
            X._SCHED.update(thread=None, wanted={})
            alive.set()
            X.close_sessions()
            workstate._remote.clear()
        return {i.name: v for i, v in shown.items()}, order

    def test_a_first_sync_shows_once_whatever_order_its_steps_fall_in(self):
        """A side that asked the partner for a pull back and took one more step meanwhile forgot that it had asked, and
        closed: the pull back then showed it again (test_sync_one_record, "went idle once", 2026-12-12)."""
        twice = []
        for seed in range(150):
            shown, order = self._first_sync(seed)
            for side, seq in shown.items():
                self.assertEqual(seq[-1], (), "%s waits for ever (order %d):\n%s" % (side, seed, "\n".join(order)))
                if seq[1:].count(()) != 1:
                    twice.append((len(order), seed, side, order))
        if twice:
            _, seed, side, order = min(twice)
            self.fail("in %d of 150 orders a side showed it again after its end; order %d, %s:\n%s" % (
                len({t[1] for t in twice}), seed, side, "\n".join(order)))

    def test_no_order_leaves_the_two_sides_waiting_for_each_other(self):
        """Each waits for the pull it asked for, never for the other's session to end: also with a build made
        meanwhile, whose nudge goes in the partner's own session, and with a partner that numbers nothing."""
        for older, build in ((False, True), (True, False), (True, True)):
            for seed in range(100):
                shown, order = self._first_sync(seed, older, build)
                for side, seq in shown.items():
                    self.assertEqual(seq[-1], (), "%s waits for ever (order %d, older %s, build %s):\n%s" % (
                        side, seed, older, build, "\n".join(order)))

    def test_a_partner_that_only_waits_does_not_keep_this_side_waiting(self):
        """A keep-alive renews this side's wait while the partner works, not while it waits too: two that waited for
        each other kept each other alive for ever."""
        with self.w.on(self.B):
            s = X._open(self.A.id, "paired", started=True)
            s.until = 1.0
            X.op_alive(self.A.id, {"session": s.sid, "phase": X._waiting(self.B.id)}, None)
            self.assertEqual(s.until, 1.0)
            X.op_alive(self.A.id, {"session": s.sid, "phase": "building"}, None)
            self.assertGreater(s.until, 1.0)
            X._close(s, tell=False)

    # ---------------------------------------------------------------- one side
    def test_one_side_both_ways_and_kept_for_a_day(self):
        A, B, w = self.A, self.B, self.w
        with w.on(A):
            meta = store.create("---\nlang: fa\n---\n# Doc\n\nسلام\n")
            img = store.save_image(meta["id"], "p.png", PNG)
            deck = decks.create_deck("Words", "fa")
            item = decks.add_item(deck["folder"], deck["slug"], FLASH)
        doc_uid = next(u for u in units(w, A, "doc:"))
        item_uid = next(u for u in units(w, A, "item:"))
        vid = video(B)
        c = clip(B)
        with w.on(B):
            prefs.set_settings({"parseh_theme": {"v": "dark", "at": time.time()}}, by="t")
        got = self.both(A, B)
        self.assertTrue(got["complete"], got)
        self.assertEqual(sorted(got["taken"]), sorted([vid, c, "setting:parseh_theme"]))
        self.assertTrue(got["nudged"]["ok"] and got["nudged"]["complete"], got["nudged"])
        ua, ub = units(w, A), units(w, B)
        self.assertEqual(ua, ub)                                     # the same hashes on both
        for uid in (doc_uid, item_uid, vid, c, "setting:parseh_theme", "deck:" + item_uid[5:].rsplit("/", 1)[0]):
            self.assertIn(uid, ub)
            self.assertEqual(row(w, A, uid)["vv"], row(w, B, uid)["vv"], uid)
        self.assertEqual(B.read("markdown/library/" + doc_uid[4:] + "/images/" + img), PNG)
        with w.on(A):
            self.assertEqual(prefs.settings()["parseh_theme"]["v"], "dark")
        # a second sync moves nothing
        again = self.both(A, B)
        self.assertEqual((again["taken"], again["blobs"]["chunks"]), ([], 0))
        # changed on B only -> A takes it; A's old version kept for a day
        with w.on(B):
            decks.update_item(deck["folder"], deck["slug"], item["id"],
                              FLASH.replace("cat", "a cat"))
            prefs.set_settings({"parseh_theme": {"v": "light", "at": time.time() + 1}}, by="t")
        old = A.read("exercises/" + item_uid[5:].rsplit("/", 1)[0] + "/items/%s.json" % item["id"])
        got = self.pull(A, B)
        deck_uid = "deck:" + item_uid[5:].rsplit("/", 1)[0]          # the deck's "updated" moved too
        self.assertEqual(sorted(got["taken"]), sorted([deck_uid, item_uid, "setting:parseh_theme"]))
        self.assertIn(b"a cat", A.read("exercises/" + item_uid[5:].rsplit("/", 1)[0]
                                       + "/items/%s.json" % item["id"]))
        with w.on(A):
            self.assertEqual(prefs.settings()["parseh_theme"]["v"], "light")
            kept = {e["unit"]: e for e in synckeep.entries()}
            self.assertEqual((kept[item_uid]["why"], kept[item_uid]["partner"]), ("incoming", B.id))
            with open(os.path.join(synckeep.kept_dir(), kept[item_uid]["id"], "files", "items",
                                   "%s.json" % item["id"]), "rb") as fh:
                self.assertEqual(fh.read(), old)
            self.assertEqual(kept["setting:parseh_theme"]["value"]["v"], "dark")
            # the version taken is the partner's, not a change made here
            self.assertEqual(synclog.get(item_uid)["vv"], {A.id: 1, B.id: 1})   # A's count not moved
        self.assertEqual(units(w, A), units(w, B))

    def test_a_file_both_have_is_not_sent(self):
        A, B, w = self.A, self.B, self.w
        data = os.urandom(300 * 1024)
        X.CHUNK = 64 * 1024
        c = clip(A, "big.mp3", data)
        video(B, "v9", media=data)                 # the same bytes, in another unit, on B
        got = self.pull(B, A)
        self.assertEqual(got["taken"], [c])
        self.assertEqual(got["blobs"]["local"], 1)                   # the media, copied here
        self.assertEqual(got["blobs"]["bytes"], len(B.read("clips/big.mp3.json")))   # only the JSON came
        self.assertEqual(B.read("clips/big.mp3"), data)
        # the same book on both from one zip: agreement, nothing moves
        for inst in (A, B):
            inst.w("books/persian/b/book.json", '{"t": 1}')
            inst.w("books/persian/b/ch.tex", "same")
        got = self.pull(B, A)
        self.assertIn("book:persian/b", got["adopted"])
        self.assertEqual(got["blobs"]["chunks"], 0)
        self.assertIn("book:persian/b", self.pull(A, B)["adopted"])   # and A takes the merged vector
        self.assertEqual(row(w, B, "book:persian/b")["vv"], row(w, A, "book:persian/b")["vv"])
        self.assertEqual(self.pull(B, A)["adopted"], [])

    # ---------------------------------------------------------------- cut off
    def test_cut_off_halfway_then_resumed(self):
        A, B, w = self.A, self.B, self.w
        X.CHUNK = 64 * 1024
        media = os.urandom(16 * 64 * 1024)
        vid = video(A, "v2", media=media)
        import hashlib
        sha = hashlib.sha256(media).hexdigest()
        n = {"blobs": 0, "cut": True}

        def fail(caller, target, op, payload):
            if op == "sync.blob" and payload["sha"] == sha:
                n["blobs"] += 1
                if n["cut"] and n["blobs"] > 5:
                    raise syncfake.Unreachable("the link dropped")
        w.fail = fail
        got = self.pull(B, A)
        self.assertFalse(got["complete"])
        self.assertIn("Unreachable", got["error"])
        self.assertFalse(os.path.exists(B.p("youtube/videos/persian/v2")))   # nothing half-written
        self.assertIsNone(row(w, B, vid))
        with w.on(B):
            part = [f for f in os.listdir(os.path.join(synclog.home(), "incoming")) if f.endswith(".part")]
            self.assertEqual(len(part), 1)
            self.assertEqual(os.path.getsize(os.path.join(synclog.home(), "incoming", part[0])),
                             5 * 64 * 1024)
        n.update(cut=False, blobs=0)
        got = self.pull(B, A)
        self.assertTrue(got["complete"], got)
        self.assertEqual(got["taken"], [vid])
        self.assertEqual(n["blobs"], 11)                              # from where it stopped
        self.assertEqual(B.read("youtube/videos/persian/v2/media.mp4"), media)
        self.assertEqual(units(w, A), units(w, B))
        with w.on(B):
            self.assertEqual(os.listdir(os.path.join(synclog.home(), "incoming")), [])

    def test_one_partner_cannot_sweep_another_partners_staged_blob(self):
        import hashlib
        from pathlib import Path
        from unittest.mock import patch
        media = b"the first partner's reader recording"
        sha = hashlib.sha256(media).hexdigest()
        video(self.A, "staging", media=media)
        row(self.w, self.A, "video:persian/staging")
        with self.w.on(self.B):
            older = X.Pull(self.A.id)
            paths = older.stage({"media.mp4": sha})
            # A calls-only device finishes its own upload while the first
            # partner's pull still needs its checked file for placement.
            got = X.sync_upload("phone", {}, {})
            self.assertTrue(got["complete"], got)
            self.assertEqual(Path(paths[sha]).read_bytes(), media)
            # If another sender was told this file is already here, its send
            # must still be able to apply after the last pull cleans up.
            payload = {"infos": {"video:persian/staging": {"ok": True, "files": {"media.mp4": sha}}}}
            needed, _ = X.op_need("sender", payload, None)
            self.assertEqual(needed["blobs"], [])
            with patch("os.link", side_effect=OSError("no hard links")):
                needed, _ = X.op_need("another", payload, None)
            self.assertEqual(needed["blobs"], [])
            self.assertEqual(Path(X._uploads("another"), sha).read_bytes(), media)
            del older
            X.sync_upload("phone", {}, {})
            self.assertFalse(os.path.exists(paths[sha]))
            sender = X.Pull("sender", X._Upload("sender", {}, {}))
            self.assertEqual(Path(sender.stage({"media.mp4": sha})[sha]).read_bytes(), media)

    def test_an_already_staged_write_recovers_an_interrupted_partner_first(self):
        from unittest.mock import patch
        first = video(self.A, "interrupted", media=b"first media")
        second = video(self.A, "forwarded", media=b"second media")
        row(self.w, self.A, first)
        with self.w.on(self.B):
            source = X.Pull(self.A.id)
            # Another partner already got past its initial recovery and
            # staged this second unit, which the source had shared with it.
            forwarded = source.info(second)
            source.stage(forwarded["files"])
            other = X.Pull("phone")
            other.infos[second] = forwarded
            other.stage(forwarded["files"])
            with patch.object(X, "_place", side_effect=InterruptedError("cut during placement")):
                with self.assertRaises(InterruptedError):
                    source.take(first)
            self.assertTrue(os.path.isfile(X._journal()))
            self.assertEqual(other.take(second), "taken")
            self.assertEqual(self.B.read("youtube/videos/persian/interrupted/media.mp4"), b"first media")
            self.assertEqual(self.B.read("youtube/videos/persian/forwarded/media.mp4"), b"second media")
            self.assertFalse(os.path.exists(X._journal()))

    def test_a_write_cut_off_by_a_crash_is_finished(self):
        A, B, w = self.A, self.B, self.w
        vid = video(A, "v3")
        video(B, "v3", text="old\n")
        self.pull(B, A)                       # both sides changed: held; make B's the old version of A's
        with w.on(B):
            X.clear_pending(vid)
        # start again cleanly: B gets A's v3, then A changes it
        import shutil
        shutil.rmtree(B.p("youtube/videos/persian/v3"))
        with w.on(B):
            synclog.scan()
            synclog.forget(vid)
        self.pull(B, A)
        A.w("youtube/videos/persian/v3/transcript.txt", "new\nlines\n")
        A.w("youtube/videos/persian/v3/video.json", '{"title": "V2"}')

        class Crash(Exception):
            pass
        real, n = X._place, {"k": 0}

        def place(src, dst):
            n["k"] += 1
            if n["k"] == 2:
                raise Crash()
            return real(src, dst)
        X._place = place
        try:
            with self.assertRaises(Crash):
                self.pull(B, A)
        finally:
            X._place = real
        with w.on(B):
            self.assertTrue(os.path.isfile(os.path.join(synclog.home(), "applying.json")))
        got = self.pull(B, A)                  # recover() first: the write finished, as A's version
        self.assertTrue(got["complete"])
        self.assertEqual(B.read("youtube/videos/persian/v3/transcript.txt"), b"new\nlines\n")
        self.assertEqual(B.read("youtube/videos/persian/v3/video.json"), b'{"title": "V2"}')
        self.assertEqual(row(w, B, vid)["vv"], row(w, A, vid)["vv"])
        self.assertNotIn(B.id, row(w, B, vid)["vv"])

    def test_a_refused_write_does_not_hold_up_the_next_units(self):
        """An apply that ends in Failed fails its unit alone: its journal goes,
        the good unit of the same run is taken, and the next run takes it."""
        from unittest.mock import patch
        bad = video(self.A, "bad", media=b"bad media")
        good = video(self.A, "good", media=b"good media")
        real = X._apply

        def apply(u, info, *r, **k):
            if u.id == bad:
                raise X.Failed("%s: written, but it does not match the partner's version" % u.id)
            return real(u, info, *r, **k)
        with self.w.on(self.B):
            with patch.object(X, "_apply", apply):
                out = X.sync_from(self.A.id)
            self.assertEqual(list(out["failed"]), [bad])
            self.assertEqual(out["taken"], [good])
            self.assertFalse(os.path.exists(X._journal()))
            out = X.sync_from(self.A.id)
            self.assertEqual((out["failed"], out["taken"]), ({}, [bad]))
            self.assertTrue(out["complete"])

    def test_a_journal_that_can_never_finish_is_dropped(self):
        """A journal for a unit this Parseh does not know (or damaged) is not
        kept to refuse every later write."""
        good = video(self.A, "good2", media=b"good media")
        with self.w.on(self.B):
            os.makedirs(os.path.dirname(X._journal()), exist_ok=True)
            with open(X._journal(), "w") as fh:
                json.dump({"unit": "nosuchkind:zz", "info": {}, "staged": {}}, fh)
            out = X.sync_from(self.A.id)
            self.assertEqual((out["failed"], out["taken"]), ({}, [good]))
            self.assertFalse(os.path.exists(X._journal()))
            with open(X._journal(), "w") as fh:
                fh.write("{not json")
            self.assertIsNone(X.recover())
            self.assertFalse(os.path.exists(X._journal()))

    def test_a_cut_write_an_editor_holds_waits_alone(self):
        """A cut write whose unit an editor opened since waits for that editor,
        set aside; the other units are written meanwhile, and it is finished
        once the editor closes."""
        from unittest.mock import patch
        first = video(self.A, "cut", media=b"first media")
        with self.w.on(self.B):
            source = X.Pull(self.A.id)
            with patch.object(X, "_place", side_effect=InterruptedError("cut during placement")):
                with self.assertRaises(InterruptedError):
                    source.take(first)
            self.assertTrue(os.path.isfile(X._journal()))
        tok = synclock.open_editor(first, "studio")
        try:
            later = video(self.A, "later", media=b"later media")
            got = self.pull(self.B, self.A)
            self.assertIn(later, got["taken"])
            self.assertEqual(got["waiting"], [first])
            self.assertEqual(self.B.read("youtube/videos/persian/later/media.mp4"), b"later media")
            with self.w.on(self.B):
                self.assertFalse(os.path.exists(X._journal()))
                self.assertEqual(len(X._parked()), 1)
        finally:
            synclock.close_editor(tok)
        with self.w.on(self.B):
            self.assertEqual(X.recover(), first)
            self.assertEqual(X._parked(), [])
        self.assertEqual(self.B.read("youtube/videos/persian/cut/media.mp4"), b"first media")

    def test_a_long_write_does_not_hold_up_another_partners_have(self):
        """With no journal, recover() and so sync.have never wait for the apply
        lock a film's copy holds."""
        video(self.A, "v1")
        done = []
        with self.w.on(self.A):
            home = synclog.home()

        def have():
            with self.w.on(self.A):
                done.append(X.op_have("phone", {}, b"")[0]["ok"])
        with X._APPLY_LOCK:                        # a write placing a film for another partner
            with self.w.on(self.A):
                self.assertFalse(os.path.exists(os.path.join(home, "applying.json")))
            t = threading.Thread(target=have)
            t.start()
            t.join(5)
            alive = t.is_alive()
        t.join(10)
        self.assertFalse(alive, "sync.have waited for the apply lock")
        self.assertEqual(done, [True])

    def _works(self, inst, fn):
        """fn() run while every change of inst's live sync record is noted -> [fields]."""
        import workstate
        with self.w.on(inst):
            home = synclog.home()
        seen, real = [], workstate._changed

        def changed():
            real()
            seen.extend(dict(f) for tree, f in workstate._active.values() if tree == home and f["what"] == "sync")
        workstate._changed = changed
        try:
            fn()
        finally:
            workstate._changed = real
        return seen

    def test_an_older_install_whose_last_run_failed_is_not_at_its_first(self):
        """An a0.7.1 run row has no first_complete; one that failed is not a
        first sync when this side holds the partner's versions already."""
        video(self.A, "v1")
        self.assertTrue(self.pull(self.B, self.A)["complete"])
        with self.w.on(self.B), X._LOCK:
            X._db().execute("INSERT OR REPLACE INTO runs VALUES (?,?)", (self.A.id, json.dumps(
                {"partner": self.A.id, "taken": [], "complete": False, "error": "the partner does not answer",
                 "at": time.time()})))
        video(self.A, "v2")
        seen = self._works(self.B, lambda: self.pull(self.B, self.A))
        self.assertTrue(seen)
        self.assertEqual({f.get("first") for f in seen}, {False})
        # a partner never synced with is at its first
        with self.w.on(self.B), X._LOCK:
            X._db().execute("DELETE FROM runs")
        seen = self._works(self.B, lambda: self.pull(self.B, self.A))
        self.assertEqual({f.get("first") for f in seen}, {True})

    def test_resuming_belongs_to_the_item_it_resumed(self):
        """A file continued from its part says "Resuming" for its own item, not
        for every item after it."""
        import hashlib
        video(self.A, "a0", media=b"zero media")
        self.pull(self.B, self.A)                              # not the first sync
        media = b"film one" * 20
        video(self.A, "a1", media=media)
        video(self.A, "a2", media=b"film two" * 20)
        with self.w.on(self.B):
            with open(os.path.join(X._incoming(), hashlib.sha256(media).hexdigest() + ".part"), "wb") as fh:
                fh.write(media[:10])
        seen = self._works(self.B, lambda: self.pull(self.B, self.A))
        got = {(f["done"], f.get("resumed")) for f in seen if f.get("phase") == "receiving"}   # a1 is 1, a2 is 2
        self.assertIn((1, True), got)
        self.assertIn((2, False), got)
        self.assertNotIn((2, True), got, got)

    # ---------------------------------------------------------------- waits
    def test_a_unit_an_editor_holds_waits(self):
        A, B, w = self.A, self.B, self.w
        c = clip(A, "e.mp3", b"one")
        self.pull(B, A)
        clip(A, "e.mp3", b"two")
        tok = synclock.open_editor(c, "studio")
        got = self.pull(B, A)
        self.assertEqual(got["waiting"], [c])
        self.assertEqual(B.read("clips/e.mp3"), b"one")
        with w.on(B):
            self.assertEqual([(p["unit"], p["situation"]) for p in X.pending()], [(c, "editing")])
        synclock.close_editor(tok)
        got = self.pull(B, A)
        self.assertEqual(got["taken"], [c])
        self.assertEqual(B.read("clips/e.mp3"), b"two")
        with w.on(B):
            self.assertEqual(X.pending(), [])

    def test_both_sides_wait_untouched_and_a_deletion_is_taken(self):
        A, B, w = self.A, self.B, self.w
        vid = video(A, "v4", text="base\n")
        c = clip(A, "d.mp3", b"keep")
        with w.on(A):
            prefs.set_settings({"bk_rate": {"v": 1.0, "at": time.time()}}, by="t")
        self.both(A, B)
        A.w("youtube/videos/persian/v4/transcript.txt", "A's\n")
        B.w("youtube/videos/persian/v4/transcript.txt", "B's\n")
        with w.on(A):
            clips.delete("d.mp3")
            prefs.set_settings({"bk_rate": {"v": 1.5, "at": time.time() + 1}}, by="t")
        with w.on(B):
            prefs.set_settings({"bk_rate": {"v": 0.5, "at": time.time() + 2}}, by="t")
        got = self.both(B, A)
        # a0.8.0: a deletion of a unit untouched here is taken like any change, never held (kept for a day)
        self.assertEqual(sorted(got["held"]), sorted([vid, "setting:bk_rate"]))
        self.assertEqual(got["taken"], [c])
        self.assertEqual(A.read("youtube/videos/persian/v4/transcript.txt"), b"A's\n")
        self.assertEqual(B.read("youtube/videos/persian/v4/transcript.txt"), b"B's\n")
        self.assertFalse(os.path.exists(B.p("clips/d.mp3")))
        with w.on(B):
            self.assertIn(c, [e["unit"] for e in synckeep.entries() if e["why"] == "deletion"])
            self.assertEqual(sorted((p["unit"], p["situation"]) for p in X.pending()),
                             sorted([(vid, "both"), ("setting:bk_rate", "setting")]))
            self.assertEqual(float(prefs.settings()["bk_rate"]["v"]), 0.5)
        with w.on(A):
            self.assertEqual(sorted(p["unit"] for p in X.pending()), sorted([vid, "setting:bk_rate"]))
            self.assertEqual(float(prefs.settings()["bk_rate"]["v"]), 1.5)
        # a rule in RULES settles a case: take the partner's
        seen = []

        def take_theirs(case):
            seen.append((case.unit, case.situation, sorted(case.staged())))
            return "taken" if case.take() else X.HELD
        was = X.RULES["both"]
        X.RULES["both"] = take_theirs
        try:
            got = self.pull(B, A)
        finally:
            X.RULES["both"] = was
        self.assertEqual(seen, [(vid, "both", ["annotations.json", "media.mp4", "transcript.txt",
                                               "video.json"])])
        self.assertEqual(B.read("youtube/videos/persian/v4/transcript.txt"), b"A's\n")
        with w.on(B):
            self.assertEqual(sorted(p["unit"] for p in X.pending()), ["setting:bk_rate"])
            self.assertIn(vid, [e["unit"] for e in synckeep.entries()])

    # ---------------------------------------------------------------- holding
    def test_left_out_is_elsewhere_and_fetched(self):
        A, B, w = self.A, self.B, self.w
        for slug in ("b1", "b2"):
            A.w("books/persian/%s/book.json" % slug, '{"t": "%s"}' % slug)
            A.w("books/persian/%s/ch.tex" % slug, "text " + slug)
        A.w("books/persian/b1/markdown/fa/n1/source.md", "a note")
        A.w("books/turkish/t1/book.json", "{}")
        with w.on(B):
            X.set_holding(languages=["turkish"], units=["book:persian/b1"])
        got = self.pull(B, A)
        self.assertEqual(got["taken"], ["book:persian/b2"])
        self.assertFalse(os.path.exists(B.p("books/persian/b1")))
        with w.on(B):
            self.assertEqual(sorted((e["unit"], e["partners"][0]) for e in X.elsewhere()),
                             sorted([("book:persian/b1", A.id), ("book:turkish/t1", A.id),
                                     ("note:book/persian/b1/fa/n1", A.id)]))
            got = X.fetch("book:persian/b1", A.id)
            self.assertEqual(sorted(got["taken"]), ["book:persian/b1", "note:book/persian/b1/fa/n1"])
            self.assertEqual(sorted(e["unit"] for e in X.elsewhere()), ["book:turkish/t1"])
            self.assertTrue(X.holds("book:persian/b1"))
            self.assertFalse(X.holds("book:turkish/t1"))
        self.assertEqual(B.read("books/persian/b1/markdown/fa/n1/source.md"), b"a note")
        A.w("books/persian/b1/ch.tex", "changed")                      # fetched: held from then on
        self.assertEqual(self.pull(B, A)["taken"], ["book:persian/b1"])

    # ---------------------------------------------------------------- when it runs
    def test_never_two_at_once(self):
        lock = X._plock(self.A.id)
        lock.acquire()
        try:
            got = X.sync_from(self.A.id, wait=False)
        finally:
            lock.release()
        self.assertTrue(got["busy"])

    # ---------------------------------------------------------------- batched (a0.8.0)
    N = 250

    def _big_deck(self):
        with self.w.on(self.A):
            deck = decks.create_deck("Big", "fa")
            for i in range(self.N):
                decks.add_item(deck["folder"], deck["slug"],
                               ":::exercise flashcard\nfront: [w%d]{tl}\nback: m%d\n:::" % (i, i))
        return deck

    def _ops(self, caller):
        out = {}
        for c, t, op in self.w.calls:
            if c == caller:
                out[op] = out.get(op, 0) + 1
        return out

    def test_a_big_deck_comes_in_a_handful_of_calls(self):
        self._big_deck()
        del self.w.calls[:]
        got = self.pull(self.B, self.A)
        self.assertTrue(got["complete"], got)
        self.assertEqual(len([u for u in got["taken"] if u.startswith("item:")]), self.N)
        ops = self._ops("B")
        self.assertEqual(ops.get("sync.unit", 0), 0, ops)
        self.assertEqual(ops.get("sync.blob", 0), 0, ops)
        self.assertLessEqual(ops.get("sync.units", 0), 3, ops)       # 251 descriptions, 200 a call
        self.assertLessEqual(ops.get("sync.blobs", 0), 3, ops)
        self.assertLessEqual(sum(ops.values()), 10, ops)
        self.assertEqual(units(self.w, self.A), units(self.w, self.B))

    def test_an_older_partner_is_asked_one_at_a_time(self):
        self._big_deck()
        for op in ("sync.units", "sync.blobs"):                       # as a Parseh before a0.8.0: no such operation
            self.w.routes.ROUTES.pop(op)
        del self.w.calls[:]
        got = self.pull(self.B, self.A)
        self.assertTrue(got["complete"], got)
        ops = self._ops("B")
        self.assertEqual(ops.get("sync.units"), 1, "asked once, then never again in that pull")
        self.assertNotIn("sync.blobs", ops)
        self.assertGreaterEqual(ops.get("sync.unit", 0), self.N)
        self.assertEqual(units(self.w, self.A), units(self.w, self.B))

    def test_scheduler(self):
        A, B, w = self.A, self.B, self.w
        runs, live, most = [], {"n": 0}, {"n": 0}
        guard = threading.Lock()

        def fake_sync_with(pid, why="", session=None):        # a0.7.5: the scheduler hands its session
            with guard:
                live["n"] += 1
                most["n"] = max(most["n"], live["n"])
                runs.append((pid, why))
            time.sleep(0.15)
            with guard:
                live["n"] -= 1
        real = X.sync_with
        X.sync_with = fake_sync_with
        try:
            with w.on(B):
                X.start(tick=0.02, change_debounce=0.1)

                def wait_for(cond, t=3.0):
                    end = time.time() + t
                    while time.time() < end and not cond():
                        time.sleep(0.01)
                    return cond()
                self.assertTrue(wait_for(lambda: (A.id, "start") in runs))
                for _ in range(5):                                   # sync now, many times: one at a time
                    X.request(A.id, "sync now")
                    time.sleep(0.01)
                # the change after them: one made while a "sync now" still waits is that sync's to bring over, and no
                # other is asked for (request() keeps the first reason)
                self.assertTrue(wait_for(lambda: (A.id, "sync now") in runs and not X._SCHED["wanted"] and not live["n"]))
                prefs.set_settings({"bk_gap": {"v": 1, "at": time.time()}}, by="t")
                synclog.flush()                                      # what synclog's own thread does
                self.assertTrue(wait_for(lambda: (A.id, "a change here") in runs))
                w.reachable[A.id] = False
                self.assertTrue(wait_for(lambda: X._SCHED["reach"].get(A.id) is False), "seen away before it is back")
                w.reachable[A.id] = True
                self.assertTrue(wait_for(lambda: (A.id, "reachable") in runs))
                self.assertTrue(X.status()["running"])
                X.stop()
                self.assertFalse(X.status()["running"])
        finally:
            X.sync_with = real
        self.assertEqual(most["n"], 1)
        self.assertIn((A.id, "sync now"), runs)

    def test_a_change_a_sync_has_already_brought_over_asks_for_no_other(self):
        """The scheduler asks for a sync CHANGE_DEBOUNCE after a change made here; one asked for something else (a
        pairing) that brought it over meanwhile is enough (tests/test_sync_one_record.py: the pages said the sync
        over, then running again with nothing in it)."""
        A, B, w = self.A, self.B, self.w

        def put(v):
            with w.on(B):
                seq = synclog.last_seq()
                prefs.set_settings({"bk_gap": {"v": v, "at": time.time()}}, by="t")
                synclog.flush()
                return seq
        since = put(1)
        with w.on(B):
            self.assertEqual(X._untold(since), [A.id], "a change A does not have")
        self.assertTrue(self.both(B, A)["complete"])
        self.assertTrue(self.both(B, A)["complete"])          # B sees that A holds it
        with w.on(B):
            self.assertEqual(X._untold(since), [], "A has it, and agreed since it was made")
        put(2)
        with w.on(B):
            self.assertEqual(X._untold(since), [A.id], "a later change of the same thing")
        with w.on(B):
            meta = store.create("---\nlang: fa\n---\n# Doc\n\nسلام\n")
            synclog.flush()
        self.both(B, A)
        self.both(B, A)
        with w.on(B):
            since = synclog.last_seq() - 1
            self.assertEqual(X._untold(since), [], "the document is on A")
            md = os.path.join(store.doc_dir(meta["id"]), "document.md")
            with open(md, "a", encoding="utf-8") as fh:
                fh.write("\nخداحافظ\n")
            self.assertEqual(X._untold(since), [A.id], "an edit made in another program, which logged nothing")
        with w.on(B):
            since = synclog.last_seq()
            store.delete(meta["id"])
            synclog.flush()
            self.assertGreater(synclog.last_seq(), since)
            self.assertEqual(X._untold(since), [A.id], "a deletion is always asked for")
            uid = next(u for u in units(w, B, "setting:bk_gap"))
            h = synclog.get(uid)["hash"]
            with X._LOCK:
                X._db().execute("UPDATE agreed SET at=0 WHERE unit=?", (uid,))
            self.assertEqual([p for p, _ in X.agreed(uid, h)], [A.id])
            at = next(c["seq"] for c in reversed(synclog.changes_since(0)) if c["unit"] == uid)
            self.assertEqual(X._untold(at - 1), [A.id], "an agreement older than the change says nothing of it")


if __name__ == "__main__":
    unittest.main()
