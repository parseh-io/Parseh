# SPDX-License-Identifier: GPL-3.0-or-later
"""TWO INSTALLS WHOSE ROW 1 IS NOT THE SAME ENTRY (a0.8.8): an entry's id ends in its row of the dictionary's file, and a
file built anew numbers its rows anew.  A device sends casa (its row 1) to be glossed on a computer whose row 1 is
informatica and whose casa is row 2.  While it runs, informatica's page there starts a gloss of its own and cannot stop
casa's; casa's page there follows casa's.  The job, the store and the tasks are the real ones, each install with its own
dictionary; only the glossing engine is held (Held), so that a gloss runs as long as the test needs."""
from unittest import mock
import os
import secrets
import threading

import dictdoor
import dictdoor_harness
from fn import test
import glossjob
import jobplace
import lookup
import scene
import syncjobs
import tasks
from test_sync_jobs_end_to_end import until
import texts

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


CASA = {"word": "casa", "pos": "noun", "page": "casa",
        "senses": [{"gloss": "Edificio destinato ad abitazione.", "examples": [{"text": "Torno a casa."}]}]}


INFORMATICA = {"word": "informatica", "pos": "noun", "page": "informatica",
               "senses": [{"gloss": "Scienza che studia i calcolatori.", "examples": [{"text": "Studia informatica."}]}]}


CASE = {"word": "case", "pos": "noun", "page": "case", "senses": [{"gloss": "Edificio destinato ad abitazione."}]}


ONE = "it.wiktionary:1"


class Held:
    """texts._work with the engine held: each sentence is glossed once `go` is set, or the task stops."""
    def __init__(self):
        self.go = threading.Event()

    def __call__(self, t):
        a = t.args
        t("Glossing", done=0, total=len(a["sentences"]))
        while not self.go.wait(0.02):
            if t.cancelled():
                raise tasks.Stopped("Stopped: the sentences glossed are kept")
        for x in a["sentences"]:
            texts.keep_sentence(a["code"], a["gloss"], x, {"chunks": [{"fa": x, "en": "<%s>" % x}], "by": "parseh",
                                                           "made": {"levels": ["dictionary"], "line": "L", "sources": "S"}},
                                a["source"])
        return {"line": "Glossed", "glossed": len(a["sentences"])}


class RowsDiffer:

    def __init__(self, t):
        back(glossjob, dictdoor, dictdoor_harness, jobplace, lookup, syncjobs, tasks, texts)
        t.door()
        self.look = Look()
        import owndict
        self.tmp = str(t.tmp)
        for name, rows in (('device', [CASA]), ('computer', [INFORMATICA, CASA, CASE])):
            os.makedirs(os.path.join(self.tmp, name, 'dict'))
            w = owndict.Writer(os.path.join(self.tmp, name, 'dict', 'it.own.wiktionary.db'), 'it')
            for r in rows:
                w.add(r)
            w.close(dictdoor_harness._meta('it.wiktionary', 'Italian Wiktionary'))
        self.held = Held()
        for p in (mock.patch.object(texts, '_work', self.held), mock.patch.object(glossjob, 'installed', lambda *a, **k: {'can': True}), mock.patch.object(jobplace, 'decide', lambda kind, args, body: ('here', ''))):
            p.start()
        self.at('device')
        self.look.eq(dictdoor.any_entry('it', ONE)['headword'], 'casa')
        with mock.patch.object(dictdoor, 'on_device', lambda: True):
            kind, self.args, _why = dictdoor.gloss('it', ONE, 'en', None, h=object(), body={})
        self.look.eq((kind, self.args['source']), ('lend', 'dictionary:' + ONE))
        self.at('computer')
        self.look.eq([dictdoor.any_entry('it', 'it.wiktionary:%d' % n)['headword'] for n in (1, 2, 3)], ['informatica', 'casa', 'case'])

    def ended(self):
        self.held.go.set()
        until('every gloss ended', lambda: not tasks.live(), wait=20)

    def at(self, name):
        d = os.path.join(self.tmp, name)
        lookup.DICT_DIR = os.path.join(d, 'dict')
        dictdoor.STORE, texts.STORE, tasks.STORE = (os.path.join(d, x) for x in ('kept', 'texts', 'tasks'))

    def sent(self, **more):
        """The device's job, run by the computer -> (its task here, its thread, what it ended with)."""
        out = []
        self.rec = {'id': secrets.token_hex(8), 'state': 'taken', 'args': dict(self.args, **more)}
        before = {t['id'] for t in tasks.live()}

        def run():
            try:
                out.append(syncjobs._run_gloss_sentences(self.rec, lambda s: None))
            except syncjobs.JobFailed as e:
                out.append(e)
        th = threading.Thread(target=run, daemon=True)
        th.start()
        tid = until('the sent gloss runs', lambda: next((t['id'] for t in tasks.live() if t['id'] not in before), None), wait=20)
        return (tid, th, out)

    def press(self, n):
        return dictdoor.gloss('it', 'it.wiktionary:%d' % n, 'en', None, h=object(), body={})


