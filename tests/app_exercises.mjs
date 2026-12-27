// SPDX-License-Identifier: GPL-3.0-or-later
/* A DECK AND ITS EXERCISES, ON THE DEVICE (a0.7.1, lane 3C; docs/app-ui.md, "The exercise form and the deck pages"):

     deno run --allow-all tests/app_exercises.mjs           (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     EX_SHOTS=<dir> deno run --allow-all tests/app_exercises.mjs   also photographs the built screens in the five
                                                                   forms, with an index.html contact sheet

   Through the launcher's harness (tests/lib/applaunch.mjs): the device in a seeded tree, the device's limits on, headless,
   BY TOUCH (CDP taps, a long press, touch scrolls); the keyboard by a shrunken viewport.  What is made, moved, copied,
   deleted and put back is looked for in the deck's own files and API, never taken from the page's word:
     * the deck page in the five forms: no sideways scroll, every target >= 48 px, rows >= 72 px, + Add 56 px on a phone, in the bar on a tablet (review lane F2);
     * the grouped picker, Paste first (decision 7); a vocabulary card typed in, a picture by the chooser, a recording
       by the fake microphone, the preview swapped in on a phone, saved -> in the deck's file with its two files;
     * the keyboard up: the field in view in the big sheet, above the bar, the sheet the window's height;
     * the draft: across a reload (the form opens again by itself), a server restart; back and × close at once and
       keep it, the half-written card, Continue, Discard (decision 4);
     * select mode: More's range and the hold on a second row (decision 2), Move to A new deck… for real;
     * an exercise beside the list on a tablet sideways (decision 5), in its place on a phone, back to the list;
     * the form beside its preview in a large side sheet on a tablet sideways (decision 1), the preview above and
       folding while typing on a tablet upright (decision 3);
     * a follow-up made of selected exercises, its steps moved by ⋯ → Move to place…, saved;
     * a Jolly card holding a LaTeX drawing: the note, LaTeX drawing… in the bar's More (decision 6);
     * the deck deleted to the bin and put back from Settings (decision 8);
     * studying and cramming in the five forms: the card on the screen with its text, the answer shown, graded
       (the review's A1; EX_STUDY_ONLY=1 runs this part alone);
   and last the suite's own check: deliberately broken code (served through page.route) must make its checks fail. */
import { startDevice, FORMS } from './lib/applaunch.mjs';
import { cssProblems, walkScript } from './lib/kitmark.mjs';
import { checks, check, done, until, onPage, still, watch, tap as fingerTap } from './lib/check.mjs';

/* ITS WAITS (a0.8.7 tests rework, lane 2): no fixed pause between gestures.  After each one the suite waits for what
   it leads to -- a sheet in (.dk-in) or gone, the select mode and the rows ticked, the pane shown, the draft on the
   server, the deck's files and API -- and then for the page to stand still (rest()).  The taps are the toolbox's (the
   target standing still, nothing covering it); a long press holds until the kit has taken it. */
// the verdicts go to the suite's own set; the broken pass's go to a set of their own that is thrown away (its
// FAIL lines are expected: only "caught by the suite" counts), as the old tally's results.splice did
let sink = null;
function verdict(name, ok, detail = '') {
  const seen = ok || detail === '' || detail === undefined ? undefined : detail;
  if (sink) sink.check(!!ok, name, seen); else check(!!ok, name, seen);
  return !!ok;
}
const HOME = Deno.env.get('HOME');
const RUN = HOME + '/.cache/parseh-tests-tmp/app-exercises-run';
const SHOTS = Deno.env.get('EX_SHOTS') || '';
const PNG = new URL('../lib/icons/apple-touch-icon.png', import.meta.url).pathname;
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev'});
let p = dev.page;
const flags = {};
p.on('pageerror', e => { if (!flags.stack) { flags.stack = e.stack; console.log('  PAGEERROR ' + String(e.stack).slice(0, 900)); } });
await p.context().grantPermissions(['microphone', 'clipboard-read', 'clipboard-write'], {origin: dev.base});
const DECK = 'english/everyday-english';
const DECKDIR = dev.tree + '/exercises/' + DECK;
async function get(path) {
  const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, json: j, text: t};
}
async function send(method, path, body) {
  const r = await fetch(dev.base + path, {method, headers: {Cookie: 'parseh_app_key=' + dev.key, 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)});
  return r.status;
}
async function itemsOf(path) { return ((await get('/exercises/api/decks/' + path)).json || {}).items || []; }
async function exists(path) { try { await Deno.stat(path); return true; } catch (_) { return false; } }
async function filesSaying(dir, text) {
  const out = [];
  try { for await (const e of Deno.readDir(dir + '/items')) { const t = await Deno.readTextFile(dir + '/items/' + e.name); if (t.includes(text)) out.push(JSON.parse(t)); } } catch (_) {}
  return out;
}
async function dropDrafts() {
  const j = (await get('/__drafts')).json || {};
  for (const d of j.drafts || []) if (/^(exercise|rec):/.test(d.key)) await send('DELETE', '/__drafts/' + encodeURIComponent(d.key));
}

/* ---------------- touch */
async function rect(sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right}; }, sel);
}
// a finger's tap on the target's middle, through the toolbox (it waits for the target to stand still, scrolled into
// view, and refuses one that something covers)
const tap = sel => fingerTap(p, sel, 'a tap on ' + sel);
// what a hold or a tap on a row changes: the select mode, and which rows are ticked
const rowsState = () => p.evaluate(() => { const r = document.querySelector('#ad-rows');
  return (r && r.classList.contains('dk-selecting') ? 'S' : '-') + [...document.querySelectorAll('#ad-rows > li')].map(l => l.classList.contains('dk-chosen') ? 1 : 0).join(''); });
// a long press: the finger down on the row, held until the kit has taken the hold (a hold is 500 ms without moving,
// lib/devkit.js select: the mode entered, or the rows ticked), then up
// a tap on a row in the select mode: it ticks the row or takes its tick away
async function tapRow(sel) {
  const w = await watch(rowsState, 'the rows ticked');
  await tap(sel);
  await w.changed({ms: 5000});
}
async function longPress(sel) {
  await p.evaluate(s => document.querySelector(s).scrollIntoView({block: 'center'}), sel);
  await rest('the row scrolled to the middle');
  const r = await rect(sel);
  const x = r.x + r.w / 2, y = r.y + r.h / 2;
  const w = await watch(rowsState, 'the rows ticked');
  const cdp = await p.context().newCDPSession(p);
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
  try { await w.changed({ms: 5000}); }
  finally {
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await cdp.detach();
  }
  await rest('the rows after the hold');
}
// a state of the page, waited for: the toolbox's onPage, which throws naming the state when it never comes
const waitFor = (fn, arg = null, ms = 15000, what = '') =>
  onPage(p, fn, arg, (what || String(fn).replace(/\s+/g, ' ').slice(0, 160)) + ' (on ' + p.url() + ')', {ms, every: 150});
// a state waited for where the CHECK that follows is the verdict: its timeout answers false here, and that check is
// the red, saying what the page (or the server) showed
async function seen(fn, arg = null, ms = 8000, what = '') {
  try { return await waitFor(fn, arg, ms, what); } catch (_) { return false; }
}
async function seenHere(fn, what, ms = 8000) {
  try { return await until(fn, what, {ms}); } catch (_) { return false; }
}
/* THE PAGE AT REST: what a gesture moves -- the window's scroll, the panes, the sheets (in, sliding, gone), the bar
   above the keyboard, the form and the keyboard the kit measured, the running animations -- read until it has stood
   still for `quiet` ms (the kit's timers after a change, a field kept in view 50-140 ms after, end inside it). */
