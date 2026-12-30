// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WRITTEN ENTRIES (data/written, by an AI model) WHERE A GLOSS IS WRITTEN: beside a chunk's editor in the reader and in the player, in the app's "Look it up"; the panel over
   the first line of a page; and a device with nothing set up.  In the reader's own panel, for each script: page/dictionary-written.mjs.  Scenes: scenes/dictionary-written.py, scenes/books-glossing.py. */
/* global DICT, MT, SRC, openChunk, setHover, dictSwitch, dictBtn */
import { page } from '../stage.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';
import { NO_WAVE, below, youtube } from '../scenes/books-hands.mjs';
import { cloud } from '../scenes/cloud-hands.mjs';

const ONE = '[data-written] [data-written-id]';
const written = (name, scene, o, fn) => page('written entries: ' + name, {scene, refusals: [...NO_SOUND, NO_WAVE], ...o}, async t => { await youtube(t); await t.open(t.notes.path || t.notes.thing); await fn(t); });
const chunk = t => t.see(x => SRC.findIndex(s => s && s[1] === x), t.notes.phrase);          // the phrase that has them, asked of the door as the scene is set
/* the first phrase of the video for which the door has them */
const said = t => t.see(async () => { for (const w of document.querySelectorAll('#segs .seg .w[data-j]')) {
  const a = await (await fetch('/youtube/api/lookup', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: location.pathname.split('/')[3], text: (w.querySelector('.fa') || w).textContent.trim(), register: 'spoken'})})).json();
  if ((a.written_rows || []).some(r => (r.written || []).length)) return [w.closest('.seg').dataset.i, w.dataset.j]; } });

written('beside a chunk\'s editor in the reader', 'dictionary-written/fa', {}, async t => {
  await t.see(n => { openChunk(n, document.querySelector(`.p1 [data-c="${n}"]`)); }, await chunk(t));
  await t.settle();
  if (!await t.shown('#chside')) await t.press('#chsrc');
  t.eq([await t.count('#chside ' + ONE) > 0, await t.count('#chside [data-written-credit]')], [true, 1], 'they are among its sources, their credit once');
});
written('beside a phrase\'s editor in the player', 'names/video', {}, async t => {
  const [i, j] = await said(t);
  await below(t, `#segs .seg[data-i="${i}"]`);
  await t.page.mouse.move(...Object.values(await t.at(`#segs .seg[data-i="${i}"] .w[data-j="${j}"]`)));
  await t.settle();
  await t.press('#cloud .mkedit', {scroll: false});
  if (!await t.shown('#cloud .eside')) { await t.see(() => { [...document.querySelectorAll('#cloud button')].find(b => b.textContent.includes('⊕')).click(); }); await t.settle(); }
  t.eq([await t.count('#cloud .eside ' + ONE) > 0, await t.count('#cloud .eside [data-written-credit]')], [true, 1], 'they are among its sources, their credit once');
});
written('the panel over the page\'s first line', 'dictionary-written/fa', {}, async t => {
  await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); });
  await t.settle();
  await t.over('.p1 [data-c="0"]');
  if (!await t.count('#cloud .dict')) await t.press('#cloud .mkdict', {scroll: false});
  const b = await t.see(() => { const e = document.querySelector('#cloud .dict'), r = document.querySelector('#cloud').getBoundingClientRect(); return {h: e.clientHeight, all: e.scrollHeight, top: r.top, foot: r.bottom, win: innerHeight}; });
  t.ok(b.h >= Math.min(b.all, 350) && b.top >= 0 && b.foot <= b.win, 'it uses the room under the line', b);
});
written('"Look it up" in the app', 'dictionary-written/fa, the app', {form: 'phone'}, async t => {
  const n = await chunk(t);
  await t.see(() => { [...document.querySelectorAll('.am-pencil, [aria-label*="dit"]')].find(b => b.getClientRects().length).click(); });
  await t.settle();
  await t.press(`.p2 .row[data-c="${n}"] .fa`);
  for (const w of ['✎', 'More']) { await t.see(w => { [...document.querySelectorAll('button')].filter(b => b.getClientRects().length && (w === 'More' ? b.textContent.trim().startsWith(w) : b.textContent.includes(w))).pop().click(); }, w); await t.settle(); }
  await t.press('.am-lookbtn');
  t.eq(await t.count('.am-lookup ' + ONE) > 0, true, 'they are there');
  const link = '.am-lookup [data-written-credit] a';
  await t.bring(link);
  t.eq(await t.see(s => { const a = document.querySelector(s), r = a.getBoundingClientRect(), x = r.left + r.width / 2, at = y => document.elementFromPoint(x, y) === a; return [at(r.top - 13), at(r.bottom + 13), getComputedStyle(a).color === getComputedStyle(a.parentNode).color]; }, link), [true, true, true], 'the way to the licences takes a finger, in the colour of its line');
});
written('a device with nothing set up at all', 'sending/book', {form: 'phone', dark: true}, async t => {
  await t.see(() => { DICT.ready = DICT.words = DICT.on = MT.ready = false; });
  const s = `.p2 .row[data-c="${await t.see(() => SRC.findIndex(c => c && c[1] && !c[3] && !c[4] && !c[5]))}"] .fa`;
  await t.press(s);
  t.has(await cloud(t), 'nothing glossed here yet', 'a phrase with nothing written: its cloud says so');
  t.eq(await t.attr('#cloud .dnone a', 'href'), '/m/settings/reading/', 'and the way to set a dictionary up is the device\'s own page');
  await t.press(s);
  t.eq(await cloud(t), '', 'a second tap closes it');
});
