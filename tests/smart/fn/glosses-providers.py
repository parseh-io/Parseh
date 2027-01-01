# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators' seam (the after-the-second-evaluation brief, 5.1): lib/translators.py, the registry every user
of a translation goes through, and its first provider (lib/getmt.py).

  * the registry: its first provider, which serves a direction (the first installed in the registry's order; a
    preference per direction overrides it), what a page is told (describe), the server-run translation;
  * an install holding models in the layout mt/ has had since a0.3.2 keeps them: found, described at the same
    addresses, nothing fetched;
  * THE MADE-UP PROVIDER of the tests (tests/fixtures/translators/fixedline.py), registered by the environment
    alone, answers through the registry, and the licences page, Settings' door and the language page name it;
  * no translator for a direction: nothing described, nothing offered;
  * the three names (the engine, the models' maker, the browser whose service they come from) appear only in the
    provider's own module, its licence entry and the guide's page about it.

No network: nothing here fetches, and the provider's plan() is asked with probe=False only.
"""
from pathlib import Path
from unittest import mock
import io
import json
import urllib.error
import os
import re
import sys
import tempfile

import door
from fn import test
import getmt
import scene
import web
import translators

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


REPO = door.ROOT


FAKE = str(REPO / "tests" / "fixtures" / "translators" / "fixedline.py")


ORDER = translators.ORDER




def old_install(mt, pairs=(("it", "en"),)):
    """mt/ as a Parseh before a0.8.0 left it: the engine's files and a pair's folder, its meta.json written by
    getmt.build -- the very layout of the owner's installs (mt/engine/, mt/<a>-<b>/)."""
    eng = mt / "engine"
    eng.mkdir(parents=True)
    for f in getmt.ENGINE_FILES:
        (eng / f).write_bytes(b"engine " + f.encode())
    (eng / "meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION,
                                               "built": "2026-09-24"}), encoding="utf-8")
    for a, b in pairs:
        d = mt / ("%s-%s" % (a, b))
        d.mkdir()
        names = {"model": "model.%s%s.intgemm.alphas.bin" % (a, b), "lex": "lex.50.50.%s%s.s2t.bin" % (a, b),
                 "vocab": "vocab.%s%s.spm" % (a, b)}
        for n in names.values():
            (d / n).write_bytes(b"x" * 1000)
        (d / "meta.json").write_text(json.dumps({"from": a, "to": b, "files": names, "version": "1.0",
                                                 "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE,
                                                 "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}),
                                     encoding="utf-8")
    (mt / "synonyms.en.json").write_text('{"synonyms": {}}', encoding="utf-8")


# mt/ in a temporary tree, the registry's and the first provider's both pointed at it; no fake registered
#     unless a test says so.


class Tree:

    def __init__(self, t):
        self.t = t
        back(getmt, translators)
        os.environ.pop('PARSEH_FIXEDLINE_ABSENT', None)
        t.door()
        self.tmp = Path(str(t.tmp))
        self.mt = self.tmp / 'mt'
        self.mt.mkdir()
        self.patches = [mock.patch.object(translators, 'ORDER', ('getmt',)), mock.patch.object(getmt, 'MT_DIR', str(self.mt)), mock.patch.object(getmt, 'ENGINE_DIR', str(self.mt / 'engine')), mock.patch.object(translators, 'MT_DIR', str(self.mt)), mock.patch.dict(os.environ, {translators.ENV: ''}), mock.patch.object(getmt, 'offered', lambda: None), mock.patch.object(getmt, '_records', self._no_network)]
        for p in self.patches:
            p.start()

    @staticmethod
    def _no_network(*_a, **_k):
        raise AssertionError('a test of the translators asked the network')

    def fake(self, absent=False):
        env = {translators.ENV: FAKE}
        if absent:
            env['PARSEH_FIXEDLINE_ABSENT'] = '1'
        patched_dict(os.environ, env)


@test("glosses: translators: the registry s order")
def _(t):
    me = Tree(t)
    look = Look()
    look.eq(ORDER, ('getmt', 'getquickmt', 'getnllb', 'getopusmt'))
    look.said(t, "the registry s order")


@test("glosses: translators: the first provider is the one that shipped")
def _(t):
    me = Tree(t)
    look = Look()
    look.eq([p.PROVIDER['id'] for p in translators.providers()], ['mozilla'])
    look.ok(translators.providers()[0] is getmt)
    P = getmt.PROVIDER
    for k in ('id', 'name', 'source', 'licence', 'engine', 'runs', 'script'):
        look.ok(P.get(k))
    look.eq(P['runs'], 'page')
    t.ok((REPO / P['script']).is_file(), 'its page-side adapter is a file of lib/')
    look.said(t, "the first provider is the one that shipped")


@test("glosses: translators: nothing installed nothing served but offered")
def _(t):
    me = Tree(t)
    look = Look()
    look.eq(translators.serving('fa', 'en'), None)
    look.eq(translators.describe('fa', 'en'), None)
    t.ok(translators.offering('fa', 'en') is getmt, 'a get of fa-en fetches from the first provider')
    look.ok(translators.can('fa', 'en'))
    look.no(translators.available('fa', 'en'))
    look.said(t, "nothing installed nothing served but offered")


@test("glosses: translators: no provider has the direction")
def _(t):
    me = Tree(t)
    look = Look()
    for a, b in (('fa', 'it'), ('it', 'it'), ('ar.egy', 'en')):
        look.eq(translators.offering(a, b), None)
        look.eq(translators.describe(a, b), None)
        look.no(translators.can(a, b))
    look.has('Persian', translators.why_none('fa', 'it'))
    look.said(t, "no provider has the direction")


# An install that held models before the seam keeps translating without fetching again.


@test("glosses: translators: found where it was and described at the same addresses")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt, (('it', 'en'), ('fa', 'en')))
    before = sorted((p.name for p in me.mt.rglob('*')))
    look.eq(translators.installed(), [('fa', 'en'), ('it', 'en')])
    look.ok(translators.serving('it', 'en') is getmt)
    d = translators.describe('it', 'en')
    look.eq(d['provider'], 'mozilla')
    look.eq(d['runs'], 'page')
    look.eq(d['files'], {'model': '/mt/it-en/', 'engine': '/mt/engine/'})
    look.eq(d['script'], '/mt/api/adapter/mozilla.js')
    look.eq(translators.adapter_path('mozilla'), str(REPO / 'lib' / 'getmt.js'))
    look.eq(d['source'], getmt.MODEL_SOURCE)
    look.ok(d['engine'].startswith('bergamot-translator'))
    look.eq(d['model'], 'it-en 1.0')
    look.eq(sorted((p.name for p in me.mt.rglob('*'))), before)
    look.said(t, "found where it was and described at the same addresses")


@test("glosses: translators: remove takes the pair and leaves the engine")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt, (('it', 'en'), ('fa', 'en')))
    whole = sum((f.stat().st_size for f in (me.mt / 'it-en').iterdir()))
    freed = translators.remove('it', 'en')
    look.eq(freed, whole)
    look.no((me.mt / 'it-en').exists())
    look.ok((me.mt / 'fa-en').is_dir())
    look.ok(getmt.engine_ready())
    look.eq(translators.installed(), [('fa', 'en')])
    look.said(t, "remove takes the pair and leaves the engine")


