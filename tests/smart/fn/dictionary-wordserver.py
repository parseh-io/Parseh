# SPDX-License-Identifier: GPL-3.0-or-later
"""The word line at the server: a lookup divided by a chunk's own words, and
the two routes that propose a line for a chunk that has none.

Standard library only, like the server.  The dictionaries are a few rows each,
built here the way tests/smoke.py builds one.  The server is serve.py on a
free port over plain http, with lib/lookup.py pointed at those dictionaries
before serve.py imports it, so nothing is written under dict/; a fixture book
and two fixture videos are parked on the shelf for the length of the class,
under names no real one has, and taken off again.

Under the machine's python3 the analyzers are not importable, and a proposal
must say so: `available: false`, no words.  Under the ilya-frank environment
the proposal must rejoin its text instead.
"""
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile

import door
from fn import test
import languages
import lookup
import scene
import wordline
import words

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


ROOT = str(door.ROOT)


LIB = os.path.join(ROOT, "lib")


FIX = os.path.join(ROOT, "tests", "fixtures")


def _dict(path, code, rows):
    """tests/smoke.py's _fixture_dict: `rows` is [(headword, translit, pos,
    senses, [(form, note), ...])], each form written as spelt and folded."""
    c = lookup.create(path)
    for head, tr, pos, senses, forms in rows:
        cur = c.execute("INSERT INTO entry (headword, translit, pos, sense) "
                        "VALUES (?,?,?,?)", (head, tr, pos, "\n".join(senses)))
        for form, note in [(head, "")] + list(forms):
            for v in {form, form.casefold()}:
                c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)",
                          (v, cur.lastrowid, note))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                  [("lang", code), ("source", "a fixture"), ("licence", "none")])
    c.commit()
    c.close()


def _build(where):
    _dict(os.path.join(where, "ja.db"), "ja", [
        ("お爺さん", "ojiisan", "noun", ["grandfather"], []),
        ("と", "to", "particle", ["and"], []),
        ("住む", "sumu", "verb", ["to live, to dwell"], []),
        ("居る", "iru", "verb", ["to be"], [("いました", "polite past")]),
        ("子供", "kodomo", "noun", ["a child"], []),
        ("の", "no", "particle", ["of"], []),
    ])
    _dict(os.path.join(where, "zh.db"), "zh", [
        ("我", "wǒ", "pron", ["I"], []),
        ("要", "yào", "verb", ["to want"], []),
        ("一", "yī", "num", ["one"], []),
        ("杯", "bēi", "noun", ["a cup"], []),
        ("一杯", "yībēi", "phrase", ["a cup of"], []),
        ("茶", "chá", "noun", ["tea"], []),
    ])


def _said(r):
    return [w["word"] for w in r["words"]]


def _forget():
    for conn, _stamp in (getattr(lookup._CONNS, "map", None) or {}).values():
        if conn is not None:
            conn.close()
    lookup._CONNS.map = {}


ZH_LINE = "我(wǒ) 要(yào) 一(yì) 杯(bēi) 茶(chá)"


# Colloquial -e uses the ordinary dictionary route, with safe fallbacks.


class PersianCopulaLookUpTests:

    def __init__(self, t):
        self.t = t
        back(languages, lookup, wordline, words)
        t.door()
        self.dict_path = os.path.join(str(t.tmp), 'fa.db')
        _dict(self.dict_path, 'fa', [('کوچیک', '', 'adj', ['small'], []), ('کتاب', '', 'noun', ['book'], []), ('خسته', '', 'adj', ['tired'], []), ('دانشجو', '', 'noun', ['student'], []), ('اینجا', '', 'adv', ['here'], []), ('پریدن', '', 'verb', ['jump'], [(form, 'present') for form in ('میپرد', 'میپرند', 'میپرید', 'نمیپرد', 'نمیپرند', 'نمیپرید')]), ('آمدن', '', 'verb', ['come'], [('میآد', 'colloquial present')]), ('دید', '', 'verb', ['saw'], []), ('در', '', 'prep', ['in'], []), ('نام', '', 'name', ['a name'], []), ('ب', '', 'noun', ['a fixture one-letter stem'], [])])
        was = lookup.DICT_DIR
        lookup.DICT_DIR = str(t.tmp)
        _forget()

        def restore():
            _forget()
            lookup.DICT_DIR = was

    def row(self, word):
        return lookup.look_up('fa', word)['words'][0]


