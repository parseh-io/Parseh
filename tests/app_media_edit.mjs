// SPDX-License-Identifier: GPL-3.0-or-later
/* EDITING INSIDE A VIDEO AND A BOOK ON THE DEVICE (a0.7.1, lane 3E; docs/app-ui.md, "Editing inside a video and a
   book (3E)" and its nine decisions; lib/appmedia.js):

     deno run --allow-all tests/app_media_edit.mjs           (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     E3_SHOTS=<dir> deno run --allow-all tests/app_media_edit.mjs    also photographs the built screens in the five
                                                                     forms, with an index.html contact sheet
     E3_ONLY=forms,learner,words,divide,llm,info,chapter,note,notes,delete,draft,back,look,wordline,kanbun,llmkill,float,
             changed,band,side,vocrows,computer,broken   only those parts (changed starts a partner: tests/app_device.py partner)

   Through the launcher's harness (tests/lib/applaunch.mjs): the device in a seeded tree, its limits on, headless, BY TOUCH
   (CDP taps), the keyboard by a shrunken viewport.  The Persian fixture video (tests/fixtures/videos/persian, given
   the seeded film as its picture and a model's note on two phrases) and the seeded Persian book (mini-fa).  Every
   write is read back from the video's or the book's own files.
     * the five forms: the ✎ switch, the band over the top bar (as tall, not under a side panel), a tap marks a phrase
       or a chunk and gives a 48 px ✎ (the page's own tap does not happen), the sheet: under the video on a phone and
       a tablet upright and the split, the kit's side sheet sideways; its head drawn (not folded by the page's header
       rules); every target >= 48 px; nothing off the screen; no sideways scroll; the field above the keyboard; on a
       phone sideways with the keyboard up, the field alone (the head and the foot folded);
     * the nine decisions, each observed; real round trips (the words and a gloss, a colour; a cut and a join; a
       stretch's prompt and a pasted answer filled; the information and the level; a chapter's name in the contents;
       a note in a seam; a video deleted from its ⋯ and from the shelf, and put back from Settings);
     * the draft across a reload, a server restart and the background; the back order; the learner's taps unchanged
       outside the edit mode;
   fix D (the 3E open items, and the "changed on <partner>" notice):
     * Look it up… in More: the computer's lookup (dictionary, sentences) in a sheet, its buttons put into the sheet;
     * the Japanese word line (Parseh.wordstrip) in the chunk's sheet, saved with it; the kanbun switch in the
       information sheet of a worded language only, saved;
     * the LLM sheet with its copied prompt and pasted answer back after the server was killed and the page reopened;
     * on a phone the top bar scrolled away while the video plays: a 48 px ✎ floats within reach and turns the mode on;
     * paired with a partner that changes the video and the book: "This video/book was changed on <partner>", Reload,
       the partner's version on the page and the unsaved draft back;
   the independent review's lane E (a0.7.1 review C1-C3):
     * band: one band on the reader and the player, Done ✓ last, ⋯ before it, the same words, ✱ only with notes;
     * side: a Persian book's side sheet at the right, the column narrowed beside it, the chunk in view (decision 5);
     * vocrows: a book's vocabulary as rows (✎, ×, ＋ word, ＋ verb), every line of every seeded book cut and joined
       byte for byte, a sheet saved with no edit writes nothing, one meaning changed changes that alone, the source
       behind More (decision 4);
     * computer: with the app mode off none of it is on the reader or the player;
   and last the suite's own check: deliberately broken code (served through a route) must make its checks fail.

   A BOOK REBUILT BY A SAVE inside a tree outside the checkout (every harness's) loses its relative climb to lib/
   (tests/mobile_harness.py relinks only at build time): the reader's pages are relinked here as they are served. */
import { startDevice, settle, ROOT, PY, FORMS as FORM_SIZE } from './lib/applaunch.mjs';
import { until, onPage, still, watch, check, counts, done, sleep } from './lib/check.mjs';

// the suite's soft check, its name first as it always was: the toolbox's check (a failure counted, the suite goes on)
const expect = (name, ok, detail = '') => check(!!ok, name, detail && !ok ? String(detail).slice(0, 500) : undefined);
const HOME = Deno.env.get('HOME');
// a folder of its own for each run, so that copies of the suite can run at once (tests/repeat.py; docs/releasing.md)
const RUN = await Deno.makeTempDir({dir: (Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp'), prefix: 'app-media-edit-'});
const SHOTS = Deno.env.get('E3_SHOTS') || '';
const ONLY = (Deno.env.get('E3_ONLY') || '').split(',').filter(Boolean);
const want = part => !ONLY.length || ONLY.includes(part);
const FORMS = ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways'];
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev', partner: want('changed')});
let p = dev.page;
const flags = {};
p.on('pageerror', e => { if (!flags.stack) { flags.stack = e.stack; console.log('  PAGEERROR ' + String(e.stack).slice(0, 900)); } });
await p.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: dev.base});

/* ---------------- the video and the book */
const V = 'fA6bK2mQ8sT', VD = dev.tree + '/root/youtube/videos/persian/' + V, FX = ROOT + '/tests/fixtures/videos/persian/' + V;
await Deno.mkdir(VD, {recursive: true});
for (const f of ['transcript.txt', 'video.json']) await Deno.copyFile(FX + '/' + f, VD + '/' + f);
{
  const ann = JSON.parse(await Deno.readTextFile(FX + '/annotations.json'));
  ann.segments[1].chunks[1].note = 'The model was unsure: “excuse me” or “sorry”?';
  ann.segments[2].chunks[0].note = 'toman, not rial: say so in the vocabulary?';
  await Deno.writeTextFile(VD + '/annotations.json', JSON.stringify(ann, null, 1));
  const meta = JSON.parse(await Deno.readTextFile(VD + '/video.json')); meta.url = '';
  await Deno.writeTextFile(VD + '/video.json', JSON.stringify(meta, null, 1));
  await Deno.copyFile(dev.tree + '/root/youtube/videos/english/street-market-a1b2c3/media.mp4', VD + '/media.mp4');
}
const VURL = '/youtube/v/' + V + '/', BURL = dev.seeded.readers.fa;
const BD = dev.tree + '/root' + BURL.replace(/\/reader\/$/, '');
const ann = async () => JSON.parse(await Deno.readTextFile(VD + '/annotations.json'));
async function texOf() {
  let out = '';
  async function walk(d) { for await (const e of Deno.readDir(d)) { const q = d + '/' + e.name; if (e.isDirectory && e.name !== 'reader') await walk(q); else if (e.name.endsWith('.tex')) out += await Deno.readTextFile(q); } }
  await walk(BD); return out;
}
async function treeHas(dir, text) {
  async function walk(d) { for await (const e of Deno.readDir(d)) { const q = d + '/' + e.name;
    if (e.isDirectory) { if (e.name !== 'reader' && await walk(q)) return true; }
    else if (/\.(json|tex|txt|md)$/.test(e.name) && (await Deno.readTextFile(q)).includes(text)) return true; } return false; }
  return await walk(dir);
}
// the reader relinked as it is served (see the head of this file)
const OUTDIR = BD + '/reader';
const climb = new TextDecoder().decode((await new Deno.Command(PY, {args: ['-c', 'import os,sys;print(os.path.relpath(sys.argv[1],sys.argv[2]))', ROOT, OUTDIR], stdout: 'piped'}).output()).stdout).trim() + '/';
async function relink(ctx) {
  await ctx.route(u => u.pathname.startsWith(BURL) && /(\/|\.html)$/.test(u.pathname), async route => {
    try { const r = await route.fetch(); const t = await r.text(); await route.fulfill({response: r, body: t.split(climb).join('/')}); }
    catch (_) { await route.continue().catch(() => {}); }
  });
}
await relink(p.context());

async function get(path) {
  const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, json: j, text: t};
}
async function send(method, path, body) {
  const r = await fetch(dev.base + path, {method, headers: {Cookie: 'parseh_app_key=' + dev.key, 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)});
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, json: j};
}
async function dropDrafts() {
  const j = (await get('/__drafts')).json || {};
  for (const d of j.drafts || []) if (/^(chunk|llm):/.test(d.key)) await send('DELETE', '/__drafts/' + encodeURIComponent(d.key));
}

/* ---------------- touch */
async function rect(sel) {
  return await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden');
    if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right}; }, sel);
}
// WHAT IS TAPPED STANDS STILL FIRST.  A sheet slides in (devkit: a finger that comes down while it slides ends the slide
// at once, so a point measured while it moved is no longer the button's), a page scrolled to a chunk may still be
// scrolling, a sheet grows when the server's preview comes: on a busy computer a rectangle read too early is tapped
// where the thing no longer is, and nothing happens.  Measured once it has kept its place for six frames (and, in a
// sheet, once that sheet is in), as tests/app_restart.mjs does
async function standsStill(sel) {
  const ok = await p.evaluate(sel => new Promise(done => {
    const at = () => { const e = [...document.querySelectorAll(sel)].find(x => x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden');
                       if (!e) return ''; const sh = e.closest('.dk-sheet'); if (sh && !sh.classList.contains('dk-in')) return '';
                       const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height].join(','); };
    let last = at(), same = 0, frames = 0;
    const look = () => { const now = at(); same = now && now === last ? same + 1 : 0; last = now;
                         if (same >= 6) done(true); else if (++frames > 1200) done(false); else requestAnimationFrame(look); };
    requestAnimationFrame(look);
  }), sel).catch(() => false);
  if (!ok) throw Error('never stood still: ' + sel + ' on ' + p.url());
}
// two frames: what a change of the page's set going (a class, a transition) has started by then
const frames = () => p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
// THE KIT AT REST: no sheet, scrim, band, dialog, bar or mark of the kit's in the middle of a slide or a fade
// (getAnimations: the CSS transitions and animations; one that repeats for ever, a spinner, is no slide)
const KIT = '.dk-sheet, .dk-scrim, .dk-band, .dk-dialog, .dk-pickbar, .dk-pencil, .dk-actionbar, .am-walk, .pg-panel';
async function calm(what) {
  await frames();
  await onPage(p, sel => !document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.getTiming().iterations !== Infinity &&
    a.effect.target && a.effect.target.closest && a.effect.target.closest(sel)), KIT, (what || 'the page') + ': the kit at rest', {ms: 10000});
}
async function tap(sel, {scroll = false} = {}) {
  if (scroll) await p.evaluate(s => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); }, sel);
  await standsStill(sel);
  const r = await rect(sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  // what the tap set going ended (a sheet in or out, a band); what it leads to is waited for at each call
  await calm('a tap on ' + sel);
}
async function hold(sel, ms = 750) {
  const r = await rect(sel);
  const cdp = await p.context().newCDPSession(p);
  const x = r.x + r.w / 2, y = r.y + Math.min(r.h / 2, 30);
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
  await sleep(ms);   // the gesture itself: a finger held this long is a hold, not a tap
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  await cdp.detach();
  await calm('a hold on ' + sel);
}
// a wait for a predicate run in the page: the toolbox's (it throws on its timeout, saying what it last saw)
const waitFor = (fn, arg, ms = 15000, what = '', seen = null) =>
  onPage(p, fn, arg, (what || String(fn).slice(0, 80)) + ' on ' + p.url(), {ms, every: 150, show: seen ? () => JSON.stringify(seen()) : null});
// what back can change: the sheets and dialogs in, the mode, a mark, the stretch bar, the page itself
const layer = () => p.evaluate(() => ({url: location.href, sheets: document.querySelectorAll('.dk-sheet.dk-in, .dk-dialog.dk-in').length,
  on: document.documentElement.classList.contains('am-on'), picked: document.querySelectorAll('.dk-picked').length,
  bar: !!document.querySelector('.dk-pickbar'), walk: !!document.querySelector('.am-walk:not([hidden])')}));
