# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SENTENCE PICKS THE RIGHT WORD ON A DEVICE (a0.8.7, the owner's order of 2026-12-27): an install with no analyzer
asks a computer it is paired with (lib/syncjobs.py read_word, the op "jobs.read") and orders the entries by its answer;
with none that can, the page says why and what to do.  The sentence goes to a paired computer only."""
from unittest import mock
import os

import analyzer
import appmode
import dictdoor
import dictdoor_harness
from fn import test
import lookup
import resolve
import scene
import syncjobs

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


S = "Domani tu parti presto."


ROW = {"id": "pc1", "name": "Study", "reachable": True, "can": True, "accepts": True}


class SentenceLent:

    def __init__(self, t):
        back(analyzer, appmode, dictdoor, dictdoor_harness, lookup, resolve, syncjobs)
        t.door()
        self.tmp = str(t.tmp)
        d = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(d)
        dictdoor_harness.bilingual_fixture(d)
        lookup.DICT_DIR, dictdoor.STORE = (d, os.path.join(self.tmp, 'kept'))
        analyzer.reset(())
        syncjobs._READ.clear()

    def device(self, rows, call=None):
        """The search on a device whose paired computers are `rows`; -> (the answer, what was asked of whom)."""
        asked = []

        def _call(pid, op, payload, timeout=None, body=None):
            asked.append((pid, op, payload))
            if call:
                return call(pid, op, payload)
            with mock.patch.object(appmode, 'on', lambda: False):
                analyzer.reset((dictdoor_harness.StandIn(('it',), dictdoor_harness.SENTENCE_RULES),))
                try:
                    return syncjobs.op_read('dev', payload, None)
                finally:
                    analyzer.reset(())
        with mock.patch.object(appmode, 'on', lambda: True), mock.patch.object(resolve, 'OWN_READER', False), mock.patch.object(syncjobs, 'who_can', lambda kind, args: rows), mock.patch.object(syncjobs, 'switches', lambda: {'send': True, 'accept': True}), mock.patch.object(syncjobs, '_call', _call):
            return (dictdoor.search('it', 'parti', S, 10), asked)


@test("dictionary: a sentence lent: the paired computer reads it and is named")
def _(t):
    me = SentenceLent(t)
    look = Look()
    r, asked = me.device([ROW])
    look.eq([(a[0], a[1]) for a in asked if a[1] != 'jobs.caps'], [('pc1', 'jobs.read')])
    look.ok(r['sentence']['used'])
    look.eq((r['sentence']['lemma'], r['sentence']['by']), ('partire', 'Study'))
    analyzer.reset((dictdoor_harness.StandIn(('it',), dictdoor_harness.SENTENCE_RULES),))
    with mock.patch.object(resolve, 'OWN_READER', False):
        here = dictdoor.search('it', 'parti', S, 10)
    order = lambda x: [(e['id'], bool(e.get('in_sentence'))) for e in x['entries']]
    t.eq(order(r), order(here), 'not the order the computer itself gives')
    look.said(t, "the paired computer reads it and is named")


@test("dictionary: a sentence lent: asked once")
def _(t):
    me = SentenceLent(t)
    me.device([ROW])
    _r, asked = me.device([ROW])
    t.eq(asked, [], 'the same sentence asked twice')


@test("dictionary: a sentence lent: nobody is said with what to do")
def _(t):
    me = SentenceLent(t)
    look = Look()
    r, asked = me.device([])
    look.eq(asked, [])
    look.no(r['sentence']['used'])
    look.has('No computer is paired with this device', r['sentence']['why'])
    r, _ = me.device([dict(ROW, can=False)])
    look.has('Study has no linguistic analyzer for Italian', r['sentence']['why'])
    r, _ = me.device([dict(ROW, can=False, accepts=False)])
    look.has('Study does not accept jobs', r['sentence']['why'])
    look.said(t, "nobody is said with what to do")


@test("dictionary: a sentence lent: a computer that does not answer is said and the word answered")
def _(t):
    me = SentenceLent(t)
    look = Look()
    import syncpeer
    def dead(*_a):
        raise syncpeer.Unreachable('away')
    r, _ = me.device([ROW], dead)
    look.has('Study did not answer', r['sentence']['why'])
    look.ok(r['entries'])
    t.eq(syncjobs._READ, {}, 'a failure kept as an answer')
    look.said(t, "a computer that does not answer is said and the word answered")


@test("dictionary: a sentence lent: a computer that says no is said in its own words")
def _(t):
    me = SentenceLent(t)
    look = Look()
    import syncpeer
    def no(*_a, **_k):
        raise syncpeer.Refused('Study does not accept jobs')
    r, _ = me.device([ROW], no)
    look.has('Study does not accept jobs, so the word is answered', r['sentence']['why'])
    look.no('did not answer' in r['sentence']['why'])
    # the question of a chunk or of a word of Words, the same
    with mock.patch.object(syncjobs, 'switches', lambda: {'send': True, 'accept': True}), mock.patch.object(syncjobs, 'who_can', lambda kind, args: [ROW]), \
            mock.patch.object(syncjobs, 'heard_caps', lambda pid: {'choose_now': True}), mock.patch.object(syncjobs, '_call', no):
        look.eq(syncjobs.choose_now({'text': 'parti'}, '%s cannot'), (None, 'Study does not accept jobs.'))
    look.said(t, "a computer that says no is said in its own words")


@test("dictionary: a sentence lent: the computer answers only where it accepts")
def _(t):
    me = SentenceLent(t)
    look = Look()
    with mock.patch.object(syncjobs, 'switches', lambda: {'send': True, 'accept': False}):
        look.no(syncjobs.op_read('dev', {'code': 'it', 'text': S, 'at': 10, 'len': 5}, None)[0]['ok'])
    with mock.patch.object(syncjobs, 'switches', lambda: {'send': True, 'accept': True}):
        for bad in ({}, {'code': 'it', 'text': 3, 'at': 0, 'len': 1}, {'code': 'it', 'text': S, 'at': -1, 'len': 2}, {'code': 'it', 'text': 'x' * 5000, 'at': 0, 'len': 1}):
            look.no(syncjobs.op_read('dev', bad, None)[0]['ok'])
    look.said(t, "the computer answers only where it accepts")
