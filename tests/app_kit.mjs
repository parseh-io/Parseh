// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DEVICE KIT, MEASURED (a0.7.1 lane 2C; docs/app-ui.md sections 3, 4 and "6. The kit, as built").

     deno run --allow-all tests/app_kit.mjs            (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     KIT_SHOTS=<dir> deno run --allow-all tests/app_kit.mjs   also writes the samples page in every form

   Through the launcher's harness (tests/lib/applaunch.mjs): the app mode's device, its page of samples /m/__kit/
   (tests/devkit_samples.html), headless, in the five forms, BY TOUCH -- taps, long presses and scrolls are the
   touchscreen's (CDP touch events, a touch scroll gesture), never mouse clicks.  What section 3 promises, measured:
     * the form on <html data-form> right in each form, and after every turn WITHOUT a reload; the keyboard a state
       of its own that never changes the form;
     * every tap area at least 48 x 48 px, on the page and inside each sheet; no sideways scroll; nothing of a sheet
       or a bar off the screen;
     * a sheet at the bottom on a phone upright, at the right everywhere else; a dialog centred off the phone; back
       closes the sheet first; the focus goes in; TalkBack's role and name;
     * steps one per screen with Next low on a phone, one page on a tablet; back goes back a step;
     * the select mode by a long press, its bar inside the screen, back leaves it;
     * the bar above the keyboard on the keyboard's edge, the field in view above it, the top bar folded on a phone
       sideways; a tap on the bar keeps the selection AND the focus;
     * two panes side by side on a tablet sideways only; back from the second pane on narrower forms;
     * the words at the top kept across a turn; an open sheet still open after five turns, the typed text with it;
     * the draft kept across a reload, a background + resume, and a kill of the server (dev.killBySystem);
     * progress drawn from the server after a kill;
     * Enter does nothing while an IME composes (CDP Input.imeSetComposition), in a field and in a dialog;
   then a second pass on a tablet with a MOUSE (no touch), and last the suite's own check: a deliberately broken kit
   (served through page.route) must make two of the checks above fail.  With the app mode off nothing loads the kit
   (tests/test_drafts.py: no door, no page; tests/mobile_pages.mjs stays green).

   ITS WAITS (a0.8.8): no fixed pause between gestures.  After each one the suite waits for what the gesture leads to on
   the page -- the form the kit measured (html[data-form]), the keyboard it saw and its bar, a sheet in (.dk-in) or
   gone, the select mode and the rows ticked (a hold held until the kit takes it), the step and the pane shown, the
   draft on the server, the recorder's state and clock -- and then for the page to be at rest (tests/lib/apppage.mjs,
   which counts it in the page: the kit's own timers have run by then).  The taps are the toolbox's (the target
   standing still, nothing covering it).  "At most 1 s after the last key" and "at once" are measured by the page's own
   clock (draftClock).  The pauses left are the thing tested, or a finger's own movement, and each says so.
   A broken kit's verdicts go to a set of their own (they are expected to fail): only whether it was caught counts. */
import { startDevice, FORMS } from './lib/applaunch.mjs';
import { checks, until, watch, sleep, tap as fingerTap } from './lib/check.mjs';
import { rest, waitFor as waitOn, tapInPlace, draftClock } from './lib/apppage.mjs';

const EXPECT = {'phone': 'narrow', 'phone-sideways': 'short', 'tablet': 'medium', 'tablet-sideways': 'wide', 'split': 'medium',
               // the take bar's widths (a0.8.3 item 5, applaunch.mjs `extra`): a small tablet upright, an iPad mini sideways
               'tablet-768': 'medium', 'tablet-1133': 'wide'};
// the suite's own checks; while a broken kit is served, `tally` is a set of its own that is thrown away
const SUITE = checks('');
let tally = SUITE;
// a check whose answer the caller goes on with
const holds = (ok, name, seen) => { tally.check(!!ok, name, seen); return !!ok; };

const dev = await startDevice({form: 'phone', headless: true,
                               run: (Deno.env.get('TMPDIR') || Deno.env.get('HOME') + '/.cache/parseh-tests-tmp') + '/a071-2c/kit-run'});
async function api(method, key, body) {
  const r = await fetch(dev.base + '/__drafts/' + encodeURIComponent(key), {method,
    headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key},
    body: body === undefined ? undefined : JSON.stringify(body)});
  return r.json();
}
async function clearDrafts() {
  for (const k of ['kit:draft', 'kit:steps', 'kit:steps-name', 'kit:task', 'kit:task-state']) await api('DELETE', k);
}

/* ---------------- touch ---------------- */
async function rect(p, sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom,
      left: r.left, right: r.right}; }, sel);
}
// a finger's tap on the target's middle, through the toolbox (it waits for the target to stand still, in view, and
// refuses one that something covers)
const tap = (p, sel) => fingerTap(p, sel, 'a tap on ' + sel);
// the select mode and the rows ticked: what a hold changes
const rowsState = p => p.evaluate(() => {
  const l = document.querySelector('#decks');
  return l.className + '|' + [...l.querySelectorAll('li')].map(x => x.classList.contains('dk-chosen') ? 1 : 0).join('');
});
// a hold: the finger down until the kit has taken it (500 ms without moving: the select mode, or the rows ticked),
// then up.  A hold the kit does not take (a broken kit) is let go after 5 s, and the check after it is the red.
async function longPress(p, sel) {
  const r = await rect(p, sel);
  const x = r.x + r.w / 2, y = r.y + r.h / 2;
  const w = await watch(() => rowsState(p), 'the rows ticked by the hold on ' + sel);
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
  try { await w.changed({ms: 5000}); } catch (_) { /* not taken: said by the check that follows */ }
  finally { await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); }
  await rest(p, 'the rows after the hold');
}
/* A STATE OF THE PAGE, WAITED FOR.  waitFor: the toolbox's onPage, which throws naming the state when it never
   comes (what the suite needs before it can go on); seen: the same where the CHECK that follows is the verdict -- its
   timeout answers false, and that check is the red saying what the page showed; seenHere: the same for a state read
   from here (the server's drafts). */
const waitFor = (p, fn, arg = null, ms = 15000, what = '') =>
  waitOn(p, fn, arg, ms, what);
async function seen(p, fn, arg = null, ms = 8000, what = '') {
  try { return await waitFor(p, fn, arg, ms, what); } catch (_) { return false; }
}
async function seenHere(fn, what, ms = 8000) {
  try { return await until(fn, what, {ms}); } catch (_) { return false; }
}
// what a back can close or undo on the samples page
const kitState = p => p.evaluate(() => {
  const q = s => document.querySelector(s), K = window.__kit || {};
  const call = f => { try { return f(); } catch (_) { return null; } };
  return JSON.stringify({sheets: [...document.querySelectorAll('.dk-sheet')].map(s => s.className),
    band: !!q('.dk-band'), pick: !!q('.dk-pickbar'), more: !!q('.dk-keybar-more'), rec: !!q('.dk-recorder'),
    sel: call(() => q('#decks').className), step: call(() => K.steps.index()), pane: call(() => K.panes.shown()),
    full: call(() => K.fullPanes.shown()), url: location.pathname});
}).catch(() => 'leaving');
// back, and what it closed or undid (one of the above changed), the page at rest after it; a back that changes
// nothing (a broken kit) is said by the check that follows
async function backed(p) {
  const w = await watch(() => kitState(p), 'what back closes');
  const said = await dev.back();
  try { await w.changed({ms: 5000}); } catch (_) { /* nothing closed: the check after it says so */ }
  await rest(p, 'the page after back');
  return said;
}
// the keyboard up: the kit has seen it (data-keyboard) and shows its bar where a field is focused
async function kbUp(p) {
  await dev.keyboard(true);
  await seen(p, () => document.documentElement.getAttribute('data-keyboard') === 'up', null, 8000, 'the keyboard seen');
  await rest(p, 'the page with the keyboard up');
}
async function kbDown(p) {
  await dev.keyboard(false);
  await seen(p, () => !document.documentElement.hasAttribute('data-keyboard'), null, 8000, 'the keyboard seen down');
  await rest(p, 'the page with the keyboard down');
}
// turned: the kit has measured the new form (html[data-form]) and the page stands still again
async function turned(p, form) {
  await dev.turn(form);
  await seen(p, k => document.documentElement.getAttribute('data-form') === k, EXPECT[form], 8000, 'the kit measuring the ' + form + ' form');
  await rest(p, 'the page turned to ' + form);
}
// a field tapped: the focus in it before anything is typed
async function tapField(p, sel) {
  await tap(p, sel);
  await waitFor(p, s => document.activeElement === document.querySelector(s), sel, 5000, 'the focus in ' + sel);
}
// the composition ended: the kit lets keys act again (Devkit.composing() false: its compositionend lets the Enter
// that ends it pass first)
const composed = p => waitFor(p, () => !Devkit.composing(), null, 5000, 'the composition ended for the kit');
// the samples page back after a reload or a restart: the kit made, the draft's first read answered, at rest
async function kitBack(p) {
  await waitFor(p, () => window.Devkit && window.__kit && window.__kit.draft && document.fonts.status === 'loaded', null, 30000,
                'the samples page back');
  await p.evaluate(() => window.__kit.draft.ready);
  await rest(p, 'the samples page back');
}
async function touchScroll(p, dy) {
  // a finger drawn up the screen (dy > 0 scrolls down), in small moves, as Android sends them
  const [w, h] = await p.evaluate(() => [innerWidth, innerHeight]);
  // the finger lands on the page itself, not inside a pane or a field that scrolls on its own
  const x = Math.round(w * 0.3), n = 12;
  const y0 = await p.evaluate(([x, h, down]) => {
    const ys = [];
    for (let f = 0.8; f >= 0.2; f -= 0.05) ys.push(Math.round(h * (down ? f : 1 - f)));
    for (const y of ys) { const e = document.elementFromPoint(x, y); if (e && !e.closest('[data-pane],textarea,.dk-sheet,.dk-actionbar')) return y; }
    return ys[0];
  }, [x, h, dy > 0]);
  dy = Math.max(-(h - 20), Math.min(dy, y0 - 10));
  if (dy < 0) dy = Math.max(dy, -(h - y0 - 10));
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y: y0}]});
  for (let k = 1; k <= n; k++) {
    await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x, y: Math.round(y0 - dy * k / n)}]});
    await sleep(16);   // a finger's moves, one a frame, as Android sends them
  }
  await sleep(120);   // the finger rests before it lifts, so that it drags rather than flings
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  // a fling goes on after the finger lifts: wait until the page is still, or the next tap lands on what moved there
  await rest(p, 'the page after the fling', {quiet: 200});
}
// a finger scrolls the page until the element is near the top of the screen (under the bar)
async function bring(p, sel, at = 0.22) {
  for (let k = 0; k < 12; k++) {
    const r = await rect(p, sel);
    const vh = await p.evaluate(() => innerHeight);
    const want = Math.max(70, vh * at);
    const d = r.top - want;
    if (Math.abs(d) < 30) return;
    const y0 = await p.evaluate(() => scrollY);
    await touchScroll(p, Math.max(-vh * 0.55, Math.min(vh * 0.55, d)));
    if (Math.abs((await p.evaluate(() => scrollY)) - y0) < 2) return;      // at an end
  }
}
const html = (p, a) => p.evaluate(a => document.documentElement.getAttribute(a), a);

/* ---------------- what the page is measured by ---------------- */
function smallTargets(scopeSel) {
  return `(() => {
    const scope = ${scopeSel ? `document.querySelector(${JSON.stringify(scopeSel)})` : 'document'};
    const sel = 'a[href],button,input,select,textarea,summary,[role=button],[tabindex]:not([tabindex="-1"])';
    const out = [];
    for (const el of scope.querySelectorAll(sel)) {
      const cs = getComputedStyle(el);
      if (!el.getClientRects().length || cs.visibility === 'hidden') continue;
      if (el.tagName === 'A' && el.parentElement.closest('p,li') &&
          el.parentElement.textContent.trim().length > el.textContent.trim().length + 20) continue;   // running text
      let box = el.getBoundingClientRect();
      const lab = el.closest('label.dk-select-box');
      if (lab) box = lab.getBoundingClientRect();
      if (box.width < 47.5 || box.height < 47.5)
        out.push((el.id || el.className || el.tagName) + ' ' + Math.round(box.width) + 'x' + Math.round(box.height));
    }
    return out;
  })()`;
}
const sideways = () => document.scrollingElement.scrollWidth - innerWidth;

async function openSheet(p) {
  await bring(p, '#s-sheets');
  await tap(p, '#open-sheet');
  await p.waitForSelector('.dk-sheet.dk-in', {timeout: 5000});
  await rest(p, 'the sheet opened');
}
async function sheetPlace(p) {
  return await p.evaluate(() => {
    const s = document.querySelector('.dk-sheet.dk-in');
    if (!s) return null;
    const r = s.getBoundingClientRect();
    return {left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight,
            role: s.getAttribute('role'), name: (document.getElementById(s.getAttribute('aria-labelledby')) || {}).textContent,
            focusIn: s.contains(document.activeElement)};
  });
}
function sheetRight(pl, form) {
  if (!pl) return 'no sheet';
  if (EXPECT[form] === 'narrow')
    return Math.abs(pl.bottom - pl.h) < 2 && pl.left < 1 && Math.abs(pl.right - pl.w) < 1 ? '' : 'not a bottom sheet ' + JSON.stringify(pl);
  return Math.abs(pl.right - pl.w) < 1 && pl.top < 1 && Math.abs(pl.bottom - pl.h) < 2 && pl.left > 0 &&
         pl.right - pl.left <= Math.max(480, pl.w / 2) + 1 ? '' : 'not a side sheet ' + JSON.stringify(pl);
}

/* THE KEYBOARD AND ITS BAR: a field tapped, a range selected, the keyboard up; the form unchanged, the bar on the
   keyboard's edge, the field in view above it; a tap on [ ]{tl} wraps exactly the range and the focus stays. */
