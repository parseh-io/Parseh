#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The server Settings -> Models is driven against (a0.8.7): Parseh's real handler, page and routes, on a TEMPORARY
tree, with the REAL models fetched into a folder that is kept.

    python3 tests/glossmodel_harness.py <keep> [--stt <speech program folder>] [--llama <python>] [--data <tree>]
                                         [--as-phone]

  <keep>      glossmodel/ is made there and kept (the models are fetched once)
  --stt       the speech program's folder (stt/), where the light model's program runs; absent: an empty one, and the
              light model's install fetches the program too
  --llama     an installed llama.cpp program's Python (llm-scoring/runtime/bin/python), for the writing model;
              absent: <keep>/llm-scoring, empty at first, where the page installs it
  --data      a tree with corpus/ and dict/ (the earning's questions come from them)

Prints `READY {json}` once listening.  SIGTERM removes the temp tree (never <keep>).  Nothing in config/ is touched.
"""
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", ".", "tests"):
    sys.path.insert(0, str(ROOT / p))
import analysisconfig   # noqa: E402
import corpus           # noqa: E402
import getstt           # noqa: E402
import glossmodel       # noqa: E402
import glossmodelsent   # noqa: E402
import glossmodelwriteget   # noqa: E402
import langstamp        # noqa: E402
import languages        # noqa: E402
import latexthemes      # noqa: E402
import llamaruntime     # noqa: E402
import lmlikelihoodconfig   # noqa: E402
import lookup           # noqa: E402
import network          # noqa: E402
import newlang          # noqa: E402
import offline          # noqa: E402
import prefs            # noqa: E402
import prompts          # noqa: E402
import serve            # noqa: E402
import speechconfig     # noqa: E402


def arg(name):
    a = sys.argv[1:]
    return a[a.index(name) + 1] if name in a else ""


KEEP = Path(sys.argv[1]).resolve()
tmp = Path(tempfile.mkdtemp(prefix="parseh-glossmodel-door-"))
network.STORE = str(tmp / "config" / "network.json")
prefs.STORE = str(tmp / "config" / "prefs.json")
import glossjob                                     # noqa: E402
glossjob.PACE_STORE = str(tmp / "config" / "glosspace.json")    # how long glossing took (a0.8.7)
import drafts  # noqa: E402
drafts.STORE = str(tmp / "config" / "drafts.json")
import tasks                                        # noqa: E402
tasks.STORE = str(tmp / "config" / "tasks")    # the tasks left open (a0.8.7: a constant the check sees)
# the glossing doors' and the texts door's data folders (a0.8.7): this tree's, never the checkout's
import glosscorpus, texts  # noqa: E401,E402
glosscorpus.CORPUS_DIR = os.path.join(str(tmp), 'corpus')
glosscorpus.LEXICON_DIR = os.path.join(str(tmp), 'lexicon')
texts.STORE = os.path.join(str(tmp), 'texts')
for _d in (glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR, texts.STORE):
    os.makedirs(_d, exist_ok=True)
offline.DIGESTS = str(tmp / "config" / "digests.json")
offline.WHERES = str(tmp / "config" / "wheres.json")
prompts.STORE = str(tmp / "config" / "prompts.json")
latexthemes.STORE = str(tmp / "config" / "latex.json")
languages.PERSONAL = newlang.PERSONAL = langstamp.PERSONAL = str(tmp / "config" / "languages.json")
speechconfig.CONFIG = tmp / "config" / "speech.json"
analysisconfig.STORE = str(tmp / "config" / "analysis.json")
lmlikelihoodconfig.CONFIG = tmp / "config" / "lm-likelihood.json"
# the program a writing model runs in: an installed one, or this tree's own folder, where the page installs it
llamaruntime.HOME = str(KEEP / "llm-scoring")
if arg("--llama"):
    llamaruntime.FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(arg("--llama"))))
else:
    llamaruntime.FOLDER = str(KEEP / "llm-scoring" / "runtime")
lmlikelihoodconfig.DEFAULTS["python"] = llamaruntime.python()
glossmodel.FOLDER = glossmodelsent.FOLDER = str(KEEP / "glossmodel")
glossmodel.WRITING = str(KEEP / "glossmodel" / "writing.json")
glossmodelwriteget.FOLDER = str(KEEP / "glossmodel" / "writing")
stt = arg("--stt") or str(tmp / "stt")
getstt.STT_DIR = stt
if arg("--data"):
    lookup.DICT_DIR = os.path.join(arg("--data"), "dict")
    corpus.CORPUS_DIR = os.path.join(arg("--data"), "corpus")
# the lexicon's questions (glosslexicon.earning_items) read the Words packs beside the corpora, and the lexicon is made
# in the temporary tree: never Parseh's own folders
import glosslexicon     # noqa: E402
import wordpack         # noqa: E402
wordpack.CORPUS_DIR = corpus.CORPUS_DIR
glosslexicon.LEXICON_DIR = str(tmp / "lexicon")
serve.Handler.log_request = lambda self, *a, **k: None
serve.Handler.log_message = lambda self, *a: None
if "--as-phone" in sys.argv[1:]:
    for patched in (mock.patch.object(network, "where", lambda ip, doc=None: network.LAN),
                    mock.patch.object(network, "may_connect", lambda ip, doc=None: True),
                    mock.patch.object(network, "let_in", lambda *a, **k: True)):
        patched.start()


def main():
    srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("READY " + json.dumps({"port": srv.server_address[1], "keep": str(KEEP), "stt": stt}), flush=True)

    def bye(*_a):
        glossmodelsent.stop()
        glossmodelwriteget.stop()
        glossmodelsent.stop_worker()
        glossmodel.close_writer()
        shutil.rmtree(tmp, ignore_errors=True)
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    for line in sys.stdin:
        c = json.loads(line)
        if c.get("cmd") == "jobs":
            print("OK " + json.dumps({"light": glossmodelsent.job(), "writing": glossmodelwriteget.job()}), flush=True)
        else:
            print("ERR no such command", flush=True)
    bye()


if __name__ == "__main__":
    main()
