# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LANGUAGES A PERSON ADDS LIVE IN config/, BESIDE PARSEH'S OWN.

lib/languages.json ships with Parseh and an update replaces it, so a row
lib/newlang.py spliced into it was a language the next update took away.
The registry now has two halves: Parseh's own table, and
config/languages.json for the languages added on one machine, read after it
(lib/languages.py, read_rows).  What is held here:

- the second half is read, marked as the person's, and loses to Parseh's own
  row for a code both hold; a folder somebody already has leaves it out; a
  store or a row that cannot be read stops nothing else;
- `_shipped` in lib/languages.json names every row that is Parseh's, and a
  row it does not name is moved to config/ -- once, the shipped rows coming
  out byte for byte, never in a git checkout unless asked, never over a
  store that could not be read, and never when the two copies differ;
- newlang.py writes a new language to config/ (its .tex and .md still to
  lib/lang/ and docs/lang/), with Anki ids from the personal part of the
  grid; --shipped writes Parseh's own table and its `_shipped` instead;
- the book preamble's Lua reads both halves by the same rule, and both halves
  are in both of build.sh's keys.

NOTHING HERE WRITES config/, lib/ OR docs/ OF THE CHECKOUT.  Every test works
on a temporary tree -- lib/languages.json copied into it, config/ beside it --
and newlang.py's paths are pointed there for as long as a test runs.
"""
from unittest import mock
import contextlib
import io
import json
import os
import re
import shutil
import tempfile

import door
from fn import test
import languages
import newlang
import sandbox
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
HERE = str(door.ROOT / 'tests')


ROOT = str(door.ROOT)


LIB = os.path.join(ROOT, "lib")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


SHIPPED_TEXT = read(os.path.join(LIB, "languages.json"))


SHIPPED = json.loads(SHIPPED_TEXT)


CODES = [c for c, d in SHIPPED.items() if not c.startswith("_") and isinstance(d, dict)]


def korean(code="ko", folder="korean", name="Korean", slot=1234):
    """A whole row for a language nobody ships, shaped as newlang writes one:
    Italian's row with its names, folder, script and ids changed."""
    row = json.loads(json.dumps(SHIPPED["it"]))
    row.update(name=name, native="한국어", folder=folder, tag=folder, iso3="kor",
               script="other", chars="\\uAC00-\\uD7AF")
    row["anki"] = {"field": name,
                   "vocab_model": newlang.ANKI_BASE + newlang.ANKI_STEP * slot + 1,
                   "opposites_model": newlang.ANKI_BASE + newlang.ANKI_STEP * slot + 2,
                   "vocab_name": "Frank " + name, "opposites_name": "Frank %s Opposites" % name}
    return row


# A temporary install: lib/languages.json as the checkout has it, and a
#     config/ beside it that starts empty.


class Tree:

    def __init__(self, t):
        back(languages, newlang, sandbox)
        t.door()
        self._td = tempfile.TemporaryDirectory(prefix='parseh-langstore-')
        self.tmp = self._td.name
        self.shipped = os.path.join(self.tmp, 'lib', 'languages.json')
        self.personal = os.path.join(self.tmp, 'config', 'languages.json')
        write(self.shipped, SHIPPED_TEXT)

    def load(self):
        return languages._load(self.shipped, self.personal)

    def with_extra(self, *rows):
        """lib/languages.json with rows added the way an older newlang.py
        added them: spliced before the closing brace."""
        text = SHIPPED_TEXT
        for code, row in rows:
            text = newlang.insert_entry(text, code, row)
        write(self.shipped, text)
        return text


@test("languages: store: every row of the table is named")
def _(t):
    t.eq(SHIPPED.get('_shipped'), CODES, "lib/languages.json's _shipped must name every row it holds, in order -- a language added to Parseh itself goes into both (newlang.py --shipped does)")


@test("languages: store: the store is found beside lib")
def _(t):
    look = Look()
    look.eq(os.path.realpath(languages.PERSONAL), os.path.realpath(sandbox.place('config/languages.json')))
    look.eq(newlang.PERSONAL, languages.PERSONAL)
    look.ok(languages.STORE_FORMAT.startswith('parseh-languages/'))
    look.said(t, "the store is found beside lib")