@test("dictionary: words' doors: colloquial copula reaches existing stem")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    for word in ('کوچیکه', 'کوچیکه،', 'کوچیک\u200cه', 'کُوچیکه'):
        row = me.row(word)
        look.eq([h['headword'] for h in row['hits']], ['کوچیک'])
        look.eq(row['word'], word)
        look.eq(row['kind'], 'spoken')
        look.has('copula', row['via'])
        spoken = row['hits'][0]['spoken']
        look.eq(spoken['as'], 'کوچیک است')
        look.eq([p['role'] for p in spoken['pieces']], ['copula'])
    look.eq(me.row('کتابه')['hits'][0]['headword'], 'کتاب')
    look.said(t, "colloquial copula reaches existing stem")


@test("dictionary: words' doors: direct entry still wins")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    with sqlite3.connect(me.dict_path) as c:
        cur = c.execute('INSERT INTO entry (headword, pos, sense) VALUES (?,?,?)', ('کوچیکه', 'adj', 'the exact fixture form'))
        c.execute('INSERT INTO form (form, entry_id) VALUES (?,?)', ('کوچیکه', cur.lastrowid))
    _forget()
    row = me.row('کوچیکه')
    look.eq([h['headword'] for h in row['hits']], ['کوچیکه'])
    look.eq(row['kind'], 'surface')
    look.said(t, "direct entry still wins")


@test("dictionary: words' doors: short or non nominal stems do not count as copulas")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    for word in ('به', 'دیده', 'دره', 'نامه'):
        look.eq(me.row(word)['hits'], [])
    look.said(t, "short or non nominal stems do not count as copulas")


@test("dictionary: words' doors: copula route does not peel its stem again")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    routes = lookup._routes('نکوچیکه', languages.get('fa'))
    copula_routes = [r for r in routes if 'copula -e' in r.how]
    look.ok(copula_routes)
    look.no(any(('copula -e taken off, then' in r.how for r in routes)))
    look.no(any((', then the colloquial copula -e' in r.how for r in routes)))
    look.eq(me.row('نکوچیکه')['hits'], [])
    look.eq(me.row('زکوچیکه')['hits'], [])
    look.said(t, "copula route does not peel its stem again")


@test("dictionary: words' doors: nominal copula paradigms and vowel hosts")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    for base, endings in (('کوچیک', ('م', 'ی', 'ه', 'یم', 'ید', 'ند', 'ین', 'ن')), ('خسته', ('ام', 'ای', 'ایم', 'اید', 'اند', 'ست')), ('دانشجو', ('ییم', 'یید', 'ست')), ('اینجا', ('ست',))):
        for ending in endings:
            row = me.row(base + ending)
            look.eq([h['headword'] for h in row['hits']], [base])
    t.eq(me.row('کوچیکست')['hits'], [], 'contracted -st needs a vowel-ending host')
    look.said(t, "nominal copula paradigms and vowel hosts")


@test("dictionary: words' doors: ordered nominal combinations")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    for base, forms in (('کتاب', ('کتابمونه', 'کتابمونن', 'کتابامون', 'کتابامونه', 'کتابهامونه', 'کتابهایمونه')), ('کوچیک', ('کوچیکتره', 'کوچیکترینشونه'))):
        for word in forms:
            look.eq([h['headword'] for h in me.row(word)['hits']], [base])
    look.eq(lookup.MAX_PEEL, 2)
    look.said(t, "ordered nominal combinations")


@test("dictionary: words' doors: nominal guards and order are not bypassed")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    for word in ('دیده', 'دیدین', 'دیدن', 'نامه', 'درن', 'نکوچیکین', 'نکوچیکن', 'کوچیکهتر', 'کوچیکهه', 'کتابمونهاه', 'زززززین'):
        look.eq(me.row(word)['hits'], [])
    for word in ('دیده', 'درن', 'کتابا'):
        look.no(lookup._is_word(lookup._conn('fa'), word, languages.get('fa')))
    hits = me.row('کتابا')['hits']
    look.eq([h['headword'] for h in hits], ['کتاب'])
    look.ok(all((h.get('spoken') for h in hits)))
    look.said(t, "nominal guards and order are not bypassed")


