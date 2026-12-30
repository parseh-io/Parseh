# SPDX-License-Identifier: GPL-3.0-or-later
"""A draft's reading starts from its words, the checkers do not count that
reading as written while nothing else in the chunk is (a blank chunk is legal
in any book or video, and counted in one note), and every door an annotator
uses starts the words from the machine's.  Also the hub's Books and Studio
doors, which say only how many.

Runs under any Python: the analyzers are stood in for (words.line patched).
"""
from pathlib import Path
from unittest.mock import patch
import json
import re
import tempfile

import books
import check_annotations as CA
import check_batch
import draft
import fill_words
import door
from fn import test
import languages
import scene
import texparse
import wordline
import ytpages

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
D = scene.LOADED["glosses-draft"]


ROOT = door.ROOT


JA, ZH, FA = languages.get('ja'), languages.get('zh'), languages.get('fa')


FIX = ROOT / 'tests' / 'fixtures'


VIDEO = {'ja': FIX / 'videos/japanese/aB3dE5fG7hI', 'zh': FIX / 'videos/chinese/zH8cN2hA6nZ'}


def stand_in(fa, code, reading=""):
    """A proposal shaped as lib/words.py shapes one: a word per character,
    a reading over every kanji or hanzi."""
    say = 'よみ' if languages.get(code).reading else 'dú'
    return wordline.render([(ch, say if wordline.HAN.search(ch) else '')
                            for ch in fa if not ch.isspace()])


def para_json(book):
    """Paragraph 0 of chapter 1, read back out of the .tex the way smoke does."""
    ch = texparse.parse_book(book.main, book.lang)[0]
    sents = []
    for s in ch.paragraphs[0].subs:
        chunks = []
        for c in s.chunks:
            d = {'fa': c.fa, 'tr': c.tr, 'voc': c.voc, 'en': c.en}
            if c.kana:
                d['kana'] = c.kana
            if c.wordline:
                d['words'] = c.wordline
            chunks.append(d)
        sents.append({'chunks': chunks})
    return {'idx': 0, 'ch': 1, 'ann': {'sentences': sents}}


def run_check_batch(para, book_dir, td):
    p = Path(td) / 'p.json'
    p.write_text(json.dumps(para, ensure_ascii=False), encoding='utf-8')
    r = D.paragraph(p, book_dir)
    return r["code"], r["out"]


@test("languages: word seed: japanese runs the kana together and keeps the marks")
def _(t):
    look = Look()
    look.eq(wordline.reading_from('山(やま) へ 柴刈り(しばかり) に 、', JA), 'やまへしばかりに、')
    look.eq(wordline.reading_from('テレビ を 見る(みる) 。', JA), 'テレビをみる。')
    look.eq(wordline.reading_from('2024 年(ねん)', JA), '2024ねん')
    look.eq(wordline.reading_from('「 おい 、 待て(まて) ！ 」 と 言った(いった)', JA), '「おい、まて！」といった')
    look.said(t, "japanese runs the kana together and keeps the marks")


@test("languages: word seed: chinese parts the pinyin with spaces and writes the marks in ascii")
def _(t):
    look = Look()
    look.eq(wordline.reading_from('我(wǒ) 想(xiǎng) 要(yào) 一(yì) 杯(bēi) 茶(chá) 。', ZH), 'wǒ xiǎng yào yì bēi chá.')
    look.eq(wordline.reading_from('你好(nǐhǎo) ， OK', ZH), 'nǐhǎo, OK')
    look.eq(wordline.reading_from('他(tā) 说(shuō) ： 「 你好(nǐhǎo) ！ 」', ZH), 'tā shuō: "nǐhǎo!"')
    look.eq(wordline.reading_from('等等(děngděng) …… 好(hǎo) 、 行(xíng) 。', ZH), 'děngděng... hǎo, xíng.')
    look.said(t, "chinese parts the pinyin with spaces and writes the marks in ascii")