class Reading(Tree):

    def unnamed(self, row):
        for p in row['passes']:
            del p['name']
        return row


@test("languages: store: a person row is read after and marked")
def _(t):
    me = Reading(t)
    look = Look()
    languages.write_store({'ko': korean()}, me.personal)
    langs, problems = me.load()
    look.eq(problems, [])
    look.eq(list(langs), CODES + ['ko'])
    look.ok(langs['ko'].mine)
    look.no(any((langs[c].mine for c in CODES)))
    look.ok(langs['ko'].has_script('한국어'))
    doc = json.loads(read(me.personal))
    look.eq(doc['_format'], languages.STORE_FORMAT)
    look.eq(list(doc), ['_comment', '_format', 'ko'])
    look.said(t, "a person row is read after and marked")


@test("languages: store: parseh own row wins a code both hold")
def _(t):
    me = Reading(t)
    look = Look()
    languages.write_store({'it': korean('it', folder='notitalian', name='Not Italian')}, me.personal)
    langs, problems = me.load()
    look.eq(langs['it'].name, 'Italian')
    look.no(langs['it'].mine)
    look.eq([c for c, _ in problems], ['it'])
    look.has("Parseh itself now carries 'it' (Italian)", problems[0][1])
    look.said(t, "parseh own row wins a code both hold")


@test("languages: store: a folder already taken leaves the row out")
def _(t):
    me = Reading(t)
    look = Look()
    languages.write_store({'ko': korean(), 'kq': korean('kq', folder='italian')}, me.personal)
    langs, problems = me.load()
    look.has('ko', langs)
    look.lacks('kq', langs)
    look.eq(problems, [('kq', "its folder 'italian' is it's already, and one folder cannot hold two languages")])
    look.said(t, "a folder already taken leaves the row out")


@test("languages: store: a store that is not json stops nothing")
def _(t):
    me = Reading(t)
    look = Look()
    write(me.personal, '{not json')
    langs, problems = me.load()
    look.eq(list(langs), CODES)
    look.eq(problems[0][0], '')
    look.has('config/languages.json cannot be read', problems[0][1])
    look.said(t, "a store that is not json stops nothing")


@test("languages: store: a row that cannot be read stops nothing")
def _(t):
    me = Reading(t)
    look = Look()
    languages.write_store({'kx': {'folder': 'broken'}, 'ko': korean()}, me.personal)
    langs, problems = me.load()
    look.has('ko', langs)
    look.lacks('kx', langs)
    look.eq([c for c, _ in problems], ['kx'])
    look.has('cannot be read (KeyError', problems[0][1])
    look.said(t, "a row that cannot be read stops nothing")


@test("languages: store: a row of lib that parseh does not ship is the person s")
def _(t):
    me = Reading(t)
    look = Look()
    me.with_extra(('ko', korean()))
    langs, problems = me.load()
    look.ok(langs['ko'].mine)
    look.eq(problems, [])
    look.said(t, "a row of lib that parseh does not ship is the person s")


@test("languages: store: a person row from before names is named and not dropped")
def _(t):
    me = Reading(t)
    look = Look()
    row = me.unnamed(korean())
    languages.write_store({'ko': row}, me.personal)
    langs, problems = me.load()
    look.eq(problems, [])
    look.eq([(p['key'], p['name']) for p in langs['ko'].passes], [('vocal', 'Sentence'), ('chunks', 'Chunks')])
    look.eq(languages.read_store(me.personal)['ko'], row)
    look.said(t, "a person row from before names is named and not dropped")


@test("languages: store: a person row with a bad name is left out and says why")
def _(t):
    me = Reading(t)
    look = Look()
    for bad, why in (('x' * 13, "pass 'vocal' is named 'xxxxxxxxxxxxx', which is 13 characters"), ('  ', 'pass \'vocal\' has no "name"')):
        row = korean()
        row['passes'][0]['name'] = bad
        languages.write_store({'ko': row}, me.personal)
        langs, problems = me.load()
        look.lacks('ko', langs)
        look.eq([c for c, _ in problems], ['ko'])
        look.has('Korean (ko): ' + why, problems[0][1])
        look.eq(list(langs), CODES)
    look.said(t, "a person row with a bad name is left out and says why")


