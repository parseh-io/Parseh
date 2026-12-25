// SPDX-License-Identifier: GPL-3.0-or-later
/* A TAP WHILE A SHEET SLIDES IN (a0.7.5, point 5; docs/app-ui.md "A tap while a sheet slides in").

     deno run --allow-all tests/app_sheet_tap.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     SHEET_TAP_N=<n>   taps per way and form (default 50)
     SHEET_TAP_OLD=1   the same with a0.7.4's kit (the slide not ended by a finger): the figures before

   The Android session lost a tap on an exercise tile while the deck editor's add sheet slid in (tablet, 1 run of 2).
   Measured here on the deck page, through the launcher's harness (tests/lib/applaunch.mjs), on the tablet and the phone:
   the add sheet is opened and, 0-250 ms into its slide, the vocabulary card's tile (.exa-tile[data-type=
   "flashcard:vocab"]) is tapped, N times per way, and what the tap did is counted -- the vocabulary card's form
   opened, another one, the sheet closed (a tap on the scrim), or nothing:
     live   a REAL touch (CDP Input.dispatchTouchEvent touchStart/touchEnd, touch emulation on) at the tile's centre
            where it is drawn at that moment (a finger that follows the tile);
     rest   a real touch at the centre of where the tile comes to rest (a finger that taps where it will be);
     click  element.click() (a scripted click: no pointer at all);
     pw     Playwright's locator.tap() (which waits for the tile to stand still).
   A finger down during the slide ends it (Devkit.sheet): the checks are that every rest touch, click and Playwright
   tap opens the vocabulary card's form; live touches are counted (a finger cannot follow a 200 ms slide).  Last the
   suite's own check: without the end of the slide on a finger down, rest touches on the phone must be lost. */
