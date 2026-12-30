# SPDX-License-Identifier: GPL-3.0-or-later
"""Your own prompts (lib/prompts.py), below the pages: the store, the export and the import, what a route is asked for by its
id, keeping up with Parseh's own, the studio's old prompt moved once, the routes of the toolbox and of the studio run alone; and,
for every place Parseh reads an answer back, in every language: what a person wrote stands where Parseh's instructions were or
after them, the answer contract and the data are Parseh's word for word, and an answer lands as one to Parseh's own."""
from pathlib import Path
from unittest import mock
import io
import json
import os
import re
import shutil
import sys

import check_annotations as CA
import door
from door import ROOT
from fn import test
import glossregion as GR
import inproc
import languages
import network
import promptkit as K
import prompts as P
import scene
import server as studio_server
import store
import tidy as tidier
import version
import ytpages

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


TG = scene.LOADED["glosses-region"]


FIX = ROOT / "tests" / "fixtures"


PERSIAN_VIDEO = FIX / "videos" / "persian" / "fA6bK2mQ8sT"


MINE = "Never gloss the names of people."


NAMES = ("British spellings", "my rules", "الفبا", "日本語の規則")


def wire(handler, method, path, body=None, headers=None):
    """One request in memory, with these headers and no other that says where it comes from."""
    data = b"" if body is None else json.dumps(body).encode("utf-8")
    h = {"Host": "127.0.0.1:%d" % door.PORT, "Content-Type": "application/json", "Content-Length": str(len(data)), "Connection": "close", **(headers or {})}
    line = door._Wire(("%s %s HTTP/1.1\r\n%s\r\n" % (method, path, "".join("%s: %s\r\n" % kv for kv in h.items()))).encode("utf-8") + data)
    with mock.patch.object(handler, "log_message", lambda *a, **k: None), mock.patch.object(handler, "log_request", lambda *a, **k: None):
        handler(line, ("127.0.0.1", 50000), door._Nobody())
    return door.Answer(bytes(line.heard))


def merged(cmd):
    r = inproc.run_main(cmd[0], cmd[1:], cwd=ytpages.HERE)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def answer(r):
    try:
        return r.status, r.json, r
    except ValueError:
        return r.status, r.text, r


def mine(surface, name="my rules", kind="added", text=MINE, **more):
    return dict(surface=surface, name=name, kind=kind, text=text, **more)


# A store in a temporary tree, for as long as a test runs.


class Stored:

    def __init__(self, t):
        back(CA, GR, languages, network, K, P, studio_server, store, tidier, version, ytpages)
        t.door()
        self.t, self.look = t, Look()
        self.tmp = Path(t.tmp)
        P.STORE = str(self.tmp / 'config' / 'prompts.json')

    def refused(self, fields, *words):
        cm = self.look.refused(P.PromptsError, P.save, fields)
        for w in words:
            self.look.has(w, str(cm))
        return str(cm)


# The places a person may replace are the kit's places this file has words for: the kit can gain
#     a place (the browser review of a transcript, a0.4.3) before a menu on it exists, and the store
#     must neither offer it nor break on it.


@test("glosses: prompts: a place is offered when the kit hands it out and this file names it")
def _(t):
    look = Look()
    offered = tuple((s for s in K.SURFACES if s in P.LABELS and s in P.DATA))
    look.eq(P.SURFACES, offered)
    t.ok(P.SURFACES, 'the store offers no place at all')
    look.said(t, "a place is offered when the kit hands it out and this file names it")


@test("glosses: prompts: no label or data line is left for a place the kit no longer has")
def _(t):
    look = Look()
    look.eq(sorted(set(P.LABELS) - set(K.SURFACES)), [])
    look.eq(sorted(set(P.DATA) - set(K.SURFACES)), [])
    look.said(t, "no label or data line is left for a place the kit no longer has")


@test("glosses: prompts: a place with a label has its data line too")
def _(t):
    look = Look()
    look.eq(sorted(set(P.LABELS) ^ set(P.DATA)), [])
    look.said(t, "a place with a label has its data line too")


@test("glosses: prompts: a new prompt is added after parsehs unless it says otherwise")
def _(t):
    me = Stored(t)
    look = me.look
    p = P.save({'surface': 'video-region', 'name': 'British spellings', 'text': MINE})
    look.eq((p['kind'], p['languages'], p['based_on']), ('added', [], None))
    look.ok(re.search('^p[0-9a-f]{8}$', p['id']))
    look.eq(p['created'], p['updated'])
    look.eq(P.find(p['id']), p)
    look.eq([x['id'] for x in P.all_of()], [p['id']])
    look.said(t, "a new prompt is added after parsehs unless it says otherwise")


@test("glosses: prompts: a prompt in place of parsehs records the prompt and the version it began from")
def _(t):
    me = Stored(t)
    look = me.look
    for surface in P.SURFACES:
        begins = P.parseh(surface)
        p = P.save(mine(surface, kind='replace', text=begins['text']))
        look.eq(p['based_on'], {'surface': surface, 'version': begins['version'], 'text': begins['text']})
        look.ok(re.search('^[0-9a-f]{8}$', begins['version']))
        P.delete(p['id'])
    look.said(t, "a prompt in place of parsehs records the prompt and the version it began from")


@test("glosses: prompts: the version is a hash of the words and not of the release")
def _(t):
    me = Stored(t)
    look = me.look
    with mock.patch.object(version, 'VERSION', 'a9.9.9'):
        look.eq(P.parseh('video-region')['version'], P.version_of(K.instructions('video-region')))
    look.ok(P.version_of('a') != P.version_of('b'))
    t.eq(P.parseh('video-region')['version'], P.parseh('book-region')['version'], 'the two regions have one template')
    look.said(t, "the version is a hash of the words and not of the release")


@test("glosses: prompts: names are told apart per place ignoring case and the way a letter is spelt")
def _(t):
    me = Stored(t)
    look = me.look
    P.save(mine('video-region', name='Café'))
    me.refused(mine('video-region', name='CAFÉ'), 'you have a prompt called Café for this already')
    me.refused(mine('video-region', name='  café  '), 'already')
    P.save(mine('book-region', name='Café'))
    p = P.save(mine('video-region', name='Café 2'))
    t.eq(P.save(dict(mine('video-region'), id=p['id'], name='Café 2', text='x'))['text'], 'x', 'a prompt may keep its own name')
    me.refused(dict(mine('video-region'), id=p['id'], name='café'), 'already')
    look.said(t, "names are told apart per place ignoring case and the way a letter is spelt")


@test("glosses: prompts: a name is a few words on one line")
def _(t):
    me = Stored(t)
    look = me.look
    for bad in ('', '   ', None, 'x' * 61):
        me.refused(mine('ask', name=bad), 'name is a few words on one line, at most 60')
    look.eq(P.save(mine('ask', name='a\nb\tc'))['name'], 'a b c')
    look.eq(P.save(mine('ask', name='x' * 60))['name'], 'x' * 60)
    look.said(t, "a name is a few words on one line")


@test("glosses: prompts: a prompt is for every language or for one and is offered only there")
def _(t):
    me = Stored(t)
    look = me.look
    everywhere = P.save(mine('video-region', name='all'))
    fa = P.save(mine('video-region', name='fa only', languages=['fa']))
    it = P.save(mine('video-region', name='it only', languages='it'))
    look.eq((fa['languages'], it['languages']), (['fa'], ['it']))
    names = lambda lang: [p['name'] for p in P.offered('video-region', lang)]
    look.eq(names('fa'), ['all', 'fa only'])
    look.eq(names('it'), ['all', 'it only'])
    look.eq(names('ja'), ['all'])
    t.eq(names(None), ['all', 'fa only', 'it only'], 'no language asked: all of them')
    t.eq(P.offered('book-region', 'fa'), [], 'and only for the place it is for')
    me.refused(mine('ask', languages=['fa', 'it']), 'every language, or for one')
    me.refused(mine('ask', languages=['Persian!']), "is not a language's code")
    look.eq(everywhere['languages'], [])
    look.said(t, "a prompt is for every language or for one and is offered only there")


@test("glosses: prompts: a prompt stays with the place it was made for")
def _(t):
    me = Stored(t)
    look = me.look
    p = P.save(mine('video-region'))
    me.refused(dict(mine('book-region'), id=p['id']), 'stays with the one it was made for')
    look.eq(P.find(p['id'])['surface'], 'video-region')
    look.said(t, "a prompt stays with the place it was made for")


@test("glosses: prompts: what a prompt may be is said in words")
def _(t):
    me = Stored(t)
    look = me.look
    me.refused(mine('the-moon'), "'the-moon' is not a place Parseh hands a prompt out from", 'a stretch of a video, glossed by an LLM', 'Ask LLM, one sentence in the sources')
    me.refused(mine('ask', kind='both'), "added to Parseh's instructions or in place of them")
    me.refused(mine('ask', text=''), 'no words in it')
    me.refused(mine('ask', text='  \n '), 'no words in it')
    me.refused(mine('ask', text=5), 'text is text')
    me.refused(mine('ask', text='x' * (P.TEXT_MAX + 1)), 'at most')
    me.refused(mine('ask', text='a\x00b'), 'control characters')
    me.refused('nothing', 'a set of named fields')
    t.eq(P.all_of(), [], 'and none of it was kept')
    look.said(t, "what a prompt may be is said in words")


@test("glosses: prompts: a placeholder parseh does not fill is refused on save in words that name it")
def _(t):
    me = Stored(t)
    look = me.look
    for surface in P.SURFACES:
        said = me.refused(mine(surface, text='Be brief. {{NOT_A_THING}} and {{ALSO_NOT}}'), '{{NOT_A_THING}}, {{ALSO_NOT}} are not something Parseh fills in', 'It fills in: {{LANGUAGE}}')
        look.lacks('bug', said)
        me.refused(mine(surface, text='{{language}}'), '{{language}} is not something Parseh fills in')
    look.eq(P.all_of(), [])
    look.said(t, "a placeholder parseh does not fill is refused on save in words that name it")