@test("dictionary: words' doors: spoken verbs require an attested full verb form")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    for word in ('میپره', 'میپرن', 'میپرین', 'نمیپره', 'نمیپرن', 'نمیپرین'):
        look.eq([h['headword'] for h in me.row(word)['hits']], ['پریدن'])
    for word in ('میاد', 'نمیاد'):
        look.eq([h['headword'] for h in me.row(word)['hits']], ['آمدن'])
    for word in ('پره', 'میززززه', 'میززززین', 'نمیززززن'):
        look.eq(me.row(word)['hits'], [])
    look.said(t, "spoken verbs require an attested full verb form")


@test("dictionary: words' doors: all direct forms still have precedence")
def _(t):
    me = PersianCopulaLookUpTests(t)
    look = Look()
    with sqlite3.connect(me.dict_path) as c:
        for word in ('کوچیکین', 'کوچیکن', 'کتابمونه', 'کوچیکتره', 'میاد'):
            cur = c.execute('INSERT INTO entry (headword, pos, sense) VALUES (?,?,?)', (word, 'name', 'the exact fixture form'))
            c.execute('INSERT INTO form (form, entry_id) VALUES (?,?)', (word, cur.lastrowid))
    _forget()
    for word in ('کوچیکین', 'کوچیکن', 'کتابمونه', 'کوچیکتره', 'میاد'):
        look.eq([h['headword'] for h in me.row(word)['hits']], [word])
        look.eq(me.row(word)['kind'], 'surface')
    look.said(t, "all direct forms still have precedence")


# lookup.look_up, handed a chunk's own words.


class LookUpTests:

    def __init__(self, t):
        self.t = t
        back(languages, lookup, wordline, words)
        t.door()
        _build(str(t.tmp))
        lookup.DICT_DIR = str(t.tmp)
        _forget()


@test("dictionary: words' doors: a word nobody can place is not cut again")
def _(t):
    me = LookUpTests(t)
    look = Look()
    given = [{'word': '住んでいました', 'lemmas': []}]
    r = lookup.look_up('ja', '住んでいました', pieces=given)
    t.eq(_said(r), ['住んで', 'いました'], "a model's piece is cut again where the rules account for it")
    r = lookup.look_up('ja', '住んでいました', pieces=given, authoritative=True)
    look.eq(_said(r), ['住んでいました'])
    look.eq(r['words'][0]['hits'], [])
    look.eq(r['words'][0]['i'], 0)
    look.said(t, "a word nobody can place is not cut again")


@test("dictionary: words' doors: one row per piece in order")
def _(t):
    me = LookUpTests(t)
    look = Look()
    given = [{'word': w} for w in ('子供', 'と', '子供', 'の')]
    r = lookup.look_up('ja', '子供と子供の', pieces=given, authoritative=True)
    look.eq(_said(r), ['子供', 'と', '子供', 'の'])
    look.eq([w['i'] for w in r['words']], [0, 1, 2, 3])
    look.ok(r['words'][2]['hits'])
    look.ok(r['words'][0] is not r['words'][2])
    look.eq(r['words'][0]['hits'], r['words'][2]['hits'])
    r = lookup.look_up('ja', '子供と子供の', pieces=given)
    t.eq(_said(r), ['子供', 'と', 'の'], 'without the flag a word is given once')
    look.ok(all(('i' not in w for w in r['words'])))
    look.said(t, "one row per piece in order")


@test("dictionary: words' doors: a piece of no letters keeps its place")
def _(t):
    me = LookUpTests(t)
    look = Look()
    given = [{'word': '子供'}, {'word': '、'}, {'word': ''}, {'word': 'の'}]
    r = lookup.look_up('ja', '子供、の', pieces=given, authoritative=True)
    look.eq(_said(r), ['子供', '、', '', 'の'])
    look.eq([w['i'] for w in r['words']], [0, 1, 2, 3])
    look.eq(r['words'][1], {'word': '、', 'hits': [], 'via': '', 'tried': [], 'kind': '', 'i': 1})
    look.eq(_said(lookup.look_up('ja', '子供、の', pieces=given)), ['子供', 'の'])
    look.said(t, "a piece of no letters keeps its place")


