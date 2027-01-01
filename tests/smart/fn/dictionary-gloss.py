# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door glosses through the pages lane's sentence store (a0.8.7, docs/texts.md, docs/dictionary.md
"Glossing"): an entry's texts are split into sentences by texts.split and handed to texts.gloss_sentences under the
source "dictionary:<entry id>"; the store cuts them (texts.chunks) and stamps each record with what made it; the door
cuts nothing and keeps no gloss of its own, and reads back texts.sentence.  The page says what made a gloss (the
dictionary alone, where no translator was installed) and offers Gloss again where this install could do better.  A
device, where the store cannot gloss, sends the pages lane's gloss job (surface "sentences").  The store's task is
replaced by a recorder that writes records as the store would."""
from unittest import mock
import os
import re

import dictdoor
import dictdoor_harness
import draft
from fn import test
import glossreview
import lookup
import scene
import texts

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


class GlossThroughTheStore:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, draft, lookup, texts)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')
        texts.STORE = os.path.join(self.tmp, 'texts')
        self.e = dictdoor._owndict().entries('fa', 'دست')[0]
        self.handed = []
        self.levels = ['dictionary']
        self.doubt = False

    def store(self, code, gloss, sentences, source, variety=None, again=False):
        """What texts.gloss_sentences does, without the engine: a record per sentence, stamped."""
        self.handed.append((code, gloss, list(sentences), source))
        self.again = again
        c = texts.code_of(code, variety)
        for x in sentences:
            rec = {'chunks': [dict({'fa': x, 'en': '<%s>' % x}, **{'doubt': {'joint': 'whole'}} if self.doubt else {})], 'by': 'parseh', 'made': {'levels': list(self.levels), 'line': 'L', 'sources': 'S1'}}
            if 'translator' in self.levels:
                rec['translation'] = {'text': 'T:' + x, 'by': 'fake'}
            texts.keep_sentence(c, gloss, x, rec, source)
        return 'task-1'

    def press(self, now=('dictionary',), stamp='S1', again=False):
        with mock.patch.object(texts, 'gloss_sentences', self.store), mock.patch.object(texts, 'here', lambda c, g, v=None: (sorted(now), stamp, True)), mock.patch.object(draft, '_cut_all', side_effect=AssertionError('the door cut a text itself')):
            got = dictdoor.gloss('fa', self.e['id'], 'en', again=again)
            entry = dictdoor.entry('fa', self.e['id'], 'en')
        return (got, entry)


@test("dictionary: gloss: the door hands the store its sentences and cuts nothing")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    t.eq(bool(hasattr(dictdoor, '_book_cut') or hasattr(dictdoor, 'CUT_WAY')), False, "the door's own cutting")
    got, entry = me.press()
    look.eq(got['task'], 'task-1')
    (code, gloss, sentences, source), = me.handed
    look.eq((code, gloss, source), ('fa', 'en', 'dictionary:' + me.e['id']))
    want = [x for s in dictdoor._sentences(me.e) for para in texts.split(s['text'], s['lang']) for x in para]
    t.eq(sentences, want, "not the entry's texts split by texts.split")
    for s in dictdoor._sentences(me.e):
        g = entry['kept']['gloss'][s['hash']]
        t.eq([c['fa'] for c in g['chunks']], [x for para in texts.split(s['text'], s['lang']) for x in para], "the store's chunks not read")
    ix = texts._index('fa', 'en')
    t.ok('dictionary:' + me.e['id'] in ix['sources'], 'the entry does not name its sentences')
    look.said(t, "the door hands the store its sentences and cuts nothing")


@test("dictionary: gloss: made with the dictionary alone is said")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossing
    with mock.patch.object(glossing, 'line_for', lambda c, g: {'joint': False, 'similar': False}):
        _, entry = me.press()
    g = next(iter(entry['kept']['gloss'].values()))
    t.ok(g['alone'], 'a gloss made with no translator not marked')
    look.eq(g['better'], [])
    look.eq(entry['kept']['translation'], {})
    look.said(t, "made with the dictionary alone is said")


@test("dictionary: gloss: a record made without the measured line is never shown as the full gloss")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossing
    me.levels = ['dictionary', 'translator']
    me.press(now=('dictionary', 'translator'))
    for joint in (False, True):
        with mock.patch.object(texts, 'here', lambda c, g, v=None: (['dictionary', 'translator'], 'S1', True)), mock.patch.object(glossing, 'line_for', lambda c, g: {'joint': joint, 'similar': False}):
            g = next(iter(dictdoor.entry('fa', me.e['id'], 'en')['kept']['gloss'].values()))
        look.no(g['alone'])
        t.eq(bool(g['measured']), False, "a gloss made without the two translators' line shown as the full gloss")
        look.eq(any(('the whole sentence now' in w for w in g['better'])), joint)
        look.no(any(('line' in w for w in g['better'])))
    me.doubt = True
    with mock.patch.object(glossing, 'line_for', lambda c, g: {'joint': True, 'similar': False}):
        me.handed = []
        me.press(now=('dictionary', 'translator'), again=True)
    t.ok(me.handed, 'Gloss again did not reach the store')
    with mock.patch.object(texts, 'here', lambda c, g, v=None: (['dictionary', 'translator'], 'S1', True)), mock.patch.object(glossing, 'line_for', lambda c, g: {'joint': True, 'similar': False}):
        g = next(iter(dictdoor.entry('fa', me.e['id'], 'en')['kept']['gloss'].values()))
    look.ok(g['measured'])
    look.eq(g['better'], [])
    look.said(t, "a record made without the measured line is never shown as the full gloss")


@test("dictionary: gloss: the time is said before a press")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossjob
    n = sum((len(dictdoor._parts(s['text'], s['lang'])) for s in dictdoor._sentences(me.e)))
    with mock.patch.object(glossjob, 'pace_kept', lambda sig: None):
        est = dictdoor.gloss_estimate('fa', me.e['id'], 'en')
    look.eq((est['sentences'], est['seconds'], est['ask']), (n, None, True))
    look.has('not timed', est['say'])
    with mock.patch.object(glossjob, 'pace_kept', lambda sig: {'s_per_word': 100.0, 'at': 0}), mock.patch.object(glossjob, 'write_cost', lambda c, g: None):
        est = dictdoor.gloss_estimate('fa', me.e['id'], 'en')
    look.eq(est['seconds'], 100.0 * est['words'])
    look.ok(est['ask'])
    look.has('on this computer', est['say'])
    look.ok(est['say'].startswith('About'))
    with mock.patch.object(glossjob, 'pace_kept', lambda sig: {'s_per_word': 0.01, 'at': 0}), mock.patch.object(glossjob, 'write_cost', lambda c, g: None):
        look.no(dictdoor.gloss_estimate('fa', me.e['id'], 'en')['ask'])
    look.said(t, "the time is said before a press")


@test("dictionary: gloss: the time left never grows from a fast start")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossjob
    ss = ['یک دو'] * 900
    clock = [1000.0]
    with mock.patch.object(dictdoor.time, 'time', lambda: clock[0]), mock.patch.object(glossjob, 'pace_kept', lambda sig: {'s_per_word': 2.0, 'at': 0}):
        said = []
        for it, done in ((0, 0), (60, 145), (120, 160), (180, 177), (240, 194), (300, 211), (360, 228)):
            clock[0] = 1000.0 + it
            said.append(dictdoor._seconds_left('T1', done, 900, ss, 'sig'))
    look.eq(said[0], 4.0 * 900)
    look.eq(said[1], 4.0 * (900 - 145))
    later = said[2:]
    look.ok(all((b <= a for a, b in zip(later, later[1:]))))
    look.ok(later[-1] > 3.0 * (900 - 228))
    clock[0] = 2000.0
    with mock.patch.object(dictdoor.time, 'time', lambda: clock[0]), mock.patch.object(glossjob, 'pace_kept', lambda sig: {'s_per_word': 0.5, 'at': 0}):
        for it, done in ((0, 0), (120, 12), (240, 24)):
            clock[0] = 2000.0 + it
            last = dictdoor._seconds_left('T2', done, 100, ss, 'sig')
    look.eq(last, 10.0 * 76)
    look.said(t, "the time left never grows from a fast start")


@test("dictionary: gloss: the time said in two lines")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossjob
    with mock.patch.object(dictdoor, '_already', lambda *a: 461), mock.patch.object(glossjob, 'pace_kept', lambda sig: {'s_per_word': 100.0, 'at': 0}), mock.patch.object(glossjob, 'write_cost', lambda c, g: None):
        est = dictdoor.gloss_estimate('fa', me.e['id'], 'en')
    n = est['sentences']
    look.ok(re.search('^About .+ for %d sentences on this computer\\. 461 are already glossed and not counted\\.$' % n, est['say']))
    look.lacks('(', est['say'])
    look.eq(est['say_more'], 'Reckoned from the last gloss, with what is installed.')
    look.said(t, "the time said in two lines")


@test("dictionary: gloss: a press says what it leaves already glossed")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    me.press()
    texts_ = dictdoor._sentences(me.e)
    n = sum((len(dictdoor._parts(s['text'], s['lang'])) for s in texts_))
    est = dictdoor.gloss_estimate('fa', me.e['id'], 'en')
    look.eq((est['sentences'], est['already']), (0, n))
    look.said(t, "a press says what it leaves already glossed")


@test("dictionary: gloss: glossed again with the same translators is quick and leaves no pace")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossjob
    import tasks
    sig = dictdoor._sig('fa', 'en')
    ss = [x for s_ in dictdoor._sentences(me.e) for x in dictdoor._parts(s_['text'], s_['lang'])]
    recs = {x: {'chunks': [{'fa': x, 'en': 'e'}], 'by': 'parseh', 'made': {'line': sig, 'levels': ['dictionary']}} for x in ss[:2]}
    with mock.patch.object(texts, 'sentence', lambda c, g, x: recs.get(x)):
        fresh, same = dictdoor._fresh('fa', 'en', ss)
    look.eq((len(fresh), same), (len(ss) - 2, 2))
    kept = {}
    dictdoor._press_kept('T7', 0)
    rec = {'id': 'T7', 'state': 'done', 'at': 1000.0, 'ended': 1054.0, 'done': 263, 'total': 263, 'code': 'fa', 'gloss': 'en', 'resume': {'kind': 'textgloss', 'sentences': ['یک دو'] * 263}}
    with mock.patch.object(tasks, 'find', lambda **f: [rec]), mock.patch.object(glossjob, 'pace_kept', lambda s_: kept.get(s_)), mock.patch.object(glossjob, '_pace_keep', lambda s_, r: kept.__setitem__(s_, r)):
        dictdoor._pace_from_presses('fa', 'en')
        look.eq(kept, {})
        with mock.patch.object(tasks, 'get', lambda tid: dict(rec)), mock.patch.object(glossjob, '_pace_keep', lambda s_, r: kept.__setitem__('by the page', r)):
            dictdoor.glossed('fa', me.e['id'], 'en', 'T7')
        look.eq(kept, {})
        dictdoor._press_kept('T7', 100)
        dictdoor._pace_from_presses('fa', 'en')
        look.eq(kept[sig]['s_per_word'], 54.0 / 100)
    look.said(t, "glossed again with the same translators is quick and leaves no pace")


@test("dictionary: gloss: a press on a computer glosses every text of its language")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    with mock.patch.object(dictdoor, 'GLOSS_MAX', 1):
        got, _ = me.press()
    look.eq(got['left'], 0)
    look.eq(len(me.handed[0][2]), sum((len(dictdoor._parts(s['text'], s['lang'])) for s in dictdoor._sentences(me.e))))
    look.said(t, "a press on a computer glosses every text of its language")


@test("dictionary: gloss: a press no page watched still times the next")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossjob
    import tasks
    kept = {}
    rec = {'id': 'T1', 'state': 'done', 'at': 1000.0, 'ended': 1100.0, 'done': 4, 'total': 4, 'code': 'fa', 'gloss': 'en', 'resume': {'kind': 'textgloss', 'sentences': ['یک دو', 'سه چهار', 'پنج', 'شش']}}
    with mock.patch.object(tasks, 'find', lambda **f: [rec]), mock.patch.object(glossjob, 'pace_kept', lambda sig: kept.get(sig)), mock.patch.object(glossjob, '_pace_keep', lambda sig, r: kept.__setitem__(sig, r)):
        dictdoor._pace_from_presses('fa', 'en')
        look.eq(list(kept.values()), [{'s_per_word': 100.0 / 6, 'at': 1100.0}])
        kept.clear()
        dictdoor._pace_from_presses('fa', 'en')
        rec.update(state='stopped', done=2)
        kept.clear()
        dictdoor._pace_from_presses('fa', 'en')
        look.eq(list(kept.values())[0]['s_per_word'], 100.0 / 3)
    look.said(t, "a press no page watched still times the next")


@test("dictionary: gloss: one press at a time")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import tasks
    ss = [x for s in dictdoor._sentences(me.e) for x in dictdoor._parts(s['text'], s['lang'])]
    mine = {'source': 'dictionary:' + me.e['id'], 'gloss': 'en', 'sentences': ss[:1]}
    live = [{'id': 'T9', 'state': 'running', 'resume': mine}]
    with mock.patch.object(tasks, 'live', lambda: live):
        got, _ = me.press()
    look.eq((got['task'], me.handed), ('T9', []))
    for other in (dict(mine, sentences=['یک جملهٔ دیگر.']), dict(mine, sentences=ss[:1] + ['یک جملهٔ دیگر.']), dict(mine, gloss='it'), dict(mine, sentences=[])):
        with mock.patch.object(tasks, 'live', lambda: [dict(live[0], resume=other)]):
            look.eq(dictdoor._running(me.e, 'fa', me.e['id'], 'en'), None)
    with mock.patch.object(tasks, 'live', lambda: [dict(live[0], resume=dict(mine, sentences=['یک جملهٔ دیگر.']))]):
        got, _ = me.press()
    look.eq(got['task'], 'task-1')
    look.said(t, "one press at a time")


@test("dictionary: gloss: stop and the pace a press keeps")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import glossjob
    import tasks
    src = 'dictionary:' + me.e['id']
    rec = {'id': 'T1', 'state': 'running', 'done': 3, 'total': 9, 'at': 1000.0, 'line': 'Glossing', 'code': 'fa', 'gloss': 'en', 'resume': {'kind': 'textgloss', 'source': src, 'code': 'fa', 'gloss': 'en', 'sentences': ['یک دو', 'سه چهار پنج']}}
    with mock.patch.object(tasks, 'get', lambda tid: dict(rec) if tid == 'T1' else None), mock.patch.object(tasks, 'stop', lambda tid: dict(rec, state='stopped')) as _st, mock.patch.object(dictdoor, '_sentences_of', lambda e, c: {'یک دو', 'سه چهار پنج'}), mock.patch.object(dictdoor.time, 'time', lambda: 1030.0):
        g = dictdoor.glossed('fa', me.e['id'], 'en', 'T1')
        look.eq((g['done'], g['total'], g['left_say']), (3, 9, 'about a minute'))
        look.eq(dictdoor.gloss_stop('fa', me.e['id'], 'T1')['state'], 'stopped')
        look.refused(dictdoor.DoorError, dictdoor.gloss_stop, 'fa', 'fa.wiktionary:999999', 'T1')
    kept = []
    done = dict(rec, state='done', done=9, total=9, ended=1050.0)
    with mock.patch.object(tasks, 'get', lambda tid: dict(done)), mock.patch.object(tasks, 'find', lambda **f: [dict(done)]), mock.patch.object(glossjob, 'pace_kept', lambda sig: kept[-1][1] if kept else None), mock.patch.object(glossjob, '_pace_keep', lambda sig, r: kept.append((sig, r))):
        dictdoor.glossed('fa', me.e['id'], 'en', 'T1')
        dictdoor.glossed('fa', me.e['id'], 'en', 'T1')
    look.eq(len(kept), 1)
    look.eq(kept[0][1]['s_per_word'], 50.0 / 5)
    look.said(t, "stop and the pace a press keeps")


@test("dictionary: gloss: a device never says it could gloss better")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    import texts
    from unittest import mock
    import appmode
    rec = {'chunks': [{'fa': 'x', 'en': 'y'}], 'by': 'parseh', 'made': {'levels': ['dictionary'], 'sources': "the computer's"}}
    now = (['dictionary'], "the device's", True)
    look.eq(texts.better('fa', 'en', rec, None, now), ['the dictionaries changed'])
    with mock.patch.object(appmode, 'on', lambda: True):
        look.eq(texts.better('fa', 'en', rec, None, now), [])
    look.said(t, "a device never says it could gloss better")


@test("dictionary: gloss: gloss again offered where this install does better and done by the store")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    me.press()
    with mock.patch.object(texts, 'here', lambda c, g, v=None: (['dictionary', 'translator'], 'S2', True)):
        entry = dictdoor.entry('fa', me.e['id'], 'en')
    g = next(iter(entry['kept']['gloss'].values()))
    look.has('the dictionaries changed', g['better'])
    look.ok(any(('installed since it was glossed' in w for w in g['better'])))
    me.handed = []
    me.levels = ['dictionary', 'translator']
    me.press(now=('dictionary', 'translator'), stamp='S2', again=True)
    t.ok(me.handed and me.again is True, 'Gloss again did not reach the store with again')
    look.eq(len(me.handed[0][2]), sum((len(dictdoor._parts(s['text'], s['lang'])) for s in dictdoor._sentences(me.e))))
    look.said(t, "gloss again offered where this install does better and done by the store")


@test("dictionary: gloss: each text is split by the abbreviations of its own language")
def _(t):
    me = GlossThroughTheStore(t)
    # «Hz.» is an abbreviation in Turkish alone: an Italian sentence ends at it, and with no language none does
    said, defined = ['La rete è a 50 Hz.', 'Poi basta.'], ['Burada Hz. Ali var.', 'Son.']
    e = {'id': 'it.own.x:1', 'headword': 'rete', 'lang': 'it', 'source': 'it.own.x', 'explained_in': 'tr',
         'senses': [{'n': 1, 'definition': ' '.join(defined), 'cited': [{'text': ' '.join(said)}]}]}
    one, two = dictdoor._sentences(e)
    t.eq((one['lang'], two['lang']), ('tr', 'it'), "the texts' languages")
    with mock.patch.object(dictdoor, 'any_entry', lambda code, eid: e), \
            mock.patch.object(texts, 'here', lambda c, g, v=None: (['dictionary'], 'S1', True)):
        t.eq(dictdoor._gloss_todo(e, 'it', 'en')[1], said, "the sentences a press hands to the store")
        t.eq(glossreview.entry_sentences('it/en/' + e['id']), said, "the sentences a review reads")
        t.eq(dictdoor._sentences_of(e, 'it'), set(said + defined + ['Burada Hz.', 'Ali var.']),
             "the sentences a running task is known by: today's, and a0.8.10's")
        for lang, ss in (('it', said), ('tr', defined)):
            me.store(lang, 'en', ss, 'dictionary:' + e['id'])
        kept = dictdoor.store_gloss('it', 'en', e)[0]
        t.eq({h: [c['fa'] for c in g['chunks']] for h, g in kept.items()}, {one['hash']: defined, two['hash']: said},
             "the glosses read back from the store")
        t.eq(dictdoor._already(e, 'it', 'en', None, False, False, 'it'), 2, "the sentences counted as glossed already")


@test("dictionary: gloss: a text glossed when its sentences were cut otherwise is still shown glossed")
def _(t):
    me = GlossThroughTheStore(t)
    # a0.8.10 ended a sentence at «z.B.»; the last sentence is the same in both splits
    text = 'Er mag Städte, z.B. Berlin. Er lacht.'
    before, today = ['Er mag Städte, z.B.', 'Berlin.', 'Er lacht.'], ['Er mag Städte, z.B. Berlin.', 'Er lacht.']
    e = {'id': 'de.own.x:1', 'headword': 'Stadt', 'lang': 'de', 'source': 'de.own.x', 'explained_in': 'de',
         'senses': [{'n': 1, 'definition': text}]}
    h = dictdoor._sentences(e)[0]['hash']
    source = 'dictionary:' + e['id']
    shown = lambda: [c['fa'] for c in dictdoor.store_gloss('de', 'en', e)[0][h]['chunks']]
    better = lambda: dictdoor.store_gloss('de', 'en', e)[0][h]['better']
    todo = lambda again: dictdoor._gloss_todo(e, 'de', 'en', again=again)[1]
    files = lambda: {p: p.read_bytes() for p in (t.tmp / 'texts').rglob('*') if p.is_file()}
    with mock.patch.object(dictdoor, 'any_entry', lambda code, eid: e), \
            mock.patch.object(texts, 'here', lambda c, g, v=None: (['dictionary'], 'S1', True)):
        me.store('de', 'en', before[:2], source)
        t.eq((dictdoor.store_gloss('de', 'en', e)[0], todo(False)), ({}, today), "a part of the old split alone is no gloss")
        me.store('de', 'en', before[2:], source)
        was = files()
        t.eq((shown(), better()), (before, [texts.RECUT]), "the gloss kept, whole, and why Gloss again would do better")
        t.eq((todo(False), todo(True)), ([], today), "what Gloss and Gloss again hand to the store")
        t.eq(dictdoor._already(e, 'de', 'en', None, False, False, 'de'), 3, "the sentences counted as glossed already")
        t.eq(glossreview.entry_sentences('de/en/' + e['id']), before, "the sentences a review reads")
        t.eq(dictdoor._sentences_of(e, 'de'), set(before + today), "the sentences a running task is known by")
        t.eq(files(), was, "looking writes nothing")
        with mock.patch.object(dictdoor, 'on_device', lambda: True):
            t.eq(better(), [], "a device never offers Gloss again")

        fix = lambda x: texts.keep_sentence('de', 'en', x, {'chunks': [{'fa': x, 'en': 'mine'}], 'by': 'person'}, source)
        fix(before[2])
        t.eq((shown(), todo(True)), (before, today), "a correction both splits have holds nothing")
        fix(before[0])
        t.eq((shown(), better(), todo(True)), (before, [], []), "a correction only the old split has keeps the text as it is")
        with mock.patch.object(texts, 'here', lambda c, g, v=None: (['dictionary'], 'S2', True)):
            t.eq(todo(True), before, "its other sentences, where a dictionary changed, are glossed again as they are cut")
        os.remove(os.path.join(texts._pair_dir('de', 'en'), texts.sentence_hash('de', 'en', before[0]) + '.json'))
        me.store('de', 'en', before[:1] + today[:1], source)
        t.eq((shown(), better()), (today, []), "glossed again: today's split")
        t.eq(dictdoor.store_gloss('de', 'en', e)[0][h]['chunks'][1]['en'], 'mine', "the correction both splits have")


@test("dictionary: gloss: the translation above its chunks comes from the store")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    me.levels = ['dictionary', 'translator']
    with mock.patch.object(dictdoor, '_translator_name', lambda pid: 'Fake translator'):
        _, entry = me.press(now=('dictionary', 'translator'))
    s = dictdoor._sentences(me.e)[0]
    it = entry['kept']['translation'][s['hash']]
    look.eq(it['by'], {'id': 'fake', 'name': 'Fake translator'})
    look.eq(it['text'], ' '.join(('T:' + x for para in texts.split(s['text'], s['lang']) for x in para)))
    g = entry['kept']['gloss'][s['hash']]
    look.no(g['alone'])
    look.said(t, "the translation above its chunks comes from the store")


@test("dictionary: gloss: the page follows a gloss through the door")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    from urllib.parse import quote
    d = t.door()
    got = d.get('/dictionary/api/glossed?lang=fa&id=%s&to=en&task=t' % quote(me.e['id'])).json
    look.eq((got['ok'], got['gloss']), (True, {}))
    look.ok(d.get('/dictionary/api/langs').json['ok'])
    look.said(t, "the page follows a gloss through the door")


@test("dictionary: gloss: a computer that cannot gloss the pair sends the gloss job")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    def cannot(*a, **k):
        raise ValueError('Parseh cannot gloss this pair on this computer')
    with mock.patch.object(texts, 'gloss_sentences', cannot):
        got = dictdoor.gloss('fa', me.e['id'], 'en', None, h=object(), body={})
    look.eq(got[0], 'lend')
    look.has('cannot gloss', got[2])
    look.said(t, "a computer that cannot gloss the pair sends the gloss job")


@test("dictionary: gloss: a device never glosses itself it sends the gloss job")
def _(t):
    me = GlossThroughTheStore(t)
    look = Look()
    def here(*a, **k):
        raise AssertionError("the device ran Parseh's engine")
    with mock.patch.object(texts, 'gloss_sentences', here), mock.patch.object(dictdoor, 'on_device', lambda: True):
        got = dictdoor.gloss('fa', me.e['id'], 'en', None, h=object(), body={})
    kind, args, why = got
    look.eq(kind, 'lend')
    look.lacks('again', args)
    look.eq(args['surface'], 'sentences')
    look.eq(args['source'], 'dictionary:' + me.e['id'])
    look.eq((args['code'], args['gloss']), ('fa', 'en'))
    look.ok(args['sentences'])
    look.has('computer', why)
    look.said(t, "a device never glosses itself it sends the gloss job")