@test("glosses: prompts: a name another place fills is not this places")
def _(t):
    me = Stored(t)
    look = me.look
    P.save(mine('video-region', text='Say {{ADDRESS}} for each.'))
    me.refused(mine('studio-doc', text='Say {{ADDRESS}} for each.'), '{{ADDRESS}} is not something')
    me.refused(mine('ask', text='into {{TITLE}}'), '{{TITLE}} is not something')
    look.said(t, "a name another place fills is not this places")


@test("glosses: prompts: every name the kit lists for a place is taken there")
def _(t):
    me = Stored(t)
    look = me.look
    for surface in P.SURFACES:
        names = [n for n, _m in P.known_names(surface)]
        p = P.save(mine(surface, text=' '.join(('{{%s}}' % n for n in names))))
        look.eq(p['text'].count('{{'), len(names))
        P.delete(p['id'])
    look.said(t, "every name the kit lists for a place is taken there")


@test("glosses: prompts: the blocks and marks the kit refuses are refused on save")
def _(t):
    me = Stored(t)
    look = me.look
    for text, said in (('{{?nope}}x{{/nope}}', '{{?nope}} is a block this prompt does not know'), ('{{?book}}never closed', '{{?book}} is opened and never closed'), ('closed {{/book}}', '{{/book}} closes a block that was never opened'), ('{{?contract}}mine{{/contract}}', 'cannot carry the answer contract or the data'), ('{{?data}}mine{{/data}}', 'cannot carry the answer contract or the data'), ('a {{ b }} c', 'double brace'), ('{{', 'double brace')):
        me.refused(mine('video-region', text=text), said)
    for text in ('{{?keep}}kept{{/keep}}', '{{?book}}b{{/book}} {{?video}}v{{/video}}', '{{?regloss}}again{{/regloss}}'):
        P.delete(P.save(mine('video-region', text=text))['id'])
    look.said(t, "the blocks and marks the kit refuses are refused on save")


@test("glosses: prompts: a language a prompt is for is the language it is checked in")
def _(t):
    me = Stored(t)
    look = me.look
    p = P.save(mine('video-region', languages=['ja'], text='Read {{LANGUAGE_NATIVE}} as it is.'))
    look.eq(p['languages'], ['ja'])
    look.said(t, "a language a prompt is for is the language it is checked in")


@test("glosses: prompts: parsehs own prompt is not in the store and nothing here can touch it")
def _(t):
    me = Stored(t)
    look = me.look
    files = [K.TEMPLATES[s] for s in K.TEMPLATES] + [str(ROOT / 'youtube' / 'lib' / 'tidy.py')]
    before = {f: Path(f).read_bytes() for f in files}
    text = {s: P.parseh(s)['text'] for s in P.SURFACES}
    p = P.save(mine('video-region', kind='replace', text=P.parseh('video-region')['text'] + '\nMine.'))
    P.save(dict(mine('video-region', kind='added'), id=p['id'], text='Changed.'))
    P.uptodate(P.save(mine('book-region', kind='replace', text='Mine.'))['id'])
    P.delete(p['id'])
    for name in ('parseh', 'video-region', 'ask', '', 'studio-doc', 'p00000000'):
        look.refused(P.NotFound, P.delete, name)
    look.refused(P.PromptsError, P.save, dict(mine('video-region'), id='parseh'))
    t.eq({f: Path(f).read_bytes() for f in files}, before, 'not a template moved')
    look.eq({s: P.parseh(s)['text'] for s in P.SURFACES}, text)
    look.lacks('parseh', json.loads(Path(P.STORE).read_text(encoding='utf-8')).get('prompts', [{}])[0].get('id', ''))
    look.said(t, "parsehs own prompt is not in the store and nothing here can touch it")


@test("glosses: prompts: delete takes one away and says so of one that is gone")
def _(t):
    me = Stored(t)
    look = me.look
    a, b = (P.save(mine('ask', name='a')), P.save(mine('ask', name='b')))
    P.delete(a['id'])
    look.eq([p['name'] for p in P.all_of()], ['b'])
    cm = look.refused(P.NotFound, P.delete, a['id'])
    look.has('there is no prompt of yours with that id', str(cm))
    look.eq(b, P.find(b['id']))
    look.said(t, "delete takes one away and says so of one that is gone")


@test("glosses: prompts: the store is written whole and leaves no scratch file")
def _(t):
    me = Stored(t)
    look = me.look
    P.save(mine('ask'))
    look.eq(sorted(os.listdir(me.tmp / 'config')), ['prompts.json'])
    doc = json.loads(Path(P.STORE).read_text(encoding='utf-8'))
    look.eq(doc['format'], P.STORE_FORMAT)
    look.eq(set(doc), {'format', 'prompts', 'moved'})
    look.said(t, "the store is written whole and leaves no scratch file")


@test("glosses: prompts: what the store cannot read is kept as it came")
def _(t):
    me = Stored(t)
    look = me.look
    odd = {'id': 'pfuture01', 'name': 'from later', 'surface': 'video-region', 'kind': 'quoted', 'text': 'a kind this Parseh does not know'}
    P.save(mine('ask'))
    doc = json.loads(Path(P.STORE).read_text(encoding='utf-8'))
    doc['prompts'].append(odd)
    Path(P.STORE).write_text(json.dumps(doc), encoding='utf-8')
    t.eq([p['name'] for p in P.all_of()], ['my rules'], 'not offered')
    P.save(mine('ask', name='second'))
    after = json.loads(Path(P.STORE).read_text(encoding='utf-8'))['prompts']
    t.ok(odd in after, 'and still in the file after this Parseh wrote it')
    look.eq(len(after), 3)
    look.said(t, "what the store cannot read is kept as it came")


@test("glosses: prompts: a store that is not one is an empty store and the next save makes it whole")
def _(t):
    me = Stored(t)
    look = me.look
    for text in ('', 'not json', '[1, 2]', '{"prompts": 5}'):
        Path(P.STORE).parent.mkdir(parents=True, exist_ok=True)
        Path(P.STORE).write_text(text, encoding='utf-8')
        look.eq(P.all_of(), [])
    with mock.patch('sys.stderr', io.StringIO()), mock.patch('sys.stdout', io.StringIO()):    # it says so in the log
        P.save(mine('ask'))
    look.eq(len(P.all_of()), 1)
    look.said(t, "a store that is not one is an empty store and the next save makes it whole")


@test("glosses: prompts: two entries with one id are not both offered")
def _(t):
    me = Stored(t)
    look = me.look
    p = P.save(mine('ask'))
    doc = json.loads(Path(P.STORE).read_text(encoding='utf-8'))
    doc['prompts'].append(dict(doc['prompts'][0], name='twin'))
    Path(P.STORE).write_text(json.dumps(doc), encoding='utf-8')
    look.eq([x['name'] for x in P.all_of()], ['my rules'])
    look.eq(P.find(p['id'])['name'], 'my rules')
    look.said(t, "two entries with one id are not both offered")


@test("glosses: prompts: a failing disk is said in words by the routes")
def _(t):
    me = Stored(t)
    look = me.look
    with mock.patch.object(P, '_write', side_effect=PermissionError(13, 'Permission denied')):
        code, out = P.api('save', mine('ask'))
    look.eq(code, 500)
    look.has('your prompts could not be kept', out['error'])
    look.has('config/prompts.json', out['error'])
    look.said(t, "a failing disk is said in words by the routes")


@test("glosses: prompts: export then import gives the same prompt for every place and kind")
def _(t):
    me = Stored(t)
    look = me.look
    for surface in P.SURFACES:
        for kind in P.KINDS:
            text = P.parseh(surface)['text'] + '\nMine.' if kind == 'replace' else MINE
            was = P.save(mine(surface, kind=kind, text=text, languages=['fa']))
            data = P.export_bytes(was['id'])
            look.eq(json.loads(data)['format'], P.EXPORT_FORMAT)
            P.delete(was['id'])
            got, renamed = P.import_prompt(P.read_export(data))
            look.eq(renamed, None)
            keys = ('name', 'surface', 'kind', 'text', 'languages', 'based_on')
            look.eq({k: got[k] for k in keys}, {k: was[k] for k in keys})
            t.ok(got['id'] != was['id'], 'an import is a prompt of its own')
            P.delete(got['id'])
    look.said(t, "export then import gives the same prompt for every place and kind")


@test("glosses: prompts: every name survives the file and the file is utf 8")
def _(t):
    me = Stored(t)
    look = me.look
    for name in NAMES:
        was = P.save(mine('ask', name=name, text='السلام ✓ 日本語'))
        data = P.export_bytes(was['id'])
        t.ok('السلام ✓ 日本語'.encode('utf-8') in data, 'written as itself, not escaped')
        P.delete(was['id'])
        look.eq(P.import_prompt(P.read_export(data))[0]['name'], name)
    look.said(t, "every name survives the file and the file is utf 8")


@test("glosses: prompts: an import that meets a name is renamed and never written over one")
def _(t):
    me = Stored(t)
    look = me.look
    was = P.save(mine('video-region', name='British spellings', text='Mine, first.'))
    data = P.export_bytes(was['id'])
    second, asked = P.import_prompt(P.read_export(data))
    third, _ = P.import_prompt(P.read_export(data))
    look.eq((second['name'], asked), ('British spellings (2)', 'British spellings'))
    look.eq(third['name'], 'British spellings (3)')
    t.eq(P.find(was['id'])['text'], 'Mine, first.', 'the one that was there is as it was')
    look.eq(len(P.all_of()), 3)
    other = json.loads(data)
    other['prompt']['surface'] = 'book-region'
    got, asked = P.import_prompt(P.read_export(json.dumps(other)))
    look.eq((got['name'], asked), ('British spellings', None))
    look.said(t, "an import that meets a name is renamed and never written over one")