@test("glosses: translators: settings door reads the registry")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    import lookuppage
    rows = {m['code']: m for m in lookuppage.models()}
    look.eq([r['gloss'] for r in rows['it']['have']], ['en'])
    look.eq(rows['it']['have'][0]['provider'], 'mozilla')
    look.eq(rows['it']['have'][0]['size'], translators.size('it', 'en'))
    look.has('en', rows['fa']['can'])
    look.lacks('it', rows['fa']['can'])
    look.has('Persian', rows['fa']['why']['it'])
    look.eq(lookuppage.MODULES['model'], 'translators')
    eng = lookuppage.engines()
    look.eq([(e['provider'], e['have']) for e in eng], [('mozilla', True)])
    look.said(t, "settings door reads the registry")


# THE REGISTRY GETS AND CHECKS a direction (S1 5.1, "how a model is ... fetched, checked"): translators.build
#     fetches the first provider's engine and model from a stand-in of the service on 127.0.0.1 (its list of records,
#     the attachments and the engine pinned by their SHA-256), each file checked against its digest; a file whose
#     bytes are not the record's is refused and nothing is installed.


class Fetch(Tree):

    def __init__(self, t):
        self.t = t
        super().__init__(t)
        import hashlib
        files = {}
        self.engine = {}
        for f in getmt.ENGINE_FILES:
            body = ("// the engine's %s" % f).encode()
            files['/engine/' + f] = body
            self.engine[f] = (hashlib.sha256(body).hexdigest(), len(body))
        self.records = []
        for kind, name in (('model', 'model.iten.bin'), ('lex', 'lex.iten.bin'), ('vocab', 'vocab.iten.spm')):
            body = ('%s of it-en ' % kind).encode() * 50
            files['/att/it-en/' + name] = body
            self.records.append({'fromLang': 'it', 'toLang': 'en', 'fileType': kind, 'version': '1.0', 'attachment': {'location': 'it-en/' + name, 'filename': name, 'size': len(body), 'hash': hashlib.sha256(body).hexdigest()}})
        self.files, self.asked = files, []

        def service(url, _data):
            path = url.split('://service.test', 1)[1]
            self.asked.append(path)
            if path not in self.files:
                raise urllib.error.HTTPError(url, 404, 'Not Found', None, None)
            return self.files[path]
        web.answers((r'^https://service\.test/', service))
        getmt.ATTACH, getmt.ENGINE_BASE, getmt.ENGINE_SHA256 = 'https://service.test/att/', 'https://service.test/engine', self.engine
        getmt._records = lambda say=print: list(self.records)


