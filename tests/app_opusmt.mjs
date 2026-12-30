// SPDX-License-Identifier: GPL-3.0-or-later
/* OPUS-MT'S LARGE MODELS, THE APP'S OWN TRANSLATOR (a0.8.3, more translators 5.6 (b)), on the device: Parseh's side,
   driven through the launcher's harness (tests/lib/applaunch.mjs: the device's own server in the app mode) and the bridge's
   stand-in (tests/app_bridge.js: window.ParsehApp.translator answers from the test's table; the translating itself is
   the app's, built in ../Parseh-android).

   Part A, TINY STAND-IN FILES (a temporary folder under ~/.cache, PARSEH_OPUSMT_FROM, pinned by
   tests/fixtures/translators/opusmt_tiny.py; the real meta.json of each model, the other files a few bytes):
     * with the app's translator offered: Settings → Reading help → Italian glossed in English lists OPUS-MT's row,
       where it runs, its size before anything is fetched, the memory it needs, its licence, Get;
     * Get through the row's sheet: the files are got into mt/opusmt/<folder>/ through lib/download.py, hash-checked;
     * the line comes from the app through the adapter, with the model's folder and the spec read from its meta.json;
       a text of three sentences reaches the app as three, and comes back joined;
     * French glossed in English, the same model: nothing to download (said in the sheet), counted once in what the
       device holds; removing Italian → English keeps the files for French → English (said first);
     * English glossed in Italian (a multilingual model): the target token in the spec;
     * a file that is not the pinned one is refused, nothing installed; the right one is then got;
     * the app's translator fails for lack of memory: the next installed translator makes the line, the failure in
       the device's log;
     * without the app's translator: OPUS-MT is not listed, the line comes from the next one, no page error;
     * Persian glossed in Italian and Japanese glossed in English: no button, a sentence why.
   Part B, ONE REAL MODEL (from ../Parseh-translator-models/dist where it is, or OPUSMT_REAL=<a folder like it>;
   OPUSMT_REAL_MODEL, default the smallest, opus-mt-deu_eng_fra_por_spa-itc): got by the real pins through the same
   path into the device's temporary tree, its spec read from its real meta.json, then removed.  Nothing is fetched from
   the network -- unless OPUSMT_FROM_HF=1, which gets it from Hugging Face as a person's device does (by hand).

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_opusmt.mjs */
import { startDevice, ROOT } from './lib/applaunch.mjs';
import { check, sleep, done, skipped, tap as tapAt } from './lib/check.mjs';