@test("glosses: prompts: a name at its longest is renamed within its length")
def _(t):
    me = Stored(t)
    look = me.look
    was = P.save(mine('ask', name='x' * 60))
    got, asked = P.import_prompt(P.read_export(P.export_bytes(was['id'])))
    look.eq((len(got['name']), got['name'].endswith(' (2)')), (60, True))
    look.eq(asked, 'x' * 60)
    look.said(t, "a name at its longest is renamed within its length")


@test("glosses: prompts: a file that is not a prompt this parseh reads is refused in words")
def _(t):
    me = Stored(t)
    look = me.look
    good = json.loads(P.export_bytes(P.save(mine('ask'))['id']))
    cases = [('not json at all', 'that file is not a prompt exported by Parseh'), ('[1]', 'that file is not a prompt this Parseh reads (it wants %s)' % P.EXPORT_FORMAT), (json.dumps(dict(good, format='parseh-latex-theme/1')), 'it wants parseh-prompt/1'), (json.dumps(dict(good, format='parseh-prompt/2')), 'exported by a newer Parseh (it says parseh-prompt/2)'), (json.dumps({k: v for k, v in good.items() if k != 'prompt'}), 'a set of named fields'), (json.dumps(dict(good, prompt=dict(good['prompt'], surface='the-moon'))), 'is not a place Parseh hands a prompt out from'), (json.dumps(dict(good, prompt=dict(good['prompt'], kind='both'))), 'in place of them'), (json.dumps(dict(good, prompt=dict(good['prompt'], text=''))), 'no words in it'), (json.dumps(dict(good, prompt=dict(good['prompt'], name=''))), 'name is a few words'), (json.dumps(dict(good, prompt=dict(good['prompt'], text='{{FROM_A_LATER_PARSEH}}'))), '{{FROM_A_LATER_PARSEH}} is not something Parseh fills in')]
    for data, said in cases:
        cm = look.refused(P.PromptsError, P.read_export, data)
        look.has(said, str(cm))
    t.eq(len(P.all_of()), 1, 'and nothing of them was kept')
    look.refused(P.PromptsError, P.read_export, b'\xff\xfe not utf 8')
    look.said(t, "a file that is not a prompt this parseh reads is refused in words")


@test("glosses: prompts: the import route says the same and keeps nothing of a bad file")
def _(t):
    me = Stored(t)
    look = me.look
    code, out = P.api('import', {'data': '{}'})
    look.eq((code, out['ok']), (400, False))
    look.has('not a prompt this Parseh reads', out['error'])
    look.eq(P.all_of(), [])
    code, out = P.api('import', {})
    look.eq((code, out['error']), (400, 'data is missing'))
    look.said(t, "the import route says the same and keeps nothing of a bad file")


@test("glosses: prompts: the file is offered under the prompts name")
def _(t):
    me = Stored(t)
    look = me.look
    for name, want in (('British spellings', 'British-spellings.parseh-prompt.json'), ('الفبا', 'الفبا.parseh-prompt.json'), ('///', 'prompt.parseh-prompt.json')):
        look.eq(P.export_name({'name': name}), want)
    look.said(t, "the file is offered under the prompts name")


# A prompt in place of Parseh's says when Parseh's own changed since, and what.


class KeepingUpWithParsehsOwn(Stored):

    def __init__(self, t):
        super().__init__(t)
        self.template = self.tmp / 'region-prompt.md'
        shutil.copy(K.TEMPLATES['video-region'], self.template)
        K.TEMPLATES['video-region'] = str(self.template)

    def change_parsehs_own(self):
        text = self.template.read_text(encoding='utf-8')
        self.template.write_text(text.replace('You receive **one JSON document**', 'You receive **one JSON document**, always', 1).replace('# Gloss part', '# Gloss part (edited)', 1), encoding='utf-8')


@test("glosses: prompts: it says nothing until parsehs own changes and then shows what changed")
def _(t):
    me = KeepingUpWithParsehsOwn(t)
    look = me.look
    p = P.save(mine('video-region', kind='replace', text=P.parseh('video-region')['text']))
    look.no(P.public(p)['stale'])
    v = P.verdict(p)
    look.eq((v['known'], v['stale'], v['diff']), (True, False, []))
    me.change_parsehs_own()
    was, now = (p['based_on']['version'], P.parseh('video-region')['version'])
    look.ok(was != now)
    p = P.find(p['id'])
    look.ok(P.public(p)['stale'])
    v = P.verdict(p)
    look.eq((v['known'], v['stale'], v['was'], v['now']), (True, True, was, now))
    edits = [d for d in v['diff'] if d['op'] in '+-']
    look.ok(any((d['op'] == '-' and d['text'].startswith('# Gloss part') for d in edits)))
    look.ok(any((d['op'] == '+' and d['text'].startswith('# Gloss part') and ('(edited)' in d['text']) for d in edits)))
    t.ok(len(edits) < 6, 'a line diff of what changed, not the whole prompt')
    look.said(t, "it says nothing until parsehs own changes and then shows what changed")


@test("glosses: prompts: the list and the route say it too and saying mine stands ends it")
def _(t):
    me = KeepingUpWithParsehsOwn(t)
    look = me.look
    p = P.save(mine('video-region', kind='replace', text='Mine only.'))
    me.change_parsehs_own()
    code, out = P.api('list', {'surface': 'video-region'})
    look.eq([x['stale'] for x in out['prompts']], [True])
    code, out = P.api('get', {'id': p['id']})
    look.eq((out['prompt']['stale'], out['verdict']['stale']), (True, True))
    look.ok(out['verdict']['diff'])
    code, out = P.api('uptodate', {'id': p['id']})
    look.eq((code, out['prompt']['stale'], out['verdict']['stale']), (200, False, False))
    t.eq(out['prompt']['text'], 'Mine only.', 'the words of the person did not move')
    look.eq(P.find(p['id'])['based_on']['version'], P.parseh('video-region')['version'])
    look.said(t, "the list and the route say it too and saying mine stands ends it")


@test("glosses: prompts: a prompt added after parsehs is never out of date")
def _(t):
    me = KeepingUpWithParsehsOwn(t)
    look = me.look
    p = P.save(mine('video-region'))
    me.change_parsehs_own()
    look.no(P.public(p)['stale'])
    look.eq(P.verdict(p), None)
    code, out = P.api('uptodate', {'id': p['id']})
    look.eq(code, 400)
    look.has("only a prompt in place of Parseh's begins from one of Parseh's", out['error'])
    look.said(t, "a prompt added after parsehs is never out of date")


@test("glosses: prompts: the studios old prompt has no record and so says nothing")
def _(t):
    me = KeepingUpWithParsehsOwn(t)
    look = me.look
    (me.tmp / '_prompt.md').write_text('My studio rules.', encoding='utf-8')
    made = P.move_studio_file(me.tmp / '_prompt.md')
    look.eq(made['based_on'], None)
    v = P.verdict(made)
    look.eq((v['known'], v['stale'], v['diff']), (False, False, []))
    look.no(P.public(made)['stale'])
    look.said(t, "the studios old prompt has no record and so says nothing")


@test("glosses: prompts: the prompt the editor starts a new one from is parsehs raw text")
def _(t):
    me = KeepingUpWithParsehsOwn(t)
    look = me.look
    for surface in P.SURFACES:
        code, out = P.api('parseh', {'surface': surface})
        look.eq(code, 200)
        look.eq(out['text'], P.parseh(surface)['text'])
        look.eq(out['version'], P.version_of(out['text']))
    code, out = P.api('parseh', {'surface': 'video-region'})
    t.eq(out['text'], K.instructions('video-region', template=me.template.read_text(encoding='utf-8')), "the kit's raw instructions, placeholders and blocks and all")
    look.has('{{?', out['text'])
    t.ok('What you answer' not in out['text'], 'the contract is not part of what a person edits')
    look.said(t, "the prompt the editor starts a new one from is parsehs raw text")


@test("glosses: prompts: diff")
def _(t):
    me = KeepingUpWithParsehsOwn(t)
    look = me.look
    a = '\n'.join(('line %d' % i for i in range(30)))
    b = a.replace('line 15', 'line fifteen').replace('line 29', 'the end')
    got = P.diff(a, b)
    look.eq([d for d in got if d['op'] in '+-'], [{'op': '-', 'text': 'line 15'}, {'op': '+', 'text': 'line fifteen'}, {'op': '-', 'text': 'line 29'}, {'op': '+', 'text': 'the end'}])
    skips = [d for d in got if d['op'] == '…']
    t.eq([s['skipped'] for s in skips], [13, 9], 'an unchanged stretch is counted, not printed')
    t.eq([d['text'] for d in got if d['op'] == ' '], ['line 13', 'line 14', 'line 16', 'line 17', 'line 27', 'line 28'], 'two lines of context round each change, and none where the text begins or ends')
    look.eq(P.diff('same', 'same'), [{'op': ' ', 'text': 'same'}])
    look.eq(P.diff('a', 'b'), [{'op': '-', 'text': 'a'}, {'op': '+', 'text': 'b'}])
    look.said(t, "diff")


@test("glosses: prompts: no id is parsehs own and true is too")
def _(t):
    me = Stored(t)
    look = me.look
    for asked in (None, '', True):
        look.eq(P.resolve('video-region', asked, 'fa'), None)
        look.eq(P.instructions_for('video-region', asked, 'fa'), None)
    look.said(t, "no id is parsehs own and true is too")


