# SPDX-License-Identifier: GPL-3.0-or-later
"""A word of one character (Chinese 你, 會): its page, filed under "character", is the word's own where the language's row
says so, and the page's first entry is not its meaning only because it comes first.  Over dictionaries made here."""
import os
from unittest import mock

from fn import test
import corpus
import glossing
import glosslexicon as LX
import lookup
import owndict
import scene
import wordpack

back = scene.LOADED["dictionary-fn"].back

PAGES = {'zh': [('會', 'character', 'union'), ('會', 'character', 'can'), ('走', 'character', 'to walk'),
                ('走', 'suffix', 'walker'), ('讓', 'character', 'by'), ('讓', 'character', 'to let')],
         'ja': [('会', 'character', 'union'), ('会', 'noun', 'meeting')]}


def first(code, word, entry):
    """The meaning the vote puts first for `word`, which the cutter found as the dictionary's `entry`."""
    u = {'kind': 'word', 'lemma': word, 'words': [word], 'entry': {'dict': 'bilingual', 'id': entry, 'headword': word}}
    cands = glossing._vote(glossing._candidates(code, 'en', '', u), u, '', [], [], {}, 'reading')
    best = max(cands, key=lambda c: c['score'])
    return best['eq']['text'], best['sense']['pos']


@test("glosses: characters: a word of one character has its page's meaning, the one the grammar data says it has first")
def _(t):
    back(LX, corpus, lookup, owndict, wordpack)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    for m, k, v in ((lookup, 'DICT_DIR', d), (corpus, 'CORPUS_DIR', d), (wordpack, 'CORPUS_DIR', d),
                    (LX, 'LEXICON_DIR', os.path.join(str(t.tmp), 'lexicon'))):
        mock.patch.object(m, k, v).start()
    for code, rows in PAGES.items():
        c = lookup.create(os.path.join(d, code + '.db'))
        for w, pos, said in rows:
            i = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, ?, ?)", (w, pos, said)).lastrowid
            c.execute("INSERT INTO form (form, entry_id) VALUES (?, ?)", (w, i))
        c.commit()
        c.close()
    t.eq(first('zh', '會', 1), ('can', ''), 'not the union, though the cutter met that entry first')
    t.eq(first('zh', '走', 3), ('to walk', 'verb'), 'a page that says to ... is a verb, and no suffix is the word')
    t.eq(first('zh', '讓', 5), ('to let', 'verb'), 'what the grammar data says, before what it only allows')
    t.eq(first('ja', '会', 2)[0], 'meeting', 'elsewhere a character\'s page describes the character')
