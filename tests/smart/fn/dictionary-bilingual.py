# SPDX-License-Identifier: GPL-3.0-or-later
"""The language's bilingual dictionary at the Dictionary door (a0.8.7, the owner's answer of 2026-12-26: "Yes, show
it"; docs/dictionary.md "The bilingual dictionary, a dictionary of its own"): a source in its own right, its own
section after the own-language dictionaries, wherever it has the word -- not only where they have none -- under its
own name and credit, found by the same resolver; every caller but the door unchanged.  On the fixtures of
tests/dictdoor_harness.py (fixture and bilingual_fixture), under the established lookup and the new one alike."""
from unittest import mock
import os

import dictdoor
import dictdoor_harness
from fn import test
import getdict
import lookup
import owndict
import resolve
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


READERS = (("established", False), ("new", True))


class BilingualSection:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, getdict, lookup, owndict, resolve)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        dictdoor_harness.bilingual_fixture(self.dicts)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')

    def search(self, code, q, new):
        with mock.patch.object(resolve, 'OWN_READER', new), mock.patch.object(dictdoor, '_has_analyzer', lambda c: False):
            return dictdoor.search(code, q)

    def group(self, r, source):
        return next((g for g in r['groups'] if g['source'] == source))

    def groups(self, r):
        """[(source, [(headword, via)])] of the sections that have entries, in the page's order."""
        return [(g['source'], [(e['headword'], e['via']) for e in g['entries']]) for g in r['groups'] if g['entries']]


@test("dictionary: into English: it is one of the language's dictionaries with its name and credit")
def _(t):
    me = BilingualSection(t)
    look = Look()
    for code, name in (('fa', 'Persian'), ('it', 'Italian')):
        s = [x for x in dictdoor.sources(code) if x['bilingual']]
        look.eq(len(s), 1)
        s = s[0]
        look.eq(s['id'], '%s.bilingual' % code)
        look.eq(s['name'], 'English Wiktionary: %s' % name)
        look.eq((s['licence'], s['by']), (getdict.LICENCE, getdict.SOURCE))
        look.ok(s['installed'])
        t.eq(dictdoor.sources(code)[-1]['id'], s['id'], 'after the own-language dictionaries')
    look.said(t, "it is one of the language's dictionaries with its name and credit")


@test("dictionary: into English: only the bilingual has it")
def _(t):
    me = BilingualSection(t)
    look = Look()
    for label, new in READERS:
        r = me.search('fa', 'شدن', new)
        look.eq(me.groups(r), [('fa.bilingual', [('شدن', '')])])
        e = me.group(r, 'fa.bilingual')
        look.eq(e['name'], 'English Wiktionary: Persian')
        look.eq(e['entries'][0]['first'], 'to become')
        look.eq(e['entries'][0]['senses'], 2)
        look.lacks('nowhere', r)
        look.eq(me.groups(me.search('it', 'lungo', new)), [('it.bilingual', [('lungo', '')])])
    look.said(t, "only the bilingual has it")


@test("dictionary: into English: both have it the own dictionary first")
def _(t):
    me = BilingualSection(t)
    look = Look()
    for label, new in READERS:
        look.eq(me.groups(me.search('fa', 'دست', new)), [('fa.wiktionary', [('دست', '')]), ('fa.bilingual', [('دست', '')])])
        look.eq(me.groups(me.search('it', 'casa', new)), [('it.wiktionary', [('casa', '')]), ('it.bilingual', [('casa', '')])])
    look.said(t, "both have it the own dictionary first")


@test("dictionary: into English: the sections that answer come first")
def _(t):
    me = BilingualSection(t)
    look = Look()
    for label, new in READERS:
        order = lambda r: [(g['source'], bool(g['entries'])) for g in r['groups']]
        look.eq(order(me.search('fa', 'شدن', new)), [('fa.bilingual', True), ('fa.wiktionary', False)])
        look.eq(order(me.search('it', 'lungo', new)), [('it.bilingual', True), ('it.wiktionary', False)])
        t.eq(order(me.search('fa', 'دست', new)), [('fa.wiktionary', True), ('fa.bilingual', True)], 'where every one answers, nothing moves')
    look.said(t, "the sections that answer come first")


