# SPDX-License-Identifier: GPL-3.0-or-later
"""THE APP'S SETTINGS, THE SERVER'S SIDE (lib/appsettings.py): when a backup is asked for, what a backup brought in holds, the
levels, the first colours, and that every page of Settings finds the files and the pages it names.  The pages: page/settings-*.mjs."""
import contextlib
import io
import json
import os
import re
import sqlite3
import threading
import time
import zipfile
from concurrent.futures import Future
from unittest import mock

import fn
from fn import test
from scene import LOADED

APP = LOADED["app"]

DAY, NOW = 86400.0, 1800000000.0


def zipped(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data if isinstance(data, (bytes, str)) else json.dumps(data))
    return str(path)


def inside(files):
    b = io.BytesIO()
    zipped(b, files)
    return b.getvalue()


def refused(do, *a):
    try:
        do(*a)
    except ValueError as e:
        return str(e)
    return None


@test("when a backup is asked for")
def _(t):
    APP.door(t, app=True)
    import appsettings
    import backupdays

    def r(made, days):
        got = appsettings.reminder(now=NOW, made=made, days=dict({k: None for k in ("book", "video", "studio", "decks", "settings", "everything")}, **days))
        return [got["warn"], got.get("shelves") if got["warn"] else None, got.get("said") or ""]
    t.eq(r({}, {})[0], False, "nothing made here: nothing said")
    got = r({"studio": NOW - 60}, {})
    t.eq([got[:2], "No backup yet" in got[2]], [[True, ["studio"]], True], "something made, never backed up")
    t.eq(r({"studio": NOW - 40 * DAY}, {"studio": NOW - 30 * DAY})[0], False, "a backup newer than what was made")
    t.eq(r({"studio": NOW - DAY}, {"studio": NOW - 10 * DAY})[0], False, "made since, and the backup is recent")
    got = r({"studio": NOW - DAY, "book": NOW - 50 * DAY}, {"studio": NOW - 23 * DAY, "book": NOW - 23 * DAY})
    t.eq([got[:2], "Last backup" in got[2]], [[True, ["studio"]], True], "made since, and the backup is old: that shelf alone")
    backupdays.mark("everything", at=NOW - 2 * DAY)
    t.eq(appsettings.reminder(now=NOW, made={"decks": NOW - DAY})["warn"], False, "a backup of everything counts for every shelf")


@contextlib.contextmanager
def walking(walk, **more):
    """Sync's walk of the shelves as the test says it is; no computer paired unless told."""
    import appsettings
    import synclog
    with mock.patch.object(synclog, "initial_inventory", return_value=walk), mock.patch.object(appsettings, "_partners", return_value=more.get("partners", [])):
        yield appsettings


@test("the hub's door while the shelves are still read")
def _(t):
    APP.door(t, app=True)
    import syncid
    import synclog
    walk = Future()
    waited, walk.result = [], lambda *a: waited.append(1)
    with walking(walk) as A, mock.patch.object(syncid, "install_id", side_effect=lambda *a, **k: waited.append("identity")):
        for f in os.listdir(synclog.home()) if os.path.isdir(synclog.home()) else ():
            os.unlink(os.path.join(synclog.home(), f))
        synclog.close()
        door = A.hub_door()
        t.eq(['href="/m/settings/"' in door, "data-settings-backup-pending data-count-placeholder=" in door, waited], [True, True, []], "a new device's hub leaves the reminder a place, and waits for nothing")
        # the change log's file is there and another thread holds it: the place is drawn all the same
        os.makedirs(synclog.home(), exist_ok=True)
        db = sqlite3.connect(os.path.join(synclog.home(), synclog.DB_NAME), check_same_thread=False)
        db.execute("BEGIN EXCLUSIVE")
        got = []
        th = threading.Thread(target=lambda: got.append(A.hub_door()))
        th.start()
        th.join(1)
        db.close()
        th.join()
        t.eq(["data-settings-backup-pending" in x for x in got], [True], "nor for the change log, while it is being made")
        synclog._db()
        t.eq(["data-settings-backup-pending" in A.hub_door(), waited], [True, []], "made and empty, it is still a place left open")
    with walking(Future()) as A:
        synclog._db().execute("INSERT INTO changes (unit,op,install,vv,at) VALUES (?,?,?,?,?)", ("doc:mine", "add", syncid.install_id(), "{}", NOW))
        door = A.hub_door()
        t.eq(['class="tag app-warn" data-settings-backup data-settings-backup-pending>' in door, "No backup yet of what you made here" in door], [True, True], "what is already known is said at once")
    synclog.close()