@test("glosses: translators: got through the registry each file checked")
def _(t):
    me = Fetch(t)
    look = Look()
    look.no(translators.available('it', 'en'))
    got = translators.build('it', 'en', say=lambda *_a: None)
    look.ok(translators.available('it', 'en'))
    look.ok(translators.serving('it', 'en') is getmt)
    whole = sum((len(b) for k, b in me.files.items() if k.startswith('/att/')))
    look.eq(translators.size('it', 'en'), got)
    look.ok(got >= whole)
    t.ok(getmt.engine_ready() and getmt.engine_matches(), 'the engine, checked against its pins')
    look.eq(translators.describe('it', 'en')['model'], 'it-en 1.0')
    look.eq(sorted(me.asked), sorted(me.files))
    look.said(t, "got through the registry each file checked")


@test("glosses: translators: a file that is not the records is refused and nothing installed")
def _(t):
    me = Fetch(t)
    look = Look()
    me.files['/att/it-en/lex.iten.bin'] = b'some other bytes' * 50
    e = look.refused(SystemExit, translators.build, 'it', 'en', say=lambda *_a: None)
    look.has('SHA-256', str(e))
    look.no(translators.available('it', 'en'))
    look.eq(translators.installed(), [])
    t.eq(bool((me.mt / 'it-en').exists()), False, 'nothing renamed into place')
    look.refused(SystemExit, translators.build, 'fa', 'it', say=lambda *_a: None)
    look.said(t, "a file that is not the records is refused and nothing installed")


@test("glosses: translators: first installed in order then the preference")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    look.eq([p.PROVIDER['id'] for p in translators.providers()], ['mozilla', 'fixedline'])
    t.eq(translators.serving('it', 'en').PROVIDER['id'], 'mozilla', "the first in the registry's order")
    translators.set_prefer('it', 'en', 'fixedline')
    look.eq(translators.prefer('it', 'en'), 'fixedline')
    t.eq(translators.serving('it', 'en').PROVIDER['id'], 'fixedline', 'the preference overrides')
    look.eq(translators.describe('it', 'en')['provider'], 'fixedline')
    look.eq(translators.serving('fa', 'en'), None)
    translators.set_prefer('it', 'en', '')
    look.eq(translators.serving('it', 'en').PROVIDER['id'], 'mozilla')
    look.refused(ValueError, translators.set_prefer, 'it', 'en', 'nobody')
    look.said(t, "first installed in order then the preference")


