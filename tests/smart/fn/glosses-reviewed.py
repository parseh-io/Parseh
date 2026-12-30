# SPDX-License-Identifier: GPL-3.0-or-later
"""THE REVIEW OF THE DOUBTFUL PASSAGES BY AN AI ASSISTANT (a0.8.7; lib/glossreview.py, docs/glossing.md "The review by
an AI assistant").

SET-UP: no dictionary, no analyzer, no model installed (dict/ empty: the dictionary lines are mocked where a test is
about them).  On scratch copies of the Persian fixture book and video, glossing.json written in the stored doubt's
form (test_glossdoubt's own records), and a synthetic text on the Texts shelf in a temporary store: the selection,
the folder, the checks of an answer, the write through the parseh-gloss door, the reviewed mark (never offered
again, never overwritten by a re-gloss), the take back, and the "derive": false rule.  Standard library only.
"""
from unittest import mock
import json
import os
import re
import shutil

import dictdoor
import door
from fn import test
import glossing
import glossjob
import glossland
import glosslexicon
import glossreview
import network
import owndict
import scene
import serve
import syncjobs
import tasks
import test_glossdoubt as D
import texts

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


ROOT = str(door.ROOT)


def answers(where_surface, lines):
    surface, where = where_surface
    p = glossreview._answers_path(surface, where)
    with open(p, "w", encoding="utf-8") as f:
        for l in lines:
            f.write((l if isinstance(l, str) else json.dumps(l, ensure_ascii=False)) + "\n")


class _Store:

    def __init__(self, t):
        self.t = t
        back(glosslexicon, owndict, glossing, glossjob, glossland, glossreview, tasks, texts, dictdoor, network, serve, syncjobs, D)
        t.door()
        self.td = str(t.tmp)
        self.look = Look()
        patched(glossreview, 'STORE', os.path.join(self.td, 'review'))
        patched(glossjob, 'REBUILD', None)


class Book(_Store):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        self.d = os.path.join(self.td, 'mini-fa')
        shutil.copytree(D.FA, self.d, ignore=shutil.ignore_patterns('reader', '*.pdf', '*.aux', '*.log', '*.toc'))
        first, last = glossjob.whole('book', self.d)
        _ctx, units = glossland._units('book', self.d, first, last)
        self.chunks = [(u, c) for u in units for c in u['chunks'] if c['fa'].strip() and c['vals']['en'].strip()]
        ch = self.chunks
        self.doc = {'v': 1, 'chapters': {}, 'chunks': {}, 'names': {'v': glossjob.NAMES_V, 'names': ['ایران'], 'book_names': {'ایران': 'Iran'}}}
        recs = [(ch[0], D.record(ch[0][1], D.doubt(silent=True))), (ch[1], D.record(ch[1][1], D.doubt(outcome='refuse'))), (ch[2], D.record(ch[2][1], D.doubt(strength=0.95))), (ch[3], D.record(ch[3][1], D.doubt(strength=0.1, silent=True), reviewed='kept')), (ch[4], D.record(ch[4][1], D.doubt(unexpressed=True)))]
        d = D.doubt(strength=0.6)
        d['share']['translators'] = 'disagree'
        d['share']['cands'] = {'nllb': {'text': 'the wet', 'strength': 0.6}, 'opus': {'text': 'and dry', 'strength': 0.5}}
        d['tl'] = {'nllb': 'Nowhere in the world the wet and the dry', 'opus': 'Nowhere, wet and dry, like Iran'}
        recs.append((ch[5], D.record(ch[5][1], d)))
        for (u, c), rec in recs:
            self.doc['chunks']['%s#%s' % (u['key'], c['j'])] = rec
        with open(os.path.join(self.d, glossjob.RECORD), 'w', encoding='utf-8') as f:
            json.dump(self.doc, f, ensure_ascii=False)
        self.S = ('book', self.d)

    def _prepared(self):
        glossreview.prepare('book', self.d, count=10, level='odd')
        lines = [json.loads(l) for l in open(os.path.join(glossreview.folder_of('book', self.d), 'chunks.jsonl'), encoding='utf-8')]
        return {l['fa']: l for l in lines}

    def said(self, code, senses, own, whole=()):
        """What the dictionaries say, mocked: {lemma: [equivalents of a sense]}, {lemma: [definitions]}, and the words an
        entry never derived from has.  -> _dict_lines for a passage, one folder's memory between the calls."""
        entry = {k: [{'headword': k, 'pos': 'noun', 'source': 'own', 'senses': [{'definition': d} for d in ds]}] for k, ds in own.items()}
        for k in whole:
            entry.setdefault(k, []).append({'headword': k, 'pos': 'noun', 'source': 'whole', 'senses': [{'definition': '從雲層中降落的水滴。' * 12}]})
        for p in (mock.patch.object(glosslexicon, 'senses', side_effect=lambda c, g, lemma, v: [{'equivalents': [{'text': x} for x in s]} for s in senses.get(lemma, ())]), mock.patch.object(owndict, 'entries', side_effect=lambda c, lemma, quoted: entry.get(lemma, [])), mock.patch.object(owndict, 'whole_only', side_effect=lambda k: k == 'whole'), mock.patch.object(owndict, 'credit', return_value={'name': 'Ministry'})):
            p.start()
            pass
        seen, L = ({}, glossreview.languages.get(code))
        return lambda rid, words, fa: glossreview._dict_lines(code, 'en', None, words, fa, L, seen, rid)


@test("glosses: review: selection is ranked and never the whole text")
def _(t):
    me = Book(t)
    look = Look()
    got = glossreview.select('book', me.d, count=50)
    fas = [c['chunk']['fa'] for c in got['chunks']]
    ch = me.chunks
    look.eq(fas[0], ch[1][1]['fa'])
    look.eq(set(fas), {ch[0][1]['fa'], ch[1][1]['fa'], ch[4][1]['fa']})
    look.eq(got['doubtful'], 3)
    look.ok(got['glossed'] > got['doubtful'])
    import glossdoubt
    page = glossdoubt.marks('book', me.d)['chunks']
    t.eq((got['marked'], len(page)), (3, 3), "the dialog's number is the page's")
    for part in ({'first': ch[0][1]['n'], 'last': ch[1][1]['n']}, {'first': ch[4][1]['n'], 'last': ch[5][1]['n']}):
        mine = [n for n in page if part['first'] <= int(n) <= part['last']]
        look.eq(glossreview.select('book', me.d, count=50, part=part)['marked'], len(mine))
    odd = glossreview.select('book', me.d, count=50, level='odd')
    five = next((c for c in odd['chunks'] if c['chunk']['fa'] == ch[5][1]['fa']))
    look.has('disagree', [k for k, _w in five['why']])
    one = glossreview.select('book', me.d, share=0.01)
    look.eq(len(one['chunks']), min(3, max(1, round(one['glossed'] * 0.01))))
    look.eq(len(glossreview.select('book', me.d, count=1)['chunks']), 1)
    look.ok(one['tokens'] > 0)
    look.refused(glossreview.Refused, glossreview.select, 'book', me.d, share=0)
    look.said(t, "selection is ranked and never the whole text")


@test("glosses: review: the folder")
def _(t):
    me = Book(t)
    look = Look()
    r = glossreview.prepare('book', me.d, count=10, level='odd')
    look.eq(r['chunks'], 5)
    folder = r['folder']
    look.ok(folder.startswith(os.path.join(me.td, 'review')))
    names = sorted(os.listdir(folder))
    look.eq(names, ['REVIEW.md', 'answers.jsonl', 'chunks.jsonl', 'skill'])
    md = open(os.path.join(folder, 'REVIEW.md'), encoding='utf-8').read()
    look.ok(md.startswith('Parseh request · parseh-review · '))
    look.has('ایران = Iran', md)
    lines = [json.loads(l) for l in open(os.path.join(folder, 'chunks.jsonl'), encoding='utf-8')]
    five = next((l for l in lines if l['fa'] == me.chunks[5][1]['fa']))
    look.has('⟦%s⟧' % five['fa'], five['s'])
    look.eq(five['now']['en'], me.chunks[5][1]['vals']['en'])
    first = next((l for l in lines if l['fa'] == me.chunks[4][1]['fa']))
    look.has('nllb', first['tl'])
    t.ok('tl' not in five, 'said once a sentence')
    look.eq(five['shares']['nllb'], 'the wet (0.60)')
    look.has('disagree', five['why'])
    look.eq(md.count('- `disagree`: the two translations give it different words.'), 1)
    for w in {w for l in lines for w in l.get('why') or ()}:
        look.has('- `%s`: ' % w, md)
    look.eq((five['before'], first['after']), (first['id'], five['id']))
    t.ok(any((' = ' in l.get('before', '') + l.get('after', '') for l in lines)), 'one not asked is said')
    with open(os.path.join(folder, 'skill', 'SKILL.md'), encoding='utf-8') as f:
        sk = f.read()
    look.ok(sk.startswith('---\nname: parseh-review\n'))
    st = glossreview._read_state('book', me.d)
    look.eq(sorted(st['asked']), sorted((l['id'] for l in lines)))
    look.no(os.path.exists(os.path.join(folder, 'state.json')))
    look.said(t, "the folder")


