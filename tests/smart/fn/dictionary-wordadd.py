# SPDX-License-Identifier: GPL-3.0-or-later
"""A text added through the doors that wrote no words now gets them proposed.

Two doors: lib/assemble.py, which writes a book's chapter from a model's
batch, and draft.video_from_transcript, which starts a video empty (the add
page's "Start it empty", a film on this machine).  A Japanese or Chinese
chunk that comes through either with no word line is given lib/words.py's
proposal, kept only when lib/wordline.py refuses nothing in it.  Every other
chunk -- another language's, a line the model wrote, these languages' where
the analyzers are not in the running Python -- comes out as it always did.

Runs under any Python: the analyzers are stood in for (words.line and
words.available patched), so what is written is proved everywhere.  Where
SudachiPy, spacy-pkuseg and pypinyin are installed the real proposals are made
too; and with them pinned off (tests/noinstalls.py) the real doors are held to
what they wrote before.
"""
from pathlib import Path
from unittest.mock import patch
import contextlib
import glob
import io
import json
import os
import re
import runpy
import sys
import tempfile

import books
import chunker
import draft
import door
from fn import test
import languages
import noinstalls
import scene
import texparse
import wordline
import words

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


ROOT = door.ROOT


FIX = ROOT / 'tests' / 'fixtures'


EDITIONS = sorted(glob.glob(str(FIX / 'books' / '*' / 'mini-*')))


WORDED = {'ja': str(FIX / 'books/japanese/mini-ja'), 'zh': str(FIX / 'books/chinese/mini-zh')}


VIDEOS = sorted(glob.glob(str(FIX / 'videos' / '*' / '*' / 'video.json')))


ANALYZERS = words.available('ja') or words.available('zh')


MACRO = re.compile(r'\\(chrw|chw|chr|chp|ch)(?![a-zA-Z])')


MODEL = {'ja': ('山へ柴刈りに、', '山(やま) へ 柴刈り(しばかり) に 、', '山(やま) へ 柴刈り(しばかり) に'),
         'zh': ('从前，', '从前(cóngqián) ，', '从前(cóngqián)')}


REPORT = re.compile(r'^words proposed for (\d+) of (\d+) chunks$', re.M)


REFUSED = (('does not rejoin', lambda fa, code, reading="": stand_in(fa, code) + ' 余'),
           ('never closes', lambda fa, code, reading="": stand_in(fa, code) + '('))


def stand_in(fa, code, reading=""):
    """A proposal the way lib/words.py would shape one: a word per character,
    a reading over every kanji or hanzi."""
    say = 'よみ' if languages.get(code).reading else 'dú'
    return wordline.render([(ch, say if wordline.HAN.search(ch) else '')
                            for ch in fa if not ch.isspace()])


def nothing(fa, code, reading=""):
    return ''


@contextlib.contextmanager
def proposing(line=stand_in):
    """As if this Python had the analyzers, and they proposed `line`."""
    with patch.object(words, 'available', lambda code: True), \
            patch.object(words, 'line', line):
        yield


def parts(line):
    """The name and the {...} arguments of one chunk line, braces counted."""
    m = MACRO.match(line)
    args, i = [], m.end()
    while i < len(line) and line[i] == '{':
        depth, j = 0, i
        while True:
            depth += {'{': 1, '}': -1}.get(line[j], 0)
            j += 1
            if depth == 0:
                break
        args.append(line[i + 1:j - 1])
        i = j
    return m.group(1), args


def chunk_lines(tex):
    return [ln for ln in tex.split('\n') if MACRO.match(ln)]


def unworded(tex):
    """The chapter with every \\chrw / \\chw put back as the \\chr / \\ch it
    would have been: the name without its w, the last argument dropped."""
    out = []
    for ln in tex.split('\n'):
        if re.match(r'\\ch(r?)w\{', ln):
            name, args = parts(ln)
            ln = '\\' + name[:-1] + ''.join('{%s}' % a for a in args[:-1])
        out.append(ln)
    return '\n'.join(out)


def chapter(d):
    """A word fixture's chapter as assemble.py writes it: its comments aside."""
    with open(os.path.join(d, 'ch1.tex'), encoding='utf-8') as f:
        return ''.join(ln for ln in f.read().splitlines(True) if not ln.startswith('%'))


