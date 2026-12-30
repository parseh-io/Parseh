# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A FRESH PARSEH READS AT ITS START, AND WHAT IT ASKS OF THE SYSTEM: one process, started by journey/app-start.mjs with the app
mode on and with it off.  Internal: under tests/, which no release carries.

    python3 start.py FOLDER     -> its last line: {"what": seen, ...}
"""
import builtins
import json
import os
import subprocess
import sys
import threading
import time
import types
from pathlib import Path
from unittest import mock

ROOT, HERE = Path(__file__).resolve().parents[4], Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
before = set(sys.modules)

import serve                                                   # noqa: E402
import lazymod                                                 # noqa: E402

said = {"read": sorted(n for n in lazymod.loaded_names() if n not in before)}
said["later"] = [lazymod.pending(m) for m in (serve.studio, sys.modules["decks"], serve.store)]

import background                                              # noqa: E402
import inproc                                                  # noqa: E402
import wordstore                                               # noqa: E402

# the folders serve names to sync before the modules that keep them are read
said["folders"] = [serve.EXERCISES == str(sys.modules["decks"].DIR), serve.LIBRARY == str(serve.store.LIB), serve.WORDS == wordstore.WORDS_DIR]


def nice():
    """A thread that gives way to the pages, and a program it starts -> [it says so, its own priority, the program's]"""
    got = []

    def run():
        got.append(background.lower_this_thread())
        got.append(os.getpriority(os.PRIO_PROCESS, threading.get_native_id()))
        got.append(int(subprocess.run([sys.executable, "-c", "import os; print(os.nice(0))"], capture_output=True, text=True).stdout))
    th = threading.Thread(target=run)
    th.start()
    th.join()
    return got


if sys.platform == "linux":                                    # (a thread's own priority is Linux's)
    at = os.getpriority(os.PRIO_PROCESS, 0)
    said["gives way"] = nice()
    said["was"], said["is"] = at, os.getpriority(os.PRIO_PROCESS, 0)

tool = HERE / "tool.py"
tool.write_text("import sys\nprint('argv', sys.argv[1:])\nsys.stderr.write('said\\n')\nsys.exit(int(sys.argv[-1]))\n", encoding="utf-8")
r = inproc.run_python(str(tool), ["a", 2, "5"], cwd=str(HERE), text=True, timeout=30)
said["a tool"] = [inproc.way(), r.returncode, r.stdout, r.stderr]

# five at once ask for what is read at its first use: none is given it half read, and it is read once
(HERE / "lazyprobe_five.py").write_text("import builtins, time\nbuiltins.READ.append(1)\ntime.sleep(.2)\nX = 7\n", encoding="utf-8")
sys.path.insert(0, str(HERE))
builtins.READ, made, said["five"] = [], [], []


def make():
    made.append(1)
    time.sleep(.2)
    return types.SimpleNamespace(X=7)


for late in (lazymod.module("lazyprobe_five"), lazymod.Later(make, "a thing")):
    seen = []
    five = [threading.Thread(target=lambda: seen.append(late.X)) for _ in range(5)]
    for th in five:
        th.start()
    for th in five:
        th.join()
    said["five"].append(seen)
said["five"] += [builtins.READ, made]

asked = []


def no(cmd, *_a, **_k):
    asked.append(cmd[0])
    raise OSError("not here")


with mock.patch.object(subprocess, "run", no), mock.patch.object(subprocess, "Popen", no):
    serve.cert_names()
    serve.addresses()
said["asked"] = asked
with mock.patch.object(subprocess, "run", side_effect=PermissionError("not on a device")) as run:
    if os.environ.get("PARSEH_APP"):
        codes = [inproc.run_python(str(tool), [n], cwd=str(HERE)).returncode for n in ("6", "0")]
        said["refused"] = [codes, inproc.way(), run.call_count]
print(json.dumps(said))
