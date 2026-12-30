# SPDX-License-Identifier: GPL-3.0-or-later
"""A word opened at the Dictionary door WITH ITS SENTENCE (a0.8.7, the owner's answer of 2026-12-26: "I like this,
do it now"; docs/dictionary.md "A word with its sentence"): /dictionary/<code>/?q=<word>&s=<sentence>&at=<offset>.
The door checks the sentence holds the word, reads the word in it with the computer's analyzer, and orders and
marks the entries of that reading first, removing nothing; with no analyzer it says so and answers as typed alone.
On the fixtures of tests/dictdoor_harness.py and its stand-in analyzer (dictdoor_harness.StandIn)."""
from unittest import mock
import os

import analyzer
import dictdoor
import dictdoor_harness
from fn import test
import lookup
import resolve
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


RULES, StandIn = dictdoor_harness.SENTENCE_RULES, dictdoor_harness.StandIn


class WordWithItsSentence:

    def __init__(self, t):
        back(analyzer, dictdoor, dictdoor_harness, lookup, resolve)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        dictdoor_harness.bilingual_fixture(self.dicts)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')
        analyzer.reset((StandIn(('it',), RULES),))

    def search(self, code, q, s=None, at=None, new=False):
        with mock.patch.object(resolve, 'OWN_READER', new):
            return dictdoor.search(code, q, s, at)

    def bi(self, r, code='it'):
        g = next((g for g in r['groups'] if g['source'] == '%s.bilingual' % code))
        return [(e['headword'], bool(e.get('in_sentence'))) for e in g['entries']]


@test("dictionary: a sentence: the sentence must hold the word")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    r = me.search('it', 'parti', 'Domani tu parti presto.', 10)
    look.eq({k: r['sentence'][k] for k in ('text', 'at', 'len')}, {'text': 'Domani tu parti presto.', 'at': 10, 'len': 5})
    r = me.search('it', 'parti', 'Domani tu parti presto.', 0)
    look.eq(r['sentence']['at'], 10)
    alone = me.search('it', 'parti')
    r = me.search('it', 'parti', 'Una frase senza la parola.', 3)
    look.lacks('sentence', r)
    look.eq(r['groups'], alone['groups'])
    look.lacks('sentence', alone)
    look.said(t, "the sentence must hold the word")


@test("dictionary: a sentence: the word at the start of its sentence")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    r = me.search('it', 'parti', 'Parti domani per Roma.', 0)
    look.eq({k: r['sentence'][k] for k in ('text', 'at', 'len')}, {'text': 'Parti domani per Roma.', 'at': 0, 'len': 5})
    r = me.search('it', 'parti', 'Parti domani per Roma.', 7)
    look.eq(r['sentence']['at'], 0)
    look.said(t, "the word at the start of its sentence")


@test("dictionary: a sentence: a reading no entry has marks nothing and moves nothing")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    alone = me.search('it', 'parti')
    r = me.search('it', 'parti', 'Domani voi parti presto.', 15)
    look.eq((r['sentence']['used'], r['sentence']['lemma'], r['sentence']['upos'], r['sentence']['marked']), (True, 'parte', 'VERB', 0))
    look.eq([[e['id'] for e in g['entries']] for g in r['groups']], [[e['id'] for e in g['entries']] for g in alone['groups']])
    look.no(any((e.get('in_sentence') for g in r['groups'] for e in g['entries'])))
    look.ok(me.search('it', 'parti', 'Domani tu parti presto.', 10)['sentence']['marked'] > 0)
    look.said(t, "a reading no entry has marks nothing and moves nothing")


@test("dictionary: a sentence: an analyzer that gives readings and chooses none says so")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    import analyzer
    from types import SimpleNamespace as N
    cands = [N(lemma='yüz', upos='ADJ'), N(lemma='yüz', upos='NOUN'), N(lemma='yüz', upos='NUM'), N(lemma='yüzmek', upos='VERB')]
    tok = N(start=0, end=3, words=(), selection=None, candidates=cands)
    with mock.patch.object(analyzer, 'available', lambda c: True), mock.patch.object(analyzer, 'analyze', lambda c, it: N(tokens=(tok,))):
        reading, why, token = dictdoor.read_in('tr', {'text': 'Yüz kişi toplantıya geldi.', 'at': 0, 'len': 3})
    look.eq(reading, None)
    look.eq(why['what'], 'unchosen')
    look.has('yüz (an adjective, a noun, a number), yüzmek (a verb)', why['why'])
    look.has('chooses none', why['why'])
    look.said(t, "an analyzer that gives readings and chooses none says so")


@test("dictionary: a sentence: a long sentence is trimmed around the word")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    s = 'a ' * 900 + 'tu parti' + ' b' * 900
    r = me.search('it', 'parti', s, s.index('parti'))
    it = r['sentence']['text']
    look.ok(len(it) <= dictdoor.SENTENCE_MAX)
    look.eq(it[r['sentence']['at']:r['sentence']['at'] + 5], 'parti')
    look.said(t, "a long sentence is trimmed around the word")


