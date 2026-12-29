# SPDX-License-Identifier: GPL-3.0-or-later
"""A CANCEL STOPS THE WORK, WHATEVER KIND IT IS (a0.8.8, lib/stopping.py; docs/sync.md "A job cancelled while it runs").

A book build, a document's PDF, the drawings, a narration's alignment, exact word times, an estimate by the sound and a
count went on to their end on the computer they had been sent to, after the cancel.  Each is driven here on the taker's
side as it is there: the real job thread (syncjobs._work), the real runner, the real `jobs.drop` its asker sends, and
REAL PROCESSES, each of which writes its process id down and starts a child of its own: what is asserted is that no
such process is there any more.  Only the tools at the end are stood in for (a `lualatex` that never ends).

And Parseh itself ended every ordinary way, in the middle of a job's build and of what its own pages began (a build, a
document's PDF, an alignment): nothing of it is left running, and the last whole PDF is there.
"""
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from test_sync_jobs import Jobs         # noqa: E402
from test_sync_pairing import Install   # noqa: E402
import syncjobs as J                    # noqa: E402

PARSEH_TIER = "full"
ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
LIB = os.path.join(ROOT, "lib")
SOON = 5.0              # a cancel is seen within 0.3 s; a busy computer is given this much, never the 300 s of the sleep
JID = "aaaabbbbcccc"
BOOK, B = "book:italian/storia", "books/italian/storia/"

# a TeX, or a tool, that has begun to write and does not end: its id and its child's in $STOP_PIDS
NEVER = """#!/bin/sh
[ "$1" = --version ] && { echo "TeX 3.14"; exit 0; }
[ -e "$STOP_PIDS.over" ] && exit 1
# the studio's own look at its TeX as Parseh starts (envsetup._italian_registered): answered, so that it sets nothing up
case "$*" in *exlex-probe*) [ -n "$STOP_PROBE" ] || { echo EXLEX-IT-OK > probe.log; exit 0; };; esac
echo $$ >> "$STOP_PIDS"
for a in "$@"; do last="$a"; done
base="$(basename "$last" .tex)"
[ -z "$base" ] || for e in pdf aux log; do printf half > "$base.$e"; done
sleep 300 &
echo $! >> "$STOP_PIDS"
wait
"""
NEVER_PY = """import os, subprocess
with open(os.environ["STOP_PIDS"], "a") as fh:
    p = subprocess.Popen(["sleep", "300"])
    fh.write("%d\\n%d\\n" % (os.getpid(), p.pid))
p.wait()
"""


def alive(pid):
    try:
        with open("/proc/%d/stat" % pid) as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] not in "ZX"
    except OSError:
        pass
    if sys.platform.startswith("linux"):
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def until(test, secs):
    end = time.monotonic() + secs
    while True:
        got = test()
        if got or time.monotonic() > end:
            return got
        time.sleep(0.05)


class Processes:
    """The ids written down, a folder of stand-ins first on the PATH, and nothing left whatever happens."""

    def stand_ins(self, *names):
        self.dir = tempfile.mkdtemp(prefix="parseh-stopping-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.ids = os.path.join(self.dir, "ids")
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin)
        for n in names:
            with open(os.path.join(self.bin, n), "w") as fh:
                fh.write(NEVER)
            os.chmod(os.path.join(self.bin, n), 0o755)
        self.addCleanup(self.end_them, self.ids)
        self.env = {"STOP_PIDS": self.ids, "PATH": self.bin + os.pathsep + os.environ["PATH"]}

    def pids(self, ids=None):
        try:
            with open(ids or self.ids) as fh:
                return [int(x) for x in fh.read().split()]
        except OSError:
            return []

    def end_them(self, ids=None):
        ids = ids or self.ids
        with open(ids + ".over", "w"):         # build.sh tries a TeX that died once more: not here
            pass
        for p in self.pids(ids):
            if alive(p):
                os.kill(p, signal.SIGKILL)

    def left(self):
        return [p for p in self.pids() if alive(p)]

    def laid(self, root):
        """`root` as a checkout build.sh builds in: the script, and lib/ as it is."""
        shutil.copy(os.path.join(ROOT, "build.sh"), root)
        if not os.path.exists(os.path.join(root, "lib")):
            os.symlink(LIB, os.path.join(root, "lib"))
        d = os.path.join(root, *B.strip("/").split("/"))
        os.makedirs(os.path.join(d, "reader"), exist_ok=True)
        for name, text in (("book.json", '{"title": "Storia", "language": "italian", "main": "main.tex"}'),
                           ("main.tex", "\\input{ch1}\n"), ("ch1.tex", "Una storia.\n"),
                           ("main.pdf", "the last whole PDF"), ("main.aux", "whole"), (".build-key", "an older key"),
                           ("reader/index.html", "the last whole reader"), (".reader-key", "older too")):
            with open(os.path.join(d, name), "w") as fh:
                fh.write(text)
        return d