function layoutNow() {
  const box = e => { if (!e || !e.getClientRects().length) return null; const r = e.getBoundingClientRect();
    return [Math.round(r.top), Math.round(r.left), Math.round(r.width), Math.round(r.height)]; };
  const h = document.documentElement;
  return {y: Math.round(scrollY), url: location.pathname + location.hash,
    panes: [...document.querySelectorAll('[data-pane]')].map(x => JSON.stringify(box(x))),
    sheets: [...document.querySelectorAll('.dk-sheet, .dk-scrim')].map(x => x.className + JSON.stringify(box(x)) + Math.round((x.querySelector('.dk-sheet-body') || x).scrollTop)),
    rows: [...document.querySelectorAll('.dk-keybar')].map(x => x.hidden ? '-' : x.style.transform + JSON.stringify(box(x))),
    form: h.getAttribute('data-form'), kb: h.getAttribute('data-keyboard'),
    moving: document.getAnimations().filter(a => a.playState === 'running' && Number.isFinite(a.effect.getComputedTiming().endTime)).length};
}
const rest = (what = 'the page', quiet = 300) =>
  still(() => p.evaluate(layoutNow).catch(e => 'reading: ' + String(e).split('\n')[0]), what + ' at rest', {quiet, ms: 20000});
// the form the kit measures for each of the launcher's (lib/devkit.js formOf: short under 500 px high, then by width)
const KIT_FORM = {'phone': 'narrow', 'phone-sideways': 'short', 'split': 'medium', 'tablet': 'medium', 'tablet-sideways': 'wide'};
async function turned(f) {
  await dev.turn(f);
  if (!p.url().startsWith(dev.base)) return;          // no page of the device's yet: nothing to measure
  await waitFor(k => document.documentElement.getAttribute('data-form') === k, KIT_FORM[f], 10000, 'the kit measuring the ' + f + ' form');
  await rest('the page turned to ' + f);
}
// back, and what it closed: one sheet fewer in (the newest closes itself), the rest at rest
async function backOne(what) {
  const n = await p.evaluate(() => document.querySelectorAll('.dk-sheet.dk-in').length);
  await dev.back();
  await waitFor(k => document.querySelectorAll('.dk-sheet.dk-in').length < k, n, 5000, what || 'a sheet closed by back');
  await rest('the page after back');
}
const sheetOpen = sel => p.evaluate(s => !!document.querySelector(s + '.dk-in'), sel);
async function openDeck(path = DECK) {
  await dev.open('/exercises/deck/' + path + '/');
  await waitFor(() => document.querySelectorAll('#ad-rows').length, null, 15000, 'the deck page');
  await waitFor(() => document.fonts.status === 'loaded', null, 15000, 'the fonts in');
  await rest('the deck page');
}
// a field of the open form by its label
async function field(label) {
  const id = await p.evaluate(l => {
    const sheets = [...document.querySelectorAll('.exa-sheet.dk-in')]; const sh = sheets[sheets.length - 1];
    const lab = [...sh.querySelectorAll('.ex-author-field')].find(x => {
      const t = x.querySelector('.exa-labeltext') || x.querySelector(':scope > span'); return t && t.textContent.trim() === l; });
    const f = lab && lab.querySelector('textarea, input[type=text]');
    if (!f) return '';
    f.id = f.id || 'exf-' + Math.random().toString(36).slice(2, 8); return f.id;
  }, label);
  if (!id) throw Error('no field ' + label);
  return '#' + id;
}
// a field tapped: the focus in it (what the typing goes into)
async function tapField(sel) {
  await tap(sel);
  await waitFor(s => document.activeElement === document.querySelector(s), sel, 5000, 'the focus in ' + sel);
}
async function typeInto(sel, text) { await tapField(sel); await p.keyboard.insertText(text); await rest('the field after typing'); }

/* ---------------- measured on every screen: rules 3.1, 3.12 */
async function measure(label) {
  const m = await p.evaluate(() => {
    const small = [];
    for (const el of document.querySelectorAll('a[href],button,input,select,textarea,[role=button],[role=radio]')) {
      const cs = getComputedStyle(el);
      if (!el.getClientRects().length || cs.visibility === 'hidden' || el.type === 'hidden' || cs.display === 'none') continue;
      if (el.closest('[aria-hidden=true], .pa-pill, .dk-keybar[hidden], .exa-preview .exercise, .ad-pv .exercise')) continue;  // the rendered exercise is today's (studying stays as it is)
      if (el.tagName === 'A' && el.parentElement.closest('p') && !el.classList.contains('dk-btn')) continue;
      // a tick or a radio inside its label is tapped anywhere on the label (as app_jobs, app_add and app_settings measure it):
      // the holds page's "Everything / What I choose" rows are 56 px tall around a 24 px radio
      const lab = (el.type === 'checkbox' || el.type === 'radio') ? el.closest('label') : el.closest('label.dk-select-box');
      const r = (lab || el).getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight) continue;          // off the screen in a scroller: measured where it is seen
      if (r.width < 47.5 || r.height < 47.5) small.push((el.id || el.className || el.tagName) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
    }
    return {small, sideways: document.documentElement.scrollWidth - innerWidth};
  });
  verdict(label + ': no sideways scroll', m.sideways <= 1, String(m.sideways));
  verdict(label + ': every tap target >= 48 px', !m.small.length, m.small.slice(0, 8).join(', '));
}
const SHOTLIST = [];
async function shot(name, caption) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.screenshot({path: `${SHOTS}/${name}.png`});
  SHOTLIST.push({name, caption});
}
const ORDER = ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways'];

