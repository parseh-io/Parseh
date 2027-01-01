#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The server tests/sentmodel_door.mjs drives: Parseh's real handler, its real Settings -> Sentence model page and
routes, on a TEMPORARY tree.

    python3 tests/sentmodel_harness.py                  a made-up download on 127.0.0.1 (tests/sentmodelfake.py)
    python3 tests/sentmodel_harness.py --as-phone       the same, for another device let in
    python3 tests/sentmodel_harness.py --real <folder>  the REAL PyTorch and LaBSE, really fetched into <folder> and
                                                        kept there: nothing in config/ is touched

Prints `READY {json}` once listening; then one JSON command a line on stdin, `OK [json]` for each:
    {"cmd": "slow", "seconds": 0.05}     each 64 KB of the model's big file takes this long (0: full speed)
    {"cmd": "fail", "status": 503}       the model's big file is answered with this status (0: served again)
    {"cmd": "drop", "file": "config.json"}   one model file taken away, so that an install has something to fetch
    {"cmd": "place", "size": "small"}    a writing model's file put there by hand: whole by its size, with no record
    {"cmd": "unplace"}                   and taken away again
    {"cmd": "requests"}                  [[path, Range], ...] the made-up server was asked, then forgotten
    {"cmd": "job"}                       the install's job
SIGTERM removes the temp tree (never the --real folder)."""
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
import getsentmodel     # noqa: E402
import langstamp        # noqa: E402
import languages        # noqa: E402
import latexthemes      # noqa: E402
import network          # noqa: E402
import newlang          # noqa: E402
import offline          # noqa: E402
import prefs            # noqa: E402
import prompts          # noqa: E402
import serve            # noqa: E402
import speechconfig     # noqa: E402
import analysisconfig   # noqa: E402

AS_PHONE = "--as-phone" in sys.argv[1:]
REAL = sys.argv[sys.argv.index("--real") + 1] if "--real" in sys.argv[1:] else ""
tmp = Path(tempfile.mkdtemp(prefix="parseh-sentmodel-door-test-"))
network.STORE = str(tmp / "config" / "network.json")
prefs.STORE = str(tmp / "config" / "prefs.json")
import glossjob                                     # noqa: E402
glossjob.PACE_STORE = str(tmp / "config" / "glosspace.json")    # how long glossing took (a0.8.7)
import drafts  # noqa: E402  the app mode's drafts kept on the server (lib/drafts.py, a0.7.1); the tasks beside them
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
serve.Handler.log_request = lambda self, *a, **k: None
serve.Handler.log_message = lambda self, *a: None
if AS_PHONE:
    for patched in (mock.patch.object(network, "where", lambda ip, doc=None: network.LAN),
                    mock.patch.object(network, "may_connect", lambda ip, doc=None: True),
                    mock.patch.object(network, "let_in", lambda *a, **k: True)):
        patched.start()

fake = None
BIG = "/m/model.safetensors"
if REAL:
    getsentmodel.FOLDER = REAL
else:
    import glossmodel      # a fresh computer: the door's other two models (light, writing) absent too (a0.8.7)
    import glossmodelsent
    glossmodel.FOLDER = glossmodelsent.FOLDER = str(tmp / "glossmodel")
    glossmodel.WRITING = str(tmp / "glossmodel" / "writing.json")
    import llamaruntime     # and the program a writing model runs in (a0.8.8)
    import glossmodelwriteget
    glossmodelwriteget.FOLDER = str(tmp / "glossmodel" / "writing")
    llamaruntime.HOME = str(tmp / "llm-scoring")
    llamaruntime.FOLDER = str(tmp / "llm-scoring" / "runtime")
    import sentmodelfake
    fake = sentmodelfake.Server({})
    # a big file the bar can be seen moving through, and Stop pressed in
    sentmodelfake.use(fake, str(tmp / "sentmodel"), dict(sentmodelfake.MODEL, **{"model.safetensors": os.urandom(6 << 20)}))
    fake.slow[BIG] = 0.04


def command(line):
    c = json.loads(line)
    what = c.get("cmd")
    if what == "job":
        return getsentmodel.job()
    if fake is None:
        raise ValueError("no made-up server with --real")
    if what == "slow":
        fake.slow[BIG] = float(c.get("seconds") or 0)
    elif what == "fail":
        if c.get("status"):
            fake.fail[BIG] = int(c["status"])
        else:
            fake.fail.pop(BIG, None)
    elif what == "drop":
        import sentmodelpins
        name = c["file"]
        if name not in sentmodelpins.MODEL_FILES:
            raise ValueError("no such file")
        try:
            os.unlink(os.path.join(getsentmodel.model_dir(), *name.split("/")))
        except FileNotFoundError:
            pass
    elif what == "place":
        import glossmodelwrite
        z = glossmodelwrite.SIZES[c["size"]]
        os.makedirs(glossmodelwriteget.FOLDER, exist_ok=True)
        with open(os.path.join(glossmodelwriteget.FOLDER, z["file"]), "wb") as f:
            f.truncate(z["size"])           # sparse: its size, and no room taken
    elif what == "unplace":
        shutil.rmtree(glossmodelwriteget.FOLDER, ignore_errors=True)
    elif what == "requests":
        out = [list(r) for r in fake.requests]
        fake.requests.clear()
        return out
    else:
        raise ValueError("no such command: %r" % what)
    return None


def main():
    srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("READY " + json.dumps({"port": srv.server_address[1], "folder": getsentmodel.FOLDER, "real": bool(REAL)}),
          flush=True)

    def bye(*_a):
        getsentmodel.stop_all()
        if fake is not None:
            fake.close()
        shutil.rmtree(tmp, ignore_errors=True)
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    for line in sys.stdin:
        try:
            out = command(line)
            print("OK" + ((" " + json.dumps(out)) if out is not None else ""), flush=True)
        except Exception as e:      # noqa: BLE001
            print("ERR %s" % e, flush=True)
    bye()


if __name__ == "__main__":
    main()
