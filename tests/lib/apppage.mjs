// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE ON THE LAUNCHER'S DEVICE, WAITED FOR (a0.8.8): what tests/app_editor.mjs, app_exercises.mjs and app_kit.mjs
   share beside the toolbox (tests/lib/check.mjs) and the launcher (tests/lib/applaunch.mjs).  Not a suite.

     await rest(page, what, {quiet})       the page at rest: nothing a gesture moves has moved for `quiet` ms
     await turned(dev, page, form)         the device turned, the kit's own measure of the form in, the page at rest
     await keyboardUp(dev, page) / keyboardDown(dev, page)
     await tapInPlace(page, selector)      a finger where the target IS, nothing scrolled to it first
     const clock = await draftClock(page, ms)   whether a draft set out within `ms` of the last key: clock.inTime(text)

   THE PAGE AT REST IS COUNTED IN THE PAGE.  A calm read from this side can pass while the page's own thread is held
   up: its timers have not run, so nothing has moved.  Here every look is a turn of the page's own loop (a timer and a
   frame), a look counts for at most 60 ms, and what falls due in the page before a look has run by then.  The kit's
   timers after a change (the caret kept above the row at 50, 140 and 200 ms, the panes lined up at 30, 60 and 120 ms,
   a closed sheet taken away at 220 ms) end inside the ordinary 300 ms. */
import { onPage, still, until } from './check.mjs';

async function calmInPage(quiet) {
  /* everything a gesture moves: the scrolls and the boxes of the page, its panes, its texts and its sheets; the bars,
     the ✎ and the notices; the form, the keyboard and the layout as the page has them; an animation that will end */
  function layoutOnce() {
    const h = document.documentElement;
    const box = e => { if (!e.getClientRects().length) return '-'; const r = e.getBoundingClientRect();
      return [r.left, r.top, r.width, r.height].map(Math.round).join(','); };
    const all = sel => [...document.querySelectorAll(sel)];
    const moving = document.getAnimations().filter(a => {
      if (a.playState !== 'running' || !a.effect) return false;
      const end = a.effect.getComputedTiming().endTime;
      return Number.isFinite(end) && end <= 2000;          // one without an end (a spinner) never rests
    }).length;
    return {url: location.pathname + location.search + location.hash, page: [scrollX, scrollY, innerWidth, innerHeight, h.scrollHeight].map(Math.round).join(','),
      state: ['data-form', 'data-keyboard', 'data-dk-side', 'data-ae-layout'].map(a => h.getAttribute(a))
        .concat(all('[data-dk-layout]').map(e => e.getAttribute('data-dk-layout'))).join(','),
      panes: all('[data-pane], textarea, .dk-sheet-body, .preview-scroll, #sheet, #pv3d').map(e =>
        box(e) + '/' + Math.round(e.scrollTop) + '/' + Math.round(e.scrollLeft) + '/' + e.scrollHeight).join(' '),
      sheets: all('.dk-sheet, .dk-scrim, .dk-dialog').map(e => e.className + ' ' + box(e)).join(' | '),
      bars: all('.dk-bar, .dk-keybar, .dk-actionbar, .dk-band, .dk-pickbar, .dk-pencil, #ae-pencil, .dk-notices').map(e =>
        (e.hidden ? 'hidden' : box(e))).join(' '),
      moving};
  }
  const turn = () => new Promise(go => setTimeout(() => { const late = setTimeout(go, 100);
    requestAnimationFrame(() => { clearTimeout(late); setTimeout(go, 0); }); }, 40));
  const end = performance.now() + 4000;
  let was = layoutOnce(), calm = 0, at = performance.now(), last = 'nothing yet';
  while (performance.now() < end) {
    await turn();
    const is = layoutOnce(), now = performance.now();
    const moved = Object.keys(is).filter(k => is[k] !== was[k]);
    if (is.moving) moved.push('moving');
    if (moved.length) { calm = 0; last = moved.map(k => k + ': ' + is[k]).join('; ').slice(0, 400); }
    else calm += Math.min(now - at, 60);
    at = now; was = is;
    if (calm >= quiet) return {calm: true};
  }
  return {calm: false, last};
}
export async function rest(page, what = 'the page', {quiet = 300, ms = 20000} = {}) {
  let last = '';
  await until(async () => {
    const r = await page.evaluate(calmInPage, quiet);
    last = r.last || '';
    return r.calm;
  }, what + ' at rest', {ms, show: () => 'what moved last: ' + last});
}

/** What a page shows, for a wait that never came true: where it is, what has the focus, the keyboard and the insert
    row as the kit has them, the sheets, and whether it is still loading. */
const standing = page => page.evaluate(() => {
  const a = document.activeElement, h = document.documentElement;
  return 'the page: ' + JSON.stringify({at: location.pathname, loading: document.readyState, focus: a ? a.tagName + '#' + a.id : null,
    has: document.hasFocus(), window: innerWidth + 'x' + innerHeight, screen: screen.width + 'x' + screen.height,
    form: h.getAttribute('data-form'), keyboard: h.getAttribute('data-keyboard'),
    rows: [...document.querySelectorAll('.dk-keybar')].map(x => !x.hidden), sheets: [...document.querySelectorAll('.dk-sheet')].map(x => x.className)});
});
/** A state of the page, waited for: throws, naming it and saying how the page stands, when it never comes. */
export const waitFor = (page, pred, arg, ms, what) =>
  onPage(page, pred, arg, (what || String(pred).replace(/\s+/g, ' ').slice(0, 160)) + ' (on ' + page.url() + ')',
         {ms, show: () => standing(page)});

