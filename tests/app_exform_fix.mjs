// SPDX-License-Identifier: GPL-3.0-or-later
/* THE EXERCISE FORM ON A DEVICE, ITS FIXES (a0.7.1, fix lane B; docs/app-ui.md "The exercise form and the deck pages (3C)",
   its "As built (a0.7.1, fixes B)"):

     deno run --allow-all tests/app_exform_fix.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     FX_ONLY=step,photo,targets,latex,rules,broken            runs only those parts

   Through the launcher's harness (tests/lib/applaunch.mjs): the device in a seeded tree, no computer paired, its limits on,
   headless, BY TOUCH:
     step     a follow-up's step being edited when the app is killed comes back AS IT WAS, its last changes in it (it
              came back as the chain's draft, without them);
     photo    a photo of 4000 x 3000 taken in a card's slot is kept as the camera made it, byte for byte (design: "no
              resizing on the device in a0.7.1");
     targets  the rendered exercise's own buttons in the form's preview and the deck's pane are 48 px (they were ~20);
     latex    no computer paired: the LaTeX field says so in words, and the preview's frame has no button (4B's rule);
   and last the suite's own check: a form whose step keeps no draft of its own (served through page.route) must fail.

   ITS WAITS (a0.8.7 tests rework, lane 2): no fixed pause between gestures.  After each one the suite waits for what
   the gesture leads to -- a sheet in or gone, the select mode and the rows ticked, the focus in the field tapped, the
   exercise drawn in the deck's pane ("Drawing…" gone), the form's LaTeX note, the step's draft on the server or gone,
   the form the kit measured after a turn -- and then for the page to stand still (rest(): its scroll, the panes, the
   sheets and their bodies' scroll, the bars, the running animations).  The taps are the toolbox's (the target standing
   still, nothing covering it).  The broken pass's verdicts go to a set of their own (they are expected to fail). */
import { startDevice } from './lib/applaunch.mjs';
import { checks, check, done, until, onPage, still, tap as fingerTap } from './lib/check.mjs';

// the suite's verdicts (name, ok, detail): the toolbox's soft check; during the broken pass, into that pass's own set
let sink = null;
function verdict(name, ok, detail = '') {
  const seenDetail = ok || detail === '' || detail === undefined ? undefined : String(detail).slice(0, 400);
  if (sink) sink.check(!!ok, name, seenDetail); else check(!!ok, name, seenDetail);
  return !!ok;
}
const HOME = Deno.env.get('HOME');
const RUN = (Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp') + '/app-exform-fix-run';
const ONLY = (Deno.env.get('FX_ONLY') || '').split(',').filter(Boolean);
const want = part => !ONLY.length || ONLY.includes(part);
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
await Deno.mkdir(RUN, {recursive: true});
const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev'});
const p = dev.page;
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
async function del(path) { await fetch(dev.base + path, {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}}); }
async function itemsOf(path) { return ((await get('/exercises/api/decks/' + path)).json || {}).items || []; }
async function dropDrafts() {
  const j = (await get('/__drafts')).json || {};
  for (const d of j.drafts || []) if (/^(exercise|exstep|rec):/.test(d.key)) await del('/__drafts/' + encodeURIComponent(d.key));
}
async function draftOf(key) { return ((await get('/__drafts/' + encodeURIComponent(key))).json || {}).draft; }
async function rect(sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, sel);
}
// a finger's tap on the target's middle, through the toolbox (it waits for the target to stand still, in view, and
// refuses one that something covers)
const tap = sel => fingerTap(p, sel, 'a tap on ' + sel + ' (on ' + p.url() + ')');
// a field tapped: the focus in it before anything is typed
async function tapField(sel) {
  await tap(sel);
  await waitFor(s => document.activeElement === document.querySelector(s), sel, 5000, 'the focus in ' + sel);
}
// a state of the page, waited for: the toolbox's onPage, which throws naming the state when it never comes
const waitFor = (fn, arg = null, ms = 15000, what = '') =>
  onPage(p, fn, arg, (what || String(fn).replace(/\s+/g, ' ').slice(0, 160)) + ' (on ' + p.url() + ')', {ms, every: 150});