@test("languages: word seed: nothing when it cannot be read")
def _(t):
    look = Look()
    t.eq(wordline.reading_from('山 へ', JA), '', 'a kanji word with no reading')
    t.eq(wordline.reading_from('山(やま', JA), '', 'a line that does not parse')
    look.eq(wordline.reading_from([('山', 'やま'), ('へ', '')], JA), 'やまへ')
    look.said(t, "nothing when it cannot be read")


@test("languages: word seed: the reading agrees with its words")
def _(t):
    look = Look()
    for line, L in (('山(やま) へ 柴刈り(しばかり) に 、', JA), ('我(wǒ) 想(xiǎng) 。', ZH)):
        pairs = wordline.parse(line)
        look.ok(wordline.agrees(pairs, wordline.reading_from(line, L), L) is True)
        look.eq(wordline.check(''.join((s for s, _ in pairs)), line, L, reading=wordline.reading_from(line, L))[1], [])
    look.said(t, "the reading agrees with its words")


@test("languages: word seed: seed names the field")
def _(t):
    look = Look()
    look.eq(wordline.seed({'fa': '山へ', 'words': '山(やま) へ'}, JA), ('kana', 'やまへ'))
    look.eq(wordline.seed({'fa': '我想', 'words': '我(wǒ) 想(xiǎng)'}, ZH), ('tr', 'wǒ xiǎng'))
    for chunk, L in (({'fa': '山へ'}, JA), ({'fa': '山へ', 'words': ' '}, JA), ({'fa': 'دل', 'words': 'دل'}, FA), ('not a chunk', JA)):
        look.eq(wordline.seed(chunk, L), (None, ''))
    look.said(t, "seed names the field")


@test("languages: word seed: a video chunk reads its words")
def _(t):
    look = Look()
    with patch.object(draft.words, 'line', stand_in):
        c = draft._blank_chunk('山へ行く。', JA)
        look.eq(list(c), ['fa', 'words', 'kana', 'tr', 'voc', 'en'])
        look.eq(c['kana'], wordline.reading_from(c['words'], JA))
        look.eq((c['tr'], c['voc'], c['en']), ('', '', ''))
        z = draft._blank_chunk('我想要茶。', ZH)
        look.eq(list(z), ['fa', 'words', 'tr', 'voc', 'en'])
        look.eq(z['tr'], 'dú dú dú dú.')
    look.said(t, "a video chunk reads its words")


@test("languages: word seed: no words no reading")
def _(t):
    look = Look()
    with patch.object(draft.words, 'line', lambda fa, code, reading='': ''):
        look.eq(draft._blank_chunk('山へ行く。', JA), {'fa': '山へ行く。', 'kana': '', 'tr': '', 'voc': '', 'en': ''})
        look.eq(draft._chunk_line('我想要茶。', ZH), '\\ch{}{我想要茶。}{}{}{}')
    look.said(t, "no words no reading")


@test("languages: word seed: a book chunk reads its words")
def _(t):
    look = Look()
    with patch.object(draft.words, 'line', stand_in):
        line = stand_in('山へ行く。', 'ja')
        look.eq(draft._chunk_line('山へ行く。', JA), '\\chrw{}{山へ行く。}{%s}{}{}{}{%s}' % (wordline.reading_from(line, JA), line))
        zline = stand_in('我想要茶。', 'zh')
        look.eq(draft._chunk_line('我想要茶。', ZH), '\\chw{}{我想要茶。}{dú dú dú dú.}{}{}{%s}' % zline)
    look.said(t, "a book chunk reads its words")


@test("languages: word seed: check batch counts a seeded reading as unwritten")
def _(t):
    look = Look()
    was = check_batch.LANG
    check_batch.LANG = JA
    try:
        c = {'fa': '山へ', 'words': '山(やま) へ', 'kana': 'やまへ', 'tr': '', 'voc': '', 'en': ''}
        look.ok(check_batch.unwritten(c))
        t.eq(bool(check_batch.unwritten(dict(c, kana='さんへ'))), False, 'a reading somebody changed')
        look.no(check_batch.unwritten(dict(c, en='to the mountain')))
        look.no(check_batch.unwritten({k: v for k, v in c.items() if k != 'words'}))
    finally:
        check_batch.LANG = was
    look.said(t, "check batch counts a seeded reading as unwritten")


