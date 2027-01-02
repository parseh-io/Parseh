# SPDX-License-Identifier: GPL-3.0-or-later
"""What the pages say that they did not before (a0.6.3, lane J2): TO-DO 6.11, 6.12, 6.19, 7.6, 10.7.

The answers the pages read, asked of the modules behind them; tests/pages_say.mjs drives the pages.
"""
from pathlib import Path
from unittest.mock import patch
import shutil
import sys
import tempfile

import anki_store
import books
import chunker
import draft
import door
from fn import test
import languages
import lookup
import make_index
import scene
import web
import segmenter
import ytpages

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


ROOT = door.ROOT


SENTENCE = {
    'fa': 'من دیروز با دوستم به کتابخانه‌ی بزرگ شهر رفتم و چند کتاب خریدم.',
    'ar': 'ذهبت أمس مع صديقي إلى المكتبة الكبيرة في المدينة واشتريت بعض الكتب.',
    'it': 'Ieri sono andato con il mio amico alla grande biblioteca della città e ho comprato alcuni libri.',
    'ja': '昨日友達と一緒に町の大きな図書館へ行って本を何冊か買いました。',
    'fr': 'Hier je suis allé avec mon ami à la grande bibliothèque de la ville et j’ai acheté quelques livres.',
    'de': 'Gestern bin ich mit meinem Freund in die große Bibliothek der Stadt gegangen und habe Bücher gekauft.',
    'tr': 'Dün arkadaşımla şehrin büyük kütüphanesine gittim ve birkaç kitap aldım.',
    'en': 'Yesterday I went with my friend to the big library of the town and bought some books.',
    'hi': 'कल मैं अपने दोस्त के साथ शहर के बड़े पुस्तकालय गया और कुछ किताबें खरीदीं।',
    'es': 'Ayer fui con mi amigo a la gran biblioteca de la ciudad y compré algunos libros.',
    'zh': '昨天我和朋友一起去了城里的大图书馆买了几本书。',
    'ca': 'Ahir vaig anar amb el meu amic a la gran biblioteca de la ciutat i vaig comprar uns llibres.',
}


# 6.11: "sense groups" asked, one chunk per sentence given -- the answer says which was USED, and why.


@test("languages: what the pages say: every language has a sentence here")
def _(t):
    look = Look()
    look.eq(set(SENTENCE), {c for c in __import__('json').loads(Path(languages.REGISTRY).read_text(encoding='utf-8')) if not c.startswith('_')})
    look.said(t, "every language has a sentence here")


@test("languages: what the pages say: every language without a dictionary")
def _(t):
    look = Look()
    with patch.object(lookup, 'available', lambda code: False):
        for code, text in SENTENCE.items():
            r = draft.book_from_text(text, code, 'T', how='phrase')
            t.eq(r['how'], 'phrase', 'the way asked is still said')
            cut = chunker.chunk(text, code, 'phrase')
            if len(cut) == 1:
                look.eq(r['how_used'], 'sentence')
                look.has('every sentence stayed one chunk', r['cut_note'])
                look.has(languages.get(code).name, r['cut_note'])
                look.has('Settings → Reading help', r['cut_note'])
            else:
                look.eq(r['how_used'], 'phrase')
    look.said(t, "every language without a dictionary")


@test("languages: what the pages say: the six without word lists say why")
def _(t):
    look = Look()
    with patch.object(lookup, 'available', lambda code: False):
        for code in ('fr', 'de', 'es', 'ca', 'hi', 'ar'):
            why = chunker.phrase_short(code)
            look.has('no %s dictionary is installed' % languages.get(code).name, why)
        for code in ('fa', 'it', 'en', 'tr', 'ja', 'zh'):
            t.eq(chunker.phrase_short(code), '', 'its own lists (or rules) cut it')
    look.said(t, "the six without word lists say why")


@test("languages: what the pages say: an arabic variety is asked by its own key")
def _(t):
    look = Look()
    with patch.object(lookup, 'available', lambda code: False):
        r = draft.book_from_text(SENTENCE['ar'], 'ar', 'T', how='phrase', variety='egy')
        look.eq(r['how_used'], 'sentence')
        look.has('Arabic', r['cut_note'])
    look.said(t, "an arabic variety is asked by its own key")


@test("languages: what the pages say: a dictionary answers the why")
def _(t):
    look = Look()
    with patch.object(lookup, 'available', lambda code: True):
        look.eq(chunker.phrase_short('de'), '')
    look.said(t, "a dictionary answers the why")


@test("languages: what the pages say: one chunk per sentence asked says nothing")
def _(t):
    look = Look()
    r = draft.book_from_text(SENTENCE['de'], 'de', 'T', how='sentence')
    look.eq((r['how_used'], r['cut_note']), ('sentence', ''))
    look.said(t, "one chunk per sentence asked says nothing")


