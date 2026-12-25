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
   and last the suite's own check: a form whose step keeps no draft of its own (served through page.route) must fail. */
import { startDevice, settle } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
function check(name, ok, detail = '') {
  results.push({name, ok: !!ok, detail});
  console.log((ok ? '  ok   ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + String(detail).slice(0, 400) : ''));
  return !!ok;
}
const HOME = Deno.env.get('HOME');
const RUN = HOME + '/.cache/parseh-tests-tmp/app-exform-fix-run';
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
async function tap(sel, {scroll = true} = {}) {
  if (scroll) await p.evaluate(s => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); }, sel);
  await sleep(80);
  const r = await rect(sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(180);
}
async function waitFor(fn, arg, ms = 15000, what = '') {
  const t = Date.now();
  for (;;) {
    let v = false; try { v = await p.evaluate(fn, arg); } catch (_) {}
    if (v) return v;
    if (Date.now() - t > ms) throw Error('waited ' + ms + ' ms for ' + (what || String(fn)) + ' on ' + p.url());
    await sleep(150);
  }
}
async function openDeck() {
  await dev.open('/exercises/deck/' + DECK + '/'); await settle(p, 1200);
  await waitFor(() => document.querySelectorAll('#ad-rows').length, null, 15000, 'the deck page'); await sleep(400);
}
async function closeSheets() { for (let i = 0; i < 6 && await p.$('.dk-sheet.dk-in'); i++) { await dev.back(); await sleep(300); } }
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
  for (const it of ok) await tap(`#ad-rows > li[data-id="${it.id}"]`);
  await tap('[data-dk=selmore]'); await waitFor(() => document.querySelector('.dk-selmore-sheet.dk-in'));
  await tap('#ad-sel-chain'); await waitFor(() => document.querySelector('.exa-sheet.dk-in .ex-step-row')); await sleep(500);
}
async function stepDraft() {
  console.log('\na step being edited when the app is killed');
  await dropDrafts();
  await chainOf2();
  await tap('.ex-step-row:nth-child(1) .ex-step-toggle');
  await waitFor(() => document.querySelector('.exa-stepmenu.dk-in'));
  await tap('#exa-step-edit');
  await waitFor(() => document.querySelector('.exa-sheet.exa-stepsheet.dk-in'), null, 10000, 'the step\'s sheet');
  await sleep(500);
  const f = await stepField();
  await tap(f);
  await p.keyboard.insertText(' STEPWORD');
  await sleep(2000);
  const keys = ((await get('/__drafts')).json || {}).drafts.map(d => d.key);
  const sk = keys.find(k => k.startsWith('exstep:'));
  const sd = sk ? await draftOf(sk) : null;
  check('the step being edited has a draft of its own, as it is typed', !!sd && /STEPWORD/.test(sd.value.source || ''), JSON.stringify(keys));
  check('… under a name the deck\'s half-written cards do not list ("exstep:")', !!sk && !keys.some(k => k.startsWith('exercise:') && k.endsWith(':step')));
  await dev.killBySystem();
  await settle(p, 1500);
  let back = '';
  try {
    back = await waitFor(() => { const sh = [...document.querySelectorAll('.exa-sheet.exa-stepsheet.dk-in')].pop();
      if (!sh) return ''; const t = [...sh.querySelectorAll('textarea, input[type=text]')].map(x => x.value).join(' ');
      return /STEPWORD/.test(t) ? t : ''; }, null, 25000, 'the step back');
  } catch (e) { console.log('    ' + e.message); }
  check('after a kill the chain opens again, then the step AS IT WAS, its last changes in it', /STEPWORD/.test(back), back.slice(0, 200));
  const chainUnder = await p.evaluate(() => document.querySelectorAll('.exa-sheet.dk-in').length >= 2 && !!document.querySelector('.exa-sheet.dk-in .ex-step-row'));
  check('… over the chain\'s own sheet (back goes to the chain)', chainUnder);
  // saving the step puts it in the chain and ends its draft
  await tap('.exa-sheet.exa-stepsheet.dk-in .exa-save', {scroll: false});
  await waitFor(() => !document.querySelector('.exa-sheet.exa-stepsheet.dk-in'), null, 8000, 'the step saved');
  await sleep(800);
  const words = await p.evaluate(() => document.querySelector('.ex-step-row .ex-step-words').textContent);
  check('Save step: the chain\'s step has the words', /STEPWORD/.test(words), words);
  check('… and the step\'s own draft is gone', !(await draftOf(sk)));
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
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in')); await sleep(300);
  await tap('.exa-tile[data-type="flashcard:vocab"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in')); await sleep(600);
  dev.queueFiles([file]);
  await tap('.exa-sheet .exa-slot[data-kind=image] .dk-slot-take');
  await waitFor(() => document.querySelector('.exa-sheet .exa-slot[data-kind=image][data-state=filled]'), null, 30000, 'the photo in its slot');
  let stored = null;
  for await (const e of Deno.readDir(DECKDIR + '/images')) if (e.name.startsWith('camera-4000x3000')) stored = DECKDIR + '/images/' + e.name;
  const kept = stored ? await Deno.readFile(stored) : new Uint8Array();
  const same = kept.length === bytes.length && kept.every((v, i) => v === bytes[i]);
  check('Take a photo: the photo is stored byte for byte as the camera made it (' + (bytes.length / 1e6).toFixed(1) + ' MB, 4000 x 3000)', same,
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
    await tap(`#ad-rows > li[data-id="${id}"]`); await sleep(900);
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
    if (!(await rect('#ad-rows'))) { await dev.back(); await sleep(500); }
    if (!(await rect('#ad-rows'))) await openDeck();
  }
  check('the deck\'s open exercise: every button of the rendered exercise >= 48 px (' + looked + ' looked at)', looked > 0 && !bad.length, bad.join(' | '));
  // and in the form's preview
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in')); await sleep(300);
  await tap('.exa-tile[data-type="single-choice"]').catch(() => tap('.exa-tile[data-type^="single"]'));
  await waitFor(() => document.querySelector('.exa-sheet.dk-in')); await sleep(600);
  await tap('#exa-preview-btn', {scroll: false});
  await waitFor(() => document.querySelector('.exa-preview .exercise'), null, 8000, 'the preview');
  await sleep(500);
  const pv = await p.evaluate(() => [...document.querySelectorAll('.exa-preview .exercise button, .exa-preview .exercise input[type=text]')]
    .filter(el => el.getClientRects().length).map(el => { const r = el.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }));
  check('the form\'s preview: its buttons >= 48 px', pv.length > 0 && pv.every(([w, h]) => w >= 47.5 && h >= 47.5), JSON.stringify(pv));
  await closeSheets();
  await dropDrafts();
}