@test("dictionary: words' doors: the cap is far above a cuts")
def _(t):
    me = LookUpTests(t)
    look = Look()
    distinct = [{'word': '語%d' % k} for k in range(30)]
    look.eq(len(lookup.look_up('ja', 'x', pieces=distinct)['words']), 24)
    r = lookup.look_up('ja', 'x', pieces=distinct, authoritative=True)
    look.eq(len(r['words']), 30)
    r = lookup.look_up('ja', 'x', pieces=[{'word': 'と'}] * (lookup.MAX_OWN_WORDS + 50), authoritative=True)
    look.eq(len(r['words']), lookup.MAX_OWN_WORDS)
    look.eq(r['words'][-1]['i'], lookup.MAX_OWN_WORDS - 1)
    look.said(t, "the cap is far above a cuts")


@test("dictionary: words' doors: spellings offered are still tried")
def _(t):
    me = LookUpTests(t)
    look = Look()
    r = lookup.look_up('ja', 'おじいさんと', authoritative=True, pieces=[{'word': 'おじいさん', 'lemmas': ['お爺さん']}, {'word': 'と'}])
    look.eq(r['words'][0]['hits'][0]['headword'], 'お爺さん')
    look.has('under お爺さん', r['words'][0]['via'])
    look.said(t, "spellings offered are still tried")


@test("dictionary: words' doors: the division is the documents and not longest match")
def _(t):
    me = LookUpTests(t)
    look = Look()
    look.eq(_said(lookup.look_up('zh', '我要一杯茶')), ['我', '要', '一杯', '茶'])
    given = [{'word': s} for s, _r in wordline.parse(ZH_LINE)]
    r = lookup.look_up('zh', '我要一杯茶', pieces=given, authoritative=True)
    look.eq(_said(r), ['我', '要', '一', '杯', '茶'])
    look.ok(all((w['hits'] for w in r['words'])))
    look.said(t, "the division is the documents and not longest match")


@test("dictionary: words' doors: no pieces is no rows")
def _(t):
    me = LookUpTests(t)
    look = Look()
    look.eq(lookup.look_up('ja', '子供の', pieces=[], authoritative=True)['words'], [])
    look.eq(_said(lookup.look_up('ja', '子供の', pieces=[])), ['子供', 'の'])
    look.said(t, "no pieces is no rows")


@test("dictionary: words' doors: no dictionary is still none")
def _(t):
    me = LookUpTests(t)
    look = Look()
    look.eq(lookup.look_up('fa', 'کتاب'), None)
    look.eq(lookup.look_up('fa', 'کتاب', pieces=[{'word': 'کتاب'}], authoritative=True), None)
    look.said(t, "no dictionary is still none")


@test("dictionary: words' doors: without the flag nothing changes")
def _(t):
    me = LookUpTests(t)
    look = Look()
    for code, text, pieces in (('ja', 'おじいさんと', None), ('ja', '住んでいました。', None), ('ja', '子供と子供', [{'word': '子供'}, {'word': '子供'}]), ('zh', '我要一杯茶', None)):
        a = lookup.look_up(code, text, pieces=pieces)
        b = lookup.look_up(code, text, pieces=pieces, authoritative=False)
        look.eq(json.dumps(a, ensure_ascii=False), json.dumps(b, ensure_ascii=False))
        look.ok(all(('i' not in w for w in a['words'])))
    look.said(t, "without the flag nothing changes")


def _snapshot(d):
    out = []
    for top, dirs, files in os.walk(d):
        for name in sorted(dirs + files):
            p = os.path.join(top, name)
            st = os.stat(p)
            out.append((os.path.relpath(p, d), st.st_size, st.st_mtime_ns))
    return sorted(out)


def _serve_constant(name):
    import serve
    return getattr(serve, name)


# The book's and the video's doors, through a running serve.py.


