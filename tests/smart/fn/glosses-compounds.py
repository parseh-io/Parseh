# SPDX-License-Identifier: GPL-3.0-or-later
"""A preposition of several words (علاوه بر, zusammen mit) is one unit with one meaning, in every language whose grammar
data names any.  Over dictionaries that hold only the words apart, made here."""
import os
from unittest import mock

from fn import test
import corpus
import glossgrammar
import glosslexicon as LX
import glossunits
import lookup
import owndict
import scene
import wordpack

back = scene.LOADED["dictionary-fn"].back

SAID = {'fa': ('علاوه بر پسر', 'علاوه بر', 'besides'), 'de': ('zusammen mit Tom', 'zusammen mit', 'together with'),
        'it': ('vicino a Roma', 'vicino a', 'near'), 'ca': ('lluny de casa', 'lluny de', 'far from'),
        'ar': ('بدلا من هذا', 'بدلا من', 'instead of')}


@test("glosses: compounds: a preposition of several words is one unit, with its own meaning")
def _(t):
    back(LX, corpus, lookup, owndict, wordpack, glossunits)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    for m, k, v in ((lookup, 'DICT_DIR', d), (corpus, 'CORPUS_DIR', d), (wordpack, 'CORPUS_DIR', d),
                    (LX, 'LEXICON_DIR', os.path.join(str(t.tmp), 'lexicon'))):
        mock.patch.object(m, k, v).start()
    for code, (s, _u, _m) in SAID.items():
        c = lookup.create(os.path.join(d, code + '.db'))
        for w in s.split():
            i = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, 'noun', 'a part')", (w,)).lastrowid
            c.execute("INSERT INTO form (form, entry_id) VALUES (?, ?)", (w, i))
        c.commit()
        c.close()
    glossunits._ENTRIES.clear()
    for code, (s, unit, meaning) in SAID.items():
        got = [' '.join(u['words']) for u in glossunits.units(code, s, analysis=False) if len(u['words']) > 1]
        t.eq(got, [unit], code + ': one unit')
        t.eq([r['gloss'] for r in glossgrammar.compounds(code) if r['head'] == unit], [meaning], code + ': its meaning')
    glossunits._ENTRIES.clear()


@test("glosses: compounds: a possessive holds the compound postposition's first word (Hindi उनके बारे में)")
def _(t):
    back(LX, corpus, lookup, owndict, wordpack, glossunits)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    for m, k, v in ((lookup, 'DICT_DIR', d), (corpus, 'CORPUS_DIR', d), (wordpack, 'CORPUS_DIR', d),
                    (LX, 'LEXICON_DIR', os.path.join(str(t.tmp), 'lexicon'))):
        mock.patch.object(m, k, v).start()
    c = lookup.create(os.path.join(d, 'hi.db'))
    for w, pos, said in (('बारे', 'noun', 'time'), ('लिए', 'verb', 'to take'), ('घर', 'noun', 'house'),
                         ('में', 'postp', 'in'), ('के बारे', 'postp', 'about'), ('के बारे में', 'postp', 'about'),
                         ('के लिए', 'postp', 'for')):
        i = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, ?, ?)", (w, pos, said)).lastrowid
        c.execute("INSERT INTO form (form, entry_id) VALUES (?, ?)", (w, i))
    c.commit()
    c.close()
    glossunits._ENTRIES.clear()

    def units(s):
        return [(u['lemma'], ' '.join(u['words'])) for u in glossunits.units('hi', s, analysis=False)][1:]
    t.eq(units('उनके बारे में'), [('के बारे में', 'बारे में')], 'about them: never "time"')
    t.eq(units('मेरे लिए'), [('के लिए', 'लिए')], 'for me: never "to take"')
    t.eq(units('घर लिए'), [('लिए', 'लिए')], 'a word that holds no के')
    glossunits._ENTRIES.clear()