// Android's back, and what it took: one step of the back order taken, and the kit at rest after it
async function back(what = 'back') {
  const w = await watch(layer, what);
  const said = await dev.back();
  await w.changed({ms: 10000});
  await calm(what);
  return said;
}
// the device turned, the page laid out at its new size
async function turned(form) {
  await dev.turn(form);
  await onPage(p, w => innerWidth === w, FORM_SIZE[form].w, 'the page ' + FORM_SIZE[form].w + ' px wide', {ms: 10000});
  await calm('turned to ' + form);
}
// a draft as the server holds it (lib/devkit.js draft(): written 600 ms after the last change)
const draftOf = async key => JSON.stringify((await get('/__drafts/' + encodeURIComponent(key))).json || {});
const chunkKey = () => 'chunk:' + new URL(p.url()).pathname;
const draftHas = (key, text) => until(async () => (await draftOf(key)).includes(text), 'the draft ' + key + ' on the server holding “' + text + '”', {ms: 15000});
const SHOTLIST = [];
async function shot(name, caption) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.screenshot({path: SHOTS + '/' + name + '.png'});
  SHOTLIST.push({name, caption});
}
// every target of the edit mode's own controls >= 48 px, nothing of them off the screen sideways, no sideways scroll
async function measure(label) {
  // a sheet still sliding in is not where it will stay: measure what is at rest (on a slow machine the slide takes longer)
  await calm(label);
  const m = await p.evaluate(() => {
    const small = [], off = [];
    const sel = '#am-edit, .dk-band button, .dk-pencil, .dk-pickbar button, .am-walk button, .dk-sheet:not(.am-folded) button, ' +
                '.dk-sheet:not(.am-folded) input:not([type=checkbox]), .dk-sheet:not(.am-folded) select, .dk-sheet:not(.am-folded) textarea, ' +
                '.am-free, .gap .plus, #tocwrap .tocedit[data-kind=chapter]';
    for (const e of document.querySelectorAll(sel)) {
      if (!e.getClientRects().length || e.closest('[hidden]') || getComputedStyle(e).visibility === 'hidden') continue;
      const r = e.getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight) continue;
      const sheetBody = e.closest('.dk-sheet-body');
      if (sheetBody) { const b = sheetBody.getBoundingClientRect(); if (r.bottom < b.top || r.top > b.bottom) continue; }
      const name = (e.id || e.getAttribute('aria-label') || e.textContent || e.className || e.tagName).toString().trim().slice(0, 24);
      if (r.width < 47.5 || r.height < 47.5) small.push(name + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
      if (r.left < -1 || r.right > innerWidth + 1) off.push(name + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
    }
    return {small, off, hscroll: document.scrollingElement.scrollWidth > innerWidth + 1};
  });
  expect(label + ': every target >= 48 px', !m.small.length, m.small.join(', '));
  expect(label + ': nothing off the screen', !m.off.length, m.off.join(', '));
  expect(label + ': no sideways scroll', !m.hscroll);
  return m;
}

/* ---------------- the pages */
async function openPage(url) {
  await dev.open(url); await settle(p, 1200);
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready, null, 30000, 'the edit layer');
  // the page laid out: its height and place standing, the kit at rest
  await still(() => p.evaluate(() => [Math.round(scrollY), document.documentElement.scrollHeight]), url + ': the page laid out', {quiet: 250, ms: 15000});
  await calm(url);
}
async function enter() {
  // the top bar scrolls with the page on a phone: back to it first, as a finger would
  for (let k = 0; k < 6; k++) {
    const r = await p.evaluate(() => { const r = document.querySelector('#am-edit').getBoundingClientRect(); return {top: r.top, ih: innerHeight}; });
    if (r.top >= 0 && r.top < r.ih - 48) break;
    // a finger pulls the page down (a player following its video lets go of the page under a finger)
    const cdp = await p.context().newCDPSession(p);
    const x = 200, y0 = Math.round(r.ih * 0.45);
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y: y0}]});
    for (let i = 1; i <= 10; i++) { await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x, y: y0 + 30 * i}]}); await sleep(16); }
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await cdp.detach();
    // the page where the pull left it, once its scroll stopped
    await still(() => p.evaluate(() => [Math.round(scrollY), Math.round(document.querySelector('#am-edit').getBoundingClientRect().top)]),
                'the page pulled down', {quiet: 200, ms: 10000});
  }
  await tap('#am-edit');
  try { await waitFor(() => document.documentElement.classList.contains('am-on') && document.querySelector('.dk-band'), null, 8000, 'the edit mode'); }
  catch (e) {
    await p.screenshot({path: RUN + '/enter-failed.png'}).catch(() => {});
    console.log('   enter failed: ' + await p.evaluate(() => JSON.stringify({on: ParsehAppMedia.on(), cls: document.documentElement.className, sw: (() => { const r = document.querySelector('#am-edit').getBoundingClientRect(); const e = document.elementFromPoint(r.x + 24, r.y + 24); return [r.x, r.y, r.width, r.height, e && e.outerHTML.slice(0, 100)]; })()})));
    throw e;
  }
  await calm('the edit mode');
}
const VBLOCK = (si, ci) => `#segs .seg[data-i="${si}"] .w[data-j="${ci}"]`;
const BBLOCK = n => `main .pass .w[data-c="${n}"]`;
let BOOK_N = null;
async function bookChunk() {
  if (BOOK_N != null) return BOOK_N;
  BOOK_N = await p.evaluate(() => { for (const e of document.querySelectorAll('main .pass .w[data-c]')) { const n = +e.dataset.c;
    if (n >= 3 && rowOf(n) && rowOf(n).querySelector('.gl') && srcOf(n).en && srcOf(n).fa.split(' ').length >= 2) return n; } return null; });
  return BOOK_N;
}
async function markBlock(sel) {
  await p.evaluate(s => { const e = document.querySelector(s); e.scrollIntoView({block: 'center'}); }, sel);
  await standsStill(sel);
  // a person taps what they see: where the centred block is under the pinned video (a split screen, whose app bar is
  // one row since the review's lane C), it is brought up from the foot instead, as a finger would scroll it
  const hidden = await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length);
    const q = e.getClientRects()[0]; const at = document.elementFromPoint(q.x + q.width / 2, q.y + q.height / 2);
    if (at && e.contains(at)) return false;
    let c = at; while (c && c.parentElement && getComputedStyle(c).position !== 'sticky' && getComputedStyle(c).position !== 'fixed') c = c.parentElement;
    const cover = c && c.getBoundingClientRect ? c.getBoundingClientRect().bottom : q.y;
    window.scrollBy(0, -(cover + 16 - q.y)); return true; }, sel);
  await standsStill(sel);
  // an inline phrase or chunk may wrap: its first line's box
  const r = await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); const q = e.getClientRects()[0];
    return {x: q.x, y: q.y, w: q.width, h: q.height}; }, sel);
  const x = r.x + r.w / 2, y = r.y + r.h / 2;
  if (Deno.env.get('E3_DEBUG')) console.log('   tap', sel, JSON.stringify(r), await p.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return e && e.outerHTML.slice(0, 120); }, [x, y]));
  if (Deno.env.get('E3_DEBUG')) await p.evaluate(() => { window.__ev = []; ['pointerdown', 'pointerup', 'click', 'scroll', 'devkit:blocktap'].forEach(t => { window.addEventListener(t, e => __ev.push(t + ':' + ((e.target && e.target.className) || '').toString().slice(0, 20)), true); document.addEventListener(t, e => __ev.push('d' + t), true); }); });
  // what the tap does, whatever it is: a mark (the edit mode), the stretch bar's words, the gloss's cloud, the reader's own handlers
  const did = await watch(() => p.evaluate(() => ({picked: [...document.querySelectorAll('.dk-picked')].map(e => e.outerHTML.slice(0, 80)),
    pen: !!document.querySelector('.dk-pencil:not([hidden])'), bar: (document.querySelector('.dk-pickbar') || {}).textContent || '',
    cloud: !!(document.querySelector('#cloud') && !document.querySelector('#cloud').hidden && document.querySelector('#cloud').getClientRects().length),
    heard: window.__heard || 0})), 'what a tap on ' + sel + ' does');
  await p.touchscreen.tap(x, y);
  await did.changed({ms: 8000});
  await calm('a tap on ' + sel);
  if (Deno.env.get('E3_DEBUG')) console.log('   after', await p.evaluate(() => JSON.stringify({ev: window.__ev, picked: !!document.querySelector('.dk-picked'), pen: document.querySelector('.dk-pencil') && document.querySelector('.dk-pencil').hidden, on: ParsehAppMedia.on(), paused: window.ParsehPlayer && ParsehPlayer.paused()})));
}
async function openSheet(sel) {
  await markBlock(sel);
  await waitFor(() => { const e = document.querySelector('.dk-pencil'); return e && !e.hidden; }, null, 5000, 'the ✎');
  await tap('.dk-pencil');
  await waitFor(() => document.querySelector('.am-chunk.dk-in'), null, 8000, 'the chunk sheet');
  await calm('the chunk sheet');
}
async function sheetButton(label, scope = '.dk-sheet.dk-in') {
  // the button there: a sheet or bar a tap before opens has it once it is drawn
  const id = await until(() => p.evaluate(([l, sc]) => { const all = [...document.querySelectorAll(sc)]; const s = all[all.length - 1]; if (!s) return null;
    const b = [...s.querySelectorAll('button')].find(x => x.textContent.trim().startsWith(l)); if (!b) return null; b.id = b.id || 'e3-' + Math.random().toString(36).slice(2); b.scrollIntoView({block: 'nearest'}); return b.id; }, [label, scope]),
    'a button “' + label + '” in ' + scope, {ms: 10000});
  await tap('#' + id);
  lastSheetTap = await p.evaluate(id => { const b = document.getElementById(id); if (!b) return {gone: true}; const r = b.getBoundingClientRect(), s = b.closest('.dk-sheet');
    return {label: b.textContent.trim(), disabled: b.disabled, y: Math.round(r.y), said: ((s && s.querySelector('.am-said')) || {}).textContent, open: !!(s && s.classList.contains('dk-in'))}; }, id).catch(e => ({reloading: String(e).slice(0, 80)}));
}
let lastSheetTap = null;
async function typeIn(k, text, {replace = true} = {}) {
  const sel = `.dk-sheet.dk-in [data-k="${k}"]`;
  await p.evaluate(s => document.querySelector(s).scrollIntoView({block: 'center'}), sel);
  await tap(sel);
  if (replace) await p.evaluate(s => { const f = document.querySelector(s); f.select(); }, sel);
  await p.keyboard.insertText(text);
}
const visible = sel => p.evaluate(s => !![...document.querySelectorAll(s)].find(e => e.getClientRects().length && !e.closest('[hidden]')), sel);