class ServerTests:

    def __init__(self, t):
        self.t = t
        back(languages, lookup, wordline, words)
        t.door()
        self.look = Look()
        self.door = t.door()
        root = self.door.tree / 'root'
        self.reader, self.vid, self.vid_fa = '/books/japanese/mini-ja/reader/', 'zH8cN2hA6nZ', 'fA6bK2mQ8sT'
        self.book, self.video = str(root / 'books/japanese/mini-ja'), str(root / 'youtube/videos/chinese' / self.vid)
        shutil.copytree(os.path.join(FIX, 'books', 'japanese', 'mini-ja'), self.book, ignore=shutil.ignore_patterns('reader'))
        shutil.copytree(os.path.join(FIX, 'videos', 'chinese', self.vid), self.video)
        shutil.copytree(os.path.join(FIX, 'videos', 'persian', self.vid_fa), root / 'youtube/videos/persian' / self.vid_fa)
        _build(str(t.tmp / 'few'))
        lookup.DICT_DIR = str(t.tmp / 'few')

    def post(self, path, body):
        r = self.door.post(path, body)
        self.t.eq('Traceback' in r.printed, False, 'nothing of the server goes wrong on the way')
        return r.status, r.json

    def assertProposal(self, status, j, text, code, door):
        self.look.eq(status, 200)
        self.look.eq(set(j), {'ok', 'words', 'available', 'python', 'why'})
        self.look.ok(j['ok'] is True)
        self.look.eq(os.path.realpath(j['python']), os.path.realpath(sys.executable))
        if words.available(code):
            self.look.ok(j['available'] is True)
            self.t.eq(j['why'], '', 'nothing to explain where it proposes')
            errors, _ = wordline.check(text, j['words'], languages.get(code), door=door)
            self.look.ok(j['words'])
            self.look.eq(errors, [])
        else:
            self.look.ok(j['available'] is False)
            self.t.ok(j['why'], 'where it cannot propose, it says why (6.12)')
            self.look.eq(j['words'], '')

    def said(self, path, body):
        status, j = self.post(path, body)
        self.look.eq(status, 200)
        self.look.ok(j.get('available') is True)
        return ([w['word'] for w in j['words']], j['words'])


@test("dictionary: words' doors: the wordline script is served")
def _(t):
    me = ServerTests(t)
    look = me.look
    r = me.door.get('/lib/wordline.js')
    look.eq(r.status, 200)
    look.has('ParsehWordline', r.text)
    look.said(t, "the wordline script is served")


@test("dictionary: words' doors: a book proposes a line")
def _(t):
    me = ServerTests(t)
    look = me.look
    text = 'むかしむかし、山へ柴刈りに。'
    status, j = me.post(me.reader + '__words/propose', {'text': text})
    me.assertProposal(status, j, text, 'ja', wordline.BOOK)
    status, j = me.post(me.reader + '__words/propose', {'text': ''})
    look.eq((status, j['words']), (200, ''))
    look.said(t, "a book proposes a line")


@test("dictionary: words' doors: a video proposes a line")
def _(t):
    me = ServerTests(t)
    look = me.look
    text = '我要一杯茶'
    status, j = me.post('/youtube/api/words', {'video': me.vid, 'text': text})
    me.assertProposal(status, j, text, 'zh', wordline.VIDEO)
    look.said(t, "a video proposes a line")


@test("dictionary: words' doors: the chunks reading reads the proposed words")
def _(t):
    me = ServerTests(t)
    look = me.look
    text, kana = ('私は毎朝コーヒーを飲みます', 'わたしはまいあさコーヒーをのみます')
    status, j = me.post(me.reader + '__words/propose', {'text': text, 'reading': kana})
    look.eq(status, 200)
    if j['available']:
        look.has('私(わたし)', j['words'])
    else:
        look.eq(j['words'], '')
    longest = _serve_constant('PROPOSE_TEXT')
    for path, extra in ((me.reader + '__words/propose', {}), ('/youtube/api/words', {'video': me.vid})):
        for bad in (5, ['や'], {'r': 'や'}, 'や' * (8 * longest + 1)):
            status, j = me.post(path, dict(extra, text='山', reading=bad))
            look.eq(status, 400)
            look.ok(j.get('ok') is False)
    look.said(t, "the chunks reading reads the proposed words")


@test("dictionary: words' doors: a language without words proposes none")
def _(t):
    me = ServerTests(t)
    look = me.look
    status, j = me.post('/youtube/api/words', {'video': me.vid_fa, 'text': 'سلام'})
    look.eq(status, 200)
    look.eq((j['ok'], j['available'], j['words']), (True, False, ''))
    look.said(t, "a language without words proposes none")


