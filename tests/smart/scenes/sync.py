# SPDX-License-Identifier: GPL-3.0-or-later
"""How things stand for the pages of computers together (page/sync-*.mjs): two computers and a device paired with this one, none of which
answers, and what an earlier sync left.  What sync itself does is in fn/sync-*.py: here what it settled is given (tests/syncrules_fake.py),
so that the page can be seen saying each of them."""
import json
import time

from scene import scene, shelf

BELL = "---\ntitle: The bell\nsubtitle:\nnote:\nlang: en\ntarget: fa\n---\n\nHello.\n\nThe bell rang twice.\n"
BOOK = '<!doctype html><html><head><meta charset="utf-8"><title>Demo book</title><script src="/lib/parseh.js"></script></head><body><h1>Demo book</h1></body></html>'
ID = "0123456789abcdef" * 2


@shelf("identity")
def identity(tree):
    """This computer's number and its key, which a program makes."""
    from pathlib import Path
    import prefs
    import syncid
    (Path(tree) / "config/sync").mkdir(parents=True)
    (Path(tree) / "config/sync/identity.json").write_text(json.dumps({"format": 1, "install": ID, "name": "testbox", "created": time.time() - 86400, "key": None, "machine": {"id": "0" * 64, "host": "oldbox"}}))
    was, prefs.STORE = prefs.STORE, str(Path(tree) / "config/prefs.json")
    syncid.ensure()
    prefs.STORE = was


def paired(s, app=False, more=0):
    now = time.time()
    who = lambda pid, name, **kw: {"id": pid, "name": name, "cert": "", "fingerprint": "ab" * 32, "protocol": 2, "addresses": ["127.0.0.1:9"], "last_ok": None, "paired": now - 86400, "last_seen": None, **kw}
    (s.tree / "config/peers.json").write_text(json.dumps({"format": 1, "partners": {p["id"]: p for p in (
        who("p-laptop", "laptop", device={"send_only": False, "holds_little": True}), who("p-desk", "desk", removed_you={"at": now - 3600, "by": "desk"}),
        who("p-phone", "phone", addresses=[], last_seen=now - 7200, device={"send_only": True, "holds_little": True, "calls_only": True}))}}))
    s.door(app=app)
    s.doors.serve.RUN["port"] = 0                              # (a save on Network moves no server: there is none)
    import decks
    import store
    import syncexchange
    import syncjobs
    import syncrules
    import syncrules_fake as R
    doc = store.create(BELL)
    deck = decks.create_deck("Words", "fa")
    (s.tree / "root/books/persian/demo").mkdir(parents=True)
    (s.tree / "root/books/persian/demo/index.html").write_text(BOOK)
    s.doc, unit = doc["id"], "doc:persian/" + doc["id"]
    R.seed(str(s.tree / "fake-diffs"), doc=unit, book="book:persian/demo")
    job = lambda i, kind, title, state, ago, **kw: {"id": i, "kind": kind, "title": title, "unit": None, "args": {}, "state": state, "say": "", "reason": "", "at": now - ago, "inputs": {}, "outputs": {}, "result": None, "taken_by": None, "asked_of": None, **kw}
    with syncjobs._LOCK:
        syncjobs._doc()["asked"]["j1"] = job("j1", "transcribe", "Transcribe the interview", "waiting", 60)
        syncjobs._doc()["doing"]["j2"] = job("j2", "book-build", "Build Demo book", "done", 3600, asked_by="p-laptop", asked_by_name="laptop")
    syncjobs._caps_here = lambda: {"whisper": ["base"], "latex": True, "aligners": [], "analyzers": [], "gpu": False, "compilers": ["lualatex"]}
    R.SETTLED.extend({"id": "m%d" % i, "what": "newer", "unit": "doc:persian/more-%d" % i, "title": "Note %d" % (i + 1), "partner": "p-laptop", "partner_name": "laptop", "at": now - 3600 * (i + 1), "here_won": True} for i in range(more))
    for n, f in vars(R).items():
        if callable(f) and n != "seed":
            setattr(syncrules, n, f)
    syncexchange._partners = lambda: []                         # (nobody is there to be called)
    import synclog
    import syncunits
    syncunits.configure(books=s.tree / "root/books", videos=s.tree / "root/youtube/videos", library=s.tree / "library", exercises=s.tree / "exercises", **{k: s.tree / k for k in ("anki", "clips", "words", "texts")})
    synclog.scan()
    s.unit = unit
    for k, v in (("doc", doc["id"]), ("unit", unit), ("deck", deck.get("path") or "%s/%s" % (deck["folder"], deck["slug"])), ("id", ID)):
        s.note(k, v)


@scene("sync/devices", shelf="identity")
def devices(s):
    paired(s)
    s.opens("/settings/devices/")


@devices.later("both computers fetch from each other")
def both(s):
    import workstate
    s.work = workstate.Work("sync", "p-laptop", phase="receiving", direction="receiving", kind="book", title="The book coming in", done=1, total=2, partner_name="laptop")
    workstate.remote_chunk("p-laptop", "sending", {"kind": "book", "title": "The book going out", "done": 1, "total": 1}, 1 << 20, 4 << 20)


@devices.later("both are done")
def both_done(s):
    import workstate
    s.work.close()
    workstate.remote_end("p-laptop", "sending")


@devices.later("a sync begins to write the document")
def writes(s):
    import synclock
    s.held = synclock.sync_write(s.unit)
    s.held.__enter__()


@devices.later("the document is written")
def written(s):
    s.held.__exit__(None, None, None)


@scene("sync/devices, on a device", shelf="identity")
def on_a_device(s):
    paired(s, app=True, more=4)
    s.opens("/m/settings/devices/")
