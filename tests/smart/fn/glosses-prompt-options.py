# SPDX-License-Identifier: GPL-3.0-or-later
"""The options of a prompt (lib/promptkit.py OPTIONS, a0.4.2 lane T: brief 3.9 and 3.10): the scheme a
transliteration is written in -- the language's usual one, or IPA -- and whether a Persian or an
Arabic text is given its short vowels.

WHAT IS HELD here is the MECHANISM, built once for both: the table (what applies where, the defaults,
the words a request may use and the sentence that refuses the others), the flags a text may use, the
placeholders, the version line and the header of a skill's request, the fallback a language with no IPA
note of its own gets, and every door that hands a prompt out taking the choice -- the region doors of a
book and of a video, the add page's prepare and add, the studio's two routes, the book made in place --
and the book's or the video's own record of the scheme (`translit`, which is the default of every prompt
asked for afterwards, and which the checks written for the usual scheme step aside for).  The CONTENT of
an IPA note, language by language, is lane D2's: tests/test_prompts.py holds it as rows that wait for it.

A TEMPORARY TREE in every class that writes (tests/configguard.py watches the whole run).
"""
from pathlib import Path
from unittest import mock
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading

import bookmeta
import books
import door
from fn import test
import inproc
import glossregion as GR
import languages
import making
import network
import normalize_batch
import promptkit as K
import promptlab
import prompts as P
import scene
import server as studio_server
import store
import test_prompts as _sizes
import version
import ytpages

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


ROOT = door.ROOT


FIX = ROOT / "tests" / "fixtures"


V = version.VERSION


SURFACES = tuple(s for s in K.SURFACES if s in _sizes.MEASURED)


GLOSSED = ("video-new", "video-region", "book-region", "book-new")


STUDIO = ("studio-doc", "studio-exercises")


KINDS = {"book-region": "books", "video-region": "videos"}


def copy_of(kind, code, into):
    """A scratch copy of a language's fixture book or video -> its directory."""
    L = languages.get(code)
    top = FIX / kind / L.folder
    src = top / sorted(os.listdir(top))[0]
    dst = Path(into) / kind / L.folder / src.name
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
    return dst


def says(path, **fields):
    """book.json / video.json with these keys written (None takes one out)."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    for k, v in fields.items():
        if v is None:
            doc.pop(k, None)
        else:
            doc[k] = v
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class Handler(object):
    """What the studio's route functions ask of their handler, and no more."""

    def __init__(self, body=None, query=None):
        self.body, self.query, self.answer, self.status = body or {}, query or {}, None, 200

    def _json_body(self):
        return self.body

    def send_json(self, answer, code=200):
        self.answer, self.status = answer, code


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


# A prompt that depends on nothing of this machine: no video of the shelf for the example of a
#     video from scratch, no custom prompt of the studio's.


class Quiet:

    def __init__(self, t):
        self.t = t
        back(bookmeta, books, GR, languages, making, network, normalize_batch, K, promptlab, P, studio_server, store, version, ytpages, _sizes)
        t.door()
        for p in (mock.patch.object(ytpages, 'video_dirs', lambda: []), mock.patch.object(studio_server.store, 'get_prompt', lambda: {'text': studio_server.store.default_prompt(), 'custom': False})):
            p.start()
            pass


@test("glosses: a prompt's options: two options are registered in one table and nothing else names them by hand")
def _(t):
    look = Look()
    look.eq([o.name for o in K.OPTIONS], ['translit', 'marks'])
    look.eq([o.values for o in K.OPTIONS], [('classic', 'ipa'), ('nomarks', 'marks')])
    look.eq(sorted(K.option_flags('video-region', 'fa')), ['classic', 'ipa', 'marks', 'nomarks'])
    look.said(t, "two options are registered in one table and nothing else names them by hand")


@test("glosses: a prompt's options: what applies where is the surface and the languages record and never its code")
def _(t):
    look = Look()
    for surface in SURFACES:
        for code in languages.CODES:
            L = languages.get(code)
            got = K.resolve(surface, L)
            look.eq('translit' in got, surface in K.OPTIONS[0].surfaces and L.ipa != 'none')
            look.eq('marks' in got, surface in GLOSSED and bool(L.strip_range))
    look.eq(K.resolve('transcript-tidy', 'fa'), {})
    look.eq(K.resolve('ask', 'fa'), {})
    look.eq(K.resolve('studio-doc', 'fa'), {'translit': 'classic'})
    look.said(t, "what applies where is the surface and the languages record and never its code")


@test("glosses: a prompt's options: the defaults keep todays behaviour")
def _(t):
    look = Look()
    look.eq(K.resolve('book-new', 'fa'), {'translit': 'classic', 'marks': 'marks'})
    for surface in ('video-new', 'video-region', 'book-region'):
        look.eq(K.resolve(surface, 'ar'), {'translit': 'classic', 'marks': 'nomarks'})
    look.eq(K.resolve('video-region', 'it'), {'translit': 'classic'})
    look.said(t, "the defaults keep todays behaviour")


@test("glosses: a prompt's options: the registry says which language has what")
def _(t):
    look = Look()
    look.eq({c: languages.get(c).ipa for c in languages.CODES if languages.get(c).ipa != 'offered'}, {'en': 'usual', 'zh': 'none'})
    row = dict(languages.read_rows()[0]['it'], ipa='nonsense')
    t.eq(languages.Lang('it', row).ipa, 'offered', 'a word it does not know is no refusal of IPA')
    t.eq(languages.get('fa').strip('دَر'), 'در', 'the condition for the marks is `strip`')
    look.said(t, "the registry says which language has what")


@test("glosses: a prompt's options: a request is read in the words it may use and refused in words otherwise")
def _(t):
    look = Look()
    for given, want in (('ipa', 'ipa'), (' IPA ', 'ipa'), ('classic', 'classic'), ('usual', 'classic'), ('', None), (None, None)):
        look.eq(K.OPTIONS[0].parse(given), want)
    for given, want in (('marks', 'marks'), (True, 'marks'), ('1', 'marks'), ('on', 'marks'), ('YES', 'marks'), ('nomarks', 'nomarks'), (False, 'nomarks'), ('0', 'nomarks'), ('off', 'nomarks')):
        look.eq(K.OPTIONS[1].parse(given), want)
    e = look.refused(K.OptionError, K.resolve, 'video-region', 'fa', {'translit': 'klingon'})
    look.has("'klingon'", str(e))
    look.has('classic or ipa', str(e))
    e = look.refused(K.OptionError, K.resolve, 'video-region', 'fa', {'marks': 'maybe'})
    look.has('nomarks or marks', str(e))
    e = look.refused(K.OptionError, K.resolve, 'video-region', 'fa', {'colour': 'red'})
    look.has('is not an option of a prompt', str(e))
    look.ok(issubclass(K.OptionError, K.PromptError) and issubclass(K.PromptError, ValueError))
    look.said(t, "a request is read in the words it may use and refused in words otherwise")