@test("dictionary: words' doors: a proposal refuses what is not a chunks text")
def _(t):
    me = ServerTests(t)
    look = me.look
    longest = _serve_constant('PROPOSE_TEXT')
    for path, extra in ((me.reader + '__words/propose', {}), ('/youtube/api/words', {'video': me.vid})):
        for bad in ({}, {'text': None}, {'text': 5}, {'text': ['山']}, {'text': '山' * (longest + 1)}):
            status, j = me.post(path, dict(extra, **bad))
            look.eq(status, 400)
            look.ok(j.get('ok') is False)
        status, j = me.post(path, b'[1]')
        look.eq(status, 400)
    for vid in ('noSuchVideoHere', 7, None):
        status, j = me.post('/youtube/api/words', {'video': vid, 'text': '茶'})
        look.eq(status, 404)
    status, j = me.post('/books/japanese/mini-none/reader/__words/propose', {'text': '山'})
    look.eq(status, 404)
    look.said(t, "a proposal refuses what is not a chunks text")


@test("dictionary: words' doors: a proposal writes nothing")
def _(t):
    me = ServerTests(t)
    look = me.look
    before = (_snapshot(me.book), _snapshot(me.video))
    me.post(me.reader + '__words/propose', {'text': '山へ柴刈りに'})
    me.post('/youtube/api/words', {'video': me.vid, 'text': '我要一杯茶'})
    look.eq((_snapshot(me.book), _snapshot(me.video)), before)
    look.said(t, "a proposal writes nothing")


@test("dictionary: words' doors: a books lookup takes the chunks words")
def _(t):
    me = ServerTests(t)
    look = me.look
    path, text = (me.reader + '__lookup', '住んでいました。')
    got, rows = me.said(path, {'text': text})
    look.eq(got, ['住んで', 'いました'])
    look.ok(all(('i' not in w for w in rows)))
    got, rows = me.said(path, {'text': text, 'words': '住んでいました(すんでいました) 。'})
    look.eq(got, ['住んでいました'])
    look.eq([w['i'] for w in rows], [0])
    for bad in ('住んで(すんで)いました 。', '住んでいました(すんでいました', '', '  ', 5, ['住んでいました']):
        got, rows = me.said(path, {'text': text, 'words': bad})
        look.eq(got, ['住んで', 'いました'])
        look.ok(all(('i' not in w for w in rows)))
    line = '「 子供(こども) 、 と 子供(こども) 」'
    got, rows = me.said(path, {'text': '「子供、と子供」', 'words': line})
    look.eq(got, ['子供', 'と', '子供'])
    look.eq([w['i'] for w in rows], [1, 3, 4])
    look.eq([wordline.parse(line)[w['i']][0] for w in rows], got)
    look.ok(rows[2]['hits'])
    got, rows = me.said(path, {'text': '、。', 'words': '、 。'})
    look.eq(got, [])
    cap = _serve_constant('LOOKUP_TEXT')
    got, rows = me.said(path, {'text': 'と' * 500, 'words': ' '.join(['と'] * 500)})
    look.eq(len(got), cap)
    got, rows = me.said(path, {'text': '𠮟' * 500, 'words': ' '.join(['𠮟'] * 500)})
    look.eq(len(got), cap)
    look.eq(rows[-1]['i'], cap - 1)
    got, rows = me.said(path, {'text': 'と' * 3, 'words': 'と ' * 20001})
    look.eq(got, ['と'])
    look.ok(all(('i' not in w for w in rows)))
    look.said(t, "a books lookup takes the chunks words")


@test("dictionary: words' doors: a videos lookup takes the chunks words")
def _(t):
    me = ServerTests(t)
    look = me.look
    body = {'video': me.vid, 'text': '我要一杯茶'}
    got, _rows = me.said('/youtube/api/lookup', body)
    look.eq(got, ['我', '要', '一杯', '茶'])
    got, rows = me.said('/youtube/api/lookup', dict(body, words=ZH_LINE))
    look.eq(got, ['我', '要', '一', '杯', '茶'])
    look.eq([w['i'] for w in rows], [0, 1, 2, 3, 4])
    look.said(t, "a videos lookup takes the chunks words")