/* ======================= no computer paired: words, no button ======================= */
async function latex() {
  console.log('\na LaTeX drawing with no computer paired');
  await dropDrafts();
  await openDeck();
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'));
  await tap('.exa-tile[data-type="flashcard:jolly"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in')); await sleep(500);
  await p.evaluate(() => { document.querySelector('.exa-sheet textarea.ex-jolly-text').id = 'fx-jolly'; });
  await tap('#fx-jolly');
  await p.keyboard.insertText('::::latex\n\\fbox{fix B unpaired}\n::::');
  const n = await p.evaluate(() => { const t = [...document.querySelectorAll('.exa-sheet textarea.ex-jolly-text')]; t.forEach((x, i) => { x.id = 'fx-jolly-' + i; }); return t.length; });
  for (let i = 1; i < n; i++) { await tap('#fx-jolly-' + i); await p.keyboard.insertText('Side ' + i + '.'); }
  await sleep(1800);
  const note = await p.evaluate(() => (document.querySelector('.exa-latexnote') || {}).textContent || '');
  check('the field says a device cannot draw it and no computer is paired (the words are true)', /A device cannot draw it/.test(note) && /no computer is paired/.test(note) && !/when it is next reached/.test(note), note);
  await tap('#exa-preview-btn', {scroll: false});
  const frame = await waitFor(() => document.querySelector('.exa-preview .latex-fail') ? 'yes' : '', null, 10000, 'the frame').catch(() => '');
  await sleep(1200);
  check('the preview shows the frame, with no button to send it (no partner: no button)', frame === 'yes' &&
        await p.evaluate(() => !document.querySelector('.exa-preview [data-latex-lend]')));
  await closeSheets();
  await dropDrafts();
}

