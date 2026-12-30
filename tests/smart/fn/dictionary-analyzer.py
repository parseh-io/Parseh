# SPDX-License-Identifier: GPL-3.0-or-later
"""The optional analyzers, from the common records to what uses them (a0.6.0).

Standard library only, under any Python: the backends here are fakes, and the three
real adapters are held to saved output or to fakes of the two calls they make.  What
the real programs answer is tests/analyzer_real.py's business, in their environment.
Temporary stores and dictionaries throughout; nothing under config/ is touched.
"""
from unittest import mock
import json
import urllib.error
import os
import sys
import tempfile
import threading

import analysisconfig
import analysispins
import analyzer as A
import analyzer_farahidi
import analyzer_starlang
import analyzer_udpipe
import chunker
import evidence
import door
from fn import test
import inproc
import getanalysis
import lookup
import lookupassist
import scene
import web

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


ROOT = str(door.ROOT)


class Fake:
    """A backend that reads each space-separated word as itself, upper-cased as a
    lemma, each word's head the next word, and can be told to misbehave."""
    def __init__(self, name="udpipe", codes=("en", "de", "fa", "ar", "tr", "it", "hi", "es", "fr"), usable=True):
        self.name, self.codes, self.usable = name, codes, usable
        self.calls, self.version, self.mangle, self.fail = 0, "1", None, None

    def languages(self):
        return self.codes

    def status(self, code):
        return {"package": True, "resource": self.usable, "usable": self.usable, "loaded": False,
                "version": self.version, "resource_id": "fake", "why": "" if self.usable else "not here"}

    def analyze(self, code, text, syntax=False, context=""):
        self.calls += 1
        if self.fail:
            raise A.BackendError(self.fail)
        tokens = []
        spans = A.source_tokens(text)
        for i, (s, e) in enumerate(spans):
            word = A.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source=self.name, status=A.CONTEXTUAL,
                          lemma=text[s:e].upper(), upos="NOUN", feats={"Number": "Sing"},
                          head="s0.w%d" % (i + 2) if syntax and i + 1 < len(spans) else None,
                          relation="det" if syntax and i + 1 < len(spans) else "root" if syntax else None,
                          start=s, end=e, surface=text[s:e])
            tokens.append(A.Token(id="t%d" % i, start=s, end=e, surface=text[s:e], sentence="s0", words=(word,)))
        r = A.Result(language=code, text=text, outcome=A.OK, context=context, backend=self.name,
                     resources=(A.Resource(self.name, self.version, "fake"),),
                     sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))
        return self.mangle(r) if self.mangle else r


