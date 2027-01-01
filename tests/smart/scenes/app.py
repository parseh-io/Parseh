# SPDX-License-Identifier: GPL-3.0-or-later
"""The app mode over the seeded device (scenes/device.py's shelf): where every page of it is, for the walks."""
import json
import os
import re

from scene import scene

SECTIONS = ("devices", "jobs", "holds", "backups", "reading", "languages", "prompts", "about")


def bare():
    """A computer, or a device, with no program beside Parseh: no LaTeX, no ffmpeg, no graphics card."""
    import shutil
    import getstt
    shutil.which = lambda *_a, **_k: None
    getstt._run_probe = lambda timeout=30: {"ct2": None, "cublas": {"loads": False}, "smi": None}


def here(tree):
    """Parseh's own tools run in this process, and find the tree where a real Parseh would have them find it."""
    import inproc
    from unittest import mock
    from door import ROOT
    real, lib = os.path.realpath, str(tree / "root" / "lib")            # (a link to the checkout's, which a tool looks past)

    def run(script, args=(), cwd=None, timeout=None, env=None, **_k):
        with mock.patch.dict(os.environ, env or {}), mock.patch("scratch.ROOT", str(tree / "root")), mock.patch("os.path.realpath", lambda p, **k: str(p) if str(p).startswith(lib) else real(p, **k)):
            return inproc.run_main(str(script).replace(str(ROOT / "lib"), lib), args, cwd)
    inproc.run_python = run


FIRST = {}


def door(t, app=False):
    """A function test's door, all its stores in the test's own folder: a test before it in the same process had them in its."""
    import books
    import getarasaac
    import glosscorpus
    import glosslexicon
    import lmlikelihoodconfig
    import stores
    import texts
    stores.put_back()
    for m, names in ((books, ["BOOKS_DIR"]), (getarasaac, ["ARASAAC_DIR"]), (glosscorpus, ["CORPUS_DIR", "LEXICON_DIR"]), (glosslexicon, ["LEXICON_DIR"]), (texts, ["STORE"])):
        for n in names:
            setattr(m, n, FIRST.setdefault((m.__name__, n), getattr(m, n)))
    d = t.door(app=app)
    bare()
    import getstt
    import make_index
    getstt.STT_DIR = str(t.tmp / "stt")
    make_index._reader_meta_folder = lambda: str(t.tmp / ".cache" / "reader-meta")
    lmlikelihoodconfig.CONFIG = t.tmp / "config" / "lm-likelihood.json"
    return d


def phone(s):
    """The app mode's door."""
    import appmode
    s.door(app=True)
    bare()
    (s.tree / "inbox").mkdir(exist_ok=True)
    appmode._STATE["inbox"] = str(s.tree / "inbox")                # the folder the app's share receiver writes into


def note(s, reader):
    """A note in the reader's third gap, made by the route its + asks."""
    book = reader[:reader.index("/reader/")]
    at = re.findall(r'class="gap[^"]*"[^>]*data-at="([^"]+)"', s.doors.get(reader).text)[2]
    r = s.doors.post(book + "/notes/api/marks", {"side": "before", "kind": "sub", "at": at, "target": "en"}).json
    if not r.get("ok"):
        raise AssertionError("no note was made: %s" % r)
    return book + "/notes/doc/" + r["note"]["id"]


