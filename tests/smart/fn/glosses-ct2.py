# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators that run in CTranslate2 on a computer (a0.8.3, the more-translators brief, 5.2-5.4):
lib/ct2translate.py (their program and worker), lib/ct2worker.py (the worker itself), lib/getquickmt.py and
lib/getnllb.py (the two providers), and what lib/getstt.py gives them (one program, shared with speech).

  * every language Parseh has, both ways, and the pairs without English: offered or refused in a sentence;
  * the pins: a commit and every file's size and SHA-256, only the files CTranslate2 and the tokenizer read;
  * the plan: the model's files, and the program where it is still to come; nothing fetched twice;
  * NLLB's one model: listed under every pair as the same download, removed everywhere at once;
  * THE WORKER, run for real as a child process with a STAND-IN RUNTIME (a folder of three small modules in
    place of CTranslate2, SentencePiece and the tokenizers): a model loaded on first use, one at a time, the
    same answer twice, a text of three sentences answered as three, let go when idle, refused where the memory
    is short, stopped with the server, never in the app mode;
  * the licence entries and the guide's pages; and the reliability line, which claims nothing.

NO NETWORK: lib/download.py's fetch and pip are refused for every test, and nothing is fetched.
"""
from pathlib import Path
from unittest import mock
import json
import os
import re
import textwrap
import time

import ct2translate
import download
import door
from fn import test
import getnllb
import getquickmt
import getstt
import languages
import scene
import translators

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
patched, patched_dict = scene.LOADED["dictionary-fn"].patched, scene.LOADED["dictionary-fn"].patched_dict


REPO = door.ROOT


TMP_ROOT = os.environ.get("TMPDIR") or os.path.join(os.path.expanduser("~"), ".cache", "parseh-tests-tmp")


TEN = ("fa", "ar", "ja", "zh", "hi", "tr", "de", "es", "fr", "it")


ELEVEN = TEN + ("ca",)


STAND_IN = {
    "ctranslate2.py": '''
        import os, json
        class _R:
            def __init__(self, hyps): self.hypotheses = hyps
        class Translator:
            def __init__(self, folder, device="cpu", compute_type="default", inter_threads=1, intra_threads=0):
                self.folder = folder
                with open(os.path.join(folder, "model.bin"), "rb") as f:
                    f.read(16)
                self.ballast = bytearray(int(os.environ.get("STAND_IN_BALLAST", "0")))
                with open(os.path.join(os.environ["STAND_IN_LOG"], "loads"), "a") as f:
                    f.write(json.dumps({"folder": folder, "compute": compute_type, "threads": intra_threads}) + "\\n")
            def translate_batch(self, batch, target_prefix=None, beam_size=1, num_hypotheses=1,
                                max_decoding_length=256, no_repeat_ngram_size=0, disable_unk=False,
                                max_batch_size=0):
                out = []
                for i, src in enumerate(batch):
                    if "CRASH" in src:
                        os._exit(3)
                    mark = target_prefix[i] if target_prefix else ["<" + os.path.basename(self.folder) + ">"]
                    body = [p.upper() for p in src if p != "</s>" and not p.endswith("_Arab") and "_" not in p]
                    with open(os.path.join(os.environ["STAND_IN_LOG"], "asks"), "a") as f:
                        f.write(json.dumps({"src": src, "prefix": target_prefix, "beam": beam_size,
                                            "longest": max_decoding_length, "no_repeat": no_repeat_ngram_size}) + "\\n")
                    hyps = [(mark + body)[:max_decoding_length]]
                    if "copyme" in src:          # the sentence copied, then translated, first in the beam
                        hyps.insert(0, mark + [p for p in src if p != "</s>" and "_" not in p] + body)
                    out.append(_R(hyps[:num_hypotheses]))
                return out
    ''',
    "sentencepiece.py": '''
        class SentencePieceProcessor:
            def __init__(self, model_file):
                open(model_file, "rb").close()
            def encode(self, text, out_type=str):
                return text.split()
            def decode(self, pieces):
                return " ".join(p for p in pieces if not p.startswith("<"))
    ''',
    "tokenizers.py": '''
        class _E:
            def __init__(self, t): self.tokens = t
        class Tokenizer:
            @classmethod
            def from_file(cls, path):
                open(path, "rb").close()
                t = cls(); t.ids = {}; return t
            def encode(self, text, add_special_tokens=True):
                return _E(text.split())
            def token_to_id(self, tok):
                return self.ids.setdefault(tok, len(self.ids))
            def decode(self, ids, skip_special_tokens=True):
                back = {v: k for k, v in self.ids.items()}
                return " ".join(back[i] for i in ids if "_" not in back[i])
    ''',
}


def make_model(folder, files):
    """A model's folder as a Get leaves it: every pinned file at its pinned size (sparse: nothing is written),
    and its meta.json."""
    os.makedirs(folder, exist_ok=True)
    for name, (_sha, size) in files.items():
        with open(os.path.join(folder, name), "wb") as f:
            f.truncate(size)
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"revision": "a" * 40, "built": "2026-12-11"}, f)


AS_READ = {"why_not": ct2translate.why_not, "app_mode": ct2translate.app_mode}


def make_file(path, size):
    with open(path, "wb") as f:
        f.truncate(size)


def _no_network(*_a, **_k):
    raise AssertionError("a test of the CTranslate2 translators asked the network")


# mt/ and stt/ in a temporary tree, the stand-in runtime ready, the network refused.


class Tree:

    def __init__(self, t):
        back(ct2translate, download, getnllb, getquickmt, getstt, languages, translators)
        t.door()
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(str(t.tmp))
        self.mt = self.tmp / 'mt'
        self.mt.mkdir()
        self.runtime = self.tmp / 'runtime'
        self.runtime.mkdir()
        for name, text in STAND_IN.items():
            (self.runtime / name).write_text(textwrap.dedent(text), encoding='utf-8')
        self.log = self.tmp / 'log'
        self.log.mkdir()
        self.free = [64000000000]
        self.patches = [mock.patch.object(translators, 'MT_DIR', str(self.mt)), mock.patch.object(getstt, 'STT_DIR', str(self.tmp / 'stt')), mock.patch.dict(os.environ, {translators.ENV: '', 'STAND_IN_LOG': str(self.log)}), mock.patch.object(ct2translate, 'runtime_path', lambda: str(self.runtime)), mock.patch.object(ct2translate, 'why_not', lambda: ''), mock.patch.object(ct2translate, 'app_mode', lambda: False), mock.patch.object(ct2translate, 'free_memory', lambda: self.free[0]), mock.patch.object(download, 'fetch', _no_network), mock.patch.object(getstt, '_install_runtime', _no_network)]
        for p in self.patches:
            p.start()

    def loads(self):
        try:
            return [json.loads(x) for x in (self.log / 'loads').read_text().splitlines()]
        except OSError:
            return []

    def asks(self):
        try:
            return [json.loads(x) for x in (self.log / 'asks').read_text().splitlines()]
        except OSError:
            return []

    def quickmt(self, a, b):
        make_model(getquickmt.folder(a, b), getquickmt.PINS['%s-%s' % (a, b)][1])

    def nllb(self):
        make_model(getnllb.folder(), getnllb.FILES)


# Every language Parseh has is covered or refused in words, never forgotten (the brief's section 4).


@test("glosses: ct2: the eleven and english are parseh s")
def _(t):
    look = Look()
    look.eq(set(languages.LANGS), set(ELEVEN) | {'en'})
    look.said(t, "the eleven and english are parseh s")


@test("glosses: ct2: quickmt has the ten with english both ways")
def _(t):
    look = Look()
    for code in TEN:
        for a, b in ((code, 'en'), ('en', code)):
            look.ok(getquickmt.can(a, b))
            look.eq(getquickmt.PINS['%s-%s' % (a, b)][1]['model.bin'][1] > 300000000, True)
    look.said(t, "quickmt has the ten with english both ways")


@test("glosses: ct2: quickmt refuses catalan and every pair without english in a sentence")
def _(t):
    look = Look()
    for a, b in (('ca', 'en'), ('en', 'ca')):
        look.no(getquickmt.can(a, b))
        look.eq(getquickmt.why_none(a, b), 'quickmt has no Catalan model.')
    for a in ELEVEN:
        for b in ELEVEN:
            if a == b:
                look.no(getquickmt.can(a, b))
                look.eq(getquickmt.why_none(a, b), 'A translation is between two languages.')
                continue
            look.no(getquickmt.can(a, b))
            said = getquickmt.why_none(a, b)
            look.ok(said.endswith('.') and said.count('. ') == 0)
            if 'ca' not in (a, b):
                look.has('only to and from English', said)
                look.has(languages.LANGS[a].name, said)
                look.has(languages.LANGS[b].name, said)
    look.eq(len(getquickmt.PINS), 20)
    look.said(t, "quickmt refuses catalan and every pair without english in a sentence")


@test("glosses: ct2: nllb has every pair of the eleven and english")
def _(t):
    look = Look()
    every = set(ELEVEN) | {'en'}
    for a in every:
        for b in every:
            look.eq(getnllb.can(a, b), a != b)
    look.eq(getnllb.why_none('fa', 'fa'), 'A translation is between two languages.')
    look.no(getnllb.can('ar.egy', 'en'))
    look.has('Arabic', getnllb.why_none('ar.egy', 'en'))
    look.said(t, "nllb has every pair of the eleven and english")


@test("glosses: ct2: the seam cuts three sentences of every language as three")
def _(t):
    look = Look()
    three = {'en': 'The weather is cold today. I would like a cup of tea. Tomorrow I will go to school.', 'fa': 'امروز هوا سرد است. من یک فنجان چای می\u200cخواهم. فردا به مدرسه می\u200cروم.', 'ar': 'الطقس بارد اليوم. أريد فنجانا من الشاي. غدا سأذهب إلى المدرسة.', 'ja': '今日は寒いです。お茶を一杯飲みたいです。明日は学校に行きます。', 'zh': '今天天气很冷。我想喝一杯茶。明天我要去学校。', 'hi': 'आज मौसम ठंडा है। मुझे एक कप चाय चाहिए। कल मैं स्कूल जाऊँगा।', 'tr': 'Bugün hava soğuk. Bir fincan çay istiyorum. Yarın okula gideceğim.', 'de': 'Heute ist es kalt. Ich möchte eine Tasse Tee. Morgen gehe ich zur Schule.', 'es': 'Hoy hace frío. Quiero una taza de té. Mañana iré a la escuela.', 'fr': "Il fait froid aujourd'hui. Je voudrais une tasse de thé. Demain, j'irai à l'école.", 'it': 'Oggi fa freddo. Vorrei una tazza di tè. Domani andrò a scuola.', 'ca': "Avui fa fred. Voldria una tassa de te. Demà aniré a l'escola."}
    look.eq(set(three), set(languages.LANGS))
    for code, text in three.items():
        look.eq(len(translators.cut(code, [text])[0]), 3)
    look.said(t, "the seam cuts three sentences of every language as three")


@test("glosses: ct2: nllb s codes are flores and stay in its module")
def _(t):
    look = Look()
    look.eq(getnllb.FLORES, {'fa': 'pes_Arab', 'ar': 'arb_Arab', 'ja': 'jpn_Jpan', 'zh': 'zho_Hans', 'hi': 'hin_Deva', 'tr': 'tur_Latn', 'de': 'deu_Latn', 'es': 'spa_Latn', 'fr': 'fra_Latn', 'it': 'ita_Latn', 'ca': 'cat_Latn', 'en': 'eng_Latn'})
    hits = [str(p.relative_to(REPO)) for p in (REPO / 'lib').rglob('*') if p.is_file() and p.suffix in ('.py', '.js', '.json') and (p.name != 'getnllb.py') and ('pes_Arab' in p.read_text(encoding='utf-8', errors='replace'))]
    look.eq(hits, [])
    look.said(t, "nllb s codes are flores and stay in its module")


class Pins:

    def __init__(self, t):
        self.t = t
        back(ct2translate, download, getnllb, getquickmt, getstt, languages, translators)
        t.door()
        self.look = Look()

    def check(self, revision, files):
        self.t.ok(re.search('^[0-9a-f]{40}$', revision), 'a commit, never `main`')
        for name, (sha, size) in files.items():
            self.look.ok(re.search('^[0-9a-f]{64}$', sha))
            self.look.ok(isinstance(size, int))
            self.look.ok(size > 0)
            self.t.ok('/' not in name, 'nothing of eole-model/ or any other folder')


@test("glosses: ct2: each quickmt direction is a commit and the files ctranslate2 reads")
def _(t):
    me = Pins(t)
    look = me.look
    for key, (rev, files) in getquickmt.PINS.items():
        me.check(rev, files)
        if 'joint.spm.model' in files:
            want = {'model.bin', 'config.json', 'shared_vocabulary.json', 'joint.spm.model'}
        else:
            want = {'model.bin', 'config.json', 'source_vocabulary.json', 'target_vocabulary.json', 'src.spm.model', 'tgt.spm.model'}
        look.eq(set(files), want)
    t.eq(len({rev for rev, _f in getquickmt.PINS.values()}), 20, 'each direction its own commit')
    look.eq(len({f['model.bin'][0] for _r, f in getquickmt.PINS.values()}), 20)
    look.said(t, "each quickmt direction is a commit and the files ctranslate2 reads")


@test("glosses: ct2: nllb is one commit and four files")
def _(t):
    me = Pins(t)
    look = me.look
    me.check(getnllb.REVISION, getnllb.FILES)
    look.eq(set(getnllb.FILES), {'model.bin', 'config.json', 'shared_vocabulary.json', 'tokenizer.json'})
    look.eq(getnllb.REPO, 'OpenNMT/nllb-200-distilled-1.3B-ct2-int8')
    look.ok(ct2translate.files_size(getnllb.FILES) > 1300000000)
    look.said(t, "nllb is one commit and four files")


@test("glosses: ct2: the program s addition is pinned with the program")
def _(t):
    me = Pins(t)
    look = me.look
    look.eq(getstt.TRANSLATE_REQUIRED, (('sentencepiece', getstt.PIN['sentencepiece']),))
    look.lacks('sentencepiece', [d for d, _v in getstt.REQUIRED])
    extra = getstt._translate_requirements()
    look.ok(extra.startswith('sentencepiece==%s ' % getstt.PIN['sentencepiece']))
    look.eq(len(re.findall('--hash=sha256:[0-9a-f]{64}', extra)), 5)
    look.lacks('ctranslate2', extra)
    look.eq(set(getstt.TRANSLATE_EXTRA['download']), set(getstt.MEASURED['runtime']))
    look.said(t, "the program s addition is pinned with the program")


class Program:

    def __init__(self, t):
        back(ct2translate, download, getnllb, getquickmt, getstt, languages, translators)
        t.door()
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(str(t.tmp))
        patched(getstt, 'STT_DIR', str(self.tmp / 'stt'))

    def make(self, with_extra):
        folder = Path(getstt.runtime_folder())
        folder.mkdir(parents=True)
        dists = list(getstt.REQUIRED) + (list(getstt.TRANSLATE_REQUIRED) if with_extra else [])
        for d, v in dists:
            (folder / ('%s-%s.dist-info' % (d, v or '1.0'))).mkdir()
        return folder


@test("glosses: ct2: no program the whole of it and no speech model")
def _(t):
    me = Program(t)
    look = Look()
    with mock.patch.object(getstt, 'cannot_run', lambda: ''):
        look.eq(getstt.translating_missing(), ['sentencepiece'])
        look.no(getstt.translating_ready())
        look.eq(getstt.translating_plan(), getstt._runtime_plan())
    look.said(t, "no program the whole of it and no speech model")


@test("glosses: ct2: a program an earlier parseh made is topped up")
def _(t):
    me = Program(t)
    look = Look()
    with mock.patch.object(getstt, 'cannot_run', lambda: ''):
        me.make(with_extra=False)
        t.ok(getstt.runtime_ready(), "speech runs without the translators' addition")
        look.no(getstt.translating_ready())
        key = getstt.platform_key()
        look.eq(getstt.translating_plan(), (getstt.TRANSLATE_EXTRA['download'][key], getstt.TRANSLATE_EXTRA['kept'][key]))
        calls = []
        with mock.patch.object(getstt, '_install_runtime', lambda *a, **k: calls.append(k)), mock.patch.object(getstt, 'unavailable_reason', lambda: ''):
            look.refused(SystemExit, getstt.get_translating, say=lambda *_: None)
        t.eq([c.get('top_up') for c in calls], [True], 'the addition alone, not the program')
    look.said(t, "a program an earlier parseh made is topped up")


@test("glosses: ct2: a program made now has everything")
def _(t):
    me = Program(t)
    look = Look()
    with mock.patch.object(getstt, 'cannot_run', lambda: ''):
        me.make(with_extra=True)
        look.ok(getstt.translating_ready())
        look.eq(getstt.translating_plan(), (0, 0))
        with mock.patch.object(getstt, '_install_runtime', _no_network), mock.patch.object(getstt, 'unavailable_reason', lambda: ''):
            look.eq(getstt.get_translating(say=lambda *_: None), 0)
    look.said(t, "a program made now has everything")


def _(t):
    me = Program(t)
    with mock.patch.object(ct2translate, 'stop') as stop:
        getstt.remove('runtime')
    stop.assert_called_once_with()


@test("glosses: ct2: a plan is the model s files and the program still to come")
def _(t):
    me = Tree(t)
    look = Look()
    files = getquickmt.PINS['fa-en'][1]
    with mock.patch.object(ct2translate, 'runtime_plan', lambda: (0, 0)):
        p = translators.plan('fa', 'en', provider_id='quickmt')
        look.eq((p['download'], p['kept'], p['have'], p['measured']), (ct2translate.files_size(files), ct2translate.files_size(files), 0, True))
    with mock.patch.object(ct2translate, 'runtime_plan', lambda: (130000000, 434000000)):
        p = translators.plan('fa', 'en', provider_id='quickmt')
        look.eq(p['download'], ct2translate.files_size(files) + 130000000)
        look.eq(p['kept'], ct2translate.files_size(files) + 434000000)
        look.eq((p['program'], p['program_kept']), (130000000, 434000000))
    with mock.patch.object(ct2translate, 'runtime_plan', lambda: (None, None)):
        look.eq(translators.plan('fa', 'en', provider_id='quickmt')['download'], None)
    look.refused(SystemExit, translators.plan, 'ca', 'en', provider_id='quickmt')
    look.said(t, "a plan is the model s files and the program still to come")


@test("glosses: ct2: an interrupted get is counted and discarded")
def _(t):
    me = Tree(t)
    look = Look()
    part = Path(getquickmt.folder('fa', 'en') + '.part')
    part.mkdir(parents=True)
    (part / 'config.json').write_bytes(b'x' * 223)
    with mock.patch.object(ct2translate, 'runtime_plan', lambda: (0, 0)):
        look.eq(translators.plan('fa', 'en', provider_id='quickmt')['have'], 223)
    look.eq(translators.discard('fa', 'en', provider_id='quickmt'), 223)
    look.no(part.exists())
    look.said(t, "an interrupted get is counted and discarded")


@test("glosses: ct2: a get fetches each pinned file at its commit and checks it")
def _(t):
    me = Tree(t)
    look = Look()
    asked = []
    def fetch(url, dest, sha256=None, size=None, **_k):
        asked.append((url, sha256, size))
        with open(dest, 'wb') as f:
            f.truncate(size)
    with mock.patch.object(download, 'fetch', fetch), mock.patch.object(download, 'digest', lambda _p: '0'), mock.patch.object(ct2translate, 'runtime_plan', lambda: (0, 0)):
        translators.build('en', 'fr', say=lambda *_: None, provider_id='quickmt')
    rev, files = getquickmt.PINS['en-fr']
    look.eq(sorted(asked), sorted((('https://huggingface.co/quickmt/quickmt-en-fr/resolve/%s/%s' % (rev, n), sha, size) for n, (sha, size) in files.items())))
    look.ok(getquickmt.available('en', 'fr'))
    t.eq(translators.got(), {'quickmt': 1}, 'the one got last serves where nobody chose')
    look.eq(translators.serving('en', 'fr').PROVIDER['id'], 'quickmt')
    look.eq(getquickmt.about('en', 'fr')['version'], rev[:7])
    look.said(t, "a get fetches each pinned file at its commit and checks it")


@test("glosses: ct2: the program comes first on the same bar")
def _(t):
    me = Tree(t)
    look = Look()
    order = []
    with mock.patch.object(ct2translate, 'runtime_plan', lambda: (100, 300)), mock.patch.object(ct2translate, 'get_runtime', lambda say, progress, cancel, base=0, whole=None: order.append(('program', whole))), mock.patch.object(download, 'fetch', lambda url, dest, size=None, **k: order.append(('file', os.path.basename(dest))) or make_file(dest, size)), mock.patch.object(download, 'digest', lambda _p: '0'):
        getnllb.build('fa', 'it', say=lambda *_: None)
    look.eq(order[0], ('program', ct2translate.files_size(getnllb.FILES) + 100))
    look.eq(sorted((x[1] for x in order[1:])), sorted(getnllb.FILES))
    look.said(t, "the program comes first on the same bar")


@test("glosses: ct2: in the app a get is refused")
def _(t):
    me = Tree(t)
    look = Look()
    with mock.patch.object(ct2translate, 'why_not', AS_READ['why_not']), mock.patch.object(ct2translate, 'app_mode', lambda: True), look.raises(SystemExit) as e:
        getquickmt.build('fa', 'en', say=lambda *_: None)
    look.has('the app does not', str(e))
    look.said(t, "in the app a get is refused")


# NLLB: one model for every direction (`shared`).


@test("glosses: ct2: one download listed under every pair")
def _(t):
    me = Tree(t)
    look = Look()
    look.ok(getnllb.PROVIDER['shared'])
    look.eq(getnllb.installed(), [])
    me.nllb()
    pairs = getnllb.installed()
    look.eq(len(pairs), 12 * 11)
    look.has(('fa', 'it'), pairs)
    look.has(('it', 'fa'), pairs)
    t.eq({getnllb.size(a, b) for a, b in pairs}, {getnllb.size('fa', 'en')}, 'the same download')
    row = {r['provider']: r for r in translators.rows('fa', 'it')}['nllb']
    look.ok(row['shared'] and row['installed'] and row['in_use'])
    t.eq(translators.serving('fa', 'it').PROVIDER['id'], 'nllb', 'a pair without English')
    with mock.patch.object(ct2translate, 'runtime_plan', lambda: (0, 0)):
        look.eq(translators.plan('ja', 'ca', provider_id='nllb')['download'], 0)
        translators.build('ja', 'ca', say=lambda *_: None, provider_id='nllb')
    look.said(t, "one download listed under every pair")


@test("glosses: ct2: removed everywhere at once")
def _(t):
    me = Tree(t)
    look = Look()
    me.nllb()
    me.quickmt('fa', 'en')
    look.ok(translators.available('de', 'es'))
    translators.remove('de', 'es', provider_id='nllb')
    look.no(os.path.exists(getnllb.folder()))
    look.eq(getnllb.installed(), [])
    look.no(translators.available('fa', 'it'))
    t.ok(getquickmt.available('fa', 'en'), "another translator's files stay")
    look.said(t, "removed everywhere at once")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('fa', 'en')
    t.eq(me.loads(), [], 'nothing loaded before a sentence is asked for')
    look.eq(ct2translate.loaded(), None)
    one = translators.translate('quickmt', 'fa', 'en', ['salam donya'])
    two = translators.translate('quickmt', 'fa', 'en', ['salam donya'])
    look.eq(one, ['SALAM DONYA'])
    look.eq(one, two)
    t.eq(len(me.loads()), 1, 'kept while it is used')
    look.eq(ct2translate.loaded(), getquickmt.folder('fa', 'en'))
    load = me.loads()[0]
    look.eq((load['compute'], load['threads']), (ct2translate.COMPUTE, ct2translate._threads()))
    ask = me.asks()[0]
    t.eq(ask['src'], ['salam', 'donya', '</s>'], "the pieces and </s>, as quickmt's library has it")
    look.eq((ask['beam'], ask['no_repeat']), (ct2translate.BEAM_SIZE, ct2translate.NO_REPEAT_NGRAM))
    look.eq(ask['longest'], int(2 * ct2translate.LENGTH_RATIO) + ct2translate.LENGTH_EXTRA)
    look.said(t, "a model is loaded on first use and the same sentence gets the same answer")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('de', 'en')
    out = translators.translate('quickmt', 'de', 'en', ['Eins zwei. Drei vier! Fünf sechs?'])
    look.eq(out, ['EINS ZWEI. DREI VIER! FÜNF SECHS?'])
    t.eq([a['src'] for a in me.asks()], [['Eins', 'zwei.', '</s>'], ['Drei', 'vier!', '</s>'], ['Fünf', 'sechs?', '</s>']], 'one sentence at a time')
    look.said(t, "a text of three sentences comes back as three")


def _(t):
    me = Tree(t)
    look = Look()
    me.nllb()
    out = translators.translate('nllb', 'fa', 'it', ['salam donya'])
    look.eq(out, ['SALAM DONYA'])
    ask = me.asks()[0]
    look.eq(ask['src'], ['pes_Arab', 'salam', 'donya', '</s>'])
    look.eq(ask['prefix'], [['ita_Latn']])
    look.said(t, "nllb is given flores codes and its answer loses the target s")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('en', 'ja')
    look.ok(ct2translate.COPY_GUARD)
    look.eq(translators.translate('quickmt', 'en', 'ja', ['copyme please']), ['COPYME PLEASE'])
    with mock.patch.object(ct2translate, 'COPY_GUARD', False):
        ct2translate.stop()
        t.eq(translators.translate('quickmt', 'en', 'ja', ['copyme please']), ['copyme please COPYME PLEASE'], 'the fault the guard is for')
    import ct2worker
    t.eq(bool(ct2worker.copies('tom.', 'tom.')), False, 'an answer that IS the sentence is no copy')
    look.ok(ct2worker.copies('i would like a cup of tea.', 'I would like a cup of tea. お茶を飲みたい。'))
    look.said(t, "an answer that copies the sentence gives way to the next of the beam")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('fa', 'en')
    me.quickmt('en', 'fa')
    translators.translate('quickmt', 'fa', 'en', ['a'])
    first = ct2translate.WORKER_PROGRAM.process
    translators.translate('quickmt', 'en', 'fa', ['b'])
    t.ok(first.poll() is not None, "the first model's program ended before the second was loaded")
    look.eq([os.path.basename(x['folder']) for x in me.loads()], ['fa-en', 'en-fa'])
    look.eq(ct2translate.loaded(), getquickmt.folder('en', 'fa'))
    look.said(t, "one model in memory at a time")


def _(t):
    me = Tree(t)
    look = Look()
    look.eq(ct2translate.IDLE_MINUTES, 10)
    me.quickmt('fa', 'en')
    with mock.patch.object(ct2translate, 'IDLE_MINUTES', 1 / 60):
        translators.translate('quickmt', 'fa', 'en', ['a'])
        proc = ct2translate.WORKER_PROGRAM.process
        proc.wait(10)
    look.eq(ct2translate.loaded(), None)
    translators.translate('quickmt', 'fa', 'en', ['a'])
    t.eq(len(me.loads()), 2, 'loaded again on the next sentence')
    look.said(t, "let go after the idle minutes")


@test("glosses: ct2: too little memory is refused in a sentence and nothing is loaded")
def _(t):
    me = Tree(t)
    look = Look()
    me.nllb()
    me.free[0] = 300000000
    with mock.patch.dict(getnllb.PROVIDER, {'memory': 2000000000}), mock.patch.object(getnllb, 'MEMORY', 2000000000):
        e = look.refused(ct2translate.Refused, translators.translate, 'nllb', 'fa', 'it', ['salam'])
    said = str(e)
    look.has('NLLB-200 needs about 2.3 GB of memory', said)
    look.has('300 MB free', said)
    look.eq(me.loads(), [])
    look.eq(ct2translate.WORKER_PROGRAM.process, None)
    look.said(t, "too little memory is refused in a sentence and nothing is loaded")


@test("glosses: ct2: each provider says the memory it needs")
def _(t):
    me = Tree(t)
    look = Look()
    for p in (getquickmt, getnllb):
        look.ok(p.PROVIDER['memory'] > 100000000)
        look.eq(p.PROVIDER['memory'], p.MEMORY)
        look.ok(p.MEASURED_ON)
    look.said(t, "each provider says the memory it needs")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('fa', 'en')
    look.refused(RuntimeError, translators.translate, 'quickmt', 'fa', 'en', ['CRASH'])
    look.eq(translators.translate('quickmt', 'fa', 'en', ['a']), ['A'])
    look.said(t, "a program that falls over is said and started again")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('fa', 'en')
    translators.translate('quickmt', 'fa', 'en', ['a'])
    proc = ct2translate.WORKER_PROGRAM.process
    translators.remove('fa', 'en', provider_id='quickmt')
    look.ok(proc.poll() is not None)
    look.no(os.path.exists(getquickmt.folder('fa', 'en')))
    look.said(t, "removing a model lets the worker go first")


def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('fa', 'en')
    translators.translate('quickmt', 'fa', 'en', ['a'])
    proc = ct2translate.WORKER_PROGRAM.process
    look.has(proc, getstt._CHILDREN)
    getstt.stop_all(wait=5)
    look.ok(proc.wait(10) is not None)
    text = (REPO / 'serve.py').read_text(encoding='utf-8')
    look.has('getstt.stop_all()', text)
    translators.translate('quickmt', 'fa', 'en', ['a'])
    proc = ct2translate.WORKER_PROGRAM.process
    proc.stdin.close()
    look.eq(proc.wait(10), 0)
    look.said(t, "stopping the server stops the worker")


@test("glosses: ct2: not present in the app")
def _(t):
    me = Tree(t)
    look = Look()
    me.quickmt('fa', 'en')
    me.nllb()
    with mock.patch.object(ct2translate, 'app_mode', lambda: True):
        look.eq([translators.pid(p) for p in translators.providers()], ['mozilla'])
        look.eq(translators.get('quickmt'), None)
        look.eq(translators.describe('fa', 'it'), None)
        import notices
        look.lacks('model:nllb', notices.credits())
        look.refused(ct2translate.Refused, ct2translate.translate, getquickmt.folder('fa', 'en'), 'pieces', 0, 'quickmt', ['a'])
    look.eq(me.loads(), [])
    look.said(t, "not present in the app")


@test("glosses: ct2: the app mode is the app s own switch")
def _(t):
    me = Tree(t)
    look = Look()
    import appmode
    with mock.patch.object(ct2translate, 'app_mode', AS_READ['app_mode']):
        with mock.patch.object(appmode, 'on', lambda: True):
            look.no(getquickmt.present())
            look.no(getnllb.present())
        with mock.patch.object(appmode, 'on', lambda: False):
            look.ok(getquickmt.present() and getnllb.present())
    look.said(t, "the app mode is the app s own switch")


@test("glosses: ct2: the reliability line claims nothing")
def _(t):
    look = Look()
    for p in (getquickmt, getnllb):
        line = translators.reliability(p)['reliability']
        look.eq(line, 'A machine made it, and no person checked it.')
        for v in translators.reliability(p).values():
            look.lacks('measured', v)
    look.said(t, "the reliability line claims nothing")


@test("glosses: ct2: nothing compares the translators")
def _(t):
    look = Look()
    files = [REPO / 'lib' / n for n in ('getquickmt.py', 'getnllb.py', 'ct2translate.py', 'ct2worker.py')] + [REPO / 'html-guide' / 'markdown' / 'lookup-and-languages' / n for n in ('translator-quickmt.md', 'translator-nllb.md')]
    bad = re.compile('\\b(better|best|more accurate|more reliable|higher quality|worse|superior)\\b', re.I)
    for f in files:
        for i, line in enumerate(f.read_text(encoding='utf-8').split('\n'), 1):
            look.eq(bad.search(line), None)
    look.said(t, "nothing compares the translators")


@test("glosses: ct2: the licence entries")
def _(t):
    look = Look()
    import notices
    look.eq(notices.LICENCE_URLS['CC-BY-NC-4.0'], 'https://creativecommons.org/licenses/by-nc/4.0/')
    look.has('CC-BY-4.0', notices.LICENCE_URLS)
    who = notices.translator_credits()
    look.has('quickmt', who['model:quickmt'][0])
    look.has('CC-BY-4.0', who['model:quickmt'][1])
    look.has('CC-BY-NC-4.0', who['model:nllb'][1])
    look.has('for non-commercial use only', who['model:nllb'][1])
    look.eq(getnllb.PROVIDER['licence_note'], 'For non-commercial use only.')
    for p in (getquickmt, getnllb):
        look.eq((p.PROVIDER['engine_name'], p.PROVIDER['engine_licence']), ('CTranslate2 4.8.2', 'MIT'))
    look.eq(getquickmt.ENGINE_NAME.split()[-1], getstt.PIN['ctranslate2'])
    page = notices.fetched() if hasattr(notices, 'fetched') else ''
    look.has('mt/nllb/', page)
    look.has('One for every pair of languages it translates', page)
    look.has('In a program of its own, beside Parseh', page)
    guide = (REPO / 'html-guide' / 'markdown' / 'reference' / 'licences.md').read_text(encoding='utf-8')
    look.has('translator-quickmt.md', guide)
    look.has('translator-nllb.md', guide)
    look.has('CC BY-NC 4.0', guide)
    look.said(t, "the licence entries")


@test("glosses: ct2: each has a page of the guide")
def _(t):
    look = Look()
    for name, words in (('translator-quickmt.md', ('CC BY 4.0', 'Catalan', '400 MB')), ('translator-nllb.md', ('non-commercial', 'CC BY-NC 4.0', '1.4 GB'))):
        text = (REPO / 'html-guide' / 'markdown' / 'lookup-and-languages' / name).read_text(encoding='utf-8')
        look.ok(text.startswith('---\ntitle: '))
        for w in words:
            look.has(w, text)
    look.said(t, "each has a page of the guide")


@test("glosses: ct2: a get is named with its translator")
def _(t):
    look = Look()
    import serve
    look.eq(serve.reading_named('model', 'fa-it~nllb'), 'the Persian–Italian translation model of NLLB-200 distilled 1.3B')
    look.eq(serve.reading_named('model', 'fa-en'), 'the Persian–English translation model')
    look.said(t, "a get is named with its translator")


@test("glosses: ct2: the server runs them and the page does not")
def _(t):
    look = Look()
    for p in (getquickmt, getnllb):
        P = p.PROVIDER
        look.eq((P['runs'], P['sentences']), ('server', True))
        look.lacks('script', P)
    look.ok(getnllb.PROVIDER['shared'])
    look.no(getquickmt.PROVIDER.get('shared'))
    look.said(t, "the server runs them and the page does not")
