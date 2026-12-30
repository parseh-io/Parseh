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
