# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RECORD OF "GET EVERYTHING" NAMES THE STEP THAT RUNS (a0.8.8; serve.py queue_start, _queue_work).

Two threads save that record at a start: the request that starts the queue, and the queue's worker as it takes the
first step.  A record without the step that runs is a dictionary not gone on with after a kill.  It happened in 37 of
1,440 real starts, sixty at once on a busy computer, and tests/test_restart_resume.py saw it once.  Here the request
is held at the two places where the worker can overtake it, so that it happens at every run or never.
"""
from pathlib import Path
from unittest import mock
import json
import shutil
import sys
import tempfile
import threading
import time

import door
from fn import test
import lookuppage
import metered
import scene
import serve
import tasks

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


ROOT = door.ROOT


STEPS = [("dict", "de"), ("corpus", "de-en")]


LONG = 0.5


class Rig:
    """The queue, its stops and lib/tasks.py as they are, over an empty store; a download is a stand-in that lasts until
    it is stopped or let through (`through`), and that ends only when `linger` is set."""

    def __init__(self):
        self.ran, self.through, self.linger = [], set(), threading.Event()
        self.linger.set()

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-queue-")
        empty = lambda *names: [mock.patch.object(serve, n, {}) for n in names]      # noqa: E731
        self.patches = empty("QUEUES", "CANCELS", "DICT_JOBS", "CORPUS_JOBS") + [
            mock.patch.object(serve, "QUEUE", []),
            mock.patch.object(serve, "QUEUE_TASK", {"t": None, "now": None}),
            mock.patch.object(serve, "QUEUE_WORKER", {"running": False}),
            mock.patch.object(serve, "queue_steps", lambda code, gloss: [("dict", code), ("corpus", code + "-en")]),
            mock.patch.object(serve, "reading_check", lambda *a: ("", 200)),
            mock.patch.object(serve, "reading_plan", lambda *a, **k: {"download": 1, "kept": 1, "disk_peak": 0}),
            mock.patch.object(serve, "_reading_work", self.work),
            mock.patch.object(lookuppage, "known_plan", lambda *a: {}),
            mock.patch.object(metered, "hold", lambda t, left=0: None),
            mock.patch.object(tasks, "STORE", self.tmp.name), mock.patch.object(tasks, "_TASKS", {}),
            mock.patch.object(tasks, "_STATE", {"loaded": True})]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        self.through.add("all")
        self.linger.set()
        try:
            if exc[0] is None:
                until(over, "every task over")
            else:
                time.sleep(0.5)
        finally:
            for p in reversed(self.patches):
                p.stop()
            self.tmp.cleanup()

    def work(self, kind, key, state, cancel, heard=None):
        self.ran.append((kind, key))
        while not cancel.is_set() and not self.through & {"all", (kind, key)}:
            time.sleep(0.002)
        if cancel.is_set():
            self.linger.wait(30)
            state["stopped"] = True
        if serve.CANCELS.get((kind, key)) is cancel:
            serve.CANCELS.pop((kind, key), None)
        state.update(running=False, finished=time.time())

    def records(self):
        """The queues' records, from the disk, oldest first."""
        out = [json.loads(p.read_text()) for p in Path(self.tmp.name).glob("*.json")]
        return sorted((t for t in out if (t.get("resume") or {}).get("kind") == "reading-queue"),
                      key=lambda t: t["at"])

    def left(self, n=-1):
        return [tuple(s[:2]) for s in self.records()[n].get("queue") or []]

    def get(self, code):
        answer, status = serve.queue_start(code, "en")
        assert (status, answer.get("ok")) == (200, True), (status, answer)

    def begins(self, *step):
        until(lambda: step in self.ran, "the step %s %s" % step)

    def resumed(self, queue):
        """A queue's record gone on with, as after a start."""
        return tasks.start("lookup", "Getting everything", serve._queue_resume, act=None,
                           resume={"kind": "reading-queue"}, queue=queue, langs={})


def until(said, what, limit=30):
    end = time.monotonic() + limit
    while not said():
        if time.monotonic() > end:
            raise AssertionError("not within %d s: %s" % (limit, what))
        time.sleep(0.005)


def over():
    """Every task has ended, its record's last writing too."""
    return not any(t["_thread"].is_alive() for t in tasks.each() if t.get("_thread"))


DE, FR = [("dict", "de"), ("corpus", "de-en")], [("dict", "fr"), ("corpus", "fr-en")]


# The record on the disk the moment a stop has answered: a kill then brings back what it names.


class WhatIsStoppedStaysStopped:

    def __init__(self, t):
        self.t = t
        back(serve, lookuppage, metered, tasks)
        t.door()
        self.rig = Rig().__enter__()


@test("glosses: the queue's record: a language that waits")
def _(t):
    me = WhatIsStoppedStaysStopped(t)
    look = Look()
    me.rig.get('de')
    me.rig.begins('dict', 'de')
    me.rig.get('fr')
    look.eq(me.rig.left(), DE + FR)
    serve.queue_stop('fr')
    look.eq(me.rig.left(), DE)
    me.rig.__exit__(None, None, None)
    look.said(t, "a language that waits")


