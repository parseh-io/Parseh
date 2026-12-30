#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One whole Parseh install in a temporary tree, over TLS, for the sync
transport's tests (tests/test_sync_pairing.py): the REAL serve.main, with
every store pointed into the tree by tests/cardkit_harness.py's serve_it,
and its .tls/ there too -- so config/sync/ and config/peers.json, which follow
prefs.STORE, are the tree's own, never the checkout's.

    python3 tests/sync_harness.py serve <tmp> <port>

SYNC_CODE_LIFE=<seconds> in the environment shortens the pairing code's
fifteen minutes, so that a test can watch one run out.

SYNC_MACHINE=<fingerprint>:<host> stands for the computer it runs on (a copied
install is told by it); SYNC_DEVICE=<json> is what the install says of itself,
e.g. {"holds_little": true} or {"calls_only": true} (lib/syncid.py set_device).
SYNC_PROTOCOL=<n> makes the install speak protocol n and nothing older or
newer -- SYNC_PROTOCOL=1 answers as an a0.7.0 computer does (a0.7.1, lane 1D).

SYNC_JOBS_FAKE=<json> (lane D, tests/test_sync_jobs_end_to_end.py) sets this
install's capabilities ("caps", over what it really has), the jobs' deadline
and how long a partner's capabilities are trusted ("deadline", "caps_ttl"),
and FAKES THE BOOK BUILD: a runner that waits "run_seconds", then writes a PDF
and a reader into the book, as ./build.sh would; "no_numpy" makes estimating
by the sound impossible here, as a Python without NumPy does.  "stt"
({"runtime", "models", "segments"}, lane D2) makes this install's speech to
text tests/addstt_fakes.py's: the real job and worker, with the faster-whisper
stand-in of tests/fixtures/stt_runtime -- or no speech to text at all.

The books' shelf is the tree's own (root/books), as the server's pages see it, and so is its Books page
(a0.8.5): lib/make_index.py, run as a tool by anything this install starts, writes root/books/index.html
(PARSEH_BOOKS_DIR), never the checkout's -- the page a second install serves is the one a test reads.  Each
time the server writes it, a line in <tmp>/library-rewritten says when and why.

