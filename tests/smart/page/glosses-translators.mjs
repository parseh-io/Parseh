// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TRANSLATORS OF A PAIR (Settings → Reading help; lib/translators.py), on the computer and on a device: a row for each, what it
   says before anything is fetched, the one in use and the choice of another, which every page that asks for a reading then
   follows, one download that serves every pair, and what goes when one is removed.  Scenes: scenes/glosses-machine.py. */
import { page } from '../stage.mjs';
import { contrast, film, PLAYER, pointFilm, theme } from './dictionary-kit.mjs';
import { onDevice, withApp } from './glosses-kit.mjs';
import { current } from '../../lib/words_answer.mjs';
/* global setHover, dictSwitch, DICT, dictBtn, ParsehMT */

const at = (who, more = {}) => ({scene: 'glosses-machine/' + who, storage: PLAYER.storage, ...more, refusals: [/timings\.json/, /waveform\.json/, /synonyms\.en\.json/, ...more.refusals || []]});
const LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR', PLINE = 'THE PAGE LINE OF THE MADE-UP TRANSLATOR';
const MOZ = 'Mozilla’s translation models', NAME = 'The made-up translator of the tests', PNAME = 'The made-up translator that runs in the page', ENAME = 'The made-up translator of every pair';
const DOOR = '/settings/reading-help/', row = (p, id) => `[data-row="model:${p}~${id}"]`;
const which = async (t, a, b) => ((await t.get(`/mt/api/which?from=${a}&to=${b}`)).translator || {}).provider;

