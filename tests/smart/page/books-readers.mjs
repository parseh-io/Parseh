// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOKS PAGE OPEN WHILE THE DEVICE MAKES ITS READERS (lib/shelfcounts.js follow): each card changes by itself, where it stands. */
import { page } from '../stage.mjs';

const GOOD = 'english/mini-en', BAD = 'persian/mini-fa', WAITS = 'japanese/mini-ja';
const cards = t => t.see(rels => rels.map(r => { const c = document.querySelector(`[data-book="${r}"], a.m-book[href*="/${r}/"]`); return !c ? 'no card' : c.matches('a') ? 'opens' : c.matches('[data-making]') ? 'being prepared' : c.matches('[data-unbuilt]') ? 'could not' : 'nothing'; }), [GOOD, BAD, WAITS]);
const places = t => t.see(() => [...document.querySelectorAll('.m-book')].map(c => Math.round(c.getBoundingClientRect().top)));

for (const form of ['phone', 'tablet']) page('readers: an open shelf follows what is made, ' + form, {scene: 'books/their readers being made', form, open: true}, async t => {
  await t.move(1000);
  t.eq(await cards(t), ['being prepared', 'being prepared', 'being prepared'], 'each says that it is being prepared');
  await t.see(() => { window.before = 1; });
  const at = await places(t);
  await t.move(7000);
  t.eq(await cards(t), ['being prepared', 'being prepared', 'being prepared'], 'and so for as long as it is');
  await t.later('one is made, and one cannot be');
  await t.move(4000); await t.settle();
  t.eq(await cards(t), ['opens', 'could not', 'being prepared'], 'each changes by itself');
  const now = await places(t);
  t.eq([await t.see(() => !!window.before), now.length, Math.max(...now.map((y, i) => Math.abs(y - at[i]))) <= 1], [true, at.length, true], 'with no page loaded again, and nothing moved under a finger');
  t.ok(await t.see(r => /\d+ chapters?/.test(document.querySelector(`a.m-book[href*="/${r}/"]`).textContent), GOOD), 'the one made has its counts');
  await t.press(`[data-unbuilt][data-book="${BAD}"]`);
  t.has(await t.see(() => document.querySelector('.app-unbuilt-sheet').textContent), 'This device could not make its reader', 'the other opens what can be done');
});

page('readers: a shelf nobody looks at asks nothing, and one that is being picked from does not change', {scene: 'books/their readers being made', form: 'phone', open: true}, async t => {
  const asks = () => t.asked.filter(a => a.path.startsWith('/books/__glossing?made=')).length;
  await t.move(1000); await t.hide();
  const was = asks();
  await t.move(20000);
  t.eq(asks(), was, 'put away, it asks nothing');
  await t.resume(); await t.later('one is made, and one cannot be');
  await t.move(4000); await t.settle();
  t.eq((await cards(t))[0], 'opens', 'shown again, it goes on');
  await t.hold(`[data-making][data-book="${WAITS}"]`);
  const n = asks();
  await t.move(7000);
  t.eq(asks(), n, 'while books are being picked, it waits');
});