@test("glosses: prompts: an id is never a name and one that is gone is a 404 in words")
def _(t):
    me = Stored(t)
    look = me.look
    P.save(mine('video-region', name='British spellings'))
    cm = look.refused(P.NotFound, P.resolve, 'video-region', 'British spellings', 'fa')
    look.eq(cm.status, 404)
    look.has('there is no prompt of yours with that id', str(cm))
    for bad in (5, ['x'], False, {'a': 1}):
        cm = look.refused(P.PromptsError, P.resolve, 'video-region', bad, 'fa')
        look.has('prompt is the id of one of your prompts', str(cm))
    look.said(t, "an id is never a name and one that is gone is a 404 in words")


@test("glosses: prompts: a prompt for another place or another language is refused in words")
def _(t):
    me = Stored(t)
    look = me.look
    book = P.save(mine('book-region', name='for books'))
    only = P.save(mine('video-region', name='Persian only', languages=['fa']))
    cm = look.refused(P.PromptsError, P.resolve, 'video-region', book['id'], 'fa')
    look.has('for books is a prompt for a stretch of a book, glossed by an LLM, and this asks for a stretch of a video, glossed by an LLM', str(cm))
    cm = look.refused(P.PromptsError, P.resolve, 'video-region', only['id'], 'it')
    look.has('Persian only is a prompt for Persian (fa) only, and this is Italian (it)', str(cm))
    look.eq(P.resolve('video-region', only['id'], 'fa').name, 'Persian only')
    look.eq(P.resolve('video-region', only['id'], languages.get('fa')).id, only['id'])
    t.eq(P.resolve('video-region', only['id'], None).id, only['id'], 'no language known: not judged')
    look.said(t, "a prompt for another place or another language is refused in words")


@test("glosses: prompts: what the kit is handed is parsehs then the persons or the persons alone")
def _(t):
    me = Stored(t)
    look = me.look
    for surface in P.SURFACES:
        a = P.save(mine(surface, name='after', kind='added', text='After.'))
        r = P.save(mine(surface, name='instead', kind='replace', text='Instead.'))
        ours = P.parseh(surface)['text'] if surface in ('ask', 'book-new') else K.instructions(surface)
        got = P.resolve(surface, a['id'], 'fa')
        look.eq(got.instructions, ours + '\n\nAfter.')
        look.eq((got.name, got.kind, got.text), ('after', 'added', 'After.'))
        got = P.resolve(surface, r['id'], 'fa')
        look.eq(got.instructions, 'Instead.')
        look.eq(P.instructions_for(surface, r['id']), 'Instead.')
        P.delete(a['id'])
        P.delete(r['id'])
    look.said(t, "what the kit is handed is parsehs then the persons or the persons alone")


@test("glosses: prompts: a book from scratch and ask llm lock nothing and the others lock the contract")
def _(t):
    me = Stored(t)
    look = me.look
    for surface in P.SURFACES:
        info = P.parseh(surface)
        look.eq(info['locked'], surface in K.READS_BACK)
        look.eq(bool(info['contract']), surface in K.READS_BACK)
        look.eq(bool(info['data']), surface != 'book-new')
        look.has(surface, P.LABELS)
    whole = P.parseh('book-new')['text']
    t.ok('### The per-paragraph JSON' in whole, "the whole prompt, the JSON's part too")
    for mark in ('{{?contract}}', '{{?data}}'):
        look.lacks(mark, whole)
    look.said(t, "a book from scratch and ask llm lock nothing and the others lock the contract")


@test("glosses: prompts: the blocks a text uses are told apart from the marks of the parts")
def _(t):
    me = Stored(t)
    look = me.look
    look.eq(P.markers('{{?vocab}}a{{/vocab}} {{?gloss}}{{?vocab}}b{{/vocab}}{{/gloss}} {{LANGUAGE}}'), ['gloss', 'vocab'])
    look.eq(P.markers('No boxes here, {{LANGUAGE}}.'), [])
    look.eq(P.markers('{{?contract}}x{{/contract}}{{?data}}y{{/data}}'), [])
    look.said(t, "the blocks a text uses are told apart from the marks of the parts")


@test("glosses: prompts: the editor is told what stays parsehs under the text")
def _(t):
    me = Stored(t)
    look = me.look
    info = P.parseh('video-region')
    look.eq(info['contract'], K.contract('video-region'))
    look.has('## What you answer', info['contract'])
    look.eq(info['data'], 'the stretch of the video, as one JSON document')
    names = [n for n, _m in info['placeholders']]
    look.eq(names, [n for n, _m in K.placeholders('video-region')])
    look.ok(all((m and '\n' not in m for _n, m in info['placeholders'])))
    look.ok({'video', 'book', 'keep', 'regloss', 'perfield'} <= set(info['blocks']))
    look.no({'note', 'contract', 'data'} & set(info['blocks']))
    look.eq(P.parseh('ask')['blocks'], ['book', 'new', 'region', 'studio', 'video'])
    look.said(t, "the editor is told what stays parsehs under the text")


@test("glosses: prompts: ask llms words are the javascripts")
def _(t):
    me = Stored(t)
    look = me.look
    js = (ROOT / 'lib' / 'llm.js').read_text(encoding='utf-8')
    for line in P.ASK.split('\n'):
        for piece in re.split('\\{\\{[A-Z_]+\\}\\}', line):
            look.has(piece.strip(), js)
    look.has('{{LANGUAGE}}', P.ASK)
    look.eq([n for n, _m in P.known_names('ask')][-2:], ['GLOSS_LANGUAGE', 'GLOSS_CODE'])
    look.refused(K.PromptError, K.parts, 'ask')
    look.said(t, "ask llms words are the javascripts")


class Handler(object):
    """What the studio's route functions ask of their handler, and no more."""

    def __init__(self, body=None, query=None):
        self.body, self.query, self.answer, self.status, self.raw = body or {}, query or {}, None, 200, None

    def _json_body(self):
        return self.body

    def send_json(self, answer, code=200):
        self.answer, self.status = answer, code

    def send_bytes(self, data, ctype, code=200, extra=None):
        self.raw, self.status, self.answer = data, code, (ctype, extra or {})


def ytpages_handler(body):
    """What the add page's doors ask of serve.py's handler, and no more."""
    class H(object):
        query = {}

        def __init__(self):
            self._raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.status = self.sent = None

        def send_json(self, obj, code=200):
            self.status, self.sent = code, obj
    return H()


# library/_prompt.md, which the studio kept its one custom prompt in until a0.4.2.


class TheStudiosOldPrompt(Stored):

    def __init__(self, t):
        super().__init__(t)
        self.library = self.tmp / 'library'
        self.library.mkdir(exist_ok=True)
        store.LIB = self.library
        self.file = self.library / '_prompt.md'

    def kept(self):
        return Path(P.STORE).read_bytes() if os.path.exists(P.STORE) else None


@test("glosses: prompts: it moves into the store once and only once")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('My studio rules.\r\nBe brief.', encoding='utf-8')
    made = store.move_prompt()
    look.eq((made['id'], made['name'], made['surface'], made['kind'], made['languages']), (P.STUDIO_ID, 'my studio prompt (from before a0.4.2)', 'studio-doc', 'replace', []))
    look.eq(made['text'], 'My studio rules.\nBe brief.')
    t.eq(bool(me.file.exists()), False, 'the file is removed from the library after the move')
    look.eq([p['name'] for p in P.all_of()], ['my studio prompt (from before a0.4.2)'])
    look.ok(P.moved(P.STUDIO_MARK))
    after_the_move = me.kept()
    look.eq(store.move_prompt(), None)
    look.eq(me.kept(), after_the_move)
    me.file.write_text('Written by an older Parseh.', encoding='utf-8')
    look.eq(store.move_prompt(), None)
    look.eq(store.move_prompt(), None)
    t.ok(me.file.exists(), 'and it is left where it is, for that Parseh')
    look.eq(len(P.all_of()), 1)
    look.eq(P.all_of()[0]['text'], 'My studio rules.\nBe brief.')
    look.eq(me.kept(), after_the_move)
    t.eq(store.get_prompt(), {'text': 'My studio rules.\nBe brief.', 'custom': True}, "a leftover file is nobody's prompt once the move was made")
    look.said(t, "it moves into the store once and only once")


@test("glosses: prompts: where there is nothing to move nothing is written")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    look.eq(store.move_prompt(), None)
    t.eq(bool(os.path.exists(P.STORE)), False, 'a store nobody needs is not made')
    look.no(P.moved(P.STUDIO_MARK))
    look.eq(store.get_prompt(), {'text': store.default_prompt(), 'custom': False})
    look.said(t, "where there is nothing to move nothing is written")


@test("glosses: prompts: an empty file is taken away and makes no prompt")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text(' \n\t\n', encoding='utf-8')
    look.eq(store.move_prompt(), None)
    look.no(me.file.exists())
    look.eq((P.all_of(), P.moved(P.STUDIO_MARK)), ([], True))
    look.said(t, "an empty file is taken away and makes no prompt")


@test("glosses: prompts: until it moves the old routes read the file as they always did")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('Before the move.', encoding='utf-8')
    look.eq(store.get_prompt(), {'text': 'Before the move.', 'custom': True})
    t.eq(bool(os.path.exists(P.STORE)), False, 'reading is not moving')
    look.said(t, "until it moves the old routes read the file as they always did")


@test("glosses: prompts: a store that cannot be written leaves the file for the next start")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('Mine.', encoding='utf-8')
    with mock.patch.object(P, '_write', side_effect=PermissionError(13, 'Permission denied')):
        look.refused(PermissionError, store.move_prompt)
    look.ok(me.file.exists())
    look.no(P.moved(P.STUDIO_MARK))
    t.eq(store.get_prompt()['text'], 'Mine.', 'and the studio still has it')
    t.eq(store.move_prompt()['text'], 'Mine.', 'and the next start moves it')
    look.said(t, "a store that cannot be written leaves the file for the next start")


