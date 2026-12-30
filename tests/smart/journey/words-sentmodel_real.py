# SPDX-License-Identifier: GPL-3.0-or-later
"""The steps of journey/words-sentmodel.mjs, which starts it.  Internal: under tests/.

    python3 tests/smart/journey/words-sentmodel_real.py <tree>

Said on the last line, as JSON: [{name, ok, seen}, ...]."""
import json
import os
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

HERE, TREE = Path(__file__).resolve().parents[1], Path(sys.argv[1])
sys.path.insert(0, str(HERE))
import door                                                    # noqa: E402
door.paths()
import download                                                # noqa: E402
import getsentmodel                                            # noqa: E402
import goonatonce                                              # noqa: E402
import sentmodel                                               # noqa: E402
import sentmodelfake                                           # noqa: E402
import sentmodelpins as pins                                   # noqa: E402
import tasks                                                   # noqa: E402

CHECKS = []


def ok(v, name, seen=None):
    CHECKS.append({"name": name, "ok": bool(v), "seen": None if v else repr(seen if seen is not None else v)[:900]})


def ended():
    while getsentmodel.running():
        time.sleep(0.05)
    return getsentmodel.job()


def main():
    if getsentmodel.cannot_run():
        return ok(False, "this Python can make the model's environment", getsentmodel.cannot_run())
    tasks.STORE = str(TREE / "tasks")
    server = sentmodelfake.Server({})
    undo = sentmodelfake.use(server, str(TREE / "sentmodel"))
    try:
        getsentmodel.start()
        job = ended()
        ok(job["state"] == "done" and getsentmodel.installed(), "pip puts the two packages in an environment of the model's own", job)
        got = subprocess.run([getsentmodel.python(), "-I", "-c", "import torch, transformers; print(torch.__version__, transformers.__version__)"],
                             capture_output=True, text=True).stdout.split()
        ok(got == [pins.TORCH_VERSION + "+cpu", pins.TRANSFORMERS_VERSION], "its Python has them, at the versions pinned", got)
        mark = getsentmodel._read_json(os.path.join(getsentmodel.runtime_dir(), getsentmodel.RUNTIME_MARK))
        ok(mark.get("generation") == pins.GENERATION, "the environment says which pins it was made from", mark)
        program()
        ok(getsentmodel.remove() and not os.path.exists(getsentmodel.FOLDER), "removed: the whole folder is gone")
    finally:
        undo()
    # Go on pressed the moment the page says "stopped", pip being at work (tests/goonatonce.py)
    undo, case = sentmodelfake.use(server, str(TREE / "again" / "sentmodel")), unittest.TestCase()
    try:
        goonatonce.check(case, getsentmodel, "_run", getsentmodel.start, str(TREE / "again"))
        ok(getsentmodel.installed(), "gone on with the moment it says it is stopped, it is installed")
    except AssertionError as e:
        ok(False, "gone on with the moment it says it is stopped, it is installed", str(e))
    finally:
        case.doCleanups()
        undo()
        server.close()


def program():
    """The scorer over a program that answers the worker's protocol from the texts alone."""
    getsentmodel.WORKER = str(TREE / "worker.py")
    Path(getsentmodel.WORKER).write_text(sentmodelfake.FAKE_WORKER, encoding="utf-8")
    runs = getsentmodel.WORKER_PROGRAM.alive
    with sentmodel.open() as s:
        ok(s.pin == getsentmodel.pin() and getsentmodel.in_use(), "while a build holds it, it is in use")
        try:
            getsentmodel.remove()
            ok(False, "in use, it is not removed")
        except getsentmodel.ModelError:
            ok(True, "in use, it is not removed")
        got = s.score([("the cat", "the cat"), ("a b", "c d")])
        ok(got == [1.0, 0.0], "the program scores the pairs, in their order", got)
        spans = [[[0, 1]], [[2, 3]]]
        got = s.links([{"a": "x y", "b": "u v", "a_spans": spans, "b_spans": spans}], 8)
        ok(got == [[[0, 0, 1.0], [1, 1, 1.0]]], "and links their words", got)
        ok(runs(), "the program is kept between two questions")
    ok(not runs() and not getsentmodel.in_use(), "a build that closes it ends the program")
    stop = threading.Event()
    with sentmodel.open(cancel=stop) as s:
        threading.Timer(0.5, stop.set).start()
        try:
            got = s.score([("SLOW", "x")])                 # it would take the program 30 seconds
        except download.Cancelled:
            got = "stopped"
        ok(got == "stopped" and not runs(), "Stop ends the program in the middle of a question", got)


main()
print(json.dumps(CHECKS))