@test("glosses: translators: whose reliability is said follows the provider that serves")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    d = translators.describe('it', 'en')
    look.eq(d['reliability'], getmt.PROVIDER['reliability'])
    look.eq(d['reliability_card'], getmt.PROVIDER['reliability_card'])
    look.ok(d['reliability'].startswith('Often wrong'))
    look.eq(d['reliability_credit'], 'Often wrong: a small model made it, and no person checked it.')
    translators.set_prefer('it', 'en', 'fixedline')
    d = translators.describe('it', 'en')
    t.eq([d[k] for k in ('reliability', 'reliability_card', 'reliability_credit')], ["THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY."] * 3, 'its one line, which the card and the sheet fall back to')
    look.said(t, "whose reliability is said follows the provider that serves")


@test("glosses: translators: the new translators say one sentence everywhere")
def _(t):
    me = Tree(t)
    look = Look()
    import getquickmt, getnllb, getopusmt
    for m in (getquickmt, getnllb, getopusmt):
        got = translators.reliability(m)
        look.eq([got[k] for k in ('reliability', 'reliability_card', 'reliability_credit')], ['A machine made it, and no person checked it.'] * 3)
    look.said(t, "the new translators say one sentence everywhere")


@test("glosses: translators: a provider that says nothing of its reliability claims nothing")
def _(t):
    me = Tree(t)
    look = Look()
    me.fake()
    p = translators.get('fixedline')
    with mock.patch.dict(p.PROVIDER):
        del p.PROVIDER['reliability']
        d = translators.describe('it', 'en')
    look.eq([d[k] for k in ('reliability', 'reliability_card', 'reliability_credit')], [translators.RELIABILITY_UNKNOWN] * 3)
    look.no(re.search('often|small|rarely|seldom|always|never|wrong', translators.RELIABILITY_UNKNOWN.lower()))
    look.said(t, "a provider that says nothing of its reliability claims nothing")


@test("glosses: translators: a preferred provider not installed gives way")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake(absent=True)
    translators.set_prefer('it', 'en', 'fixedline')
    look.eq(translators.serving('it', 'en').PROVIDER['id'], 'mozilla')
    look.said(t, "a preferred provider not installed gives way")


# a0.8.3, more translators (the brief's 5.1): which a machine has, the one got last in use when nobody chose,
#     removing the one in use, a translator that fails, sentences, and the Reading help page's rows.


@test("glosses: translators: a provider not present here is not listed offered or credited")
def _(t):
    me = Tree(t)
    look = Look()
    me.fake()
    p = translators.every()[-1]
    look.eq(p.PROVIDER['id'], 'fixedline')
    with mock.patch.object(p, 'present', lambda: False, create=True):
        look.eq([translators.pid(x) for x in translators.providers()], ['mozilla'])
        look.eq(translators.describe('it', 'en'), None)
        look.eq(translators.get('fixedline'), None)
        look.eq([r['provider'] for r in translators.rows('it', 'en')], ['mozilla'])
        import notices
        look.lacks('model:fixedline', notices.credits())
        look.refused(ValueError, translators.set_prefer, 'it', 'en', 'fixedline')
    look.said(t, "a provider not present here is not listed offered or credited")


@test("glosses: translators: the one got last serves where nobody chose")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    t.eq(translators.serving('it', 'en').PROVIDER['id'], 'mozilla', "nothing got: the registry's order")
    translators.note_got('fixedline')
    t.eq(translators.serving('it', 'en').PROVIDER['id'], 'fixedline', 'got last')
    translators.note_got('mozilla')
    look.eq(translators.serving('it', 'en').PROVIDER['id'], 'mozilla')
    translators.set_prefer('it', 'en', 'fixedline')
    t.eq(translators.serving('it', 'en').PROVIDER['id'], 'fixedline', "the person's choice first")
    data = json.loads((me.mt / translators.PREFS).read_text(encoding='utf-8'))
    look.eq(data['prefer'], {'it-en': 'fixedline'})
    look.eq(set(data['got']), {'fixedline', 'mozilla'})
    translators.note_got('fixedline')
    t.eq(translators.preferences(), {'it-en': 'fixedline'}, 'a get keeps the choice')
    look.said(t, "the one got last serves where nobody chose")