def everywhere(s):
    """-> {a page's name: its address}, every page the app mode draws."""
    m = s.made()
    en, fa = m["decks"]["en"], m["decks"]["fa"]
    deck = "/exercises/deck/%(folder)s/%(slug)s/"
    at = {"the hub": "/", "the books": "/m/books/", "the videos": "/m/videos/", "the decks": "/exercises/", "the documents": "/studio/",
          "the words": "/words/", "the words, every language": "/words/?all", "a pair of words": "/words/it-en/", "a word": "/words/it-en/word/cane",
          "studying words": "/words/it-en/study", "Your words": "/words/it-en/list", "Review later": "/later/", "the licences": "/licences/",
          "Settings": "/m/settings/", "a deck": deck % en, "studying": deck % en + "study", "cramming": deck % en + "cram",
          "studying Persian": deck % fa + "study", "the player": "/youtube/v/%s/" % m["video"], "the prompt page": "/studio/prompt",
          "add a book": "/m/books/add/", "add a recording": "/m/books/add/recording/", "add a video": "/m/videos/add/",
          "add a document": "/m/docs/add/", "add exercises": "/m/decks/add/", "Not on this device": m["unbuilt"] + "/"}
    at.update(("Settings · " + x, "/m/settings/%s/" % x) for x in SECTIONS)
    at.update(("a reader (%s)" % c, m["readers"][c]) for c in ("fa", "en", "ja", "ar"))
    for name, d in zip(("Persian ", ""), m["docs"]):
        at["a %sdocument" % name] = "/studio/doc/" + d["id"]
        at["the %seditor" % name] = "/studio/doc/%s/edit" % d["id"]
    r = s.doors.post("/texts/api/new", {"text": "Il gatto dorme. Il cane abbaia.", "code": "it", "gloss": "en", "title": "Una passeggiata"})
    at.update({"the dictionary": "/dictionary/", "a language's dictionary": "/dictionary/fa/", "the texts": "/texts/", "a text": "/texts/%(folder)s/%(id)s/" % r.json["text"],
               "the names of a video": "/names/video/%s/" % m["video"], "the names of a book": "/names" + m["readers"]["en"].replace("/books/", "/book/").replace("/reader", "")})
    at["a note"] = note(s, m["readers"]["en"])
    at["a note's edit"] = at["a note"] + "/edit"
    [f] = s.tree.glob("root/youtube/videos/*/%s/video.json" % m["video"])
    f.write_text(json.dumps(dict(json.loads(f.read_text(encoding="utf-8")), channel="Street talks"), ensure_ascii=False), encoding="utf-8")
    at["a channel"] = "/m/videos/street-talks/"
    return at


@scene("app", shelf="device")
def app(s):
    phone(s)
    import nastaliqwords
    s.note("nastaliq", [w for _k, w in nastaliqwords.WORDS])
    s.note("at", everywhere(s))
    # the kinds of page the app may show (lib/appframe.py), those it sends to a mobile page of their own and the guide aside
    import appframe
    plain = lambda x: re.sub("[()]", "", x)
    sent = [plain(rx.pattern) for rx, _to in appframe._TO_MOBILE]
    s.note("kinds", [p for p in appframe.PAGES if plain(p) not in sent and "/guide" not in p])
    s.opens("/")


def pair(name="Study desk"):
    """A computer this device is paired with, as config/peers.json keeps it."""
    import syncpeer
    with open(syncpeer.store(), "w", encoding="utf-8") as f:
        json.dump({"format": syncpeer.FORMAT, "partners": {"p1": {"name": name}}}, f)


@scene("app/a paired computer", shelf="device")
def paired(s):
    phone(s)
    pair()
    s.note("at", everywhere(s))
    s.opens("/")


@scene("app/results", shelf="device")
def results(s):
    """A review made on a paired computer and taken in; its two results are news when the test says."""
    phone(s)
    s.note("at", everywhere(s))
    import serve
    job = {"state": "done", "asked_at": 1, "at": 2, "taken_by": "desk", "taken_by_name": "Desk computer"}
    changed = [{"n": n, "fa": "cane", "before": {"en": "that is barking"}, "after": {"en": "that barks"}, "why": "the relative clause"} for n in (1, 2, 3)]
    serve.Handler._review_sent = lambda self, *_a: self.send_json({
        "ok": True, "device": True, "say": "Prepared on a computer.", "glossed": 3, "marked": 3, "recorded": 3, "chunks": 3, "tokens": 900, "own": 3,
        "sends": [{"id": "desk", "name": "Desk computer"}],
        "prepare_job": dict(job, result={"chunks": 3, "part": "the whole book", "folder": "/a/folder/review/book", "request": "Parseh request"}),
        "take_job": dict(job, result={"line": "3 changed", "changed": changed})})


@results.later("two results")
def come(_s):
    import syncjobs
    for k, do in (("a", "prepare"), ("b", "take")):
        syncjobs._doc()["asked"][k * 24] = {"id": k * 24, "kind": "review", "state": "done", "at": ord(k), "asked_at": 1, "taken_by_name": "Desk computer",
                                           "title": "cane", "args": {"do": do}, "news": True, "drops": []}


# ------------------------------------------------------------------------------- the next launch (lib/lastknown.py)
@scene("app/the next launch", shelf="device")
def launched(s):
    """A device paired with a computer, with a pack of Italian words: the same Parseh, before and after a new launch."""
    phone(s)
    pair("Study desk")
    import contextlib
    import io
    import app_device
    import prefs
    import syncexchange
    import syncpeer
    with contextlib.redirect_stdout(io.StringIO()):
        app_device.words_pack(str(s.tree / "corpus" / "it-en.words.db"), 8)
    prefs.all_of(seed_app_theme=True)
    # what a drawing of the last launch may never say: it could be reached, it was syncing
    was = syncexchange.status
    syncexchange.status = lambda *a, **k: dict(was(*a, **k), partners={"p1": {"state": "running", "last_ok": 1768464000.0}})
    syncpeer._SEEN["p1"] = (0, True)


