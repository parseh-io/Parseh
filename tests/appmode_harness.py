#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One whole Parseh in a temporary tree, started the way an app starts it
(lib/appmode.py), for tests/smart/journey/app-start.mjs and core-start.mjs: the REAL serve.main, with every
store pointed into the tree by tests/cardkit_harness.py's serve_it.

    python3 tests/appmode_harness.py serve <tmp> <port>

The app mode itself comes from the environment the test sets (PARSEH_APP,
PARSEH_APP_KEY, ...), exactly as the app sets it.  Unlike serve_it, the
arguments are only the port: no --http, no --local -- what the server binds
and speaks is the app mode's to decide, or config/network.json's.

APPTEST_NO_SECOND_PYTHON=1 makes every subprocess whose program is this very
Python raise, and writes it down in <tmp>/second-python.log: an app's
embedded Python cannot start another one.

Without it, a tool is run by a second Python (lib/inproc.py way() "process") that builds into
this tree (tests/toolchild.py); APPTEST_BUILD_PROCESS=1 puts in the shell's :build process of
build 4 instead (tests/fake_buildprocess.py), each run written down in <tmp>/build-process.log.

APPTEST_ARGS="--http --local" adds serve.py's own arguments (the mode off, as
every other suite boots it).

The books' shelf is the tree's own (root/books), the library page is written
there, and YouTube is never asked about a video.
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))


def no_second_python(tmp):
    real = subprocess.Popen
    log = tmp / "second-python.log"

    class Guarded(real):
        def __init__(self, args, *a, **kw):
            argv = [args] if isinstance(args, (str, bytes, os.PathLike)) else list(args)
            prog = str(argv[0]) if argv else ""
            if prog and os.path.realpath(prog) == os.path.realpath(sys.executable):
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write(" ".join(map(str, argv)) + "\n")
                raise OSError("an app's Python cannot start a second Python: %s" % argv[1:2])
            super().__init__(args, *a, **kw)
    subprocess.Popen = Guarded


def serve_tree(tmp, port):
    tmp = Path(tmp)
    for d in ("config", "root/books", "root/youtube/videos", "library", "exercises", "anki", "tray"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    import inproc
    if os.environ.get("APPTEST_NO_SECOND_PYTHON") == "1":
        no_second_python(tmp)
        # a device whose shell has no :build process (before build 4): every tool in this one process
        inproc.FORCE = "here"
    else:
        # a second Python where the app mode asks for one (lib/inproc.py way()), building into this tree
        os.environ["APPDEV_TOOL_TREE"] = str(tmp)
        inproc.CHILD = lambda script, args: [sys.executable, str(REPO / "tests" / "toolchild.py"), script] + list(args)
        if os.environ.get("APPTEST_BUILD_PROCESS") == "1":
            # the shell's :build process of build 4 (tests/fake_buildprocess.py), every run written down
            import fake_buildprocess
            fake_buildprocess.install(tree=tmp, log=str(tmp / "build-process.log"))
    import books
    shelf = str(tmp / "root" / "books")
    books.BOOKS_DIR = shelf
    real_all = books.all_books
    books.all_books = lambda root=None, language=None: real_all(root or shelf, language)
    # the tree's lib/ is the checkout's, as a reader built in the tree climbs to it
    if not (tmp / "root" / "lib").exists():
        os.symlink(str(REPO / "lib"), str(tmp / "root" / "lib"))
    import serve
    serve.TLS_DIR = str(tmp / "tls")            # never the checkout's certificate
    slow = os.environ.get("APPTEST_SLOW_RESUMER")
    if slow:
        # "<name>:<seconds>": a resumer that takes that long, for a task left open (tests/test_tasks.py)
        import tasks
        import time
        name, secs = slow.rsplit(":", 1)
        tasks.resumer(name, lambda t, s=float(secs): (t("Going on after the restart"), time.sleep(s), {})[2])
    restart_hooks(tmp, serve)
    import ytpages
    ytpages.oembed = lambda vid: {}
    real_main = serve.main

    def main():
        sys.argv = ["serve.py"] + (os.environ.get("APPTEST_ARGS") or "").split() + [str(port)]
        real_main()
    serve.main = main
    import cardkit_harness
    cardkit_harness.serve_it(tmp, port, True, "tray")


def restart_hooks(tmp, serve):
    """The a0.7.5 P4 seams, for this harness and tests/app_device.py alike (tests/test_restart_resume.py,
    tests/app_restart.mjs): a fake reading-help downloader, a fake "get everything", a slow stand-in restore, a fake
    analyzers' install, and how long a resumer waits for the shell's first network report."""
    tmp = Path(tmp)
    if os.environ.get("APPTEST_FAKE_READING"):
        # a0.7.5 P4: the dictionaries' downloader fetches one file from the test's own server (tests/fake_reading.py)
        os.environ.setdefault("APPTEST_FAKE_READING_DIR", str(tmp / "fake-reading"))
        import lookuppage
        lookuppage.MODULES["dict"] = "fake_reading"
        if os.environ.get("APPTEST_FAKE_QUEUE"):
            # "get everything" fetches these steps ("dict:de,corpus:de-en"), each one file from the test's server
            steps = [tuple(s.split(":", 1)) for s in os.environ["APPTEST_FAKE_QUEUE"].split(",")]
            for kind, _key in steps:
                lookuppage.MODULES[kind] = "fake_reading"
            import fake_reading
            serve.queue_steps = lambda code, gloss: [s for s in steps
                                                     if not os.path.exists(fake_reading.dest(*s[1].split("-")))]
    slow_restore = os.environ.get("APPTEST_SLOW_RESTORE")
    if slow_restore:
        # a0.7.5 P4: each shelf of a backup of everything is "put back" by a stand-in that takes that many seconds
        # and writes its name in <tmp>/restored.log when it is done (tests/test_restart_resume.py)
        import wholebackup
        real_env = serve.Handler._whole_env

        def whole_env(self):
            env = real_env(self)

            def fake(part):
                def put(path, replace):
                    __import__("time").sleep(float(slow_restore))
                    with open(str(tmp / "restored.log"), "a", encoding="utf-8") as fh:
                        fh.write(part + "\n")
                    return {"restored": [part], "kept": [], "warnings": []}
                return put
            return wholebackup.Env(pack=env.pack, restore={p: fake(p) for p in env.restore},
                                   anki=env.anki, clips=env.clips)
        serve.Handler._whole_env = whole_env
    if os.environ.get("APPTEST_FAKE_ANALYSIS"):
        # Install again runs a stand-in that takes that many seconds and installs nothing
        import tasks
        import time as _time
        secs = float(os.environ["APPTEST_FAKE_ANALYSIS"])
        tasks.resumer("analysis-install", lambda t: (t("Installing again"), _time.sleep(secs), {"line": "Done"})[2])
    if os.environ.get("APPTEST_REPORT_GRACE"):
        import metered
        metered.REPORT_GRACE = float(os.environ["APPTEST_REPORT_GRACE"])


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "serve":
        sys.exit(__doc__)
    serve_tree(sys.argv[2], int(sys.argv[3]))