import { startDevice, settle } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
function check(name, ok, detail = '') {
  results.push({name, ok: !!ok, detail});
  console.log((ok ? '  ok   ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + detail : ''));
  return !!ok;
}
const N = +(Deno.env.get('SHEET_TAP_N') || 50);
const SPAN = 250;
const TILE = '.exa-tile[data-type="flashcard:vocab"]';
const DECK = 'english/everyday-english';
const HOME = Deno.env.get('HOME');
const RUN = HOME + '/.cache/parseh-tests-tmp/app-sheet-tap-run';
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
const dev = await startDevice({form: 'tablet', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev'});
let p = dev.page;
const errors = [];
p.on('pageerror', e => errors.push(e.message));
// SHEET_TAP_OLD=1: the whole measurement with a0.7.4's kit (no end of the slide on a finger down), for the figures before
const OLDKIT = async route => {
  const r = await route.fetch();
  await route.fulfill({response: r, body: (await r.text()).replace("document.addEventListener('pointerdown', snap, true);", '') +
                                          '\nwindow.__oldKit = true;\n'});
};
// on the context, which also sees what the pages' service worker fetches (a page route does not)
if (Deno.env.get('SHEET_TAP_OLD')) await p.context().route('**/lib/devkit.js', OLDKIT);
const kitIs = () => p.evaluate(() => window.__oldKit ? 'old' : 'new');

async function get(path) {
  const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {}
  return j;
}
async function dropDrafts() {
  const j = (await get('/__drafts')) || {};
  for (const d of j.drafts || []) if (/^(exercise|rec):/.test(d.key))
    await fetch(dev.base + '/__drafts/' + encodeURIComponent(d.key), {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}})
      .then(r => r.body && r.body.cancel());
}
async function waitFor(fn, arg, ms = 15000, what = '') {
  const t = Date.now();
  for (;;) {
    let v = false; try { v = await p.evaluate(fn, arg); } catch (_) {}
    if (v) return v;
    if (Date.now() - t > ms) throw Error('waited ' + ms + ' ms for ' + (what || String(fn)) + ' on ' + p.url());
    await sleep(50);
  }
}
async function openDeck() {
  await dev.open('/exercises/deck/' + DECK + '/');
  await settle(p, 1200);
  await waitFor(() => !!document.querySelector('#ad-add') && !!window.Devkit, null, 15000, 'the deck page');
  await sleep(300);
}
/* every sheet closed (back, as Android's key does), the page as it was */
async function closeAll() {
  for (let i = 0; i < 6; i++) {
    const open = await p.evaluate(() => !!document.querySelector('.dk-sheet.dk-in, .dk-sheet:not(.dk-out)'));
    if (!open) break;
    await p.evaluate(() => window.ParsehPage.onBack());
    await sleep(120);
  }
  await waitFor(() => !document.querySelector('.dk-sheet'), null, 5000, 'every sheet gone');
  await dropDrafts();
}
/* the picker opened as the + Add's tap opens it; the page notes when, and every touch and click that follows */
async function openPicker() {
  await p.evaluate(() => {
    window.__tap = {starts: [], clicks: [], moving: []};
    if (!window.__tapHooked) {
      window.__tapHooked = true;
      // the finger down, seen on the window's capture -- before the kit's own listener on the document ends the slide
      addEventListener('pointerdown', () => {
        window.__tap.starts.push(performance.now() - window.__tap.t0);
        // was the sheet still sliding when the finger came down? (its transform not yet at rest)
        const sh = document.querySelector('.exa-pickersheet');
        const tf = sh ? getComputedStyle(sh).transform : 'none';
        window.__tap.moving.push(!sh || !sh.classList.contains('dk-in') || (tf !== 'none' && tf !== 'matrix(1, 0, 0, 1, 0, 0)'));
      }, true);
      addEventListener('click', e => window.__tap.clicks.push({at: performance.now() - window.__tap.t0,
        on: e.target.closest('.exa-tile') ? 'tile:' + e.target.closest('.exa-tile').dataset.type :
            e.target.closest('.dk-scrim') ? 'scrim' : (e.target.className || e.target.tagName)}), true);
    }
    window.__tap.t0 = performance.now();
    document.querySelector('#ad-add').click();
    // the sheet's first place computed before the kit's next frame moves it in, so it SLIDES every time: without
    // a style computed between the sheet's making and that frame the browser has no start for the transition and
    // the sheet is simply there (which one a device gets depends on what else the page did in that frame)
    const sh = document.querySelector('.exa-pickersheet');
    if (sh) sh.getBoundingClientRect();
  });
  return Date.now();
}
/* what the tap did, once everything has settled */
async function outcome() {
  await sleep(650);
  return await p.evaluate(() => {
    const form = document.querySelector('.exa-sheet.dk-in');
    const picker = document.querySelector('.exa-pickersheet.dk-in');
    const out = form ? (form.dataset.type === 'flashcard:vocab' ? 'vocab' : 'other:' + form.dataset.type)
      : picker ? 'nothing' : document.querySelector('.dk-sheet.dk-in') ? 'other-sheet' : 'closed';
    return {out, starts: window.__tap.starts.slice(), clicks: window.__tap.clicks.slice(), moving: window.__tap.moving[0]};
  });
}
async function touch(x, y, hold = 60) {
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
  await sleep(hold);
  await p.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
}
const tileRect = () => p.evaluate(s => { const e = document.querySelector(s); if (!e) return null;
  const r = e.getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2}; }, TILE);

async function run(form) {
  if (dev.form !== form) await dev.turn(form);
  await openDeck();
  await dev.touchOn(p);
  // where the tile comes to rest
  await openPicker();
  await waitFor(() => !!document.querySelector('.exa-pickersheet.dk-in'), null, 5000, 'the picker');
  await sleep(600);
  const rest = await tileRect();
  const vp = await p.evaluate(() => ({w: innerWidth, h: innerHeight, form: document.documentElement.dataset.form}));
  console.log(`  ${form} (${vp.w}x${vp.h}, data-form ${vp.form}, the ${await kitIs()} kit): the tile rests at ${Math.round(rest.x)},${Math.round(rest.y)}`);
  await closeAll();
  const tally = {};
  for (const way of ['live', 'rest', 'click', 'pw']) {
    const t = tally[way] = {vocab: 0, other: 0, closed: 0, nothing: 0, offsets: [], misses: [], moving: 0};
    for (let i = 0; i < N; i++) {
      const d = Math.round(i * SPAN / Math.max(1, N - 1));
      const t0 = await openPicker();
      const wait = d - (Date.now() - t0);
      if (wait > 0) await sleep(wait);
      if (way === 'live') {
        const r = await tileRect();
        if (r) await touch(r.x, r.y);
      } else if (way === 'rest') {
        await touch(rest.x, rest.y);
      } else if (way === 'click') {
        await p.evaluate(s => document.querySelector(s).click(), TILE);
      } else {
        await p.locator(TILE).tap({timeout: 5000}).catch(() => {});
      }
      const o = await outcome();
      if (i === N - 1) t.kit = await kitIs();
      const at = way === 'live' || way === 'rest' ? o.starts[0] : (o.clicks[0] || {}).at;
      t.offsets.push(at == null ? null : Math.round(at));
      if (o.moving) t.moving++;
      const k = o.out === 'vocab' ? 'vocab' : /^other/.test(o.out) ? 'other' : o.out === 'closed' ? 'closed' : 'nothing';
      t[k]++;
      if (k !== 'vocab') t.misses.push({aim: d, at: at == null ? null : Math.round(at), out: o.out, clicks: o.clicks.map(c => c.on + '@' + Math.round(c.at))});
      await closeAll();
    }
    const offs = t.offsets.filter(x => x != null);
    console.log(`  ${form} ${way.padEnd(5)}: ${t.vocab}/${N} opened the vocabulary card, ${t.other} another form, ` +
                `${t.closed} closed the sheet, ${t.nothing} did nothing (the ${t.kit} kit); the tap fell ${Math.min(...offs)}-${Math.max(...offs)} ms after + Add, ${t.moving} of them while the sheet still slid`);
    for (const m of t.misses.slice(0, 8)) console.log('         ' + JSON.stringify(m));
  }
  return tally;
}

const all = {};
for (const form of ['tablet', 'phone']) {
  console.log(form);
  all[form] = await run(form);
}
for (const form of Object.keys(all)) {
  const T = all[form];
  if (!Deno.env.get('SHEET_TAP_OLD')) check(`${form}: the new kit measured`, T.rest.kit === 'new' && T.live.kit === 'new');
  check(`${form}: the measurement is of taps during the slide (${T.rest.moving}/${N} real touches came while it slid)`,
        T.rest.moving >= N / 4, String(T.rest.moving));
  check(`${form}: every real touch where the tile comes to rest opens its form (${T.rest.vocab}/${N})`, T.rest.vocab === N,
        JSON.stringify(T.rest.misses.slice(0, 5)));
  check(`${form}: every element.click() opens its form (${T.click.vocab}/${N})`, T.click.vocab === N, JSON.stringify(T.click.misses.slice(0, 5)));
  check(`${form}: every Playwright tap opens its form (${T.pw.vocab}/${N})`, T.pw.vocab === N, JSON.stringify(T.pw.misses.slice(0, 5)));
  // a finger that follows the moving tile lands, once the slide is ended under it, on what rests there: counted, not
  // judged (no finger can follow a 200 ms slide; the figures are in docs/app-ui.md)
}

/* the suite's own check: the kit without the end of the slide on a finger down (a0.7.4's) must fail the rest check */
console.log('the suite\'s own check: the slide not ended by a finger');
if (!Deno.env.get('SHEET_TAP_OLD')) await p.context().route('**/lib/devkit.js', OLDKIT);
const old = await runOld();
async function runOld() {
  await openDeck();
  await dev.touchOn(p);
  await openPicker();
  await waitFor(() => !!document.querySelector('.exa-pickersheet.dk-in'), null, 5000, 'the picker');
  await sleep(600);
  const rest = await tileRect();
  await closeAll();
  check('the suite\'s own check runs on the old kit', await kitIs() === 'old');
  let hit = 0;
  const tries = 20;
  for (let i = 0; i < tries; i++) {
    const t0 = await openPicker();
    const wait = Math.round(i * 150 / (tries - 1)) - (Date.now() - t0);
    if (wait > 0) await sleep(wait);
    await touch(rest.x, rest.y);
    if ((await outcome()).out === 'vocab') hit++;
    await closeAll();
  }
  return {hit, tries};
}
await p.context().unroute('**/lib/devkit.js');
check(`without it, real touches during the slide are lost (${old.hit}/${old.tries} opened the form; the check catches it)`,
      old.hit < old.tries, JSON.stringify(old));
check('no error on the page', !errors.length, errors.slice(0, 3).join(' | '));

const failed = results.filter(r => !r.ok).length;
console.log(`\n${results.length - failed} of ${results.length} checks passed`);
await dev.close();
Deno.exit(failed ? 1 : 0);