@test("dictionary: two installs: the other word is glossed and does not stop the device's")
def _(t):
    me = RowsDiffer(t)
    look = me.look
    casas, th, out = me.sent()
    got = me.press(1)
    look.ok(got['task'])
    t.ok(got['task'] != casas, "informatica's page follows casa's gloss")
    t.eq(me.press(1)['task'], got['task'], 'a second press of its own starts another')
    look.refused(dictdoor.DoorError, dictdoor.gloss_stop, 'it', ONE, casas)
    t.eq(tasks.get(casas)['state'], 'running', "informatica's Stop stopped the device's gloss")
    now = dictdoor.glossed('it', ONE, 'en', got['task'])
    look.eq((now['state'], now['total'], now['gloss']), ('running', 2, {}))
    me.held.go.set()
    th.join(20)
    look.eq(out[0]['result']['glossed'], 2)
    until("informatica's gloss ended", lambda: tasks.get(got['task'])['state'] == 'done', wait=20)
    for n in (1, 2):
        e = dictdoor.any_entry('it', 'it.wiktionary:%d' % n)
        gl, _tr = dictdoor.store_gloss('it', 'en', e)
        look.eq({c['fa'] for g in gl.values() for c in g['chunks']}, {s['text'] for s in dictdoor._sentences(e, 'it')})
    look.said(t, "the other word is glossed and does not stop the device's")


@test("dictionary: two installs: the word itself is followed under its other number")
def _(t):
    me = RowsDiffer(t)
    look = me.look
    casas, th, out = me.sent()
    t.eq(me.press(2)['task'], casas, 'casa, row 2 here, is glossed twice at once')
    look.has(dictdoor.gloss_stop('it', 'it.wiktionary:2', casas)['state'], ('running', 'stopped'))
    th.join(20)
    look.ok(isinstance(out[0], syncjobs.JobFailed))
    look.said(t, "the word itself is followed under its other number")


@test("dictionary: two installs: a cancelled job's gloss stops here")
def _(t):
    me = RowsDiffer(t)
    look = me.look
    tid, th, out = me.sent()
    me.rec['state'] = 'cancelled'
    th.join(20)
    look.ok(isinstance(out[0], syncjobs.JobFailed))
    until('the gloss stopped', lambda: tasks.get(tid)['state'] == 'stopped', wait=20)
    look.said(t, "a cancelled job's gloss stops here")


@test("dictionary: two installs: two entries with one text")
def _(t):
    me = RowsDiffer(t)
    look = me.look
    tid, th, _out = me.sent(source='dictionary:it.wiktionary:2', sentences=['Edificio destinato ad abitazione.'])
    look.eq(me.press(2)['task'], tid)
    look.ok(me.press(3)['task'] != tid)
    me.ended()
    th.join(20)
    look.said(t, "two entries with one text")