async function keyboardChecks(p, form, tag = '', out = {}) {
  await bring(p, '#kb', 0.3);
  await tap(p, '#kb');
  await waitFor(p, () => document.activeElement === document.querySelector('#kb'), null, 5000, 'the focus in the field tapped');
  const range = await p.evaluate(() => { const f = document.querySelector('#kb'); const i = f.value.indexOf('دوست');
    f.setSelectionRange(i, i + 4); return [i, i + 4]; });
  const formBefore = await html(p, 'data-form');
  dev.page = p; dev.form = form;
  await dev.keyboard(true);
  await seen(p, () => document.documentElement.getAttribute('data-keyboard') === 'up' && !document.querySelector('.dk-keybar').hidden,
             null, 8000, 'the keyboard seen and its bar shown');
  await rest(p, 'the bar and the field with the keyboard up');
  const m = await p.evaluate(() => {
    const bar = document.querySelector('.dk-keybar'), f = document.querySelector('#kb'), top = document.querySelector('.top');
    const b = bar.getBoundingClientRect(), r = f.getBoundingClientRect(), t = top.getBoundingClientRect();
    const vv = visualViewport;
    return {hidden: bar.hidden, barTop: b.top, barBottom: b.bottom, edge: vv.offsetTop + vv.height, fTop: r.top,
            fBottom: r.bottom, topH: t.height, topBottom: t.bottom, kb: document.documentElement.getAttribute('data-keyboard'),
            form: document.documentElement.getAttribute('data-form'), h: innerHeight};
  });
  out.formOk = holds(m.form === formBefore && m.kb === 'up', `${tag}${form}: the keyboard up leaves the form ${formBefore}`, m);
  tally.check(!m.hidden && Math.abs(m.barBottom - m.edge) < 2, `${tag}${form}: the bar rides on the keyboard's edge`, m);
  tally.check(m.fTop < m.barTop - 16 && m.fBottom > 16 && m.fTop > -m.h, `${tag}${form}: the field is in view above the bar`, m);
  if (EXPECT[form] === 'short') tally.check(m.topH === 0, `${tag}${form}: the top bar folded with the keyboard up`, m);
  await tap(p, '.dk-keybar button:nth-of-type(2)');           // [ ]{tl}
  await seen(p, () => document.querySelector('#kb').value.includes('[دوست]{tl}'), null, 5000, 'the selection wrapped');
  await rest(p, 'the field after the wrap');
  const after = await p.evaluate(() => { const f = document.querySelector('#kb');
    return {v: f.value, focus: document.activeElement === f}; });
  const want = '[دوست]{tl}';
  tally.check(after.v.slice(range[0], range[0] + want.length) === want && after.focus, `${tag}${form}: a tap on the bar wraps exactly the selection and keeps the focus`, after);
  await kbDown(p);
  tally.check(!(await html(p, 'data-keyboard')), `${tag}${form}: the keyboard down is a state gone`);
  await p.evaluate(() => document.activeElement.blur());
}

// the samples page opened: its kit and samples made, the fonts in, the draft's first read answered, at rest
async function openKit(p) {
  await p.goto(dev.base + '/m/__kit/', {timeout: 60000});
  await kitBack(p);
}

/* ======================= every form, a fresh page each, by touch ======================= */
async function perForm(form) {
  console.log('\n' + FORMS[form].label + ' (' + FORMS[form].w + 'x' + FORMS[form].h + ')');
  await clearDrafts();
  const p = await dev.newPage(form);
  dev.page = p; dev.form = form;
  try {
    await openKit(p);
    tally.check((await html(p, 'data-form')) === EXPECT[form], `${form}: data-form is ${EXPECT[form]}`, await html(p, 'data-form'));
    const small = await p.evaluate(smallTargets());
    tally.check(small.length === 0, `${form}: every tap area at least 48 px`, small.join(', '));
    tally.check((await p.evaluate(sideways)) <= 0, `${form}: no sideways scroll`);

    // a sheet
    await openSheet(p);
    const pl = await sheetPlace(p);
    tally.check(sheetRight(pl, form) === '', `${form}: the sheet is ${EXPECT[form] === 'narrow' ? 'at the bottom' : 'at the right'}`, sheetRight(pl, form));
    tally.check(pl && pl.role === 'dialog' && pl.name && pl.focusIn, `${form}: the sheet is a named dialog with the focus in it`, pl);
    const inSheet = await p.evaluate(smallTargets('.dk-sheet.dk-in'));
    tally.check(inSheet.length === 0, `${form}: every tap area in the sheet at least 48 px (its × too)`, inSheet.join(', '));
    await p.evaluate(() => { window.__still = 'the same page'; });
    const urlBefore = p.url();
    await backed(p);
    tally.check(!(await p.$('.dk-sheet')) && p.url() === urlBefore && (await p.evaluate(() => window.__still)) === 'the same page', `${form}: back closes the sheet first, and only it`);

    // a dialog
    await tap(p, '#ask-name');
    await p.waitForSelector('.dk-sheet.dk-dialog.dk-in');
    await rest(p, 'the dialog opened');
    const dl = await sheetPlace(p);
    const centred = Math.abs((dl.left + dl.right) / 2 - dl.w / 2) < 2 && Math.abs((dl.top + dl.bottom) / 2 - dl.h / 2) < 2;
    tally.check(EXPECT[form] === 'narrow' ? Math.abs(dl.bottom - dl.h) < 2 : centred, `${form}: the dialog is ${EXPECT[form] === 'narrow' ? 'a bottom sheet' : 'centred'}`, dl);
    await backed(p);
    tally.check(!(await p.$('.dk-sheet')), `${form}: back cancels the dialog`);

    // select
    await bring(p, '#decks');
    await longPress(p, '#decks li:nth-child(2)');
    let s = await p.evaluate(() => ({on: document.querySelector('#decks').classList.contains('dk-selecting'),
      n: document.querySelectorAll('#decks .dk-chosen').length, bar: document.querySelector('.dk-actionbar').getBoundingClientRect().toJSON(),
      text: document.querySelector('.dk-actionbar .dk-count').textContent, w: innerWidth, h: innerHeight}));
    tally.check(s.on && s.n === 1, `${form}: a long press enters the select mode with that item`, s);
    tally.check(s.bar.left >= -0.5 && s.bar.right <= s.w + 0.5 && s.bar.top >= -0.5 &&
          s.bar.bottom <= s.h + 0.5 && s.bar.height > 0, `${form}: the action bar is inside the screen`, s.bar);
    if (EXPECT[form] === 'short') tally.check(Math.abs(s.bar.right - s.w) < 1 && s.bar.top < 1, `${form}: the action bar is a rail at the right`, s.bar);
    else tally.check(s.bar.bottom > s.h * 0.85, `${form}: the action bar is low`, s.bar);
    await tap(p, '#decks li:nth-child(4)');
    await seen(p, () => document.querySelectorAll('#decks .dk-chosen').length === 2, null, 5000, 'the second item ticked');
    await rest(p, 'the select bar after the tap');
    s = await p.evaluate(() => document.querySelector('.dk-actionbar .dk-count').textContent);
    tally.check(s === '2 selected', `${form}: a tap adds an item (${s})`, s);
    const barSmall = await p.evaluate(smallTargets('.dk-actionbar'));
    tally.check(barSmall.length === 0, `${form}: the action bar's targets at least 48 px`, barSmall.join(', '));
    // review mend T3: on medium and wide the centred bar is as wide as its one row (it shrank to half the window)
    if (EXPECT[form] === 'medium' || EXPECT[form] === 'wide') {
      const row = await p.evaluate(() => { const b = document.querySelector('.dk-actionbar');
        const kids = [...b.children].filter(c => !c.hidden && c.getClientRects().length);
        // one row: every child's middle within 20 px of the first's (the count's line is shorter than a button)
        const mid = c => { const r = c.getBoundingClientRect(); return r.top + r.height / 2; };
        return {rows: kids.every(c => Math.abs(mid(c) - mid(kids[0])) < 20) ? 1 : 2, kids: kids.map(c => Math.round(mid(c))),
                w: Math.round(b.getBoundingClientRect().width), W: innerWidth}; });
      tally.check(row.rows === 1, `${form}: T3 the centred action bar holds its buttons in one row`, row);
    }
    await backed(p);
    tally.check(await p.evaluate(() => !document.querySelector('#decks').classList.contains('dk-selecting')
          && document.querySelector('.dk-actionbar').hidden), `${form}: back leaves the select mode`);

    // steps
    await bring(p, '#steps', 0.1);
    const st = await p.evaluate(() => ({mode: __kit.steps.mode(),
      shown: [...document.querySelectorAll('#steps [data-step]')].filter(n => n.getClientRects().length).length}));
    const oneWanted = ['narrow', 'short'].includes(EXPECT[form]);
    tally.check(oneWanted ? st.mode === 'one' && st.shown === 1 : st.mode === 'all' && st.shown === 3, `${form}: steps ${oneWanted ? 'one per screen' : 'on one page'}`, st);
    if (oneWanted) {
      const nx = await rect(p, '#steps [data-dk=next]');
      const vw = await p.evaluate(() => [innerWidth, innerHeight]);
      if (EXPECT[form] === 'narrow') tally.check(nx.top >= vw[1] * 0.6 && nx.bottom <= vw[1] + 0.5, `${form}: Next is low (lower 40 %)`, nx);
      else tally.check(nx.left >= vw[0] * 2 / 3 && nx.bottom <= vw[1] + 0.5 && nx.top > vw[1] / 2, `${form}: Next is in the right third, low`, nx);
      await tap(p, '#steps [data-dk=next]');
      await seen(p, () => __kit.steps.index() === 1, null, 5000, 'the second step');
      await rest(p, 'the steps after Next');
      tally.check((await p.evaluate(() => __kit.steps.index())) === 1, `${form}: Next goes to step 2`);
      await backed(p);
      tally.check((await p.evaluate(() => __kit.steps.index())) === 0 && !(await p.$('.dk-sheet')), `${form}: back goes back a step`);
    }

    // two panes
    await bring(p, '#panes', 0.15);
    const pn = await p.evaluate(() => { const a = document.querySelector('[data-pane=a]').getBoundingClientRect(),
      b = document.querySelector('[data-pane=b]').getBoundingClientRect(); return {two: __kit.panes.two(), a: a.toJSON(), b: b.toJSON()}; });
    if (EXPECT[form] === 'wide') tally.check(pn.two && pn.a.width > 0 && pn.b.width > 0 && pn.a.right <= pn.b.left, `${form}: two panes side by side`, pn);
    else {
      tally.check(!pn.two && pn.a.width > 0 && pn.b.width === 0, `${form}: one pane at a time`, pn);
      await bring(p, '#chapters li:nth-child(3)', 0.45);
      const under = await p.evaluate(() => { const r = document.querySelector('#chapters li:nth-child(3)').getBoundingClientRect();
        const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return [Math.round(r.top), e && e.outerHTML.slice(0, 80), scrollY]; });
      await tap(p, '#chapters li:nth-child(3)');
      await seen(p, () => __kit.panes.shown() === 'b', null, 5000, 'the second pane shown');
      await rest(p, 'the second pane');
      const nowB = await p.evaluate(() => ({shown: __kit.panes.shown(), text: document.querySelector('#preview h3').textContent,
        li: document.querySelector('#chapters li:nth-child(3)').getBoundingClientRect().toJSON(), h: innerHeight}));
      tally.check(nowB.shown === "b" && nowB.text === "Chapter 3", `${form}: an item opens the second pane`, [under, nowB]);
      const said = await backed(p);
      tally.check((await p.evaluate(() => __kit.panes.shown())) === 'a', `${form}: back returns to the list`, said);
    }

    // the keyboard, its bar, the selection
    await keyboardChecks(p, form);
    tally.check((await p.evaluate(sideways)) <= 0, `${form}: still no sideways scroll at the end`);
    tally.check(p.errors.length === 0, `${form}: no error on the page`, p.errors.join(' | '));
  } finally {
    await p.context().close();
  }
}

/* ======================= turning, on one page, never reloaded ======================= */
async function turns() {
  console.log('\nturning one page through the five forms');
  await clearDrafts();
  const p = dev.page = await dev.newPage('phone');
  dev.form = 'phone';
  await openKit(p);
  await p.evaluate(() => { window.__mark = 'not reloaded'; });
  // the words at the top
  await bring(p, '#s-panes p.note', 0.02);
  // the first block a reader sees: under the page's bar, and not the bar's own title, which never moves (until a0.8.8
  // that title was the block looked at, here and in the kit, and the words could not be lost)
  const firstBlock = () => p.evaluate(() => {
    const stuck = n => { for (; n; n = n.parentElement) if (/fixed|sticky/.test(getComputedStyle(n).position)) return true; return false; };
    const foot = document.querySelector('header.top').getBoundingClientRect().bottom;
    for (const n of document.querySelectorAll('p,li,h1,h2,h3,h4,h5,blockquote,pre,dt,dd,tr,[data-block],[data-item]')) {
      const r = n.getBoundingClientRect(); if (r.height && r.bottom > foot + 1 && !stuck(n)) return n.textContent.replace(/\s+/g, ' ').trim().slice(0, 60); }
  });
  const words = await firstBlock();
  for (const form of ['phone-sideways', 'tablet', 'tablet-sideways', 'split', 'phone']) {
    await turned(p, form);
    const got = await firstBlock();
    tally.check((await html(p, 'data-form')) === EXPECT[form] && (await p.evaluate(() => window.__mark)) === 'not reloaded' && !!words && got === words, `turned to ${form}: data-form ${EXPECT[form]}, not reloaded, the same words at the top`, `${await html(p, 'data-form')} / ${got} vs ${words}`);
  }
  // the same by the kit alone: Chromium keeps a place of its own across a turn (its scroll anchoring; Safari has none)
  await p.addStyleTag({content: 'html, body, body * { overflow-anchor: none !important }'});
  await bring(p, '#s-panes p.note', 0.02);
  const at = await firstBlock();
  for (const form of ['phone-sideways', 'tablet', 'tablet-sideways', 'split', 'phone']) {
    await turned(p, form);
    const got = await firstBlock();
    tally.check(!!at && got === at, `turned to ${form}: the same words at the top by the kit alone, the browser's own keeping off`, `${got} vs ${at}`);
  }
  // an open sheet with typed text in it, through every turn
  await openSheet(p);
  await tapField(p, '#sheet-field');
  await p.keyboard.type('یادداشت note');
  for (const form of ['phone-sideways', 'tablet', 'tablet-sideways', 'split', 'phone']) {
    await turned(p, form);
    const pl = await sheetPlace(p);
    const v = await p.evaluate(() => { const f = document.querySelector('#sheet-field'); return f && f.value; });
    tally.check(sheetRight(pl, form) === '' && v === 'یادداشت note', `turned to ${form}: the sheet still open, ${EXPECT[form] === 'narrow' ? 'at the bottom' : 'at the right'}, the text in it`, sheetRight(pl, form) + ' ' + v);
  }
  tally.check(p.errors.length === 0, 'turning: no error on the page', p.errors.join(' | '));
  await p.context().close();
}

