# SPDX-License-Identifier: GPL-3.0-or-later
"""The compiled lexicon's shape (lib/glosslexicon.py) is the contract's (docs/glossing.md "The compiled lexicon").

The schema is created in a temporary file, and every table and column the contract names is in it, and no other.
Standard library only.
"""
from unittest import mock
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time

import corpus
import door
from fn import test
import glosslexicon as LX
import lookup
import owndict
import scene
import wordpack

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


ROOT = str(door.ROOT)


def contract_tables():
    """{table: [column, ...]} from the contract's sql block of the lexicon."""
    with open(os.path.join(ROOT, "docs", "glossing.md"), encoding="utf-8") as f:
        doc = f.read()
    part = doc[doc.index("## The compiled lexicon"):]
    sql = part[part.index("```sql") + 6:part.index("```", part.index("```sql") + 6)]
    out = {}
    for m in re.finditer(r"^(\w+)\s*\(([^)]*)\)", sql, re.M):
        out[m.group(1)] = [c.split()[0] for c in m.group(2).split(",")]
    return out


@test("glosses: lexicon: a collection word that is a headword stays itself")
def _(t):
    look = Look()
    back(lookup)                # (the stand-in below goes with this check, never on to the next ones)
    table = {'name': [{'headword': 'nyem', 'pos': 'noun'}, {'headword': 'name', 'pos': 'noun'}], 'pulled': [{'headword': 'pull', 'pos': 'verb'}]}
    lookup.headwords = lambda lang, w: table.get(w, [])
    look.eq(LX._corpus_lemma('en', 'name', {'noun'}), 'name')
    look.eq(LX._corpus_lemma('en', 'pulled', {'verb'}), 'pull')
    table['came'] = [{'headword': 'came', 'pos': 'noun'}, {'headword': 'cum', 'pos': 'verb'}, {'headword': 'come', 'pos': 'verb'}]
    look.eq(LX._corpus_lemma('en', 'came', {'verb'}, held=lambda it: it == 'come'), 'come')
    look.eq(LX._corpus_lemma('en', 'came', {'verb'}, held=lambda it: False), 'cum')
    table.update({'these': [{'headword': 'this', 'pos': 'det'}, {'headword': 'this', 'pos': 'pron'}], 'better': [{'headword': 'better', 'pos': 'adj'}, {'headword': 'good', 'pos': 'adj'}, {'headword': 'better', 'pos': 'verb'}], 'waited': [{'headword': 'waited', 'pos': 'adj'}, {'headword': 'wait', 'pos': 'verb'}], 'Männer': [{'headword': 'Mann', 'pos': 'noun'}]})
    look.eq(LX._corpus_lemma('en', 'these', {'pron'}, held=lambda it: it == 'these'), 'these')
    look.eq(LX._corpus_lemma('en', 'these', {'pron'}, held=lambda it: False), 'this')
    look.eq(LX._corpus_lemma('en', 'waited', {'verb'}, held=lambda it: False), 'wait')
    look.eq(LX._corpus_lemma('en', 'waited', {'noun'}, held=lambda it: False), 'waited')
    look.eq(LX._corpus_lemma('en', 'better', {'adj'}, held=lambda it: False), 'better')
    look.eq(LX._corpus_lemma('en', 'better', {'adj'}, held=lambda it: it == 'good'), 'good')
    look.eq(LX._corpus_lemma('de', 'Männer', {'noun'}, held=lambda it: False), 'Mann')
    look.eq(LX._corpus_lemma('en', 'name', {'noun'}, held=lambda it: False), 'name')
    look.said(t, "a collection word that is a headword stays itself")


@test("glosses: lexicon: a translation that failed is asked again")
def _(t):
    look = Look()
    import glosstranslate
    import translators
    keep_dir, keep_tr = (LX.LEXICON_DIR, translators.translate)
    pass
    pass
    LX.LEXICON_DIR = str(t.tmp)
    pass
    said = []
    def fake(provider, a, gloss, part):
        said.append(list(part))
        if len(said) == 1:
            raise RuntimeError('the translator stopped')
        return ['He came.' for _ in part]
    translators.translate = fake
    look.eq(glosstranslate.translate('fa', 'en', ['او آمد.'], provider='nllb'), [''])
    look.eq(glosstranslate.translate('fa', 'en', ['او آمد.'], provider='nllb'), ['He came.'])
    look.eq(len(said), 2)
    look.eq(glosstranslate.translate('fa', 'en', ['او آمد.'], provider='nllb'), ['He came.'])
    t.eq(len(said), 2, 'a translation kept is not asked again')
    look.said(t, "a translation that failed is asked again")