def simple(text, tokens=()):
    return A.Result(language="en", text=text, outcome=A.OK, sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


class Records:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()

    def tok(self, s, e, surface, i=0, **kw):
        return A.Token(id='t%d' % i, start=s, end=e, surface=surface, sentence='s0', **kw)


@test("dictionary: analyzer: exact slices are held to the text not to a normal form")
def _(t):
    me = Records(t)
    look = Look()
    cases = ['نمی\u200cخوانم', 'éa', 'كَتَبَ', 'a  b', '日本語 abc', '😀 x']
    for text in cases:
        for s, e in A.source_tokens(text):
            look.eq(text[s:e], text[s:e])
        spans = A.source_tokens(text)
        result = simple(text, [me.tok(s, e, text[s:e], i) for i, (s, e) in enumerate(spans)])
        A.validate(result)
    look.refused(A.AlignmentError, A.validate, simple('é', [me.tok(0, 2, 'é')]))
    look.said(t, "exact slices are held to the text not to a normal form")


@test("dictionary: analyzer: tokens keep joiners and marks inside and punctuation apart")
def _(t):
    me = Records(t)
    look = Look()
    text = "نمی\u200cخوانم، l'uomo؟"
    look.eq([text[s:e] for s, e in A.source_tokens(text)], ['نمی\u200cخوانم', '،', "l'uomo", '؟'])
    look.said(t, "tokens keep joiners and marks inside and punctuation apart")


@test("dictionary: analyzer: a repeated word is two tokens at two places")
def _(t):
    me = Records(t)
    look = Look()
    text = 'the cat the'
    spans = A.source_tokens(text)
    look.eq(spans[0], (0, 3))
    look.eq(spans[2], (8, 11))
    look.said(t, "a repeated word is two tokens at two places")


@test("dictionary: analyzer: out of order overlap and outside sentence are refused")
def _(t):
    me = Records(t)
    look = Look()
    look.refused(A.AlignmentError, A.validate, simple('ab cd', [me.tok(3, 5, 'cd', 0), me.tok(0, 2, 'ab', 1)]))
    look.refused(A.AlignmentError, A.validate, A.Result(language='en', text='ab cd', outcome=A.OK, sentences=(('s0', 0, 2),), tokens=(me.tok(3, 5, 'cd'),)))
    look.said(t, "out of order overlap and outside sentence are refused")


@test("dictionary: analyzer: a multiword token has words without spans of their own")
def _(t):
    me = Records(t)
    look = Look()
    words = (A.Word(id='s0.w1', token='t0', source='x', lemma='zu'), A.Word(id='s0.w2', token='t0', source='x', lemma='dem'))
    result = simple('Zum', [me.tok(0, 3, 'Zum', words=words)])
    A.validate(result)
    look.eq(result.tokens[0].lemmas(), ['zu', 'dem'])
    bad = (A.Word(id='s0.w1', token='t0', source='x', start=0, end=2, surface='zz'),)
    look.refused(A.AlignmentError, A.validate, simple('Zum', [me.tok(0, 3, 'Zum', words=bad)]))
    look.said(t, "a multiword token has words without spans of their own")


@test("dictionary: analyzer: a head must exist and stay in its sentence")
def _(t):
    me = Records(t)
    look = Look()
    loose = (A.Word(id='s0.w1', token='t0', source='x', head='s0.w9'),)
    look.refused(A.AlignmentError, A.validate, simple('a', [me.tok(0, 1, 'a', words=loose)]))
    far = A.Result(language='en', text='a b', outcome=A.OK, sentences=(('s0', 0, 1), ('s1', 2, 3)), tokens=(A.Token(id='t0', start=0, end=1, surface='a', sentence='s0', words=(A.Word(id='s0.w1', token='t0', source='x', head='s1.w1'),)), A.Token(id='t1', start=2, end=3, surface='b', sentence='s1', words=(A.Word(id='s1.w1', token='t1', source='x'),))))
    look.refused(A.AlignmentError, A.validate, far)
    look.said(t, "a head must exist and stay in its sentence")


@test("dictionary: analyzer: a result cannot be changed after it is made")
def _(t):
    me = Records(t)
    look = Look()
    w = A.Word(id='s0.w1', token='t0', source='x', feats={'a': 'b'})
    with look.raises(TypeError):
        w.feats['a'] = 'c'
    with look.raises(Exception):
        w.lemma = 'z'
    look.said(t, "a result cannot be changed after it is made")


@test("dictionary: analyzer: the plain form comes back the same")
def _(t):
    me = Records(t)
    look = Look()
    c = A.Candidate(source='x', rank=0, lemma='a', feats={'Case': 'Nom'}, clitics=({'kind': 'p', 'form': 'و'},), raw={'tag': 'UNKNOWN'})
    it = A.Token(id='t0', start=0, end=1, surface='a', sentence='s0', candidates=(c,), selection=A.Selection(source='x', lemma='a', lemma_status=A.CONTEXTUAL))
    r = simple('a', [it])
    back = A.from_plain(json.loads(json.dumps(A.to_plain(r))))
    look.eq(back.tokens[0].candidates[0].raw['tag'], 'UNKNOWN')
    look.eq(back.tokens[0].selection.lemma_status, A.CONTEXTUAL)
    look.eq(dict(back.tokens[0].candidates[0].feats), {'Case': 'Nom'})
    look.said(t, "the plain form comes back the same")


class Requests:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()


@test("dictionary: analyzer: every outcome is an answer")
def _(t):
    me = Requests(t)
    look = Look()
    A.reset([Fake()])
    look.eq(A.analyze('zz', 'x').outcome, A.UNSUPPORTED)
    look.eq(A.analyze('en', '   ').outcome, A.EMPTY)
    look.eq(A.analyze('en', 'x y').outcome, A.OK)
    A.reset([Fake(usable=False)])
    r = A.analyze('en', 'x')
    look.eq(r.outcome, A.UNAVAILABLE)
    look.has('not here', r.diagnostics[0])
    A.reset([Fake()])
    look.eq(A.analyze('en', 'x' * (A.MAX_TEXT + 1)).outcome, A.FAILED)
    look.said(t, "every outcome is an answer")


@test("dictionary: analyzer: nothing is asked of a backend for status")
def _(t):
    me = Requests(t)
    look = Look()
    f = Fake()
    A.reset([f])
    look.ok(A.available('en'))
    look.no(A.available('zz'))
    look.ok(A.about('en')['morphology']['usable'])
    look.eq(f.calls, 0)
    look.said(t, "nothing is asked of a backend for status")


@test("dictionary: analyzer: a failure is a result and is not remembered")
def _(t):
    me = Requests(t)
    look = Look()
    f = Fake()
    f.fail = 'it fell over'
    A.reset([f])
    r = A.analyze('en', 'a b')
    look.eq(r.outcome, A.FAILED)
    look.has('it fell over', r.diagnostics[0])
    f.fail = None
    look.eq(A.analyze('en', 'a b').outcome, A.OK)
    look.said(t, "a failure is a result and is not remembered")


@test("dictionary: analyzer: an answer that does not fit is a failure")
def _(t):
    me = Requests(t)
    look = Look()
    f = Fake()
    A.reset([f])
    def wrong_offset(r):
        it = r.tokens[0]
        return A.Result(**dict(A._fields(r), tokens=(A.Token(**dict(A._fields(it), start=it.start + 1)),)))
    f.mangle = wrong_offset
    r = A.analyze('en', 'ab cd')
    look.eq(r.outcome, A.FAILED)
    f.mangle = lambda r: A.Result(**dict(A._fields(r), text='other'))
    look.eq(A.analyze('en', 'ab cd e').outcome, A.FAILED)
    look.said(t, "an answer that does not fit is a failure")


@test("dictionary: analyzer: the cache is exact and bounded")
def _(t):
    me = Requests(t)
    look = Look()
    f = Fake()
    A.reset([f])
    a = A.analyze('en', 'a b')
    look.ok(A.analyze('en', 'a b') is a)
    look.eq(f.calls, 1)
    A.analyze('en', 'a b ')
    A.analyze('en', 'a b', syntax=True)
    A.analyze('en', 'a b', context='here')
    look.eq(f.calls, 4)
    f.version = '2'
    look.ok(A.analyze('en', 'a b') is not a)
    with mock.patch.object(A, 'MAX_RESULTS', 3):
        for i in range(10):
            A.analyze('en', 'w%d' % i)
        look.ok(len(A._CACHE) <= 3)
    look.said(t, "the cache is exact and bounded")


@test("dictionary: analyzer: clear cache stops a running request putting its answer back")
def _(t):
    me = Requests(t)
    look = Look()
    f = Fake()
    A.reset([f])
    real = f.analyze
    def slow(*a, **k):
        A.clear_cache()
        return real(*a, **k)
    f.analyze = slow
    A.analyze('en', 'a')
    f.analyze = real
    calls = f.calls
    A.analyze('en', 'a')
    look.eq(f.calls, calls + 1)
    look.said(t, "clear cache stops a running request putting its answer back")


@test("dictionary: analyzer: concurrent requests all get good answers")
def _(t):
    me = Requests(t)
    look = Look()
    f = Fake()
    A.reset([f])
    got = []
    def ask(i):
        got.append(A.analyze('en', 'w%d x' % (i % 5)).ok)
    ts = [threading.Thread(target=ask, args=(i,)) for i in range(40)]
    [it.start() for it in ts]
    [it.join() for it in ts]
    look.eq(got, [True] * 40)
    look.said(t, "concurrent requests all get good answers")


@test("dictionary: analyzer: two backends pair only on the same span and stay apart")
def _(t):
    me = Requests(t)
    look = Look()
    morph, syn = (Fake('farahidi', ('ar',)), Fake('udpipe', ('ar',)))
    def merge_two(r):
        t0, t1 = (r.tokens[0], r.tokens[1])
        word = A.Word(id='s0.w1', token='t0', source='udpipe', lemma='JOINED', status=A.CONTEXTUAL)
        joined = A.Token(id='t0', start=t0.start, end=t1.end, surface=r.text[t0.start:t1.end], sentence='s0', words=(word,))
        return A.Result(**dict(A._fields(r), tokens=(joined,) + r.tokens[2:]))
    syn.mangle = merge_two
    A.reset([morph, syn])
    r = A.analyze('ar', 'a b c', syntax=True)
    look.eq(r.backend, 'farahidi+udpipe')
    look.eq(r.tokens[0].syntax, ())
    look.eq(r.tokens[0].words[0].source, 'farahidi')
    look.eq(r.tokens[2].syntax[0].source, 'udpipe')
    look.eq(r.tokens[2].words[0].source, 'farahidi')
    look.ok(any(('cut differently' in d for d in r.diagnostics)))
    look.said(t, "two backends pair only on the same span and stay apart")


@test("dictionary: analyzer: syntax that cannot be had costs only the syntax")
def _(t):
    me = Requests(t)
    look = Look()
    morph, syn = (Fake('farahidi', ('ar',)), Fake('udpipe', ('ar',), usable=False))
    A.reset([morph, syn])
    look.eq(A.analyze('ar', 'a b', syntax=True).outcome, A.OK)
    look.no(A.available('ar', syntax=True))
    look.ok(A.available('ar'))
    look.said(t, "syntax that cannot be had costs only the syntax")


CONLLU = """# newdoc
# sent_id = 1
# text = Zum Haus  gehen wir.
1-2\tZum\t_\t_\t_\t_\t_\t_\t_\tTokenRange=0:3
1\tZu\tzu\tADP\tAPPR\t_\t3\tcase\t_\t_
2\tdem\tder\tDET\tART\tCase=Dat\t3\tdet\t_\t_
3\tHaus\tHaus\tNOUN\tNN\tCase=Dat|Number=Sing\t0\troot\t_\tSpacesAfter=\\s\\s|TokenRange=4:8
3.1\tleer\t_\t_\t_\t_\t_\t_\t_\t_
4\tgehen\tgehen\tVERB\tVVFIN\t_\t3\tacl\t_\tTokenRange=10:15

# sent_id = 2
1\tgehen\tgehen\tVERB\tVVFIN\t_\t0\troot\t_\tTokenRange=16:21

"""


# The backends were trained on the straight apostrophe: a text with ’ or ʼ is given to them with ', and the
#     result says the text as written (French J’ was PROPN 158 times in 162 with ’, never with ').


class ApostropheAsTrained:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()


@test("dictionary: analyzer: the backend reads the straight one and the text stays as written")
def _(t):
    me = ApostropheAsTrained(t)
    look = Look()
    f = Fake()
    seen = []
    orig = f.analyze
    def spy(code, text, syntax=False, context=''):
        seen.append(text)
        return orig(code, text, syntax, context)
    f.analyze = spy
    A.reset([f])
    text = 'J’avais peur jusqu’à Ankaraʼya'
    r = A.analyze('fr', text, syntax=True)
    look.eq(seen, ["J'avais peur jusqu'à Ankara'ya"])
    look.eq(r.text, text)
    look.eq([it.surface for it in r.tokens], ['J’avais', 'peur', 'jusqu’à', 'Ankaraʼya'])
    look.eq([w.surface for it in r.tokens for w in it.words], ['J’avais', 'peur', 'jusqu’à', 'Ankaraʼya'])
    look.eq(A.analyze('fr', text, syntax=True), r)
    look.said(t, "the backend reads the straight one and the text stays as written")


@test("dictionary: analyzer: a text with the straight one is given as it is")
def _(t):
    me = ApostropheAsTrained(t)
    look = Look()
    f = Fake()
    A.reset([f])
    r = A.analyze('fr', "l'home", syntax=True)
    look.eq(r.text, "l'home")
    look.eq(r.tokens[0].surface, "l'home")
    look.said(t, "a text with the straight one is given as it is")


class Udpipe:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
    TEXT = 'Zum Haus  gehen gehen'


@test("dictionary: analyzer: a multiword token its words and an empty node")
def _(t):
    me = Udpipe(t)
    look = Look()
    r = analyzer_udpipe.from_conllu(CONLLU, 'de', me.TEXT, True)
    A.validate(r)
    look.eq([it.surface for it in r.tokens], ['Zum', 'Haus', 'gehen', 'gehen'])
    zum = r.tokens[0]
    look.eq([w.lemma for w in zum.words], ['zu', 'der'])
    look.eq(zum.words[0].start, None)
    look.eq(zum.words[0].head, 's0.w3')
    look.eq(r.tokens[1].words[0].head, None)
    look.eq(r.tokens[1].words[0].relation, 'root')
    look.eq(r.tokens[3].sentence, 's1')
    look.ok(any(('empty node' in d for d in r.diagnostics)))
    look.said(t, "a multiword token its words and an empty node")


@test("dictionary: analyzer: without syntax no dependency is kept")
def _(t):
    me = Udpipe(t)
    look = Look()
    r = analyzer_udpipe.from_conllu(CONLLU, 'de', me.TEXT, False)
    look.ok(all((w.head is None and w.relation is None for it in r.tokens for w in it.words)))
    look.said(t, "without syntax no dependency is kept")


@test("dictionary: analyzer: a range that is not the form fails")
def _(t):
    me = Udpipe(t)
    look = Look()
    look.refused(A.AlignmentError, analyzer_udpipe.from_conllu, CONLLU, 'de', 'Xum Haus  gehen gehen', True)
    look.refused(A.AlignmentError, analyzer_udpipe.from_conllu, '1\tHaus\tHaus\tNOUN\t_\t_\t0\troot\t_\t_\n', 'de', 'Haus', True)
    look.said(t, "a range that is not the form fails")


class Parsed:
    pass


def arabic(**kw):
    from dataclasses import make_dataclass
    a = dict(diacritized="كَتَبَ", lemma="كَتَبَ", root="كتب", stem="كَتَب", pos="فعل", tense="ماض", gender=None,
             number=None, person="غائب", voice="معلوم", proclitics=(), enclitics=(), inflections=(), score=0.5)
    a.update(kw)
    return make_dataclass("Analysis", list(a))(**a)


class Farahidi:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()

    def pick(self, token, lemma='كَتَبَ', analyzed=True, root='كتب'):
        p = Parsed()
        p.token, p.lemma, p.stem, p.root, p.analyzed = (token, lemma, 'كَتَب', root, analyzed)
        return p

    def result(self, text, analyses):
        spans = A.source_sentences(text, A.source_tokens(text))
        return analyzer_farahidi.build('ar', text, spans, analyses, lambda ws: [self.pick(w, analyzed=w != '.' and w != 'قفزخ') for w in ws])


@test("dictionary: analyzer: only the lemma is contextual and every candidate stays")
def _(t):
    me = Farahidi(t)
    look = Look()
    text = 'كتب كتب .'
    r = me.result(text, lambda w: [arabic(), arabic(lemma='كِتَاب', pos='اسم', voice=None, tense=None)])
    A.validate(r)
    s = r.tokens[0].selection
    look.eq(s.lemma_status, A.CONTEXTUAL)
    look.eq(s.analysis_status, A.LEXICAL)
    look.eq(s.analysis, None)
    look.eq(len(r.tokens[0].candidates), 2)
    look.eq(r.tokens[1].start, 4)
    look.eq(r.tokens[0].candidates[0].feats['Voice'], 'Act')
    look.eq(r.tokens[0].candidates[0].raw['voice'], 'معلوم')
    look.said(t, "only the lemma is contextual and every candidate stays")


@test("dictionary: analyzer: an unknown word says nothing rather than that it is its own lemma")
def _(t):
    me = Farahidi(t)
    look = Look()
    r = me.result('قفزخ .', lambda w: [])
    look.no(r.tokens[0].analyzed)
    look.eq(r.tokens[0].lemmas(), [])
    look.said(t, "an unknown word says nothing rather than that it is its own lemma")


@test("dictionary: analyzer: a sentinel is no root and a changed token is a failure")
def _(t):
    me = Farahidi(t)
    look = Look()
    look.eq(analyzer_farahidi.candidate(0, arabic(root='-')).root, None)
    look.eq(analyzer_farahidi.candidate(0, arabic(root='#')).root, None)
    look.refused(A.AlignmentError, analyzer_farahidi.build, 'ar', 'كتب', [[(0, 3)]], lambda w: [], lambda ws: [me.pick('كتاب')])
    look.said(t, "a sentinel is no root and a changed token is a failure")


@test("dictionary: analyzer: the parse string keeps all its groups and tags")
def _(t):
    look = Look()
    c = analyzer_starlang.candidate(0, 'yap', 'yap+VERB^DB+VERB+PASS+NEG+FUT+A3PL+PAST', 'VERB')
    look.eq(c.root, 'yap')
    look.eq(c.lemma, 'yapmak')
    look.eq(c.raw['groups'], ['VERB', 'VERB+PASS+NEG+FUT+A3PL+PAST'])
    for k, v in (('Voice', 'Pass'), ('Polarity', 'Neg'), ('Tense', 'Past'), ('Person', '3'), ('Number', 'Plur')):
        look.eq(c.feats[k], v)
    look.said(t, "the parse string keeps all its groups and tags")


@test("dictionary: analyzer: possession is not the subject")
def _(t):
    look = Look()
    c = analyzer_starlang.candidate(0, 'ev', 'ev+NOUN+A3PL+P1PL+ABL', 'NOUN')
    look.eq(c.lemma, 'ev')
    look.eq(dict(c.feats), {'Person': '3', 'Number': 'Plur', 'Person[psor]': '1', 'Number[psor]': 'Plur', 'Case': 'Abl'})
    look.said(t, "possession is not the subject")


@test("dictionary: analyzer: the citation form follows the last vowel")
def _(t):
    look = Look()
    look.eq(analyzer_starlang.citation('gel'), 'gelmek')
    look.eq(analyzer_starlang.citation('otur'), 'oturmak')
    look.said(t, "the citation form follows the last vowel")


@test("dictionary: analyzer: no parse is chosen and all are kept")
def _(t):
    look = Look()
    text = 'yüz xqzt'
    parses = {'yüz': [('yüz', 'yüz+ADJ', 'ADJ'), ('yüz', 'yüz+NOUN+A3SG+PNON+NOM', 'NOUN')], 'xqzt': []}
    r = analyzer_starlang.build('tr', text, A.source_sentences(text, A.source_tokens(text)), parses.get)
    A.validate(r)
    look.eq(r.tokens[0].selection, None)
    look.eq(len(r.tokens[0].candidates), 2)
    look.no(r.tokens[1].analyzed)
    look.said(t, "no parse is chosen and all are kept")


def dictionary(folder, code, rows):
    """A small dictionary: [(headword, pos, sense, [forms])]."""
    path = os.path.join(folder, "%s.db" % code)
    c = lookup.create(path)
    for head, pos, sense, forms in rows:
        cur = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense, sense_tags) VALUES (?,?,?,?,?,?)",
                        (head, "", "", pos, sense, ""))
        for f in list(forms) + [head]:
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (f, cur.lastrowid, ""))
    c.commit()
    c.close()


class Lemmas(Fake):
    """A backend that reads each word as the table says."""
    def __init__(self, table, contextual=True, upos="VERB", **kw):
        super().__init__(**kw)
        self.table, self.contextual, self.upos = table, contextual, upos

    def analyze(self, code, text, syntax=False, context=""):
        r = super().analyze(code, text, syntax, context)
        toks = []
        for t in r.tokens:
            lemma = self.table.get(t.surface)
            status = A.CONTEXTUAL if self.contextual else A.LEXICAL
            word = A.Word(id=t.words[0].id, token=t.id, source=self.name, status=status, lemma=lemma, upos=self.upos,
                          start=t.start, end=t.end, surface=t.surface)
            sel = A.Selection(source=self.name, lemma=lemma, lemma_status=status) if lemma else None
            toks.append(A.Token(**dict(A._fields(t), words=(word,), selection=sel)))
        return A.Result(**dict(A._fields(r), tokens=tuple(toks)))