@test("glosses: prompts: a prompt by that name already is not written over")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    P.save(mine('studio-doc', name='my studio prompt (from before a0.4.2)', text="Somebody else's."))
    me.file.write_text('Mine.', encoding='utf-8')
    made = store.move_prompt()
    look.eq(made['name'], 'my studio prompt (from before a0.4.2) (2)')
    look.eq(sorted((p['text'] for p in P.all_of())), ['Mine.', "Somebody else's."])
    look.eq(store.get_prompt()['text'], 'Mine.')
    look.said(t, "a prompt by that name already is not written over")


@test("glosses: prompts: the start of the studio does it and says so")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('Mine.', encoding='utf-8')
    said = io.StringIO()
    with mock.patch.object(store, 'follow_renames'), mock.patch.object(store, 'migrate_once', return_value=None), mock.patch('sys.stdout', said):
        studio_server.migrate_library()
        studio_server.migrate_library()
    look.eq([p['text'] for p in P.all_of()], ['Mine.'])
    look.eq(said.getvalue().count('is now one of your prompts'), 1)
    look.has('my studio prompt (from before a0.4.2)', said.getvalue())
    look.said(t, "the start of the studio does it and says so")


@test("glosses: prompts: a start that cannot move it says so and still starts")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('Mine.', encoding='utf-8')
    said = io.StringIO()
    with mock.patch.object(store, 'follow_renames'), mock.patch.object(store, 'migrate_once', return_value=None), mock.patch.object(P, '_write', side_effect=PermissionError(13, 'Permission denied')), mock.patch('sys.stdout', said):
        studio_server.migrate_library()
    look.has('could not be moved into your prompts', said.getvalue())
    look.said(t, "a start that cannot move it says so and still starts")


@test("glosses: prompts: the old routes go on working on the prompt that was moved")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('My studio rules.', encoding='utf-8')
    store.move_prompt()
    h = Handler(query={'target': ['fa'], 'prompt': [P.STUDIO_ID]})
    studio_server.api_prompt_get(h)
    look.eq((h.answer['custom']['name'], h.answer['text']), (P.STUDIO_NAME, 'My studio rules.'))
    look.ok(h.answer['prompt'].startswith(K.version_line('studio-doc', 'fa', None, None, P.STUDIO_NAME)))
    studio_server.api_prompt_put(Handler({'text': 'Changed.'}))
    t.eq([p['text'] for p in P.all_of()], ['Changed.'], 'the one prompt, changed in the store')
    look.eq(P.all_of()[0]['id'], P.STUDIO_ID)
    h = Handler(query={'target': ['fa'], 'prompt': [P.STUDIO_ID]})
    studio_server.api_prompt_get(h)
    look.eq((h.answer['custom']['name'], h.answer['text']), (P.STUDIO_NAME, 'Changed.'))
    studio_server.api_prompt_delete(h)
    look.no(h.answer['custom'])
    t.eq(P.all_of(), [], "reset is the old route's word for taking it away")
    t.eq(bool(me.file.exists()), False, 'and the file did not come back')
    look.said(t, "the old routes go on working on the prompt that was moved")


@test("glosses: prompts: the old save route makes the prompt where there was none and refuses an empty one in words")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    studio_server.api_prompt_put(Handler({'text': 'Fresh.'}))
    look.eq([(p['name'], p['kind'], p['text']) for p in P.all_of()], [('my studio prompt (from before a0.4.2)', 'replace', 'Fresh.')])
    t.eq(bool(me.file.exists()), False, 'the file is not written any more')
    cm = look.refused(store.StoreError, studio_server.api_prompt_put, Handler({'text': '  '}))
    look.has('no words in it', str(cm))
    look.eq([p['text'] for p in P.all_of()], ['Fresh.'])
    look.said(t, "the old save route makes the prompt where there was none and refuses an empty one in words")


@test("glosses: prompts: saving over a file the move has not reached moves it first")
def _(t):
    me = TheStudiosOldPrompt(t)
    look = me.look
    me.file.write_text('Old.', encoding='utf-8')
    studio_server.api_prompt_put(Handler({'text': 'New.'}))
    look.no(me.file.exists())
    look.eq([p['text'] for p in P.all_of()], ['New.'])
    look.ok(P.moved(P.STUDIO_MARK))
    look.said(t, "saving over a file the move has not reached moves it first")


# The routes the studio run alone has for the prompts (markdown/app/server.py).


class TheStudiosOwnRoutes(Stored):

    def way(self, method, path):
        for m, pattern, fn in studio_server.ROUTES:
            if m == method and re.match(pattern, path):
                return (fn, re.match(pattern, path).groups())
        raise AssertionError('the studio has no route %s %s' % (method, path))

    def call(self, method, path, body=None, query=None):
        fn, args = self.way(method, path)
        h = Handler(body, query)
        fn(h, *args)
        return h


@test("glosses: prompts: every route of the toolbox is the studios too")
def _(t):
    me = TheStudiosOwnRoutes(t)
    look = me.look
    import settingspage
    theirs = {r.rsplit('/', 1)[1] for r in settingspage.ROUTES if r.startswith('/settings/api/prompts/')}
    for what in sorted(theirs - {'export'}):
        look.eq(me.way('POST', '/api/prompts/' + what)[1], (what,))
    me.way('GET', '/api/prompts/export')
    look.refused(AssertionError, me.way, 'POST', '/api/prompts/nothing')
    look.said(t, "every route of the toolbox is the studios too")


@test("glosses: prompts: they are the one module answering for both")
def _(t):
    me = TheStudiosOwnRoutes(t)
    look = me.look
    h = me.call('POST', '/api/prompts/save', mine('video-region', name='one'))
    look.eq((h.status, h.answer['ok']), (200, True))
    pid = h.answer['prompt']['id']
    h = me.call('POST', '/api/prompts/list', {'surface': 'video-region', 'lang': 'fa'})
    look.eq([p['id'] for p in h.answer['prompts']], [pid])
    look.eq(P.api('list', {'surface': 'video-region', 'lang': 'fa'})[1], h.answer)
    h = me.call('GET', '/api/prompts/export', query={'id': [pid]})
    ctype, extra = h.answer
    look.eq((h.status, ctype), (200, 'application/json; charset=utf-8'))
    look.has("filename*=UTF-8''one.parseh-prompt.json", extra['Content-Disposition'])
    look.eq(json.loads(h.raw)['prompt']['name'], 'one')
    h = me.call('GET', '/api/prompts/export', query={'id': ['pgone0000']})
    look.eq((h.status, h.answer['ok']), (404, False))
    h = me.call('POST', '/api/prompts/delete', {'id': pid})
    look.eq((h.status, P.all_of()), (200, []))
    h = me.call('POST', '/api/prompts/delete', {'id': pid})
    look.eq(h.status, 404)
    look.said(t, "they are the one module answering for both")


# For every place Parseh reads an answer back: the answer contract and the data
#     that follow a person's text are Parseh's, word for word, so an answer to a
#     prompt of yours lands exactly as one to Parseh's own (brief 10.1, W5).