const HOME = Deno.env.get('HOME');
const RUN = (Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp') + '/tr-lane4';
const FIX = ROOT + '/tests/fixtures/translators';
// the converted models' folder lies beside the repository's own checkout: a worktree or a laid copy finds it from there
const REPO = await (async () => {
  const o = await new Deno.Command('git', {args: ['rev-parse', '--path-format=absolute', '--git-common-dir'], cwd: ROOT, stdout: 'piped', stderr: 'null'}).output();
  return o.success ? new TextDecoder().decode(o.stdout).trim().replace(/\/[^/]+$/, '') : ROOT;
})();
const DIST = (Deno.env.get('OPUSMT_CONVERTED') || REPO + '/../Parseh-translator-models') + '/dist';
const REAL_MODEL = Deno.env.get('OPUSMT_REAL_MODEL') || 'opus-mt-deu_eng_fra_por_spa-itc';
const REAL = Deno.env.get('OPUSMT_REAL') || (await exists(DIST + '/' + REAL_MODEL + '/meta.json') ? DIST : '');
// OPUSMT_FROM_HF=1: part B gets the model from HUGGING FACE (no PARSEH_OPUSMT_FROM), as a person's device does;
// OPUSMT_REAL still names a folder holding its meta.json, to compare the spec with.  Run by hand: it fetches.
const FROM_HF = Deno.env.get('OPUSMT_FROM_HF') === '1';
// a wait on the page that THROWS on its timeout (the old one answered false, and most callers never read it)
async function waitFor(p, fn, arg, ms = 15000) { await p.waitForFunction(fn, arg, {timeout: ms}); }
async function exists(p) { try { await Deno.stat(p); return true; } catch (_) { return false; } }

// the files of a model as the conversion made them: the real meta.json (20 kB), the rest a few bytes each
const FILES = ['encoder_model.int8.onnx', 'decoder_model_merged.int8.onnx', 'source.spm', 'target.spm', 'vocab.json',
               'meta.json', 'LICENSE', 'NOTICE'];
// the facts of the two models this part gets (lib/opusmtpins.py), for a checkout without lane 3's folder beside it
const MADE_UP = {'opus-mt-roa-en': {'fr-en': null, 'it-en': null, 'ca-en': null},
                 'opus-mt-deu_eng_fra_por_spa-itc': {'en-it': ['>>ita<<', 754], 'en-ca': ['>>cat<<', 725]}};
async function metaOf(folder) {
  // the real meta.json where lane 3's folder is beside the checkout, else one with the same keys, made up
  const real = DIST + '/' + folder + '/meta.json';
  if (await exists(real)) return await Deno.readTextFile(real);
  const dirs = Object.fromEntries(Object.entries(MADE_UP[folder]).map(([d, t]) =>
    [d, t ? {target_token: t[0], target_token_id: t[1]} : {target_token: null, target_token_id: null}]));
  return JSON.stringify({format: 1, name: 'parseh/' + folder, directions: dirs,
    tokenizer: {source_spm: 'source.spm', target_spm: 'target.spm', vocab: 'vocab.json', vocab_size: 1000, unk_token_id: 1},
    generation: {decoder_start_token_id: 999, pad_token_id: 999, eos_token_id: 0, bar_from_output: [999], max_length: 512},
    model: {files: {encoder: 'encoder_model.int8.onnx', decoder: 'decoder_model_merged.int8.onnx'}, d_model: 1024,
            encoder_layers: 6, decoder_layers: 6, attention_heads: 16, head_dim: 64}});
}
async function tinyModel(src, folder) {
  const d = src + '/' + folder;
  await Deno.mkdir(d, {recursive: true});
  for (const f of FILES) await Deno.writeTextFile(d + '/' + f, f === 'meta.json' ? await metaOf(folder) : `${folder} ${f}\n`);
  return JSON.parse(await Deno.readTextFile(d + '/meta.json'));
}

// a finger's tap through the toolbox: on the target once it stands still (a sheet still sliding in was tapped
// beside its button), and only where nothing covers it
const tap = (p, sel) => tapAt(p, sel, 'a tap on ' + sel);
async function sheetButton(p, re) {
  await waitFor(p, () => document.querySelector('.dk-sheet.dk-in button'), null, 8000);
  await p.evaluate(src => { const re = new RegExp(src);
    const b = [...document.querySelectorAll('.dk-sheet.dk-in button')].find(b => re.test(b.textContent.trim()));
    if (b) b.setAttribute('data-t', '1'); }, re.source);
  if (!(await p.evaluate(() => !!document.querySelector('.dk-sheet.dk-in [data-t]'))))
    throw Error('no button ' + re + ' in the sheet: ' + await sheetText(p));
  await tap(p, '.dk-sheet.dk-in [data-t]');
}
const sheetText = p => p.evaluate(() => { const s = document.querySelector('.dk-sheet.dk-in');
  return s ? s.textContent.replace(/\s+/g, ' ').trim() : ''; });

// the Reading help on the device, the language's fold open on `gloss`
async function reading(dev, page, code, gloss) {
  await page.goto(dev.base + '/m/settings/reading/', {timeout: 60000});
  await waitFor(page, c => document.querySelector(`#as-reading [data-lang-card="${c}"] select`), code, 20000);
  await page.evaluate(([c, g]) => {
    const oth = document.querySelector('[data-other]'); if (oth) oth.open = true;
    const sel = document.querySelector(`[data-lang-card="${c}"] select[data-gloss]`);
    sel.value = g; sel.dispatchEvent(new Event('change', {bubbles: true}));
    document.querySelector(`[data-lang-card="${c}"]`).open = true;
  }, [code, gloss]);
  await sleep(300);
}
const rowOf = (page, code, gloss, id) => page.evaluate(([c, g, id]) => {
  const li = document.querySelector(`[data-lang-card="${c}"] [data-item="model:${c}-${g}~${id}"]`);
  return li ? {text: li.textContent.replace(/\s+/g, ' ').trim(), na: li.hasAttribute('data-na'), inUse: li.hasAttribute('data-in-use'),
               get: !!li.querySelector('[data-get]'), drop: !!li.querySelector('[data-drop]'),
               why: (li.querySelector('[data-why]') || {}).textContent || ''} : null;
}, [code, gloss, id]);
const ids = (page, code, gloss) => page.evaluate(([c, g]) =>
  [...document.querySelectorAll(`[data-lang-card="${c}"] [data-item^="model:${c}-${g}~"]`)].map(li => li.dataset.item.split('~')[1]),
  [code, gloss]);

// a Get from the row, through its sheet; -> the sheet's text
async function getFromRow(dev, page, code, gloss, id) {
  await reading(dev, page, code, gloss);
  await tap(page, `[data-lang-card="${code}"] [data-item="model:${code}-${gloss}~${id}"] [data-get]`);
  try { await waitFor(page, () => document.querySelector('.dk-sheet.dk-in [data-dl]'), null, 8000); }
  catch (_) { throw Error('no sheet after Get: ' + JSON.stringify(await rowOf(page, code, gloss, id)) + ' ' +
                await page.evaluate(() => document.querySelector('#as-reading').textContent.replace(/\s+/g, ' ').slice(0, 600))); }
  const said = await sheetText(page);
  await sheetButton(page, /^Get/);
  return said;
}
// the job of a model's get, as the device's server has it, once it has ended
// 300 s: alone a direction is got in seconds; with three suites beside it the 120 s once ran out (12-26)
async function jobEnd(dev, key, ms = 300000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    const st = await dev.devicePost('/lookup/api/status', {});
    const j = ((st.body.jobs || {}).model || {})[key];
    if (j && !(j.running || j.waiting || j.state === 'running' || j.state === 'waiting')) return {job: j, status: st.body};
    await sleep(300);
  }
  return {job: null, status: null};
}
async function log(dev) { try { return await Deno.readTextFile(dev.run + '/device.log'); } catch (_) { return ''; } }
async function folderBytes(d) {
  let n = 0;
  for await (const e of Deno.readDir(d)) if (e.isFile) n += (await Deno.stat(d + '/' + e.name)).size;
  return n;
}

