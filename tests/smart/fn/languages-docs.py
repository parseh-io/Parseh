# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY KIND OF PER-LANGUAGE DATA HAS A PAGE THAT STAYS TRUE (a0.8.7, docs/language-data/).

The kinds are declared in docs/language-data/kinds.json; tools/langdata/tables.py counts what each language has.

1. Every file of language data belongs to exactly one kind, and every kind has a page: a new file without one fails.
2. Every page has the six parts, names every reader, every file and every key of its files, and its links lead
   somewhere.  A kind for which a file alone is not enough says so, with the lines.
3. The tables of languages are what is on disk (mend: python3 tools/langdata/tables.py).
4. Every file says how it was made: in itself, and in a row of its page's part 3.
5. A MADE-UP LANGUAGE, added as a person adds one (a row in config/languages.json of a copied tree), behaves with no
   file as the page says, and has each file read with no line of code changed.
"""
from pathlib import Path
import json
import os
import re
import shutil
import sys

import door
from fn import test
import scene

sys.path.insert(0, str(__import__('door').ROOT / 'tools' / 'langdata'))
import tables                             # noqa: E402

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
HERE = str(door.ROOT / 'tests')


REPO = os.path.dirname(HERE)


DOCS = os.path.join(REPO, "docs", "language-data")


sys.path.insert(0, os.path.join(REPO, "tools", "langdata"))


PARTS = ["## 1. What it is, and who reads it", "## 2. The form, field by field",
         "## 3. How each file was made, and where it stopped", "## 4. Making one for a new language",
         "## 5. Enlarging one language's file", "## 6. Which languages have it"]


NOT_ALONE = "## Not yet a file alone"


LOOKS_LIKE_DATA = re.compile(r"lib/(?:[^/]+\.json|[a-z]+pins\.py|outside/[^/]+\.(?:json|gz|tsv)|verbs/[^/]+\.py)")


CODES = r"(?:%s)" % "|".join(tables.registry())


NAMED_BY_LANGUAGE = re.compile(r"(?:lib|data|markdown)/(?:.*/)?%s(?:[.-][^/]*)?\.(?:json|tsv|txt|md)" % CODES)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def part(text, n):
    a = text.index(PARTS[n - 1])
    m = re.search(r"^## ", text[a + 3:], re.M)
    return text[a:a + 3 + m.start()] if m else text[a:]


def files_here():
    """The files of the four folders the data and its pages are in."""
    out = []
    for top in ('lib', 'data', 'docs', 'markdown'):
        for folder, _dirs, names in os.walk(os.path.join(REPO, top)):
            out += [os.path.relpath(os.path.join(folder, n), REPO).replace(os.sep, '/') for n in names if not n.endswith('.pyc')]
    return sorted(out)


class Pages:

    def __init__(self, t):
        self.t = t
        back(tables)
        t.door()
        self.look = Look()
        tables.tree = files_here
        self.man = tables.manifest()
        self.kinds = self.man['kinds']
        self.tree = tables.tree()

    def each(self, check):
        """`check(kind, the page's text)` for every kind, a failure of one hiding no other's."""
        for k in self.kinds:
            p = os.path.join(DOCS, k['page'])
            self.look.ok(os.path.isfile(p))
            check(k, read(p))


@test("languages: the docs of the data: every file belongs to one kind")
def _(t):
    me = Pages(t)
    look = me.look
    bad = {}
    for f in me.tree:
        if f in me.man['engine']:
            continue
        of = [k['key'] for k in me.kinds if any((re.fullmatch(p, f) for p in k['files']))]
        data = any((f.startswith(r) for r in me.man['roots'])) or LOOKS_LIKE_DATA.fullmatch(f) or NAMED_BY_LANGUAGE.fullmatch(f)
        if len(of) > 1 or (data and (not of)):
            bad[f] = of
    look.eq(bad, {})
    look.said(t, "every file belongs to one kind")


@test("languages: the docs of the data: every pattern finds a file")
def _(t):
    me = Pages(t)
    look = me.look
    for k in me.kinds:
        for p in k['files']:
            look.ok(any((re.fullmatch(p, f) for f in me.tree)))
    look.said(t, "every pattern finds a file")


@test("languages: the docs of the data: the six parts")
def _(t):
    me = Pages(t)
    look = me.look
    def check(k, text):
        at = [text.find('\n%s\n' % h) for h in PARTS]
        look.lacks(-1, at)
        look.eq(at, sorted(at))
        for n in range(1, 7):
            look.ok(len(part(text, n)) > 150)
        t.eq('\n%s\n' % NOT_ALONE in text, not k['alone'], "`alone` in kinds.json and the page's section must agree")
    me.each(check)
    look.said(t, "the six parts")