@test("glosses: review: answers checked written marked and taken back")
def _(t):
    me = Book(t)
    look = Look()
    by = me._prepared()
    ch = me.chunks
    a0, a1, a4, a5 = (by[ch[k][1]['fa']] for k in (0, 1, 4, 5))
    answers(me.S, [{'id': a1['id'], 'fa': a1['fa'], 'en': 'a corrected meaning', 'class': 'choice', 'why': 'the other share'}, {'id': a0['id'], 'keep': True}, {'id': a4['id'], 'fa': 'other words', 'en': 'x'}, {'id': 'r99', 'fa': 'x', 'en': 'y'}, {'id': a5['id'], 'fa': a5['fa'], 'en': 'two\nlines'}, 'not json'])
    r = glossreview.take('book', me.d)
    look.eq([c['fa'] for c in r['changed']], [a1['fa']])
    look.eq([k['id'] for k in r['kept']], [a0['id']])
    look.eq(len(r['dropped']), 4)
    _c, units = glossland._units('book', me.d, *glossjob.whole('book', me.d))
    now = {c['fa']: c['vals'] for u in units for c in u['chunks']}
    look.eq(now[a1['fa']]['en'], 'a corrected meaning')
    look.eq(now[a1['fa']]['tr'], ch[1][1]['vals']['tr'])
    look.eq(now[a0['fa']]['en'], ch[0][1]['vals']['en'])
    again = {c['chunk']['fa'] for c in glossreview.select('book', me.d, count=50)['chunks']}
    look.lacks(a1['fa'], again)
    look.lacks(a0['fa'], again)
    look.has(a4['fa'], again)
    rec = glossjob.read_record(me.d)['chunks']['%s#%s' % (ch[1][0]['key'], ch[1][1]['j'])]
    look.eq(rec['evidence']['en']['reviewed']['outcome'], 'changed')
    look.lacks('doubt', rec['evidence']['en'])
    n = r['changed'][0]['n']
    glossreview.take_back('book', me.d, n)
    _c, units = glossland._units('book', me.d, *glossjob.whole('book', me.d))
    now = {c['fa']: c['vals'] for u in units for c in u['chunks']}
    look.eq(now[a1['fa']]['en'], ch[1][1]['vals']['en'])
    look.has(a1['fa'], {c['chunk']['fa'] for c in glossreview.select('book', me.d, count=50)['chunks']})
    look.ok(glossreview.state('book', me.d)['applied'][0]['undone'])
    look.refused(glossreview.Refused, glossreview.take_back, 'book', me.d, n)
    look.said(t, "answers checked written marked and taken back")


@test("glosses: review: a gloss edited since the folder is left alone")
def _(t):
    me = Book(t)
    look = Look()
    by = me._prepared()
    u, c = me.chunks[1]
    import texwrite
    texwrite.edit_chunk(u['path'], c['local'], {'en': "a person's own line"})
    answers(me.S, [{'id': by[c['fa']]['id'], 'fa': c['fa'], 'en': "the agent's line"}])
    r = glossreview.take('book', me.d)
    look.eq(r['changed'], [])
    look.has('changed since', r['dropped'][0]['why'])
    look.said(t, "a gloss edited since the folder is left alone")


@test("glosses: review: a regloss by the engine keeps a reviewed chunk")
def _(t):
    me = Book(t)
    look = Look()
    by = me._prepared()
    u, c = me.chunks[1]
    answers(me.S, [{'id': by[c['fa']]['id'], 'fa': c['fa'], 'en': 'the reviewed line'}])
    glossreview.take('book', me.d)
    first, last = (u['chunks'][0]['n'], u['chunks'][-1]['n'])
    before = glossland.region('book', me.d, first, last, 'regloss')
    glossed = [{'key': x['key'], 'address': x['address'], 'chunks': [dict(fa=k['fa'], en='ENGINE', tr=k['vals']['tr'], voc=k['vals']['voc'], kana='', j=k['j']) for k in x['chunks']]} for x in before]
    it = mock.Mock(record={'code': 'fa'}, id='t-review-test')
    glossjob._land(it, 'book', me.d, {'first': first, 'last': last}, 'regloss', glossed, [], confirm=True)
    _c, units = glossland._units('book', me.d, *glossjob.whole('book', me.d))
    now = {k['fa']: k['vals']['en'] for x in units for k in x['chunks']}
    look.eq(now[c['fa']], 'the reviewed line')
    kept_before = me.chunks[3][1]['fa']
    look.ok(now[kept_before] != 'ENGINE')
    others = [k['fa'] for k in u['chunks'] if k['j'] != c['j'] and k['fa'].strip() and (k['fa'] != kept_before)]
    look.ok(others and all((now[f] == 'ENGINE' for f in others)))
    look.said(t, "a regloss by the engine keeps a reviewed chunk")


@test("glosses: review: a persons own edit wins over the reviewed mark")
def _(t):
    me = Book(t)
    look = Look()
    by = me._prepared()
    u, c = me.chunks[1]
    answers(me.S, [{'id': by[c['fa']]['id'], 'fa': c['fa'], 'en': 'the reviewed line'}])
    glossreview.take('book', me.d)
    import texwrite
    texwrite.edit_chunk(u['path'], c['local'], {'en': "the person's line"})
    first, last = (u['chunks'][0]['n'], u['chunks'][-1]['n'])
    before = glossland.region('book', me.d, first, last, 'regloss')
    glossed = [{'key': x['key'], 'address': x['address'], 'chunks': [dict(fa=k['fa'], en='ENGINE', j=k['j']) for k in x['chunks']]} for x in before]
    held = glossreview.held('book', me.d, glossed, before)
    mine = next((k for x in held for k in x['chunks'] if k['fa'] == c['fa']))
    look.eq(mine['en'], 'ENGINE')
    look.said(t, "a persons own edit wins over the reviewed mark")


@test("glosses: review: the request line and removing the folder")
def _(t):
    me = Book(t)
    look = Look()
    r = glossreview.prepare('book', me.d, count=3)
    st = glossreview.state('book', me.d)
    import skills
    head = skills.parse_header(st['request'])
    look.eq(head['skill'], 'parseh-review')
    look.eq(head['folder'], r['folder'])
    glossreview.remove('book', me.d)
    look.no(os.path.exists(r['folder']))
    look.eq(glossreview.state('book', me.d)['folder'], None)
    look.said(t, "the request line and removing the folder")


@test("glosses: review: derive false entries go whole and credited or not at all")
def _(t):
    me = Book(t)
    look = Look()
    import glosslexicon
    patched(glosslexicon, 'senses', return_value=[])
    import owndict
    entry_moe = {'headword': '雨', 'pos': 'noun', 'source': 'zh.moe', 'senses': [{'definition': '從雲層中降落的水滴。' * 12, 'examples': ['下雨了']}, {'definition': '比喻眾多。'}]}
    entry_wk = {'headword': '雨', 'pos': 'noun', 'source': 'zh.wiktionary', 'senses': [{'definition': 'rain ' * 40}]}
    with mock.patch.object(owndict, 'entries', return_value=[entry_moe, entry_wk]), mock.patch.object(owndict, 'whole_only', side_effect=lambda k: k == 'zh.moe'), mock.patch.object(owndict, 'credit', side_effect=lambda k: {'key': k, 'name': 'Ministry', 'licence': 'CC BY-ND 3.0 TW'}):
        got = glossreview._dict_lines('zh', 'en', None, [{'lemma': '雨'}], '雨', glossreview.languages.get('zh'))
    look.eq(got['whole'][0]['entry']['senses'], [s['definition'] for s in entry_moe['senses']])
    look.eq(got['whole'][0]['credit']['licence'], 'CC BY-ND 3.0 TW')
    look.lacks('從雲層', json.dumps(got['lines'], ensure_ascii=False))
    look.has('…', got['lines'][0])
    with mock.patch.object(owndict, 'entries', return_value=[entry_moe]), mock.patch.object(owndict, 'whole_only', return_value=True), mock.patch.object(owndict, 'credit', return_value=None):
        got = glossreview._dict_lines('zh', 'en', None, [{'lemma': '雨'}], '雨', glossreview.languages.get('zh'))
    look.eq(got, {'lines': [], 'whole': []})
    look.said(t, "derive false entries go whole and credited or not at all")


@test("glosses: review: a definition stands only where the dictionary of the pair has no sense and once a folder")
def _(t):
    me = Book(t)
    look = Look()
    line = me.said('zh', {'雨': [['rain'], ['a great many']]}, {'雨': ['水滴'], '霏': ['雨雪盛貌']}, whole=('雨', '霏'))
    rain = {'lemma': '雨', 'upos': 'NOUN', 'equivalent': 'rain'}
    for rid in ('r1', 'r2'):
        t.eq(line(rid, [rain], '雨'), {'lines': ['雨 (noun): kept: rain — senses: rain; a great many'], 'whole': []}, 'its senses each time, no definition, no entry of its own dictionary')
    one, two = (line('r3', [{'lemma': '霏'}], '霏'), line('r7', [{'lemma': '霏'}], '霏'))
    look.eq(one['lines'], ['霏: own dictionary: 霏 (noun): 雨雪盛貌'])
    t.eq(one['whole'][0]['entry']['senses'], ['從雲層中降落的水滴。' * 12], 'whole')
    t.eq((two['lines'], two['whole']), (['霏: own dictionary: at r3'], [{'headword': '霏', 'at': 'r3'}]), 'or not at all: never a piece of it')
    look.said(t, "a definition stands only where the dictionary of the pair has no sense and once a folder")


@test("glosses: review: two passages left wrong without definitions have what they need")
def _(t):
    me = Book(t)
    look = Look()
    line = me.said('fa', {'به': [['to', 'for']], 'این': [['this', 'the']], 'در': [['in', 'at'], ['on', 'in'], ['by', 'per'], ['door']]}, {'در': ['آنچه از چوب یا آهن سازند']})
    line('r17', [], 'در را')
    t.eq(line('r43', [], 'به این در')['lines'], ['به: senses: to, for', 'این: senses: this, the', 'در: senses: in, at; on, in; by, per; door'], 'door, in its place')
    line = me.said('ja', {'する': [['to do']], 'が': [["'s", 'of']]}, {'が': ['（逆接）しかし。けれども。']})
    look.eq(line('r8', [{'lemma': 'する', 'equivalent': 'to do'}, {'lemma': 'が'}], 'しなかったが、')['lines'], ['する: kept: to do — senses: to do', "が: senses: 's, of"])
    L = glossreview.languages.get('ja')
    now = glossreview._gloss_of({'vals': {'en': 'did not do (subject)', 'voc': '\\dw{する}{suru} to do (not, past)'}}, L)
    t.ok('(not, past)' in now['voc'], 'the negation Parseh knows is given with the gloss')
    import skills
    sk = skills.build('parseh-review').files['SKILL.md']
    look.has("What the chunk's own words say stays in its gloss: a negation or a tense", sk)
    look.said(t, "two passages left wrong without definitions have what they need")


@test("glosses: review: the estimate is what is read and what is written")
def _(t):
    me = Book(t)
    look = Look()
    got = glossreview.select('book', me.d, share=1, level='odd')
    read = sum((len(json.dumps(l, ensure_ascii=False).encode('utf-8')) for l in got['lines'])) / glossreview.BYTES_PER_TOKEN
    look.eq(round(glossreview.tokens(got['lines']) - glossreview.tokens([]) - (read + glossreview.WRITTEN_PER * len(got['lines'])), 6), 0)
    t.ok(glossreview.tokens([]) > glossreview.WRITTEN_ONCE, 'and the skill')