/* ======================= drafts, progress and IME, in every form ======================= */
async function lasting(form) {
  console.log('\ndrafts and long work, ' + FORMS[form].label);
  const T = form + ': ';
  await clearDrafts();
  const p = dev.page = await dev.newPage(form);
  dev.form = form;
  await openKit(p);
  await bring(p, '#draft', 0.3);
  await tapField(p, '#draft');
  const typing = await draftClock(p, 1300);
  await p.keyboard.type('سلام دنیا');
  // at most 1 s after the last key: set out within 1.3 s of it by the page's own clock, then on the server
  const inTime = await typing.inTime('سلام دنیا');
  if (inTime) await seenHere(async () => ((await api('GET', 'kit:draft')).draft || {value: {}}).value.text === 'سلام دنیا', 'the draft on the server');
  const kept = await api('GET', 'kit:draft');
  tally.check(inTime && kept.draft && kept.draft.value.text === 'سلام دنیا', T + 'a draft is on the server a moment after typing', {inTime, kept});
  await p.reload();
  await kitBack(p);
  await seen(p, () => document.querySelector('#draft').value === 'سلام دنیا', null, 8000, 'the draft back in its field');
  tally.check((await p.evaluate(() => document.querySelector('#draft').value)) === 'سلام دنیا', T + 'the draft is back after a reload');
  // typed, and at once to the background, and the system kills the server
  await bring(p, '#draft', 0.3);
  await tapField(p, '#draft');
  await p.evaluate(() => { const f = document.querySelector('#draft'); f.setSelectionRange(f.value.length, f.value.length); });
  const hiding = await draftClock(p, 1300);
  await p.keyboard.type(' و بیشتر');
  await dev.background();
  // "at once": already on its way when the hiding answers, not at the 600 ms after the last key; then it arrives
  const atOnce = await hiding.gone('سلام دنیا و بیشتر');
  if (atOnce) await seenHere(async () => ((await api('GET', 'kit:draft')).draft || {value: {}}).value.text === 'سلام دنیا و بیشتر', 'the draft sent on going to the background, arrived');
  const flushed = await api('GET', 'kit:draft');
  tally.check(atOnce && flushed.draft && flushed.draft.value.text === 'سلام دنیا و بیشتر', T + 'going to the background saves at once', {atOnce, flushed});
  // the steps reached, and the long task started
  await bring(p, '#steps', 0.1);
  await dev.resume();
  const stepsSaid = await watch(() => p.evaluate(() => __kit.steps.index() + '|' + document.querySelector('#log').textContent), 'the steps after Next');
  await tap(p, '#steps [data-dk=next]');
  try { await stepsSaid.changed({ms: 5000}); } catch (_) { /* Next did nothing: the step's check says so */ }
  await rest(p, 'the steps after Next');
  // one step a screen (phone): Next reached the second; one page (tablet): Next ends the asking part (and the steps
  // start again at the first, their draft cleared)
  const stepWas = await p.evaluate(() => __kit.steps.index());
  await seenHere(async () => { const d = (await api('GET', 'kit:steps')).draft; return stepWas === 0 ? !d || d.value.step === 0 : d && d.value.step === stepWas; },
                 'the step reached kept on the server', 8000);
  await bring(p, '#task-start', 0.4);
  await tap(p, '#task-start');
  await seen(p, () => document.querySelector('#task progress') && document.querySelector('#task progress').value > 0, null, 10000, 'the task\'s progress drawn');
  const v1 = await p.evaluate(() => document.querySelector('#task progress').value);
  tally.check(v1 > 0, T + 'the long task shows progress', v1);
  await dev.background();
  await dev.killBySystem();
  await kitBack(p);
  await seen(p, ([text, step, v]) => document.querySelector('#draft').value === text && __kit.steps.index() === step &&
             !document.querySelector('#task').hidden && document.querySelector('#task progress').value > v &&
             /of 40 s/.test(document.querySelector('#task .dk-progress-line').textContent),
             ['سلام دنیا و بیشتر', stepWas, v1], 15000, 'the draft, the step and the progress back after the kill');
  const back = await p.evaluate(() => ({text: document.querySelector('#draft').value, step: __kit.steps.index(),
    task: !document.querySelector('#task').hidden, v: document.querySelector('#task progress').value,
    line: document.querySelector('#task .dk-progress-line').textContent}));
  tally.check(back.text === 'سلام دنیا و بیشتر', T + 'after a kill: the draft is back', back);
  tally.check(back.step === stepWas && (EXPECT[form] === 'narrow' || EXPECT[form] === 'short' ? stepWas === 1 : true), T + 'after a kill: the step reached is back', JSON.stringify(back) + ' before ' + stepWas);
  tally.check(back.task && back.v > v1 && /of 40 s/.test(back.line), T + 'after a kill: the progress is drawn from the server and goes on', JSON.stringify(back) + ' before ' + v1);
  // a resume re-reads what changed meanwhile
  await api('PUT', 'kit:draft', {value: {text: 'changed on the server meanwhile'}});
  await dev.background();
  await dev.resume();
  await seen(p, () => document.querySelector('#draft').value === 'changed on the server meanwhile', null, 8000, 'the server\'s copy in the field');
  tally.check((await p.evaluate(() => document.querySelector('#draft').value)) === 'changed on the server meanwhile', T + 'a resume brings back what the server holds');

  console.log('\nIME composition, ' + FORMS[form].label);
  await bring(p, '#ime', 0.3);
  await tapField(p, '#ime');
  await p.cdp.send('Input.imeSetComposition', {text: 'にほ', selectionStart: 2, selectionEnd: 2});
  await p.keyboard.press('Enter');
  // the page's handler says what it did with the Enter: held back, or acted on
  await seen(p, () => /held back|acted/.test(document.querySelector('#log').textContent), null, 5000, 'the Enter answered');
  const midLog = await p.evaluate(() => document.querySelector('#log').textContent);
  tally.check(!/acted/.test(midLog), T + 'Enter mid-composition does nothing', midLog);
  await p.cdp.send('Input.insertText', {text: '日本'});
  await composed(p);
  await p.keyboard.press('Enter');
  await seen(p, () => /acted/.test(document.querySelector('#log').textContent), null, 5000, 'the Enter acted on');
  const endLog = await p.evaluate(() => document.querySelector('#log').textContent);
  tally.check(/Enter acted on: .*日本/.test(endLog), T + 'Enter after the composition acts', endLog);
  await p.evaluate(() => document.activeElement.blur());
  await bring(p, '#s-sheets');
  await tap(p, '#ask-name');
  await p.waitForSelector('.dk-sheet.dk-dialog.dk-in');
  await rest(p, 'the dialog opened');
  await p.cdp.send('Input.imeSetComposition', {text: 'かな', selectionStart: 2, selectionEnd: 2});
  await p.keyboard.press('Enter');
  await rest(p, 'the dialog after the Enter');
  tally.check(!!(await p.$('.dk-sheet.dk-dialog.dk-in')), T + 'a dialog is not confirmed by Enter mid-composition');
  await p.cdp.send('Input.insertText', {text: '仮名'});
  await composed(p);
  await p.keyboard.press('Enter');
  await seen(p, () => !document.querySelector('.dk-sheet') && /仮名/.test(document.querySelector('#log').textContent), null, 5000,
             'the dialog confirmed and gone');
  const dlog = await p.evaluate(() => document.querySelector('#log').textContent);
  tally.check(!(await p.$('.dk-sheet')) && /仮名/.test(dlog), T + 'Enter after it confirms the dialog', dlog);
  tally.check(p.errors.length === 0, T + 'lasting: no error on the page', p.errors.join(' | '));
  await p.context().close();
}

/* ======================= the bridge's keyboard and insets (2B -> 2C) =======================
   A WebView that neither resizes for the on-screen keyboard nor gives env() its insets: the app says both through
   ParsehPage.setKeyboard(px) / setInsets({…}).  The window does NOT shrink here; the kit must still put the keyboard
   bar and a sheet above the keyboard, and keep its sheets and bars inside the insets. */
const BRIDGE_INSETS = {upright: {top: 32, bottom: 24, left: 0, right: 0}, sideways: {top: 0, bottom: 24, left: 32, right: 0}};
function outOfInsets(scopeSel, ins, kbH) {
  return `(() => {
    const ins = ${JSON.stringify(ins)}, kb = ${kbH || 0};
    const W = innerWidth, H = innerHeight - kb;
    const out = [];
    for (const box of document.querySelectorAll(${JSON.stringify(scopeSel)})) {
      if (!box.getClientRects().length) continue;
      for (const c of box.querySelectorAll('button,a[href],input,textarea,select,[role=button],h2')) {
        if (!c.getClientRects().length || getComputedStyle(c).visibility === 'hidden') continue;
        // a control a sheet's body scrolls out of sight is not drawn there: what is SEEN of it counts
        const sc = c.closest('.dk-sheet-body,.dk-keybar-row');
        let r = c.getBoundingClientRect();
        if (sc) { const b = sc.getBoundingClientRect(); if (r.bottom <= b.top + 1 || r.top >= b.bottom - 1 || r.right <= b.left + 1 || r.left >= b.right - 1) continue; }
        const bad = r.top < ins.top - 0.5 || r.left < ins.left - 0.5 || r.right > W - ins.right + 0.5 ||
                    r.bottom > H - (kb ? 0 : ins.bottom) + 0.5;
        if (bad) out.push((c.id || c.textContent.trim().slice(0, 16) || c.tagName) + ' ' +
                          [r.left, r.top, r.right, r.bottom].map(Math.round).join(','));
      }
    }
    return out;
  })()`;
}
async function bridgeHooks(form) {
  console.log('\nthe bridge\'s keyboard and insets, ' + FORMS[form].label);
  await clearDrafts();
  const p = dev.page = await dev.newPage(form);
  dev.form = form;
  const T = 'bridge ' + form + ': ';
  try {
    await openKit(p);
    const ins = BRIDGE_INSETS[FORMS[form].w > FORMS[form].h ? 'sideways' : 'upright'];
    const kbH = Math.round(FORMS[form].h * FORMS[form].kb);
    await p.evaluate(i => ParsehPage.setInsets(i), ins);
    // a sheet, the keyboard down: inside the insets
    await openSheet(p);
    let out = await p.evaluate(outOfInsets('.dk-sheet.dk-in', ins, 0));
    tally.check(out.length === 0, T + 'a sheet\'s controls lie inside the insets the bridge gave', out.join(' | '));
    // its field tapped, and the app says the keyboard is up (the window not resized, visualViewport not shrunk)
    await tapField(p, '#sheet-field');
    await p.evaluate(h => ParsehPage.setKeyboard(h), kbH);
    await seen(p, () => document.documentElement.getAttribute('data-keyboard') === 'up', null, 5000, 'the bridge\'s keyboard taken');
    await rest(p, 'the sheet with the bridge\'s keyboard up');
    let m = await p.evaluate(() => {
      const s = document.querySelector('.dk-sheet.dk-in').getBoundingClientRect(), f = document.querySelector('#sheet-field').getBoundingClientRect();
      return {h: innerHeight, vv: visualViewport.height, kbAttr: document.documentElement.getAttribute('data-keyboard'),
              form: document.documentElement.getAttribute('data-form'), kb: Devkit.keyboard(), sBottom: s.bottom, sTop: s.top,
              fTop: f.top, fBottom: f.bottom};
    });
    tally.check(m.h === FORMS[form].h && Math.abs(m.vv - m.h) < 2, T + 'the window did not shrink (the case the bridge is for)', m);
    tally.check(m.kbAttr === 'up' && m.kb === kbH && m.form === EXPECT[form], T + 'the kit takes the bridge\'s keyboard: data-keyboard up, its height, the form kept', m);
    tally.check(m.sBottom <= m.h - kbH + 1, T + 'the sheet ends above the keyboard', m);
    tally.check(m.fBottom <= m.h - kbH + 1 && m.fTop >= Math.max(0, m.sTop) - 1, T + 'the sheet\'s field is in view above the keyboard', m);
    out = await p.evaluate(outOfInsets('.dk-sheet.dk-in', ins, kbH));
    tally.check(out.length === 0, T + 'with the keyboard up, what the sheet shows is inside the insets and above the keyboard', out.join(' | '));
    await p.evaluate(() => ParsehPage.setKeyboard(0));
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await seen(p, () => !document.documentElement.hasAttribute('data-keyboard'), null, 5000, 'the bridge\'s keyboard down');
    await rest(p, 'the sheet with the keyboard down');
    await backed(p);
    // the bar above the keyboard
    await bring(p, '#kb', 0.3);
    await tapField(p, '#kb');
    await p.evaluate(h => ParsehPage.setKeyboard(h), kbH);
    await seen(p, () => document.documentElement.getAttribute('data-keyboard') === 'up' && !document.querySelector('.dk-keybar').hidden,
               null, 5000, 'the bridge\'s keyboard taken, the bar shown');
    await rest(p, 'the bar on the bridge\'s keyboard');
    m = await p.evaluate(() => {
      const b = document.querySelector('.dk-keybar'), r = b.getBoundingClientRect(), f = document.querySelector('#kb').getBoundingClientRect();
      return {hidden: b.hidden, top: r.top, bottom: r.bottom, h: innerHeight, fTop: f.top, fBottom: f.bottom};
    });
    tally.check(!m.hidden && Math.abs(m.bottom - (m.h - kbH)) < 2, T + 'the keyboard bar rides on the keyboard the bridge says', m);
    tally.check(m.fTop < m.top - 16 && m.fBottom > 0, T + 'the field is in view above the bar', m);
    out = await p.evaluate(outOfInsets('.dk-keybar', ins, kbH));
    tally.check(out.length === 0, T + 'the bar\'s buttons inside the left and right insets', out.join(' | '));
    // a hardware keyboard: the on-screen one down, the field still focused: the bar above the gesture bar
    await p.evaluate(() => ParsehPage.setKeyboard(0));
    await seen(p, () => !document.documentElement.hasAttribute('data-keyboard'), null, 5000, 'the bridge\'s keyboard down');
    await rest(p, 'the bar with the keyboard down');
    out = await p.evaluate(outOfInsets('.dk-keybar:not([hidden])', ins, 0));
    const down = await html(p, 'data-keyboard');
    tally.check(!down && out.length === 0, T + 'the keyboard down: the state gone, the bar\'s buttons above the gesture bar', (down || '') + ' ' + out.join(' | '));
    await p.evaluate(() => document.activeElement.blur());
    tally.check(p.errors.length === 0, T + 'no error on the page', p.errors.join(' | '));
  } finally { await p.context().close(); }
}

/* ======================= a hardware keyboard's shortcuts (decision 6) =======================
   Devkit.shortcut and data-dk-shortcut, on a tablet held sideways with a hardware keyboard: a plain key acts only
   with no field focused; a Ctrl chord also from a field; nothing while an IME composes -- not even a page's own
   handler that forgot to ask; with a sheet open only the sheet's own; Ctrl+Enter is the sheet's primary action. */