@launched.later("a new launch")
def again(s):
    """Nothing of the last launch is left but what its files hold."""
    import lastknown
    lastknown.reset()
    return (s.tree / "config" / "lastknown.json").exists()


@scene("app/the studio still loading", shelf="device")
def loading(s):
    phone(s)
    for path in ("/exercises/", "/exercises/api/decks"):
        s.doors.get(path)
    import serve
    s.was = serve.studio_ready, serve.studio_started

    def never():
        raise RuntimeError("a page waited for the studio to start")
    serve.studio_ready, serve.studio_started = lambda: False, never


@loading.later("the studio has loaded")
def loaded(s):
    import serve
    serve.studio_ready, serve.studio_started = s.was


# ------------------------------------------------------------------------------- what is open over a reader or a player
@scene("app/a computer that glosses", shelf="device")
def glosses(s):
    """A paired computer that says it can gloss; the reader's first chunk is one Parseh was not sure of."""
    phone(s)
    pair("Study desk")
    import glossdoubt
    import syncjobs
    syncjobs.who_can = lambda kind, _args: [{"id": "p1", "name": "Study desk", "reachable": True, "can": True, "accepts": True, "levels": ["dictionary"]}]
    glossdoubt.marks = lambda *_a: {"ok": True, "pending": 0, "credits": [], "chunks": {"0": {"why": [
        "two dictionaries disagree about the meaning of this word, and the translation has neither of the two meanings"]}}}
    s.note("at", everywhere(s))


@glosses.later("the computer is at it")
def at_it(_s):
    """The job this device asked, taken by the computer, which says how far it is."""
    import syncjobs
    [job] = syncjobs._doc()["asked"].values()
    job.update(state="taken", taken_by="p1", taken_by_name="Study desk", say="on Study desk: glossing chunks 0 to 14 of the book, 3 of 15 done")
    return syncjobs.view(job["id"])


# ------------------------------------------------------------------------------- the device's own Settings (/m/settings/)
CODE, AT = "K7QM2X", "192.168.1.40:7654"


@scene("app/settings", shelf="device")
def settings(s):
    """A device not paired yet, and a computer at AT that shows CODE: what the network would carry between them is its answer
    here (lib/syncpeer.py _pair_call); nothing is synced."""
    phone(s)
    here(s.tree)
    import base64
    import serve
    import syncpeer
    der = b"the certificate of the study desk"
    s.called = []

    def call(host, port, me, _deadline, _timeout):
        s.called.append({"at": "%s:%s" % (host, port), "code": me["code"], "name": me["name"], "port": me["port"]})
        if "%s:%s" % (host, port) != AT:
            raise syncpeer.Unreachable("nothing answered at %s:%s" % (host, port))
        if me["code"] != CODE:
            return 403, {"ok": False, "error": "That is not the code this computer shows."}, der
        pem = "-----BEGIN CERTIFICATE-----\n%s\n-----END CERTIFICATE-----\n" % base64.b64encode(der).decode()
        return 200, {"ok": True, "protocol": syncpeer.protocol(), "install": "d" * 32, "name": "Study desk", "cert": pem, "names": []}, der
    syncpeer._pair_call = call
    syncpeer.ON_PAIRED[:] = []
    import syncid
    cert = syncid.paths()["cert"]
    if not os.path.exists(cert):                    # made by openssl at the first start of a Parseh
        os.makedirs(os.path.dirname(cert), exist_ok=True)
        with open(cert, "w", encoding="ascii") as f:
            f.write("a certificate")
    s.note("payload", "parseh-pair:%s?code=%s&fp=%s&at=10.0.0.9:7654,%s" % (syncpeer.protocol(), CODE, syncpeer._fp_der(der), AT))
    s.got = []

    def start(kind, key):
        s.got.append([kind, key])
        serve.DICT_JOBS[key] = {"state": "running", "running": True, "line": "fetching", "done": 3, "total": 10}
        return {"ok": True}, 200
    serve.reading_start = start
    s.opens("/m/settings/")