@test("glosses: a prompt's options: a typo is refused even where the option does not apply")
def _(t):
    look = Look()
    look.refused(K.OptionError, K.resolve, 'video-region', 'it', {'marks': 'maybe'})
    look.refused(K.OptionError, K.resolve, 'transcript-tidy', 'fa', {'translit': 'klingon'})
    look.said(t, "a typo is refused even where the option does not apply")


@test("glosses: a prompt's options: an option that does not apply is left out and not refused")
def _(t):
    look = Look()
    look.eq(K.resolve('video-region', 'it', {'marks': '1', 'translit': 'ipa'}), {'translit': 'ipa'})
    look.eq(K.resolve('video-region', 'zh', {'translit': 'ipa', 'marks': '1'}), {})
    look.eq(K.resolve('transcript-tidy', 'fa', {'translit': 'ipa'}), {})
    look.eq(K.resolve('studio-doc', 'fa', {'marks': '1'}), {'translit': 'classic'})
    look.said(t, "an option that does not apply is left out and not refused")


@test("glosses: a prompt's options: the books or the videos own record is the default and a request wins")
def _(t):
    look = Look()
    facts = {'translit': 'ipa'}
    look.eq(K.resolve('video-region', 'fa', None, facts)['translit'], 'ipa')
    look.eq(K.resolve('video-region', 'fa', {'translit': 'classic'}, facts)['translit'], 'classic')
    look.eq(K.resolve('video-region', 'zh', None, facts), {})
    look.eq(K.resolve('video-region', 'fa', None, {'translit': 'klingon'})['translit'], 'classic')
    look.eq(K.resolve('video-region', 'fa', None, {'translit': None})['translit'], 'classic')
    look.said(t, "the books or the videos own record is the default and a request wins")


@test("glosses: a prompt's options: the flags follow the options and are known to every text of every surface")
def _(t):
    look = Look()
    got = K.surface_flags('video-region', 'fa', {'translit': 'ipa', 'marks': '1'})
    look.eq((got['ipa'], got['classic'], got['marks'], got['nomarks']), (True, False, True, False))
    got = K.surface_flags('video-region', 'fa')
    look.eq((got['ipa'], got['classic'], got['marks'], got['nomarks']), (False, True, False, True))
    for surface, code in (('video-region', 'it'), ('studio-doc', 'fa'), ('transcript-tidy', 'fa')):
        got = K.surface_flags(surface, code, {'marks': '1'})
        look.eq((got['marks'], got['nomarks']), (False, False))
    got = K.surface_flags('video-region', 'zh', {'translit': 'ipa'})
    look.eq((got['ipa'], got['classic']), (False, True))
    got = K.surface_flags('video-region')
    look.eq(sorted((k for k in got if k in ('ipa', 'classic', 'marks', 'nomarks'))), ['classic', 'ipa', 'marks', 'nomarks'])
    look.eq((got['classic'], got['marks'], got['nomarks']), (True, False, False))
    look.said(t, "the flags follow the options and are known to every text of every surface")


@test("glosses: a prompt's options: the version line ends with what the options say and a persons own name stands last")
def _(t):
    look = Look()
    look.eq(K.version_line('video-region', 'fa', 'en', 'regloss', None, {'translit': 'ipa', 'marks': '1'}), 'Parseh prompt · video-region · fa → en · %s · re-gloss · IPA · marks' % V)
    look.eq(K.version_line('video-new', 'ar', 'en', None, 'mine', {'translit': 'ipa'}), 'Parseh prompt · video-new · ar → en · %s · IPA · no marks · custom: mine' % V)
    look.eq(K.version_line('book-new', 'fa', 'en'), 'Parseh prompt · book-new · fa → en · %s · marks' % V)
    look.eq(K.version_line('video-region', 'it', 'en'), 'Parseh prompt · video-region · it → en · ' + V)
    look.eq(K.version_line('studio-doc', 'ja', None, None, None, {'translit': 'ipa'}), 'Parseh prompt · studio-doc · ja · %s · IPA' % V)
    look.eq(K.version_line('video-region', 'zh', 'en', None, None, {'translit': 'ipa'}), 'Parseh prompt · video-region · zh → en · ' + V)
    look.said(t, "the version line ends with what the options say and a persons own name stands last")


@test("glosses: a prompt's options: the header of a skills request is what the options say and nothing else says it")
def _(t):
    look = Look()
    look.eq(K.header_fields('video-region', 'fa', {'translit': 'ipa', 'marks': '1'}), ['translit: ipa', 'marks: on'])
    look.eq(K.header_fields('video-region', 'fa'), ['marks: off'])
    look.eq(K.header_fields('video-region', 'it'), [])
    look.eq(K.header_fields('studio-doc', 'it', {'translit': 'ipa'}), ['translit: ipa'])
    look.eq(K.header_fields('transcript-tidy', 'fa'), [])
    look.said(t, "the header of a skills request is what the options say and nothing else says it")


@test("glosses: a prompt's options: what a page draws comes from the server in the languages own word")
def _(t):
    look = Look()
    got = {d['name']: d for d in K.describe('video-region', 'ja')}
    look.eq(sorted(got), ['translit'])
    look.eq((got['translit']['label'], got['translit']['value'], got['translit']['fact']), ('rōmaji', 'classic', False))
    look.eq([c['id'] for c in got['translit']['choices']], ['classic', 'ipa'])
    look.eq(got['translit']['remember'], 'ja')
    got = {d['name']: d for d in K.describe('book-region', 'fa')}
    look.eq((got['marks']['label'], got['marks']['value'], got['marks']['remember']), ('short vowels', 'nomarks', 'book-region'))
    look.eq([c['label'] for c in got['marks']['choices']], ['as they are', 'write them'])
    en = {d['name']: d for d in K.describe('video-region', 'en')}['translit']
    look.eq([c['label'] for c in en['choices']], ['IPA (already the usual)', 'IPA'])
    look.eq(K.describe('video-region', 'zh'), [])
    look.eq(K.describe('transcript-tidy', 'fa'), [])
    d = K.describe('book-region', 'fa', None, {'translit': 'ipa'})[0]
    look.eq((d['value'], d['fact'], d['default']), ('ipa', True, 'classic'))
    d = K.describe('book-region', 'fa', {'translit': 'classic'}, {'translit': 'ipa'})[0]
    look.eq((d['value'], d['fact']), ('classic', False))
    look.said(t, "what a page draws comes from the server in the languages own word")