@test("what Settings says before and after the shelves are read")
def _(t):
    APP.door(t, app=True)
    walk = Future()
    with walking(walk) as A, mock.patch.object(A, "_made_since", side_effect=lambda: {"studio": NOW - 60} if walk.done() else {}):
        s = A.summary(NOW)
        t.eq([s["pending"], s["backup"]["warn"]], [True, False], "while they are read it answers, and says it does not know yet")
        walk.set_result([])
        s = A.summary(NOW)
        t.eq([s["pending"], s["backup"]["warn"], s["backup"]["said"]], [False, True, "No backup yet of what you made here"], "read, it says what is missing")


@test("the last good sync is kept while another runs")
def _(t):
    APP.door(t, app=True)
    import lastknown
    import syncexchange
    done, state = Future(), {"state": "done", "last_ok": NOW - 600}
    done.set_result([])
    with walking(done, partners=[{"id": "pc", "name": "the desk"}]) as A, mock.patch.object(syncexchange, "status", side_effect=lambda: {"partners": {"pc": dict(state)}}):
        ask = lambda: A.api("GET", A.API + "summary", {}, None)[1]["partners"]
        t.eq(ask(), [{"id": "pc", "name": "the desk", "last_ok": NOW - 600}], "the computer and when it last synced")
        state.update(state="running", last_ok=None)
        t.eq(ask()[0]["last_ok"], NOW - 600, "a sync that runs has no time yet: the last good one stands")
        t.eq(lastknown.recall("settings-summary")["answer"]["partners"][0]["last_ok"], NOW - 600, "and is what the next launch is told")


@test("a backup brought in says what it is")
def _(t):
    APP.door(t, app=True)
    import appsettings as A
    z = zipped(t.tmp / "e.zip", {
        "parseh-everything.json": {"format": "parseh-everything/1", "files": {"books.zip": {}, "studio.zip": {}, "decks.zip": {}, "settings.zip": {}, "cards/x.json": {}}},
        "books.zip": inside({"parseh-shelf.json": {"kind": "book", "items": [{"a": 1}, {"b": 2}]}}),
        "studio.zip": inside({"fa/doc-1/meta.json": "{}", "en/doc-2/meta.json": "{}", "en/doc-3/meta.json": "{}"}),
        "decks.zip": inside({"english/x/deck.json": "{}"}), "settings.zip": b"x", "cards/x.json": "{}"})
    got = A.identify(z)
    t.eq([got["kind"], got["holds"], got["left_out"]], ["everything", "2 books, 3 documents, 1 deck and your settings", ["the Anki card store"]], "a backup of everything is said with what it holds, and what a device leaves out")
    for kind, files in {"settings": {"parseh-config.json": "{}"}, "video": {"parseh-shelf.json": {"kind": "video", "items": [1]}}, "book": {"parseh-shelf.json": {"kind": "book", "items": []}},
                        "decks": {"a/b/deck.json": "{}"}, "studio": {"a/b/meta.json": "{}"}}.items():
        t.eq(A.identify(zipped(t.tmp / (kind + ".zip"), files))["kind"], kind, "each kind is told apart: " + kind)
    (t.tmp / "n.zip").write_bytes(b"not a zip")
    t.has(refused(A.identify, str(t.tmp / "n.zip")) or "", "not a zip", "a file that is no zip is refused in words")
    t.has(refused(A.identify, zipped(t.tmp / "o.zip", {"hello.txt": "x"})) or "", "not a backup Parseh makes", "and a zip that is no backup")


def ended(A, tid):
    for _k in range(200):
        got = A.task(tid)
        if got["state"] != "running":
            return got
        time.sleep(1)
    return got


@test("a backup looked at, then loaded")
def _(t):
    APP.door(t, app=True)
    import appsettings as A
    z = zipped(t.tmp / "d.zip", {"x/y/deck.json": "{}"})
    got, seen, after = A.look(z, "my-decks.zip"), [], []
    t.eq([os.path.exists(z), got["kind"], got["name"], got["holds"]], [False, "decks", "my-decks.zip", "1 deck"], "it is taken, not copied, and said")

    def clash(_path, _replace):
        raise ValueError("names clash")

    class Doors:
        restore = {"decks": lambda path, replace: seen.append((os.path.exists(path), replace)) or {"restored": ["x"]}, "studio": clash}
    end = ended(A, A.load(got["token"], True, Doors(), after.append))
    t.eq([end["state"], seen, after], ["done", [(True, True)], ["decks"]], "loaded, it goes to its own shelf, replacing as was asked")
    try:
        A.load(got["token"], False, Doors())
        again = "loaded"
    except KeyError:
        again = "refused"
    t.eq(again, "refused", "what was looked at is loaded once")
    end = ended(A, A.load(A.look(zipped(t.tmp / "s.zip", {"a/b/meta.json": "{}"}), "s.zip")["token"], False, Doors()))
    t.eq([end["state"], "names clash" in end["line"]], ["failed", True], "a load that fails says why")