@test("languages: store: a person row naming some passes and not others is left out")
def _(t):
    me = Reading(t)
    look = Look()
    row = korean()
    del row['passes'][1]['name']
    languages.write_store({'ko': row}, me.personal)
    langs, problems = me.load()
    look.lacks('ko', langs)
    look.has('pass \'chunks\' has no "name"', problems[0][1])
    look.said(t, "a person row naming some passes and not others is left out")


@test("languages: store: a row of parseh s own without a name is refused at import")
def _(t):
    me = Reading(t)
    look = Look()
    raw = json.loads(SHIPPED_TEXT)
    del raw['it']['passes'][0]['name']
    write(me.shipped, json.dumps(raw, ensure_ascii=False, indent=2))
    cm = look.refused(ValueError, me.load)
    look.has('Italian (it): pass \'vocal\' has no "name"', str(cm))
    look.said(t, "a row of parseh s own without a name is refused at import")


@test("languages: store: a table from before shipped is all parseh s")
def _(t):
    me = Reading(t)
    look = Look()
    text = re.sub('\\n  "_shipped": \\[[^\\]]*\\],', '', SHIPPED_TEXT)
    look.lacks('"_shipped":', text)
    text = newlang.insert_entry(text, 'ko', korean())
    write(me.shipped, text)
    langs, _ = me.load()
    look.no(langs['ko'].mine)
    look.eq(languages.migrate(me.shipped, me.personal), [])
    look.eq(read(me.shipped), text)
    look.no(os.path.exists(me.personal))
    look.said(t, "a table from before shipped is all parseh s")


@test("languages: store: a hand added row moves once")
def _(t):
    me = Tree(t)
    look = Look()
    me.with_extra(('ko', korean()))
    said = languages.migrate(me.shipped, me.personal)
    look.eq(len(said), 1)
    look.ok(said[0].startswith('languages: ko (Korean) moved from lib/languages.json to config/languages.json'))
    look.eq(read(me.shipped), SHIPPED_TEXT)
    look.eq(languages.read_store(me.personal), {'ko': korean()})
    langs, problems = me.load()
    look.ok(langs['ko'].mine)
    look.eq(problems, [])
    before = (os.stat(me.shipped).st_mtime_ns, os.stat(me.personal).st_mtime_ns)
    look.eq(languages.migrate(me.shipped, me.personal), [])
    look.eq(before, (os.stat(me.shipped).st_mtime_ns, os.stat(me.personal).st_mtime_ns))
    look.said(t, "a hand added row moves once")


@test("languages: store: two rows and one in the middle")
def _(t):
    me = Tree(t)
    look = Look()
    text = newlang.insert_entry(SHIPPED_TEXT, 'kz', korean('kz', folder='kz'))
    ar_end = [end for key, _, end in languages._members(text) if key == 'ar'][0]
    row = json.dumps(korean(), indent=2, ensure_ascii=False).replace('\n', '\n  ')
    text = text[:ar_end] + ',\n  "ko": ' + row + text[ar_end:]
    write(me.shipped, text)
    look.eq(list(json.loads(text))[:6], ['_comment', '_shipped', 'fa', 'ar', 'ko', 'it'])
    said = languages.migrate(me.shipped, me.personal)
    look.eq(len(said), 2)
    look.eq(read(me.shipped), SHIPPED_TEXT)
    look.eq(list(languages.read_store(me.personal)), ['ko', 'kz'])
    look.said(t, "two rows and one in the middle")


@test("languages: store: a row config already holds is only taken out")
def _(t):
    me = Tree(t)
    look = Look()
    languages.write_store({'ko': korean()}, me.personal)
    store = read(me.personal)
    me.with_extra(('ko', korean()))
    look.eq(len(languages.migrate(me.shipped, me.personal)), 1)
    look.eq(read(me.shipped), SHIPPED_TEXT)
    look.eq(read(me.personal), store)
    look.said(t, "a row config already holds is only taken out")