/* ================================================================ part A: tiny stand-ins */
const SRC = RUN + '/opusmt-src';
await Deno.remove(SRC, {recursive: true}).catch(() => {});
const roa = await tinyModel(SRC, 'opus-mt-roa-en');
const itc = await tinyModel(SRC, 'opus-mt-deu_eng_fra_por_spa-itc');
const itcNotice = await Deno.readTextFile(SRC + '/opus-mt-deu_eng_fra_por_spa-itc/NOTICE');

let dev = await startDevice({form: 'phone', headless: true, run: RUN + '/app-opusmt',
  env: {PARSEH_TRANSLATORS: [`${FIX}/fixedline.py`, `${FIX}/opusmt_tiny.py`].join(':'), PARSEH_OPUSMT_FROM: SRC}});
try {
  const mt = dev.tree + '/root/mt';
  await Deno.remove(mt + '/opusmt', {recursive: true}).catch(() => {});
  dev.translator = {table: {'Uno.': 'One.', 'Due.': 'Two.', 'Tre.': 'Three.', 'Ciao.': 'Hello.', 'Bonjour.': 'Good morning.',
                            'Hello.': 'Ciao.'}};
  const ctx = await dev.newContext('phone');
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', e => errs.push(e.message));
  page.on('console', m => { if (Deno.env.get('DEBUG')) console.log('       [page] ' + m.text()); });

  // ---- the row, before anything is got
  await reading(dev, page, 'it', 'en');
  let row = await rowOf(page, 'it', 'en', 'opusmt');
  check(!!row, 'a1 Italian → English: OPUS-MT\'s row is listed where the app offers its translator', JSON.stringify(await ids(page, 'it', 'en')));
  check(row && /Runs in the Parseh app/.test(row.text) && /750 MB of memory/.test(row.text) && /Apache-2\.0|CC-BY-4\.0/.test(row.text) && row.get,
    'a1 its row says where it runs, the memory it needs, its licence, and offers Get',
    row && row.text);
  const tinyBytes = (await Promise.all(FILES.map(f => Deno.stat(SRC + '/opus-mt-roa-en/' + f)))).reduce((a, s) => a + s.size, 0);
  check(row && /kB|KB|bytes|MB/.test(row.text), 'a1 its size is said before anything is fetched (the pinned bytes)', row && row.text);

  // ---- Get, through the sheet
  let said = await getFromRow(dev, page, 'it', 'en', 'opusmt');
  check(/will be downloaded/.test(said), 'a2 the sheet says the size first', said);
  let end = await jobEnd(dev, 'it-en~opusmt');
  check(end.job && !end.job.error, 'a2 the get ended without an error', JSON.stringify(end.job));
  const here = mt + '/opusmt/opus-mt-roa-en';
  check((await Promise.all(FILES.map(f => exists(here + '/' + f)))).every(Boolean), 'a2 the files are in mt/opusmt/opus-mt-roa-en/, each one');
  check(!(await exists(here + '.part')), 'a2 nothing half-got is left beside it');
  await reading(dev, page, 'it', 'en');
  row = await rowOf(page, 'it', 'en', 'opusmt');
  check(row && row.drop && row.inUse, 'a2 the row: installed, in use (got last), Remove', row && row.text);

  // ---- the line, through the adapter
  const r1 = await page.evaluate(() => ParsehMT.reading('it', 'en', 'Uno. Due. Tre.').then(r => ({text: r.text, by: r.by.provider})));
  check(r1.text === 'One. Two. Three.' && r1.by === 'opusmt', 'a3 the line comes from the app\'s translator, named', JSON.stringify(r1));
  let calls = await page.evaluate(() => window.__parsehTranslatorCalls || []);
  const tr = calls.filter(c => c[0] === 'translate').pop();
  check(tr && JSON.stringify(tr[2]) === '["Uno.","Due.","Tre."]', 'a3 a text of three sentences reaches the app as three', JSON.stringify(tr && tr[2]));
  check(tr && tr[1] === 'mt/opusmt/opus-mt-roa-en', 'a3 the model is its folder relative to Parseh\'s home', tr && tr[1]);
  const sp = tr && tr[3] || {};
  check(sp.kind === 'marian' && sp.direction === 'it-en' &&
    sp.pad_id === roa.generation.pad_token_id && sp.eos_id === roa.generation.eos_token_id &&
    sp.unk_id === roa.tokenizer.unk_token_id && sp.decoder_start_id === roa.generation.decoder_start_token_id &&
    sp.vocab_size === roa.tokenizer.vocab_size && sp.layers === roa.model.decoder_layers && sp.heads === roa.model.attention_heads &&
    sp.head_dim === roa.model.head_dim && sp.encoder === roa.model.files.encoder && sp.decoder === roa.model.files.decoder &&
    sp.decoder_form === 'merged' && JSON.stringify(sp.bar_ids) === JSON.stringify([roa.generation.pad_token_id, roa.tokenizer.unk_token_id]) &&
    sp.target_token === '' && sp.target_token_id === null && sp.max_len === roa.generation.max_length, 'a3 the spec is read from the model\'s meta.json', JSON.stringify(sp));
  const r2 = await page.evaluate(() => ParsehMT.reading('it', 'en', ['Ciao.', '']).then(r => r.text));
  check(JSON.stringify(r2) === '["Hello.",""]', 'a3 a list keeps its order and an empty text stays empty', JSON.stringify(r2));

  // ---- the same model for French → English: nothing to fetch, counted once
  const keptBefore = (await dev.devicePost('/lookup/api/status', {})).body.kept;
  said = await getFromRow(dev, page, 'fr', 'en', 'opusmt');
  check(/nothing to download/.test(said), 'a4 French → English, the same model: the sheet says nothing is downloaded', said);
  end = await jobEnd(dev, 'fr-en~opusmt');
  check(end.job && !end.job.error, 'a4 the direction is got', JSON.stringify(end.job));
  const keptAfter = end.status && end.status.kept;
  check(keptAfter === keptBefore, 'a4 what the device holds counts the model once', `${keptBefore} -> ${keptAfter}`);
  const r3 = await page.evaluate(() => ParsehMT.reading('fr', 'en', 'Bonjour.').then(r => [r.text, r.by.provider]));
  check(JSON.stringify(r3) === '["Good morning.","opusmt"]', 'a4 French → English reads through the same model', JSON.stringify(r3));

  // ---- a memory failure: the next installed translator makes the line, the failure logged
  dev.translator = {table: {}, fail: 'memory'};
  const ctx2 = await dev.newContext('phone');
  const p2 = await ctx2.newPage();
  await p2.goto(dev.base + '/m/settings/reading/', {timeout: 60000});
  await waitFor(p2, () => window.ParsehMT, null, 10000);
  const r4 = await p2.evaluate(() => ParsehMT.reading('it', 'en', 'Uno.').then(r => [r.text, r.by.provider], e => ['refused', e.message]));
  check(r4[1] === 'fixedline' && /FIXED LINE/.test(r4[0]),
    'a5 the app has no memory for it: the next installed translator makes the line', JSON.stringify(r4));
  const c2 = await p2.evaluate(() => window.__parsehTranslatorCalls || []);
  check(c2.some(c => c[0] === 'translate'), 'a5 the app was asked first', JSON.stringify(c2));
  let ok = false;
  for (let i = 0; i < 20 && !ok; i++) { ok = /\[translators\] opusmt failed on it-en: .*memory/.test(await log(dev)); if (!ok) await sleep(250); }
  check(ok, 'a5 the failure is written in the device\'s log', (await log(dev)).split('\n').filter(l => /translators/.test(l)).join(' | '));
  await ctx2.close();

  // ---- removing Italian → English keeps the files for French → English
  dev.translator = {table: {'Bonjour.': 'Good morning.'}};
  await reading(dev, page, 'it', 'en');
  await tap(page, '[data-lang-card="it"] [data-item="model:it-en~opusmt"] [data-drop]');
  await waitFor(page, () => document.querySelector('.dk-sheet.dk-in'), null, 8000);
  said = await sheetText(page);
  check(/stay on this device for French → English/.test(said), 'a6 the removal says first that the files stay for French → English', said);
  await sheetButton(page, /^Remove$/);
  await waitFor(page, () => !document.querySelector('[data-item="model:it-en~opusmt"] [data-drop]'), null, 10000);
  check(await exists(here + '/encoder_model.int8.onnx'), 'a6 the files stay');
  const r5 = await page.evaluate(() => { ParsehMT.forget('fr', 'en'); return ParsehMT.reading('fr', 'en', 'Bonjour.').then(r => [r.text, r.by.provider]); });
  check(JSON.stringify(r5) === '["Good morning.","opusmt"]', 'a6 French → English still reads', JSON.stringify(r5));
  await reading(dev, page, 'it', 'en');
  row = await rowOf(page, 'it', 'en', 'opusmt');
  check(row && row.get && !row.drop, 'a6 Italian → English offers Get again', row && row.text);
  // the last direction of the model goes, and its files with it
  await reading(dev, page, 'fr', 'en');
  await tap(page, '[data-lang-card="fr"] [data-item="model:fr-en~opusmt"] [data-drop]');
  await waitFor(page, () => document.querySelector('.dk-sheet.dk-in'), null, 8000);
  await sheetButton(page, /^Remove$/);
  let gone = false;
  for (let i = 0; i < 40 && !gone; i++) { gone = !(await exists(here)); if (!gone) await sleep(250); }
  check(gone, 'a6 removing the last direction of the model removes its files');

  // ---- a file that is not the pinned one is refused
  await Deno.writeTextFile(SRC + '/opus-mt-deu_eng_fra_por_spa-itc/NOTICE', 'NOT THE PINNED NOTICE\n');
  await getFromRow(dev, page, 'en', 'it', 'opusmt');
  end = await jobEnd(dev, 'en-it~opusmt');
  check(end.job && /not the file Parseh expects/.test(String(end.job.error || end.job.said || end.job.say || '')), 'a7 a file that is not the pinned one is refused, said',
    JSON.stringify(end.job));
  check(!(await exists(mt + '/opusmt/opus-mt-deu_eng_fra_por_spa-itc/meta.json')), 'a7 nothing is installed');
  await Deno.writeTextFile(SRC + '/opus-mt-deu_eng_fra_por_spa-itc/NOTICE', itcNotice);
  // the page's own way on: the failed download's "Start again" (lib/tasklist.js), which goes on from what came
  await reading(dev, page, 'en', 'it');
  const failedSaid = await page.evaluate(() => (document.querySelector('[data-task-state] .ptask-failed') || {}).textContent || '');
  check(/did not finish: .*not the file Parseh expects/.test(failedSaid), 'a7 the Reading help says the download did not finish, and why', failedSaid);
  await page.evaluate(() => { const b = [...document.querySelectorAll('[data-task-do]')].find(b => /Start again/.test(b.textContent));
    if (b) b.setAttribute('data-again', '1'); });
  await tap(page, '[data-again]');
  await sleep(500);   // the new get begun on the server before jobEnd reads the job: else it reads the failed one
  end = await jobEnd(dev, 'en-it~opusmt');
  check(end.job && !end.job.error && await exists(mt + '/opusmt/opus-mt-deu_eng_fra_por_spa-itc/meta.json'), 'a7 the pinned file is then got', JSON.stringify(end.job));

  // ---- English → Italian: a multilingual model, its target token
  const r6 = await page.evaluate(() => { ParsehMT.forget('en', 'it'); return ParsehMT.reading('en', 'it', 'Hello.').then(r => [r.text, r.by.provider]); });
  check(JSON.stringify(r6) === '["Ciao.","opusmt"]', 'a8 English → Italian reads through the app', JSON.stringify(r6));
  calls = await page.evaluate(() => window.__parsehTranslatorCalls || []);
  const t8 = calls.filter(c => c[0] === 'translate').pop();
  check(t8 && t8[1] === 'mt/opusmt/opus-mt-deu_eng_fra_por_spa-itc' && t8[3].target_token === '>>ita<<' &&
    t8[3].target_token_id === itc.directions['en-it'].target_token_id && t8[3].direction === 'en-it',
    'a8 the spec names the target token and its id, from meta.json', JSON.stringify(t8));

  // ---- directions it does not have: a sentence, no button
  await reading(dev, page, 'fa', 'it');
  row = await rowOf(page, 'fa', 'it', 'opusmt');
  check(row && row.na && !row.get && /to and from English/.test(row.text), 'a9 Persian → Italian: no button, and why (to and from English)', row && row.text);
  await reading(dev, page, 'ja', 'en');
  row = await rowOf(page, 'ja', 'en', 'opusmt');
  check(row && row.na && !row.get && /Japanese/.test(row.text), 'a9 Japanese → English: no button, and why', row && row.text);
  await reading(dev, page, 'tr', 'en');
  row = await rowOf(page, 'tr', 'en', 'opusmt');
  check(row && row.na && /not published/.test(row.text),
    'a9 Turkish → English, a model not in the local folder and not published: no button, said so', row && row.text);
  check(!errs.length, 'a no page error', errs.join(' | '));
  await ctx.close();

  // ---- without the app's translator
  dev.translator = null;
  const ctx3 = await dev.newContext('phone');
  const p3 = await ctx3.newPage();
  const errs3 = [];
  p3.on('pageerror', e => errs3.push(e.message));
  await reading(dev, p3, 'en', 'it');
  const ids3 = await ids(p3, 'en', 'it');
  check(!ids3.includes('opusmt'), 'a10 without the app\'s translator: OPUS-MT is not listed', JSON.stringify(ids3));
  const r7 = await p3.evaluate(() => ParsehMT.has('en', 'it').then(d => d ? d.provider : null));
  check(r7 === null, 'a10 nothing offers a line it cannot make (English → Italian has only OPUS-MT here)', JSON.stringify(r7));
  check(!errs3.length, 'a10 no page error', errs3.join(' | '));
  await ctx3.close();
} finally {
  await dev.close();
  await Deno.remove(SRC, {recursive: true}).catch(() => {});
}