class ACancelStops(Processes, Jobs):
    """Everything on A, the computer the job was sent to."""

    def setUp(self):
        super().setUp()
        self.stand_ins("lualatex", "xelatex", "atex")
        J.RUNNERS.update({k: v["run"] for k, v in J.KINDS.items()})             # the real ones
        for what in (self.on(self.A), mock.patch.dict(os.environ, self.env)):
            what.__enter__()
            self.addCleanup(what.__exit__, None, None, None)
        self.addCleanup(J.op_drop, "asker", {"id": JID, "cancelled": True}, None)

    def begin(self, kind, args, unit=None):
        self.rec = {"id": JID, "kind": kind, "unit": unit, "args": args, "asked_by": "asker", "asked_by_name": "Asker",
                    "state": "taken", "say": "", "at": time.time(), "result": None, "outputs": {}, "inputs": {}}
        with J._LOCK:
            J._doc()["doing"][JID] = self.rec
        self.thread = threading.Thread(target=J._work, args=(JID,), name="job-" + JID, daemon=True)
        self.thread.start()

    def begun(self, n=2):
        self.assertTrue(until(lambda: len(self.pids()) >= n or not self.thread.is_alive(), 30))
        self.assertGreaterEqual(len(self.left()), n, "it never began: %s" % self.rec)

    def cancelled(self):
        """The asker's drop, as it arrives; and what is left SOON after it."""
        J.op_drop("asker", {"id": JID, "cancelled": True}, None)
        t = time.monotonic()
        self.assertTrue(until(lambda: not self.left(), SOON), "still running %.0f s after the cancel: %s"
                        % (time.monotonic() - t, self.left()))
        self.thread.join(SOON)
        self.assertFalse(self.thread.is_alive(), "the job goes on %.0f s after the cancel" % (time.monotonic() - t))
        self.assertEqual(self.rec["state"], "cancelled")
        self.assertNotIn(JID, J._doc()["doing"])

    def book(self):
        import bookbuild
        d = self.laid(self.A.root)
        for what in (mock.patch.object(bookbuild, "ROOT", self.A.root), mock.patch.dict(bookbuild.JOBS, clear=True)):
            what.__enter__()
            self.addCleanup(what.__exit__, None, None, None)
        return bookbuild, d

    def as_it_was(self, d):
        for name, said in (("main.pdf", "the last whole PDF"), ("main.aux", "whole"), (".build-key", "an older key"),
                           ("reader/index.html", "the last whole reader"), (".reader-key", "older too")):
            with open(os.path.join(d, name)) as fh:
                self.assertEqual(fh.read(), said, name)
        self.assertFalse(os.path.exists(os.path.join(d, "main.log")), "there was no log before")
        self.assertEqual([n for n in os.listdir(d) if n.endswith(".back")], [])

    def test_a_book_build_and_the_last_whole_pdf_stays(self):
        bookbuild, d = self.book()
        self.begin("book-build", {"what": "pdf"}, BOOK)
        self.begun()
        with open(os.path.join(d, "main.pdf")) as fh:
            self.assertEqual(fh.read(), "half", "the stand-in had begun to write over it")
        self.cancelled()
        self.assertTrue(until(lambda: bookbuild.status(d)["state"] != "running", SOON))
        self.assertIn("cancelled it", " ".join(bookbuild.status(d)["log"]))
        self.as_it_was(d)

    def test_a_build_begun_on_this_computer_goes_on(self):
        """The job found it running and only followed it; and one the job began that somebody here asked for since."""
        bookbuild, d = self.book()
        for first in ("the job", "here"):
            with self.subTest(first):
                if first == "here":
                    bookbuild.start(d, "pdf")
                self.begin("book-build", {"what": "pdf"}, BOOK)
                self.begun()
                if first == "the job":
                    self.assertFalse(bookbuild.start(d, "pdf")[1], "joined")
                time.sleep(1.2)                                          # the job has looked at it
                J.op_drop("asker", {"id": JID, "cancelled": True}, None)
                self.thread.join(SOON)
                self.assertFalse(self.thread.is_alive(), "the job itself is over")
                time.sleep(1.0)
                self.assertEqual((len(self.left()), bookbuild.status(d)["state"]), (2, "running"))
                self.end_them()
                self.assertTrue(until(lambda: bookbuild.status(d)["state"] != "running", 30))
                os.remove(self.ids)
                os.remove(self.ids + ".over")

    def test_a_documents_pdf(self):
        sys.path[:0] = [p for p in (os.path.join(ROOT, "markdown", "app"), os.path.join(ROOT, "markdown", "exlex")) if p not in sys.path]
        import server
        self.A.w("markdown/library/english/a-doc/source.md", "---\ntitle: A doc\ntarget: en\n---\n\nText.\n")
        self.A.w("markdown/library/english/a-doc/meta.json", json.dumps({"id": "a-doc", "title": "A doc"}))
        out = self.A.w("markdown/library/english/a-doc/build/main.pdf", "the last whole PDF")
        with mock.patch.object(J, "DOC_BUILD", server.build_lent):
            self.begin("doc-build", {"scale": 1.5}, "doc:english/a-doc")
            self.begun()
            self.cancelled()
        with open(out) as fh:
            self.assertEqual(fh.read(), "the last whole PDF")
        self.assertTrue(server._doc_lock("a-doc").acquire(timeout=1), "the document can be built again")
        server._doc_lock("a-doc").release()

    def test_the_drawings(self):
        import latexdraw
        import latexthemes
        tex, theme = "\\draw (0,0) -- (1,1);", None
        info = {"path": os.path.join(self.bin, "atex"), "version": "TeX 3.14", "miktex": False}
        with mock.patch.object(latexdraw, "compiler", lambda name, fresh=False: dict(info)):
            resolved = latexthemes.resolve(theme)
            blocks = [{"tex": t, "theme": theme, "ck": latexdraw.content_key(t, resolved), "compiler": resolved["compiler"]}
                      for t in (tex, tex + " ")]
            self.begin("latex-draw", {"blocks": blocks})
            self.begun()
            self.cancelled()
            self.assertEqual(len(self.pids()), 2, "the second drawing was not begun")
        self.assertEqual(latexdraw._FAILED, {}, "a drawing that was stopped is not one that cannot be drawn")

    def tool(self, *names):
        """lib/ with these tools stood in for: the runner starts them as it starts the real ones."""
        for n in names:
            with open(os.path.join(self.dir, n), "w") as fh:
                fh.write(NEVER_PY)
        p = mock.patch.object(J, "LIB", self.dir)
        p.start()
        self.addCleanup(p.stop)

    def test_a_narrations_alignment(self):
        self.laid(self.A.root)
        self.tool("timestamp.py", "tex2html.py")
        self.begin("narration-align", {}, BOOK)
        self.begun()
        self.cancelled()
        self.assertEqual(len(self.pids()), 2, "the reader was not begun: there are no new times to show")

    def test_exact_word_times(self):
        import getstt
        self.tool("ctcalign.py")
        audio, segs = self.A.w("tmp/a.pcm", b"\0\1" * 100), self.A.w("tmp/s.json", "[]")
        with mock.patch.object(J, "_pull_inputs", lambda rec, say: {"audio.pcm": audio, "segments.json": segs}), \
                mock.patch.object(getstt, "aligner_path", lambda lang: self.dir):
            self.begin("word-align", {"lang": "it", "audio": "audio.pcm"})
            self.begun()
            self.cancelled()

    def test_an_estimate_by_the_sound(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("no NumPy")
        import wavealign
        n, texts = 6000, ["uno due tre quattro cinque sei sette otto"] * 900       # an hour of it
        values = [abs(math.sin(i / 9.0)) if (i // 40) % 4 else 0.0 for i in range(n * 60)]
        inside, answered = threading.Event(), []
        real, whole = wavealign._Engine._solve, wavealign.estimate_pieces

        def solve(*a, **k):
            inside.set()
            return real(*a, **k)
        with mock.patch.object(wavealign._Engine, "_solve", solve), \
                mock.patch.object(wavealign, "estimate_pieces", lambda *a, **k: answered.append(whole(*a, **k)) or answered[-1]):
            self.begin("estimate", {"kind": "point", "start": 0.0, "end": n * 60 / 100.0, "texts": texts, "values": values, "times": None})
            self.assertTrue(inside.wait(60))
            self.assertTrue(self.thread.is_alive())
            self.cancelled()
            self.assertFalse(answered, "it was worked out to the end after the cancel")

    def test_the_sound_of_an_estimate(self):
        import audiofile
        import syncunits
        with open(os.path.join(self.bin, "ffmpeg"), "w") as fh:                  # a long recording, read slowly
            fh.write('#!/bin/sh\necho $$ >> "$STOP_PIDS"\nexec %s -c "%s"\n' % (sys.executable,
                     "import sys,time\nwhile 1: sys.stdout.buffer.write(bytes(4000)); sys.stdout.flush(); time.sleep(.01)"))
        os.chmod(os.path.join(self.bin, "ffmpeg"), 0o755)
        src = self.A.w("tmp/rec.m4a", "sound")
        with mock.patch.object(audiofile, "ffmpeg", lambda: os.path.join(self.bin, "ffmpeg")), \
                mock.patch.object(syncunits, "locate", lambda uid: None), \
                mock.patch.object(syncunits, "path_of", lambda u, inner: src):
            self.begin("estimate", {"kind": "point", "start": 0.0, "end": 7200.0, "texts": ["a"], "inner": "rec.m4a"}, BOOK)
            self.begun(1)
            self.cancelled()

    def test_a_count(self):
        import glosscorpus
        import glosscount
        import tasks
        ended = threading.Event()

        def compile_(code, gloss, say=None, cancel=None, **kw):                  # as the real one: asked at each chunk
            while not cancel():
                time.sleep(0.05)
            ended.set()
            return {"state": "stopped"}
        with mock.patch.object(glosscorpus, "compile", compile_), mock.patch.object(tasks, "STORE", self.A.p("tasks")), \
                mock.patch.object(glosscount, "possible", lambda code, gloss: (True, "")):
            self.begin("gloss-count", {"code": "fa", "gloss": "en"})
            t = until(lambda: glosscount._live("fa", "en"), 10)
            self.assertTrue(until(lambda: tasks.get(t["id"])["state"] == "running", 5))
            self.cancelled()
            self.assertTrue(ended.wait(SOON), "the count goes on")
            self.assertTrue(until(lambda: tasks.get(t["id"])["state"] == "stopped", SOON))
            ended.clear()
            # one somebody began on this computer goes on
            tid = glosscount.start("fa", "it")
            self.begin("gloss-count", {"code": "fa", "gloss": "it"})
            time.sleep(1.2)
            J.op_drop("asker", {"id": JID, "cancelled": True}, None)
            self.thread.join(SOON)
            self.assertFalse(self.thread.is_alive())
            self.assertFalse(ended.wait(1.0), "somebody's own count was ended")
            tasks.cancel(tid)
            self.assertTrue(ended.wait(SOON))


@unittest.skipIf(os.name == "nt", "no signals of these on Windows")
class ParsehEnds(Processes, unittest.TestCase):
    """The real serve.py, in the middle of a job's build, ended each ordinary way."""

    WAYS = (("the page's Stop", lambda i: i.post("/__shutdown")),
            ("SIGTERM", lambda i: i.proc.send_signal(signal.SIGTERM)),
            ("Ctrl-C", lambda i: i.proc.send_signal(signal.SIGINT)),
            ("the window closed", lambda i: i.proc.send_signal(signal.SIGHUP)))

    def pressed(self, tool, begin, whole):
        """What a page of this computer began, by its own door; `whole(inst)` -> {file: what it held before}.  `begin`
        None: what Parseh began of itself as it started."""
        for name, how in self.WAYS:
            with self.subTest(name):
                self.stand_ins(tool)
                root = os.path.join(self.dir, "checkout")
                os.makedirs(root)
                self.laid(root)
                books = os.path.join(self.dir, "A", "root", "books")
                os.makedirs(os.path.dirname(books))
                os.symlink(os.path.join(root, "books"), books)
                inst = Install(self.dir, "A", env=dict(self.env, STOP_PROBE="" if begin else "1",
                                                          SYNC_JOBS_FAKE=json.dumps({"build_in": root})))
                self.addCleanup(inst.stop)
                inst.wait()
                before = whole(inst)
                if begin:
                    self.assertFalse(self.pids(), "nothing of the stand-ins runs before the press")
                    threading.Thread(target=begin, args=(inst,), daemon=True).start()
                self.assertTrue(until(lambda: len(self.left()) >= 2, 40), "it never began")
                pids = self.pids()
                how(inst)
                inst.proc.wait(20)
                self.assertTrue(until(lambda: not self.left(), SOON),
                                "Parseh is over, and of what its page began are left: %s" % self.left())
                self.assertEqual(len(self.pids()), len(pids), "and nothing was begun on the way out")
                for path, said in before.items():
                    with open(path) as fh:
                        self.assertEqual(fh.read(), said, path)

    @staticmethod
    def quiet(inst, path, body):
        try:
            inst.post(path, body)
        except Exception:           # Parseh is stopped while it answers
            pass

    def test_a_build_pressed_on_this_computers_page(self):
        d = lambda i: os.path.join(self.dir, "checkout", *B.strip("/").split("/"))
        self.pressed("lualatex", lambda i: self.quiet(i, "/" + B + "__build", {"what": "pdf", "send_to": "here"}),
                     lambda i: {os.path.join(d(i), "main.pdf"): "the last whole PDF",
                                os.path.join(d(i), "reader", "index.html"): "the last whole reader"})

    def test_a_documents_pdf_pressed_on_this_computers_page(self):
        def whole(inst):
            folder = os.path.join(self.dir, "A", "library", "english", "a-doc")
            os.makedirs(os.path.join(folder, "build"))
            for n, said in (("source.md", "---\ntitle: A doc\ntarget: en\n---\n\nText.\n"),
                            ("meta.json", json.dumps({"id": "a-doc", "title": "A doc"})),
                            ("build/main.pdf", "the last whole PDF")):
                with open(os.path.join(folder, n), "w") as fh:
                    fh.write(said)
            return {os.path.join(folder, "build", "main.pdf"): "the last whole PDF"}
        self.pressed("xelatex", lambda i: self.quiet(i, "/studio/api/docs/a-doc/build", {"send_to": "here"}), whole)

    def test_the_look_at_its_tex_as_parseh_starts(self):
        self.pressed("xelatex", None, lambda i: {})

    def ends(self, how):
        self.stand_ins("lualatex")
        root = os.path.join(self.dir, "checkout")
        os.makedirs(root)
        self.laid(root)
        books = os.path.join(self.dir, "A", "root", "books")
        os.makedirs(os.path.dirname(books))
        os.symlink(os.path.join(root, "books"), books)
        fake = {"real_build": {"root": root, "unit": BOOK}}
        inst = Install(self.dir, "A", env=dict(self.env, SYNC_JOBS_FAKE=json.dumps(fake)))
        self.addCleanup(inst.stop)
        inst.wait()
        self.assertTrue(until(lambda: len(self.left()) >= 2, 40), "the build never began")
        pids = self.pids()
        groups = {os.getpgid(p) for p in pids}
        own = os.getpgid(inst.proc.pid)
        how(inst)
        inst.proc.wait(20)
        self.assertTrue(until(lambda: not self.left(), SOON), "Parseh is over, and of its build are left: %s" % self.left())
        self.assertEqual(len(self.pids()), len(pids), "and nothing was begun on the way out")
        self.assertTrue(len(groups) == 1 and own not in groups, "the build was a group of its own")

    def test_by_SIGTERM(self):
        self.ends(lambda i: i.proc.send_signal(signal.SIGTERM))

    def test_by_CtrlC(self):
        self.ends(lambda i: i.proc.send_signal(signal.SIGINT))

    def test_by_the_window_closed(self):
        self.ends(lambda i: i.proc.send_signal(signal.SIGHUP))

    def test_by_the_pages_stop(self):
        self.ends(lambda i: i.post("/__shutdown"))


class EveryOtherProgram(Processes, unittest.TestCase):
    """The other programs a page here starts, each by the function that starts it: Parseh over, it is over."""

    BEGIN = {
        "an install of the sentence model": "import getsentmodel as g; g.tmp_dir = lambda: D; g._run([TOOL], print, 'x')",
        "an install of an analyzer": "import getanalysis as g; g.tmp_dir = lambda: D; s = g.stopping.started; "
                                      "g.stopping.started = lambda cmd, **kw: s([TOOL], **kw); g._run_pip([], print)",
        "an install of llama.cpp": "import llamaruntime as g; g.log_file = lambda: D + '/log'; g._run([TOOL], dict(os.environ, TMPDIR=D), print, None)",
        "the guide's compile": "import guidebuild as g; g.command = lambda guide=None: [TOOL]; g.start()",
        "a tool of Parseh's (an alignment, a reader)": "import inproc; inproc.run_python(TOOL_PY, [])",
        "ffmpeg cutting a recording": "import audiofile as g; g._run([TOOL])",
        "ffmpeg reading a recording's length": "import audiofile, clips as g; audiofile.ffmpeg = lambda: TOOL; g.plays(D)",
        "ffmpeg making a playable copy": "import filmkind as g; g.audiofile.ffmpeg = lambda: TOOL; g.audiofile.best_output = lambda: ('', []); g._convert(D, D + '/o')",
    }

    def test_each(self):
        for name, code in self.BEGIN.items():
            with self.subTest(name):
                self.stand_ins("tool")
                tool = os.path.join(self.bin, "tool")
                with open(tool + ".py", "w") as fh:
                    fh.write(NEVER_PY)
                script = ("import os, sys, threading, time\nD, TOOL = %r, %r\nTOOL_PY = TOOL + '.py'\n"
                          "sys.path[:0] = [%r, %r]\n"
                          "def go():\n    %s\nthreading.Thread(target=go, daemon=True).start()\n"
                          "end = time.time() + 30\n"
                          "while time.time() < end and not (os.path.exists(os.environ['STOP_PIDS']) and "
                          "len(open(os.environ['STOP_PIDS']).read().split()) >= 2): time.sleep(.05)\n"
                          "sys.exit(0)\n" % (self.dir, tool, LIB, os.path.join(ROOT, "youtube", "lib"), code))
                r = subprocess.run([sys.executable, "-c", script], cwd=self.dir, env=dict(os.environ, **self.env),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=60)
                self.assertEqual(len(self.pids()), 2, "it never began: " + r.stderr[-600:])
                self.assertTrue(until(lambda: not self.left(), SOON), "still running: %s" % self.left())


@unittest.skipIf(os.name == "nt", "a terminal's window closing sends no signal there")
class TheWindowClosed(unittest.TestCase):
    def test_the_parts_that_stop_their_own_programs_at_exit_do_so(self):
        """Drawings, a transcription, LaTeX packages and an install of speech to text end theirs at exit: a Parseh
        ended by the signal itself came to none of them."""
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r)\nimport atexit, os, signal, stopping\n"
                            "atexit.register(print, 'its own way out')\nos.kill(os.getpid(), signal.SIGHUP)\n"
                            "print('went on')" % LIB], capture_output=True, text=True, timeout=30,
                           preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_DFL))
        self.assertEqual((r.stdout, r.returncode), ("its own way out\n", 128 + signal.SIGHUP), r.stderr)