@test("sizes, levels, the hub's door")
def _(t):
    d = APP.door(t, app=True)
    import appsettings as A
    for k, n in (("books", 1000), ("library", 300)):
        (t.tmp / "sizes" / k / "x").mkdir(parents=True)
        (t.tmp / "sizes" / k / "x" / "f").write_bytes(b"a" * n)
    with mock.patch.object(A, "_shelves", lambda: {k: str(t.tmp / "sizes" / k) for k in ("books", "library")}), mock.patch.object(A, "_config_size", lambda: 7):
        s = A.backup_sizes()
    t.eq([s["book"], s["studio"], s["settings"], s["everything"]], [1000, 300, 7, 1307], "how big a backup will be is what its files add up to")
    got = A.levels()
    codes = [c for c in json.loads((fn.ROOT / "lib" / "languages.json").read_text(encoding="utf-8")) if not c.startswith("_")]
    t.eq(sorted(x["code"] for x in got["languages"]), sorted(codes), "the levels are offered for each of the eleven languages")
    t.all([(x["code"], y) for x in got["languages"] for y in x["levels"]], lambda y: y[1]["key"].startswith("bk_lvl:%s:" % y[0]) and y[1]["default"], "each with the level it starts at")
    with mock.patch.object(A, "reminder", lambda *a, **k: {"warn": True, "said": "Last backup 23 days ago"}):
        door = A.hub_door()
    t.eq(['href="/m/settings/"' in door, "app-warn" in door, "Last backup 23 days ago" in door], [True, True, True], "the hub's door says the reminder")
    for path in ("/m/settings/", "/m/settings/devices/", "/m/settings/backups/", "/m/settings/api/summary", "/lib/appsettings.js", "/lib/appsettings.css"):
        t.eq(d.get(path).status, 200, "the app is given " + path)
    t.eq(d.get("/m/settings/nowhere/").status, 404, "and nothing at an address there is not")
    page = d.get("/m/settings/").text
    t.eq([x in page for x in ('data-go="devices"><span class="as-rname">Your computers</span>', 'data-go="jobs"><span class="as-rname">Work sent to a computer</span>', ">Devices<", ">Jobs<")],
         [True, True, False, False], "its parts are called by what they are to a person")
    s = d.get("/m/settings/api/summary").json
    t.eq([s["ok"], "warn" in s["backup"], "free" in s, d.get("/m/settings/api/free").json["free"] > 0], [True, True, False, True], "the room left is said by one answer, and not by two")
    r = d.ask("POST", "/m/settings/api/backup-look", b"no zip", headers={"Content-Type": "application/zip"})
    t.eq([r.status, r.json["ok"]], [400, False], "what is no backup is refused at the door")


@test("the theme goes to the paired computer")
def _(t):
    import prefs
    s = t.stand()
    s.door(app=True)
    desk = s.partner("Desk")
    prefs.set_settings({"parseh_theme": {"v": "dark", "at": int(time.time())}}, "Phone")
    s.sync()
    t.eq(desk.get("/__prefs").json["settings"].get("parseh_theme", {}).get("v"), "dark", "what was chosen on the device is the computer's too, after a sync")