@test("dictionary: into English: a form whose lemma only the bilingual has")
def _(t):
    me = BilingualSection(t)
    look = Look()
    for label, new in READERS:
        g = dict(me.groups(me.search('fa', 'آوردم', new)))
        look.eq(g.get('fa.bilingual'), [('آوردن', 'form')])
    look.said(t, "a form whose lemma only the bilingual has")


@test("dictionary: into English: no ending guessed off a word another dictionary holds as written")
def _(t):
    me = BilingualSection(t)
    look = Look()
    land = lambda code, q: [('کتاب', 'the copula ending ن taken off', 1)]
    with mock.patch.object(dictdoor, '_ending_routes', land):
        look.eq(me.groups(me.search('fa', 'شدن', False)), [('fa.bilingual', [('شدن', '')])])
        t.eq(dict(me.groups(me.search('fa', 'کتابن', False))).get('fa.wiktionary'), [('کتاب', 'lemma')], 'where no dictionary holds the word as written, the endings still answer')
    look.said(t, "no ending guessed off a word another dictionary holds as written")


@test("dictionary: into English: each entry says the language its senses are written in")
def _(t):
    me = BilingualSection(t)
    look = Look()
    r = me.search('fa', 'دست', False)
    look.eq([(g['source'], [e['explained_in'] for e in g['entries']]) for g in r['groups'] if g['entries']], [('fa.wiktionary', ['fa']), ('fa.bilingual', ['en'])])
    look.eq(dictdoor.entry('fa', r['groups'][-1]['entries'][0]['id'])['explained_in'], 'en')
    look.eq(dictdoor.entry('fa', r['groups'][0]['entries'][0]['id'])['explained_in'], 'fa')
    own = dictdoor.entry('fa', r['groups'][0]['entries'][0]['id'])
    look.eq([x['explained_in'] for g in own['elsewhere'] for x in g['entries']], ['en'])
    look.said(t, "each entry says the language its senses are written in")


@test("dictionary: into English: a card says the languages of its first sense")
def _(t):
    me = BilingualSection(t)
    look = Look()
    r = me.search('it', 'casa', True)
    got = {g['source']: [e['first_langs'] for e in g['entries']] for g in r['groups'] if g['entries']}
    look.eq(got['it.bilingual'][0], ['en'])
    look.eq(got['it.wiktionary'][0][0], 'it')
    look.eq(r['to'], 'en')
    look.said(t, "a card says the languages of its first sense")


@test("dictionary: into English: only the texts in the word's language are translated and glossed from it")
def _(t):
    me = BilingualSection(t)
    look = Look()
    import texts
    import wordsafter
    r = me.search('fa', 'شدن', False)
    eid = me.group(r, 'fa.bilingual')['entries'][0]['id']
    e = dictdoor.entry('fa', eid, 'en')
    look.eq([(x['key'], x['lang']) for x in e['sentences']], [('s0', 'en'), ('s0.e0', 'fa'), ('s1', 'en')])
    glossed, asked, read = ([], [], [])
    with mock.patch.object(texts, 'gloss_sentences', lambda c, to, ss, *a, **k: glossed.append((c, to, list(ss))) or 't'), mock.patch.object(texts, 'sentence', lambda c, to, x: read.append((c, to, x))), mock.patch.object(dictdoor, 'on_device', lambda: False), mock.patch.object(wordsafter, 'ask', lambda a: asked.append((a['code'], a['gloss'], a['text'])) or {'job': 'j'}):
        got = dictdoor.gloss('fa', eid, 'en')
        look.eq(glossed, [('fa', 'en', ['خسته شدم.'])])
        look.eq(got['left'], 0)
        t.ok(('fa', 'en', 'to become') not in read, 'an English text is never read as Persian')
        dictdoor.send('fa', eid, 'en', 'translate', 'pc')
        look.eq(asked, [('fa', 'en', 'خسته شدم.')])
        del glossed[:], asked[:]
        got = dictdoor.gloss('fa', eid, 'it')
        look.eq(glossed, [('fa', 'it', ['خسته شدم.'])])
        look.eq(got['left'], 0)
        del glossed[:]
        dictdoor.gloss('fa', eid, 'it', ['s0', 's1'])
        look.eq(glossed, [])
        dictdoor.send('fa', eid, 'it', 'translate', 'pc')
        look.eq(asked, [('fa', 'it', 'خسته شدم.')])
        t.ok(('en', 'it', 'to become') in read, 'what was kept of an English text is still looked for, as English')
    look.said(t, "only the texts in the word's language are translated and glossed from it")