/* ======================= 1. the deck page and the picker in the five forms ======================= */
async function forms() {
  console.log('\nthe five forms');
  for (const f of ORDER) {
    await turned(f);
    await openDeck();
    const r = await p.evaluate(() => { const a = document.querySelector('#ad-add'); return {rows: [...document.querySelectorAll('#ad-rows > li')].map(li => li.getBoundingClientRect().height),
      fab: a.getBoundingClientRect().height, text: a.textContent.trim(), name: a.getAttribute('aria-label'), inBar: !!a.closest('.dk-bar'),
      pos: getComputedStyle(a).position, afterTitle: !!a.closest('.dk-bar-acts'), form: document.documentElement.getAttribute('data-form')}; });
    verdict(`${f}: rows at least 72 px`, r.rows.length && r.rows.every(h => h >= 71.5), JSON.stringify(r));
    // review lane F2 (A6): Add as on the shelves -- floating "+ Add" (56 px) on a phone, "+ Add an exercise" in the bar
    // beside the deck's name on a tablet, never floating there
    if (r.form === 'medium' || r.form === 'wide')
      verdict(`${f}: "+ Add an exercise" in the bar beside the title, not floating, 48 px`, r.inBar && r.afterTitle && r.text === '+ Add an exercise' && r.pos === 'static' && r.fab >= 47.5, JSON.stringify(r));
    else
      verdict(`${f}: "+ Add" floats low at the right, 56 px, named "Add an exercise"`, !r.inBar && r.text === '+ Add' && r.name === 'Add an exercise' && r.fab >= 55.5, JSON.stringify(r));
    await measure(`${f}: the deck page`);
    await shot(`${f}--01-deck`, 'the deck page');
    await tap('#ad-deckmore'); await waitFor(() => document.querySelector('.ad-decksheet.dk-in'));
    await measure(`${f}: the deck's ⋯ sheet`);
    await shot(`${f}--02-deckmore`, "the deck's ⋯ sheet");
    verdict(`${f}: the deck's ⋯ has Remove from this device… (4A's, fix A)`,
          await p.evaluate(() => !!document.querySelector('.ad-decksheet.dk-in #ad-rmdeck')));
    if (!globalThis.__noAnkiSeen) {
      globalThis.__noAnkiSeen = true;
      await tap('#ad-options'); await waitFor(() => document.querySelector('.ad-options'), null, 15000, 'the Options sheet');
      await rest('the Options sheet');
      const said = await p.evaluate(() => document.querySelector('.ad-options').textContent);
      verdict('the deck\'s Options say nothing of Anki (no Anki in the app mode)', !/Anki/.test(said) && /schedules/.test(said), said.slice(0, 120));
      await backOne('the Options sheet closed by back');
      await waitFor(() => !document.querySelector('.ad-options'), null, 5000, 'the Options sheet gone');
      await tap('#ad-deckmore'); await waitFor(() => document.querySelector('.ad-decksheet.dk-in'));
    }
    await backOne("the deck's ⋯ closed by back");
    await waitFor(() => !document.querySelector('.ad-decksheet'), null, 5000, "the deck's ⋯ gone");
    await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
    await rest('the picker in its place');
    await measure(`${f}: the picker`);
    await shot(`${f}--03-picker`, 'the type picker, grouped, Paste first');
    await tap('.exa-tile[data-type="flashcard:vocab"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 15000, 'the form in');
    await rest('the form in its place, its panes laid out');
    await measure(`${f}: the form`);
    const lay = await p.evaluate(() => {
      const s = document.querySelector('.exa-sheet.dk-in').getBoundingClientRect(), f = __exaForm;
      const a = document.querySelector('.exa-sheet [data-pane=a]').getBoundingClientRect(), b = document.querySelector('.exa-sheet [data-pane=b]').getBoundingClientRect();
      return {w: innerWidth, h: innerHeight, s: {l: s.left, r: s.right, t: s.top, b: s.bottom}, two: f.panes.two(), stacked: f.panes.stacked(),
              a: {t: a.top, l: a.left, r: a.right}, b: {t: b.top, b: b.bottom, l: b.left, h: b.height}};
    });
    if (f === 'tablet-sideways')
      verdict('decision 1: on a tablet sideways the form is a large side sheet, its preview beside it, a strip of the deck left',
        lay.two && lay.s.l > 40 && Math.abs((lay.s.r - lay.s.l) - Math.min(1140, lay.w * 0.9)) < 2 && lay.b.l >= lay.a.r, JSON.stringify(lay));
    else if (f === 'tablet' || f === 'split')
      verdict(`decision 3 (${f}): the preview above the form, a third of the height at most`, lay.stacked && lay.b.b <= lay.a.t + 1 && lay.b.h <= lay.h / 3 + 2, JSON.stringify(lay));
    else verdict(`${f}: the form takes the whole window, one pane at a time`, !lay.two && !lay.stacked && lay.s.l < 1 && lay.s.t < 1 && Math.abs(lay.s.b - lay.h) < 2, JSON.stringify(lay));
    await shot(`${f}--04-form`, 'the form (a vocabulary card, empty)');
    // the keyboard up on the meaning: in view, above the bar; the sheet the height of what is left
    const m = await field('Meaning');
    await tapField(m);
    await dev.keyboard(true);
    // the kit has seen the keyboard (data-keyboard) and shows the bar above it; the field kept in view in the sheet
    await waitFor(() => document.documentElement.getAttribute('data-keyboard') === 'up' && [...document.querySelectorAll('.dk-keybar')].some(x => !x.hidden),
      null, 10000, 'the keyboard seen and the bar above it shown');
    await rest('the field and the bar with the keyboard up');
    const k = await p.evaluate(sel => {
      const fr = document.querySelector(sel).getBoundingClientRect(), s = document.querySelector('.exa-sheet.dk-in').getBoundingClientRect();
      const bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden);
      const pv = document.querySelector('.exa-sheet [data-pane=b]').getBoundingClientRect();
      return {fTop: fr.top, fBottom: fr.bottom, barTop: bar ? bar.getBoundingClientRect().top : -1, sTop: s.top, sBottom: s.bottom, h: innerHeight,
              focus: document.activeElement === document.querySelector(sel), pvH: pv.height, stacked: __exaForm.panes.stacked()};
    }, m);
    verdict(`${f}: keyboard up -- the field in view above the bar, the sheet the window's height`,
      k.focus && k.barTop > 0 && k.fTop >= k.sTop - 1 && k.fTop < k.barTop - 20 && Math.abs(k.sBottom - k.h) < 2, JSON.stringify(k));
    if (k.stacked) verdict(`decision 3 (${f}): the preview folds to its title while typing`, k.pvH <= 49, String(k.pvH));
    await shot(`${f}--05-keyboard`, 'the keyboard up (its share cut off), the bar above it');
    await dev.keyboard(false);
    await waitFor(() => !document.documentElement.hasAttribute('data-keyboard'), null, 10000, 'the keyboard seen down');
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await dev.back();
    await seen(() => !document.querySelector('.exa-sheet'), null, 5000, 'the form closed by back');
    verdict(`${f}: back closes the form`, !(await p.$('.exa-sheet')));
  }
  await turned('phone');
}

/* ======================= 2. a vocabulary card, made on the device ======================= */
async function makeCard() {
  console.log('\na vocabulary card, by touch');
  await dropDrafts();
  await openDeck();
  const before = (await itemsOf(DECK)).length;
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
  await rest('the picker in its place');
  const pk = await p.evaluate(() => ({first: document.querySelector('.exa-picker > :first-child').id,
    heads: [...document.querySelectorAll('.exa-group h3')].map(h => h.textContent)}));
  verdict('decision 7: the picker has Paste first, then five groups in order', pk.first === 'exa-paste' &&
    pk.heads.join('|') === 'Cards|Choose|Put in order|Match|A chain', JSON.stringify(pk));
  // review lane F1 (A5): the device's names for the three cards
  const names = await p.evaluate(() => ['vocab', 'opposites', 'jolly'].map(k => document.querySelector(`.exa-tile[data-type="flashcard:${k}"] b`).textContent));
  verdict('A5: the picker says Vocabulary card, Opposites card, Two-field card', names.join('|') === 'Vocabulary card|Opposites card|Two-field card', names.join('|'));
  await tap('.exa-tile[data-type="flashcard:vocab"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 15000, 'the form in');
  await rest('the form in its place');
  verdict('A5: the form is headed by the device\'s name', await p.evaluate(() => /Vocabulary card/.test(document.querySelector('.exa-sheet.dk-in .dk-sheet-head').textContent)));
  await typeInto(await field('Word or expression'), 'lantern');
  await typeInto(await field('Meaning'), 'a light in a case');
  await p.evaluate(() => document.activeElement.blur());
  // a picture, by the device's chooser (the bridge)
  dev.queueFiles([PNG]);
  await tap('.exa-sheet .exa-slot[data-kind=image] .dk-slot-pick');
  const slot = await waitFor(() => { const s = document.querySelector('.exa-sheet .exa-slot[data-kind=image][data-state=filled]'); return s && s.getAttribute('data-state'); },
    null, 10000, 'the picture in its slot');
  verdict('a picture chosen fills its slot', slot === 'filled', slot);
  // a recording, by the microphone
  await tap('.exa-sheet .exa-slot[data-kind=audio] .dk-slot-rec');
  await waitFor(() => document.querySelector('.dk-recorder.dk-in'));
  await shot('phone--06-recorder', 'the recorder, ready');
  await tap('[data-dk=rec]');
  // a recording of a second and more: the recorder recording, its clock past 0:01
  await waitFor(() => document.querySelector('.dk-recorder[data-rec=recording]') && /^0:0[1-9]|^0:[1-5]\d|^[1-9]/.test(document.querySelector('.dk-recorder .dk-rec-time').textContent),
    null, 15000, 'a second recorded');
  await shot('phone--07-recording', 'recording');
  await tap('[data-dk=rec]');
  await waitFor(() => document.querySelector('.dk-recorder[data-rec=recorded]'));
  await tap('[data-dk=use]');
  await waitFor(() => document.querySelector('.exa-sheet .exa-slot[data-kind=audio][data-state=filled]'), null, 10000, 'the recording in its slot');
  await measure('phone: the form with its slots filled');
  await shot('phone--08-filled', 'a card with a picture and a recording');
  // the preview, swapped in on a phone; back to the fields
  await tap('#exa-preview-btn');
  await waitFor(() => /lantern/.test(document.querySelector('.exa-preview .ex-form-preview').textContent), null, 8000, 'the preview');
  verdict('a phone: Preview in the head swaps the form for the server\'s preview', await p.evaluate(() => __exaForm.panes.shown() === 'b'));
  await shot('phone--09-preview', 'the preview, swapped in');
  await dev.back();
  await seen(() => __exaForm.panes.shown() === 'a' && !!document.querySelector('.exa-sheet.dk-in'), null, 5000, 'the fields again');
  await rest('the fields again');
  verdict('back from the preview returns to the fields, the form open', await p.evaluate(() => __exaForm.panes.shown() === 'a' && !!document.querySelector('.exa-sheet.dk-in')));
  await tap('.exa-sheet .exa-save');
  await waitFor(() => !document.querySelector('.exa-sheet'), null, 10000, 'the form closed');
  // the card in the deck's file, and its draft gone (the form clears it once the card is added)
  await seenHere(async () => (await filesSaying(DECKDIR, 'lantern')).length === 1 &&
    !((await get('/__drafts')).json.drafts || []).some(d => d.key === 'exercise:' + DECK + ':new'), 'the card in its file, its draft gone');
  const made = await filesSaying(DECKDIR, 'lantern');
  const md = made.length ? made[0].markdown : '';
  const img = (/(images\/[^\s)]+)/.exec(md) || [])[1], aud = (/(audio\/[^\s)]+)/.exec(md) || [])[1];
  verdict('the card is in the deck\'s file, with its picture and its recording', made.length === 1 && img && aud, md);
  verdict('the picture and the recording are in the deck, the recording as the device made it (WebM)', img && aud &&
    await exists(DECKDIR + '/' + img) && await exists(DECKDIR + '/' + aud) && /\.webm$/.test(aud), img + ' ' + aud);
  verdict('the list has one more exercise', (await itemsOf(DECK)).length === before + 1);
  verdict('no draft is left once it is added', !((await get('/__drafts')).json.drafts || []).some(d => d.key === 'exercise:' + DECK + ':new'));
}