def batch(d):
    """Every paragraph of chapter 1 in the annotator's JSON, read back out of
    the .tex -- with no "words", as a model's batch arrives."""
    b = books.Book(d)
    paras = []
    for n, para in enumerate(texparse.parse_book(b.main, b.lang)[0].paragraphs):
        sents = []
        for s in para.subs:
            cs = []
            for c in s.chunks:
                x = {'fa': c.fa, 'tr': c.tr, 'voc': c.voc, 'en': c.en}
                if c.kana:
                    x['kana'] = c.kana
                cs.append(x)
            sents.append({'chunks': cs})
        paras.append({'idx': n, 'ch': 1, 'ann': {'sentences': sents}})
    return {'paragraphs': paras}


def each_chunk(bj):
    return [c for p in bj['paragraphs'] for s in p['ann']['sentences'] for c in s['chunks']]


def given(bj, fa, line):
    for c in each_chunk(bj):
        if c['fa'] == fa:
            c['words'] = line
    return bj


def assemble(d, bj):
    """assemble.py's command line, run in this process so that what a test
    patches is what it imports -> (status, report, the .tex)."""
    with tempfile.TemporaryDirectory() as td:
        bp, out = os.path.join(td, 'batch.json'), os.path.join(td, 'out.tex')
        with open(bp, 'w', encoding='utf-8') as f:
            json.dump(bj, f, ensure_ascii=False)
        argv = ['assemble.py', bp, os.path.join(d, 'source', 'src_ch1.json'), '1', out,
                '--book', d]
        err, rc = io.StringIO(), 0
        with patch.object(sys, 'argv', argv), contextlib.redirect_stderr(err):
            try:
                runpy.run_path(str(ROOT / 'lib' / 'assemble.py'), run_name='__main__')
            except SystemExit as e:
                rc = e.code
        with open(out, encoding='utf-8') as f:
            return rc, err.getvalue(), f.read()


class Assemble:

    def __init__(self, t):
        self.t = t
        back(books, chunker, draft, languages, noinstalls, texparse, wordline, words)
        t.door()
        self.look = Look()

    def the_chapter_it_always_wrote(self, d, rc, report, tex):
        self.look.eq(rc, 0)
        self.look.has('ALL PARAGRAPHS CLEAN', report)
        self.look.lacks('words proposed', report)
        with open(os.path.join(d, 'ch1.tex'), encoding='utf-8') as f:
            self.look.eq(chunk_lines(tex), chunk_lines(f.read()))
        if d in WORDED.values():
            self.look.eq(tex, chapter(d))


@test("dictionary: a word added: nothing proposable writes the chapter it always wrote")
def _(t):
    me = Assemble(t)
    look = me.look
    asked = []
    def refuse(fa, code, reading=''):
        raise AssertionError('asked for the words of %r' % fa)
    with patch.object(words, 'available', lambda code: asked.append(code) or False), patch.object(words, 'line', refuse):
        for d in EDITIONS:
            me.the_chapter_it_always_wrote(d, *assemble(d, batch(d)))
    t.eq(set(asked), set(WORDED), 'only a language with words asks')
    look.said(t, "nothing proposable writes the chapter it always wrote")


@test("dictionary: a word added: without the analyzers every edition is unchanged")
def _(t):
    me = Assemble(t)
    look = me.look
    for d in EDITIONS:
        with noinstalls.words():
            me.the_chapter_it_always_wrote(d, *assemble(d, batch(d)))
    look.said(t, "without the analyzers every edition is unchanged")


@test("dictionary: a word added: a chunk without words is given the proposal")
def _(t):
    me = Assemble(t)
    look = me.look
    for code, d in WORDED.items():
        with proposing():
            bj = batch(d)
            rc, report, tex = assemble(d, bj)
            look.eq(rc, 0)
            look.has('ALL PARAGRAPHS CLEAN', report)
            n = str(len(each_chunk(bj)))
            look.eq(REPORT.findall(report), [(n, n)])
            name = 'chrw' if languages.get(code).reading else 'chw'
            for ln in chunk_lines(tex):
                macro, args = parts(ln)
                look.eq(macro, name)
                look.eq(args[-1], stand_in(args[1], code))
            t.eq(unworded(tex), chapter(d), 'and nothing else is changed')
    look.said(t, "a chunk without words is given the proposal")


@test("dictionary: a word added: a line the model wrote is kept and judged")
def _(t):
    me = Assemble(t)
    look = me.look
    for code, d in WORDED.items():
        fa, good, bad = MODEL[code]
        for line, status in ((good, 0), (bad, 1)):
            with proposing():
                bj = given(batch(d), fa, line)
                rc, report, tex = assemble(d, bj)
                look.eq(rc, status)
                n = len(each_chunk(bj))
                look.eq(REPORT.findall(report), [(str(n - 1), str(n))])
                lines = {parts(ln)[1][1]: parts(ln)[1][-1] for ln in chunk_lines(tex)}
                t.eq(lines[fa], line, 'never replaced by the proposal')
                if status:
                    look.has('words of %r: the words do not reproduce' % fa, report)
    look.said(t, "a line the model wrote is kept and judged")


