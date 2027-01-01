// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW A TAPPED WORD IS READ IN ITS SENTENCE (lib/readhere.py, lib/parseh.js readHere): beside the word in the panel of a book and a video, in the sheet
   over a book on another device, in a text's chunk and in the Words door's cloud; what is only the most likely says so.  What is said of each
   word: fn/read-here.py. */
import { page } from '../stage.mjs';
import { contrast, film, PLAYER, point, pointFilm, theme } from './dictionary-kit.mjs';

const SCENE = {scene: 'dictionary-sounds', refusals: PLAYER.refusals, storage: PLAYER.storage}, CLOUD = '#cloud:not([hidden])';
const heads = (t, where) => t.see(where => [...document.querySelectorAll(where + ' .dwd')].map(d => { const h = d.querySelector('[data-read-here]'), r = h && h.getBoundingClientRect();
  return [d.firstChild.textContent, h && h.textContent, !h || (r.width > 0 && r.left >= -.5 && r.right <= innerWidth + .5)]; }), where);

async function holds(t, where) {
  const h = await heads(t, where), of = w => h.find(x => x[0] === w);
  t.eq([of('او')[1], of('با')[1], of('زد.')[1]], ['u', 'bā', 'zad'], 'each word with its sound in this sentence, as its chunk is read');
  t.eq(of('در')[1], 'der a guess, by its letters', 'one no source has is said to be a guess');
  t.eq([of('ادوارد')[1], of('مهر')[1]], [null, null], 'one whose sound its own row gives already does not say it twice');
  t.eq(h.filter(x => !x[2]), [], 'and each is inside the screen');
}
/* what it says and "most likely" beside it, readable in every theme */
const reads = async (t, where) => { for (const th of ['dark', 'sepia', 'light']) { await theme(t, th); for (const e of ['', ' i', ' .dhl']) { if (!await t.count(where + ' [data-read-here]' + e)) continue; const c = await contrast(t, where + ' [data-read-here]' + e); t.ok(c >= 4.5, `${th}: it reads as text${e}`, c); } } };

page('read here: a book', SCENE, async t => {
  await point(t, t.notes.sentence, CLOUD + ' .dw', t.notes.reader);
  await holds(t, CLOUD);
  const c = await t.see(s => { const h = document.querySelector(s + ' .dwd [data-read-here]'), w = h.closest('.dwd'), cs = getComputedStyle(h.querySelector('i'));
    return [cs.direction, h.getBoundingClientRect().height < 30, Math.abs(h.getBoundingClientRect().bottom - w.getBoundingClientRect().bottom) < 20, parseFloat(getComputedStyle(h).fontSize) >= 12.4]; }, CLOUD);
  t.eq(c, ['ltr', true, true, true], 'in our letters left to right, on the word\'s own line, and large enough');
  await reads(t, CLOUD);
});
page('read here: a video', SCENE, async t => { await film(t); await pointFilm(t, t.notes.sentence, CLOUD + ' .dw', t.notes.film); await holds(t, CLOUD); });
for (const width of [390, 320]) page(`read here: a book on another device, ${width} px`, {...SCENE, form: 'mobile'}, async t => {
  await t.resize(width, 800);
  await point(t, t.notes.sentence, '.m-dsheet .dw', t.notes.reader);
  await holds(t, '.m-dsheet');
  await reads(t, '.m-dsheet');
  t.ok(await t.sideways() <= 0, 'nothing is wider than the screen', await t.sideways());
});
for (const [form, app] of [['desk', ''], ['phone', '/the app']]) page('read here: a text, ' + form, {scene: 'dictionary-read-here' + app, form, open: true}, async t => {
  await t.press('.tx-c');
  t.eq(await t.see(() => [...document.querySelectorAll('.tx-sheet:not([hidden]) .tx-sh-said')].map(e => e.textContent)), ['او u', 'رفت raft'], 'each word of the chunk with its sound, beside its way to the Dictionary');
  await reads(t, '.tx-sheet:not([hidden])');
  t.eq(await t.see(() => ParsehChoice.readHereEl({sound: 'mord', likely: true, alts: ['mard', 'merd'], more: 1}).textContent), 'mord most likely; or mard, merd, …', 'one of several says that it is the most likely, and the others');
  t.ok(await t.sideways() <= 0, 'and nothing is wider than the screen', await t.sideways());
});
const tap = async (t, w, look) => {
  await t.see(w => { document.querySelectorAll('[data-here]').forEach(x => x.removeAttribute('data-here')); [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w')].find(x => x.textContent === w).setAttribute('data-here', ''); }, w);
  await t.press('[data-here]');
  const said = await t.see(() => { const c = document.querySelector('[data-wd-cloud]'), p = c.querySelector('[data-wd-cloud-read]'), r = c.getBoundingClientRect();
    return [p && p.textContent, !!p && p === c.firstElementChild, r.left >= 0 && r.right <= innerWidth + .5]; });
  if (look) await reads(t, '[data-wd-cloud]');
  await t.key('Escape');
  return said;
};
page('read here: a word of an exercise', {scene: 'words-tap/a compound', open: true}, async t => {
  t.eq(await tap(t, 'گرفتم', true), ['گرفتم gerfetm a guess, by its letters', true, true], 'the form tapped, never only its headword (گرفتن), first in the cloud, and that it is a guess');
  t.eq((await tap(t, 'ساعت'))[0], "ساعت sā't a guess, by its letters", 'another');
});
page('read here: a word of an exercise, on a device with no dictionary', {scene: 'words-tap/app/a compound', form: 'phone', open: true}, async t => {
  t.eq(await tap(t, 'گرفتم'), [null, false, true], 'nothing is said, and the cloud opens as it did');
});