/* ======================= 3. the draft (decision 4) ======================= */
async function drafts() {
  console.log('\nthe draft');
  await dropDrafts();
  await openDeck();
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
  await tap('.exa-tile[data-type="match-translations"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 15000, 'the form in');
  await rest('the form in its place');
  const left = await p.evaluate(() => { const f = document.querySelector('.exa-sheet .ex-form-list textarea'); f.id = 'pair-left'; return '#pair-left'; });
  await typeInto(left, 'house');
  const key = 'exercise:' + DECK + ':new';
  // the draft written a moment after typing: read on the server
  await seenHere(async () => { const k = (await get('/__drafts/' + encodeURIComponent(key))).json; return k && k.draft && /house/.test(k.draft.value.source) && k.draft.value.open === true; },
    'the draft on the server');
  const kept = (await get('/__drafts/' + encodeURIComponent(key))).json;
  const draftOk = flags.draftOk = verdict('a draft is on the server a moment after typing', kept && kept.draft && /house/.test(kept.draft.value.source) && kept.draft.value.open === true, JSON.stringify(kept));
  await p.reload();
  const back1 = await seen(() => { const f = document.querySelector('.exa-sheet.dk-in .ex-form-list textarea'); return f && f.value; }, null, 15000, 'the form again');
  const reloadOk = verdict('after a reload the form opens again by itself, as it was', back1 === 'house', back1);
  await dev.restartServer(); await p.reload();
  const back2 = await seen(() => { const f = document.querySelector('.exa-sheet.dk-in .ex-form-list textarea'); return f && f.value; }, null, 15000, 'the form after a restart');
  verdict('after a server restart too', back2 === 'house', back2);
  await dev.back();
  // the form gone, and the half-written card drawn (its draft marked closed on the server first)
  await seen(() => !document.querySelector('.exa-sheet') && !!document.querySelector('.ad-halfway'), null, 8000, 'the form gone, the card drawn');
  await seenHere(async () => { const v = (await get('/__drafts/' + encodeURIComponent(key))).json; return v.draft && v.draft.value.open === false; }, 'the draft marked closed');
  await rest('the deck with its card');
  const card = await p.evaluate(() => { const c = document.querySelector('.ad-halfway'); return c ? c.textContent : ''; });
  verdict('back closes the form at once (no question) and the deck shows the half-written card', !(await p.$('.exa-sheet')) && !(await p.$('.dk-dialog')) &&
    /An exercise you were writing/.test(card) && /Match translations/.test(card), card);
  await shot('phone--10-halfway', 'the half-written card');
  const v = (await get('/__drafts/' + encodeURIComponent(key))).json;
  verdict('the draft is kept, marked closed', v.draft && v.draft.value.open === false && /house/.test(v.draft.value.source));
  await tap('.ad-hw-go');
  const back3 = await seen(() => { const f = document.querySelector('.exa-sheet.dk-in .ex-form-list textarea'); return f && f.value; }, null, 8000, 'Continue');
  verdict('Continue opens the form with what was typed', back3 === 'house', back3);
  await tap('.exa-sheet.dk-in .dk-x');
  await seen(() => !document.querySelector('.exa-sheet') && !!document.querySelector('.ad-halfway'), null, 8000, 'the form gone, the card back');
  verdict('× closes it too, the card back', !(await p.$('.exa-sheet')) && !!(await p.$('.ad-halfway')));
  await tap('.ad-hw-drop'); await waitFor(() => document.querySelector('.dk-dialog.dk-in'), null, 15000, 'the question');
  await tap('.dk-dialog.dk-in .dk-primary');
  await seen(() => !document.querySelector('.ad-halfway'), null, 8000, 'the card taken away');
  await seenHere(async () => !((await get('/__drafts/' + encodeURIComponent(key))).json || {}).draft, 'the draft dropped');
  await rest('the deck without its card');
  verdict('Discard, asked, takes the card and the draft away', !(await p.$('.ad-halfway')) && !((await get('/__drafts/' + encodeURIComponent(key))).json || {}).draft);
  // back closes the picker first
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
  await dev.back();
  await seen(() => !document.querySelector('.exa-pickersheet'), null, 5000, 'the picker gone');
  verdict('back closes the picker, the deck page stays', !(await p.$('.exa-pickersheet')) && /\/exercises\/deck\//.test(p.url()));
  return {draftOk, reloadOk};
}

/* ======================= review lane F1: the counts in words (A3), the rows' colours in three themes (A2) ======================= */
function contrastOf(fg, bg) {
  const lum = c => { const [r, g, b] = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const [a, b] = [lum(fg), lum(bg)].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05);
}
async function wordsAndColours() {
  console.log('\nthe counts in words; the exercise rows in light, dark and sepia');
  await dev.open('/exercises/');
  await waitFor(() => document.querySelector('.dk-study'), null, 15000, 'the decks');
  const shelf = await p.evaluate(() => document.querySelector('.dk-study').textContent.replace(/\s+/g, ' ').trim());
  verdict('A3: the decks\' shelf says the counts in words', /\d+ new\s*·\s*\d+ learning\s*·\s*\d+ due$/.test(shelf), shelf);
  await openDeck();
  const due = await p.evaluate(() => document.querySelector('#ad-due').textContent);
  verdict('A3: the deck page says what is to study in words', /^To study now: \d+ new · \d+ learning · \d+ due$|^Nothing to study now$/.test(due), due);
  for (const t of ['light', 'dark', 'sepia']) {
    await p.evaluate(t => { localStorage.setItem('parseh_theme', t); }, t);
    await openDeck();
    const c = await p.evaluate(() => { const r = document.querySelector('.ad-row'), e = r.querySelector('.ad-exc'), m = r.querySelector('.ad-meta');
      return {bg: getComputedStyle(r).backgroundColor, fg: getComputedStyle(e).color, dim: getComputedStyle(m).color, theme: document.body.dataset.theme || ''}; });
    const k = contrastOf(c.fg, c.bg), kd = contrastOf(c.dim, c.bg);
    verdict(`A2: ${t}: an exercise row's text on its card at least 4.5 : 1 (${k.toFixed(2)}; its line ${kd.toFixed(2)})`, k >= 4.5 && kd >= 4.5, JSON.stringify(c));
    if (t === 'dark') await shot('phone--40-deck-dark', 'the deck page in the dark theme');
  }
  await p.evaluate(() => localStorage.setItem('parseh_theme', 'light'));
}

/* ======================= 4. select mode, move, an exercise, a follow-up ======================= */
async function selecting() {
  console.log('\nselect mode, moving, an exercise');
  await openDeck();
  const n0 = (await itemsOf(DECK)).length;
  await tap('#ad-select');
  await waitFor(() => document.querySelector('#ad-rows').classList.contains('dk-selecting') && [...document.querySelectorAll('.dk-actionbar')].some(x => !x.hidden),
    null, 5000, 'the select mode and its bar');
  await rest('the select bar in its place');
  // review lane F1 (A4): Done first, the actions after it in one row, every one greyed at nothing selected, Cram
  // not filled while nothing is
  const bar0 = await p.evaluate(() => {
    const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden);
    const kids = [...b.children].filter(c => !c.hidden && c.getClientRects().length);
    const acts = [...b.querySelectorAll('[data-dk=selact]')].filter(c => !c.hidden);
    return {first: kids[0] && kids[0].getAttribute('data-dk'), oneRow: kids.every(c => Math.abs(c.offsetTop + c.offsetHeight / 2 - (kids[0].offsetTop + kids[0].offsetHeight / 2)) < 20),
            fits: b.scrollWidth <= b.clientWidth + 1 && kids.every((c, i) => !i || (() => { const r = c.getBoundingClientRect(), q = kids[i - 1].getBoundingClientRect();
              // nothing laid over its neighbour: every child's own words inside its own box
              return r.left >= q.right - 0.5 && kids[i - 1].scrollWidth <= kids[i - 1].clientWidth + 1; })()), allOff: acts.length > 0 && acts.every(c => c.disabled),
            cramFilled: !!document.querySelector('#ad-sel-cram.dk-primary'), text: b.textContent};
  });
  verdict('A4: the select bar starts with Done', bar0.first === 'seldone', JSON.stringify(bar0));
  verdict('A4: the select bar is one row on a phone, nothing cut', bar0.oneRow && bar0.fits, JSON.stringify(bar0));
  verdict('A4: at nothing selected every action is greyed, Cram not filled', bar0.allOff && !bar0.cramFilled, JSON.stringify(bar0));
  await tapRow('#ad-rows > li:nth-child(1)'); await tapRow('#ad-rows > li:nth-child(4)');
  verdict('A4: something selected: Cram is live and filled', await p.evaluate(() => { const c = document.querySelector('#ad-sel-cram'); return !c.disabled && c.classList.contains('dk-primary'); }));
  await tap('[data-dk=selmore]'); await waitFor(() => document.querySelector('.dk-selmore-sheet.dk-in'), null, 15000, "the select bar's More in");
  await shot('phone--11-selmore', "the select bar's More");
  await tap('#dk-sel-range');
  await seen(() => document.querySelectorAll('#ad-rows .dk-chosen').length === 4, null, 5000, 'the range ticked');
  await rest('the rows after the range');
  const rangeOk = verdict('decision 2: More → Select between the first and the last ticked ticks the four',
    (await p.evaluate(() => document.querySelectorAll('#ad-rows .dk-chosen').length)) === 4);
  await shot('phone--12-select', 'select mode, four selected');
  await measure('phone: select mode');
  await dev.back();
  await seen(() => !document.querySelector('#ad-rows').classList.contains('dk-selecting'), null, 5000, 'the select mode left');
  await rest('the list after the select mode');
  verdict('back leaves the select mode', await p.evaluate(() => !document.querySelector('#ad-rows').classList.contains('dk-selecting')));
  await longPress('#ad-rows > li:nth-child(2)');
  await longPress('#ad-rows > li:nth-child(3)');
  await longPress('#ad-rows > li:nth-child(5)');
  verdict('decision 2: in select mode a hold on another row ticks everything between',
    (await p.evaluate(() => [...document.querySelectorAll('#ad-rows > li')].map(l => l.classList.contains('dk-chosen') ? 1 : 0).join(''))).startsWith('01111'));
  const ids = await p.evaluate(() => [...document.querySelectorAll('#ad-rows .dk-chosen')].map(l => l.dataset.id));
  // Move… → A new deck…
  await tap('#ad-sel-move');
  await waitFor(() => document.querySelector('.ad-todeck.dk-in'), null, 15000, 'Move to… in');
  await shot('phone--13-move', 'Move to…: the decks of the language, A new deck… last');
  await tap('#ad-newdeck'); await waitFor(() => document.querySelector('.dk-dialog.dk-in input'), null, 15000, 'the name asked');
  await p.keyboard.insertText('Moved here');
  await tap('.dk-dialog.dk-in .dk-primary');
  await waitFor(() => !document.querySelector('.dk-sheet'), null, 10000, 'the move');
  await seenHere(async () => (await itemsOf('english/moved-here')).length === 4, 'the four in the new deck');
  await rest('the list after the move');
  const there = await itemsOf('english/moved-here');
  verdict('moved for real into A new deck', there.length === ids.length && ids.length === 4 && (await itemsOf(DECK)).length === n0 - 4, JSON.stringify([there.length, ids.length]));
  // an exercise: in its place on a phone, back to the list
  await tap('#ad-rows > li:nth-child(1)');
  await waitFor(() => document.querySelector('#ad-edit') && document.querySelector('#ad-edit').getClientRects().length, null, 15000, 'the exercise with Edit');
  await seen(() => document.querySelector('.ad-pv .exercise'), null, 8000, 'the solved exercise');
  await rest('the exercise in its place');
  verdict('a phone: the exercise takes the screen, with Edit', await p.evaluate(() => !document.querySelector('#ad-rows').getClientRects().length || document.querySelector('[data-pane=a].dk-shown') === null));
  await measure('phone: one exercise');
  await shot('phone--14-exercise', 'one exercise, its facts, Edit and More');
  // Copy to another deck (the one made above), from the exercise's More
  await tap('#ad-onemore'); await waitFor(() => document.querySelector('.ad-onemore-sheet.dk-in'), null, 15000, "the exercise's More in");
  await tap('#ad-onecopy'); await waitFor(() => document.querySelector('.ad-todeck.dk-in'), null, 15000, 'Copy to… in');
  await tap('.ad-todeck.dk-in [data-path="english/moved-here"]');
  await seenHere(async () => (await itemsOf('english/moved-here')).length === 5, 'the copy in the other deck');
  await seen(() => !document.querySelector('.ad-todeck'), null, 5000, 'Copy to… gone');
  verdict('copied for real', (await itemsOf('english/moved-here')).length === 5);
  await dev.back();
  await seen(() => !!document.querySelector('#ad-rows').getClientRects().length, null, 5000, 'the list again');
  await rest('the list again');
  verdict('back returns to the list', await p.evaluate(() => !!document.querySelector('#ad-rows').getClientRects().length));
  // decision 5: a tablet sideways, the exercise beside the list
  await turned('tablet-sideways');
  await tap('#ad-rows > li:nth-child(2)');
  await seen(() => !!document.querySelector('#ad-rows > li:nth-child(2).ad-now') && !!document.querySelector('#ad-edit'), null, 8000, 'the exercise beside the list');
  await rest('the two panes');
  const two = await p.evaluate(() => { const a = document.querySelector('#ad-panes [data-pane=a]').getBoundingClientRect(), b = document.querySelector('#ad-panes [data-pane=b]').getBoundingClientRect();
    return {a: a.width, b: b.width, side: a.right <= b.left + 1, now: !!document.querySelector('#ad-rows > li:nth-child(2).ad-now'), edit: !!document.querySelector('#ad-edit')}; });
  verdict('decision 5: a tablet sideways, the exercise beside the list with Edit, its row marked', two.a > 300 && two.b > 300 && two.side && two.now && two.edit, JSON.stringify(two));
  await shot('tablet-sideways--15-twopanes', 'decision 5: the list and the exercise');
  await turned('phone');
  if (await p.evaluate(() => !document.querySelector('#ad-rows').getClientRects().length)) {
    await dev.back();
    await waitFor(() => !!document.querySelector('#ad-rows').getClientRects().length, null, 5000, 'the list again');
  }
  // edit the card made above: the meaning changed, saved, in the file
  await openDeck();
  const lantern = (await itemsOf(DECK)).find(it => /lantern/.test(it.markdown));
  if (lantern) {
    await tap(`#ad-rows > li[data-id="${lantern.id}"]`);
    await tap('#ad-edit'); await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 15000, 'the form in');
    await rest('the form in its place');
    const m = await field('Meaning');
    await p.evaluate(s => { const f = document.querySelector(s); f.value = ''; }, m);
    await typeInto(m, 'a lamp with a cover');
    await tap('.exa-sheet .exa-save');
    await waitFor(() => !document.querySelector('.exa-sheet'), null, 10000, 'saved');
    await seenHere(async () => (await filesSaying(DECKDIR, 'a lamp with a cover')).length === 1, 'the edit in the file');
    verdict('an edit made on the device is in the deck\'s file', (await filesSaying(DECKDIR, 'a lamp with a cover')).length === 1);
  } else verdict('the card made above is in the list to edit', false);
  return {rangeOk};
}

