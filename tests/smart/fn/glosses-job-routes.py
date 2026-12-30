# SPDX-License-Identifier: GPL-3.0-or-later
"""The doors of "Parseh itself" (serve.py; lib/glossjob.py; docs/glossing.md "I. The pages").

The real serve.main over a temporary tree (tests/glossjob_harness.py, --fake: a stand-in seam, so no dictionary need
be installed), asked as the pages ask it: a book's <reader>/__glossjob/state | start | act, a video's
/youtube/api/glossjob/state | start | act, /__glossjob/installed for a page that offers it before a book or a video
exists; the LLM's door writing glossing.json with "by": "llm"; and a device, which runs none of it, refusing it.
"""
from pathlib import Path
from unittest import mock
import json
import os
import sys
import tempfile

import annwrite
import door
from fn import test
import scene
import types
import texwrite as X

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


ROOT = door.ROOT


GLOSS = ("kana", "tr", "voc", "en")


class Doors:

    def __init__(self, t):
        self.t = t
        back(X, annwrite)
        pages = scene.LOADED['glosses-pages']
        self.t, tree = t, t.shelf("glosses-pages")
        there = types.SimpleNamespace(tree=tree, note=lambda *_a: None)
        there.door = lambda app=False: setattr(self, 'door', t.door(app=app))
        pages.ready(there)
        self.reader = pages.READER
        self.made = {'book': pages.READER.replace('/reader/', ''), 'book_dir': str(tree / 'root/books/persian/mini-fa'),
                     'video': 'fA6bK2mQ8sT', 'video_dir': str(tree / 'root/youtube/videos/persian/fA6bK2mQ8sT')}
        self.recs = X.read_chunks(os.path.join(self.made['book_dir'], 'ch1.tex'))

    def ask(self, path, body=None, method=None):
        r = self.door.ask(method or ('GET' if body is None else 'POST'), path, body)
        return r.status, r.json if r.text.strip() else {}

    def until(self, path, body, states=('done', 'stopped', 'failed')):
        for _ in range(600):
            _st, j = self.ask(path, body)
            if (j.get('job') or {}).get('state') in states:
                return j
            self.t.clock.move(1)
        raise AssertionError('the job did not end: %r' % j)


@test("glosses: a job's routes: 0 how long before it starts")
def _(t):
    me = Doors(t)
    look = Look()
    last = len(me.recs) - 1
    st, j = me.ask(me.reader + '__glossjob/estimate', {'first': 0, 'last': last})
    look.eq(st, 200)
    look.ok(j['sentences'] > 0)
    look.ok(j['seconds'] > 0)
    look.has(j['basis'], ('measured', 'earlier'))
    look.has('on this computer', j['say'])
    st, j2 = me.ask(me.reader + '__glossjob/state', {})
    t.eq(j2['job'], None, 'an estimate starts no job')
    recs = X.read_chunks(os.path.join(me.made['book_dir'], 'ch1.tex'))
    t.eq(bool(any((r['en'] for r in recs if r['macro'] != 'chp'))), False, 'and writes nothing')
    st, j = me.ask(me.reader + '__glossjob/estimate', {'first': 'x', 'last': 2})
    look.eq(st, 400)
    look.said(t, "0 how long before it starts")


@test("glosses: a job's routes: 1 installed for a page before a book")
def _(t):
    me = Doors(t)
    look = Look()
    st, j = me.ask('/__glossjob/installed?lang=fa&gloss=en')
    look.eq(st, 200)
    look.ok(j['installed']['can'])
    look.has('dictionaries', j['installed']['say'])
    more = {m['href']: m for m in j['installed']['more']}
    look.has('/settings/sentence-model/', more)
    look.has('/settings/reading-help/', more)
    look.ok(all((isinstance(m['lack'], list) for m in more.values())))
    st, _j = me.ask('/__glossjob/installed', {})
    look.eq(st, 405)
    look.said(t, "1 installed for a page before a book")