class Lookup:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        patched(lookup, 'DICT_DIR', str(t.tmp))
        dictionary(str(t.tmp), 'it', [('andare', 'verb', 'to go', ['vado']), ('casa', 'noun', 'house', []), ('cane', 'noun', 'dog', ['cani']), ('canare', 'verb', 'to bay', ['cane'])])

    def look(self, text, mode, table, sentence='', **kw):
        A.reset([Lemmas(table, **kw)])
        r = lookup.look_up('it', text)
        return lookupassist.apply('it', r, text, sentence, mode)


@test("dictionary: analyzer: a word not found is found under its lemma and says so")
def _(t):
    me = Lookup(t)
    look = Look()
    r = lookup.look_up('it', 'andiamo')
    look.no(r['words'][0]['hits'])
    r = me.look('andiamo', 'assist', {'andiamo': 'andare'})
    w = r['words'][0]
    look.eq(w['hits'][0]['headword'], 'andare')
    look.eq(w['kind'], 'analyzer')
    look.has('andare', w['via'])
    look.ok(w['machine']['rescued'])
    look.said(t, "a word not found is found under its lemma and says so")


@test("dictionary: analyzer: show changes no row and off nothing at all")
def _(t):
    me = Lookup(t)
    look = Look()
    r = me.look('andiamo', 'show', {'andiamo': 'andare'})
    look.no(r['words'][0]['hits'])
    look.eq(r['words'][0]['machine']['lemma'], 'andare')
    r = me.look('andiamo', 'off', {'andiamo': 'andare'})
    look.lacks('machine', r['words'][0])
    look.lacks('analysis', r)
    look.said(t, "show changes no row and off nothing at all")


@test("dictionary: analyzer: a lemma no entry has finds nothing")
def _(t):
    me = Lookup(t)
    look = Look()
    r = me.look('andiamo', 'assist', {'andiamo': 'volare'})
    w = r['words'][0]
    look.no(w['hits'])
    look.no(w['machine']['rescued'])
    look.has('volare', w['tried'])
    look.said(t, "a lemma no entry has finds nothing")


@test("dictionary: analyzer: a word the dictionary found keeps what it found whatever the analyzer says")
def _(t):
    me = Lookup(t)
    look = Look()
    before = lookup.look_up('it', 'casa')['words'][0]['hits']
    r = me.look('casa', 'assist', {'casa': 'volare'})
    look.eq(r['words'][0]['hits'], before)
    look.lacks('kind', {k: v for k, v in r['words'][0].items() if v == 'analyzer'})
    look.said(t, "a word the dictionary found keeps what it found whatever the analyzer says")


@test("dictionary: analyzer: a lemma alone marks and moves nothing")
def _(t):
    me = Lookup(t)
    look = Look()
    was = [h['headword'] for h in lookup.look_up('it', 'cane')['words'][0]['hits']]
    for other in was:
        r = me.look('cane', 'assist', {'cane': other}, upos='X')
        look.eq([h['headword'] for h in r['words'][0]['hits']], was)
        look.no(any((h.get('fits') for h in r['words'][0]['hits'])))
    look.said(t, "a lemma alone marks and moves nothing")


@test("dictionary: analyzer: the part of speech marks the entry that fits and assist moves it first")
def _(t):
    me = Lookup(t)
    look = Look()
    was = lookup.look_up('it', 'cane')['words'][0]['hits']
    look.eq({h['headword']: h['pos'] for h in was}, {'cane': 'noun', 'canare': 'verb'})
    for upos, head in (('VERB', 'canare'), ('NOUN', 'cane')):
        r = me.look('cane', 'show', {'cane': head}, upos=upos)
        t.eq([h['headword'] for h in r['words'][0]['hits']], [h['headword'] for h in was], 'show moves nothing')
        look.eq([h['headword'] for h in r['words'][0]['hits'] if h.get('fits')], [head])
        r = me.look('cane', 'assist', {'cane': head}, upos=upos)
        look.eq(r['words'][0]['hits'][0]['headword'], head)
        t.eq(len(r['words'][0]['hits']), 2, 'none dropped')
        look.eq(r['words'][0]['machine']['pos'], {'VERB': 'verb', 'NOUN': 'noun'}[upos])
    look.said(t, "the part of speech marks the entry that fits and assist moves it first")


@test("dictionary: analyzer: a part of speech nobody read in the sentence marks nothing")
def _(t):
    me = Lookup(t)
    look = Look()
    r = me.look('cane', 'assist', {'cane': 'x'}, upos='VERB', contextual=False)
    look.no(any((h.get('fits') for h in r['words'][0]['hits'])))
    look.said(t, "a part of speech nobody read in the sentence marks nothing")


@test("dictionary: analyzer: a verbs particle marks nothing")
def _(t):
    me = Lookup(t)
    look = Look()
    look.eq(lookupassist._wanted({'here': True, 'upos': 'ADP', 'relation': 'compound:prt'}), None)
    look.ok(lookupassist._wanted({'here': True, 'upos': 'ADP', 'relation': 'case', 'lemma': 'x'}))
    look.said(t, "a verbs particle marks nothing")


@test("dictionary: analyzer: when every entry is that part of speech nothing is marked")
def _(t):
    me = Lookup(t)
    look = Look()
    dictionary(str(t.tmp), 'es', [('uno', 'noun', 'a', []), ('due', 'noun', 'b', ['uno'])])
    A.reset([Lemmas({'uno': 'due'}, upos='NOUN', codes=('es',))])
    r = lookup.look_up('es', 'uno')
    lookupassist.apply('es', r, 'uno', '', 'assist')
    look.eq(len(r['words'][0]['hits']), 2)
    t.eq(bool(any((h.get('fits') for h in r['words'][0]['hits']))), False, 'a mark on every entry says nothing')
    look.said(t, "when every entry is that part of speech nothing is marked")


@test("dictionary: analyzer: among that part of speech the lemmas own entry alone")
def _(t):
    me = Lookup(t)
    look = Look()
    dictionary(str(t.tmp), 'fr', [('uno', 'verb', 'a', []), ('due', 'verb', 'b', ['uno']), ('tre', 'noun', 'c', ['uno'])])
    A.reset([Lemmas({'uno': 'due'}, upos='VERB', codes=('fr',))])
    r = lookup.look_up('fr', 'uno')
    lookupassist.apply('fr', r, 'uno', '', 'assist')
    look.eq([h['headword'] for h in r['words'][0]['hits'] if h.get('fits')], ['due'])
    look.said(t, "among that part of speech the lemmas own entry alone")


@test("dictionary: analyzer: an entry none of the readings names does not fit")
def _(t):
    me = Lookup(t)
    look = Look()
    said = {'here': True, 'upos': 'NOUN', 'lemma': 'erken', 'readings': 1, 'can_be': ['erken']}
    dictionary(str(t.tmp), 'tr', [('erkenden', 'adv', 'early', []), ('erke', 'noun', 'power', ['erkenden'])])
    row = lookup.look_up('tr', 'erkenden')['words'][0]
    look.eq(lookupassist._fits(row, said, 'tr', lookup.languages.get_or_default('tr')), 0)
    look.no(any((h.get('fits') for h in row['hits'])))
    look.said(t, "an entry none of the readings names does not fit")


@test("dictionary: analyzer: a word found only as something else gets its lemmas entry")
def _(t):
    me = Lookup(t)
    look = Look()
    dictionary(str(t.tmp), 'de', [('facendo', 'noun', 'not it', []), ('fare', 'verb', 'to do', [])])
    A.reset([Lemmas({'facendo': 'fare'}, upos='VERB', codes=('de',))])
    r = lookup.look_up('de', 'facendo')
    lookupassist.apply('de', r, 'facendo', '', 'assist')
    heads = [(h['headword'], h['pos'], bool(h.get('fits'))) for h in r['words'][0]['hits']]
    look.eq(heads, [('fare', 'verb', True), ('facendo', 'noun', False)])
    look.ok(r['words'][0]['machine']['added'])
    look.said(t, "a word found only as something else gets its lemmas entry")


@test("dictionary: analyzer: with no analyzer the result is the old one")
def _(t):
    me = Lookup(t)
    look = Look()
    A.reset([Fake(usable=False)])
    before = lookup.look_up('it', 'andiamo')
    after = lookup.look_up('it', 'andiamo')
    lookupassist.apply('it', after, 'andiamo', '', 'assist')
    look.eq(after.pop('analysis')['outcome'], A.UNAVAILABLE)
    look.eq(before, after)
    look.said(t, "with no analyzer the result is the old one")


@test("dictionary: analyzer: a chunk reads its word in the sentence and at its own place")
def _(t):
    me = Lookup(t)
    look = Look()
    seen = {}
    table = {'andiamo': 'andare'}
    f = Lemmas(table)
    real = f.analyze
    def spy(code, text, syntax=False, context=''):
        seen['text'] = text
        return real(code, text, syntax, context)
    f.analyze = spy
    A.reset([f])
    r = lookup.look_up('it', 'andiamo')
    lookupassist.apply('it', r, 'andiamo', 'noi andiamo a casa', 'assist')
    look.eq(seen['text'], 'noi andiamo a casa')
    look.ok(r['words'][0]['hits'])
    r = lookup.look_up('it', 'andiamo')
    lookupassist.apply('it', r, 'andiamo', "tutt'altro", 'assist')
    look.eq(seen['text'], 'andiamo')
    look.said(t, "a chunk reads its word in the sentence and at its own place")


@test("dictionary: analyzer: persian stems are asked as the infinitive")
def _(t):
    me = Lookup(t)
    look = Look()
    look.eq(lookupassist._forms('fa', 'رفت#رو'), ['رفتن'])
    look.eq(lookupassist._forms('de', 'gehen'), ['gehen'])
    look.said(t, "persian stems are asked as the infinitive")


@test("dictionary: analyzer: pieces are not how it works so a persian join survives")
def _(t):
    me = Lookup(t)
    look = Look()
    dictionary(str(t.tmp), 'fa', [('سوزاندن', 'verb', 'to burn', ['نمی\u200cسوزانند'])])
    A.reset([Lemmas({})])
    r = lookup.look_up('fa', 'نمی سوزانند')
    hits = [w for w in r['words'] if w['hits']]
    look.ok(hits)
    lookupassist.apply('fa', r, 'نمی سوزانند', '', 'assist')
    look.eq([w['word'] for w in r['words'] if w['hits']], [hits[0]['word']])
    look.said(t, "pieces are not how it works so a persian join survives")


class Chunking:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        patched(lookup, 'DICT_DIR', str(t.tmp))

    def parse(self, text, arcs):
        """A Result from [(lemma, upos, head index or None, relation)], one per token."""
        spans = A.source_tokens(text)
        tokens = []
        for i, ((s, e), (lemma, upos, head, rel)) in enumerate(zip(spans, arcs)):
            w = A.Word(id='s0.w%d' % (i + 1), token='t%d' % i, source='u', status=A.CONTEXTUAL, lemma=lemma, upos=upos, head=None if head is None else 's0.w%d' % (head + 1), relation=rel, start=s, end=e, surface=text[s:e])
            tokens.append(A.Token(id='t%d' % i, start=s, end=e, surface=text[s:e], sentence='s0', words=(w,)))
        return A.Result(language='en', text=text, outcome=A.OK, sentences=(('s0', 0, len(text)),), tokens=tuple(tokens))


@test("dictionary: analyzer: a dependency holds a seam that the rules would cut")
def _(t):
    me = Chunking(t)
    look = Look()
    text = 'Maria Rossi lavora molto bene oggi qui'
    arcs = [('Maria', 'PROPN', 2, 'nsubj'), ('Rossi', 'PROPN', 0, 'flat:name'), ('lavorare', 'VERB', None, 'root'), ('molto', 'ADV', 4, 'advmod'), ('bene', 'ADV', 2, 'advmod'), ('oggi', 'ADV', 2, 'advmod'), ('qui', 'ADV', 2, 'advmod')]
    r = me.parse(text, arcs)
    got = chunker.chunk(text, 'it', 'phrase', lambda it: r)
    look.ok(any(('Maria Rossi' in c for c in got)))
    look.ok(chunker.exact(got, text))
    look.said(t, "a dependency holds a seam that the rules would cut")


