#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Two REAL installs, paired over real TLS, syncing through the real exchange.

Lane A (pairing, transport) was tested with a dummy op and lane B (the
exchange) through an in-process fake of the transport.  This is the two
together, with nothing faked: each install is a serve.py process in its own
temporary tree (tests/sync_harness.py), they pair through the Settings ->
Devices routes, and a change made through an ordinary page route on one --
a studio document, the theme -- must arrive on the other by itself: the
change's debounce, the pull, the nudge that makes the partner pull back.
And back the other way: an edit on B reaches A, A's old version kept for a day.

The rules (lane C, lib/syncrules.py), with the two computers kept APART by
freezing one process (SIGSTOP: a computer that answers nothing, as a
partner that went to sleep does) while the other is edited, then the other
way round, then both thawed.  Sync asks no questions (a0.8.0):
  * a document edited on both -> the newer change everywhere, the older kept
    for a day and as a diff file where it was replaced, one line on Devices;
  * a document deleted on A -> deleted on B too, unasked, kept there for a day;
  * a deck deleted on A while B studied it (the resurrection of 2026-12-04: A
    was left with a lone schedule file, and a question per exercise) -> the
    whole deck back on both, one line;
  * make this computer identical: the summary, then A takes B's state;
  * an editor opening on B is offered A's newer version, and takes it;
  * the delete box's two buttons: what it offers, and "Remove from this
    device only".
"""
import atexit
import glob
import http.client
import json
import os
import shutil
import signal
import sqlite3
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_sync_pairing import Install  # noqa: E402

WAIT = 150         # seconds for a change to travel: a 5 s debounce, a pull, a nudge


def ask(inst, method, route, body=None):
    c = http.client.HTTPConnection("127.0.0.1", inst.port, timeout=30)
    try:
        origin = "http://localhost:%d" % inst.port
        c.request(method, route, body=json.dumps(body) if body is not None else None,
                  headers={"Content-Type": "application/json", "Origin": origin,
                           "Referer": origin + "/", "Host": "localhost:%d" % inst.port})
        r = c.getresponse()
        raw = r.read()
        try:
            return r.status, json.loads(raw or b"{}")
        except ValueError:
            return r.status, raw[:200]
    finally:
        c.close()


def sources(inst):
    return sorted(glob.glob(os.path.join(inst.tree, "library", "*", "*", "source.md")))


def until(what, test, said=None):
    """test() true -> its value; else, after WAIT s, a failure naming `what` (and said(), what the sides hold)."""
    end = time.time() + WAIT
    while time.time() < end:
        got = test()
        if got:
            return got
        time.sleep(0.5)
    raise AssertionError("waited %d s: %s%s" % (WAIT, what, (" -- %s" % (said(),)) if said else ""))


def rules(inst, do, **kw):
    st, out = ask(inst, "POST", "/settings/api/devices/rules", dict(kw, do=do))
    assert st == 200, (st, out)
    return out


def text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def make_doc(inst, md):
    before = set(sources(inst))
    st, out = ask(inst, "POST", "/studio/api/docs", {"markdown": md})
    assert st in (200, 201), out
    made = sorted(set(sources(inst)) - before)
    assert len(made) == 1, made
    return made[0]


def edit_doc(inst, path, md):
    doc_id = os.path.basename(os.path.dirname(path))
    st, out = ask(inst, "PUT", "/studio/api/docs/%s" % doc_id, {"markdown": md})
    if st == 405:
        st, out = ask(inst, "POST", "/studio/api/docs/%s" % doc_id, {"markdown": md})
    assert st == 200, out


def unit_of(inst, path):
    rel = os.path.relpath(os.path.dirname(path), os.path.join(inst.tree, "library"))
    return "doc:" + rel.replace(os.sep, "/")


def logged(inst, uid):
    """`uid`'s row in `inst`'s change log -> (seq, deleted, hash), or None: what the log has recorded, read from its
    file (the state the rules decide by -- never a time slept on)."""
    try:
        c = sqlite3.connect("file:%s?mode=ro" % os.path.join(inst.tree, "config", "sync", "log.sqlite"), uri=True,
                            timeout=30)
        try:
            r = c.execute("SELECT seq, deleted, hash FROM units WHERE unit = ?", (uid,)).fetchone()
        finally:
            c.close()
    except sqlite3.Error:
        return None
    return tuple(r) if r else None


def logged_like(inst, pattern):
    """The units of `inst`'s change log whose id is LIKE `pattern`, alive -> [uid]."""
    try:
        c = sqlite3.connect("file:%s?mode=ro" % os.path.join(inst.tree, "config", "sync", "log.sqlite"), uri=True,
                            timeout=30)
        try:
            return [r[0] for r in c.execute("SELECT unit FROM units WHERE unit LIKE ? AND deleted = 0", (pattern,))]
        finally:
            c.close()
    except sqlite3.Error:
        return []