@test("glosses: a prompt's options: a record that says nothing says the usual scheme and the descriptor says the book holds it")
def _(t):
    look = Look()
    d = K.describe('book-region', 'fa', None, {'translit': None})[0]
    look.eq((d['value'], d['fact'], d['record']), ('classic', False, True))
    d = K.describe('video-region', 'fa', None, {'translit': 'ipa'})[0]
    look.eq((d['value'], d['fact'], d['record']), ('ipa', True, True))
    for surface in ('video-new', 'book-new', 'studio-doc'):
        look.eq([x['record'] for x in K.describe(surface, 'fa')], [False] * len(K.describe(surface, 'fa')))
    got = {x['name']: x for x in K.describe('book-region', 'fa', None, {'translit': None})}
    look.eq((got['translit']['record'], got['marks']['record']), (True, False))
    look.no(K.describe('book-region', 'en', None, {'translit': None})[0]['record'])
    look.eq(got['translit']['choices'], [{'id': 'classic', 'label': 'usual scheme', 'as': 'the usual scheme'}, {'id': 'ipa', 'label': 'IPA'}])
    look.eq(got['marks']['choices'], [{'id': 'nomarks', 'label': 'as they are'}, {'id': 'marks', 'label': 'write them'}])
    look.said(t, "a record that says nothing says the usual scheme and the descriptor says the book holds it")


@test("glosses: a prompt's options: the editor of a persons own prompt is told the flags and the placeholders")
def _(t):
    look = Look()
    for surface in GLOSSED + STUDIO:
        names = [n for n, _m in K.placeholders(surface)]
        look.has('TR_SCHEME', names)
        look.eq('MARKS_RULE' in names, surface in GLOSSED)
    for surface in ('transcript-tidy', 'ask'):
        look.lacks('TR_SCHEME', [n for n, _m in K.placeholders(surface)])
    info = P.parseh('video-region')
    look.ok({'ipa', 'classic', 'marks', 'nomarks'} <= set(info['blocks']))
    look.eq(sorted(info['block_notes']), ['classic', 'ipa', 'marks', 'nomarks'])
    info = P.parseh('studio-doc')
    look.ok({'ipa', 'classic'} <= set(info['blocks']) and (not {'marks', 'nomarks'} & set(info['blocks'])))
    look.eq(sorted(P.parseh('ask')['block_notes']), [])
    for line in K.flag_meanings().values():
        look.ok(line and '\n' not in line and (len(line) < 110))
    look.said(t, "the editor of a persons own prompt is told the flags and the placeholders")


FILE = ("# Persian\n\nOpening words.\n\n## Reading\n\n{{?marks}}WRITE THE MARKS.{{/marks}}"
        "{{?nomarks}}LEAVE FA AS IT IS.{{/nomarks}}\n\n## Transliteration\n\n"
        "{{?classic}}THE USUAL SCHEME of {{LANGUAGE}}.{{/classic}}{{?ipa}}THE IPA NOTE of {{LANGUAGE}}.{{/ipa}}\n")


class InThePrompt(Quiet):

    def in_files(self, text, code='fa'):
        Path(str(self.t.tmp), code + '.md').write_text(text, encoding='utf-8')
        patched(K, 'LANG_DOCS', str(self.t.tmp))


@test("glosses: a prompt's options: a language files two variants are resolved by the options")
def _(t):
    me = InThePrompt(t)
    look = Look()
    me.in_files(FILE)
    for surface in ('video-region', 'book-region', 'video-new', 'book-new'):
        both = K.language_text(surface, 'fa', options={'translit': 'ipa', 'marks': 'marks'})
        look.has('THE IPA NOTE of Persian.', both)
        look.has('WRITE THE MARKS.', both)
        look.lacks('USUAL', both)
        look.lacks('LEAVE FA', both)
        neither = K.language_text(surface, 'fa', options={'translit': 'classic', 'marks': 'nomarks'})
        look.has('THE USUAL SCHEME of Persian.', neither)
        look.has('LEAVE FA AS IT IS.', neither)
        look.lacks('IPA', neither)
    look.has('LEAVE FA AS IT IS.', K.language_text('video-region', 'fa'))
    look.has('WRITE THE MARKS.', K.language_text('book-new', 'fa'))
    look.said(t, "a language files two variants are resolved by the options")


@test("glosses: a prompt's options: a language with no short vowels never has either paragraph of them")
def _(t):
    me = InThePrompt(t)
    look = Look()
    me.in_files(FILE, 'it')
    got = K.language_text('video-region', 'it', options={'marks': 'marks'})
    look.lacks('WRITE THE MARKS.', got)
    look.lacks('LEAVE FA AS IT IS.', got)
    look.has('THE USUAL SCHEME of Italian.', got)
    look.said(t, "a language with no short vowels never has either paragraph of them")


@test("glosses: a prompt's options: a language file with no ipa note gets the general paragraph in front and only then")
def _(t):
    me = InThePrompt(t)
    look = Look()
    text = '# Italian\n\nOpening.\n\n## Transliteration\n\nThe usual scheme of {{LANGUAGE}}, and no other note.\n'
    me.in_files(text, 'it')
    ipa = K.language_text('video-region', 'it', options={'translit': 'ipa'})
    said = ipa.index('**This prompt asks for IPA, not for the scheme below.**')
    t.ok(ipa.index('## Transliteration') < said, 'it stands where the usual scheme is described')
    t.ok(said < ipa.index('no other note'), "ahead of the file's own words, which still follow")
    look.has('pronunciation scheme of Italian', ipa)
    look.has('`\\dw{word}{sound}`', ipa)
    t.ok(ipa.rstrip().endswith('in `tr` and in every vocabulary entry.*'), 'and once more at the end')
    t.ok('IPA' not in K.language_text('video-region', 'it'), 'the usual scheme says nothing of it')
    me.in_files('# Italian\n\nOpening.\n\n## Reading\n\nNothing about sounds.\n', 'it')
    bare = K.language_text('video-region', 'it', options={'translit': 'ipa'})
    look.ok(bare.startswith('**This prompt asks for IPA, not for the scheme below.**'))
    me.in_files(text, 'it')
    studio = K.language_text('studio-doc', 'it', options={'translit': 'ipa'})
    look.has('`[word]{translit:…}`', studio)
    look.lacks('\\dw', studio)
    me.in_files(FILE, 'fa')
    look.lacks('This prompt asks for IPA', K.language_text('video-region', 'fa', options={'translit': 'ipa'}))
    look.said(t, "a language file with no ipa note gets the general paragraph in front and only then")


@test("glosses: a prompt's options: the placeholders say which scheme and which rule this prompt has")
def _(t):
    me = InThePrompt(t)
    look = Look()
    def said(surface, code, **options):
        return K.assemble(surface, code, 'en' if surface in GLOSSED else None, options=options, template='{{TR_LABEL}}|{{TR_SCHEME}}|{{MARKS_RULE}}' if surface in GLOSSED else '{{TR_LABEL}}|{{TR_SCHEME}}').instructions
    look.eq(said('video-region', 'fa'), 'transliteration|the usual transliteration scheme for Persian|leave `fa` as it is, with no short vowels added')
    look.eq(said('video-region', 'fa', translit='ipa', marks='1'), 'IPA|IPA|write the short vowels in `fa`')
    look.eq(said('video-region', 'ja', translit='ipa'), 'IPA|IPA|')
    look.eq(said('book-region', 'ja'), 'rōmaji|the usual rōmaji scheme for Japanese|')
    t.eq(said('video-region', 'en'), 'pronunciation|IPA|', "English's usual scheme already is IPA")
    look.eq(said('studio-doc', 'it'), 'pronunciation|the usual pronunciation scheme for Italian')
    for name in ('TR_SCHEME', 'MARKS_RULE'):
        look.refused(K.PromptError, K.assemble, 'transcript-tidy', 'fa', template='x {{%s}}' % name)
    look.refused(K.PromptError, K.assemble, 'studio-doc', 'fa', template='x {{MARKS_RULE}}')
    look.said(t, "the placeholders say which scheme and which rule this prompt has")


