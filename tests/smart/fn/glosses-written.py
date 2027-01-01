# SPDX-License-Identifier: GPL-3.0-or-later
"""Where a written entry (lib/written.py) is a word's meaning in a gloss: where a translation of the sentence says it
and says none of the dictionary's, and nowhere else.  A whole sentence is read over a dictionary of four words, its
translation given, so nothing installed on the computer has a part."""
import json
import os
from unittest import mock

from fn import test
import corpus
import glossing
import glosslexicon as LX
import glossunits
import lookup
import owndict
import scene
import wordpack
import written

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look

WORDS = [(1, 'ورق', 'noun', 'leaf'), (2, 'قرار', 'noun', 'arrangement'), (3, 'داشتن', 'verb', 'to have'),
         (5, 'رفتن', 'verb', 'to go')]
FORMS = [('داشت', 3), ('رفت', 5)]
ROWS = [('ورق', 'NOUN', 'page ; card ; sheet'), ('قرار داشتن', 'VERB', 'to be located'), ('تازه', 'ADJ', 'fresh'),
        ('رفتن', 'VERB', 'to go ; to get (somewhere)')]


class Small:
    """A dictionary of four words, four written entries, no other source."""

    def __init__(self, t):
        back(LX, corpus, lookup, owndict, wordpack, glossunits)
        t.door()
        d = os.path.join(str(t.tmp), 'dict')
        self.written = os.path.join(str(t.tmp), 'written')
        for x in (d, self.written):
            os.makedirs(x, exist_ok=True)
        for m, k, v in ((lookup, 'DICT_DIR', d), (corpus, 'CORPUS_DIR', d), (wordpack, 'CORPUS_DIR', d),
                        (LX, 'LEXICON_DIR', os.path.join(str(t.tmp), 'lexicon')), (written, 'SHIPPED', self.written)):
            mock.patch.object(m, k, v).start()
        c = lookup.create(os.path.join(d, 'fa.db'))
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)", WORDS)
        c.executemany("INSERT INTO form (form, entry_id) VALUES (?, ?)", [(w, i) for i, w, _p, _s in WORDS] + FORMS)
        c.commit()
        c.close()
        with open(os.path.join(self.written, 'fa-en.written.tsv'), 'w', encoding='utf-8') as f:
            f.write('head\tpos\tmeanings\ttag\tclass\tagreement\n')
            f.writelines('%s\t%s\t%s\t\ta\tsame first\n' % r for r in ROWS)

    def on(self, yes):
        """The pair's own switch, in its row of the pairs' file."""
        glossing._PAIRS.clear()
        glossing._PAIRS.update({'fa-en': {'pair': 'fa-en', 'written': yes}})

    def read(self, sentence, translation):
        got = glossing.read_sentence('fa', 'en', sentence, None, context={'translation': translation},
                                     levels=('dictionary', 'translator'))
        return [(w['lemma'], w['equivalent']) for w in got['words']]


@test("glosses: written: an entry is the word's meaning where the translation says it and not the dictionary's")
def _(t):
    me = Small(t)
    me.on(True)
    t.eq(me.read('ورق', 'a deck of cards'), [('ورق', 'card')], 'the translation says the written meaning')
    t.eq(me.read('ورق', 'the leaf of a tree'), [('ورق', 'leaf')], 'it says the dictionary\'s')
    t.eq(me.read('ورق', 'it was there'), [('ورق', 'leaf')], 'it says neither: the dictionary stands')
    t.eq(me.read('رفت', 'they get there'), [('رفتن', 'to go')], 'an entry that begins with the dictionary\'s meaning confirms it')
    t.eq(me.read('تازه', 'it was there'), [('تازه', 'fresh')], 'a word no source gives in English has the entry\'s meaning')
    me.on(False)
    t.eq(me.read('ورق', 'a deck of cards'), [('ورق', 'leaf')], 'the pair\'s switch off: no entry is read')


@test("glosses: written: an entry of several words is one unit only where the translation says it")
def _(t):
    me = Small(t)
    words = [('قرار', 'arrangement'), ('داشتن', 'to have')]
    me.on(False)
    off = me.read('قرار داشت', 'it must be located there')
    t.eq(off, words, 'the switch off')
    me.on(True)
    t.eq(me.read('قرار داشت', 'it must be located there'), [('قرار داشتن', 'to be located')], 'said: one unit')
    t.eq(me.read('قرار داشت', 'he had an appointment'), words, 'not said: its words, read as with no entry')
    t.eq([u['lemma'] for u in glossunits.units('fa', 'قرار داشت')], ['قرار', 'داشتن'],
         'a bare read, with no translation to confirm it, joins none')
    import tableheads
    mock.patch.object(tableheads, 'heads', lambda code: {'قرار': [{'head': 'قرار داشتن'}]}).start()
    mock.patch.object(tableheads, 'stamp', lambda code: 'one head').start()
    mock.patch.object(glossing, '_table_meanings', lambda code, head: ('to have an appointment',)).start()
    glossunits._ENTRIES.clear()
    glossunits._READS.clear()
    got = glossing.read_sentence('fa', 'en', 'قرار داشت', None, context={'translation': 'it must be located there now'},
                                 levels=('dictionary', 'translator'))['words']
    t.eq([(w['lemma'], w['unit']['source'], w['equivalent']) for w in got],
         [('قرار داشتن', 'translation table', 'to be located')],
         'a head the translation tables have too is kept where the written meaning is the one said')