@test("dictionary: analyzer: the writers punctuation is not overruled")
def _(t):
    me = Chunking(t)
    look = Look()
    text = 'il cane mangia molta carne, il gatto beve molto latte'
    words = text.split()
    spans = A.source_tokens(text)
    arcs = []
    for i, (s_, e_) in enumerate(spans):
        arcs.append((text[s_:e_], 'NOUN', i + 1 if i + 1 < len(spans) else None, 'flat' if i + 1 < len(spans) else 'root'))
    r = me.parse(text, arcs)
    toks = chunker._tokens(text, chunker.languages.get_or_default('it'))
    look.has(5, chunker._assist(toks, r)[0])
    got = chunker.chunk(text, 'it', 'phrase', lambda it: r)
    look.ok(any((c.endswith('carne,') for c in got)))
    look.ok(chunker.exact(got, text))
    look.said(t, "the writers punctuation is not overruled")


@test("dictionary: analyzer: failure of any kind gives the old suggestion")
def _(t):
    me = Chunking(t)
    look = Look()
    text = 'il cane mangia la carne in cucina oggi'
    old = chunker.chunk(text, 'it', 'phrase')
    look.eq(chunker.chunk(text, 'it', 'phrase', None), old)
    look.eq(chunker.chunk(text, 'it', 'phrase', lambda it: None), old)
    look.eq(chunker.chunk(text, 'it', 'phrase', lambda it: A.refusal('it', it, A.FAILED, 'no')), old)
    other = A.Result(language='it', text='altro', outcome=A.OK)
    look.eq(chunker.chunk(text, 'it', 'phrase', lambda it: other), old)
    look.said(t, "failure of any kind gives the old suggestion")


@test("dictionary: analyzer: exact is stricter than reproduces")
def _(t):
    me = Chunking(t)
    look = Look()
    look.ok(chunker.reproduces(['a', 'b'], 'a   b', 'it'))
    look.ok(chunker.exact(['a', 'b'], 'a   b'))
    look.no(chunker.exact(['b', 'a'], 'a b'))
    look.no(chunker.exact(['a', 'c'], 'a b c'))
    look.no(chunker.exact(['é'], 'é'))
    look.said(t, "exact is stricter than reproduces")


@test("dictionary: analyzer: spaces and marks come through as slices")
def _(t):
    me = Chunking(t)
    look = Look()
    text = 'کتاب\u200cها   را  می\u200cخوانم'
    arcs = [('کتاب', 'NOUN', 2, 'obj'), ('را', 'ADP', 0, 'case'), ('خواندن', 'VERB', None, 'root')]
    r = me.parse(text, arcs)
    got = chunker.chunk(text, 'fa', 'phrase', lambda it: r)
    look.ok(chunker.exact(got, text))
    look.said(t, "spaces and marks come through as slices")


@test("dictionary: analyzer: japanese and chinese are never asked to listen")
def _(t):
    me = Chunking(t)
    look = Look()
    text = '寒い朝に窓を開ける'
    asked = []
    def assist(it):
        asked.append(it)
        return A.Result(language='ja', text=it, outcome=A.OK, sentences=(('s0', 0, len(it)),))
    old = chunker.chunk(text, 'ja', 'phrase')
    look.eq(chunker.chunk(text, 'ja', 'phrase', assist), old)
    look.said(t, "japanese and chinese are never asked to listen")


@test("dictionary: analyzer: nothing is asked while it is off")
def _(t):
    me = Chunking(t)
    look = Look()
    with tempfile.TemporaryDirectory() as td, mock.patch.object(analysisconfig, 'STORE', os.path.join(td, 'a.json')):
        look.eq(chunker.assisting('it'), None)
        A.reset([Fake()])
        look.eq(chunker.assisting('it'), None)
        analysisconfig.save({'chunking': 'assist'})
        look.ok(chunker.assisting('it') is not None)
        A.reset([Fake(usable=False)])
        look.eq(chunker.assisting('it'), None)
    look.said(t, "nothing is asked while it is off")


class Evidence:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()

    def units(self, *chunks):
        return [{'key': 'k', 'at': 'ch1:1.1', 'chunks': [{'j': j, 'fa': c} for j, c in enumerate(chunks)]}]


@test("dictionary: analyzer: the sentence is analyzed once and handed to its chunks")
def _(t):
    me = Evidence(t)
    look = Look()
    f = Fake()
    A.reset([f])
    ev = evidence.for_units('it', me.units('il cane', 'mangia'), lambda ch: True)
    look.eq(f.calls, 1)
    look.eq([e['w'] for e in ev.chunks['k', 0]], ['il', 'cane'])
    look.eq([e['w'] for e in ev.chunks['k', 1]], ['mangia'])
    look.said(t, "the sentence is analyzed once and handed to its chunks")


@test("dictionary: analyzer: a repeated word goes to its own chunk")
def _(t):
    me = Evidence(t)
    look = Look()
    f = Fake()
    A.reset([f])
    ev = evidence.for_units('it', me.units('il cane', 'il gatto'), lambda ch: ch['j'] == 1)
    look.lacks(('k', 0), ev.chunks)
    look.eq([e['w'] for e in ev.chunks['k', 1]], ['il', 'gatto'])
    look.said(t, "a repeated word goes to its own chunk")


@test("dictionary: analyzer: a chunk with nothing to do gives context and gets nothing")
def _(t):
    me = Evidence(t)
    look = Look()
    f = Fake()
    A.reset([f])
    ev = evidence.for_units('it', me.units('il cane', 'mangia'), lambda ch: ch['j'] == 0)
    look.eq(list(ev.chunks), [('k', 0)])
    look.has('il cane mangia', [c for c in ['il cane mangia']])
    look.said(t, "a chunk with nothing to do gives context and gets nothing")


@test("dictionary: analyzer: a token across a seam is left out and counted")
def _(t):
    me = Evidence(t)
    look = Look()
    f = Fake()
    A.reset([f])
    def across(r):
        it = A.Token(id='t0', start=0, end=len(r.text), surface=r.text, sentence='s0', words=(A.Word(id='s0.w1', token='t0', source='udpipe', lemma='L', upos='X'),))
        return A.Result(**dict(A._fields(r), tokens=(it,)))
    f.mangle = across
    ev = evidence.for_units('it', me.units('il', 'cane'), lambda ch: True)
    look.no(ev.chunks)
    look.ok(any(('seam' in d for d in ev.diagnostics)))
    look.said(t, "a token across a seam is left out and counted")


@test("dictionary: analyzer: budgets cut the same way each time and say so")
def _(t):
    me = Evidence(t)
    look = Look()
    f = Fake()
    A.reset([f])
    long_chunk = ' '.join(('parola%d' % i for i in range(30)))
    one = evidence.for_units('it', me.units(long_chunk), lambda ch: True)
    two = evidence.for_units('it', me.units(long_chunk), lambda ch: True)
    look.eq(one.chunks, two.chunks)
    look.ok(len(one.chunks['k', 0]) <= evidence.MAX_ENTRIES)
    look.ok(len(json.dumps(one.chunks['k', 0], ensure_ascii=False)) <= evidence.MAX_CHUNK_CHARS)
    look.ok(any(('budget' in d for d in one.diagnostics)))
    with mock.patch.object(evidence, 'MAX_REGION_CHARS', 60):
        few = evidence.for_units('it', me.units('a b', 'c d', 'e f', 'g h'), lambda ch: True)
    look.ok(len(few.chunks) < 4)
    look.ok(any(('spent' in d for d in few.diagnostics)))
    look.said(t, "budgets cut the same way each time and say so")


@test("dictionary: analyzer: a selection says who chose and candidates are bounded")
def _(t):
    me = Evidence(t)
    look = Look()
    cands = tuple((A.Candidate(source='farahidi', rank=i, lemma='l%d' % i, upos='NOUN') for i in range(9)))
    it = A.Token(id='t0', start=0, end=1, surface='x', sentence='s0', candidates=cands, selection=A.Selection(source='farahidi', lemma='l0', lemma_status=A.CONTEXTUAL, root='r'))
    e = evidence.entry(it)
    look.eq((e['lemma'], e['by'], e['root']), ('l0', 'sentence', 'r'))
    look.eq(len(e['others']), evidence.MAX_OTHERS)
    look.eq(e['more'], 8 - evidence.MAX_OTHERS)
    it = A.Token(id='t0', start=0, end=1, surface='x', sentence='s0', candidates=cands)
    e = evidence.entry(it)
    look.eq(e['by'], 'word alone')
    look.eq(len(e['readings']), evidence.MAX_OTHERS)
    look.said(t, "a selection says who chose and candidates are bounded")


@test("dictionary: analyzer: a separable verb says what it is part of and punctuation says nothing")
def _(t):
    me = Evidence(t)
    look = Look()
    text = 'Ich rufe an .'
    def word(i, surf, lemma, upos, head, rel):
        return A.Word(id='s0.w%d' % i, token='t%d' % i, source='u', status=A.CONTEXTUAL, lemma=lemma, upos=upos, head=head, relation=rel)
    toks = (A.Token(id='t1', start=4, end=8, surface='rufe', sentence='s0', words=(word(1, 'rufe', 'rufen', 'VERB', None, 'root'),)), A.Token(id='t2', start=9, end=11, surface='an', sentence='s0', words=(word(2, 'an', 'an', 'ADP', 's0.w1', 'compound:prt'),)), A.Token(id='t3', start=12, end=13, surface='.', sentence='s0', words=(word(3, '.', '.', 'PUNCT', 's0.w1', 'punct'),)))
    r = A.Result(language='de', text=text, outcome=A.OK, sentences=(('s0', 0, 13),), tokens=toks)
    said = [evidence.entry(it, evidence._surfaces(r)) for it in toks]
    look.eq(said[1]['part_of'], 'compound:prt of rufe')
    look.eq(said[2], None)
    look.said(t, "a separable verb says what it is part of and punctuation says nothing")


@test("dictionary: analyzer: with no backend there is nothing and a reason")
def _(t):
    me = Evidence(t)
    look = Look()
    A.reset([Fake(usable=False)])
    ev = evidence.for_units('it', me.units('il cane'), lambda ch: True)
    look.no(ev)
    look.ok(ev.diagnostics)
    look.eq(evidence.for_units('ja', me.units('日本語'), lambda ch: True).chunks, {})
    look.said(t, "with no backend there is nothing and a reason")


@test("dictionary: analyzer: the helper writes nothing")
def _(t):
    me = Evidence(t)
    look = Look()
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, 'src.txt')
        with open(src, 'w', encoding='utf-8') as f:
            f.write('un testo.\n')
        before = os.stat(src).st_mtime_ns
        out = inproc.run_main(os.path.join(ROOT, 'lib', 'evidence.py'), ['xx', '--file', src], cwd=td)
        look.eq(out.returncode, 0)
        look.eq(json.loads(out.stdout)['outcome'], A.UNSUPPORTED)
        look.eq(os.listdir(td), ['src.txt'])
        look.eq(os.stat(src).st_mtime_ns, before)
    look.said(t, "the helper writes nothing")


class Store:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        for mod, name, val in ((analysisconfig, 'STORE', os.path.join(str(t.tmp), 'cfg', 'analysis.json')), (getanalysis, 'FOLDER', os.path.join(str(t.tmp), 'analysis'))):
            patched(mod, name, val)


@test("dictionary: analyzer: everything is off until somebody changes it")
def _(t):
    me = Store(t)
    look = Look()
    look.eq(analysisconfig.load(), {'lookup': 'off', 'chunking': 'off', 'evidence': 'off'})
    analysisconfig.save({'lookup': 'show'})
    look.eq(analysisconfig.choice('lookup'), 'show')
    look.eq(analysisconfig.choice('evidence'), 'off')
    for bad in ({'lookup': 'everything'}, {'nonsense': 'on'}, 'x'):
        look.refused(ValueError, analysisconfig.save, bad)
    look.said(t, "everything is off until somebody changes it")


@test("dictionary: analyzer: a store that cannot be read is off")
def _(t):
    me = Store(t)
    look = Look()
    os.makedirs(os.path.dirname(analysisconfig.STORE), exist_ok=True)
    with open(analysisconfig.STORE, 'w') as f:
        f.write('{nonsense')
    look.eq(analysisconfig.choice('lookup'), 'off')
    look.said(t, "a store that cannot be read is off")