/* ======================= every field named; the notch kept clear on a phone sideways ======================= */
async function rules() {
  console.log('\nevery field has a name; the side insets on a phone sideways');
  await dropDrafts();
  await openDeck();
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'));
  await tap('.exa-tile[data-type="flashcard:jolly"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in')); await sleep(800);
  const nameless = () => p.evaluate(() => [...document.querySelectorAll('.exa-sheet.dk-in textarea, .exa-sheet.dk-in input[type=text], .exa-sheet.dk-in select, .math-overlay textarea, .modal-overlay textarea')]
    .filter(f => {
      if (f.getAttribute('aria-label') || f.getAttribute('aria-labelledby')) return false;
      if (f.id && document.querySelector('label[for="' + f.id + '"]')) return false;
      const lab = f.closest('label'); if (!lab) return true;
      const t = [...lab.childNodes].filter(n => n !== f && !(n.nodeType === 1 && n.matches('button, details, small'))).map(n => n.textContent).join('').trim();
      return !t;
    }).map(f => f.className || f.tagName));
  const n1 = await nameless();
  check('the form: every field has a name the accessibility tree reads', !n1.length, n1.join(', '));
  // the maths sheet over the form (∑ in the bar above the keyboard)
  await p.evaluate(() => { document.querySelector('.exa-sheet textarea.ex-jolly-text').id = 'fx-j0'; });
  await tap('#fx-j0');
  await p.evaluate(() => { const b = [...document.querySelectorAll('.dk-keybar:not([hidden]) button')].find(x => x.textContent === '∑'); if (b) b.click(); });
  await sleep(800);
  const n2 = await nameless();
  check('… and the maths sheet over it', !n2.length && await p.evaluate(() => !!document.querySelector('textarea.mathbox')), n2.join(', '));
  await closeSheets();
  // a phone sideways, with a notch on the left (the app's inset)
  await dev.turn('phone-sideways'); await sleep(500);
  await p.evaluate(() => document.documentElement.style.setProperty('--app-inset-left', '44px'));
  await tap('#ad-add'); await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'));
  await tap('.exa-tile[data-type="flashcard:vocab"]'); await waitFor(() => document.querySelector('.exa-sheet.dk-in')); await sleep(800);
  const left = await p.evaluate(() => {
    const sh = document.querySelector('.exa-sheet.dk-in');
    const f = [...sh.querySelectorAll('.dk-sheet-body textarea, .dk-sheet-body input[type=text]')].find(x => x.getClientRects().length);
    const h = sh.querySelector('.dk-sheet-head h2, .dk-sheet-head *');
    const save = sh.querySelector('.dk-sheet-foot button');
    return {field: f ? f.getBoundingClientRect().left : -1, head: h ? h.getBoundingClientRect().left : -1, foot: save ? save.getBoundingClientRect().left : -1};
  });
  check('a phone sideways: the form keeps clear of a 44 px notch (field, head, foot all right of it)', left.field >= 44 && left.head >= 44 && left.foot >= 44, JSON.stringify(left));
  await p.evaluate(() => document.documentElement.style.removeProperty('--app-inset-left'));
  await closeSheets();
  await dev.turn('phone'); await sleep(400);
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
  const before = results.length;
  try { await stepDraft(); } catch (e) { console.log('    ' + e.message); }
  await p.context().unrouteAll({behavior: 'ignoreErrors'}).catch(() => {});
  const mine = results.splice(before);
  check('broken: a step with no draft of its own — caught', mine.some(r => !r.ok), mine.map(r => (r.ok ? 'ok ' : 'FAIL ') + r.name).join(' | '));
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
  check('no page error', !flags.stack, flags.stack || '');
} catch (e) {
  check('the suite ran to its end', false, String(e.stack || e).slice(0, 900));
  try { await p.screenshot({path: RUN + '/failed.png'}); } catch (_) {}
} finally {
  await dev.close();
  const bad = results.filter(r => !r.ok);
  console.log(`\n${results.length - bad.length} passed, ${bad.length} failed`);
  Deno.exit(bad.length ? 1 : 0);
}
