// SPDX-License-Identifier: GPL-3.0-or-later
// THE COMPOUND IN THE READERS' CLOUDS, IN THE APP (a0.8.5, part G of TODOs/PROMPT-a0.8.5-words-compound-gloss.md):
// a book's reader and a video's player in every form of the app, the app's sepia and dark themes in turn.  The tree
// is tests/vocab_harness.py's, with a copy of the English fixture book whose first chunk nobody glossed; the video is
// its Persian one with no vocabulary.  The look-up is answered by a stand-in that gives the chunk's words an entry of
// several words around them (lookup.in_context's `compounds`): the cloud, opened by a finger, shows it FIRST, once,
// then "each word alone".
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_cloud_compound.mjs
//   SHOTS=<dir> saves a picture of each cloud; FORMS=phone,tablet runs those forms alone
import { startDevice, ROOT, PY, FORMS as ALL } from './lib/applaunch.mjs';

Deno.chdir(ROOT);
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOTS = Deno.env.get('SHOTS') || '';
let passed = 0;
const failures = [], errors = [];
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error(`FAIL: ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
  passed++; console.log('  ok', m);
};
async function run(args) {
  const o = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const configBefore = (await run(['-c', OWN])).out;

const TMP = await Deno.makeTempDir({prefix: 'parseh-app-cloud-'});
const built = await run(['tests/vocab_harness.py', 'build', TMP]);
if (built.code) throw Error('the toolbox could not be built:\n' + built.err + built.out);
const MADE = JSON.parse(built.out.trim().split('\n').pop());
const BOOK = String.raw`
import os, shutil, sys
sys.path.insert(0, 'tests')
import mobile_harness
from pathlib import Path
d = Path(sys.argv[1]) / 'root' / 'books' / 'english' / 'cloud-en'
shutil.copytree('tests/fixtures/books/english/mini-en', d, ignore=shutil.ignore_patterns('reader', '.reader-key', 'audio'))
ch = d / 'ch1.tex'
t = ch.read_text(encoding='utf-8')
old = r'\ch{}{The old man}{ðə oʊld mæn}{\dw{old}{oʊld} having lived a long time}{the old man}'
assert old in t
ch.write_text(t.replace(old, r'\ch{}{The old man}{}{}{}'), encoding='utf-8')
mobile_harness.built_reader(d)
`;
const b = await run(['-c', BOOK, TMP]);
if (b.code) throw Error('the book could not be built:\n' + b.err + b.out);

// the stand-in's answer: every chunk's first two words stand in one entry of several words, the second apart
function answer(body) {
  if (body.about) return {ok: true, help: true, available: true, corpus_available: false, definitions: false,
                          source: {source: 'a test dictionary', licence: 'CC0'}};
  const ws = String(body.text || '').split(/\s+/).filter(Boolean).slice(0, 2);
  const hit = {entry: 90, headword: ws.join(' ') + ' (compound)', pos: 'verb', senses: ['the two together']};
  const cpd = {head: hit.headword, pos: 'verb', hit, pieces: [[0, ws[0].length], [ws[0].length + 4, (ws[1] || '').length]], words: ws};
  return {ok: true, pairs: [], pairs_more: false,
          words: ws.map((w, k) => ({word: w, tried: [w], compounds: [cpd],
                                    hits: [{entry: k + 1, headword: w, pos: 'noun', senses: ['the word ' + w]}]}))};
}
const READ = () => {
  const d = [...document.querySelectorAll('.ddict')].find(e => e.getClientRects().length);
  return d ? [...d.children].map(x => x.classList.contains('dcpd') ? 'compound' : x.classList.contains('dalone') ? 'alone'
                                     : x.classList.contains('dw') ? 'word' : null).filter(Boolean) : null;
};
async function tapOn(page, locator, what) {
  await locator.waitFor({state: 'visible', timeout: 8000});
  await locator.scrollIntoViewIfNeeded();
  const bx = await locator.boundingBox();
  const x = bx.x + bx.width / 2, y = bx.y + bx.height / 2;
  assert(await locator.evaluate((e, [x, y]) => { const t = document.elementFromPoint(x, y); return !!t && (e === t || e.contains(t)); }, [x, y]),
         what + ': drawn, and what is under its middle is it');
  await page.touchscreen.tap(x, y);
}

const SCENES = [
  {what: 'book', path: '/books/english/cloud-en/reader/', word: '.p1 [data-c="0"]',
   ready: () => typeof DICT !== 'undefined' && DICT.ready,
   on: () => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); }},
  {what: 'video', path: `/youtube/v/${MADE.fa_bare}/`, word: '.seg[data-i="0"] .w[data-j="0"]',
   ready: () => document.querySelectorAll('#segs .seg .w').length > 0 && !document.querySelector('#dictmode').hidden,
   on: () => { const b = document.querySelector('#dictmode'); if (!b.classList.contains('on')) b.click(); }},
];
const forms = (Deno.env.get('FORMS') || Object.keys(ALL).join(',')).split(',');
let k = 0;
for (const form of forms) {
  if (!ALL[form]) throw Error('no such form: ' + form);
  const theme = k++ % 2 ? 'dark' : 'sepia';
  console.log(`\n== ${ALL[form].label}, ${theme}`);
  const dev = await startDevice({tree: 'copy:' + TMP, partner: false, form});
  try {
    const page = dev.page;
    page.on('pageerror', e => errors.push(`${form}: ${e.message}`));
    await page.route(/\/(reader\/__lookup|youtube\/api\/lookup)$/, r => r.fulfill({json: answer(r.request().postDataJSON() || {})}));
    for (const sc of SCENES) {
      const name = `${form} ${theme} ${sc.what}`;
      try {
        await dev.open(sc.path);
        await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, theme);
        await page.reload();
        await page.waitForFunction(sc.ready, null, {timeout: 40000});
        eq(await page.evaluate(() => [document.documentElement.getAttribute('data-app'), document.documentElement.dataset.theme]),
           ['android', theme], `${name}: the page is in the app mode, ${theme}`);
        await page.evaluate(sc.on);
        await sleep(300);
        await tapOn(page, page.locator(sc.word).first(), `${name}: the chunk`);
        // on a phone's width the entry is read in the dictionary's sheet from the foot of the screen (Parseh.dictSheet),
        // reached from the cloud's own "dictionary" where the cloud opened first; on a tablet, in the cloud
        await page.waitForFunction(() => [...document.querySelectorAll('.ddict .dhead2, .mkdict')].some(e => e.getClientRects().length), null, {timeout: 10000});
        const ask = page.locator('.mkdict').filter({visible: true});
        if (!(await page.evaluate(() => [...document.querySelectorAll('.ddict .dhead2')].some(e => e.getClientRects().length))) && await ask.count())
          await tapOn(page, ask.first(), `${name}: the cloud's "dictionary"`);
        await page.waitForFunction(() => [...document.querySelectorAll('.ddict .dhead2')].some(e => e.getClientRects().length), null, {timeout: 10000});
        eq(await page.evaluate(READ), ['compound', 'alone', 'word', 'word'], `${name}: the compound first, once, then each word alone`);
        assert(await page.evaluate(() => { const r = [...document.querySelectorAll('.ddict')].find(e => e.getClientRects().length).getBoundingClientRect();
          return r.left >= -1 && r.right <= innerWidth + 1; }), `${name}: the entry inside the screen`);
        if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-cloud-${form}-${theme}-${sc.what}.png`}); }
      } catch (e) {
        const said = String(e && e.message || e).split('\n').slice(0, 3).join(' | ');
        failures.push(name + ' -- ' + said);
        console.log('  !! ' + said);
      }
    }
  } finally { await dev.close(); }
}
console.log('\n== nothing went wrong');
try {
  eq(errors, [], 'no page threw');
  eq((await run(['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { failures.push(String(e.message || e).split('\n').slice(0, 3).join(' | ')); }
await Deno.remove(TMP, {recursive: true}).catch(() => {});
console.log('\n' + passed + ' checks passed');
if (failures.length) console.log('\nFAILED:\n  ' + failures.join('\n  '));
Deno.exit(failures.length ? 1 : 0);