// the same where the CHECK that follows is the verdict: its timeout answers false, and that check is the red
async function seen(fn, arg = null, ms = 8000, what = '') {
  try { return await waitFor(fn, arg, ms, what); } catch (_) { return false; }
}
async function seenHere(fn, what, ms = 8000) {
  try { return await until(fn, what, {ms}); } catch (_) { return false; }
}
/* THE PAGE AT REST: what a gesture moves -- the window's scroll, the panes, the sheets (in, sliding, gone) and their
   bodies' scroll, the bars above the keyboard, the form and the keyboard the kit measured, the running animations --
   read until it has stood still for `quiet` ms. */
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
// the form the kit measures for each of the launcher's (lib/devkit.js formOf)
const KIT_FORM = {'phone': 'narrow', 'phone-sideways': 'short'};
async function turned(f) {
  await dev.turn(f);
  await waitFor(k => document.documentElement.getAttribute('data-form') === k, KIT_FORM[f], 10000, 'the kit measuring the ' + f + ' form');
  await rest('the page turned to ' + f);
}
async function openDeck() {
  await dev.open('/exercises/deck/' + DECK + '/');
  await waitFor(() => document.querySelectorAll('#ad-rows > li[data-id]').length, null, 15000, 'the deck page and its rows');
  await waitFor(() => document.fonts.status === 'loaded', null, 15000, 'the fonts in');
  await rest('the deck page');
}
// a sheet opened: in, and at rest
async function sheetIn(sel, what, ms = 15000) {
  await waitFor(s => document.querySelector(s), sel, ms, what);
  await rest(what);
}
// back, as often as a sheet is in: each back closes the newest (one fewer in), the page at rest after it
async function closeSheets() {
  for (let i = 0; i < 6; i++) {
    const n = await p.evaluate(() => document.querySelectorAll('.dk-sheet.dk-in').length);
    if (!n) break;
    await dev.back();
    await seen(k => document.querySelectorAll('.dk-sheet.dk-in').length < k, n, 5000, 'a sheet closed by back');
    await rest('the page after back');
  }
}
// the open step's sheet: its first text field
const stepField = () => p.evaluate(() => {
  const sh = [...document.querySelectorAll('.exa-sheet.exa-stepsheet.dk-in')].pop();
  const f = sh && [...sh.querySelectorAll('textarea, input[type=text]')].find(x => x.getClientRects().length && !x.closest('.exa-pathfield'));
  if (!f) return '';
  f.id = f.id || 'fx-step-field'; return '#' + f.id;
});