async function shortcutsKit() {
  console.log('\na hardware keyboard\'s shortcuts, a tablet sideways');
  await clearDrafts();
  const p = dev.page = await dev.newPage('tablet-sideways');
  dev.form = 'tablet-sideways';
  try {
    await openKit(p);
    await p.evaluate(() => {
      window.__keys = {slash: 0, one: 0, save: 0, saveBtn: 0, pageEnter: 0, left: 0};
      Devkit.shortcut('/', () => { __keys.slash++; });
      Devkit.shortcut(['1', '2', '3', '4'], () => { __keys.one++; });
      Devkit.shortcut('ArrowLeft', () => { __keys.left++; });
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'dk-btn'; b.id = 'kit-save'; b.textContent = 'Save';
      b.setAttribute('data-dk-shortcut', 'ctrl+s');
      b.addEventListener('click', () => { __keys.saveBtn++; });
      document.querySelector('#s-keybar').appendChild(b);
      // a page's own handler that does not ask about composition (the kit's guard must stop it mid-composition)
      document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.id === 'ime') __keys.pageEnter++; });
    });
    const k = () => p.evaluate(() => Object.assign({}, __keys));
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await p.keyboard.press('/');
    await p.keyboard.press('2');
    await p.keyboard.press('ArrowLeft');
    await p.keyboard.press('Control+s');
    let got = await k();
    tally.check(got.slash === 1 && got.one === 1 && got.left === 1, 'keys: with no field focused, /, a digit and an arrow reach the shortcuts', got);
    tally.check(got.saveBtn === 1, 'keys: Ctrl+S clicks the button marked data-dk-shortcut', got);
    tally.check((await html(p, 'data-hwkb')) === '', 'keys: a hardware keyboard is marked (data-hwkb)');
    await p.focus('#ime');
    await p.evaluate(() => { document.querySelector('#ime').value = ''; });
    await p.keyboard.press('/');
    await p.keyboard.press('3');
    got = await k();
    const typed = await p.evaluate(() => document.querySelector('#ime').value);
    tally.check(got.slash === 1 && got.one === 1 && typed === '/3', 'keys: in a field a plain key types and acts on nothing', JSON.stringify(got) + ' ' + typed);
    await p.keyboard.press('Control+s');
    got = await k();
    tally.check(got.saveBtn === 2, 'keys: a Ctrl chord acts from a field (Ctrl+S saves what is being typed)', got);
    // mid-composition: nothing, not the kit's, not the page's own
    await p.cdp.send('Input.imeSetComposition', {text: 'にほ', selectionStart: 2, selectionEnd: 2});
    await p.keyboard.press('Control+s');
    await p.keyboard.press('Enter');
    // a key is handled by the time its press is answered; then the page at rest, to be sure nothing follows from it
    await rest(p, 'the page after the keys mid-composition');
    got = await k();
    tally.check(got.saveBtn === 2 && got.pageEnter === 0, 'keys: mid-composition neither Ctrl+S nor a page\'s own Enter handler fires', got);
    await p.cdp.send('Input.insertText', {text: '日本'});
    await composed(p);
    await p.keyboard.press('Enter');
    await seen(p, () => __keys.pageEnter === 1, null, 5000, 'the page\'s Enter heard');
    got = await k();
    tally.check(got.pageEnter === 1, 'keys: after the composition the page\'s Enter is heard again', got);
    await p.evaluate(() => document.activeElement.blur());
    // a sheet open: the page's shortcuts sleep; Ctrl+Enter is its primary action
    await p.click('#open-sheet');
    await p.waitForSelector('.dk-sheet.dk-in');
    await rest(p, 'the sheet opened');
    await p.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
    await p.keyboard.press('/');
    await p.keyboard.press('Control+s');
    got = await k();
    tally.check(got.slash === 1 && got.saveBtn === 2, 'keys: with a sheet open the page\'s shortcuts do not act', got);
    await p.keyboard.press('Control+Enter');
    await seen(p, () => !document.querySelector('.dk-sheet') && /sheet closed: save/.test(document.querySelector('#log').textContent), null, 5000,
               'the sheet saved and gone');
    const log = await p.evaluate(() => document.querySelector('#log').textContent);
    tally.check(!(await p.$('.dk-sheet')) && /sheet closed: save/.test(log), 'keys: Ctrl+Enter is the open sheet\'s primary action (Save)', log.slice(-120));
    tally.check(p.errors.length === 0, 'keys: no error on the page', p.errors.join(' | '));
  } finally { await p.context().close(); }
}

/* ======================= vertical text (section 3.10) =======================
   The Japanese fixture book in the reader, its Vertical level on (the passage in columns, writing-mode vertical-rl),
   and then the whole page set vertical (a studio block may be): the kit's sheet, its keyboard bar and its select bar
   stay across, where they belong, inside the screen. */
async function verticalText() {
  const ja = dev.seeded.readers && dev.seeded.readers.ja;
  if (!ja) { tally.check(false, 'vertical: the Japanese fixture book is on the shelf', dev.seeded.readers); return; }
  for (const form of ['phone', 'tablet-sideways']) {
    console.log('\nvertical text in the reader, ' + FORMS[form].label);
    const p = dev.page = await dev.newPage(form);
    dev.form = form;
    const T = 'vertical ' + form + ': ';
    try {
      await p.goto(dev.base + ja, {timeout: 60000});
      await waitFor(p, () => window.Devkit && document.querySelector('.vert') && document.fonts.status === 'loaded', null, 20000,
                    'the reader, its kit and its fonts');
      await rest(p, 'the reader opened');
      const vert = await p.evaluate(() => {
        // the Vertical level shown: the reader's passes are .p1…; .p4.vert holds the columns
        const v = [...document.querySelectorAll('.vert')];
        for (const n of v) { n.style.display = 'block'; n.hidden = false; }
        document.body.classList.add('dk-test-vertical');
        return v.length ? getComputedStyle(v[0]).writingMode : '';
      });
      tally.check(vert === 'vertical-rl', T + 'the book has its vertical passage (writing-mode vertical-rl)', vert);
      for (const whole of [false, true]) {
        // then the page's body set vertical (what a vertical studio block would be, grown to the whole page): the
        // kit's pieces hang from <body> and would inherit it -- devkit.css keeps them across.  The columns scroll
        // inside the screen, as every vertical passage of Parseh's scrolls inside its own box: a page that spills
        // sideways makes a phone's window itself larger (390 x 844 became 1560 x 3376, the form "wide"), and until
        // a0.8.8 this body did, so where the sheet and the bar landed was not asked at all
        const W = whole ? '(the body vertical) ' : '';
        if (whole) {
          await p.evaluate(() => {
            document.documentElement.style.overflow = 'hidden';
            Object.assign(document.body.style, {writingMode: 'vertical-rl', position: 'relative', boxSizing: 'border-box', margin: '0',
                                                 width: '100vw', height: '100vh', overflow: 'auto'});
          });
          await rest(p, 'the body set vertical');
        }
        await p.evaluate(() => {
          const fld = document.createElement('textarea'); fld.className = 'dk-field'; fld.id = 'vfield';
          document.body.appendChild(fld);
          if (window.__vbar) __vbar.remove();
          window.__vbar = Devkit.keybar([fld], {buttons: [{label: 'ZWNJ', text: '‌'}, {label: '「」', wrap: ['「', '」']}]});
          window.__vs = Devkit.sheet({title: '縦書き · vertical', content: '<p>日本語の文章</p><label>A note <input class="dk-field" id="vsf"></label>',
                                      actions: [{label: 'Save', primary: true, run: x => x.close('save')}]});
        });
        // the sheet in and slid to its place
        await waitFor(p, () => __vs.el.classList.contains('dk-in'), null, 5000, 'the vertical page\'s sheet in');
        await rest(p, 'the sheet opened');
        const got = await p.evaluate(() => {
          const s = __vs, r = s.el.getBoundingClientRect(), head = s.el.querySelector('h2').getBoundingClientRect();
          const out = {wm: getComputedStyle(s.el).writingMode, headWm: getComputedStyle(s.el.querySelector('h2')).writingMode,
                       left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight,
                       headW: head.width, headH: head.height, form: document.documentElement.getAttribute('data-form')};
          s.close('test');
          return out;
        });
        tally.check(got.wm === 'horizontal-tb' && got.headWm === 'horizontal-tb' && got.headW > got.headH, T + W + 'the sheet is drawn across (horizontal-tb), its title a line', got);
        const screen = FORMS[form];
        const place = got.w === screen.w && got.h === screen.h && got.form === (form === 'phone' ? 'narrow' : 'wide') && (got.form === 'narrow'
          ? Math.abs(got.bottom - got.h) < 2 && Math.abs(got.left) < 1 && Math.abs(got.right - got.w) < 1 && got.top > 0
          : Math.abs(got.right - got.w) < 1 && Math.abs(got.top) < 1 && Math.abs(got.bottom - got.h) < 1 && got.left > 0);
        tally.check(place, T + W + 'the sheet where it belongs (bottom on a phone, right on a tablet), inside the screen', got);
        await seen(p, () => !document.querySelector('.dk-sheet'), null, 5000, 'the sheet closed');
        await rest(p, 'the page after the sheet');
        await p.evaluate(() => document.querySelector('#vfield').focus());
        await seen(p, () => !!document.querySelector('.dk-keybar:not([hidden])'), null, 5000, 'the keyboard bar shown for the field');
        await rest(p, 'the bar placed');
        const bar = await p.evaluate(() => {
          const b = document.querySelector('.dk-keybar:not([hidden])');
          if (!b) return null;
          const r = b.getBoundingClientRect();
          return {wm: getComputedStyle(b).writingMode, left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight};
        });
        tally.check(bar && bar.wm === 'horizontal-tb' && bar.right - bar.left > bar.bottom - bar.top &&
              Math.abs(bar.bottom - bar.h) < 2 && bar.left > -1 && bar.right < bar.w + 1, T + W + 'the keyboard bar is a row across the foot', bar);
        await p.evaluate(() => { document.querySelector('#vfield').blur(); document.querySelector('#vfield').remove(); });
        await rest(p, 'the page after the field');
        const side = await p.evaluate(() => document.scrollingElement.scrollWidth - innerWidth);
        if (!whole) tally.check(side <= 1, T + 'no sideways scroll on the page (the columns scroll inside their own box)', side);
      }
      tally.check(p.errors.length === 0, T + 'no error on the page', p.errors.join(' | '));
    } finally { await p.context().close(); }
  }
}

/* ======================= a draft's read answered late (the cause of app_add's batch-only red) =======================
   A busy device answers out of order: the page's first read of its draft, set out before the person did anything,
   comes back after the page moved on; a resume's read is answered before the hide's write has landed.  Neither may
   put the older copy over what is on the page.  Made deterministic with page.route: the answer held back, or the
   write held back. */
async function lateReads() {
  console.log('\na draft read answered late');
  const p = dev.page = await dev.newPage('phone');
  dev.form = 'phone';
  // KIT_LATE_KIT=<file>: that kit served instead (an older devkit.js, to see these checks fail without the fix)
  const other = Deno.env.get('KIT_LATE_KIT');
  if (other) await p.context().route(u => u.pathname === '/lib/devkit.js', r => r.fulfill({path: other, contentType: 'text/javascript'}));
  try {
    await clearDrafts();
    await api('PUT', 'kit:draft', {value: {text: 'an older copy'}});
    // 1. the first read: answered with the older copy at once, delivered only once what was typed is saved (the page
    //    no longer "dirty"): the answer held back until the suite lets it go
    let held = true, letGo = null, delivered = false;
    const gate = new Promise(r => { letGo = r; });
    await p.route(u => /\/__drafts\/kit%3Adraft$/.test(u.pathname), async route => {
      if (route.request().method() !== 'GET' || !held) return route.continue();
      held = false;
      const res = await route.fetch();
      await gate;
      await route.fulfill({response: res});
      delivered = true;
    });
    await p.goto(dev.base + '/m/__kit/', {timeout: 60000});
    await p.waitForFunction(() => window.__kit && document.querySelector('#draft'));
    await p.evaluate(() => { const f = document.querySelector('#draft'); f.focus(); f.value = 'typed while the read was out';
      f.dispatchEvent(new Event('input', {bubbles: true})); });
    // saved (at most 1 s after the last key): then the late answer let go, delivered, and taken by the page (its
    // first read, __kit.draft.ready, answered)
    await seenHere(async () => ((await api('GET', 'kit:draft')).draft || {value: {}}).value.text === 'typed while the read was out',
                   'what was typed saved on the server', 8000);
    letGo();
    await until(() => delivered, 'the late answer delivered', {ms: 10000});
    await p.evaluate(() => window.__kit.draft.ready);
    await rest(p, 'the page after the late answer');
    let v = await p.evaluate(() => document.querySelector('#draft').value);
    tally.check(v === 'typed while the read was out', 'late read: an answer set out before the typing does not put the older copy back', v);
    tally.check((await api('GET', 'kit:draft')).draft.value.text === 'typed while the read was out', 'late read: the server holds what was typed');
    await p.unrouteAll({behavior: 'ignoreErrors'}).catch(() => {});
    // 2. a resume right after a hide: the hide's write held back 1.5 s, the resume's read must wait for it
    let wrote = 0, readAfter = 0;
    await p.route(u => /\/__drafts\/kit%3Adraft$/.test(u.pathname), async route => {
      if (route.request().method() === 'PUT') { await sleep(1500); wrote++; }   // the thing tested: the hide's write slow to land (a busy device)
      return route.continue();
    });
    const answered = q => { if (q.method() === 'GET' && /\/__drafts\/kit%3Adraft$/.test(new URL(q.url()).pathname) && wrote) readAfter++; };
    p.on('requestfinished', answered);
    await p.evaluate(() => { const f = document.querySelector('#draft'); f.value = 'typed just before leaving';
      f.dispatchEvent(new Event('input', {bubbles: true})); });
    await dev.background();
    await sleep(50);                                     // the thing tested: a resume right after the hide (a quick return)
    await dev.resume();
    // the write let through, the resume's read answered after it, the field taken by the page
    await until(() => wrote && readAfter, 'the held write landed and the resume\'s read answered', {ms: 15000}).catch(() => {});
    await rest(p, 'the field after the resume\'s read');
    p.off('requestfinished', answered);
    v = await p.evaluate(() => document.querySelector('#draft').value);
    tally.check(v === 'typed just before leaving', 'late read: a resume right after a hide keeps what was typed (its read waits for the write)', v);
    tally.check(p.errors.length === 0, 'late read: no error on the page', p.errors.join(' | '));
  } finally { await p.context().close(); }
}

/* ======================= decision 6's keys on the real pages (a tablet sideways, a hardware keyboard) =======================
   The pages keep their own handlers; in the app mode they must still answer, and the kit's guard must keep every one
   of them quiet in a field and mid-composition.  A key the decision names that a page does not answer yet is said
   as owed (its page's lane), not failed. */