@test("dictionary: into English: only what is written in the language looked up and what was kept is still shown")
def _(t):
    me = BilingualSection(t)
    look = Look()
    import glossreview
    import texts
    import wordsafter
    eid = me.group(me.search('fa', 'شدن', False), 'fa.bilingual')['entries'][0]['id']
    english = me.group(me.search('fa', 'ساختن', False), 'fa.bilingual')['entries'][0]['id']
    asked = []
    with mock.patch.object(wordsafter, 'ask', lambda a: asked.append(a['text']) or {'job': 'j'}), mock.patch.object(dictdoor, 'on_device', lambda: True):
        t.eq(dictdoor.gloss('fa', eid, 'it', h=object())[1]['sentences'], ['خسته شدم.'], "a device's job")
        t.eq(dictdoor.gloss('fa', eid, 'it', ['s0', 's1'])['task'], None, 'nor by its key')
        look.eq(dictdoor.gloss('fa', english, 'it')['left'], 0)
        dictdoor.send('fa', eid, 'it', 'translate', 'pc')
        look.eq(asked, ['خسته شدم.'])
    look.eq(glossreview.entry_sentences('fa/it/' + eid), ['خسته شدم.'])
    kept = {'translation': {'text': 'diventare', 'by': ''}, 'chunks': [{'fa': 'to become', 'en': 'diventare'}], 'by': 'parseh'}
    with mock.patch.object(texts, 'sentence', lambda c, to, x: kept if (c, to, x) == ('en', 'it', 'to become') else None):
        e = dictdoor.entry('fa', eid, 'it')
    h = e['sentences'][0]['hash']
    look.eq(e['kept']['translation'][h]['text'], 'diventare')
    look.eq((e['kept']['gloss'][h]['chunks'][0]['en'], e['kept']['gloss'][h]['better']), ('diventare', []))
    look.said(t, "only what is written in the language looked up and what was kept is still shown")


@test("dictionary: into English: its entry page")
def _(t):
    me = BilingualSection(t)
    look = Look()
    r = me.search('fa', 'شدن', False)
    e = dictdoor.entry('fa', me.group(r, 'fa.bilingual')['entries'][0]['id'])
    look.eq([s['definition'] for s in e['senses']], ['to become', 'to happen'])
    look.eq(e['senses'][0]['examples'], ['خسته شدم.'])
    look.eq((e['source']['name'], e['source']['by']), ('English Wiktionary: Persian', getdict.SOURCE))
    r = me.search('fa', 'دست', False)
    own = dictdoor.entry('fa', r['groups'][0]['entries'][0]['id'])
    t.eq([g['source'] for g in own['elsewhere']], ['fa.bilingual'], "the own entry's page names the bilingual one beside it")
    look.said(t, "its entry page")


@test("dictionary: into English: every other caller is unchanged")
def _(t):
    me = BilingualSection(t)
    look = Look()
    look.eq([x['key'] for x in owndict.sources('fa')], ['wiktionary'])
    for new in (False, True):
        with mock.patch.object(resolve, 'OWN_READER', new):
            look.eq(owndict.entries('fa', 'شدن'), [])
    look.said(t, "every other caller is unchanged")