@test("glosses: a prompt's options: a persons own prompt may say either variant and the scheme")
def _(t):
    me = InThePrompt(t)
    look = Look()
    own = 'Scheme: {{TR_SCHEME}}.{{?ipa}} Write IPA.{{/ipa}}{{?classic}} Write it the usual way.{{/classic}}'
    P.check_text('video-region', own, 'fa')
    P.check_text('studio-doc', own, 'fa')
    look.refused(P.PromptsError, P.check_text, 'video-region', '{{?ipaa}}x{{/ipaa}}', 'fa')
    text = K.assemble('studio-doc', 'fa', instructions=own, options={'translit': 'ipa'})
    look.ok(text.instructions.startswith('Scheme: IPA. Write IPA.'))
    look.ok(text.header.endswith(' · IPA'))
    usual = K.assemble('studio-doc', 'fa', instructions=own)
    look.ok(usual.instructions.startswith('Scheme: the usual transliteration scheme for Persian. Write it the usual way.'))
    rule = '{{MARKS_RULE}}|{{?marks}}M{{/marks}}{{?nomarks}}N{{/nomarks}}'
    for asked, said in (({'marks': '1'}, 'write the short vowels in `fa`|M'), ({'marks': '0'}, 'leave `fa` as it is, with no short vowels added|N')):
        got = K.assemble('book-new', 'fa', 'en', template=rule, options=asked)
        look.eq(got.instructions, said)
    look.eq(K.assemble('book-new', 'it', 'en', template=rule, options={'marks': '1'}).instructions, '|')
    look.said(t, "a persons own prompt may say either variant and the scheme")


@test("glosses: a prompt's options: every prompt in every language with the options chosen is made and says what was chosen")
def _(t):
    me = InThePrompt(t)
    look = Look()
    for code in languages.CODES:
        L = languages.get(code)
        for surface in SURFACES:
            for asked in ({'translit': 'ipa'}, {'marks': '1'}, {'translit': 'ipa', 'marks': '0'}):
                a = promptlab.build(surface, code, None, None, asked)
                look.lacks('{{', a.text)
                look.eq(a.options, K.resolve(surface, L, asked))
                look.eq(a.header, K.version_line(surface, L, languages.gloss_or_default(None) if surface in GLOSSED else None, None, None, a.options))
                words = a.header.split(' · ')
                look.eq('IPA' in words, a.options.get('translit') == 'ipa')
                look.eq('marks' in words or 'no marks' in words, 'marks' in a.options)
                if a.options.get('translit') == 'ipa' and surface != 'transcript-tidy':
                    t.ok('IPA' in a.instructions, 'the prompt names what it asks for')
                look.eq(a.text.split('\n')[0], a.header)
    look.said(t, "every prompt in every language with the options chosen is made and says what was chosen")


@test("glosses: a prompt's options: the options change nothing else the defaults make the prompt they always were")
def _(t):
    me = InThePrompt(t)
    look = Look()
    for code in ('fa', 'it', 'ja', 'zh'):
        for surface in SURFACES:
            plain = promptlab.build(surface, code)
            same = promptlab.build(surface, code, None, None, {'translit': 'classic'})
            look.eq(plain.text, same.text)
    look.eq(promptlab.build('video-region', 'zh', None, None, {'translit': 'ipa'}).text, promptlab.build('video-region', 'zh').text)
    look.said(t, "the options change nothing else the defaults make the prompt they always were")


@test("glosses: a prompt's options: the marks setting is said in the version line whichever it is")
def _(t):
    me = InThePrompt(t)
    look = Look()
    for code in ('fa', 'ar'):
        on = promptlab.build('video-region', code, None, None, {'marks': '1'})
        off = promptlab.build('video-region', code, None, None, {'marks': '0'})
        look.eq(on.header[:-len('marks')], off.header[:-len('no marks')])
        look.ok(on.header.endswith(' · marks') and off.header.endswith(' · no marks'))
    look.said(t, "the marks setting is said in the version line whichever it is")


@test("glosses: a prompt's options: the lab takes the options")
def _(t):
    me = InThePrompt(t)
    look = Look()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = promptlab.main(['video-region', 'fa', '--translit', 'ipa', '--marks', '1', '--sizes'])
    look.eq(rc, 0)
    out, err = (io.StringIO(), io.StringIO())
    with contextlib.redirect_stdout(out):
        look.eq(promptlab.main(['video-region', 'fa', '--translit', 'ipa']), 0)
    look.eq(out.getvalue().split('\n')[0], 'Parseh prompt · video-region · fa → en · %s · IPA · no marks' % V)
    with contextlib.redirect_stderr(err):
        look.eq(promptlab.main(['video-region', 'fa', '--translit', 'klingon']), 2)
    look.has("'klingon'", err.getvalue())
    look.said(t, "the lab takes the options")


@test("glosses: a prompt's options: each variant is within its budget")
def _(t):
    me = InThePrompt(t)
    look = Look()
    import test_prompts as T
    for code in languages.CODES:
        for surface in SURFACES:
            budget = T.SIZES[code][T.MEASURED.index(surface)][1]
            for asked in ({'translit': 'ipa'}, {'marks': '1'}):
                a = promptlab.build(surface, code, None, None, asked)
                look.ok(len(a.text) <= budget + T_ROOM[next(iter(asked))])
    look.said(t, "each variant is within its budget")


T_ROOM = {"translit": 4000, "marks": 2500}


class RegionDoors(Quiet):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        self.td = str(t.tmp)

    def book(self, code):
        return copy_of('books', code, self.td)

    def video(self, code):
        return copy_of('videos', code, self.td)


@test("glosses: a prompt's options: a stretch of a book or a video takes the choice and says what it came to")
def _(t):
    me = RegionDoors(t)
    look = Look()
    for kind, code in itertools_product(('books', 'videos'), ('fa', 'ar', 'it', 'ja', 'zh')):
        d = copy_of(kind, code, me.td)
        fn = (lambda **kw: GR.book_prompt(str(d), 0, 5, **kw)) if kind == 'books' else lambda **kw: GR.video_prompt(str(d), 0, 3, **kw)
        surface = 'book-region' if kind == 'books' else 'video-region'
        plain = fn()
        look.eq(plain['prompt'].split('\n')[0], K.version_line(surface, code, 'en'))
        named = {o['name']: o for o in plain['options']}
        look.eq(sorted(named), sorted(K.resolve(surface, code)))
        got = fn(translit='ipa', marks='1')
        want = K.resolve(surface, code, {'translit': 'ipa', 'marks': '1'})
        look.eq({o['name']: o['value'] for o in got['options']}, want)
        look.eq(got['prompt'].split('\n')[0], K.version_line(surface, code, 'en', None, None, want))
        if code == 'zh':
            t.eq(got['prompt'], plain['prompt'], 'Chinese has no IPA setting yet')
        else:
            look.has(' · IPA', got['prompt'].split('\n')[0])
        look.lacks('{{', got['prompt'])
    look.said(t, "a stretch of a book or a video takes the choice and says what it came to")