@test("glosses: a job's routes: 2 a book glossed by parseh with stop and go on")
def _(t):
    me = Doors(t)
    look = Look()
    st, j = me.ask(me.reader + '__glossjob/state', {})
    look.eq(st, 200)
    look.ok(j['installed']['can'])
    look.eq(j['job'], None)
    last = len(me.recs) - 1
    st, j = me.ask(me.reader + '__glossjob/start', {'first': 0, 'last': last})
    look.eq(st, 200)
    tid = j['task']
    st, j2 = me.ask(me.reader + '__glossjob/start', {'first': 0, 'last': last})
    look.eq(st, 400)
    st, j = me.ask(me.reader + '__glossjob/act', {'task': tid, 'do': 'stop'})
    look.eq(st, 200)
    j = me.until(me.reader + '__glossjob/state', {})
    look.has(j['job']['state'], ('stopped', 'done'))
    if j['job']['state'] == 'stopped':
        look.eq(j['job']['offers'], ['go-on', 'close'])
        st, j = me.ask(me.reader + '__glossjob/act', {'task': tid, 'do': 'go-on'})
        look.eq(st, 200)
        j = me.until(me.reader + '__glossjob/state', {})
    look.eq(j['job']['state'], 'done')
    look.ok(j['job']['landed']['filled'] > 0)
    recs = X.read_chunks(os.path.join(me.made['book_dir'], 'ch1.tex'))
    t.eq([r['fa'] for r in recs if r['macro'] != 'chp' and not r['en']], [], 'every chunk glossed')
    rec = json.loads(Path(me.made['book_dir'], 'glossing.json').read_text(encoding='utf-8'))
    look.eq(rec['chapters']['ch1']['by'], 'parseh')
    html = (Path(me.made['book_dir']) / 'reader' / 'index.html').read_text(encoding='utf-8')
    look.has(recs[1]['en'], html)
    st, j = me.ask(me.reader + '__glossjob/start', {'first': 'x', 'last': 2})
    look.eq(st, 400)
    st, j = me.ask(me.reader + '__glossjob/act', {'task': '0' * 16, 'do': 'stop'})
    look.eq(st, 404)
    st, j = me.ask(me.reader + '__glossjob/start', {'first': 0, 'last': 2, 'regloss': 'yes'})
    look.eq(st, 400)
    look.said(t, "2 a book glossed by parseh with stop and go on")


@test("glosses: a job's routes: 3 a video")
def _(t):
    me = Doors(t)
    look = Look()
    vid = me.made['video']
    st, j = me.ask('/youtube/api/glossjob/state', {'video': vid})
    look.eq(st, 200)
    look.eq(j['job'], None)
    st, j = me.ask('/youtube/api/glossjob/start', {'video': vid, 'from': 5, 'to': 5, 'regloss': True})
    look.eq(st, 200)
    j = me.until('/youtube/api/glossjob/state', {'video': vid})
    look.eq(j['job']['state'], 'stopped')
    look.eq(j['job']['offer'], 'confirm')
    st, j = me.ask('/youtube/api/glossjob/act', {'video': vid, 'task': j['job']['id'], 'do': 'confirm'})
    look.eq(st, 200)
    j = me.until('/youtube/api/glossjob/state', {'video': vid})
    look.eq(j['job']['state'], 'done')
    look.ok(j['job']['landed']['replaced'] > 0)
    look.ok(j['job']['segments'])
    st, j = me.ask('/youtube/api/glossjob/state', {'video': 'nope'})
    look.eq(st, 404)
    look.said(t, "3 a video")


@test("glosses: a job's routes: 4 the llm door records its way")
def _(t):
    me = Doors(t)
    look = Look()
    p = os.path.join(me.made['book_dir'], 'ch1.tex')
    recs = X.read_chunks(p)
    n = next((k for k, r in enumerate(recs) if r['macro'] != 'chp'))
    st, j = me.ask(me.reader + '__region/prompt', {'first': n, 'last': n, 'regloss': True})
    look.eq(st, 200)
    import glossregion
    import glossland
    units = glossland.region('book', me.made['book_dir'], n, n, 'regloss')
    ans = {'sentences': [dict(u['address'], chunks=[{'fa': c['fa'], 'tr': 'llm-tr', 'en': 'llm-en'} for c in u['chunks']]) for u in units]}
    st, j = me.ask(me.reader + '__region/apply', {'first': n, 'last': n, 'regloss': True, 'confirm': True, 'answer': json.dumps(ans, ensure_ascii=False)})
    look.eq(st, 200)
    look.ok(j['wrote'])
    rec = json.loads(Path(me.made['book_dir'], 'glossing.json').read_text(encoding='utf-8'))
    look.eq(rec['chapters']['ch1']['by'], 'llm')
    look.lacks('%s#0' % units[0]['key'], rec.get('chunks', {}))
    look.ok(glossregion)
    look.said(t, "4 the llm door records its way")