class AnAnswerLandsAsOneToParsehsOwn(Stored):

    def __init__(self, t):
        super().__init__(t)
        self.td = str(self.tmp / 'stretches')
        os.makedirs(self.td, exist_ok=True)

    def kinds(self, surface, text=MINE):
        """One prompt of yours of each kind, for this place -> [(kind, id)]."""
        return [(kind, P.save(mine(surface, name='my ' + kind, kind=kind, text=P.parseh(surface)['text'] + '\n' + text if kind == 'replace' else text))['id']) for kind in P.KINDS]

    def held_the_same(self, own, made, kind, text=MINE):
        """`made` is `own` with the person's text: their words where Parseh's instructions
        were, and everything after them Parseh's own, word for word."""
        self.t.eq(made.contract, own.contract, "the answer contract is Parseh's")
        self.t.eq(made.data, own.data, 'and the data')
        self.look.ok(made.contract)
        self.look.has(text, made.instructions)
        if kind == 'added':
            self.t.ok(made.instructions.startswith(own.instructions), "after Parseh's instructions")
            self.look.ok(made.instructions.endswith('\n\n' + text))
        else:
            self.t.ok(made.instructions != own.instructions, 'in place of them')
        order = [made.text.find(x) for x in (made.instructions, made.contract) if x]
        self.t.eq(order, sorted(order), "and in the kit's order")

    def stretch(self, surface, x, door, yours):
        units = (lambda: GR._book_units(x.d, x.first, x.last)[:2]) if door == 'book' else lambda: GR._video_units(x.d, x.frm, x.to)[:2]
        reports, mode = ([], GR._mode(False, False))
        for kind, pid in [(None, None)] + yours:
            x.delete()
            r = x.prompt(prompt=pid)
            ctx, us = units()
            own = GR.assembled(ctx, us, mode)[0]
            if pid:
                chosen = P.resolve(surface, pid, ctx['L'])
                made = GR.assembled(ctx, us, mode, chosen.instructions, chosen.name)[0]
                self.held_the_same(own, made, kind)
                self.look.eq(r['prompt'], made.text)
                self.look.eq(r['prompt'].split('\n')[0], K.version_line(surface, ctx['L'], ctx['G'], None, 'my ' + kind))
                self.look.ok(r['prompt'].split('\n')[0].endswith(' · custom: my ' + kind))
                self.look.eq(r['custom'], {'id': pid, 'name': 'my ' + kind, 'kind': kind})
            else:
                self.look.lacks('custom', r)
                self.look.lacks('custom:', r['prompt'].split('\n')[0])
                self.look.eq(r['prompt'], own.text)
            doc = TG.data_of(r['prompt'])
            if door == 'book':
                (u, j, c), = [t for t in TG.todos(doc, 'sentences') if t[2]['fa'] == x.recs()[x.k]['fa']]
            else:
                u, j, c = x.todo(doc)
            c.pop('todo')
            c.update(x.old)
            a = x.apply(doc)
            self.look.eq((a['filled'], a['dropped'], a['kept']), (1, [], []))
            self.look.eq(TG.snap(x.d), x.before)
            reports.append(a)
        self.t.eq(reports[1], reports[0], "an answer to a prompt added to Parseh's lands as one to Parseh's")
        self.t.eq(reports[2], reports[0], 'and to one in place of it')

    def every_video(self, check):
        """check(dir, meta) for each language's fixture video, a subtest each."""
        for vj in TG.VIDEOS:
            with open(vj, encoding='utf-8') as f:
                check(os.path.dirname(vj), json.load(f))

    def a_video_from_its_transcript(self, d, meta, yours):
        vid, code, gloss = (os.path.basename(d), meta['language'], meta.get('gloss') or 'en')
        with open(os.path.join(d, 'parts', '01.json'), encoding='utf-8') as f:
            parts = json.load(f)
        answer = '```json\n%s\n```' % json.dumps({'video': {'level': 'beginner'}, 'captions': [{'i': i, 'start': p['start'], 'chunks': p['chunks']} for i, p in enumerate(parts)]}, ensure_ascii=False)
        with open(os.path.join(d, 'transcript.txt'), encoding='utf-8') as f:
            transcript = f.read()
        L, G = (languages.get(code), languages.gloss(gloss))
        caps = ytpages.parse_transcript_text(ytpages.as_transcript(transcript), L)
        self.clean_shelf()
        own = ytpages.assembled_full(vid, {}, caps, None, L, G)
        body = {'url': vid, 'lang': code, 'gloss': gloss, 'transcript': transcript}
        wrote = []
        for kind, pid in [(None, None)] + yours:
            h = ytpages_handler(dict(body, prompt=pid))
            ytpages.api_prepare(h)
            self.look.eq(h.status, 200)
            if pid:
                chosen = P.resolve('video-new', pid, L)
                made = ytpages.assembled_full(vid, {}, caps, None, L, G, chosen.instructions, chosen.name)
                self.held_the_same(own, made, kind)
                self.look.eq(h.sent['prompt'], made.text)
                self.look.eq(h.sent['prompt'].split('\n')[0], K.version_line('video-new', L, G, None, 'my ' + kind))
                self.look.eq(h.sent['custom'], {'id': pid, 'name': 'my ' + kind, 'kind': kind})
            else:
                self.look.eq(h.sent['prompt'], own.text)
                self.look.eq(h.sent['custom'], None)
            h = ytpages_handler(dict(body, answer=answer))
            ytpages.api_add(h)
            self.look.eq((h.status, h.sent.get('ok')), (200, True))
            wrote.append(TG.snap(self.videos))
            self.clean_shelf()
        self.look.eq(wrote[1], wrote[0])
        self.t.eq(wrote[2], wrote[0], 'the video the answer makes does not depend on who asked')

    def clean_shelf(self):
        shutil.rmtree(self.videos, ignore_errors=True)
        os.makedirs(self.videos, exist_ok=True)

    def a_tidied_transcript(self, d, meta, yours):
        code = meta['language']
        L = languages.get(code)
        with open(os.path.join(d, 'transcript.txt'), encoding='utf-8') as f:
            transcript = f.read()
        caps = ytpages.parse_transcript_text(ytpages.as_transcript(transcript), L)
        own = tidier.assembled(caps, code)
        tidy_answer = CA.transcript_text([dict(c, text=c['text'] + '.') for c in caps if not c.get('plain')])
        back = []
        for kind, pid in [(None, None)] + yours:
            h = ytpages_handler({'transcript': transcript, 'lang': code, 'prompt': pid or True})
            ytpages.api_transcript(h)
            self.look.eq(h.status, 200)
            if pid:
                chosen = P.resolve('transcript-tidy', pid, L)
                made = tidier.assembled(caps, code, chosen.instructions, chosen.name)
                self.held_the_same(own, made, kind)
                self.look.eq(h.sent['prompt'], made.text)
                self.look.eq(h.sent['prompt'].split('\n')[0], K.version_line('transcript-tidy', L, None, None, 'my ' + kind))
                self.look.eq(h.sent['custom'], {'id': pid, 'name': 'my ' + kind, 'kind': kind})
            else:
                self.look.eq((h.sent['prompt'], 'custom' in h.sent), (own.text, False))
            h = ytpages_handler({'transcript': tidy_answer, 'lang': code})
            ytpages.api_transcript(h)
            self.look.eq(h.status, 200)
            back.append(h.sent['captions'])
        self.look.eq(back[1], back[0])
        self.look.eq(back[2], back[0])


@test("glosses: prompts: a stretch of a book or a video in every language")
def _(t):
    me = AnAnswerLandsAsOneToParsehsOwn(t)
    look = me.look
    for surface, fixtures, thing, door in (('book-region', TG.BOOKS, TG.Book, 'book'), ('video-region', TG.VIDEOS, TG.Video, 'video')):
        yours = me.kinds(surface)
        for fx in fixtures:
            me.stretch(surface, thing(me.td, fx), door, yours)
    look.said(t, "a stretch of a book or a video in every language")


@test("glosses: prompts: a video from its transcript the add pages check takes the same answer in every language")
def _(t):
    me = AnAnswerLandsAsOneToParsehsOwn(t)
    look = me.look
    me.videos = os.path.join(me.td, 'videos')
    ytpages._run = merged                       # the tool that merges the parts runs in this process, as in the app
    ytpages.VIDEOS, ytpages.oembed = (me.videos, lambda vid: {})
    yours = me.kinds('video-new')
    me.every_video(lambda d, meta: me.a_video_from_its_transcript(d, meta, yours))
    look.said(t, "a video from its transcript the add pages check takes the same answer in every language")


@test("glosses: prompts: the tidied transcript goes back into the box by the same door in every language")
def _(t):
    me = AnAnswerLandsAsOneToParsehsOwn(t)
    look = me.look
    yours = me.kinds('transcript-tidy')
    me.every_video(lambda d, meta: me.a_tidied_transcript(d, meta, yours))
    look.said(t, "the tidied transcript goes back into the box by the same door in every language")


@test("glosses: prompts: the studios two take the answer by the contract the kit locks")
def _(t):
    me = AnAnswerLandsAsOneToParsehsOwn(t)
    look = me.look
    answer = 'Here it is:\n```markdown\n---\ntitle: T\ntarget: fa\n---\n\n## سلام\n```\nAnything else?'
    for surface in ('studio-doc', 'studio-exercises'):
        flags = P._flags(surface)
        own = K.assemble(surface, 'fa', flags=flags)
        for kind, pid in me.kinds(surface):
            chosen = P.resolve(surface, pid, 'fa')
            made = K.assemble(surface, 'fa', flags=flags, instructions=chosen.instructions, custom=chosen.name)
            me.held_the_same(own, made, kind)
            look.ok(made.text.split('\n')[0].endswith(' · custom: my ' + kind))
    t.eq(store.extract_markdown(answer), '---\ntitle: T\ntarget: fa\n---\n\n## سلام\n', "the studio's door reads the document out of the fence, whoever asked")
    look.said(t, "the studios two take the answer by the contract the kit locks")


@test("glosses: prompts: ask and a book from scratch are wholly the persons when they say so")
def _(t):
    me = AnAnswerLandsAsOneToParsehsOwn(t)
    look = me.look
    for surface in ('ask', 'book-new'):
        (_a, added), (_r, replaced) = me.kinds(surface)
        whole = P.parseh(surface)['text']
        look.eq(P.instructions_for(surface, replaced), whole + '\n' + MINE)
        look.eq(P.instructions_for(surface, added), whole + '\n\n' + MINE)
        look.no(P.parseh(surface)['locked'])
    look.said(t, "ask and a book from scratch are wholly the persons when they say so")


# The real server: Settings' page and routes, the studio's copy of them, a device
#     let in over the Wi-Fi, a request from another site, and `prompt=<id>` on the doors
#     that hand a prompt out.


class TheRoutes(Stored):

    def __init__(self, t):
        super().__init__(t)
        self.door = t.door()
        self.look = Look()
        root = self.door.tree / 'root'
        shutil.copytree(FIX / 'books' / 'persian' / 'mini-fa', root / 'books' / 'persian' / 'mini-fa', ignore=shutil.ignore_patterns('reader'))
        shutil.copytree(PERSIAN_VIDEO, root / 'youtube' / 'videos' / 'persian' / 'fA6bK2mQ8sT')
        ytpages.oembed = lambda vid: {}

    def ask(self, method, path, body=None, headers=None):
        return answer(wire(self.door.serve.Handler, method, path, body, headers))

    def make(self, **more):
        status, got, _ = self.ask('POST', '/settings/api/prompts/save', mine('video-region', **more))
        self.look.eq((status, got.get('ok')), (200, True))
        return got['prompt']


@test("glosses: prompts: the store the routes write is this tests and not the computers")
def _(t):
    me = TheRoutes(t)
    look = me.look
    look.ok(P.STORE.startswith(str(me.tmp)))
    me.make()
    look.ok(os.path.exists(P.STORE))
    look.said(t, "the store the routes write is this tests and not the computers")