/* ======================= a step's own draft, across a kill ======================= */
async function chainOf2() {
  await openDeck();
  const items = await itemsOf(DECK);
  const ok = items.filter(it => !it.steps && !(it.mates || []).length && !(it.errors || []).length).slice(0, 2);
  await tap('#ad-select');
  await waitFor(() => document.querySelector('#ad-rows').classList.contains('dk-selecting'), null, 5000, 'the select mode');
  await rest('the select mode');
  for (const it of ok) {
    await tap(`#ad-rows > li[data-id="${it.id}"]`);
    await waitFor(id => document.querySelector(`#ad-rows > li[data-id="${id}"]`).classList.contains('dk-chosen'), it.id, 5000, 'the row ticked');
  }
  await tap('[data-dk=selmore]'); await sheetIn('.dk-selmore-sheet.dk-in', 'the select bar\'s More');
  await tap('#ad-sel-chain'); await sheetIn('.exa-sheet.dk-in .ex-step-row', 'the chain\'s form');
}
async function stepDraft() {
  console.log('\na step being edited when the app is killed');
  await dropDrafts();
  await chainOf2();
  await tap('.ex-step-row:nth-child(1) .ex-step-toggle');
  await sheetIn('.exa-stepmenu.dk-in', 'the step\'s menu');
  await tap('#exa-step-edit');
  await sheetIn('.exa-sheet.exa-stepsheet.dk-in', 'the step\'s sheet', 10000);
  const f = await stepField();
  await tapField(f);
  await p.keyboard.insertText(' STEPWORD');
  // the step's own draft on the server, the word in it (a draft is written within a second of the last key)
  let keys = [], sk, sd = null;
  await seenHere(async () => {
    keys = ((await get('/__drafts')).json || {}).drafts.map(d => d.key);
    sk = keys.find(k => k.startsWith('exstep:'));
    sd = sk ? await draftOf(sk) : null;
    return !!sd && /STEPWORD/.test(sd.value.source || '');
  }, 'the step\'s own draft on the server', 8000);
  verdict('the step being edited has a draft of its own, as it is typed', !!sd && /STEPWORD/.test(sd.value.source || ''), JSON.stringify(keys));
  verdict('… under a name the deck\'s half-written cards do not list ("exstep:")', !!sk && !keys.some(k => k.startsWith('exercise:') && k.endsWith(':step')));
  await dev.killBySystem();
  let back = '';
  try {
    back = await waitFor(() => { const sh = [...document.querySelectorAll('.exa-sheet.exa-stepsheet.dk-in')].pop();
      if (!sh) return ''; const t = [...sh.querySelectorAll('textarea, input[type=text]')].map(x => x.value).join(' ');
      return /STEPWORD/.test(t) ? t : ''; }, null, 25000, 'the step back');
  } catch (e) { console.log('    ' + e.message); }
  verdict('after a kill the chain opens again, then the step AS IT WAS, its last changes in it', /STEPWORD/.test(back), back.slice(0, 200));
  const chainUnder = await p.evaluate(() => document.querySelectorAll('.exa-sheet.dk-in').length >= 2 && !!document.querySelector('.exa-sheet.dk-in .ex-step-row'));
  verdict('… over the chain\'s own sheet (back goes to the chain)', chainUnder);
  // saving the step puts it in the chain and ends its draft
  await rest('the step back');
  await tap('.exa-sheet.exa-stepsheet.dk-in .exa-save');
  await waitFor(() => !document.querySelector('.exa-sheet.exa-stepsheet.dk-in'), null, 8000, 'the step saved');
  await seen(() => /STEPWORD/.test(document.querySelector('.ex-step-row .ex-step-words').textContent), null, 5000, 'the chain\'s step with the words');
  await seenHere(async () => !(await draftOf(sk)), 'the step\'s own draft gone', 8000);
  await rest('the chain after the step');
  const words = await p.evaluate(() => document.querySelector('.ex-step-row .ex-step-words').textContent);
  verdict('Save step: the chain\'s step has the words', /STEPWORD/.test(words), words);
  verdict('… and the step\'s own draft is gone', !(await draftOf(sk)));
  await closeSheets();
  await dropDrafts();
}