@test("glosses: a job's routes: 5 whole asks for all of it")
def _(t):
    me = Doors(t)
    look = Look()
    vid = me.made['video']
    segs = annwrite.read(me.made['video_dir'])['segments']
    st, j = me.ask('/youtube/api/glossjob/start', {'video': vid, 'whole': True})
    look.eq(st, 200)
    j = me.until('/youtube/api/glossjob/state', {'video': vid})
    look.eq((j['job']['first'], j['job']['last']), (0, len(segs) - 1))
    me.ask('/youtube/api/glossjob/act', {'video': vid, 'task': j['job']['id'], 'do': 'close'})
    st, j = me.ask(me.reader + '__glossjob/start', {'whole': True})
    look.eq(st, 200)
    j = me.until(me.reader + '__glossjob/state', {})
    look.eq((j['job']['first'], j['job']['last']), (0, len(me.recs) - 1))
    look.said(t, "5 whole asks for all of it")


@test("glosses: a job's routes: 6 after asks for what was added")
def _(t):
    me = Doors(t)
    look = Look()
    st, j = me.ask(me.reader + '__glossjob/state', {})
    look.eq(j['whole'], [0, len(me.recs) - 1])
    old = j['whole'][1]
    st, j = me.ask(me.made['book'] + '/__append', {'text': 'من کتاب را خواندم. او به خانه رفت.', 'how': 'sentence', 'chapter': 'new'})
    look.eq(st, 200)
    st, j = me.ask(me.reader + '__glossjob/state', {})
    new = j['whole'][1]
    look.ok(new > old)
    st, j = me.ask(me.reader + '__glossjob/start', {'after': old})
    look.eq(st, 200)
    j = me.until(me.reader + '__glossjob/state', {})
    look.eq((j['job']['first'], j['job']['last']), (old + 1, new))
    look.eq(j['job']['state'], 'done')
    look.ok(j['job']['landed']['filled'] > 0)
    st, j = me.ask(me.reader + '__glossjob/start', {'after': new})
    look.eq(st, 400)
    look.said(t, "6 after asks for what was added")


@test("glosses: a job's routes: 7 parseh chooses for the panel")
def _(t):
    me = Doors(t)
    look = Look()
    recs = X.read_chunks(os.path.join(me.made['book_dir'], 'ch1.tex'))
    n = next((k for k, r in enumerate(recs) if r['macro'] != 'chp' and r['fa'].strip()))
    text = recs[n]['fa']
    st, j = me.ask(me.reader + '__choose', {'text': text, 'sentence': 'و ' + text + ' .', 'at': 2})
    look.eq(st, 200)
    look.ok(j['choices'])
    first = j['choices'][0]
    look.eq(first['span'][0], 0)
    for k in ('written', 'unit', 'equivalent', 'how', 'definition', 'alts', 'voc'):
        look.has(k, first)
    look.ok(first['voc'].startswith('\\dw{'))
    st, j = me.ask(me.reader + '__choose', {'sentence': 'x'})
    look.eq(st, 400)
    segs = annwrite.read(me.made['video_dir'])['segments']
    fa = next((c['fa'] for sg in segs for c in sg.get('chunks') or [] if c.get('fa', '').strip()))
    st, j = me.ask('/youtube/api/choose', {'video': me.made['video'], 'text': fa, 'sentence': fa})
    look.eq(st, 200)
    look.ok(j['choices'])
    look.no(j['choices'][0]['voc'].startswith('\\'))
    st, j = me.ask('/youtube/api/choose', {'video': 'nope', 'text': fa})
    look.eq(st, 404)
    look.said(t, "7 parseh chooses for the panel")