@test("dictionary: analyzer: status imports nothing and says what is missing")
def _(t):
    me = Store(t)
    look = Look()
    before = set(sys.modules)
    st = getanalysis.status()
    look.no(st['runtime'])
    look.no(st['programs']['farahidi']['have'])
    look.no(any((m['have'] for m in st['models'])))
    look.no(set(sys.modules) - before & {'ufal', 'farahidi', 'MorphologicalAnalysis'})
    look.said(t, "status imports nothing and says what is missing")


@test("dictionary: analyzer: a model of the wrong size is not here")
def _(t):
    me = Store(t)
    look = Look()
    path = getanalysis.model_path('de')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(b'<html>a web page answered with status 200</html>')
    look.no(getanalysis.model_here('de'))
    look.said(t, "a model of the wrong size is not here")


@test("dictionary: analyzer: only what is listed can be asked for")
def _(t):
    me = Store(t)
    look = Look()
    for bad in (['../../etc/passwd'], ['udpipe:xx'], 'farahidi', [], None, ['http://example.com/x']):
        look.refused(getanalysis.AnalysisError, getanalysis.check_items, bad)
    look.eq(getanalysis.check_items(['farahidi', 'farahidi', 'udpipe:de']), ['farahidi', 'udpipe:de'])
    look.refused(getanalysis.AnalysisError, getanalysis.remove, '../config')
    look.said(t, "only what is listed can be asked for")


@test("dictionary: analyzer: removing touches nothing outside its folder")
def _(t):
    me = Store(t)
    look = Look()
    beside = os.path.join(str(t.tmp), 'beside.txt')
    with open(beside, 'w') as f:
        f.write('x')
    os.makedirs(getanalysis.models_dir(), exist_ok=True)
    getanalysis.remove('all')
    look.no(os.path.exists(getanalysis.FOLDER))
    look.ok(os.path.exists(beside))
    look.said(t, "removing touches nothing outside its folder")


@test("dictionary: analyzer: a pinned model is listed with all it takes to check it")
def _(t):
    me = Store(t)
    look = Look()
    look.eq(sorted(analysispins.UDPIPE_MODELS), sorted(A.SYNTAX))
    for pin in analysispins.UDPIPE_MODELS.values():
        look.eq(len(pin['sha256']), 64)
        look.ok(pin['bytes'] > 1000000)
    look.said(t, "a pinned model is listed with all it takes to check it")


# Evidence through the real prompts and the real appliers, on copies of the fixtures.


class Prompts:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        TG = scene.LOADED['glosses-region']
        self.TG = TG
        self.td = str(t.tmp)
        patched(analysisconfig, 'STORE', str(t.tmp / 'cfg' / 'analysis.json'))
        A.reset([Fake(codes=tuple(A.SYNTAX)), Fake('farahidi', ('ar',)), Fake('starlang', ('tr',))])

    def on(self):
        analysisconfig.save({'evidence': 'on'})

    def spaced_book(self):
        import languages
        for bj in self.TG.BOOKS:
            b = self.TG.Book(tempfile.mkdtemp(dir=self.td), bj)
            if b.L.code in evidence.LANGUAGES and languages.get_or_default(b.L.code).spaced:
                return b
        raise AssertionError('no fixture edition in an analyzed language')

    def spaced_video(self):
        for vj in self.TG.VIDEOS:
            v = self.TG.Video(tempfile.mkdtemp(dir=self.td), vj)
            if v.L.code in evidence.LANGUAGES:
                return v
        raise AssertionError('no fixture video in an analyzed language')

    def _doc(self, prompt, key):
        return json.loads(prompt[prompt.rindex('{"%s"' % key):].split('\n```')[0])

    def fill(self, doc, key, how, reading):
        for u in doc[key]:
            for ch in u.get('chunks') or []:
                if ch.get('todo'):
                    ch.update({f: 'x' for f in ('tr', 'voc', 'en')})
                    if reading:
                        ch['kana'] = 'x'
                    ch.pop('todo')
                    if how == 'altered':
                        ch['analysis'] = [{'w': 'evil', 'lemma': 'evil'}]
                    if how == 'none':
                        ch.pop('analysis', None)
        return doc


@test("dictionary: analyzer: off gives the prompt there always was")
def _(t):
    me = Prompts(t)
    look = Look()
    b = me.spaced_book()
    b.delete()
    off = b.prompt()['prompt']
    look.lacks('"analysis"', off)
    look.lacks('What `analysis` is', off)
    me.on()
    A.reset([Fake(usable=False, codes=tuple(A.SYNTAX))])
    t.eq(b.prompt()['prompt'], off, 'not ready: nothing changes, nothing is demanded')
    look.said(t, "off gives the prompt there always was")


@test("dictionary: analyzer: each mode has it on chunks to do and the rule with it")
def _(t):
    me = Prompts(t)
    look = Look()
    b = me.spaced_book()
    b.delete()
    me.on()
    for mode in ({}, {'perfield': True}, {'regloss': True}):
        r = b.prompt(**mode)
        look.has('"analysis"', r['prompt'])
        look.has('What `analysis` is', r['prompt'])
        data = json.loads(r['prompt'][r['prompt'].rindex('{"sentences"'):].split('\n```')[0])
        for u in data['sentences']:
            for ch in u['chunks']:
                if 'analysis' in ch:
                    t.ok(ch.get('todo'), 'evidence only on a chunk to do')
    look.said(t, "each mode has it on chunks to do and the rule with it")


@test("dictionary: analyzer: the rule survives a person replacing the instructions")
def _(t):
    me = Prompts(t)
    look = Look()
    import glossregion
    b = me.spaced_book()
    b.delete()
    me.on()
    ctx, units, _f, _k = glossregion._book_units(b.d, b.first, b.last)
    made, _c = glossregion.assembled(ctx, units, 'fill', instructions='Gloss as you like.', custom='mine')
    look.lacks('The meaning (`en`) is a gloss', made.instructions)
    look.has('What `analysis` is', made.contract)
    look.has('"analysis"', made.data)
    look.said(t, "the rule survives a person replacing the instructions")


@test("dictionary: analyzer: the short request carries the same data")
def _(t):
    me = Prompts(t)
    look = Look()
    b = me.spaced_book()
    b.delete()
    me.on()
    r = b.prompt()
    data = r['prompt'][r['prompt'].rindex('{"sentences"'):].split('\n```')[0]
    look.has('"analysis"', r['skill']['text'])
    look.has(data.strip(), r['skill']['text'])
    look.said(t, "the short request carries the same data")


@test("dictionary: analyzer: an answer that echoes or changes analysis stores none of it")
def _(t):
    me = Prompts(t)
    look = Look()
    v = me.spaced_video()
    v.delete()
    me.on()
    for how in ('echo', 'altered'):
        r = v.prompt()
        doc = me._doc(r['prompt'], 'captions')
        filled = 0
        for u in doc['captions']:
            for ch in u.get('chunks') or []:
                if ch.get('todo'):
                    filled += 1
                    ch.update({f: 'x' for f in ('tr', 'voc', 'en')})
                    if v.L.reading:
                        ch['kana'] = 'x'
                    ch.pop('todo')
                    if how == 'altered':
                        ch['analysis'] = [{'w': 'evil', 'lemma': 'evil'}]
        look.ok(filled)
        v.apply(doc, confirm=True)
        saved = json.dumps(me.TG.use('annwrite').read(v.d), ensure_ascii=False)
        look.lacks('"analysis"', saved)
        look.lacks('evil', saved)
        v.delete()
    look.said(t, "an answer that echoes or changes analysis stores none of it")


@test("dictionary: analyzer: an answer with no analysis is accepted the same")
def _(t):
    me = Prompts(t)
    look = Look()
    v = me.spaced_video()
    v.delete()
    me.on()
    doc = me._doc(v.prompt()['prompt'], 'captions')
    for u in doc['captions']:
        for ch in u.get('chunks') or []:
            if ch.pop('analysis', None) is not None or ch.get('todo'):
                ch.update({f: 'x' for f in ('tr', 'voc', 'en')})
                ch.pop('todo', None)
    v.apply(doc, confirm=True)
    look.eq(v.chunk()['en'], 'x')
    look.said(t, "an answer with no analysis is accepted the same")


@test("dictionary: analyzer: the skill has the rule once and only as a reference")
def _(t):
    me = Prompts(t)
    look = Look()
    import skills
    sk = skills.build('parseh-gloss')
    look.has('references/analysis-evidence.md', sk.files)
    look.has('analysis-evidence.md', sk.files['SKILL.md'])
    look.lacks('What `analysis` is', sk.files['SKILL.md'])
    for path, text in sk.files.items():
        if path.startswith('references/stretch/'):
            look.lacks('is evidence, and it can be wrong', text)
    look.said(t, "the skill has the rule once and only as a reference")


@test("dictionary: analyzer: the book method says nothing of it until it is in use")
def _(t):
    me = Prompts(t)
    look = Look()
    import languages
    import making
    L = languages.get_or_default('de')
    facts = {'python': 'python3', 'lib': '/lib'}
    look.eq(making.evidence_helper(facts, L), '')
    me.on()
    line = making.evidence_helper(facts, L)
    look.has('evidence.py de', line)
    look.has('writes nothing', line)
    t.ok('](' not in line, "a link in it would point at a file a book's folder does not have")
    look.said(t, "the book method says nothing of it until it is in use")


@test("dictionary: analyzer: a book answer that echoes or changes analysis stores none of it")
def _(t):
    me = Prompts(t)
    look = Look()
    import glob
    for how in ('echo', 'altered', 'none'):
        b = me.spaced_book()
        b.delete()
        me.on()
        doc = me.fill(me._doc(b.prompt()['prompt'], 'sentences'), 'sentences', how, b.L.reading)
        b.apply(doc, confirm=True)
        t.eq(b.recs()[b.k]['en'], 'x', 'the gloss went in')
        for path in glob.glob(os.path.join(b.d, '*')):
            if os.path.isfile(path):
                with open(path, 'rb') as f:
                    data = f.read()
                look.lacks(b'evil', data)
                look.lacks(b'"analysis"', data)
    look.said(t, "a book answer that echoes or changes analysis stores none of it")


@test("dictionary: analyzer: a persons added instructions keep the rule and the request carries them")
def _(t):
    me = Prompts(t)
    look = Look()
    import glossregion
    import prompts
    b = me.spaced_book()
    b.delete()
    me.on()
    with tempfile.TemporaryDirectory() as td, mock.patch.object(prompts, 'STORE', os.path.join(td, 'p.json')):
        p = prompts.save({'name': 'mine', 'surface': 'book-region', 'kind': 'added', 'text': 'Be brief.'})
        r = glossregion.book_prompt(b.d, b.first, b.last, prompt=p.get('id') if isinstance(p, dict) else p.id)
    look.has('Be brief.', r['prompt'])
    look.has('What `analysis` is', r['prompt'])
    look.has('"analysis"', r['skill']['text'])
    look.has('Be brief.', r['skill']['text'])
    look.said(t, "a persons added instructions keep the rule and the request carries them")


@test("dictionary: analyzer: it stands beside the scheme and the short vowels")
def _(t):
    me = Prompts(t)
    look = Look()
    import languages
    for bj in me.TG.BOOKS:
        b = me.TG.Book(tempfile.mkdtemp(dir=me.td), bj)
        if not languages.get_or_default(b.L.code).strip_range or b.L.code not in evidence.LANGUAGES:
            continue
        b.delete()
        me.on()
        r = b.prompt(translit='ipa', marks='marks')
        look.has('"analysis"', r['prompt'])
        look.has('IPA', r['prompt'])
        look.has('What `analysis` is', r['prompt'])
        look.has('marks: on', r['skill']['text'])
    look.said(t, "it stands beside the scheme and the short vowels")


@test("dictionary: analyzer: an altered vowelled lemma cannot slip into the text")
def _(t):
    me = Prompts(t)
    look = Look()
    b = me.spaced_book()
    b.delete()
    me.on()
    before = b.recs()[b.k]['fa']
    doc = me.fill(me._doc(b.prompt()['prompt'], 'sentences'), 'sentences', 'altered', b.L.reading)
    b.apply(doc, confirm=True)
    look.eq(b.recs()[b.k]['fa'], before)
    look.said(t, "an altered vowelled lemma cannot slip into the text")