/* ======================= 1. the five forms ======================= */
async function forms() {
  console.log('\nthe five forms');
  for (const form of FORMS) {
    await turned(form);
    for (const kind of ['video', 'book']) {
      const L = form + ' ' + kind;
      await dropDrafts();
      await openPage(kind === 'video' ? VURL : BURL);
      const sel = kind === 'video' ? VBLOCK(1, 1) : BBLOCK(await bookChunk());
      const plusOut = await visible('.gap .plus');
      expect(L + ': the seams’ + hidden outside the edit mode (decision 6)', !plusOut);
      if (kind === 'video') expect(L + ': no ✱ outside the edit mode (decision 7)', !(await visible('#notesbtn')) && !(await visible('#am-notes')));
      await shot(`${kind}-01-reading--${form}`, 'reading: the ✎ in the top bar');
      await enter();
      const b = await p.evaluate(() => { const h = document.querySelector('header').getBoundingClientRect(), b = document.querySelector('.dk-band').getBoundingClientRect();
        return {ht: Math.round(h.top), hh: Math.round(h.height), bt: Math.round(b.top), bh: Math.round(b.height)}; });
      expect(L + ': the band covers the top bar, as tall (decision 1)', Math.abs(b.bt - b.ht) <= 2 && b.bh >= Math.max(48, b.hh - 1), JSON.stringify(b));
      const plus = await p.evaluate(() => [...document.querySelectorAll('.gap .plus')].filter(e => e.getClientRects().length).map(e => Math.round(Math.min(e.getBoundingClientRect().width, e.getBoundingClientRect().height))));
      expect(L + ': the seams’ + in the edit mode, 48 px (decision 6)', plus.length > 0 && plus.every(x => x >= 48), JSON.stringify(plus.slice(0, 5)));
      await measure(L + ' edit mode');
      await shot(`${kind}-02-edit-mode--${form}`, 'the edit mode: the band, the seams’ +');
      await markBlock(sel);
      const marked = await p.evaluate(() => ({pen: !document.querySelector('.dk-pencil').hidden, cloud: !!(document.querySelector('#cloud') && !document.querySelector('#cloud').hidden && document.querySelector('#cloud').getClientRects().length)}));
      expect(L + ': a tap marks it with a ✎, the page’s own tap does not happen (decision 1)', marked.pen && !marked.cloud, JSON.stringify(marked));
      await shot(`${kind}-03-marked--${form}`, 'a tap marks the ' + (kind === 'video' ? 'phrase' : 'chunk'));
      await tap('.dk-pencil');
      await waitFor(() => document.querySelector('.am-chunk.dk-in'), null, 8000, 'the chunk sheet');
      await calm(L + ': the chunk sheet');
      const g = await p.evaluate(() => {
        const s = document.querySelector('.am-chunk'), r = s.getBoundingClientRect(), h = s.querySelector('.dk-sheet-head'), t = s.querySelector('.dk-sheet-head h2').getBoundingClientRect();
        const v = document.querySelector('#vid'), vr = v ? v.getBoundingClientRect() : null, band = document.querySelector('.dk-band').getBoundingClientRect();
        const scrim = [...document.querySelectorAll('.dk-scrim')].filter(x => getComputedStyle(x).display !== 'none').length;
        return {top: Math.round(r.top), left: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height), vb: vr && Math.round(vr.bottom),
                head: h.tagName, title: Math.round(t.height), iw: innerWidth, ih: innerHeight, scrim, bandRight: Math.round(band.right),
                form: document.documentElement.dataset.form, words: s.querySelector('[data-k=fa]').value};
      });
      expect(L + ': the sheet’s head is drawn (not folded by the page’s header rules; kit item 1)', g.head !== 'HEADER' && g.title >= 16, JSON.stringify(g));
      expect(L + ': the words are a field (decision 4)', g.words.length > 0);
      if (kind === 'video' && (form === 'phone' || form === 'tablet' || form === 'split'))
        expect(L + ': the sheet sits under the video, the whole width (decisions 5, kit item 4)', Math.abs(g.top - g.vb) <= 2 && g.w === g.iw, JSON.stringify(g));
      if (form === 'phone-sideways') expect(L + ': a side sheet, the video at the left (decision 3)', g.left >= g.iw / 2 - 2 && g.h >= g.ih - 2, JSON.stringify(g));
      if (form === 'tablet-sideways') expect(L + ': a side panel beside the page, no scrim, the band ends at its edge (kit item 5)', g.scrim === 0 && g.bandRight <= g.left + 1, JSON.stringify(g));
      if (kind === 'video') expect(L + ': the video stays in sight', g.vb > 0 && (form === 'phone-sideways' || form === 'tablet-sideways' ? true : g.vb <= g.top + 2));
      await measure(L + ' the sheet');
      await shot(`${kind}-04-sheet--${form}`, 'the ' + (kind === 'video' ? 'phrase' : 'chunk') + '’s sheet');
      // the keyboard: the meaning above it; a phone sideways shows the field alone
      await p.evaluate(() => document.querySelector('.am-chunk [data-k=en]').scrollIntoView({block: 'center'}));
      await tap('.am-chunk [data-k=en]');
      await dev.keyboard(true);
      // the kit hears the keyboard (html[data-keyboard=up]) and brings the field above it: read once it stands
      await waitFor(() => document.documentElement.dataset.keyboard === 'up', null, 10000, 'the keyboard heard');
      await still(() => p.evaluate(() => { const r = document.activeElement.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom), Math.round(visualViewport.height)]; }),
                  L + ': the field placed above the keyboard', {quiet: 300, ms: 10000});
      await calm(L + ': the keyboard up');
      const k = await p.evaluate(() => { const f = document.activeElement, r = f.getBoundingClientRect(), vv = visualViewport;
        const s = document.querySelector('.am-chunk'); const head = s.querySelector('.dk-sheet-head'), foot = s.querySelector('.dk-sheet-foot');
        return {k: f.dataset.k, bottom: Math.round(r.bottom), top: Math.round(r.top), vis: Math.round(vv.height + vv.offsetTop), kb: document.documentElement.dataset.keyboard || '',
                head: head.getClientRects().length ? Math.round(head.getBoundingClientRect().height) : 0, foot: foot.getClientRects().length ? Math.round(foot.getBoundingClientRect().height) : 0}; });
      expect(L + ': the field above the keyboard (' + k.bottom + ' / ' + k.vis + ')', k.k === 'en' && k.kb === 'up' && k.bottom <= k.vis && k.top >= 0, JSON.stringify(k));
      if (form === 'phone-sideways') expect(L + ': keyboard up on a phone sideways, the field alone (kit item 7)', k.head === 0 && k.foot === 0, JSON.stringify(k));
      await shot(`${kind}-05-keyboard--${form}`, 'the keyboard up: the field above it');
      await p.evaluate(() => document.activeElement.blur());
      await dev.keyboard(false);
      await waitFor(() => document.documentElement.dataset.keyboard !== 'up', null, 10000, 'the keyboard gone');
      await calm(L + ': the keyboard down');
      // the More sheet and the band's ⋯ in this form
      await sheetButton('More…', '.am-chunk');
      await waitFor(() => document.querySelector('.am-more.dk-in'), null, 5000, 'More');
      await measure(L + ' More');
      await shot(`${kind}-06-more--${form}`, 'More: cut, join, a stretch, delete the gloss');
      await back();
      await back();
      await sheetButton('⋯', '.dk-band');
      await waitFor(() => document.querySelector('.am-bandmore.dk-in'), null, 5000, 'the band’s ⋯');
      await measure(L + ' the band’s ⋯');
      await shot(`${kind}-07-band-more--${form}`, 'the band’s ⋯');
      await back();
      // a cut's sheet in this form (written nothing): a phrase of three words
      await openSheet(kind === 'video' ? VBLOCK(1, 2) : sel);
      await sheetButton('More…', '.am-chunk'); await sheetButton('✂ Cut in two', '.am-more');
      await waitFor(() => document.querySelector('.am-divide .am-cut'), null, 8000, 'the cut’s places');
      await measure(L + ' cut in two');
      await shot(`${kind}-08-cut--${form}`, 'cut in two: the ✂ places, the halves’ fields');
      while (await p.evaluate(() => document.querySelectorAll('.dk-sheet.dk-in').length)) { await back(); }
      // the ✎ switch under the band in the mode on some forms: a tap that finds it not there is no fault; back below leaves the mode
      await tap('#am-edit').catch(() => {});
      if (await p.evaluate(() => document.documentElement.classList.contains('am-on'))) { await back(); }
      // the stretch bar in this form
      await enter();
      await sheetButton('⋯', '.dk-band'); await sheetButton('Gloss a stretch', '.am-bandmore');
      await waitFor(() => document.querySelector('.dk-pickbar'), null, 5000, 'the stretch bar');
      const u1 = kind === 'video' ? '#segs .seg[data-i="1"] .w' : 'main .sub[data-s="1"] [data-c]';
      const u2 = kind === 'video' ? '#segs .seg[data-i="2"] .w' : 'main .sub[data-s="2"] [data-c]';
      await markBlock(u1); await markBlock(u2);
      const bar = await p.evaluate(() => document.querySelector('.dk-pickbar').textContent);
      expect(L + ': a stretch picked by tapping on the text', /From (caption|sentence) 2 to (caption|sentence) 3/.test(bar), bar);
      await measure(L + ' the stretch bar');
      await shot(`${kind}-09-stretch--${form}`, 'a stretch picked by tapping');
      await sheetButton('Next', '.dk-pickbar');
      await waitFor(() => document.querySelector('.am-llmsheet.dk-in') && window.ParsehAppMedia.state, null, 5000, 'the LLM sheet');
      await calm(L + ': the LLM sheet');
      await measure(L + ' the LLM sheet');
      await shot(`${kind}-10-llm--${form}`, 'a stretch glossed with an LLM: copy, paste, fill');
      while (await p.evaluate(() => document.querySelectorAll('.dk-sheet.dk-in').length)) { await back(); }
      if (await p.evaluate(() => document.documentElement.classList.contains('am-on'))) { await back(); }
      expect(L + ': back leaves the edit mode last', !(await p.evaluate(() => document.documentElement.classList.contains('am-on'))));
    }
  }
  await turned('phone');
}

/* ======================= 2. the learner's taps, and the pause (decisions 1, 2) ======================= */
async function learner() {
  console.log('\nthe learner’s taps outside the edit mode; the pause');
  await dropDrafts();
  await openPage(VURL);
  await markBlock(VBLOCK(1, 1));
  const cloud = await waitFor(() => { const c = document.querySelector('#cloud'); return c && !c.hidden && c.getClientRects().length; }, null, 4000, 'the cloud').catch(() => false);   // a timeout here is the check's red: the check below says it
  expect('video, out of the edit mode: a tap on a phrase opens its gloss as today', !!cloud);
  expect('video, out of the edit mode: no ✎ mark', await p.evaluate(() => { const e = document.querySelector('.dk-pencil'); return !e || e.hidden; }));
  await p.evaluate(() => ParsehPlayer.ungloss());
  await waitFor(() => { const c = document.querySelector('#cloud'); return !c || c.hidden || !c.getClientRects().length; }, null, 5000, 'the gloss closed');
  await p.evaluate(() => ParsehPlayer.play());
  await waitFor(() => !ParsehPlayer.paused(), null, 15000, 'the video playing');
  const playing = await p.evaluate(() => !ParsehPlayer.paused());
  await enter();
  const paused = await p.evaluate(() => ParsehPlayer.paused());
  expect('the video pauses when the edit mode turns on (decision 2)', playing && paused, JSON.stringify({playing, paused}));
  await openSheet(VBLOCK(1, 1));
  const at = await p.evaluate(() => { const c = ParsehPlayer.edit.segs(); return {next: c[2].start, start: c[1].start}; });
  await tap('.am-chunk .dk-headbtn');
  // the caption playing; then it stops by itself at its end
  const during = await waitFor(() => !ParsehPlayer.paused(), null, 10000, 'the caption playing');
  await waitFor(() => ParsehPlayer.paused(), null, 15000, 'the caption heard once');
  const t = await p.evaluate(() => ParsehPlayer.time());
  expect('the sheet’s ▶ plays this caption once and stops at its end (decision 2)', during && t >= at.start && t <= at.next + 0.6, JSON.stringify({during, t, at}));
  await back();
  await back();
  expect('Done leaves it paused (decision 2)', await p.evaluate(() => ParsehPlayer.paused() && !document.documentElement.classList.contains('am-on')));
  // the book: a tap plays from there and opens its gloss outside the mode, nothing of the page's inside it
  await openPage(BURL);
  const n = await bookChunk();
  // the reader's own listeners sit on the document: what reaches it out of the mode, and what does not in it
  await p.evaluate(() => { window.__heard = 0; ['pointerup', 'click', 'touchend'].forEach(t => document.addEventListener(t, e => { if (e.target.closest && e.target.closest('[data-c]')) window.__heard++; }, true)); });
  await markBlock(BBLOCK(n));
  const heardOut = await p.evaluate(() => window.__heard);
  expect('book, out of the edit mode: a tap on a chunk reaches the reader’s own handlers', heardOut >= 2, String(heardOut));
  expect('book, out of the edit mode: no ✎ mark', await p.evaluate(() => { const e = document.querySelector('.dk-pencil'); return !e || e.hidden; }));
  await p.evaluate(() => { const c = document.querySelector('#cloud'); if (c) c.hidden = true; window.__heard = 0; });
  await enter();
  await markBlock(BBLOCK(n));
  const heardIn = await p.evaluate(() => ({heard: window.__heard, pen: !document.querySelector('.dk-pencil').hidden}));
  expect('book, in the edit mode: none of it reaches the reader, the chunk is marked (decision 1)', heardIn.heard === 0 && heardIn.pen, JSON.stringify(heardIn));
}

/* ======================= 3. the words and a gloss (decision 4), a colour ======================= */
async function words() {
  console.log('\nthe words, a gloss and a colour, saved and found in the files');
  await turned('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await openSheet(VBLOCK(1, 1));
  const was = (await ann()).segments[1].chunks[1];
  await typeIn('en', 'excuse me, written on the device');
  await sheetButton('Red', '.am-chunk');
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 8000, 'saved');
  let c = (await ann()).segments[1].chunks[1];
  expect('video: the meaning saved into annotations.json', c.en === 'excuse me, written on the device', JSON.stringify(c));
  expect('video: the colour saved', c.col === 'red', JSON.stringify(c));
  expect('video: the phrase repainted on the page', await p.evaluate(() => document.querySelector('#segs .seg[data-i="1"] .w[data-j="1"]').className.includes('red')));
  // the words: refused against the transcript, written once the box says the phrase is the annotator's
  await openSheet(VBLOCK(1, 1));
  await typeIn('fa', was.fa + ' جان', {replace: true});
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => document.querySelector('.am-chunk .am-said.bad'), null, 8000, 'the refusal');
  const refused = await p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent);
  expect('video: changed words are checked against the transcript, the refusal in its words (decision 4)', /transcript|reproduce/i.test(refused) && (await ann()).segments[1].chunks[1].fa === was.fa, refused);
  await tap('.am-chunk .am-free');
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 8000, 'saved');
  c = (await ann()).segments[1].chunks[1];
  expect('video: the words written with “need not reproduce” ticked (decision 4)', c.fa === was.fa + ' جان' && c.free === true, JSON.stringify(c));
  await shot('video-11-saved--phone', 'saved: the phrase repainted');
  // the book
  await openPage(BURL); await enter();
  const n = await bookChunk();
  const bwas = await p.evaluate(n => srcOf(n), n);
  await openSheet(BBLOCK(n));
  await typeIn('en', 'MEANING FROM THE DEVICE');
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 15000, 'saved');
  expect('book: the meaning saved into the chapter’s .tex', (await texOf()).includes('MEANING FROM THE DEVICE'));
  expect('book: the chunk repainted without a reload, the mode kept', await p.evaluate(n => document.querySelector('.row[data-c="' + n + '"]').textContent.includes('MEANING FROM THE DEVICE') && document.documentElement.classList.contains('am-on') && !ParsehAppMedia.state.cameBack, n));
  await openSheet(BBLOCK(n));
  await typeIn('fa', bwas.fa + 'ی');
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => document.querySelector('.am-chunk .am-said.bad'), null, 10000, 'the refusal');
  const brefused = await p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent);
  expect('book: changed words are checked against the source, refused in its words (decision 4)', brefused.length > 10 && !(await texOf()).includes(bwas.fa + 'ی'), brefused);
  await tap('.am-chunk .am-free');
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 15000, 'saved');
  expect('book: the words written with “need not reproduce” ticked (decision 4)', (await texOf()).includes(bwas.fa + 'ی'));
}

