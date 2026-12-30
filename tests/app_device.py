#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The app launcher's two installs (tests/lib/applaunch.mjs, docs/app.md): a DEVICE
-- Parseh as the Android app will start it -- and a COMPUTER beside it to pair
with.  Internal: under tests/, which no release carries, and reachable from no
Parseh page.  Every store points into the tree (tests/mobile_harness.py ->
tests/cardkit_harness.py serve_it), never the checkout's config/.

    python3 tests/app_device.py build <tmp> empty|seeded|copy:<path>
        makes the device's tree in <tmp>:
          empty    a fresh install: nothing on the shelf
          seeded   tests/mobile_harness.py's shelf (built readers in English --
                   narrated --, Persian, Arabic, Japanese, Hindi, Chinese, an
                   unbuilt Italian; a video; three exercise decks) and two
                   studio documents, one Persian (right to left) and one English
                   with an exercise
          copy:P   a COPY of the tree at P: a launcher/harness tree (it has
                   root/) is copied whole; a Parseh checkout or install is
                   mapped (books/, youtube/videos/, markdown/library/,
                   exercises/, anki/, config/ -- copied, never linked)
        and prints one line of JSON: what is where (seeded.json, the same, is
        kept in <tmp> for the gallery).
    python3 tests/app_device.py serve <tmp> <port>
        the DEVICE's server: plain HTTP on 127.0.0.1:<port>, over the tree.
        While <tmp>/hold-answers exists the answers a page asks for at load
        wait for it (tests/app_launch.mjs), and while <tmp>/hold-studio exists
        the studio's start-up waits for it (tests/app_doors.mjs); APPDEV_TIMELINE=<file>
        writes the start's timeline there (tests/launch_timeline.py).
        The app mode is the environment's (PARSEH_APP, PARSEH_APP_KEY,
        PARSEH_APP_DEVICE, PARSEH_APP_NAME: lib/appmode.py, lane 1A; until it is merged the
        server ignores them).  APPDEV_LIMITS=1 puts a device's limits in
        (tests/app_limits.py; the caller gives the shim PATH), written down in
        <tmp>/limits.log.  The device says of itself "send only, holds little"
        (syncid.set_device) and its job switches are send on, accept off.
    python3 tests/app_device.py partner <tmp> <port>
        the COMPUTER beside it: tests/sync_harness.py's whole install over TLS
        on 127.0.0.1:<port>, both job switches on (send and accept), Whisper
        and LaTeX as this machine has them.
    python3 tests/app_device.py words-pack <path> <n> [under|over|solo]
    python3 tests/app_device.py words-pack-padded <path> <n> <MB>   (the same, <MB> of random bytes beside it)
        a Words practice pack of Italian glossed in English at <path> (tests/words_fixture.py's, with <n> words
        more), written beside it and put in place with one rename, as a computer's build does; `under` or `over`:
        its meta's per-level figures (`bands`, as the builder writes them) under or over the line of a pair with
        few sentences (lib/wordspage.py few_sentences: 18 of the 20 words of levels 1-3, or all 20)
    python3 tests/app_device.py corpus <path> <outside-json>
        a corpus of sentences at <path> (lib/corpus.py's empty one) whose meta `outside` is <outside-json>: the
        collections from outside Tatoeba it was fetched with, as lib/getcorpus.py writes them
    python3 tests/app_device.py latex-docs <tmp> <n>
        <n> studio documents more in the device's tree <tmp>, each with three LaTeX blocks and an inline mark
    python3 tests/app_device.py owner-shelf <tmp> [scale]
        a shelf the size of the owner's in the device's tree <tmp> (tests/app_doors_measure.mjs, tests/app_doors.mjs):
        6 books (820 MB of narration, times <scale>), 27 videos in 6 channels, 172 studio documents and 3 decks of
        3440 exercises
    python3 tests/app_device.py take-library <device tmp> <partner tmp> [scale]
        a computer's library of a few hundred things over several languages (a0.8.3 item 5, tests/app_takebar.mjs):
        books, videos in channels, studio documents and decks in nine languages, made in the partner's tree from the
        device's seeded book and video; `scale` multiplies the counts (1 = about 360 things)
    python3 tests/app_device.py take-add-book <partner tmp> <slug> <title> <code> <folder>
        one more book on that computer, a copy of one of its books under another slug and title
    python3 tests/app_device.py post <scheme> <port> <route> [<json>] [<key>]
        one POST to an install on 127.0.0.1 (https: its certificate is not
        checked -- it is the partner the launcher started), with the launch key
        as the cookie when given; prints {"status", "body"}.
"""
import contextlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

DOC_FA = """---
title: سلام و احوالپرسی
lang: fa
---

# سلام و احوالپرسی

[سلام! حال شما چطور است؟]{tl} — Hello! How are you?

[خوبم، ممنون. شما چطورید؟]{tl} — I am well, thank you. And you?

:::exercise single-choice
prompt: What does [ممنون]{tl} mean?
- [x] thank you
- [ ] hello
- [ ] goodbye
:::
"""
DOC_EN = """---
title: A phone lesson
lang: en
---

# A phone lesson

Some plain text to read on a device, long enough to need a second line on a phone held upright.

:::exercise single-choice
prompt: Which article goes before [apple]{tl}?
- [ ] [a]{tl}
- [x] [an]{tl}
explanation-correct: [an]{tl} comes before a vowel sound.
:::
"""


def bare(tmp):
    """The folders every install has, and the shared scripts served off the root, as in a checkout."""
    for d in ("config", "tls", "root/books", "root/youtube/videos", "library", "exercises", "anki", "tray"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    for link, to in (("root/lib", "lib"), ("root/youtube/lib", "youtube/lib")):
        if not os.path.lexists(tmp / link):
            os.symlink(str(REPO / to), str(tmp / link))


def documents(tmp, texts):
    import store
    store.LIB = tmp / "library"
    out = []
    for text in texts:
        meta = store.create(text)
        out.append({"id": meta["id"], "title": meta.get("title"), "lang": meta.get("lang")})
    return out


def copy_tree(src, tmp):
    src = Path(src).expanduser().resolve()
    if not src.is_dir():
        raise SystemExit("no such tree: %s" % src)
    if (src / "root").is_dir():
        # a launcher's or a suite's tree: copied whole, its links kept as links
        shutil.copytree(src, tmp, symlinks=True, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("downloads", "*.log", "launcher-state.json"))
        return
    # a Parseh checkout or install: its data mapped into the tree, copied
    pairs = (("books", "root/books"), ("youtube/videos", "root/youtube/videos"), ("markdown/library", "library"),
             ("exercises", "exercises"), ("anki", "anki"), ("clips", "tray"), ("config", "config"))
    for frm, to in pairs:
        if (src / frm).is_dir():
            shutil.copytree(src / frm, tmp / to, symlinks=False, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("*.part", "__pycache__"))
    # the library page of a copied shelf is the copy's own, written into the tree
    if any((tmp / "root/books").iterdir()):
        import mobile_harness
        mobile_harness.library_page(tmp / "root")


def build(tmp, kind):
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    made = {"kind": kind}
    if kind == "seeded":
        import mobile_harness
        with contextlib.redirect_stdout(io.StringIO()) as said:
            mobile_harness.build(tmp)
        made.update(json.loads(said.getvalue().strip().splitlines()[-1]))
        bare(tmp)
        made["docs"] = documents(tmp, [DOC_FA, DOC_EN])
    elif kind == "empty":
        bare(tmp)
    elif kind.startswith("copy:"):
        copy_tree(kind[5:], tmp)
        bare(tmp)
    else:
        raise SystemExit("the tree is empty, seeded or copy:<path>")
    (tmp / "seeded.json").write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(made, ensure_ascii=False))


def stand_in_minter():
    """The device's sync key pair.  The app's Python carries the `cryptography`
    wheel (lib/syncid.py says the phones' builds will); this computer's Python
    may not, and a device has no openssl.  Where `cryptography` is missing, the
    key pair is made by this computer's openssl at its full path (APPDEV_OPENSSL),
    standing in for the wheel -- written down in limits.log as such."""
    try:
        import cryptography  # noqa: F401
        return
    except ImportError:
        pass
    openssl = os.environ.get("APPDEV_OPENSSL")
    if not openssl:
        return
    import syncid
    import app_limits

    def mint(key_path, cert_path, cn):
        app_limits._note({"stand_in": "cryptography wheel", "by": openssl})
        path = os.environ["PATH"]
        os.environ["PATH"] = os.path.dirname(openssl) + os.pathsep + path
        try:
            syncid._mint_openssl(key_path, cert_path, cn)
        finally:
            os.environ["PATH"] = path
    syncid.MINTER = mint


def thread_dumps():
    """APPDEV_THREADS=<file>: every SIGUSR1 appends a stack of every thread to <file> (faulthandler: written from
    the signal handler itself, so it shows a thread holding the GIL in a loop as it is -- tests/app_latency.mjs
    sends it when a request is slow)."""
    path = os.environ.get("APPDEV_THREADS")
    if not path:
        return
    import faulthandler
    import signal
    out = open(path, "a", buffering=1)
    thread_dumps.out = out             # kept: faulthandler holds the file's number, not the file
    faulthandler.register(signal.SIGUSR1, file=out, all_threads=True, chain=False)


def tools_in_tree(tmp):
    """THE READER'S BUILD IN A PROCESS OF ITS OWN, AS ON A DEVICE OF BUILD 4 (a0.7.5 P2): the shell's :build process
    stood in for (tests/fake_buildprocess.py; APPDEV_BUILD_PROCESS=0 leaves it out, a shell before build 4), and a
    second Python, where one is asked for, building into this tree (tests/toolchild.py)."""
    import inproc
    os.environ["APPDEV_TOOL_TREE"] = str(tmp)
    inproc.CHILD = lambda script, args: [sys.executable, str(REPO / "tests" / "toolchild.py"), script] + list(args)
    if os.environ.get("APPDEV_BUILD_PROCESS") != "0":
        import fake_buildprocess
        fake_buildprocess.install(tree=tmp, log=str(tmp / "build-process.log"))
    elif os.environ.get("APPDEV_LIMITS") == "1" and not os.environ.get("PARSEH_TOOLS"):
        # an older shell on a device: no second Python to ask for
        os.environ["PARSEH_TOOLS"] = "here"


def own_dictionaries(tmp):
    """The dictionaries of a device, and of a computer beside it, are their tree's: what the suite laid in <tree>/dict,
    before or after the start, else none.  One that read the checkout's own had twenty in a laid copy (app_words_cgloss,
    app_words_written, app_settings red there, green in a checkout with nothing installed), and a Get on its Reading
    help wrote into the checkout's dict/."""
    import lookup
    (tmp / "dict").mkdir(exist_ok=True)
    lookup.DICT_DIR = str(tmp / "dict")


def serve_device(tmp, port):
    tmp = Path(tmp)
    thread_dumps()
    bare(tmp)
    own_dictionaries(tmp)
    # Pause the existing heavy-file test seam at a committed chunk. The server and real peer
    # exchange the actual bytes; the owner of the test marker releases the transfer.
    if os.environ.get("TEST_FETCH_BOUNDARY"):
        import time
        import syncheavy
        def hold_fetch(_sha, offset):
            if offset != 1 << 20 or not (tmp / "hold-fetch").exists():
                return
            for _ in range(600):
                if not (tmp / "hold-fetch").exists():
                    break
                time.sleep(.1)
        syncheavy.FETCH_CUT = hold_fetch

    # THE TWO ARASAAC HOSTS STOOD IN FOR (tests/arasaac_fake.py; tests/app_downloads.mjs, a0.8.3 item 6): with
    # TEST_ARASAAC_FAKE="<n>,<seconds>", n pictograms in English, each answer that many seconds late; never the internet
    if os.environ.get("TEST_ARASAAC_FAKE"):
        import arasaac_fake
        import getarasaac
        n, _, delay = os.environ["TEST_ARASAAC_FAKE"].partition(",")
        fake = arasaac_fake.Fake(arasaac_fake.World(int(n), ("en",)))
        fake.world.delay = float(delay or 0)
        getarasaac.API, getarasaac.STATIC = fake.api, fake.static
        getarasaac.MIN_RECORDS = 5                     # a test world is small (as tests/arasaac_harness.py)

    # A BIG SHELF ON A SLOW DEVICE, for the start's walk alone (tests/app_latency.mjs): with <tmp>/walk-delay holding
    # seconds, the walk the server makes of the shelves when it starts (synclog's initial _scan, the one with a
    # pause) takes that long more for each thing it looks at; a sync's own scans are untouched
    import threading
    import time
    import synclog
    real_scan, real_snapshot, mine = synclog._scan, synclog._snapshot, threading.local()

    def slow_snapshot(u):
        if getattr(mine, "walking", False):
            try:
                time.sleep(float((tmp / "walk-delay").read_text()))
            except (OSError, ValueError):
                pass
        return real_snapshot(u)

    def scan_marked(pause, stop=None):
        mine.walking = bool(pause)
        try:
            return real_scan(pause, stop)
        finally:
            mine.walking = False
    synclog._snapshot, synclog._scan = slow_snapshot, scan_marked

    if os.environ.get("APPDEV_LIMITS") == "1":
        import app_limits
        app_limits.install(str(tmp / "limits.log"))
        stand_in_minter()
    tools_in_tree(tmp)
    # THE ROOM LEFT, stood in (tests/app_words_pack.mjs): while <tmp>/free-bytes exists, the bytes it holds are what
    # the device's disk has free (lib/lookuppage.py disk_free, which the practice pack's rules ask)
    import lookuppage
    real_free = lookuppage.disk_free

    def free(folder):
        try:
            return int((tmp / "free-bytes").read_text())
        except (OSError, ValueError):
            return real_free(folder)
    lookuppage.disk_free = free
    import serve
    serve.TLS_DIR = str(tmp / "tls")
    # the a0.7.5 P4 seams (tests/app_restart.mjs): each is off unless its variable is in the environment
    import appmode_harness
    appmode_harness.restart_hooks(tmp, serve)
    import syncid
    try:
        import appmode  # noqa: F401  lane 1A: the device's identity comes from PARSEH_APP_DEVICE there
    except ImportError:
        # before 1A: the fingerprint a copy is told by, from the identity the app gives
        dev = os.environ.get("PARSEH_APP_DEVICE")
        if dev:
            syncid.MACHINE = lambda: (dev, "android")
    if os.environ.get("TEST_SYNC_PAUSE"):
        # Pause before a new request, after the previous bytes have been committed. The trace is of
        # real network requests. Marker files let the launcher kill and restart between two chunks.
        import time
        import syncexchange
        real_call = syncexchange._call

        def traced(partner, op, payload, **kw):
            offset = payload.get("offset", 0)
            if op == "sync.blob" and offset in (1 << 20, 2 << 20):
                stop = tmp / ("pause-%d" % offset)
                if not stop.exists():
                    stop.touch()
                    for _ in range(1200):
                        if (tmp / "continue").exists():
                            break
                        time.sleep(.1)
            # a0.8.0 batches a pull (sync.units, sync.blobs): those are requests too, traced the same way
            if op in ("sync.blob", "sync.unit", "sync.units", "sync.blobs"):
                with (tmp / "requests.jsonl").open("a", encoding="utf-8") as trace:
                    print(json.dumps([op, payload]), file=trace)
            return real_call(partner, op, payload, **kw)

        syncexchange._call = traced
    if os.environ.get("SYNC_APPLY_HOLD") == "1":
        import applyhold                 # a sync's write held, for a kill in the middle of it (a0.7.5)
        applyhold.install(tmp)
    if os.environ.get("APPDEV_TIMELINE"):
        import launch_timeline           # the launch's timeline (tests/app_launch.mjs), one JSON line a piece of work
        launch_timeline.install(os.environ["APPDEV_TIMELINE"], serve)
    # THE PAGES' ANSWERS HELD (tests/app_launch.mjs): while <tmp>/hold-answers exists, the answers the pages ask for at
    # load -- the hub's counts, Settings' summary, Devices' state, the Words door's overview and a pair's state -- wait
    # for it to go (a minute at most), as on a device whose start is busy: what a page shows meanwhile is what it had
    # without them
    def held(fn):
        def run(*a, **k):
            for _ in range(1200):
                if not (tmp / "hold-answers").exists():
                    break
                time.sleep(.05)
            return fn(*a, **k)
        return run
    import appsettings
    import wordspage
    serve.hub_counts = held(serve.hub_counts)
    appsettings.summary = held(appsettings.summary)
    wordspage.overview = held(wordspage.overview)
    wordspage.state = held(wordspage.state)
    # THE STUDIO'S START-UP HELD (tests/app_doors.mjs): while <tmp>/hold-studio exists, the studio's start-up
    # (serve.studio_started: its fonts, its library brought up to date -- with the studio's load before it, the
    # launch's heaviest step on a slow device, which the decks door waited for) waits for it to go (two minutes at
    # most).  The harness loads the studio itself before the bind (cardkit_harness.serve_it points its stores into
    # the tree), so the load is not what is held here: on a device it comes on top
    real_started = serve.studio_started

    def held_started():
        for _ in range(2400):
            if not (tmp / "hold-studio").exists():
                break
            time.sleep(.05)
        return real_started()
    serve.studio_started = held_started
    # THE LAUNCH'S OWN WORK OVER (tests/app_launcher.mjs): <tmp>/launch-steps-done once the start's steps after the
    # bind have run (each is a record of work while it runs, a0.7.5 P2), <tmp>/launch-tidied once the start's tidying
    # has (shelf_housekeeping, put last by serve.launch_settled) -- so a check of a quiet device waits for the state,
    # not for a time
    def noted(fn, name):
        def run(*a, **k):
            try:
                return fn(*a, **k)
            finally:
                (tmp / name).write_text("done")
        return run
    for name in ("launch-steps-done", "launch-tidied"):       # a restart's launch is a launch of its own
        (tmp / name).unlink(missing_ok=True)
    serve._after_bind_steps = noted(serve._after_bind_steps, "launch-steps-done")
    serve.shelf_housekeeping = noted(serve.shelf_housekeeping, "launch-tidied")
    real_devices = serve.Handler._devices_api

    def devices_api(self, method, path):
        if path.endswith("/state"):
            held(lambda: None)()
        return real_devices(self, method, path)
    serve.Handler._devices_api = devices_api
    real_main = serve.main

    def main():
        import syncjobs
        try:
            syncid.set_device(send_only=True, holds_little=True)
            syncjobs.set_switches(send=True, accept=False)
        except Exception as e:     # noqa: BLE001  a device that cannot make its identity says why, and serves
            print("app_device: the device's identity: %s" % e, file=sys.stderr, flush=True)
        real_main()
    serve.main = main
    import mobile_harness
    mobile_harness.serve_it(tmp, port)


def serve_partner(tmp, port):
    tmp = Path(tmp)
    bare(tmp)
    if os.environ.get("PARSEH_TEST_STT_DIR"):
        # THE TRANSLATION PROGRAM in a folder of the suite's (a real translator driven on this computer, never the
        # checkout's stt/): tests/words_machine_pack.mjs with WMP_REAL
        import getstt
        getstt.STT_DIR = os.environ["PARSEH_TEST_STT_DIR"]
    if os.environ.get("PARSEH_TEST_FREE_MEMORY"):
        # THE MEMORY THIS COMPUTER SAYS IT HAS FREE, while the file named holds a number of bytes: the translation
        # program's memory rule (lib/ct2translate.py memory_refusal) refuses as it would on a computer that short
        import ct2translate
        real_free, said = ct2translate.free_memory, os.environ["PARSEH_TEST_FREE_MEMORY"]

        def free_memory():
            try:
                return int(Path(said).read_text().strip())
            except (OSError, ValueError):
                return real_free()
        ct2translate.free_memory = free_memory
    import serve
    import sync_harness
    real_main = serve.main
    # A SLOW LINE FOR ONE FILE AT A TIME (tests/app_downloads.mjs, a0.8.3 item 7): with <tmp>/blob-delay holding
    # seconds, each chunk of a file this computer serves waits that long first, so a device's fetch of a practice
    # pack lasts while the suite leaves its page, syncs and comes back.  The marker read at each chunk: removed, the
    # line is fast again.
    import syncexchange
    real_blob = syncexchange.op_blob

    def slow_blob(partner, payload, body):
        try:
            import time
            time.sleep(float((tmp / "blob-delay").read_text()))
        except (OSError, ValueError):
            pass
        return real_blob(partner, payload, body)
    syncexchange.op_blob = slow_blob
    syncexchange.OPS["sync.blob"] = slow_blob

    own_dictionaries(tmp)

    # THE SPEECH PROGRAM'S FOLDER (stt/), where a run gets the CTranslate2 program through this computer's own
    # Settings page (tests/app_words_after.mjs with WAFTER_REAL): a disposable folder the run names, never the
    # checkout's stt/ (the program quickmt runs on, got with its first model through this computer's Reading help
    # page, from Hugging Face), and the translators' mt/ then this computer's own root/mt, never the checkout's
    if os.environ.get("PARSEH_TEST_STT_DIR"):
        import getstt
        import cardkit_harness
        getstt.STT_DIR = os.environ["PARSEH_TEST_STT_DIR"]
        cardkit_harness.point_mt(tmp)

    def main():
        import syncjobs
        syncjobs.set_switches(send=True, accept=True)
        # the speech stand-in (SYNC_JOBS_FAKE's stt) was put in place after serve was imported: the add page's slice
        # asks serve's own name for it (a0.7.1 fix B: the review of a device's transcript opens on that page)
        if getattr(sys.modules.get("getstt"), "summary", None) and sys.modules["getstt"] is not serve.getstt \
                and (json.loads(os.environ.get("SYNC_JOBS_FAKE") or "null") or {}).get("stt") is not None:
            serve.getstt = sys.modules["getstt"]
        real_main()
    serve.main = main
    sync_harness.serve_tree(tmp, port)


def post(scheme, port, route, body="{}", key=""):
    import http.client
    import ssl
    if scheme == "https":
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        c = http.client.HTTPSConnection("127.0.0.1", int(port), timeout=60, context=ctx)
    else:
        c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=60)
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Cookie"] = "parseh_app_key=" + key
    try:
        c.request("POST", route, body=(body or "{}").encode("utf-8"), headers=headers)
        r = c.getresponse()
        raw = r.read()
        try:
            got = json.loads(raw or b"{}")
        except ValueError:
            got = raw.decode("utf-8", "replace")[:2000]
        print(json.dumps({"status": r.status, "body": got}, ensure_ascii=False))
    finally:
        c.close()