/* ======================= a photo kept as the camera made it ======================= */
async function photo() {
  console.log('\na photo of 4000 x 3000 kept as it was taken');
  await dropDrafts();
  // the "camera": a JPEG of 4000 x 3000 made in a page (noise, so it is several megabytes)
  const b64 = await p.evaluate(() => new Promise(done => {
    const c = document.createElement('canvas'); c.width = 4000; c.height = 3000;
    const x = c.getContext('2d'); const img = x.createImageData(4000, 3000);
    for (let i = 0; i < img.data.length; i += 4) { img.data[i] = (i * 7) & 255; img.data[i + 1] = (i * 13) & 255; img.data[i + 2] = (i >> 9) & 255; img.data[i + 3] = 255; }
    x.putImageData(img, 0, 0);
    c.toBlob(b => { const r = new FileReader(); r.onload = () => done(r.result.split(',')[1]); r.readAsDataURL(b); }, 'image/jpeg', 0.92);
  }));
  const bytes = Uint8Array.from(atob(b64), ch => ch.charCodeAt(0));
  const file = RUN + '/camera-4000x3000.jpg';
  await Deno.writeFile(file, bytes);
  await openDeck();
  await tap('#ad-add'); await sheetIn('.exa-pickersheet.dk-in', 'the picker');
  await tap('.exa-tile[data-type="flashcard:vocab"]'); await sheetIn('.exa-sheet.dk-in', 'the form');
  dev.queueFiles([file]);
  await tap('.exa-sheet .exa-slot[data-kind=image] .dk-slot-take');
  await waitFor(() => document.querySelector('.exa-sheet .exa-slot[data-kind=image][data-state=filled]'), null, 30000, 'the photo in its slot');
  let stored = null;
  for await (const e of Deno.readDir(DECKDIR + '/images')) if (e.name.startsWith('camera-4000x3000')) stored = DECKDIR + '/images/' + e.name;
  const kept = stored ? await Deno.readFile(stored) : new Uint8Array();
  const same = kept.length === bytes.length && kept.every((v, i) => v === bytes[i]);
  verdict('Take a photo: the photo is stored byte for byte as the camera made it (' + (bytes.length / 1e6).toFixed(1) + ' MB, 4000 x 3000)', same,
        stored + ' ' + kept.length + ' vs ' + bytes.length);
  await closeSheets();
  await dropDrafts();
}

/* ======================= the rendered exercise's buttons, 48 px ======================= */
async function targets() {
  console.log('\nthe rendered exercise\'s own buttons');
  await dropDrafts();
  await openDeck();
  // the rows the deck page shows (a step of a follow-up is not a row of its own)
  const ids = await p.evaluate(() => [...document.querySelectorAll('#ad-rows > li[data-id]')].map(li => li.dataset.id).slice(0, 8));
  const bad = [];
  let looked = 0;
  for (const id of ids) {
    if (!(await p.$(`#ad-rows > li[data-id="${id}"]`))) continue;
    await tap(`#ad-rows > li[data-id="${id}"]`);
    // the exercise drawn in the pane (its "Drawing…" gone: the item's page answered and bound)
    await seen(i => { const pv = document.querySelector('.ad-pv'); return document.querySelector(`#ad-rows > li.ad-now[data-id="${i}"]`) && pv &&
                      !/Drawing…/.test(pv.textContent); }, id, 10000, 'the exercise drawn');
    await rest('the exercise drawn');
    const small = await p.evaluate(() => {
      const out = [];
      for (const el of document.querySelectorAll('.ad-pv .exercise button, .ad-pv .exercise [role=button], .ad-pv .exercise select, .exa-preview .exercise button')) {
        if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
        const r = el.getBoundingClientRect();
        if (r.width < 47.5 || r.height < 47.5) out.push((el.className || el.tagName) + ' "' + el.textContent.trim().slice(0, 12) + '" ' + Math.round(r.width) + 'x' + Math.round(r.height));
      }
      return {small: out, n: document.querySelectorAll('.ad-pv .exercise button').length};
    });
    looked += small.n;
    if (small.small.length) bad.push(id + ': ' + small.small.slice(0, 4).join(', '));
    // a phone shows the open exercise in place of the list: back to the list
    await closeSheets();
    if (!(await rect('#ad-rows'))) {
      await dev.back();
      await seen(() => { const l = document.querySelector('#ad-rows'); return l && l.getClientRects().length; }, null, 5000, 'the list again');
      await rest('the list again');
    }
    if (!(await rect('#ad-rows'))) await openDeck();
  }
  verdict('the deck\'s open exercise: every button of the rendered exercise >= 48 px (' + looked + ' looked at)', looked > 0 && !bad.length, bad.join(' | '));
  // and in the form's preview
  await tap('#ad-add'); await sheetIn('.exa-pickersheet.dk-in', 'the picker');
  await tap('.exa-tile[data-type="single-choice"]').catch(() => tap('.exa-tile[data-type^="single"]'));
  await sheetIn('.exa-sheet.dk-in', 'the form');
  await tap('#exa-preview-btn');
  await waitFor(() => document.querySelector('.exa-preview .exercise'), null, 8000, 'the preview');
  await rest('the preview');
  const pv = await p.evaluate(() => [...document.querySelectorAll('.exa-preview .exercise button, .exa-preview .exercise input[type=text]')]
    .filter(el => el.getClientRects().length).map(el => { const r = el.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }));
  verdict('the form\'s preview: its buttons >= 48 px', pv.length > 0 && pv.every(([w, h]) => w >= 47.5 && h >= 47.5), JSON.stringify(pv));
  await closeSheets();
  await dropDrafts();
}