/* ======================= 4. cut in two, and join ======================= */
async function divide() {
  console.log('\na cut and a join');
  await turned('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  const n0 = (await ann()).segments[2].chunks.length;
  await openSheet(VBLOCK(2, 0));
  await sheetButton('More…', '.am-chunk'); await sheetButton('✂ Cut in two', '.am-more');
  await waitFor(() => document.querySelector('.am-divide .am-cut[aria-pressed=true]'), null, 8000, 'the cut');
  await sheetButton('Cut it here', '.am-divide');
  await waitFor(() => window.ParsehAppMedia.state.divided, null, 10000, 'cut', () => lastSheetTap);
  expect('video: cut in two, written', (await ann()).segments[2].chunks.length === n0 + 1);
  expect('video: the transcript drawn again, the mode kept', await p.evaluate(n => document.querySelectorAll('#segs .seg[data-i="2"] .fa .w').length === n + 1 || document.querySelectorAll('#segs .seg[data-i="2"] .w[data-j]').length >= n + 1, n0) && await p.evaluate(() => document.documentElement.classList.contains('am-on')));
  await openSheet(VBLOCK(2, 0));
  await sheetButton('More…', '.am-chunk'); await sheetButton('Join it to the next', '.am-more');
  await waitFor(() => document.querySelector('.am-divide [data-k=en]'), null, 8000, 'the join');
  await shot('video-12-join--phone', 'join: the joined fields');
  await p.evaluate(() => { window.ParsehAppMedia.state.divided = null; });
  await sheetButton('Join them', '.am-divide');
  await waitFor(() => window.ParsehAppMedia.state.divided, null, 10000, 'joined', () => lastSheetTap);
  expect('video: joined again, written', (await ann()).segments[2].chunks.length === n0);
  // the book: the page reloads itself at the same chunk, back in the edit mode (decision 9)
  await openPage(BURL); await enter();
  const n = await bookChunk();
  const len0 = await p.evaluate(() => SRC.length);
  await openSheet(BBLOCK(n));
  await sheetButton('More…', '.am-chunk'); await sheetButton('✂ Cut in two', '.am-more');
  await waitFor(() => document.querySelector('.am-divide .am-cut[aria-pressed=true]'), null, 8000, 'the cut');
  await sheetButton('Cut it here', '.am-divide');
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack, null, 20000, 'the reader back', () => lastSheetTap);
  // the reader reloaded scrolls itself to the chunk it was at: read once the chunk stands there
  await still(() => p.evaluate(n => { const e = document.querySelector('main [data-c="' + n + '"]'); return e ? Math.round(e.getBoundingClientRect().top) : null; }, n),
              'the chunk put back in view after the reload', {quiet: 400, ms: 15000});
  await calm('the reader back');
  const back = await p.evaluate(n => { const e = document.querySelector('main [data-c="' + n + '"]'), r = e && e.getBoundingClientRect();
    return {len: SRC.length, on: document.documentElement.classList.contains('am-on'), said: ParsehAppMedia.state.cameBack.said, inView: !!r && r.top >= 0 && r.bottom <= innerHeight}; }, n);
  expect('book: cut in two, the reader reloaded itself (decision 9)', back.len === len0 + 1, JSON.stringify(back));
  expect('book: back in the edit mode, at the same chunk, saying what was done (decision 9)', back.on && back.said === 'Cut in two' && back.inView, JSON.stringify(back));
  await shot('book-12-after-cut--phone', 'after a cut: the reader reloaded itself, back in the edit mode');
  await openSheet(BBLOCK(n));
  await sheetButton('More…', '.am-chunk'); await sheetButton('Join it to the next', '.am-more');
  await waitFor(() => document.querySelector('.am-divide [data-k=en]'), null, 8000, 'the join');
  await sheetButton('Join them', '.am-divide');
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack && ParsehAppMedia.state.cameBack.said === 'Joined', null, 20000, 'the reader back', () => lastSheetTap);
  expect('book: joined again', await p.evaluate(() => SRC.length) === len0);
}

/* ======================= 5. a stretch glossed by an LLM ======================= */
function dataOf(prompt) { const a = prompt.lastIndexOf('```json') + 7; return JSON.parse(prompt.slice(a, prompt.lastIndexOf('```'))); }
async function llm() {
  console.log('\na stretch: the prompt copied, the answer pasted and filled');
  for (const kind of ['video', 'book']) {
    await turned('phone'); await dropDrafts();
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    await sheetButton('⋯', '.dk-band'); await sheetButton('Gloss a stretch', '.am-bandmore');
    await waitFor(() => document.querySelector('.dk-pickbar'), null, 5000, 'the stretch bar');
    await markBlock(kind === 'video' ? '#segs .seg[data-i="1"] .w' : 'main .sub[data-s="0"] [data-c]');
    await markBlock(kind === 'video' ? '#segs .seg[data-i="2"] .w' : 'main .sub[data-s="1"] [data-c]');
    await sheetButton('Next', '.dk-pickbar');
    await waitFor(() => document.querySelector('.am-llmsheet.dk-in'), null, 5000, 'the LLM sheet');
    await sheetButton('Gloss again', '.am-llmsheet');
    await sheetButton('Copy the prompt', '.am-llmsheet');
    const j = await waitFor(() => window.ParsehAppMedia.state.prompt, null, 15000, 'the prompt');
    expect(kind + ': the prompt made by the server', j.ok && j.fill > 0 && /Parseh prompt/.test(j.prompt || ''), JSON.stringify(j).slice(0, 300));
    const clip = await p.evaluate(() => navigator.clipboard.readText()).catch(() => '');
    expect(kind + ': the prompt copied', clip === j.prompt, clip.slice(0, 80));
    const doc = dataOf(j.prompt), key = kind === 'video' ? 'captions' : 'sentences';
    let k = 0;
    for (const u of doc[key] || []) for (const c of u.chunks || []) if (c.todo) { c.en = 'LLM FILLED ' + (k++); c.tr = c.tr || 'llm-tr'; }
    const answer = '```json\n' + JSON.stringify(doc, null, 1) + '\n```';
    await p.evaluate(a => { const t = window.ParsehAppMedia.llm.answer; t.value = a; t.dispatchEvent(new Event('input', {bubbles: true})); }, answer);
    await shot(`${kind}-13-llm-answer--phone`, 'the answer pasted');
    await sheetButton('Fill from the answer', '.am-llmsheet');
    await waitFor(() => document.querySelector('.dk-dialog.dk-in') || ParsehAppMedia.state.applied, null, 15000, 'the answer read');
    const first = await p.evaluate(() => ParsehAppMedia.state.applied);
    if (first && !first.confirm_needed && !first.wrote) console.log('   the answer: ' + JSON.stringify(first).slice(0, 600));
    if (await p.evaluate(() => !!document.querySelector('.dk-dialog.dk-in'))) await sheetButton('Replace them', '.dk-dialog');
    if (kind === 'video') {
      await waitFor(() => ParsehAppMedia.state.applied && ParsehAppMedia.state.applied.written_n, null, 15000, 'filled');
      const a = await ann();
      expect('video: the answer filled into annotations.json', JSON.stringify(a.segments.slice(1, 3)).includes('LLM FILLED 0'));
      expect('video: the page holds what was written (the captions drawn again, no reload)', await p.evaluate(() => JSON.stringify(ParsehPlayer.edit.segs().slice(1, 3)).includes('LLM FILLED 0') && !ParsehAppMedia.state.cameBack));
    } else {
      await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack, null, 20000, 'the reader back', () => lastSheetTap);
      expect('book: the answer filled into the .tex, the reader reloaded in the edit mode (decision 9)', (await texOf()).includes('LLM FILLED 0') && await p.evaluate(() => document.documentElement.classList.contains('am-on')));
    }
  }
}

/* ======================= 6. the information, a chapter's name ======================= */
async function info() {
  console.log('\nthe information and the level; the book’s details');
  await turned('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Information and level', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the information');
  await measure('phone video information');
  await shot('video-14-info--phone', 'the information and the level');
  await p.selectOption('.am-info select[data-k=level]', 'advanced');
  await sheetButton('Save', '.am-info');
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack, null, 20000, 'the player back');
  const meta = JSON.parse(await Deno.readTextFile(VD + '/video.json'));
  expect('video: the level saved into video.json, back in the edit mode', meta.level === 'advanced' && await p.evaluate(() => document.documentElement.classList.contains('am-on')), meta.level);
  await openPage(BURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('The book’s details', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the details');
  await typeIn('year', '1999');
  await sheetButton('Save', '.am-info');
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack, null, 20000, 'the reader back', () => lastSheetTap);
  expect('book: the year saved, the reader rebuilt and reloaded (decision 9)', await p.evaluate(() => META.editable.year === '1999') && await treeHas(BD, '1999'));
}
async function chapter() {
  console.log('\na chapter’s name');
  await turned('phone'); await dropDrafts();
  await openPage(BURL);
  expect('the contents’ ✎ hidden outside the edit mode', !(await p.evaluate(() => { const t = document.querySelector('#toc'); t.click(); const e = document.querySelector('#tocwrap .tocedit[data-kind=chapter]'); const v = e && e.getClientRects().length > 0; t.click(); return v; })));
  await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Name the chapters', '.am-bandmore');
  await waitFor(() => { const w = document.querySelector('#tocwrap'); return w && !w.hidden && document.querySelector('#tocwrap .tocedit[data-kind=chapter]').getClientRects().length; }, null, 8000, 'the contents');
  await calm('the contents');
  await measure('phone the contents in the edit mode');
  expect('no section ✎ on the device', !(await visible('#tocwrap .tocedit[data-kind=section]')) && !(await visible('#tocsecs')));
  await shot('book-15-chapters--phone', 'the contents: a chapter’s ✎, 48 px');
  await tap('#tocwrap .tocedit[data-kind=chapter]');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in input'), null, 5000, 'the name');
  await p.evaluate(() => document.querySelector('.dk-dialog.dk-in input').select());
  await p.keyboard.insertText('فصل آزمایشی');
  await shot('book-16-chapter-name--phone', 'a chapter’s name');
  await sheetButton('Save', '.dk-dialog');
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack, null, 20000, 'the reader back', () => lastSheetTap);
  expect('book: the chapter named, in the contents after the reload', await p.evaluate(() => [...document.querySelectorAll('#tocwrap .tocchn')].some(e => e.textContent.includes('فصل آزمایشی'))));
  expect('book: the chapter’s name in its .tex', (await texOf()).includes('فصل آزمایشی'));
}

/* ======================= 7. a note in a seam (decision 6), ✱ (decision 7) ======================= */
async function note() {
  console.log('\na note in a seam; ✱ the notes');
  await turned('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await p.evaluate(() => { const g = [...document.querySelectorAll('.gap .plus')][2]; g.id = 'e3-plus'; g.scrollIntoView({block: 'center'}); });
  await tap('#e3-plus');
  await waitFor(() => /\/notes\/doc\/[^/]+\/edit$/.test(location.pathname) && window.__appEdit, null, 20000, 'the note editor');
  await settle(p, 1500);
  // the editor's text as it starts: its draft read from the server and put in (markdown/app/static/appedit.js draft.ready)
  await p.evaluate(() => window.__appEdit.draft.ready.then(() => true));
  await calm('the note editor');
  await p.evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await p.keyboard.insertText('\nA note in a seam, on the device.');
  await p.evaluate(() => document.activeElement.blur());
  await tap('#ae-save');
  // saved: the editor's own record of what the server took (appedit.js savedText, set when the save answers)
  await waitFor(() => window.__appEdit.saved().includes('A note in a seam, on the device.'), null, 15000, 'the note saved');
  const noteUrl = new URL(p.url()).pathname.replace(/\/edit$/, ''), id = noteUrl.split('/').pop();
  const saved = (await get(noteUrl.replace(/\/doc\/[^/]+$/, '') + '/api/docs/' + id)).json || {};
  expect('video: a note made from a seam in the edit mode, saved', /A note in a seam, on the device\./.test(saved.markdown || ''), JSON.stringify(saved).slice(0, 200));
  await tap('#ae-back');
  const player = await waitFor(() => /\/youtube\/v\/[^/]+\/$/.test(location.pathname) && window.ParsehAppMedia && ParsehAppMedia.ready, null, 20000, 'the player again');
  expect('← returns to the player', player === true);
  // ✱ (the page opened again through the launcher, which turns touch on for a new document)
  await openPage(VURL);
  await enter();
  const n = await p.evaluate(() => document.querySelector('#am-notes').textContent);
  expect('✱ in the band says the count (decision 7)', /✱ 2/.test(n), n);
  await tap('#am-notes');
  const w = await p.evaluate(() => ({lit: document.querySelectorAll('.am-hasnote').length, walk: document.querySelector('.am-walk').textContent, pen: !document.querySelector('.dk-pencil').hidden}));
  expect('✱ on: the phrases with a note lit, the walk at 1 of 2, the first marked', w.lit === 2 && /1 of 2/.test(w.walk) && w.pen, JSON.stringify(w));
  await measure('phone ✱ the notes');
  await shot('video-17-notes--phone', '✱: the phrases with a note, walked');
  await tap('.am-walk button:last-child');
  expect('› walks to the next', /2 of 2/.test(await p.evaluate(() => document.querySelector('.am-walk').textContent)));
}

/* ======================= 8. deleting a video (decision 8) ======================= */
async function del() {
  console.log('\ndeleting a video, and putting it back');
  await turned('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Delete this video', '.am-bandmore');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in'), null, 5000, 'the question');
  await shot('video-18-delete--phone', 'delete this video: to the bin, Put back for 30 days');
  await sheetButton('Delete', '.dk-dialog');
  await waitFor(() => location.pathname === '/m/videos/', null, 15000, 'the videos’ shelf');
  let gone = true; try { await Deno.stat(VD); gone = false; } catch (_) {}
  const bin = (await get('/youtube/api/trash')).json || {};
  expect('deleted from the edit mode’s ⋯: off the shelf, in the bin', gone && (bin.videos || []).some(v => v.id === V), JSON.stringify(bin).slice(0, 300));
  await dev.open('/m/settings/holds/'); await settle(p, 1500);
  await waitFor(() => document.querySelector('[data-vputback]'), null, 15000, 'Put back');
  await measure('phone Settings, the bin');
  await shot('settings-19-videos-bin--phone', 'Settings: recently deleted videos, Put back');
  await tap('[data-vputback]', {scroll: true});
  await waitFor(() => !document.querySelector('[data-vputback]'), null, 10000, 'put back').catch(async e => {
    console.log('   Settings said: ' + await p.evaluate(() => [...document.querySelectorAll('.as-said')].map(x => x.textContent).join(' | ')));
    console.log('   ' + JSON.stringify((await get('/youtube/api/trash')).json).slice(0, 400)); throw e; });
  let back = false; try { await Deno.stat(VD + '/annotations.json'); back = true; } catch (_) {}
  expect('put back from Settings: on the shelf again', back);
  // from the channel's page: a hold enters the select mode, Delete
  await dev.open('/m/videos/'); await settle(p, 1200);
  const ch = await p.evaluate(() => { const a = [...document.querySelectorAll('a[href^="/m/videos/"]')].find(x => /Fixture/.test(x.textContent)); return a && a.getAttribute('href'); });
  await dev.open(ch); await settle(p, 1200);
  await waitFor(() => window.AppHolds && AppHolds.select, null, 15000, 'the select mode');
  await hold(`.m-book[data-video="${V}"]`);
  await waitFor(() => !document.querySelector('.dk-actionbar').hidden, null, 5000, 'the select mode');
  expect('a hold on a card: the select mode, the card ticked', await p.evaluate(() => AppHolds.select.selected().length === 1));
  // review lane F1 (D1): the one select bar of every shelf -- Done first, Delete…, never filled red
  expect('the channel\'s select bar is the shelves\' one: Done first, Delete…, not filled', await p.evaluate(() => {
    const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden); const d = b.querySelector('#ah-sel-delete');
    return b.firstElementChild.getAttribute('data-dk') === 'seldone' && d && d.textContent === 'Delete…' && !d.classList.contains('dk-primary') && !d.disabled; }));
  await measure('phone the channel, select mode');
  await shot('shelf-20-select--phone', 'a channel’s videos: a hold, the select mode, Delete');
  await sheetButton('Delete', '.dk-actionbar');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in'), null, 5000, 'the question');
  await sheetButton('Delete', '.dk-dialog');
  await waitFor((v) => !document.querySelector('.m-book[data-video="' + v + '"]'), V, 10000, 'the card gone');
  gone = true; try { await Deno.stat(VD); gone = false; } catch (_) {}
  expect('deleted from the shelf: off it, in the bin', gone);
  await dev.open('/m/settings/holds/'); await settle(p, 1500);
  await waitFor(() => document.querySelector('[data-vputback]'), null, 15000, 'Put back');
  await tap('[data-vputback]', {scroll: true});
  await waitFor(() => !document.querySelector('[data-vputback]'), null, 10000, 'put back');
  back = false; try { await Deno.stat(VD + '/annotations.json'); back = true; } catch (_) {}
  expect('put back again', back);
}