BANDS = {"under": [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 5},
                   {"level": 3, "words": 6, "usable": 5}, {"level": 4, "words": 30, "usable": 30}],
         "over": [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 6},
                  {"level": 3, "words": 6, "usable": 6}, {"level": 4, "words": 30, "usable": 0}]}


def words_pack(path, n, bands=None, pad_mb=0):
    import words_fixture as F
    solo = bands == "solo"                  # with the fixture's sentences nobody translated (a machine's readings)
    bands = None if solo else bands
    extra = (F.solo_words() if solo else []) + [F.W("parola" + "abcdefghij"[i], 400 + i, [("word", "word", 2)], pos="noun", gloss="word",
                 sents=[F.S("Una parola%s nuova." % "abcdefghij"[i], "A new word.", "parola" + "abcdefghij"[i],
                            "word")]) for i in range(n)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".new"
    c = F.italian(tmp, extra=extra)
    if bands:
        c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('bands', ?)", (json.dumps(BANDS[bands]),))
        c.commit()
    if pad_mb:
        # a pack the size of a real one (a fetch in many chunks): random bytes in a table of their own
        c.execute("CREATE TABLE pad (b BLOB)")
        for _ in range(int(pad_mb)):
            c.execute("INSERT INTO pad (b) VALUES (?)", (os.urandom(1 << 20),))
        c.commit()
    c.close()
    os.replace(tmp, path)
    print(json.dumps({"path": path, "size": os.path.getsize(path)}))


def a_corpus(path, outside):
    import corpus
    c = corpus.create(path)
    c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('pairs', '12')")
    c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('outside', ?)", (outside,))
    c.commit()
    c.close()
    print(json.dumps({"path": path}))


def latex_docs(tmp, n):
    """<n> studio documents more in the device's tree, each with three LaTeX blocks and an inline mark, as a
    library a person has written over months holds (tests/app_launch.mjs: what the start's repair of the LaTeX
    drawings' cache reads through)."""
    texts = []
    for i in range(int(n)):
        texts.append("---\ntitle: Notes %d\nlang: en\n---\n\n# Notes %d\n\n" % (i, i) + "".join(
            "Paragraph %d of the notes, with a [\\textit{mark %d}]{latex}.\n\n::::latex\n\\textbf{block %d.%d} "
            "$x^{%d}$\n::::\n\n" % (j, j, i, j, j) for j in range(3)))
    print(json.dumps({"docs": len(documents(Path(tmp), texts))}))


# THE OWNER'S SHELF, IN SIZE (a0.8.0 U5, 2026-12-05): counted read-only in his install -- 6 books, three with their
# narration (548, 244 and 27 MB), 27 videos (101 MB) in a few channels, 172 studio documents, 3 decks holding 3440
# exercises.  Made from the seeded shelf's own books and video, the bytes of the recordings random.
# a0.8.3 item 5: the library a device is to find its way through, "On <computer>"
TAKE_LANGS = (("fa", "persian", "داستان"), ("ar", "arabic", "قصة"), ("it", "italian", "Racconto"),
              ("fr", "french", "Conte"), ("de", "german", "Geschichte"), ("tr", "turkish", "Hikâye"),
              ("en", "english", "Story"), ("es", "spanish", "Cuento"), ("ja", "japanese", "物語"))
# one thing of each kind that a search is to find among the hundreds
TAKE_FIND = {"book": ("it", "La bicicletta rossa"), "video": ("fr", "Le marché du dimanche"),
             "doc": ("fa", "سفر به شیراز"), "deck": ("de", "Die kleine Raupe")}


def take_add_book(ptmp, slug, title, code, folder):
    """One more book on the computer of take_library (tests/app_takebar.mjs: new since the last look, a long title,
    a Persian one), a copy of one of its books under another slug and title."""
    ptmp = Path(ptmp)
    src = next(d for d in sorted((ptmp / "root/books").glob("*/take-*")) if (d / "book.json").is_file())
    to = ptmp / "root/books" / folder / slug
    shutil.copytree(src, to, symlinks=True)
    meta = json.loads((to / "book.json").read_text(encoding="utf-8"))
    meta.update(slug=slug, title=title, title_latin=title, language=code)
    (to / "book.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print(to)


def take_library(dtmp, ptmp, scale=1.0):
    dtmp, ptmp = Path(dtmp), Path(ptmp)
    made = {"book": 0, "video": 0, "doc": 0, "deck": 0}
    n = {"book": max(1, int(16 * scale)), "video": max(1, int(6 * scale)), "doc": max(1, int(12 * scale)),
         "deck": max(1, int(6 * scale))}
    bsrc = dtmp / "root/books/english/mini-en"
    vsrc = next(p for p in sorted((dtmp / "root/youtube/videos/english").iterdir()) if (p / "video.json").is_file())
    texts = []
    import decks
    import mobile_harness
    decks.set_dir(ptmp / "exercises")
    for code, folder, word in TAKE_LANGS:
        for i in range(n["book"]):
            title = TAKE_FIND["book"][1] if (code, i) == (TAKE_FIND["book"][0], 7) else "%s %d" % (word, i + 1)
            to = ptmp / "root/books" / folder / ("take-%s-%02d" % (code, i))
            shutil.copytree(bsrc, to, symlinks=True, ignore=shutil.ignore_patterns("reader", "slow.wav"))
            meta = json.loads((to / "book.json").read_text(encoding="utf-8"))
            meta.update(slug=to.name, title=title, title_latin=title, language=code)
            (to / "book.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            made["book"] += 1
        for i in range(n["video"]):
            title = TAKE_FIND["video"][1] if (code, i) == (TAKE_FIND["video"][0], 3) else "%s · video %d" % (word, i + 1)
            vid = "take-%s-v%02d-c0ffee" % (code, i)
            to = ptmp / "root/youtube/videos" / folder / vid
            shutil.copytree(vsrc, to, symlinks=True, ignore=shutil.ignore_patterns("media.*"))
            meta = json.loads((to / "video.json").read_text(encoding="utf-8"))
            meta.update(id=vid, title=title, title_native=title, channel="%s channel %d" % (word, i % 2 + 1), language=code)
            (to / "video.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            made["video"] += 1
        for i in range(n["doc"]):
            title = TAKE_FIND["doc"][1] if (code, i) == (TAKE_FIND["doc"][0], 5) else "%s · lesson %d" % (word, i + 1)
            texts.append("---\ntitle: %s\nlang: %s\ntarget: %s\n---\n\n# %s\n\n%s" % (title, code, code, title,
                                                                                    "A paragraph of notes. " * 30))
        for i in range(n["deck"]):
            title = TAKE_FIND["deck"][1] if (code, i) == (TAKE_FIND["deck"][0], 2) else "%s · deck %d" % (word, i + 1)
            d = decks.create_deck(title, code)
            decks.add_item(d["folder"], d["slug"], mobile_harness.EN_DECK[0])
            made["deck"] += 1
    made["doc"] = len(documents(ptmp, texts))
    print(json.dumps(made))


OWNER = {"books": [("english", 548), ("persian", 244), ("persian", 27), ("persian", 4), ("english", 1),
                   ("english", 2)],
         "videos": 27, "video_mb": 3.7, "channels": 6, "docs": 172, "decks": (1700, 1500, 240)}


def _blob(path, mb):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    left = int(mb * 1024 * 1024)
    with open(path, "wb") as fh:
        while left > 0:
            n = min(left, 4 << 20)
            fh.write(os.urandom(n))
            left -= n


def owner_shelf(tmp, scale=1.0):
    """The seeded shelf grown to the size of the owner's (OWNER above); `scale` multiplies the sizes of the
    recordings only (0 = none)."""
    from unittest import mock
    import decks
    # (an exercise added is looked for among all there are, each read again: 270 s of the 280 for these, no two alike)
    with mock.patch.object(decks, "_refuse_duplicate", lambda *_a, **_k: None):
        _owner_shelf(Path(tmp), scale)


def _owner_shelf(tmp, scale):
    root = tmp / "root"
    made = {"books": 0, "videos": 0, "docs": 0, "items": 0}
    src = {"en": root / "books/english/mini-en", "fa": root / "books/persian/mini-fa"}
    for i, (folder, mb) in enumerate(OWNER["books"]):
        lang = "en" if folder == "english" else "fa"
        to = root / "books" / folder / ("owner-%d" % i)
        if to.exists():
            continue
        shutil.copytree(src[lang], to, symlinks=True)
        meta = json.loads((to / "book.json").read_text(encoding="utf-8"))
        meta.update(slug=to.name, title="%s (owner %d)" % (meta.get("title") or to.name, i))
        meta["language"] = meta.get("language") or lang
        if mb * scale >= 1:
            for k in range(max(1, int(mb * scale) // 64)):
                _blob(str(to / "audio" / ("narration%02d.mp3" % k)), min(64, mb * scale - 64 * k))
        (to / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        made["books"] += 1
    vsrc = root / "youtube/videos/english/street-market-a1b2c3"
    for i in range(OWNER["videos"] - 1):
        vid = "owner-video-%02d" % i
        to = root / "youtube/videos/english" / vid
        if to.exists():
            continue
        shutil.copytree(vsrc, to, symlinks=True)
        meta = json.loads((to / "video.json").read_text(encoding="utf-8"))
        meta.update(id=vid, title="Owner video %d" % i, title_native="Owner video %d" % i,
                    channel="Channel %d" % (i % OWNER["channels"]))
        (to / "video.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        if scale:
            _blob(str(to / "media.mp4"), OWNER["video_mb"] * scale)
        made["videos"] += 1
    made["docs"] = len(documents(tmp, ["---\ntitle: Owner note %d\nlang: en\n---\n\n# Owner note %d\n\n%s" % (
        i, i, "A paragraph of notes about the day. " * 40) for i in range(OWNER["docs"])]))
    import decks
    import mobile_harness
    decks.set_dir(tmp / "exercises")
    for k, n in enumerate(OWNER["decks"]):
        d = decks.create_deck("Owner deck %d" % k, "en")
        for j in range(n):
            md = mobile_harness.EN_DECK[0].replace("knight", "knight%d-%d" % (k, j))
            decks.add_item(d["folder"], d["slug"], md)
        made["items"] += n
    import mobile_harness as mh
    mh.library_page(root)
    print(json.dumps(made))


def orphan_watch():
    """APPDEV_PARENT=<pid>: this server ends when the launcher that started it is gone, however it went (a launcher
    killed outright cannot stop its children)."""
    parent = os.environ.get("APPDEV_PARENT")
    if not parent:
        return
    import threading
    import time

    def watch():
        while True:
            try:
                os.kill(int(parent), 0)
            except (OSError, ValueError):
                os._exit(0)
            time.sleep(1)
    threading.Thread(target=watch, daemon=True).start()


if __name__ == "__main__":
    if sys.argv[1:2] in (["serve"], ["partner"]):
        orphan_watch()
        if os.environ.get("TEST_YOUTUBE_CAPTIONS") == "1":
            import ytcaptions_fixture
            ytcaptions_fixture.install()
    if len(sys.argv) == 4 and sys.argv[1] == "build":
        os.chdir(str(REPO))
        build(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "serve":
        os.chdir(str(REPO))
        serve_device(sys.argv[2], int(sys.argv[3]))
    elif len(sys.argv) == 4 and sys.argv[1] == "partner":
        os.chdir(str(REPO))
        serve_partner(sys.argv[2], int(sys.argv[3]))
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "words-pack":
        words_pack(sys.argv[2], int(sys.argv[3]), sys.argv[4] if len(sys.argv) == 5 else None)
    elif len(sys.argv) == 5 and sys.argv[1] == "words-pack-padded":
        words_pack(sys.argv[2], int(sys.argv[3]), None, int(sys.argv[4]))
    elif len(sys.argv) == 4 and sys.argv[1] == "corpus":
        a_corpus(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "latex-docs":
        latex_docs(sys.argv[2], sys.argv[3])
    elif len(sys.argv) in (3, 4) and sys.argv[1] == "owner-shelf":
        os.chdir(str(REPO))
        owner_shelf(sys.argv[2], float(sys.argv[3]) if len(sys.argv) == 4 else 1.0)
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "take-library":
        os.chdir(str(REPO))
        take_library(sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) == 5 else 1.0)
    elif len(sys.argv) == 7 and sys.argv[1] == "take-add-book":
        take_add_book(*sys.argv[2:7])
    elif len(sys.argv) >= 5 and sys.argv[1] == "post":
        post(*sys.argv[2:7])
    else:
        sys.exit(__doc__)