# A PART (the owner, 2026-12-26): the review counts, ranks and budgets inside the stretch asked, never outside;
#     one part at a time in the folder.


class Part(Book):

    def part(self, a, b, said=''):
        return {'first': self.chunks[a][1]['n'], 'last': self.chunks[b][1]['n'], 'said': said}


@test("glosses: review: a part s selection never names a chunk outside it")
def _(t):
    me = Part(t)
    look = Look()
    whole = glossreview.select('book', me.d, count=50)
    got = glossreview.select('book', me.d, count=50, part=me.part(0, 1))
    ch = me.chunks
    look.eq({c['chunk']['fa'] for c in got['chunks']}, {ch[0][1]['fa'], ch[1][1]['fa']})
    look.eq(got['doubtful'], 2)
    lo, hi = (ch[0][1]['n'], ch[1][1]['n'])
    look.ok(all((lo <= c['chunk']['n'] <= hi for c in got['chunks'])))
    us = glossreview.units('book', me.d, me.part(0, 1))[0]
    inside = [c for u in us for c in u['chunks'] if c['inside']]
    look.ok(inside and all((lo <= c['n'] <= hi for c in inside)))
    look.eq(got['glossed'], sum((1 for c in inside if c['vals'].get('en', '').strip())))
    t.ok(got['glossed'] <= hi - lo + 1, "the glossed chunks are the part's")
    look.ok(got['glossed'] < whole['glossed'])
    t.ok(got['tokens'] < whole['tokens'], "the tokens are the part's")
    one = glossreview.select('book', me.d, share=0.5, part=me.part(0, 1))
    look.eq(len(one['chunks']), min(2, max(1, round(one['glossed'] * 0.5))))
    look.eq(glossreview.select('book', me.d, count=50, part=me.part(2, 2))['chunks'], [])
    look.refused(glossreview.Refused, glossreview.select, 'book', me.d, part={'first': 5, 'last': 2})
    look.said(t, "a part s selection never names a chunk outside it")