async function realShortcuts() {
  console.log('\ndecision 6\'s keys on the real pages, a tablet sideways');
  const S = dev.seeded, EN = S.decks.en, FA = S.decks.fa;
  const p = dev.page = await dev.newPage('tablet-sideways');
  dev.form = 'tablet-sideways';
  const owedKeys = [];
  try {
    // the deck: / is its filter; typed in the filter it is a /
    await p.goto(dev.base + `/exercises/deck/${EN.folder}/${EN.slug}/`, {timeout: 60000});
    await waitFor(p, () => document.readyState === 'complete' && document.querySelector('#ad-q') && document.querySelector('#ad-rows') &&
                  document.fonts.status === 'loaded', null, 20000, 'the deck page, its filter and its rows');
    await rest(p, 'the deck page');
    await p.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
    await p.keyboard.press('/');
    await seen(p, () => document.activeElement && document.activeElement.id === 'ad-q', null, 5000, 'the focus in the filter');
    tally.check(await p.evaluate(() => document.activeElement && document.activeElement.id === 'ad-q'), 'real keys: / on a deck goes to its filter');
    await p.keyboard.press('/');
    tally.check((await p.evaluate(() => document.querySelector('#ad-q').value)) === '/', 'real keys: / typed in the filter is a /');
    // studying: Enter (and Space, decision 6) shows the answer; 1-4 grade it -- never mid-composition
    await p.goto(dev.base + `/exercises/deck/${FA.folder}/${FA.slug}/study`, {timeout: 60000});
    await p.waitForFunction(() => !document.querySelector('#btn-show').hidden || !document.querySelector('#btn-check').hidden, null, {timeout: 15000}).catch(() => {});
    await rest(p, 'the card');
    await p.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
    await p.keyboard.press('Space');
    await seen(p, () => !document.querySelector('#rating-bar').hidden, null, 5000, 'the answer shown');
    await rest(p, 'the answer');
    const shown = await p.evaluate(() => !document.querySelector('#rating-bar').hidden);
    tally.check(shown, 'real keys: studying, Space shows the answer (decision 6)');
    const c0 = await p.evaluate(() => document.querySelector('#study-counts').textContent + '|' + document.querySelector('#study-stage').textContent.slice(0, 80));
    await p.keyboard.press('3');
    await seen(p, was => document.querySelector('#study-counts').textContent + '|' + document.querySelector('#study-stage').textContent.slice(0, 80) !== was,
               c0, 8000, 'the next card');
    await rest(p, 'the next card');
    const c1 = await p.evaluate(() => document.querySelector('#study-counts').textContent + '|' + document.querySelector('#study-stage').textContent.slice(0, 80));
    tally.check(c1 !== c0, 'real keys: studying, 3 grades it (the next card, the counts moved)', c0 + ' -> ' + c1);
    // the editor: Ctrl+S saves; mid-composition it does not
    const doc = S.docs[1];
    await p.goto(dev.base + `/studio/doc/${doc.id}/edit`, {timeout: 60000});
    await waitFor(p, () => document.readyState === 'complete' && document.querySelector('#src') && document.querySelector('#src').value.length > 0 &&
                  document.fonts.status === 'loaded', null, 20000, 'the editor and its text');
    await rest(p, 'the editor opened');
    const mark = 'Saved by Ctrl+S ' + Date.now();
    await p.evaluate(m => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); }, mark);
    await p.keyboard.insertText('\n\n' + mark + '\n');
    await p.cdp.send('Input.imeSetComposition', {text: 'にほ', selectionStart: 2, selectionEnd: 2});
    await p.keyboard.press('Control+s');
    await sleep(1200);   // the thing tested: for 1.2 s after Ctrl+S mid-composition no save reaches the server (a save takes well under it)
    const mid = await (await fetch(dev.base + `/studio/api/docs/${doc.id}`, {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
    tally.check(!(mid.markdown || '').includes(mark), 'real keys: the editor, Ctrl+S mid-composition saves nothing', (mid.markdown || '').slice(-80));
    await p.cdp.send('Input.insertText', {text: '日本'});
    await composed(p);
    await p.keyboard.press('Control+s');
    let saved = '';
    await seenHere(async () => {
      saved = ((await (await fetch(dev.base + `/studio/api/docs/${doc.id}`, {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json()).markdown) || '';
      return saved.includes(mark);
    }, 'the document saved by Ctrl+S', 8000);
    tally.check(saved.includes(mark), 'real keys: the editor, Ctrl+S saves what is typed', saved.slice(-80));
    // the reader: → moves the recording on; in a field it does not
    await p.goto(dev.base + S.readers.en, {timeout: 60000});
    await p.waitForFunction(() => { const a = document.querySelector('audio'); return a && a.readyState >= 1; }, null, {timeout: 20000}).catch(() => {});
    await rest(p, 'the reader opened');
    await p.evaluate(() => { const a = document.querySelector('audio'); if (a) a.currentTime = 1; document.activeElement && document.activeElement.blur && document.activeElement.blur(); });
    const t0 = await p.evaluate(() => (document.querySelector('audio') || {}).currentTime);
    await p.keyboard.press('ArrowRight');
    await seen(p, t => (document.querySelector('audio') || {}).currentTime > t + 1, t0, 5000, 'the recording moved on');
    const t1 = await p.evaluate(() => (document.querySelector('audio') || {}).currentTime);
    tally.check(t1 > t0 + 1, 'real keys: the reader, → moves the recording on', t0 + ' -> ' + t1);
    await p.evaluate(() => { const f = document.createElement('input'); f.id = 'probe-field'; f.style.cssText = 'position:fixed;top:60px;left:10px;z-index:9999';
      document.body.appendChild(f); f.focus(); });
    await p.keyboard.press('ArrowRight');
    // a key is handled by the time its press is answered; the recording's time read once the page is at rest
    await rest(p, 'the reader after the key in the field');
    const t2 = await p.evaluate(() => (document.querySelector('audio') || {}).currentTime);
    tally.check(Math.abs(t2 - t1) < 0.5, 'real keys: the reader, → in a field moves the caret, not the recording', t1 + ' -> ' + t2);
    for (const o of owedKeys) console.log('  OWED (said, not failed): ' + o);
    tally.check(p.errors.length === 0, 'real keys: no error on the pages', p.errors.join(' | '));
  } finally { await p.context().close(); }
}

/* ======================= a tablet with a mouse ======================= */
async function mouse() {
  console.log('\na tablet held sideways, with a mouse (no touch)');
  const f = FORMS['tablet-sideways'];
  const ctx = await dev.browser.newContext({viewport: {width: f.w, height: f.h}, deviceScaleFactor: 1, hasTouch: false,
                                           isMobile: false, locale: 'en-GB'});
  await ctx.addCookies([{name: 'parseh_app_key', value: dev.key, url: dev.base}, {name: 'parseh_mode', value: 'mobile', url: dev.base}]);
  const p = await ctx.newPage();
  const errs = [];
  p.on('pageerror', e => errs.push(e.message));
  await openKit(p);
  tally.check((await html(p, 'data-form')) === 'wide', 'mouse: the form is wide whatever the pointer');
  await p.click('#open-sheet');
  await p.waitForSelector('.dk-sheet.dk-in');
  await rest(p, 'the sheet opened');
  tally.check(sheetRight(await sheetPlace(p), 'tablet-sideways') === '', 'mouse: a side sheet');
  await p.keyboard.press('Escape');
  await seen(p, () => !document.querySelector('.dk-sheet'), null, 5000, 'the sheet closed by Escape');
  tally.check(!(await p.$('.dk-sheet')), 'mouse: Escape is back, and closes the sheet');
  await p.click('#select-btn');
  await p.click('#decks li:nth-child(1)');
  tally.check((await p.evaluate(() => document.querySelectorAll('#decks .dk-chosen').length)) === 1, 'mouse: Select, then a click selects');
  await p.click('.dk-actionbar [data-dk=seldone]');
  // hover reveals nothing: the controls that can be seen are the same before and after a pointer goes over each
  const visible = () => p.evaluate(() => [...document.querySelectorAll('button,a[href],input,[role=button]')].filter(n =>
    n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden').length);
  const before = await visible();
  for (const sel of ['#decks li:nth-child(2)', '#chapters li:nth-child(2)', '#open-sheet', '.dk-divider']) {
    await p.hover(sel);
    await rest(p, 'the page under the pointer', {quiet: 120});
  }
  tally.check((await visible()) === before, 'mouse: a hover adds no control');
  await p.evaluate(() => document.querySelector('#panes').scrollIntoView());
  const s0 = await p.evaluate(() => __kit.panes.split());
  const d = await p.evaluate(() => { const r = document.querySelector('.dk-divider').getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height * 0.3}; });   // below the sticky bar, above the buttons
  await p.mouse.move(d.x, d.y);
  await p.mouse.down();
  await p.mouse.move(d.x + 150, d.y, {steps: 5});
  await p.mouse.up();
  const s1 = await p.evaluate(() => __kit.panes.split());
  tally.check(s1 > s0 + 5, 'mouse: the divider is dragged', s0 + ' -> ' + s1);
  tally.check(errs.length === 0, 'mouse: no error on the page', errs.join(' | '));
  await ctx.close();
}

/* ======================= the kit loaded where it should be, and nowhere else ======================= */
async function hooks() {
  console.log('\nthe kit on the app mode\'s own pages');
  const p = dev.page = await dev.newPage('tablet');
  for (const path of ['/m/books/', '/exercises/']) {
    await p.goto(dev.base + path, {timeout: 60000});
    await seen(p, () => document.readyState === 'complete' && document.fonts.status === 'loaded', null, 15000, path + ' loaded');
    await rest(p, path);
    const got = await p.evaluate(() => ({kit: !!window.Devkit, form: document.documentElement.getAttribute('data-form'),
      app: document.documentElement.getAttribute('data-app')}));
    tally.check(got.kit && got.form === 'medium' && got.app === 'android', `${path}: the kit is loaded in the app mode and the form is set`, got);
  }
  await p.context().close();
}

/* ======================= the suite's own check: a broken kit must be caught ======================= */
const BREAKS = {
  // the form read from the height the keyboard leaves (decision 2 broken): caught by the keyboard check
  'the keyboard changes the form': ['set(formOf(w, fh), kb', 'set(formOf(w, h), kb'],
  // back that forgets to close what is open (section 3.6 broken): caught by the sheet's back check
  'back leaves the sheet open': ['      return fn();\n', '      return void fn;\n'],
};
async function broken() {
  console.log('\na deliberately broken kit (tablet held sideways): the checks must fail');
  const real = await Deno.readTextFile(new URL('../lib/devkit.js', import.meta.url));
  for (const [name, [from, to]] of Object.entries(BREAKS)) {
    if (!real.includes(from)) { tally.check(false, `broken kit "${name}": the line to break is in lib/devkit.js`, from); continue; }
    await clearDrafts();
    const p = dev.page = await dev.newPage('tablet-sideways');
    dev.form = 'tablet-sideways';
    await p.route('**/lib/devkit.js', r => r.fulfill({status: 200, contentType: 'text/javascript', body: real.replace(from, to)}));
    await openKit(p);
    console.log('  (what follows is the broken kit: its FAIL lines are expected)');
    tally = checks('the broken kit "' + name + '"');      // what a broken kit does is not the kit's result
    let caught;
    try {
      if (name.startsWith('the keyboard')) {
        const out = {};
        try { await keyboardChecks(p, 'tablet-sideways', '[broken] ', out); }
        catch (e) { console.log('  (the broken pass stopped: ' + String(e.message).split('\n')[0] + ')'); }
        caught = out.formOk === false;
      } else {
        await openSheet(p);
        await backed(p);
        caught = !holds(!(await p.$('.dk-sheet')), '[broken] back closes the sheet first');
      }
    } finally { tally = SUITE; }
    tally.check(caught, `broken kit "${name}" is caught by the suite`);
    await p.context().close();
  }
}


/* ======================= 3C's additions (docs/app-ui.md, "What the kit must add"), in the five forms ======================= */
const PNG = new URL('../lib/icons/apple-touch-icon.png', import.meta.url).pathname;
async function fullSheet(p, form, tag = '') {
  await bring(p, '#s-3c', 0.1);
  await tap(p, '#open-full');
  await p.waitForSelector('.dk-sheet.dk-full.dk-in', {timeout: 5000});
  await rest(p, 'the big sheet opened');
  const r = await p.evaluate(() => { const s = document.querySelector('.dk-sheet.dk-full.dk-in').getBoundingClientRect();
    return {l: s.left, r: s.right, t: s.top, b: s.bottom, w: innerWidth, h: innerHeight}; });
  let ok;
  if (EXPECT[form] === 'wide') ok = Math.abs(r.r - r.w) < 1 && r.t < 1 && Math.abs(r.b - r.h) < 2 && r.l > 0 && Math.abs((r.r - r.l) - Math.min(1140, r.w * 0.9)) < 2;
  else ok = r.l < 1 && r.t < 1 && Math.abs(r.r - r.w) < 1 && Math.abs(r.b - r.h) < 2;
  tally.check(ok, `${tag}${form}: the big sheet is ${EXPECT[form] === 'wide' ? 'a large side sheet (nine tenths)' : 'the whole window'}`, r);
  return r;
}
async function fieldInSheet(p) {
  return await p.evaluate(() => {
    const s = document.querySelector('.dk-sheet.dk-full.dk-in'), f = document.activeElement;
    const sr = s.getBoundingClientRect(), fr = f.getBoundingClientRect();
    const bar = [...document.querySelectorAll('.dk-keybar')].find(k => !k.hidden);
    const barTop = bar ? bar.getBoundingClientRect().top : innerHeight;
    return {sTop: sr.top, sBottom: sr.bottom, sH: sr.height, h: innerHeight, fTop: fr.top, fBottom: fr.bottom, barTop, id: f.id,
            kb: document.documentElement.getAttribute('data-keyboard')};
  });
}
async function additions(form, out = {}) {
  console.log('\n3C additions, ' + FORMS[form].label);
  await clearDrafts();
  const p = dev.page = await dev.newPage(form);
  dev.form = form;
  await p.context().grantPermissions(['microphone'], {origin: dev.base});
  try {
    await openKit(p);
    // 1, 2, 3: the big sheet, the head button, stacked panes
    await fullSheet(p, form);
    const inSheet = await p.evaluate(smallTargets('.dk-sheet.dk-in'));
    tally.check(inSheet.length === 0, `${form}: every tap area in the big sheet at least 48 px`, inSheet.join(', '));
    const pv = await p.evaluate(() => { const a = document.querySelector('.kit-fullpanes [data-pane=a]').getBoundingClientRect(),
      b = document.querySelector('.kit-fullpanes [data-pane=b]').getBoundingClientRect();
      return {a: {t: a.top, b: a.bottom, l: a.left, r: a.right, h: a.height}, b: {t: b.top, b: b.bottom, l: b.left, r: b.right, h: b.height},
              h: innerHeight, stacked: __kit.fullPanes.stacked(), two: __kit.fullPanes.two(),
              btn: !!document.querySelector('#full-preview').getClientRects().length}; });
    if (EXPECT[form] === 'medium')
      tally.check(pv.stacked && pv.b.b <= pv.a.t + 1 && pv.b.h <= pv.h / 3 + 2 && pv.b.h > 40, `${form}: the preview stands above the fields, a third of the height at most`, pv);
    else if (EXPECT[form] === 'wide')
      tally.check(pv.two && pv.a.r <= pv.b.l && pv.b.h > 200, `${form}: the preview beside the fields`, pv);
    else {
      tally.check(!pv.stacked && !pv.two && pv.b.h === 0, `${form}: one of fields and preview at a time`, pv);
      await tap(p, '#full-preview');
      await seen(p, () => __kit.fullPanes.shown() === 'b', null, 5000, 'the preview shown');
      await rest(p, 'the preview');
      tally.check((await p.evaluate(() => __kit.fullPanes.shown())) === 'b' &&
            await p.evaluate(() => document.querySelector('#full-preview').getAttribute('aria-pressed') === 'true'), `${form}: Preview in the head swaps the fields for the preview`);
      await backed(p);
      tally.check((await p.evaluate(() => __kit.fullPanes.shown())) === 'a' && !!(await p.$('.dk-sheet.dk-full.dk-in')), `${form}: back from the preview returns to the fields, the sheet still open`);
      await p.evaluate(() => document.querySelector('#full-preview').setAttribute('aria-pressed', 'false'));
    }
    // 1 + 7: the keyboard up on the last field: the sheet spans the window that is left, the field in view in it
    await p.evaluate(() => { const a = document.querySelector('.kit-fullpanes [data-pane=a]'); a.scrollTop = 0; });
    const last = await p.evaluate(() => { const f = document.querySelector('#ff-5'); f.scrollIntoView({block: 'nearest'}); return true; });
    await tapField(p, '#ff-5');
    await p.evaluate(() => { document.querySelector('.kit-fullpanes [data-pane=a]').scrollTop = 0; });
    await kbUp(p);
    const k = await fieldInSheet(p);
    out.fullOk = holds(k.kb === 'up' && k.sTop < 1 && Math.abs(k.sBottom - k.h) < 2 && k.sH > k.h * 0.9, `${form}: with the keyboard up the big sheet spans the window that is left (not counted twice)`, k);
    out.viewOk = holds(k.id === 'ff-5' && k.fTop >= k.sTop - 1 && (k.fBottom <= k.barTop + 1 || (k.fTop <= k.barTop - 40 && k.fBottom - k.fTop > k.barTop - k.sTop - 40)), `${form}: the focused field is kept in view inside the sheet, above the bar`, k);
    if (EXPECT[form] === 'medium') {
      const bh = await p.evaluate(() => document.querySelector('.kit-fullpanes [data-pane=b]').getBoundingClientRect().height);
      tally.check(bh <= 49, `${form}: the preview folds to its title while typing`, bh);
    }
    await kbDown(p);
    await backed(p);
    tally.check(!(await p.$('.dk-sheet.dk-full')), `${form}: back closes the big sheet`);
    // 4: the select bar's More, the range, and the hold on a second row
    await bring(p, '#decks');
    await longPress(p, '#decks li:nth-child(1)');
    await tap(p, '#decks li:nth-child(4)');
    await seen(p, () => document.querySelectorAll('#decks .dk-chosen').length === 2, null, 5000, 'the fourth row ticked');
    await rest(p, 'the select bar after the tap');
    const mr = await rect(p, '[data-dk=selmore]');
    tally.check(mr && mr.w >= 47.5 && mr.h >= 47.5, `${form}: the select bar has More (48 px)`, mr);
    await tap(p, '[data-dk=selmore]');
    await p.waitForSelector('.dk-selmore-sheet.dk-in', {timeout: 4000}); await rest(p, 'the select bar\'s More');
    await tap(p, '#dk-sel-range');
    await seen(p, () => document.querySelectorAll('#decks .dk-chosen').length === 4, null, 4000, 'the rows between ticked');
    await rest(p, 'the rows after the range');
    out.rangeOk = holds((await p.evaluate(() => document.querySelectorAll('#decks .dk-chosen').length)) === 4, `${form}: "Select between the first and the last ticked" ticks the four`);
    await backed(p);
    await longPress(p, '#decks li:nth-child(2)');
    await longPress(p, '#decks li:nth-child(5)');
    tally.check((await p.evaluate(() => [...document.querySelectorAll('#decks li')].map(l => l.classList.contains('dk-chosen') ? 1 : 0).join(''))) === '011110', `${form}: a hold on a second row ticks everything between (decision 2)`);
    await backed(p);
    // 6: the picture slot, by the bridge's chooser
    await bring(p, '#slots', 0.2);
    dev.queueFiles([PNG]);
    await tap(p, '#slots .dk-slot[data-kind=image] .dk-slot-pick');
    await p.waitForSelector('#slots .dk-slot[data-kind=image][data-state=filled]', {timeout: 8000}).catch(() => {});
    await rest(p, 'the slot filled');
    const im = await p.evaluate(() => { const s = document.querySelector('#slots .dk-slot[data-kind=image]');
      return {state: s.getAttribute('data-state'), img: !!s.querySelector('img.dk-slot-thumb'), path: __kit.slotImage.value()}; });
    tally.check(im.state === 'filled' && im.img && im.path === 'images/apple-touch-icon.png', `${form}: a picture chosen fills the slot (thumbnail, path)`, im);
    const slotSmall = await p.evaluate(smallTargets('#slots'));
    tally.check(slotSmall.length === 0, `${form}: the slots' targets at least 48 px`, slotSmall.join(', '));
    await tap(p, '#slots .dk-slot[data-kind=image] .dk-slot-remove');
    await seen(p, () => __kit.slotImage.value() === '', null, 5000, 'the slot emptied');
    await rest(p, 'the slot emptied');
    tally.check((await p.evaluate(() => __kit.slotImage.value())) === '', `${form}: Remove empties the slot`);
    tally.check((await p.evaluate(sideways)) <= 0 && p.errors.length === 0, `${form}: no sideways scroll, no error (3C)`, p.errors.join(' | '));
  } finally {
    await p.context().close();
  }
}
/* 5: the recorder, on the launcher's fake microphone: recorded, kept as recorded, sent to the background mid-way,
   refused; a recording slot filled by it */
async function recorder() {
  console.log('\n3C: the recorder (phone)');
  const p = dev.page = await dev.newPage('phone');
  dev.form = 'phone';
  await p.context().grantPermissions(['microphone'], {origin: dev.base});
  try {
    await openKit(p);
    await bring(p, '#s-3c', 0.1);
    await tap(p, '#open-rec');
    await p.waitForSelector('.dk-recorder.dk-in', {timeout: 4000}); await rest(p, 'the recorder opened');
    const ready = await p.evaluate(() => ({st: document.querySelector('.dk-recorder').getAttribute('data-rec'),
      line: document.querySelector('.dk-rec-line').textContent, big: document.querySelector('[data-dk=rec]').getBoundingClientRect().height}));
    tally.check(ready.st === 'ready' && /asks whether Parseh may use the microphone/.test(ready.line) && ready.big >= 95, 'recorder: Ready says the permission, a 96 px Record', ready);
    await tap(p, '[data-dk=rec]');
    await p.waitForFunction(() => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recording', null, {timeout: 6000}).catch(() => {});
    // a second recorded: the clock says it
    await seen(p, () => /^0:0[1-9]$/.test(document.querySelector('.dk-rec-time').textContent), null, 6000, 'the recorder\'s clock at a second');
    tally.check(/^0:0[1-9]$/.test(await p.evaluate(() => document.querySelector('.dk-rec-time').textContent)), 'recorder: recording shows the time');
    await tap(p, '[data-dk=rec]');
    await p.waitForFunction(() => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recorded', null, {timeout: 6000}).catch(() => {});
    await rest(p, 'the recorder, recorded');
    await tap(p, '[data-dk=use]');
    await seen(p, () => 'recorded' in window.__kit, null, 6000, 'the recording handed over');
    await rest(p, 'the page after Use it');
    const got = await p.evaluate(() => __kit.recorded);
    tally.check(got && got.size > 1000 && /^audio\/webm$/.test(got.type) && /^recording-\d{8}-\d{6}\.webm$/.test(got.name), 'recorder: Use it hands the recording over as the device made it (WebM/Opus, no conversion)', got);
    // sent to the background mid-recording: stopped, kept
    await tap(p, '#open-rec');
    await p.waitForSelector('.dk-recorder.dk-in', {timeout: 4000}); await rest(p, 'the recorder opened');
    await tap(p, '[data-dk=rec]');
    await seen(p, () => /^0:0[1-9]$/.test(document.querySelector('.dk-rec-time').textContent), null, 6000, 'the recorder\'s clock at a second');
    await dev.background();
    await seen(p, () => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recorded', null, 6000, 'the recording stopped by the background');
    await dev.resume();
    await rest(p, 'the recorder after the resume');
    const bg = await p.evaluate(() => ({st: document.querySelector('.dk-recorder').getAttribute('data-rec'), note: document.querySelector('.dk-rec-note').textContent}));
    tally.check(bg.st === 'recorded' && /stopped the recording/.test(bg.note), 'recorder: sent to the background mid-recording, it stops and keeps what was recorded', bg);
    await backed(p);
    await seen(p, () => !document.querySelector('.dk-recorder'), null, 5000, 'the recorder gone');
    tally.check(!(await p.$('.dk-recorder')), 'recorder: back closes the recorder');
    // refused
    await p.evaluate(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); });
    await tap(p, '#open-rec'); await p.waitForSelector('.dk-recorder.dk-in'); await rest(p, 'the recorder opened');
    await tap(p, '[data-dk=rec]');
    await seen(p, () => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'refused', null, 5000, 'the recorder refused');
    await rest(p, 'the recorder refused');
    const rf = await p.evaluate(() => ({st: document.querySelector('.dk-recorder').getAttribute('data-rec'), line: document.querySelector('.dk-rec-line').textContent,
      file: !!document.querySelector('[data-dk=recfile]').getClientRects().length}));
    tally.check(rf.st === 'refused' && /Android.s settings/.test(rf.line) && rf.file, 'recorder: refused, it says how to allow it and offers Choose a file', rf);
    await backed(p);
    // a recording slot, filled by a recording
    await p.reload(); await kitBack(p);
    await bring(p, '#slots', 0.3);
    await tap(p, '#slots .dk-slot[data-kind=audio] .dk-slot-rec');
    await p.waitForSelector('.dk-recorder.dk-in'); await rest(p, 'the recorder opened');
    await tap(p, '[data-dk=rec]');
    await seen(p, () => /^0:0[1-9]$/.test(document.querySelector('.dk-rec-time').textContent), null, 6000, 'the recorder\'s clock at a second');
    await tap(p, '[data-dk=rec]');
    await p.waitForFunction(() => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recorded', null, {timeout: 6000}).catch(() => {});
    await tap(p, '[data-dk=use]');
    await p.waitForSelector('#slots .dk-slot[data-kind=audio][data-state=filled]', {timeout: 6000}).catch(() => {});
    const au = await p.evaluate(() => ({v: __kit.slotAudio.value(), play: !!document.querySelector('#slots .dk-slot[data-kind=audio] .dk-slot-play')}));
    tally.check(/^audio\/recording-\d{8}-\d{6}\.webm$/.test(au.v) && au.play, 'a recording slot is filled by a recording (▶, the path)', au);
    tally.check(p.errors.length === 0, 'recorder: no error on the page', p.errors.join(' | '));
  } finally {
    await p.context().close();
  }
}
/* the suite's own check for 3C: a broken kit must make these checks fail */
async function broken3c() {
  console.log('\n3C: a deliberately broken kit (phone upright): the checks must fail');
  const realJs = await Deno.readTextFile(new URL('../lib/devkit.js', import.meta.url));
  const realCss = await Deno.readTextFile(new URL('../lib/devkit.css', import.meta.url));
  const B = {
    'the keyboard counted twice': ['css', 'bottom:var(--dk-kb-over,0px);width:auto', 'bottom:var(--dk-kb);width:auto', 'fullOk'],
    'the field kept in view by the window only': ['js', 'var sc = scrollerOf(f);', 'var sc = null;', 'viewOk'],
    'no range': ['js', 'var n = rangeTo(ch[0], ch[ch.length - 1]);', 'var n = 0;', 'rangeOk'],
  };
  for (const [name, [kind, from, to, key]] of Object.entries(B)) {
    const real = kind === 'js' ? realJs : realCss;
    if (!real.includes(from)) { tally.check(false, `broken kit "${name}": the line to break is there`, from); continue; }
    const saved = dev.newPage;
    dev.newPage = async form => { const pg = await saved(form);
      await pg.route(new RegExp('/lib/devkit\\.' + kind + '(\\?|$)'), r => r.fulfill({status: 200, contentType: kind === 'js' ? 'text/javascript' : 'text/css', body: real.replace(from, to)}));
      return pg; };
    console.log('  (what follows is the broken kit: its FAIL lines are expected)');
    const out = {};
    tally = checks('the broken kit "' + name + '"');      // what a broken kit does is not the kit's result
    let why;
    try { await additions('phone', out); } catch (e) { why = String(e.message).slice(0, 400); console.log('  (the broken pass stopped: ' + why + ')'); }
    finally { tally = SUITE; }
    dev.newPage = saved;
    // caught means the check itself said no; a pass that stopped before it proves nothing, and is red
    tally.check(out[key] === false, `broken kit "${name}" is caught by the suite`, why || out);
  }
}

/* ======================= the owner's screenshots ======================= */
/* 3D: the editor's pieces (docs/app-ui.md "The editor (3D)", "What the kit must add") */
async function additions3d(form) {
  console.log('\n3D additions, ' + FORMS[form].label);
  // a page of its own, as 3C's additions take (the broken kits before leave theirs closed)
  const p = dev.page = await dev.newPage(form);
  dev.form = form;
  await openKit(p);
  await bring(p, '#ed3d', 0.05);
  // the layout chosen by the person, on every form (item 1, decision 2)
  for (const v of ['two', 'stacked', 'one']) {
    await p.evaluate(l => __kit.p3d.layout(l), v);
    tally.check(await p.evaluate(() => __kit.p3d.mode()) === v, `${form}: panes layout ${v} on this form`);
  }
  await p.evaluate(() => __kit.p3d.layout('auto'));
  await p.evaluate(() => __kit.p3d.show('a'));
  // a long text's caret at its end, the keyboard up: above the row, by the text's own scroll (item 2)
  await p.evaluate(() => { const t = document.querySelector('#src3d'); t.focus(); t.setSelectionRange(t.value.length, t.value.length); t.scrollTop = 0; });
  await dev.keyboard(true);
  await seen(p, () => document.documentElement.getAttribute('data-keyboard') === 'up' && !!document.querySelector('.dk-keybar:not([hidden])'), null, 8000,
             'the keyboard seen and its row shown');
  await rest(p, 'the row with the keyboard up');
  await p.evaluate(() => { const t = document.querySelector('#src3d'); document.dispatchEvent(new Event('selectionchange')); Devkit.keepInView(t, document.querySelector('.dk-keybar:not([hidden])').offsetHeight); });
  await rest(p, 'the text kept in view');
  const c = await p.evaluate(() => { const c = Devkit.caret(document.querySelector('#src3d')); const bar = [...document.querySelectorAll('.dk-keybar')].find(b => !b.hidden);
    const m = bar.querySelector('[data-dk=more]').getBoundingClientRect(); return {bottom: c.bottom, top: c.top, barTop: bar.getBoundingClientRect().top, mr: m.right, ml: m.left, w: innerWidth}; });
  tally.check(c.bottom <= c.barTop + 1 && c.top >= 0, `${form}: a long text's caret at its end stands above the row (item 2)`, c);
  tally.check(c.mr <= c.w + 0.5 && c.ml >= 0, `${form}: More stays on the screen at the row's end (item 3)`, c);
  await tap(p, '.dk-keybar:not([hidden]) [data-dk=more]');
  await seen(p, () => !!document.querySelector('.dk-keybar:not([hidden]) .dk-keybar-more') || !!document.querySelector('.dk-keymore.dk-in'), null, 5000,
             'More opened (a second row, or its sheet)');
  await rest(p, 'More opened');
  const m = await p.evaluate(() => ({second: !!document.querySelector('.dk-keybar:not([hidden]) .dk-keybar-more'), sheet: !!document.querySelector('.dk-keymore.dk-in'),
    focus: document.activeElement === document.querySelector('#src3d')}));
  if (EXPECT[form] === 'short')
    tally.check(m.second && !m.sheet && m.focus, `${form}: More with the keyboard up is a second row in place of the first, the keyboard kept (item 6)`, m);
  else tally.check(m.sheet && !m.second, `${form}: More opens its sheet`, m);
  await backed(p);
  tally.check(await p.evaluate(() => !document.querySelector('.dk-keybar-more') && !document.querySelector('.dk-keymore.dk-in')), `${form}: back closes More (the first row again)`);
  await p.evaluate(() => document.activeElement.blur());
  await kbDown(p);
  // the text and its blocks by their source line (item 4)
  if (await p.evaluate(() => __kit.p3d.mode()) === 'one') await p.evaluate(() => __kit.p3d.show('b'));
  await rest(p, 'the preview shown');
  await p.evaluate(() => __kit.l3d.toPreview(31, 0));
  await rest(p, 'the preview brought to the line');
  const ln = await p.evaluate(() => __kit.l3d.fromPreview());
  tally.check(ln === 31, `${form}: Devkit.lines brings the preview to a source line and reads it back (item 4)`, ln);
  // a tap marks a block: its ✎ of 48 px; the ✎ gives the block (item 5)
  await p.evaluate(() => document.querySelector('#pv3d [data-src-line="31"]').scrollIntoView({block: 'center'}));
  await rest(p, 'the block in view');
  const b = await p.evaluate(() => { const e = document.querySelector('#pv3d [data-src-line="31"]'); const r = e.getBoundingClientRect(); return {x: r.left + 20, y: r.top + r.height / 2}; });
  await p.touchscreen.tap(b.x, b.y);
  await seen(p, () => !!document.querySelector('.dk-pencil:not([hidden])') && !!document.querySelector('#pv3d .dk-picked'), null, 5000, 'the block marked, its ✎ shown');
  await rest(p, 'the ✎ placed');
  const pen = await rect(p, '.dk-pencil:not([hidden])');
  tally.check(pen && pen.w >= 47.5 && pen.h >= 47.5 &&
    await p.evaluate(() => !!document.querySelector('#pv3d .dk-picked')), `${form}: a tap marks the block and puts a 48 px ✎ at its corner (item 5)`, pen);
  await tapInPlace(p, '.dk-pencil:not([hidden])');
  await seen(p, () => __kit.picked3d === 31, null, 5000, 'the block handed over');
  tally.check(await p.evaluate(() => __kit.picked3d) === 31, `${form}: the ✎ hands the block over`);
  await p.evaluate(() => __kit.p3d.show('a'));
}


/* ======================= 3E's additions (docs/app-ui.md "Editing inside a video and a book (3E)", kit items 1-7) */
async function additions3e(form) {
  console.log('\n3E additions, ' + FORMS[form].label);
  const p = dev.page = await dev.newPage(form);
  dev.form = form;
  await openKit(p);
  // item 1: a sheet's head is no <header>: a page's rule for `header > …` leaves its title and × drawn
  await p.evaluate(() => document.documentElement.classList.add('k3e'));
  await p.evaluate(() => { window.__h3e = Devkit.sheet({title: 'A head the page cannot fold'}); });
  await waitFor(p, () => window.__h3e && __h3e.el.classList.contains('dk-in'), null, 5000, 'the sheet in'); await rest(p, 'the sheet in');
  const h = await p.evaluate(() => { const s = __h3e.el, t = s.querySelector('.dk-sheet-head h2').getBoundingClientRect(), x = s.querySelector('.dk-x').getBoundingClientRect();
    return {tag: s.querySelector('.dk-sheet-head').tagName, t: Math.round(t.height), xw: Math.round(x.width), xh: Math.round(x.height)}; });
  tally.check(h.tag !== 'HEADER' && h.t >= 16 && h.xw >= 47.5 && h.xh >= 47.5, `${form}: a sheet's head is drawn under a page's header rules (item 1)`, h);
  await backed(p);
  await p.evaluate(() => document.documentElement.classList.remove('k3e'));
  // item 5: the band over the page's top bar, as tall, Done at its start, in the back order
  await bring(p, '#top3e', 0.1);
  await p.evaluate(() => document.querySelector('#band3e').click());
  await waitFor(p, () => !!document.querySelector('.dk-band'), null, 5000, 'the band'); await rest(p, 'the band');
  const b = await p.evaluate(() => { const t = document.querySelector('#top3e').getBoundingClientRect(), b = document.querySelector('.dk-band').getBoundingClientRect();
    const d = document.querySelector('.dk-band .dk-band-done').getBoundingClientRect();
    const last = [...document.querySelector('.dk-band').querySelectorAll('button')].pop();
    return {tt: Math.round(t.top), th: Math.round(t.height), bt: Math.round(b.top), bh: Math.round(b.height), dr: Math.round(b.right - d.right), dw: Math.round(d.width), dh: Math.round(d.height),
            last: last && last.classList.contains('dk-band-done'), words: document.querySelector('.dk-band .dk-band-done').textContent.trim()}; });
  // review lane E (C3): one band, Done ✓ LAST at the thumb's side (it was at the start), in the interface's direction
  tally.check(Math.abs(b.bt - b.tt) <= 2 && b.bh >= b.th - 1 && b.last && b.dr <= 40 && b.words === 'Done ✓' && b.dw >= 47.5 && b.dh >= 47.5, `${form}: the band covers the bar, as tall, Done ✓ at its end, 48 px (item 5; review C3)`, b);
  await p.evaluate(() => { document.documentElement.setAttribute('dir', 'rtl'); });
  const rb = await p.evaluate(() => { const b = document.querySelector('.dk-band').getBoundingClientRect(), d = document.querySelector('.dk-band .dk-band-done').getBoundingClientRect(); return {dr: Math.round(b.right - d.right), dir: getComputedStyle(document.querySelector('.dk-band')).direction}; });
  await p.evaluate(() => { document.documentElement.removeAttribute('dir'); });
  tally.check(rb.dr <= 40 && rb.dir === 'ltr', `${form}: on a right-to-left page the band keeps the interface's direction, Done ✓ still at its end (review C3)`, rb);
  // item 2: while the mode is on, the block's own handlers do not run; the kit marks it
  await p.evaluate(() => { __kit.e3.pageTaps = 0; document.querySelector('#blk3e').scrollIntoView({block: 'center'}); });
  await rest(p, 'the block in view');
  const pt = await p.evaluate(() => { const r = document.querySelector('#blk3e [data-b="3"]').getClientRects()[0]; return {x: r.x + r.width / 2, y: r.y + r.height / 2}; });
  await p.touchscreen.tap(pt.x, pt.y);
  await seen(p, () => [...document.querySelectorAll('.dk-pencil')].some(x => !x.hidden), null, 5000, 'the ✎ for the block tapped');
  await rest(p, 'the ✎ placed');
  const m = await p.evaluate(() => ({taps: __kit.e3.pageTaps, pen: !document.querySelector('.dk-pencil').hidden && [...document.querySelectorAll('.dk-pencil')].some(x => !x.hidden)}));
  tally.check(m.taps === 0 && m.pen, `${form}: exclusive: the page's own taps on the block do not run, the ✎ comes (item 2)`, m);
  // item 3: the ✎ acts on its pointerup when the page cancels its touchend (no click follows)
  await p.evaluate(() => { __kit.e3.cancelTouch = true; __kit.e3.picked = null; });
  const pen = await p.evaluate(() => { const e = [...document.querySelectorAll('.dk-pencil')].find(x => !x.hidden); const r = e.getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2}; });
  await p.touchscreen.tap(pen.x, pen.y);
  await seen(p, () => __kit.e3.picked === '3', null, 4000, 'the ✎ acting on its pointerup');
  tally.check(await p.evaluate(() => __kit.e3.picked) === '3', `${form}: the ✎ acts with no click after the tap (item 3)`);
  await p.evaluate(() => { __kit.e3.cancelTouch = false; });
  await backed(p);
  tally.check(await p.evaluate(() => !document.querySelector('.dk-band') && !__kit.e3.on), `${form}: back closes the band (the mode off)`);
  await p.evaluate(() => { __kit.e3.pageTaps = 0; }); await p.touchscreen.tap(pt.x, pt.y);
  await seen(p, () => __kit.e3.pageTaps > 0, null, 5000, 'the own tap of the page');
  await rest(p, 'the page after its tap');
  tally.check(await p.evaluate(() => __kit.e3.pageTaps > 0 && [...document.querySelectorAll('.dk-pencil')].every(x => x.hidden)), `${form}: out of the mode the page's own tap is the page's`);
  // item 4: a sheet under the picture on narrow and medium, keyboard down; the kit's own sheet elsewhere
  await bring(p, '#vid3e', 0.1);
  await p.evaluate(() => document.querySelector('#below3e').click());
  await waitFor(p, () => __kit.below3e && __kit.below3e.el.classList.contains('dk-in'), null, 5000, 'the sheet under the picture'); await rest(p, 'the sheet under the picture');
  const s4 = await p.evaluate(() => { const s = __kit.below3e.el.getBoundingClientRect(), v = document.querySelector('#vid3e').getBoundingClientRect();
    return {top: Math.round(s.top), vb: Math.round(v.bottom), w: Math.round(s.width), iw: innerWidth, below: __kit.below3e.el.classList.contains('dk-below')}; });
  if (EXPECT[form] === 'narrow' || EXPECT[form] === 'medium')
    tally.check(s4.below && Math.abs(s4.top - s4.vb) <= 2 && s4.w === s4.iw, `${form}: the sheet's top at the picture's foot, the whole width (item 4)`, s4);
  else tally.check(!s4.below, `${form}: the kit's own side sheet here (item 4)`, s4);
  // item 7: on short, the keyboard up: the head and the foot fold away, the field alone
  await p.evaluate(() => document.querySelector('#f3e').focus());
  await kbUp(p);
  const k = await p.evaluate(() => { const s = __kit.below3e.el, f = document.querySelector('#f3e').getBoundingClientRect(), vv = visualViewport;
    return {head: s.querySelector('.dk-sheet-head').getClientRects().length, foot: s.querySelector('.dk-sheet-foot').getClientRects().length, fb: Math.round(f.bottom), vis: Math.round(vv.height + vv.offsetTop), below: s.classList.contains('dk-below')}; });
  tally.check(k.fb <= k.vis && !k.below, `${form}: the keyboard up: the field above it, the kit's own rules (item 4)`, k);
  if (EXPECT[form] === 'short') tally.check(!k.head && !k.foot, `${form}: on short with the keyboard up the head and the foot fold away (item 7)`, k);
  await p.evaluate(() => document.activeElement.blur());
  await kbDown(p);
  await backed(p);
  // item 6: the bar for picking on the page, low, its buttons 48 px; back drops it
  await p.evaluate(() => document.querySelector('#pick3e').click());
  await waitFor(p, () => !!document.querySelector('.dk-pickbar'), null, 5000, 'the pick bar'); await rest(p, 'the pick bar');
  const pb = await p.evaluate(() => { const b = document.querySelector('.dk-pickbar').getBoundingClientRect();
    return {bottom: Math.round(b.bottom), ih: innerHeight, l: Math.round(b.left), r: Math.round(b.right), iw: innerWidth,
            small: [...document.querySelectorAll('.dk-pickbar button')].filter(x => x.getBoundingClientRect().height < 47.5).length}; });
  tally.check(pb.bottom <= pb.ih && pb.bottom >= pb.ih - 60 && pb.l >= 0 && pb.r <= pb.iw && !pb.small, `${form}: the pick bar at the foot, on the screen, 48 px buttons (item 6)`, pb);
  await backed(p);
  tally.check(await p.evaluate(() => !document.querySelector('.dk-pickbar')), `${form}: back drops the pick bar`);
  // item 5 on wide: the band ends at a side sheet's edge (no scrim there, the page usable beside it)
  if (EXPECT[form] === 'wide') {
    await p.evaluate(() => document.querySelector('#band3e').click());
    await waitFor(p, () => !!document.querySelector('.dk-band'), null, 5000, 'the band'); await rest(p, 'the band');
    await p.evaluate(() => { window.__w3e = Devkit.sheet({title: 'A side panel'}); });
    await waitFor(p, () => window.__w3e && __w3e.el.classList.contains('dk-in'), null, 5000, 'the side panel'); await rest(p, 'the side panel');
    const w = await p.evaluate(() => ({band: Math.round(document.querySelector('.dk-band').getBoundingClientRect().right), left: Math.round(__w3e.el.getBoundingClientRect().left)}));
    tally.check(w.band <= w.left + 1, `${form}: the band ends at the side panel's edge (item 5)`, w);
    await backed(p); await backed(p);
  }
  // REVIEW LANE E (C1): while a side sheet is open <html> says so, with its width, and devkit:side is fired; a dialog
  // and a bottom sheet (narrow) say nothing
  await p.evaluate(() => { window.__sideEv = []; document.addEventListener('devkit:side', e => __sideEv.push(e.detail.width)); window.__se = Devkit.sheet({title: 'A side sheet'}); });
  await waitFor(p, () => window.__se && __se.el.classList.contains('dk-in'), null, 5000, 'the side sheet'); await rest(p, 'the side sheet');
  const so = await p.evaluate(() => ({attr: document.documentElement.hasAttribute('data-dk-side'), v: getComputedStyle(document.documentElement).getPropertyValue('--dk-side-open').trim(),
    w: __se.el.offsetWidth, api: Devkit.sideOpen(), ev: __sideEv.slice()}));
  if (EXPECT[form] === 'narrow') tally.check(!so.attr && so.api === 0, `${form}: a bottom sheet is no side sheet (no data-dk-side) (review C1)`, so);
  else tally.check(so.attr && so.v === so.w + 'px' && so.api === so.w && so.ev.includes(so.w), `${form}: a side sheet open: data-dk-side, --dk-side-open its width, devkit:side fired (review C1)`, so);
  await backed(p);
  tally.check(await p.evaluate(() => !document.documentElement.hasAttribute('data-dk-side') && Devkit.sideOpen() === 0), `${form}: the side sheet closed: data-dk-side gone (review C1)`);
  await p.evaluate(() => { window.__sd = Devkit.sheet({title: 'A dialog', dialog: true, content: 'x'}); });
  await waitFor(p, () => window.__sd && __sd.el.classList.contains('dk-in'), null, 5000, 'the dialog'); await rest(p, 'the dialog');
  tally.check(await p.evaluate(() => !document.documentElement.hasAttribute('data-dk-side')), `${form}: a dialog is no side sheet (review C1)`);
  await backed(p);
  // REVIEW LANE E (C2): rows that edit a list -- each row ✎ and ×, 48 px, named by the row; the adds under them
  await p.evaluate(() => {
    window.__rw = {edit: [], remove: [], add: 0};
    const box = document.createElement('div');
    window.__rs = Devkit.sheet({title: 'Rows', content: box});
    window.__rows = Devkit.rows(box, {items: ['first row', 'second row'], draw: it => it,
      editLabel: it => 'Change ' + it, removeLabel: it => 'Remove ' + it,
      edit: i => __rw.edit.push(i), remove: i => __rw.remove.push(i), adds: [{label: '＋ word', run: () => __rw.add++}]});
  });
  await waitFor(p, () => window.__rs && __rs.el.classList.contains('dk-in'), null, 5000, 'the sheet of rows'); await rest(p, 'the sheet of rows');
  const rw = await p.evaluate(() => { const bs = [...__rs.el.querySelectorAll('.dk-rows button, .dk-rows-adds button')];
    return {n: __rs.el.querySelectorAll('.dk-rows-row').length, small: bs.filter(b => { const r = b.getBoundingClientRect(); return r.width < 47.5 || r.height < 47.5; }).length,
            names: [...__rs.el.querySelectorAll('.dk-rows-row button')].map(b => b.getAttribute('aria-label'))}; });
  tally.check(rw.n === 2 && !rw.small && rw.names.join('|') === 'Change first row|Remove first row|Change second row|Remove second row', `${form}: rows: each with ✎ and ×, every target 48 px, named by its row (review C2)`, rw);
  // a tap in the sheet of rows, and the call it makes heard (__rw changed)
  const tapIn = async sel => {
    await p.evaluate(s => __rs.el.querySelector(s).scrollIntoView({block: 'nearest'}), sel);
    await rest(p, 'the row in view');
    const r = await p.evaluate(s => { const q = __rs.el.querySelector(s).getBoundingClientRect(); return {x: q.x + q.width / 2, y: q.y + q.height / 2}; }, sel);
    const w = await watch(() => p.evaluate(() => JSON.stringify(__rw)), 'the call of ' + sel);
    await p.touchscreen.tap(r.x, r.y);
    try { await w.changed({ms: 5000}); } catch (_) { /* no call: the check says so */ }
    await rest(p, 'the rows after the tap');
  };
  await tapIn('.dk-rows-row:nth-child(2) .dk-rows-remove'); await tapIn('.dk-rows-row:nth-child(1) .dk-rows-edit'); await tapIn('.dk-rows-adds button');
  tally.check(await p.evaluate(() => JSON.stringify(__rw) === JSON.stringify({edit: [0], remove: [1], add: 1})), `${form}: rows: × and ✎ call the page with the row, ＋ its add (review C2)`, await p.evaluate(() => JSON.stringify(__rw)));
  await backed(p);
}
const BREAKS3E = {
  'the sheet head a <header> again': t => t.replace("var head = el('div', 'dk-sheet-head');", "var head = el('header', 'dk-sheet-head');"),
  'blockTap not exclusive': t => t.replace('if (o.exclusive) {', 'if (false) {'),
  'the ✎ waits for a click': t => t.replace("pen.addEventListener('pointerup', function () { setTimeout(function () { if (!pen.hidden && picked) act(); }, 80); });", ''),
  // review lane E
  'the band with Done at its start again': t => t.replace("    bar.appendChild(done);\n    document.body.appendChild(bar);", "    bar.insertBefore(done, bar.firstChild);\n    document.body.appendChild(bar);"),
  'no word of a side sheet open': {form: 'tablet-sideways', mangle: t => t.replace("if (w) { root.setAttribute('data-dk-side', '');", "if (false) {")},
};
async function broken3e() {
  console.log('\n3E: broken kits are caught');
  for (const [name, b] of Object.entries(BREAKS3E)) {
    const mangle = b.mangle || b, bform = b.form || 'phone';
    const handler = async route => { const r = await route.fetch(); const t = await r.text(); await route.fulfill({response: r, body: mangle(t)}); };
    // the page of additions3e under the broken kit: its checks must fail
    const keep = dev.newPage;
    dev.newPage = async form => { const pg = await keep(form); await pg.context().route(u => /\/lib\/devkit\.js$/.test(u.pathname), handler); return pg; };
    console.log('  (what follows is the broken kit "' + name + '": its FAIL lines are expected)');
    const mine = tally = checks('the broken kit "' + name + '"');      // what a broken kit does is not the kit's result
    // caught means one of its checks said no; a pass that stopped before any did proves nothing, and is red
    let why;
    try { await additions3e(bform); } catch (e) { why = String(e.message).slice(0, 400); console.log('  (the broken pass stopped: ' + why + ')'); }
    finally { tally = SUITE; }
    dev.newPage = keep;
    const failed = mine.counts().failed;
    tally.check(failed > 0, '3E broken kit: ' + name + ' — caught (' + failed + ' of its checks failed)', why);
    await dev.page.context().close();
  }
}

async function shots(dir) {
  console.log('\nscreenshots into ' + dir);
  await Deno.mkdir(dir, {recursive: true});
  const made = [];
  for (const form of Object.keys(FORMS)) {
    await clearDrafts();
    const p = dev.page = await dev.newPage(form);
    dev.form = form;
    await openKit(p);
    await p.screenshot({path: `${dir}/${form}--1-top.png`});
    await openSheet(p);
    await p.screenshot({path: `${dir}/${form}--2-sheet.png`});
    await backed(p);
    await bring(p, '#decks');
    await longPress(p, '#decks li:nth-child(2)');
    await tap(p, '#decks li:nth-child(4)');
    await p.screenshot({path: `${dir}/${form}--3-select.png`});
    await backed(p);
    await bring(p, '#steps', 0.05);
    await p.screenshot({path: `${dir}/${form}--4-steps.png`});
    await bring(p, '#panes', 0.05);
    await p.screenshot({path: `${dir}/${form}--5-panes.png`});
    await bring(p, '#kb', 0.3);
    await tapField(p, '#kb');
    await p.evaluate(() => { const f = document.querySelector('#kb'); const i = f.value.indexOf('دوست'); f.setSelectionRange(i, i + 4); });
    await kbUp(p);
    await p.screenshot({path: `${dir}/${form}--6-keyboard.png`});
    await dev.keyboard(false);
    made.push(form);
    await p.context().close();
  }
  const cap = {'1-top': 'the page', '2-sheet': 'a sheet', '3-select': 'the select mode (two chosen)', '4-steps': 'steps',
               '5-panes': 'two panes', '6-keyboard': 'the keyboard up (its share of the screen cut off), the bar on it'};
  let body = '';
  for (const [k, c] of Object.entries(cap)) {
    body += `<h2>${c}</h2><div class="row">` + made.map(f => `<figure><img src="${f}--${k}.png" alt="${FORMS[f].label}: ${c}"><figcaption>${FORMS[f].label}<br>${FORMS[f].w}×${FORMS[f].h}</figcaption></figure>`).join('') + '</div>';
  }
  await Deno.writeTextFile(dir + '/index.html', `<!doctype html><meta charset="utf-8"><title>Device kit samples</title>
<style>body{font:15px system-ui,sans-serif;margin:16px;background:#f3eff1;color:#241e21}.row{display:flex;gap:16px;align-items:flex-start;overflow-x:auto}
figure{margin:0}img{height:420px;border:1px solid #ccc;background:#fff}figcaption{font-size:13px;color:#635358}</style>
<h1>The device kit (a0.7.1, 2C): the samples page /m/__kit/ in the five forms</h1>
<p>Made by tests/app_kit.mjs (KIT_SHOTS) through the launcher, by touch. The keyboard shots are the page as the keyboard leaves it (the keyboard itself is not drawn).</p>${body}`);
}

/* ======================= 4B: the jobs' pieces (KIT_4B=only: these alone) ======================= */
async function additions4b(form) {
  console.log('\n4B additions, ' + FORMS[form].label);
  const p = dev.page = await dev.newPage(form);      // a page of its own, as 3C's and 3D's take
  dev.form = form;
  await openKit(p);
  await p.evaluate(() => {
    const box = document.createElement('div'); box.id = 'k4b'; document.body.prepend(box);
    window.__k4b = Devkit.tiles(box, {label: 'Pick', value: 'a', items: [{v: 'a', title: 'One', sub: 'the first'},
      {v: 'b', title: 'Two', sub: 'the second'}, {v: 'c', title: 'Three', off: true}]});
  });
  const t = await rect(p, '#k4b .dk-tile[data-v=b]');
  tally.check(t && t.h >= 63.5 && t.w >= 200, `4B ${form}: a tile is 64 px high and as wide as its place`, t);
  await tap(p, '#k4b .dk-tile[data-v=b]');
  tally.check(await p.evaluate(() => __k4b.value() === 'b' &&
    document.querySelector('#k4b [data-v=b]').getAttribute('aria-checked') === 'true' &&
    document.querySelector('#k4b [data-v=a]').getAttribute('aria-checked') === 'false'), `4B ${form}: a tap chooses it (role=radio, aria-checked)`);
  await tap(p, '#k4b .dk-tile[data-v=c]');
  tally.check(await p.evaluate(() => __k4b.value() === 'b'), `4B ${form}: a tile that cannot be chosen is not`);
  await p.focus('#k4b [data-v=b]');
  await p.keyboard.press('ArrowDown');
  tally.check(await p.evaluate(() => __k4b.value() === 'a'), `4B ${form}: the arrow keys move the choice, past the one that cannot be chosen`);
  const w = await p.evaluate(() => {
    const now = 1000;
    return [Devkit.jobWords({state: 'taken', stage: 'person', taken_by_name: 'Desk', args: {}, heard: 990}, now).title,
            Devkit.jobWords({state: 'taken', stage: 'recording', progress: [100, 192], taken_by_name: 'Desk', args: {}, heard: 990}, now).line,
            Devkit.jobWords({state: 'taken', stage: 'transcribing', taken_by_name: 'Desk', args: {}, heard: 100}, now).line,
            Devkit.jobWords({state: 'failed', reason: 'it broke', taken_by_name: 'Desk', args: {}}, now).line,
            Devkit.jobWords({kind: 'record-transcribe', state: 'taken', stage: 'review', taken_by_name: 'Desk', args: {review: true}}, now)
              .steps.map(s => s.t + ':' + s.s).join(',')];
  });
  tally.check(w[0] === 'Waiting for somebody at Desk' && /^1:40 of 3:12 · /.test(w[1]) &&
        w[3] === 'Desk said: it broke.', `4B ${form}: the card's words name the computer`, w);
  tally.check(/last heard 15 min ago/.test(w[2]), `4B ${form}: a state heard long ago says when`, w[2]);
  tally.check(w[4] === 'Sent:past,Recorded:past,Transcribed:past,Reviewed there:now,Back here:next', `4B ${form}: the steps of a reviewed transcript`, w[4]);
}

try {
  // KIT_ONLY=<form>: that form's pass alone (while mending one check); the release runs everything
  const only = Deno.env.get('KIT_ONLY');
  const only3c = Deno.env.get('KIT_3C') === 'only', only3d = Deno.env.get('KIT_3D') === 'only', only3e = Deno.env.get('KIT_3E') === 'only';
  const only4b = Deno.env.get('KIT_4B') === 'only';
  // KIT_C=only: drafts/progress/IME in every form, the bridge's hooks, the shortcuts and vertical text alone
  if (Deno.env.get('KIT_LATE') === 'only') { await lateReads(); throw 'only'; }
  if (Deno.env.get('KIT_REAL') === 'only') { await realShortcuts(); throw 'only'; }
  // KIT_B=only: the turns, the mouse, the pages that load the kit and the broken kits alone
  if (Deno.env.get('KIT_B') === 'only') { await turns(); await mouse(); await hooks(); await broken(); throw 'only'; }
  // KIT_V=only: vertical text alone
  if (Deno.env.get('KIT_V') === 'only') { await verticalText(); throw 'only'; }
  if (Deno.env.get('KIT_C') === 'only') {
    await lateReads();
    for (const form of Object.keys(FORMS)) await bridgeHooks(form);
    await shortcutsKit();
    await realShortcuts();
    await verticalText();
    if (!Deno.env.get('KIT_C_FAST')) for (const form of Object.keys(FORMS)) await lasting(form);
    throw 'only';
  }
  for (const form of Object.keys(FORMS)) if (!only3c && !only3d && !only3e && !only4b && (!only || only === form)) await perForm(form);
  // 4B, before the broken kit (which leaves the page closed) (KIT_4B=only: these alone)
  if (!only || Deno.env.get('KIT_4B')) for (const form of Object.keys(FORMS)) { await additions4b(form); await dev.page.context().close(); }
  if (Deno.env.get('KIT_4B') === 'only') throw 'only';
  if (!only && !only3c && !only3d && !only3e && !only4b) {
    await turns();
    for (const form of Object.keys(FORMS)) await lasting(form);
    await lateReads();
    for (const form of Object.keys(FORMS)) await bridgeHooks(form);
    await shortcutsKit();
    await realShortcuts();
    await verticalText();
    await mouse();
    await hooks();
    await broken();
  }
  // 3E (KIT_3E=only: these alone)
  if ((!only || Deno.env.get('KIT_3E')) && !only3c && !only3d) { for (const form of Object.keys(FORMS)) { await additions3e(form); await dev.page.context().close(); } await broken3e(); }
  if (Deno.env.get('KIT_3E') === 'only') throw 'only';
  // 3D, before 3C's broken kit (which leaves the page closed) (KIT_3D=only: these alone)
  if (!only || Deno.env.get('KIT_3D')) for (const form of Object.keys(FORMS)) { await additions3d(form); await dev.page.context().close(); }
  // 3C (KIT_3C=only: these alone)
  if ((!only || Deno.env.get('KIT_3C')) && !only3d) {
    for (const form of Object.keys(FORMS)) await additions(form);
    await recorder();
    await broken3c();
  }
  if (Deno.env.get('KIT_SHOTS')) await shots(Deno.env.get('KIT_SHOTS'));
} catch (e) {
  if (e !== 'only') tally.check(false, 'the suite ran to its end', e.stack || e.message);
} finally {
  await dev.close();
}
SUITE.done();