@test("dictionary: analyzer: the skills hash moves with the rule")
def _(t):
    me = Prompts(t)
    look = Look()
    import promptkit
    import skills
    was = skills.build('parseh-gloss').hash
    with mock.patch.object(promptkit, '_evidence_rule', lambda: 'another rule'), mock.patch.object(skills, '_fingerprint', lambda: 'another'):
        look.ok(skills.build('parseh-gloss').hash != was)
    skills._CACHE.clear()
    look.said(t, "the skills hash moves with the rule")


@test("dictionary: analyzer: the prompt says what it holds or why it holds none")
def _(t):
    me = Prompts(t)
    look = Look()
    b = me.spaced_book()
    b.delete()
    t.eq(bool([n for n in b.prompt()['notes'] if 'analyzer' in n]), False, 'off: no word of it')
    me.on()
    look.ok([n for n in b.prompt()['notes'] if 'carr' in n and 'analyzer' in n])
    A.reset([Fake(usable=False, codes=tuple(A.SYNTAX))])
    look.ok([n for n in b.prompt()['notes'] if n.startswith("no analyzer's reading")])
    look.said(t, "the prompt says what it holds or why it holds none")


@test("dictionary: analyzer: a literal mark in the text stays data")
def _(t):
    me = Prompts(t)
    look = Look()
    b = me.spaced_book()
    me.on()
    said = [{'w': '{{DATA}}', 'lemma': '{{LANGUAGE}}'}]
    with mock.patch('evidence.entry', lambda it, s=None: said[0]):
        r = b.prompt(regloss=True)
    look.has('{{DATA}}', me._doc(r['prompt'], 'sentences')['sentences'][0]['chunks'][0]['analysis'][0]['w'])
    look.said(t, "a literal mark in the text stays data")


class MoreEvidence:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        self.f = Fake()
        A.reset([self.f])

    def captions(self, *texts):
        return [{'i': i, 'chunks': [{'j': 0, 'fa': t}]} if t else {'i': i, 'plain': True, 'chunks': []} for i, t in enumerate(texts)]

    def seen(self):
        real, out = (self.f.analyze, [])

        def spy(code, text, syntax=False, context=''):
            out.append(text)
            return real(code, text, syntax, context)
        self.f.analyze = spy
        return out


@test("dictionary: analyzer: a caption is read with those it runs on into")
def _(t):
    me = MoreEvidence(t)
    look = Look()
    out = me.seen()
    ev = evidence.for_units('it', me.captions('il cane', 'mangia la', 'carne.', 'poi dorme'), lambda ch: True)
    look.eq(out, ['il cane mangia la carne.', 'poi dorme'])
    look.eq([e['w'] for e in ev.chunks[1, 0]], ['mangia', 'la'])
    look.eq([e['w'] for e in ev.chunks[3, 0]], ['poi', 'dorme'])
    look.said(t, "a caption is read with those it runs on into")


@test("dictionary: analyzer: a plain caption parts them and a book sentence stands alone")
def _(t):
    me = MoreEvidence(t)
    look = Look()
    out = me.seen()
    evidence.for_units('it', me.captions('il cane', '', 'mangia'), lambda ch: True)
    look.eq(out, ['il cane', 'mangia'])
    del out[:]
    units = [{'key': 'a', 'chunks': [{'j': 0, 'fa': 'senza punto'}]}, {'key': 'b', 'chunks': [{'j': 0, 'fa': 'altra'}]}]
    evidence.for_units('it', units, lambda ch: True)
    look.eq(out, ['senza punto', 'altra'])
    look.said(t, "a plain caption parts them and a book sentence stands alone")


@test("dictionary: analyzer: a run has a limit")
def _(t):
    me = MoreEvidence(t)
    look = Look()
    out = me.seen()
    evidence.for_units('it', me.captions(*['parola%d ' % i * 100 for i in range(3)]), lambda ch: True)
    look.eq(len(out), 3)
    look.said(t, "a run has a limit")


@test("dictionary: analyzer: a language added later has none of this")
def _(t):
    me = MoreEvidence(t)
    look = Look()
    import languages
    look.eq(A.analyze('xx', 'abc').outcome, A.UNSUPPORTED)
    look.no(A.available('xx'))
    look.no(evidence.for_units('xx', me.captions('abc'), lambda ch: True))
    with tempfile.TemporaryDirectory() as td, mock.patch.object(analysisconfig, 'STORE', os.path.join(td, 'a.json')):
        analysisconfig.save({'chunking': 'assist'})
        look.eq(chunker.assisting('xx'), None)
    look.ok(languages is not None)
    look.said(t, "a language added later has none of this")


@test("dictionary: analyzer: the grammar is said in a readers words and a tag nobody named is left out")
def _(t):
    look = Look()
    look.eq(lookupassist.words_for('VERB', {'Tense': 'Past', 'Person': '1', 'Number': 'Sing', 'Polarity': 'Neg'}), 'verb, past, negative, 1st person, singular')
    look.eq(lookupassist.words_for('NOUN', {'Case': 'Abl', 'Person[psor]': '1', 'Whatever': 'X'}), 'noun, ablative, possessed by the 1st person')
    look.eq(lookupassist.words_for('', {}), '')
    look.said(t, "the grammar is said in a readers words and a tag nobody named is left out")


class TheyDisagree:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()

    def token(self, udpipe, *lemmas):
        c = tuple((A.Candidate(source='starlang', rank=i, lemma=x, root=x[:-3] if x.endswith('mak') else x) for i, x in enumerate(lemmas)))
        w = A.Word(id='s0.w1', token='t0', source='udpipe', status=A.CONTEXTUAL, lemma=udpipe, upos='VERB')
        return A.Token(id='t0', start=0, end=4, surface='word', sentence='s0', candidates=c, syntax=(w,))


@test("dictionary: analyzer: the sentence chooses among the readings by lemma or root")
def _(t):
    me = TheyDisagree(t)
    look = Look()
    m = lookupassist._machine(me.token('adam', 'ada', 'adam'))
    look.eq((m['lemma'], m['others'], m['status']), ('adam', ['ada'], A.CONTEXTUAL))
    m = lookupassist._machine(me.token('gel', 'gelmak'))
    look.eq(m['lemma'], 'gelmak')
    look.said(t, "the sentence chooses among the readings by lemma or root")


@test("dictionary: analyzer: a lemma no reading has is no choice and both stay seen")
def _(t):
    me = TheyDisagree(t)
    look = Look()
    m = lookupassist._machine(me.token('ok', 'okumak'))
    look.eq((m['lemma'], m['others']), ('', ['okumak', 'ok']))
    look.said(t, "a lemma no reading has is no choice and both stay seen")


class MainWord:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()

    def tok(self, i, s, e, surface, upos, lemma):
        w = A.Word(id='s0.w%d' % i, token='t%d' % i, source='u', status=A.CONTEXTUAL, lemma=lemma, upos=upos)
        return A.Token(id='t%d' % i, start=s, end=e, surface=surface, sentence='s0', words=(w,))


@test("dictionary: analyzer: a row is about its word of content")
def _(t):
    me = MainWord(t)
    look = Look()
    toks = [me.tok(0, 0, 2, "L'", 'DET', 'le'), me.tok(1, 2, 7, 'homme', 'NOUN', 'homme')]
    look.eq(lookupassist._main_token(toks).surface, 'homme')
    look.said(t, "a row is about its word of content")


@test("dictionary: analyzer: inside one token too and a contraction is its preposition")
def _(t):
    me = MainWord(t)
    look = Look()
    w = lambda i, u, l: A.Word(id='s0.w%d' % i, token='t0', source='u', status=A.CONTEXTUAL, lemma=l, upos=u)
    it = A.Token(id='t0', start=0, end=4, surface='وكتب', sentence='s0', words=(w(1, 'CCONJ', 'و'), w(2, 'VERB', 'كتب')))
    look.eq(lookupassist._machine(it)['upos'], 'VERB')
    it = A.Token(id='t0', start=0, end=3, surface='Zum', sentence='s0', words=(w(1, 'ADP', 'zu'), w(2, 'DET', 'der')))
    look.eq(lookupassist._machine(it)['upos'], 'ADP')
    look.said(t, "inside one token too and a contraction is its preposition")


# The normaliser reads for the analyzer, the analyzer chooses among the normaliser's readings (a0.6.0).


class SpokenAndAnalyzers:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        patched(lookup, 'DICT_DIR', str(t.tmp))
        dictionary(str(t.tmp), 'fa', [('خانه', 'noun', 'house', []), ('خون', 'noun', 'blood', []), ('کتاب', 'noun', 'book', [])])
        self.seen = []

    def backend(self, table):
        seen = self.seen

        class B(Fake):

            def analyze(s, code, text, syntax=False, context=''):
                seen.append(text)
                toks = []
                for i, (a, b) in enumerate(A.source_tokens(text)):
                    lemma, upos = table.get(text[a:b], (None, 'NOUN'))
                    w = A.Word(id='s0.w%d' % (i + 1), token='t%d' % i, source='udpipe', status=A.CONTEXTUAL, lemma=lemma, upos=upos, start=a, end=b, surface=text[a:b])
                    toks.append(A.Token(id='t%d' % i, start=a, end=b, surface=text[a:b], sentence='s0', words=(w,)))
                return A.Result(language=code, text=text, outcome=A.OK, backend='udpipe', sentences=(('s0', 0, len(text)),), tokens=tuple(toks))
        A.reset([B(codes=('fa', 'it'))])


@test("dictionary: analyzer: a language with no spoken rules is read as it is")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    me.backend({})
    dictionary(str(t.tmp), 'it', [('casa', 'noun', 'x', [])])
    look.eq(lookupassist.formal_view('it', 'la casa'), ('la casa', None))
    look.said(t, "a language with no spoken rules is read as it is")


@test("dictionary: analyzer: with no dictionary nothing is changed")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    me.backend({})
    look.eq(lookupassist.formal_view('de', 'das Haus'), ('das Haus', None))
    look.said(t, "with no dictionary nothing is changed")


@test("dictionary: analyzer: a spoken word is read formally and the answer comes back to the pages word")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    me.backend({'خونه': (None, 'NOUN')})
    text = 'خونشون بزرگ'
    read, spans = lookupassist.formal_view('fa', text, 'spoken')
    if spans:
        look.ok(read != text)
        for (s, e), (a, b) in spans.items():
            look.eq(text[s:e], text[s:e])
            look.ok(b > a)
    look.said(t, "a spoken word is read formally and the answer comes back to the pages word")


@test("dictionary: analyzer: the model reads the first reading even with rivals")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    me.backend({'خونشون': ('خانه', 'NOUN')})
    read, spans = lookupassist.formal_view('fa', 'خونشون', 'spoken')
    look.ok(read != 'خونشون')
    look.eq(spans[0, 6], (0, len(read)))
    look.said(t, "the model reads the first reading even with rivals")


@test("dictionary: analyzer: on a word the normaliser read the lemma chooses nothing")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    row = {'word': 'خونه', 'hits': [{'headword': 'خانه', 'pos': 'noun', 'spoken': {'as': 'خانه'}}, {'headword': 'خون', 'pos': 'noun', 'spoken': {'as': 'خون'}}, {'headword': 'خواندن', 'pos': 'verb', 'spoken': {'as': 'خواند'}}]}
    said = {'here': True, 'upos': 'NOUN', 'lemma': 'خون', 'readings': 0, 'can_be': [], 'relation': ''}
    L = lookup.languages.get_or_default('fa')
    look.eq(lookupassist._fits(row, said, 'fa', L), 2)
    t.ok(row['hits'][0].get('fits'), 'the lemma would have left only the second')
    look.said(t, "on a word the normaliser read the lemma chooses nothing")


@test("dictionary: analyzer: an infinitive a treebank calls a noun is the verb it is spelled")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    L = lookup.languages.get_or_default('fa')
    row = {'word': 'رفتن', 'hits': [{'headword': 'رفتن', 'pos': 'verb'}, {'headword': 'رف', 'pos': 'noun'}]}
    said = {'here': True, 'upos': 'NOUN', 'lemma': 'رف', 'readings': 0, 'can_be': [], 'relation': ''}
    lookupassist._fits(row, said, 'fa', L)
    look.eq([h['headword'] for h in row['hits'] if h.get('fits')], ['رفتن'])
    row = {'word': 'دست', 'hits': [{'headword': 'دست', 'pos': 'noun'}, {'headword': 'دست', 'pos': 'verb'}, {'headword': 'دس', 'pos': 'noun'}]}
    lookupassist._fits(row, said, 'fa', L)
    t.eq([h['pos'] for h in row['hits'] if h.get('fits')], ['noun', 'noun'], 'a noun spelled so is the word as it stands')
    look.said(t, "an infinitive a treebank calls a noun is the verb it is spelled")