@test("languages: what the pages say: a video and more text answer the same")
def _(t):
    look = Look()
    with patch.object(lookup, 'available', lambda code: False):
        v = draft.video_from_transcript('0:00\n' + SENTENCE['es'] + '\n0:05\n' + SENTENCE['es'] + '\n', 'es', video_id='abcdefghijk', how='phrase')
        look.eq(v['how_used'], 'sentence')
        look.has('Spanish', v['cut_note'])
    look.said(t, "a video and more text answer the same")


# 6.19: a book's card says how far its glossing has come, from two numbers its reader carries.


class BookCardGlossing:

    def __init__(self, t):
        self.t = t
        back(anki_store, books, chunker, draft, languages, lookup, make_index, segmenter, ytpages)
        t.door()
        self.look = Look()

    def build(self, book_dir):
        self.look.eq(scene.LOADED['glosses-pages'].rebuild(book_dir), {'ok': True, 'error': ''})
        return make_index.stats(books.Book(str(book_dir)))


@test("languages: what the pages say: a draft and a glossed book")
def _(t):
    me = BookCardGlossing(t)
    look = me.look
    with tempfile.TemporaryDirectory() as td:
        got = draft.book_from_text(SENTENCE['de'] + chr(10) * 2 + SENTENCE['de'], 'de', 'Zwei', into=td)
        st = me.build(got['dir'])
        look.eq((st['glossed'], st['glossable']), (0, got['chunks']))
        tag = ''.join(make_index.gloss_tag(st, 'german/zwei'))
        look.has('0 of %d chunks glossed' % got['chunks'], tag)
        look.has('data-book="german/zwei"', tag)
        fa = Path(td) / 'persian' / 'mini-fa'
        shutil.copytree(ROOT / 'tests' / 'fixtures' / 'books' / 'persian' / 'mini-fa', fa)
        st = me.build(fa)
        look.ok(st['glossable'] > 0)
        look.eq(st['glossed'], st['glossable'])
        look.has('>%d chunks glossed<' % st['glossable'], ''.join(make_index.gloss_tag(st)))
    look.said(t, "a draft and a glossed book")


@test("languages: what the pages say: a reader built before says nothing")
def _(t):
    me = BookCardGlossing(t)
    look = me.look
    look.eq(make_index.gloss_tag({'built': True, 'chunks': 12, 'subs': 3}), [])
    look.said(t, "a reader built before says nothing")


# 7.6: the oEmbed answer, and which of two reasons it has none: no network, or YouTube said no.


class StartItEmptyFetches:

    def __init__(self, t):
        self.t = t
        back(anki_store, books, chunker, draft, languages, lookup, make_index, segmenter, ytpages)
        t.door()
        self.look = Look()

    def answer(self, said=b'{"title": "T", "author_name": "C"}', after=0):
        web.answers((r'^https://www\.youtube\.com/oembed\?url=.*abcdefghijk&format=json$', said, after))
        return ytpages.oembed_why('abcdefghijk')


@test("languages: what the pages say: the three answers")
def _(t):
    me = StartItEmptyFetches(t)
    look = me.look
    import urllib.error

    def gone(url, _data):
        raise urllib.error.HTTPError(url, 404, 'Not Found', None, None)
    look.eq(me.answer(), ({'title': 'T', 'channel': 'C'}, ''))
    look.eq(me.answer(web.REFUSED), ({}, 'offline'))
    look.eq(me.answer(web.SILENT), ({}, 'offline'))
    look.eq(me.answer(gone), ({}, 'refused'))
    look.eq(me.answer(b'{}'), ({}, 'refused'))
    look.said(t, "the three answers")


@test("languages: what the pages say: each reason is said")
def _(t):
    me = StartItEmptyFetches(t)
    look = me.look
    for why in ('offline', 'refused'):
        look.has('video info', ytpages.FETCH_SAID[why])
        look.has('Unknown channel', ytpages.FETCH_SAID[why])
    look.said(t, "each reason is said")


# 10.7: a card the Anki deck already has is asked about, as an exercise deck asks; `force` adds it again.


class AnkiDuplicateAsked:

    def __init__(self, t):
        self.t = t
        back(anki_store, books, chunker, draft, languages, lookup, make_index, segmenter, ytpages)
        t.door()

    def add(self, anki, deck='Mots', **card):
        c = dict({'lang': 'fr', 'kind': 'vocab', 'fa': 'la ville', 'en': 'the town'}, **card)
        force = c.pop('force', False)
        return anki_store.add_card(anki, {'deck': deck, 'deck_lang': 'fr', 'card': c, 'force': force})