@settings.later("who was called")
def called(s):
    import syncpeer
    return {"calls": s.called, "partners": [p["name"] for p in syncpeer.partners()]}


@settings.later("what was fetched")
def fetched(s):
    return s.got


@settings.later("the dictionary has come")
def come_in(_s):
    import serve
    for job in serve.DICT_JOBS.values():
        job.update(state="done", running=False, line="done")


@settings.later("sync settled a document")
def settled(s):
    pair("Study desk")
    import syncrules
    syncrules.note_settled("p1", {"what": "newer", "unit": "studio:" + s.made()["docs"][0]["id"], "title": "Notes from the train"})


@settings.later("paired")
def paired_now(_s):
    pair("Study desk")


@settings.later("a draft is typed")
def typed(_s):
    import drafts
    drafts.put("markdown:one", "being typed")


@settings.later("the draft is gone")
def untyped(_s):
    import drafts
    drafts.drop("markdown:one")


@settings.later("the draft")
def the_draft(_s):
    import drafts
    return (drafts.get("markdown:one") or {}).get("value")


@scene("app/the walk of the shelves", shelf="device")
def walking(s):
    """The start's walk of the shelves is not over: whether a backup is owed is not known yet."""
    phone(s)
    from concurrent.futures import Future
    import appsettings
    import synclog
    s.walk = Future()
    synclog.initial_inventory = lambda *_a, **_k: s.walk
    appsettings.WALK_WAIT = 0
    appsettings.reminder = lambda *_a, **_k: ({"warn": True, "said": appsettings.NO_BACKUP, "shelves": ["studio"]} if s.walk.done()
                                              else {"warn": False, "said": "", "shelves": []})
    s.opens("/")


@walking.later("another start")
def again_(s):
    from concurrent.futures import Future
    s.walk = Future()


@walking.later("the walk is over")
def walked(s):
    s.walk.set_result(None)


@scene("app/a count", shelf="device")
def count(s):
    """How common each meaning is: counted on the computer Parseh runs on, or sent to a paired one."""
    phone(s)
    pair("Study desk")
    import glosscount
    import serve
    import syncjobs
    s.at = "running"
    s.sent = None

    def state(code, gloss, device=False):
        t = {"state": s.at, "line": "Counting", "done": 3, "total": 10} if s.at else None
        return {"code": code, "gloss": gloss, "what": "What it is.", "about": "", "can": True, "device": device and s.sent is not None,
                "task": t if s.sent is None else None, "done": None if s.at else {"when": "today"}}
    glosscount.state = state
    syncjobs.who_can = lambda *_a: [{"id": "p1", "name": "Study desk", "can": True}]
    syncjobs.latest_asked = lambda *_a, **_k: s.sent or None

    def lend(self, *_a, **_k):
        s.sent = {"id": "x", "state": "taken", "say": "counting", "taken_by_name": "Study desk"}
        return self.send_json({"ok": True, "lent": True, "job": {"id": "x"}}, 202)
    serve.Handler._lend = lend


@count.later("it is to be sent")
def to_send(s):
    s.at, s.sent = "", {}


@count.later("the count is over")
def counted(s):
    if s.sent:
        s.sent.update(state="done", result={"words": 12})
    s.at = ""


for _theme in ("dark", "auto"):
    @scene("app/%s chosen" % _theme, shelf="device")
    def chosen(s, theme=_theme):
        """The person's choice is kept by Parseh; the WebView is a new one and knows nothing of it."""
        phone(s)
        import prefs
        prefs.set_settings({"parseh_theme": {"v": theme, "at": 5}}, "Phone")
        s.opens("/")


@scene("app/a computer")
def computer(s):
    s.door()
    s.opens("/")


@scene("app/every bar", shelf="device")
def bars(s):
    """Every page of the app, and of each the scripts a browser waits for before it draws (hub-bars.py)."""
    phone(s)
    from urllib.parse import urljoin, urlsplit
    written = ["/lib/%s.js" % n for n in ("parseh", "pagezoom", "explain", "guidelink", "devkit", "appbar")]       # written into the page where the parser is
    waits, at = {}, everywhere(s)
    for name, url in at.items():
        html = s.doors.get(url).text
        head = re.findall(r'<script([^>]*)src="([^"]+)"([^>]*)>', html[:html.lower().index("</head>")])
        waits[name] = written + [urlsplit(urljoin("http://x" + url, src)).path for a, src, b in head if not re.search(r"\b(defer|async)\b", a + b)]
    s.note("at", at)
    s.note("waits", waits)
    s.opens("/")