@test("languages: word seed: check annotations counts it given the language")
def _(t):
    look = Look()
    c = {'fa': '我想', 'words': '我(wǒ) 想(xiǎng)', 'tr': 'wǒ xiǎng', 'voc': '', 'en': ''}
    look.ok(CA.unwritten(c, ZH))
    look.ok(CA.unwritten(c, 'zh'))
    t.eq(bool(CA.unwritten(c)), False, 'without the language the old rule counts every field')
    look.no(CA.unwritten(dict(c, tr='wǒ xiǎng yào'), ZH))
    look.said(t, "check annotations counts it given the language")


@test("languages: word seed: a drafted book passes its checker and a changed reading is asked for more")
def _(t):
    look = Look()
    texts = {'ja': 'むかしむかし、おじいさんが山へ柴刈りに行きました。', 'zh': '我想要一杯茶。他不去北京。'}
    for code, text in texts.items():
        with tempfile.TemporaryDirectory() as td:
            with patch.object(draft.words, 'line', stand_in):
                r = draft.book_from_text(text, code, 'title', slug='t', into=td)
            book = books.Book(r['dir'])
            look.lacks('draft', book.meta)
            para = para_json(book)
            chunks = [c for s in para['ann']['sentences'] for c in s['chunks']]
            look.ok(all((c.get('words') for c in chunks)))
            rc, out = run_check_batch(para, r['dir'], td)
            look.eq(rc, 0)
            look.has('0 errors', out)
            look.eq(re.findall('note\\s+(\\d+) of (\\d+) chunks have no gloss yet', out), [(str(len(chunks)), str(len(chunks)))])
            look.lacks('no chunk of this paragraph has words', out)
            field = 'kana' if book.lang.reading else 'tr'
            chunks[0][field] = chunks[0][field] + ('あ' if book.lang.reading else ' a')
            rc, out = run_check_batch(para, r['dir'], td)
            t.ok(rc != 0, "a changed reading makes the chunk somebody's work")
    look.said(t, "a drafted book passes its checker and a changed reading is asked for more")


@test("languages: word seed: a finished paragraph without any words is warned")
def _(t):
    look = Look()
    book = books.Book(str(FIX / 'books/japanese/mini-ja'))
    with tempfile.TemporaryDirectory() as td:
        para = para_json(book)
        rc, out = run_check_batch(para, book.dir, td)
        look.eq(rc, 0)
        look.eq(out.count('no chunk of this paragraph has words'), 1)
        first = para['ann']['sentences'][0]['chunks'][0]
        first['words'] = stand_in(first['fa'], 'ja')
        rc, out = run_check_batch(para, book.dir, td)
        look.lacks('no chunk of this paragraph has words', out)
    look.said(t, "a finished paragraph without any words is warned")


@test("languages: word seed: a drafted video passes its checker")
def _(t):
    look = Look()
    for code, where in VIDEO.items():
        with tempfile.TemporaryDirectory() as td:
            meta = json.loads((where / 'video.json').read_text(encoding='utf-8'))
            with patch.object(draft.words, 'line', stand_in):
                r = draft.video_from_transcript((where / 'transcript.txt').read_text(encoding='utf-8'), code, video_id=meta['id'], into=td)
            ann = json.loads(r['files']['annotations.json'])
            field = 'kana' if languages.get(code).reading else 'tr'
            chunks = [c for s in ann['segments'] for c in s.get('chunks', [])]
            look.ok(chunks)
            for c in chunks:
                look.eq(c[field], wordline.reading_from(c['words'], languages.get(code)))
            t.ok('draft' not in json.loads(r['files']['video.json']), 'nothing marks it as a draft: a blank chunk is legal in any video')
            p = D.annotations(r['dir'])
            look.eq(p['code'], 0)
            blank, total = CA.gloss_state(r['dir'])
            t.eq(blank, total, 'every chunk still unwritten')
            look.ok(total > 0)
            look.has('note: %d of %d chunks have no gloss yet' % (blank, total), p['out'])
    look.said(t, "a drafted video passes its checker")