/* ======================= no computer paired: words, no button ======================= */
async function latex() {
  console.log('\na LaTeX drawing with no computer paired');
  await dropDrafts();
  await openDeck();
  await tap('#ad-add'); await sheetIn('.exa-pickersheet.dk-in', 'the picker');
  await tap('.exa-tile[data-type="flashcard:jolly"]'); await sheetIn('.exa-sheet.dk-in', 'the form');
  await p.evaluate(() => { document.querySelector('.exa-sheet textarea.ex-jolly-text').id = 'fx-jolly'; });
  await tapField('#fx-jolly');
  await p.keyboard.insertText('::::latex\n\\fbox{fix B unpaired}\n::::');
  const n = await p.evaluate(() => { const t = [...document.querySelectorAll('.exa-sheet textarea.ex-jolly-text')]; t.forEach((x, i) => { x.id = 'fx-jolly-' + i; }); return t.length; });
  for (let i = 1; i < n; i++) { await tapField('#fx-jolly-' + i); await p.keyboard.insertText('Side ' + i + '.'); }
  // the field's note, written once the form has read the drawing in the text
  await seen(() => /A device cannot draw it/.test((document.querySelector('.exa-latexnote') || {}).textContent || ''), null, 8000, 'the LaTeX note');
  await rest('the form with its note');
  const note = await p.evaluate(() => (document.querySelector('.exa-latexnote') || {}).textContent || '');
  verdict('the field says a device cannot draw it and no computer is paired (the words are true)', /A device cannot draw it/.test(note) && /no computer is paired/.test(note) && !/when it is next reached/.test(note), note);
  await tap('#exa-preview-btn');
  const frame = await waitFor(() => document.querySelector('.exa-preview .latex-fail') ? 'yes' : '', null, 10000, 'the frame').catch(() => '');
  await rest('the preview with its frame');
  verdict('the preview shows the frame, with no button to send it (no partner: no button)', frame === 'yes' &&
        await p.evaluate(() => !document.querySelector('.exa-preview [data-latex-lend]')));
  await closeSheets();
  await dropDrafts();
}