/* ================================================================ part B: one real model */
if (!REAL) skipped('part B, one real model', 'the converted models are not beside this checkout (../Parseh-translator-models/dist) and OPUSMT_REAL is unset');
else {
  dev = await startDevice({form: 'phone', headless: true, run: RUN + '/app-opusmt-real',
    env: {PARSEH_TRANSLATORS: '', PARSEH_OPUSMT_FROM: FROM_HF ? '' : REAL}});
  try {
    const mt = dev.tree + '/root/mt';
    await Deno.remove(mt + '/opusmt', {recursive: true}).catch(() => {});
    const meta = JSON.parse(await Deno.readTextFile(`${REAL}/${REAL_MODEL}/meta.json`));
    const dir = Object.keys(meta.directions)[0];
    const [a, b] = dir.split('-');
    dev.translator = {table: {}};
    const ctx = await dev.newContext('phone');
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', e => errs.push(e.message));
    await reading(dev, page, a, b);
    const row = await rowOf(page, a, b, 'opusmt');
    check(row && row.get, `b1 ${dir}: the real model's row, with Get`, row && row.text);
    const t0 = Date.now();
    const said = await getFromRow(dev, page, a, b, 'opusmt');
    check(/MB will be downloaded/.test(said), `b1 the sheet says its size first`, said);
    const end = await jobEnd(dev, `${dir}~opusmt`, 600000);
    const secs = ((Date.now() - t0) / 1000).toFixed(1);
    check(end.job && !end.job.error, `b2 the real files are got and every hash holds (${secs} s)`, JSON.stringify(end.job));
    const here = `${mt}/opusmt/${REAL_MODEL}`;
    const bytes = await folderBytes(here).catch(() => 0);
    // the eight files the app reads, at the sizes the converted folder has (en-zh's 2020 model is 150 MB, the others 320-385 MB)
    const FETCHED = ['encoder_model.int8.onnx', 'decoder_model_merged.int8.onnx', 'source.spm', 'target.spm', 'vocab.json', 'meta.json', 'LICENSE', 'NOTICE'];
    let pinned = 0;
    for (const f of FETCHED) pinned += (await Deno.stat(`${REAL}/${REAL_MODEL}/${f}`)).size;
    check(bytes === pinned && bytes > 100e6, `b2 the folder holds the pinned bytes (${bytes})`, `${bytes} of ${pinned}`);
    console.log('       from: ' + (FROM_HF ? 'Hugging Face, parseh/' + REAL_MODEL + ' at its pinned revision' : REAL));
    const r = await page.evaluate(([a, b]) => ParsehMT.reading(a, b, 'One. Two. Three.').then(r => [r.text, r.by.provider]), [a, b]);
    check(r[1] === 'opusmt' && /One\./.test(r[0]), 'b3 the line comes through the adapter from the app', JSON.stringify(r));
    const calls = await page.evaluate(() => window.__parsehTranslatorCalls || []);
    const tr = calls.filter(c => c[0] === 'translate').pop();
    const sp = tr ? tr[3] : {};
    const want = meta.directions[dir];
    check(tr && tr[1] === `mt/opusmt/${REAL_MODEL}` && JSON.stringify(tr[2]) === '["One.","Two.","Three."]' &&
      sp.pad_id === meta.generation.pad_token_id && sp.eos_id === meta.generation.eos_token_id &&
      sp.vocab_size === meta.tokenizer.vocab_size && sp.target_token === (want.target_token || '') &&
      sp.target_token_id === (want.target_token ? want.target_token_id : null), 'b3 the spec is the real meta.json\'s', JSON.stringify(tr));
    console.log('       spec: ' + JSON.stringify(sp));
    await reading(dev, page, a, b);
    await tap(page, `[data-lang-card="${a}"] [data-item="model:${dir}~opusmt"] [data-drop]`);
    await waitFor(page, () => document.querySelector('.dk-sheet.dk-in'), null, 8000);
    await sheetButton(page, /^Remove$/);
    let gone = false;
    for (let i = 0; i < 40 && !gone; i++) { gone = !(await exists(here)); if (!gone) await sleep(250); }
    check(gone, 'b4 removed from the Reading help: its folder is gone');
    check(!errs.length, 'b no page error', errs.join(' | '));
    await ctx.close();
  } finally {
    await dev.close();
  }
}

done();