@test("glosses: a prompt's options: a value that is none of the options is refused in words and nothing is made")
def _(t):
    me = RegionDoors(t)
    look = Look()
    d = me.book('fa')
    e = look.refused(GR.Refused, GR.book_prompt, str(d), 0, 5, translit='klingon')
    look.eq(str(e), "'klingon' is not a way to write the transliteration: it is classic or ipa")
    e = look.refused(GR.Refused, GR.video_prompt, str(me.video('fa')), 0, 3, marks='maybe')
    look.has('nomarks or marks', str(e))
    look.said(t, "a value that is none of the options is refused in words and nothing is made")


@test("glosses: a prompt's options: the books own record of the scheme is the default and a request overrides it")
def _(t):
    me = RegionDoors(t)
    look = Look()
    for kind, code in (('books', 'fa'), ('videos', 'ar'), ('books', 'ja')):
        d = copy_of(kind, code, me.td)
        says(d / ('book.json' if kind == 'books' else 'video.json'), translit='ipa')
        fn = (lambda **kw: GR.book_prompt(str(d), 0, 5, **kw)) if kind == 'books' else lambda **kw: GR.video_prompt(str(d), 0, 3, **kw)
        got = fn()
        look.has(' · IPA', got['prompt'].split('\n')[0])
        translit, = [o for o in got['options'] if o['name'] == 'translit']
        look.eq((translit['value'], translit['fact']), ('ipa', True))
        got = fn(translit='classic')
        look.lacks(' · IPA', got['prompt'].split('\n')[0])
        translit, = [o for o in got['options'] if o['name'] == 'translit']
        look.eq((translit['value'], translit['fact']), ('classic', False))
    look.said(t, "the books own record of the scheme is the default and a request overrides it")


@test("glosses: a prompt's options: a record that says nonsense is passed over")
def _(t):
    me = RegionDoors(t)
    look = Look()
    d = me.book('fa')
    says(d / 'book.json', translit='ipa')
    t.ok(' · IPA' in GR.book_prompt(str(d), 0, 5)['prompt'].split('\n')[0], 'a record that says IPA is read')
    says(d / 'book.json', translit='klingon')
    look.lacks(' · IPA', GR.book_prompt(str(d), 0, 5)['prompt'].split('\n')[0])
    look.said(t, "a record that says nonsense is passed over")


@test("glosses: a prompt's options: the chosen scheme is in the conventions the stretch carries")
def _(t):
    me = RegionDoors(t)
    look = Look()
    d = me.video('fa')
    ipa = GR.video_prompt(str(d), 0, 3, translit='ipa')['prompt']
    look.has('the IPA of the chunk', ipa)
    look.has('headword, IPA, meaning', ipa)
    look.lacks('the transliteration of the chunk', ipa)
    usual = GR.video_prompt(str(d), 0, 3)['prompt']
    look.has('the transliteration of the chunk', usual)
    look.said(t, "the chosen scheme is in the conventions the stretch carries")


def merged(cmd):
    r = inproc.run_main(cmd[0], cmd[1:], cwd=ytpages.HERE)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def itertools_product(*lists):
    import itertools
    return itertools.product(*lists)


class OtherDoors(Quiet):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        self.td = str(t.tmp)
        self.videos = os.path.join(self.td, 'videos')
        os.makedirs(self.videos, exist_ok=True)
        for name, value in (('VIDEOS', self.videos), ('oembed', lambda vid: {}), ('_run', merged)):
            patched(ytpages, name, value)

    def transcript(self, code):
        top = FIX / 'videos' / languages.get(code).folder
        d = top / sorted(os.listdir(top))[0]
        return (d, (d / 'transcript.txt').read_text(encoding='utf-8'))

    def prepare(self, code, **more):
        d, transcript = self.transcript(code)
        h = ytpages_handler(dict({'url': d.name, 'lang': code, 'gloss': 'en', 'transcript': transcript}, **more))
        ytpages.api_prepare(h)
        return h


@test("glosses: a prompt's options: the add pages prompt takes the choice and says what it came to")
def _(t):
    me = OtherDoors(t)
    look = Look()
    for code in ('fa', 'ar', 'it', 'zh'):
        h = me.prepare(code)
        look.eq(h.status, 200)
        look.eq(h.sent['prompt'].split('\n')[0], K.version_line('video-new', code, 'en'))
        look.eq([o['name'] for o in h.sent['options']], list(K.resolve('video-new', code)))
        h = me.prepare(code, translit='ipa', marks='1')
        look.eq(h.status, 200)
        want = K.resolve('video-new', code, {'translit': 'ipa', 'marks': '1'})
        look.eq({o['name']: o['value'] for o in h.sent['options']}, want)
        look.eq(h.sent['prompt'].split('\n')[0], K.version_line('video-new', code, 'en', None, None, want))
    look.said(t, "the add pages prompt takes the choice and says what it came to")


@test("glosses: a prompt's options: a value that is none of the options is refused in words")
def _(t):
    me = OtherDoors(t)
    look = Look()
    h = me.prepare('fa', translit='klingon')
    look.eq((h.status, h.sent['ok']), (400, False))
    look.eq(h.sent['error'], "'klingon' is not a way to write the transliteration: it is classic or ipa")
    look.said(t, "a value that is none of the options is refused in words")


@test("glosses: a prompt's options: a video added after an ipa prompt keeps the scheme as its own")
def _(t):
    me = OtherDoors(t)
    look = Look()
    d, transcript = me.transcript('fa')
    parts = json.loads((d / 'parts' / '01.json').read_text(encoding='utf-8'))
    answer = '```json\n%s\n```' % json.dumps({'video': {'level': 'beginner'}, 'captions': [{'i': i, 'start': p['start'], 'chunks': p['chunks']} for i, p in enumerate(parts)]}, ensure_ascii=False)
    body = {'url': d.name, 'lang': 'fa', 'gloss': 'en', 'transcript': transcript, 'answer': answer}
    for asked, kept in (({'translit': 'ipa'}, 'ipa'), ({}, None), ({'translit': 'classic'}, None)):
        h = ytpages_handler(dict(body, **asked))
        ytpages.api_add(h)
        look.eq((h.status, h.sent.get('ok')), (200, True))
        meta = json.loads(Path(me.videos, 'persian', d.name, 'video.json').read_text(encoding='utf-8'))
        look.eq(meta.get('translit'), kept)
        shutil.rmtree(os.path.join(me.videos, 'persian'))
    h = ytpages_handler(dict(body, translit='klingon'))
    ytpages.api_add(h)
    look.eq((h.status, h.sent['ok']), (400, False))
    t.eq(bool(os.path.exists(os.path.join(me.videos, 'persian'))), False, 'nothing was written')
    look.said(t, "a video added after an ipa prompt keeps the scheme as its own")