@test("glosses: review: two parts in turn")
def _(t):
    me = Part(t)
    look = Look()
    r = glossreview.prepare('book', me.d, count=50, part=me.part(0, 1, 'chapter 1'))
    look.eq(r['chunks'], 2)
    md = open(os.path.join(r['folder'], 'REVIEW.md'), encoding='utf-8').read()
    look.has('Part of the book asked: chapter 1 (chunks', md)
    asked = [json.loads(l) for l in open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8')]
    look.eq({a['fa'] for a in asked}, {me.chunks[0][1]['fa'], me.chunks[1][1]['fa']})
    e = look.refused(glossreview.Refused, glossreview.prepare, 'book', me.d, count=50, part=me.part(4, 5, 'chapter 2'), replace=True)
    look.has('chapter 1', str(e))
    look.has('chapter 2', str(e))
    look.eq(len(open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8').readlines()), 2)
    glossreview.prepare('book', me.d, count=50, part=me.part(0, 1, 'chapter 1'))
    asked = [json.loads(l) for l in open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8')]
    answers(me.S, [{'id': a['id'], 'keep': True} for a in asked])
    glossreview.take('book', me.d)
    r2 = glossreview.prepare('book', me.d, count=50, part=me.part(4, 5, 'chapter 2'), level='odd')
    asked2 = [json.loads(l) for l in open(os.path.join(r2['folder'], 'chunks.jsonl'), encoding='utf-8')]
    look.eq({a['fa'] for a in asked2}, {me.chunks[4][1]['fa'], me.chunks[5][1]['fa']})
    look.eq(glossreview.state('book', me.d)['asked_part'].split(' (')[0], 'chapter 2')
    again = glossreview.select('book', me.d, count=50, part=me.part(0, 1))
    look.eq(again['chunks'], [])
    look.said(t, "two parts in turn")


@test("glosses: review: removing the folder lets another part in")
def _(t):
    me = Part(t)
    look = Look()
    glossreview.prepare('book', me.d, count=50, part=me.part(0, 1))
    glossreview.remove('book', me.d)
    look.eq(glossreview.prepare('book', me.d, count=50, part=me.part(4, 5), level='odd')['chunks'], 2)
    look.said(t, "removing the folder lets another part in")


# HOW MUCH THE ASSISTANT READS (a0.8.8): what each level selects, what it says to the assistant, and the mark that
#     keeps it.


class Levels(Book):

    def fas(self, level, **kw):
        return [c['chunk']['fa'] for c in glossreview.select('book', self.d, share=1, level=level, **kw)['chunks']]

    def write(self, recs):
        with open(os.path.join(self.d, glossjob.RECORD), 'w', encoding='utf-8') as f:
            json.dump({'v': 1, 'chapters': {}, 'chunks': {'%s#%s' % (u['key'], c['j']): r for (u, c), r in zip(self.chunks, recs)}}, f, ensure_ascii=False)


@test("glosses: review: each level reads the one below it and more")
def _(t):
    me = Levels(t)
    look = Look()
    ch = [c['fa'] for _u, c in me.chunks]
    sets = {k: me.fas(k) for k in glossreview.LEVELS}
    t.eq(set(sets['doubted']), {ch[0], ch[1], ch[4]}, 'the ones the page marks')
    t.eq(set(sets['odd']), {ch[0], ch[1], ch[3], ch[4], ch[5]}, 'a smaller sign, and one kept lower')
    t.eq(sets['all'], ch[:6], "every chunk Parseh glossed (the rest has no record), in the text's order")
    look.ok(glossreview.select('book', me.d, count=1, level='odd')['tokens'] < glossreview.select('book', me.d, level='all')['tokens'])
    t.eq(me.fas('doubted'), [c['chunk']['fa'] for c in glossreview.select('book', me.d, share=1)['chunks']], 'no level asked: the first')
    look.refused(glossreview.Refused, glossreview.select, 'book', me.d, level='harsh')
    look.said(t, "each level reads the one below it and more")


@test("glosses: review: a review of the doubted ones leaves none doubted")
def _(t):
    me = Levels(t)
    look = Look()
    path = os.path.join(me.d, glossjob.RECORD)
    doc = {'v': 1, 'chapters': {}, 'chunks': {}}
    for k, (u, c) in enumerate(me.chunks[:20]):
        doc['chunks']['%s#%s' % (u['key'], c['j'])] = D.record(c, D.doubt(strength=0.3 + k / 50.0))
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False)
    import glossdoubt
    look.eq(len(me.fas('doubted')), 4)
    look.eq(len(glossdoubt.marks('book', me.d)['chunks']), 4)
    made = glossreview.prepare('book', me.d, share=1)
    asked = [json.loads(l) for l in open(os.path.join(made['folder'], 'chunks.jsonl'), encoding='utf-8')]
    with open(os.path.join(made['folder'], 'answers.jsonl'), 'w', encoding='utf-8') as f:
        for i, q in enumerate(asked):
            f.write(json.dumps({'id': q['id'], 'keep': True} if i % 2 else {'id': q['id'], 'fa': q['fa'], 'en': 'another gloss %d' % i, 'class': 'choice', 'why': 'w'}, ensure_ascii=False) + '\n')
    got = glossreview.take('book', me.d)
    look.eq((len(got['changed']), len(got['kept'])), (2, 2))
    t.eq(me.fas('doubted'), [], 'one kept, one changed: neither lets another in')
    t.eq(glossdoubt.marks('book', me.d)['chunks'], {}, 'the page draws the same')
    look.said(t, "a review of the doubted ones leaves none doubted")


@test("glosses: review: a record with no doubt is read by its other signs or by everything")
def _(t):
    me = Levels(t)
    look = Look()
    path = os.path.join(me.d, glossjob.RECORD)
    doc = json.load(open(path, encoding='utf-8'))
    for (u, c), ev in zip(me.chunks[6:9], ({'weak': True}, {'en': {'from': 'composed'}}, {})):
        rec = dict(D.record(c), en=c['vals']['en'])
        rec['evidence'] = dict(rec['evidence'], **ev)
        doc['chunks']['%s#%s' % (u['key'], c['j'])] = rec
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False)
    fas = [c['fa'] for _u, c in me.chunks[6:9]]
    look.eq([f in me.fas('odd') for f in fas], [True, True, False])
    look.eq([f in me.fas('all') for f in fas], [True, True, True])
    look.eq([f in me.fas('doubted') for f in fas], [False, False, False])
    look.said(t, "a record with no doubt is read by its other signs or by everything")


@test("glosses: review: a sign on most of the text brings nothing in by itself and a review does not bring it back")
def _(t):
    me = Levels(t)
    look = Look()
    recs = []
    for k, (_u, c) in enumerate(me.chunks[:12]):
        r = dict(D.record(c), en=c['vals']['en'])
        r['evidence'] = dict(r['evidence'], en={'from': 'composed' if k < 8 else 'span'}, **{'weak': True} if k in (0, 8, 9, 10) else {})
        recs.append(r)
    me.write(recs)
    ch = [c['fa'] for _u, c in me.chunks[:12]]
    look.eq(set(me.fas('odd')), {ch[0], ch[8], ch[9], ch[10]})
    look.eq(me.fas('all'), ch)
    got = glossreview.select('book', me.d, share=1, level='odd')['chunks']
    t.ok('composed' in [k for k, _w in next((c for c in got if c['chunk']['fa'] == ch[0]))['why']], 'still said')
    made = glossreview.prepare('book', me.d, share=1, level='all')
    asked = [json.loads(l) for l in open(os.path.join(made['folder'], 'chunks.jsonl'), encoding='utf-8')]
    answers(me.S, [{'id': a['id'], 'fa': a['fa'], 'en': 'made better'} for a in asked[1:7]])
    look.eq(len(glossreview.take('book', me.d)['changed']), 6)
    t.eq(set(me.fas('odd')), {ch[0], ch[8], ch[9], ch[10]}, '2 composed of 6 left: still common here')
    look.said(t, "a sign on most of the text brings nothing in by itself and a review does not bring it back")


@test("glosses: review: a gloss whose line was not kept is left out said and included only when asked")
def _(t):
    me = Levels(t)
    look = Look()
    me.write([D.record(c) if k < 4 else dict(D.record(c), en=c['vals']['en']) for k, (_u, c) in enumerate(me.chunks[:6])] + [dict(D.record(me.chunks[6][1]), en='what Parseh wrote before a person changed it')])
    ch = [c['fa'] for _u, c in me.chunks[:6]]
    got = glossreview.offer('book', me.d)
    look.eq((got['older'], got['older_in'], got['wrote'], got['levels'][2]['chunks']), (4, False, 2, 2))
    look.eq(me.fas('all'), ch[4:])
    got = glossreview.offer('book', me.d, older=True)
    t.eq((got['older'], got['older_in'], got['wrote'], got['levels'][2]['chunks']), (4, True, 6, 6), 'the edited one stays out')
    made = glossreview.prepare('book', me.d, level='all', older=True)
    look.eq(made['chunks'], 6)
    asked = [json.loads(l) for l in open(os.path.join(made['folder'], 'chunks.jsonl'), encoding='utf-8')]
    answers(me.S, [{'id': asked[0]['id'], 'fa': ch[0], 'en': 'made better'}] + [{'id': a['id'], 'keep': True} for a in asked[1:]])
    look.eq(len(glossreview.take('book', me.d)['changed']), 1)
    got = glossreview.offer('book', me.d)
    t.eq((got['older'], got['corrected'], got['wrote'], got['levels'][2]['kept'], got['levels'][2]['of']), (0, 1, 5, 5, 0), 'read now, each has its line')
    t.eq(got['glossed'] - got['wrote'] - got['corrected'] - got['older'], sum((1 for _u, c in me.chunks if c['fa'] not in ch)), 'the rest is nobody Parseh knows')
    look.said(t, "a gloss whose line was not kept is left out said and included only when asked")


@test("glosses: review: a folder s ceiling offers the rest at the same level")
def _(t):
    me = Levels(t)
    look = Look()
    with mock.patch.object(glossreview, 'COUNT_MOST', 4):
        seen = []
        for left in (6, 2):
            one = glossreview.offer('book', me.d, share=1, level='all')
            look.eq((one['most'], one['levels'][2]['of'], one['levels'][2]['chunks']), (4, left, min(4, left)))
            made = glossreview.prepare('book', me.d, share=1, level='all')
            asked = [json.loads(l) for l in open(os.path.join(made['folder'], 'chunks.jsonl'), encoding='utf-8')]
            seen += [a['fa'] for a in asked]
            answers(me.S, [{'id': a['id'], 'keep': True} for a in asked])
            glossreview.take('book', me.d)
            look.eq(glossreview.state('book', me.d)['asked_at'], 'all')
        look.eq(seen, [c['fa'] for _u, c in me.chunks[:6]])
    look.said(t, "a folder s ceiling offers the rest at the same level")


@test("glosses: review: the offer counts every level")
def _(t):
    me = Levels(t)
    look = Look()
    got = glossreview.offer('book', me.d, share=1)
    look.eq([(l['id'], l['chunks']) for l in got['levels']], [('doubted', 3), ('odd', 5), ('all', 6)])
    for l in got['levels']:
        look.eq(l['tokens'], glossreview.select('book', me.d, share=1, level=l['id'])['tokens'])
    look.eq((got['marked'], got['read']), (3, 1))
    look.eq((got['level'], got['chunks']), ('doubted', 3))
    t.eq(glossreview.offer('book', me.d, count=1)['levels'][1]['chunks'], 1, 'the limit holds')
    t.eq(glossreview.offer('book', me.d, count=1)['levels'][2]['chunks'], 6, 'everything has none')
    with mock.patch.object(glossreview, 'COUNT_MOST', 2):
        last = glossreview.offer('book', me.d)['levels'][2]
    look.eq((last['chunks'], last['of']), (2, 6))
    look.said(t, "the offer counts every level")


@test("glosses: review: a chunk kept is read again only higher and one changed never")
def _(t):
    me = Levels(t)
    look = Look()
    ch = [c['fa'] for _u, c in me.chunks]
    def review(level, change=()):
        r = glossreview.prepare('book', me.d, share=1, level=level, replace=True)
        asked = [json.loads(l) for l in open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8')]
        answers(me.S, [{'id': a['id'], 'fa': a['fa'], 'en': 'made better'} if a['fa'] in change else {'id': a['id'], 'keep': True} for a in asked])
        return glossreview.take('book', me.d)
    review('doubted', {ch[0]})
    look.eq(me.fas('doubted'), [])
    t.eq(set(me.fas('odd')), {ch[1], ch[3], ch[4], ch[5]}, 'kept lower: read again; changed: never')
    got = review('odd', {ch[5]})
    look.eq((me.fas('doubted'), me.fas('odd')), ([], []))
    look.eq(me.fas('all'), [ch[1], ch[2], ch[3], ch[4]])
    rec = glossjob.read_record(me.d)['chunks']['%s#%s' % (me.chunks[1][0]['key'], me.chunks[1][1]['j'])]
    look.eq(rec['evidence']['en']['reviewed']['level'], 'odd')
    glossreview.take_back('book', me.d, got['changed'][0]['n'])
    look.eq(me.fas('odd'), [ch[5]])
    review('all')
    look.eq([me.fas(k) for k in glossreview.LEVELS], [[], [], []])
    look.refused(glossreview.Refused, glossreview.prepare, 'book', me.d, level='all')
    look.said(t, "a chunk kept is read again only higher and one changed never")


@test("glosses: review: a gloss a person wrote over is never read")
def _(t):
    me = Levels(t)
    look = Look()
    import texwrite
    path = os.path.join(me.d, glossjob.RECORD)
    u, c = me.chunks[2]
    look.has(c['fa'], me.fas('all'))
    texwrite.edit_chunk(u['path'], c['local'], {'en': "a person's own line"})
    look.lacks(c['fa'], me.fas('all'))
    look.ok(os.path.isfile(path))
    look.said(t, "a gloss a person wrote over is never read")


@test("glosses: review: the folder says its level")
def _(t):
    me = Levels(t)
    look = Look()
    import skills
    for level in glossreview.LEVELS:
        r = glossreview.prepare('book', me.d, share=1, level=level)
        look.eq((r['level'], r['level_name']), (level, glossreview.LEVEL_NAME[level]))
        md = open(os.path.join(r['folder'], 'REVIEW.md'), encoding='utf-8').read()
        said, asks = skills.REVIEW_LEVELS[level]
        look.eq(skills.parse_header(md)['level'], said)
        look.has(asks, md)
        look.eq(skills.parse_header(glossreview.state('book', me.d)['request'])['level'], said)
        look.eq(glossreview.state('book', me.d)['asked_level'], glossreview.LEVEL_NAME[level])
    lines = [json.loads(l) for l in open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8')]
    look.eq([l['fa'] for l in lines], [c['fa'] for _u, c in me.chunks[:6]])
    t.ok('why' not in lines[2], 'no sign of trouble: none is claimed')
    look.said(t, "the folder says its level")


for _n in [n for n in dir(Book) if n.startswith("test_") and n not in Levels.__dict__]:
    setattr(Levels, _n, None)


class Video(_Store):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        self.d = os.path.join(self.td, 'vid')
        shutil.copytree(D.FA_VIDEO, self.d)
        first, last = glossjob.whole('video', self.d)
        _ctx, units = glossland._units('video', self.d, first, last)
        self.chunks = [(u, c) for u in units for c in u['chunks'] if c['fa'].strip() and c['vals']['en'].strip()]
        doc = {'v': 1, 'captions': {}, 'chunks': {}}
        for u, c in self.chunks[:2]:
            doc['chunks']['%s#%s' % (u['key'], c['j'])] = D.record(c, D.doubt(silent=True))
        with open(os.path.join(self.d, glossjob.RECORD), 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False)


@test("glosses: review: a video round trip")
def _(t):
    me = Video(t)
    look = Look()
    glossreview.prepare('video', me.d, count=5)
    lines = [json.loads(l) for l in open(os.path.join(glossreview.folder_of('video', me.d), 'chunks.jsonl'), encoding='utf-8')]
    look.eq(len(lines), 2)
    a = lines[0]
    answers(('video', me.d), [{'id': a['id'], 'fa': a['fa'], 'en': 'greetings,', 'class': 'choice'}])
    r = glossreview.take('video', me.d)
    look.eq(len(r['changed']), 1)
    import annwrite
    segs = annwrite.read(me.d)['segments']
    look.has('greetings,', [c.get('en') for s in segs for c in s.get('chunks') or ()])
    glossreview.take_back('video', me.d, r['changed'][0]['n'])
    segs = annwrite.read(me.d)['segments']
    look.lacks('greetings,', [c.get('en') for s in segs for c in s.get('chunks') or ()])
    look.said(t, "a video round trip")


class Text(_Store):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        patched(texts, 'STORE', os.path.join(self.td, 'texts'))
        with mock.patch.object(texts, '_paras', return_value=[]):
            self.t = texts.new_text('Il gatto dorme. Il cane abbaia.', 'it', 'en')
        self.folder = texts.folder_of('it', None)
        self.where = '%s/%s' % (self.folder, self.t['id'])
        d = D.doubt(silent=True)
        texts.keep_sentence('it', 'en', 'Il gatto dorme.', {'chunks': [{'fa': 'Il gatto', 'en': 'the cat'}, {'fa': 'dorme.', 'en': 'is asleep', 'doubt': d}], 'by': 'parseh', 'made': {'levels': ['dictionary']}, 'translation': {'text': 'The cat sleeps.', 'by': 'opus'}}, None)
        texts.keep_sentence('it', 'en', 'Il cane abbaia.', {'chunks': [{'fa': 'Il cane', 'en': 'the dog'}, {'fa': 'abbaia.', 'en': 'barks'}], 'by': 'parseh'}, None)


@test("glosses: review: a text s part is its sentences")
def _(t):
    me = Text(t)
    look = me.look
    look.eq(glossreview.select('text', me.where, count=5, part={'first': 1, 'last': 1})['chunks'], [])
    got = glossreview.select('text', me.where, count=5, part={'first': 0, 'last': 0})
    look.eq([c['chunk']['fa'] for c in got['chunks']], ['dorme.'])
    look.eq(glossreview.part_said('text', {'first': 0, 'last': 1}), 'sentences 1 to 2')
    look.said(t, "a text s part is its sentences")


@test("glosses: review: a text round trip and gloss again leaves it")
def _(t):
    me = Text(t)
    look = me.look
    r = glossreview.prepare('text', me.where, count=5)
    look.eq(r['chunks'], 1)
    line = json.loads(open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8').readline())
    look.eq(line['fa'], 'dorme.')
    look.eq(line['tl'], {'opus': 'The cat sleeps.'})
    answers(('text', me.where), [{'id': line['id'], 'fa': 'dorme.', 'en': 'sleeps', 'class': 'free'}])
    got = glossreview.take('text', me.where)
    look.eq(len(got['changed']), 1)
    rec = texts.sentence('it', 'en', 'Il gatto dorme.')
    look.eq(rec['chunks'][1]['en'], 'sleeps')
    look.eq(rec['chunks'][1]['reviewed']['outcome'], 'changed')
    look.lacks('doubt', rec['chunks'][1])
    look.no(texts._wanted(rec, True))
    look.eq(texts.better('it', 'en', rec, now=(['dictionary', 'translator'], 'x', True)), [])
    look.eq(glossreview.select('text', me.where, count=5)['chunks'], [])
    glossreview.take_back('text', me.where, got['changed'][0]['n'])
    rec = texts.sentence('it', 'en', 'Il gatto dorme.')
    look.eq(rec['chunks'][1]['en'], 'is asleep')
    look.has('doubt', rec['chunks'][1])
    t.eq(rec['by'], 'parseh', "the review's only change taken back: the sentence is Parseh's again")
    look.said(t, "a text round trip and gloss again leaves it")


@test("glosses: review: everything of a text after one of its chunks was changed")
def _(t):
    me = Text(t)
    look = me.look
    r = glossreview.prepare('text', me.where, share=1)
    line = json.loads(open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8').readline())
    answers(('text', me.where), [{'id': line['id'], 'fa': 'dorme.', 'en': 'sleeps'}])
    glossreview.take('text', me.where)
    got = glossreview.select('text', me.where, level='all')
    look.eq([c['chunk']['fa'] for c in got['chunks']], ['Il gatto', 'Il cane', 'abbaia.'])
    look.eq(['tl' in l for l in got['lines']], [True, False, False])
    look.eq(texts.sentence('it', 'en', 'Il gatto dorme.')['chunks'][1]['reviewed']['level'], 'doubted')
    look.said(t, "everything of a text after one of its chunks was changed")


@test("glosses: review: a text s record keeps the smaller signs")
def _(t):
    me = Text(t)
    look = me.look
    g = {'chunks': [{'fa': 'Il gatto', 'en': 'the cat', 'evidence': {'weak': True, 'words': [], 'en': {'from': 'composed'}}}, {'fa': 'dorme.', 'en': 'sleeps', 'evidence': {'weak': False, 'words': [], 'en': {'from': 'span'}}}]}
    chs = texts._record_of(g, {'dictionary'}, 'x', '')['chunks']
    look.eq(chs[0]['signs'], {'weak': True, 'from': 'composed'})
    t.eq(chs[1]['signs'], {}, 'none, and said: a chunk without the key was glossed before a0.8.8')
    look.said(t, "a text s record keeps the smaller signs")


@test("glosses: review: a text glossed before the signs were kept is counted")
def _(t):
    me = Text(t)
    look = me.look
    look.eq(glossreview.offer('text', me.where)['signless'], 4)
    look.said(t, "a text glossed before the signs were kept is counted")


# A DICTIONARY ENTRY at the Dictionary door (a0.8.7, the coordinator's order of 12-26): its texts glossed into the
#     sentence store under "dictionary:<entry id>" are a surface like a text's -- the folder, the way back, take back.


class Entry(_Store):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        import dictdoor
        import dictdoor_harness
        import lookup
        patched(texts, 'STORE', os.path.join(self.td, 'texts'))
        dictdoor_harness.fixture(os.path.join(self.td, 'dict'))
        for mod, name, val in ((lookup, 'DICT_DIR', os.path.join(self.td, 'dict')), (dictdoor, 'STORE', os.path.join(self.td, 'kept'))):
            patched(mod, name, val)
        self.eid = next((g for g in dictdoor.search('it', 'casa')['groups'] if g['source'] == 'it.wiktionary'))['entries'][0]['id']
        self.where = 'it/en/%s' % self.eid
        d = D.doubt(silent=True)
        texts.keep_sentence('it', 'en', 'Edificio destinato ad abitazione.', {'chunks': [{'fa': 'Edificio', 'en': 'building'}, {'fa': 'destinato ad abitazione.', 'en': 'for a dwelling', 'doubt': d}], 'by': 'parseh', 'made': {'levels': ['dictionary']}}, 'dictionary:%s' % self.eid)
        texts.keep_sentence('it', 'en', 'Torno a casa.', {'chunks': [{'fa': 'Torno', 'en': 'I go back'}, {'fa': 'a casa.', 'en': 'home'}], 'by': 'parseh'}, 'dictionary:%s' % self.eid)


@test("glosses: review: an entry round trip")
def _(t):
    me = Entry(t)
    look = me.look
    r = glossreview.prepare('entry', me.where, count=5)
    look.eq(r['chunks'], 1)
    look.has(' · the glosses of a dictionary entry · ', glossreview.state('entry', me.where)['request'])
    line = json.loads(open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8').readline())
    look.eq(line['fa'], 'destinato ad abitazione.')
    answers(('entry', me.where), [{'id': line['id'], 'fa': 'destinato ad abitazione.', 'en': 'meant to be lived in', 'class': 'free'}])
    got = glossreview.take('entry', me.where)
    look.eq(len(got['changed']), 1)
    rec = texts.sentence('it', 'en', 'Edificio destinato ad abitazione.')
    look.eq(rec['chunks'][1]['en'], 'meant to be lived in')
    look.eq(rec['chunks'][1]['reviewed']['outcome'], 'changed')
    look.eq(glossreview.select('entry', me.where, count=5)['chunks'], [])
    look.eq([x['n'] for x in glossreview.state('entry', me.where)['applied']], [1])
    glossreview.take_back('entry', me.where, got['changed'][0]['n'])
    rec = texts.sentence('it', 'en', 'Edificio destinato ad abitazione.')
    look.eq(rec['chunks'][1]['en'], 'for a dwelling')
    look.has('doubt', rec['chunks'][1])
    look.said(t, "an entry round trip")


@test("glosses: review: an entry is one more surface of the part")
def _(t):
    me = Entry(t)
    look = me.look
    import dictdoor
    sents = glossreview._entry_sentences(me.where)[2]
    k = sents.index('Edificio destinato ad abitazione.')
    look.eq(glossreview.select('entry', me.where, count=5, part={'first': k, 'last': k})['doubtful'], 1)
    other = 0 if k else 1
    look.eq(glossreview.select('entry', me.where, count=5, part={'first': other, 'last': other})['doubtful'], 0)
    look.eq(glossreview.part_said('entry', None), 'the whole entry')
    look.eq(glossreview.part_said('entry', {'first': 0, 'last': 1}), 'sentences 1 to 2')
    r = glossreview.prepare('entry', me.where, count=5, part={'first': k, 'last': k, 'said': 'the first sense'})
    look.has('Part of the entry asked: the first sense', open(os.path.join(r['folder'], 'REVIEW.md'), encoding='utf-8').read())
    look.eq(glossreview.state('entry', me.where)['asked_part'], 'the first sense (sentence %d)' % (k + 1))
    look.has('recorded', glossreview.line_said('entry', me.where))
    look.said(t, "an entry is one more surface of the part")


@test("glosses: review: on a device the button is drawn")
def _(t):
    me = Entry(t)
    look = me.look
    import dictdoor
    with mock.patch.object(dictdoor, 'on_device', lambda: True):
        look.eq(dictdoor.review_state('it', 'en', me.eid)['chunks'], 1)
    look.said(t, "on a device the button is drawn")


@test("glosses: review: an entry of a dictionary never derived from is not reviewed")
def _(t):
    me = Entry(t)
    look = me.look
    import owndict
    with mock.patch.object(owndict, 'whole_only', return_value=True):
        look.refused(glossreview.Refused, glossreview.prepare, 'entry', me.where, count=5)
    look.said(t, "an entry of a dictionary never derived from is not reviewed")


@test("glosses: review: the stored doubt keeps the shares and the translations")
def _(t):
    look = Look()
    memory = {'joint': 'whole', 'spoke': 'share', 'share': {'provider': 'nllb', 'strength': 0.4, 'text': 'the wet', 'doubt': {'translators': 'disagree'}}, 'cands': {'nllb': {'text': 'the wet', 'strength': 0.41234}, 'opus': {'text': 'and dry', 'strength': 0.3}}, 'tl': {'nllb': 'Nowhere the wet', 'opus': 'and dry nowhere'}}
    got = glossing.doubt_stored(memory, [0])
    look.eq(got['share']['cands'], {'nllb': {'text': 'the wet', 'strength': 0.4123}, 'opus': {'text': 'and dry', 'strength': 0.3}})
    look.eq(got['tl'], {'nllb': 'Nowhere the wet', 'opus': 'and dry nowhere'})
    bare = glossing.doubt_stored(dict(memory, cands={}, tl={}), [0])
    look.lacks('cands', bare['share'])
    look.lacks('tl', bare)
    look.said(t, "the stored doubt keeps the shares and the translations")


@test("glosses: review: the translations once per sentence")
def _(t):
    look = Look()
    import inspect
    src = inspect.getsource(glossing._joint_chunk)
    look.has('if j == 0', src)
    look.said(t, "the translations once per sentence")


@test("glosses: review: the folder reads the translations from the first chunk")
def _(t):
    look = Look()
    u = {'key': 'ch1:1.1', 'chunks': [{'j': 0, 'fa': 'a', 'vals': {'en': 'x'}}, {'j': 1, 'fa': 'b', 'vals': {'en': 'y'}}]}
    recs = {'ch1:1.1#0': {'evidence': {'en': {'doubt': {'tl': {'nllb': 'AB'}}}}}}
    look.eq(glossreview._sentence_tl(u, recs), {'nllb': 'AB'})
    look.said(t, "the folder reads the translations from the first chunk")


@test("glosses: review: kept by an update never shipped never in the book")
def _(t):
    look = Look()
    import release
    import updater
    import sandbox
    back(glossreview)
    look.eq(os.path.realpath(glossreview.STORE), os.path.realpath(str(sandbox.place('review'))))
    look.has('review/', updater.PERSONAL)
    look.has('review/', release.CONTENT)
    look.no(glossreview.folder_of('book', '/x/books/b').startswith('/x/books/b'))
    look.said(t, "kept by an update never shipped never in the book")


@test("glosses: review: the skill is built valid and listed")
def _(t):
    look = Look()
    import skills
    sk = skills.build('parseh-review')
    look.eq(skills.validate(sk), [])
    look.eq(skills.check_zip('parseh-review', sk.zip_bytes()), [])
    look.has('parseh-review', [c['name'] for c in skills.catalog()])
    body = sk.files['SKILL.md']
    for k, _s in skills.REVIEW_CLASSES:
        look.has('`%s`' % k, body)
    for level in glossreview.LEVELS:
        for words in skills.REVIEW_LEVELS[level]:
            look.has(words, body)
    look.has('`clumsy`, `other`;', body)
    t.ok(len({x[0] for x in skills.REVIEW_EXAMPLES}) >= 3, 'examples of several pairs')
    look.has("never the whole sentence's translation", body)
    look.has('answers.jsonl', body)
    look.said(t, "the skill is built valid and listed")


JOB = {"id": "j1", "unit": None}


INFO = "Disciplina che studia i calcolatori."


def rebuilt(d, casa=None, example="Torno a casa."):
    """The Italian Wiktionary of ANOTHER BUILD in the folder `d`: row 1 is informatica, where the fixture's row 1 is casa;
    casa is row 2 with the definition `casa`, or not there."""
    import dictdoor_harness
    import owndict
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "it.own.wiktionary.db")
    if os.path.exists(p):
        os.remove(p)
    w = owndict.Writer(p, "it")
    w.add({"word": "informatica", "pos": "noun", "page": "informatica", "senses": [{"gloss": INFO}]})
    if casa:
        w.add({"word": "casa", "pos": "noun", "page": "casa", "senses": [{"gloss": casa, "examples": [{"text": example}]}]})
    w.close(dictdoor_harness._meta("it.wiktionary", "Italian Wiktionary"))


def gloss_informatica(eid):
    """Its one sentence glossed in texts.STORE, its second chunk doubtful."""
    return texts.keep_sentence("it", "en", INFO, {"chunks": [
        {"fa": "Disciplina che studia", "en": "a discipline that studies"},
        {"fa": "i calcolatori.", "en": "the reckoners", "doubt": D.doubt(silent=True)}],
        "by": "parseh", "made": {"levels": ["dictionary"]}}, "dictionary:%s" % eid)


def run(**args):
    unit = args.pop("unit", None)
    got = syncjobs._run_review({"id": "j1", "unit": unit, "args": args}, lambda s: None)
    return got["result"]


@test("glosses: review: the computer prepares and takes in")
def _(t):
    me = Text(t)
    look = me.look
    unit = 'text:' + me.where
    r = run(surface='text', do='prepare', unit=unit, count=5)
    look.ok(os.path.isfile(os.path.join(r['folder'], 'chunks.jsonl')))
    look.has(r['folder'], r['request'])
    look.eq((r['chunks'], r['part']), (1, 'the whole text'))
    line = json.loads(open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8').readline())
    look.ok(re.search('has not written its answers yet', str(look.refused(syncjobs.JobFailed, run, surface='text', do='take', unit=unit))))
    answers(('text', me.where), [{'id': line['id'], 'fa': 'dorme.', 'en': 'sleeps', 'class': 'free'}])
    look.ok(re.search('not taken in yet', str(look.refused(syncjobs.JobFailed, run, surface='text', do='prepare', unit=unit, count=5))))
    r = run(surface='text', do='take', unit=unit)
    look.eq([c['after'] for c in r['changed']], [{'en': 'sleeps'}])
    look.eq(texts.sentence('it', 'en', 'Il gatto dorme.')['chunks'][1]['en'], 'sleeps')
    look.said(t, "the computer prepares and takes in")


@test("glosses: review: glosses that have not arrived are said")
def _(t):
    me = Text(t)
    look = me.look
    with mock.patch.object(texts, 'sentence', return_value=None):
        look.ok(re.search('have not reached .* yet', str(look.refused(syncjobs.JobFailed, run, surface='text', do='prepare', unit='text:' + me.where, count=5))))
    look.said(t, "glosses that have not arrived are said")


@test("glosses: review: the job brings the glosses this computer has not")
def _(t):
    me = Text(t)
    look = me.look
    _g, lent = SentDeviceDoor.ask(me, 'prepare', {'send_to': 'p', 'count': 5})
    recs = lent[0][1]['records']
    look.has(texts.sentence('it', 'en', 'Il gatto dorme.'), recs)
    look.lacks('records', SentDeviceDoor.ask(me, 'take', {'send_to': 'p'})[1][0][1])
    there = os.path.join(me.td, 'computer')
    shutil.copytree(texts.STORE, there, ignore=shutil.ignore_patterns('sentences'))
    with mock.patch.object(texts, 'STORE', there):
        look.ok(re.search('have not reached .* yet', str(look.refused(syncjobs.JobFailed, run, surface='text', do='prepare', unit='text:' + me.where, count=5))))
        look.eq(run(surface='text', do='prepare', unit='text:' + me.where, count=5, records=recs)['chunks'], 1)
        for x in recs:
            t.eq(texts.sentence('it', 'en', x['s']), x, "not the device's record as it is")
        texts.keep_sentence('it', 'en', 'Il gatto dorme.', {'chunks': [{'fa': 'Il gatto dorme.', 'en': 'mine'}], 'by': 'person'}, '')
        glossreview.keep_records('text', me.where, recs)
        look.eq(texts.sentence('it', 'en', 'Il gatto dorme.')['chunks'][0]['en'], 'mine')
    look.said(t, "the job brings the glosses this computer has not")


class SentEntry(Entry):

    def answer(self, folder):
        with open(os.path.join(folder, 'chunks.jsonl'), encoding='utf-8') as f:
            line = json.loads(f.readline())
        with open(os.path.join(folder, 'answers.jsonl'), 'w', encoding='utf-8') as f:
            f.write(json.dumps({'id': line['id'], 'fa': line['fa'], 'en': 'meant to be lived in', 'class': 'free'}) + '\n')
        return line['fa']

    def computer(self, casa=None):
        """What the device sends of casa; then this process is the computer: another build of the dictionary, no gloss."""
        job = {'surface': 'entry', 'where': self.where, 'count': 5, 'headword': glossreview.entry_headword(self.where), 'sentences': glossreview.entry_sentences(self.where), 'records': glossreview.stored_records('entry', self.where)}
        self.look.eq(job['headword'], 'casa')
        import lookup
        rebuilt(os.path.join(self.td, 'computer', 'dict'), casa)
        for mod, name, val in ((lookup, 'DICT_DIR', 'dict'), (texts, 'STORE', 'texts')):
            patched(mod, name, os.path.join(self.td, 'computer', val))
        self.t.eq(dictdoor.any_entry('it', self.eid)['headword'], 'informatica', "the row is not another word's")
        return job

    def there(self, job):
        """The job's review prepared and its answer taken in -> the folder; casa's gloss is the one corrected."""
        r = run(do='prepare', **job)
        self.look.eq(self.answer(r['folder']), 'destinato ad abitazione.')
        self.look.eq(len(run(do='take', **job)['changed']), 1)
        self.look.eq(texts.sentence('it', 'en', 'Edificio destinato ad abitazione.')['chunks'][1]['en'], 'meant to be lived in')
        return r['folder']


@test("glosses: review: another word in that row")
def _(t):
    me = SentEntry(t)
    look = me.look
    job = me.computer()
    look.ok(me.there(job) != glossreview.folder_of('entry', me.where))
    look.eq(texts.sentence('it', 'en', INFO), None)
    t.eq(glossreview.state('entry', me.where)['applied'], [], "casa's change listed on informatica's page")
    look.lacks('dictionary:%s' % me.eid, texts._index('it', 'en')['sources'])
    look.said(t, "another word in that row")


@test("glosses: review: another word in that row with a review of its own")
def _(t):
    me = SentEntry(t)
    look = me.look
    job = me.computer()
    was = gloss_informatica(me.eid)
    own = glossreview.prepare('entry', me.where, count=5)['folder']
    look.eq(me.answer(own), 'i calcolatori.')
    me.there(job)
    t.eq(texts.sentence('it', 'en', INFO), was, "the computer's own word was written")
    st = glossreview.state('entry', me.where)
    look.eq((st['asked'], st['waiting'], st['applied']), (1, 1, []))
    look.eq([x['fa'] for x in glossreview.take('entry', me.where)['changed']], ['i calcolatori.'])
    look.said(t, "another word in that row with a review of its own")


@test("glosses: review: the same entry in another row is that one")
def _(t):
    me = SentEntry(t)
    look = me.look
    job = me.computer('Edificio destinato ad abitazione.')
    row = next((x['id'] for x in dictdoor.search('it', 'casa')['groups'][0]['entries']))
    look.ok(row != me.eid)
    look.eq(me.there(job), glossreview.folder_of('entry', 'it/en/' + row))
    n, = [x['n'] for x in glossreview.state('entry', 'it/en/' + row)['applied']]
    glossreview.take_back('entry', 'it/en/' + row, n)
    look.said(t, "the same entry in another row is that one")


@test("glosses: review: the same word with another text is not that entry")
def _(t):
    me = SentEntry(t)
    look = me.look
    job = me.computer('Edificio per abitare.')
    folder = me.there(job)
    row = 'it/en/' + dictdoor.search('it', 'casa')['groups'][0]['entries'][0]['id']
    look.ok(folder != glossreview.folder_of('entry', row))
    t.eq(glossreview.state('entry', row)['applied'], [], 'a change of a text this entry has not')
    look.said(t, "the same word with another text is not that entry")


@test("glosses: review: an older device sends no headword")
def _(t):
    me = SentEntry(t)
    look = me.look
    job = me.computer('Edificio destinato ad abitazione.')
    job.pop('headword')
    folder = me.there(job)
    row = 'it/en/' + dictdoor.search('it', 'casa')['groups'][0]['entries'][0]['id']
    t.eq(folder, glossreview.folder_of('entry', row), "casa's page there does not find it by its sentences")
    look.eq(glossreview.state('entry', me.where)['applied'], [])
    look.said(t, "an older device sends no headword")


@test("glosses: review: a job never names a path")
def _(t):
    me = SentEntry(t)
    look = me.look
    for name in ('../x', 'entry-/../x', 'text-abc', ''):
        look.ok(re.search('no such entry', str(look.refused(syncjobs.JobFailed, run, surface='entry', do='prepare', where='it/en/sent.' + name, count=5))))
    look.said(t, "a job never names a path")


@test("glosses: review: the same entry in the same row is the computer s own")
def _(t):
    me = SentEntry(t)
    look = me.look
    r = run(surface='entry', do='prepare', where=me.where, count=5, headword='casa', sentences=glossreview.entry_sentences(me.where))
    look.eq(r['folder'], glossreview.folder_of('entry', me.where))
    look.said(t, "the same entry in the same row is the computer s own")


@test("glosses: review: the answers are taken in where the folder was prepared")
def _(t):
    me = SentEntry(t)
    look = me.look
    job = me.computer()
    r = run(do='prepare', **job)
    me.answer(r['folder'])
    rebuilt(os.path.join(me.td, 'computer', 'dict'), 'Edificio destinato ad abitazione.')
    look.eq(len(run(do='take', **job)['changed']), 1)
    look.said(t, "the answers are taken in where the folder was prepared")


@test("glosses: review: a dictionary given whole is refused there too")
def _(t):
    me = SentEntry(t)
    look = me.look
    import owndict
    job = me.computer()
    with mock.patch.object(owndict, 'whole_only', return_value=True):
        look.ok(re.search('given whole', str(look.refused(syncjobs.JobFailed, run, do='prepare', **job))))
    look.said(t, "a dictionary given whole is refused there too")


@test("glosses: review: an entry the computer does not have")
def _(t):
    me = SentEntry(t)
    look = me.look
    sents = glossreview.entry_sentences(me.where)
    with mock.patch.object(dictdoor, 'any_entry', return_value=None):
        look.ok(re.search('no such entry', str(look.refused(syncjobs.JobFailed, run, surface='entry', do='prepare', where=me.where, count=5))))
        r = run(surface='entry', do='prepare', where=me.where, count=5, sentences=sents)
        me.answer(r['folder'])
        look.eq(len(run(surface='entry', do='take', where=me.where, sentences=sents)['changed']), 1)
    look.eq(texts.sentence('it', 'en', 'Edificio destinato ad abitazione.')['chunks'][1]['en'], 'meant to be lived in')
    look.said(t, "an entry the computer does not have")


@test("glosses: review: the job on an entry brings the glosses this computer has not")
def _(t):
    me = SentEntry(t)
    look = me.look
    sents, recs = (glossreview.entry_sentences(me.where), glossreview.stored_records('entry', me.where))
    look.eq(len(recs), 2)
    with mock.patch.object(texts, 'STORE', os.path.join(me.td, 'computer')):
        look.ok(re.search('have not reached .* yet', str(look.refused(syncjobs.JobFailed, run, surface='entry', do='prepare', where=me.where, count=5, sentences=sents))))
        r = run(surface='entry', do='prepare', where=me.where, count=5, sentences=sents, records=recs + [None, {'s': 'x'}, {'s': 3, 'chunks': [{}]}, {'s': 'y', 'chunks': 'z'}])
        look.eq(r['chunks'], 1)
        for x in recs:
            t.eq(texts.sentence('it', 'en', x['s']), x, "not the device's record as it is")
        texts.keep_sentence('it', 'en', 'Torno a casa.', {'chunks': [{'fa': 'Torno a casa.', 'en': 'mine'}], 'by': 'person'}, '')
        glossreview.keep_records('entry', me.where, recs)
        look.eq(texts.sentence('it', 'en', 'Torno a casa.')['chunks'][0]['en'], 'mine')
    look.said(t, "the job on an entry brings the glosses this computer has not")


@test("glosses: review: the job says which entry")
def _(t):
    me = SentEntry(t)
    look = me.look
    for what in ('prepare', 'take'):
        _g, lent = SentDeviceDoor.ask(me, what, {'send_to': 'p', 'count': 5}, surface='entry', where=me.where)
        look.eq(lent[0][1]['headword'], 'casa')
        look.eq(lent[0][1]['sentences'], glossreview.entry_sentences(me.where))
        look.has('“casa”', lent[0][3])
    look.said(t, "the job says which entry")


# THE SAME COMPUTER, ITS DICTIONARY REBUILT with the rows in another order: casa, row 1, is row 2, and row 1 is
#     informatica.  A review and a kept translation stay with their word, and nothing of casa's is under informatica.


class SentRebuilt(Entry):
    CASA = 'Edificio destinato ad abitazione.'

    def rebuild(self, casa=CASA, **kw):
        rebuilt(os.path.join(self.td, 'dict'), casa, **kw)
        self.look.eq(dictdoor.any_entry('it', self.eid)['headword'], 'informatica')
        self.info = gloss_informatica(self.eid)
        if casa:
            self.now = dictdoor.search('it', 'casa')['groups'][0]['entries'][0]['id']
            self.look.ok(self.now != self.eid)

    def by_row(self, folder):
        """The review's folder as a0.8.7 filed it: by the row, with neither the word nor the dictionary in it."""
        home = os.path.dirname(folder)
        with open(os.path.join(home, 'state.json'), encoding='utf-8') as f:
            st = json.load(f)
        for k in ('source', 'word'):
            st.pop(k, None)
        with open(os.path.join(home, 'state.json'), 'w', encoding='utf-8') as f:
            json.dump(st, f)
        old = os.path.join(glossreview.STORE, 'entry-it-wiktionary-1-abc123')
        os.rename(home, old)
        return os.path.join(old, 'folder')

    def nothing_under_informatica(self):
        st = glossreview.state('entry', self.where)
        self.look.eq((st['folder'], st['asked'], st['waiting'], st['applied']), (None, 0, 0, []))
        r = glossreview.prepare('entry', self.where, count=5)
        with open(os.path.join(r['folder'], 'chunks.jsonl'), encoding='utf-8') as f:
            self.look.eq([json.loads(x)['fa'] for x in f], ['i calcolatori.'])

    def taken_in_under_casa(self, folder):
        where = 'it/en/' + self.now
        st = glossreview.state('entry', where)
        self.look.eq((st['folder'], st['asked'], st['waiting']), (folder, 1, 1))
        self.look.eq([x['fa'] for x in glossreview.take('entry', where)['changed']], ['destinato ad abitazione.'])
        self.look.eq(texts.sentence('it', 'en', self.CASA)['chunks'][1]['en'], 'meant to be lived in')
        self.look.eq(texts.sentence('it', 'en', INFO), self.info)
        self.look.eq(glossreview.state('entry', self.where)['applied'], [])
        n, = [x['n'] for x in glossreview.state('entry', where)['applied']]
        glossreview.take_back('entry', where, n)
        self.look.eq(texts.sentence('it', 'en', self.CASA)['chunks'][1]['en'], 'for a dwelling')

    def kept(self, eid):
        return {h: v['text'] for h, v in dictdoor.entry('it', eid, 'en')['kept']['translation'].items()}

    def keep(self):
        ss = dictdoor.entry('it', self.eid, 'en')['sentences']
        self.said = {x['hash']: 'T: ' + x['text'] for x in ss}
        self.look.eq(dictdoor.keep('it', self.eid, 'en', 'translation', {h: {'text': t} for h, t in self.said.items()}), 2)
        d = os.path.join(dictdoor.STORE, 'it')
        name, = os.listdir(d)
        return (d, name)


@test("glosses: review: answers waiting are taken in for their word")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    folder = glossreview.prepare('entry', me.where, count=5)['folder']
    SentEntry.answer(me, folder)
    me.rebuild()
    me.nothing_under_informatica()
    me.taken_in_under_casa(folder)
    look.said(t, "answers waiting are taken in for their word")


@test("glosses: review: a review a087 filed by the row")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    folder = me.by_row(glossreview.prepare('entry', me.where, count=5)['folder'])
    SentEntry.answer(me, folder)
    t.eq(glossreview.state('entry', me.where)['folder'], folder, 'not found before the rebuild')
    me.rebuild()
    me.nothing_under_informatica()
    me.taken_in_under_casa(folder)
    look.said(t, "a review a087 filed by the row")


@test("glosses: review: a review of an entry that is gone is in nobody s way")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    folder = me.by_row(glossreview.prepare('entry', me.where, count=5)['folder'])
    SentEntry.answer(me, folder)
    me.rebuild(casa=None)
    me.nothing_under_informatica()
    t.ok(os.path.isfile(os.path.join(folder, 'answers.jsonl')), "the person's folder was removed")
    look.said(t, "a review of an entry that is gone is in nobody s way")


@test("glosses: review: another line of the entry changed")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    folder = glossreview.prepare('entry', me.where, count=5)['folder']
    SentEntry.answer(me, folder)
    me.rebuild(example='Vado a casa.')
    me.nothing_under_informatica()
    me.taken_in_under_casa(folder)
    look.said(t, "another line of the entry changed")


@test("glosses: review: a device finds its job by the content")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    def key(where):
        asked = []
        with mock.patch.object(syncjobs, 'latest_asked', side_effect=lambda kind, also=None, **a: asked.append(a['key'])):
            SentDeviceDoor.ask(me, 'state', {'count': 5}, surface='entry', where=where)
        look.eq(len(set(asked)), 1)
        return asked[0]
    was = key(me.where)
    look.eq(SentDeviceDoor.ask(me, 'prepare', {'send_to': 'p'}, surface='entry', where=me.where)[1][0][1]['key'], was)
    me.rebuild()
    look.eq(key('it/en/' + me.now), was)
    t.ok(key(me.where) != was, "casa's job on informatica's page")
    look.said(t, "a device finds its job by the content")


@test("glosses: review: a job asked before the upgrade is not lost from the page")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    def rec(n, do, at, **a):
        return {'id': n, 'kind': 'review', 'state': 'waiting', 'at': at, 'asked_at': at, 'title': '', 'args': dict({'surface': 'entry', 'do': do, 'code': 'it', 'gloss': 'en'}, **a)}
    def shown(where):
        got, _l = SentDeviceDoor.ask(me, 'state', {'count': 5}, surface='entry', where=where)
        return [(got[k] or {}).get('id') for k in ('prepare_job', 'take_job')]
    ss = glossreview.entry_sentences(me.where)
    old = {'key': me.where, 'where': me.where, 'sentences': ss}
    asked = {'old': rec('old', 'prepare', 10, **old), 'other': rec('other', 'prepare', 20, **dict(old, sentences=['Altra frase.'])), 'source': rec('source', 'prepare', 30, **dict(old, where='it/en/it.altro:1'))}
    with mock.patch.object(syncjobs, '_doc', return_value={'asked': asked, 'doing': {}}):
        look.eq(shown(me.where), ['old', None])
        me.rebuild()
        now = 'it/en/' + me.now
        look.eq(shown(now), ['old', None])
        t.eq(shown(me.where), [None, None], "casa's job on informatica's page")
        asked['took'] = rec('took', 'take', 40, **old)
        asked['new'] = rec('new', 'prepare', 50, headword='casa', sentences=ss, where=now, key=glossreview.name_of('entry', now))
        t.eq(shown(now), ['new', 'took'], 'the newest of each, once')
        look.eq(shown(me.where), [None, None])
    look.said(t, "a job asked before the upgrade is not lost from the page")


@test("glosses: review: a kept translation is found after the rebuild")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    d, name = me.keep()
    me.rebuild()
    look.eq(me.kept(me.eid), {})
    look.eq(me.kept(me.now), me.said)
    look.eq(os.listdir(d), [name])
    look.said(t, "a kept translation is found after the rebuild")


@test("glosses: review: a translation a087 kept by the row")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    for before in (True, False):
        shutil.rmtree(dictdoor.STORE, ignore_errors=True)
        if before is False:
            import dictdoor_harness
            dictdoor_harness.fixture(os.path.join(me.td, 'dict'))
        d, name = me.keep()
        os.rename(os.path.join(d, name), os.path.join(d, 'it.wiktionary-1.json'))
        if before:
            look.eq(me.kept(me.eid), me.said)
        me.rebuild()
        t.eq(me.kept(me.eid), {}, "casa's translation under informatica")
        look.eq(me.kept(me.now), me.said)
        t.eq(os.listdir(d), [name], 'not moved to its own name')
        dictdoor.keep('it', me.eid, 'en', 'translation', {x['hash']: {'text': 'mine'} for x in dictdoor.entry('it', me.eid, 'en')['sentences']})
        look.eq(me.kept(me.now), me.said)
        look.eq(list(me.kept(me.eid).values()), ['mine'])
    look.said(t, "a translation a087 kept by the row")


@test("glosses: review: a kept translation of the lines that stayed")
def _(t):
    me = SentRebuilt(t)
    look = me.look
    d, name = me.keep()
    me.rebuild(casa='Edificio per abitare.')
    look.eq(list(me.kept(me.now).values()), ['T: Torno a casa.'])
    t.eq(len(os.listdir(d)), 2, 'what was kept of the line that changed is lost')
    look.has(name, os.listdir(d))
    look.eq(me.kept(me.eid), {})
    look.said(t, "a kept translation of the lines that stayed")


# serve.py's _review in the app: counted here, prepared and taken in there.


class SentDeviceDoor(Text):

    def ask(self, what, body=None, rows=(), where_=network.SELF, app=True, surface='text', where=None):
        said, lent = ([], [])
        h = mock.Mock(_where=lambda: where_, send_json=lambda d, code=200: said.append((d, code)), _lend=lambda *a: lent.append(a))
        h._review_sent = lambda *a: serve.Handler._review_sent(h, *a)
        with mock.patch.object(serve.appmode, 'on', return_value=app), mock.patch.object(syncjobs, 'who_can', return_value=list(rows)), mock.patch.object(syncjobs, 'switches', return_value={'send': True, 'accept': False}):
            serve.Handler._review(h, surface, where or self.where, what, body or {})
        return (said[0][0] if said else None, lent)


@test("glosses: review: the state counts here and names the computers")
def _(t):
    me = SentDeviceDoor(t)
    look = me.look
    got, _ = me.ask('state', {'count': 5}, [{'id': 'p', 'name': 'Study', 'can': True}])
    look.ok(got['ok'] and got['device'])
    look.eq((got['chunks'], got['sends']), (1, [{'id': 'p', 'name': 'Study'}]))
    look.lacks('nobody', got)
    here, _ = me.ask('state', {'count': 5}, app=False)
    folder = {'folder', 'request', 'asked', 'asked_part', 'waiting'}
    look.eq({k: v for k, v in here.items() if k not in folder}, {k: got.get(k) for k in here if k not in folder})
    got, _ = me.ask('state')
    look.eq(got['nobody']['why'], 'pair')
    look.eq([(l['id'], l['chunks']) for l in got['levels']], [('doubted', 1), ('odd', 1), ('all', 4)])
    look.said(t, "the state counts here and names the computers")


@test("glosses: review: the level travels and an older computer is offered the first alone")
def _(t):
    me = SentDeviceDoor(t)
    look = me.look
    _g, lent = me.ask('prepare', {'send_to': 'p', 'share': 1, 'level': 'all'})
    look.eq(lent[0][1]['level'], 'all')
    got, lent = me.ask('prepare', {'send_to': 'p', 'level': 'harsh'})
    t.eq(bool(got['ok'] or lent), False, 'a level there is not')
    _g, lent = me.ask('prepare', {'send_to': 'p'})
    look.eq(lent[0][1]['level'], 'doubted')
    r = run(surface='text', do='prepare', unit='text:' + me.where, share=1, level='all')
    look.eq((r['chunks'], r['level']), (4, 'all'))
    look.has('level: everything', r['request'])
    def who(kind, args):
        return [{'id': 'p', 'name': 'Study', 'can': syncjobs._need_review({'reviews': True}, args)}]
    with mock.patch.object(syncjobs, 'who_can', who), mock.patch.object(serve.appmode, 'on', return_value=True), mock.patch.object(syncjobs, 'switches', return_value={'send': True, 'accept': False}):
        said = []
        serve.Handler._review_sent(mock.Mock(send_json=lambda d, code=200: said.append(d)), 'text', me.where, 'state', {})
    look.eq(said[0]['sends'], [{'id': 'p', 'name': 'Study', 'doubted': True}])
    look.said(t, "the level travels and an older computer is offered the first alone")


@test("glosses: review: whose glosses a text s are")
def _(t):
    me = SentDeviceDoor(t)
    look = me.look
    look.eq(glossreview.line_said('text', me.where)['own'], 4)
    rec = dict(texts.sentence('it', 'en', 'Il gatto dorme.'), by='llm')
    with mock.patch.object(texts, 'sentence', return_value=rec):
        look.eq(glossreview.line_said('text', me.where)['own'], 0)
    look.said(t, "whose glosses a text s are")


@test("glosses: review: prepare and take are lent and nothing is made here")
def _(t):
    me = SentDeviceDoor(t)
    look = me.look
    for what in ('prepare', 'take'):
        _g, lent = me.ask(what, {'send_to': 'p', 'count': 5})
        (kind, args, _why, title, unit, body), = lent
        look.eq((kind, args['surface'], args['do'], unit), ('review', 'text', what, 'text:' + me.where))
        t.ok('where' not in args, "a path of this device's sent")
        look.ok(title)
        look.eq(body['send_to'], 'p')
    look.no(os.path.exists(glossreview.folder_of('text', me.where)))
    for what in ('open', 'back', 'remove'):
        look.no(me.ask(what)[0]['ok'])
    look.said(t, "prepare and take are lent and nothing is made here")


@test("glosses: review: another device s browser prepares it on this computer")
def _(t):
    me = SentDeviceDoor(t)
    look = me.look
    got, _ = me.ask('prepare', {'count': 5}, where_='lan', app=False)
    look.ok(got['ok'])
    look.ok(os.path.isdir(got['folder']))
    got, _ = me.ask('state', {'count': 5}, where_='lan', app=False)
    t.ok(got['on'], 'the computer the folder is on is not named')
    for what in ('open', 'back', 'remove'):
        got, _ = me.ask(what, {'n': 0}, where_='lan', app=False)
        look.no(got['ok'])
    d = glossreview.folder_of('text', me.where)
    line = json.loads(open(os.path.join(d, 'chunks.jsonl'), encoding='utf-8').readline())
    answers(('text', me.where), [{'id': line['id'], 'fa': 'dorme.', 'en': 'sleeps', 'class': 'free'}])
    look.ok(re.search('not taken in yet', str(look.refused(syncjobs.JobFailed, run, surface='text', do='prepare', unit='text:' + me.where, count=5, replace=True))))
    got, _ = me.ask('prepare', {'count': 5, 'replace': True}, where_='lan', app=False)
    look.has('not taken in yet', got.get('error') or '')
    got, _ = me.ask('take', where_='lan', app=False)
    look.eq([c['after'] for c in got['changed']], [{'en': 'sleeps'}])
    n = got['changed'][0]['n']
    look.no(me.ask('back', {'n': n}, where_='lan', app=False)[0]['ok'])
    look.eq(texts.sentence('it', 'en', 'Il gatto dorme.')['chunks'][1]['en'], 'sleeps')
    t.ok(me.ask('back', {'n': n}, app=False)[0]['ok'], "the computer's own page takes it back")
    look.said(t, "another device s browser prepares it on this computer")


@test("glosses: review: a device takes no review")
def _(t):
    look = Look()
    import appmode
    with mock.patch.object(appmode, 'on', lambda: True):
        look.no(syncjobs.can_here('review', {})[0])
    look.no(syncjobs.KINDS['review']['need']({}, {}))
    need = syncjobs.KINDS['review']['need']
    look.ok(need({'reviews': True}, {}))
    look.ok(need({'reviews': True}, {'level': 'doubted'}))
    t.eq(bool(need({'reviews': True}, {'level': 'odd'})), False, 'an older Parseh would prepare the doubtful alone')
    look.ok(need({'reviews': syncjobs.REVIEW_V}, {'level': 'all'}))
    t.eq(bool(need({'reviews': True}, {'surface': 'entry'})), False, 'an older Parseh takes its own row of that number')
    look.ok(need({'reviews': syncjobs.REVIEW_V}, {'surface': 'entry'}))
    look.said(t, "a device takes no review")
