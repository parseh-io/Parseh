# SPDX-License-Identifier: GPL-3.0-or-later
"""ALL THE LATEX DRAWINGS MADE AT ONCE, BY THE REAL HELPER: a process of its own, at the lowest priority, that ends when Parseh is killed.  Its
rules: fn/studio-latex-batch.py."""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
import latexbatch
import latexdraw


@unittest.skipUnless(sys.platform.startswith("linux"), "reads /proc")
@unittest.skipUnless(__import__("shutil").which("xelatex"), "no xelatex: the real helper makes real drawings")
class TheRealHelper(unittest.TestCase):
    """Started as the server starts it, on a temporary library, with the TeX this computer has"""

    def setUp(self):
        import store
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.was = store.use_library(base / "library")
        self.addCleanup(store.use_library, self.was)
        (base / "library").mkdir()
        import latexthemes
        import texpackages
        self.saved = (latexdraw.DRAWN, latexthemes.STORE, texpackages.TREE)
        latexdraw.DRAWN, latexthemes.STORE, texpackages.TREE = str(base / "drawn"), str(base / "latex.json"), str(base / "texmf")
        self.addCleanup(self.restore, latexthemes, texpackages)
        latexbatch._JOB.clear()
        self.addCleanup(latexbatch.clear)
        self.ids = [store.create("---\ntitle: R%d\ntarget: en\n---\n\n::::latex\n\\textbf{real %d}\n::::\n\nA [\\textit{mark %d}]{latex}.\n" % (i, i, i))["id"]
                    for i in range(8)]
        self.env = {"library": str(base / "library"), "drawn": latexdraw.DRAWN, "themes": latexthemes.STORE, "tex_tree": texpackages.TREE}

    def restore(self, latexthemes, texpackages):
        latexdraw.DRAWN, latexthemes.STORE, texpackages.TREE = self.saved

    @staticmethod
    def nice_of(pid):
        try:
            with open("/proc/%d/stat" % pid, encoding="ascii") as fh:
                return int(fh.read().rsplit(")", 1)[1].split()[16])
        except (OSError, ValueError, IndexError):
            return None

    def test_it_makes_the_drawings_at_the_lowest_priority_and_so_does_its_tex(self):
        t = time.time()
        st = latexbatch.start(self.ids, self.env)
        self.assertLess(time.time() - t, 0.5, "start answers at once")
        pid = latexbatch._JOB["proc"].pid
        niceness, tex_nice = set(), set()
        end = time.time() + 60
        while time.time() < end and latexbatch.status()["running"]:
            niceness.add(self.nice_of(pid))
            for name in os.listdir("/proc"):
                if name.isdigit():
                    try:
                        with open("/proc/%s/stat" % name, encoding="ascii") as fh:
                            raw = fh.read()
                        parts = raw.rsplit(")", 1)
                        if "xelatex" in parts[0] and int(parts[1].split()[1]) == pid:
                            tex_nice.add(int(parts[1].split()[16]))
                    except (OSError, ValueError, IndexError):
                        pass
            time.sleep(0.02)
        st = latexbatch.status()
        self.assertEqual((16, 16, 0), (st["total"], st["made"], st["failed"]), st)
        self.assertEqual({19}, niceness - {None}, "the helper works at nice 19")
        self.assertTrue(tex_nice and tex_nice == {19}, "and so does every TeX it starts: %s" % tex_nice)

    def test_it_ends_when_the_process_that_started_it_is_killed(self):
        base = Path(self.tmp.name)
        script = (
            "import sys, json, time\n"
            "sys.path[:0] = %r\n"
            "import latexbatch, latexdraw\n"
            "latexdraw.DRAWN = %r\n"
            "latexbatch.start(%r, %r)\n"
            "print(latexbatch._JOB['proc'].pid, flush=True)\n"
            "time.sleep(300)\n" % ([str(ROOT / "lib")], latexdraw.DRAWN, self.ids, self.env))
        # many more documents, so that the helper is still at it when the parent goes
        parent = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: parent.poll() is None and parent.kill())
        helper = int(parent.stdout.readline())
        time.sleep(0.5)
        os.kill(parent.pid, signal.SIGKILL)
        parent.wait()
        end = time.time() + 12
        while time.time() < end and os.path.exists("/proc/%d" % helper) and self._alive(helper):
            time.sleep(0.2)
        self.assertFalse(self._alive(helper), "the helper outlived the server that started it")

    @staticmethod
    def _alive(pid):
        try:
            with open("/proc/%d/stat" % pid, encoding="ascii") as fh:
                return fh.read().rsplit(")", 1)[1].split()[0] not in ("Z", "X")
        except OSError:
            return False