/* ======================= 9. the draft, the back order ======================= */
async function draft() {
  console.log('\nthe draft across a reload, a server restart, the background');
  for (const form of FORMS) {
    await turned(form); await dropDrafts();
    for (const kind of ['video', 'book']) {
      await openPage(kind === 'video' ? VURL : BURL); await enter();
      const sel = kind === 'video' ? VBLOCK(1, 0) : BBLOCK(await bookChunk());
      await openSheet(sel);
      await typeIn('en', 'kept as typed ' + form);
      await p.evaluate(() => document.activeElement.blur());
      await draftHas(chunkKey(), 'kept as typed ' + form);
      await p.reload(); await settle(p, 1200);
      await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.state.restored && document.querySelector('.am-chunk.dk-in'), null, 20000, 'the draft back').catch(() => {});   // a timeout here is the check's red: the check below says it
      const v = await p.evaluate(() => ({on: document.documentElement.classList.contains('am-on'), en: (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value}));
      expect(`${form} ${kind}: a reload comes back in the edit mode with the sheet open, as typed`, v.on && v.en === 'kept as typed ' + form, JSON.stringify(v));
      if (form === 'phone') {
        await dev.restartServer();
        await p.reload(); await settle(p, 1500);
        await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.state.restored && document.querySelector('.am-chunk.dk-in'), null, 25000, 'the draft back').catch(() => {});   // a timeout here is the check's red: the check below says it
        expect(`${kind}: kept across a server restart`, await p.evaluate(() => (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value) === 'kept as typed phone');
        await p.evaluate(() => { const f = document.querySelector('.am-chunk.dk-in [data-k=en]'); f.scrollIntoView({block: 'center'}); f.focus(); f.setSelectionRange(f.value.length, f.value.length); });
        await p.keyboard.insertText(' more');
        // hidden: the draft written at once (its PUT answered); back: the server's copy read again (its GET answered)
        const key = chunkKey(), isDraft = (r, m) => r.request().method() === m && decodeURIComponent(r.url()).endsWith('/__drafts/' + key);
        const put = p.waitForResponse(r => isDraft(r, 'PUT'), {timeout: 15000});
        await dev.background(); await put;
        const got = p.waitForResponse(r => isDraft(r, 'GET'), {timeout: 15000});
        await dev.resume(); await got; await frames();
        expect(`${kind}: the background and back: the sheet as typed`, await p.evaluate(() => (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value) === 'kept as typed phone more');
        const held = (await get('/__drafts/' + encodeURIComponent('chunk:' + new URL(p.url()).pathname))).json || {};
        expect(`${kind}: the draft on the server at once on hidden`, JSON.stringify(held).includes('kept as typed phone more'), JSON.stringify(held).slice(0, 200));
        if (kind === 'video') await shot('video-21-draft-back--phone', '“Your changes not yet saved are back”');
        // back keeps it; × throws it away
        await p.evaluate(() => document.activeElement.blur());
        await back();
        expect(`${kind}: back closes the sheet, the mode stays on (back order)`, await p.evaluate(() => !document.querySelector('.am-chunk.dk-in') && document.documentElement.classList.contains('am-on')));
        expect(`${kind}: …its draft kept`, JSON.stringify((await get('/__drafts/' + encodeURIComponent('chunk:' + new URL(p.url()).pathname))).json || {}).includes('more'));
        // one draft per page: another chunk asks first
        await markBlock(kind === 'video' ? VBLOCK(2, 0) : BBLOCK((await bookChunk()) + 1));
        await waitFor(() => { const e = document.querySelector('.dk-pencil'); return e && !e.hidden; }, null, 5000, 'the ✎');
        await tap('.dk-pencil');
        // the ✎ acts 80 ms after its pointerup (lib/devkit.js): the question, or the other chunk's sheet
        await waitFor(() => document.querySelector('.dk-dialog.dk-in') || document.querySelector('.am-chunk.dk-in'), null, 8000, 'the question or the sheet');
        await calm('after the ✎');
        const asked = await p.evaluate(() => !!document.querySelector('.dk-dialog.dk-in') && !document.querySelector('.am-chunk.dk-in'));
        expect(`${kind}: another chunk while one is unsaved asks first (Save them / Throw them away)`, asked);
        if (asked) {
          await sheetButton('Throw them away', '.dk-dialog');
          await waitFor(() => document.querySelector('.am-chunk.dk-in'), null, 8000, 'the other chunk’s sheet');
          await calm('the other chunk’s sheet');
        }
        expect(`${kind}: …thrown away, the other chunk’s sheet opens`, await p.evaluate(() => !!document.querySelector('.am-chunk.dk-in')));
        await back();
        await back();
        expect(`${kind}: back again leaves the edit mode`, !(await p.evaluate(() => document.documentElement.classList.contains('am-on'))));
      } else {
        await tap('.am-chunk.dk-in .dk-x');
        await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 8000, 'the sheet closed');
        // review mend LT2: the focus goes back to the chunk, not to <body> (TalkBack keeps its place)
        const fx = await p.evaluate(() => { const a = document.activeElement; return {tag: a ? a.tagName : '', body: a === document.body, inText: !!(a && a.closest && a.closest('main, #segs'))}; });
        expect(`${form} ${kind}: LT2 × gives the focus back to the chunk, not to <body>`, !fx.body && fx.inText, JSON.stringify(fx));
        expect(`${form} ${kind}: × throws the draft away`, ((await get('/__drafts/' + encodeURIComponent('chunk:' + new URL(p.url()).pathname))).status) !== 200 ||
              !JSON.stringify((await get('/__drafts/' + encodeURIComponent('chunk:' + new URL(p.url()).pathname))).json || {}).includes('kept as typed'));
      }
    }
  }
  await turned('phone');
}


/* ======================= fix D: Look it up (3E's More) ======================= */
async function look() {
  console.log('\nLook it up… in More');
  for (const kind of ['video', 'book']) {
    await turned('phone'); await dropDrafts();
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    await openSheet(kind === 'video' ? VBLOCK(1, 1) : BBLOCK(await bookChunk()));
    const en0 = await p.evaluate(() => document.querySelector('.am-chunk [data-k=en]').value);
    await sheetButton('More…', '.am-chunk'); await sheetButton('Look it up', '.am-more');
    const j = await waitFor(() => window.ParsehAppMedia.state.lookup && document.querySelector('.am-lookup.dk-in') && ParsehAppMedia.state.lookup, null, 20000, 'the lookup');
    expect(kind + ': Look it up asks the computer’s lookup door and answers in a sheet', j && j.ok !== false, JSON.stringify(j).slice(0, 300));
    const rows = await p.evaluate(() => ({dict: document.querySelectorAll('.am-lookup .am-ldict .am-lrow').length, pairs: document.querySelectorAll('.am-lookup .am-lpairs .am-lrow').length,
      said: document.querySelector('.am-lookup').textContent.slice(0, 200)}));
    expect(kind + ': the dictionary and the sentences, each said (rows or "nothing")', (rows.dict > 0 || /dictionary has nothing/.test(rows.said)) && (rows.pairs > 0 || /Nothing in the corpus/.test(rows.said)), JSON.stringify(rows));
    await measure(kind + ' Look it up');
    await shot(`${kind}-22-look--phone`, 'More → Look it up: the dictionary, the sentences');
    const put = await p.evaluate(() => { const b = [...document.querySelectorAll('.am-lookup.dk-in button')].find(x => /meaning →$/.test(x.textContent.trim())); if (!b) return null; b.id = 'e3-put'; return b.textContent.trim(); });
    if (put) {
      await tap('#e3-put', {scroll: true});
      await back();
      const en1 = await p.evaluate(() => { const f = document.querySelector('.am-chunk.dk-in [data-k=en]'); return f ? f.value : null; });
      expect(kind + ': “' + put + '” puts it into the chunk’s sheet, back returns to it (nothing written yet)', en1 !== null && en1 !== en0 && en1.startsWith(en0), JSON.stringify({en0, en1}));
    } else {
      expect(kind + ': (no sense or sentence on this device: the sheet says so)', /nothing|Nothing/.test(rows.said), rows.said);
      await back();
      // the seeded device has no dictionary for this language: the door's answer is stood in for (a route, the
      // answer's own shape) to drive the buttons that put a sense, a sentence's meaning and an entry into the sheet
      const door = kind === 'video' ? /\/youtube\/api\/lookup$/ : /__lookup$/;
      const fake = async route => route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify({ok: true,
        words: [{word: 'x', hits: [{headword: 'سلام', translit: 'salām', senses: ['A SENSE FROM THE DICTIONARY']}]}],
        pairs: [{src: 'سلام دوست من', dst: 'A SENTENCE’S MEANING'}]})});
      await p.context().route(u => door.test(u.pathname), fake);
      await sheetButton('More…', '.am-chunk'); await sheetButton('Look it up', '.am-more');
      await waitFor(() => document.querySelectorAll('.am-lookup.dk-in .am-lrow').length >= 2, null, 10000, 'the stand-in rows');
      await sheetButton('meaning →', '.am-lookup'); await sheetButton('→ vocabulary', '.am-lookup'); await sheetButton('romanisation →', '.am-lookup');
      await measure(kind + ' Look it up with rows');
      await back();
      await p.context().unroute(u => door.test(u.pathname), fake);
      const f = await p.evaluate(() => { const g = k => (document.querySelector('.am-chunk.dk-in [data-k=' + k + ']') || {}).value || ''; return {en: g('en'), voc: g('voc'), tr: g('tr')}; });
      expect(kind + ': meaning →, → vocabulary, romanisation → put into the chunk’s sheet (a stand-in answer), nothing written yet',
            f.en.endsWith('A SENSE FROM THE DICTIONARY') && /\\dw\{سلام\}\{salām\} A SENSE/.test(f.voc) && f.tr.endsWith('salām') && !(await ann()).segments.some(sg => JSON.stringify(sg).includes('A SENSE FROM')), JSON.stringify(f));
    }
    while (await p.evaluate(() => document.querySelectorAll('.dk-sheet.dk-in').length)) { await tap('.dk-sheet.dk-in .dk-x').catch(() => back()); }   // a sheet with no × in sight: back closes it
    await dropDrafts();
  }
}