@test("glosses: a prompt's options: the studios two prompts take the scheme and say what it came to")
def _(t):
    me = OtherDoors(t)
    look = Look()
    it, fa = (languages.get('it'), languages.get('fa'))
    look.eq(studio_server.studio_prompt(it).text.split('\n')[0], K.version_line('studio-doc', 'it'))
    got = studio_server.studio_prompt(fa, translit='ipa')
    look.eq(got.text.split('\n')[0], 'Parseh prompt · studio-doc · fa · %s · IPA' % V)
    look.eq(got.options, {'translit': 'ipa'})
    look.has('Write IPA, as the conventions', got.text)
    look.lacks('Use the scholarly scheme', got.text)
    t.ok('yavâš' not in got.text, 'the example in the usual scheme does not stay in a prompt that asks for IPA')
    usual = studio_server.studio_prompt(fa)
    look.has('Use the scholarly scheme', usual.text)
    look.has('yavâš', usual.text)
    page = '---\ntitle: T\ntarget: fa\n---\n\nLesson'
    a, _rows = studio_server.exercise_prompt(page, translit='ipa')
    look.eq(a.text.split('\n')[0], 'Parseh prompt · studio-exercises · fa · %s · IPA' % V)
    with tempfile.TemporaryDirectory() as td:
        Path(td, 'fa.md').write_text('# Persian\n\n## Transliteration\n\nThe usual scheme.\n', encoding='utf-8')
        with mock.patch.object(K, 'LANG_DOCS', td):
            a, _rows = studio_server.exercise_prompt(page, translit='ipa')
    t.ok('This prompt asks for IPA' in a.text, 'a file with no IPA note of its own is given the general one')
    look.said(t, "the studios two prompts take the scheme and say what it came to")


@test("glosses: a prompt's options: the studios routes take and refuse it and answer with what the page draws")
def _(t):
    me = OtherDoors(t)
    look = Look()
    h = Handler(query={'target': ['fa'], 'translit': ['ipa']})
    studio_server.api_prompt_get(h)
    look.eq(h.status, 200)
    look.ok(h.answer['prompt'].split('\n')[0].endswith(' · IPA'))
    look.eq([(o['name'], o['value']) for o in h.answer['options']], [('translit', 'ipa')])
    t.eq(h.answer['always_chars'], len(studio_server.studio_prompt(languages.get('fa'), boxes=[], translit='ipa').text), 'the size of what is always there is for the same setting')
    h = Handler(query={'target': ['fa'], 'translit': ['klingon']})
    studio_server.api_prompt_get(h)
    look.eq(h.status, 400)
    look.has("'klingon'", h.answer['error'])
    h = Handler({'markdown': '---\ntitle: T\ntarget: ja\n---\n\nx', 'decks': [], 'translit': 'ipa'})
    studio_server.api_exercise_prompt(h)
    look.eq(h.status, 200)
    look.eq([o['name'] for o in h.answer['options']], ['translit'])
    look.has(' · IPA', h.answer['prompt'].split('\n')[0])
    h = Handler({'markdown': '---\ntitle: T\ntarget: ja\n---\n\nx', 'decks': [], 'translit': 'klingon'})
    studio_server.api_exercise_prompt(h)
    look.eq(h.status, 400)
    h = Handler(query={'surface': ['studio-doc'], 'lang': ['ja']})
    studio_server.serve_prompt_options(h)
    look.eq([(o['name'], o['label']) for o in h.answer['options']], [('translit', 'rōmaji')])
    h = Handler(query={'surface': ['the-moon'], 'lang': ['ja']})
    studio_server.serve_prompt_options(h)
    look.eq(h.status, 400)
    look.said(t, "the studios routes take and refuse it and answer with what the page draws")


@test("glosses: a prompt's options: the book made in place keeps its scheme and its instructions ask for it")
def _(t):
    me = OtherDoors(t)
    look = Look()
    into = os.path.join(me.td, 'books')
    for code, translit, marks in (('fa', 'ipa', None), ('it', None, None), ('ar', 'ipa', '0')):
        fields = {'lang': code, 'gloss': 'en', 'title': 'T', 'title_latin': 'T', 'slug': 't-%s' % code}
        if translit:
            fields['translit'] = translit
        r = making.make(fields, {'name': 't.txt', 'data': b'Some text of the book.'}, {'marks': marks} if marks else {}, into)
        book = Path(r['path'])
        meta = json.loads((book / 'book.json').read_text(encoding='utf-8'))
        look.eq(meta.get('translit'), translit)
        first = (book / 'AGENTS.md').read_text(encoding='utf-8').split('\n')[0]
        look.eq(' · IPA' in first, translit == 'ipa')
        look.eq(first.endswith(' · marks'), code == 'fa')
        look.eq(first.endswith(' · no marks'), code == 'ar')
        look.eq(books.Book(str(book)).translit, translit or '')
    text = making.instructions_for({'lang': 'fa', 'translit': 'ipa', 'title': 'T'}, {})
    look.has('IPA', text)
    e = look.refused(ValueError, making.instructions_for, {'lang': 'fa', 'translit': 'klingon', 'title': 'T'}, {})
    look.has("'klingon'", str(e))
    look.said(t, "the book made in place keeps its scheme and its instructions ask for it")


@test("glosses: a prompt's options: the record may be changed through the doors that edit it and the usual way is no key")
def _(t):
    me = OtherDoors(t)
    look = Look()
    d = copy_of('books', 'fa', me.td)
    meta = bookmeta.edit_meta(str(d), {'translit': 'ipa'})
    look.eq(meta['translit'], 'ipa')
    look.eq(books.Book(str(d)).translit, 'ipa')
    meta = bookmeta.edit_meta(str(d), {'translit': 'classic'})
    look.lacks('translit', meta)
    look.lacks('translit', json.loads((d / 'book.json').read_text(encoding='utf-8')))
    look.refused(bookmeta.Refused, bookmeta.edit_meta, str(d), {'translit': 'klingon'})
    v = copy_of('videos', 'ar', me.td)
    meta = ytpages.edit_meta(str(v), {'translit': 'ipa'})
    look.eq(meta['translit'], 'ipa')
    meta = ytpages.edit_meta(str(v), {'translit': ''})
    look.lacks('translit', meta)
    look.refused(ytpages.texwrite.Refused, ytpages.edit_meta, str(v), {'translit': 'klingon'})
    look.said(t, "the record may be changed through the doors that edit it and the usual way is no key")


# A Persian book that says its transliteration is IPA is not held to a scheme it does not use.