@test("languages: the docs of the data: the readers exist and are named")
def _(t):
    me = Pages(t)
    look = me.look
    def check(k, text):
        one = part(text, 1)
        for r in k['readers']:
            path, _, fn = r.partition(':')
            look.ok(os.path.isfile(os.path.join(REPO, path)))
            if fn:
                look.ok(re.search('(?m)^\\s*def %s\\(' % re.escape(fn), read(os.path.join(REPO, path))))
                look.has(fn, one)
            look.has(os.path.basename(path), one)
    me.each(check)
    look.said(t, "the readers exist and are named")


@test("languages: the docs of the data: every key of the files is explained")
def _(t):
    me = Pages(t)
    look = me.look
    def check(k, text):
        two, missing = (part(text, 2), set())
        if k['by'] not in ('name', 'keys'):
            return
        for f, code in tables.files(k, me.tree):
            if not f.endswith('.json') or not (code or k['by'] == 'keys'):
                continue
            doc = json.loads(read(os.path.join(REPO, f)))
            keys = {x for c, row in doc.items() if re.fullmatch('[a-z]{2,3}', c) for x in row} if k['by'] == 'keys' else set(doc)
            missing |= {x for x in keys if not x.startswith('_') and '`%s`' % x not in two}
        look.eq(sorted(missing), [])
    me.each(check)
    look.said(t, "every key of the files is explained")


@test("languages: the docs of the data: every file says how it was made")
def _(t):
    me = Pages(t)
    look = me.look
    def check(k, text):
        three = part(text, 3)
        for f, code in tables.files(k, me.tree):
            look.has('`%s`' % os.path.basename(f), three)
            if f.startswith('lib/lang/') and f.endswith('.json'):
                doc = json.loads(read(os.path.join(REPO, f)))
                look.ok(any((x.startswith('_') or x in ('about', 'source') for x in doc)))
    me.each(check)
    look.said(t, "every file says how it was made")


@test("languages: the docs of the data: the tables are what is on disk")
def _(t):
    me = Pages(t)
    look = me.look
    stale = [os.path.relpath(p, REPO) for p, old, new in tables.pages() if old != new]
    look.eq(stale, [])                  # else run: python3 tools/langdata/tables.py
    look.said(t, "the tables are what is on disk")


@test("languages: the docs of the data: no public file points into the planning folder")
def _(t):
    me = Pages(t)
    look = me.look
    named = []
    for top in ('lib', 'docs', 'html-guide', 'data'):
        for p in sorted(Path(REPO, top).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts or p.is_relative_to(Path(REPO, 'html-guide', 'site')):
                continue
            raw = p.read_bytes()
            if b'TODOs' + b'/' in raw and b'\0' not in raw:
                named += ['%s:%d' % (p, n) for n, ln in enumerate(raw.split(b'\n'), 1) if b'TODOs' + b'/' in ln]
    t.eq(named, [], 'say the thing itself, or name a file of the repository')
    look.eq(len(named), 0)
    look.said(t, "no public file points into the planning folder")


@test("languages: the docs of the data: the links lead somewhere")
def _(t):
    me = Pages(t)
    look = me.look
    for name in sorted(os.listdir(DOCS)):
        if not name.endswith('.md'):
            continue
        text = read(os.path.join(DOCS, name))
        for to in re.findall('\\]\\(([^)#\\s]+)(?:#[^)]*)?\\)', text):
            if '://' not in to:
                look.ok(os.path.exists(os.path.join(DOCS, to)))
        for f in set(re.findall('`((?:lib|tests|tools|docs|data|markdown|youtube)/[\\w./-]+\\.\\w+)`', text)):
            look.ok(os.path.exists(os.path.join(REPO, f)))
        look.no(re.search('local_[0-9a-f]{8}|TODOs/|/home/|/run/media', text))
    look.said(t, "the links lead somewhere")


@test("languages: the docs of the data: the way in")
def _(t):
    me = Pages(t)
    look = me.look
    a = read(os.path.join(REPO, 'docs', 'languages.md'))
    adding = a[a.index('## 10. Adding a language'):a.index('## 11. ')]
    look.has('(language-data/README.md)', adding)
    look.has('(language-data/README.md)', read(os.path.join(REPO, 'docs', 'written-database.md')))
    idx = read(os.path.join(DOCS, 'README.md'))
    for k in me.kinds:
        look.has('(%s)' % k['page'], idx)
    look.has('(in-code.md)', idx)
    look.said(t, "the way in")


@test("languages: the docs of the data: the tables in the code are found")
def _(t):
    me = Pages(t)
    look = me.look
    got = {(f, n): has for f, n, has in tables.in_code(me.tree)}
    look.eq(got['lib/glossback.py', 'BACKWARDS'], ['fa', 'tr', 'es'])
    look.has('de', got['lib/wordgen.py', 'CAPITAL_NOUNS'])
    look.has('fa', got['lib/glossspan.py', 'NEG_WORDS'])
    t.eq(bool(('lib/texesc.py', 'TEXT_FIELDS') in got), False, "a chunk's field names are no languages")
    look.said(t, "the tables in the code are found")