@test("glosses: a job's routes: 8 the quiet mark on a book and a video")
def _(t):
    me = Doors(t)
    look = Look()
    st, j = me.ask(me.reader + '__glossdoubt', {})
    look.eq((st, j.get('ok'), j.get('chunks')), (200, True, {}))
    import glossland
    import glossjob
    book = me.made['book_dir']
    first, last = glossjob.whole('book', book)
    _ctx, units = glossland._units('book', book, first, last)
    u, c = next(((u, c) for u in units for c in u['chunks'] if c['fa'].strip()))
    rec = glossjob.read_record(book)
    rec.setdefault('chunks', {})['%s#%s' % (u['key'], c['j'])] = {'fa': c['fa'], 'en': c['vals'].get('en', ''), 'words': [], 'evidence': {'en': {'from': 'span', 'doubt': {'dv': 1, 'joint': 'whole', 'spoke': 'share', 'share': {'strength': 0.9, 'unexpressed': True}}}}}
    glossjob._write_record(book, rec)
    st, j = me.ask(me.reader + '__glossdoubt', {})
    look.eq(list(j['chunks']), [str(c['n'])])
    st, j = me.ask('/youtube/api/glossdoubt', {'video': me.made['video']})
    look.eq((st, j['ok']), (200, True))
    st, j = me.ask('/youtube/api/glossdoubt', {'video': 'nope'})
    look.eq(st, 404)
    look.said(t, "8 the quiet mark on a book and a video")


# A device's browser (the mobile layer of a page a computer serves) may have the computer gloss a stretch,
#     Parseh's own way only (the owner, 2026-12-25: "I think you can follow the recommendation, if I later decide
#     it's too strong we can always change this").  ONE switch, glossjob.DEVICE_BROWSER_STRETCH: the state says it to
#     the page, and with it off a start or an act sent from the mobile layer is refused; the computer's own browser is
#     never touched by it.  The open state and the shut one, side by side.


class DeviceBrowser:

    def __init__(self, t):
        self.t = t
        back(X, annwrite)
        t.door()

    def handler(self, body):
        import serve
        said = []
        h = object.__new__(serve.Handler)
        h.send_json = lambda obj, status=200: said.append((status, obj))
        h.query = {}
        return (h, said)

    def answer(self, what, body, on):
        import glossjob
        import syncjobs
        T = scene.LOADED['glosses-region']
        where = os.path.join(T.FIX, 'books', 'persian', 'mini-fa')
        h, said = self.handler(body)
        with mock.patch.object(glossjob, 'DEVICE_BROWSER_STRETCH', on), mock.patch.object(glossjob, 'start', lambda *a, **k: 't' * 16), mock.patch.object(glossjob, 'act', lambda tid, do: (200, {'ok': True})), mock.patch.object(glossjob, 'state', lambda surface, where: None), mock.patch.object(syncjobs, 'can_here', lambda job, args: (True, '')):
            h._glossjob_answer('book', where, what, body, 'first', 'last')
        return said[-1]


@test("glosses: a job's routes: open the state says so and a start from the mobile layer goes")
def _(t):
    me = DeviceBrowser(t)
    look = Look()
    st, j = me.answer('state', {}, True)
    look.eq(st, 200)
    look.ok(j['mobile_stretch'] is True)
    st, j = me.answer('start', {'first': 0, 'last': 1, 'layer': 'mobile'}, True)
    look.eq(st, 200)
    st, j = me.answer('act', {'task': 't' * 16, 'do': 'stop', 'layer': 'mobile'}, True)
    look.eq(st, 200)
    look.said(t, "open the state says so and a start from the mobile layer goes")