@test("dictionary: a word added: a blank line stays the error it is")
def _(t):
    me = Assemble(t)
    look = me.look
    for code, d in WORDED.items():
        fa = MODEL[code][0]
        with proposing():
            rc, report, tex = assemble(d, given(batch(d), fa, '  '))
            look.eq(rc, 1)
            look.has('blank words for %r' % fa, report)
            line = next((ln for ln in chunk_lines(tex) if parts(ln)[1][1] == fa))
            look.ok(line.startswith('\\chr{' if code == 'ja' else '\\ch{'))
    look.said(t, "a blank line stays the error it is")


@test("dictionary: a word added: a proposal the book door refuses is dropped")
def _(t):
    me = Assemble(t)
    look = me.look
    tex_special = ('a LaTeX special', lambda fa, code, reading='': stand_in(fa, code) + ' %')
    for why, line in REFUSED + (tex_special,):
        for code, d in WORDED.items():
            with proposing(line):
                bj = batch(d)
                rc, report, tex = assemble(d, bj)
                look.eq(rc, 0)
                look.has('ALL PARAGRAPHS CLEAN', report)
                look.eq(REPORT.findall(report), [('0', str(len(each_chunk(bj))))])
                look.eq(tex, chapter(d))
    look.said(t, "a proposal the book door refuses is dropped")


@test("dictionary: a word added: a doubted proposal is kept and its doubts printed")
def _(t):
    me = Assemble(t)
    look = me.look
    def bare(fa, code, reading=''):
        return wordline.render([(ch, '') for ch in fa if not ch.isspace()])
    for code, d in WORDED.items():
        with proposing(bare):
            rc, report, tex = assemble(d, batch(d))
            look.eq(rc, 0)
            look.has('has no reading', report)
            look.eq({parts(ln)[0] for ln in chunk_lines(tex)}, {'chrw' if code == 'ja' else 'chw'})
    look.said(t, "a doubted proposal is kept and its doubts printed")


class VideoDoor:
    """What the video tests share: a fixture's transcript drafted empty, and
    a draft held to the one drafted with no words."""

    def draft(self, vj, how=chunker.DEFAULT_WAY, into=None):
        with open(vj, encoding='utf-8') as f:
            meta = json.load(f)
        with open(os.path.join(os.path.dirname(vj), 'transcript.txt'), encoding='utf-8') as f:
            text = f.read()
        return draft.video_from_transcript(text, meta['language'], video_id=meta['id'],
                                           how=how, into=into)

    @staticmethod
    def language(vj):
        with open(vj, encoding='utf-8') as f:
            return languages.get(json.load(f)['language'])

    def worded(self):
        return [vj for vj in VIDEOS if self.language(vj).words]

    def held(self, r, blank):
        """r's files are `blank`'s but for "words" after "fa" in its chunks,
        every one a line the video door takes -> how many chunks have one."""
        L = languages.get(r['language'])
        ann, n = json.loads(r['files']['annotations.json']), 0
        for sg in ann['segments']:
            if sg.get('plain'):
                assert 'chunks' not in sg
            for ch in sg.get('chunks', []):
                if 'words' in ch:
                    n += 1
                    assert list(ch)[:2] == ['fa', 'words']
                    assert wordline.check(ch['fa'], ch['words'], L,
                                                    door=wordline.VIDEO)[0] == []
                    # the chunk's reading starts as the words' readings run
                    # together; without words it is the blank it always was
                    field = 'kana' if L.reading else 'tr'
                    assert ch[field] == wordline.reading_from(ch['words'], L)
                    ch[field] = ''
                    del ch['words']
        assert json.dumps(ann, ensure_ascii=False, indent=1) + '\n' == blank['files']['annotations.json']
        for name in ('video.json', 'transcript.txt'):
            assert r['files'][name] == blank['files'][name]
        return n

    def checks(self, vj):
        """check_annotations passes the draft as written: every chunk blank,
        which is legal in any video, and counted in its one note -- the
        reading proposed from the words included, which is nobody's
        writing.  Nothing in video.json says it is a draft."""
        with tempfile.TemporaryDirectory() as td:
            r = self.draft(vj, into=td)
            assert 'draft' not in json.loads(r['files']['video.json'])
            p = scene.LOADED['glosses-draft'].annotations(r['dir'])
            assert p['code'] == 0 and '0 error(s)' in p['out'], p
            blank = re.findall(r'^note: (\d+) of (\d+) chunks have no gloss yet$', p['out'], re.M)
            assert len(blank) == 1, p
            assert blank[0][0] == blank[0][1], p