/* ======================= fix D: the Japanese word line, the kanbun switch ======================= */
const JV = 'aB3dE5fG7hI', JD = dev.tree + '/root/youtube/videos/japanese/' + JV, JURL = '/youtube/v/' + JV + '/';
async function japanese() {
  try { await Deno.stat(JD + '/annotations.json'); return; } catch (_) {}
  const JF = ROOT + '/tests/fixtures/videos/japanese/' + JV;
  await Deno.mkdir(JD, {recursive: true});
  for (const f of ['transcript.txt', 'video.json', 'annotations.json']) await Deno.copyFile(JF + '/' + f, JD + '/' + f);
  const meta = JSON.parse(await Deno.readTextFile(JD + '/video.json')); meta.url = '';
  await Deno.writeTextFile(JD + '/video.json', JSON.stringify(meta, null, 1));
  await Deno.copyFile(dev.tree + '/root/youtube/videos/english/street-market-a1b2c3/media.mp4', JD + '/media.mp4');
}
const jann = async () => JSON.parse(await Deno.readTextFile(JD + '/annotations.json'));
async function wordline() {
  console.log('\nthe Japanese word line in the chunk’s sheet');
  await japanese(); await turned('phone'); await dropDrafts();
  await openPage(JURL); await enter();
  await openSheet(VBLOCK(2, 0));
  const strip = await p.evaluate(() => { const w = document.querySelector('.am-chunk.dk-in .wordstrip'); return w ? {chips: w.querySelectorAll('.ws-chips > *').length} : null; });
  expect('Japanese: the word line’s strip is drawn in the sheet (Parseh.wordstrip)', !!strip, JSON.stringify(strip));
  await measure('phone Japanese the strip');
  await shot('video-23-wordline--phone', 'Japanese: the word line in the phrase’s sheet');
  await p.evaluate(() => { const b = document.querySelector('.am-chunk.dk-in .ws-astext'); b.id = 'e3-astext'; });
  await tap('#e3-astext', {scroll: true});
  await p.evaluate(() => { const t = document.querySelector('.am-chunk.dk-in .ws-text'); t.id = 'e3-wstext'; });
  await tap('#e3-wstext', {scroll: true});
  await p.evaluate(() => document.querySelector('#e3-wstext').select());
  await p.keyboard.insertText('今日(きょう) は');
  await frames();
  await p.evaluate(() => document.activeElement.blur());
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => !document.querySelector('.am-chunk.dk-in') || document.querySelector('.am-chunk .am-said.bad'), null, 10000, 'saved');
  const c = (await jann()).segments[2].chunks[0];
  const said = await p.evaluate(() => { const e = document.querySelector('.am-chunk .am-said'); return e ? e.textContent : ''; });
  expect('Japanese: the word line saved with the phrase, as the computer saves it', c.words === '今日(きょう) は', JSON.stringify(c) + ' ' + said);
}
async function kanbun() {
  console.log('\nthe kanbun switch');
  await japanese(); await turned('phone'); await dropDrafts();
  await openPage(JURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Information and level', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the information');
  expect('Japanese: the information sheet has the kanbun switch, off', await p.evaluate(() => { const b = document.querySelector('.am-info.dk-in .am-reorders'); return b && b.getAttribute('aria-pressed') === 'false'; }));
  await measure('phone Japanese information');
  await sheetButton('Read out of its written order', '.am-info');
  await sheetButton('Save', '.am-info');
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.cameBack, null, 20000, 'the player back');
  const meta = JSON.parse(await Deno.readTextFile(JD + '/video.json'));
  expect('Japanese: “reorders” saved into video.json, back in the edit mode', meta.reorders === true && await p.evaluate(() => document.documentElement.classList.contains('am-on')), JSON.stringify(meta.reorders));
  await p.evaluate(() => ParsehAppMedia.info());
  expect('…and the switch says so when opened again', await waitFor(() => { const b = document.querySelector('.am-info.dk-in .am-reorders'); return b && b.getAttribute('aria-pressed') === 'true'; }, null, 5000, 'the switch on').catch(() => false));   // a timeout here is the check's red: the check below says it
  await back();
  await openPage(VURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Information and level', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the information');
  expect('Persian (no words): no kanbun switch', !(await p.$('.am-info.dk-in .am-reorders')));
  await back();
}

/* ======================= fix D: the LLM sheet across a kill ======================= */
async function llmkill() {
  console.log('\nthe LLM sheet after the app was stopped');
  for (const kind of ['video', 'book']) {
    await turned('phone'); await dropDrafts();
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    await sheetButton('⋯', '.dk-band'); await sheetButton('Gloss a stretch', '.am-bandmore');
    await waitFor(() => document.querySelector('.dk-pickbar'), null, 5000, 'the stretch bar');
    await markBlock(kind === 'video' ? '#segs .seg[data-i="1"] .w' : 'main .sub[data-s="0"] [data-c]');
    await markBlock(kind === 'video' ? '#segs .seg[data-i="2"] .w' : 'main .sub[data-s="1"] [data-c]');
    await sheetButton('Next', '.dk-pickbar');
    await waitFor(() => document.querySelector('.am-llmsheet.dk-in'), null, 5000, 'the LLM sheet');
    await sheetButton('Copy the prompt', '.am-llmsheet');
    await waitFor(() => window.ParsehAppMedia.state.prompt, null, 15000, 'the prompt');
    await p.evaluate(() => { const t = ParsehAppMedia.llm.answer; t.id = 'e3-answer'; t.scrollIntoView({block: 'center'}); });
    await tap('#e3-answer');
    await p.keyboard.insertText('HALF AN ANSWER ' + kind);
    await p.evaluate(() => document.activeElement.blur());
    await draftHas('llm:chunk:' + new URL(p.url()).pathname, 'HALF AN ANSWER ' + kind);
    await dev.killBySystem(); await settle(p, 1500);
    await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready, null, 30000, 'the page again');
    const back = await waitFor(() => window.ParsehAppMedia.state.llmBack && document.querySelector('.am-llmsheet.dk-in') && ParsehAppMedia.llm.answer.value, null, 20000, 'the LLM sheet back').catch(() => '');   // a timeout here is the check's red: the check below says it
    const where = await p.evaluate(() => ({on: document.documentElement.classList.contains('am-on'), at: ParsehAppMedia.state.llmBack}));
    expect(kind + ': killed and reopened: in the edit mode, the LLM sheet open on the same stretch, the answer as pasted', back === 'HALF AN ANSWER ' + kind && where.on && where.at && where.at.from === (kind === 'video' ? 1 : 0), JSON.stringify({back, where}));
    if (kind === 'video') await shot('video-24-llm-after-kill--phone', 'the app stopped and opened again: the LLM sheet as it was');
    // × throws the draft away: its DELETE answered
    const llmKey = 'llm:chunk:' + new URL(p.url()).pathname;
    const gone = p.waitForResponse(r => r.request().method() === 'DELETE' && decodeURIComponent(r.url()).endsWith('/__drafts/' + llmKey), {timeout: 15000});
    await tap('.am-llmsheet.dk-in .dk-x'); await gone;
    expect(kind + ': × throws it away', !JSON.stringify((await get('/__drafts/' + encodeURIComponent('llm:chunk:' + new URL(p.url()).pathname))).json || {}).includes('HALF AN ANSWER'));
  }
}

/* ======================= fix D: the ✎ within reach while the video plays ======================= */
async function float() {
  console.log('\nthe ✎ within reach on a phone while the video plays');
  await turned('phone'); await dropDrafts();
  await openPage(VURL);
  await p.evaluate(() => window.scrollTo(0, 0));
  await still(() => p.evaluate(() => [Math.round(scrollY), Math.round(document.querySelector('#am-edit').getBoundingClientRect().top)]), 'the page at its top', {quiet: 300, ms: 10000});
  expect('the top bar in view: no floating ✎', !(await visible('#am-edit-float')));
  await p.evaluate(() => ParsehPlayer.play());
  await waitFor(() => !ParsehPlayer.paused(), null, 15000, 'the video playing');
  // a finger reads on down the transcript, as the page follows the video
  const cdp = await p.context().newCDPSession(p);
  for (let k = 0; k < 3; k++) {
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: 200, y: 700}]});
    for (let i = 1; i <= 10; i++) { await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: 200, y: 700 - 40 * i}]}); await sleep(16); }
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); await sleep(250);   // between the three strokes of one reading finger
  }
  await cdp.detach();
  // the bar gone with the page: the floating ✎ comes, at rest (its own slide in ended)
  await waitFor(() => { const f = document.querySelector('#am-edit-float'); return !!f && !f.hidden && !!f.getClientRects().length &&
    !f.getAnimations({subtree: true}).some(a => a.playState === 'running'); }, null, 10000, 'the floating ✎');
  const st = await p.evaluate(() => { const r = document.querySelector('#am-edit').getBoundingClientRect(); const f = document.querySelector('#am-edit-float');
    const fr = f && f.getBoundingClientRect(); const top = fr && document.elementFromPoint(fr.x + fr.width / 2, fr.y + fr.height / 2);
    return {barGone: r.bottom <= 0 || r.top >= innerHeight, float: !!f && !f.hidden && !!f.getClientRects().length, w: fr && Math.round(fr.width), h: fr && Math.round(fr.height),
            onTop: !!top && (top === f || f.contains(top)), playing: !ParsehPlayer.paused(), ih: innerHeight, bottom: fr && Math.round(fr.bottom)}; });
  expect('the top bar scrolled away while the video plays: a ✎ floats within reach, 48 px, on top, on the screen',
        st.barGone && st.float && st.w >= 48 && st.h >= 48 && st.onTop && st.bottom <= st.ih, JSON.stringify(st));
  await shot('video-25-float--phone', 'the top bar scrolled away: the ✎ within reach');
  // and it covers none of the dock's buttons -- 1×, ⏯, 10 ↻ (lane G: on a tablet it sat over 1× and 10 ↻)
  const over = await p.evaluate(() => { const f = document.querySelector('#am-edit-float').getBoundingClientRect();
    return [...document.querySelectorAll('.nc-dock button')].filter(b => b.getClientRects().length).filter(b => {
      const r = b.getBoundingClientRect(); return r.left < f.right && f.left < r.right && r.top < f.bottom && f.top < r.bottom; })
      .map(b => b.textContent.trim()); });
  expect('the floating ✎ covers no button of the dock', over.length === 0, JSON.stringify(over));
  await tap('#am-edit-float', {scroll: false});
  await waitFor(() => document.documentElement.classList.contains('am-on') && document.querySelector('.dk-band'), null, 8000, 'the edit mode');
  expect('a tap on it turns the edit mode on (the video paused), and it goes', await p.evaluate(() => ParsehPlayer.paused() && !(document.querySelector('#am-edit-float').getClientRects().length)));
  await back();
  for (const form of ['tablet-sideways']) {
    await turned(form); await openPage(VURL);
    expect(form + ': the top bar in view, no floating ✎', !(await visible('#am-edit-float')));
  }
  await turned('phone');
}

/* ======================= fix D: changed on <partner> (the video, the book) ======================= */
async function changed() {
  console.log('\n“changed on <partner>”: the video and the book');
  await turned('phone'); await dropDrafts();
  const Pt = dev.run + '/partner';
  const paired = await dev.pair();
  expect('paired with a real partner', paired.status === 200, JSON.stringify(paired.body).slice(0, 200));
  const st = (await dev.devicePost('/settings/api/devices/state')).body;
  const pid = st.partners[0].id, pname = st.partners[0].name;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 'a sync sent after ' + t0 + ' and the partner idle again', {ms: 240000, every: 700});
  }
  const s1 = await syncNow();
  expect('synced: the partner has the video and the book', !!s1 && !!(await Deno.stat(Pt + '/root/youtube/videos/persian/' + V + '/annotations.json').catch(() => null)), JSON.stringify(s1).slice(0, 200));
  const PB = Pt + '/root' + BURL.replace(/\/reader\/$/, '');
  for (const kind of ['video', 'book']) {
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    const sel = kind === 'video' ? VBLOCK(1, 0) : BBLOCK(await bookChunk());
    await openSheet(sel);
    await typeIn('en', 'MY DRAFT, NOT SAVED ' + kind);
    await p.evaluate(() => document.activeElement.blur());
    await draftHas(chunkKey(), 'MY DRAFT, NOT SAVED ' + kind);
    await back();      // the sheet closed, its draft kept
    await back();      // Done: the lease let go (a sync held off by it writes at the next one, below)
    expect(kind + ': the draft kept, the mode off', !(await p.evaluate(() => document.documentElement.classList.contains('am-on'))) &&
          JSON.stringify((await get('/__drafts/' + encodeURIComponent('chunk:' + new URL(p.url()).pathname))).json || {}).includes('MY DRAFT'));
    // the partner changes it on its disk
    const mark = 'CHANGED ON THE PARTNER ' + kind;
    if (kind === 'video') {
      const f = Pt + '/root/youtube/videos/persian/' + V + '/annotations.json';
      const a = JSON.parse(await Deno.readTextFile(f)); a.segments[2].chunks[0].en = mark;
      await Deno.writeTextFile(f, JSON.stringify(a, null, 1));
    } else {
      const f = PB + '/book.json';
      const m = JSON.parse(await Deno.readTextFile(f)); m.blurb = mark;
      await Deno.writeTextFile(f, JSON.stringify(m, null, 1));
    }
    // synced until the partner's change is here: the partner logs a change on its disk on its own time (lib/synclog.py,
    // DEBOUNCE after the last touch), so a sync may come before it has
    const reachedNow = async () => kind === 'video' ? (await ann()).segments[2].chunks[0].en === mark : (await Deno.readTextFile(BD + '/book.json')).includes(mark);
    await until(async () => { await syncNow(); return await reachedNow(); }, 'the partner’s change on the device', {ms: 120000, every: 500});
    const reached = await reachedNow();
    expect(kind + ': the partner’s change reached the device', reached);
    await dev.background(); await dev.resume();
    const said = await waitFor(() => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 25000, 'the notice').catch(() => '');   // a timeout here is the check's red: the check below says it
    expect(kind + ': the page says “This ' + kind + ' was changed on ' + pname + '”, the changes kept', said.includes('This ' + kind + ' was changed on ' + pname) && /kept/.test(said), said);
    const t = await p.evaluate(() => [...document.querySelectorAll('[data-sync-changed] button')].map(b => { const r = b.getBoundingClientRect(); return Math.round(Math.min(r.width, r.height)); }));
    expect(kind + ': its buttons 48 px', t.length >= 2 && t.every(x => x >= 48), JSON.stringify(t));
    await shot(`${kind}-26-changed--phone`, 'changed on the partner: Reload, Look at theirs');
    await p.evaluate(() => { window.__e3BeforeReload = true; });
    await tap('[data-sync-changed] [data-sc=primary]', {scroll: false});
    // Reload: a new page (the mark gone), its draft back in its sheet
    await waitFor(() => !window.__e3BeforeReload && window.ParsehAppMedia && ParsehAppMedia.ready && ParsehAppMedia.state.restored && document.querySelector('.am-chunk.dk-in'), null, 25000, 'the page again, the draft back');
    await calm('the page reloaded');
    const v = await p.evaluate(m => ({en: (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value, theirs: window.ParsehPlayer ? JSON.stringify(ParsehPlayer.edit.segs()).includes(m) : null,
      notice: !!document.querySelector('[data-sync-changed]')}), mark);
    expect(kind + ': Reload: the draft back in its sheet, as typed', v.en === 'MY DRAFT, NOT SAVED ' + kind, JSON.stringify(v));
    if (kind === 'video') expect('video: …the partner’s change on the page', v.theirs === true, JSON.stringify(v));
    expect(kind + ': …and the notice not said again', !v.notice, JSON.stringify(v));
    await tap('.am-chunk.dk-in .dk-x');
    if (await p.evaluate(() => document.documentElement.classList.contains('am-on'))) { await back(); }
  }
}