@test("dictionary: a sentence: the reading in the sentence comes first and is marked")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    for new in (False, True):
        alone = me.bi(me.search('it', 'parti', new=new))
        look.eq(sorted((h for h, _m in alone)), ['parte', 'partire'])
        look.no(any((m for _h, m in alone)))
        r = me.search('it', 'parti', 'Domani tu parti presto.', 10, new=new)
        look.eq(me.bi(r), [('partire', True), ('parte', False)])
        look.eq((r['sentence']['used'], r['sentence']['lemma'], r['sentence']['upos']), (True, 'partire', 'VERB'))
        r = me.search('it', 'parti', 'Conosco le parti del libro.', 11, new=new)
        look.eq(me.bi(r), [('parte', True), ('partire', False)])
    look.said(t, "the reading in the sentence comes first and is marked")


@test("dictionary: a sentence: a lemma the word alone did not reach is asked and shown first")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    alone = me.search('it', 'lunghissimo')
    look.eq([g for g in alone['groups'] if g['entries']], [])
    r = me.search('it', 'lunghissimo', 'Un viaggio lunghissimo.', 11)
    look.eq(me.bi(r), [('lungo', True)])
    t.eq(r['groups'][0]['source'], 'it.bilingual', 'the section that answers comes first')
    e = r['groups'][0]['entries'][0]
    look.eq(e['via'], 'lemma')
    look.has('lungo', e['how'])
    look.eq(r['missing'], [])
    look.said(t, "a lemma the word alone did not reach is asked and shown first")


@test("dictionary: a sentence: pieces take the headword as given")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    s = 'Ich rufe dich morgen an.'
    r = dictdoor.search('it', 'casa', s, None, pieces='4:4,21:2')
    look.eq(r['sentence']['pieces'], [[4, 4], [21, 2]])
    look.eq(r['sentence']['text'], s)
    look.no(r['sentence']['used'])
    look.eq(r['sentence']['what'], 'given')
    t.eq(r['groups'], dictdoor.search('it', 'casa')['groups'], 'q looked up as typed alone')
    fa = 'به هیچ جایی نرفتم.'
    r = dictdoor.search('fa', 'هیچ\u200cجا', fa, 99, pieces='3:3,7:4')
    look.eq(r['q'], 'هیچ\u200cجا')
    look.eq(r['sentence']['pieces'], [[3, 3], [7, 4]])
    look.lacks('at', r['sentence'])
    for bad in ('7:4,3:3', '3:5,5:2', '3:99', '', 'x:y', '3:0', ','.join(('%d:1' % i for i in range(0, 18, 2)))):
        r = dictdoor.search('fa', 'هیچ\u200cجا', fa, None, pieces=bad)
        look.lacks('sentence', r)
    look.said(t, "pieces take the headword as given")


@test("dictionary: a sentence: the text's variety answers first")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    ids = lambda r: [(g['source'], bool(g['entries'])) for g in r['groups']]
    alone = me.search('ar', 'بيت')
    look.eq(ids(alone), [('ar.bilingual', True), ('ar.bilingual-egy', True), ('ar.bilingual-lev', False)])
    r = dictdoor.search('ar', 'بيت', variety='egy')
    look.eq(ids(r), [('ar.bilingual-egy', True), ('ar.bilingual', True), ('ar.bilingual-lev', False)])
    look.eq(r['variety'], 'egy')
    r = dictdoor.search('ar', 'بيت', variety='lev')
    look.eq(ids(r), ids(alone))
    r = dictdoor.search('ar', 'بيت', variety='xyz')
    look.eq(ids(r), ids(alone))
    look.lacks('variety', r)
    look.said(t, "the text's variety answers first")


@test("dictionary: a sentence: no analyzer shows the sentence and answers as typed alone")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    analyzer.reset(())
    alone = me.search('it', 'parti')
    r = me.search('it', 'parti', 'Domani tu parti presto.', 10)
    look.eq(r['groups'], alone['groups'])
    look.no(r['sentence']['used'])
    look.has('analyzer', r['sentence']['why'])
    look.eq(r['sentence']['what'], 'analyzer')
    look.eq(r['sentence']['text'], 'Domani tu parti presto.')
    look.said(t, "no analyzer shows the sentence and answers as typed alone")


@test("dictionary: a sentence: a language whose analyzer is not here")
def _(t):
    me = WordWithItsSentence(t)
    look = Look()
    r = me.search('fa', 'دست', 'این دست من است.', 4)
    look.no(r['sentence']['used'])
    look.has('Persian', r['sentence']['why'])
    look.said(t, "a language whose analyzer is not here")