/* ======================= every field named; the notch kept clear on a phone sideways ======================= */
async function rules() {
  console.log('\nevery field has a name; the side insets on a phone sideways');
  await dropDrafts();
  await openDeck();
  await tap('#ad-add'); await sheetIn('.exa-pickersheet.dk-in', 'the picker');
  await tap('.exa-tile[data-type="flashcard:jolly"]'); await sheetIn('.exa-sheet.dk-in', 'the form');
  const nameless = () => p.evaluate(() => [...document.querySelectorAll('.exa-sheet.dk-in textarea, .exa-sheet.dk-in input[type=text], .exa-sheet.dk-in select, .math-overlay textarea, .modal-overlay textarea')]
    .filter(f => {
      if (f.getAttribute('aria-label') || f.getAttribute('aria-labelledby')) return false;
      if (f.id && document.querySelector('label[for="' + f.id + '"]')) return false;
      const lab = f.closest('label'); if (!lab) return true;
      const t = [...lab.childNodes].filter(n => n !== f && !(n.nodeType === 1 && n.matches('button, details, small'))).map(n => n.textContent).join('').trim();
      return !t;
    }).map(f => f.className || f.tagName));
  const n1 = await nameless();
  verdict('the form: every field has a name the accessibility tree reads', !n1.length, n1.join(', '));
  // the maths sheet over the form (∑ in the bar above the keyboard)
  await p.evaluate(() => { document.querySelector('.exa-sheet textarea.ex-jolly-text').id = 'fx-j0'; });
  await tapField('#fx-j0');
  await seen(() => [...document.querySelectorAll('.dk-keybar:not([hidden]) button')].some(x => x.textContent === '∑'), null, 5000, 'the bar with ∑');
  await p.evaluate(() => { const b = [...document.querySelectorAll('.dk-keybar:not([hidden]) button')].find(x => x.textContent === '∑'); if (b) b.click(); });
  await seen(() => !!document.querySelector('textarea.mathbox'), null, 8000, 'the maths sheet');
  await rest('the maths sheet');
  const n2 = await nameless();
  verdict('… and the maths sheet over it', !n2.length && await p.evaluate(() => !!document.querySelector('textarea.mathbox')), n2.join(', '));
  await closeSheets();
  // a phone sideways, with a notch on the left (the app's inset)
  await turned('phone-sideways');
  await p.evaluate(() => document.documentElement.style.setProperty('--app-inset-left', '44px'));
  await rest('the page with the notch');
  await tap('#ad-add'); await sheetIn('.exa-pickersheet.dk-in', 'the picker');
  await tap('.exa-tile[data-type="flashcard:vocab"]'); await sheetIn('.exa-sheet.dk-in', 'the form');
  const left = await p.evaluate(() => {
    const sh = document.querySelector('.exa-sheet.dk-in');
    const f = [...sh.querySelectorAll('.dk-sheet-body textarea, .dk-sheet-body input[type=text]')].find(x => x.getClientRects().length);
    const h = sh.querySelector('.dk-sheet-head h2, .dk-sheet-head *');
    const save = sh.querySelector('.dk-sheet-foot button');
    return {field: f ? f.getBoundingClientRect().left : -1, head: h ? h.getBoundingClientRect().left : -1, foot: save ? save.getBoundingClientRect().left : -1};
  });
  verdict('a phone sideways: the form keeps clear of a 44 px notch (field, head, foot all right of it)', left.field >= 44 && left.head >= 44 && left.foot >= 44, JSON.stringify(left));
  await p.evaluate(() => document.documentElement.style.removeProperty('--app-inset-left'));
  await closeSheets();
  await turned('phone');
  await dropDrafts();
}

/* ======================= the suite's own check ======================= */
async function broken() {
  console.log('\nbroken code is caught (its FAIL lines are expected)');
  const handler = async route => {
    const r = await route.fetch(); const t = await r.text();
    await route.fulfill({response: r, body: t.replace('if (!ctx.stepDraft) return {};', 'return {};')});
  };
  await p.context().route(u => /exform\.js/.test(u.pathname), handler);
  const mine = sink = checks('the broken pass (a step with no draft of its own)');
  try { await stepDraft(); } catch (e) { console.log('    ' + e.message); }
  finally { sink = null; }
  await p.context().unrouteAll({behavior: 'ignoreErrors'}).catch(() => {});
  const c = mine.counts();
  verdict('broken: a step with no draft of its own — caught', c.failed > 0, JSON.stringify(c));
  await closeSheets().catch(() => {});
  await dropDrafts();
}

try {
  if (want('step')) await stepDraft();
  if (want('photo')) await photo();
  if (want('targets')) await targets();
  if (want('latex')) await latex();
  if (want('rules')) await rules();
  if (want('broken')) await broken();
  verdict('no page error', !flags.stack, flags.stack || '');
} catch (e) {
  verdict('the suite ran to its end', false, String(e.stack || e).slice(0, 900));
  try { await p.screenshot({path: RUN + '/failed.png'}); } catch (_) {}
} finally {
  await dev.close();
}
done();