@test("glosses: lexicon: the schema is the contracts")
def _(t):
    look = Look()
    with tempfile.TemporaryDirectory() as td:
        c = sqlite3.connect(os.path.join(td, 'fa-en.db'))
        c.executescript(LX.SCHEMA)
        have = {it: [r[1] for r in c.execute('PRAGMA table_info(%s)' % it)] for it, in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        c.close()
    look.eq(have, contract_tables())
    look.said(t, "the schema is the contracts")


@test("glosses: lexicon: the stamp moves with the compile code itself")
def _(t):
    look = Look()
    import tempfile, shutil
    from unittest import mock
    d = str(t.tmp)
    try:
        for f in os.listdir(LX.CODE_DIR):
            if f.endswith('.py'):
                shutil.copy(os.path.join(LX.CODE_DIR, f), d)
        with mock.patch.object(LX, 'CODE_DIR', d):
            LX._code_digest.cache_clear()
            before = LX.sources_stamp('fa', 'en')
            look.has('code=', before)
            read = LX.compile_code()
            for m in ('glosslexicon.py', 'glossline.py', 'lookup.py', 'owndict.py', 'glossunits.py'):
                look.has(m, read)
            for m in ('glossline.py', 'glosslexicon.py'):
                with open(os.path.join(d, m), 'a') as f:
                    f.write('\n_A_CHANGE = 1\n')
                LX._code_digest.cache_clear()
                after = LX.sources_stamp('fa', 'en')
                look.ok(before != after)
                before = after
            other = next((f for f in sorted(os.listdir(d)) if f.endswith('.py') and f not in read))
            with open(os.path.join(d, other), 'a') as f:
                f.write('\n_A_CHANGE = 1\n')
            LX._code_digest.cache_clear()
            look.eq(LX.sources_stamp('fa', 'en'), before)
    finally:
        shutil.rmtree(d)
        LX._code_digest.cache_clear()
    look.said(t, "the stamp moves with the compile code itself")


@test("glosses: lexicon: a comment or a docstring moves no stamp")
def _(t):
    look = Look()
    import tempfile, shutil
    from unittest import mock
    d = str(t.tmp)
    try:
        for f in os.listdir(LX.CODE_DIR):
            if f.endswith('.py'):
                shutil.copy(os.path.join(LX.CODE_DIR, f), d)
        with mock.patch.object(LX, 'CODE_DIR', d):
            LX._code_digest.cache_clear()
            before = LX.sources_stamp('fa', 'en')
            p = os.path.join(d, 'written.py')
            with open(p, encoding='utf-8') as f:
                text = f.read()
            look.has('written.py', LX.compile_code())
            head = text.index('"""', text.index('"""') + 3)
            with open(p, 'w', encoding='utf-8') as f:
                f.write(text[:head] + ' One more word.' + text[head:] + '\n# a comment\n\n')
            LX._code_digest.cache_clear()
            look.eq(LX.sources_stamp('fa', 'en'), before)
    finally:
        shutil.rmtree(d)
        LX._code_digest.cache_clear()
    look.said(t, "a comment or a docstring moves no stamp")


@test("glosses: lexicon: a head by its text and a senses neighbours are read by an index")
def _(t):
    look = Look()
    keep = LX.LEXICON_DIR
    pass
    pass
    for made_before in (False, True):
        LX.close_all()
        LX.LEXICON_DIR = str(t.tmp / str(made_before))
        os.makedirs(LX.LEXICON_DIR)
        if made_before:
            c = sqlite3.connect(LX.path_for('fa', 'en'))
            c.executescript(LX.SCHEMA.replace('CREATE INDEX IF NOT EXISTS head_text_ix', '-- ').replace('CREATE INDEX IF NOT EXISTS neighbour_sense_ix', '-- '))
            c.execute('DROP INDEX IF EXISTS head_text_ix')
            c.execute('DROP INDEX IF EXISTS neighbour_sense_ix')
            c.executemany('INSERT INTO meta VALUES (?, ?)', [('format', str(LX.LEXICON_FORMAT)), ('language', 'fa'), ('gloss', 'en')])
            c.commit()
            c.close()
        c = LX._open('fa', 'en')
        c.executemany('INSERT INTO head (text, folded) VALUES (?, ?)', [('w%d' % i, 'w%d' % i) for i in range(400)])
        c.executemany('INSERT INTO neighbour (sense_id, folded, count) VALUES (?, ?, 1)', [(i // 2, 'n%d' % i) for i in range(800)])
        c.commit()
        for q in ('SELECT compiled, kind FROM head WHERE text = ?', 'SELECT id FROM head WHERE text = ?', 'SELECT folded, count FROM neighbour WHERE sense_id = ?'):
            plan = ' '.join((r[3] for r in c.execute('EXPLAIN QUERY PLAN ' + q, ('w1',))))
            look.lacks('SCAN', plan)
    look.said(t, "a head by its text and a senses neighbours are read by an index")


@test("glosses: lexicon: a file per language variety and learner")
def _(t):
    look = Look()
    look.eq(os.path.basename(LX.path_for('fa', 'it')), 'fa-it.db')
    look.eq(os.path.basename(LX.path_for('ar.egy', 'en')), 'ar.egy-en.db')
    look.said(t, "a file per language variety and learner")


@test("glosses: lexicon: trust is the briefs order")
def _(t):
    look = Look()
    look.eq(sorted(LX.TRUST, key=LX.TRUST.get), ['human', 'corpus', 'en-tables', 'bilingual', 'definition', 'roundtrip', 'model', 'written'])
    look.said(t, "trust is the briefs order")


PACK = """
CREATE TABLE trans (key TEXT, trans TEXT, shown TEXT, n INTEGER, dict_sense INTEGER, split INTEGER DEFAULT 0);
CREATE TABLE meaning (key TEXT, trans TEXT, entry INTEGER, line INTEGER, via TEXT DEFAULT '', unit TEXT DEFAULT '',
                      kind TEXT DEFAULT '');
CREATE TABLE sent (id INTEGER PRIMARY KEY, key TEXT, trans TEXT, src TEXT, at INTEGER, len INTEGER);
"""


# شیر is lion, faucet and milk; the sources that say so, each rung of the order of trust.


class Compile:

    def __init__(self, t):
        self.t = t
        back(LX, corpus, lookup, owndict, wordpack)
        t.door()
        self.d = os.path.join(str(t.tmp), 'dict')
        self.cor = os.path.join(str(t.tmp), 'corpus')
        os.makedirs(self.d, exist_ok=True)
        os.makedirs(self.cor, exist_ok=True)
        for p in (mock.patch.object(lookup, 'DICT_DIR', self.d), mock.patch.object(corpus, 'CORPUS_DIR', self.cor), mock.patch.object(wordpack, 'CORPUS_DIR', self.cor), mock.patch.object(LX, 'LEXICON_DIR', os.path.join(str(t.tmp), 'lexicon'))):
            p.start()
            pass
        self.bilingual()
        self.english()

    def db(self, name, schema):
        c = sqlite3.connect(os.path.join(self.d if not name.endswith('.words.db') else self.cor, name))
        c.executescript(schema)
        return c

    def bilingual(self, milk='milk'):
        p = os.path.join(self.d, 'fa.db')
        if os.path.exists(p):
            os.unlink(p)
        c = self.db('fa.db', lookup.SCHEMA)
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (1, 'شیر', 'noun', ?, '\n\n')", ('lion\nfaucet, tap\n' + milk,))
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (2, 'دسته', 'noun', 'handle', '')")
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (3, 'الان', 'adv', 'unhamzated form of الآن', '')")
        c.executemany('INSERT INTO form (form, entry_id) VALUES (?, ?)', [('شیر', 1), ('دسته', 2), ('الان', 3)])
        c.commit()
        c.close()

    def english(self):
        c = self.db('en.db', lookup.SCHEMA)
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (10, 'lion', 'noun', 'big cat')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (11, 'milk', 'noun', 'white liquid')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (12, 'handle', 'noun', 'part held')")
        rows = [(10, 0, 0, 'big cat', 'fa', 'شیر', 'شیر'), (10, 0, 0, 'big cat', 'it', 'leone', 'leone'), (11, 0, 0, 'white liquid', 'fa', 'شیر', 'شیر'), (11, 0, 0, 'white liquid', 'it', 'latte', 'latte'), (12, 0, 0, 'part held', 'it', 'manico', 'manico')]
        c.executemany('INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?, ?, ?, ?, ?, ?, ?)', rows)
        c.commit()
        c.close()

    def pack(self):
        c = self.db('fa-en.words.db', PACK)
        c.execute("INSERT INTO trans VALUES ('شیر', 'lion', 'lion', 15, 0, 0)")
        c.execute("INSERT INTO meaning VALUES ('شیر', 'lion', 1, 0, '', '', 'gloss')")
        c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES ('شیر', 'lion', ?, ?, 3)", [('شیر جنگل غرید', 0), ('آن شیر جنگل', 3)])
        c.commit()
        c.close()

    def own(self):
        c = self.db('fa.own.wiktionary.db', owndict.SCHEMA)
        c.execute("INSERT INTO entry (id, word, folded, pos, kind) VALUES (1, 'شیر', 'شیر', 'noun', 'word')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (1, 1, 0, 'جانوری درنده از تیره گربه\u200cسانان')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (2, 1, 1, 'دسته.')")
        c.commit()
        c.close()

    def by(self, ss, origin, line):
        return next((s for s in ss if s['origin'] == origin and s['line'] == line))

    def eq(self, s):
        return [(e['text'], e['trust'], sorted({p['kind'] for p in e['proof']})) for e in s['equivalents']]


@test("glosses: lexicon: the bilingual senses and the english tables")
def _(t):
    me = Compile(t)
    look = Look()
    ss = LX.senses('fa', 'en', 'شیر')
    look.eq(me.eq(me.by(ss, 'bilingual', 0)), [('lion', 3, ['bilingual', 'en-tables'])])
    look.eq(me.eq(me.by(ss, 'bilingual', 1)), [('faucet', 4, ['bilingual']), ('tap', 4, ['bilingual'])])
    look.eq(me.eq(me.by(ss, 'bilingual', 2)), [('milk', 3, ['bilingual', 'en-tables'])])
    look.said(t, "the bilingual senses and the english tables")


@test("glosses: lexicon: a source whose licence forbids derivatives gives the lexicon nothing")
def _(t):
    me = Compile(t)
    look = Look()
    me.own()
    c = me.db('fa.own.second.db', owndict.SCHEMA)
    c.execute("INSERT INTO entry (id, word, folded, pos, kind) VALUES (1, 'شیر', 'شیر', 'noun', 'word')")
    c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (1, 1, 0, 'دسته.')")
    c.commit()
    c.close()
    rec = [{'key': 'wiktionary', 'name': 'w', 'format': 'kaikki', 'derive': False}, {'key': 'second', 'name': 's', 'format': 'kaikki'}]
    with mock.patch.object(owndict, '_declared', lambda code: [dict(x) for x in rec] if code == 'fa' else []):
        ss = LX.senses('fa', 'en', 'شیر')
    own = [s for s in ss if s['origin'] == 'own']
    t.ok(own, "the free source's sense comes through")
    look.eq({s['entry'].split(':')[0] for s in own}, {'fa.second'})
    look.lacks('جانوری درنده از تیره گربه\u200cسانان', [s['definition'] for s in ss])
    look.said(t, "a source whose licence forbids derivatives gives the lexicon nothing")


@test("glosses: lexicon: a written entry fills an absence only")
def _(t):
    me = Compile(t)
    look = Look()
    import written
    wd = str(t.tmp)
    pass
    pass
    pass
    with open(os.path.join(wd, 'fa-en.written.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('head\tpos\tmeanings\ttag\tclass\tagreement\n')
        fh.write("دست کردن\tverb\tto put one's hand in ; to reach into\t\tb\tsame first\n")
        fh.write('شیر\tnoun\tbrave man\t\ta\tsame first\n')
    written.DIR, written.WRITTEN_ENTRIES = (wd, False)
    off = LX.sources_stamp('fa', 'en')
    look.eq([s for s in LX.senses('fa', 'en', 'دست کردن') if s['equivalents']], [])
    written.WRITTEN_ENTRIES = True
    t.ok(LX.sources_stamp('fa', 'en') != off, 'the written file joins the stamp when on')
    ss = LX.senses('fa', 'en', 'دست کردن')
    look.eq([(s['origin'], me.eq(s)) for s in ss], [('written', [("to put one's hand in", 8, ['written']), ('to reach into', 8, ['written'])])])
    t.ok('brave man' not in [e['text'] for s in LX.senses('fa', 'en', 'شیر') for e in s['equivalents']], 'a head a source gives English is never filled')
    written.WRITTEN_ENTRIES = False
    look.eq(LX.sources_stamp('fa', 'en'), off)
    look.said(t, "a written entry fills an absence only")


@test("glosses: lexicon: a written sense beside sourced ones behind its own switch")
def _(t):
    me = Compile(t)
    look = Look()
    import json
    import written
    me.own()
    wd = str(t.tmp)
    pass
    for k in ('DIR', 'WRITTEN_ENTRIES', 'BESIDE_SOURCES'):
        pass
    proof = {'ref': 'written:w-model:fa-b01', 'check': 'kept', 'checker': 'c-model'}
    cols = ('head', 'kind', 'parts', 'pos', 'form_of', 'meanings', 'when', 'own_sense', 'proof', 'tag', 'teach', 'example', 'rank', 'batch')
    rows = [('شیر', 'word', '', 'noun', '', 'brave man ; hero', 'of a person', '', json.dumps(proof), 'literary', 'brave man', json.dumps({'id': 'x:pair:1', 'text': 'او شیر است', 'trans': 'He is a hero'}), '3', 'fa-b01'), ('شیر', 'word', '', 'noun', '', 'big cat', '', 'fa.own.wiktionary:1:0', json.dumps(dict(proof, check='mended', ref='written:w-model:fa-b02')), '', 'big cat', '', '3', 'fa-b02')]
    with open(os.path.join(wd, 'fa-en.written.tsv'), 'w', encoding='utf-8') as fh:
        fh.write(''.join(('\t'.join(r) + '\n' for r in [cols] + rows)))
    written.DIR, written.WRITTEN_ENTRIES, written.BESIDE_SOURCES = (wd, False, False)
    strip = lambda x: [dict(s, id=0, head_id=0, equivalents=[dict(e, id=0, sense_id=0) for e in s['equivalents']]) for s in x]
    plain = LX.senses('fa', 'en', 'شیر')
    off = LX.sources_stamp('fa', 'en')
    written.WRITTEN_ENTRIES = True
    absent = LX.sources_stamp('fa', 'en')
    t.eq(strip(LX.senses('fa', 'en', 'شیر')), strip(plain), 'off: a head a source gives English is never filled')
    written.BESIDE_SOURCES = True
    on = LX.sources_stamp('fa', 'en')
    t.eq(len({off, absent, on}), 3, 'each setting its own stamp')
    look.has('fa-en.written.tsv', on)
    ss = LX.senses('fa', 'en', 'شیر')
    t.eq([s['origin'] for s in ss], [s['origin'] for s in plain] + ['written'] * 2, 'last, a sense each')
    w = ss[-2]
    look.eq((w['entry'], w['gov'], w['labels'], w['examples']), ('fa-en:fa-b01', 'of a person', 'literary', ['او شیر است']))
    look.eq(me.eq(w), [('brave man', 8, ['written']), ('hero', 8, ['written'])])
    look.eq(w['equivalents'][0]['proof'][0]['ref'], 'written:w-model:fa-b01 kept')
    look.eq(me.eq(ss[-1]), [('big cat', 8, ['written'])])
    look.eq(ss[-1]['equivalents'][0]['proof'][0]['ref'], 'written:w-model:fa-b02 mended:c-model')
    t.eq(me.eq(me.by(ss, 'own', 0)), me.eq(me.by(plain, 'own', 0)), 'the own sense it names is as it was: its rows are of an older build')
    t.eq(strip([s for s in ss if s['origin'] != 'written']), strip(plain), 'every sourced sense as it was')
    written.WRITTEN_ENTRIES = False
    look.eq(LX.sources_stamp('fa', 'en'), off)
    look.eq(strip(LX.senses('fa', 'en', 'شیر')), strip(plain))
    look.said(t, "a written sense beside sourced ones behind its own switch")


@test("glosses: lexicon: the table heads join the stamp only when on")
def _(t):
    me = Compile(t)
    look = Look()
    import tableheads
    from unittest import mock
    with mock.patch.object(tableheads, 'stamp', return_value=''):
        off = LX.sources_stamp('fa', 'en')
    look.lacks('tableheads', off)
    with mock.patch.object(tableheads, 'stamp', return_value='rules=1;fa=9:9'):
        look.has('tableheads=rules=1;fa=9:9', LX.sources_stamp('fa', 'en'))
    with mock.patch.object(tableheads, 'stamp', return_value=''):
        look.eq(LX.sources_stamp('fa', 'en'), off)
    look.said(t, "the table heads join the stamp only when on")


@test("glosses: lexicon: a learner of italian through the english senses")
def _(t):
    me = Compile(t)
    look = Look()
    ss = LX.senses('fa', 'it', 'شیر')
    look.eq(me.eq(me.by(ss, 'bilingual', 0)), [('leone', 3, ['bilingual', 'en-tables'])])
    look.eq(me.eq(me.by(ss, 'bilingual', 2)), [('latte', 3, ['bilingual', 'en-tables'])])
    t.eq(me.eq(me.by(ss, 'bilingual', 1)), [], 'no English table says faucet in Italian')
    look.said(t, "a learner of italian through the english senses")


@test("glosses: lexicon: human translations come first with their neighbours")
def _(t):
    me = Compile(t)
    look = Look()
    me.pack()
    ss = LX.senses('fa', 'en', 'شیر')
    lion = me.by(ss, 'bilingual', 0)
    look.eq(me.eq(lion), [('lion', 1, ['bilingual', 'en-tables', 'human'])])
    look.eq((lion['seen'], lion['share']), (15, 1.0))
    look.eq(lion['neighbours'], {'جنگل': 2, 'غرید': 1})
    look.said(t, "human translations come first with their neighbours")


@test("glosses: lexicon: a pack only meaning goes behind its senses dictionary meanings")
def _(t):
    me = Compile(t)
    look = Look()
    me.pack()
    c = sqlite3.connect(os.path.join(me.cor, 'fa-en.words.db'))
    c.execute("INSERT INTO trans VALUES ('شیر', 'spigot', 'spigot', 4, 0, 0)")
    c.execute("INSERT INTO meaning VALUES ('شیر', 'spigot', 1, 1, '', '', 'gloss')")
    c.commit()
    c.close()
    ss = LX.senses('fa', 'en', 'شیر')
    look.eq([e['text'] for e in me.by(ss, 'bilingual', 1)['equivalents']], ['faucet', 'tap', 'spigot'])
    look.eq(me.eq(me.by(ss, 'bilingual', 0))[0][0], 'lion')
    on = LX.sources_stamp('fa', 'en')
    try:
        LX.PACK_BEHIND = False
        look.ok(LX.sources_stamp('fa', 'en') != on)
    finally:
        LX.PACK_BEHIND = True
    look.said(t, "a pack only meaning goes behind its senses dictionary meanings")


@test("glosses: lexicon: the own dictionary senses by their definitions words")
def _(t):
    me = Compile(t)
    look = Look()
    me.own()
    ss = LX.senses('fa', 'en', 'شیر')
    own = [s for s in ss if s['origin'] == 'own']
    look.eq([s['definition'] for s in own], ['جانوری درنده از تیره گربه\u200cسانان', 'دسته.'])
    t.eq(me.eq(own[0]), [], 'a definition in sentences gives no equivalent')
    look.eq(me.eq(own[1]), [('handle', 5, ['definition'])])
    ss = LX.senses('fa', 'it', 'شیر')
    look.eq(me.eq([s for s in ss if s['origin'] == 'own' and s['definition'] == 'دسته.'][0]), [('manico', 5, ['definition'])])
    look.said(t, "the own dictionary senses by their definitions words")


@test("glosses: lexicon: an inflected verb in a definition is no meaning of a word that is no verb")
def _(t):
    me = Compile(t)
    c = sqlite3.connect(os.path.join(me.d, 'fa.db'))
    c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (70, 'چرخیدن', 'verb', 'to turn', '')")
    c.executemany("INSERT INTO form (form, entry_id) VALUES (?, 70)", [('چرخیدن',), ('چرخیده',)])
    c.commit()
    c.close()

    def own(pos, definition, word='واژ'):
        e = {'id': 'own:1', 'headword': word, 'pos': pos, 'kind': 'word', 'senses': [{'n': 0, 'definition': definition}]}
        with mock.patch.object(owndict, 'available', lambda c: True), mock.patch.object(owndict, 'entries', lambda *a, **k: [e]):
            LX.close_all() if hasattr(LX, 'close_all') else None
            return [x['text'] for s in LX._compile('fa', 'en', word).senses for x in s['eq'].values()]
    t.eq(own('adj', 'چرخیده.'), [], 'an adjective explained by a participle: the verb is another meaning')
    t.eq(own('verb', 'چرخیده.'), ['to turn'], 'a verb is explained by it')
    t.eq(own('adj', 'چرخیده.', 'برگشته'), ['to turn'], 'a participle explained by a participle: they end alike')
    t.eq(own('adj', 'چرخیدن.'), ['to turn'], 'the verb as its dictionary writes it is a word of the definition like any other')


@test("glosses: lexicon: a word the collection counted keeps its own dictionary and its written entry")
def _(t):
    me = Compile(t)
    import glosscorpus
    me.own()
    got = {'equivalents': [{'text': 'lion', 'count': 40, 'share': 0.6, 'earned': 1}]}
    with mock.patch.object(glosscorpus, 'details', return_value=got):
        ss = LX.senses('fa', 'en', 'شیر')
    t.eq([s['definition'] for s in ss if s['origin'] == 'own'][1:], ['دسته.'], 'looked up by the word, not by "lion"')


@test("glosses: lexicon: pivotrank is a switch off by default")
def _(t):
    me = Compile(t)
    look = Look()
    look.no(LX.PIVOTRANK)
    off = LX.sources_stamp('fa', 'it')
    try:
        LX.PIVOTRANK = True
        look.ok(LX.sources_stamp('fa', 'it') != off)
    finally:
        LX.PIVOTRANK = False
    look.said(t, "pivotrank is a switch off by default")


@test("glosses: lexicon: the line is read by glossline")
def _(t):
    me = Compile(t)
    look = Look()
    c = sqlite3.connect(os.path.join(me.d, 'fa.db'))
    c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (4, 'زندگی\u200cکردن', 'verb', ?, '\n\n')", ('used other than figuratively or idiomatically: see live, in.\nGod, seen as self-sufficient and existing by himself\nto rely on, trust, or expect',))
    c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (5, 'کاف', 'noun', 'name of the letter K, k', '')")
    c.executemany('INSERT INTO form (form, entry_id) VALUES (?, ?)', [('زندگی\u200cکردن', 4), ('کاف', 5)])
    c.commit()
    c.close()
    ss = [s for s in LX.senses('fa', 'en', 'زندگی\u200cکردن') if s['origin'] == 'bilingual']
    look.eq([s['definition'] for s in ss], ['God, seen as self-sufficient and existing by himself', 'to rely on, trust, or expect'])
    look.eq(me.eq(ss[0]), [])
    look.eq([e[0] for e in me.eq(ss[1])], ['to rely on', 'to trust', 'to expect'])
    look.eq([me.eq(s) for s in LX.senses('fa', 'en', 'کاف')], [[]])
    look.said(t, "the line is read by glossline")


@test("glosses: lexicon: a form of another word is no meaning")
def _(t):
    me = Compile(t)
    look = Look()
    look.eq([me.eq(s) for s in LX.senses('fa', 'en', 'الان')], [[]])
    look.said(t, "a form of another word is no meaning")


@test("glosses: lexicon: compiled again when a source changes")
def _(t):
    me = Compile(t)
    look = Look()
    look.eq(me.by(LX.senses('fa', 'en', 'شیر'), 'bilingual', 2)['definition'], 'milk')
    t.eq(LX.compile_words('fa', 'en', ['شیر']), 0, 'kept: nothing changed')
    time.sleep(0.01)
    me.bilingual(milk='milk, dairy')
    lookup._CONNS.map = {}
    look.eq(LX.compile_words('fa', 'en', ['شیر']), 1)
    look.eq(me.eq(me.by(LX.senses('fa', 'en', 'شیر'), 'bilingual', 2)), [('milk', 3, ['bilingual', 'en-tables']), ('dairy', 4, ['bilingual'])])
    look.said(t, "compiled again when a source changes")


@test("glosses: lexicon: the earning questions cross the frequency bands")
def _(t):
    me = Compile(t)
    look = Look()
    c = me.db('fa-en.words.db', PACK)
    rows = [('c%d' % k, 'a') for k in range(5) for _ in range(40)] + [('r%d' % k, 'a') for k in range(10)]
    c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES (?, ?, 'x y', 0, 1)", rows)
    c.commit()
    c.close()
    two = lambda code, gloss, key, **k: [{'equivalents': [{'text': 'a'}], 'definition': ''}, {'equivalents': [{'text': key + 'b'}], 'definition': ''}]
    with mock.patch.object(LX, 'senses', two):
        got = LX.earning_items('fa', 'en', 10)
        again = LX.earning_items('fa', 'en', 10)
    keys = [g['options'][1]['equivalent'][:-1] for g in got]
    look.eq(len(got), 10)
    look.eq(len(set(keys)), 10)
    look.ok(sum((k.startswith('r') for k in keys)) >= 3)
    look.eq(got, again)
    look.said(t, "the earning questions cross the frequency bands")


@test("glosses: lexicon: an english dictionary rebuilt under the process is read again")
def _(t):
    me = Compile(t)
    look = Look()
    look.eq(LX._en_rows('trust', 'it'), [])
    look.eq(LX.gender('it', 'fiducia'), None)
    c = sqlite3.connect(os.path.join(lookup.DICT_DIR, 'en.db'))
    c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (30, 'trust', 'noun', 'confidence')")
    c.execute("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded, tags) VALUES (30, 0, 0, 'confidence', 'it', 'fiducia', 'fiducia', 'feminine')")
    c.commit()
    c.close()
    os.utime(os.path.join(lookup.DICT_DIR, 'en.db'), ns=(1, 1))
    look.eq([r[3] for r in LX._en_rows('trust', 'it')], ['fiducia'])
    look.eq(LX.gender('it', 'fiducia'), 'f')
    look.said(t, "an english dictionary rebuilt under the process is read again")


@test("glosses: lexicon: a verb pivots through the verbs tables")
def _(t):
    me = Compile(t)
    look = Look()
    c = sqlite3.connect(os.path.join(lookup.DICT_DIR, 'en.db'))
    c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (20, 'trust', 'noun', 'confidence')")
    c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (21, 'trust', 'verb', 'to place confidence in')")
    c.executemany('INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?, ?, ?, ?, ?, ?, ?)', [(20, 0, 0, 'confidence', 'it', 'fiducia', 'fiducia'), (21, 0, 0, 'to place confidence in', 'it', 'fidarsi', 'fidarsi')])
    c.commit()
    c.close()
    LX._EN_CACHE.clear()
    look.eq(LX._pivot('to trust', 'it'), ['fidarsi'])
    look.eq(LX._pivot('trust', 'it'), ['fiducia'])
    look.said(t, "a verb pivots through the verbs tables")


@test("glosses: lexicon: the pair s sentences a rung below human translations")
def _(t):
    me = Compile(t)
    look = Look()
    import glosscorpus
    got = {'equivalents': [{'text': 'lion', 'count': 40, 'share': 0.6, 'earned': 1}, {'text': 'king of beasts', 'count': 9, 'share': 0.1, 'earned': 1}, {'text': 'roar', 'count': 3, 'share': 0.05, 'earned': 0}]}
    with mock.patch.object(glosscorpus, 'details', return_value=got), mock.patch.object(glosscorpus, 'path_for', return_value=os.path.join(me.d, 'fa-en.corpus.db')):
        look.has('corpus=', LX.sources_stamp('fa', 'en'))
        ss = LX.senses('fa', 'en', 'شیر')
    lion = [e for s in ss for e in s['equivalents'] if e['text'] == 'lion'][0]
    look.eq(lion['trust'], LX.TRUST['corpus'])
    look.has('corpus', {p['kind'] for p in lion['proof']})
    new = [s for s in ss if s['origin'] == 'corpus']
    look.eq([[e['text'] for e in s['equivalents']] for s in new], [['king of beasts']])
    look.lacks('roar', [e['text'] for s in ss for e in s['equivalents']])
    look.said(t, "the pair s sentences a rung below human translations")


@test("glosses: lexicon: an english headword s own translation rows")
def _(t):
    me = Compile(t)
    look = Look()
    c = sqlite3.connect(os.path.join(lookup.DICT_DIR, 'en.db'))
    c.executemany('INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)', [(50, 'house', 'noun', 'A structure built as a dwelling.\nA theatre.'), (51, 'dwelling', 'noun', 'a home'), (52, 'theatre', 'noun', 'a playhouse')])
    c.executemany('INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?, ?, ?, ?, ?, ?, ?)', [(50, -1, 0, 'human abode', 'it', 'casa', 'casa'), (50, 4, 1, 'theatre', 'it', 'teatro', 'teatro'), (51, 0, 0, 'a home', 'it', 'abitazione', 'abitazione')])
    c.commit()
    c.close()
    LX._EN_CACHE.clear()
    ss = LX.senses('en', 'it', 'house')
    eqs = {e['text']: e for s in ss for e in s['equivalents']}
    look.has('casa', eqs)
    look.has('teatro', eqs)
    theatre = [s for s in ss if 'teatro' in [e['text'] for e in s['equivalents']]][0]
    look.eq(theatre['definition'], 'A theatre.')
    look.ok(eqs['teatro']['trust'] < eqs['casa']['trust'])
    look.said(t, "an english headword s own translation rows")


@test("glosses: lexicon: the corpus equivalent by its lemma")
def _(t):
    me = Compile(t)
    look = Look()
    import glosscorpus
    c = sqlite3.connect(os.path.join(lookup.DICT_DIR, 'en.db'))
    c.executemany('INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)', [(40, 'pull', 'verb', 'to draw'), (41, 'pulled', 'adj', 'drawn'), (42, 'tug', 'verb', 'pull')])
    c.executemany('INSERT INTO form (form, entry_id) VALUES (?, ?)', [('pulled', 40), ('pulled', 41)])
    c.commit()
    c.close()
    c = sqlite3.connect(os.path.join(me.d, 'fa.db'))
    c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (5, 'کشید', 'verb', 'to tug', '')")
    c.execute("INSERT INTO form (form, entry_id) VALUES ('کشید', 5)")
    c.commit()
    c.close()
    got = {'equivalents': [{'text': 'pulled', 'count': 40, 'share': 0.6, 'earned': 1}, {'text': 'dragged', 'count': 9, 'share': 0.1, 'earned': 1}]}
    with mock.patch.object(glosscorpus, 'details', return_value=got):
        ss = LX.senses('fa', 'en', 'کشید')
    said = [e['text'] for s in ss for e in s['equivalents'] if 'corpus' in {p['kind'] for p in e['proof']}]
    look.has('pull', said)
    look.lacks('pulled', said)
    look.has('dragged', said)
    look.said(t, "the corpus equivalent by its lemma")


@test("glosses: lexicon: an english word s commonest entry first and a marked row its forms")
def _(t):
    me = Compile(t)
    look = Look()
    c = sqlite3.connect(os.path.join(lookup.DICT_DIR, 'en.db'))
    c.executemany('INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)', [(30, 'over', 'adj', 'Hopeless; irrecoverable.'), (31, 'over', 'prep', 'Above; across.'), (32, 'hopeless', 'adj', 'without hope'), (33, 'above', 'prep', 'higher than'), (34, 'your', 'det', 'belonging to you')])
    c.executemany('INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?, ?, ?, ?, ?, ?, ?)', [(30, 0, 0, 'finished', 'it', 'finito', 'finito'), (30, 1, 0, 'past', 'it', 'passato', 'passato'), (31, 0, 0, 'above', 'it', 'sopra', 'sopra'), (31, 1, 0, 'across', 'it', 'attraverso', 'attraverso'), (31, 2, 0, 'more than', 'it', 'oltre', 'oltre'), (31, 3, 0, 'on', 'it', 'su', 'su'), (32, 0, 0, 'without hope', 'it', 'disperato', 'disperato'), (33, 0, 0, 'higher than', 'it', 'sopra', 'sopra'), (34, 0, 0, 'belonging to you', 'it', 'tuo m tua f tuoi m pl tue', 'tuo m tua f tuoi m pl tue')])
    c.commit()
    c.close()
    LX._EN_CACHE.clear()
    look.eq(LX._pivot('your', 'it'), ['tuo', 'tua'])
    got = LX.senses('en', 'it', 'over')
    look.eq([e['text'] for e in got[0]['equivalents']][:1], ['sopra'])
    look.said(t, "an english word s commonest entry first and a marked row its forms")


@test("glosses: lexicon: the short items of a line")
def _(t):
    me = Compile(t)
    look = Look()
    look.eq(LX.short_items('hand (side; part, camp; direction)'), ['hand'])
    look.eq(LX.short_items('to grab, to grip; to take, to get'), ['to grab', 'to grip', 'to take'])
    look.eq(LX.short_items('e.g. seat, bench'), ['seat', 'bench'])
    look.eq(LX.short_items('plural of کتاب'), [])
    look.said(t, "the short items of a line")


# The lookup a person chose for a language (Settings, dict_lookup:<code>) decides what its own dictionary answers
#     a compile, so it is in that language's stamp.  Before (a0.8.7, 12-27) a changed choice kept the old words.


@test("glosses: lexicon: a changed choice compiles that language again and no other")
def _(t):
    look = Look()
    import prefs
    import resolve
    chose = {}
    with mock.patch.object(prefs, 'lookup_choice', lambda c: chose.get(c, '')), mock.patch.object(resolve, 'OWN_READER', None), mock.patch.dict(resolve._FORCED, clear=True):
        for code, other in (('fa', 'it'), ('it', 'fa'), ('tr', 'fa')):
            chose.clear()
            none, apart = (LX.sources_stamp(code, 'en'), LX.sources_stamp(other, 'en'))
            of = {}
            for v in ('established', 'new', 'both'):
                chose[code] = v
                of[v] = LX.sources_stamp(code, 'en')
                look.eq(LX.sources_stamp(other, 'en'), apart)
            look.ok(of['established'] != of['new'])
            t.eq(of['both'], none, 'both: a compile takes the default, as with none chosen')
            t.eq(none, of[resolve.default_lookup(code)], 'the default chosen by name: the same words')
    look.said(t, "a changed choice compiles that language again and no other")


# lib/langstamp.py: a word compiled before a language's data file was improved is compiled again.  Before
#     (a0.8.7, 12-26) the stamp read <code>.lookup.json alone: letters, grammar words, pointers could be improved and
#     the glossing kept the old words.


class TheLanguagesDataFiles:

    def __init__(self, t):
        self.t = t
        back(LX, corpus, lookup, owndict, wordpack)
        t.door()
        self.look = Look()
        import json
        import langstamp
        self.S = langstamp
        self.root = str(t.tmp)
        with open(os.path.join(ROOT, 'docs', 'language-data', 'kinds.json'), encoding='utf-8') as f:
            self.kinds = json.load(f)['kinds']
        for k in self.kinds:
            for pat in k['files']:
                os.makedirs(os.path.dirname(self.path(pat)), exist_ok=True)
        for name, rel in (('LANG_DIR', 'lib/lang'), ('DOCS_DIR', 'docs/lang'), ('LETTERS', 'lib/letters.json'), ('REGISTRY', 'lib/languages.json'), ('PERSONAL', 'config/languages.json')):
            patched(langstamp, name, os.path.join(self.root, rel))

    def path(self, pattern, code='xx'):
        """A file of a made-up language that the manifest's pattern names."""
        rel = re.sub('\\(\\?P<code>(?:[^()]|\\([^()]*\\))*\\)', code, pattern)
        rel = rel.replace('[a-z]{2,3}', 'en').replace('[a-z_]+', 'some').replace('.+', 'some')
        rel = re.sub('\\(\\?:([^|)]*)[^)]*\\)', '\\1', rel).replace('\\', '')
        self.look.ok(re.fullmatch(pattern, rel))
        return os.path.join(self.root, rel)

    def put(self, path, n, note='a note', code='xx'):
        """The made-up file in its own form, holding the word `n`, with a note."""
        import json
        if path.endswith('.md'):
            text = '%s\n\n## Never gloss\n\n```\nla %s\n```\n\n## Chunking\n' % (note, n)
        elif path.endswith('.json'):
            row = {'_why': note, 'words': [n]}
            text = json.dumps({'_comment': note, code: row} if os.path.basename(path) in ('letters.json', 'languages.json') else row)
        else:
            text = '# %s\n%s\tx\n' % (note, n)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def fresh(self, code='xx'):
        """The digest as a Parseh started now would have it."""
        self.S.begin()
        return self.S.digest(code)


@test("glosses: lexicon: every kind a word is compiled from moves it and no other does")
def _(t):
    me = TheLanguagesDataFiles(t)
    look = me.look
    import written
    for k in me.kinds:
        look.ok(isinstance(k.get('compiled'), list))
        look.ok(set(k['compiled']) <= set(k['files']))
        for pat in k['files']:
            p = me.path(pat)
            if k['key'] == 'written':
                with mock.patch.multiple(written, WRITTEN_ENTRIES=True, DIR=os.path.dirname(p)):
                    stamp = lambda: written.stamp_part('xx', 'en')
                    me.put(p, 'one')
                    one = stamp()
                    me.put(p, 'another')
                    (look.eq if pat not in k['compiled'] else look.ne)(one, stamp())
                continue
            me.put(p, 'one')
            one = me.fresh()
            me.put(p, 'two')
            if pat in k['compiled']:
                t.ok(one != me.fresh(), 'the compiled words stay old')
                me.put(p, 'two', note='another note')
                two = me.fresh()
                me.put(p, 'two')
                t.eq(two, me.fresh(), 'a note is no data')
            else:
                look.eq(one, me.fresh())
    look.said(t, "every kind a word is compiled from moves it and no other does")


@test("glosses: lexicon: only that languages words go old")
def _(t):
    me = TheLanguagesDataFiles(t)
    look = me.look
    for name in ('lib/letters.json', 'lib/lang/xx.chunk.json', 'lib/languages.json'):
        p = os.path.join(me.root, name)
        me.put(p, 'one')
        mine, other = (me.fresh(), me.S.digest('yy'))
        me.put(p, 'two')
        look.ok(mine != me.fresh())
        look.eq(other, me.S.digest('yy'))
    look.said(t, "only that languages words go old")


@test("glosses: lexicon: a varietys file counts for its language")
def _(t):
    me = TheLanguagesDataFiles(t)
    look = me.look
    one = me.fresh()
    me.put(os.path.join(me.root, 'lib/lang/xx.vv.lookup.json'), 'one')
    look.ok(one != me.fresh())
    look.eq(me.S.digest('xx'), me.S.digest('xx.vv'))
    look.said(t, "a varietys file counts for its language")


@test("glosses: lexicon: the stamp holds the texts language and the learners")
def _(t):
    me = TheLanguagesDataFiles(t)
    look = me.look
    for code in ('fa', 'it'):
        p = os.path.join(me.root, 'lib/lang/%s.lookup.json' % code)
        me.put(p, 'one', code=code)
        me.S.begin()
        one = LX.sources_stamp('fa', 'it')
        me.put(p, 'two', code=code)
        me.S.begin()
        look.ok(one != LX.sources_stamp('fa', 'it'))
    look.said(t, "the stamp holds the texts language and the learners")


@test("glosses: lexicon: a file edited while parseh runs is compiled again at the next start")
def _(t):
    me = TheLanguagesDataFiles(t)
    look = me.look
    p = os.path.join(me.root, 'lib/lang/xx.grammar.json')
    me.put(p, 'one')
    asked = me.fresh()
    me.put(p, 'another')
    look.eq(asked, me.S.digest('xx'))
    look.ok(asked != me.fresh())
    me.put(p, 'one')
    me.S.begin()
    me.put(p, 'another')
    meanwhile = me.S.digest('xx')
    look.lacks(meanwhile, (asked, me.fresh()))
    look.said(t, "a file edited while parseh runs is compiled again at the next start")


# A0.8.7, the coordinator's credit ruling: what a glossing record keeps of a bilingual sense names WHICH
#     dictionary it came from ("dict": the file's code, dict/<code>.db), and glosslexicon.dict_credit(code) gives that
#     dictionary's credit in owndict.credit's shape, read from the file's own meta, so a book that quotes it says whose.


@test("glosses: lexicon: the kept sense names its dictionary")
def _(t):
    look = Look()
    Compile(t)
    import glossing, glossjob
    g = glossing.read_sentence('fa', 'en', 'شیر الان', levels=['dictionary'])
    bi = [w for w in g['words'] if (w.get('sense') or {}).get('source') == 'bilingual']
    look.ok(bi)
    for w in bi:
        look.eq(w['sense'].get('dict'), 'fa')
        look.eq(glossjob.slim_word(w)['sense'].get('dict'), 'fa')
    look.said(t, "the kept sense names its dictionary")


@test("glosses: lexicon: the credit is the file s own")
def _(t):
    look = Look()
    from unittest import mock
    import lookup
    with tempfile.TemporaryDirectory() as td:
        c = sqlite3.connect(os.path.join(td, 'fa.db'))
        c.execute('CREATE TABLE meta (key TEXT, value TEXT)')
        c.executemany('INSERT INTO meta VALUES (?, ?)', [('source', 'Wiktionary, extracted by kaikki.org (wiktextract)'), ('licence', 'CC BY-SA 4.0'), ('url', 'https://kaikki.org/dictionary/Persian/kaikki.org-dictionary-Persian.jsonl'), ('built', '2026-12-07')])
        c.commit()
        c.close()
        with mock.patch.object(lookup, 'DICT_DIR', td):
            look.eq(LX.dict_credit('fa'), {'key': 'fa', 'name': 'Wiktionary, extracted by kaikki.org (wiktextract)', 'home': 'https://kaikki.org/dictionary/Persian/', 'licence': 'CC BY-SA 4.0'})
            look.eq(LX.dict_credit('tr'), None)
            look.eq(LX.dict_credit(''), None)
        c = sqlite3.connect(os.path.join(td, 'fa.db'))
        c.execute("INSERT INTO meta VALUES ('home', 'https://example.org/fa')")
        c.commit()
        c.close()
        with mock.patch.object(lookup, 'DICT_DIR', td):
            look.eq(LX.dict_credit('fa')['home'], 'https://example.org/fa')
        c = sqlite3.connect(os.path.join(td, 'fa.db'))
        c.execute("DELETE FROM meta WHERE key IN ('home', 'source')")
        c.execute("INSERT INTO meta VALUES ('source', 'Somebody else')")
        c.commit()
        c.close()
        with mock.patch.object(lookup, 'DICT_DIR', td):
            look.lacks('home', LX.dict_credit('fa'))
    look.said(t, "the credit is the file s own")


@test("glosses: lexicon: no language's dictionary links its data file")
def _(t):
    look = Look()
    import lookup
    import getdict
    import languages
    lookup.DICT_DIR = str(t.tmp)
    for code in languages.LANGS:
        c = sqlite3.connect(str(t.tmp / (code + '.db')))
        c.execute('CREATE TABLE meta (key TEXT, value TEXT)')
        c.executemany('INSERT INTO meta VALUES (?, ?)', [('source', 'Wiktionary, extracted by kaikki.org (wiktextract)'), ('url', getdict.url_for(languages.get(code)))])
        c.commit()
        c.close()
        home = LX.dict_credit(code)['home']
        look.ok(home.startswith('https://'))
        look.no(re.search('\\.(jsonl|json|gz|bz2|xz|zip|db|xml)$', home))
    look.said(t, "no language's dictionary links its data file")


# lexicon/ is the install's own store (personal, like dict/): a launcher that runs Parseh from a copy points it
#     with ONE variable, PARSEH_LEXICON_DIR, and every file of the store follows it (the lexicon, the translations',
#     the scores', the writer's, the corpus counts): nothing is written under the checkout.


@test("glosses: lexicon: without it the install folder")
def _(t):
    look = Look()
    import sandbox
    look.eq(os.environ.get('PARSEH_LEXICON_DIR') is None and os.path.realpath(LX.LEXICON_DIR), os.environ.get('PARSEH_LEXICON_DIR') is None and os.path.realpath(str(sandbox.place('lexicon'))))
    look.said(t, "without it the install folder")
