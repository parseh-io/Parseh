// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOKS PAGE OPEN WHILE THE DEVICE MAKES ITS READERS (lib/shelfcounts.js follow): each card changes by itself, where it stands. */
import { page } from '../stage.mjs';

const GOOD = 'english/mini-en', BAD = 'persian/mini-fa', WAITS = 'japanese/mini-ja';
const cards = t => t.see(rels => rels.map(r => { const c = document.querySelector(`[data-book="${r}"], a.m-book[href*="/${r}/"]`); return !c ? 'no card' : c.matches('a') ? 'opens' : c.matches('[data-making]') ? 'being prepared' : c.matches('[data-unbuilt]') ? 'could not' : 'nothing'; }), [GOOD, BAD, WAITS]);
const places = t => t.see(() => [...document.querySelectorAll('.m-book')].map(c => Math.round(c.getBoundingClientRect().top)));
const asks = t => t.asked.filter(a => a.path.startsWith('/books/__glossing?made=')).length;

for (const form of ['phone', 'tablet']) page('readers: an open shelf follows what is made, ' + form, {scene: 'books/their readers being made', form, open: true}, async t => {
  await t.move(1000);
  t.eq(await cards(t), ['being prepared', 'being prepared', 'being prepared'], 'each says that it is being prepared');
  await t.see(() => { window.before = 1; });
  const at = await places(t);
  await t.move(7000);
  t.eq(await cards(t), ['being prepared', 'being prepared', 'being prepared'], 'and so for as long as it is');
  await t.later('one is made, and one cannot be');
  await t.move(8000); await t.settle();
  t.eq(await cards(t), ['opens', 'could not', 'being prepared'], 'each changes by itself');
  const now = await places(t);
  t.eq([await t.see(() => !!window.before), now.length, Math.max(...now.map((y, i) => Math.abs(y - at[i]))) <= 1], [true, at.length, true], 'with no page loaded again, and nothing moved under a finger');
  t.ok(await t.see(r => /\d+ chapters?/.test(document.querySelector(`a.m-book[href*="/${r}/"]`).textContent), GOOD), 'the one made has its counts');
  await t.press(`[data-unbuilt][data-book="${BAD}"]`);
  t.has(await t.see(() => document.querySelector('.app-unbuilt-sheet').textContent), 'This device could not make its reader', 'the other opens what can be done');
});

page('readers: a shelf nobody looks at asks nothing, and one that is being picked from does not change', {scene: 'books/their readers being made', form: 'phone', open: true}, async t => {
  await t.move(1000); await t.hide();
  const was = asks(t);
  await t.move(20000);
  t.eq(asks(t), was, 'put away, it asks nothing');
  await t.resume(); await t.later('one is made, and one cannot be');
  await t.move(4000); await t.settle();
  t.eq((await cards(t))[0], 'opens', 'shown again, it goes on');
  await t.hold(`[data-making][data-book="${WAITS}"]`);
  const n = asks(t);
  await t.move(7000);
  t.eq(asks(t), n, 'while books are being picked, it waits');
});

page('readers: the asking ends when nothing comes of it', {scene: 'books/their readers being made', form: 'phone', open: true}, async t => {
  // the questions are answered in the page, "nothing yet", and by no answer at all every other time
  await t.see(() => { const f = window.fetch; window.put = 0; window.back = () => { window.fetch = f; };
    window.fetch = (u, o) => !String(u).includes('?made=') ? f(u, o) : ++window.put % 2 ? Promise.resolve({ok: true, json: () => Promise.resolve({ok: true, cards: {}})}) : Promise.reject(new TypeError('no answer')); });
  const minutes = async n => { const was = await t.see(() => window.put); await t.move(n * 60000); return await t.see(() => window.put) - was; };
  const first = await minutes(1), later = await minutes(1);
  t.ok(first > later && later > 0 && later <= 5, `less often while nothing changes: ${first} in the first minute, ${later} in the second`);
  await minutes(9);
  t.eq(await minutes(1), 0, 'and after ten minutes for nothing, no more');
  t.eq(await cards(t), ['being prepared', 'being prepared', 'being prepared'], 'the cards say what they said');
  // (shown again when the shelf has changed, the page is loaded again, lib/parseh.js: here it has not yet)
  await t.see(() => { window.back(); document.dispatchEvent(new Event('visibilitychange')); });
  await t.settle(); await t.later('one is made, and one cannot be');
  await t.move(8000); await t.settle();
  t.eq(await cards(t), ['opens', 'could not', 'being prepared'], 'the page shown again begins anew');
});