@test("languages: what the pages say: asked then added again")
def _(t):
    me = AnkiDuplicateAsked(t)
    look = Look()
    with tempfile.TemporaryDirectory() as anki:
        look.eq(me.add(anki)[1], 200)
        res, status = me.add(anki, fa='  la\xa0ville ', en='another meaning')
        look.eq((status, res.get('conflict')), (409, 'duplicate'))
        look.has('already in “Mots”', res['error'])
        cards = Path(anki) / 'french' / 'mots' / 'cards'
        t.eq(len(list(cards.glob('*.json'))), 1, 'nothing was written')
        res, status = me.add(anki, force=True)
        look.eq(status, 200)
        look.eq(res['deck']['cards'], 2)
    look.said(t, "asked then added again")


@test("languages: what the pages say: not a duplicate")
def _(t):
    me = AnkiDuplicateAsked(t)
    look = Look()
    with tempfile.TemporaryDirectory() as anki:
        look.eq(me.add(anki)[1], 200)
        t.eq(me.add(anki, fa='la vile')[1], 200, 'another front')
        t.eq(me.add(anki, kind='opposites', opp='le village')[1], 200, 'another note type')
        t.eq(me.add(anki, deck='Autres')[1], 200, 'another deck')
    look.said(t, "not a duplicate")


@test("languages: what the pages say: every language")
def _(t):
    me = AnkiDuplicateAsked(t)
    look = Look()
    import unicodedata
    with tempfile.TemporaryDirectory() as anki:
        for code, text in SENTENCE.items():
            word = text.split()[0] if ' ' in text else text[:3]
            card = {'lang': code, 'kind': 'vocab', 'fa': word, 'en': 'x'}
            if languages.get(code).reading:
                card['kana'] = 'かな'
            body = {'deck': 'All', 'deck_lang': code, 'card': card}
            look.eq(anki_store.add_card(anki, body)[1], 200)
            again = dict(body, card=dict(card, fa=unicodedata.normalize('NFD', word)))
            look.eq(anki_store.add_card(anki, again)[1], 409)
    look.said(t, "every language")


# 6.12: with no analyzers, the answer the word strip reads says why, and where they come from.


@test("languages: what the pages say: without the analyzers")
def _(t):
    look = Look()
    with patch.object(segmenter, 'available', lambda code: False):
        for code, name in (('ja', 'SudachiPy'), ('zh', 'spacy-pkuseg and pypinyin')):
            why = segmenter.why_not(code, 'Parseh')
            look.has(name, why)
            look.has(sys.executable, why)
            look.has('Packages this Parseh lacks', why)
            t.ok('pip' not in why, 'no command to type')
    look.said(t, "without the analyzers")


@test("languages: what the pages say: device without word analyzers")
def _(t):
    look = Look()
    import appmode
    with patch.object(segmenter, 'available', return_value=False), patch.object(appmode, 'on', return_value=True):
        why = segmenter.why_not('zh')
        look.has('cannot propose Chinese words', why)
        look.has('by hand', why)
        look.lacks('Settings', why)
    look.said(t, "device without word analyzers")


@test("languages: what the pages say: device without word weights")
def _(t):
    look = Look()
    with patch.object(segmenter.appmode, 'on', return_value=True), patch.object(segmenter, 'model_ready', return_value=False):
        look.no(segmenter.available('zh'))
        look.has('by hand', segmenter.why_not('zh'))
    look.said(t, "device without word weights")


@test("languages: what the pages say: with them or another language")
def _(t):
    look = Look()
    with patch.object(segmenter, 'available', lambda code: True):
        look.eq(segmenter.why_not('ja'), '')
    look.eq(segmenter.why_not('fa'), '')
    look.said(t, "with them or another language")


@test("languages: what the pages say: an analyzer that is not here is looked for again on a computer, never in the app")
def _(t):
    import importlib
    import os
    import tempfile
    forgot = []
    real = importlib.invalidate_caches

    def forget():
        forgot.append(1)
        real()
    with tempfile.TemporaryDirectory() as d:
        backend = {"xx": {"analyzer": "x", "modules": ("parseh_no_such_analyzer",), "packages": "x"}}
        with patch.object(segmenter, 'BACKENDS', backend), patch.object(sys, 'path', sys.path + [d]), \
                patch.object(importlib, 'invalidate_caches', forget):
            with patch.object(segmenter.appmode, 'on', return_value=True):
                t.eq([segmenter.installed('xx') for _n in range(3)], [False] * 3, 'the app has none')
                t.eq(len(forgot), 0, 'the app reads none of its libraries again to say so')
            t.ok(not segmenter.installed('xx'), 'a computer has none either')
            was = os.stat(d)
            with open(os.path.join(d, 'parseh_no_such_analyzer.py'), 'w') as f:
                f.write('')
            os.utime(d, ns=(was.st_atime_ns, was.st_mtime_ns))      # as when both fall in one tick of the disk's clock
            t.ok(segmenter.installed('xx'), 'a package that arrived since is seen at once')
            n = len(forgot)
            t.ok(segmenter.installed('xx'), 'and stays')
            t.eq(len(forgot), n, 'what is here is found without forgetting anything')
