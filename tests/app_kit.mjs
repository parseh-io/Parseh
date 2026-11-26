// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DEVICE KIT, MEASURED (a0.7.1 lane 2C; docs/app-ui.md sections 3, 4 and "6. The kit, as built").

     deno run --allow-all tests/app_kit.mjs            (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     KIT_SHOTS=<dir> deno run --allow-all tests/app_kit.mjs   also writes the samples page in every form

   Through the launcher's harness (tests/applaunch.mjs): the app mode's device, its page of samples /m/__kit/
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
   (tests/test_drafts.py: no door, no page; tests/mobile_pages.mjs stays green). */
import { startDevice, settle, FORMS } from './applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const EXPECT = {'phone': 'narrow', 'phone-sideways': 'short', 'tablet': 'medium', 'tablet-sideways': 'wide', 'split': 'medium'};
const results = [];
let UNDER_BROKEN = false;     // a broken kit's checks are expected to fail: said as such, then counted as one
function check(name, ok, detail = '') {
  results.push({name, ok: !!ok, detail});
  console.log((ok ? '  ok   ' : UNDER_BROKEN ? '  (fails, as it must) ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + detail : ''));
  return !!ok;
}

const dev = await startDevice({form: 'phone', headless: true,
                               run: Deno.env.get('HOME') + '/.cache/parseh-tests-tmp/a071-2c/kit-run'});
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
async function tap(p, sel) {
  const r = await rect(p, sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel);
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(120);
}
async function longPress(p, sel, ms = 650) {
  const r = await rect(p, sel);
  const x = r.x + r.w / 2, y = r.y + r.h / 2;
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
  await sleep(ms);
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  await sleep(150);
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
    await sleep(16);
  }
  await sleep(120);
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  // a fling goes on after the finger lifts: wait until the page is still, or the next tap lands on what moved there
  let last = await p.evaluate(() => scrollY);
  for (let k = 0; k < 30; k++) {
    await sleep(120);
    const now = await p.evaluate(() => scrollY);
    if (Math.abs(now - last) < 0.5) break;
    last = now;
  }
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
  await sleep(300);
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
async function keyboardChecks(p, form, tag = '') {
  await bring(p, '#kb', 0.3);
  await tap(p, '#kb');
  const range = await p.evaluate(() => { const f = document.querySelector('#kb'); const i = f.value.indexOf('دوست');
    f.setSelectionRange(i, i + 4); return [i, i + 4]; });
  const formBefore = await html(p, 'data-form');
  dev.page = p; dev.form = form;
  await dev.keyboard(true);
  await sleep(400);
  const m = await p.evaluate(() => {
    const bar = document.querySelector('.dk-keybar'), f = document.querySelector('#kb'), top = document.querySelector('.top');
    const b = bar.getBoundingClientRect(), r = f.getBoundingClientRect(), t = top.getBoundingClientRect();
    const vv = visualViewport;
    return {hidden: bar.hidden, barTop: b.top, barBottom: b.bottom, edge: vv.offsetTop + vv.height, fTop: r.top,
            fBottom: r.bottom, topH: t.height, topBottom: t.bottom, kb: document.documentElement.getAttribute('data-keyboard'),
            form: document.documentElement.getAttribute('data-form'), h: innerHeight};
  });
  const formOk = check(`${tag}${form}: the keyboard up leaves the form ${formBefore}`, m.form === formBefore && m.kb === 'up',
                       JSON.stringify(m));
  check(`${tag}${form}: the bar rides on the keyboard's edge`, !m.hidden && Math.abs(m.barBottom - m.edge) < 2, JSON.stringify(m));
  check(`${tag}${form}: the field is in view above the bar`, m.fTop < m.barTop - 16 && m.fBottom > 16 && m.fTop > -m.h,
        JSON.stringify(m));
  if (EXPECT[form] === 'short') check(`${tag}${form}: the top bar folded with the keyboard up`, m.topH === 0, JSON.stringify(m));
  await tap(p, '.dk-keybar button:nth-of-type(2)');           // [ ]{tl}
  const after = await p.evaluate(() => { const f = document.querySelector('#kb');
    return {v: f.value, focus: document.activeElement === f}; });
  const want = '[دوست]{tl}';
  const selOk = check(`${tag}${form}: a tap on the bar wraps exactly the selection and keeps the focus`,
        after.v.slice(range[0], range[0] + want.length) === want && after.focus, JSON.stringify(after));
  await dev.keyboard(false);
  await sleep(300);
  check(`${tag}${form}: the keyboard down is a state gone`, !(await html(p, 'data-keyboard')));
  await p.evaluate(() => document.activeElement.blur());
  return {formOk, selOk};
}

async function openKit(p) {
  await p.goto(dev.base + '/m/__kit/', {timeout: 60000});
  await settle(p, 800);
}

/* ======================= every form, a fresh page each, by touch ======================= */
async function perForm(form) {
  console.log('\n' + FORMS[form].label + ' (' + FORMS[form].w + 'x' + FORMS[form].h + ')');
  await clearDrafts();
  const p = await dev.newPage(form);
  dev.page = p; dev.form = form;
  try {
    await openKit(p);
    check(`${form}: data-form is ${EXPECT[form]}`, (await html(p, 'data-form')) === EXPECT[form], await html(p, 'data-form'));
    const small = await p.evaluate(smallTargets());
    check(`${form}: every tap area at least 48 px`, small.length === 0, small.join(', '));
    check(`${form}: no sideways scroll`, (await p.evaluate(sideways)) <= 0);

    // a sheet
    await openSheet(p);
    const pl = await sheetPlace(p);
    check(`${form}: the sheet is ${EXPECT[form] === 'narrow' ? 'at the bottom' : 'at the right'}`, sheetRight(pl, form) === '', sheetRight(pl, form));
    check(`${form}: the sheet is a named dialog with the focus in it`, pl && pl.role === 'dialog' && pl.name && pl.focusIn, JSON.stringify(pl));
    const inSheet = await p.evaluate(smallTargets('.dk-sheet.dk-in'));
    check(`${form}: every tap area in the sheet at least 48 px (its × too)`, inSheet.length === 0, inSheet.join(', '));
    await p.evaluate(() => { window.__still = 'the same page'; });
    const urlBefore = p.url();
    await dev.back();
    await sleep(450);
    check(`${form}: back closes the sheet first, and only it`,
          !(await p.$('.dk-sheet')) && p.url() === urlBefore && (await p.evaluate(() => window.__still)) === 'the same page');

    // a dialog
    await tap(p, '#ask-name');
    await p.waitForSelector('.dk-sheet.dk-dialog.dk-in');
    await sleep(250);
    const dl = await sheetPlace(p);
    const centred = Math.abs((dl.left + dl.right) / 2 - dl.w / 2) < 2 && Math.abs((dl.top + dl.bottom) / 2 - dl.h / 2) < 2;
    check(`${form}: the dialog is ${EXPECT[form] === 'narrow' ? 'a bottom sheet' : 'centred'}`,
          EXPECT[form] === 'narrow' ? Math.abs(dl.bottom - dl.h) < 2 : centred, JSON.stringify(dl));
    await dev.back();
    await sleep(350);
    check(`${form}: back cancels the dialog`, !(await p.$('.dk-sheet')));

    // select
    await bring(p, '#decks');
    await longPress(p, '#decks li:nth-child(2)');
    let s = await p.evaluate(() => ({on: document.querySelector('#decks').classList.contains('dk-selecting'),
      n: document.querySelectorAll('#decks .dk-chosen').length, bar: document.querySelector('.dk-actionbar').getBoundingClientRect().toJSON(),
      text: document.querySelector('.dk-actionbar .dk-count').textContent, w: innerWidth, h: innerHeight}));
    check(`${form}: a long press enters the select mode with that item`, s.on && s.n === 1, JSON.stringify(s));
    check(`${form}: the action bar is inside the screen`, s.bar.left >= -0.5 && s.bar.right <= s.w + 0.5 && s.bar.top >= -0.5 &&
          s.bar.bottom <= s.h + 0.5 && s.bar.height > 0, JSON.stringify(s.bar));
    if (EXPECT[form] === 'short') check(`${form}: the action bar is a rail at the right`, Math.abs(s.bar.right - s.w) < 1 && s.bar.top < 1, JSON.stringify(s.bar));
    else check(`${form}: the action bar is low`, s.bar.bottom > s.h * 0.85, JSON.stringify(s.bar));
    await tap(p, '#decks li:nth-child(4)');
    s = await p.evaluate(() => document.querySelector('.dk-actionbar .dk-count').textContent);
    check(`${form}: a tap adds an item (${s})`, s === '2 selected', s);
    const barSmall = await p.evaluate(smallTargets('.dk-actionbar'));
    check(`${form}: the action bar's targets at least 48 px`, barSmall.length === 0, barSmall.join(', '));
    await dev.back();
    await sleep(350);
    check(`${form}: back leaves the select mode`, await p.evaluate(() => !document.querySelector('#decks').classList.contains('dk-selecting')
          && document.querySelector('.dk-actionbar').hidden));

    // steps
    await bring(p, '#steps', 0.1);
    const st = await p.evaluate(() => ({mode: __kit.steps.mode(),
      shown: [...document.querySelectorAll('#steps [data-step]')].filter(n => n.getClientRects().length).length}));
    const oneWanted = ['narrow', 'short'].includes(EXPECT[form]);
    check(`${form}: steps ${oneWanted ? 'one per screen' : 'on one page'}`, oneWanted ? st.mode === 'one' && st.shown === 1 : st.mode === 'all' && st.shown === 3,
          JSON.stringify(st));
    if (oneWanted) {
      const nx = await rect(p, '#steps [data-dk=next]');
      const vw = await p.evaluate(() => [innerWidth, innerHeight]);
      if (EXPECT[form] === 'narrow') check(`${form}: Next is low (lower 40 %)`, nx.top >= vw[1] * 0.6 && nx.bottom <= vw[1] + 0.5, JSON.stringify(nx));
      else check(`${form}: Next is in the right third, low`, nx.left >= vw[0] * 2 / 3 && nx.bottom <= vw[1] + 0.5 && nx.top > vw[1] / 2, JSON.stringify(nx));
      await tap(p, '#steps [data-dk=next]');
      check(`${form}: Next goes to step 2`, (await p.evaluate(() => __kit.steps.index())) === 1);
      await dev.back();
      await sleep(350);
      check(`${form}: back goes back a step`, (await p.evaluate(() => __kit.steps.index())) === 0 && !(await p.$('.dk-sheet')));
    }

    // two panes
    await bring(p, '#panes', 0.15);
    const pn = await p.evaluate(() => { const a = document.querySelector('[data-pane=a]').getBoundingClientRect(),
      b = document.querySelector('[data-pane=b]').getBoundingClientRect(); return {two: __kit.panes.two(), a: a.toJSON(), b: b.toJSON()}; });
    if (EXPECT[form] === 'wide') check(`${form}: two panes side by side`, pn.two && pn.a.width > 0 && pn.b.width > 0 && pn.a.right <= pn.b.left, JSON.stringify(pn));
    else {
      check(`${form}: one pane at a time`, !pn.two && pn.a.width > 0 && pn.b.width === 0, JSON.stringify(pn));
      await bring(p, '#chapters li:nth-child(3)', 0.45);
      const under = await p.evaluate(() => { const r = document.querySelector('#chapters li:nth-child(3)').getBoundingClientRect();
        const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return [Math.round(r.top), e && e.outerHTML.slice(0, 80), scrollY]; });
      await tap(p, '#chapters li:nth-child(3)');
      const nowB = await p.evaluate(() => ({shown: __kit.panes.shown(), text: document.querySelector('#preview h3').textContent,
        li: document.querySelector('#chapters li:nth-child(3)').getBoundingClientRect().toJSON(), h: innerHeight}));
      check(`${form}: an item opens the second pane`, nowB.shown === "b" && nowB.text === "Chapter 3", JSON.stringify([under, nowB]));
      const said = await dev.back();
      await sleep(350);
      check(`${form}: back returns to the list`, (await p.evaluate(() => __kit.panes.shown())) === 'a', said);
    }

    // the keyboard, its bar, the selection
    await keyboardChecks(p, form);
    check(`${form}: still no sideways scroll at the end`, (await p.evaluate(sideways)) <= 0);
    check(`${form}: no error on the page`, p.errors.length === 0, p.errors.join(' | '));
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
  const firstBlock = () => p.evaluate(() => {
    for (const n of document.querySelectorAll('p,li,h1,h2,h3,h4,h5,blockquote,pre,dt,dd,tr,[data-block],[data-item]')) {
      const r = n.getBoundingClientRect(); if (r.height && r.bottom > 1) return n.textContent.replace(/\s+/g, ' ').trim().slice(0, 60); }
  });
  const words = await firstBlock();
  for (const form of ['phone-sideways', 'tablet', 'tablet-sideways', 'split', 'phone']) {
    await dev.turn(form);
    await sleep(350);
    const got = await firstBlock();
    check(`turned to ${form}: data-form ${EXPECT[form]}, not reloaded, the same words at the top`,
          (await html(p, 'data-form')) === EXPECT[form] && (await p.evaluate(() => window.__mark)) === 'not reloaded' && got === words,
          `${await html(p, 'data-form')} / ${got} vs ${words}`);
  }
  // an open sheet with typed text in it, through every turn
  await openSheet(p);
  await tap(p, '#sheet-field');
  await p.keyboard.type('یادداشت note');
  for (const form of ['phone-sideways', 'tablet', 'tablet-sideways', 'split', 'phone']) {
    await dev.turn(form);
    await sleep(350);
    const pl = await sheetPlace(p);
    const v = await p.evaluate(() => { const f = document.querySelector('#sheet-field'); return f && f.value; });
    check(`turned to ${form}: the sheet still open, ${EXPECT[form] === 'narrow' ? 'at the bottom' : 'at the right'}, the text in it`,
          sheetRight(pl, form) === '' && v === 'یادداشت note', sheetRight(pl, form) + ' ' + v);
  }
  check('turning: no error on the page', p.errors.length === 0, p.errors.join(' | '));
  await p.context().close();
}

/* ======================= drafts, progress and IME, on a phone ======================= */
async function lasting() {
  console.log('\ndrafts and long work, on a phone');
  await clearDrafts();
  const p = dev.page = await dev.newPage('phone');
  dev.form = 'phone';
  await openKit(p);
  await bring(p, '#draft', 0.3);
  await tap(p, '#draft');
  await p.keyboard.type('سلام دنیا');
  await sleep(1300);                                   // at most 1 s after the last key
  const kept = await api('GET', 'kit:draft');
  check('a draft is on the server a moment after typing', kept.draft && kept.draft.value.text === 'سلام دنیا', JSON.stringify(kept));
  await p.reload();
  await settle(p, 800);
  await sleep(500);
  check('the draft is back after a reload', (await p.evaluate(() => document.querySelector('#draft').value)) === 'سلام دنیا');
  // typed, and at once to the background, and the system kills the server
  await bring(p, '#draft', 0.3);
  await tap(p, '#draft');
  await p.evaluate(() => { const f = document.querySelector('#draft'); f.setSelectionRange(f.value.length, f.value.length); });
  await p.keyboard.type(' و بیشتر');
  await dev.background();
  await sleep(400);
  const flushed = await api('GET', 'kit:draft');
  check('going to the background saves at once', flushed.draft && flushed.draft.value.text === 'سلام دنیا و بیشتر', JSON.stringify(flushed));
  // the steps reached, and the long task started
  await bring(p, '#steps', 0.1);
  await dev.resume();
  await tap(p, '#steps [data-dk=next]');
  await sleep(300);
  await bring(p, '#task-start', 0.4);
  await tap(p, '#task-start');
  await sleep(2600);
  const v1 = await p.evaluate(() => document.querySelector('#task progress').value);
  check('the long task shows progress', v1 > 0, String(v1));
  await dev.background();
  await dev.killBySystem();
  await settle(p, 800);
  await sleep(2500);
  const back = await p.evaluate(() => ({text: document.querySelector('#draft').value, step: __kit.steps.index(),
    task: !document.querySelector('#task').hidden, v: document.querySelector('#task progress').value,
    line: document.querySelector('#task .dk-progress-line').textContent}));
  check('after a kill: the draft is back', back.text === 'سلام دنیا و بیشتر', JSON.stringify(back));
  check('after a kill: the step reached is back', back.step === 1, JSON.stringify(back));
  check('after a kill: the progress is drawn from the server and goes on', back.task && back.v > v1 && /of 40 s/.test(back.line),
        JSON.stringify(back) + ' before ' + v1);
  // a resume re-reads what changed meanwhile
  await api('PUT', 'kit:draft', {value: {text: 'changed on the server meanwhile'}});
  await dev.background();
  await dev.resume();
  await sleep(800);
  check('a resume brings back what the server holds', (await p.evaluate(() => document.querySelector('#draft').value)) === 'changed on the server meanwhile');

  console.log('\nIME composition, on a phone');
  await bring(p, '#ime', 0.3);
  await tap(p, '#ime');
  await p.cdp.send('Input.imeSetComposition', {text: 'にほ', selectionStart: 2, selectionEnd: 2});
  await p.keyboard.press('Enter');
  await sleep(150);
  const midLog = await p.evaluate(() => document.querySelector('#log').textContent);
  check('Enter mid-composition does nothing', !/acted/.test(midLog), midLog);
  await p.cdp.send('Input.insertText', {text: '日本'});
  await sleep(100);
  await p.keyboard.press('Enter');
  await sleep(150);
  const endLog = await p.evaluate(() => document.querySelector('#log').textContent);
  check('Enter after the composition acts', /Enter acted on: .*日本/.test(endLog), endLog);
  await p.evaluate(() => document.activeElement.blur());
  await bring(p, '#s-sheets');
  await tap(p, '#ask-name');
  await p.waitForSelector('.dk-sheet.dk-dialog.dk-in');
  await sleep(250);
  await p.cdp.send('Input.imeSetComposition', {text: 'かな', selectionStart: 2, selectionEnd: 2});
  await p.keyboard.press('Enter');
  await sleep(200);
  check('a dialog is not confirmed by Enter mid-composition', !!(await p.$('.dk-sheet.dk-dialog.dk-in')));
  await p.cdp.send('Input.insertText', {text: '仮名'});
  await sleep(50);
  await p.keyboard.press('Enter');
  await sleep(350);
  const dlog = await p.evaluate(() => document.querySelector('#log').textContent);
  check('Enter after it confirms the dialog', !(await p.$('.dk-sheet')) && /仮名/.test(dlog), dlog);
  check('lasting: no error on the page', p.errors.length === 0, p.errors.join(' | '));
  await p.context().close();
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
  check('mouse: the form is wide whatever the pointer', (await html(p, 'data-form')) === 'wide');
  await p.click('#open-sheet');
  await p.waitForSelector('.dk-sheet.dk-in');
  await sleep(300);
  check('mouse: a side sheet', sheetRight(await sheetPlace(p), 'tablet-sideways') === '');
  await p.keyboard.press('Escape');
  await sleep(350);
  check('mouse: Escape is back, and closes the sheet', !(await p.$('.dk-sheet')));
  await p.click('#select-btn');
  await p.click('#decks li:nth-child(1)');
  check('mouse: Select, then a click selects', (await p.evaluate(() => document.querySelectorAll('#decks .dk-chosen').length)) === 1);
  await p.click('.dk-actionbar button:last-child');
  // hover reveals nothing: the controls that can be seen are the same before and after a pointer goes over each
  const visible = () => p.evaluate(() => [...document.querySelectorAll('button,a[href],input,[role=button]')].filter(n =>
    n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden').length);
  const before = await visible();
  for (const sel of ['#decks li:nth-child(2)', '#chapters li:nth-child(2)', '#open-sheet', '.dk-divider']) {
    await p.hover(sel);
    await sleep(60);
  }
  check('mouse: a hover adds no control', (await visible()) === before);
  await p.evaluate(() => document.querySelector('#panes').scrollIntoView());
  const s0 = await p.evaluate(() => __kit.panes.split());
  const d = await p.evaluate(() => { const r = document.querySelector('.dk-divider').getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height * 0.3}; });   // below the sticky bar, above the buttons
  await p.mouse.move(d.x, d.y);
  await p.mouse.down();
  await p.mouse.move(d.x + 150, d.y, {steps: 5});
  await p.mouse.up();
  const s1 = await p.evaluate(() => __kit.panes.split());
  check('mouse: the divider is dragged', s1 > s0 + 5, s0 + ' -> ' + s1);
  check('mouse: no error on the page', errs.length === 0, errs.join(' | '));
  await ctx.close();
}

/* ======================= the kit loaded where it should be, and nowhere else ======================= */
async function hooks() {
  console.log('\nthe kit on the app mode\'s own pages');
  const p = dev.page = await dev.newPage('tablet');
  for (const path of ['/m/books/', '/exercises/']) {
    await p.goto(dev.base + path, {timeout: 60000});
    await settle(p, 500);
    const got = await p.evaluate(() => ({kit: !!window.Devkit, form: document.documentElement.getAttribute('data-form'),
      app: document.documentElement.getAttribute('data-app')}));
    check(`${path}: the kit is loaded in the app mode and the form is set`, got.kit && got.form === 'medium' && got.app === 'android', JSON.stringify(got));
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
    if (!real.includes(from)) { check(`broken kit "${name}": the line to break is in lib/devkit.js`, false, from); continue; }
    await clearDrafts();
    const p = dev.page = await dev.newPage('tablet-sideways');
    dev.form = 'tablet-sideways';
    await p.route('**/lib/devkit.js', r => r.fulfill({status: 200, contentType: 'text/javascript', body: real.replace(from, to)}));
    await openKit(p);
    const n = results.length;
    console.log('  (what follows is the broken kit: its FAIL lines are expected)');
    let caught;
    if (name.startsWith('the keyboard')) caught = !(await keyboardChecks(p, 'tablet-sideways', '[broken] ')).formOk;
    else {
      await openSheet(p);
      await dev.back();
      await sleep(450);
      caught = !check('[broken] back closes the sheet first', !(await p.$('.dk-sheet')));
    }
    results.splice(n);                       // what a broken kit does is not the kit's result
    check(`broken kit "${name}" is caught by the suite`, caught);
    await p.context().close();
  }
}


/* ======================= 3C's additions (docs/app-ui.md, "What the kit must add"), in the five forms ======================= */
const PNG = new URL('../lib/icons/apple-touch-icon.png', import.meta.url).pathname;
async function fullSheet(p, form, tag = '') {
  await bring(p, '#s-3c', 0.1);
  await tap(p, '#open-full');
  await p.waitForSelector('.dk-sheet.dk-full.dk-in', {timeout: 5000});
  await sleep(350);
  const r = await p.evaluate(() => { const s = document.querySelector('.dk-sheet.dk-full.dk-in').getBoundingClientRect();
    return {l: s.left, r: s.right, t: s.top, b: s.bottom, w: innerWidth, h: innerHeight}; });
  let ok;
  if (EXPECT[form] === 'wide') ok = Math.abs(r.r - r.w) < 1 && r.t < 1 && Math.abs(r.b - r.h) < 2 && r.l > 0 && Math.abs((r.r - r.l) - Math.min(1140, r.w * 0.9)) < 2;
  else ok = r.l < 1 && r.t < 1 && Math.abs(r.r - r.w) < 1 && Math.abs(r.b - r.h) < 2;
  check(`${tag}${form}: the big sheet is ${EXPECT[form] === 'wide' ? 'a large side sheet (nine tenths)' : 'the whole window'}`, ok, JSON.stringify(r));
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
async function additions(form) {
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
    check(`${form}: every tap area in the big sheet at least 48 px`, inSheet.length === 0, inSheet.join(', '));
    const pv = await p.evaluate(() => { const a = document.querySelector('.kit-fullpanes [data-pane=a]').getBoundingClientRect(),
      b = document.querySelector('.kit-fullpanes [data-pane=b]').getBoundingClientRect();
      return {a: {t: a.top, b: a.bottom, l: a.left, r: a.right, h: a.height}, b: {t: b.top, b: b.bottom, l: b.left, r: b.right, h: b.height},
              h: innerHeight, stacked: __kit.fullPanes.stacked(), two: __kit.fullPanes.two(),
              btn: !!document.querySelector('#full-preview').getClientRects().length}; });
    if (EXPECT[form] === 'medium')
      check(`${form}: the preview stands above the fields, a third of the height at most`, pv.stacked && pv.b.b <= pv.a.t + 1 && pv.b.h <= pv.h / 3 + 2 && pv.b.h > 40, JSON.stringify(pv));
    else if (EXPECT[form] === 'wide')
      check(`${form}: the preview beside the fields`, pv.two && pv.a.r <= pv.b.l && pv.b.h > 200, JSON.stringify(pv));
    else {
      check(`${form}: one of fields and preview at a time`, !pv.stacked && !pv.two && pv.b.h === 0, JSON.stringify(pv));
      await tap(p, '#full-preview');
      await sleep(250);
      check(`${form}: Preview in the head swaps the fields for the preview`, (await p.evaluate(() => __kit.fullPanes.shown())) === 'b' &&
            await p.evaluate(() => document.querySelector('#full-preview').getAttribute('aria-pressed') === 'true'));
      await dev.back(); await sleep(300);
      check(`${form}: back from the preview returns to the fields, the sheet still open`,
            (await p.evaluate(() => __kit.fullPanes.shown())) === 'a' && !!(await p.$('.dk-sheet.dk-full.dk-in')));
      await p.evaluate(() => document.querySelector('#full-preview').setAttribute('aria-pressed', 'false'));
    }
    // 1 + 7: the keyboard up on the last field: the sheet spans the window that is left, the field in view in it
    await p.evaluate(() => { const a = document.querySelector('.kit-fullpanes [data-pane=a]'); a.scrollTop = 0; });
    const last = await p.evaluate(() => { const f = document.querySelector('#ff-5'); f.scrollIntoView({block: 'nearest'}); return true; });
    await tap(p, '#ff-5');
    await p.evaluate(() => { document.querySelector('.kit-fullpanes [data-pane=a]').scrollTop = 0; });
    await dev.keyboard(true); await sleep(600);
    const k = await fieldInSheet(p);
    const fullOk = check(`${form}: with the keyboard up the big sheet spans the window that is left (not counted twice)`,
      k.kb === 'up' && k.sTop < 1 && Math.abs(k.sBottom - k.h) < 2 && k.sH > k.h * 0.9, JSON.stringify(k));
    const viewOk = check(`${form}: the focused field is kept in view inside the sheet, above the bar`,
      // a field taller than the room left (a phone sideways): its top -- the caret's line -- is what is brought in
      k.id === 'ff-5' && k.fTop >= k.sTop - 1 && (k.fBottom <= k.barTop + 1 || (k.fTop <= k.barTop - 40 && k.fBottom - k.fTop > k.barTop - k.sTop - 40)),
      JSON.stringify(k));
    if (EXPECT[form] === 'medium') {
      const bh = await p.evaluate(() => document.querySelector('.kit-fullpanes [data-pane=b]').getBoundingClientRect().height);
      check(`${form}: the preview folds to its title while typing`, bh <= 49, String(bh));
    }
    await dev.keyboard(false); await sleep(400);
    await dev.back(); await sleep(400);
    check(`${form}: back closes the big sheet`, !(await p.$('.dk-sheet.dk-full')));
    // 4: the select bar's More, the range, and the hold on a second row
    await bring(p, '#decks');
    await longPress(p, '#decks li:nth-child(1)');
    await tap(p, '#decks li:nth-child(4)');
    const mr = await rect(p, '[data-dk=selmore]');
    check(`${form}: the select bar has More (48 px)`, mr && mr.w >= 47.5 && mr.h >= 47.5, JSON.stringify(mr));
    await tap(p, '[data-dk=selmore]');
    await p.waitForSelector('.dk-selmore-sheet.dk-in', {timeout: 4000}); await sleep(250);
    await tap(p, '#dk-sel-range'); await sleep(350);
    const rangeOk = check(`${form}: "Select between the first and the last ticked" ticks the four`,
      (await p.evaluate(() => document.querySelectorAll('#decks .dk-chosen').length)) === 4);
    await dev.back(); await sleep(300);
    await longPress(p, '#decks li:nth-child(2)');
    await longPress(p, '#decks li:nth-child(5)');
    check(`${form}: a hold on a second row ticks everything between (decision 2)`,
      (await p.evaluate(() => [...document.querySelectorAll('#decks li')].map(l => l.classList.contains('dk-chosen') ? 1 : 0).join(''))) === '011110');
    await dev.back(); await sleep(300);
    // 6: the picture slot, by the bridge's chooser
    await bring(p, '#slots', 0.2);
    dev.queueFiles([PNG]);
    await tap(p, '#slots .dk-slot[data-kind=image] .dk-slot-pick');
    await p.waitForSelector('#slots .dk-slot[data-kind=image][data-state=filled]', {timeout: 8000}).catch(() => {});
    const im = await p.evaluate(() => { const s = document.querySelector('#slots .dk-slot[data-kind=image]');
      return {state: s.getAttribute('data-state'), img: !!s.querySelector('img.dk-slot-thumb'), path: __kit.slotImage.value()}; });
    check(`${form}: a picture chosen fills the slot (thumbnail, path)`, im.state === 'filled' && im.img && im.path === 'images/apple-touch-icon.png', JSON.stringify(im));
    const slotSmall = await p.evaluate(smallTargets('#slots'));
    check(`${form}: the slots' targets at least 48 px`, slotSmall.length === 0, slotSmall.join(', '));
    await tap(p, '#slots .dk-slot[data-kind=image] .dk-slot-remove');
    check(`${form}: Remove empties the slot`, (await p.evaluate(() => __kit.slotImage.value())) === '');
    check(`${form}: no sideways scroll, no error (3C)`, (await p.evaluate(sideways)) <= 0 && p.errors.length === 0, p.errors.join(' | '));
    return {fullOk, viewOk, rangeOk};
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
    await p.waitForSelector('.dk-recorder.dk-in', {timeout: 4000}); await sleep(250);
    const ready = await p.evaluate(() => ({st: document.querySelector('.dk-recorder').getAttribute('data-rec'),
      line: document.querySelector('.dk-rec-line').textContent, big: document.querySelector('[data-dk=rec]').getBoundingClientRect().height}));
    check('recorder: Ready says the permission, a 96 px Record', ready.st === 'ready' && /asks whether Parseh may use the microphone/.test(ready.line) && ready.big >= 95, JSON.stringify(ready));
    await tap(p, '[data-dk=rec]');
    await p.waitForFunction(() => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recording', null, {timeout: 6000}).catch(() => {});
    await sleep(1500);
    check('recorder: recording shows the time', /^0:0[1-9]$/.test(await p.evaluate(() => document.querySelector('.dk-rec-time').textContent)));
    await tap(p, '[data-dk=rec]');
    await p.waitForFunction(() => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recorded', null, {timeout: 6000}).catch(() => {});
    await sleep(200);
    await tap(p, '[data-dk=use]'); await sleep(400);
    const got = await p.evaluate(() => __kit.recorded);
    check('recorder: Use it hands the recording over as the device made it (WebM/Opus, no conversion)',
      got && got.size > 1000 && /^audio\/webm$/.test(got.type) && /^recording-\d{8}-\d{6}\.webm$/.test(got.name), JSON.stringify(got));
    // sent to the background mid-recording: stopped, kept
    await tap(p, '#open-rec');
    await p.waitForSelector('.dk-recorder.dk-in', {timeout: 4000}); await sleep(200);
    await tap(p, '[data-dk=rec]'); await sleep(1300);
    await dev.background(); await sleep(500); await dev.resume(); await sleep(500);
    const bg = await p.evaluate(() => ({st: document.querySelector('.dk-recorder').getAttribute('data-rec'), note: document.querySelector('.dk-rec-note').textContent}));
    check('recorder: sent to the background mid-recording, it stops and keeps what was recorded', bg.st === 'recorded' && /stopped the recording/.test(bg.note), JSON.stringify(bg));
    await dev.back(); await sleep(300);
    check('recorder: back closes the recorder', !(await p.$('.dk-recorder')));
    // refused
    await p.evaluate(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); });
    await tap(p, '#open-rec'); await p.waitForSelector('.dk-recorder.dk-in'); await sleep(200);
    await tap(p, '[data-dk=rec]'); await sleep(400);
    const rf = await p.evaluate(() => ({st: document.querySelector('.dk-recorder').getAttribute('data-rec'), line: document.querySelector('.dk-rec-line').textContent,
      file: !!document.querySelector('[data-dk=recfile]').getClientRects().length}));
    check('recorder: refused, it says how to allow it and offers Choose a file', rf.st === 'refused' && /Android.s settings/.test(rf.line) && rf.file, JSON.stringify(rf));
    await dev.back(); await sleep(300);
    // a recording slot, filled by a recording
    await p.reload(); await settle(p, 600);
    await bring(p, '#slots', 0.3);
    await tap(p, '#slots .dk-slot[data-kind=audio] .dk-slot-rec');
    await p.waitForSelector('.dk-recorder.dk-in'); await sleep(200);
    await tap(p, '[data-dk=rec]'); await sleep(1200); await tap(p, '[data-dk=rec]');
    await p.waitForFunction(() => document.querySelector('.dk-recorder').getAttribute('data-rec') === 'recorded', null, {timeout: 6000}).catch(() => {});
    await tap(p, '[data-dk=use]');
    await p.waitForSelector('#slots .dk-slot[data-kind=audio][data-state=filled]', {timeout: 6000}).catch(() => {});
    const au = await p.evaluate(() => ({v: __kit.slotAudio.value(), play: !!document.querySelector('#slots .dk-slot[data-kind=audio] .dk-slot-play')}));
    check('a recording slot is filled by a recording (▶, the path)', /^audio\/recording-\d{8}-\d{6}\.webm$/.test(au.v) && au.play, JSON.stringify(au));
    check('recorder: no error on the page', p.errors.length === 0, p.errors.join(' | '));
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
    if (!real.includes(from)) { check(`broken kit "${name}": the line to break is there`, false, from); continue; }
    const n = results.length;
    const saved = dev.newPage;
    dev.newPage = async form => { const pg = await saved(form);
      await pg.route(new RegExp('/lib/devkit\\.' + kind + '(\\?|$)'), r => r.fulfill({status: 200, contentType: kind === 'js' ? 'text/javascript' : 'text/css', body: real.replace(from, to)}));
      return pg; };
    console.log('  (what follows is the broken kit: its FAIL lines are expected)');
    let out = {};
    try { out = await additions('phone'); } catch (e) { console.log('  (the broken pass stopped: ' + e.message + ')'); out = {}; }
    dev.newPage = saved;
    results.splice(n);
    check(`broken kit "${name}" is caught by the suite`, out[key] === false);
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
    check(`${form}: panes layout ${v} on this form`, await p.evaluate(() => __kit.p3d.mode()) === v);
  }
  await p.evaluate(() => __kit.p3d.layout('auto'));
  await p.evaluate(() => __kit.p3d.show('a'));
  // a long text's caret at its end, the keyboard up: above the row, by the text's own scroll (item 2)
  await p.evaluate(() => { const t = document.querySelector('#src3d'); t.focus(); t.setSelectionRange(t.value.length, t.value.length); t.scrollTop = 0; });
  await dev.keyboard(true); await sleep(500);
  await p.evaluate(() => { const t = document.querySelector('#src3d'); document.dispatchEvent(new Event('selectionchange')); Devkit.keepInView(t, document.querySelector('.dk-keybar:not([hidden])').offsetHeight); });
  await sleep(200);
  const c = await p.evaluate(() => { const c = Devkit.caret(document.querySelector('#src3d')); const bar = [...document.querySelectorAll('.dk-keybar')].find(b => !b.hidden);
    const m = bar.querySelector('[data-dk=more]').getBoundingClientRect(); return {bottom: c.bottom, top: c.top, barTop: bar.getBoundingClientRect().top, mr: m.right, ml: m.left, w: innerWidth}; });
  check(`${form}: a long text's caret at its end stands above the row (item 2)`, c.bottom <= c.barTop + 1 && c.top >= 0, JSON.stringify(c));
  check(`${form}: More stays on the screen at the row's end (item 3)`, c.mr <= c.w + 0.5 && c.ml >= 0, JSON.stringify(c));
  await tap(p, '.dk-keybar:not([hidden]) [data-dk=more]');
  await sleep(300);
  const m = await p.evaluate(() => ({second: !!document.querySelector('.dk-keybar:not([hidden]) .dk-keybar-more'), sheet: !!document.querySelector('.dk-keymore.dk-in'),
    focus: document.activeElement === document.querySelector('#src3d')}));
  if (EXPECT[form] === 'short')
    check(`${form}: More with the keyboard up is a second row in place of the first, the keyboard kept (item 6)`, m.second && !m.sheet && m.focus, JSON.stringify(m));
  else check(`${form}: More opens its sheet`, m.sheet && !m.second, JSON.stringify(m));
  await dev.back(); await sleep(250);
  check(`${form}: back closes More (the first row again)`, await p.evaluate(() => !document.querySelector('.dk-keybar-more') && !document.querySelector('.dk-keymore.dk-in')));
  await p.evaluate(() => document.activeElement.blur());
  await dev.keyboard(false); await sleep(300);
  // the text and its blocks by their source line (item 4)
  if (await p.evaluate(() => __kit.p3d.mode()) === 'one') await p.evaluate(() => __kit.p3d.show('b'));
  await sleep(150);
  await p.evaluate(() => __kit.l3d.toPreview(31, 0));
  await sleep(150);
  const ln = await p.evaluate(() => __kit.l3d.fromPreview());
  check(`${form}: Devkit.lines brings the preview to a source line and reads it back (item 4)`, ln === 31, String(ln));
  // a tap marks a block: its ✎ of 48 px; the ✎ gives the block (item 5)
  await p.evaluate(() => document.querySelector('#pv3d [data-src-line="31"]').scrollIntoView({block: 'center'}));
  await sleep(300);
  const b = await p.evaluate(() => { const e = document.querySelector('#pv3d [data-src-line="31"]'); const r = e.getBoundingClientRect(); return {x: r.left + 20, y: r.top + r.height / 2}; });
  await p.touchscreen.tap(b.x, b.y); await sleep(200);
  const pen = await rect(p, '.dk-pencil:not([hidden])');
  check(`${form}: a tap marks the block and puts a 48 px ✎ at its corner (item 5)`, pen && pen.w >= 47.5 && pen.h >= 47.5 &&
    await p.evaluate(() => !!document.querySelector('#pv3d .dk-picked')), JSON.stringify(pen));
  await tap(p, '.dk-pencil:not([hidden])');
  check(`${form}: the ✎ hands the block over`, await p.evaluate(() => __kit.picked3d) === 31);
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
  await sleep(300);
  const h = await p.evaluate(() => { const s = __h3e.el, t = s.querySelector('.dk-sheet-head h2').getBoundingClientRect(), x = s.querySelector('.dk-x').getBoundingClientRect();
    return {tag: s.querySelector('.dk-sheet-head').tagName, t: Math.round(t.height), xw: Math.round(x.width), xh: Math.round(x.height)}; });
  check(`${form}: a sheet's head is drawn under a page's header rules (item 1)`, h.tag !== 'HEADER' && h.t >= 16 && h.xw >= 47.5 && h.xh >= 47.5, JSON.stringify(h));
  await dev.back(); await sleep(250);
  await p.evaluate(() => document.documentElement.classList.remove('k3e'));
  // item 5: the band over the page's top bar, as tall, Done at its start, in the back order
  await bring(p, '#top3e', 0.1);
  await p.evaluate(() => document.querySelector('#band3e').click()); await sleep(250);
  const b = await p.evaluate(() => { const t = document.querySelector('#top3e').getBoundingClientRect(), b = document.querySelector('.dk-band').getBoundingClientRect();
    const d = document.querySelector('.dk-band .dk-band-done').getBoundingClientRect();
    return {tt: Math.round(t.top), th: Math.round(t.height), bt: Math.round(b.top), bh: Math.round(b.height), dl: Math.round(d.left), dw: Math.round(d.width), dh: Math.round(d.height)}; });
  check(`${form}: the band covers the bar, as tall, ✓ Done at its start, 48 px (item 5)`, Math.abs(b.bt - b.tt) <= 2 && b.bh >= b.th - 1 && b.dl <= 40 && b.dw >= 47.5 && b.dh >= 47.5, JSON.stringify(b));
  // item 2: while the mode is on, the block's own handlers do not run; the kit marks it
  await p.evaluate(() => { __kit.e3.pageTaps = 0; document.querySelector('#blk3e').scrollIntoView({block: 'center'}); });
  await sleep(300);
  const pt = await p.evaluate(() => { const r = document.querySelector('#blk3e [data-b="3"]').getClientRects()[0]; return {x: r.x + r.width / 2, y: r.y + r.height / 2}; });
  await p.touchscreen.tap(pt.x, pt.y); await sleep(250);
  const m = await p.evaluate(() => ({taps: __kit.e3.pageTaps, pen: !document.querySelector('.dk-pencil').hidden && [...document.querySelectorAll('.dk-pencil')].some(x => !x.hidden)}));
  check(`${form}: exclusive: the page's own taps on the block do not run, the ✎ comes (item 2)`, m.taps === 0 && m.pen, JSON.stringify(m));
  // item 3: the ✎ acts on its pointerup when the page cancels its touchend (no click follows)
  await p.evaluate(() => { __kit.e3.cancelTouch = true; __kit.e3.picked = null; });
  const pen = await p.evaluate(() => { const e = [...document.querySelectorAll('.dk-pencil')].find(x => !x.hidden); const r = e.getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2}; });
  await sleep(400);
  await p.touchscreen.tap(pen.x, pen.y); await sleep(300);
  check(`${form}: the ✎ acts with no click after the tap (item 3)`, await p.evaluate(() => __kit.e3.picked) === '3');
  await p.evaluate(() => { __kit.e3.cancelTouch = false; });
  await dev.back(); await sleep(250);
  check(`${form}: back closes the band (the mode off)`, await p.evaluate(() => !document.querySelector('.dk-band') && !__kit.e3.on));
  await p.evaluate(() => { __kit.e3.pageTaps = 0; }); await p.touchscreen.tap(pt.x, pt.y); await sleep(250);
  check(`${form}: out of the mode the page's own tap is the page's`, await p.evaluate(() => __kit.e3.pageTaps > 0 && [...document.querySelectorAll('.dk-pencil')].every(x => x.hidden)));
  // item 4: a sheet under the picture on narrow and medium, keyboard down; the kit's own sheet elsewhere
  await bring(p, '#vid3e', 0.1);
  await p.evaluate(() => document.querySelector('#below3e').click()); await sleep(350);
  const s4 = await p.evaluate(() => { const s = __kit.below3e.el.getBoundingClientRect(), v = document.querySelector('#vid3e').getBoundingClientRect();
    return {top: Math.round(s.top), vb: Math.round(v.bottom), w: Math.round(s.width), iw: innerWidth, below: __kit.below3e.el.classList.contains('dk-below')}; });
  if (EXPECT[form] === 'narrow' || EXPECT[form] === 'medium')
    check(`${form}: the sheet's top at the picture's foot, the whole width (item 4)`, s4.below && Math.abs(s4.top - s4.vb) <= 2 && s4.w === s4.iw, JSON.stringify(s4));
  else check(`${form}: the kit's own side sheet here (item 4)`, !s4.below, JSON.stringify(s4));
  // item 7: on short, the keyboard up: the head and the foot fold away, the field alone
  await p.evaluate(() => document.querySelector('#f3e').focus());
  await dev.keyboard(true); await sleep(500);
  const k = await p.evaluate(() => { const s = __kit.below3e.el, f = document.querySelector('#f3e').getBoundingClientRect(), vv = visualViewport;
    return {head: s.querySelector('.dk-sheet-head').getClientRects().length, foot: s.querySelector('.dk-sheet-foot').getClientRects().length, fb: Math.round(f.bottom), vis: Math.round(vv.height + vv.offsetTop), below: s.classList.contains('dk-below')}; });
  check(`${form}: the keyboard up: the field above it, the kit's own rules (item 4)`, k.fb <= k.vis && !k.below, JSON.stringify(k));
  if (EXPECT[form] === 'short') check(`${form}: on short with the keyboard up the head and the foot fold away (item 7)`, !k.head && !k.foot, JSON.stringify(k));
  await p.evaluate(() => document.activeElement.blur());
  await dev.keyboard(false); await sleep(300);
  await dev.back(); await sleep(250);
  // item 6: the bar for picking on the page, low, its buttons 48 px; back drops it
  await p.evaluate(() => document.querySelector('#pick3e').click()); await sleep(250);
  const pb = await p.evaluate(() => { const b = document.querySelector('.dk-pickbar').getBoundingClientRect();
    return {bottom: Math.round(b.bottom), ih: innerHeight, l: Math.round(b.left), r: Math.round(b.right), iw: innerWidth,
            small: [...document.querySelectorAll('.dk-pickbar button')].filter(x => x.getBoundingClientRect().height < 47.5).length}; });
  check(`${form}: the pick bar at the foot, on the screen, 48 px buttons (item 6)`, pb.bottom <= pb.ih && pb.bottom >= pb.ih - 60 && pb.l >= 0 && pb.r <= pb.iw && !pb.small, JSON.stringify(pb));
  await dev.back(); await sleep(250);
  check(`${form}: back drops the pick bar`, await p.evaluate(() => !document.querySelector('.dk-pickbar')));
  // item 5 on wide: the band ends at a side sheet's edge (no scrim there, the page usable beside it)
  if (EXPECT[form] === 'wide') {
    await p.evaluate(() => document.querySelector('#band3e').click()); await sleep(200);
    await p.evaluate(() => { window.__w3e = Devkit.sheet({title: 'A side panel'}); }); await sleep(600);
    const w = await p.evaluate(() => ({band: Math.round(document.querySelector('.dk-band').getBoundingClientRect().right), left: Math.round(__w3e.el.getBoundingClientRect().left)}));
    check(`${form}: the band ends at the side panel's edge (item 5)`, w.band <= w.left + 1, JSON.stringify(w));
    await dev.back(); await sleep(200); await dev.back(); await sleep(200);
  }
}
const BREAKS3E = {
  'the sheet head a <header> again': t => t.replace("var head = el('div', 'dk-sheet-head');", "var head = el('header', 'dk-sheet-head');"),
  'blockTap not exclusive': t => t.replace('if (o.exclusive) {', 'if (false) {'),
  'the ✎ waits for a click': t => t.replace("pen.addEventListener('pointerup', function () { setTimeout(function () { if (!pen.hidden && picked) act(); }, 80); });", ''),
};
async function broken3e() {
  console.log('\n3E: broken kits are caught');
  for (const [name, mangle] of Object.entries(BREAKS3E)) {
    const before = results.length;
    const handler = async route => { const r = await route.fetch(); const t = await r.text(); await route.fulfill({response: r, body: mangle(t)}); };
    // the page of additions3e under the broken kit: its checks must fail
    const keep = dev.newPage;
    dev.newPage = async form => { const pg = await keep(form); await pg.context().route(u => /\/lib\/devkit\.js$/.test(u.pathname), handler); return pg; };
    UNDER_BROKEN = true;
    try { await additions3e('phone'); } catch (e) { check('(broken kit) ran', false, e.message); }
    UNDER_BROKEN = false;
    dev.newPage = keep;
    const these = results.splice(before);
    const failed = these.filter(r => !r.ok).length;
    check('3E broken kit: ' + name + ' — caught (' + failed + ' of its checks failed)', failed > 0);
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
    await dev.back(); await sleep(350);
    await bring(p, '#decks');
    await longPress(p, '#decks li:nth-child(2)');
    await tap(p, '#decks li:nth-child(4)');
    await p.screenshot({path: `${dir}/${form}--3-select.png`});
    await dev.back(); await sleep(350);
    await bring(p, '#steps', 0.05);
    await p.screenshot({path: `${dir}/${form}--4-steps.png`});
    await bring(p, '#panes', 0.05);
    await p.screenshot({path: `${dir}/${form}--5-panes.png`});
    await bring(p, '#kb', 0.3);
    await tap(p, '#kb');
    await p.evaluate(() => { const f = document.querySelector('#kb'); const i = f.value.indexOf('دوست'); f.setSelectionRange(i, i + 4); });
    await dev.keyboard(true); await sleep(400);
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
  check(`4B ${form}: a tile is 64 px high and as wide as its place`, t && t.h >= 63.5 && t.w >= 200, JSON.stringify(t));
  await tap(p, '#k4b .dk-tile[data-v=b]');
  check(`4B ${form}: a tap chooses it (role=radio, aria-checked)`, await p.evaluate(() => __k4b.value() === 'b' &&
    document.querySelector('#k4b [data-v=b]').getAttribute('aria-checked') === 'true' &&
    document.querySelector('#k4b [data-v=a]').getAttribute('aria-checked') === 'false'));
  await tap(p, '#k4b .dk-tile[data-v=c]');
  check(`4B ${form}: a tile that cannot be chosen is not`, await p.evaluate(() => __k4b.value() === 'b'));
  await p.focus('#k4b [data-v=b]');
  await p.keyboard.press('ArrowDown');
  check(`4B ${form}: the arrow keys move the choice, past the one that cannot be chosen`, await p.evaluate(() => __k4b.value() === 'a'));
  const w = await p.evaluate(() => {
    const now = 1000;
    return [Devkit.jobWords({state: 'taken', stage: 'person', taken_by_name: 'Desk', args: {}, heard: 990}, now).title,
            Devkit.jobWords({state: 'taken', stage: 'recording', progress: [100, 192], taken_by_name: 'Desk', args: {}, heard: 990}, now).line,
            Devkit.jobWords({state: 'taken', stage: 'transcribing', taken_by_name: 'Desk', args: {}, heard: 100}, now).line,
            Devkit.jobWords({state: 'failed', reason: 'it broke', taken_by_name: 'Desk', args: {}}, now).line,
            Devkit.jobWords({kind: 'record-transcribe', state: 'taken', stage: 'review', taken_by_name: 'Desk', args: {review: true}}, now)
              .steps.map(s => s.t + ':' + s.s).join(',')];
  });
  check(`4B ${form}: the card's words name the computer`, w[0] === 'Waiting for somebody at Desk' && /^1:40 of 3:12 · /.test(w[1]) &&
        w[3] === 'Desk said: it broke.', JSON.stringify(w));
  check(`4B ${form}: a state heard long ago says when`, /last heard 15 min ago/.test(w[2]), w[2]);
  check(`4B ${form}: the steps of a reviewed transcript`, w[4] === 'Sent:past,Recorded:past,Transcribed:past,Reviewed there:now,Back here:next', w[4]);
}

try {
  // KIT_ONLY=<form>: that form's pass alone (while mending one check); the release runs everything
  const only = Deno.env.get('KIT_ONLY');
  const only3c = Deno.env.get('KIT_3C') === 'only', only3d = Deno.env.get('KIT_3D') === 'only', only3e = Deno.env.get('KIT_3E') === 'only';
  const only4b = Deno.env.get('KIT_4B') === 'only';
  for (const form of Object.keys(FORMS)) if (!only3c && !only3d && !only3e && !only4b && (!only || only === form)) await perForm(form);
  // 4B, before the broken kit (which leaves the page closed) (KIT_4B=only: these alone)
  if (!only || Deno.env.get('KIT_4B')) for (const form of Object.keys(FORMS)) await additions4b(form);
  if (Deno.env.get('KIT_4B') === 'only') throw 'only';
  if (!only && !only3c && !only3d && !only3e && !only4b) {
    await turns();
    await lasting();
    await mouse();
    await hooks();
    await broken();
  }
  // 3E (KIT_3E=only: these alone)
  if ((!only || Deno.env.get('KIT_3E')) && !only3c && !only3d) { for (const form of Object.keys(FORMS)) await additions3e(form); await broken3e(); }
  if (Deno.env.get('KIT_3E') === 'only') throw 'only';
  // 3D, before 3C's broken kit (which leaves the page closed) (KIT_3D=only: these alone)
  if (!only || Deno.env.get('KIT_3D')) for (const form of Object.keys(FORMS)) await additions3d(form);
  // 3C (KIT_3C=only: these alone)
  if ((!only || Deno.env.get('KIT_3C')) && !only3d) {
    for (const form of Object.keys(FORMS)) await additions(form);
    await recorder();
    await broken3c();
  }
  if (Deno.env.get('KIT_SHOTS')) await shots(Deno.env.get('KIT_SHOTS'));
} catch (e) {
  if (e !== 'only') check('the suite ran to its end', false, e.stack || e.message);
} finally {
  await dev.close();
}
const failed = results.filter(r => !r.ok);
console.log(`\n${results.length - failed.length} of ${results.length} checks passed`);
Deno.exit(failed.length ? 1 : 0);