async function followUp() {
  console.log('\na follow-up of selected exercises, its steps by ⋯');
  await openDeck();
  const items = await itemsOf(DECK);
  const ok = items.filter(it => !it.steps && !(it.mates || []).length && !(it.errors || []).length).slice(0, 2);
  await tap('#ad-select');
  await waitFor(() => document.querySelector('#ad-rows').classList.contains('dk-selecting'), null, 5000, 'the select mode');
  for (const it of ok) await tapRow(`#ad-rows > li[data-id="${it.id}"]`);
  await tap('[data-dk=selmore]'); await waitFor(() => document.querySelector('.dk-selmore-sheet.dk-in'), null, 15000, "the select bar's More in");
  await tap('#ad-sel-chain'); await waitFor(() => document.querySelector('.exa-sheet.dk-in .ex-step-row'), null, 15000, "the follow-up's steps");
  await rest('the form in its place');
  const first = await p.evaluate(() => document.querySelector('.ex-step-row .ex-step-words').textContent);
  const steps = await p.evaluate(() => { const r = document.querySelector('.ex-step-row:nth-child(2)');
    const up = r.querySelector('.ex-step-up').getBoundingClientRect(), more = r.querySelector('.ex-step-toggle').getBoundingClientRect();
    return {up: [up.width, up.height], more: [more.width, more.height], grip: !!r.querySelector('.ex-step-grip').getClientRects().length,
            ticks: !!r.querySelector('.ex-step-pick').getClientRects().length}; });
  verdict('a step: ↑ ↓ and ⋯ of 48 px, no grip and no ticks on touch', steps.up[0] >= 47.5 && steps.up[1] >= 47.5 && steps.more[0] >= 47.5 && !steps.grip && !steps.ticks, JSON.stringify(steps));
  await shot('phone--16-steps', "a follow-up's steps");
  await tap('.ex-step-row:nth-child(2) .ex-step-toggle');
  await waitFor(() => document.querySelector('.exa-stepmenu.dk-in'), null, 15000, "the step's ⋯ in");
  await shot('phone--17-stepmenu', "a step's ⋯");
  await tap('#exa-step-place'); await waitFor(() => document.querySelector('.dk-dialog.dk-in input'), null, 15000, 'the place asked');
  await p.evaluate(() => { document.querySelector('.dk-dialog.dk-in input').value = ''; });
  await p.keyboard.insertText('1');
  await tap('.dk-dialog.dk-in .dk-primary');
  await seen(w => document.querySelector('.ex-step-row .ex-step-words').textContent !== w, first, 5000, 'the steps drawn in their new order');
  await rest('the steps in their new order');
  const now = await p.evaluate(() => document.querySelector('.ex-step-row .ex-step-words').textContent);
  verdict('⋯ → Move to place… 1 moves the second step first', now !== first && now.length > 0, first + ' / ' + now);
  await tap('.exa-sheet .exa-save');
  await waitFor(() => !document.querySelector('.exa-sheet'), null, 10000, 'the chain saved');
  await seenHere(async () => (await itemsOf(DECK)).some(it => it.steps === 2), 'the follow-up in the deck');
  verdict('the follow-up is in the deck, its steps in the new order', (await itemsOf(DECK)).some(it => it.steps === 2 && it.markdown.indexOf(now.slice(0, 12)) < it.markdown.indexOf(first.slice(0, 12))));
}