@test("glosses: a job's routes: shut the state says so and the mobile layer is refused")
def _(t):
    me = DeviceBrowser(t)
    look = Look()
    st, j = me.answer('state', {}, False)
    look.eq(st, 200)
    look.ok(j['mobile_stretch'] is False)
    for what, body in (('start', {'first': 0, 'last': 1, 'layer': 'mobile'}), ('act', {'task': 't' * 16, 'do': 'stop', 'layer': 'mobile'})):
        st, j = me.answer(what, body, False)
        look.eq(st, 403)
        look.ok(j.get('shut'))
        look.has('computer', j['error'])
    st, j = me.answer('start', {'first': 0, 'last': 1}, False)
    look.eq(st, 200)
    st, j = me.answer('start', {'first': 0, 'last': 1, 'layer': 'browser'}, False)
    look.eq(st, 200)
    look.said(t, "shut the state says so and the mobile layer is refused")


# A device (the app mode) glosses nothing itself: what would run it is refused, the add pages are told nothing
#     is there, and its state and its start are a computer's work, sent (part A: test_gloss_jobs_end_to_end).


@test("glosses: a job's routes: the doors refuse on a device")
def _(t):
    look = Look()
    import appmode
    import serve
    said = []
    h = object.__new__(serve.Handler)
    h.send_json = lambda obj, status=200: said.append((status, obj))
    h.query = {'lang': ['fa']}
    was = appmode.on
    appmode.on = lambda: True
    try:
        h._glossjob_book('act')
        h._glossjob_video('estimate')
        h._glossjob_installed()
        import syncjobs
        from unittest import mock
        with mock.patch.object(syncjobs, 'who_can', return_value=[]), mock.patch.object(syncjobs, 'switches', return_value={'send': True, 'accept': False}):
            h._choose('fa', 'en', None, 'book', {'text': 'کتاب'})
        dz = str(t.tmp)
        pass
        h._glossdoubt('book', dz)
    finally:
        appmode.on = was
    look.eq([s for s, _o in said], [409, 409, 200, 200, 200])
    t.ok(said[4][1]['ok'], 'a device shows the mark')
    t.eq((said[3][1]['choices'], said[3][1]['why']), ([], 'No computer is paired with this device.'), 'the panel keeps its bare look-up')
    look.ok(said[0][1]['device'])
    look.no(said[2][1]['installed']['can'])
    look.ok(said[2][1]['installed']['device'])
    look.said(t, "the doors refuse on a device")


@test("glosses: a job's routes: a device says who glosses and sends the start")
def _(t):
    look = Look()
    import appmode
    import serve
    import syncjobs
    T = scene.LOADED['glosses-region']
    where = os.path.join(T.FIX, 'books', 'persian', 'mini-fa')
    said = []
    h = object.__new__(serve.Handler)
    h.send_json = lambda obj, status=200: said.append((status, obj))
    h.query = {}
    lent = []
    h._lend = lambda kind, args, why, title, unit, body: lent.append((kind, args, why)) or h.send_json({'ok': False, 'jobs': {'kind': kind, 'send': []}}, 409)
    partners = [{'id': 'p1', 'name': 'the study computer', 'reachable': True, 'can': True, 'levels': ['dictionary', 'analyzer']}]
    with mock.patch.object(appmode, 'on', lambda: True), mock.patch.object(syncjobs, 'switches', lambda: {'send': True, 'accept': False}), mock.patch.object(syncjobs, 'who_can', lambda kind, args: partners), mock.patch.object(syncjobs, 'latest_for', lambda kind, unit: None):
        h._glossjob_answer('book', where, 'state', {}, 'first', 'last')
        h._glossjob_answer('book', where, 'start', {'first': 0, 'last': 1, 'layer': 'mobile'}, 'first', 'last')
    st, j = said[0]
    look.eq(st, 200)
    look.ok(j['sends'] and j['mobile_stretch'])
    look.no(j['installed']['can'])
    look.has('the study computer does it (with dictionary, analyzer)', j['installed']['say'])
    look.eq(said[1][0], 409)
    look.eq(lent[0][0], 'gloss')
    look.eq({k: lent[0][1][k] for k in ('surface', 'code', 'first', 'last', 'mode')}, {'surface': 'book', 'code': 'fa', 'first': 0, 'last': 1, 'mode': 'fill'})
    look.said(t, "a device says who glosses and sends the start")