/* ---------------- the computer's Reading help */
async function pick(t, code, gloss) {
  if (!await t.count('#lang-' + code)) await t.press(`[data-open="${code}"]`);
  await t.choose(`select[data-gloss="${code}"]`, gloss);
  const got = await t.see(([c, g]) => [...document.querySelectorAll(`#lang-${c} [data-row^="model:${c}-${g}~"]`)].map(r => ({id: r.dataset.row.split('~')[1], name: (r.querySelector('.it-name') || {}).textContent || '', state: [...r.querySelectorAll('.st')].map(s => s.textContent.trim()),
    text: r.textContent.replace(/\s+/g, ' ').trim(), buttons: [...r.querySelectorAll('.it-act button')].map(b => b.textContent.trim()), used: !!r.querySelector('[data-in-use]'), nc: !!r.querySelector('[data-nc]')})), [code, gloss]);
  return Object.assign(Object.fromEntries(got.map(r => [r.id, r])), {all: got});
}
page('translators: a pair\'s rows', at('four'), async t => {
  await t.open(DOOR);
  let r = await pick(t, 'it', 'en');
  t.eq(r.all.map(x => x.id), ['mozilla', 'quickmt', 'nllb', 'fixedline', 'pageline', 'everypair'], 'Italian → English: a row for each, in Parseh\'s order');
  t.eq([r.mozilla.name, r.fixedline.name, r.pageline.name, r.everypair.name], [MOZ, NAME, PNAME, ENAME], 'each by its name');
  const says = (id, ...want) => t.eq(want.filter(w => !(w instanceof RegExp ? w.test(r[id].text) : r[id].buttons.includes(w))).map(String), [], id + ': what it says of itself');
  says('mozilla', /MB to download/, /Runs inside the reader itself/, 'Get it');
  says('quickmt', /MB to download/, /Runs on the computer Parseh runs on/, 'Get it');
  says('nllb', /GB to download/, /non-commercial use only/, 'Get it');
  says('fixedline', /Runs on the computer Parseh runs on/, /CC0 \(a test fixture\)/);
  says('pageline', /Runs inside the reader itself/, 'Show this one');
  says('everypair', /1\.4 GB to download/, /one download for every pair it translates/, /needs about 2\.4 GB of memory while it works/, /non-commercial use only/, /Runs on the computer Parseh runs on/);
  t.eq([r.nllb.nc, r.everypair.nc, r.fixedline.nc], [true, true, false], 'a licence for no commerce is marked, on those that have one');
  t.eq([r.fixedline.used, r.pageline.used, r.fixedline.state, r.pageline.state.includes('✓ Installed'), r.fixedline.buttons.includes('Show this one')], [true, false, ['✓ Installed', '● Shown'], true, false], 'the one in use says so; the other that is here can be chosen');
  t.lacks(r.all.map(x => x.text).join(' '), /better|more accurate|more reliable|best/i, 'and nothing compares them');
  r = await pick(t, 'fa', 'en');
  t.eq([r.fixedline.state.includes('– No model'), r.fixedline.buttons, /has no model for Persian → English/.test(r.fixedline.text), r.pageline.buttons], [true, [], true, []], 'Persian → English: one that cannot have it says why, and has no button');
  r = await pick(t, 'fa', 'it');
  t.eq([r.mozilla.state.includes('– No model'), r.mozilla.buttons, /to and from English, and Persian → Italian is not among them/.test(r.mozilla.text)], [true, [], true], 'Persian → Italian: Mozilla\'s says, in its own words, that its models go to and from English');
  t.eq([r.everypair.buttons.includes('Get it'), /1\.4 GB/.test(r.everypair.text)], [true, true], 'and the one for every pair is offered');
});
page('translators: another chosen, and every open page is told', at('four'), async t => {
  await t.open(DOOR);
  await t.see(() => { window.__told = []; new BroadcastChannel('parseh-mt').onmessage = e => window.__told.push(e.data); });
  await pick(t, 'it', 'en');
  await t.press(row('it-en', 'pageline') + ' [data-prefer]');
  t.eq(t.wrote(/mt\/api\/prefer$/).map(a => a.body), [{from: 'it', to: 'en', provider: 'pageline'}], 'the computer is asked to use it');
  const r = await pick(t, 'it', 'en');
  t.eq([r.pageline.used, /Its translation is the one shown for Italian → English, as you chose\./.test(r.pageline.text), r.fixedline.buttons.includes('Show this one')], [true, true, true], 'it is in use, as chosen, and the other can be chosen');
  t.eq(await t.see(() => window.__told), [{forget: ['it', 'en']}], 'the other open pages are told');
});
/* what each page that asks for a reading says, and whose it is */
async function reader(t) {
  await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle();
  await t.page.mouse.move(2, 2); await t.settle(); await t.move(1000); await t.over('.p1 [data-c="0"]');
  return [await t.text('#cloud .dmt .mtout'), await t.text('#cloud .dmt .dsrc')];
}
const choose = (t, id) => t.see(id => fetch('/mt/api/prefer', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({from: 'it', to: 'en', provider: id})}).then(r => r.status), id);
page('translators: an open book makes its next line with the one chosen', at('four'), async t => {
  await t.open(t.notes.reader);
  t.eq(await reader(t), [LINE, NAME], 'the one in use reads');
  for (const [id, line, by] of [['pageline', PLINE, 'The tests\' second made-up translator'], ['fixedline', LINE, NAME]]) {
    t.eq(await choose(t, id), 200, id + ' chosen in another page');
    await t.see(() => new Promise(go => { addEventListener('parseh:mt-forget', () => go(1), {once: true}); new BroadcastChannel('parseh-mt').postMessage({forget: ['it', 'en']}); })); await t.settle();
    t.eq(await reader(t), [line, by], id + ': its line, credited to it, in the page that was open');
  }
  t.eq(await t.see(() => (window.__pagelineCalls || []).length > 0), true, 'the one that runs in the page ran in it');
});
for (const [id, line, name] of [['pageline', PLINE, PNAME], ['fixedline', LINE, NAME]]) {
  page(`translators: a video and the pair's page, ${id} chosen`, at('four'), async t => {
    await film(t); await t.open('/words/it-en/'); await choose(t, id);
    await t.reload(); await t.see(() => { document.querySelector('[data-wd-machine-card]').open = true; });
    t.has(await t.text('[data-wd-machine-card]'), name, 'the Words pair\'s page names it');
    await pointFilm(t, 'Il cane dorme.', '#cloud .dmt', t.notes.film);
    t.eq(await t.text('#cloud .dmt .mtout'), line, 'the video says its line');
    t.eq(await t.see(() => ParsehMT.reading('it', 'en', 'Il forno è caldo.').then(r => [r.text, r.by.provider])), [line, id], 'a page that asks for a reading gets its line');
  });
  page(`translators: the Words door, ${id} chosen`, at('four, type 1'), async t => {
    await t.open('/words/it-en/'); await choose(t, id);
    await t.open(t.notes.study);
    t.eq((await current(t)).unit, 'forno', 'a sentence nobody translated');
    await t.press('[data-wd-machine-go]'); const said = await t.text('[data-wd-machine-line] bdi');
    await t.press('#btn-origin');
    t.eq([said, (await t.text('[data-wd-machine-credit]')).includes(name)], [line, true], 'its line, and its name on the sheet of where things are from');
  });
}
page('translators: one download for every pair, got and removed', at('four'), async t => {
  await t.open(DOOR); await pick(t, 'it', 'en');
  await t.press(row('it-en', 'everypair') + ' [data-get]'); await t.move(5000);
  t.has((await t.later('the room')).join(), 'everypair', 'got under Italian → English: its folder is here');
  await t.reload();
  let r = await pick(t, 'fa', 'it');
  t.eq([r.everypair.state.includes('✓ Installed'), /1\.4 GB/.test(r.everypair.text), /one download for every pair it translates/.test(r.everypair.text), await t.text('#rh-band .n'), await which(t, 'fa', 'it')], [true, true, true, '1.4 GB', 'everypair'], 'Persian → Italian has it too: the same download, counted once');
  const e = row('fa-it', 'everypair');
  await t.press(e + ' [data-remove]');
  const said = await t.text(e + ' .ask .said');
  t.eq([/removing it here removes it for every pair/.test(said), /1\.4 GB/.test(said)], [true, true], 'removing asks first, and says that it goes for every pair');
  await t.press(e + ' [data-yes]');
  r = await pick(t, 'fa', 'it');
  t.eq([r.everypair.buttons.includes('Get it'), await which(t, 'fa', 'it'), await which(t, 'it', 'de')], [true, undefined, undefined], 'gone, from every pair');
});
page('translators: the Words pair\'s page removes the one in use', at('four'), async t => {
  await t.open('/words/it-en/'); await choose(t, 'pageline'); await t.reload();
  await t.press('[data-wd-machine-card] > summary');
  t.has(await t.text('[data-wd-mach-said]'), new RegExp('^' + PNAME + ' reads Italian into English here'), 'it names the one in use');
  t.eq(await t.text('[data-wd-mach-drop]'), `Remove ${PNAME} for Italian → English…`, 'the button names what goes');
  await t.press('[data-wd-mach-drop]');
  const s = await t.text('.wd-sheet');
  t.eq([s.includes(PNAME), s.includes(NAME + ' reads its sentences from then on')], [true, true], 'the question names it, and who reads after it');
  await t.press('[data-wd-mach-drop-go]');
  t.eq([t.wrote(/lookup\/api\/dropmodel$/).map(a => a.body.provider), await which(t, 'it', 'en')], [['pageline'], 'fixedline'], 'it alone goes; the other stays, and reads');
  t.eq(await t.see(() => { const c = document.querySelector('[data-wd-machine-card]'); return !!c; }), true, 'the card is there still');
});
page('translators: the licences', at('four'), async t => {
  await t.open('/licences/');
  const b = await t.text('body');
  t.eq([MOZ, NAME, PNAME, ENAME].filter(n => !b.includes('Translation models · ' + n)), [], 'each has a row of its own');
  t.eq([/One for every pair of languages it translates, in mt\/everypair\//.test(b), /One per pair of languages, in mt\/pageline\//.test(b), b.includes('CC-BY-NC-4.0 (a test fixture)')], [true, true, true], 'with what it is a download of, its folder and its licence');
});
page('translators: one here, and pairs beside it', at('own'), async t => {
  await t.open(DOOR);
  let r = await pick(t, 'it', 'en');
  t.eq([r.mozilla.used, r.mozilla.state.includes('● Shown'), /Its translation is the one shown for Italian → English\./.test(r.mozilla.text), r.mozilla.buttons.includes('Show this one')], [true, true, true, false], 'the only one says that it is in use, and there is nothing to choose');
  const both = async p => (await t.text(`[data-together="${p}"]`)).replace(/\s+/g, ' ');
  const head = await both('it-en');
  t.eq([/Translators for Italian → English/, /Both wanted/, /Not a choice between them/, /with both quickmt and NLLB-200/, /Neither is installed yet: get both\./].filter(x => !x.test(head)).map(String), [], 'above the two the glossing reads: they are not a choice, and both are missing');
  t.eq([/Glossing does not use it\./.test(r.mozilla.text), /asks for it\./.test(r.quickmt.text), /asks for it\./.test(r.nllb.text)], [true, true, true], 'each row says what the glossing does with it');
  const prog = await t.see(() => ((JSON.parse(document.getElementById('rh-state').textContent).sizes || {})['model:it-en~quickmt'] || {}).program || 0);
  t.eq([/the program that runs it, got with the first model that needs it/.test(r.quickmt.text), /<from>|<to>/.test(r.quickmt.text)], [prog > 0, false], 'the size of one to get says what of it is the program that runs it, where that is still to come');
  r = await pick(t, 'fa', 'it');
  const o = await t.see(() => [...document.querySelectorAll('#lang-fa [data-beside], #lang-fa [data-row^="model:fa-en"]')].map(e => e.dataset.beside ? e.textContent.replace(/\s+/g, ' ') : e.dataset.row));
  t.eq([o.length, /Kept for Persian → English/.test(o[0]), o[1]], [2, true, 'model:fa-en~mozilla'], 'Persian → Italian: what is kept for Persian → English stands under a heading of its own');
  t.eq(await t.count('#lang-fa [data-row="corpus:fa-it"] .vig, #lang-fa [data-row^="model:fa-it"] .vig'), 0, 'no example in English beside a pair without it');
  await pick(t, 'fa', 'en');
  t.ok(await t.count(`#lang-fa ${row('fa-en', 'quickmt')} .vig`) <= 1, 'beside a pair with English it stays');
  const de = await t.text('[data-other="de"] .sum');
  t.eq([/translation model \d/.test(de), de.includes(MOZ) || de.includes('quickmt')], [false, true], 'the other languages: each translator by its name beside its size');
});
for (const v of ['light', 'dark']) page('translators: read in the ' + v, at('own'), async t => {
  await t.open(DOOR); await theme(t, v); await t.reload(); await pick(t, 'it', 'en');
  const k = await contrast(t, `#lang-it ${row('it-en', 'mozilla')} .it-lic`); t.ok(k >= 4.5, 'where it is from and its licence can be read', k);
});
page('translators: removing asks who reads after', at('two'), async t => {
  await t.open(DOOR); await pick(t, 'it', 'en');
  const m = row('it-en', 'mozilla'), f = row('it-en', 'fixedline');
  await t.press(m + ' [data-remove]');
  t.has(await t.text(m + ' .ask .said'), NAME + ' reads Italian → English after it.', 'the one in use: who reads after it');
  await t.press(m + ' [data-yes]');
  t.eq((await pick(t, 'it', 'en')).mozilla.buttons.includes('Get it'), true, 'removed, it can be got again');
  await t.press(f + ' [data-remove]');
  t.has(await t.text(f + ' .ask .said'), /After it Italian → English has no machine’s reading/, 'the last one: nobody will');
});
for (const v of ['light', 'dark']) page('translators: the reader\'s panel shows whose line it is, ' + v, at('made-up'), async t => {
  await t.open(t.notes.reader); await t.resize(1280, 900); await theme(t, v); await t.reload();
  t.eq((await reader(t))[0], LINE, 'the line');
  t.eq(await t.see(() => { const s = document.querySelector('#cloud .dmt .dsrc'), r = s.getBoundingClientRect(), at = document.elementFromPoint(r.left + Math.min(20, r.width / 2), r.top + r.height / 2); return !!at && (s === at || s.contains(at)) && r.top >= 0 && r.bottom <= innerHeight; }), true, 'whose it is stands in sight, not cut off');
  const k = await contrast(t, '#cloud .dmt .dsrc'); t.ok(k >= 4.5, 'and can be read', k);
});

/* ---------------- a device's: the same rows, and the app's own translator */
const item = (p, id) => `[data-item="model:${p}~${id}"]`;
const SIZES = [[390, 844], [844, 390], [800, 1280], [1280, 800]];
page('translators: on a device whose app has none', at('four, on a device', {form: 'phone'}), async t => {
  t.eq((await onDevice(t, 'it', 'en')).all.map(r => r.id), ['mozilla', 'fixedline', 'pageline', 'everypair'], 'the app\'s own are not listed');
});
page('translators: on a device whose app has one', at('four, on a device', {form: 'phone'}), async t => {
  await withApp(t, {table: {'Ciao.': 'THE APP\'S LINE'}});
  const r = await onDevice(t, 'it', 'en');
  t.eq(r.all.map(x => x.id), ['mozilla', 'opusmt', 'fixedline', 'pageline', 'everypair', 'appline'], 'a row for each, the app\'s own among them');
  t.eq([r.opusmt.na, r.opusmt.get, /MB/.test(r.opusmt.text), /not published/.test(r.opusmt.text)], [false, true, true, false], 'OPUS-MT can be got, and says its size');
  t.eq([r.fixedline.used, /Shown/.test(r.fixedline.text), r.fixedline.use, r.pageline.use, r.appline.use], [true, true, false, true, true], 'the one in use says so, the others here can be chosen');
  t.eq([/Runs in the Parseh app/, /560 MB/, /150 MB of memory/].filter(x => !x.test(r.appline.text)).concat([/Runs on the computer Parseh runs on/, /CC0 \(a test fixture\)/].filter(x => !x.test(r.fixedline.text))).map(String), [], 'where each runs, its size, its memory, its licence');
  t.eq([/One download for every pair/, /non-commercial use only/, /1\.4 GB/].filter(x => !x.test(r.everypair.text)).map(String).concat(r.everypair.get ? [] : ['Get']), [], 'the one for every pair says that it is');
  const fold = await t.text('[data-lang-card="it"] [data-fold-said]'), h = /([\d.]+) (KB|MB|GB) here/.exec(fold);
  t.ok(h && Number(h[1]) * {KB: 1e3, MB: 1e6, GB: 1e9}[h[2]] >= 560e6, 'the card counts all that is here', fold);
  const link = await t.see(s => { const a = document.querySelector(s); return [getComputedStyle(a).color, getComputedStyle(a.parentElement).color]; }, item('it-en', 'mozilla') + ' [data-lic] a');
  t.ok(link[0] === link[1] && link[0] !== 'rgb(0, 0, 238)', 'the licence\'s link is drawn as the text it stands in', link);
  for (const [w, h] of SIZES) {
    await t.resize(w, h);
    const g = await t.see(s => { const li = document.querySelector(s), a = li.querySelector('[data-prefer]').getBoundingClientRect(), b = li.querySelector('[data-drop]').getBoundingClientRect(), r = li.getBoundingClientRect(); return [Math.abs(a.right - b.right) < 2, b.top >= a.bottom - 1, b.left > r.left + r.width / 2, Math.min(a.height, b.height) >= 44]; }, item('it-en', 'appline'));
    t.eq([g, await t.sideways()], [[true, true, true, true], 0], `${w} × ${h}: its two buttons one under the other at its end, 44 px high, nothing sideways`);
  }
});
page('translators: on a device, another chosen', at('four, on a device', {form: 'phone'}), async t => {
  await withApp(t, {table: {'Ciao.': 'THE APP\'S LINE'}});
  await onDevice(t, 'it', 'en');
  const reads = () => t.see(() => ParsehMT.reading('it', 'en', 'Ciao.').then(r => [r.text, r.by.provider]));
  for (const [id, line] of [['pageline', PLINE], ['appline', 'THE APP\'S LINE']]) {
    await t.press(item('it-en', id) + ' [data-prefer]');
    t.eq([await t.count(item('it-en', id) + '[data-in-use]'), await reads()], [1, [line, id]], id + ': in use, and the page\'s next line is its');
  }
  t.has((await t.see(() => window.__parsehTranslatorCalls)).filter(c => c[0] === 'translate').map(c => c[2]), ['Ciao.'], 'the app is given the text alone');
});
page('translators: on a device, a pair without English', at('four, on a device', {form: 'phone'}), async t => {
  await withApp(t, {table: {}});
  const r = await onDevice(t, 'fa', 'it');
  t.eq([r.mozilla.na, /to and from English/.test(r.mozilla.text), r.everypair.get, !!r.none], [true, true, true, false], 'Mozilla\'s says why it has none, the one for every pair is offered, and nobody is sent elsewhere');
  for (const [w, h] of SIZES) { await t.resize(w, h); t.eq(await t.sideways(), 0, `${w} × ${h}: nothing sideways`); }
});
page('translators: on a device with one', at('own, on a device', {form: 'phone'}), async t => {
  let r = await onDevice(t, 'it', 'en');
  t.eq([r.all.length, r.mozilla.used, /Shown/.test(r.mozilla.text), r.mozilla.use], [1, true, true, false], 'it is in use, and there is nothing to choose');
  r = await onDevice(t, 'fa', 'it');
  t.eq([r.none.na, /Where to turn/.test(r.none.text), /any two of its languages/.test(r.none.text), r.none.get], [true, true, true, false], 'Persian → Italian, which none has: where to turn, and no button');
});