async function latex() {
  console.log('\na Jolly card holding a LaTeX drawing');
  await openDeck();
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
  await tap('.exa-tile[data-type="flashcard:jolly"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 15000, 'the form in');
  await rest('the form in its place');
  const f = await p.evaluate(() => { const t = document.querySelector('.exa-sheet textarea.ex-jolly-text'); t.id = 'jolly1'; return '#jolly1'; });
  await tapField(f);
  await p.keyboard.insertText(':::::latex\n\\tikz \\draw (0,0) circle (1);\n:::::');
  // the field's note, and the preview drawn again with the drawing (static/exform.js: 180 ms after the last key, then
  // the server's answer; its status line says when it is drawn)
  await seen(() => /A device cannot draw it/.test((document.querySelector('.exa-latexnote') || {}).textContent || ''), null, 8000, 'the note under the field');
  await seen(() => { const s = document.querySelector('.exa-preview .ex-form-preview-status'), g = document.querySelector('.exa-preview .ex-form-preview');
                     return !!s && !/Rendering/.test(s.textContent) && !!g && /circle/.test(g.textContent); }, null, 10000, 'the preview drawn with the drawing');
  await rest('the form with its note and its preview');
  const note = await p.evaluate(() => (document.querySelector('.exa-latexnote') || {}).textContent || '');
  verdict('decision 6: a field holding a LaTeX drawing says a device cannot draw it', /A device cannot draw it/.test(note), note);
  const pv = await p.evaluate(() => document.querySelector('.exa-preview').textContent);
  verdict('the preview never says "this computer" on a device', !/this computer/.test(pv), pv.slice(0, 200));
  const bar = await p.evaluate(() => { const b = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden); return b ? [...b.querySelectorAll(':scope > .dk-keybar-row:not([hidden]) > button, :scope > button')].filter(c => !c.hidden).map(c => c.textContent) : []; });
  verdict('the bar above the keyboard: ∑, [ ]{tl}, Picture and Record in a Jolly field, More', ['∑', '[ ]{tl}', 'Picture', 'Record', 'More'].every(x => bar.includes(x)), bar.join(' '));
  await shot('phone--18-latex', 'a Jolly field holding a LaTeX drawing, the bar above the keyboard');
  await p.evaluate(() => document.querySelector('.dk-keybar:not([hidden]) [data-dk=more]').scrollIntoView({inline: 'end', block: 'nearest'}));
  await tap('.dk-keybar:not([hidden]) [data-dk=more]');
  await waitFor(() => [...document.querySelectorAll('.dk-sheet.dk-in .dk-btn')].some(b => b.textContent === 'LaTeX drawing…'), null, 15000, 'the More sheet with LaTeX drawing…');
  await p.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in .dk-btn')].find(b => b.textContent === 'LaTeX drawing…').id = 'kb-latex');
  await tap('#kb-latex');
  await seen(() => !!document.querySelector('.latex-overlay'), null, 8000, 'the LaTeX sheet');
  await rest('the LaTeX sheet in its place');
  verdict('decision 6: LaTeX drawing… in the bar\'s More opens the source and theme sheet', await p.evaluate(() => !!document.querySelector('.latex-overlay')));
  await shot('phone--19-latexsheet', 'the LaTeX drawing sheet: source and theme');
  await dev.back();
  await seen(() => !document.querySelector('.latex-overlay') && !!document.querySelector('.exa-sheet.dk-in'), null, 5000, 'the LaTeX sheet closed');
  await rest('the form again');
  verdict('back closes the LaTeX sheet first, the form stays', await p.evaluate(() => !document.querySelector('.latex-overlay') && !!document.querySelector('.exa-sheet.dk-in')));
  await tap('.exa-sheet.dk-in .dk-x');
  await waitFor(() => !document.querySelector('.exa-sheet'), null, 5000, 'the form closed by ×');
  await dropDrafts();
}

