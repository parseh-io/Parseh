# SPDX-License-Identifier: GPL-3.0-or-later
"""A word whose letters are two words (بکشید: pull, kill) is read as the one a translation of the sentence says.  A
whole sentence is read over a dictionary of eight words, its parse and its translation given, so nothing installed on
the computer has a part."""
import os
from unittest import mock

from fn import test
import analyzer
import corpus
import glossing
import glosslexicon as LX
import glossunits
import lookup
import owndict
import scene
import wordpack

back = scene.LOADED["dictionary-fn"].back

WORDS = [(1, 'کشیدن', 'verb', 'to pull'), (2, 'کشتن', 'verb', 'to kill'), (3, 'سرشتن', 'verb', 'to knead'),
         (4, 'سر', 'noun', 'head'), (5, 'آزادی', 'noun', 'freedom'), (6, 'آزاد', 'adj', 'free'), (7, 'نیز', 'adv', 'also'),
         (8, 'طناب', 'noun', 'rope')]
FORMS = [('بکشید', 1), ('بکشید', 2), ('سرش', 3), ('آزادی', 6)]


def parse(sentence, rows):
    """A parse made by hand: (word, lemma, upos), the words in order, each hanging from the last."""
    toks, at = [], 0
    for n, (word, lemma, upos) in enumerate(rows):
        a = sentence.index(word, at)
        at = a + len(word)
        w = analyzer.Word(id='s0.w%d' % n, token='t%d' % n, source='udpipe', status=analyzer.CONTEXTUAL, lemma=lemma,
                          upos=upos, head=None if n == len(rows) - 1 else 's0.w%d' % (len(rows) - 1), relation='dep',
                          start=a, end=at, surface=word)
        toks.append(analyzer.Token(id='t%d' % n, start=a, end=at, surface=word, sentence='s0', words=(w,)))
    return analyzer.Result(language='fa', text=sentence, outcome=analyzer.OK, backend='hand',
                           sentences=(('s0', 0, len(sentence)),), tokens=tuple(toks))


@test("glosses: readings: a word of two readings is the one the translation says")
def _(t):
    back(LX, corpus, lookup, owndict, wordpack, glossunits)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    for m, k, v in ((lookup, 'DICT_DIR', d), (corpus, 'CORPUS_DIR', d), (wordpack, 'CORPUS_DIR', d),
                    (LX, 'LEXICON_DIR', os.path.join(str(t.tmp), 'lexicon'))):
        mock.patch.object(m, k, v).start()
    c = lookup.create(os.path.join(d, 'fa.db'))
    c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)", WORDS)
    c.executemany("INSERT INTO form (form, entry_id) VALUES (?, ?)", [(w, i) for i, w, _p, _s in WORDS] + FORMS)
    c.commit()
    c.close()

    def read(rows, translation):
        s = ' '.join(r[0] for r in rows)
        with mock.patch.object(glossing, '_analysis', lambda *a: parse(s, rows)):     # (no analyzer is installed here)
            got = glossing.read_sentence('fa', 'en', s, None, context={'translation': translation},
                                         levels=('dictionary', 'translator'))
        return [(w['lemma'], w['equivalent']) for w in got['words']][-1]

    pull = [('طناب', 'طناب', 'NOUN'), ('بکشید', 'کشید#کش', 'VERB')]
    t.eq(read(pull, 'pull the rope'), ('کشیدن', 'to pull'), 'the translation says the first reading')
    t.eq(read(pull, 'kill the rope'), ('کشتن', 'to kill'), 'it says the other')
    t.eq(read(pull, 'nothing of the kind'), ('کشیدن', 'to pull'), 'it says neither: as before')
    head = [('سرش', 'سر', 'NOUN')]
    t.eq(read(head, 'there it is'), ('سر', 'head'), 'every reading of the look-up is a verb, the parse has a noun: the parse\'s')
    t.eq(read([('آزادی', 'آزادی', 'NOUN')], 'they are free'), ('آزادی', 'freedom'), 'a meaning of the same family corrects nothing')


@test("glosses: readings: a small word that is a meaning by itself is said where the translation has it")
def _(t):
    tws = [['they', 'also', 'like', 'to', 'go']]
    t.eq([glossing._small_said('en', x, tws) for x in ('also', 'to', 'why', 'too')], [True, False, False, False],
         'also is a meaning, to is none')
    t.eq(glossing._small_said('en', 'so that', [['run', 'so', 'that', 'you', 'win']]), True, 'several small words that stand together')
    t.eq(glossing._small_said('en', 'so that', [['that', 'is', 'so']]), False, 'and not apart')
    t.eq(glossing._small_said('it', 'also', tws), False, 'a language whose row names none')
