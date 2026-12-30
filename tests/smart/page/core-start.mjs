// SPDX-License-Identifier: GPL-3.0-or-later
/* THE FIRST PAGE STANDS STILL (lib/shelfcounts.js, lib/make_index.py): the numbers on the doors are asked for after the page is drawn, and take
   a while on a large shelf.  A door that moved when they came would be pressed for its neighbour.  Scenes: scenes/core.py. */
import { page } from '../stage.mjs';

for (const [name, app, form, path, door, asks] of [
  ['the hub', '', 'desk', '/', '.hub-browser .door', '__hub/counts'], ['the hub, on a phone', ', app', 'phone', '/', '.m-door', '__hub/counts'],
  ['the books', '', 'desk', '/books/', 'a.book[data-lang]', 'books/__glossing'], ['the books, on a phone', ', app', 'phone', '/m/books/', '.m-book', 'books/__glossing']])
  page(`start: ${name}`, {scene: 'core/first page' + app, form}, async t => {
    const h = t.holdAnswer(new RegExp('GET .*' + asks));
    const doors = () => t.see(s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return Math.round(r.top); }), door);
    const said = () => t.see(hub => [...document.querySelectorAll(hub ? '[data-count-kind=books]' : '[data-reader-tags] .tag:not([data-count-placeholder]), [data-glossed]:not([hidden])')].filter(e => e.getClientRects().length).map(e => e.innerText), path === '/');
    await t.open(path); await t.settle();
    const before = await doors();
    t.ok(before.length > 2 && h.seen === 1, `${name}: every door is there while the numbers are still being counted`, [before, h.seen]);
    await h.go(); await t.settle();
    t.eq(await doors(), before, `${name}: and none moves when they come`);
    t.has((await said()).join(' '), path === '/' ? '50 books' : / chunks glossed/, `${name}: the numbers are there`);
  });