/* ======================= 5. the deck deleted and put back (decision 8) ======================= */
async function bin() {
  console.log('\nthe bin');
  await openDeck('english/moved-here');
  const n = (await itemsOf('english/moved-here')).length;
  await tap('#ad-deckmore'); await waitFor(() => document.querySelector('.ad-decksheet.dk-in'), null, 15000, "the deck's ⋯ in");
  await tap('#ad-deldeck'); await waitFor(() => document.querySelector('.dk-dialog.dk-in'), null, 15000, 'the question');
  await shot('phone--20-delete', 'deleting a deck: to the bin, put back from Settings');
  await tap('.dk-dialog.dk-in .dk-primary');
  await waitFor(() => !/\/deck\//.test(location.pathname), null, 10000, 'the shelf');
  verdict('the deck is gone from its place, into the bin', (await get('/exercises/api/decks/english/moved-here')).status === 404);
  await dev.open('/m/settings/holds/');
  await waitFor(() => document.querySelector('[data-putback]'), null, 15000, 'Put back');
  await waitFor(() => document.fonts.status === 'loaded', null, 15000, 'the fonts in');
  await rest('Settings, what the device holds');
  await measure('phone: Settings, Recently deleted exercise decks');
  await shot('phone--21-bin', 'Settings: Recently deleted exercise decks, Put back');
  await tap('[data-putback]');
  await waitFor(() => !document.querySelector('[data-putback]'), null, 10000, 'put back');
  verdict('decision 8: Put back brings the deck back whole', (await itemsOf('english/moved-here')).length === n, String(n));
}

/* ======================= studying and cramming: the card on the screen (review A1, lane A) =======================
   The studio's card is <article class="sheet dk-sheet">, a name the kit uses for its own sheets: until the kit's
   rules asked for its mark (data-dkit) the card was a kit sheet parked below the screen, in every form.  Measured by
   the card's box and by what a finger would touch at its first line of text, never by a class or a style. */
const cardSeen = sel => p.evaluate(s => {
  const c = document.querySelector(s);
  if (!c) return {why: 'no ' + s};
  c.scrollIntoView({block: 'nearest'});
  const r = c.getBoundingClientRect(), W = innerWidth, H = innerHeight;
  const out = {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), W, H};
  if (!r.width || !r.height) return Object.assign(out, {why: 'no box'});
  // in sight: across the width, and as much of its height as the screen holds (a card taller than the screen is
  // seen in part, at least half the screen of it)
  const seen = Math.min(r.bottom, H) - Math.max(r.top, 0);
  if (r.left < -1 || r.right > W + 1 || seen < Math.min(r.height, H / 2) - 1) return Object.assign(out, {why: 'the box off the screen'});
  // the first line of text in the card: in the viewport, and what is at its middle is the card's
  const tw = document.createTreeWalker(c, NodeFilter.SHOW_TEXT, {acceptNode: n => n.textContent.trim() ? 1 : 2});
  for (let n; (n = tw.nextNode());) {
    const rg = document.createRange(); rg.selectNodeContents(n);
    const b = [...rg.getClientRects()].find(q => q.width > 2 && q.height > 2);
    if (!b) continue;
    const x = b.left + Math.min(b.width, 40) / 2, y = b.top + b.height / 2;
    if (y < 0 || y > H || x < 0 || x > W) return Object.assign(out, {why: 'its text off the screen at ' + Math.round(y)});
    const at = document.elementFromPoint(x, y);
    const cs = getComputedStyle(n.parentElement);
    if (cs.visibility === 'hidden' || +cs.opacity === 0) return Object.assign(out, {why: 'its text hidden'});
    if (!at || !c.contains(at)) return Object.assign(out, {why: 'its text covered by ' + (at ? at.tagName + '.' + at.className : 'nothing')});
    return Object.assign(out, {ok: true, text: n.textContent.trim().slice(0, 40)});
  }
  return Object.assign(out, {why: 'no text'});
}, sel);
async function kitWalk(where) {
  const km = await p.evaluate(walkScript, {shared: KIT.shared, studio: KIT.studio});
  verdict(`${where}: no element of the studio's styled by a kit rule`, km.kitRules > 0 && km.caught.length === 0,
        km.kitRules ? km.caught.slice(0, 6).join(' | ') : 'lib/devkit.css not on the page');
  verdict(`${where}: no element the kit made styled by the studio's rule of the same name`, km.reverse.length === 0, km.reverse.slice(0, 6).join(' | '));
  return km.kitRules > 0 && !km.caught.length && !km.reverse.length;
}
let KIT = null;
const vis = s => p.evaluate(q => { const e = document.querySelector(q); return !!(e && !e.hidden && e.getClientRects().length); }, s);
async function studying() {
  console.log('\nstudying and cramming: the card on the screen');
  KIT = KIT || await cssProblems();
  const out = {};
  for (const f of ORDER) {
    await turned(f);
    await dev.open('/exercises/deck/' + DECK + '/study');
    await waitFor(() => { const s = document.querySelector('#study-stage'); return s && !s.querySelector('.pv-status') && s.textContent.trim(); },
                  null, 20000, 'a card to study');
    await rest('the card to study');
    const a = await cardSeen('#study-stage');
    verdict(`${f}: studying, the card is on the screen with its text`, a.ok, JSON.stringify(a));
    await shot(`${f}--30-study`, 'studying: the card');
    // a card is turned (Show answer), an exercise answered and checked (Check)
    if (await vis('#btn-show')) await tap('#btn-show');
    else {
      if (await vis('#study-stage .ex-option')) { await tap('#study-stage .ex-option'); await rest('the option chosen'); }
      await tap('#btn-check');
    }
    await waitFor(() => !document.querySelector('#study-solution').hidden || document.querySelector('#rating-bar:not([hidden]), #btn-next:not([hidden]), #btn-step:not([hidden])'),
                  null, 15000, 'the answer');
    await rest('the answer shown');
    const b = await cardSeen('#study-stage');
    verdict(`${f}: studying, the answer shown, the card still on the screen`, b.ok, JSON.stringify(b));
    await shot(`${f}--31-study-answer`, 'studying: the answer shown');
    const k1 = await kitWalk(`${f}: studying`);
    const before = await p.evaluate(() => document.querySelector('#study-stage').textContent);
    const next = await vis('#btn-step') ? '#btn-step' : await vis('#btn-next') ? '#btn-next' : '#rating-bar [data-rating=good]';
    await tap(next);
    await waitFor(t => { const s = document.querySelector('#study-stage'); const d = document.querySelector('#study-done');
                         return (d && !d.hidden) || (s && !s.querySelector('.pv-status') && s.textContent !== t); }, before, 20000, 'the next card');
    await rest('the next card');
    const doneNow = await p.evaluate(() => !document.querySelector('#study-done').hidden);
    const c = doneNow ? {ok: true} : await cardSeen('#study-stage');
    verdict(`${f}: studying, graded, the next card on the screen`, c.ok, JSON.stringify(c));
    // cramming, the whole deck
    await dev.open('/exercises/deck/' + DECK + '/cram#all');
    await waitFor(() => { const s = document.querySelector('#cram-stage'); return s && !s.querySelector('.pv-status') && s.textContent.trim(); },
                  null, 20000, 'a card to cram');
    await rest('the card to cram');
    const d = await cardSeen('#cram-stage');
    verdict(`${f}: cramming, the card is on the screen with its text`, d.ok, JSON.stringify(d));
    await shot(`${f}--32-cram`, 'cramming: the card');
    // the order is random: a card is turned (Show answer), an exercise answered and checked (Check), a step of a
    // follow-up shown (Next step)
    if (await vis('#cram-show')) await tap('#cram-show');
    else {
      if (await vis('#cram-stage .ex-option')) { await tap('#cram-stage .ex-option'); await rest('the option chosen'); }
      await tap('#cram-check');
    }
    await waitFor(() => document.querySelector('#cram-correct:not([hidden]), #cram-next:not([hidden]), #cram-wrong:not([hidden]), #cram-step:not([hidden])'),
                  null, 15000, 'the answer');
    await rest('the answer shown');
    const e = await cardSeen('#cram-stage');
    verdict(`${f}: cramming, the answer shown, the card still on the screen`, e.ok, JSON.stringify(e));
    const k2 = await kitWalk(`${f}: cramming`);
    out[f] = a.ok && b.ok && c.ok && d.ok && e.ok && k1 && k2;
  }
  return {cardOk: Object.values(out).every(Boolean)};
}