PARSEH_PARENT_PID=<pid> (the suites that start this from Deno, which has no preexec: sync_jobs_page,
sync_jobs_latex_page, sync_jobs_stt_page) makes it die with that process: the kernel kills it (PR_SET_PDEATHSIG,
SIGKILL) when its parent dies, even while it is SIGSTOPped, as tests/test_sync_pairing.py's Install asks of it
by its preexec_fn; a parent already gone before the ask is seen at once, and it exits.
"""
import json
import time
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))


def serve_tree(tmp, port):
    tmp = Path(tmp)
    for d in ("config", "tls", "root/youtube/videos", "library", "exercises", "anki", "tray"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    stt = (json.loads(os.environ.get("SYNC_JOBS_FAKE") or "null") or {}).get("stt")
    if stt is not None:
        # THIS INSTALL'S SPEECH TO TEXT is tests/addstt_fakes.py's (before serve imports getstt):
        # installed or not, and the real worker with the faster-whisper stand-in when it is
        import addstt_fakes
        root = str(tmp / "sttfake")
        sys.modules["getstt"] = addstt_fakes.make(root)
        addstt_fakes.configure(root, runtime=bool(stt.get("runtime")), models=stt.get("models") or [],
                               fake={"segments": stt.get("segments") or [[0.0, 2.0, " uno due tre"]]})
    import serve
    import syncpeer
    serve.TLS_DIR = str(tmp / "tls")
    if os.environ.get("SYNC_CODE_LIFE"):
        syncpeer.CODE_LIFE = float(os.environ["SYNC_CODE_LIFE"])
    real_main = serve.main
    if os.environ.get("SYNC_STAGE_GATE"):
        pause_staged_document(tmp)
    if os.environ.get("SYNC_APPLY_HOLD") == "1":
        import applyhold                 # a sync's write held, for a kill in the middle of it (a0.7.5)
        applyhold.install(tmp)

    # THE MEANING COUNT'S FOLDERS (a0.8.7, lib/glosscorpus.py): the tree's own, empty -- never the checkout's corpus/
    # (the Words door's sentences, read) nor its lexicon/ (where a count writes its work folder and its file).  A
    # drive once forced a `gloss-count` job on a partner, which then read the checkout's real collection and began
    # writing lexicon/fa-en.corpus.db.work/ beside the dictionaries (2026-12-25)
    import glosscorpus
    glosscorpus.CORPUS_DIR = str(tmp / "corpus")
    glosscorpus.LEXICON_DIR = str(tmp / "lexicon-counts")
    os.makedirs(glosscorpus.CORPUS_DIR, exist_ok=True)
    os.makedirs(glosscorpus.LEXICON_DIR, exist_ok=True)
    # THE TEXTS SHELF AND ITS SENTENCE STORE (a0.8.7, lib/texts.py): the tree's own -- never the checkout's texts/
    import texts
    texts.STORE = str(tmp / "texts")
    # the review folders an AI assistant works in (lib/glossreview.py): the tree's own too
    import glossreview
    glossreview.STORE = str(tmp / "review")
    if (tmp / "dict").is_dir():                  # a test's own dictionaries, written into the tree before the start
        import lookup
        lookup.DICT_DIR = str(tmp / "dict")
    # a device's key pair: an app's Python brings `cryptography`; here this computer's openssl stands in for it, as in
    # tests/app_device.py
    if os.environ.get("PARSEH_APP"):
        import syncid
        syncid.MINTER = syncid._mint_openssl

    import books
    books.BOOKS_DIR = str(tmp / "root" / "books")
    os.makedirs(books.BOOKS_DIR, exist_ok=True)
    os.environ["PARSEH_BOOKS_DIR"] = books.BOOKS_DIR          # every make_index.py this install runs: the tree's
    # and a book the add page makes goes to the tree's shelf, its reader built with the hub's own path to lib/
    import draft
    draft.BOOKS_DIR = books.BOOKS_DIR
    import newbook
    newbook.ROOT = str(tmp / "root")
    newbook.all_books = lambda: books.all_books(books.BOOKS_DIR)

    def _reader(self, book, *a, **k):
        import mobile_harness
        try:
            mobile_harness.built_reader(Path(book))
        except SystemExit as e:
            return {"ok": False, "error": str(e)[-400:]}
        return {"ok": True, "error": ""}
    serve.Handler._rebuild_reader = _reader
    real_write = getattr(serve, "books_page_write", None)

    def books_page_write(why=""):
        out = real_write(why)
        with open(tmp / "library-rewritten", "a") as fh:
            fh.write("%.3f %s ok=%s\n" % (time.time(), why or "-", out.get("ok")))
        return out
    if real_write is not None:
        serve.books_page_write = books_page_write
    fake = json.loads(os.environ.get("SYNC_JOBS_FAKE") or "null")
    if fake is not None:
        fake_jobs(serve, fake)

    builds = json.loads(os.environ.get("SYNC_BUILDS_FAKE") or "null")
    if builds is not None:
        fake_builds(builds)

    import syncid
    if os.environ.get("SYNC_MACHINE"):
        # the computer this install runs on, as "<fingerprint>:<host>" (tests/test_sync_identity.py: a copy)
        fp, _, host = os.environ["SYNC_MACHINE"].partition(":")
        syncid.MACHINE = lambda: (fp, host or "elsewhere")
    device = json.loads(os.environ.get("SYNC_DEVICE") or "null")
    if os.environ.get("SYNC_PROTOCOL"):
        syncpeer._PROTOCOL_TEST = int(os.environ["SYNC_PROTOCOL"])
        syncid.OLDEST = syncpeer._PROTOCOL_TEST

    def main():
        if device:
            syncid.set_device(**device)      # what this install says of itself ("send only", "holds little")
        # serve_it asks for --http; this install speaks TLS, as one a partner calls does
        # -- unless the test is about what this install binds (tests/test_sync_door.py): then the doors decide
        sys.argv = ["serve.py", str(port)] if os.environ.get("SYNC_BIND_FREE") else ["serve.py", "--local", str(port)]
        real_main()
    serve.main = main
    import cardkit_harness
    cardkit_harness.serve_it(tmp, port, True, "tray")


def pause_staged_document(tree):
    """Pause the first successful stage of the designated file before installation."""
    import hashlib
    import syncexchange
    original_stage = syncexchange.Pull.stage
    held = tree / "staged.json"

    def stage(pull, files):
        result = original_stage(pull, files)
        wanted = tree / "hold-sha"
        if wanted.is_file() and wanted.read_text() in result and not held.exists():
            ready = tree / "staged.tmp"
            ready.write_text(json.dumps(list(result.values())))
            ready.replace(held)
            deadline = time.monotonic() + 120
            while not (tree / "release-stage").exists():
                if time.monotonic() >= deadline:
                    raise RuntimeError("test did not release the staged document")
                time.sleep(0.025)
        return result

    def completed(partner, rows, summary):
        for uid in summary["taken"]:
            if uid.startswith("doc:"):
                name = hashlib.sha256(uid.encode()).hexdigest()
                (tree / ("received-" + name)).write_text(partner)

    syncexchange.Pull.stage = stage
    syncexchange.AFTER_PULL.append(completed)


def fake_builds(fake):
    """SYNC_BUILDS_FAKE (lane G, tests/test_sync_builds_end_to_end.py):
    "book_build" makes a book's build (the card's and the reader's button,
    <book>/__build) a stand-in for ./build.sh run through bookbuild's own
    `runner` seam -- it writes a reader that quotes main.tex and a PDF, and
    bookbuild records the source as after a real build; "no_tex" makes this
    computer one without TeX (latexdraw finds no compiler)."""
    if fake.get("book_build"):
        import bookbuild
        real_start = bookbuild.start

        def runner_for(book_dir):
            def run(cmd, say):
                with open(os.path.join(book_dir, "main.tex"), encoding="utf-8") as fh:
                    src = fh.read()
                os.makedirs(os.path.join(book_dir, "reader"), exist_ok=True)
                with open(os.path.join(book_dir, "reader", "index.html"), "w", encoding="utf-8") as fh:
                    # the META a real reader carries in its head (tex2html): the Books page's card reads it to know
                    # the book is built
                    fh.write("<!doctype html><title>reader</title><script>const META={\"glossed\":0,\"glossable\":0};"
                             "</script><p>built from: %s</p>" % src.strip())
                with open(os.path.join(book_dir, "main.pdf"), "wb") as fh:
                    fh.write(b"%PDF-1.5 a stand-in for lualatex\n")
                say("built (a stand-in for ./build.sh)")
                return 0
            return run

        def start(book_dir, what="pdf", runner=None, chapters=(), stopped=None):
            return real_start(book_dir, what, runner or runner_for(book_dir), chapters, stopped)
        bookbuild.start = start
    if fake.get("no_tex"):
        import latexdraw
        latexdraw.compiler = lambda name, fresh=False: None


def fake_jobs(serve, fake):
    import syncjobs
    import syncunits
    syncjobs.CAPS_FORCE["*"] = fake.get("caps") or {}
    syncjobs.DEADLINE = float(fake.get("deadline", syncjobs.DEADLINE))
    syncjobs.CAPS_TTL = float(fake.get("caps_ttl", syncjobs.CAPS_TTL))
    syncjobs.TIMEOUT = float(fake.get("timeout", syncjobs.TIMEOUT))
    if fake.get("gloss") is not None:
        # Parseh glosses here (a0.8.7, part A): tests/glossjob_harness.py's stand-in seam, `gloss` seconds a sentence,
        # and the reader built again after a landing with its climb to lib/ as the hub's own path
        import glossjob_harness
        import glossjob
        import mobile_harness
        from pathlib import Path as _P
        glossjob_harness.fake_seam(float(fake["gloss"]), fake.get("hold"))

        def rebuild(book):
            try:
                mobile_harness.built_reader(_P(book))
            except SystemExit as e:
                return {"ok": False, "error": str(e)[-400:]}
            return {"ok": True, "error": ""}
        glossjob.REBUILD = rebuild
    if fake.get("gloss_none"):
        # no dictionary for anything here: Parseh cannot gloss on this install
        import glossjob
        glossjob.installed = lambda code, gloss, variety=None: {
            "can": False, "levels": [], "have": "", "missing": "dictionaries", "pair": "?", "json": {},
            "say": "For this pair no dictionary is installed, so Parseh cannot gloss it yet."}
    if fake.get("no_numpy"):
        # this install's Python "lacks" NumPy: estimating by the sound cannot run here
        serve.load_wavealign = lambda: (None, "estimating by the sound needs numpy, which the Python "
                                              "running Parseh does not have")

    def build(rec, say):
        d = syncunits.locate(rec["unit"]).where
        say("building (a fake build)…")
        time.sleep(float(fake.get("run_seconds", 0)))
        gate = fake.get("hold_build")
        deadline = time.monotonic() + 60
        while gate and os.path.isfile(gate) and time.monotonic() < deadline:
            time.sleep(.05)
        os.makedirs(os.path.join(d, "reader"), exist_ok=True)
        with open(os.path.join(d, os.path.basename(d) + ".pdf"), "wb") as fh:
            fh.write(b"%PDF-1.5 built by " + syncjobs.syncid.install_id().encode() + b"\n")
        with open(os.path.join(d, "reader", "index.html"), "w") as fh:
            fh.write("<p>the reader, built by %s</p>" % syncjobs.syncid.install_id())
        return {"result": {"what": "pdf"}, "outputs": syncjobs._built_files(d, "pdf")}
    if fake.get("build_in"):
        # the page's own Build runs build.sh laid in this tree (tests/test_stopping.py)
        import bookbuild
        bookbuild.ROOT = fake["build_in"]
    elif fake.get("real_build"):
        # the book's own build (build.sh, laid in the tree), begun as a paired computer's job as this install starts:
        # what is left of it when Parseh is stopped (tests/test_stopping.py)
        import threading
        import bookbuild
        bookbuild.ROOT = fake["real_build"]["root"]

        def begin():
            # once this server's own shelves are in place, and its jobs begun: before, the book was looked for in the
            # checkout's
            while not (syncjobs._LOOP["thread"] and syncjobs._LOOP["thread"].is_alive()):
                time.sleep(.05)
            rec = {"id": "aaaabbbbcccc", "kind": "book-build", "unit": fake["real_build"]["unit"], "args": {"what": "pdf"},
                   "asked_by": "another", "asked_by_name": "Another", "state": "taken", "at": time.time()}
            with syncjobs._LOCK:
                syncjobs._doc()["doing"][rec["id"]] = rec
            syncjobs._work(rec["id"])
        threading.Thread(target=begin, daemon=True).start()
    else:
        syncjobs.RUNNERS["book-build"] = build

    if fake.get("real_reader"):
        # the reader made by the real lib/tex2html.py, which says what it was made from; the PDF and the new times stood
        # in for.  `hold_build`: what is made is held back while that file is there (`hold_build`.held says it is made);
        # with a file `hold_build`.late, an alignment's times are written after the hold
        import glossjob
        import mobile_harness
        import syncbuilds
        from pathlib import Path as _Path

        def reader(book):
            # (that process knows this tree's shelf by no name, so what it was made from is said here)
            source = syncbuilds.source_hash(syncbuilds.unit_of_dir(book))
            try:
                mobile_harness.built_reader(_Path(book))
            except SystemExit as e:
                return {"ok": False, "error": str(e)[-400:]}
            syncbuilds.record(book, ["reader"], source)
            return {"ok": True, "error": ""}
        glossjob.REBUILD = reader
        serve.Handler._rebuild_reader = lambda self, book: reader(book)

        def wait():
            gate = fake["hold_build"]
            open(gate + ".held", "w").close()
            deadline = time.monotonic() + 60
            while os.path.isfile(gate) and time.monotonic() < deadline:
                time.sleep(.05)

        def real(rec, say):
            u = syncunits.locate(rec["unit"])
            align = rec["kind"] == "narration-align"
            late = align and os.path.isfile(fake["hold_build"] + ".late")
            if align:
                if late:
                    wait()
                with open(os.path.join(u.where, "ch1.tex"), "a", encoding="utf-8") as fh:
                    fh.write("% @par 1.25\n")
                syncjobs.synclog.refresh(rec["unit"])
            reader(u.where)
            if not align:
                with open(os.path.join(u.where, "main.pdf"), "wb") as fh:
                    fh.write(b"%PDF-1.5 built by " + syncjobs.syncid.install_id().encode() + b"\n")
                syncbuilds.record(u, ["pdf"])
            if not late:
                wait()
            return {"result": {}, "outputs": syncjobs._built_files(u.where, "html" if align else "pdf")}
        syncjobs.RUNNERS.update({"book-build": real, "narration-align": real})

        def before(name, end, after=False):
            # `name` waits while the file `hold_build`<end> is there; <end>.at says it has got to it
            its = getattr(syncjobs, name)

            def held(*a, **k):
                got = its(*a, **k) if after else None
                gate, limit = fake["hold_build"] + end, time.monotonic() + 60
                while os.path.isfile(gate) and time.monotonic() < limit:
                    open(gate + ".at", "w").close()
                    time.sleep(.05)
                return got if after else its(*a, **k)
            setattr(syncjobs, name, held)
        before("_fetch_file", ".fetch")
        if hasattr(syncjobs, "_keep"):
            before("_keep", ".keep", after=True)

    if fake.get("remote"):
        # ANOTHER DEVICE LET IN, stood in: a request that carries X-Test-Remote is treated as one from the home network
        # (serve.py _where), so what a page says there can be read without a second machine
        import network
        ours = serve.Handler._where
        serve.Handler._where = lambda self: network.LAN if self.headers.get("X-Test-Remote") else ours(self)
    if fake.get("count"):
        # THE PARTNER'S COUNT of how common each meaning is, stood in: said, and over (after 1.5 s, or `count` seconds)
        count_s = 1.5 if fake["count"] is True else float(fake["count"])
        syncjobs.KINDS["gloss-count"]["here"] = lambda args: (True, "")
        syncjobs.RUNNERS["gloss-count"] = lambda rec, say: (say("counting"), time.sleep(count_s), {"result": {"words": 12}})[2]
    if fake.get("translate"):
        # THE PARTNER'S TRANSLATOR, stood in: `translate` seconds a sentence
        syncjobs.KINDS["translate"]["here"] = lambda args: (True, "")
        syncjobs.RUNNERS["translate"] = lambda rec, say: (say("translating…"), time.sleep(float(fake["translate"])), {"result": {
            "text": "(en) " + rec["args"]["text"], "by": {"provider": "stand-in", "name": "a stand-in"}}})[2]
    if fake.get("count_task"):
        # the count itself stood in for, its task (lib/glosscount.py) and its runner the real ones
        import glosscorpus
        import glosscount
        import glossjob_harness
        wait = glossjob_harness.held_at(fake.get("hold"))

        def compile_(code, gloss, say=None, cancel=None, **_kw):
            for n in range(1, 11):
                wait(cancel)
                if cancel():
                    return {"state": "stopped"}
                say("reading", n, 10)
            return {"state": "done", "words": 12, "pairs": 10}
        glosscorpus.compile = compile_
        glosscount.possible = lambda code, gloss: (True, "")
        syncjobs.CAPS_FORCE["*"] = dict(syncjobs.CAPS_FORCE["*"], gloss_count=["fa-en"])

    if fake.get("words"):
        # THE PARTNER'S ALIGNER (lane G's "word-align"), stood in: the inputs fetched from the
        # asker as the real runner fetches them, each segment's words spread evenly
        def words(rec, say):
            files = syncjobs._pull_inputs(rec, say)
            if rec["args"].get("audio") not in files:
                raise syncjobs.JobFailed("the recording did not arrive")
            with open(files["segments.json"], encoding="utf-8") as fh:
                segs = json.load(fh)
            for s in segs:
                ws = str(s.get("text") or "").split()
                step = (s["end"] - s["start"]) / max(1, len(ws))
                s["words"] = [{"text": t, "start": round(s["start"] + i * step, 3),
                               "end": round(s["start"] + (i + 1) * step, 3), "score": 0.9}
                              for i, t in enumerate(ws)]
            out = os.path.join(syncjobs._files_dir(rec["id"]), "aligned.json")
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(segs, fh)
            say("aligned (a stand-in for lib/ctcalign.py)")
            return {"result": {"made": sum(len(s["words"]) for s in segs)}, "outputs": {"segments.json": out}}
        syncjobs.RUNNERS["word-align"] = words


def die_with_parent():
    """PARSEH_PARENT_PID: killed by the kernel when that parent dies (Linux), never left behind by a killed run."""
    want = os.environ.get("PARSEH_PARENT_PID")
    if not want or not sys.platform.startswith("linux"):
        return
    try:
        import ctypes
        import signal
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL)       # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        return
    if os.getppid() != int(want):
        os._exit(1)                                      # the parent died before the ask: nothing would kill this


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "serve":
        sys.exit(__doc__)
    die_with_parent()
    serve_tree(sys.argv[2], int(sys.argv[3]))