@test("languages: store: two rows that differ are both left")
def _(t):
    me = Tree(t)
    look = Look()
    languages.write_store({'ko': korean(name='Korean (mine)')}, me.personal)
    store = read(me.personal)
    text = me.with_extra(('ko', korean()))
    said = languages.migrate(me.shipped, me.personal)
    look.eq(len(said), 1)
    look.ok(said[0].startswith('!! languages: ko (Korean) is in lib/languages.json and in config/languages.json'))
    look.eq(read(me.shipped), text)
    look.eq(read(me.personal), store)
    langs, problems = me.load()
    look.eq(langs['ko'].name, 'Korean')
    look.eq([c for c, _ in problems], ['ko'])
    look.said(t, "two rows that differ are both left")


@test("languages: store: not in a git checkout unless asked")
def _(t):
    me = Tree(t)
    look = Look()
    os.makedirs(os.path.join(me.tmp, '.git'), exist_ok=True)
    text = me.with_extra(('ko', korean()))
    look.eq(languages.migrate(me.shipped, me.personal), [])
    look.eq(read(me.shipped), text)
    look.no(os.path.exists(me.personal))
    look.eq(len(languages.migrate(me.shipped, me.personal, force=True)), 1)
    look.eq(read(me.shipped), SHIPPED_TEXT)
    look.said(t, "not in a git checkout unless asked")


@test("languages: store: a store that cannot be read is never written over")
def _(t):
    me = Tree(t)
    look = Look()
    write(me.personal, '{half a file')
    text = me.with_extra(('ko', korean()))
    said = languages.migrate(me.shipped, me.personal)
    look.eq(len(said), 1)
    look.ok(said[0].startswith('!! languages:'))
    look.has('config/languages.json cannot be read', said[0])
    look.eq(read(me.personal), '{half a file')
    look.eq(read(me.shipped), text)
    look.said(t, "a store that cannot be read is never written over")


@test("languages: store: nothing to move writes nothing")
def _(t):
    me = Tree(t)
    look = Look()
    look.eq(languages.migrate(me.shipped, me.personal), [])
    look.no(os.path.exists(me.personal))
    look.eq(read(me.shipped), SHIPPED_TEXT)
    look.said(t, "nothing to move writes nothing")


# newlang.py, pointed at the temporary tree.


class Adding(Tree):

    def __init__(self, t):
        super().__init__(t)
        self.look = Look()
        # what this computer has is asked of nothing: no JavaScript engine, no TeX, these typefaces
        newlang.js_regex = lambda chars: (True, 'read', 'no JS engine here, so read but not compiled')
        newlang._FAMILIES, newlang._BABEL_DIR = {'noto sans', 'noto sans cjk kr'}, [None]
        lang_tex = os.path.join(self.tmp, 'lib', 'lang')
        lang_docs = os.path.join(self.tmp, 'docs', 'lang')
        shutil.copytree(os.path.join(LIB, 'lang'), lang_tex)
        shutil.copytree(os.path.join(ROOT, 'docs', 'lang'), lang_docs)
        self.patches = [mock.patch.object(newlang, name, value) for name, value in (('REGISTRY', self.shipped), ('PERSONAL', self.personal), ('LANG_TEX', lang_tex), ('LANG_DOCS', lang_docs), ('ROOT', self.tmp), ('STUDIO', os.path.join(self.tmp, 'markdown')))]
        for p in self.patches:
            p.start()
    KO = ['ko', '--name', 'Korean', '--native', '한국어', '--script', 'other', '--chars', '\\uAC00-\\uD7AF', '--iso3', 'kor']

    def run_newlang(self, *argv):
        out, err = (io.StringIO(), io.StringIO())
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = newlang.main(list(argv))
            except SystemExit as e:
                rc = e.code
        return (rc, out.getvalue(), err.getvalue())

    def dry_row(self, *argv):
        """The row `newlang.py <argv> --dry-run` would add, as data."""
        rc, out, err = self.run_newlang(*list(argv) + ['--dry-run'])
        self.look.eq(rc, 0)
        text = out[out.index('\n{') + 1:out.index('\n--dry-run')]
        return list(json.loads(text).values())[0]