@test("glosses: prompts: the page is a door of settings open from the computer and a phone")
def _(t):
    me = TheRoutes(t)
    look = me.look
    for who in ('the computer', 'a phone let in over the Wi-Fi'):
        if 'phone' in who:
            scene.LOADED['settings'].let_in()
        me.make(name='British spellings ' + who[:3])
        status, page, r = me.ask('GET', '/settings/prompts/')
        look.eq(status, 200)
        look.has('text/html', r.headers.get('content-type'))
        state = json.loads(re.search('<script id="pr-state" type="application/json">(.*?)</script>', page, re.S).group(1))
        look.ok(state['ok'])
        look.has('British spellings', ' '.join((p['name'] for p in state['prompts'])))
        look.eq(state['may'], {'prompts.save': True, 'prompts.delete': True})
        look.has('any device let in', page)
        t.ok('href="/settings/prompts/" aria-current="page"' in page, "one of Settings' doors")
        look.has('data-mobile-page', page)
        t.ok('class="lockline"' not in page, 'no lock line and no dead button on this door')
        t.ok('<span class="gate open">' in page.split('<h1 class="idx">', 1)[1].split('</p>', 1)[0], 'its own pill says any device let in')
        status, hub, _ = me.ask('GET', '/settings/')
        look.has('<a class="door" href="/settings/prompts/">', hub)
        status, _, r = me.ask('GET', '/settings/prompts')
        look.eq((status, r.headers.get('location').endswith('/settings/prompts/')), (302, True))
        t.eq(me.ask('POST', '/settings/prompts/', {})[0], 405, 'a page is not posted to')
    look.said(t, "the page is a door of settings open from the computer and a phone")


@test("glosses: prompts: what a person wrote cannot end the pages script or add a tag")
def _(t):
    me = TheRoutes(t)
    look = me.look
    nasty = {'name': 'a & <b>x</b>', 'text': 'Say "hi" & </script><script>alert(1)</script> and <img src=x>'}
    me.make(**nasty)
    status, page, _ = me.ask('GET', '/settings/prompts/')
    look.eq(status, 200)
    t.ok('</script><script>alert(1)' not in page, 'inside the script, only `</` could end it')
    state = json.loads(re.search('<script id="pr-state" type="application/json">(.*?)</script>', page, re.S).group(1).replace('<\\/', '</'))
    t.eq((state['prompts'][0]['name'], state['prompts'][0]['text']), (nasty['name'], nasty['text']), 'read back as it was written, whatever it holds')
    look.said(t, "what a person wrote cannot end the pages script or add a tag")


@test("glosses: prompts: a device let in may do all of it and the computer sees what it wrote")
def _(t):
    me = TheRoutes(t)
    look = me.look
    scene.LOADED['settings'].let_in()
    made = me.make(name='from a phone')
    status, got, _ = me.ask('POST', '/settings/api/prompts/save', dict(mine('video-region'), id=made['id'], name='renamed', text='Changed.'))
    look.eq((status, got['prompt']['name'], got['prompt']['text']), (200, 'renamed', 'Changed.'))
    status, got, _ = me.ask('POST', '/settings/api/prompts/get', {'id': made['id']})
    look.eq((status, got['prompt']['text'], got['verdict']), (200, 'Changed.', None))
    status, got, _ = me.ask('POST', '/settings/api/prompts/parseh', {'surface': 'video-region'})
    look.eq((status, got['surface'], got['locked']), (200, 'video-region', True))
    status, got, _ = me.ask('POST', '/settings/api/prompts/state', {})
    look.eq([p['name'] for p in got['prompts']], ['renamed'])
    status, got, _ = me.ask('POST', '/settings/api/prompts/delete', {'id': made['id']})
    look.eq((status, got['ok'], P.all_of()), (200, True, []))
    status, got, _ = me.ask('POST', '/settings/api/prompts/delete', {'id': made['id']})
    look.eq(status, 404)
    look.has('there is no prompt of yours with that id', got['error'])
    look.said(t, "a device let in may do all of it and the computer sees what it wrote")


@test("glosses: prompts: a route is a post and the export a get")
def _(t):
    me = TheRoutes(t)
    look = me.look
    made = me.make()
    for what in ('state', 'list', 'get', 'parseh', 'save', 'uptodate', 'import', 'delete'):
        look.eq(me.ask('GET', '/settings/api/prompts/' + what)[0], 405)
    look.eq(me.ask('POST', '/settings/api/prompts/export', {'id': made['id']})[0], 405)
    t.eq(me.ask('POST', '/settings/api/prompts/nothing', {})[0], 404, 'a route nobody wrote down')
    look.said(t, "a route is a post and the export a get")


@test("glosses: prompts: the export is a file that comes back in")
def _(t):
    me = TheRoutes(t)
    look = me.look
    made = me.make(name='British spellings')
    status, got, r = me.ask('GET', '/settings/api/prompts/export?id=' + made['id'])
    look.eq(status, 200)
    look.eq(r.headers.get('content-type'), 'application/json; charset=utf-8')
    look.has("attachment; filename*=UTF-8''British-spellings.parseh-prompt.json", r.headers.get('content-disposition'))
    look.eq(got['format'], P.EXPORT_FORMAT)
    status, back, _ = me.ask('POST', '/settings/api/prompts/import', {'data': json.dumps(got)})
    look.eq((status, back['prompt']['name'], back['renamed_from']), (200, 'British spellings (2)', 'British spellings'))
    status, gone, _ = me.ask('GET', '/settings/api/prompts/export?id=pgone0000')
    look.eq((status, gone['ok']), (404, False))
    look.said(t, "the export is a file that comes back in")


@test("glosses: prompts: a request from another site is refused and writes nothing")
def _(t):
    me = TheRoutes(t)
    look = me.look
    made = me.make(name='mine')
    body = {'data': json.dumps(json.loads(P.export_bytes(made['id'])))}
    before = Path(P.STORE).read_bytes()
    foreign = ({'Sec-Fetch-Site': 'cross-site'}, {'Sec-Fetch-Site': 'same-site'}, {'Origin': 'https://evil.example'}, {'Origin': 'null'})
    for prefix in ('/settings/api/prompts/', '/studio/api/prompts/'):
        for what, sent in (('save', mine('video-region', name='planted')), ('uptodate', {'id': made['id']}), ('import', body), ('delete', {'id': made['id']})):
            for headers in foreign:
                status, got, _ = me.ask('POST', prefix + what, sent, headers)
                look.eq((status, got['ok']), (403, False))
                t.eq(Path(P.STORE).read_bytes(), before, 'nothing was written')
    look.eq([p['name'] for p in P.all_of()], ['mine'])
    for headers in ({'Sec-Fetch-Site': 'same-origin'}, {'Sec-Fetch-Site': 'none'}, {}):
        status, got, _ = me.ask('POST', '/settings/api/prompts/list', {'surface': 'video-region'}, headers)
        look.eq((status, got['ok']), (200, True))
    look.said(t, "a request from another site is refused and writes nothing")


@test("glosses: prompts: the studios copy of the routes answers under its prefix and is the same store")
def _(t):
    me = TheRoutes(t)
    look = me.look
    status, got, _ = me.ask('POST', '/studio/api/prompts/save', mine('studio-doc', name='from the studio'))
    look.eq((status, got['ok']), (200, True))
    pid = got['prompt']['id']
    status, got, _ = me.ask('POST', '/settings/api/prompts/list', {'surface': 'studio-doc', 'lang': 'fa'})
    t.eq([p['id'] for p in got['prompts']], [pid], 'one store, two doors')
    status, got, r = me.ask('GET', '/studio/api/prompts/export?id=' + pid)
    look.eq((status, got['prompt']['name']), (200, 'from the studio'))
    status, got, _ = me.ask('POST', '/studio/api/prompts/parseh', {'surface': 'studio-doc'})
    look.eq((status, got['locked'], got['surface']), (200, True, 'studio-doc'))
    status, got, _ = me.ask('POST', '/studio/api/prompts/delete', {'id': pid})
    look.eq((status, P.all_of()), (200, []))
    status, got, _ = me.ask('POST', '/studio/api/prompts/nothing', {})
    look.eq(status, 404)
    look.said(t, "the studios copy of the routes answers under its prefix and is the same store")


@test("glosses: prompts: the add pages prepare takes a prompt by its id")
def _(t):
    me = TheRoutes(t)
    look = me.look
    transcript = (PERSIAN_VIDEO / 'transcript.txt').read_text(encoding='utf-8')
    ask = lambda **more: me.ask('POST', '/youtube/api/prepare', dict({'url': 'fA6bK2mQ8sT', 'lang': 'fa', 'gloss': 'en', 'transcript': transcript}, **more))
    added = me.ask('POST', '/settings/api/prompts/save', mine('video-new', name='mine', text='Never gloss names.'))[1]['prompt']
    status, got, _ = ask()
    look.eq((status, got['custom']), (200, None))
    own = got['prompt']
    status, got, _ = ask(prompt=added['id'])
    look.eq(status, 200)
    look.eq(got['custom'], {'id': added['id'], 'name': 'mine', 'kind': 'added'})
    look.has('Never gloss names.', got['prompt'])
    look.eq(got['prompt'].split('\n')[0], K.version_line('video-new', 'fa', 'en', None, 'mine'))
    look.ok(got['prompt'].split('\n')[0].endswith(' · fa → en · %s · no marks · custom: mine' % version.VERSION))
    look.ok(got['prompt'].split('\n\n', 1)[1].startswith(own.split('\n\n', 1)[1][:400]))
    other = me.make(name='not for this')
    status, got, _ = ask(prompt=other['id'])
    look.eq((status, got['ok']), (400, False))
    look.has('is a prompt for a stretch of a video, glossed by an LLM, and this asks for a video from its transcript', got['error'])
    status, got, _ = ask(prompt='pgone0000')
    look.eq((status, got['ok']), (404, False))
    status, got, _ = ask(prompt='mine')
    t.eq(status, 404, 'a name is not an id')
    status, got, _ = ask(prompt=7)
    look.eq(status, 400)
    look.said(t, "the add pages prepare takes a prompt by its id")