@test("dictionary: a word added: nothing proposable drafts what it always drafted")
def _(t):
    me = VideoDoor()
    look = Look()
    asked = []
    with patch.object(words, 'line', lambda fa, code, reading='': asked.append(code) or ''):
        for vj in VIDEOS:
            L = me.language(vj)
            shape = ['fa'] + (['kana'] if L.reading else []) + ['tr', 'voc', 'en']
            for sg in json.loads(me.draft(vj)['files']['annotations.json'])['segments']:
                for ch in sg.get('chunks', []):
                    look.eq(list(ch), shape)
    t.eq(set(asked), {'ja', 'zh'}, 'only a language with words asks')
    look.said(t, "nothing proposable drafts what it always drafted")


@test("dictionary: a word added: without the analyzers every video is unchanged")
def _(t):
    me = VideoDoor()
    look = Look()
    for vj in VIDEOS:
        for how in chunker.WAYS:
            with noinstalls.words():
                real = me.draft(vj, how)
                with patch.object(words, 'line', nothing):
                    look.eq(me.draft(vj, how), real)
    look.said(t, "without the analyzers every video is unchanged")


@test("dictionary: a word added: a proposal is the key after fa")
def _(t):
    me = VideoDoor()
    look = Look()
    for vj in me.worded():
        with patch.object(words, 'line', nothing):
            blank = me.draft(vj)
        with patch.object(words, 'line', stand_in):
            r = me.draft(vj)
            t.eq(me.held(r, blank), r['chunks'], 'every chunk')
            for sg in json.loads(r['files']['annotations.json'])['segments']:
                for ch in sg.get('chunks', []):
                    look.eq(ch['words'], stand_in(ch['fa'], r['language']))
            me.checks(vj)
    look.said(t, "a proposal is the key after fa")


@test("dictionary: a word added: a proposal the video door refuses is dropped")
def _(t):
    me = VideoDoor()
    look = Look()
    for why, line in REFUSED:
        for vj in me.worded():
            with patch.object(words, 'line', nothing):
                blank = me.draft(vj)
            with patch.object(words, 'line', line):
                look.eq(me.draft(vj)['files'], blank['files'])
    look.said(t, "a proposal the video door refuses is dropped")


@test("dictionary: a word added: it is the video door that judges")
def _(t):
    look = Look()
    ja, fa, line = (languages.get('ja'), '50%の人', '50% の 人(ひと)')
    look.ok(wordline.check(fa, line, ja, door=wordline.BOOK)[0])
    with patch.object(words, 'line', lambda fa, code, reading='': line):
        look.eq(wordline.reading_from(line, ja), '50%のひと')
        look.eq(draft._blank_chunk(fa, ja), {'fa': fa, 'words': line, 'kana': '50%のひと', 'tr': '', 'voc': '', 'en': ''})
    look.said(t, "it is the video door that judges")


@test("dictionary: a word added: assemble proposes what the book door takes")
def _(t):
    look = Look()
    for code, d in WORDED.items():
        if not words.available(code):
            continue
        L = languages.get(code)
        fa, good, _bad = MODEL[code]
        rc, report, tex = assemble(d, given(batch(d), fa, good))
        look.eq(rc, 0)
        look.has('ALL PARAGRAPHS CLEAN', report)
        (proposed, n), = REPORT.findall(report)
        look.ok(int(proposed) > 0)
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, 'ch1.tex')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(tex)
            back = texparse.all_chunks([texparse.parse_chapter(path, L)])
        look.eq(len(back), int(n))
        look.eq(sum((1 for c in back if c.wordline)), int(proposed) + 1)
        for c in back:
            if c.fa == fa:
                t.eq(c.wordline, good, 'the model line is kept')
            if c.wordline:
                errors, _doubts = wordline.check(c.fa, c.wordline, L, reading=c.kana if L.reading else c.tr, door=wordline.BOOK)
                look.eq(errors, [])
        t.eq(unworded(tex), chapter(d), 'and nothing else is changed')
    look.said(t, "assemble proposes what the book door takes")


@test("dictionary: a word added: a video drafted empty gets what the video door takes")
def _(t):
    me = VideoDoor()
    look = Look()
    for vj in me.worded():
        if not words.available(me.language(vj).code):
            continue
        for how in chunker.WAYS:
            with patch.object(words, 'line', nothing):
                blank = me.draft(vj, how)
            look.ok(me.held(me.draft(vj, how), blank) > 0)
        me.checks(vj)
    look.said(t, "a video drafted empty gets what the video door takes")
