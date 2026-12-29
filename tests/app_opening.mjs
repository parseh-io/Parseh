// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK OPENED ON A PHONE HELD SIDEWAYS KEEPS ITS BAR (a0.8.8).  There the bar goes away while a person reads down and
   comes back on the way up (docs/app-ui.md, lib/devkit.js); but a page that goes to a place by itself scrolls down too,
   and the book opened with no bar: no way back, no gear, nothing said.  Driven in the app's own form, in light and dark:

     a) a book at its top, on a paragraph's link (#par-), on a link from /later/ (#later=), at the place it was left; a
        video on a link from /later/: the bar is there, in reach under a finger, and the page is at its place;
     b) a finger that then reads down puts the bar away, and one that goes back up brings it back;
     c) the same page in the phone's layout of a browser: its header is there.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_opening.mjs */
import { assert, check, done, eq, failed, sleep, still } from './lib/check.mjs';
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';

Deno.chdir(ROOT);
const TMP = await Deno.makeTempDir({prefix: 'parseh-app-opening-'});
const o = await new Deno.Command(PY, {args: ['tests/vocab_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!o.success) throw Error(new TextDecoder().decode(o.stderr));
const MADE = JSON.parse(new TextDecoder().decode(o.stdout).trim().split('\n').pop());
const errors = [];

async function drive(where, theme) {
  const dev = await startDevice({tree: 'copy:' + TMP, partner: false, form: 'phone-sideways'});
  try {
    let p = dev.page;
    await dev.open(MADE.multi_fa);
    const book = p.url().split('#')[0], video = new URL(`/youtube/v/${MADE.fa_macro}/`, book).href;
    if (where === 'a browser') {
      const ctx = await dev.browser.newContext({viewport: {width: 844, height: 390}, isMobile: true, hasTouch: true, storageState: await dev.page.context().storageState()});
      p = await ctx.newPage();
      await p.goto(book);
      await p.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
      await p.goto(book);
    }
    p.on('pageerror', e => errors.push(`${where} ${theme}: ${e.message}`));
    await p.evaluate(t => localStorage.setItem('parseh_theme', t), theme);
    await p.waitForFunction(() => window.ParsehLaterReader && ParsehLaterReader.panel);
    const at = await p.evaluate(async () => {
      await needChapters(2);
      const w = [...document.querySelectorAll('section.chapter[data-ch="2"] .p1 .w[data-c]')].at(-1);
      const r = await ParsehLater.add(ParsehLater.record(ParsehLaterReader.record(w)));
      await ParsehLater.sync();
      return {later: ParsehLater.href(r).split('#')[1], par: [...document.querySelectorAll('#toclist a.toce')].at(-1).getAttribute('href').slice(1),
              last: document.querySelectorAll('.sub[data-s]').length - 1, pos: MINE('pos')};
    });
    const look = () => p.evaluate(() => {
      const h = document.querySelector('header'), b = h.getBoundingClientRect(), g = document.querySelector('[data-parseh-gear]').getBoundingClientRect();
      const t = document.elementFromPoint(g.x + g.width / 2, g.y + g.height / 2);
      return {y: Math.round(scrollY), bar: b.top > -1 && b.height > 0 && getComputedStyle(h).display !== 'none', gear: !!t && !!t.closest('[data-parseh-gear]'),
              // what the link names, or the place's own block: under the bar, not behind it
              under: Math.round(b.bottom), at: (e => e ? Math.round(e.getBoundingClientRect().top) : null)(document.querySelector('.later-flash') || (location.hash.startsWith('#par') && document.getElementById(location.hash.slice(1)))),
              sheet: !!document.querySelector('.lp-wrap:not([hidden])')};
    });
    const open = async (url, pos) => {
      await p.evaluate(([k, v]) => v === null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify({i: v})), [at.pos, pos]);
      await p.goto('about:blank');
      await p.goto(url);
      await p.waitForFunction(() => window.ParsehLaterReader ? ParsehLaterReader.panel : window.ParsehPlayer);
      return JSON.parse(await still(async () => JSON.stringify(await look()), 'the page at rest', {quiet: 1500, ms: 20000}));
    };
    for (const [what, url, pos, deep] of [['at its top', book, null, false], ['on a paragraph\'s link', book + '#' + at.par, null, true],
      ['on a link from /later/', book + '#' + at.later, null, true], ['at the place it was left', book, at.last, true]]) {
      for (let k = 1; k <= 2; k++) {
        const s = await open(url, pos);
        const L = `${where}, ${theme}, a book ${what}, opening ${k}`;
        assert(deep ? s.y > 400 : s.y < 2, `${L}: the page is at its place (${s.y})`);
        if (/paragraph|later/.test(what)) assert(s.at !== null && s.at >= s.under && s.at < 390, `${L}: what the link names is in view under the bar, not behind it (${s.at}, the bar to ${s.under})`);
        // the list of a /later/ link is a sheet over the page: the bar is under it
        check(s.bar && (s.gear || s.sheet), `${L}: the bar is there, its gear under a finger (${JSON.stringify(s)})`);
      }
    }
    // b) the person reads down, and goes back up
    const cdp = await p.context().newCDPSession(p);
    const swipe = async by => {              // by > 0: the finger goes down the screen, the page up
      const from = by > 0 ? 150 : 330, touch = (type, y) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints: y === null ? [] : [{x: 420, y}]});
      await touch('touchStart', from);
      for (let k = 1; k <= 20; k++) { await touch('touchMove', from + by * k / 20); await sleep(16); }
      await touch('touchEnd', null);
      return JSON.parse(await still(async () => JSON.stringify(await look()), 'the page at rest', {quiet: 600, ms: 10000}));
    };
    const start = await look(), up = await swipe(180);
    assert(up.y < start.y && up.bar, `${where}, ${theme}: a finger going up leaves the bar (from ${start.y}: ${JSON.stringify(up)})`);
    const down = await swipe(-160);
    if (where !== 'a browser') eq([down.y > up.y, down.bar], [true, false], `${where}, ${theme}: a finger reading down puts the bar away (${JSON.stringify(down)})`);
    const back = await swipe(120);
    assert(back.bar && back.gear, `${where}, ${theme}: and up again brings it back (${JSON.stringify(back)})`);
    // the player
    const s = await open(video, null);
    assert(s.bar && s.gear, `${where}, ${theme}, a video: the bar is there (${JSON.stringify(s)})`);
  } finally { await dev.close(); }
}
try {
  for (const where of ['the app', 'a browser']) for (const theme of ['light', 'dark']) await drive(where, theme);
  eq(errors, [], 'no page error');
} catch (e) { failed(String(e.stack || e)); }
await Deno.remove(TMP, {recursive: true}).catch(() => {});
done();