// the form the kit measures for each of the launcher's (lib/devkit.js formOf: short under 500 px high, then by width)
export const KIT_FORM = {'phone': 'narrow', 'phone-sideways': 'short', 'split': 'medium', 'tablet': 'medium', 'tablet-sideways': 'wide'};
export async function turned(dev, page, form) {
  await dev.turn(form);
  if (!page.url().startsWith(dev.base)) return;          // no page of the device's yet: nothing to measure
  await waitFor(page, k => document.documentElement.getAttribute('data-form') === k, KIT_FORM[form], 10000, 'the kit measuring the form ' + form);
  await rest(page, 'the page turned to ' + form);
}

/** The keyboard up: the kit has seen it, and (row) an insert row stands over it. */
export async function keyboardUp(dev, page, {row = false} = {}) {
  await dev.keyboard(true);
  await waitFor(page, row => document.documentElement.getAttribute('data-keyboard') === 'up' &&
    (!row || [...document.querySelectorAll('.dk-keybar')].some(x => !x.hidden)), row, 10000,
    'the keyboard seen' + (row ? ' and the insert row shown' : ''));
  await rest(page, 'the page with the keyboard up');
}
export async function keyboardDown(dev, page) {
  await dev.keyboard(false);
  await waitFor(page, () => !document.documentElement.hasAttribute('data-keyboard'), null, 10000, 'the keyboard seen down');
  await rest(page, 'the page with the keyboard down');
}

/** A tap where the target is, the page not scrolled to it first (the toolbox's tap scrolls): the ✎ goes with any
    scroll of what it marks, so one half off the screen is tapped at the middle of what is seen of it. */
export async function tapInPlace(page, sel, what = 'a tap on ' + sel) {
  const at = await still(() => page.evaluate(s => {
    const e = document.querySelector(s);
    if (!e || e.hidden || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect();
    const x = (Math.max(0, r.left) + Math.min(innerWidth, r.right)) / 2, y = (Math.max(0, r.top) + Math.min(innerHeight, r.bottom)) / 2;
    const h = document.elementFromPoint(x, y);
    return {x: Math.round(x), y: Math.round(y), hit: !!h && (h === e || e.contains(h)), by: h ? h.tagName + '.' + h.className : ''};
  }, sel), sel + ' standing still', {quiet: 120, ms: 5000});
  if (!at || !at.hit) throw new Error(`FAIL: ${what}: not on the screen, or covered there (${JSON.stringify(at)})`);
  await page.touchscreen.tap(at.x, at.y);
}

/** Past the editor's own upkeep: every 3 s it says it is alive on its channel and then lines the text and the preview up
    again (markdown/app/static/editor.js, the setInterval beside paintLive).  Two of those are heard, so one whole
    line-up has run in between, and the page is then at rest.  Heard, not timed: a page held up is waited for. */
export async function pastLineUp(page) {
  const heard = await page.evaluate(() => new Promise(go => {
    const ch = new BroadcastChannel(StudioLive.CHANNEL), late = setTimeout(() => { ch.close(); go(false); }, 20000);
    let n = 0;
    ch.onmessage = e => { if (e.data && e.data.t === 'alive' && e.data.from === 'editor' && ++n === 2) { clearTimeout(late); ch.close(); go(true); } };
  }));
  if (!heard) throw new Error('FAIL: the editor was not heard twice on its channel in 20 s');
  await rest(page, "the panes after the editor's line-up");
}

/* WHETHER A DRAFT SET OUT IN TIME.  "Kept as it is typed, at most 1 s after the last key" and "sent at once on the
   hiding" are promises of the page, and a pause followed by a look at the server measures the whole computer with
   them.  Here the page's own clock measures it: every draft the page sends (a PUT to /__drafts/) is noted, and every
   key starts a timer of `ms`, which notes what had set out by then.  Timers run in the order they fall due, so a page
   held up runs the draft's before this one, and a page that never sends is found out every time.
     inTime(text)  the last key's timer has run, and a draft holding `text` had set out by then
     gone(text)    a draft holding `text` has set out by now
   It belongs to the document it was put in: put again after a reload. */
export async function draftClock(page, ms) {
  await page.evaluate(ms => {
    if (window.__draftClock) { window.__draftClock.ms = ms; return; }
    const C = window.__draftClock = {ms, sent: [], keys: 0, by: {}};
    const real = window.fetch;
    window.fetch = function (u, o) {
      if (o && o.method === 'PUT' && /\/__drafts\//.test(String((u && u.url) || u))) C.sent.push(String(o.body));
      return real.apply(window, arguments);
    };
    document.addEventListener('input', () => { const k = ++C.keys; setTimeout(() => { C.by[k] = C.sent.length; }, C.ms); }, true);
  }, ms);
  return {
    async inTime(text) {
      await onPage(page, () => { const C = window.__draftClock; return C.keys > 0 && C.by[C.keys] !== undefined; }, null,
                   `the ${ms} ms after the last key`);
      return page.evaluate(t => { const C = window.__draftClock; return C.sent.slice(0, C.by[C.keys]).some(b => b.includes(t)); }, text);
    },
    gone: text => page.evaluate(t => window.__draftClock.sent.some(b => b.includes(t)), text),
  };
}