@test("glosses: prompts: the tidys prompt is true for parsehs and an id for a persons")
def _(t):
    me = TheRoutes(t)
    look = me.look
    transcript = (PERSIAN_VIDEO / 'transcript.txt').read_text(encoding='utf-8')
    ask = lambda asked: me.ask('POST', '/youtube/api/transcript', {'transcript': transcript, 'lang': 'fa', 'prompt': asked})
    made = me.ask('POST', '/settings/api/prompts/save', mine('transcript-tidy', name='tidy mine', kind='replace', text='Tidy it your way.'))[1]['prompt']
    status, got, _ = ask(True)
    look.eq((status, 'custom' in got), (200, False))
    look.has('WHAT TO GIVE BACK', got['prompt'])
    status, got, _ = ask(made['id'])
    look.eq((status, got['custom']['kind']), (200, 'replace'))
    look.has('Tidy it your way.', got['prompt'])
    t.ok('THE RULES, in the order they matter' not in got['prompt'], "in place of Parseh's rules")
    t.ok('WHAT TO GIVE BACK' in got['prompt'], "and Parseh's contract stays")
    t.ok('THE TRANSCRIPT:' in got['prompt'], 'and the transcript')
    status, got, _ = ask('pgone0000')
    look.eq((status, got['ok']), (404, False))
    look.said(t, "the tidys prompt is true for parsehs and an id for a persons")


@test("glosses: prompts: a stretch of a video and of a book take a prompt by its id")
def _(t):
    me = TheRoutes(t)
    look = me.look
    pid = me.make(name='never names', text='Never gloss names.', languages=['fa'])['id']
    book = me.ask('POST', '/settings/api/prompts/save', mine('book-region', name='for books', text='Say it short.'))[1]['prompt']
    routes = (('/youtube/api/region/prompt', 'video-region', {'video': 'fA6bK2mQ8sT', 'from': 0, 'to': 3}, pid), ('/books/persian/mini-fa/__region/prompt', 'book-region', {'first': 0, 'last': 5}, book['id']))
    for path, surface, area, mine_ in routes:
        status, own, _ = me.ask('POST', path, dict(area, regloss=True))
        look.eq((status, own['ok'], 'custom' in own), (200, True, False))
        status, got, _ = me.ask('POST', path, dict(area, regloss=True, prompt=mine_))
        look.eq((status, got['ok']), (200, True))
        look.eq(got['custom']['id'], mine_)
        first = got['prompt'].split('\n')[0]
        look.ok(first.startswith('Parseh prompt · %s · fa → en · %s · re-gloss · no marks · custom: ' % (surface, version.VERSION)))
        t.eq(got['prompt'].split('\n\n', 2)[2].split('\n## What you answer')[1:], own['prompt'].split('\n\n', 2)[2].split('\n## What you answer')[1:], "the contract and the data are Parseh's")
        status, bad, _ = me.ask('POST', path, dict(area, prompt=book['id'] if surface == 'video-region' else pid))
        look.eq((status, bad['ok']), (400, False))
        look.has('is a prompt for', bad['error'])
        status, bad, _ = me.ask('POST', path, dict(area, prompt='pgone0000'))
        look.eq((status, bad['ok']), (404, False))
    look.said(t, "a stretch of a video and of a book take a prompt by its id")


@test("glosses: prompts: a prompt for one language is refused for another in words")
def _(t):
    me = TheRoutes(t)
    look = me.look
    it = me.make(name='italian only', languages=['it'])
    status, got, _ = me.ask('POST', '/youtube/api/region/prompt', {'video': 'fA6bK2mQ8sT', 'from': 0, 'to': 3, 'prompt': it['id']})
    look.eq((status, got['ok']), (400, False))
    look.has('italian only is a prompt for Italian (it) only, and this is Persian (fa)', got['error'])
    look.said(t, "a prompt for one language is refused for another in words")


@test("glosses: prompts: a prompt that names what parseh no longer fills in says so where it is used")
def _(t):
    me = TheRoutes(t)
    look = me.look
    transcript = (PERSIAN_VIDEO / 'transcript.txt').read_text(encoding='utf-8')
    made = {surface: me.ask('POST', '/settings/api/prompts/save', mine(surface, name='old rules'))[1]['prompt']['id'] for surface in ('video-region', 'video-new', 'transcript-tidy')}
    doc = json.loads(Path(P.STORE).read_text(encoding='utf-8'))
    for p in doc['prompts']:
        p['text'] = 'Use {{A_NAME_THAT_WENT}} well.'
    Path(P.STORE).write_text(json.dumps(doc), encoding='utf-8')
    doors = (('/youtube/api/region/prompt', {'video': 'fA6bK2mQ8sT', 'from': 0, 'to': 3}, 'video-region'), ('/youtube/api/prepare', {'url': 'fA6bK2mQ8sT', 'lang': 'fa', 'gloss': 'en', 'transcript': transcript}, 'video-new'), ('/youtube/api/transcript', {'transcript': transcript, 'lang': 'fa'}, 'transcript-tidy'))
    for path, body, surface in doors:
        status, got, _ = me.ask('POST', path, dict(body, prompt=made[surface]))
        look.eq((status, got['ok']), (400, False))
        look.has('your prompt old rules could not be made: it names {{A_NAME_THAT_WENT}}, which this Parseh does not fill in there', got['error'])
        look.has('Open it from the prompt menu beside the copy button and save it again', got['error'])
        t.ok('bug' not in got['error'], "the words of a person's prompt, not of a template's")
    status, got, _ = me.ask('POST', '/settings/api/prompts/save', dict(mine('video-region'), id=made['video-region'], text='Use {{A_NAME_THAT_WENT}} well.'))
    look.eq(status, 400)
    look.has('{{A_NAME_THAT_WENT}} is not something Parseh fills in', got['error'])
    status, got, _ = me.ask('POST', '/youtube/api/region/prompt', {'video': 'fA6bK2mQ8sT', 'from': 0, 'to': 3})
    look.eq((status, got['ok']), (200, True))
    look.said(t, "a prompt that names what parseh no longer fills in says so where it is used")


# The studio run by itself (markdown/app/server.py's own handler and its own check of
#     another site): the same routes, over real HTTP, on the same store.


class TheStudioOnItsOwn(Stored):

    def ask(self, method, path, body=None, headers=None):
        """The studio's own handler."""
        return answer(wire(studio_server.Handler, method, path, body, headers))


@test("glosses: prompts: the routes answer and share the store with the toolbox")
def _(t):
    me = TheStudioOnItsOwn(t)
    look = me.look
    status, got, _ = me.ask('POST', '/api/prompts/save', mine('studio-doc', name='from the studio alone'))
    look.eq((status, got['ok']), (200, True))
    pid = got['prompt']['id']
    t.eq([p['id'] for p in P.all_of()], [pid], 'the store the toolbox reads')
    status, got, _ = me.ask('POST', '/api/prompts/list', {'surface': 'studio-doc', 'lang': 'fa'})
    look.eq([p['name'] for p in got['prompts']], ['from the studio alone'])
    status, got, _ = me.ask('POST', '/api/prompts/parseh', {'surface': 'studio-doc'})
    look.eq((status, got['surface'], got['locked']), (200, 'studio-doc', True))
    status, got, r = me.ask('GET', '/api/prompts/export?id=' + pid)
    look.eq((status, got['format']), (200, P.EXPORT_FORMAT))
    look.has('from-the-studio-alone.parseh-prompt.json', r.headers.get('content-disposition'))
    status, got, _ = me.ask('POST', '/api/prompts/import', {'data': json.dumps(got)})
    look.eq((status, got['renamed_from']), (200, 'from the studio alone'))
    status, got, _ = me.ask('POST', '/api/prompts/delete', {'id': pid})
    look.eq((status, got['ok'], len(P.all_of())), (200, True, 1))
    look.eq(me.ask('POST', '/api/prompts/delete', {'id': pid})[0], 404)
    look.eq(me.ask('POST', '/api/prompts/nothing', {})[0], 404)
    look.said(t, "the routes answer and share the store with the toolbox")


@test("glosses: prompts: the studios own check refuses another site and nothing is written")
def _(t):
    me = TheStudioOnItsOwn(t)
    look = me.look
    made = P.save(mine('studio-doc', name='mine'))
    before = Path(P.STORE).read_bytes()
    for what, body in (('save', mine('ask', name='planted')), ('delete', {'id': made['id']}), ('uptodate', {'id': made['id']}), ('import', {'data': '{}'})):
        for headers in ({'Sec-Fetch-Site': 'cross-site'}, {'Origin': 'https://evil.example'}):
            status, got, _ = me.ask('POST', '/api/prompts/' + what, body, headers)
            look.eq((status, got['ok']), (403, False))
    look.eq(Path(P.STORE).read_bytes(), before)
    status, got, _ = me.ask('POST', '/api/prompts/list', {'surface': 'studio-doc'}, {'Sec-Fetch-Site': 'same-origin'})
    t.eq((status, got['ok']), (200, True), "and Parseh's own page is let through")
    look.said(t, "the studios own check refuses another site and nothing is written")


@test("glosses: prompts: the old prompt route answers from the store")
def _(t):
    me = TheStudioOnItsOwn(t)
    look = me.look
    with mock.patch.object(store, 'LIB', me.tmp / 'library'):
        (me.tmp / 'library').mkdir(exist_ok=True)
        P.set_studio_text('Kept in the store.')
        status, got, _ = me.ask('GET', '/api/prompt?target=fa')
        t.eq((status, got['custom'], got['text']), (200, False, 'Kept in the store.'), "the prompt is Parseh's own until the menu chooses another; the text is the old field")
        status, got, _ = me.ask('GET', '/api/prompt?target=fa&prompt=' + P.STUDIO_ID)
        look.eq((status, got['custom']['id']), (200, P.STUDIO_ID))
        look.has('Kept in the store.', got['prompt'])
    look.said(t, "the old prompt route answers from the store")