@test("languages: store: a new language goes to config")
def _(t):
    me = Adding(t)
    look = me.look
    rc, out, err = me.run_newlang(*me.KO)
    look.eq(rc, 0)
    look.has('config/languages.json entry added', out)
    look.eq(read(me.shipped), SHIPPED_TEXT)
    row = languages.read_store(me.personal)['ko']
    look.eq((row['name'], row['folder'], row['iso3']), ('Korean', 'korean', 'kor'))
    slot = (row['anki']['vocab_model'] - newlang.ANKI_BASE) // newlang.ANKI_STEP
    look.ok(slot >= newlang.PERSONAL_SLOT)
    look.eq(row['anki']['opposites_model'], row['anki']['vocab_model'] + 1)
    for rel in ('lib/lang/ko.tex', 'docs/lang/ko.md', 'books/korean/.gitkeep', 'youtube/videos/korean/.gitkeep', 'markdown/library/korean/.gitkeep'):
        look.ok(os.path.isfile(os.path.join(me.tmp, rel)))
    langs, problems = me.load()
    look.ok(langs['ko'].mine)
    look.eq(problems, [])
    rc, out, err = me.run_newlang(*me.KO)
    look.eq(rc, 2)
    look.has("'ko' is already Korean (added on this machine, in config/languages.json)", err)
    look.said(t, "a new language goes to config")


@test("languages: store: check says whose")
def _(t):
    me = Adding(t)
    look = me.look
    look.eq(me.run_newlang(*me.KO)[0], 0)
    rc, out, _ = me.run_newlang('--check')
    look.has('  ko  Korean (korean)  -- added on this machine', out)
    look.has('ok       lib/lang/ko.tex', out)
    look.eq(rc, 0)
    rc, out, _ = me.run_newlang()
    look.has('added on this machine', out)
    look.said(t, "check says whose")


@test("languages: store: a new language carries names")
def _(t):
    me = Adding(t)
    look = me.look
    rc, out, err = me.run_newlang(*me.KO)
    look.eq(rc, 0)
    row = languages.read_store(me.personal)['ko']
    look.eq([(p['key'], p['name'], p['label'], p['title']) for p in row['passes']], [('vocal', 'Sentence', '1', 'the sentence, to read on its own'), ('chunks', 'Chunks', '2', newlang.CHUNKS_TITLE)])
    langs, problems = me.load()
    look.eq(problems, [])
    look.eq([p['name'] for p in langs['ko'].passes], ['Sentence', 'Chunks'])
    look.has('Sentence (the sentence, to read on its own); Chunks (', out)
    look.has('a person renames a level on their own pages', out)
    look.said(t, "a new language carries names")


@test("languages: store: the names follow what the language has")
def _(t):
    me = Adding(t)
    look = me.look
    shape = lambda row: [(p['key'], p['name']) for p in row['passes']]
    urdu = me.dry_row('ur', '--name', 'Urdish', '--native', 'Urdish', '--script', 'arabic', '--alt-font', 'Noto Nastaliq Urdu', '--alt-key', 'nastaliq')
    look.eq(shape(urdu), [('vocal', 'With vowels'), ('chunks', 'Chunks'), ('bare', 'Plain'), ('alt', 'Nastaliq')])
    look.eq(urdu['passes'][2]['title'], 'the sentence as Urdish is ordinarily printed, with no marks')
    look.eq(urdu['passes'][3]['kind'], 'font')
    plain = me.dry_row('uq', '--name', 'Urdq', '--native', 'Urdq', '--script', 'arabic', '--alt-font', 'Noto Nastaliq Urdu')
    look.eq(shape(plain)[-1], ('alt', 'Other font'))
    marks = me.dry_row('hb', '--name', 'Hebrewish', '--native', 'Hebrewish', '--script', 'other', '--chars', '\\u05D0-\\u05EA', '--strip', '\\u05B0-\\u05C7')
    look.eq(shape(marks), [('vocal', 'With marks'), ('chunks', 'Chunks'), ('bare', 'Plain')])
    zhish = me.dry_row('qx', '--name', 'Testish', '--native', 'Testish', '--script', 'cjk', '--words', '--vertical', '--translit-label', 'pinyin')
    look.eq(shape(zhish), [('vocal', 'Pinyin'), ('aloud', 'Pinyin only'), ('chunks', 'Chunks'), ('bare', 'Plain'), ('alt', 'Vertical')])
    look.eq([p['title'] for p in zhish['passes']], ['with pinyin over each word', 'the reading alone, in pinyin', newlang.CHUNKS_TITLE, 'plain, as Testish is written', newlang.VERTICAL_TITLE])
    long = me.dry_row('ql', '--name', 'Longish', '--native', 'Longish', '--script', 'cjk', '--words')
    look.eq(shape(long)[:2], [('vocal', 'Reading'), ('aloud', 'Reading only')])
    kana = me.dry_row('qk', '--name', 'Kanaish', '--native', 'Kanaish', '--script', 'cjk', '--reading', '--reading-label', 'kana')
    look.eq(shape(kana)[0], ('vocal', 'Kana'))
    look.eq(kana['passes'][0]['title'], 'with kana over each chunk')
    look.eq([p['label'] for p in zhish['passes']], ['1', '2', '3', '4', '5'])
    look.eq([p['label'] for p in urdu['passes']], ['1', '2', '3', '4'])
    look.said(t, "the names follow what the language has")


