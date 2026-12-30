// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK OR A VIDEO OPENED ON A PHONE HELD SIDEWAYS KEEPS ITS BAR.  There the bar goes away while a person reads down and comes back on the way up (lib/parseh.js, lib/devkit.js), and a page
   that goes to a place by itself scrolls down too: at its top, on a paragraph's link, on a link of the review list, at the place it was left, the bar is there and the place is under it. */
/* global needChapters, ParsehLater, ParsehLaterReader, MINE */
import { page } from '../stage.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';

const REF = {form: 'phone-sideways', open: true, refusals: [...NO_SOUND, /\/mt\/.*meta\.json$/, /waveform/]};
const look = (t, named = '') => t.see(named => {
  const h = document.querySelector('header'), b = h.getBoundingClientRect(), g = document.querySelector('[data-parseh-gear]').getBoundingClientRect(), under = document.elementFromPoint(g.x + g.width / 2, g.y + g.height / 2);
  const to = named && document.querySelector(named), top = to && to.getBoundingClientRect().top;
  return {y: Math.round(scrollY), bar: b.top > -1 && b.height > 0 && getComputedStyle(h).display !== 'none', gear: !!under && !!under.closest('[data-parseh-gear]'), seen: to ? top >= b.bottom - .5 && top < innerHeight : null, sheet: !!document.querySelector('.lp-wrap:not([hidden])')};
}, named);
/* a finger on the text, drawn `by` down the screen (up where it is less than 0) */
const finger = async (t, by) => {
  const from = by > 0 ? 150 : 330, touch = (type, y) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints: y === null ? [] : [{x: 420, y}]});
  await touch('touchStart', from);
  for (let k = 1; k <= 20; k++) { await touch('touchMove', from + by * k / 20); await t.move(16); }
  await touch('touchEnd', null); await t.move(1500);
  return look(t);
};
for (const [where, app] of [['the app', 'app/'], ['a browser', '']]) for (const dark of [false, true]) {
  const o = {...REF, dark, mobile: !app, storage: {parseh_theme: dark ? 'dark' : 'light'}}, how = `${where}, ${dark ? 'dark' : 'light'}`;
  page(`opening sideways: a book, ${how}`, {...o, scene: `vocab/${app}book`}, async t => {
    const book = await t.see(() => location.pathname), at = await t.see(async () => {
      await needChapters(2);
      const w = [...document.querySelectorAll('section.chapter[data-ch="2"] .p1 .w[data-c]')].at(-1), r = await ParsehLater.add(ParsehLater.record(ParsehLaterReader.record(w)));
      await ParsehLater.sync();
      return {word: `.p1 .w[data-c="${w.dataset.c}"]`, later: ParsehLater.href(r).split('#')[1], par: [...document.querySelectorAll('#toclist a.toce')].at(-1).getAttribute('href').slice(1), last: document.querySelectorAll('.sub[data-s]').length - 1, pos: MINE('pos')};
    });
    let s;
    for (const [what, hash, pos, named] of [['at its top', '', null], ['on a paragraph\'s link', '#' + at.par, null, '#' + at.par], ['on a link of the review list', '#' + at.later, null, at.word], ['at the place it was left', '', at.last]]) for (const time of ['once', 'twice']) {
      await t.see(([k, v]) => { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, JSON.stringify({i: v})); }, [at.pos, pos]);
      await t.open('/studio/'); await t.open(book + hash); await t.move(1500); s = await look(t, named);
      t.eq([what === 'at its top' ? s.y < 2 : s.y > 400, s.seen], [true, hash ? true : null], `${what}, ${time}: the page is there` + (hash ? ', and what the link names is in view under the bar' : ''));
      t.eq([s.bar, s.gear || s.sheet], [true, true], `${what}, ${time}: the bar is there, its gear under a finger`);
    }
    const up = await finger(t, 180), down = await finger(t, -160), back = await finger(t, 120);
    t.eq([up.y < s.y, up.bar], [true, true], 'a finger going up leaves it');
    if (app) t.eq([down.y > up.y, down.bar], [true, false], 'one reading down puts it away');
    t.eq([back.bar, back.gear], [true, true], 'and up again brings it back');
  });
  page(`opening sideways: a video, ${how}`, {...o, scene: `vocab/${app}video`}, async t => { await t.move(1500); const s = await look(t); t.eq([s.bar, s.gear], [true, true], 'the bar is there'); });
}
