# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door's answers (a0.8.7, lib/dictdoor.py, docs/dictionary.md), on the fixture dictionaries of
tests/dictdoor_harness.py: what a search finds and how it says it found it, what it says where it finds nothing, an
entry's sentences, and what is kept -- in a temporary tree, never the checkout's dictionary/."""
from unittest import mock
import os
import re

import dictdoor
import dictdoor_harness
from fn import test
import lookup
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


class DictionaryDoor:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, lookup)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')

    def heads(self, r):
        return [(e['headword'], e['via']) for e in r['entries']]


@test("dictionary: the word itself and its units")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    r = dictdoor.search('fa', 'دست')
    look.eq(me.heads(r), [('دست', '')])
    look.eq([u['headword'] for u in r['units']], ['دست از پا درازتر'])
    look.eq(r['sources'][0]['licence'], 'CC BY-SA 4.0')
    look.said(t, "the word itself and its units")


@test("dictionary: a form leads to its lemma")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    look.eq(me.heads(dictdoor.search('fa', 'رفتم')), [('رفتن', 'form')])
    look.eq(me.heads(dictdoor.search('it', 'case')), [('casa', 'form')])
    look.said(t, "a form leads to its lemma")


@test("dictionary: the endings find what no form row lists")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    with mock.patch.object(dictdoor, '_has_analyzer', lambda c: False):
        r = dictdoor.search('fa', 'کتاب\u200cها')
    look.eq(me.heads(r), [('کتاب', 'lemma')])
    look.has('endings', r['tried'])
    look.ok(r['entries'][0]['how'])
    look.said(t, "the endings find what no form row lists")


@test("dictionary: with an analyzer its lemma comes before the endings")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    with mock.patch.object(dictdoor, '_has_analyzer', lambda c: True), mock.patch.object(dictdoor, '_analyzer_lemmas', lambda c, w: ['کتاب'] if w == 'کتاب\u200cها' else []):
        r = dictdoor.search('fa', 'کتاب\u200cها')
    look.eq([e['headword'] for e in r['entries']], ['کتاب'])
    look.has('analyzer', r['tried'])
    look.said(t, "with an analyzer its lemma comes before the endings")


@test("dictionary: nothing found says why")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    r = dictdoor.search('it', 'andavo')
    look.eq(r['entries'], [])
    look.eq(r['nowhere'], [{'lemma': 'andare', 'source': 'it.wiktionary'}])
    t.ok(r['missing'], 'nothing found, and nothing said of what would find more')
    look.ok(all((m['why'] for m in r['missing'])))
    look.said(t, "nothing found says why")


@test("dictionary: what would find more speaks of endings only where the language has them")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    with mock.patch.object(dictdoor, '_has_analyzer', lambda c: False), mock.patch.object(dictdoor, '_has_bilingual', lambda c: False):
        said = {c: ' '.join((m['why'] for m in dictdoor.missing(c))) for c in ('zh', 'ja', 'fa', 'tr', 'en')}
        what = {c: [m['what'] for m in dictdoor.missing(c)] for c in said}
    look.lacks('inflected', said['zh'])
    look.lacks('endings', said['zh'])
    t.eq(what['zh'], ['analyzer', 'bilingual'], 'what would find more is still named')
    look.lacks('endings', said['ja'])
    for c, name in (('fa', 'Persian'), ('tr', 'Turkish')):
        look.eq(said[c], 'A linguistic analyzer for %s would read an inflected form as its dictionary word (Settings → Linguistic analysis, on a computer). The %s dictionary of Reading help knows more inflected forms (Settings → Reading help).' % (name, name))
    look.eq(what['en'], ['analyzer', 'bilingual', 'endings'])
    look.said(t, "what would find more speaks of endings only where the language has them")


@test("dictionary: a language with none installed")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    r = dictdoor.search('tr', 'ev')
    look.eq(r['entries'], [])
    look.eq([m['what'] for m in r['missing']], ['dictionary'])
    look.ok(r['sources'] and (not any((s['installed'] for s in r['sources']))))
    look.said(t, "a language with none installed")


@test("dictionary: arabic without its analyzer says many forms need it")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    with mock.patch.object(dictdoor, '_has_analyzer', lambda c: False):
        n = dictdoor.notice('ar')
        look.ok(n and n['what'] == 'analyzer')
        look.has('analyzer', n['why'])
        look.has('many', n['why'].lower())
        look.eq(dictdoor.search('ar', 'كتاب')['notice'], n)
        t.eq(dictdoor.notice('it'), None, 'said only where it was measured')
    with mock.patch.object(dictdoor, '_has_analyzer', lambda c: True):
        look.eq(dictdoor.notice('ar'), None)
    look.said(t, "arabic without its analyzer says many forms need it")


@test("dictionary: every place that names a dictionary carries its credit whole")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    import owndict
    by = (owndict.declared('fa.wiktionary')[1].get('credit') or {}).get('by')
    look.ok(by)
    look.eq(next((x for x in dictdoor.sources('fa') if x['id'] == 'fa.wiktionary'))['by'], by)
    r = dictdoor.search('fa', 'دست')
    look.eq(next((g for g in r['groups'] if g['source'] == 'fa.wiktionary'))['by'], by)
    e = dictdoor.entry('fa', r['entries'][0]['id'])
    look.eq(e['source']['by'], by)
    look.ok(all((g.get('by') is not None for g in e.get('elsewhere') or ())))
    look.said(t, "every place that names a dictionary carries its credit whole")


@test("dictionary: a dictionary never derived from is still shown whole")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    import owndict
    real = owndict._all
    with mock.patch.object(owndict, '_all', lambda code, *a, **k: [dict(x, derive=False) for x in real(code, *a, **k)]):
        t.eq(owndict.entries('fa', 'دست'), [], 'the stand-in did not mark the source never derived from')
        r = dictdoor.search('fa', 'دست')
        look.eq(me.heads(r), [('دست', '')])
        look.eq(me.heads(dictdoor.search('fa', 'رفتم')), [('رفتن', 'form')])
        e = dictdoor.entry('fa', r['entries'][0]['id'])
        look.eq(e['headword'], 'دست')
    look.said(t, "a dictionary never derived from is still shown whole")


@test("dictionary: another spelling of the same letters finds the entry")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    with mock.patch.object(dictdoor, '_variants', lambda c, w: [('دست', 'a made-up spelling')] if w == 'دصت' else []):
        r = dictdoor.search('fa', 'دصت')
    look.eq([e['headword'] for e in r['entries']], ['دست'])
    look.has('variant', r['tried'])
    look.has('a made-up spelling', ' '.join((str(e['how']) for e in r['entries'])))
    look.said(t, "another spelling of the same letters finds the entry")


@test("dictionary: prefix suggestions")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    r = dictdoor.search('fa', 'رف')
    look.has('رفتن', [s['headword'] for s in r['starting']])
    look.said(t, "prefix suggestions")


@test("dictionary: an entry its sentences and what is kept")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    eid = dictdoor.search('fa', 'دست')['entries'][0]['id']
    e = dictdoor.entry('fa', eid, 'en')
    t.eq([s['n'] for s in e['senses']], [0, 1], "the page's order")
    look.eq([s['key'] for s in e['sentences']], ['s0', 's0.e0', 's1'])
    h = e['sentences'][1]['hash']
    look.eq(dictdoor.keep('fa', eid, 'en', 'translation', {h: {'text': 'He raised his hand.'}, 'nohash': {'text': 'x'}}), 1)
    e2 = dictdoor.entry('fa', eid, 'en')
    look.eq(e2['kept']['translation'][h]['text'], 'He raised his hand.')
    look.eq(dictdoor.entry('fa', eid, 'it')['kept']['translation'], {})
    look.ok(os.path.isfile(dictdoor._file('fa', eid)))
    look.ok(dictdoor._file('fa', eid).startswith(me.tmp))
    look.said(t, "an entry its sentences and what is kept")


@test("dictionary: the review is offered only where parseh was unsure")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    look.no(hasattr(dictdoor, 'REVIEW_SKILL'))
    eid = dictdoor.search('fa', 'دست')['entries'][0]['id']
    look.eq(dictdoor.entry('fa', eid)['review']['chunks'], 0)
    look.said(t, "the review is offered only where parseh was unsure")


@test("dictionary: the entry page carries what draws a vocabulary line")
def _(t):
    me = DictionaryDoor(t)
    look = Look()
    import html as H
    import json
    import re
    eid = dictdoor.search('fa', 'دست')['entries'][0]['id']
    page = dictdoor.entry_page('fa', eid)
    look.has('<script src="/lib/vocline.js"', page)
    look.ok(page.index('src="/lib/jobs.js"') < page.index('src="/lib/dictdoor.js"'))
    rec = json.loads(H.unescape(re.search('data-lang="([^"]*)"', page).group(1)))
    look.eq((rec['code'], rec['dir']), ('fa', 'rtl'))
    look.eq(len(rec['vb_labels']), 2)
    page = dictdoor.search_page('fa', 'دست')
    look.has('<script src="/lib/vocline.js"', page)
    rec = json.loads(H.unescape(re.search('data-lang="([^"]*)"', page).group(1)))
    look.eq((rec['code'], rec['dir']), ('fa', 'rtl'))
    look.said(t, "the entry page carries what draws a vocabulary line")


# Round three of the dict lane (the coordinator's point 5): under the new lookup (the language's "new_lookup",
#     lib/resolve.py) the door's own temporary ways (variants, another dictionary's form rows, the analyzer's lemma,
#     the bilingual look-up, the endings) are steps of the one resolver, under its guards: a form the resolver leaves
#     unanswered is shown unanswered, never a way's unguarded guess; the ways are still named as tried.  Under the
#     established lookup they still run.


class TheDoorUnderTheNewLookup:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, lookup)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')

    def search(self, new):
        import resolve
        with resolve.reader('fa', new), mock.patch.object(dictdoor, '_has_analyzer', lambda c: True), mock.patch.object(dictdoor, '_analyzer_lemmas', lambda c, w: ['دست'] if w == 'دسزز' else []), mock.patch.object(resolve, '_lemmas', return_value=[]):
            return dictdoor.search('fa', 'دسزز')


@test("dictionary: no way of its own")
def _(t):
    me = TheDoorUnderTheNewLookup(t)
    look = Look()
    r = me.search(True)
    look.eq(r['entries'], [])
    look.has('analyzer', r['tried'])
    look.said(t, "no way of its own")


@test("dictionary: the ways under the established lookup")
def _(t):
    me = TheDoorUnderTheNewLookup(t)
    look = Look()
    look.eq([e['headword'] for e in me.search(False)['entries']], ['دست'])
    look.said(t, "the ways under the established lookup")


@test("dictionary: of several lemmas the commoner first")
def _(t):
    me = TheDoorUnderTheNewLookup(t)
    look = Look()
    import owndict
    import resolve
    two = [{'id': 'fa.wiktionary:%d' % n, 'headword': h, 'source': 'fa.wiktionary', 'pos': 'verb', 'via': 'form', 'senses': []} for n, h in ((1, 'رُفْتَن'), (2, 'رفتن'))]
    for new in (False, True):
        with resolve.reader('fa', new), mock.patch.object(owndict, 'entries', lambda *a, **k: list(two)), mock.patch.object(resolve, 'witnesses', lambda c, w: ([], ['رفتن'])), mock.patch.object(resolve, '_sounds', lambda c, h: ['raftan', 'ruftan']):
            r = dictdoor.search('fa', 'می\u200cروم')
        look.eq([e['headword'] for e in r['entries']], ['رفتن', 'رُفْتَن'])
    look.said(t, "of several lemmas the commoner first")