@test("languages: store: every row it writes is a row the registry accepts")
def _(t):
    me = Adding(t)
    look = me.look
    for argv in (['qa', '--name', 'Aaa', '--native', 'Aaa'], ['qb', '--name', 'Bbb', '--native', 'Bbb', '--script', 'arabic'], ['qc', '--name', 'Ccc', '--native', 'Ccc', '--script', 'cjk', '--words', '--vertical'], ['qd', '--name', 'Ddd', '--native', 'Ddd', '--script', 'devanagari']):
        row = me.dry_row(*argv)
        look.eq(languages.level_name_problems(row['passes']), [])
        languages.Lang(argv[0], row)
    look.said(t, "every row it writes is a row the registry accepts")


@test("languages: store: check refuses a row of parseh s own without a name")
def _(t):
    me = Adding(t)
    look = me.look
    raw = json.loads(SHIPPED_TEXT)
    del raw['it']['passes'][1]['name']
    write(me.shipped, json.dumps(raw, ensure_ascii=False, indent=2))
    rc, out, _ = me.run_newlang('--check')
    look.eq(rc, 1)
    look.has('MISSING  lib/languages.json: Italian (it): pass \'chunks\' has no "name"', out)
    look.has('what is missing', out)
    look.said(t, "check refuses a row of parseh s own without a name")


@test("languages: store: check refuses a bad name and notes a row from before names")
def _(t):
    me = Adding(t)
    look = me.look
    look.eq(me.run_newlang(*me.KO)[0], 0)
    stored = languages.read_store(me.personal)
    for p in stored['ko']['passes']:
        del p['name']
    languages.write_store(stored, me.personal)
    rc, out, _ = me.run_newlang('--check')
    look.eq(rc, 0)
    look.ok(re.search("note +its passes have no names \\(the row was written before they had any\\): Parseh reads them as 'Sentence', 'Chunks'", out))
    stored['ko']['passes'][0]['name'] = 'y' * 20
    stored['ko']['passes'][1]['name'] = 'Chunks'
    languages.write_store(stored, me.personal)
    rc, out, _ = me.run_newlang('--check')
    look.eq(rc, 1)
    look.ok(re.search("MISSING +level names: pass 'vocal' is named 'y{20}', which is 20 characters", out))
    look.ok(re.search('MISSING +every page goes without this language: .*Korean \\(ko\\)', out))
    stored['ko']['passes'][0]['name'] = 'Sentence'
    languages.write_store(stored, me.personal)
    rc, out, _ = me.run_newlang('--check')
    look.eq(rc, 0)
    look.has('ok       level names Sentence / Chunks', out)
    look.said(t, "check refuses a bad name and notes a row from before names")