@test("the first colours")
def _(t):
    d = APP.door(t, app=True)
    import prefs
    if os.path.exists(prefs.STORE):
        os.unlink(prefs.STORE)
    t.eq([prefs.app_theme(), os.path.exists(prefs.STORE)], [("sepia", 0), False], "a new device is sepia, and drawing a page writes nothing")
    t.ok(any("parseh_app_palette=sepia:0" in c for c in d.get("/").cookies), "the first page is told so before it is drawn")
    prefs.all_of(seed_app_theme=True)
    with open(prefs.STORE, encoding="utf-8") as f:
        first = json.load(f)["settings"]["parseh_theme"]
    t.eq([first["v"], first["at"]], ["sepia", 0], "after it the colours are kept, as the oldest choice there is")
    os.unlink(prefs.STORE)
    prefs.set_settings({"parseh_theme": {"v": "auto", "at": 0}}, "From the computer")
    got = prefs.all_of(seed_app_theme=True)["settings"]["parseh_theme"]
    t.eq([got["v"], got["at"], got["by"], prefs.app_theme()], ["auto", 0, "From the computer", ("auto", 0)], "a choice made elsewhere, however old, is not written over")
    d.post("/__prefs", {"settings": {"parseh_theme": {"v": "dark", "at": 123}}, "by": "Phone"})
    t.eq(d.get("/__prefs").json["settings"]["parseh_theme"], {"v": "dark", "at": 123, "by": "Phone"}, "a choice made here is kept")
    t.ok(any("parseh_app_palette=dark:123" in c for c in d.get("/").cookies), "and the next page is drawn in it")
    # a writer holds the store while it puts the new file in the old one's place: a page is drawn meanwhile
    got = []
    with prefs.LOCK:
        th = threading.Thread(target=lambda: got.append(prefs.app_theme()))
        th.start()
        th.join(1)
        with open(prefs.STORE, encoding="utf-8") as f:
            doc, st = f.read(), os.stat(prefs.STORE)
        with open(prefs.STORE + ".new", "w", encoding="utf-8") as f:
            f.write(doc.replace('"dark"', '"auto"'))
        os.utime(prefs.STORE + ".new", ns=(st.st_atime_ns, st.st_mtime_ns))
        os.replace(prefs.STORE + ".new", prefs.STORE)
        th = threading.Thread(target=lambda: got.append(prefs.app_theme()))
        th.start()
        th.join(1)
    t.eq(got, [("dark", 123), ("auto", 123)], "while the settings are written a page is drawn from the whole file that is there")


@test("every page of Settings finds what it names")
def _(t):
    d = APP.door(t)
    import latexdraw
    import settingspage
    APP.here(t.tmp)
    latexdraw.compiler = lambda *_a, **_k: None         # (what this computer has installed is not asked)
    pages, seen, missed = ["/settings/"] + [x[0] for x in settingspage.DOORS], {}, []
    for page in pages:
        r = d.get(page)
        t.eq(r.status, 200, "the page is there: " + page)
        for raw in re.findall(r'(?:href|src)="(/[^"]*)"', r.text):
            path = re.split(r"[#?]", raw)[0]
            # a shelf's Backup packs the whole shelf: it is asked by a press
            if path and not path.startswith(("//", "/settings/api/")) and not path.endswith(("/__backup", "/api/backup", "/api/export")):
                if path not in seen:
                    seen[path] = d.get(path).status
                if seen[path] != 200:
                    missed.append("%s names %s: %s" % (page, path, seen[path]))
    t.eq(missed, [], "every style, script and page it names is sent")
    t.ok(len(pages) > 8 and len(seen) > 30, "of all its pages", [len(pages), len(seen)])
    for page in ("/settings/lm-likelihood/", "/settings/about/", "/settings/speech/"):
        t.has(d.get(page).text, "/lib/settings-tools.css", "the tools' style is named by " + page)
    t.has(d.get("/settings/lm-likelihood/").text, "/guide/site/lookup-and-languages/lm-likelihood.html", "and the guide's page where it is")


@test("a backup is loaded on the computer only")
def _(t):
    import network
    d = APP.door(t)
    network.where = lambda ip, doc=None: network.LAN
    network.may_connect = network.let_in = lambda *a, **k: True
    for what in ("settings/read", "settings/apply", "everything/load"):
        r = d.post("/settings/api/backups/" + what, b"x")
        t.eq((r.status, "computer" in r.json["error"]), (403, True), "%s is refused to a device let in, in the setting's own words" % what)
    for what, name in (("settings", "parseh-settings-backup-20260115-0900.zip"), ("everything", "parseh-everything-20260115-0900.zip")):
        r = d.get("/settings/api/backups/" + what)
        t.eq((r.status, name in r.headers.get("content-disposition", "")), (200, True), "it may take the one of %s, a file named by its day" % what)


@test("the sentence model is not on a device")
def _(t):
    d = APP.door(t, app=True)
    r = d.ask("GET", "/settings/sentence-model/", headers={"Sec-Fetch-Dest": "document"})      # (as a browser opens a page)
    t.eq((r.status, "Not on this device" in r.text, "sm-get" in r.text), (404, True, False), "the computer's page is not there, and it says so")
    t.ok(d.post("/settings/api/sentence-model/get", {}).status >= 400, "nothing is installed there")
    t.ok(not any(w in d.get("/m/settings/").text.lower() for w in ("sentence model", "labse")), "and the device's own Settings do not name it")