@test("glosses: the queue's record: a language whose step runs")
def _(t):
    me = WhatIsStoppedStaysStopped(t)
    look = Look()
    me.rig.linger.clear()
    me.rig.get('de')
    me.rig.begins('dict', 'de')
    serve.queue_stop('de')
    look.eq(me.rig.left(), [])
    me.rig.__exit__(None, None, None)
    look.said(t, "a language whose step runs")


@test("glosses: the queue's record: one step waiting and one running")
def _(t):
    me = WhatIsStoppedStaysStopped(t)
    look = Look()
    me.rig.linger.clear()
    me.rig.get('de')
    me.rig.begins('dict', 'de')
    look.ok(serve.reading_stop('corpus', 'de-en'))
    look.eq(me.rig.left(), DE[:1])
    look.ok(serve.reading_stop('dict', 'de'))
    look.eq(me.rig.left(), [])
    me.rig.__exit__(None, None, None)
    look.said(t, "one step waiting and one running")


@test("glosses: the queue's record: a step pressed by itself is the queue s no more")
def _(t):
    me = WhatIsStoppedStaysStopped(t)
    look = Look()
    me.rig.get('de')
    me.rig.begins('dict', 'de')
    look.eq(serve.reading_start('corpus', 'de-en')[1], 200)
    look.eq(me.rig.left(), DE[:1])
    me.rig.__exit__(None, None, None)
    look.said(t, "a step pressed by itself is the queue s no more")


@test("glosses: the queue's record: the whole queue stopped and killed before it ended is closed at the start")
def _(t):
    me = WhatIsStoppedStaysStopped(t)
    look = Look()
    for ask, state in ((tasks.stop, None), (tasks.cancel, True)):
        me.rig.linger.clear()
        me.rig.ran.clear()
        me.rig.get('de')
        me.rig.begins('dict', 'de')
        ask(me.rig.records()[-1]['id'])
        with tempfile.TemporaryDirectory() as after:
            shutil.copytree(me.rig.tmp.name, after, dirs_exist_ok=True)
            with mock.patch.object(tasks, 'STORE', after), mock.patch.object(tasks, '_TASKS', {}), mock.patch.object(tasks, '_STATE', {'loaded': False}):
                tasks.load()
                it = tasks.get(me.rig.records()[-1]['id'])
        look.eq((it['state'], it.get('dismissed')), ('stopped', state))
        me.rig.linger.set()
        until(over, 'the stopped queue over')
    me.rig.__exit__(None, None, None)
    look.said(t, "the whole queue stopped and killed before it ended is closed at the start")


@test("glosses: the queue's record: start again goes on with what the stop left")
def _(t):
    me = WhatIsStoppedStaysStopped(t)
    look = Look()
    me.rig.get('de')
    me.rig.begins('dict', 'de')
    tid = me.rig.records()[-1]['id']
    tasks.stop(tid)
    until(over, 'the stopped queue over')
    look.eq((me.rig.records()[-1]['state'], me.rig.left()), ('stopped', DE))
    me.rig.through.add('all')
    me.rig.ran.clear()
    look.ok(tasks.again(tid, fresh=True) is not None)
    until(over, 'the queue over')
    look.eq((me.rig.ran, me.rig.records()[-1]['state']), (DE, 'done'))
    me.rig.__exit__(None, None, None)
    look.said(t, "start again goes on with what the stop left")


class AQueueBesideAnother:

    def __init__(self, t):
        self.t = t
        back(serve, lookuppage, metered, tasks)
        t.door()
        self.rig = Rig().__enter__()


@test("glosses: the queue's record: what is added while a resumed queue waits for wifi is in the record")
def _(t):
    me = AQueueBesideAnother(t)
    look = Look()
    waits, wifi = (threading.Event(), threading.Event())
    pass
    def hold(it, left=0):
        waits.set()
        wifi.wait(30)
    with mock.patch.object(metered, 'hold', hold):
        me.rig.resumed([list(s) + ['fr'] for s in FR])
        look.ok(waits.wait(30))
        me.rig.get('de')
        look.eq(me.rig.left(), FR + DE)
        me.rig.through.add('all')
        wifi.set()
        until(over, 'the queue over')
    look.eq(me.rig.ran, FR + DE)
    me.rig.__exit__(None, None, None)
    look.said(t, "what is added while a resumed queue waits for wifi is in the record")


@test("glosses: the queue's record: resumed beside a queue started since its steps go on there")
def _(t):
    me = AQueueBesideAnother(t)
    look = Look()
    me.rig.get('de')
    me.rig.begins('dict', 'de')
    tid = me.rig.resumed([list(s) + ['fr'] for s in FR])
    until(lambda: tasks.get(tid)['state'] == 'stopped', 'the resumed one handed over')
    look.eq(me.rig.left(0), DE + FR)
    me.rig.through.add('all')
    until(over, 'the queue over')
    look.eq(me.rig.ran, DE + FR)
    me.rig.__exit__(None, None, None)
    look.said(t, "resumed beside a queue started since its steps go on there")
