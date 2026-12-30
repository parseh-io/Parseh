// SPDX-License-Identifier: GPL-3.0-or-later
/* A REAL TRANSLATOR IN THE PAGE: Mozilla's Italian model and the program that runs it, as a Parseh before a0.8.0 left them, read a
   phrase in the reader and a sentence in the Words door.  What a model makes of a sentence only the model says; the rest is
   page/glosses-machine.mjs.  Where this computer has none (mt/, or PARSEH_MT_FROM) it is said, never red. */
import { journey } from '../journey.mjs';
/* global MT, setHover, dictSwitch, DICT, dictBtn */

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), FROM = Deno.env.get('PARSEH_MT_FROM') || ROOT + '/mt';
const here = p => { try { Deno.statSync(p); return true; } catch { return false; } };
const program = `
import os, sys
from pathlib import Path
sys.path[:0] = ["tests/smart", "tests", "tests/lib", "lib", "youtube/lib", "markdown/exlex", "markdown/app", "."]
import run, scene, words_harness, getmt
tree = Path(sys.argv[1])
for name in ("words", "words-solo", "glosses-machine"):
    scene.LOADED[name] = run.load(Path("tests/smart/scenes/%s.py" % name))
scene.SHELVES["glosses-machine"](tree)
os.symlink(sys.argv[3], str(tree / "root" / "mt"))
getmt.offered = lambda: None
words_harness.serve_it(tree, int(sys.argv[2]))`;

if (here(FROM + '/it-en/meta.json') && here(FROM + '/engine')) journey('glosses: a real translator reads a phrase and a sentence', {install: {program, args: ['{tree}', '{port}', FROM], ready: '/__ready'}}, async t => {
  const p = t.page;
  await p.goto(t.base + '/books/italian/mini-it/reader/');       // (t.open waits for the body of timings.json's 404, which the page never reads)
  await t.until('the reader knows who translates', () => p.evaluate(() => typeof MT === 'object' && !!MT.ready));
  await p.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  await p.hover('.p1 [data-c="0"]');
  await t.until('the phrase read', async () => /dog|sleep/i.test(await p.textContent('#cloud .dmt .mtout').catch(() => '')));
  t.has(await p.textContent('#cloud .dmt .dsrc'), 'Translations models · bergamot-translator', 'the reader: under its source and its program');
  await t.post('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'production'}});
  await t.open('/words/it-en/study?topic=noun.artifact');
  for (let i = 0; i < 12 && !await p.locator('[data-wd-machine-go]').count(); i++) { await t.press('#btn-skip'); await t.rest(); }
  await t.press('[data-wd-machine-go]');
  await t.until('the sentence read', async () => /oven|cake|grandmother|shore|river/i.test(await p.textContent('[data-wd-machine-line] bdi').catch(() => '')));
  t.has(await p.textContent('[data-wd-machine-by]'), 'Mozilla', 'the Words door: its name under the line');
});
else console.log('   not asked here: Mozilla\'s Italian model (no mt/it-en and mt/engine; PARSEH_MT_FROM names a folder that has them)');

/* OPUS-MT's published files are the ones Parseh asks for, and what it reads of a real meta.json is what the app must know: the smallest
   model of the folder beside this checkout (or OPUSMT_REAL); page/glosses-opusmt.mjs drives the rest with small ones */
const git = new TextDecoder().decode((await new Deno.Command('git', {args: ['rev-parse', '--path-format=absolute', '--git-common-dir'], cwd: ROOT}).output()).stdout).trim().replace(/\/[^/]+$/, '');
const MODEL = 'opus-mt-deu_eng_fra_por_spa-itc', OPUS = (Deno.env.get('OPUSMT_REAL') || git + '/../Parseh-translator-models/dist') + '/' + MODEL;
const nothing = "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()";
if (here(OPUS + '/meta.json')) journey('glosses: OPUS-MT\'s real files are the ones expected', {install: {program: nothing, args: ['{port}'], ready: '/'}}, async t => {
  const ask = `
import hashlib, json, os, sys
sys.path[:0] = ["lib"]
os.environ["PARSEH_APP"] = "android"
import opusmtpins, getopusmt, translators
at, folder, tree = sys.argv[1:]
wrong = []
for f, (sha, size) in opusmtpins.PINS[folder]["files"].items():
    h = hashlib.sha256()
    with open(os.path.join(at, f), "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    if (h.hexdigest(), os.path.getsize(os.path.join(at, f))) != (sha, size):
        wrong.append(f)
translators.MT_DIR = tree
os.makedirs(os.path.join(tree, "opusmt"))
os.symlink(at, os.path.join(tree, "opusmt", folder))
meta = json.load(open(os.path.join(at, "meta.json")))
way = sorted(meta["directions"])[0]
got = getopusmt.spec(folder, way)
want = {"pad_id": meta["generation"]["pad_token_id"], "eos_id": meta["generation"]["eos_token_id"], "vocab_size": meta["tokenizer"]["vocab_size"], "target_token": meta["directions"][way]["target_token"] or "", "direction": way}
print(json.dumps({"wrong": wrong, "files": len(opusmtpins.PINS[folder]["files"]), "spec": {k: got.get(k) for k in want}, "want": want}))`;
  const o = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args: ['-c', ask, OPUS, MODEL, t.srv.tree + '/mt'], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
  t.ok(o.success, 'they were read', text(o.stderr).slice(-900));
  const r = JSON.parse(text(o.stdout));
  t.eq([r.wrong, r.files], [[], 8], 'every file is the one Parseh expects, to the byte');
  t.eq(r.spec, r.want, 'and what the app is told is what its own meta.json says');
});
else console.log('   not asked here: OPUS-MT\'s real files (no ../Parseh-translator-models/dist; OPUSMT_REAL names a folder like it)');
