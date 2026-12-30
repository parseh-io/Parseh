# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT STANDS BEHIND A PAGE TEST (kind B, a0.8.8): Parseh's own handler, with no server.  Internal: under tests/.

A page test opens a page with nobody listening behind it.  What the page asks goes down a pipe to a fork of run.py's
process, where serve.Handler answers it (door.py) over a tree of the test's own, on a clock that stands where the page's
stands: the server's own functions, from the first byte to the last, and no socket, no port, no thread of a server and
no second of real time.  So no answer is typed, none can be older than the code, and no list of what a page asks is kept.

A SCENE is how things stand when the page is opened, and what happens behind its back afterwards:

    # tests/smart/scenes/words.py
    from scene import scene

    @scene("words/pair")
    def pair(s):
        s.door(words_tree)                      words_tree(tree) fills the empty folder; s.door(app=True): the app mode
        s.opens("/words/it-en/")                what `open: true` opens
        s.doors.post("/words/api/settings", {"code": "it", ...})        done before the page comes
        s.note("unit", r.json["unit"])          a value the test wants, by name (t.notes.unit)

    @pair.later("the pack is built")            what the test sets going with: await t.later('the pack is built')
    def built(s): ...

A QUESTION THE SERVER KEEPS OPEN until something changes (/__work?after=…) is kept open: a wait in the handler, with no
other thread that could end it, is seen and said, and the question is asked again each time the test moves the clock,
writes, or calls a later().  What only a test can want of a server -- an answer slow, lost, or of another making -- is
asked of the stage (t.holdAnswer).
"""
import json
import os
import random
import shutil
import sys
import tempfile
import threading
from pathlib import Path

SCENES = {}                             # name -> Scene
SHELVES = {}                            # name -> function
FOLDER = [None]                         # where run.py made this run's shelves
BROKEN = {}                             # a file of scenes/ that could not be read, a shelf that could not be made -> why
LOADED = {}                             # scenes/<name>.py, read by run.py: what a function test takes its helpers from


class Scene:
    def __init__(self, name, fn, shelf):
        self.name, self.fn, self.shelf, self.steps = name, fn, shelf, {}

    def later(self, label):
        def put(fn):
            self.steps[label] = fn
            return fn
        return put


def scene(name, shelf=None):
    def put(fn):
        if name in SCENES:
            raise ValueError("two scenes called %s" % name)
        SCENES[name] = Scene(name, fn, shelf)
        return SCENES[name]
    return put


def shelf(name):
    """@shelf("device") def _(tree): a tree made ONCE a run (it may start the programs that build a book), of which each
    scene and each function test that names it gets a copy of its own: @scene("x", shelf="device"), t.shelf("device")."""
    def put(fn):
        SHELVES[name] = fn
        return fn
    return put


def copied(name, folder, tree):
    if "the shelf " + name in BROKEN:
        raise RuntimeError("the shelf %s could not be made: %s" % (name, BROKEN["the shelf " + name]))
    shutil.copytree(os.path.join(folder, "shelf-" + name), tree, symlinks=True, dirs_exist_ok=True)


class Stand:
    """What a scene's function is given."""
    def __init__(self, tree):
        self.tree, self.notes, self.doors, self.path = Path(tree), {}, None, None

    def door(self, fill=None, app=False):
        import door
        door.paths()
        if fill:
            fill(self.tree)
        self.doors = door.Door(self.tree, app=app)
        return self.doors

    def made(self):
        """What the shelf's maker said of it (its seeded.json)."""
        return json.loads((self.tree / "seeded.json").read_text(encoding="utf-8"))

    def opens(self, path):
        self.path = path

    def web(self, *sites):
        """What the network answers in this scene: web.py, in place of every address Parseh would ask."""
        import web
        web.answers(*sites)

    def partner(self, name, fill=None, app=False, paired=True, shelf=None):
        """Another computer with Parseh on it: partner.py."""
        import partner
        return partner.add(self, name, fill, app, paired, shelf)

    def sync(self, name=None):
        import partner
        return partner.sync(self, name)

    @property
    def models(self):
        """Speech to text, the analyzers, a translator, the writing model: models.py."""
        import models
        self.__dict__.setdefault("_models", models.Models(self.tree))
        return self._models

    def note(self, name, value):
        self.notes[name] = value
        return value


class StillOpen(BaseException):
    """The handler waits for a change that nobody is there to make."""


def attend(line, shelves, folder):
    """One page test's server: read what the stage says from `line` (a two-way pipe) and answer, till it hangs up."""
    import clock
    import io
    import partner
    f = line.makefile("rwb")
    FOLDER[0] = shelves
    sys.stderr = printed = io.StringIO()        # what a thread of the server's own says beside a request

    def say(head, body=b""):
        head["n"] = len(body)
        f.write(json.dumps(head, ensure_ascii=False).encode("utf-8") + b"\n" + body)
        f.flush()
    s = sc = None
    start = clock.now()
    clock.nobody[0] = None
    while True:
        head = f.readline()
        if not head:
            return
        m = json.loads(head)
        body = f.read(m["n"]) if m.get("n") else None
        try:
            if m["do"] == "start":
                import broken
                if m.get("faults"):
                    broken.short()
                broken.put(m.get("faults") or [])
                if m.get("cover"):
                    broken.cover()
                random.seed(88)             # chance, too, is the same at every run
                sc = SCENES.get(m["scene"])
                if not sc:
                    raise KeyError("no scene is called %s%s" % (m["scene"], "".join("\n%s could not be read: %s" % x for x in BROKEN.items() if x[0].endswith(".py"))))
                tree = tempfile.mkdtemp(prefix="scene-", dir=folder)
                if sc.shelf:
                    copied(sc.shelf, shelves, tree)
                s = Stand(tree)
                sc.fn(s)
                start = clock.now()
                say({"notes": s.notes, "app": bool(s.doors and s.doors.app), "open": s.path, "now": start * 1000})
                continue
            if m["do"] == "end":
                clock.rest()
                at = printed.getvalue().find("Traceback")
                say({"printed": printed.getvalue()[at:at + 1500] if at >= 0 else ""})
                continue
            if m["do"] == "covered":
                import broken
                say({"lines": broken.covered()})
                continue
            if m.get("at") is not None and start + m["at"] / 1000 > clock.now():
                clock.move(start + m["at"] / 1000 - clock.now())
                partner.hours()
            clock.rest()                        # the server's own threads are as far as this hour takes them
            if m["do"] == "later":
                if m["label"] not in sc.steps:
                    raise KeyError("the scene %s has no later %r" % (sc.name, m["label"]))
                say({"said": sc.steps[m["label"]](s)})
            elif m["do"] == "ask":
                # (a question that waits for news is a GET, or says after what it wants them: {"after": ...} of the Devices page)
                clock.asked[0] = frozenset(threading.enumerate())
                clock.nobody[0] = StillOpen if m["method"] == "GET" or b'"after"' in (body or b"") else None
                try:
                    r = s.doors.raw(m["method"], m["path"], body, m["headers"])
                except StillOpen:
                    say({"waiting": True})
                    continue
                finally:
                    clock.nobody[0] = None
                    clock.rest()
                say({"status": r.status, "headers": list(r.headers.items()), "cookies": r.cookies}, r.body)
        except BaseException as e:              # noqa: BLE001 -- said to the test, whose red it is
            import traceback
            say({"failed": "".join(traceback.format_exception(e))[-3000:]})
            if m["do"] == "start":
                return