/* ======================= 10. the suite's own check: broken code must fail ======================= */
/* ======================= REVIEW LANE E (a0.7.1 review C1, C2, C3; the owner's decisions 4 and 5 of the review) */
// C3: one band on the reader and the player -- the title, ✱ (a video, only when a phrase has a note), ⋯, Done ✓ last
async function band() {
  console.log('\nreview C3: one band, Done ✓ at the end');
  const read = () => p.evaluate(() => { const b = document.querySelector('.dk-band'), r = b.getBoundingClientRect();
    const bs = [...b.querySelectorAll('button')].filter(x => x.getClientRects().length);
    const d = b.querySelector('.dk-band-done').getBoundingClientRect();
    return {labels: bs.map(x => x.textContent.trim()), doneRight: Math.round(r.right - d.right), dir: getComputedStyle(b).direction,
            titleLeft: Math.round(b.querySelector('.dk-band-title').getBoundingClientRect().left - r.left), pageDir: getComputedStyle(document.body).direction}; });
  const got = {};
  for (const form of ['phone', 'tablet-sideways']) {
    await turned(form); await dropDrafts();
    for (const kind of ['video', 'book']) {
      await openPage(kind === 'video' ? VURL : BURL); await enter();
      const b = got[kind + form] = await read();
      expect(`${form} ${kind}: Done ✓ is the band's last button, at its end; ⋯ just before it`, b.labels[b.labels.length - 1] === 'Done ✓' && b.labels[b.labels.length - 2] === '⋯' && b.doneRight <= 24, JSON.stringify(b));
      expect(`${form} ${kind}: the band in the interface's direction (the title at the start), whatever the page's`, b.dir === 'ltr' && b.titleLeft <= 24, JSON.stringify(b));
      if (kind === 'video') expect(`${form} video: ✱ with the count, the phrases having notes`, b.labels.includes('✱ 2'), JSON.stringify(b.labels));
      else expect(`${form} book: no ✱ (a book has no notes under its chunks)`, !b.labels.some(l => l.startsWith('✱')), JSON.stringify(b.labels));
      await shot(`review-C3-${kind}-band--${form}`, 'one band: Done ✓ at the end, ⋯ before it');
      await back();
    }
  }
  expect('the same words on the reader and the player (a Persian book is right to left)', JSON.stringify(got.bookphone.labels) === JSON.stringify(got.videophone.labels.filter(l => !l.startsWith('✱'))) && got.bookphone.pageDir === 'rtl', JSON.stringify(got));
  // ✱ only when there are notes: a video with none has no ✱, and a note saved in a phrase's sheet brings it
  await turned('phone');
  const keep = await Deno.readTextFile(VD + '/annotations.json');
  const a = JSON.parse(keep); a.segments.forEach(sg => (sg.chunks || []).forEach(c => { delete c.note; }));
  await Deno.writeTextFile(VD + '/annotations.json', JSON.stringify(a, null, 1));
  try {
    await openPage(VURL); await enter();
    const b = await read();
    expect('a video with no notes: no ✱ in the band (no button for nothing)', !b.labels.some(l => l.startsWith('✱')), JSON.stringify(b.labels));
    await openSheet(VBLOCK(1, 1));
    await typeIn('note', 'A NOTE FROM THE DEVICE');
    await sheetButton('Save', '.am-chunk');
    await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 8000, 'saved');
    const b2 = await read();
    expect('a note saved: ✱ 1 comes into the band', b2.labels.includes('✱ 1'), JSON.stringify(b2.labels));
    await back();
  } finally { await Deno.writeTextFile(VD + '/annotations.json', keep); }
}

// C1: a right-to-left book's side sheet stays at the right; the column narrows beside it, the chunk in view
async function side() {
  console.log('\nreview C1: a Persian book beside a side sheet');
  for (const form of ['tablet-sideways', 'tablet', 'phone-sideways', 'phone']) {
    await turned(form); await dropDrafts();
    await openPage(BURL); await enter();
    // the chunk at the start of its line: in a Persian book, the right-hand end, where the sheet comes
    const n = await p.evaluate(() => { const l = [...document.querySelectorAll('main .pass .w[data-c]')].filter(e => e.getClientRects().length);
      l.sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right); return +l[5].dataset.c; });
    await openSheet(BBLOCK(n));
    // the column narrows as the sheet comes in and the chunk is brought into view after it (lib/appmedia.js inView: at
    // 60 and 320 ms): read once the chunk and the column stand
    await still(() => p.evaluate(n => { const e = [...document.querySelectorAll('main .pass .w[data-c="' + n + '"]')].find(x => x.getClientRects().length);
      return [e && Math.round(e.getBoundingClientRect().left), e && Math.round(e.getBoundingClientRect().top), getComputedStyle(document.body).paddingRight]; }, n),
      form + ': the chunk beside the sheet', {quiet: 400, ms: 10000});
    const g = await p.evaluate(n => {
      const s = document.querySelector('.am-chunk').getBoundingClientRect(), side = Devkit.sideOpen();
      const under = [...document.querySelectorAll('main .pass .w[data-c], main .row')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.bottom > 0 && r.top < innerHeight && r.right > s.left + 1; }).length;
      const b = [...document.querySelectorAll('main .pass .w[data-c="' + n + '"]')].find(e => e.getClientRects().length).getBoundingClientRect();
      const band = document.querySelector('.dk-band').getBoundingClientRect();
      return {form: document.documentElement.dataset.form, left: Math.round(s.left), right: Math.round(s.right), iw: innerWidth, side, under,
              chunk: [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)], bandBottom: Math.round(band.bottom), ih: innerHeight,
              pad: getComputedStyle(document.body).paddingRight};
    }, n);
    if (form === 'phone') expect(`${form}: a bottom sheet: the column as it was`, g.side === 0 && g.pad === '0px', JSON.stringify(g));
    else {
      expect(`${form}: the sheet stays at the right in a right-to-left book (part one, decision 4)`, g.right >= g.iw - 1 && g.left > 0 && g.side > 0, JSON.stringify(g));
      expect(`${form}: nothing of the text under the sheet: the column narrowed beside it (review decision 5)`, g.under === 0 && g.pad === g.side + 'px', JSON.stringify(g));
      expect(`${form}: the chunk being edited in view beside the sheet`, g.chunk[0] >= 0 && g.chunk[2] <= g.left + 1 && g.chunk[1] >= g.bandBottom - 2 && g.chunk[3] <= g.ih, JSON.stringify(g));
    }
    await shot(`review-C1-sheet--${form}`, 'the chunk’s sheet at the right, the column beside it');
    // review integration: the ⚙ side sheet (lane D, B5) opened over the chunk's sheet (lane E, C1) on a tablet: the
    // column narrows ONCE, by the wider of the two, never by both added up
    if (form === 'tablet' || form === 'tablet-sideways') {
      await p.evaluate(() => ParsehGear.mounted().open());
      await waitFor(() => [...document.querySelectorAll('.pg-panel')].some(e => !e.hidden && e.getClientRects().length), null, 8000, 'the ⚙ sheet');
      await still(() => p.evaluate(() => [getComputedStyle(document.body).paddingRight, JSON.stringify([...document.querySelectorAll('.pg-panel')].map(e => e.getBoundingClientRect()))]),
                  form + ': the ⚙ sheet in, the column standing', {quiet: 300, ms: 10000});
      const both = await p.evaluate(() => {
        const g = [...document.querySelectorAll('.pg-panel')].find(e => !e.hidden && e.getClientRects().length);
        const cs = getComputedStyle(document.body);
        return {gear: g ? Math.round(g.getBoundingClientRect().width) : 0, side: Devkit.sideOpen(),
                pad: parseFloat(cs.paddingRight), mar: parseFloat(cs.marginRight)};
      });
      expect(`${form}: the ⚙ sheet and the chunk's sheet both open: the column narrowed once, by the wider (review integration)`,
            both.gear > 0 && both.side > 0 && both.mar === 0 && Math.abs(both.pad - Math.max(both.gear, both.side)) <= 1, JSON.stringify(both));
      await p.evaluate(() => ParsehGear.mounted().close());
      await waitFor(() => ![...document.querySelectorAll('.pg-panel')].some(e => !e.hidden && e.getClientRects().length), null, 8000, 'the ⚙ sheet gone');
      await calm(form + ': the ⚙ sheet gone');
    }
    await tap('.am-chunk .dk-x');
    await waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, 8000, 'the sheet closed');
    await still(() => p.evaluate(() => getComputedStyle(document.body).paddingRight), form + ': the column after the sheet', {quiet: 300, ms: 10000});
    const after = await p.evaluate(() => ({side: Devkit.sideOpen(), pad: getComputedStyle(document.body).paddingRight, attr: document.documentElement.hasAttribute('data-dk-side')}));
    expect(`${form}: the sheet closed, the column wide again`, after.side === 0 && after.pad === '0px' && !after.attr, JSON.stringify(after));
    await back();
  }
}

