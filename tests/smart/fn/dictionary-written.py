# SPDX-License-Identifier: GPL-3.0-or-later
"""The written database at the Dictionary door (a0.8.7, the owner 2026-12-26: "it's additional dictionary entries
no?"; lib/writtensource.py, owndict's written=True): one more section after the bilingual dictionary's, under the
record's name and its credit whole; its entries open on their own page, explained in English (the record's
explained_in), so Translate and Gloss act on them by the language each text is written in; an example's translation
said as a person's.  A language with no file shows nothing of it.  On a fixture file, never the shipped data."""
from unittest import mock
import json
import os

import dictdoor
import dictdoor_harness
from fn import test
import lookup
import resolve
import scene
import writtensource

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


class WrittenSection:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, lookup, resolve, writtensource)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        dictdoor_harness.bilingual_fixture(self.dicts)
        dictdoor_harness.written_fixture(os.path.join(self.tmp, 'written'))
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')

    def search(self, code, q, new=True):
        with mock.patch.object(resolve, 'OWN_READER', new), mock.patch.object(dictdoor, '_has_analyzer', lambda c: False):
            return dictdoor.search(code, q)


@test("dictionary: written: a source of its own after the bilingual with its credit whole")
def _(t):
    me = WrittenSection(t)
    look = Look()
    ss = dictdoor.sources('fa')
    ids = [s['id'] for s in ss]
    look.eq(ids[-2:], ['fa.bilingual', 'fa.written-en'])
    w = ss[-1]
    look.eq(w['name'], 'Written entries (AI model)')
    look.eq(w['by'], writtensource.credit()['by'])
    look.has('AI model', w['by'])
    look.ok(w['installed'])
    look.eq(w['entries'], 2)
    look.said(t, "a source of its own after the bilingual with its credit whole")


@test("dictionary: written: its section answers after the bilingual one")
def _(t):
    me = WrittenSection(t)
    look = Look()
    for new in (False, True):
        r = me.search('fa', 'دست', new)
        order = [g['source'] for g in r['groups'] if g['entries']]
        look.has('fa.written-en', order)
        look.ok(order.index('fa.bilingual') < order.index('fa.written-en'))
        g = next((g for g in r['groups'] if g['source'] == 'fa.written-en'))
        look.eq([e['headword'] for e in g['entries']], ['دست'])
        look.has('دست زدن', [u['headword'] for u in g['units']])
    look.said(t, "its section answers after the bilingual one")


@test("dictionary: written: a head only it has")
def _(t):
    me = WrittenSection(t)
    look = Look()
    r = me.search('fa', 'دست زدن')
    look.eq([g['source'] for g in r['groups'] if g['entries']], ['fa.written-en'])
    look.said(t, "a head only it has")


@test("dictionary: written: a language with no file shows nothing of it")
def _(t):
    me = WrittenSection(t)
    look = Look()
    look.lacks('it.written-en', [s['id'] for s in dictdoor.sources('it')])
    r = me.search('it', 'casa')
    look.no([g for g in r['groups'] if 'written' in g['source']])
    look.lacks('Written entries', json.dumps(r, ensure_ascii=False))
    look.said(t, "a language with no file shows nothing of it")


@test("dictionary: written: its entry page explained in english its example a person's translation")
def _(t):
    me = WrittenSection(t)
    look = Look()
    g = next((g for g in me.search('fa', 'دست')['groups'] if g['source'] == 'fa.written-en'))
    eid = g['entries'][0]['id']
    look.ok(eid.startswith('fa.written-en:'))
    e = dictdoor.entry('fa', eid, to='en')
    look.eq((e['explained_in'], e['trans_by'], e['source']['id']), ('en', 'person', 'fa.written-en'))
    look.eq(e['source']['by'], writtensource.credit()['by'])
    look.eq([(s['key'], s['lang']) for s in e['sentences']], [('s0', 'en'), ('s0.e0', 'fa')])
    look.eq([s['key'] for s in dictdoor._work(e, 'fa', 'en')], ['s0.e0'])
    look.eq([s['key'] for s in dictdoor._work(e, 'fa', 'it')], ['s0.e0'])
    page = dictdoor.entry_page('fa', eid)
    look.has(eid, page if isinstance(page, str) else page.decode('utf-8'))
    look.said(t, "its entry page explained in english its example a person's translation")


@test("dictionary: written: a dictionary's own example is still the dictionary's")
def _(t):
    me = WrittenSection(t)
    look = Look()
    g = next((g for g in me.search('it', 'casa')['groups'] if g['entries']))
    look.eq(dictdoor.entry('it', g['entries'][0]['id'], to='en')['trans_by'], 'dictionary')
    look.said(t, "a dictionary's own example is still the dictionary's")