@test("glosses: translators: a build ends with the provider got last")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    translators.note_got('mozilla')
    translators.build('it', 'en', say=lambda *_: None, provider_id='fixedline')
    look.eq(translators.serving('it', 'en').PROVIDER['id'], 'fixedline')
    look.refused(SystemExit, translators.build, 'fa', 'en', say=lambda *_: None, provider_id='fixedline')
    look.said(t, "a build ends with the provider got last")


@test("glosses: translators: removing the one in use leaves the next")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    translators.set_prefer('it', 'en', 'mozilla')
    look.eq(translators.serving('it', 'en').PROVIDER['id'], 'mozilla')
    translators.remove('it', 'en', provider_id='mozilla')
    t.eq(bool((me.mt / 'it-en').exists()), False, "only the named one's files went")
    look.eq(translators.serving('it', 'en').PROVIDER['id'], 'fixedline')
    look.eq(translators.describe('it', 'en')['fallbacks'], [])
    look.said(t, "removing the one in use leaves the next")


@test("glosses: translators: the others installed are named to fall back on")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    d = translators.describe('it', 'en')
    look.eq(d['provider'], 'mozilla')
    look.eq([f['provider'] for f in d['fallbacks']], ['fixedline'])
    look.eq(d['fallbacks'][0]['runs'], 'server')
    look.eq(d['fallbacks'][0]['reliability'], "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.")
    look.said(t, "the others installed are named to fall back on")


@test("glosses: translators: a failure is written in the log without the text")
def _(t):
    me = Tree(t)
    look = Look()
    err = io.StringIO()
    with mock.patch.object(sys, 'stderr', err):
        translators.fault('fixedline', 'it', 'en', RuntimeError('its runtime\nwent away'))
    line = err.getvalue()
    look.eq(line, '[translators] fixedline failed on it-en: its runtime went away\n')
    look.said(t, "a failure is written in the log without the text")


@test("glosses: translators: a sentence translator gets sentences and its answers joined")
def _(t):
    me = Tree(t)
    look = Look()
    me.fake()
    p = translators.get('fixedline')
    asked = []
    with mock.patch.dict(p.PROVIDER, {'sentences': True}), mock.patch.object(p, 'translate', lambda a, b, it: asked.append(list(it)) or ['<%s>' % x for x in it]):
        out = translators.translate('fixedline', 'it', 'en', ['Il forno è caldo. Ciao! Sì.', '', 'Una frase'])
        look.ok(translators.describe('it', 'en')['sentences'])
    t.eq(asked, [['Il forno è caldo.', 'Ciao!', 'Sì.', 'Una frase']], 'one list, every sentence')
    look.eq(out, ['<Il forno è caldo.> <Ciao!> <Sì.>', '', '<Una frase>'])
    t.eq(translators.join('ja', ['犬です。', '猫です。']), '犬です。猫です。', 'no space where none is written')
    look.eq(translators.join('fa', ['یک.', 'دو.']), 'یک. دو.')
    look.eq(translators.cut('fa', ['سلام. خوبی؟']), [['سلام.', 'خوبی؟']])
    look.said(t, "a sentence translator gets sentences and its answers joined")


@test("glosses: translators: a get or a removal may name its translator")
def _(t):
    me = Tree(t)
    look = Look()
    import lookuppage
    look.eq((lookuppage.args_for('model', 'it-en'), lookuppage.kwargs_for('model', 'it-en')), (('it', 'en'), {}))
    look.eq((lookuppage.args_for('model', 'it-en~fixedline'), lookuppage.kwargs_for('model', 'it-en~fixedline')), (('it', 'en'), {'provider_id': 'fixedline'}))
    look.eq(lookuppage.kwargs_for('corpus', 'it-en'), {})
    old_install(me.mt)
    me.fake()
    look.eq(translators.plan('it', 'en', probe=False, provider_id='fixedline')['download'], 0)
    translators.remove('it', 'en', provider_id='fixedline')
    t.ok((me.mt / 'it-en').is_dir(), "the other translator's files stay")
    look.said(t, "a get or a removal may name its translator")