# Starlang knows what a word can be, UDPipe what the sentence reads it as.


class TurkishTwoReaders:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
    L = lookup.languages.get_or_default('tr')

    def token(self, surface, ud, parses):
        import analyzer_starlang as S
        word = A.Word(id='s0.w1', token='t0', source='udpipe', status=A.CONTEXTUAL, lemma=ud[0], upos=ud[1])
        return A.Token(id='t0', start=0, end=len(surface), surface=surface, sentence='s0', words=(word,), candidates=tuple((S.candidate(i, *p) for i, p in enumerate(parses))))


@test("dictionary: analyzer: a word derived from a verb is read as the verb a dictionary files")
def _(t):
    me = TurkishTwoReaders(t)
    look = Look()
    m = lookupassist._machine(me.token('okumak', ('oku', 'VERB'), [('oku', 'oku+VERB+POS^DB+NOUN+INF+A3SG+PNON+NOM', 'NOUN')]))
    look.eq((m['upos'], m['here'], m['lemma']), ('VERB', True, 'okumak'))
    look.said(t, "a word derived from a verb is read as the verb a dictionary files")


@test("dictionary: analyzer: the sentence chooses between readings with one root")
def _(t):
    me = TurkishTwoReaders(t)
    look = Look()
    m = lookupassist._machine(me.token('kırdım', ('kır', 'VERB'), [('kır', 'kır+NOUN+A3SG+P1SG+NOM^DB+VERB+ZERO+PAST+A1SG', 'VERB'), ('kır', 'kır+VERB+POS+PAST+A1SG', 'VERB')]))
    look.eq(m['lemma'], 'kırmak')
    look.said(t, "the sentence chooses between readings with one root")


@test("dictionary: analyzer: two readers agreeing on a lemma tell nouns apart")
def _(t):
    me = TurkishTwoReaders(t)
    look = Look()
    m = lookupassist._machine(me.token('adamı', ('adam', 'NOUN'), [('ada', 'ada+NOUN+A3SG+P1SG+ACC', 'NOUN'), ('adam', 'adam+NOUN+A3SG+PNON+ACC', 'NOUN')]))
    look.ok(m['agreed'])
    row = {'word': 'adamı', 'hits': [{'headword': 'ada', 'pos': 'noun'}, {'headword': 'adam', 'pos': 'noun'}]}
    look.eq(lookupassist._fits(row, m, 'tr', me.L), 1)
    look.ok(lookupassist._first(row))
    look.eq(row['hits'][0]['headword'], 'adam')
    look.said(t, "two readers agreeing on a lemma tell nouns apart")


@test("dictionary: analyzer: agreeing on a lemma the panel lacks marks no other")
def _(t):
    me = TurkishTwoReaders(t)
    look = Look()
    m = lookupassist._machine(me.token('erkenden', ('erken', 'NOUN'), [('erke', 'erke+NOUN+A3SG+P2SG+ABL', 'NOUN'), ('erken', 'erken+ADJ^DB+NOUN+ZERO+A3SG+PNON+ABL', 'NOUN')]))
    row = {'word': 'erkenden', 'hits': [{'headword': 'erkenden', 'pos': 'adv'}, {'headword': 'erke', 'pos': 'noun'}]}
    look.eq(lookupassist._fits(row, m, 'tr', me.L), 0)
    look.said(t, "agreeing on a lemma the panel lacks marks no other")


@test("dictionary: analyzer: the rescue starts from what the sentence allows and leaves least to the endings")
def _(t):
    me = TurkishTwoReaders(t)
    look = Look()
    m = lookupassist._machine(me.token('öğretmenimdir', ('öğretmenimdir', 'NOUN'), [('öğret', 'öğret+VERB+POS^DB+NOUN+INF2+A3SG+P2SG+NOM^DB+VERB+ZERO+PRES+COP+A3SG', 'VERB'), ('öğretme', 'öğretme+NOUN+A3SG+P2SG+NOM^DB+VERB+ZERO+PRES+COP+A3SG', 'VERB'), ('öğretmen', 'öğretmen+NOUN+A3SG+P1SG+NOM^DB+VERB+ZERO+PRES+COP+A3SG', 'VERB')]))
    look.eq(m['can_be'][0], 'öğretmen')
    look.said(t, "the rescue starts from what the sentence allows and leaves least to the endings")


@test("dictionary: analyzer: a word the model only guesses marks no entry")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    look.eq(lookupassist._wanted({'here': True, 'upos': 'VERB', 'lemma': '', 'readings': 0}), None)
    look.ok(lookupassist._wanted({'here': True, 'upos': 'VERB', 'lemma': '', 'readings': 2}))
    look.ok(lookupassist._wanted({'here': True, 'upos': 'VERB', 'lemma': 'x', 'readings': 0}))
    look.said(t, "a word the model only guesses marks no entry")


@test("dictionary: analyzer: a part of speech needs no lemma")
def _(t):
    me = SpokenAndAnalyzers(t)
    look = Look()
    w = A.Word(id='s0.w1', token='t0', source='udpipe', status=A.CONTEXTUAL, upos='VERB')
    m = lookupassist._machine(A.Token(id='t0', start=0, end=4, surface='دیدم', sentence='s0', words=(w,)))
    look.eq((m['pos'], m['here'], m['lemma']), ('verb', True, ''))
    look.said(t, "a part of speech needs no lemma")


class TwoBackends:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()

    def tok(self, upos, cands, sel=None):
        w = A.Word(id='s0.w1', token='t0', source='udpipe', status=A.CONTEXTUAL, lemma='x', upos=upos)
        src = 'farahidi' if sel else 'starlang'
        c = tuple((A.Candidate(source=src, rank=i, lemma=l, upos=u) for i, (l, u) in enumerate(cands)))
        s = A.Selection(source=src, lemma=sel, lemma_status=A.CONTEXTUAL) if sel else None
        return A.Token(id='t0', start=0, end=1, surface='x', sentence='s0', syntax=(w,), candidates=c, selection=s)

    def read(self, *a, **k):
        m = lookupassist._machine(self.tok(*a, **k))
        return (m['upos'], m['here'])


@test("dictionary: analyzer: morphology knows what it can be and the sentence which")
def _(t):
    me = TwoBackends(t)
    look = Look()
    t.eq(me.read('VERB', [('sinema', 'NOUN')]), ('NOUN', True), 'only a noun, whatever UDPipe says')
    look.eq(me.read('NOUN', [('yüz', 'NOUN'), ('yüz', 'NUM')]), ('NOUN', True))
    t.eq(me.read('VERB', [('yüz', 'NOUN'), ('yüz', 'NUM')]), ('VERB', False), 'neither: nobody knows')
    t.eq(me.read('AUX', [('olmak', 'VERB')]), ('AUX', True), 'an auxiliary is a verb')
    look.said(t, "morphology knows what it can be and the sentence which")


@test("dictionary: analyzer: arabic when the two disagree nothing is claimed")
def _(t):
    me = TwoBackends(t)
    look = Look()
    look.eq(me.read('NOUN', [('ضرب', 'VERB')], sel='ضرب'), ('NOUN', False))
    look.eq(me.read('VERB', [('ضرب', 'VERB'), ('ضرب2', 'NOUN')], sel='ضرب'), ('VERB', True))
    t.eq(me.read('ADJ', [('كبير', 'NOUN')], sel='كبير'), ('ADJ', True), "Farahidi's noun is every nominal")
    look.said(t, "arabic when the two disagree nothing is claimed")


@test("dictionary: analyzer: loaded is said language by language and goes with the program")
def _(t):
    look = Look()
    w = getanalysis.WORKER_PROGRAM
    b = getanalysis.backends()[0]
    with mock.patch.object(w, 'alive', lambda: True), mock.patch.object(w, 'loaded', {'udpipe': ['de']}):
        look.ok(b.status('de')['loaded'])
        look.no(b.status('fa')['loaded'])
    w.loaded = {'udpipe': ['de']}
    w._stop()
    look.eq(w.loaded, {})
    look.said(t, "loaded is said language by language and goes with the program")


# The real fetch of a model, from a host on this machine that misbehaves as hosts do.


class Cut(bytes):
    """A line that drops: the header says the whole length, and these bytes come."""
    def __len__(self):
        return len(Fetching.BODY)


class Fetching:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        import hashlib
        self.mode, self.asked = 'good', 0

        def host(url, _data):
            self.asked += 1
            if self.mode == '500':
                raise urllib.error.HTTPError(url, 500, 'Internal Server Error', None, None)
            return {'page': b'<html>a page, status 200</html>' * 100, 'cut': Cut(self.BODY[:1000])}.get(self.mode, self.BODY)
        web.answers((r'^https://models\.test/', host))
        getanalysis.FOLDER = str(t.tmp)
        analysispins.MODEL_HOST = 'https://models.test/%s'
        analysispins.UDPIPE_MODELS['de'] = dict(analysispins.UDPIPE_MODELS['de'], bytes=len(self.BODY), sha256=hashlib.sha256(self.BODY).hexdigest())
        getanalysis._cancel.clear()
    BODY = bytes(i * i % 251 for i in range(200000))

    def get(self):
        getanalysis._get_model('de', lambda s: None)


@test("dictionary: analyzer: a good file arrives and a second asking fetches nothing")
def _(t):
    me = Fetching(t)
    look = Look()
    me.get()
    look.ok(getanalysis.model_here('de'))
    n = me.asked
    me.get()
    look.eq(me.asked, n)
    look.said(t, "a good file arrives and a second asking fetches nothing")


@test("dictionary: analyzer: a web page answering 200 is not a model and leaves nothing")
def _(t):
    me = Fetching(t)
    look = Look()
    me.mode = 'page'
    look.refused((getanalysis.AnalysisError, ValueError), me.get)
    look.no(getanalysis.model_here('de'))
    look.no(os.path.exists(getanalysis.model_path('de')))
    look.said(t, "a web page answering 200 is not a model and leaves nothing")


@test("dictionary: analyzer: a host that fails is said and asking again works")
def _(t):
    me = Fetching(t)
    look = Look()
    me.mode = '500'
    look.refused(getanalysis.AnalysisError, me.get)
    look.no(getanalysis.model_here('de'))
    me.mode = 'good'
    me.get()
    look.ok(getanalysis.model_here('de'))
    look.said(t, "a host that fails is said and asking again works")


@test("dictionary: analyzer: a line that drops looks ready to nobody and asking again finishes")
def _(t):
    me = Fetching(t)
    look = Look()
    me.mode = 'cut'
    look.refused(getanalysis.AnalysisError, me.get)
    look.no(getanalysis.model_here('de'))
    me.mode = 'good'
    me.get()
    look.ok(getanalysis.model_here('de'))
    with open(getanalysis.model_path('de'), 'rb') as f:
        look.eq(f.read(), me.BODY)
    look.said(t, "a line that drops looks ready to nobody and asking again finishes")


@test("dictionary: analyzer: stop keeps what came and is no failure")
def _(t):
    me = Fetching(t)
    look = Look()
    import download
    getanalysis._cancel.set()
    look.refused(download.Cancelled, me.get)
    look.no(getanalysis.model_here('de'))
    look.said(t, "stop keeps what came and is no failure")


# Turkish, Arabic and a person's word line, on real small dictionaries.


@test("dictionary: analyzer: a turkish light verb keeps its own rows")
def _(t):
    me = Lookup(t)
    look = Look()
    dictionary(str(t.tmp), 'tr', [('teşekkür', 'noun', 'thanks', []), ('etmek', 'verb', 'to do', ['ederim'])])
    before = lookup.look_up('tr', 'teşekkür ederim')
    A.reset([Lemmas({'teşekkür': 'teşekkür', 'ederim': 'etmek'}, contextual=False, name='starlang', codes=('tr',))])
    after = lookup.look_up('tr', 'teşekkür ederim')
    lookupassist.apply('tr', after, 'teşekkür ederim', '', 'assist')
    look.eq([[h['headword'] for h in w['hits']] for w in after['words']], [[h['headword'] for h in w['hits']] for w in before['words']])
    look.eq(after['words'][1]['machine']['others'], ['etmek'])
    look.said(t, "a turkish light verb keeps its own rows")