/* ======================= 6. the suite's own check ======================= */
async function everyType() {
  console.log('\nevery type opens in the form');
  await openDeck();
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
  const types = await p.evaluate(() => [...document.querySelectorAll('.exa-tile[data-type]')].map(b => b.dataset.type));
  await backOne('the picker closed by back');
  while (await p.$('.dk-sheet.dk-in')) await backOne();
  const bad = [];
  for (const t of types) {
    await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 15000, 'the picker in');
    await tap(`.exa-tile[data-type="${t}"]`);
    try { await waitFor(() => document.querySelector('.exa-sheet.dk-in .ex-form-body') && document.querySelector('.exa-sheet.dk-in .exa-save'), null, 6000, 'the form of ' + t); }
    catch (_) { bad.push(t); }                     // a type that does not open: named in the check below
    await rest('the form of ' + t);
    const small = await p.evaluate(() => [...document.querySelectorAll('.exa-sheet.dk-in button, .exa-sheet.dk-in [role=radio]')].filter(b => {
      const r = b.getBoundingClientRect(); return b.getClientRects().length && r.top < innerHeight && (r.width < 47.5 || r.height < 47.5); }).map(b => b.textContent));
    if (small.length) bad.push(t + ': small ' + small.join(','));
    // back closes the form (or the picker, where it did not open): no sheet left in
    await dev.back();
    await waitFor(() => !document.querySelector('.dk-sheet.dk-in'), null, 5000, 'the form closed by back');
    await rest('the deck again');
  }
  verdict(`all ${types.length} types open in the big sheet, every button 48 px`, types.length >= 15 && !bad.length, bad.join(' | '));
  await dropDrafts();
}
async function rangeOnly() {
  await openDeck();
  await tap('#ad-select');
  await waitFor(() => document.querySelector('#ad-rows').classList.contains('dk-selecting'), null, 5000, 'the select mode');
  await tapRow('#ad-rows > li:nth-child(1)'); await tapRow('#ad-rows > li:nth-child(3)');
  await tap('[data-dk=selmore]'); await waitFor(() => document.querySelector('.dk-selmore-sheet.dk-in'), null, 15000, "the select bar's More in");
  if (await p.$('#dk-sel-range')) {
    await tap('#dk-sel-range');
    await seen(() => document.querySelectorAll('#ad-rows .dk-chosen').length === 3, null, 5000, 'the range ticked');
  }
  const ok = verdict('More → the range ticks the three', (await p.evaluate(() => document.querySelectorAll('#ad-rows .dk-chosen').length)) === 3);
  while (await p.$('.dk-sheet.dk-in')) await backOne();
  await dev.back();
  await seen(() => !document.querySelector('#ad-rows').classList.contains('dk-selecting'), null, 5000, 'the select mode left');
  return {rangeOk: ok};
}
async function broken() {
  console.log('\ndeliberately broken code: the checks must fail');
  const ex = await Deno.readTextFile(new URL('../markdown/app/static/exform.js', import.meta.url));
  const ad = await Deno.readTextFile(new URL('../markdown/app/static/appdeck.js', import.meta.url));
  const B = [
    ['the draft never saved', 'exform.js', ex, 'o.setSchedule(() => { touched = true; draft.save(); });', 'o.setSchedule(() => {});',   // not even `touched`: with it a scroll of the form saves the draft
      () => { flags.draftOk = undefined; return drafts(); }, 'draftOk'],
    ['no range in the select bar', 'appdeck.js', ad, "button: $1('#ad-select'), range: true,", "button: $1('#ad-select'), range: false,", () => rangeOnly(), 'rangeOk'],
  ];
  for (const [name, file, real, from, to, run, key] of B) {
    if (!real.includes(from)) { verdict(`broken "${name}": the line is there`, false, from); continue; }
    await dropDrafts();
    await p.route(new RegExp('/static/' + file.replace('.', '\\.') + '(\\?|$)'), r => r.fulfill({status: 200, contentType: 'text/javascript', body: real.replace(from, to)}));
    console.log('  (what follows is the broken code: its FAIL lines are expected)');
    sink = checks('the broken pass: ' + name);        // its verdicts are not the suite's: thrown away below
    let out = {};
    try { out = await run(); } catch (e) { console.log('  (stopped: ' + e.message + ')'); out = {draftOk: flags.draftOk}; }
    sink = null;
    await p.unroute(new RegExp('/static/' + file.replace('.', '\\.') + '(\\?|$)'));
    verdict(`broken "${name}" is caught by the suite`, out[key] === false);
    await p.goto('about:blank');
  }
}

async function contactSheet() {
  if (!SHOTS) return;
  const rows = {};
  for (const s of SHOTLIST) { const k = s.name.split('--')[1]; (rows[k] = rows[k] || {caption: s.caption, forms: []}).forms.push(s.name); }
  let body = '';
  for (const [k, r] of Object.entries(rows).sort()) {
    body += `<h2>${k.replace(/^\d+-/, '')}: ${r.caption}</h2><div class="row">` + r.forms.map(n => {
      const f = n.split('--')[0];
      return `<figure><img src="${n}.png" alt="${FORMS[f].label}: ${r.caption}"><figcaption>${FORMS[f].label} ${FORMS[f].w}×${FORMS[f].h}</figcaption></figure>`;
    }).join('') + '</div>';
  }
  await Deno.writeTextFile(SHOTS + '/index.html', `<!doctype html><meta charset="utf-8"><title>3C as built</title>
<style>body{font:15px system-ui,sans-serif;margin:16px;background:#f3eff1;color:#241e21}.row{display:flex;gap:16px;align-items:flex-start;overflow-x:auto}
figure{margin:0}img{height:440px;border:1px solid #ccc;background:#fff}figcaption{font-size:13px;color:#635358}h2{font-size:16px;margin-top:28px}</style>
<h1>a0.7.1 3C as built: a deck and its exercises on the device</h1>
<p>Made by tests/app_exercises.mjs (EX_SHOTS) through the launcher, by touch, the device's limits on, in a seeded tree.
The keyboard shots are the page as the keyboard leaves it (the keyboard itself is not drawn).</p>${body}`);
}

try {
  if (Deno.env.get('EX_STUDY_ONLY')) {          // studying and cramming alone (the A1 check, quickly)
    await studying();
    await dev.close();
    done();
  }
  await forms();
  await makeCard();
  await drafts();
  await wordsAndColours();
  await selecting();
  await everyType();
  await followUp();
  await latex();
  await bin();
  await studying();
  await turned('phone');
  verdict('the range on its own (the broken pass runs it too)', (await rangeOnly()).rangeOk);
  verdict('no error on the page', p.errors.length === 0, p.errors.join(' | '));
  if (!Deno.env.get('EX_QUICK')) await broken();
  await contactSheet();
} catch (e) {
  verdict('the suite ran to its end', false, e.stack || e.message);
  try { await p.screenshot({path: RUN + '-failure.png'}); console.log('  (the page as it stood: ' + RUN + '-failure.png)'); } catch (_) {}
} finally {
  await dev.close();
}
done();