@test("languages: store: check reports what was left out")
def _(t):
    me = Adding(t)
    look = me.look
    languages.write_store({'it': korean('it', folder='notitalian'), 'kq': korean('kq', folder='italian', slot=1300), 'ky': korean('ky', folder='kyish', slot=12)}, me.personal)
    rc, out, _ = me.run_newlang('--check')
    look.eq(rc, 1)
    look.ok(re.search("note +it: Parseh itself now carries 'it' \\(Italian\\)", out))
    look.ok(re.search("MISSING +kq: its folder 'italian' is it's already", out))
    look.ok(re.search("note +its Anki ids are slot 12 of the part of the grid Parseh's own languages are given", out))
    look.said(t, "check reports what was left out")


@test("languages: store: shipped goes into parseh own table")
def _(t):
    me = Adding(t)
    look = me.look
    rc, out, err = me.run_newlang(*me.KO + ['--shipped'])
    look.eq(rc, 0)
    look.no(os.path.exists(me.personal))
    text = read(me.shipped)
    raw = json.loads(text)
    look.eq(raw['_shipped'], CODES + ['ko'])
    look.eq(list(raw)[-1], 'ko')
    look.eq(text.replace(json.dumps(CODES + ['ko'], ensure_ascii=False), json.dumps(CODES, ensure_ascii=False))[:len(SHIPPED_TEXT) - 3], SHIPPED_TEXT[:-3])
    slot = (raw['ko']['anki']['vocab_model'] - newlang.ANKI_BASE) // newlang.ANKI_STEP
    look.ok(slot < newlang.PERSONAL_SLOT)
    langs, _ = me.load()
    look.no(langs['ko'].mine)
    look.eq(languages.migrate(me.shipped, me.personal), [])
    look.said(t, "shipped goes into parseh own table")


@test("languages: store: migrate on request")
def _(t):
    me = Adding(t)
    look = me.look
    me.with_extra(('ko', korean()))
    os.makedirs(os.path.join(me.tmp, '.git'), exist_ok=True)
    rc, out, _ = me.run_newlang('--migrate')
    look.eq(rc, 0)
    look.has('ko (Korean) moved', out)
    look.eq(read(me.shipped), SHIPPED_TEXT)
    rc, out, _ = me.run_newlang('--migrate')
    look.has('nothing to move', out)
    look.said(t, "migrate on request")


@test("languages: store: a personal pair is drawn free")
def _(t):
    me = Adding(t)
    look = me.look
    reg = dict(SHIPPED)
    reg['ko'] = korean(slot=newlang.PERSONAL_SLOT + 5)
    draws = iter([5, 5, 7])
    with mock.patch.object(newlang, '_pick', lambda n: next(draws)):
        vocab, opp, slot = newlang.next_anki_pair(reg, personal=True)
    look.eq(slot, newlang.PERSONAL_SLOT + 7)
    look.eq((vocab, opp), (newlang.ANKI_BASE + newlang.ANKI_STEP * slot + 1, newlang.ANKI_BASE + newlang.ANKI_STEP * slot + 2))
    look.eq(newlang.next_anki_pair(reg)[2], 13)
    look.said(t, "a personal pair is drawn free")


@test("languages: store: both halves are in both build keys")
def _(t):
    look = Look()
    sh = read(os.path.join(ROOT, 'build.sh'))
    for fn in ('latex_key', 'reader_key'):
        body = re.search('^%s\\(\\) \\{\\n(.*?)\\n\\}' % fn, sh, re.S | re.M).group(1)
        look.has('"$ROOT/lib/languages.json"', body)
        look.has('"$ROOT/config/languages.json"', body)
    look.said(t, "both halves are in both build keys")


@test("languages: store: the store is kept out of git")
def _(t):
    look = Look()
    lines = read(os.path.join(ROOT, '.gitignore')).splitlines()
    look.has('config/languages.json', lines)
    look.has('config/languages.json.tmp', lines)
    look.said(t, "the store is kept out of git")


@test("languages: store: the server moves rows as it starts")
def _(t):
    look = Look()
    src = read(os.path.join(ROOT, 'serve.py'))
    main = src[src.index('\ndef main('):]
    look.has('languages.migrate()', main)
    look.ok(main.index('languages.migrate()') < main.index('languages.write_css()'))
    look.said(t, "the server moves rows as it starts")