@test("glosses: translators: the rows of the reading help page")
def _(t):
    me = Tree(t)
    look = Look()
    old_install(me.mt)
    me.fake()
    rows = {r['provider']: r for r in translators.rows('it', 'en')}
    t.eq(list(rows), ['mozilla', 'fixedline'], "the registry's order")
    look.ok(rows['mozilla']['in_use'] and (not rows['fixedline']['in_use']))
    look.ok(all((r['installed'] and r['can'] and (not r['chosen']) for r in rows.values())))
    look.ok(rows['mozilla']['size'] > 0)
    translators.set_prefer('it', 'en', 'fixedline')
    rows = {r['provider']: r for r in translators.rows('it', 'en')}
    look.ok(rows['fixedline']['in_use'] and rows['fixedline']['chosen'])
    rows = {r['provider']: r for r in translators.rows('fa', 'en')}
    look.no(rows['fixedline']['can'])
    look.no(any((r['in_use'] for r in rows.values())))
    for r in rows.values():
        for k in ('name', 'source', 'licence', 'runs', 'needs', 'shared', 'memory', 'why_none', 'reliability'):
            look.has(k, r)
    look.said(t, "the rows of the reading help page")


# The made-up provider, registered by the environment alone.


@test("glosses: translators: it serves its one direction through the registry")
def _(t):
    me = Tree(t)
    look = Look()
    me.fake()
    d = translators.describe('it', 'en')
    look.eq((d['provider'], d['name'], d['runs']), ('fixedline', 'The made-up translator of the tests', 'server'))
    look.lacks('script', d)
    look.eq(translators.translate('fixedline', 'it', 'en', ['Il forno è caldo.', 'Ciao.']), ['THE FIXED LINE OF THE MADE-UP TRANSLATOR'] * 2)
    t.eq(translators.describe('fa', 'en'), None, 'only its one direction, and nothing else is installed')
    look.refused(ValueError, translators.translate, 'fixedline', 'fa', 'en', ['x'])
    look.refused(ValueError, translators.translate, 'mozilla', 'it', 'en', ['x'])
    look.refused(ValueError, translators.translate, 'fixedline', 'it', 'en', 'not a list')
    look.said(t, "it serves its one direction through the registry")


@test("glosses: translators: the licences page and the language page name it")
def _(t):
    me = Tree(t)
    look = Look()
    me.fake()
    import notices
    import langfeatures
    page = notices.page()
    cr = notices.credits()
    look.has('model:fixedline', cr)
    look.has('The made-up translator of the tests', cr['model:fixedline'][0])
    look.has('model:mozilla', cr)
    works = ''.join(notices.fetched() if isinstance(notices.fetched(), str) else map(str, notices.fetched()))
    look.has('The made-up translator of the tests', works)
    look.has('The made-up translator of the tests', page)
    look.has('CC0 (a test fixture)', page)
    it = [f for f in langfeatures.features('it') if f.key == 'translation'][0]
    look.has('The made-up translator of the tests', it.says)
    fa = [f for f in langfeatures.features('fa') if f.key == 'translation'][0]
    look.lacks('made-up', fa.says)
    look.said(t, "the licences page and the language page name it")


@test("glosses: translators: it is known nowhere but the registry and its file")
def _(t):
    me = Tree(t)
    look = Look()
    hits = [rel for rel, text in scanned_files() if 'fixedline' in text and (not rel.endswith('.md'))]
    look.eq(hits, [])
    look.said(t, "it is known nowhere but the registry and its file")


NAMES = re.compile(r"bergamot|mozilla|firefox", re.I)


ALLOWED = {"lib/getmt.py", "lib/getmt.js", "html-guide/markdown/lookup-and-languages/translation-model.md",
           "html-guide/markdown/reference/licences.md"}


HISTORY = {"CHANGELOG.md", "html-guide/markdown/reference/whats-new.md"}


NOT_SCANNED = ("tests/", "html-guide/site/", "lib/mathjax/", "lib/fonts/", "lib/speechmodel-assets/",
               "node_modules/", "__pycache__/", ".git/", ".claude/")


