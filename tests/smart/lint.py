# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A SMART TEST MAY NOT WRITE (a0.8.8).  Internal: under tests/.  Its test: tests/smart/fn/tools.py.

    python3 tests/smart/lint.py

Read from the text of every test of kinds A and B but the tools' own (fn/tools.py, page/tools.mjs), before anything runs.  No rule can be switched off for a line: a test
that needs one of these is of another kind.  What a text cannot show (a server started by a function a test calls) the
guard refuses while it runs (fn.py), and stage.mjs has no way to wait.
  server      a server started: startServer, startDevice, serve.main, a harness's serve
  program     a program started: Deno.Command, subprocess, os.system
  network     a socket, a fetch of an address, the network in Python
  wait        JavaScript: a sleep, a timer, a wait for a time or for a page: setTimeout, waitFor…, until, still, sleep
              (Python's time.sleep moves the standing clock, and is how a stand-in says how long it takes)
  clock       the real clock: Date.now, new Date(), performance.now; clock.REAL in Python
  typed       an answer of the server written by hand in a page test: route, fulfill (scene.py makes them)
  chance      Math.random, random.random with no seed: a test says the same thing every time
  empty       a check whose list may be empty: every(), all() with t.ok (t.all wants one item at least)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = [
    ("server", r"\bstartServer\b|\bstartDevice\b|\bserve\.main\b|\bserve_it\b|\bserve_forever\b"),
    ("program", r"\bDeno\.Command\b|\bsubprocess\b|\bos\.system\b|\bPopen\b"),
    ("network", r"\bimport socket\b|\burllib\.request\b|\bhttp\.client\b|\bfetch\(\s*['\"`]https?:|\bDeno\.(?:connect|listen|serve)\b"),
    ("wait", r"\bsetTimeout\b|\bsetInterval\b|\bwaitFor\w*\b|\bsleep\(|\bawait (?:until|still|rest)\("),
    ("clock", r"\bDate\.now\b|\bnew Date\(\s*\)|\bperformance\.now\b|\bREAL\b"),
    ("typed", r"\.route\(|\.fulfill\("),
    ("chance", r"\bMath\.random\b|\brandom\.(?:random|choice|shuffle|randint)\("),
    ("empty", r"\bt\.ok\([^,]*(?:\.every\(|\ball\()"),
]
RULES = [(n, re.compile(p)) for n, p in RULES]
ONLY_JS = {"wait"}


def bare(text, python):
    """The text without its comments, line numbers kept (a docstring is a comment)."""
    keep = lambda m: re.sub(r"[^\n]", " ", m.group(0))
    if python:
        text = re.sub(r'(?m)^\s*(?:"""[\s\S]*?""")', keep, text)
        return re.sub(r"(?m)(^|\s)#.*$", keep, text)
    text = re.sub(r"/\*[\s\S]*?\*/", keep, text)
    return re.sub(r"(?m)(^|\s)//.*$", keep, text)


def lint(name, text):
    out = []
    for i, line in enumerate(bare(text, name.endswith(".py")).split("\n"), 1):
        for rule, pat in RULES:
            if pat.search(line) and not (name.endswith(".py") and rule in ONLY_JS):
                out.append("%s:%d: %s: %s" % (name, i, rule, line.strip()[:140]))
    return out


def everything():
    out = []
    for f in sorted([*HERE.glob("fn/*"), *HERE.glob("page/*"), *HERE.glob("scenes/*")]):
        if f.suffix in (".py", ".mjs"):
            found = lint("tests/smart/%s/%s" % (f.parent.name, f.name), f.read_text(encoding="utf-8"))
            # the tools' own tests show that what is asked for here is refused, or stands still, while it runs
            out += [] if f.stem == "tools" else found
    return out


if __name__ == "__main__":
    found = everything()
    print("\n".join(found + ["%d found" % len(found)]))
    sys.exit(1 if found else 0)