class TheChecks:

    def __init__(self, t):
        self.t = t
        back(bookmeta, books, GR, languages, making, network, normalize_batch, K, promptlab, P, studio_server, store, version, ytpages, _sizes)
        t.door()

    def book(self, **record):
        d = Path(tempfile.mkdtemp(dir=str(self.t.tmp))) / 'mini-fa'
        shutil.copytree(FIX / 'books' / 'persian' / 'mini-fa', d, ignore=shutil.ignore_patterns('reader'))
        if record:
            says(d / 'book.json', **record)
        return d

    def paragraph(self, d):
        """The annotator's JSON for paragraph 1, with a fatha put before a ya of the text (the fidelity
        check strips the marks) and a transliteration that says /ey/: the one thing the usual scheme's
        check refuses."""
        import texparse
        b = books.Book(str(d))
        para = texparse.parse_book(b.main, b.lang)[0].paragraphs[0]
        sents, done = ([], False)
        for s in para.subs:
            chunks = []
            for c in s.chunks:
                chunk = {'fa': c.fa, 'tr': c.tr, 'voc': c.voc, 'en': c.en}
                if not done and 'ی' in c.fa and chunk['tr'].strip():
                    chunk['fa'] = c.fa.replace('ی', 'َی', 1)
                    chunk['tr'] = 'xeyli'
                    done = True
                chunks.append(chunk)
            sents.append({'chunks': chunks})
        self.t.ok(done, 'the fixture has a chunk with a ya and a transliteration')
        path = d / 'para0.json'
        path.write_text(json.dumps({'idx': 0, 'ch': 1, 'ann': {'sentences': sents}}, ensure_ascii=False), encoding='utf-8')
        return path

    def check(self, d, para):
        return scene.LOADED['glosses-draft'].paragraph(para, d)['out']


@test("glosses: a prompt's options: the usual schemes ey check refuses it and an ipa book is not held to it")
def _(t):
    me = TheChecks(t)
    look = Look()
    usual = me.book()
    said = me.check(usual, me.paragraph(usual))
    look.has('/ey/ needs KASRA+ya', said)
    ipa = me.book(translit='ipa')
    said = me.check(ipa, me.paragraph(ipa))
    look.lacks('/ey/ needs KASRA+ya', said)
    t.ok("this book's transliteration is IPA" in said, 'and it says what it did not check')
    look.lacks('Traceback', said)
    look.said(t, "the usual schemes ey check refuses it and an ipa book is not held to it")


@test("glosses: a prompt's options: the checks of the text run whichever scheme the transliteration is in")
def _(t):
    me = TheChecks(t)
    look = Look()
    ipa = me.book(translit='ipa')
    path = me.paragraph(ipa)
    blob = json.loads(path.read_text(encoding='utf-8'))
    blob['ann']['sentences'][0]['chunks'][0]['fa'] += 'ْ'
    path.write_text(json.dumps(blob, ensure_ascii=False), encoding='utf-8')
    look.has('sukun in', me.check(ipa, path))
    look.said(t, "the checks of the text run whichever scheme the transliteration is in")


@test("glosses: a prompt's options: the settled spellings of the romanisation are left alone for ipa")
def _(t):
    me = TheChecks(t)
    look = Look()
    def doc():
        return {'paragraphs': [{'ann': {'sentences': [{'chunks': [{'fa': 'پَیدا', 'tr': 'paydā', 'voc': '\\vb{بودن}{x}{هست}{hast}'}]}]}}]}
    usual, ipa = (doc(), doc())
    n = normalize_batch.normalize(usual)
    m = normalize_batch.normalize(ipa, ipa=True)
    chunk = usual['paragraphs'][0]['ann']['sentences'][0]['chunks'][0]
    t.eq(chunk['tr'], 'peydā', "the usual scheme's spelling is mended")
    chunk = ipa['paragraphs'][0]['ann']['sentences'][0]['chunks'][0]
    t.eq(chunk['tr'], 'paydā', "an IPA book's sound group is not read as a romanisation")
    t.eq(chunk['fa'], 'پِیدا', "but the text's own spelling is settled all the same")
    look.ok(n['ey'] > m['ey'] - 1)
    look.said(t, "the settled spellings of the romanisation are left alone for ipa")


@test("glosses: a prompt's options: a video in ipa passes the checker and a book in ipa passes the readers doors")
def _(t):
    me = TheChecks(t)
    look = Look()
    import check_annotations as CA
    for code, ipa_tr in (('fa', 'ɛmruːz hɒːl-e'), ('ar', 'ʔalʕarabijja'), ('hi', 'ɦɪndiː'), ('ja', 'nihoŋɡo')):
        v = copy_of('videos', code, str(t.tmp)) if (FIX / 'videos' / languages.get(code).folder).is_dir() else None
        if v is None:
            continue
        says(v / 'video.json', translit='ipa')
        ann = json.loads((v / 'annotations.json').read_text(encoding='utf-8'))
        for sg in ann['segments']:
            for ch in sg.get('chunks') or []:
                if ch.get('tr'):
                    ch['tr'] = ipa_tr
        (v / 'annotations.json').write_text(json.dumps(ann, ensure_ascii=False, indent=2), encoding='utf-8')
        errors, warnings = ([], [])
        for i, sg in enumerate(ann['segments']):
            for j, ch in enumerate(sg.get('chunks') or []):
                CA.check_chunk(ch, 'caption %d chunk %d' % (i, j), errors.append, warnings.append, languages.get(code))
        look.eq(errors, [])
        look.eq([w for w in warnings if 'script inside tr' in w], [])
    look.said(t, "a video in ipa passes the checker and a book in ipa passes the readers doors")


# `translit` is an optional key an older Parseh ignores, so no format number is raised (lib/version.py: a field an
#     older reader simply ignores is not a change of shape) -- and it is carried by a download and kept by a return, like
#     every other key of book.json and video.json.


@test("glosses: a prompt's options: no format number is raised for a key an older parseh ignores")
def _(t):
    look = Look()
    look.eq((books.BOOK_FORMAT, ytpages.CA.VIDEO_FORMAT), (1, 1))
    look.eq(version.formats()['parseh-book'], 1)
    look.eq(version.formats()['parseh-video'], 1)
    look.said(t, "no format number is raised for a key an older parseh ignores")


@test("glosses: a prompt's options: a book and a video that say ipa keep saying it through a download and a return")
def _(t):
    look = Look()
    import bundle
    for kind, code, name in (('books', 'fa', 'book.json'), ('videos', 'ar', 'video.json')):
        d = copy_of(kind, code, str(t.tmp))
        says(d / name, translit='ipa')
        data, _ = bundle.pack_book(str(d)) if kind == 'books' else bundle.pack_video(str(d))
        far = Path(str(t.tmp)) / ('far-' + kind)
        (far / 'books').mkdir(parents=True)
        (far / 'youtube' / 'videos').mkdir(parents=True)
        res = bundle.install(data, root=str(far))
        look.ok(res.get('ok'))
        there, = [Path(base) / name for base, _dirs, files in os.walk(far) if name in files]
        look.eq(json.loads(there.read_text(encoding='utf-8')).get('translit'), 'ipa')
    look.said(t, "a book and a video that say ipa keep saying it through a download and a return")


