# SPDX-License-Identifier: GPL-3.0-or-later
"""The rules a gloss is held to, on both surfaces, in every language Parseh reads.

A chunk nobody has glossed yet is legal everywhere: in every book and every
video, with nothing -- no flag -- to say so.  What that one rule asks of the
rest is proved here, a surface at a time, through the doors a hand uses (the
reader's chunk sheet is lib/texwrite.py, the player's ✎ form
youtube/lib/annwrite.py) and the checkers:

  * by hand a gloss is FILLED a box at a time (half a gloss is saved), and
    EMPTIED whole: emptying one box a finished gloss needs is refused, and
    says that emptying every box ("delete gloss") takes the gloss off; a
    delete keeps the text, the colour, the word line and a video's note;
    sending blank over blank changes nothing; voc may always be emptied;
  * the reading a draft proposes from a chunk's word line leaves the chunk
    blank while nothing else is written, and counts as the reading it is
    once something is; the line corrected on a blank chunk proposes its
    reading again, and the chunk stays blank;
  * a stray "kana" where the language has no reading is no gloss: the
    checker warns of it, and "delete gloss" takes the gloss off beside it;
  * a cut or a join is not refused for the gloss it leaves (blank, half
    glossed or complete), and a blank Japanese or Chinese chunk divides into
    two blank halves, each proposed the reading of its own words;
  * the checkers count blank chunks in one note and call a half-glossed
    chunk an error; a "draft": true an older version left in book.json or
    video.json is never read; the bundle door notes a half-glossed chunk
    instead of refusing the video;
  * the warnings a blank chunk would make certain in advance stay silent,
    each pinned to its count: every fixture transcript drafted into a video,
    a book drafted without word lines, a blank chapter added to every
    fixture edition (and its finished chapter warned exactly as before);
  * lib/draft.py writes no flag, and will not file a video under an id
    another language's folder already holds; verify_book reads an indented
    chunk as the reader does.

Everything works on copies in a temporary directory.  A Japanese or Chinese
text is cut into words by a stand-in: the readings proposed from a word line
are Parseh's rule, whatever cut it.
"""
from unittest.mock import patch
import contextlib
import glob
import io
import json
import os
import re
import shutil

import annwrite as A
import books
import bundle
import check_annotations as CA
import chunkdiv
import chunker
from door import ROOT
import draft
from fn import test
import languages
import scene
import texparse
import texwrite as X
import verify_book
import wordline
import words

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


D = scene.LOADED["glosses-draft"]


FIX = os.path.join(str(ROOT), "tests", "fixtures")


GLOSS = ("kana", "tr", "voc", "en")


def raw(path):
    with open(path, "rb") as f:
        return f.read()


def by_language(pattern, record):
    """{language: the fixture's folder}, one of each language."""
    return {json.loads(raw(p))["language"]: os.path.dirname(p) for p in sorted(glob.glob(os.path.join(FIX, *pattern, record)))}


BOOK_FIX, VIDEO_FIX = by_language(("books", "*", "mini-*"), "book.json"), by_language(("videos", "*", "*"), "video.json")


TEXT = {"fa": ["مرد پیر در تاریکی نشسته بود.", "او هیچ چیز نگفت."],
        "ar": ["جلس الرجل العجوز في الظلام.", "لم يقل شيئا لأحد."],
        "it": ["Il vecchio sedeva nel buio.", "Non disse niente a nessuno."],
        "ca": ["El vell seia a la foscor.", "No va dir res a ningú."],
        "es": ["El viejo estaba sentado a oscuras.", "No dijo nada a nadie."],
        "fr": ["Le vieil homme restait dans le noir.", "Il ne disait rien à personne."],
        "de": ["Der alte Mann saß im Dunkeln.", "Er sagte kein Wort zu uns."],
        "en": ["The old man sat in the dark.", "He said nothing to anybody."],
        "tr": ["Yaşlı adam karanlıkta oturuyordu.", "Kimseye hiçbir şey söylemedi."],
        "hi": ["बूढ़ा आदमी अंधेरे में बैठा था।", "उसने किसी से कुछ नहीं कहा।"],
        "ja": ["むかしむかし、おじいさんが山へ柴刈りに行きました。", "私は東京に住んでいます。"],
        "zh": ["我想要一杯茶。", "他不去北京。"]}


CODES = tuple(TEXT)


NOTE = re.compile(r"note\s+(\d+) of (\d+) chunks have no gloss yet")


VNOTE = re.compile(r"^note: (\d+) of (\d+) chunks have no gloss yet$", re.M)


def stand_in(fa, code, reading=""):
    """A proposal shaped as lib/words.py shapes one: a word per character,
    a reading over every kanji or hanzi (test_word_seed's)."""
    say = "よみ" if languages.get(code).reading else "dú"
    return wordline.render([(ch, say if wordline.HAN.search(ch) else "")
                            for ch in fa if not ch.isspace()])


def proposing(code):
    return patch.object(draft.words, "line", stand_in) if languages.get(code).words else contextlib.nullcontext()


def required(L):
    """What a written chunk of this language must carry."""
    return (["kana"] if L.reading else []) + (["tr"] if L.require_tr else []) + ["en"]


