// SPDX-License-Identifier: GPL-3.0-or-later
/* OPUS-MT'S MODELS, WHICH THE APP RUNS (lib/getopusmt.py, lib/mt-opusmt.js; docs/app.md, "The app's translator"), from the device's Reading
   help: got, what the app is then given, one model that serves several pairs, removed, a file that is not the one published, no memory,
   and an app without a translator.  The files are a few bytes each (scenes/glosses-machine.py); the real ones: journey/glosses-real.mjs. */
import { page } from '../stage.mjs';
import { onDevice, withApp } from './glosses-kit.mjs';
/* global ParsehMT */

const O = {scene: 'glosses-machine/OPUS-MT, on a device', form: 'phone', refusals: [/synonyms\.en\.json/]};
const TABLE = {'Uno.': 'One.', 'Due.': 'Two.', 'Tre.': 'Three.', 'Ciao.': 'Hello.', 'Bonjour.': 'Good morning.', 'Hello.': 'Ciao.'};
const ROA = 'opus-mt-roa-en', ITC = 'opus-mt-deu_eng_fra_por_spa-itc';
const ALL = ['LICENSE', 'NOTICE', 'decoder_model_merged.int8.onnx', 'encoder_model.int8.onnx', 'meta.json', 'source.spm', 'target.spm', 'vocab.json'];
const SHEET = '.dk-sheet.dk-in', item = p => `[data-item="model:${p}~opusmt"]`;
const press = async (t, words) => { await t.see(([s, w]) => { document.querySelectorAll('[data-go]').forEach(e => e.removeAttribute('data-go')); const b = [...document.querySelectorAll(s)].find(b => b.textContent.trim().startsWith(w)); if (b) b.setAttribute('data-go', ''); }, [SHEET + ' button', words]); await t.press('[data-go]'); };
async function get(t, a, b) {
  await onDevice(t, a, b);
  await t.press(`${item(a + '-' + b)} [data-get]`);
  const said = await t.text(SHEET);
  await press(t, 'Get'); await t.move(5000);
  return said;
}
const job = async (t, key) => { const j = ((await t.post('/lookup/api/status', {})).jobs.model || {})[key] || {}; return {over: !(j.running || j.waiting), error: String(j.error || '')}; };
const reads = (t, a, b, x) => t.see(([a, b, x]) => { ParsehMT.forget(a, b); return ParsehMT.reading(a, b, x).then(r => [r.text, r.by.provider]); }, [a, b, x]);
const given = async t => (await t.see(() => window.__parsehTranslatorCalls || [])).filter(c => c[0] === 'translate').at(-1) || [];

