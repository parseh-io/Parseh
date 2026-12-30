# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary panel's door reads units (a0.8.7, second round: TODOs/PROMPT-a0.8.7-panel-units.md).

A. Every word of a long sentence has its row: the door (serve.py _lookup_answer: the book's __lookup, the player's
   /youtube/api/lookup, the Words door's /words/api/dict) looks the whole text up, a word written twice listed once.
B. The unit in the panel (lib/lookupunits.py): the multi-word unit glossunits.units reads in the sentence is added to
   each of its words' `compounds`, and a word whose units lemma differs gets that entry first.  A name, a unit the
   reader is unsure of, a unit without an entry add nothing; the payload keeps its shape.

Dictionaries are written here in lib/getdict.py's shape (tests/test_wordpack.py make_dict); nothing is downloaded,
and the server the door tests boot keeps every store in a temporary tree."""
from unittest import mock
import copy
import json
import os
import shutil
import sys
import tempfile
import time

import door
from fn import test
import glossunits
import lookup
import lookupunits
import scene
from test_wordpack import make_dict

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
HERE = str(door.ROOT / 'tests')
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


ROOT = os.path.dirname(HERE)


FIX = os.path.join(HERE, "fixtures")


LONG_WORDS = ["acqua", "barca", "carta", "dente", "erba", "fiore", "gatto", "isola", "lago", "mare", "naso", "oca",
              "pane", "rana", "sale", "tavolo", "uva", "vino", "zaino", "albero", "bosco", "cielo", "dado", "ferro",
              "gelo", "lana", "mela", "nube", "orso", "zucca"]


LONG = " ".join(LONG_WORDS) + "."


IT = [(k + 100, w, "noun", "thing %d" % k, []) for k, w in enumerate(LONG_WORDS)] + [
    (1, "drogare", "verb", "to drug", ["drogano"]),
    (2, "drogarsi", "verb", "to take drugs", ["si drògano", "si dròga"]),
    (3, "si", "pron", "oneself", []),
    (4, "quando", "conj", "when", []),
    (6, "essere", "verb", "to be", ["era"]),
    (7, "ragazzo", "noun", "boy", ["ragazzi"]),
    (8, "i", "art", "the", []),
    (9, "sera", "noun", "evening", []),
    (20, "prendere sole", "phrase", "to sunbathe", []), (21, "prendere", "verb", "to take", ["prende"]),
    (22, "sole", "noun", "sun", []), (24, "prendere qualcosa", "phrase", "to take something", []),
    (26, "prendere sale", "phrase", "see prendere, sale", []), (27, "di le", "phrase", "of the", []),
]


SOLE = "lei prende sole di la."


DROGANO = "i ragazzi si drogano quand’era sera."


FA = [(1, "باز", "adj", "open", []), (2, "کردن", "verb", "to do", ["کرد", "می‌کرد"]),
      (3, "باز کردن", "verb", "to open", ["باز کرد", "باز میکرد", "باز می‌کرد"]),
      (4, "در", "noun", "door", []), (5, "را", "postp", "(object marker)", [])]


BAZ = "در را باز می‌کرد."


TR = [(1, "ev", "noun", "house", ["evi"]), (2, "büyük", "adj", "big", []), (3, "bu", "det", "this", [])]


EV = "bu büyük ev."


def _dicts(where):
    make_dict(os.path.join(where, "it.db"), IT)
    make_dict(os.path.join(where, "fa.db"), FA)
    make_dict(os.path.join(where, "tr.db"), TR)


def _row(r, word):
    return next(w for w in r["words"] if w["word"].rstrip(".") == word)


def _door(code, text, sentence):
    """What the door does to a chunk, after core's look-up: the whole text, once a word, then the units."""
    r = lookup.look_up(code, text, whole=lookupunits.WHOLE)
    r = lookupunits.once(r)
    lookup.in_context(code, r, text, sentence)
    lookupunits.apply(code, r, text, sentence)
    return r


class Joining:

    def __init__(self, t):
        self.t = t
        back(glossunits, lookup, lookupunits)
        t.door()
        self.tmp = str(t.tmp)
        patched(lookup, 'DICT_DIR', self.tmp)
        lookup._CONNS.__dict__.clear()
        glossunits._READS.clear()
        lookupunits.forget()
        _dicts(self.tmp)
        patched(lookupunits, '_analysis', lambda code, sentence, variety=None: None)

    def _unsure(self, eid, head, pieces, words, text='prende'):
        fake = [{'span': [pieces[0][0], pieces[-1][1]], 'pieces': pieces, 'kind': 'phrase', 'lemma': head, 'sure': False, 'words': words, 'sort': 'phrase', 'entry': {'dict': 'bilingual', 'id': eid, 'headword': head}}]
        with mock.patch.object(glossunits, 'units', lambda *a, **k: copy.deepcopy(fake)), mock.patch.object(lookupunits, 'SURFACE', {'it'}):
            return _door('it', text, SOLE)

    def _today(self, code, text, sentence=None):
        with mock.patch.object(lookupunits, 'ON', False):
            return json.dumps(_door(code, text, sentence or text), ensure_ascii=False)


@test("dictionary: units: a long sentence keeps its last word")
def _(t):
    me = Joining(t)
    look = Look()
    r = _door('it', LONG, LONG)
    look.eq([w['word'].rstrip('.') for w in r['words']], LONG_WORDS)
    look.ok(_row(r, 'zucca')['hits'])
    look.said(t, "a long sentence keeps its last word")


@test("dictionary: units: a word written twice is listed once")
def _(t):
    me = Joining(t)
    look = Look()
    s = 'acqua barca acqua barca carta.'
    look.eq([w['word'].rstrip('.') for w in _door('it', s, s)['words']], ['acqua', 'barca', 'carta'])
    look.said(t, "a word written twice is listed once")


@test("dictionary: units: the reflexive verb is the words compound")
def _(t):
    me = Joining(t)
    look = Look()
    r = _door('it', 'si drogano', DROGANO)
    for word in ('si', 'drogano'):
        heads = [c['head'] for c in _row(r, word).get('compounds') or []]
        look.eq(heads[:1], ['drogarsi'])
    c = _row(r, 'drogano')['compounds'][0]
    look.eq(set(c), {'head', 'pos', 'hit', 'pieces', 'words'})
    look.eq(c['words'], ['si', 'drogano'])
    look.eq([DROGANO[a:a + n] for a, n in c['pieces']], ['si', 'drogano'])
    look.eq(c['hit']['headword'], 'drogarsi')
    look.eq(c['hit']['senses'][:1], ['to take drugs'])
    look.eq([h['headword'] for h in _row(r, 'drogano')['hits']], ['drogare'])
    look.lacks('note', c['hit'])
    look.said(t, "the reflexive verb is the words compound")


@test("dictionary: units: the persian compound verb")
def _(t):
    me = Joining(t)
    look = Look()
    r = _door('fa', 'باز می\u200cکرد', BAZ)
    for word in ('باز', 'می\u200cکرد'):
        look.eq([c['head'] for c in _row(r, word).get('compounds') or []][:1], ['باز کردن'])
    look.said(t, "the persian compound verb")


@test("dictionary: units: an elision gets its full word first")
def _(t):
    me = Joining(t)
    look = Look()
    with mock.patch.object(lookupunits, 'LEMMA_FIRST', {'it'}):
        r = _door('it', 'quand’era sera.', DROGANO)
    row = next((w for w in r['words'] if w['word'].startswith('quand')))
    look.eq(row['hits'][0]['headword'], 'quando')
    look.said(t, "an elision gets its full word first")


@test("dictionary: units: a lemma units reads otherwise comes first and nothing is removed")
def _(t):
    me = Joining(t)
    look = Look()
    before = lookup.look_up('it', 'ragazzi', whole=True)
    fake = [{'span': [0, 7], 'pieces': [[0, 7]], 'kind': 'word', 'lemma': 'sera', 'sure': True, 'words': ['ragazzi'], 'entry': {'dict': 'bilingual', 'id': 9, 'headword': 'sera'}, 'sort': 'word'}]
    with mock.patch.object(glossunits, 'units', lambda *a, **k: copy.deepcopy(fake)):
        with mock.patch.object(lookupunits, 'LEMMA_FIRST', {'it'}):
            r = _door('it', 'ragazzi', 'ragazzi')
        lookupunits.forget()
        kept = _door('it', 'ragazzi', 'ragazzi')
    heads = [h['headword'] for h in r['words'][0]['hits']]
    look.eq(heads[0], 'sera')
    look.eq(heads[1:], [h['headword'] for h in before['words'][0]['hits']])
    look.eq([h['headword'] for h in kept['words'][0]['hits']], [h['headword'] for h in before['words'][0]['hits']])
    look.said(t, "a lemma units reads otherwise comes first and nothing is removed")


@test("dictionary: units: the reorder is for the languages read")
def _(t):
    me = Joining(t)
    look = Look()
    look.eq(lookupunits.LEMMA_FIRST, {'fa', 'hi', 'ca', 'fr', 'en', 'zh', 'es'})
    look.said(t, "the reorder is for the languages read")


@test("dictionary: units: a name keeps its row")
def _(t):
    me = Joining(t)
    look = Look()
    fake = [{'span': [0, 5], 'pieces': [[0, 5]], 'kind': 'name', 'lemma': 'acqua', 'sure': True, 'words': ['acqua'], 'entry': {'dict': 'bilingual', 'id': 4, 'headword': 'quando'}, 'sort': 'name'}, {'span': [0, 11], 'pieces': [[0, 5], [6, 11]], 'kind': 'phrase', 'lemma': 'x', 'sure': True, 'words': ['acqua', 'barca'], 'entry': None, 'sort': 'name'}]
    today = me._today('it', 'acqua barca')
    with mock.patch.object(glossunits, 'units', lambda *a, **k: copy.deepcopy(fake)):
        look.eq(json.dumps(_door('it', 'acqua barca', 'acqua barca'), ensure_ascii=False), today)
    look.said(t, "a name keeps its row")


@test("dictionary: units: an unsure unit adds nothing")
def _(t):
    me = Joining(t)
    look = Look()
    fake = [{'span': [0, 11], 'pieces': [[0, 5], [6, 11]], 'kind': 'compound-verb', 'lemma': 'drogarsi', 'sure': False, 'words': ['acqua', 'barca'], 'sort': 'compound verb', 'entry': {'dict': 'bilingual', 'id': 2, 'headword': 'drogarsi'}}]
    today = me._today('it', 'acqua barca')
    with mock.patch.object(glossunits, 'units', lambda *a, **k: copy.deepcopy(fake)):
        look.eq(json.dumps(_door('it', 'acqua barca', 'acqua barca'), ensure_ascii=False), today)
    look.said(t, "an unsure unit adds nothing")


@test("dictionary: units: a passive shows its own lemma with the note")
def _(t):
    me = Joining(t)
    look = Look()
    s = 'در باز شد.'
    fake = [{'span': [3, 9], 'pieces': [[3, 6], [7, 9]], 'kind': 'compound-verb', 'lemma': 'باز شدن', 'sure': True, 'words': ['باز', 'شد'], 'sort': 'compound verb', 'entry': None, 'passive_of': {'dict': 'bilingual', 'id': 3, 'headword': 'باز کردن'}, 'note': 'the passive of «باز کردن»'}]
    with mock.patch.object(glossunits, 'units', lambda *a, **k: copy.deepcopy(fake)):
        r = _door('fa', s, s)
    c = _row(r, 'باز')['compounds'][0]
    look.eq(c['head'], 'باز شدن')
    look.eq(c['hit']['headword'], 'باز شدن')
    look.eq(c['hit']['note'], 'the passive of «باز کردن»')
    look.lacks('باز کردن', json.dumps(c['hit']['headword'], ensure_ascii=False))
    look.said(t, "a passive shows its own lemma with the note")


@test("dictionary: units: without the analyzer a unit written as its entry is taken")
def _(t):
    me = Joining(t)
    look = Look()
    r = me._unsure(20, 'prendere sole', [[4, 10], [11, 15]], ['prende', 'sole'])
    c = _row(r, 'prende')['compounds'][0]
    look.eq((c['head'], c['hit']['headword']), ('prendere sole', 'prendere sole'))
    look.eq(lookupunits.COUNTS['surface'], 1)
    look.said(t, "without the analyzer a unit written as its entry is taken")


@test("dictionary: units: without the analyzer the guards refuse")
def _(t):
    me = Joining(t)
    look = Look()
    for why, args in (('placeholder', (24, 'prendere qualcosa', [[4, 10], [11, 15]], ['prende', 'sole'])), ('count', (20, 'prendere sole', [[4, 10], [11, 15], [16, 18]], ['prende', 'sole', 'di'])), ('apart', (20, 'prendere sole', [[4, 10], [16, 18]], ['prende', 'di'])), ('grammar', (27, 'di le', [[16, 18], [19, 21]], ['di', 'la'])), ('sense', (26, 'prendere sale', [[4, 10], [11, 15]], ['prende', 'sole']))):
        lookupunits.forget()
        text = 'di la.' if why == 'grammar' else 'prende'
        today = me._today('it', text, SOLE)
        look.eq(json.dumps(me._unsure(*args, text=text), ensure_ascii=False), today)
        look.eq(lookupunits.COUNTS['surface_refused_' + why], 1)
    look.said(t, "without the analyzer the guards refuse")


@test("dictionary: units: the surface match is for the languages read")
def _(t):
    me = Joining(t)
    look = Look()
    look.eq(lookupunits.SURFACE, {'fa'})
    look.said(t, "the surface match is for the languages read")


@test("dictionary: units: without the switch an unsure unit still adds nothing")
def _(t):
    me = Joining(t)
    look = Look()
    today = me._today('it', 'prende', SOLE)
    with mock.patch.object(glossunits, 'units', lambda *a, **k: [{'span': [4, 15], 'pieces': [[4, 10], [11, 15]], 'kind': 'phrase', 'lemma': 'prendere sole', 'sure': False, 'words': ['prende', 'sole'], 'entry': {'dict': 'bilingual', 'id': 20, 'headword': 'prendere sole'}}]), mock.patch.object(lookupunits, 'SURFACE', set()):
        look.eq(json.dumps(_door('it', 'prende', SOLE), ensure_ascii=False), today)
    look.said(t, "without the switch an unsure unit still adds nothing")


@test("dictionary: units: the switch answers as today")
def _(t):
    me = Joining(t)
    look = Look()
    with mock.patch.object(lookupunits, 'ON', False):
        r = _door('it', 'si drogano', DROGANO)
    look.no(_row(r, 'drogano').get('compounds'))
    look.said(t, "the switch answers as today")


@test("dictionary: units: where units adds nothing the answer is byte equal")
def _(t):
    me = Joining(t)
    look = Look()
    today = me._today('tr', EV)
    look.eq(json.dumps(_door('tr', EV, EV), ensure_ascii=False), today)
    look.said(t, "where units adds nothing the answer is byte equal")


@test("dictionary: units: a chunk costs one reading of its sentence")
def _(t):
    me = Joining(t)
    look = Look()
    calls = []
    real = glossunits.units
    with mock.patch.object(glossunits, 'units', lambda *a, **k: calls.append(a[1]) or real(*a, **k)):
        for chunk in ('i ragazzi', 'si drogano', 'quand’era sera.'):
            _door('it', chunk, DROGANO)
    look.eq(calls, [DROGANO])
    look.eq(lookupunits.COUNTS['readings'], 1)
    look.said(t, "a chunk costs one reading of its sentence")


@test("dictionary: units: the analyzer is used where the reader chose it")
def _(t):
    me = Joining(t)
    look = Look()
    got = []
    sentinel = object()
    with mock.patch.object(glossunits, 'units', lambda code, s, analysis=None, **k: got.append(analysis) or []):
        lookupunits._analysis = lambda code, sentence, variety=None: sentinel
        _door('it', 'si drogano', DROGANO)
    look.ok(got[0] is sentinel)
    look.said(t, "the analyzer is used where the reader chose it")


@test("dictionary: units: the analyzer only where chosen and installed")
def _(t):
    me = Joining(t)
    look = Look()
    import analysisconfig
    import analyzer
    fn = lookupunits._analysis_for
    with mock.patch.object(analysisconfig, 'choice', lambda what: 'off'):
        look.eq(fn('it', DROGANO), None)
    with mock.patch.object(analysisconfig, 'choice', lambda what: 'show'), mock.patch.object(analyzer, 'available', lambda code: False):
        look.eq(fn('it', DROGANO), None)
    ok = mock.Mock(ok=True)
    with mock.patch.object(analysisconfig, 'choice', lambda what: 'assist'), mock.patch.object(analyzer, 'available', lambda code: True), mock.patch.object(analyzer, 'analyze', lambda code, s, syntax=False: ok):
        look.ok(fn('it', DROGANO) is ok)
        look.eq(fn('it', DROGANO, variety='egy'), None)
    look.said(t, "the analyzer only where chosen and installed")


# A word read as a spoken form (Persian's colloquial readings, lib/spoken.py) on a page that does not say it is
#     speech: the panel draws that reading as a small closed row after the entry (tests/smart/page/dictionary-spoken.mjs,
#     small-row), so B's lemma reorder never puts it first.  خون از زخم جاری شد: خون is blood, not خواندن.


class SpokenReading:

    def __init__(self, t):
        self.t = t
        back(glossunits, lookup, lookupunits)
        t.door()
        self.tmp = str(t.tmp)
        patched(lookup, 'DICT_DIR', self.tmp)
        lookup._CONNS.__dict__.clear()
        glossunits._READS.clear()
        lookupunits.forget()
        sys.path.insert(0, HERE)
        import fa_colloquial_dict
        fa_colloquial_dict.build(os.path.join(self.tmp, 'fa.db'))
        patched(lookupunits, '_analysis', lambda code, sentence, variety=None: None)

    def order(self, text, word):
        r = lookupunits.once(lookup.look_up('fa', text, whole=lookupunits.WHOLE))
        lookup.in_context('fa', r, text, text)
        before = [h.get('headword') for h in [x for x in r['words'] if x.get('word') == word][0]['hits']]
        lookupunits.apply('fa', r, text, text)
        after = [h.get('headword') for h in [x for x in r['words'] if x.get('word') == word][0]['hits']]
        return (before, after)


@test("dictionary: units: the written entry stays first")
def _(t):
    me = SpokenReading(t)
    before, after = me.order('خون از زخم جاری شد', 'خون')
    t.eq(before[0], 'خون', "look_up's own order: the written entry first")
    t.eq(after, before, "B leaves it: blood, not the units' خواندن")


@test("dictionary: units: a spoken reading stays first")
def _(t):
    me = SpokenReading(t)
    look = Look()
    before, after = me.order('اون خونه خیلی بزرگه', 'خونه')
    look.eq(before[0], 'خانه')
    t.eq(after, before, 'خونه read as خانه, first')
    look.said(t, "a spoken reading stays first")


@test("dictionary: units: the dictionary s own colloquial page")
def _(t):
    me = SpokenReading(t)
    look = Look()
    before, after = me.order('اینجوری نمیشه', 'اینجوری')
    look.eq(before[0], 'این\u200cطور')
    t.eq(after, before, 'its formal entry first')
    look.said(t, "the dictionary s own colloquial page")


class Doors:

    def __init__(self, t):
        self.t = t
        back(glossunits, lookup, lookupunits)
        t.door()
        self.look = Look()
        self.door = t.door()
        root = self.door.tree / 'root'
        shutil.copytree(os.path.join(FIX, 'books', 'italian', 'mini-it'), root / 'books' / 'italian' / 'mini-it', ignore=shutil.ignore_patterns('reader'))
        shutil.copytree(os.path.join(FIX, 'videos', 'italian', 'kL9mN1oP3qR'), root / 'youtube' / 'videos' / 'italian' / 'kL9mN1oP3qR')
        self.reader, self.vid = '/books/italian/mini-it/reader/', 'kL9mN1oP3qR'
        _dicts(str(t.tmp))
        lookup.DICT_DIR = str(t.tmp)

    def post(self, path, body):
        r = self.door.post(path, body)
        self.look.eq(r.status, 200)
        return r.json

    def doors(self, text, sentence):
        return {'book': self.post(self.reader + '__lookup', {'text': text, 'sentence': sentence}), 'video': self.post('/youtube/api/lookup', {'video': self.vid, 'text': text, 'sentence': sentence}), 'words': self.post('/words/api/dict', {'code': 'it', 'gloss': 'en', 'text': text, 'sentence': sentence})}


@test("dictionary: units: a long sentence has its last word at every door")
def _(t):
    me = Doors(t)
    look = me.look
    for door, j in me.doors(LONG, LONG).items():
        if door == 'words':
            continue
        look.has('zucca', [w['word'].rstrip('.') for w in j['words']])
    j = me.post('/words/api/dict', {'code': 'it', 'gloss': 'en', 'text': 'zucca', 'sentence': LONG})
    look.eq([w['word'] for w in j['words']], ['zucca'])
    look.said(t, "a long sentence has its last word at every door")


@test("dictionary: units: the reflexive verb at every door")
def _(t):
    me = Doors(t)
    look = me.look
    for door, j in me.doors('drogano', DROGANO).items():
        row = next((w for w in j['words'] if w['word'] == 'drogano'))
        look.eq([c['head'] for c in row.get('compounds') or []][:1], ['drogarsi'])
        look.eq(row['hits'][0]['headword'], 'drogare')
    look.said(t, "the reflexive verb at every door")