# Parseh's real handler on a temporary tree: the options route and the region doors, over HTTP.


class FromTheDoor:

    def __init__(self, t):
        self.t = t
        back(bookmeta, books, GR, languages, making, network, normalize_batch, K, promptlab, P, studio_server, store, version, ytpages, _sizes)
        t.door()
        self.door = t.door()
        self.tmp = self.door.tree
        for kind, code in itertools_product(('books', 'videos'), ('fa', 'it')):
            copy_of(kind, code, self.tmp / 'root' / ('youtube' if kind == 'videos' else ''))
        self.fa_video = sorted(os.listdir(self.tmp / 'root' / 'youtube' / 'videos' / 'persian'))[0]
        ytpages.oembed = lambda vid: {}

    def ask(self, method, path, body=None):
        r = self.door.ask(method, path, body)
        try:
            return r.status, r.json
        except ValueError:
            return r.status, r.text


@test("glosses: a prompt's options: the options route answers per surface and language and is read only")
def _(t):
    me = FromTheDoor(t)
    look = Look()
    status, got = me.ask('GET', '/__prompt/options?surface=video-region&lang=fa')
    look.eq(status, 200)
    look.eq([(o['name'], o['label'], o['value']) for o in got['options']], [('translit', 'transliteration', 'classic'), ('marks', 'short vowels', 'nomarks')])
    status, got = me.ask('GET', '/__prompt/options?surface=video-region&lang=it')
    look.eq([o['name'] for o in got['options']], ['translit'])
    status, got = me.ask('GET', '/__prompt/options?surface=video-region&lang=zh')
    look.eq((status, got['options']), (200, []))
    status, got = me.ask('GET', '/__prompt/options?surface=the-moon&lang=fa')
    look.eq((status, got['ok']), (400, False))
    status, got = me.ask('GET', '/__prompt/options?surface=video-region&lang=klingon')
    look.eq((status, got['ok']), (400, False))
    status, _got = me.ask('POST', '/__prompt/options', {})
    look.eq(status, 405)
    look.said(t, "the options route answers per surface and language and is read only")


@test("glosses: a prompt's options: with a book or a video the options start from its own record")
def _(t):
    me = FromTheDoor(t)
    look = Look()
    book = me.tmp / 'root' / 'books' / 'persian' / 'mini-fa' / 'book.json'
    video = me.tmp / 'root' / 'youtube' / 'videos' / 'persian' / me.fa_video / 'video.json'
    for path, query in ((book, 'surface=book-region&lang=fa&book=/books/persian/mini-fa'), (book, 'surface=book-region&lang=fa&book=persian/mini-fa'), (video, 'surface=video-region&lang=fa&video=' + me.fa_video)):
        says(path, translit=None)
        status, got = me.ask('GET', '/__prompt/options?' + query)
        translit, = [o for o in got['options'] if o['name'] == 'translit']
        look.eq((translit['value'], translit['fact'], translit['record']), ('classic', False, True))
        says(path, translit='ipa')
        status, got = me.ask('GET', '/__prompt/options?' + query)
        translit, = [o for o in got['options'] if o['name'] == 'translit']
        look.eq((translit['value'], translit['fact'], translit['record']), ('ipa', True, True))
    status, got = me.ask('GET', '/__prompt/options?surface=book-region&lang=fa&book=/books/persian/none')
    look.eq((status, got['options'][0]['fact'], got['options'][0]['record']), (200, False, False))
    status, got = me.ask('GET', '/__prompt/options?surface=video-new&lang=fa')
    look.eq([o['record'] for o in got['options']], [False, False])
    says(book, translit=None)
    says(video, translit=None)
    look.said(t, "with a book or a video the options start from its own record")


@test("glosses: a prompt's options: the region doors take the choice and the record and refuse nonsense in words")
def _(t):
    me = FromTheDoor(t)
    look = Look()
    status, got = me.ask('POST', '/books/persian/mini-fa/__region/prompt', {'first': 0, 'last': 5, 'translit': 'ipa', 'marks': '1'})
    look.eq(status, 200)
    look.eq(got['prompt'].split('\n')[0].split(' · ')[-2:], ['IPA', 'marks'])
    look.eq({o['name']: o['value'] for o in got['options']}, {'translit': 'ipa', 'marks': 'marks'})
    status, got = me.ask('POST', '/youtube/api/region/prompt', {'video': me.fa_video, 'from': 0, 'to': 3, 'translit': 'ipa'})
    look.eq(status, 200)
    look.ok(got['prompt'].split('\n')[0].endswith(' · IPA · no marks'))
    for path, body in (('/books/persian/mini-fa/__region/prompt', {'first': 0, 'last': 5}), ('/youtube/api/region/prompt', {'video': me.fa_video, 'from': 0, 'to': 3})):
        status, got = me.ask('POST', path, dict(body, translit='klingon'))
        look.eq((status, got['ok']), (400, False))
        look.has("'klingon' is not a way to write the transliteration", got['error'])
    look.said(t, "the region doors take the choice and the record and refuse nonsense in words")


@test("glosses: a prompt's options: the door that edits the record takes the scheme")
def _(t):
    me = FromTheDoor(t)
    look = Look()
    status, got = me.ask('POST', '/youtube/api/editmeta', {'video': me.fa_video, 'fields': {'translit': 'ipa'}})
    look.eq((status, got['ok']), (200, True))
    status, got = me.ask('POST', '/youtube/api/region/prompt', {'video': me.fa_video, 'from': 0, 'to': 3})
    t.ok(got['prompt'].split('\n')[0].endswith(' · IPA · no marks'), 'the record is the default now')
    status, got = me.ask('POST', '/youtube/api/editmeta', {'video': me.fa_video, 'fields': {'translit': 'classic'}})
    look.eq((status, got['ok']), (200, True))
    status, got = me.ask('POST', '/youtube/api/region/prompt', {'video': me.fa_video, 'from': 0, 'to': 3})
    look.ok(got['prompt'].split('\n')[0].endswith(' · no marks') and ' · IPA' not in got['prompt'].split('\n')[0])
    status, got = me.ask('POST', '/youtube/api/editmeta', {'video': me.fa_video, 'fields': {'translit': 'klingon'}})
    look.eq((status, got['ok']), (400, False))
    look.said(t, "the door that edits the record takes the scheme")


@test("glosses: a prompt's options: the instructions of a book made in place take the choice through the page door")
def _(t):
    me = FromTheDoor(t)
    look = Look()
    status, got = me.ask('POST', '/books/__making/instructions', {'book': {'lang': 'fa', 'title': 'T', 'translit': 'ipa'}, 'marks': '0'})
    look.eq((status, got.get('ok')), (200, True))
    look.has('IPA', got['text'])
    status, got = me.ask('POST', '/books/__making/instructions', {'book': {'lang': 'fa', 'title': 'T', 'translit': 'klingon'}})
    look.eq((status, got['ok']), (400, False))
    look.has("'klingon'", got['error'])
    look.said(t, "the instructions of a book made in place take the choice through the page door")