page('OPUS-MT: got, and what the app is given', O, async t => {
  await withApp(t, {table: TABLE});
  let r = (await onDevice(t, 'it', 'en')).opusmt;
  t.eq([[/Runs in the Parseh app/, /750 MB of memory/, /Apache-2\.0|CC-BY-4\.0/, /kB|KB|bytes|MB/].filter(x => !x.test(r.text)).map(String), r.get], [[], true], 'before anything is fetched: where it runs, its memory, its licence, its size, and Get');
  t.has(await get(t, 'it', 'en'), 'will be downloaded', 'the sheet says how much first');
  t.eq([await job(t, 'it-en~opusmt'), await t.later('the models here')], [{over: true, error: ''}, {[ROA]: ALL}], 'got: every file of the one model, and nothing half-got');
  r = (await onDevice(t, 'it', 'en')).opusmt;
  t.eq([r.drop, r.used], [true, true], 'its row: in use, and it can be removed');
  t.eq(await reads(t, 'it', 'en', 'Uno. Due. Tre.'), ['One. Two. Three.', 'opusmt'], 'three sentences come back as one text');
  const [, model, texts, spec] = await given(t);
  t.eq([model, texts], ['mt/opusmt/' + ROA, ['Uno.', 'Due.', 'Tre.']], 'the app is given the model\'s folder, and the sentences one by one');
  t.eq(spec && {kind: spec.kind, direction: spec.direction, pad: spec.pad_id, eos: spec.eos_id, unk: spec.unk_id, start: spec.decoder_start_id, vocab: spec.vocab_size, layers: spec.layers, heads: spec.heads, dim: spec.head_dim, enc: spec.encoder, dec: spec.decoder, form: spec.decoder_form, bar: spec.bar_ids, token: spec.target_token, id: spec.target_token_id, max: spec.max_len},
    {kind: 'marian', direction: 'it-en', pad: 999, eos: 0, unk: 1, start: 999, vocab: 1000, layers: 6, heads: 16, dim: 64, enc: 'encoder_model.int8.onnx', dec: 'decoder_model_merged.int8.onnx', form: 'merged', bar: [999, 1], token: '', id: null, max: 512}, 'and all it must know of it, from the model\'s own meta.json');
  t.eq((await reads(t, 'it', 'en', ['Ciao.', '']))[0], ['Hello.', ''], 'a list keeps its order, and what is empty stays so');
});
page('OPUS-MT: one model, two pairs', O, async t => {
  await withApp(t, {table: TABLE});
  await get(t, 'it', 'en');
  const kept = (await t.post('/lookup/api/status', {})).kept;
  t.has(await get(t, 'fr', 'en'), 'nothing to download', 'French → English: the same model, nothing to fetch');
  t.eq([await job(t, 'fr-en~opusmt'), (await t.post('/lookup/api/status', {})).kept], [{over: true, error: ''}, kept], 'and what the device holds is counted once');
  t.eq(await reads(t, 'fr', 'en', 'Bonjour.'), ['Good morning.', 'opusmt'], 'it reads through it');
  await onDevice(t, 'it', 'en');
  await t.press(item('it-en') + ' [data-drop]');
  t.has(await t.text(SHEET), 'stay on this device for French → English', 'Italian → English removed: it says first that the files stay');
  await press(t, 'Remove');
  let r = (await onDevice(t, 'it', 'en')).opusmt;
  t.eq([Object.keys(await t.later('the models here')), r.get, r.drop, await reads(t, 'fr', 'en', 'Bonjour.')], [[ROA], true, false, ['Good morning.', 'opusmt']], 'they do, French reads on, and Italian can be got again');
  await onDevice(t, 'fr', 'en');
  await t.press(item('fr-en') + ' [data-drop]'); await press(t, 'Remove');
  t.eq(await t.later('the models here'), {}, 'the last pair removed: the files go');
});
page('OPUS-MT: a file that is not the one published', O, async t => {
  await withApp(t, {table: TABLE});
  await t.later('a file is not the one that was published');
  await get(t, 'en', 'it');
  t.has((await job(t, 'en-it~opusmt')).error, 'not the file Parseh expects', 'it is refused');
  t.eq((((await t.later('the models here'))[ITC]) || []).includes('meta.json'), false, 'and nothing is installed');
  await onDevice(t, 'en', 'it');
  t.has(await t.text('[data-task-state] .ptask-failed'), /did not finish: .*not the file Parseh expects/, 'the page says that it did not finish, and why');
  await t.later('it is again');
  await t.see(() => { [...document.querySelectorAll('[data-task-do]')].find(b => /Start again/.test(b.textContent)).setAttribute('data-again', ''); });
  await t.press('[data-again]'); await t.move(5000);
  t.eq([await job(t, 'en-it~opusmt'), ((await t.later('the models here'))[ITC])], [{over: true, error: ''}, ALL], '"Start again": got');
  t.eq(await reads(t, 'en', 'it', 'Hello.'), ['Ciao.', 'opusmt'], 'and it reads');
  const [, model, , spec] = await given(t);
  t.eq([model, spec.direction, spec.target_token, spec.target_token_id], ['mt/opusmt/' + ITC, 'en-it', '>>ita<<', 754], 'a model of many languages is told which one to write');
});
page('OPUS-MT: no memory for it', O, async t => {
  await withApp(t, {table: TABLE}); await get(t, 'it', 'en');
  await withApp(t, {table: {}, fail: 'memory'}); await t.reload();
  t.eq((await reads(t, 'it', 'en', 'Uno.')), ['THE FIXED LINE OF THE MADE-UP TRANSLATOR', 'fixedline'], 'the next translator makes the line');
  t.eq((await given(t))[2], ['Uno.'], 'the app was asked first');
  const f = await t.later('what the log was told');
  t.eq([f.length, f[0].slice(0, 3), /memory/.test(f[0][3])], [1, ['opusmt', 'it', 'en'], true], 'and the device\'s log is told');
});
page('OPUS-MT: pairs it has not', O, async t => {
  await withApp(t, {table: TABLE});
  for (const [a, b, why] of [['fa', 'it', /to and from English/], ['ja', 'en', /Japanese/], ['tr', 'en', /not published/]]) {
    const r = (await onDevice(t, a, b)).opusmt;
    t.eq([r.na, r.get, why.test(r.text)], [true, false, true], `${a} → ${b}: no button, and why`);
  }
});
page('OPUS-MT: an app with no translator', O, async t => {
  await withApp(t, {table: TABLE}); await get(t, 'en', 'it');
  await withApp(t, null); await t.reload();
  t.eq([(await onDevice(t, 'en', 'it')).all.some(r => r.id === 'opusmt'), await t.see(() => ParsehMT.has('en', 'it').then(d => d && d.provider))], [false, null], 'it is not listed, and no reading is offered that nobody can make');
});