DATA = ("books", "config", "corpus", "dict", "mt", "words", "exercises", "clips", "arasaac", "texmf", "anki",
        "markdown/library", "markdown/latex", "youtube/videos", "youtube/anki", ".tmp", ".tls")


OTHER = re.compile(r"Mozilla\s+Common\s+Voice|commonvoice\.mozilla\.org|Mozilla\s+Data\s+Collective|mozilla\.org/MPL|Mozilla/5\.0"
                   r"|Mozilla's\s+request\s+not\s+to\s+re-share\s+its\s+datasets"
                   # a0.8.3, yt-firefox-link: Mozilla as the Parseh link extension's signer, its store and its tool
                   r"|Mozilla\s+(?:has\s+)?sign(?:s|ed)\b|signed\s+by\s+Mozilla|with\s+Mozilla\b"
                   r"|Mozilla(?:'s)?\s+signature|Mozilla's[\s#]+(?:store|tool|declaration)"
                   r"|addons\.mozilla\.org|mozilla\\?\.rsa", re.I)


NEAR_BROWSER = re.compile(r"translat|\bmodels?\b|\bservice\b", re.I)


def repository_files():
    """Every file of the repository by its path from REPO: what is under DATA, in a folder .gitignore names or in a
    dot-folder (but .github, which is Parseh's) is nobody's to read."""
    ignored = [n.strip().strip("/") for n in (REPO / ".gitignore").read_text(encoding="utf-8").split("\n") if n.strip().endswith("/")]
    names = []
    for p in REPO.rglob("*"):
        rel = p.relative_to(REPO).as_posix()
        if any(rel == d or rel.startswith(d + "/") for d in [*DATA, *ignored]):
            continue
        if not rel.startswith(".") or rel.startswith(".github/"):
            names.append(rel)
    return sorted(n for n in names if (REPO / n).is_file())


def text_of(rel):
    """The file's text, or None for a file that is not text (a NUL in it)."""
    try:
        raw = (REPO / rel).read_bytes()
    except OSError:
        return None
    return None if b"\0" in raw else raw.decode("utf-8", errors="replace")


def scanned_files():
    """[(path, text)] of every text file of Parseh's own that is not ALLOWED or HISTORY."""
    out = []
    for rel in repository_files():
        if rel in ALLOWED or rel in HISTORY or rel.startswith(NOT_SCANNED) or \
                any(("/" + d) in rel for d in NOT_SCANNED[-4:-2]):
            continue
        text = text_of(rel)
        if text is not None:
            out.append((rel, text))
    return out


def is_mention(lines, i):
    """Does line i name the translator?  The engine's name always does; the models' maker wherever no other sense
    holds the word (OTHER, which may run over a line's end); the browser beside a word of translating."""
    line = lines[i]
    if re.search(r"bergamot", line, re.I):
        return True
    prev = lines[i - 1] if i else ""
    nxt = lines[i + 1] if i + 1 < len(lines) else ""
    window = prev + " " + line + " " + nxt
    at = len(prev) + 1
    spans = [m.span() for m in OTHER.finditer(window)]
    for m in NAMES.finditer(line):
        pos = at + m.start()
        if any(a <= pos < b for a, b in spans):
            continue
        if m.group(0).lower() == "mozilla":
            return True
        if m.group(0).lower() == "firefox" and NEAR_BROWSER.search(OTHER.sub(" ", line)):
            return True
    return False


def translator_mentions(files=None):
    """[(file, line number, line)] where the three names stand as the translator's."""
    out = []
    for rel, text in (scanned_files() if files is None else files):
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if NAMES.search(line) and is_mention(lines, i):
                out.append((rel, i + 1, line.strip()))
    return out


@test("glosses: translators: only in the provider its licence entry and its guide page")
def _(t):
    back(getmt, translators)
    look = Look()
    found = translator_mentions()
    look.eq(found, [])
    look.said(t, "only in the provider its licence entry and its guide page")


@test("glosses: translators: the rule notices a mention")
def _(t):
    back(getmt, translators)
    look = Look()
    text = "one\nThe models are Mozilla's, about 20 MB a pair.\nthe engine is bergamot\nMozilla Common Voice sentences are translated by CoVoST.\nIt was tried in Firefox.\n# Get the files from Mozilla.\nsee https://www.mozilla.org/MPL/2.0/\nthe service Firefox Translations uses\n"
    got = [n for _f, n, _l in translator_mentions([('x.md', text)])]
    look.eq(got, [2, 3, 6, 8])
    look.said(t, "the rule notices a mention")


