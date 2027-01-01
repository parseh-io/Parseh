# SPDX-License-Identifier: GPL-3.0-or-later
"""A dictionary's item that is a verb phrase (نامه نوشتن, 手紙を書く) never says that somebody did it: the subject a
translator made up is taken off, and where nothing here says the phrase there is no line.  Over a dictionary of a few
words made here; the translators' answers are given, so nothing installed on the computer has a part."""
import os
from unittest import mock

from fn import test
import glossing
import glossverbphrase as vp
import lookup
import owndict
import scene

back = scene.LOADED["dictionary-fn"].back

FA = [('نوشتن', 'verb', 'to write'), ('نامه', 'noun', 'letter'), ('افتادن', 'verb', 'to fall, to drop'),
      ('رفتن', 'verb', 'to go; to leave'), ('آمدن', 'verb', 'to come'), ('گرفتن', 'verb', 'to take'),
      ('کردن', 'verb', 'to do; to make'), ('اشک', 'noun', 'tears (moved to tears)'), ('بستن', 'verb', 'to close')]
EN = [('write', 'verb', 'To form letters.'), ('fall', 'verb', 'To move down.'), ('fell', 'verb', 'To cut down.'),
      ('go', 'verb', 'To move.'), ('come', 'verb', 'To move near.'), ('take', 'verb', 'To get.'), ('make', 'verb', 'To create.'),
      ('close', 'verb', 'To shut.'), ('tear', 'noun', 'A drop.')]
EN_FORMS = [('wrote', 'write'), ('fell', 'fall'), ('going', 'go'), ('came', 'come'), ('went', 'go'), ('took', 'take'),
            ('taking', 'take'), ('closing', 'close'), ('writing', 'write')]


def door(t, english):
    back(lookup, owndict, vp)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    mock.patch.object(lookup, 'DICT_DIR', d).start()
    mock.patch.object(owndict, 'entries', lambda *a, **k: []).start()
    vp._NAMED.clear()
    for code, rows, forms in (('fa', FA, []), ('ja', [('書く', 'verb', 'to write'), ('手紙', 'noun', 'letter')], [])) + (
            (('en', EN, EN_FORMS),) if english else ()):
        c = lookup.create(os.path.join(d, code + '.db'))
        at = {}
        for w, p, s in rows:
            at[w] = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, ?, ?)", (w, p, s)).lastrowid
            c.execute("INSERT INTO form (form, entry_id) VALUES (?, ?)", (w, at[w]))
        c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, 'past')", [(f, at[w]) for f, w in forms])
        c.commit()
        c.close()


SAID = (('They wrote a letter.', 'to write a letter'), ("I'm going to write a letter", 'to write a letter'),
        ('He was taking a letter', 'to take a letter'), ('Close your eyes.', "to close one's eyes"),
        ('Taking a letter', 'to take a letter'), ('They fell in love', 'to fall in love'), ('They came and went.', 'to come and go'),
        ('We have to take it', 'to take it'), ('to write me a letter', 'to write someone a letter'), ('Tears.', ''),
        ('The letter', ''), ("I'm not going to write", ''), ('They did.', ''), ('to take what you can', 'to take what you can'))


@test("glosses: an item: the subject a translator made up is taken off, with the English dictionary or without")
def _(t):
    for english in (False, True):
        door(t, english)
        t.eq([(s, vp.subjectless('en', s)[0]) for s, _w in SAID], list(SAID), 'the English dictionary: %s' % english)
    t.eq(vp.subjectless('it', 'Hanno scritto'), ('', False, False), 'a language whose row names no subjects: nothing')


@test("glosses: an item: two that agree, else one, else no line; and a sentence keeps its own")
def _(t):
    door(t, False)
    words = [{'equivalent': 'letter', 'alts': []}, {'equivalent': 'to write', 'alts': []}]

    def line(said, asked=(), made='They wrote a letter.', item=True):
        got = vp.gloss_item('fa', 'en', 'نامه نوشتن.', lambda i: words[i], lambda _t: list(asked), list(said), made, item=item)
        return got and (got[0], got[1]['way'])
    t.eq(line(['They wrote a letter.'], ['To write a letter']), ('to write a letter', 'translators'), 'two agree')
    t.eq(line(['They wrote a letter.']), ('to write a letter', 'translator'), 'one alone, its words the item\'s: marked as one')
    t.eq(line(['They took it.'], made='They took it.'), ('to take it', 'translation'), 'the line\'s own words, nobody in them')
    t.eq(line(["It's a great way"], made="It's a great way"), ('', 'none'), 'nothing says it, and the line invents: no line')
    t.eq(line(["It's a great way"], made="It's a great way", item=False), None, 'the same where nobody said it is an item: the line stays')
    t.eq(line(['To write a letter'], made='to write a letter'), None, 'said as the item is already')
    ja = lambda toks, text: vp.gloss_item('ja', 'en', text, lambda i: None, None, ['I write a letter'], 'I write a letter', toks, True)
    t.eq(ja(['手紙', 'を', '書く'], '手紙を書く。'), ('to write a letter', {'verb': '書く', 'way': 'translator', 'by': 'one'}), 'Japanese')
    t.eq(ja(['私', 'は', '手紙', 'を', '書く'], '私は手紙を書く。'), None, 'a subject of its own: a sentence')
    words = [dict(equivalent='letter', alts=[], span=[0, 2]), dict(equivalent='', alts=[], span=[2, 3]),
             dict(equivalent='to write', alts=[], span=[3, 5])]
    engine = lambda item: glossing._verb_phrase('ja', 'en', '手紙を書く。', 0, 6, words, [0, 1, 2], ['I write a letter'], item=item,
                                                line='I write a letter')
    t.eq(engine(True)[0], 'to write a letter', 'through the engine, where the caller says it is an item')
    t.eq(engine(False), None, 'and not where it says nothing: 手紙を書く is also a sentence')


@test("glosses: an item: the texts store says which texts are a dictionary's items, and the engine hears it")
def _(t):
    # a text of a dictionary's entry (source "dictionary:<id>") is an item: «手紙を書く» says nobody wrote, whatever
    # subject the translator made up; the same words on a page of texts are a sentence and keep the translator's line
    import languages
    import texts
    import types
    door(t, True)
    back(texts, glossing)
    heard = []
    made = {'chunks': [{'fa': '手紙を書く', 'en': 'to write a letter', 'evidence': {}}]}

    def units(code, gloss, us, variety=None, context=None):
        heard.append(dict(context or {}))
        return [made]
    kept = {}
    for name, fn in (('gloss_units', units), ('_levels', lambda *a, **k: ({}, ['dictionary']))):
        mock.patch.object(glossing, name, fn).start()
    for name, fn in (('chunks', lambda ss, *a: [[x] for x in ss]), ('sentence', lambda *a: None), ('_stamp', lambda *a: ''),
                     ('_translation', lambda *a: None), ('name_sentences', lambda *a: None),
                     ('keep_sentence', lambda c, g, x, rec, source: kept.update({source: rec}))):
        mock.patch.object(texts, name, fn).start()

    class Task:
        cancelled = staticmethod(lambda: False)

        def __call__(self, *a, **k):
            pass
    sources = ('dictionary:書く', 'text:1', None)
    for source in sources:
        task = Task()
        task.args = {'code': 'ja', 'gloss': 'en', 'sentences': ['手紙を書く'], 'source': source}
        texts._work(task)
    t.eq(heard, [{'item': True}, {}, {}], 'an item only where the text is a dictionary\'s')
    t.eq(sorted(str(k) for k in kept), sorted(str(k) for k in sources), 'each kept under its source')