// C2: a book's vocabulary as rows, written back as the same macros
async function saveVoc() {
  await sheetButton('Save', '.am-chunk');
  const r = await waitFor(() => !document.querySelector('.am-chunk.dk-in') ? 'closed' : (document.querySelector('.am-chunk .am-said.bad') || {}).textContent, null, 15000, 'saved');
  if (r !== 'closed') throw Error('the save was refused: ' + r + ' | voc: ' + await p.evaluate(() => document.querySelector('.am-chunk [data-k=voc]').value));
}
async function vocrows() {
  console.log('\nreview C2: the vocabulary as rows');
  await turned('phone'); await dropDrafts();
  // every vocabulary line of every seeded book cut into rows and joined again is the line, byte for byte
  for (const [code, url] of Object.entries(dev.seeded.readers)) {
    await openPage(url);
    const r = await p.evaluate(() => { const out = {n: 0, bad: [], kinds: {}};
      for (let n = 0; n < 5000; n++) { let c; try { c = srcOf(n); } catch (_) { break; } if (!c) continue; if (!c.voc) continue; out.n++;
        const ps = ParsehAppMedia.voc.pieces(c.voc); ps.forEach(x => { out.kinds[x.kind] = (out.kinds[x.kind] || 0) + 1; });
        if (ParsehAppMedia.voc.join(ps) !== c.voc) out.bad.push(n);
        // and a row put back with every field as shown is the piece itself
        for (const x of ps) { if (x.kind === 'blank' || x.kind === 'other') continue; const v = {}; for (const k of Object.keys(x.parts)) v[k] = ParsehAppMedia.voc.shown(x, k);
          if (ParsehAppMedia.voc.apply(x, v) !== x.src) out.bad.push(n + ':' + x.src); } }
      return out; });
    expect(`${code}: every vocabulary line cut into rows and put back unchanged is the same bytes (${r.n} lines, ${JSON.stringify(r.kinds)})`, r.bad.length === 0, JSON.stringify(r.bad.slice(0, 5)));
  }
  await openPage(BURL); await enter();
  // a chunk with three entries or more
  const n = await p.evaluate(() => { for (const e of document.querySelectorAll('main .pass .w[data-c]')) { const n = +e.dataset.c, c = srcOf(n);
    if (c && c.voc && ParsehAppMedia.voc.pieces(c.voc).filter(x => x.kind === 'dw').length >= 2 && rowOf(n) && rowOf(n).querySelector('.gl')) return n; } return null; });
  await openSheet(BBLOCK(n));
  const voc0 = await p.evaluate(n => srcOf(n).voc, n);
  const tex0 = await texOf();
  const v = await p.evaluate(() => { const s = document.querySelector('.am-chunk.dk-in');
    return {rows: s.querySelectorAll('.am-vocrows .dk-rows-row').length, raw: [...s.querySelectorAll('textarea, input')].filter(x => x.getClientRects().length && /\\[a-z]+\{/.test(x.value)).length,
            text: s.querySelector('.am-vocrows').innerText, names: [...s.querySelectorAll('.am-vocrows .dk-rows-row button')].map(b => b.getAttribute('aria-label')).slice(0, 2),
            adds: [...s.querySelectorAll('.dk-rows-adds button')].map(b => b.textContent.trim())}; });
  expect('book: the vocabulary is rows, each with ✎ and ×, no macro in sight', v.rows >= 2 && !v.raw && !/\\/.test(v.text) && /^Change /.test(v.names[0]) && /^Remove /.test(v.names[1]), JSON.stringify(v));
  expect('book: ＋ word and ＋ verb under the rows', v.adds.join('|') === '＋ word|＋ verb', JSON.stringify(v.adds));
  await p.evaluate(() => document.querySelector('.am-chunk .am-vocrows').scrollIntoView({block: 'center'}));
  await measure('phone the vocabulary rows');
  await shot('review-C2-rows--phone', 'the vocabulary as rows');
  // opened, its row opened and put back with nothing changed, saved: nothing written, the source byte for byte
  await tap('.am-chunk .am-vocrows .dk-rows-row:nth-child(1) .dk-rows-edit', {scroll: true});
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the row’s sheet');
  const f = await p.evaluate(() => [...document.querySelectorAll('.am-vocsheet.dk-in [data-v]')].map(x => x.dataset.v + '=' + x.value));
  expect('book: a row’s sheet has its word, transliteration and meaning as plain fields', f.length >= 3 && f[0].startsWith('w=') && f.every(x => !/\\/.test(x)), JSON.stringify(f));
  await measure('phone a row’s sheet');
  await shot('review-C2-row-sheet--phone', 'a row’s sheet: word, transliteration, meaning');
  await sheetButton('Done', '.am-vocsheet');
  const said0 = await watch(() => p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent), 'the chunk sheet’s line');
  await sheetButton('Save', '.am-chunk');
  await said0.changed({ms: 15000});
  const said = await p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent);
  expect('book: opened and saved with no edit: nothing written, the source byte for byte', said === 'Nothing changed.' && (await texOf()) === tex0, said);
  // one meaning changed: only that meaning changes in the source
  const exp = await p.evaluate(() => { const f = document.querySelector('.am-chunk [data-k=voc]'); const ps = ParsehAppMedia.voc.pieces(f.value);
    const i = ps.findIndex(x => x.kind === 'dw'), q = ps.filter(x => x.kind !== 'blank').indexOf(ps[i]);
    return {row: q, old: f.value, want: ParsehAppMedia.voc.join(ps.map((x, k) => k === i ? Object.assign({}, x, {src: ParsehAppMedia.voc.apply(x, {m: 'A MEANING, AND MORE'})}) : x))}; });
  await tap(`.am-chunk .am-vocrows .dk-rows-row:nth-child(${exp.row + 1}) .dk-rows-edit`, {scroll: true});
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the row’s sheet');
  await tap('.am-vocsheet.dk-in [data-v=m]'); await p.evaluate(() => document.querySelector('.am-vocsheet.dk-in [data-v=m]').select());
  await p.keyboard.insertText('A MEANING, AND MORE');
  await sheetButton('Done', '.am-vocsheet');
  await saveVoc();
  const tex1 = await texOf();
  expect('book: one meaning changed: the source changed in that meaning alone, the rest byte for byte', exp.want.includes('A MEANING, AND MORE') && tex1 === tex0.replace(voc0, exp.want) && tex1 !== tex0, JSON.stringify({want: exp.want}));
  // ＋ word: a row added, written as \dw; × takes it away again: the source as it was
  await openSheet(BBLOCK(n));
  await sheetButton('＋ word', '.am-chunk');
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the new row’s sheet');
  for (const [k, t] of [['w', 'کتاب'], ['t', 'ketāb'], ['m', 'book, pl. کتب']]) { await tap(`.am-vocsheet.dk-in [data-v=${k}]`); await p.keyboard.insertText(t); }
  await sheetButton('Done', '.am-vocsheet');
  await saveVoc();
  const tex2 = await texOf();
  expect('book: ＋ word wrote \\dw{…}{…} with its meaning, a word of the book in it marked \\pw', tex2.includes('; \\dw{کتاب}{ketāb} book, pl. \\pw{کتب}'), tex2.slice(tex2.indexOf('ketāb') - 200, tex2.indexOf('ketāb') + 60));
  await openSheet(BBLOCK(n));
  await tap('.am-chunk .am-vocrows .dk-rows-row:last-child .dk-rows-remove', {scroll: true});
  await saveVoc();
  expect('book: × took the row away: the source as before it was added, byte for byte', (await texOf()) === tex1);
  // a brace is the source's: refused in the row, the row's sheet stays; More → Edit the source has the macros
  await openSheet(BBLOCK(n));
  await tap('.am-chunk .am-vocrows .dk-rows-row:nth-child(1) .dk-rows-edit', {scroll: true});
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the row’s sheet');
  await tap('.am-vocsheet.dk-in [data-v=m]'); await p.keyboard.insertText(' {x}');
  const rowSaid = () => p.evaluate(() => { const s = document.querySelector('.am-vocsheet.dk-in'); return s ? s.querySelector('.am-said').textContent : null; });
  let w = await watch(rowSaid, 'the row sheet’s line');
  await sheetButton('Done', '.am-vocsheet'); await w.changed({ms: 8000});
  const bad = await p.evaluate(() => { const s = document.querySelector('.am-vocsheet.dk-in'); return s ? s.querySelector('.am-said').textContent : null; });
  expect('book: a brace in a row is refused in words, pointing to Edit the source; the row’s sheet stays', bad && /Edit the source/.test(bad), String(bad));
  await p.evaluate(() => { const f = document.querySelector('.am-vocsheet.dk-in [data-v=m]'); f.value = f.value.replace(' {x}', ' & more'); });
  w = await watch(rowSaid, 'the row sheet’s line');
  await sheetButton('Done', '.am-vocsheet'); await w.changed({ms: 8000});
  const amp = await p.evaluate(() => { const s = document.querySelector('.am-vocsheet.dk-in'); return s ? s.querySelector('.am-said').textContent : null; });
  expect('book: “&” refused in the row as the book’s checks refuse it (write “and”)', amp && /“&”/.test(amp) && /and/.test(amp), String(amp));
  await tap('.am-vocsheet.dk-in .dk-x');
  await sheetButton('More…', '.am-chunk'); await sheetButton('Edit the source of the vocabulary', '.am-more');
  await waitFor(() => document.querySelector('.am-vocsource-sheet.dk-in'), null, 5000, 'the source');
  const src = await p.evaluate(() => document.querySelector('.am-vocsource-sheet.dk-in textarea').value);
  expect('book: More → Edit the source shows the macros, as the book writes them', src === await p.evaluate(n => srcOf(n).voc, n), src);
  await measure('phone the vocabulary’s source');
  await shot('review-C2-source--phone', 'More → Edit the source of the vocabulary');
  await p.evaluate(() => { const t = document.querySelector('.am-vocsource-sheet.dk-in textarea'); t.value = t.value + '; \\dw{آب}{āb} water'; t.dispatchEvent(new Event('input', {bubbles: true})); });
  const lastRow = () => p.evaluate(() => { const r = [...document.querySelectorAll('.am-chunk.dk-in .am-vocrows .dk-rows-row')].pop(); return r ? r.innerText : ''; });
  w = await watch(lastRow, 'the last row');
  await sheetButton('Done', '.am-vocsource-sheet'); await w.changed({ms: 8000}); await calm('the source closed');
  const last = await p.evaluate(() => [...document.querySelectorAll('.am-chunk.dk-in .am-vocrows .dk-rows-row')].pop().innerText);
  expect('book: the source’s Done draws the rows again (nothing written before Save)', /آب/.test(last) && /water/.test(last) && !(await texOf()).includes('{آب}'), last);
  await tap('.am-chunk.dk-in .dk-x');
  await dropDrafts();
  // the rows in the tablet sideways side sheet
  await turned('tablet-sideways'); await openPage(BURL); await enter(); await openSheet(BBLOCK(n));
  await p.evaluate(() => document.querySelector('.am-chunk .am-vocrows').scrollIntoView({block: 'center'}));
  await measure('tablet-sideways the vocabulary rows');
  await shot('review-C2-rows--tablet-sideways', 'the vocabulary as rows, in the side sheet');
  await tap('.am-chunk.dk-in .dk-x'); await back();
}

// with the app mode off (a computer's browser) nothing of this is on the pages
async function computer() {
  console.log('\nthe app mode off: the computer’s reader and player as they were');
  const ctx = await dev.browser.newContext({viewport: {width: 1280, height: 800}});
  await relink(ctx);
  const q = await ctx.newPage();
  try {
    for (const url of [BURL, VURL]) {
      await q.goto(dev.base + url); await settle(q, 1500);
      const r = await q.evaluate(() => ({app: document.documentElement.getAttribute('data-app'), kit: !!window.Devkit, layer: !!window.ParsehAppMedia,
        band: !!document.querySelector('.dk-band'), sw: !!document.querySelector('#am-edit'), side: document.documentElement.hasAttribute('data-dk-side'),
        css: [...document.styleSheets].some(s => /appmedia|devkit/.test(s.href || '')), pad: getComputedStyle(document.body).paddingRight}));
      expect(`computer ${url}: no app mode, no kit, no edit layer, no band, no rule of it`, !r.app && !r.kit && !r.layer && !r.band && !r.sw && !r.side && !r.css, JSON.stringify(r));
    }
  } finally { await ctx.close(); }
}

async function broken() {
  console.log('\nbroken code is caught');
  const cases = [
    ['the page’s own tap under the mark (blockTap not exclusive)', u => /devkit\.js$/.test(u), t => t.replace('if (o.exclusive) {', 'if (false) {'),
     async () => { await openPage(VURL); await enter(); await markBlock(VBLOCK(1, 1));
       return p.evaluate(() => { const c = document.querySelector('#cloud'); return !(c && !c.hidden && c.getClientRects().length) && !document.querySelector('.dk-pencil').hidden; }); }],
    ['the sheet not under the video', u => /devkit\.js$/.test(u), t => t.replace("box.classList.toggle('dk-below', on)", "box.classList.toggle('dk-below', false)"),
     async () => { await openPage(VURL); await enter(); await openSheet(VBLOCK(1, 1));
       return p.evaluate(() => Math.abs(document.querySelector('.am-chunk').getBoundingClientRect().top - document.querySelector('#vid').getBoundingClientRect().bottom) <= 2); }],
    ['the draft not saved as typed', u => /appmedia\.js$/.test(u), t => t.replace('function changed() { kept = {at: at.key, v: values(box)}; draft.save(); }', 'function changed() { kept = {at: at.key, v: values(box)}; }')
                                                                       .replace("document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden' && cur) draft.flush(); });", ''),
     async () => { await openPage(VURL); await enter(); await openSheet(VBLOCK(1, 0)); await typeIn('en', 'lost?');
       // the draft on the server (broken: it never comes, and the wait's red is the catch)
       await draftHas(chunkKey(), 'lost?');
       await p.reload(); await settle(p, 1200);
       await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.state.restored && document.querySelector('.am-chunk.dk-in'), null, 20000, 'the draft back');
       return p.evaluate(() => !!document.querySelector('.am-chunk.dk-in') && document.querySelector('.am-chunk.dk-in [data-k=en]').value === 'lost?'); }],
    // review lane E
    ['the rows joined with a byte changed (C2)', u => /appmedia\.js$/.test(u), t => t.replace("join: function (ps) { return ps.map(function (p) { return p.src; }).join(';'); }", "join: function (ps) { return ps.map(function (p) { return p.src.trim(); }).join(' ; '); }"),
     async () => { await openPage(BURL); return p.evaluate(() => { for (let n = 0; n < 400; n++) { const c = srcOf(n); if (c && c.voc && ParsehAppMedia.voc.join(ParsehAppMedia.voc.pieces(c.voc)) !== c.voc) return false; } return true; }); }],
    ['the column not narrowed beside the side sheet (C1)', u => /appmedia\.css$/.test(u), t => t.replace('padding-right:var(--dk-side-open)!important', 'padding-right:0!important'),
     async () => { await turned('tablet-sideways'); await openPage(BURL); await enter(); await openSheet(BBLOCK(await bookChunk()));
       await still(() => p.evaluate(() => getComputedStyle(document.body).paddingRight), 'the column beside the sheet', {quiet: 400, ms: 10000});
       const ok = await p.evaluate(() => getComputedStyle(document.body).paddingRight === Devkit.sideOpen() + 'px' && Devkit.sideOpen() > 0);
       await turned('phone'); return ok; }],
  ];
  for (const [name, match, mangle, probe] of cases) {
    await dropDrafts();
    await turned('phone');
    const handler = async route => { const r = await route.fetch(); const t = await r.text(); await route.fulfill({response: r, body: mangle(t)}); };
    await p.context().route(u => match(u.pathname), handler);
    let ok = true;
    try { ok = await probe(); } catch (e) { ok = false; }
    await p.context().unroute(u => match(u.pathname), handler).catch(() => {});
    await dropDrafts();
    expect('broken: ' + name + ' — caught', !ok);
  }
}

try {
  if (want('forms')) await forms();
  if (want('learner')) await learner();
  if (want('words')) await words();
  if (want('divide')) await divide();
  if (want('llm')) await llm();
  if (want('info')) await info();
  if (want('chapter')) await chapter();
  if (want('note') || want('notes')) await note();
  if (want('draft') || want('back')) await draft();
  if (want('delete')) await del();
  if (want('look')) await look();
  if (want('wordline')) await wordline();
  if (want('kanbun')) await kanbun();
  if (want('llmkill')) await llmkill();
  if (want('float')) await float();
  if (want('changed')) await changed();
  if (want('band')) await band();
  if (want('side')) await side();
  if (want('vocrows')) await vocrows();
  if (want('computer')) await computer();
  if (want('broken')) await broken();
  expect('no page error', !flags.stack, flags.stack || '');
} catch (e) {
  expect('the suite ran to its end', false, String(e.stack || e).slice(0, 900));
} finally {
  if (SHOTS && SHOTLIST.length) {
    const rows = SHOTLIST.map(s => `<figure><img src="${s.name}.png" loading="lazy"><figcaption>${s.name.replace(/--/, ' · ')}<br>${s.caption}</figcaption></figure>`).join('\n');
    await Deno.writeTextFile(SHOTS + '/index.html', `<!doctype html><meta charset="utf-8"><title>3E built — editing inside a video and a book</title>
<style>body{font:14px system-ui;margin:16px;background:#f3eff1}figure{display:inline-block;vertical-align:top;margin:8px;width:300px}
img{max-width:300px;max-height:420px;border:1px solid #ccc;background:#fff}figcaption{font-size:12px}</style>
<h1>Editing inside a video and a book on a device (a0.7.1, 3E, as built)</h1><p>tests/app_media_edit.mjs, by touch, in the five forms, the device's limits on.</p>${rows}`);
  }
  await dev.close();
  if (!counts().failed) { try { await Deno.remove(RUN, {recursive: true}); } catch (_) {} }   // a red keeps its photographs
  done();
}