def para_json(book, chapter=1):
    """Paragraph 0 of chapter 1 (or `chapter`), read back out of the .tex the
    way smoke does."""
    ch = texparse.parse_book(book.main, book.lang)[chapter - 1]
    sents = []
    for s in ch.paragraphs[0].subs:
        chunks = []
        for c in s.chunks:
            d = {"fa": c.fa, "tr": c.tr, "voc": c.voc, "en": c.en}
            if c.kana:
                d["kana"] = c.kana
            if c.wordline:
                d["words"] = c.wordline
            chunks.append(d)
        sents.append({"chunks": chunks})
    return {"idx": 0, "ch": chapter, "ann": {"sentences": sents}}


def same(a, b):
    """Two video chunks that say the same: a key written empty and a key not
    written are one thing to every reader of the format (annwrite._set)."""
    return all((a.get(f) or "") == (b.get(f) or "") for f in set(a) | set(b))


def deleted(fields, L):
    """The fields "delete gloss" sends: every box of the gloss, empty."""
    return {f: "" for f in GLOSS if f in fields and (f != "kana" or L.reading)}


def read_otherwise(line, L):
    """The same word line with its first reading corrected, as a person
    corrects what the analyzer proposed: it still gives the chunk's text
    back, and the reading proposed from it (wordline.seed) is another."""
    pairs = wordline.parse(line)
    k = next(n for n, (_w, r) in enumerate(pairs) if r)
    w, r = pairs[k]
    pairs[k] = (w, r + "あ" if L.reading else "mǎ" if r != "mǎ" else "niú")
    return wordline.render(pairs)