class WithNoJobRoundIt(unittest.TestCase):
    """stopping.run is subprocess.run: a build pressed on this computer's own page is what it always was."""
    SAY = "import os,sys; print(os.getpgid(0), os.getsid(0)); sys.stderr.write('e'); sys.exit(3)"

    def setUp(self):
        import stopping
        self.S = stopping

    def test_the_very_call(self):
        kw = dict(cwd="/", timeout=7, capture_output=True, env={"A": "b"}, stdin=subprocess.DEVNULL)
        with mock.patch.object(subprocess, "run", return_value="its answer") as run:
            self.assertEqual(self.S.run(["x"], **kw), "its answer")
        run.assert_called_once_with(["x"], **kw)
        with mock.patch.object(subprocess, "Popen", return_value="a process") as popen, self.S.started(["x"], cwd="/") as p:
            self.assertEqual(p, "a process")
        popen.assert_called_once_with(["x"], cwd="/")

    def test_the_same_group_answer_and_errors_and_in_a_job_only_the_group_differs(self):
        cmd = [sys.executable, "-c", self.SAY]
        want, got = subprocess.run(cmd, capture_output=True, text=True), self.S.run(cmd, capture_output=True, text=True)
        self.assertEqual((got.returncode, got.stdout, got.stderr), (want.returncode, want.stdout, want.stderr))
        self.assertEqual(int(got.stdout.split()[0]), os.getpgid(0), "Parseh's own group: its signals reach it")
        with self.S.job(lambda: False):
            job = self.S.run(cmd, capture_output=True, text=True)
        self.assertEqual((job.returncode, job.stderr, job.args), (3, "e", cmd))
        self.assertNotEqual(int(job.stdout.split()[0]), os.getpgid(0))
        for stopped in (None, lambda: False):
            with self.subTest("in a job" if stopped else "no job"), self.S.job(stopped):
                with self.assertRaises(FileNotFoundError):
                    self.S.run(["/no/such/program"])
                with self.assertRaises(subprocess.TimeoutExpired):
                    self.S.run([sys.executable, "-c", "import time; time.sleep(60)"], timeout=0.3)
                with self.assertRaises(subprocess.CalledProcessError):
                    self.S.run(cmd, check=True, capture_output=True)
                self.assertEqual(self.S.run(["cat"], input=b"x", capture_output=True).stdout, b"x")

    def test_what_ended_by_itself_is_not_said_to_be_stopped(self):
        asked = []
        with self.S.job(lambda: bool(asked)):
            with self.S.started([sys.executable, "-c", "pass"]) as p:
                p.wait()
                asked.append(1)
            with self.assertRaises(self.S.Stopped):
                self.S.run(["true"])
        self.assertEqual(self.S._RUNNING, set())


if __name__ == "__main__":
    unittest.main()