class FillJsonTests:

    def __init__(self, t):
        back(draft, books, CA, check_batch, fill_words, languages, texparse, wordline, ytpages)
        t.door()
        for target, value in (('line', stand_in), ('available', lambda code: True)):
            p = patch.object(fill_words.words, target, value)
            p.start()
            pass
        self.td = Path(str(t.tmp))

    def write(self, name, doc):
        p = self.td / name
        p.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
        return p

    def quiet(self, *a, **kw):
        return fill_words.fill_json(*a, say=lambda s: None, **kw)


@test("languages: word seed: a book paragraph gets its words and keeps its reading")
def _(t):
    me = FillJsonTests(t)
    look = Look()
    p = me.write('p.json', {'idx': 0, 'ch': 1, 'ann': {'sentences': [{'chunks': [{'fa': '山へ', 'kana': 'やまへ', 'tr': 'yama e', 'voc': '', 'en': 'to the mountain'}, {'fa': '行く。', 'words': '行く(いく) 。', 'kana': 'いく', 'tr': 'iku.', 'voc': '', 'en': 'go.'}]}]}})
    r = me.quiet([str(p)], 'ja')
    look.eq((r['given'], r['had'], r['refused']), (1, 1, []))
    first, second = json.loads(p.read_text(encoding='utf-8'))['ann']['sentences'][0]['chunks']
    look.eq(list(first)[:2], ['fa', 'words'])
    look.eq(first['words'], stand_in('山へ', 'ja'))
    t.eq(first['kana'], 'やまへ', 'a reading already written is kept')
    t.eq(second['words'], '行く(いく) 。', 'a line already there is kept')
    look.said(t, "a book paragraph gets its words and keeps its reading")


@test("languages: word seed: a video part gets a blank reading from its words")
def _(t):
    me = FillJsonTests(t)
    look = Look()
    p = me.write('01.json', [{'start': 3, 'chunks': [{'fa': '山へ', 'kana': '', 'tr': '', 'voc': '', 'en': ''}]}])
    me.quiet([str(p)], 'ja')
    c = json.loads(p.read_text(encoding='utf-8'))[0]['chunks'][0]
    look.eq((c['words'], c['kana']), (stand_in('山へ', 'ja'), 'よみへ'))
    z = me.write('02.json', [{'start': 3, 'chunks': [{'fa': '我想', 'tr': '', 'voc': '', 'en': ''}]}])
    me.quiet([str(z)], 'zh')
    c = json.loads(z.read_text(encoding='utf-8'))[0]['chunks'][0]
    look.eq((list(c)[:2], c['tr']), (['fa', 'words'], 'dú dú'))
    look.said(t, "a video part gets a blank reading from its words")


@test("languages: word seed: a dry run and a refused line write nothing")
def _(t):
    me = FillJsonTests(t)
    look = Look()
    doc = [{'start': 3, 'chunks': [{'fa': '山へ', 'kana': '', 'tr': '', 'voc': '', 'en': ''}]}]
    p = me.write('01.json', doc)
    before = p.read_bytes()
    look.eq(me.quiet([str(p)], 'ja', dry_run=True)['given'], 1)
    look.eq(p.read_bytes(), before)
    with patch.object(fill_words.words, 'line', lambda fa, code, reading='': stand_in(fa, code) + ' 余'):
        r = me.quiet([str(p)], 'ja')
    look.eq((r['given'], len(r['refused'])), (0, 1))
    look.eq(p.read_bytes(), before)
    look.said(t, "a dry run and a refused line write nothing")


@test("languages: word seed: json needs a language")
def _(t):
    me = FillJsonTests(t)
    look = Look()
    p = me.write('01.json', [])
    look.refused(SystemExit, fill_words.main, ['--json', str(p)])
    look.said(t, "json needs a language")