class Scratch:

    def __init__(self, t):
        back(A, books, bundle, CA, chunkdiv, chunker, draft, languages, scene, texparse, X, verify_book, wordline, words)
        self.look = Look()
        self.td = str(t.tmp)
        self.n = 0

    def fresh(self, name):
        self.n += 1
        d = os.path.join(self.td, '%d' % self.n, name)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        return d

    def fixture_book(self, code):
        """A copy of the fixture edition -> its ch1.tex"""
        d = self.fresh(os.path.basename(BOOK_FIX[code]))
        shutil.copytree(BOOK_FIX[code], d, ignore=shutil.ignore_patterns('reader', '*.pdf', '*.aux', '*.log', '*.toc', '*.out'))
        return os.path.join(d, 'ch1.tex')

    def drafted_book(self, code):
        """A book drafted from TEXT: one paragraph, a blank chunk a sentence,
        every chunk of a words language carrying its line and the reading
        proposed from it.  -> its ch1.tex"""
        with proposing(code):
            r = draft.book_from_text(' '.join(TEXT[code]), code, 't', slug='t-' + code, into=self.fresh('books'))
        return os.path.join(r['dir'], 'ch1.tex')

    def chunk(self, p, k):
        return X.read_chunks(p)[k]

    def complete_book_chunk(self, p, L):
        """The first chunk of the chapter glossed in full, voc included, that
        has somewhere to divide."""
        return next((k for k, c in enumerate(X.read_chunks(p)) if c['macro'] != 'chp' and c['voc'].strip() and all((c[f].strip() for f in required(L))) and chunkdiv.cuts(c['fa'], L)))

    def check_batch(self, p, para=None):
        """check_batch.py on paragraph 0 (or `para`) -> (rc, output)"""
        d = os.path.dirname(p)
        pp = os.path.join(self.td, 'p%d.json' % self.n)
        with io.open(pp, 'w', encoding='utf-8') as f:
            json.dump(para or para_json(books.Book(d)), f, ensure_ascii=False)
        r = D.paragraph(pp, d)
        return (r['code'], r['out'])

    def fixture_video(self, code):
        d = self.fresh(os.path.basename(VIDEO_FIX[code]))
        shutil.copytree(VIDEO_FIX[code], d)
        return d

    def drafted_video(self, code, vid=None):
        """A video drafted from TEXT, a caption a sentence.  -> its directory"""
        transcript = ''.join(('0:%02d\n%s\n' % (5 * n, s) for n, s in enumerate(TEXT[code])))
        with proposing(code):
            r = draft.video_from_transcript(transcript, code, video_id=vid or 'tstRuleVd' + code, into=self.fresh('videos'))
        return r['dir']

    def seg_chunk(self, v, i, k):
        return A.read(v)['segments'][i]['chunks'][k]

    def complete_video_chunk(self, v, L):
        """(segment, chunk) of the first chunk glossed in full, voc included."""
        return next(((i, k) for i, sg in enumerate(A.read(v)['segments']) if not sg.get('plain') for k, c in enumerate(sg.get('chunks') or []) if CA.required(c, L) and CA.complete(c, L) and (c.get('voc') or '').strip() and chunkdiv.cuts(c['fa'], L)))

    def first_glossable(self, v, L):
        return next(((i, k) for i, sg in enumerate(A.read(v)['segments']) if not sg.get('plain') for k, c in enumerate(sg.get('chunks') or []) if CA.required(c, L)))

    def ann_path(self, v):
        return os.path.join(v, 'annotations.json')

    def cli(self, v):
        r = D.annotations(v)
        return (r['code'], r['out'])

    def book_cut(self, p, k, pick=None):
        pv = X.divide_preview(p, k)
        self.look.ok(pv['cuts'])
        cut = pv['cuts'][len(pv['cuts']) // 2] if pick is None else pick(pv['cuts'])
        keep = lambda h: {f: x for f, x in cut[h].items() if f in X.FIELDS}
        return (cut, keep('first'), keep('second'))

    def video_cut(self, v, i, k):
        pv = A.divide_preview(v, i, k)
        self.look.ok(pv['cuts'])
        cut = pv['cuts'][len(pv['cuts']) // 2]
        keep = lambda h: {f: x for f, x in cut[h].items() if f in A.EDITABLE}
        return (cut, keep('first'), keep('second'))

    def own_reading(self, halves, L):
        """Every half blank, and in a words language carrying the reading of
        its own words -- or none, where its words have none to give."""
        for h in halves:
            self.look.ok(CA.unwritten(h, L))
            field, proposal = wordline.seed(h, L)
            if field:
                self.look.eq(h.get(field) or '', proposal)


@test("glosses: by hand, a book: one box filled on a blank chunk is saved")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.drafted_book(code)
        look.ok(CA.unwritten(me.chunk(p, 0), L))
        r = X.edit_chunk(p, 0, {'en': 'a meaning, and nothing else'})
        look.eq(r['changed'], ['en'])
        look.eq(me.chunk(p, 0)['en'], 'a meaning, and nothing else')
        r = X.edit_chunk(p, 0, {'voc': 'a word, a meaning'})
        look.eq(r['changed'], ['voc'])
    look.said(t, "book hand edits one box filled on a blank chunk is saved")


@test("glosses: by hand, a book: emptying one box a finished gloss needs is refused")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.fixture_book(code)
        k = me.complete_book_chunk(p, L)
        before = raw(p)
        for f in required(L):
            cm = look.refused(X.Refused, X.edit_chunk, p, k, {f: ''})
            look.has('"delete gloss"', str(cm))
            t.eq(raw(p), before, 'a refusal writes nothing')
        look.refused(X.Refused, X.edit_chunk, p, k, {f: '' for f in required(L)})
        look.eq(raw(p), before)
    look.said(t, "book hand edits emptying one box a finished gloss needs is refused")


@test("glosses: by hand, a book: a delete empties every box and keeps the rest")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.fixture_book(code)
        k = me.complete_book_chunk(p, L)
        X.edit_chunk(p, k, {'col': 'red'})
        was, others, before = (me.chunk(p, k), X.read_chunks(p), raw(p))
        r = X.edit_chunk(p, k, deleted(was['fields'], L))
        now = me.chunk(p, k)
        look.eq(sorted(r['changed']), sorted((f for f in GLOSS if was.get(f))))
        look.eq([now[f] for f in GLOSS], ['', '', '', ''])
        t.eq((now['macro'], now['fa'], now['col']), (was['macro'], was['fa'], 'red'), 'the same kind of chunk, its text and its colour')
        look.ok(CA.unwritten(now, L))
        keep = lambda c: {f: v for f, v in c.items() if f not in ('span', 'line')}
        look.eq([keep(c) for j, c in enumerate(X.read_chunks(p)) if j != k], [keep(c) for j, c in enumerate(others) if j != k])
        X.edit_chunk(p, k, {f: was[f] for f in GLOSS if was[f]})
        t.eq(raw(p), before, 'undone byte for byte')
    look.said(t, "book hand edits a delete empties every box and keeps the rest")


@test("glosses: by hand, a book: a delete keeps the word line")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        p = me.drafted_book(code)
        X.edit_chunk(p, 0, {'en': 'a meaning', 'voc': 'a word'})
        was = me.chunk(p, 0)
        look.has(was['macro'], ('chw', 'chrw'))
        look.no(CA.unwritten(was, L))
        X.edit_chunk(p, 0, deleted(was['fields'], L))
        now = me.chunk(p, 0)
        look.eq((now['macro'], now['words']), (was['macro'], was['words']))
        look.eq([now[f] for f in GLOSS], ['', '', '', ''])
    look.said(t, "book hand edits a delete keeps the word line")


@test("glosses: by hand, a book: blank over blank changes nothing")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.drafted_book(code)
        c, before = (me.chunk(p, 0), raw(p))
        blank = {f: '' for f in GLOSS if f in c['fields'] and (not c[f])}
        look.has('en', blank)
        r = X.edit_chunk(p, 0, blank)
        look.eq(r['changed'], [])
        look.eq(raw(p), before)
        X.edit_chunk(p, 0, {'voc': 'a word'})
        before = raw(p)
        r = X.edit_chunk(p, 0, {f: '' for f in required(L) if not me.chunk(p, 0)[f]})
        look.eq((r['changed'], raw(p)), ([], before))
    look.said(t, "book hand edits blank over blank changes nothing")


@test("glosses: by hand, a book: the vocabulary may always be emptied")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.fixture_book(code)
        k = me.complete_book_chunk(p, L)
        was = me.chunk(p, k)
        r = X.edit_chunk(p, k, {'voc': ''})
        now = me.chunk(p, k)
        look.eq((r['changed'], now['voc']), (['voc'], ''))
        look.eq([now[f] for f in required(L)], [was[f] for f in required(L)])
    look.said(t, "book hand edits the vocabulary may always be emptied")


@test("glosses: by hand, a book: a seeded reading is blank only until something is written")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        p = me.drafted_book(code)
        c = me.chunk(p, 0)
        field, proposal = wordline.seed(c, L)
        look.eq((field, c[field]), ('kana' if L.reading else 'tr', proposal))
        t.ok(proposal and CA.unwritten(c, L), "the proposal is nobody's")
        look.eq(X.edit_chunk(p, 0, {field: ''})['changed'], [field])
        look.eq(X.edit_chunk(p, 0, {field: proposal})['changed'], [field])
        fill = dict({'en': 'a meaning'}, **{'tr': 'a reading'} if L.reading else {})
        X.edit_chunk(p, 0, fill)
        c = me.chunk(p, 0)
        look.no(CA.unwritten(c, L))
        t.ok(CA.complete(c, L), 'the seeded reading counts as there')
        before = raw(p)
        cm = look.refused(X.Refused, X.edit_chunk, p, 0, {field: ''})
        look.has('"delete gloss"', str(cm))
        look.eq(raw(p), before)
        X.edit_chunk(p, 0, {f: '' for f in fill})
        look.ok(CA.unwritten(me.chunk(p, 0), L))
        X.edit_chunk(p, 0, dict(fill, **{field: proposal + ('あ' if L.reading else ' a')}))
        before = raw(p)
        look.refused(X.Refused, X.edit_chunk, p, 0, {f: '' for f in fill})
        look.eq(raw(p), before)
    look.said(t, "book hand edits a seeded reading is blank only until something is written")


@test("glosses: by hand, a book: a word line corrected on a blank chunk proposes its reading again")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        p = me.drafted_book(code)
        c = me.chunk(p, 0)
        field, was = wordline.seed(c, L)
        look.ok(was and c[field] == was and CA.unwritten(c, L))
        line = read_otherwise(c['words'], L)
        X.edit_chunk(p, 0, {'words': line})
        now = me.chunk(p, 0)
        proposal = wordline.seed(now, L)[1]
        look.ok(proposal != was)
        look.eq((now['words'], now[field]), (line, proposal))
        look.ok(CA.unwritten(now, L))
        rc, out = me.check_batch(p)
        look.eq(rc, 0)
        look.has('\n0 errors, 0 warnings, 1 note', out)
        X.edit_chunk(p, 0, {'words': ''})
        now = me.chunk(p, 0)
        look.eq((now['words'], now[field]), ('', ''))
        look.ok(CA.unwritten(now, L))
        typed = {'ja': 'てすとです', 'zh': 'ceshi'}[code]
        q = me.drafted_book(code)
        fresh = me.chunk(q, 0)
        look.eq(fresh[field], wordline.seed(fresh, L)[1])
        X.edit_chunk(q, 0, {'words': read_otherwise(fresh['words'], L), field: typed})
        now = me.chunk(q, 0)
        look.eq(now[field], typed)
        look.no(CA.unwritten(now, L))
        X.edit_chunk(p, 1, {'en': 'a meaning'})
        c = me.chunk(p, 1)
        X.edit_chunk(p, 1, {'words': read_otherwise(c['words'], L)})
        look.eq(me.chunk(p, 1)[field], c[field])
        look.ok(wordline.seed(me.chunk(p, 1), L)[1] != c[field])
    look.said(t, "book hand edits a word line corrected on a blank chunk proposes its reading again")


@test("glosses: by hand, a video: one box filled on a blank chunk is saved")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        look.ok(CA.unwritten(me.seg_chunk(v, i, k), L))
        got = A.edit_chunk(v, i, k, {'en': 'a meaning, and nothing else'})
        look.eq(got['en'], 'a meaning, and nothing else')
        look.eq(me.seg_chunk(v, i, k)['en'], 'a meaning, and nothing else')
        A.edit_chunk(v, i, k, {'voc': 'a word · a meaning'})
        look.eq(me.seg_chunk(v, i, k)['voc'], 'a word · a meaning')
    look.said(t, "video hand edits one box filled on a blank chunk is saved")


@test("glosses: by hand, a video: emptying one box a finished gloss needs is refused")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.fixture_video(code)
        i, k = me.complete_video_chunk(v, L)
        before = raw(me.ann_path(v))
        for f in required(L):
            cm = look.refused(ValueError, A.edit_chunk, v, i, k, {f: ''})
            look.has('"delete gloss"', str(cm))
            t.eq(raw(me.ann_path(v)), before, 'a refusal writes nothing')
        look.refused(ValueError, A.edit_chunk, v, i, k, {f: '' for f in required(L)})
        look.eq(raw(me.ann_path(v)), before)
    look.said(t, "video hand edits emptying one box a finished gloss needs is refused")


@test("glosses: by hand, a video: a delete empties every box and keeps the rest")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.fixture_video(code)
        i, k = me.complete_video_chunk(v, L)
        A.edit_chunk(v, i, k, {'col': 'blue'})
        ann = A.read(v)
        ann['segments'][i]['chunks'][k]['note'] = 'a note of mine'
        A.write(v, ann)
        was, before = (dict(me.seg_chunk(v, i, k)), raw(me.ann_path(v)))
        A.edit_chunk(v, i, k, deleted(GLOSS, L))
        now = me.seg_chunk(v, i, k)
        look.no(any((f in now for f in GLOSS)))
        look.eq({f: now.get(f) for f in ('fa', 'col', 'note')}, {'fa': was['fa'], 'col': 'blue', 'note': 'a note of mine'})
        look.ok(CA.unwritten(now, L))
        t.eq(CA.check(v)[0], [], 'a blank chunk is legal')
        A.edit_chunk(v, i, k, {f: was[f] for f in GLOSS if was.get(f)})
        t.eq(raw(me.ann_path(v)), before, 'undone byte for byte')
    look.said(t, "video hand edits a delete empties every box and keeps the rest")


@test("glosses: by hand, a video: a delete keeps the word line")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        A.edit_chunk(v, i, k, {'en': 'a meaning', 'voc': 'a word'})
        was = dict(me.seg_chunk(v, i, k))
        look.ok(was.get('words'))
        A.edit_chunk(v, i, k, deleted(GLOSS, L))
        now = me.seg_chunk(v, i, k)
        look.eq((now['fa'], now['words']), (was['fa'], was['words']))
        look.no(any((now.get(f) for f in GLOSS)))
    look.said(t, "video hand edits a delete keeps the word line")


@test("glosses: by hand, a video: blank over blank changes nothing")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        c = me.seg_chunk(v, i, k)
        blank = {f: '' for f in GLOSS if f in c and (not c[f])}
        look.has('en', blank)
        A.edit_chunk(v, i, k, blank)
        look.ok(same(me.seg_chunk(v, i, k), c))
        A.edit_chunk(v, i, k, {'voc': 'a word'})
        was = me.seg_chunk(v, i, k)
        A.edit_chunk(v, i, k, {f: '' for f in required(L) if not was.get(f)})
        look.ok(same(me.seg_chunk(v, i, k), was))
    look.said(t, "video hand edits blank over blank changes nothing")


@test("glosses: by hand, a video: the vocabulary may always be emptied")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.fixture_video(code)
        i, k = me.complete_video_chunk(v, L)
        was = me.seg_chunk(v, i, k)
        A.edit_chunk(v, i, k, {'voc': ''})
        now = me.seg_chunk(v, i, k)
        look.lacks('voc', now)
        look.eq([now[f] for f in required(L)], [was[f] for f in required(L)])
    look.said(t, "video hand edits the vocabulary may always be emptied")


@test("glosses: by hand, a video: a seeded reading is blank only until something is written")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        c = me.seg_chunk(v, i, k)
        field, proposal = wordline.seed(c, L)
        look.eq((field, c[field]), ('kana' if L.reading else 'tr', proposal))
        t.ok(proposal and CA.unwritten(c, L), "the proposal is nobody's")
        look.eq(CA.gloss_state(v)[0], CA.gloss_state(v)[1])
        A.edit_chunk(v, i, k, {field: ''})
        A.edit_chunk(v, i, k, {field: proposal})
        look.ok(CA.unwritten(me.seg_chunk(v, i, k), L))
        fill = dict({'en': 'a meaning'}, **{'tr': 'a reading'} if L.reading else {})
        A.edit_chunk(v, i, k, fill)
        c = me.seg_chunk(v, i, k)
        t.ok(CA.complete(c, L), 'the seeded reading counts as there')
        look.eq(CA.check(v)[0], [])
        before = raw(me.ann_path(v))
        cm = look.refused(ValueError, A.edit_chunk, v, i, k, {field: ''})
        look.has('"delete gloss"', str(cm))
        look.eq(raw(me.ann_path(v)), before)
        A.edit_chunk(v, i, k, {f: '' for f in fill})
        look.ok(CA.unwritten(me.seg_chunk(v, i, k), L))
        A.edit_chunk(v, i, k, dict(fill, **{field: proposal + ('あ' if L.reading else ' a')}))
        before = raw(me.ann_path(v))
        look.refused(ValueError, A.edit_chunk, v, i, k, {f: '' for f in fill})
        look.eq(raw(me.ann_path(v)), before)
    look.said(t, "video hand edits a seeded reading is blank only until something is written")


@test("glosses: by hand, a video: a word line corrected on a blank chunk proposes its reading again")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        c = me.seg_chunk(v, i, k)
        field, was = wordline.seed(c, L)
        look.ok(was and c[field] == was and CA.unwritten(c, L))
        line = read_otherwise(c['words'], L)
        A.edit_chunk(v, i, k, {'words': line})
        now = me.seg_chunk(v, i, k)
        proposal = wordline.seed(now, L)[1]
        look.ok(proposal != was)
        look.eq((now['words'], now[field]), (line, proposal))
        look.ok(CA.unwritten(now, L))
        blank, total = CA.gloss_state(v)
        look.eq(blank, total)
        look.eq(CA.check(v)[:2], ([], []))
        A.edit_chunk(v, i, k, {'words': ''})
        now = me.seg_chunk(v, i, k)
        look.eq((now.get('words'), now.get(field) or ''), (None, ''))
        look.ok(CA.unwritten(now, L))
        typed = {'ja': 'てすとです', 'zh': 'ceshi'}[code]
        w = me.drafted_video(code, vid='tstRuleVx' + code)
        fi, fk = me.first_glossable(w, L)
        fresh = me.seg_chunk(w, fi, fk)
        look.eq(fresh[field], wordline.seed(fresh, L)[1])
        A.edit_chunk(w, fi, fk, {'words': read_otherwise(fresh['words'], L), field: typed})
        now = me.seg_chunk(w, fi, fk)
        look.eq(now.get(field), typed)
        look.no(CA.unwritten(now, L))
        i2, k2 = next(((n, j) for n, sg in enumerate(A.read(v)['segments']) if not sg.get('plain') for j, x in enumerate(sg.get('chunks') or []) if (n, j) != (i, k) and x.get('words')))
        A.edit_chunk(v, i2, k2, {'en': 'a meaning'})
        c = me.seg_chunk(v, i2, k2)
        A.edit_chunk(v, i2, k2, {'words': read_otherwise(c['words'], L)})
        look.eq(me.seg_chunk(v, i2, k2)[field], c[field])
        look.ok(wordline.seed(me.seg_chunk(v, i2, k2), L)[1] != c[field])
    look.said(t, "video hand edits a word line corrected on a blank chunk proposes its reading again")


@test("glosses: by hand, a video: a stray kana is no gloss where the language has no reading")
def _(t):
    me = Scratch(t)
    look = me.look
    for vj in sorted(glob.glob(os.path.join(FIX, 'videos', '*', '*', 'video.json'))):
        with io.open(vj, encoding='utf-8') as f:
            L = languages.get(json.load(f)['language'])
        if L.reading:
            continue
        v = me.fresh(os.path.basename(os.path.dirname(vj)))
        shutil.copytree(os.path.dirname(vj), v)
        i, k = me.first_glossable(v, L)
        ann = A.read(v)
        was = dict(ann['segments'][i]['chunks'][k])
        look.ok(CA.complete(was, L))
        ann['segments'][i]['chunks'][k]['kana'] = 'a reading a model added'
        A.write(v, ann)
        errors, warnings, _n = CA.check(v)
        look.eq(errors, [])
        look.has('segment %d (start %s) chunk %d: kana on a chunk of a language with no reading -- ignored' % (i, ann['segments'][i]['start'], k), warnings)
        A.edit_chunk(v, i, k, {f: '' for f in GLOSS})
        now = me.seg_chunk(v, i, k)
        look.no([f for f in GLOSS if f in now])
        look.eq(CA.check(v)[0], [])
        A.write(v, ann)
        A.edit_chunk(v, i, k, deleted(GLOSS, L))
        now = me.seg_chunk(v, i, k)
        look.eq({f: now[f] for f in GLOSS if f in now}, {'kana': 'a reading a model added'})
        look.ok(CA.unwritten(now, L))
        look.eq(CA.gloss_state(v)[0], 1)
        t.eq(CA.check(v)[0], [], 'not half glossed: nothing is missing')
        look.no(CA.unwritten({'fa': '山', 'kana': 'やま'}, languages.get('ja')))
    look.said(t, "video hand edits a stray kana is no gloss where the language has no reading")


@test("glosses: cut and joined: a blank book chunk divides into two blank halves")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.drafted_book(code)
        pv = X.divide_preview(p, 0)
        for c in pv['cuts']:
            me.own_reading([c['first'], c['second']], L)
        cut, a, b = me.book_cut(p, 0)
        X.split_chunk(p, 0, a, b)
        halves = X.read_chunks(p)[:2]
        look.eq([h['fa'] for h in halves], [cut['a'], cut['b']])
        me.own_reading(halves, L)
        X.merge_chunks(p, 0)
        one = me.chunk(p, 0)
        look.eq(one['fa'], cut['a'] + L.word_sep + cut['b'])
        me.own_reading([one], L)
    look.said(t, "cut and join a blank book chunk divides into two blank halves")


@test("glosses: cut and joined: a half glossed book chunk cuts and joins")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        p = me.drafted_book(code)
        X.edit_chunk(p, 0, {'voc': 'a word'})
        cut, a, b = me.book_cut(p, 0)
        X.split_chunk(p, 0, dict(a, en='a meaning'), b)
        first, second = X.read_chunks(p)[:2]
        look.eq((first['en'], second['en']), ('a meaning', ''))
        X.edit_chunk(p, 1, deleted(second['fields'], L))
        X.merge_chunks(p, 0)
        one = me.chunk(p, 0)
        look.eq(one['fa'], cut['a'] + L.word_sep + cut['b'])
        look.no(CA.unwritten(one, L))
        q = me.fixture_book(code)
        k = me.complete_book_chunk(q, L)
        cut, a, b = me.book_cut(q, k)
        X.split_chunk(q, k, a, dict(b, en=''))
        look.eq(me.chunk(q, k + 1)['en'], '')
    look.said(t, "cut and join a half glossed book chunk cuts and joins")


@test("glosses: cut and joined: a blank video chunk divides into two blank halves")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        pv = A.divide_preview(v, i, k)
        for c in pv['cuts']:
            me.own_reading([c['first'], c['second']], L)
        cut, a, b = me.video_cut(v, i, k)
        A.split_chunk(v, i, k, a, b)
        halves = A.read(v)['segments'][i]['chunks'][k:k + 2]
        look.eq([h['fa'] for h in halves], [cut['a'], cut['b']])
        me.own_reading(halves, L)
        look.eq(CA.check(v)[0], [])
        A.merge_chunks(v, i, k)
        me.own_reading([me.seg_chunk(v, i, k)], L)
        look.eq(CA.check(v)[0], [])
    look.said(t, "cut and join a blank video chunk divides into two blank halves")


@test("glosses: cut and joined: a half glossed video chunk cuts and joins")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.drafted_video(code)
        i, k = me.first_glossable(v, L)
        A.edit_chunk(v, i, k, {'voc': 'a word'})
        cut, a, b = me.video_cut(v, i, k)
        A.split_chunk(v, i, k, dict(a, en='a meaning'), b)
        first, second = A.read(v)['segments'][i]['chunks'][k:k + 2]
        look.eq((first.get('en'), second.get('en') or ''), ('a meaning', ''))
        A.edit_chunk(v, i, k + 1, deleted(GLOSS, L))
        A.merge_chunks(v, i, k)
        one = me.seg_chunk(v, i, k)
        look.no(CA.unwritten(one, L))
        w = me.fixture_video(code)
        i, k = me.complete_video_chunk(w, L)
        cut, a, b = me.video_cut(w, i, k)
        A.split_chunk(w, i, k, a, dict(b, en=''))
        look.no(me.seg_chunk(w, i, k + 1).get('en'))
    look.said(t, "cut and join a half glossed video chunk cuts and joins")


@test("glosses: the checkers: check batch counts the blank and refuses the half glossed")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        p = me.drafted_book(code)
        d = os.path.dirname(p)
        para = para_json(books.Book(d))
        n = sum((len(s['chunks']) for s in para['ann']['sentences']))
        rc, blank = me.check_batch(p, para)
        look.eq(rc, 0)
        look.has('\n0 errors, 0 warnings, 1 note', blank)
        look.eq(NOTE.findall(blank), [(str(n), str(n))])
        half = json.loads(json.dumps(para))
        half['ann']['sentences'][0]['chunks'][0]['voc'] = 'a word'
        rc, out = me.check_batch(p, half)
        look.eq(rc, 1 + sum((1 for f in required(books.Book(d).lang) if f != 'en' and (not half['ann']['sentences'][0]['chunks'][0].get(f)))))
        look.has('ERROR empty en for ', out)
        look.eq(NOTE.findall(out), [(str(n - 1), str(n))])
        mp = os.path.join(d, 'book.json')
        with io.open(mp, encoding='utf-8') as f:
            meta = json.load(f)
        with io.open(mp, 'w', encoding='utf-8') as f:
            json.dump(dict(meta, draft=True), f, ensure_ascii=False)
        look.eq(me.check_batch(p, para), (0, blank))
        look.eq(me.check_batch(p, half), (rc, out))
    look.said(t, "checkers check batch counts the blank and refuses the half glossed")


@test("glosses: the checkers: check annotations counts the blank and refuses the half glossed")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.drafted_video(code)
        blank_n, total = CA.gloss_state(v)
        look.ok(0 < blank_n == total)
        look.eq(CA.check(v)[:2], ([], []))
        rc, blank = me.cli(v)
        look.eq(rc, 0)
        look.eq(VNOTE.findall(blank), [(str(total), str(total))])
        i, k = me.first_glossable(v, L)
        A.edit_chunk(v, i, k, {'voc': 'a word'})
        errors = CA.check(v)[0]
        missing = [f for f in CA.required(me.seg_chunk(v, i, k), L) if not (me.seg_chunk(v, i, k).get(f) or '').strip()]
        look.has('en', missing)
        look.eq(errors, ['segment %d (start %s) chunk %d: missing %r' % (i, A.read(v)['segments'][i]['start'], k, f) for f in missing])
        rc, half = me.cli(v)
        look.eq(rc, 1)
        look.eq(VNOTE.findall(half), [(str(total - 1), str(total))])
        mp = os.path.join(v, 'video.json')
        with io.open(mp, encoding='utf-8') as f:
            meta = json.load(f)
        with io.open(mp, 'w', encoding='utf-8') as f:
            json.dump(dict(meta, draft=True), f, ensure_ascii=False, indent=2)
        look.eq(me.cli(v), (1, half))
        look.eq(CA.check(v)[0], errors)
    look.said(t, "checkers check annotations counts the blank and refuses the half glossed")


@test("glosses: the checkers: the bundle door notes a half glossed chunk and refuses the rest")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        L = languages.get(code)
        v = me.fixture_video(code)
        vid = os.path.basename(v)
        i, k = me.complete_video_chunk(v, L)
        notes = bundle._check_video(v, vid, code, 'en')
        look.no(any(('half glossed' in n for n in notes)))
        A.edit_chunk(v, i, k, deleted(GLOSS, L))
        notes = bundle._check_video(v, vid, code, 'en')
        look.no(any(('half glossed' in n for n in notes)))
        A.edit_chunk(v, i, k, {'voc': 'a word'})
        t.ok(CA.check(v)[0], 'an error to the checker')
        notes = bundle._check_video(v, vid, code, 'en')
        look.eq([n for n in notes if 'half glossed' in n], ['1 chunk half glossed -- kept, not refused: finish it in the player'])
        ann = A.read(v)
        ann['segments'][i]['chunks'][k]['col'] = 'purple'
        A.write(v, ann)
        cm = look.refused(bundle.BundleError, bundle._check_video, v, vid, code, 'en')
        look.has('purple', str(cm))
        look.lacks('missing', str(cm))
    look.said(t, "checkers the bundle door notes a half glossed chunk and refuses the rest")


@test("glosses: the checkers: every fixture transcript drafts into a video that checks clean")
def _(t):
    me = Scratch(t)
    look = me.look
    for vj in sorted(glob.glob(os.path.join(FIX, 'videos', '*', '*', 'video.json'))):
        src = os.path.dirname(vj)
        with io.open(vj, encoding='utf-8') as f:
            code = json.load(f)['language']
        with io.open(os.path.join(src, 'transcript.txt'), encoding='utf-8') as f:
            transcript = f.read()
        with proposing(code):
            v = draft.video_from_transcript(transcript, code, video_id=os.path.basename(src), into=me.fresh('videos'))['dir']
        blank, total = CA.gloss_state(v)
        look.ok(0 < blank == total)
        rc, out = me.cli(v)
        look.eq(rc, 0)
        look.has('0 error(s), 0 warning(s)', out)
        look.eq(VNOTE.findall(out), [(str(total), str(total))])
    look.said(t, "checkers every fixture transcript drafts into a video that checks clean")


@test("glosses: the checkers: a book drafted without word lines is not warned for them")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in ('ja', 'zh'):
        L = languages.get(code)
        with patch.object(draft.words, 'line', lambda fa, code, reading='': ''):
            r = draft.book_from_text(' '.join(TEXT[code]), code, 't', slug='t-' + code, into=me.fresh('books'))
        p = os.path.join(r['dir'], 'ch1.tex')
        look.no([c for c in X.read_chunks(p) if c['words']])
        rc, out = me.check_batch(p)
        look.eq(rc, 0)
        look.has('\n0 errors, 0 warnings, 1 note', out)
        look.lacks('has words', out)
        X.edit_chunk(p, 0, {f: 'a gloss' for f in required(L)})
        rc, out = me.check_batch(p)
        look.eq(rc, 0)
        look.has('no chunk of this paragraph has words', out)
        look.has('\n0 errors, 1 warnings, 1 note', out)
    look.said(t, "checkers a book drafted without word lines is not warned for them")


@test("glosses: the checkers: a blank chapter leaves the glossed ones as they were")
def _(t):
    me = Scratch(t)
    look = me.look
    for bj in sorted(glob.glob(os.path.join(FIX, 'books', '*', 'mini-*', 'book.json'))):
        rel = os.path.relpath(os.path.dirname(bj), os.path.join(FIX, 'books'))
        with io.open(bj, encoding='utf-8') as f:
            code = json.load(f)['language']
        d = me.fresh(os.path.basename(rel))
        shutil.copytree(os.path.dirname(bj), d, ignore=shutil.ignore_patterns('reader', '*.pdf', '*.aux', '*.log', '*.toc', '*.out'))
        p = os.path.join(d, 'ch1.tex')
        glossed = me.check_batch(p)
        with io.open(os.path.join(d, 'source', 'paras', 'ch1_p00.txt'), encoding='utf-8') as f:
            text = f.read()
        for chapter, how in enumerate(chunker.WAYS, 2):
            with proposing(code):
                draft.add_to_book(d, text, how=how)
            book = books.Book(d)
            para = para_json(book, chapter=chapter)
            n = sum((len(s['chunks']) for s in para['ann']['sentences']))
            look.ok(n and all((CA.unwritten(c, book.lang) for s in para['ann']['sentences'] for c in s['chunks'])))
            rc, out = me.check_batch(p, para)
            look.eq(rc, 0)
            look.has('\n0 errors, 0 warnings, 1 note', out)
            look.eq(NOTE.findall(out), [(str(n), str(n))])
            t.eq(me.check_batch(p), glossed, "the finished chapter's paragraph, word for word")
        if book.lang.code == 'fa':
            t.ok('POINTING' in glossed[1], 'the warnings are there to keep')
    look.said(t, "checkers a blank chapter leaves the glossed ones as they were")


@test("glosses: a draft: a draft writes no flag")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        with proposing(code):
            r = draft.book_from_text(' '.join(TEXT[code]), code, 't', slug='t')
            look.lacks('draft', r)
            look.lacks('draft', json.loads(r['files']['book.json']))
            v = draft.video_from_transcript('0:00\n%s\n' % TEXT[code][0], code, video_id='tstRuleVd' + code)
            look.lacks('draft', v)
            look.lacks('draft', json.loads(v['files']['video.json']))
            for text in list(r['files'].values()) + list(v['files'].values()):
                look.lacks('"draft"', text)
    look.said(t, "drafting a draft writes no flag")


@test("glosses: a draft: a video id is one video in every language")
def _(t):
    me = Scratch(t)
    look = me.look
    into = me.fresh('videos')
    vid = 'tstRuleVdAB'
    transcript = {c: '0:00\n%s\n' % TEXT[c][0] for c in CODES}
    with proposing('fa'):
        first = draft.video_from_transcript(transcript['fa'], 'fa', video_id=vid, into=into)
    look.ok(os.path.isfile(os.path.join(first['dir'], 'annotations.json')))
    for code in CODES:
        L = languages.get(code)
        with proposing(code):
            cm = look.refused(ValueError, draft.video_from_transcript, transcript[code], code, video_id=vid, into=into)
        said = str(cm)
        look.has('already exists', said)
        look.eq('one id cannot be two videos' in said, code != 'fa')
        if code != 'fa':
            t.eq(bool(os.path.exists(os.path.join(into, L.folder, vid))), False, 'and nothing is written')
    look.eq(sorted(os.listdir(into)), [languages.get('fa').folder])
    look.said(t, "drafting a video id is one video in every language")


@test("glosses: a draft: verify book reads an indented chunk")
def _(t):
    me = Scratch(t)
    look = me.look
    for code in CODES:
        p = me.fixture_book(code)
        d = os.path.dirname(p)
        verify = lambda: D.said(verify_book.main, d)['out']
        flat = verify()
        built = re.search('(\\d+) paragraphs built, \\1 reproduce', flat)
        look.ok(built)
        with io.open(p, encoding='utf-8') as f:
            tex = f.read()
        indented = re.sub('^(\\\\(?:parnum|ch[a-z]*)\\{)', '  \\1', tex, flags=re.M)
        look.ok(indented != tex)
        with io.open(p, 'w', encoding='utf-8') as f:
            f.write(indented)
        look.eq(verify().splitlines()[-1], flat.splitlines()[-1])
        c = X.read_chunks(p)[1]
        a, b = c['span']
        call = indented[a:b].replace('{%s}' % c['fa'], '{%s}' % (c['fa'] + c['fa'][-1]), 1)
        look.ok(call != indented[a:b])
        with io.open(p, 'w', encoding='utf-8') as f:
            f.write(indented[:a] + call + indented[b:])
        look.has(' 1 mismatched', verify())
    look.said(t, "drafting verify book reads an indented chunk")