def synced(inst):
    """One sync of `inst` with its partner, started now (Settings -> Devices, "Sync now") and waited for to its end:
    what a check of "it stays settled" follows, instead of a few seconds slept."""
    before = time.time()
    st, out = inst.dev("sync-now", {})
    assert st == 200, (st, out)

    def done():
        st, ov = inst.dev("overview")
        ps = list((((ov or {}).get("status") or {}).get("partners") or {}).values())
        return bool(ps) and all(p.get("state") != "running" and (p.get("last_ok") or 0) >= before for p in ps)
    until("a sync of %s to its end" % os.path.basename(inst.tree), done)


def freeze(inst):
    os.kill(inst.proc.pid, signal.SIGSTOP)


def thaw(inst):
    os.kill(inst.proc.pid, signal.SIGCONT)


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="sync-e2e-")
        # a run stopped from outside (a timeout's SIGTERM) still ends through tearDownClass: servers stopped, trees
        # removed; a SIGKILL cannot be caught, and there the servers die with this process (Install's PDEATHSIG)
        def stopped(*_):
            cls.tearDownClass()
            os._exit(143)                         # not sys.exit: unittest would take SystemExit for a test's error
        signal.signal(signal.SIGTERM, stopped)
        atexit.register(cls.tearDownClass)
        cls.A = Install(cls.base, "A")
        cls.B = Install(cls.base, "B")
        try:
            cls.A.wait()
            cls.B.wait()
            st, offer = cls.A.dev("pair-start")
            assert st == 200, offer
            st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
        except Exception:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for i in (getattr(cls, "A", None), getattr(cls, "B", None)):
            if i:
                i.stop()
        if os.environ.get("KEEP_SYNC_E2E"):
            print("trees kept in", cls.base)
        else:
            shutil.rmtree(cls.base, ignore_errors=True)

    def test_1_a_document_made_on_A_arrives_on_B_and_an_edit_on_B_comes_back(self):
        md = "---\ntitle: Sync by itself\nlanguage: italian\n---\n\n# Sync by itself\n\nUna frase.\n"
        st, out = ask(self.A, "POST", "/studio/api/docs", {"markdown": md})
        self.assertIn(st, (200, 201), out)
        made = sources(self.A)
        self.assertEqual(len(made), 1, made)
        rel = os.path.relpath(made[0], self.A.tree)
        there = os.path.join(self.B.tree, rel)
        until("the document on B", lambda: os.path.isfile(there))
        with open(there, encoding="utf-8") as f, open(made[0], encoding="utf-8") as g:
            self.assertEqual(f.read(), g.read())
        # an edit on B, through B's own route, comes back to A
        doc_id = os.path.basename(os.path.dirname(there))
        edited = md.replace("Una frase.", "Una frase, cambiata su B.")
        st, out = ask(self.B, "PUT", "/studio/api/docs/%s" % doc_id, {"markdown": edited})
        if st == 405:
            st, out = ask(self.B, "POST", "/studio/api/docs/%s" % doc_id, {"markdown": edited})
        self.assertEqual(st, 200, out)

        def back():
            with open(made[0], encoding="utf-8") as f:
                return "cambiata su B" in f.read()
        until("B's edit on A", back)
        kept = glob.glob(os.path.join(self.A.tree, "config", "sync", "kept", "**"), recursive=True)
        self.assertTrue([k for k in kept if os.path.isfile(k)], "A's old version is kept for a day")

    def test_2_a_setting_changed_on_A_arrives_on_B(self):
        st, out = ask(self.A, "POST", "/__prefs", {"settings": {"parseh_theme": {"v": "dark"}}, "by": "e2e"})
        self.assertEqual(st, 200, out)

        def theme():
            try:
                with open(os.path.join(self.B.tree, "config", "prefs.json"), encoding="utf-8") as f:
                    return json.load(f).get("settings", {}).get("parseh_theme", {}).get("v") == "dark"
            except (OSError, ValueError):
                return False
        until("the theme on B", theme)


    # ---------------------------------------------------------------- the rules (lane C)
    def apart(self, path_a, md_a, path_b, md_b):
        """Edit on A while B is frozen, then on B while A is frozen; both thawed.  Each change is in its own
        install's change log before that install is frozen (read from the log: the order of the two changes is
        then the order of the edits, whatever the load -- a change logged only after the thaw would be the newer)."""
        ua, ub = unit_of(self.A, path_a), unit_of(self.B, path_b)
        freeze(self.B)
        try:
            was = logged(self.A, ua)
            edit_doc(self.A, path_a, md_a)
            until("A's change in A's log", lambda: (logged(self.A, ua) or (0,))[0] > (was or (0,))[0])
            freeze(self.A)
            try:
                thaw(self.B)
                was = logged(self.B, ub)
                edit_doc(self.B, path_b, md_b)
                until("B's change in B's log", lambda: (logged(self.B, ub) or (0,))[0] > (was or (0,))[0])
            finally:
                thaw(self.A)
        finally:
            thaw(self.B)

    def shared_doc(self, title):
        md = "---\ntitle: %s\nlanguage: italian\n---\n\n# %s\n\nUna.\nDue.\n" % (title, title)
        pa = make_doc(self.A, md)
        pb = os.path.join(self.B.tree, os.path.relpath(pa, self.A.tree))
        until("%s on B" % title, lambda: text(pb) == text(pa))
        return md, pa, pb

    def test_3_edited_on_both_while_apart_the_newer_wins(self):
        md, pa, pb = self.shared_doc("Both sides")
        self.apart(pa, md.replace("Una.", "Una, scritta su A."), pb, md.replace("Due.", "Due, scritta su B."))
        uid = unit_of(self.A, pa)
        # B's change is the newer (made after A's): it wins on both, unasked
        until("B's version on A", lambda: "scritta su B" in (text(pa) or ""))
        until("the same on both", lambda: text(pa) == text(pb))
        self.assertNotIn("scritta su A", text(pa))
        line = until("the line on A", lambda: [e for e in rules(self.A, "settled")["settled"] if e["unit"] == uid])
        self.assertEqual((line[0]["what"], line[0]["here_won"]), ("newer", False))
        got = rules(self.A, "diff", id=line[0]["diff"])["text"]
        self.assertIn("Una, scritta su A.", got)
        kept = rules(self.A, "kept")["kept"]
        self.assertIn(line[0]["kept"], [k["id"] for k in kept if k["unit"] == uid and k["why"] == "newer"])
        st, ov = self.A.dev("overview")
        self.assertNotIn("questions", ov)
        synced(self.A)                           # and it stays settled, a sync each way later
        synced(self.B)
        self.assertEqual(text(pa), text(pb))
        self.assertIn("scritta su B", text(pa))

    def test_4_deletions_go_everywhere_and_an_edit_brings_a_deck_back_whole(self):
        md1, pa1, pb1 = self.shared_doc("Delete me")
        st, out = ask(self.A, "DELETE", "/studio/api/docs/%s" % os.path.basename(os.path.dirname(pa1)))
        self.assertEqual(st, 200, out)
        until("deleted on B, unasked", lambda: not os.path.exists(pb1))
        u1 = unit_of(self.A, pa1)
        self.assertIn(u1, [k["unit"] for k in rules(self.B, "kept")["kept"] if k["why"] == "deletion"])
        # THE RESURRECTION OF 2026-12-04: a deck deleted on A while B studies it
        st, d = ask(self.A, "POST", "/exercises/api/decks", {"name": "Big", "lang": "fa"})
        self.assertEqual(st, 201, d)
        folder, slug = d["deck"]["folder"], d["deck"]["slug"]
        ids = []
        for i in range(4):
            st, it = ask(self.A, "POST", "/exercises/api/decks/%s/%s/items" % (folder, slug),
                         {"markdown": ":::exercise flashcard\nfront: [w%d]{tl}\nback: m%d\n:::" % (i, i)})
            self.assertEqual(st, 201, it)
            ids.append(it["item"]["id"])
        dA, dB = (os.path.join(i.tree, "exercises", folder, slug) for i in (self.A, self.B))
        until("the deck on B", lambda: len(glob.glob(os.path.join(dB, "items", "*.json"))) == 4)
        deck = "deck:%s/%s" % (folder, slug)
        until("the deck alike in both logs", lambda: logged(self.A, deck) is not None and
              (logged(self.A, deck) or ())[2:] == (logged(self.B, deck) or ())[2:])
        synced(self.A)                           # and A has heard that B has it all
        freeze(self.B)
        try:
            st, out = ask(self.A, "DELETE", "/exercises/api/decks/%s/%s" % (folder, slug))
            self.assertEqual(st, 200, out)
            # the deletion in A's log before A sleeps: B studies a deck that A has DELETED, not one it is deleting
            until("the deletion in A's log", lambda: (logged(self.A, deck) or (0, 0))[1] == 1)
            freeze(self.A)
            try:
                thaw(self.B)
                st, out = ask(self.B, "POST", "/exercises/api/decks/%s/%s/review" % (folder, slug),
                              {"item": ids[0], "rating": "good"})
                self.assertEqual(st, 200, out)
                until("the answer in B's log", lambda: logged_like(self.B, "progress:%%%s" % ids[0]))
            finally:
                thaw(self.A)
        finally:
            thaw(self.B)

        def whole(d):
            return (os.path.isfile(os.path.join(d, "deck.json"))
                    and len(glob.glob(os.path.join(d, "items", "*.json"))) == 4
                    and os.path.isfile(os.path.join(d, "schedule", ids[0] + ".json")))
        def seen():                              # what each side holds, said when a check fails
            return {i.tree[-1]: {"files": sorted(os.path.relpath(f, d) for f in glob.glob(d + "/**", recursive=True)
                                                 if os.path.isfile(f)),
                                 "deck": logged(i, deck), "settled": [e for e in rules(i, "settled")["settled"]
                                                                       if e["unit"] == deck]}
                    for i, d in ((self.A, dA), (self.B, dB))}
        until("the whole deck back on A", lambda: whole(dA), said=seen)
        # and on B: whole already, or -- when B read A half-way through taking it back and took some exercises'
        # deletions -- by B's next sync, as every version A took back is ahead of A's deletion
        until("the whole deck on B", lambda: whole(dB), said=seen)
        line = until("one line on A", lambda: [e for e in rules(self.A, "settled")["settled"]
                                               if e["unit"] == "deck:%s/%s" % (folder, slug)])
        self.assertEqual(len(line), 1)
        self.assertEqual((line[0]["what"], line[0]["deleted_here"]), ("back", True))
        synced(self.A)                           # and it stays whole, a sync each way later
        synced(self.B)
        self.assertTrue(whole(dA) and whole(dB), seen())

    def test_5_make_this_computer_identical(self):
        md, pa, pb = self.shared_doc("Identical")
        uid = unit_of(self.A, pa)
        st, state = self.A.dev("state")
        b_id = state["partners"][0]["id"]
        # B has the document open in an editor (its lease): a sync writes nothing of it there, so A's change below
        # stays A's alone however fast the sync is -- the state the summary is about, made, never raced for
        st, lease = self.B.dev("lease-open", {"unit": uid, "holder": "e2e"})
        self.assertTrue(st == 200 and lease.get("token"), lease)
        try:
            was = logged(self.A, uid)
            edit_doc(self.A, pa, md.replace("Una.", "Una, persa su A."))
            until("A's change in A's log", lambda: (logged(self.A, uid) or (0,))[0] > (was or (0,))[0])
            before_b = text(pb)
            self.assertNotIn("persa su A", before_b)
            # made identical: A's own change is what it loses
            s = rules(self.A, "identical_summary", partner=b_id)
            self.assertIn(uid, [x["unit"] for x in s["lost"]], s)
            out = rules(self.A, "make_identical", partner=b_id)
        finally:
            self.B.dev("lease-close", {"token": lease.get("token")})
        self.assertTrue(out["ok"], out)
        self.assertEqual(text(pa), before_b)
        got = rules(self.A, "diff", id=out["diff_id"])["text"]
        self.assertIn("persa su A", got)
        self.assertIn(uid, [k["unit"] for k in rules(self.A, "kept")["kept"] if k["why"] == "identical"])
        synced(self.A)                           # and it stays so, a sync each way later
        synced(self.B)
        self.assertEqual(text(pa), before_b)
        self.assertEqual(text(pb), before_b)

    def test_6_an_editor_opening_is_offered_the_newer_version(self):
        md, pa, pb = self.shared_doc("Offered")
        uid = unit_of(self.A, pa)
        # another editor of it is open on B (its lease): no sync writes A's change there meanwhile, so the editor
        # opening next is the one to be offered it -- the state, made, never raced for
        st, lease = self.B.dev("lease-open", {"unit": uid, "holder": "e2e"})
        self.assertTrue(st == 200 and lease.get("token"), lease)
        try:
            was = logged(self.A, uid)
            edit_doc(self.A, pa, md.replace("Una.", "Una, nuova su A."))
            until("A's change in A's log", lambda: (logged(self.A, uid) or (0,))[0] > (was or (0,))[0])
            self.assertNotIn("nuova su A", text(pb))
            st, got = ask(self.B, "POST", "/settings/api/devices/other-version", {"unit": uid})
            self.assertEqual(st, 200, got)
            self.assertEqual([o["state"] for o in got["others"]], ["newer"], got)
        finally:
            self.B.dev("lease-close", {"token": lease.get("token")})
        st, out = ask(self.B, "POST", "/settings/api/devices/take-version",
                      {"unit": uid, "partner": got["others"][0]["partner"]})
        self.assertEqual(st, 200, out)
        until("A's version on B", lambda: "nuova su A" in (text(pb) or ""))

    def test_7_the_delete_box_offers_this_device_only(self):
        md, pa, pb = self.shared_doc("Only here")
        uid = unit_of(self.A, pa)
        synced(self.A)                           # a sync after the take: B's agreement recorded on A
        st, got = ask(self.A, "POST", "/settings/api/devices/delete-choice", {"unit": uid})
        self.assertEqual(st, 200, got)
        self.assertEqual(len(got["partners"]), 1, got)       # the partner's own name: B's machine name
        last = {}

        def removable():
            last["r"] = ask(self.A, "POST", "/settings/api/devices/delete-choice",
                            {"kind": "doc", "id": os.path.basename(os.path.dirname(pa))})[1]
            return last["r"] if last["r"]["here"]["ok"] else None
        try:
            got = until("removable here", removable)
        except AssertionError as e:
            raise AssertionError("%s; the last answer: %s" % (e, last.get("r"))) from None
        self.assertEqual(got["owner"], uid)
        st, out = ask(self.A, "POST", "/settings/api/devices/remove-here", {"unit": uid})
        self.assertEqual(st, 200, out)
        self.assertFalse(os.path.exists(pa))
        synced(self.A)                           # a sync each way later
        synced(self.B)
        self.assertTrue(os.path.isfile(pb), "it stays on B")
        self.assertFalse(os.path.exists(pa), "and does not come back here")


if __name__ == "__main__":
    unittest.main(verbosity=2)