@test("dictionary: analyzer: a turkish root alone is not asked as a word")
def _(t):
    me = Lookup(t)
    dictionary(str(t.tmp), 'tr', [('gel', 'noun', 'not the verb', [])])
    c = A.Candidate(source='starlang', rank=0, lemma='gelmek', root='gel', stem='gel', upos='VERB')
    class B(Fake):

        def analyze(self, code, text, syntax=False, context=''):
            it = A.Token(id='t0', start=0, end=len(text), surface=text, sentence='s0', candidates=(c,))
            return A.Result(language=code, text=text, outcome=A.OK, backend='starlang', sentences=(('s0', 0, len(text)),), tokens=(it,))
    A.reset([B('starlang', ('tr',))])
    r = lookup.look_up('tr', 'geldimx')
    lookupassist.apply('tr', r, 'geldimx', '', 'assist')
    t.eq(bool(r['words'][0]['hits']), False, 'the root found nothing because it was never a lemma')


@test("dictionary: analyzer: arabic every reading stays in the dictionarys order and a lost word is found")
def _(t):
    me = Lookup(t)
    look = Look()
    dictionary(str(t.tmp), 'ar', [('كتاب', 'noun', 'book', ['كتب']), ('كتب', 'verb', 'to write', [])])
    was = [h['headword'] for h in lookup.look_up('ar', 'كتب')['words'][0]['hits']]
    cands = (A.Candidate(source='farahidi', rank=0, lemma='كَتَبَ', upos='VERB'), A.Candidate(source='farahidi', rank=1, lemma='كِتَاب', upos='NOUN'))
    class B(Fake):

        def analyze(self, code, text, syntax=False, context=''):
            sel = A.Selection(source='farahidi', lemma='كِتَاب', lemma_status=A.CONTEXTUAL)
            it = A.Token(id='t0', start=0, end=len(text), surface=text, sentence='s0', candidates=cands, selection=sel)
            return A.Result(language=code, text=text, outcome=A.OK, backend='farahidi', sentences=(('s0', 0, len(text)),), tokens=(it,))
    A.reset([B('farahidi', ('ar',))])
    r = lookup.look_up('ar', 'كتب')
    lookupassist.apply('ar', r, 'كتب', '', 'assist')
    look.eq([h['headword'] for h in r['words'][0]['hits']], was)
    look.eq(r['words'][0]['machine']['others'], ['كَتَبَ'])
    r = lookup.look_up('ar', 'وبقفلان')
    look.no(r['words'][0]['hits'])
    lookupassist.apply('ar', r, 'وبقفلان', '', 'assist')
    t.eq(r['words'][0]['hits'][0]['headword'], 'كتاب', 'marks are not what keeps a lemma from its row')
    look.said(t, "arabic every reading stays in the dictionarys order and a lost word is found")


@test("dictionary: analyzer: a reading nobody chose is not said as if it had been")
def _(t):
    me = Lookup(t)
    look = Look()
    c = (A.Candidate(source='starlang', rank=0, lemma='ada', upos='NOUN'), A.Candidate(source='starlang', rank=1, lemma='adam', upos='NOUN'))
    it = A.Token(id='t0', start=0, end=4, surface='adam', sentence='s0', candidates=c)
    m = lookupassist._machine(it)
    look.eq((m['lemma'], m['others'], m['status']), ('', ['ada', 'adam'], A.LEXICAL))
    w = A.Word(id='s0.w1', token='t0', source='udpipe', status=A.CONTEXTUAL, lemma='adam', upos='NOUN')
    m = lookupassist._machine(A.Token(id='t0', start=0, end=4, surface='adam', sentence='s0', candidates=c, syntax=(w,)))
    look.eq((m['lemma'], m['source'], m['others']), ('adam', 'udpipe', ['ada']))
    look.said(t, "a reading nobody chose is not said as if it had been")


@test("dictionary: analyzer: a persons word line never reaches the analyzer")
def _(t):
    me = Lookup(t)
    look = Look()
    import serve
    dictionary(str(t.tmp), 'ja', [('山', 'noun', 'mountain', [])])
    f = Fake(name='native', codes=('ja',))
    A.reset([f])
    with tempfile.TemporaryDirectory() as td, mock.patch.object(analysisconfig, 'STORE', os.path.join(td, 'a.json')):
        analysisconfig.save({'lookup': 'assist'})
        h = serve.Handler.__new__(serve.Handler)
        h.send_json = lambda out, code=200: out
        out = h._lookup('ja', {'text': '山へ', 'words': '山(やま) へ'}, 'en')
        look.eq(f.calls, 0)
        look.no(any(('machine' in w for w in out['words'])))
        plain = h._lookup('ja', {'text': '山'}, 'en')
        t.eq(f.calls, 1, 'the same language, with no word line, is asked')
        look.ok(plain['words'])
    look.said(t, "a persons word line never reaches the analyzer")


# The real way new text is cut (lib/draft.py), with the choice on.


class NewText:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        import draft
        self.draft = draft
        patched(analysisconfig, 'STORE', os.path.join(str(t.tmp), 'a.json'))
        patched(lookup, 'DICT_DIR', str(t.tmp))
        self.f = Fake()
        A.reset([self.f])
    TEXT = 'Il vecchio cane mangia la carne in cucina.'

    def cut(self, how):
        return self.draft._cut_all([self.TEXT], 'it', how)[0]


@test("dictionary: analyzer: off asks nobody")
def _(t):
    me = NewText(t)
    look = Look()
    me.cut('phrase')
    look.eq(me.f.calls, 0)
    look.said(t, "off asks nobody")


@test("dictionary: analyzer: on asks once for phrases and never for sentences")
def _(t):
    me = NewText(t)
    look = Look()
    analysisconfig.save({'chunking': 'assist'})
    got = me.cut('phrase')
    look.eq(me.f.calls, 1)
    look.ok(chunker.exact(got, me.TEXT))
    me.cut('sentence')
    look.eq(me.f.calls, 1)
    look.said(t, "on asks once for phrases and never for sentences")


@test("dictionary: analyzer: a whole book from text goes through it")
def _(t):
    me = NewText(t)
    look = Look()
    analysisconfig.save({'chunking': 'assist'})
    r = me.draft.book_from_text(me.TEXT, 'it', 'title', slug='t', how='phrase')
    look.eq(me.f.calls, 1)
    look.has('carne', r['files']['ch1.tex'])
    look.said(t, "a whole book from text goes through it")


# A book or a video written in a variety (Arabic's egy, lev, gulf, mor) is never read by an analyzer: they
#     read the standard language (Farahidi took Gulf أبي, "I want", for أب "father"), and a variety keeps the code
#     `ar` (lib/languages.py with_variety), so nothing but its variety tells it apart (TO-DO 2.30).  Driven through
#     the real draft and prompt paths, with every choice on and an analyzer ready for Arabic.


class Dialects:

    def __init__(self, t):
        self.t = t
        back(analysisconfig, analysispins, A, analyzer_farahidi, analyzer_starlang, analyzer_udpipe, chunker, evidence, getanalysis, lookup, lookupassist)
        t.door()
        import draft
        import glossregion
        self.draft, self.GR = (draft, glossregion)
        self.td = str(t.tmp)
        for p in (mock.patch.object(analysisconfig, 'STORE', os.path.join(str(t.tmp), 'a.json')), mock.patch.object(lookup, 'DICT_DIR', str(t.tmp))):
            p.start()
            pass
        self.f, self.far = (Fake(codes=tuple(A.SYNTAX)), Fake('farahidi', ('ar',)))
        A.reset([self.f, self.far])
        analysisconfig.save({'evidence': 'on', 'chunking': 'assist'})
    TRANSCRIPT = '0:00\nأنا عايز أروح البيت دلوقتي.\n0:04\nهو بيشرب شاي كل يوم الصبح.\n'
    TEXT = 'أنا عايز أروح البيت دلوقتي.\n\nهو بيشرب شاي كل يوم الصبح.'

    def calls(self):
        n = self.f.calls + self.far.calls
        A.clear_cache()
        return n

    def book(self, variety):
        return self.draft.book_from_text(self.TEXT, 'ar', 'كتاب', slug='b-' + (variety or 'std'), how='phrase', into=os.path.join(self.td, 'books'), variety=variety)['dir']

    def video(self, variety):
        return self.draft.video_from_transcript(self.TRANSCRIPT, 'ar', video_id='dialect' + (variety or 'std')[:4], how='phrase', into=os.path.join(self.td, 'videos'), variety=variety)['dir']


@test("dictionary: analyzer: the standard language still has both")
def _(t):
    me = Dialects(t)
    look = Look()
    n = me.calls()
    d = me.book('')
    t.ok(me.calls() > n, "standard Arabic's new text is cut with the analyzer's help")
    p = me.GR.book_prompt(d, 0, 1)
    look.has('"analysis"', p['prompt'])
    look.said(t, "the standard language still has both")


@test("dictionary: analyzer: no chunking assist for a variety")
def _(t):
    me = Dialects(t)
    look = Look()
    look.ok(chunker.assisting('ar') is not None)
    for v in ('egy', 'lev', 'gulf', 'mor'):
        look.eq(chunker.assisting('ar', v), None)
        n = me.calls()
        me.draft._cut_all([me.TEXT], 'ar', 'phrase', v)
        look.eq(me.calls(), n)
    look.said(t, "no chunking assist for a variety")


@test("dictionary: analyzer: a dialect book is cut and added to without an analyzer")
def _(t):
    me = Dialects(t)
    n = me.calls()
    d = me.book('egy')
    me.draft.add_to_book(d, 'هي بتحب القهوة.', how='phrase')
    t.eq(me.calls(), n, 'no analyzer read the Egyptian text')


@test("dictionary: analyzer: a dialect video is cut without an analyzer")
def _(t):
    me = Dialects(t)
    look = Look()
    n = me.calls()
    me.video('lev')
    look.eq(me.calls(), n)
    look.said(t, "a dialect video is cut without an analyzer")


@test("dictionary: analyzer: a dialect book prompt carries no analysis and says why")
def _(t):
    me = Dialects(t)
    look = Look()
    d = me.book('gulf')
    n = me.calls()
    p = me.GR.book_prompt(d, 0, 1)
    look.eq(me.calls(), n)
    look.lacks('"analysis"', p['prompt'])
    look.lacks('What `analysis` is', p['prompt'])
    look.ok(any(('Gulf Arabic is a dialect' in x for x in p['notes'])))
    look.said(t, "a dialect book prompt carries no analysis and says why")


@test("dictionary: analyzer: a dialect video prompt carries no analysis and says why")
def _(t):
    me = Dialects(t)
    look = Look()
    d = me.video('mor')
    n = me.calls()
    p = me.GR.video_prompt(d, 0, 1)
    look.eq(me.calls(), n)
    look.lacks('"analysis"', p['prompt'])
    look.ok(any(('Moroccan Arabic is a dialect' in x for x in p['notes'])))
    look.said(t, "a dialect video prompt carries no analysis and says why")


@test("dictionary: analyzer: off says nothing of dialects")
def _(t):
    me = Dialects(t)
    look = Look()
    analysisconfig.save({'evidence': 'off'})
    p = me.GR.book_prompt(me.book('egy'), 0, 1)
    look.no(any(('dialect' in x for x in p['notes'])))
    look.said(t, "off says nothing of dialects")


@test("dictionary: analyzer: the analysis folder is personal to updates and releases and git")
def _(t):
    look = Look()
    import release
    import updater
    look.has('analysis/', updater.PERSONAL)
    with open(os.path.join(ROOT, 'lib', 'release.py'), encoding='utf-8') as f:
        look.has('"analysis/"', f.read())
    with open(os.path.join(ROOT, '.gitignore'), encoding='utf-8') as f:
        look.has('\nanalysis/\n', f.read())
    look.ok(release)
    look.said(t, "the analysis folder is personal to updates and releases and git")


# Start again pressed the moment the page says "stopped", an analyzer being installed (a0.8.8;
#     tests/goonatonce.py).  pip runs for real on a list of nothing: no network is asked.
