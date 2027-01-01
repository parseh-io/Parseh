// SPDX-License-Identifier: GPL-3.0-or-later
/* A CARD THAT CAN BE SEEN AND PRESSED NEVER MOVES FROM UNDER THE FINGER BY ITSELF (a0.8.11; lib/shelfwait.py, lib/appholds.js, lib/takebar.js; docs/app-ui.md,
   "The list"): on a device with a paired computer the shelves, the documents, the decks and the Words come in sight once they are grouped, or after a
   fixed time as they stand.  Driven with the engine's answers held back one by one. */
import { page } from '../stage.mjs';

const at = (open, more) => ({scene: 'holds/a computer with long shelves', form: 'phone', open: false, refusals: [/\/audio\//, /waveform\.json/, /favicon/, /timings\.json/], ...more, where: open});

/* WHAT CAN BE PRESSED, LOOKED AT BETWEEN ANY TWO TASKS OF THE PAGE: each card, heading and filter that is in sight, and that a press at its middle would
   reach.  Said: the first that was so and then, with nobody having touched the page, was somewhere else, gone, or under something. */
const watch = () => {
  const ITEMS = '.ah-thing, .m-book, #cards a.card, #deck-cards article.dk-card, .wd-langs > li, .tb-head, .tb-q, .ah-late', W = window.__steady = {moved: [], first: null, most: 0}, c = new MessageChannel();
  const called = n => (n._c && n._c.owner) || n.getAttribute('data-ah-owner') || n.getAttribute('data-ah-elsewhere') || n.getAttribute('data-ah-pair') || n.getAttribute('data-path') || n.getAttribute('data-id') || n.getAttribute('data-tb-group') || n.getAttribute('data-book') || n.getAttribute('data-video') || n.getAttribute('href') || (n.querySelector('a[data-pick]') || n).getAttribute('data-pick') || n.className;
  let was = new Map(), asked = false;
  const look = W.look = () => {
    const now = new Map(); if (!document.body) return now;
    for (const n of document.querySelectorAll(ITEMS)) {
      const r = n.getBoundingClientRect(), x = r.left + r.width / 2, y = Math.min(Math.max(r.top, 0), innerHeight) / 2 + Math.min(r.bottom, innerHeight) / 2;
      if (!r.height || r.bottom < 1 || r.top > innerHeight - 1) continue;
      const s = getComputedStyle(n); if (s.visibility !== 'visible' || +s.opacity === 0) continue;
      const hit = document.elementFromPoint(x, y); if (hit && n.contains(hit) && !n.closest('[inert]')) now.set(called(n), [Math.round(r.left), Math.round(r.top)]);
    }
    return now;
  };
  const sample = () => { asked = false; const now = look();
    for (const [k, [x, y]] of was) { const a = now.get(k); if (!a) W.moved.push(k + ' is gone'); else if (Math.abs(a[0] - x) > 1 || Math.abs(a[1] - y) > 1) W.moved.push(`${k} went ${a[0] - x}, ${a[1] - y}`); }
    if (now.size && !W.first) W.first = [...now.keys()]; W.most = Math.max(W.most, now.size); was = now; };
  const soon = () => { if (!asked) { asked = true; c.port2.postMessage(0); } };
  c.port1.onmessage = sample;
  new MutationObserver(soon).observe(document, {childList: true, subtree: true, attributes: true, characterData: true});
  for (const e of ['load', 'scroll', 'resize', 'animationend']) addEventListener(e, soon, {capture: true, passive: true});
  W.touched = () => { was = new Map(); };
  for (const e of ['pointerdown', 'keydown']) addEventListener(e, W.touched, {capture: true, passive: true});
};
const seen = t => t.see(() => ({moved: window.__steady.moved.slice(0, 6), now: [...window.__steady.look().keys()], grouped: !!document.querySelector('.tb-bar')}));
const go = async (t, path) => { await t.page.addInitScript(watch); await t.page.goto('http://127.0.0.1:8000' + path, {waitUntil: 'commit'}); await t.drawn(); };

const LISTS = {
  'the books': ['/m/books/', null, ['.tb-shelf .m-book:not(.app-else)', '.tb-shelf .app-else']],
  'the videos': ['/m/videos/', null, ['.tb-shelf .m-book:not(.app-else)', '.tb-shelf .app-else']],
  'a channel': ['/m/videos/another-channel-far-away/', null, ['.tb-shelf', '.tb-shelf .app-else']],
  'the documents': ['/studio/', /GET \/studio\/api\/docs/, ['#cards a.card', '#cards .app-else']],
  'the decks': ['/exercises/', /GET \/exercises\/api\/decks(\?|$)/, ['#deck-cards article.dk-card', '#deck-cards .tb-head']],            // (all of them come onto the device: more than a list that stands open)
  'the Words': ['/words/?all', /GET \/words\/api\/overview/, ['.wd-langs > li', '.wd-langs > li'], {scene: 'words-keep/app/a paired computer'}],
};
const ASKS = [/GET \/m\/holds\/api\/new/, /GET \/m\/holds\/api\/elsewhere/, /GET \/m\/holds\/api\/here/, /GET \/m\/holds\/api\/(reach|kinds)/, /GET \/lib\/takebar\.js/, /GET \/lib\/takebar\.css/, /GET \/books\/__glossing/, /GET \/lib\/(appholds|appshelf)\.css/, /GET .*\.woff2/, /GET \/studio\/api\/tags/];

for (const [what, [path, own, [mine, theirs], more]] of Object.entries(LISTS)) {
  const asks = own ? [...ASKS, own] : ASKS;
  page(`steady: ${what}, every answer in its turn the last`, at(path, more), async t => {
    let looked = 0; t.page.on('request', r => { if (r.url().endsWith('/m/holds/api/seen')) looked++; });
    for (const late of [null, ...asks]) {
      const h = late && t.holdAnswer(late);
      await go(t, path);
      if (h) { await t.move(400); await h.go(); }
      await t.move(4000);
      const s = await seen(t);
      t.eq([s.moved, s.grouped, s.now.length > 0, await t.count(mine) > 0, await t.count(theirs) > 0], [[], true, true, true, true], `${late || 'none'} held back: nothing in sight moved by itself, and the list is grouped, both the device’s and the computer’s`);
    }
    if (what !== 'the Words') t.eq(looked > 0, true, 'the device is told that the list was looked at');
  });
  page(`steady: ${what}, answers later than the fixed time`, at(path, more), async t => {
    for (const first of [0, 1]) {
      const hs = asks.filter(a => a !== own && !/appshelf/.test(a)).map(a => t.holdAnswer(a));
      if (first) hs.reverse();
      await go(t, path);
      await t.move(2100);
      const s = await seen(t);
      if (what !== 'a channel') t.ok(s.now.length > 0 && !s.grouped, 'with no answer, the device’s own are in sight after two seconds, as they stand', s);
      for (const h of hs) { await h.go(); await t.move(700); }
      await t.move(4000);
      const l = await seen(t);
      t.eq(l.moved, [], 'and as the answers come, one after another, none of them moves');
      if (what === 'a channel') continue;
      t.eq(l.grouped, false, 'nor is the list grouped by itself');
      await t.press('.ah-late button');
      const p = await seen(t);
      t.eq([p.grouped, await t.count('.ah-late'), await t.count(mine) > 0, await t.count(theirs) > 0], [true, 0, true, true], 'pressed, the line under the list groups it, with the computer’s');
    }
  });
}

const lost = (t, re) => t.holdAnswer(re, {lose: 'before'});
const LOST = {refusals: [/\/audio\//, /waveform\.json/, /favicon/, /timings\.json/, /appholds|takebar/]};
page('steady: a page whose script never comes shows the device’s own shelf', at('/m/books/', LOST), async t => {
  lost(t, /GET \/lib\/appholds\.js/); await go(t, '/m/books/');
  await t.move(1500); t.eq((await seen(t)).now, [], 'for its first two seconds the list is out of sight');
  t.has(await t.see(() => getComputedStyle(document.querySelector('.m-shelf'), '::before').content), 'Study desk', 'with a word in its place');
  await t.move(600); const s = await seen(t);
  t.eq([s.now.length > 0, s.moved], [true, []], 'then it is there, and nothing in it moves');
  await t.press('.m-shelf a.m-book'); t.has(t.page.url(), '/books/persian/mini-fa/reader/', 'and a book pressed opens');
});
page('steady: with the list’s bar lost, the computer’s books are on the shelf all the same', at('/m/books/', LOST), async t => {
  lost(t, /GET \/lib\/takebar\.js/); await go(t, '/m/books/'); await t.move(3000); const s = await seen(t);
  t.eq([s.moved, s.now.length > 0, await t.count('.m-shelf .app-else') >= 30], [[], true, true], 'among the device’s own, from the first moment');
});
page('steady: a book held in a list shown as it stood is ticked where it stands', at('/m/books/'), async t => {
  const h = t.holdAnswer(/GET \/m\/holds\/api\/elsewhere/); await go(t, '/m/books/'); await t.move(2050);
  const book = '.m-shelf a.m-book[href*="mini-fa"]';
  await h.go(); t.eq((await seen(t)).moved, [], 'shown as it stood, then the answer: nothing moved');
  await t.hold(book);
  t.eq([await t.count('.dk-actionbar:not([hidden])'), await t.see(s => document.querySelector(s).classList.contains('dk-chosen'), book)], [1, true], 'the book held is ticked');
  await t.press('.ah-late button');
  t.eq([await t.count('.dk-actionbar:not([hidden])'), await t.count('.dk-chosen'), await t.shown('.tb-bar')], [0, 0, true], 'the list put in order: the mode is left');
  await t.press('.tb-head[data-tb-group="fa"]'); await t.hold('.tb-shelf a.m-book[href*="mini-fa"]');
  t.eq([await t.count('.dk-actionbar:not([hidden])'), await t.count('.dk-chosen')], [1, 1], 'and a hold ticks there too, with one bar');
});
page('steady: the computer found silent', at('/m/videos/'), async t => {
  await t.later('the computer goes silent'); await go(t, '/m/videos/');
  const was = (await seen(t)).now; await t.move(6000); const s = await seen(t);
  t.eq([s.moved, was.length > 0], [[], true], 'the videos were in sight before it was known, and did not move');
  t.has(await t.text('[data-tb-note]'), 'Study desk cannot be reached now', 'the line under the filters says it');
  t.eq(await t.see(() => { const n = document.querySelector('[data-tb-note]').getBoundingClientRect(), l = document.querySelector('.tb-line').getBoundingClientRect(), b = document.querySelector('[data-tb-note-do]').getBoundingClientRect(); return [n.top >= l.top - 1 && n.bottom <= l.bottom + 1, b.height >= 48, b.right <= innerWidth]; }), [true, true, true], 'in the count’s own room, with Try again a finger’s size');
});
page('steady: opened again further down', at('/m/books/'), async t => {
  await go(t, '/m/books/'); await t.move(1000); await t.press('.tb-head[data-tb-group="it"]'); await t.see(() => scrollTo(0, 900)); await t.move(1000);
  const was = (await seen(t)).now; await go(t, '/m/books/'); await t.move(4000); const s = await seen(t);
  t.eq([s.moved, s.now], [[], was], 'it opens where it was left, and stays there');
});
page('steady: brought back after the computer’s books changed', at('/m/books/'), async t => {
  await go(t, '/m/books/'); await t.move(1000); const was = await seen(t);
  await t.see(() => dispatchEvent(new Event('parseh:resume'))); await t.move(1000);
  t.eq([(await seen(t)).moved, await t.shown('[data-tb-note]')], [[], false], 'the same things: nothing is drawn again');
  await t.later('the computer has a book more'); await t.see(() => dispatchEvent(new Event('parseh:resume'))); await t.move(1000);
  const s = await seen(t);
  t.eq([s.moved, s.now], [[], was.now], 'one more: the list stays as it stands');
  t.has(await t.text('[data-tb-note]'), 'What is on Study desk has changed', 'and says so');
  await t.press('[data-tb-note-do]');
  t.eq([await t.count('.app-else[data-owner="book:italian/far-99"]'), await t.shown('[data-tb-note]')], [1, false], 'Show puts it in');
});
page('steady: Settings’ list of what this device holds', at('/m/settings/holds/'), async t => {
  for (const late of [null, /GET \/lib\/takebar\.js/, /GET \/lib\/takebar\.css/, /GET \/m\/holds\/api\/kinds/]) {
    const h = late && t.holdAnswer(late); await go(t, '/m/settings/holds/'); await t.move(500); if (h) await h.go(); await t.move(4000);
    t.eq([(await seen(t)).moved, await t.count('.ah-holdlist .tb-head') > 0], [[], true], `${late || 'nothing'} held back: no row moves once it is in sight`);
  }
});
for (const [what, [path, own, [mine], more]] of Object.entries(LISTS).filter(l => l[1][1])) page(`steady: ${what}, whose own list comes after the fixed time`, at(path, more), async t => {
  const h = t.holdAnswer(own); await go(t, path); await t.move(2500);
  t.eq((await seen(t)).now.filter(k => k !== 'tb-q'), [], 'nothing stands there yet');
  await h.go(); await t.move(3000); const s = await seen(t);
  t.eq([s.moved, s.grouped, await t.count(mine) > 0], [[], true, true], 'nobody could have pressed anything: it comes in order, and nothing moves after');
});
page('steady: the Words as the last launch knew them', {...at('/words/?all'), scene: 'app/the next launch'}, async t => {
  await t.open('/words/?all'); await t.later('a new launch');
  const h = t.holdAnswer(/words\/api\/overview/); await go(t, '/words/?all'); const lit = () => t.see(() => [document.querySelectorAll('.wd-langs > li').length > 0, getComputedStyle(document.querySelector('.wd-langs')).visibility]);
  t.eq([await lit(), (await seen(t)).now], [[true, 'visible'], []], 'in sight from the first, and not to be pressed yet');
  await t.move(2100); t.ok((await seen(t)).now.length > 0, 'after the fixed time they can be');
  await h.go(); await t.move(3000); t.eq([(await seen(t)).moved, await t.count('.ah-late')], [[], 1], 'this launch’s answer moves none of them, and what the computer has waits for a press');
});
for (const form of ['tablet', 'tablet-sideways']) for (const path of ['/m/books/', '/m/videos/', '/studio/']) page(`steady: ${path} on a ${form}`, at(path, {form}), async t => {
  await go(t, path); await t.move(4000); const s = await seen(t);
  t.eq([s.moved, s.grouped], [[], true], 'in order as it appears, and nothing moves after');
  const h = t.holdAnswer(ASKS[1]); await go(t, path); await t.move(2100); await h.go(); await t.move(4000); const l = await seen(t);
  t.eq([l.moved, l.grouped, l.now.length > 0], [[], false, true], 'the answer later than the fixed time: as it stands');
});
/* A FINGER THAT CAME DOWN ON THE EMPTY PAGE, and lifts with a book under it: nobody aimed at the book */
page('steady: a finger down before the list appears presses nothing of it', at('/m/books/'), async t => {
  const touch = (type, p) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints: p ? [p] : []});
  const h = t.holdAnswer(ASKS[1]); await go(t, '/m/books/'); await t.move(1900);
  const at = await t.see(() => { const b = document.querySelector('.m-shelf a.m-book').getBoundingClientRect(); return {x: b.left + b.width / 2, y: b.top + 20}; });
  await touch('touchStart', at); await t.move(150);
  t.ok((await seen(t)).now.includes('/books/persian/mini-fa/reader/'), 'the list has come, under the finger');
  await touch('touchEnd'); await t.move(300);
  t.has(t.page.url(), '/m/books/', 'lifted, it opens no book');
  await t.move(200); await t.see(() => document.querySelector('.m-shelf a.m-book').click()); await t.settle();
  t.has(t.page.url(), '/mini-fa/reader/', 'the next press does, one with no finger too (a screen reader’s)');
  await h.go();
});
page('steady: the Words of the last launch stay in sight until this launch’s are in order', {...at('/words/?all'), scene: 'app/the next launch'}, async t => {
  await t.open('/words/?all'); await t.later('a new launch');
  const h = t.holdAnswer(ASKS[1]); await go(t, '/words/?all'); await t.move(300);
  t.eq(await t.see(() => [document.querySelector('[data-words-page]').hasAttribute('data-last-known'), getComputedStyle(document.querySelector('.wd-langs')).visibility]), [false, 'visible'], 'this launch’s answer is in, and the list does not go away while the rest comes');
  t.eq((await seen(t)).now, [], 'nor can it be pressed');
  await h.go(); await t.move(500); const s = await seen(t); t.eq([s.grouped, s.moved], [true, []], 'then it is in order');
});