@test("glosses: translators: every text file of parseh is scanned")
def _(t):
    back(getmt, translators)
    look = Look()
    names = {rel for rel, _t in scanned_files()}
    for rel in ('youtube/serve.py', 'index.html', 'html-guide/engine/site.py', 'html-guide/assets/guide.js', 'environment.yml', '.github/workflows/release.yml', 'html-guide/assets/favicon.svg', 'lib/lookuppage.py', 'lib/sw.js', 'lib/mt.js', 'lib/translators.py', 'serve.py'):
        if (REPO / rel).is_file():
            look.has(rel, names)
    t.ok(len(names) > 600, 'the whole repository, not a list of folders')
    for rel in ALLOWED | HISTORY:
        look.lacks(rel, names)
    look.no([n for n in names if n.startswith(('tests/', 'html-guide/site/'))])
    look.said(t, "every text file of parseh is scanned")


# EVERY USER GOES THROUGH THE SEAM (S1 5.1): no file of Parseh but the registry reaches the provider's module
#     or its page-side adapter by name; the pages translate only through lib/mt.js (ParsehMT), the offline worker
#     refuses the seam's whole address, and a page never names an engine.


@test("glosses: translators: only the registry imports the provider")
def _(t):
    back(getmt, translators)
    look = Look()
    imports = re.compile('^\\s*(?:import\\s+[\\w\\s,]*\\bgetmt\\b|from\\s+getmt\\s+import)|importlib\\.import_module\\(\\s*[\\"\']getmt', re.M)
    hits = [rel for rel, text in scanned_files() if rel.endswith('.py') and imports.search(text)]
    t.eq(hits, [], 'a module that reaches the first provider without the registry')
    look.has('getmt', translators.ORDER)
    look.said(t, "only the registry imports the provider")


@test("glosses: translators: no page loads the adapter or names an engine")
def _(t):
    back(getmt, translators)
    look = Look()
    ids = [p.PROVIDER['id'] for p in translators.providers()]
    engines = [p.PROVIDER['engine'] for p in translators.providers()]
    word = re.compile('getmt\\.js|ParsehMT\\.engine\\(|[\'\\"](?:%s)[\'\\"]' % '|'.join(map(re.escape, ids + engines)))
    adapters = {p.PROVIDER['script'] for p in translators.every() if p.PROVIDER.get('script')}
    hits = []
    own = {'lib/%s.py' % name for name in translators.ORDER}
    for rel, text in scanned_files():
        if rel in ('lib/mt.js', 'lib/translators.py', 'serve.py') or rel in own or rel in adapters or (not rel.endswith(('.js', '.html', '.py'))):
            continue
        for i, line in enumerate(text.split('\n'), 1):
            if word.search(line):
                hits.append('%s:%d  %s' % (rel, i, line.strip()))
    look.eq(hits, [])
    look.said(t, "no page loads the adapter or names an engine")


@test("glosses: translators: the offline worker refuses the seams address")
def _(t):
    back(getmt, translators)
    look = Look()
    sw = (REPO / 'lib' / 'sw.js').read_text(encoding='utf-8')
    block = sw[sw.index('const NEEDS_COMPUTER = ['):]
    block = block[:block.index('];')]
    look.has('/\\/mt\\//', block)
    look.eq(translators.URL, '/mt/')
    with tempfile.TemporaryDirectory(dir=str(t.tmp)) as d, mock.patch.object(getmt, 'MT_DIR', d), mock.patch.object(getmt, 'ENGINE_DIR', d + '/engine'), mock.patch.object(translators, 'MT_DIR', d), mock.patch.dict(os.environ, {translators.ENV: ''}):
        old_install(Path(d))
        desc = translators.describe('it', 'en')
    for url in list(desc['files'].values()) + [desc['script']]:
        look.ok(url.startswith(translators.URL))
    look.said(t, "the offline worker refuses the seams address")


