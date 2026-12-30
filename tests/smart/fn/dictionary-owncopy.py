# SPDX-License-Identifier: GPL-3.0-or-later
"""What a GIVING install answers, and what a taking one refuses, for a dictionary copied on request (a0.8.7,
lib/owncopy.py; docs/dictionary.md "A copy from a paired computer"). In one process: the ops called as the
transport calls them, the taker's calls routed to them (no TLS: tests/test_owncopy.py has the real pairing).

  - only the registry's own-language dictionaries are given: a key or a file name from the request is never joined
    into a path; "../config/x", an unknown key, a wrong file name answer "not found";
  - an install whose "accept jobs from paired devices" is off gives nothing;
  - the taker asks the room before the first piece, and refuses in words when the rest of the file would not fit;
  - a file that changes on the giver while it is copied ends the copy with the reason, and nothing mixed is kept.
"""
import contextlib
import io
import os
import shutil
import time

import dictdoor_harness
from fn import test
import lookup
import lookuppage
import owncopy
import scene
import syncjobs
import synclog
import syncpeer

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


FA = "fa.own.wiktionary.db"


class Giver:

    def __init__(self, t):
        self.t = t
        back(dictdoor_harness, lookup, lookuppage, owncopy, syncjobs, synclog, syncpeer)
        t.door()
        self.tmp = str(t.tmp)
        self.give = os.path.join(self.tmp, 'give')
        self.take = os.path.join(self.tmp, 'take')
        os.makedirs(self.take, exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            dictdoor_harness.fixture(self.give)
        with open(os.path.join(self.tmp, 'secret.json'), 'w') as f:
            f.write('{"not": "yours"}')
        self.old = (lookup.DICT_DIR, synclog.HOME, syncjobs.switches, syncjobs._partners, owncopy._call, lookuppage.disk_free, owncopy.PIECE)
        lookup.DICT_DIR = self.give
        synclog.HOME = os.path.join(self.tmp, 'sync')
        self.accept = True
        syncjobs.switches = lambda: {'send': True, 'accept': self.accept}
        syncjobs._partners = lambda: [{'id': 'giver', 'name': 'the giver'}]
        owncopy.PIECE = 8192
        self.hook = None

        def call(pid, op, payload, timeout):
            here = lookup.DICT_DIR
            lookup.DICT_DIR = self.give
            try:
                if self.hook:
                    self.hook(op, payload)
                doc, body = owncopy.OPS[op]('taker', dict(payload), None)
            finally:
                lookup.DICT_DIR = here
            if doc.get('refused'):
                raise syncpeer.Refused(doc['refused'])
            return (doc, body)
        owncopy._call = call

    def op(self, name, payload):
        return owncopy.OPS[name]('taker', payload, None)

    def taken(self, key='fa.wiktionary'):
        lookup.DICT_DIR = self.take
        owncopy.start(key, 'giver')
        end = time.time() + 30
        while time.time() < end:
            st = owncopy.states().get(key) or {}
            if st.get('state') in ('done', 'refused', 'stopped'):
                return st
            time.sleep(0.05)
        raise AssertionError('never ended: %r' % st)


@test("dictionary: the copy of your own: nothing outside the registry")
def _(t):
    me = Giver(t)
    look = Look()
    for key in ('../secret.json', '../config/x', 'fa/../../secret', 'fa.nothing', 'xx.wiktionary', '', 'fa'):
        for name in ('owndict.digest', 'owndict.blob'):
            doc, body = me.op(name, {'key': key, 'id': key, 'inner': FA, 'offset': 0, 'length': 64})
            look.eq((doc.get('ok'), doc.get('error'), body), (False, 'not found', None))
    for inner in ('../secret.json', '../../secret.json', '/etc/passwd', 'it.own.wiktionary.db', ''):
        doc, body = me.op('owndict.blob', {'id': 'fa.wiktionary', 'inner': inner, 'offset': 0, 'length': 64})
        look.eq((doc.get('error'), body), ('not found', None))
    shutil.copy(os.path.join(me.give, FA), os.path.join(me.give, 'zz.own.evil.db'))
    doc, _ = me.op('owndict.have', {})
    look.eq(sorted((f['key'] for f in doc['files'])), ['fa.wiktionary', 'it.wiktionary'])
    look.said(t, "nothing outside the registry")


@test("dictionary: the copy of your own: accept off gives nothing")
def _(t):
    me = Giver(t)
    look = Look()
    me.accept = False
    doc, _ = me.op('owndict.have', {})
    look.eq(doc.get('files'), [])
    look.no(doc.get('ok'))
    look.has('accept jobs', doc.get('error', ''))
    for name in ('owndict.digest', 'owndict.blob'):
        doc, body = me.op(name, {'key': 'fa.wiktionary', 'id': 'fa.wiktionary', 'inner': FA, 'offset': 0})
        look.no(doc.get('ok'))
        look.eq(body, None)
    look.said(t, "accept off gives nothing")


@test("dictionary: the copy of your own: no room refused before any piece")
def _(t):
    me = Giver(t)
    look = Look()
    asked = []
    me.hook = lambda op, payload: asked.append(op)
    lookuppage.disk_free = lambda folder: 1000
    st = me.taken()
    look.eq(st['state'], 'refused')
    look.has('free', st['said'])
    look.lacks('owndict.blob', asked)
    look.eq(os.listdir(me.take), [])
    look.eq([n for n in os.listdir(os.path.join(synclog.HOME, 'owncopy'))], [])
    look.said(t, "no room refused before any piece")


@test("dictionary: the copy of your own: a file rebuilt mid copy ends it")
def _(t):
    me = Giver(t)
    look = Look()
    n = []
    def rebuild(op, payload):
        if op == 'owndict.blob':
            n.append(1)
            if len(n) == 3:
                p = os.path.join(me.give, FA)
                with open(p, 'ab') as f:
                    f.write(b'\x00' * 4096)
    me.hook = rebuild
    st = me.taken()
    look.eq(st['state'], 'refused')
    look.has('changed', st['said'])
    look.eq(os.listdir(me.take), [])
    look.eq(os.listdir(os.path.join(synclog.HOME, 'owncopy')), [])
    look.said(t, "a file rebuilt mid copy ends it")


@test("dictionary: the copy of your own: a plain copy still works")
def _(t):
    me = Giver(t)
    look = Look()
    st = me.taken()
    look.eq(st['state'], 'done')
    with open(os.path.join(me.give, FA), 'rb') as a, open(os.path.join(me.take, FA), 'rb') as b:
        look.eq(a.read(), b.read())
    look.said(t, "a plain copy still works")