class PromptTests:

    def __init__(self, t):
        back(draft, books, CA, check_batch, fill_words, languages, texparse, wordline, ytpages)
        t.door()
    CAPTIONS = [{'start': 1, 'text': '山へ行く', 'plain': False}, {'start': 2, 'text': 'hello there', 'plain': True}, {'start': 3, 'text': '川で遊ぶ', 'plain': False}]

    def proposing(self, yes=True):
        return [patch.object(ytpages.words, 'line', stand_in), patch.object(ytpages.words, 'available', lambda code: yes)]


@test("languages: word seed: each caption comes with the machines words")
def _(t):
    me = PromptTests(t)
    look = Look()
    with me.proposing()[0], me.proposing()[1]:
        got = ytpages.caption_lines(me.CAPTIONS, JA)
        plain = ytpages.caption_lines(me.CAPTIONS)
    lines = got.split('\n')
    look.eq(lines[0], '[0] 1s  山へ行く')
    look.eq(lines[1], '    words: ' + stand_in('山へ行く', 'ja'))
    look.ok(lines[2].startswith('(plain'))
    look.eq(lines[4], '    words: ' + stand_in('川で遊ぶ', 'ja'))
    t.ok('words:' not in plain, 'no language, no proposal')
    look.said(t, "each caption comes with the machines words")


@test("languages: word seed: the prompt says where the words start")
def _(t):
    me = PromptTests(t)
    look = Look()
    with me.proposing()[0], me.proposing()[1]:
        text = ytpages.chat_prompt(None, JA, None)
    look.has('Start from the `words:` line', text)
    look.has('comes a second line', text)
    with me.proposing(False)[0], me.proposing(False)[1]:
        without = ytpages.chat_prompt(None, JA, None)
    look.lacks('Start from the `words:` line', without)
    for it in (text, without, ytpages.chat_prompt(None, FA, None)):
        look.lacks('{{WORDS_RECEIVED}}', it)
    look.said(t, "the prompt says where the words start")


@test("languages: word seed: the book prompt has the words step")
def _(t):
    me = PromptTests(t)
    look = Look()
    import making
    look.has('{{WORDS_STEP}}', (ROOT / 'docs/new-book-prompt.md').read_text(encoding='utf-8'))
    text = making.instructions_for({'lang': 'ja', 'gloss': 'en', 'title': 'x', 'title_latin': 'x'})
    look.has('lib/fill_words.py --lang ja --json', text.replace('\\', '/'))
    look.said(t, "the book prompt has the words step")


@test("languages: word seed: books and studio say only how many")
def _(t):
    look = Look()
    import serve
    bks = [{'slug': s, 'title': s, 'latin': s, 'lang': 'ja', 'href': '/books/japanese/%s/reader/' % s, 'built': built, 'subs': 0, 'timed': 0, 'audio': built} for s, built in (('a', True), ('b', False))]
    with patch.object(serve, 'hub_books', lambda: bks), patch.object(serve.studio.store, 'hub_docs', lambda: [{'target': 'fa'}, {'target': 'ja'}]):
        from hubcounts import filled
        html = filled(serve.hub_page(), serve.hub_counts())
    def tags(href):
        door = re.search('<a class="door" href="%s">.*?</a>' % re.escape(href), html, re.S).group(0)
        return re.search('<div class="tags">(.*?)</div>', door, re.S).group(1)
    def counts(href):
        m = re.search('data-counts="([^"]*)"', tags(href))
        return json.loads(m.group(1).replace('&quot;', '"'))
    look.ok(tags('/books/').endswith('>2 books</span>'))
    look.ok(tags('/studio/').endswith('>2 documents</span>'))
    look.eq(counts('/books/')['all'], '2 books')
    look.eq(counts('/books/')['ja'], '2 books')
    look.eq(counts('/books/')['fa'], '0 books')
    look.eq(counts('/studio/')['fa'], '1 document')
    look.eq(counts('/studio/')['ja'], '1 document')
    for name in ('Japanese', 'Persian'):
        look.lacks('%s:' % name, html)
    t.ok('channel' in tags('/youtube/'), 'the videos door is as it was')
    t.ok(' due' in tags('/exercises/'), 'the exercises door is as it was')
    look.lacks('narrated', html)
    look.lacks('not built', html)
    look.said(t, "books and studio say only how many")
