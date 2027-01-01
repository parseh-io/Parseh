#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Parseh's REAL handler on a temporary set of stores, for tests/no_terminal.mjs (TO-DO §5, a0.6.3
lane J1: no page tells anyone to type a command).

Every store a page here may write points into the temporary folder: prefs, network, the offline
digests, the reading downloads' folders, the word models' home (PKUSEG_HOME).  The library page is
the tree's own <tmp>/root/books/index.html (READY says where): the server is rooted at <tmp>/root, whose
every entry but books/ is a link to the checkout's.

Three things are FAKED, because doing them for real downloads to this computer:
  - the packages of the environment (runtime.status/find_env/complete_env): rapidfuzz and zstandard
    start missing, and adding them takes a second and writes two log lines;
  - Chinese's word models (words.fetch_models): written as the empty files segmenter.models looks for;
  - the analyzer being installed (segmenter.available) -- so the row offers Get it.
Everything else -- the routes, the jobs, the pages and their scripts -- is Parseh's own.

Prints READY {port}; reads nothing; ends on SIGTERM.
"""
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
tmp = Path(tempfile.mkdtemp(prefix="parseh-no-terminal-test-"))
os.environ["PKUSEG_HOME"] = str(tmp / "pkuseg")
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", ".", "tests"):
    sys.path.insert(0, str(ROOT / p))
import analysisconfig   # noqa: E402
import corpus           # noqa: E402
import getmt            # noqa: E402
import langstamp        # noqa: E402
import languages        # noqa: E402
import latexthemes      # noqa: E402
import lookup           # noqa: E402
import network          # noqa: E402
import newlang          # noqa: E402
import offline          # noqa: E402
import prefs            # noqa: E402
import prompts          # noqa: E402
import runtime          # noqa: E402
import segmenter        # noqa: E402
import serve            # noqa: E402
import speechconfig     # noqa: E402
import words            # noqa: E402
import ytpages          # noqa: E402

network.STORE = str(tmp / "config" / "network.json")
prefs.STORE = str(tmp / "config" / "prefs.json")
import glossjob                                     # noqa: E402
glossjob.PACE_STORE = str(tmp / "config" / "glosspace.json")    # how long glossing took (a0.8.7)
import drafts  # the app mode's drafts kept on the server (lib/drafts.py, a0.7.1)
drafts.STORE = str(tmp / "config" / "drafts.json")
import tasks                                        # noqa: E402
tasks.STORE = str(tmp / "config" / "tasks")    # the tasks left open (a0.8.7: a constant the check sees)
# the glossing doors' and the texts door's data folders (a0.8.7): this tree's, never the checkout's
import glosscorpus, glosslexicon, glossreview, texts  # noqa: E401,E402
glosscorpus.CORPUS_DIR = os.path.join(str(tmp), 'corpus')
glosscorpus.LEXICON_DIR = os.path.join(str(tmp), 'lexicon')
glosslexicon.LEXICON_DIR = os.path.join(str(tmp), 'lexicon')
texts.STORE = os.path.join(str(tmp), 'texts')
glossreview.STORE = os.path.join(str(tmp), 'review')
for _d in (glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR, glosslexicon.LEXICON_DIR, texts.STORE):
    os.makedirs(_d, exist_ok=True)
offline.DIGESTS = str(tmp / "config" / "digests.json")
offline.WHERES = str(tmp / "config" / "wheres.json")
prompts.STORE = str(tmp / "config" / "prompts.json")
latexthemes.STORE = str(tmp / "config" / "latex.json")
languages.PERSONAL = newlang.PERSONAL = langstamp.PERSONAL = str(tmp / "config" / "languages.json")
speechconfig.CONFIG = tmp / "config" / "speech.json"
analysisconfig.STORE = str(tmp / "config" / "analysis.json")
lookup.DICT_DIR = str(tmp / "dict")
corpus.CORPUS_DIR = str(tmp / "corpus")
getmt.MT_DIR = str(tmp / "mt")
getmt.ENGINE_DIR = str(tmp / "mt" / "engine")
os.makedirs(lookup.DICT_DIR, exist_ok=True)
ytpages.VIDEOS = str(ROOT / "tests" / "fixtures" / "videos")      # read, never written
# THE SHELF, the tree's own: an empty books/ under a root of the tree's whose every other entry is the checkout's
# (a link), so that the Books page the server writes and serves -- serve.books_page_write runs lib/make_index.py with
# PARSEH_BOOKS_DIR = books.BOOKS_DIR, and the handler serves serve.ROOT -- is never the checkout's books/index.html
import books            # noqa: E402
site = tmp / "root"
(site / "books").mkdir(parents=True)
for entry in ROOT.iterdir():
    if entry.name not in ("books", ".git", ".cache", ".tmp"):
        os.symlink(str(entry), str(site / entry.name))
books.BOOKS_DIR = str(site / "books")
os.environ["PARSEH_BOOKS_DIR"] = books.BOOKS_DIR
serve.ROOT = serve._AtRoot.directory = str(site)
serve.Handler.log_request = lambda self, *a, **k: None
serve.Handler.log_message = lambda self, *a: None

# ---- the environment's packages: two missing until "added"
HAVE = {"rapidfuzz": False, "zstandard": False}


def status():
    return {"packages": [{"module": m, "name": n, "what": w, "have": HAVE.get(n, True)}
                         for m, n, w in runtime.PACKAGES]}


def complete_env(prefix, python, report):
    report.step("packages", "the packages", "running", "adding rapidfuzz, zstandard")
    report.log("Collecting rapidfuzz")
    time.sleep(1.0)
    report.log("Successfully installed rapidfuzz zstandard")
    HAVE.update(rapidfuzz=True, zstandard=True)
    report.step("packages", "the packages", "done", "all present")
    return True


runtime.status = status
runtime.find_env = lambda: (str(tmp / "env"), str(tmp / "env" / "bin" / "python"))
runtime.complete_env = complete_env


# ---- Chinese's word models: the analyzer is here, its models are not
def fetch_models(code, say=print):
    time.sleep(1.0)
    for m in segmenter.MODELS[code]:
        d = os.path.join(segmenter.pkuseg_home(), m["name"])
        os.makedirs(d, exist_ok=True)
        open(d + ".zip", "wb").close()
        for f in m["files"]:
            open(os.path.join(d, f), "wb").close()
    say("fetched")
    return True


segmenter.available = lambda code: code in segmenter.BACKENDS
words.fetch_models = fetch_models


def main():
    srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("READY " + json.dumps({"port": srv.server_address[1], "tmp": str(tmp), "books": books.BOOKS_DIR}),
          flush=True)

    def bye(*_a):
        shutil.rmtree(tmp, ignore_errors=True)
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    for _line in sys.stdin:
        pass
    bye()


if __name__ == "__main__":
    main()
