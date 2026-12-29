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

   ITS WAITS (a0.8.8): no fixed pause between gestures.  A page opened, a sheet drawn from an answer: until what it asked
   is answered and it stands still; a tap: the kit at rest before it and after it; back: until it has done its one step
   (tests/lib/kitrest.mjs).  A tap on the text: until the mark, the pick or the page's own answer is there, and then a
   moment in which nothing more comes (what must NOT happen is looked for in it).  A draft: until the server holds it,
   or no more.  A change on the partner: until a sync begun after it is over.  Two pauses are the gesture itself and
   stay: how long a finger is held, and the pace of a finger that moves; each says so.
   ITS PROOF (broken()): each case serves a file of Parseh's changed (and stops if the change is not in it) and asks what
   the suite asks; only that answer counts as caught, never a probe that stopped for another reason.

   A BOOK REBUILT BY A SAVE inside a tree outside the checkout (every harness's) loses its relative climb to lib/
   (tests/mobile_harness.py relinks only at build time): the reader's pages are relinked here as they are served. */
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { check, counts, done, failed, helper, onPage, sleep, still, until } from './lib/check.mjs';
import { asked, backStep, calm, drawn, soft, soon, syncNow, tapOn } from './lib/kitrest.mjs';

const HOME = Deno.env.get('HOME');
// a folder of its own for each run, so that copies of the suite can run at once (tests/repeat.py; docs/releasing.md)
const TMP = Deno.env.get('TMPDIR') || HOME + '/.cache/parseh-tests-tmp';
await Deno.mkdir(TMP, {recursive: true});
const RUN = await Deno.makeTempDir({dir: TMP, prefix: 'app-media-edit-'});
const SHOTS = Deno.env.get('E3_SHOTS') || '';
const ONLY = (Deno.env.get('E3_ONLY') || '').split(',').filter(Boolean);
const want = part => !ONLY.length || ONLY.includes(part);
const FORMS = ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways'];
const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev', partner: want('changed')});
const p = dev.page;
asked(p);                                        // what the page asks is followed from its first page on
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
async function texOf() {                    // in the order of the names: a folder in memory lists a file just written elsewhere
  let out = '';
  async function walk(d) {
    for (const e of (await Array.fromAsync(Deno.readDir(d))).sort((a, b) => a.name < b.name ? -1 : 1)) {
      const q = d + '/' + e.name;
      if (e.isDirectory && e.name !== 'reader') await walk(q); else if (e.name.endsWith('.tex')) out += await Deno.readTextFile(q);
    }
  }
  await walk(BD); return out;
}
// where two texts part: the first place, in both
function apart(want, got) {
  let i = 0; while (i < want.length && want[i] === got[i]) i++;
  return {at: i, wanted: want.slice(Math.max(0, i - 60), i + 120), got: got.slice(Math.max(0, i - 60), i + 120)};
}
async function treeHas(dir, text) {
  async function walk(d) { for await (const e of Deno.readDir(d)) { const q = d + '/' + e.name;
    if (e.isDirectory) { if (e.name !== 'reader' && await walk(q)) return true; }
    else if (/\.(json|tex|txt|md)$/.test(e.name) && (await Deno.readTextFile(q)).includes(text)) return true; } return false; }
  return await walk(dir);
}
// the reader relinked as it is served (see the head of this file)
const OUTDIR = BD + '/reader';
const climb = (await helper('the way from the reader up to the checkout', PY, ['-c', 'import os,sys;print(os.path.relpath(sys.argv[1],sys.argv[2]))', ROOT, OUTDIR])).out.trim() + '/';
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
// the draft of the page that is open, as the server holds it ('' for none)
async function draftText(kind = 'chunk:') {
  const got = await get('/__drafts/' + encodeURIComponent(kind + new URL(p.url()).pathname));
  return got.json && got.json.draft ? JSON.stringify(got.json.draft.value) : '';
}
const draftHeld = (text, kind) => until(async () => (await draftText(kind)).includes(text), 'the draft on the server: ' + text, {ms: 15000, show: () => draftText(kind)});
async function dropDrafts() {
  // what the page before is still writing is written first: a draft that lands after this would be the next page's
  await until(() => asked(p).size === 0, 'the requests of the page before', {ms: 15000, show: () => [...asked(p)].map(q => q.url()).join(' ')});
  const j = (await get('/__drafts')).json || {};
  for (const d of j.drafts || []) if (/^(chunk|llm):/.test(d.key)) await send('DELETE', '/__drafts/' + encodeURIComponent(d.key));
}

/* ---------------- touch */
/* the toolbox's tap (what lies over the target is refused, and named), the kit at rest before it and after it */
const tap = (sel, {scroll = false} = {}) => tapOn(p, sel, undefined, {center: scroll});
const back = what => backStep(dev, what);
const isOn = () => p.evaluate(() => document.documentElement.classList.contains('am-on'));
// back, until no sheet is open; and until the edit mode is off too
async function closeSheets() { while (await p.evaluate(() => document.querySelectorAll('.dk-sheet.dk-in').length)) await back('a sheet closed by back'); }
async function leave() { await closeSheets(); if (await isOn()) await back('the edit mode left by back'); }
/* a finger across the page, from y0 by dy, then the page's scroll at rest */
async function stroke(x, y0, dy, what) {
  const cdp = await p.context().newCDPSession(p);
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y: y0}]});
  for (let i = 1; i <= 10; i++) {
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x, y: y0 + dy * i / 10}]});
    await sleep(16);                               // the finger's own pace, a frame a step: the gesture, not a wait
  }
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  await cdp.detach();
  await still(() => p.evaluate(() => Math.round(scrollY)), what + ': the page after the finger', {quiet: 200});
}
async function hold(sel, ms = 750) {
  const loc = p.locator(sel).filter({visible: true}).first();
  await calm(p, 'before a hold on ' + sel);
  const r = await still(() => loc.boundingBox(), sel + ' before a hold');
  const cdp = await p.context().newCDPSession(p);
  const x = r.x + r.width / 2, y = r.y + Math.min(r.height / 2, 30);
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
  await sleep(ms);                                 // how long the finger is held: the gesture itself, not a wait
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  await cdp.detach(); await calm(p, 'a hold on ' + sel);
}
// a wait whose timeout says what the sheets and the page's toast said
const toldNow = () => p.evaluate(() => location.href + ' said: ' + [...document.querySelectorAll('.am-said, .as-said, .dk-toast')].map(e => e.textContent.trim()).filter(Boolean).join(' | '));
const waitFor = (fn, arg, ms, what) => onPage(p, fn, arg, what, {ms, show: toldNow});
const SHOTLIST = [];
async function shot(name, caption) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.screenshot({path: SHOTS + '/' + name + '.png'});
  SHOTLIST.push({name, caption});
}
// every target of the edit mode's own controls >= 48 px, nothing of them off the screen sideways, no sideways scroll
async function measure(label) {
  await calm(p, label);                            // a sheet still sliding in is not where it will stay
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
  check(!m.small.length, label + ': every target >= 48 px', m.small);
  check(!m.off.length, label + ': nothing off the screen', m.off);
  check(!m.hscroll, label + ': no sideways scroll');
  return m;
}

/* ---------------- the pages */
async function openPage(url) {
  await dev.open(url);
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready, null, 30000, 'the edit layer');
  // the ✎ is put beside the ⚙ once the ⚙ is there
  await waitFor(() => { const g = document.querySelector('header [data-parseh-gear]'), b = document.querySelector('#am-edit'); return !!g && !!b && b.nextElementSibling === g; }, null, 15000, 'the ✎ beside the ⚙');
  await drawn(p, url);
}
const modeOn = ms => waitFor(() => document.documentElement.classList.contains('am-on') && !!document.querySelector('.dk-band'), null, ms, 'the edit mode');
async function enter() {
  // the top bar scrolls with the page on a phone: back to it first, as a finger would
  for (let k = 0; k < 6; k++) {
    const r = await p.evaluate(() => { const r = document.querySelector('#am-edit').getBoundingClientRect(); return {top: r.top, ih: innerHeight}; });
    if (r.top >= 0 && r.top < r.ih - 48) break;
    // a finger pulls the page down (a player following its video lets go of the page under a finger)
    await stroke(200, Math.round(r.ih * 0.45), 300, 'back to the top bar');
  }
  await tap('#am-edit');
  try { await modeOn(8000); }
  catch (e) { await p.screenshot({path: RUN + '/enter-failed.png'}).catch(() => {}); throw e; }
  await drawn(p, 'the edit mode');                 // the page's lease asked for and given, the seams drawn
}
// a page that a save reloads by itself: back in the edit mode at the same place (decision 9), saying what was done
async function cameBack(what, said = '') {
  await waitFor(said => window.ParsehAppMedia && ParsehAppMedia.ready && !!ParsehAppMedia.state.cameBack && (!said || ParsehAppMedia.state.cameBack.said === said), said, 20000, what);
  await drawn(p, what);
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
// where a finger would touch the first of `sel` in sight: its first line's middle (an inline phrase may wrap), and what
// lies over that point when it is not the block itself
const placeOf = s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); if (!e) return null;
  const q = e.getClientRects()[0], x = q.x + q.width / 2, y = q.y + q.height / 2, at = document.elementFromPoint(x, y);
  if (at && e.contains(at)) return {x, y, over: ''};
  let c = at; while (c && c.parentElement && getComputedStyle(c).position !== 'sticky' && getComputedStyle(c).position !== 'fixed') c = c.parentElement;
  return {x, y, over: at ? at.outerHTML.slice(0, 120) : 'nothing: outside the window', up: c ? c.getBoundingClientRect().bottom + 16 - q.y : 0}; };
// all that a tap on the text can change: the kit's mark, the stretch's bar, the page's own gloss, what the page heard
const tapDid = s => { const seen = q => { const e = document.querySelector(q); return !!e && !e.hidden && e.getClientRects().length > 0; };
  const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length), k = document.querySelector('.dk-picked'), bar = document.querySelector('.dk-pickbar');
  return {picked: k ? [...document.querySelectorAll('.dk-picked')].map(x => x.textContent).join('|') : '', it: !!k && !!e && k.contains(e), pen: seen('.dk-pencil'), bar: bar ? bar.textContent : null, cloud: seen('#cloud'), heard: window.__heard || 0}; };
/* A TAP ON THE TEXT.  In the edit mode it ends when the block is marked and has its ✎ (`marks`); in a stretch being
   picked, or outside the mode, when it has changed something; and then when nothing more has come for 300 ms: the page's
   own answer to the tap, where it must not come, is looked for in that time */
async function markBlock(sel, {marks = null} = {}) {
  await calm(p, 'before a tap on ' + sel);
  await p.evaluate(s => [...document.querySelectorAll(s)].find(x => x.getClientRects().length).scrollIntoView({block: 'center'}), sel);
  let at = await still(() => p.evaluate(placeOf, sel), 'the block ' + sel);
  if (at.over && at.up) {
    // a person taps what they see: where the centred block is under the pinned video (a split screen, whose app bar is
    // one row since the review's lane C), it is brought up from the foot instead, as a finger would scroll it
    await p.evaluate(dy => window.scrollBy(0, -dy), at.up);
    at = await still(() => p.evaluate(placeOf, sel), 'the block ' + sel + ', brought from under what covered it');
  }
  if (at.over) throw Error('a tap on ' + sel + ' would meet ' + at.over);
  if (marks == null) marks = await isOn() && !(await p.evaluate(() => !!document.querySelector('.dk-pickbar')));
  const did = () => p.evaluate(tapDid, sel), before = JSON.stringify(await did());
  await p.touchscreen.tap(at.x, at.y);
  let now = null;
  await until(async () => { now = await did(); return marks ? now.it && now.pen : JSON.stringify(now) !== before; },
    marks ? 'the block marked with its ✎: ' + sel : 'what the tap does: ' + sel, {ms: 10000, show: () => JSON.stringify(now)});
  await still(did, 'after a tap on ' + sel, {quiet: 300});
}
// the ✎ of the marked block, and its sheet drawn (beside the page the chunk is brought into view again 320 ms after)
async function openPen() {
  await tap('.dk-pencil');
  await waitFor(() => !!document.querySelector('.am-chunk.dk-in'), null, 8000, 'the chunk sheet');
  await drawn(p, 'the chunk sheet', {quiet: 400});
}
async function openSheet(sel) { await markBlock(sel); await openPen(); }
const startsWith = text => new RegExp('^\\s*' + text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
async function sheetButton(label, scope = '.dk-sheet.dk-in') {
  await tapOn(p, p.locator(scope).filter({visible: true}).last().locator('button').filter({hasText: startsWith(label), visible: true}).first(), `the button “${label}” in ${scope}`);
}
async function typeAt(sel, text, {replace = true} = {}) {
  await tap(sel, {scroll: true});
  await waitFor(s => document.activeElement === document.querySelector(s), sel, 5000, 'the field ' + sel + ' focused');
  if (replace) await p.evaluate(s => document.querySelector(s).select(), sel);
  await p.keyboard.insertText(text);
  await waitFor(([s, t]) => document.querySelector(s).value.includes(t), [sel, text], 5000, 'what was typed in ' + sel);
}
const typeIn = (k, text, o) => typeAt(`.dk-sheet.dk-in [data-k="${k}"]`, text, o);
const chunkClosed = ms => waitFor(() => !document.querySelector('.am-chunk.dk-in'), null, ms, 'saved, the sheet closed');
const cutReady = () => waitFor(() => !!document.querySelector('.am-divide .am-cut[aria-pressed=true]'), null, 8000, 'the cut');
const visible = sel => p.evaluate(s => !![...document.querySelectorAll(s)].find(e => e.getClientRects().length && !e.closest('[hidden]')), sel);

/* ======================= 1. the five forms ======================= */
async function forms() {
  console.log('\nthe five forms');
  for (const form of FORMS) {
    await dev.turn(form);
    for (const kind of ['video', 'book']) {
      const L = form + ' ' + kind;
      await dropDrafts();
      await openPage(kind === 'video' ? VURL : BURL);
      const sel = kind === 'video' ? VBLOCK(1, 1) : BBLOCK(await bookChunk());
      const plusOut = await visible('.gap .plus');
      check(!plusOut, L + ': the seams’ + hidden outside the edit mode (decision 6)');
      if (kind === 'video') check(!(await visible('#notesbtn')) && !(await visible('#am-notes')), L + ': no ✱ outside the edit mode (decision 7)');
      await shot(`${kind}-01-reading--${form}`, 'reading: the ✎ in the top bar');
      await enter();
      const b = await p.evaluate(() => { const h = document.querySelector('header').getBoundingClientRect(), b = document.querySelector('.dk-band').getBoundingClientRect();
        return {ht: Math.round(h.top), hh: Math.round(h.height), bt: Math.round(b.top), bh: Math.round(b.height)}; });
      check(Math.abs(b.bt - b.ht) <= 2 && b.bh >= Math.max(48, b.hh - 1), L + ': the band covers the top bar, as tall (decision 1)', b);
      const plus = await p.evaluate(() => [...document.querySelectorAll('.gap .plus')].filter(e => e.getClientRects().length).map(e => Math.round(Math.min(e.getBoundingClientRect().width, e.getBoundingClientRect().height))));
      check(plus.length > 0 && plus.every(x => x >= 48), L + ': the seams’ + in the edit mode, 48 px (decision 6)', plus.slice(0, 5));
      await measure(L + ' edit mode');
      await shot(`${kind}-02-edit-mode--${form}`, 'the edit mode: the band, the seams’ +');
      await markBlock(sel);
      const marked = await p.evaluate(() => ({pen: !document.querySelector('.dk-pencil').hidden, cloud: !!(document.querySelector('#cloud') && !document.querySelector('#cloud').hidden && document.querySelector('#cloud').getClientRects().length)}));
      check(marked.pen && !marked.cloud, L + ': a tap marks it with a ✎, the page’s own tap does not happen (decision 1)', marked);
      await shot(`${kind}-03-marked--${form}`, 'a tap marks the ' + (kind === 'video' ? 'phrase' : 'chunk'));
      await openPen();
      const g = await p.evaluate(() => {
        const s = document.querySelector('.am-chunk'), r = s.getBoundingClientRect(), h = s.querySelector('.dk-sheet-head'), t = s.querySelector('.dk-sheet-head h2').getBoundingClientRect();
        const v = document.querySelector('#vid'), vr = v ? v.getBoundingClientRect() : null, band = document.querySelector('.dk-band').getBoundingClientRect();
        const scrim = [...document.querySelectorAll('.dk-scrim')].filter(x => getComputedStyle(x).display !== 'none').length;
        return {top: Math.round(r.top), left: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height), vb: vr && Math.round(vr.bottom),
                head: h.tagName, title: Math.round(t.height), iw: innerWidth, ih: innerHeight, scrim, bandRight: Math.round(band.right),
                form: document.documentElement.dataset.form, words: s.querySelector('[data-k=fa]').value};
      });
      check(g.head !== 'HEADER' && g.title >= 16, L + ': the sheet’s head is drawn (not folded by the page’s header rules; kit item 1)', g);
      check(g.words.length > 0, L + ': the words are a field (decision 4)');
      if (kind === 'video' && (form === 'phone' || form === 'tablet' || form === 'split'))
        check(Math.abs(g.top - g.vb) <= 2 && g.w === g.iw, L + ': the sheet sits under the video, the whole width (decisions 5, kit item 4)', g);
      if (form === 'phone-sideways') check(g.left >= g.iw / 2 - 2 && g.h >= g.ih - 2, L + ': a side sheet, the video at the left (decision 3)', g);
      if (form === 'tablet-sideways') check(g.scrim === 0 && g.bandRight <= g.left + 1, L + ': a side panel beside the page, no scrim, the band ends at its edge (kit item 5)', g);
      if (kind === 'video') check(g.vb > 0 && (form === 'phone-sideways' || form === 'tablet-sideways' ? true : g.vb <= g.top + 2), L + ': the video stays in sight');
      await measure(L + ' the sheet');
      await shot(`${kind}-04-sheet--${form}`, 'the ' + (kind === 'video' ? 'phrase' : 'chunk') + '’s sheet');
      // the keyboard: the meaning above it; a phone sideways shows the field alone
      await tap('.am-chunk [data-k=en]', {scroll: true});
      await dev.keyboard(true);
      await soon(p, () => document.documentElement.dataset.keyboard === 'up', null, L + ': the page knows the keyboard is up');
      // the kit folds the sheet and brings the field into view a moment after it
      await still(() => p.evaluate(() => { const r = document.activeElement.getBoundingClientRect(); return [r.top, r.bottom, visualViewport.height + visualViewport.offsetTop]; }), L + ': the field over the keyboard', {quiet: 300});
      const k = await p.evaluate(() => { const f = document.activeElement, r = f.getBoundingClientRect(), vv = visualViewport;
        const s = document.querySelector('.am-chunk'); const head = s.querySelector('.dk-sheet-head'), foot = s.querySelector('.dk-sheet-foot');
        return {k: f.dataset.k, bottom: Math.round(r.bottom), top: Math.round(r.top), vis: Math.round(vv.height + vv.offsetTop), kb: document.documentElement.dataset.keyboard || '',
                head: head.getClientRects().length ? Math.round(head.getBoundingClientRect().height) : 0, foot: foot.getClientRects().length ? Math.round(foot.getBoundingClientRect().height) : 0}; });
      check(k.k === 'en' && k.kb === 'up' && k.bottom <= k.vis && k.top >= 0, L + ': the field above the keyboard (' + k.bottom + ' / ' + k.vis + ')', k);
      if (form === 'phone-sideways') check(k.head === 0 && k.foot === 0, L + ': keyboard up on a phone sideways, the field alone (kit item 7)', k);
      await shot(`${kind}-05-keyboard--${form}`, 'the keyboard up: the field above it');
      await p.evaluate(() => document.activeElement.blur());
      await dev.keyboard(false);
      await waitFor(() => document.documentElement.dataset.keyboard !== 'up', null, 5000, L + ': the keyboard gone');
      // the More sheet and the band's ⋯ in this form
      await sheetButton('More…', '.am-chunk');
      await waitFor(() => document.querySelector('.am-more.dk-in'), null, 5000, 'More');
      await measure(L + ' More');
      await shot(`${kind}-06-more--${form}`, 'More: cut, join, a stretch, delete the gloss');
      await back(L + ': More closed');
      await back(L + ': the chunk’s sheet closed');
      await sheetButton('⋯', '.dk-band');
      await waitFor(() => document.querySelector('.am-bandmore.dk-in'), null, 5000, 'the band’s ⋯');
      await measure(L + ' the band’s ⋯');
      await shot(`${kind}-07-band-more--${form}`, 'the band’s ⋯');
      await back(L + ': the band’s ⋯ closed');
      // a cut's sheet in this form (written nothing): a phrase of three words
      await openSheet(kind === 'video' ? VBLOCK(1, 2) : sel);
      await sheetButton('More…', '.am-chunk'); await sheetButton('✂ Cut in two', '.am-more');
      await waitFor(() => document.querySelector('.am-divide .am-cut'), null, 8000, 'the cut’s places');
      await measure(L + ' cut in two');
      await shot(`${kind}-08-cut--${form}`, 'cut in two: the ✂ places, the halves’ fields');
      await leave();
      // the stretch bar in this form
      await enter();
      await sheetButton('⋯', '.dk-band'); await sheetButton('Gloss a stretch', '.am-bandmore');
      await waitFor(() => document.querySelector('.dk-pickbar'), null, 5000, 'the stretch bar');
      const u1 = kind === 'video' ? '#segs .seg[data-i="1"] .w' : 'main .sub[data-s="1"] [data-c]';
      const u2 = kind === 'video' ? '#segs .seg[data-i="2"] .w' : 'main .sub[data-s="2"] [data-c]';
      await markBlock(u1); await markBlock(u2);
      const bar = await p.evaluate(() => document.querySelector('.dk-pickbar').textContent);
      check(/From (caption|sentence) 2 to (caption|sentence) 3/.test(bar), L + ': a stretch picked by tapping on the text', bar);
      await measure(L + ' the stretch bar');
      await shot(`${kind}-09-stretch--${form}`, 'a stretch picked by tapping');
      await sheetButton('Next', '.dk-pickbar');
      await waitFor(() => document.querySelector('.am-llmsheet.dk-in') && window.ParsehAppMedia.state, null, 5000, 'the LLM sheet');
      await drawn(p, L + ' the LLM sheet');
      await measure(L + ' the LLM sheet');
      await shot(`${kind}-10-llm--${form}`, 'a stretch glossed with an LLM: copy, paste, fill');
      await leave();
      check(!(await p.evaluate(() => document.documentElement.classList.contains('am-on'))), L + ': back leaves the edit mode last');
    }
  }
  await dev.turn('phone');
}

/* ======================= 2. the learner's taps, and the pause (decisions 1, 2) ======================= */
// the video plays: its clock has moved on from where it was
async function play() {
  const t = await p.evaluate(() => { ParsehPlayer.play(); return ParsehPlayer.time(); });
  await waitFor(t => !ParsehPlayer.paused() && ParsehPlayer.time() > t + 0.2, t, 15000, 'the video playing');
}
async function learner() {
  console.log('\nthe learner’s taps outside the edit mode; the pause');
  await dropDrafts();
  await openPage(VURL);
  await markBlock(VBLOCK(1, 1));
  const cloud = await soon(p, () => { const c = document.querySelector('#cloud'); return !!c && !c.hidden && c.getClientRects().length > 0; }, null, 'the cloud', {ms: 4000});
  check(cloud, 'video, out of the edit mode: a tap on a phrase opens its gloss as today');
  check(await p.evaluate(() => { const e = document.querySelector('.dk-pencil'); return !e || e.hidden; }), 'video, out of the edit mode: no ✎ mark');
  await p.evaluate(() => ParsehPlayer.ungloss());
  await waitFor(() => { const c = document.querySelector('#cloud'); return !c || c.hidden || !c.getClientRects().length; }, null, 5000, 'the cloud gone');
  await play();
  const playing = await p.evaluate(() => !ParsehPlayer.paused());
  await enter();
  const paused = await p.evaluate(() => ParsehPlayer.paused());
  check(playing && paused, 'the video pauses when the edit mode turns on (decision 2)', {playing, paused});
  await openSheet(VBLOCK(1, 1));
  const at = await p.evaluate(() => { const c = ParsehPlayer.edit.segs(); return {next: c[2].start, start: c[1].start}; });
  // what the film did is written down as it does it: a short caption may be over before anybody looks
  await p.evaluate(() => { window.__film = []; ['play', 'pause'].forEach(t => document.addEventListener(t, () => window.__film.push(t), true)); });
  await tap('.am-chunk .dk-headbtn');
  await soon(p, () => window.__film.includes('play') && window.__film[window.__film.length - 1] === 'pause' && ParsehPlayer.paused(), null, 'the caption heard once');
  const during = await p.evaluate(() => window.__film.includes('play') && ParsehPlayer.paused());
  const t = await p.evaluate(() => ParsehPlayer.time());
  check(during && t >= at.start && t <= at.next + 0.6, 'the sheet’s ▶ plays this caption once and stops at its end (decision 2)', {during, t, at});
  await back('the sheet closed');
  await back('Done');
  check(await p.evaluate(() => ParsehPlayer.paused() && !document.documentElement.classList.contains('am-on')), 'Done leaves it paused (decision 2)');
  // the book: a tap plays from there and opens its gloss outside the mode, nothing of the page's inside it
  await openPage(BURL);
  const n = await bookChunk();
  // the reader's own listeners sit on the document: what reaches it out of the mode, and what does not in it
  await p.evaluate(() => { window.__heard = 0; ['pointerup', 'click', 'touchend'].forEach(t => document.addEventListener(t, e => { if (e.target.closest && e.target.closest('[data-c]')) window.__heard++; }, true)); });
  await markBlock(BBLOCK(n));
  const heardOut = await p.evaluate(() => window.__heard);
  check(heardOut >= 2, 'book, out of the edit mode: a tap on a chunk reaches the reader’s own handlers', heardOut);
  check(await p.evaluate(() => { const e = document.querySelector('.dk-pencil'); return !e || e.hidden; }), 'book, out of the edit mode: no ✎ mark');
  await p.evaluate(() => { const c = document.querySelector('#cloud'); if (c) c.hidden = true; window.__heard = 0; });
  await enter();
  await markBlock(BBLOCK(n));
  const heardIn = await p.evaluate(() => ({heard: window.__heard, pen: !document.querySelector('.dk-pencil').hidden}));
  check(heardIn.heard === 0 && heardIn.pen, 'book, in the edit mode: none of it reaches the reader, the chunk is marked (decision 1)', heardIn);
}

/* ======================= 3. the words and a gloss (decision 4), a colour ======================= */
async function words() {
  console.log('\nthe words, a gloss and a colour, saved and found in the files');
  await dev.turn('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await openSheet(VBLOCK(1, 1));
  const was = (await ann()).segments[1].chunks[1];
  await typeIn('en', 'excuse me, written on the device');
  await sheetButton('Red', '.am-chunk');
  await sheetButton('Save', '.am-chunk');
  await chunkClosed(8000);
  let c = (await ann()).segments[1].chunks[1];
  check(c.en === 'excuse me, written on the device', 'video: the meaning saved into annotations.json', c);
  check(c.col === 'red', 'video: the colour saved', c);
  check(await p.evaluate(() => document.querySelector('#segs .seg[data-i="1"] .w[data-j="1"]').className.includes('red')), 'video: the phrase repainted on the page');
  // the words: refused against the transcript, written once the box says the phrase is the annotator's
  await openSheet(VBLOCK(1, 1));
  await typeIn('fa', was.fa + ' جان', {replace: true});
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => document.querySelector('.am-chunk .am-said.bad'), null, 8000, 'the refusal');
  const refused = await p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent);
  check(/transcript|reproduce/i.test(refused) && (await ann()).segments[1].chunks[1].fa === was.fa, 'video: changed words are checked against the transcript, the refusal in its words (decision 4)', refused);
  await tap('.am-chunk .am-free');
  await sheetButton('Save', '.am-chunk');
  await chunkClosed(8000);
  c = (await ann()).segments[1].chunks[1];
  check(c.fa === was.fa + ' جان' && c.free === true, 'video: the words written with “need not reproduce” ticked (decision 4)', c);
  await shot('video-11-saved--phone', 'saved: the phrase repainted');
  // the book
  await openPage(BURL); await enter();
  const n = await bookChunk();
  const bwas = await p.evaluate(n => srcOf(n), n);
  await openSheet(BBLOCK(n));
  await typeIn('en', 'MEANING FROM THE DEVICE');
  await sheetButton('Save', '.am-chunk');
  await chunkClosed(15000);
  check((await texOf()).includes('MEANING FROM THE DEVICE'), 'book: the meaning saved into the chapter’s .tex');
  check(await p.evaluate(n => document.querySelector('.row[data-c="' + n + '"]').textContent.includes('MEANING FROM THE DEVICE') && document.documentElement.classList.contains('am-on') && !ParsehAppMedia.state.cameBack, n), 'book: the chunk repainted without a reload, the mode kept');
  await openSheet(BBLOCK(n));
  await typeIn('fa', bwas.fa + 'ی');
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => document.querySelector('.am-chunk .am-said.bad'), null, 10000, 'the refusal');
  const brefused = await p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent);
  check(brefused.length > 10 && !(await texOf()).includes(bwas.fa + 'ی'), 'book: changed words are checked against the source, refused in its words (decision 4)', brefused);
  await tap('.am-chunk .am-free');
  await sheetButton('Save', '.am-chunk');
  await chunkClosed(15000);
  check((await texOf()).includes(bwas.fa + 'ی'), 'book: the words written with “need not reproduce” ticked (decision 4)');
}

/* ======================= 4. cut in two, and join ======================= */
async function divide() {
  console.log('\na cut and a join');
  await dev.turn('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  const n0 = (await ann()).segments[2].chunks.length;
  await openSheet(VBLOCK(2, 0));
  await sheetButton('More…', '.am-chunk'); await sheetButton('✂ Cut in two', '.am-more');
  await cutReady();
  await sheetButton('Cut it here', '.am-divide');
  await waitFor(() => !!window.ParsehAppMedia.state.divided, null, 10000, 'cut');
  check((await ann()).segments[2].chunks.length === n0 + 1, 'video: cut in two, written');
  check(await p.evaluate(n => document.querySelectorAll('#segs .seg[data-i="2"] .fa .w').length === n + 1 || document.querySelectorAll('#segs .seg[data-i="2"] .w[data-j]').length >= n + 1, n0) && await p.evaluate(() => document.documentElement.classList.contains('am-on')), 'video: the transcript drawn again, the mode kept');
  await openSheet(VBLOCK(2, 0));
  await sheetButton('More…', '.am-chunk'); await sheetButton('Join it to the next', '.am-more');
  await waitFor(() => document.querySelector('.am-divide [data-k=en]'), null, 8000, 'the join');
  await shot('video-12-join--phone', 'join: the joined fields');
  await p.evaluate(() => { window.ParsehAppMedia.state.divided = null; });
  await sheetButton('Join them', '.am-divide');
  await waitFor(() => !!window.ParsehAppMedia.state.divided, null, 10000, 'joined');
  check((await ann()).segments[2].chunks.length === n0, 'video: joined again, written');
  // the book: the page reloads itself at the same chunk, back in the edit mode (decision 9)
  await openPage(BURL); await enter();
  const n = await bookChunk();
  const len0 = await p.evaluate(() => SRC.length);
  await openSheet(BBLOCK(n));
  await sheetButton('More…', '.am-chunk'); await sheetButton('✂ Cut in two', '.am-more');
  await cutReady();
  await sheetButton('Cut it here', '.am-divide');
  await cameBack('the reader back');
  await soon(p, n => { const e = document.querySelector('main [data-c="' + n + '"]'), r = e && e.getBoundingClientRect(); return !!r && r.top >= 0 && r.bottom <= innerHeight; }, n, 'the chunk in view after the reload');
  await drawn(p, 'the reader back at its chunk');
  const there = await p.evaluate(n => { const e = document.querySelector('main [data-c="' + n + '"]'), r = e && e.getBoundingClientRect();
    return {len: SRC.length, on: document.documentElement.classList.contains('am-on'), said: ParsehAppMedia.state.cameBack.said, inView: !!r && r.top >= 0 && r.bottom <= innerHeight}; }, n);
  check(there.len === len0 + 1, 'book: cut in two, the reader reloaded itself (decision 9)', there);
  check(there.on && there.said === 'Cut in two' && there.inView, 'book: back in the edit mode, at the same chunk, saying what was done (decision 9)', there);
  await shot('book-12-after-cut--phone', 'after a cut: the reader reloaded itself, back in the edit mode');
  await openSheet(BBLOCK(n));
  await sheetButton('More…', '.am-chunk'); await sheetButton('Join it to the next', '.am-more');
  await waitFor(() => document.querySelector('.am-divide [data-k=en]'), null, 8000, 'the join');
  await sheetButton('Join them', '.am-divide');
  await cameBack('the reader back', 'Joined');
  check(await p.evaluate(() => SRC.length) === len0, 'book: joined again');
}

/* ======================= 5. a stretch glossed by an LLM ======================= */
function dataOf(prompt) { const a = prompt.lastIndexOf('```json') + 7; return JSON.parse(prompt.slice(a, prompt.lastIndexOf('```'))); }
async function llm() {
  console.log('\na stretch: the prompt copied, the answer pasted and filled');
  for (const kind of ['video', 'book']) {
    await dev.turn('phone'); await dropDrafts();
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
    check(j.ok && j.fill > 0 && /Parseh prompt/.test(j.prompt || ''), kind + ': the prompt made by the server', j);
    let clip = '';                                 // it is copied once it has come
    await soft(until(async () => (clip = await p.evaluate(() => navigator.clipboard.readText())) === j.prompt, 'the prompt on the clipboard', {ms: 10000, show: () => clip.slice(0, 80)}));
    check(clip === j.prompt, kind + ': the prompt copied', clip.slice(0, 80));
    const doc = dataOf(j.prompt), key = kind === 'video' ? 'captions' : 'sentences';
    let k = 0;
    for (const u of doc[key] || []) for (const c of u.chunks || []) if (c.todo) { c.en = 'LLM FILLED ' + (k++); c.tr = c.tr || 'llm-tr'; }
    const answer = '```json\n' + JSON.stringify(doc, null, 1) + '\n```';
    await p.evaluate(a => { const t = window.ParsehAppMedia.llm.answer; t.value = a; t.dispatchEvent(new Event('input', {bubbles: true})); }, answer);
    await shot(`${kind}-13-llm-answer--phone`, 'the answer pasted');
    await sheetButton('Fill from the answer', '.am-llmsheet');
    // the server's answer is there a moment before the question it asks for is drawn: the question is waited for then
    await waitFor(() => document.querySelector('.dk-dialog.dk-in') || (window.ParsehAppMedia && (ParsehAppMedia.state.cameBack || (ParsehAppMedia.state.applied && !ParsehAppMedia.state.applied.confirm_needed))), null, 15000, 'the answer read');
    const first = await p.evaluate(() => ParsehAppMedia.state.applied);
    if (first && !first.confirm_needed && !first.wrote) console.log('   the answer: ' + first);
    if (await p.evaluate(() => !!document.querySelector('.dk-dialog.dk-in'))) await sheetButton('Replace them', '.dk-dialog');
    if (kind === 'video') {
      await waitFor(() => ParsehAppMedia.state.applied && ParsehAppMedia.state.applied.written_n, null, 15000, 'filled');
      const a = await ann();
      check(JSON.stringify(a.segments.slice(1, 3)).includes('LLM FILLED 0'), 'video: the answer filled into annotations.json');
      check(await p.evaluate(() => JSON.stringify(ParsehPlayer.edit.segs().slice(1, 3)).includes('LLM FILLED 0') && !ParsehAppMedia.state.cameBack), 'video: the page holds what was written (the captions drawn again, no reload)');
    } else {
      await cameBack('the reader back');
      check((await texOf()).includes('LLM FILLED 0') && await p.evaluate(() => document.documentElement.classList.contains('am-on')), 'book: the answer filled into the .tex, the reader reloaded in the edit mode (decision 9)');
    }
  }
}

/* ======================= 6. the information, a chapter's name ======================= */
async function info() {
  console.log('\nthe information and the level; the book’s details');
  await dev.turn('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Information and level', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the information');
  await measure('phone video information');
  await shot('video-14-info--phone', 'the information and the level');
  await p.selectOption('.am-info select[data-k=level]', 'advanced');
  await sheetButton('Save', '.am-info');
  await cameBack('the player back');
  const meta = JSON.parse(await Deno.readTextFile(VD + '/video.json'));
  check(meta.level === 'advanced' && await p.evaluate(() => document.documentElement.classList.contains('am-on')), 'video: the level saved into video.json, back in the edit mode', meta.level);
  await openPage(BURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('The book’s details', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the details');
  await typeIn('year', '1999');
  await sheetButton('Save', '.am-info');
  await cameBack('the reader back');
  check(await p.evaluate(() => META.editable.year === '1999') && await treeHas(BD, '1999'), 'book: the year saved, the reader rebuilt and reloaded (decision 9)');
}
async function chapter() {
  console.log('\na chapter’s name');
  await dev.turn('phone'); await dropDrafts();
  await openPage(BURL);
  check(!(await p.evaluate(() => { const t = document.querySelector('#toc'); t.click(); const e = document.querySelector('#tocwrap .tocedit[data-kind=chapter]'); const v = e && e.getClientRects().length > 0; t.click(); return v; })), 'the contents’ ✎ hidden outside the edit mode');
  await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Name the chapters', '.am-bandmore');
  await waitFor(() => { const w = document.querySelector('#tocwrap'); return w && !w.hidden && document.querySelector('#tocwrap .tocedit[data-kind=chapter]').getClientRects().length; }, null, 8000, 'the contents');
  await drawn(p, 'the contents');
  await measure('phone the contents in the edit mode');
  check(!(await visible('#tocwrap .tocedit[data-kind=section]')) && !(await visible('#tocsecs')), 'no section ✎ on the device');
  await shot('book-15-chapters--phone', 'the contents: a chapter’s ✎, 48 px');
  await tap('#tocwrap .tocedit[data-kind=chapter]');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in input'), null, 5000, 'the name');
  await p.evaluate(() => document.querySelector('.dk-dialog.dk-in input').select());
  await p.keyboard.insertText('فصل آزمایشی');
  await shot('book-16-chapter-name--phone', 'a chapter’s name');
  await sheetButton('Save', '.dk-dialog');
  await cameBack('the reader back');
  check(await p.evaluate(() => [...document.querySelectorAll('#tocwrap .tocchn')].some(e => e.textContent.includes('فصل آزمایشی'))), 'book: the chapter named, in the contents after the reload');
  check((await texOf()).includes('فصل آزمایشی'), 'book: the chapter’s name in its .tex');
}

/* ======================= 7. a note in a seam (decision 6), ✱ (decision 7) ======================= */
async function note() {
  console.log('\na note in a seam; ✱ the notes');
  await dev.turn('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await tapOn(p, p.locator('.gap .plus').nth(2), 'the ＋ of the third seam', {center: true});
  await waitFor(() => /\/notes\/doc\/[^/]+\/edit$/.test(location.pathname) && !!window.__appEdit, null, 20000, 'the note editor');
  await drawn(p, 'the note editor');               // its draft asked for and answered too: it would be put over what is typed
  await p.evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await p.keyboard.insertText('\nA note in a seam, on the device.');
  await p.evaluate(() => document.activeElement.blur());
  await tap('#ae-save');
  await soon(p, () => __appEdit.saved().includes('A note in a seam, on the device.'), null, 'the note saved');
  const noteUrl = new URL(p.url()).pathname.replace(/\/edit$/, ''), id = noteUrl.split('/').pop();
  const saved = (await get(noteUrl.replace(/\/doc\/[^/]+$/, '') + '/api/docs/' + id)).json || {};
  check(/A note in a seam, on the device\./.test(saved.markdown || ''), 'video: a note made from a seam in the edit mode, saved', saved);
  await tap('#ae-back');
  await onPage(p, () => /\/youtube\/v\/[^/]+\/$/.test(location.pathname) && window.ParsehAppMedia && ParsehAppMedia.ready, null, 'the player again', {ms: 20000});
  check(true, '← returns to the player');
  // ✱ (the page opened again through the launcher, which turns touch on for a new document)
  await openPage(VURL);
  await enter();
  const n = await p.evaluate(() => document.querySelector('#am-notes').textContent);
  check(/✱ 2/.test(n), '✱ in the band says the count (decision 7)', n);
  await tap('#am-notes');
  await soon(p, () => { const e = document.querySelector('.dk-pencil'); return !!e && !e.hidden; }, null, 'the first phrase with a note marked');
  const w = await p.evaluate(() => ({lit: document.querySelectorAll('.am-hasnote').length, walk: document.querySelector('.am-walk').textContent, pen: !document.querySelector('.dk-pencil').hidden}));
  check(w.lit === 2 && /1 of 2/.test(w.walk) && w.pen, '✱ on: the phrases with a note lit, the walk at 1 of 2, the first marked', w);
  await measure('phone ✱ the notes');
  await shot('video-17-notes--phone', '✱: the phrases with a note, walked');
  await tap('.am-walk button:last-child');
  check(/2 of 2/.test(await p.evaluate(() => document.querySelector('.am-walk').textContent)), '› walks to the next');
}

/* ======================= 8. deleting a video (decision 8) ======================= */
const there = path => Deno.stat(path).then(() => true, () => false);
async function del() {
  console.log('\ndeleting a video, and putting it back');
  await dev.turn('phone'); await dropDrafts();
  await openPage(VURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Delete this video', '.am-bandmore');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in'), null, 5000, 'the question');
  await shot('video-18-delete--phone', 'delete this video: to the bin, Put back for 30 days');
  await sheetButton('Delete', '.dk-dialog');
  await waitFor(() => location.pathname === '/m/videos/', null, 15000, 'the videos’ shelf');
  let gone = !(await there(VD));
  const bin = (await get('/youtube/api/trash')).json || {};
  check(gone && (bin.videos || []).some(v => v.id === V), 'deleted from the edit mode’s ⋯: off the shelf, in the bin', bin);
  await dev.open('/m/settings/holds/');
  await waitFor(() => !!document.querySelector('[data-vputback]'), null, 15000, 'Put back');
  await drawn(p, 'What this device holds');
  await measure('phone Settings, the bin');
  await shot('settings-19-videos-bin--phone', 'Settings: recently deleted videos, Put back');
  await tap('[data-vputback]', {scroll: true});
  await waitFor(() => !document.querySelector('[data-vputback]'), null, 10000, 'put back');
  check(await soft(until(() => there(VD + '/annotations.json'), 'the video’s files back', {ms: 10000})), 'put back from Settings: on the shelf again');
  // from the channel's page: a hold enters the select mode, Delete
  await dev.open('/m/videos/'); await drawn(p, 'the videos’ shelf');
  const ch = await p.evaluate(() => { const a = [...document.querySelectorAll('a[href^="/m/videos/"]')].find(x => /Fixture/.test(x.textContent)); return a && a.getAttribute('href'); });
  await dev.open(ch);
  await waitFor(() => !!(window.AppHolds && AppHolds.select), null, 15000, 'the select mode');
  await drawn(p, 'the channel');
  await hold(`.m-book[data-video="${V}"]`);
  await waitFor(() => !document.querySelector('.dk-actionbar').hidden, null, 5000, 'the select mode');
  check(await p.evaluate(() => AppHolds.select.selected().length === 1), 'a hold on a card: the select mode, the card ticked');
  // review lane F1 (D1): the one select bar of every shelf -- Done first, Delete…, never filled red
  check(await p.evaluate(() => {
    const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden); const d = b.querySelector('#ah-sel-delete');
    return b.firstElementChild.getAttribute('data-dk') === 'seldone' && d && d.textContent === 'Delete…' && !d.classList.contains('dk-primary') && !d.disabled; }), 'the channel\'s select bar is the shelves\' one: Done first, Delete…, not filled');
  await measure('phone the channel, select mode');
  await shot('shelf-20-select--phone', 'a channel’s videos: a hold, the select mode, Delete');
  await sheetButton('Delete', '.dk-actionbar');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in'), null, 5000, 'the question');
  await sheetButton('Delete', '.dk-dialog');
  await waitFor((v) => !document.querySelector('.m-book[data-video="' + v + '"]'), V, 10000, 'the card gone');
  gone = !(await there(VD));
  check(gone, 'deleted from the shelf: off it, in the bin');
  await dev.open('/m/settings/holds/');
  await waitFor(() => !!document.querySelector('[data-vputback]'), null, 15000, 'Put back');
  await drawn(p, 'What this device holds');
  await tap('[data-vputback]', {scroll: true});
  await waitFor(() => !document.querySelector('[data-vputback]'), null, 10000, 'put back');
  check(await soft(until(() => there(VD + '/annotations.json'), 'the video’s files back', {ms: 10000})), 'put back again');
}

/* ======================= 9. the draft, the back order ======================= */
// the page opened again by itself in the edit mode, the sheet with what was typed (the check right after reads it)
async function draftBack(ms) {
  await soon(p, () => !!(window.ParsehAppMedia && ParsehAppMedia.state.restored && document.querySelector('.am-chunk.dk-in')), null, 'the draft back', {ms});
  await drawn(p, 'the page opened again', {quiet: 400});
}
async function draft() {
  console.log('\nthe draft across a reload, a server restart, the background');
  for (const form of FORMS) {
    await dev.turn(form); await dropDrafts();
    for (const kind of ['video', 'book']) {
      await openPage(kind === 'video' ? VURL : BURL); await enter();
      const sel = kind === 'video' ? VBLOCK(1, 0) : BBLOCK(await bookChunk());
      await openSheet(sel);
      await typeIn('en', 'kept as typed ' + form);
      await p.evaluate(() => document.activeElement.blur());
      await draftHeld('kept as typed ' + form);
      await p.reload();
      await draftBack(20000);
      const v = await p.evaluate(() => ({on: document.documentElement.classList.contains('am-on'), en: (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value}));
      check(v.on && v.en === 'kept as typed ' + form, `${form} ${kind}: a reload comes back in the edit mode with the sheet open, as typed`, v);
      if (form === 'phone') {
        await dev.restartServer();
        await p.reload();
        await draftBack(25000);
        check(await p.evaluate(() => (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value) === 'kept as typed phone', `${kind}: kept across a server restart`);
        await p.evaluate(() => { const f = document.querySelector('.am-chunk.dk-in [data-k=en]'); f.scrollIntoView({block: 'center'}); f.focus(); f.setSelectionRange(f.value.length, f.value.length); });
        await p.keyboard.insertText(' more');
        await dev.background();
        await soft(draftHeld('kept as typed phone more'));
        const held = await draftText();
        // back in front the page reads the server's copy again, and what is in the sheet stays
        const [read] = await Promise.all([p.waitForResponse(q => q.request().method() === 'GET' && decodeURIComponent(new URL(q.url()).pathname) === '/__drafts/chunk:' + new URL(p.url()).pathname), dev.resume()]);
        await read.finished();
        await drawn(p, kind + ': back from the background');
        check(await p.evaluate(() => (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value) === 'kept as typed phone more', `${kind}: the background and back: the sheet as typed`);
        check(held.includes('kept as typed phone more'), `${kind}: the draft on the server at once on hidden`, held);
        if (kind === 'video') await shot('video-21-draft-back--phone', '“Your changes not yet saved are back”');
        // back keeps it; × throws it away
        await p.evaluate(() => document.activeElement.blur());
        await back(kind + ': the sheet closed by back');
        check(await p.evaluate(() => !document.querySelector('.am-chunk.dk-in') && document.documentElement.classList.contains('am-on')), `${kind}: back closes the sheet, the mode stays on (back order)`);
        await drawn(p, kind + ': the sheet closed');       // what the closing wrote has been answered
        const after = await draftText();
        check(after.includes('more'), `${kind}: …its draft kept`, after);
        // one draft per page: another chunk asks first
        await markBlock(kind === 'video' ? VBLOCK(2, 0) : BBLOCK((await bookChunk()) + 1));
        await tap('.dk-pencil');
        await soon(p, () => !!document.querySelector('.dk-dialog.dk-in'), null, kind + ': the question about the changes not saved', {ms: 5000});
        await calm(p, kind + ': the question');
        const asks = await p.evaluate(() => !!document.querySelector('.dk-dialog.dk-in') && !document.querySelector('.am-chunk.dk-in'));
        check(asks, `${kind}: another chunk while one is unsaved asks first (Save them / Throw them away)`);
        if (asks) await sheetButton('Throw them away', '.dk-dialog');
        await soon(p, () => !!document.querySelector('.am-chunk.dk-in'), null, kind + ': the other chunk’s sheet', {ms: 5000});
        check(await p.evaluate(() => !!document.querySelector('.am-chunk.dk-in')), `${kind}: …thrown away, the other chunk’s sheet opens`);
        await back(kind + ': the other sheet closed');
        await back(kind + ': the edit mode left');
        check(!(await p.evaluate(() => document.documentElement.classList.contains('am-on'))), `${kind}: back again leaves the edit mode`);
      } else {
        await tap('.am-chunk.dk-in .dk-x');
        await soon(p, () => { const a = document.activeElement; return !!a && a !== document.body && !!a.closest('main, #segs'); }, null, `${form} ${kind}: the focus back in the text`, {ms: 5000});
        // review mend LT2: the focus goes back to the chunk, not to <body> (TalkBack keeps its place)
        const fx = await p.evaluate(() => { const a = document.activeElement; return {tag: a ? a.tagName : '', body: a === document.body, inText: !!(a && a.closest && a.closest('main, #segs'))}; });
        check(!fx.body && fx.inText, `${form} ${kind}: LT2 × gives the focus back to the chunk, not to <body>`, fx);
        let left = '';
        await soft(until(async () => !(left = await draftText()).includes('kept as typed'), `${form} ${kind}: the draft gone from the server`, {ms: 10000}));
        check(!left.includes('kept as typed'), `${form} ${kind}: × throws the draft away`, left);
      }
    }
  }
  await dev.turn('phone');
}


/* ======================= fix D: Look it up (3E's More) ======================= */
async function look() {
  console.log('\nLook it up… in More');
  // the device's own dictionary (<tree>/dict, tests/app_device.py): a word of the video's line and one of the book's,
  // so that rows are shown whatever the copy has installed
  await helper('the device’s dictionary', PY, ['-c', `
import os, sys
sys.path.insert(0, os.path.join(sys.argv[2], 'lib'))
import lookup
where = os.path.join(sys.argv[1], 'dict', 'fa.db')
if not os.path.exists(where):
    os.makedirs(os.path.dirname(where), exist_ok=True)
    c = lookup.create(where)
    for word, said, pos, sense in (('ببخشید', 'bebaxšid', 'intj', 'excuse me'), ('جان', 'jân', 'noun', 'life, soul'),
                                   ('نمی', 'nami', 'noun', 'moisture')):
        n = c.execute('INSERT INTO entry (headword, translit, ipa, pos, sense, sense_tags) VALUES (?,?,?,?,?,?)',
                      (word, said, '', pos, sense, '')).lastrowid
        c.execute('INSERT INTO form (form, entry_id, note) VALUES (?,?,?)', (word, n, ''))
    c.commit()
    c.close()
`, dev.tree, ROOT], {makes: [dev.tree + '/dict/fa.db']});
  for (const kind of ['video', 'book']) {
    await dev.turn('phone'); await dropDrafts();
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    await openSheet(kind === 'video' ? VBLOCK(1, 1) : BBLOCK(await bookChunk()));
    const en0 = await p.evaluate(() => document.querySelector('.am-chunk [data-k=en]').value);
    await sheetButton('More…', '.am-chunk'); await sheetButton('Look it up', '.am-more');
    const j = await waitFor(() => window.ParsehAppMedia.state.lookup && document.querySelector('.am-lookup.dk-in') && ParsehAppMedia.state.lookup, null, 20000, 'the lookup');
    check(j && j.ok !== false, kind + ': Look it up asks the computer’s lookup door and answers in a sheet', j);
    const rows = await p.evaluate(() => ({dict: document.querySelectorAll('.am-lookup .am-ldict .am-lrow').length, pairs: document.querySelectorAll('.am-lookup .am-lpairs .am-lrow').length,
      said: document.querySelector('.am-lookup').textContent}));
    check(rows.dict > 0 && (rows.pairs > 0 || /Nothing in the corpus/.test(rows.said)), kind + ': the dictionary’s rows, and the sentences said (rows or "nothing")', rows);
    await measure(kind + ' Look it up');
    await shot(`${kind}-22-look--phone`, 'More → Look it up: the dictionary, the sentences');
    await drawn(p, kind + ' Look it up');
    const putter = p.locator('.am-lookup.dk-in button').filter({hasText: /meaning →\s*$/, visible: true}).first();
    const put = await putter.count() ? (await putter.textContent()).trim() : null;
    if (put) {
      await tapOn(p, putter, 'the button “' + put + '”', {center: true});
      await back(kind + ': back to the chunk’s sheet');
      const en1 = await p.evaluate(() => { const f = document.querySelector('.am-chunk.dk-in [data-k=en]'); return f ? f.value : null; });
      check(en1 !== null && en1 !== en0 && en1.startsWith(en0), kind + ': “' + put + '” puts it into the chunk’s sheet, back returns to it (nothing written yet)', {en0, en1});
    } else {
      check(/nothing|Nothing/.test(rows.said), kind + ': (no sense or sentence on this device: the sheet says so)', rows.said);
      await back(kind + ': Look it up closed');
      // the seeded device has no dictionary for this language: the door's answer is stood in for (a route, the
      // answer's own shape) to drive the buttons that put a sense, a sentence's meaning and an entry into the sheet
      const door = kind === 'video' ? /\/youtube\/api\/lookup$/ : /__lookup$/;
      const fake = async route => route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify({ok: true,
        words: [{word: 'x', hits: [{headword: 'سلام', translit: 'salām', senses: ['A SENSE FROM THE DICTIONARY']}]}],
        pairs: [{src: 'سلام دوست من', dst: 'A SENTENCE’S MEANING'}]})});
      const atDoor = u => door.test(u.pathname);
      await p.context().route(atDoor, fake);
      await sheetButton('More…', '.am-chunk'); await sheetButton('Look it up', '.am-more');
      await waitFor(() => document.querySelectorAll('.am-lookup.dk-in .am-lrow').length >= 2, null, 10000, 'the stand-in rows');
      await sheetButton('meaning →', '.am-lookup'); await sheetButton('→ vocabulary', '.am-lookup'); await sheetButton('romanisation →', '.am-lookup');
      await measure(kind + ' Look it up with rows');
      await back(kind + ': back to the chunk’s sheet');
      await p.context().unroute(atDoor, fake);
      const f = await p.evaluate(() => { const g = k => (document.querySelector('.am-chunk.dk-in [data-k=' + k + ']') || {}).value || ''; return {en: g('en'), voc: g('voc'), tr: g('tr')}; });
      check(f.en.endsWith('A SENSE FROM THE DICTIONARY') && /\\dw\{سلام\}\{salām\} A SENSE/.test(f.voc) && f.tr.endsWith('salām') && !(await ann()).segments.some(sg => JSON.stringify(sg).includes('A SENSE FROM')), kind + ': meaning →, → vocabulary, romanisation → put into the chunk’s sheet (a stand-in answer), nothing written yet', f);
    }
    await closeSheets();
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
  await japanese(); await dev.turn('phone'); await dropDrafts();
  await openPage(JURL); await enter();
  await openSheet(VBLOCK(2, 0));
  const strip = await p.evaluate(() => { const w = document.querySelector('.am-chunk.dk-in .wordstrip'); return w ? {chips: w.querySelectorAll('.ws-chips > *').length} : null; });
  check(!!strip, 'Japanese: the word line’s strip is drawn in the sheet (Parseh.wordstrip)', strip);
  await measure('phone Japanese the strip');
  await shot('video-23-wordline--phone', 'Japanese: the word line in the phrase’s sheet');
  await tap('.am-chunk.dk-in .ws-astext', {scroll: true});
  await typeAt('.am-chunk.dk-in .ws-text', '今日(きょう) は');
  await p.evaluate(() => document.activeElement.blur());
  await sheetButton('Save', '.am-chunk');
  await waitFor(() => !document.querySelector('.am-chunk.dk-in') || document.querySelector('.am-chunk .am-said.bad'), null, 10000, 'saved');
  const c = (await jann()).segments[2].chunks[0];
  const said = await p.evaluate(() => { const e = document.querySelector('.am-chunk .am-said'); return e ? e.textContent : ''; });
  check(c.words === '今日(きょう) は', 'Japanese: the word line saved with the phrase, as the computer saves it', {c, said});
}
async function kanbun() {
  console.log('\nthe kanbun switch');
  await japanese(); await dev.turn('phone'); await dropDrafts();
  await openPage(JURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Information and level', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the information');
  check(await p.evaluate(() => { const b = document.querySelector('.am-info.dk-in .am-reorders'); return b && b.getAttribute('aria-pressed') === 'false'; }), 'Japanese: the information sheet has the kanbun switch, off');
  await measure('phone Japanese information');
  await sheetButton('Read out of its written order', '.am-info');
  await sheetButton('Save', '.am-info');
  await cameBack('the player back');
  const meta = JSON.parse(await Deno.readTextFile(JD + '/video.json'));
  check(meta.reorders === true && await p.evaluate(() => document.documentElement.classList.contains('am-on')), 'Japanese: “reorders” saved into video.json, back in the edit mode', meta.reorders);
  await p.evaluate(() => ParsehAppMedia.info());
  const pressed = await soon(p, () => { const b = document.querySelector('.am-info.dk-in .am-reorders'); return !!b && b.getAttribute('aria-pressed') === 'true'; }, null, 'the switch on', {ms: 5000});
  check(pressed, '…and the switch says so when opened again');
  await back('the information closed');
  await openPage(VURL); await enter();
  await sheetButton('⋯', '.dk-band'); await sheetButton('Information and level', '.am-bandmore');
  await waitFor(() => document.querySelector('.am-info.dk-in'), null, 5000, 'the information');
  check(!(await p.$('.am-info.dk-in .am-reorders')), 'Persian (no words): no kanbun switch');
  await back('the information closed');
}

/* ======================= fix D: the LLM sheet across a kill ======================= */
async function llmkill() {
  console.log('\nthe LLM sheet after the app was stopped');
  for (const kind of ['video', 'book']) {
    await dev.turn('phone'); await dropDrafts();
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    await sheetButton('⋯', '.dk-band'); await sheetButton('Gloss a stretch', '.am-bandmore');
    await waitFor(() => document.querySelector('.dk-pickbar'), null, 5000, 'the stretch bar');
    await markBlock(kind === 'video' ? '#segs .seg[data-i="1"] .w' : 'main .sub[data-s="0"] [data-c]');
    await markBlock(kind === 'video' ? '#segs .seg[data-i="2"] .w' : 'main .sub[data-s="1"] [data-c]');
    await sheetButton('Next', '.dk-pickbar');
    await waitFor(() => document.querySelector('.am-llmsheet.dk-in'), null, 5000, 'the LLM sheet');
    await sheetButton('Copy the prompt', '.am-llmsheet');
    await waitFor(() => window.ParsehAppMedia.state.prompt, null, 15000, 'the prompt');
    await p.evaluate(() => { ParsehAppMedia.llm.answer.id = 'e3-answer'; });
    await typeAt('#e3-answer', 'HALF AN ANSWER ' + kind, {replace: false});
    await p.evaluate(() => document.activeElement.blur());
    await draftHeld('HALF AN ANSWER ' + kind, 'llm:chunk:');
    await dev.killBySystem();
    await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready, null, 30000, 'the page again');
    const again = await soon(p, () => window.ParsehAppMedia.state.llmBack && document.querySelector('.am-llmsheet.dk-in') && ParsehAppMedia.llm.answer.value, null, 'the LLM sheet back', {ms: 20000});
    const where = await p.evaluate(() => ({on: document.documentElement.classList.contains('am-on'), at: ParsehAppMedia.state.llmBack}));
    check(again === 'HALF AN ANSWER ' + kind && where.on && where.at && where.at.from === (kind === 'video' ? 1 : 0), kind + ': killed and reopened: in the edit mode, the LLM sheet open on the same stretch, the answer as pasted', {again, where});
    if (kind === 'video') await shot('video-24-llm-after-kill--phone', 'the app stopped and opened again: the LLM sheet as it was');
    await drawn(p, kind + ': the page after the kill');
    await tap('.am-llmsheet.dk-in .dk-x');
    let left = '';
    await soft(until(async () => !(left = await draftText('llm:chunk:')).includes('HALF AN ANSWER'), kind + ': the answer gone from the server', {ms: 10000}));
    check(!left.includes('HALF AN ANSWER'), kind + ': × throws it away', left);
  }
}

/* ======================= fix D: the ✎ within reach while the video plays ======================= */
async function float() {
  console.log('\nthe ✎ within reach on a phone while the video plays');
  await dev.turn('phone'); await dropDrafts();
  await openPage(VURL);
  await p.evaluate(() => window.scrollTo(0, 0));
  await drawn(p, 'the player at its top');
  check(!(await visible('#am-edit-float')), 'the top bar in view: no floating ✎');
  await play();
  // a finger reads on down the transcript, as the page follows the video
  for (let k = 0; k < 3; k++) await stroke(200, 700, -400, 'reading down the transcript');
  await soon(p, () => { const f = document.querySelector('#am-edit-float'); return !!f && !f.hidden && f.getClientRects().length > 0; }, null, 'the floating ✎', {ms: 5000});
  await calm(p, 'the floating ✎');
  const st = await p.evaluate(() => { const r = document.querySelector('#am-edit').getBoundingClientRect(); const f = document.querySelector('#am-edit-float');
    const fr = f && f.getBoundingClientRect(); const top = fr && document.elementFromPoint(fr.x + fr.width / 2, fr.y + fr.height / 2);
    return {barGone: r.bottom <= 0 || r.top >= innerHeight, float: !!f && !f.hidden && !!f.getClientRects().length, w: fr && Math.round(fr.width), h: fr && Math.round(fr.height),
            onTop: !!top && (top === f || f.contains(top)), playing: !ParsehPlayer.paused(), ih: innerHeight, bottom: fr && Math.round(fr.bottom)}; });
  check(st.barGone && st.float && st.w >= 48 && st.h >= 48 && st.onTop && st.bottom <= st.ih, 'the top bar scrolled away while the video plays: a ✎ floats within reach, 48 px, on top, on the screen', st);
  await shot('video-25-float--phone', 'the top bar scrolled away: the ✎ within reach');
  // and it covers none of the dock's buttons -- 1×, ⏯, 10 ↻ (lane G: on a tablet it sat over 1× and 10 ↻)
  const over = await p.evaluate(() => { const f = document.querySelector('#am-edit-float').getBoundingClientRect();
    return [...document.querySelectorAll('.nc-dock button')].filter(b => b.getClientRects().length).filter(b => {
      const r = b.getBoundingClientRect(); return r.left < f.right && f.left < r.right && r.top < f.bottom && f.top < r.bottom; })
      .map(b => b.textContent.trim()); });
  check(over.length === 0, 'the floating ✎ covers no button of the dock', over);
  await tap('#am-edit-float', {scroll: false});
  await modeOn(8000);
  check(await p.evaluate(() => ParsehPlayer.paused() && !(document.querySelector('#am-edit-float').getClientRects().length)), 'a tap on it turns the edit mode on (the video paused), and it goes');
  await back('Done');
  for (const form of ['tablet-sideways']) {
    await dev.turn(form); await openPage(VURL);
    check(!(await visible('#am-edit-float')), form + ': the top bar in view, no floating ✎');
  }
  await dev.turn('phone');
}

/* ======================= fix D: changed on <partner> (the video, the book) ======================= */
async function changed() {
  console.log('\n“changed on <partner>”: the video and the book');
  await dev.turn('phone'); await dropDrafts();
  const Pt = dev.run + '/partner';
  const paired = await dev.pair();
  check(paired.status === 200, 'paired with a real partner', paired.body);
  const st = (await dev.devicePost('/settings/api/devices/state')).body;
  const pname = st.partners[0].name;
  const s1 = await syncNow(dev);
  check(await there(Pt + '/root/youtube/videos/persian/' + V + '/annotations.json'), 'synced: the partner has the video and the book', s1);
  const PB = Pt + '/root' + BURL.replace(/\/reader\/$/, '');
  for (const kind of ['video', 'book']) {
    await openPage(kind === 'video' ? VURL : BURL); await enter();
    const sel = kind === 'video' ? VBLOCK(1, 0) : BBLOCK(await bookChunk());
    await openSheet(sel);
    await typeIn('en', 'MY DRAFT, NOT SAVED ' + kind);
    await p.evaluate(() => document.activeElement.blur());
    await draftHeld('MY DRAFT, NOT SAVED ' + kind);
    await back(kind + ': the sheet closed, its draft kept');
    await back(kind + ': Done, the lease let go');
    await drawn(p, kind + ': the mode off');
    const mine = await draftText();
    // the edit mode's hold on it given back, as the server counts it: what is held is not written by a sync
    await until(async () => (await dev.devicePost('/settings/api/devices/unit', {path: new URL(p.url()).pathname})).body.editing === 0, kind + ': nobody editing it', {ms: 15000});
    check(!(await isOn()) && mine.includes('MY DRAFT'), kind + ': the draft kept, the mode off', mine);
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
    await syncNow(dev);
    const reached = kind === 'video' ? (await ann()).segments[2].chunks[0].en === mark : (await Deno.readTextFile(BD + '/book.json')).includes(mark);
    check(reached, kind + ': the partner’s change reached the device');
    await dev.background();
    await drawn(p, kind + ': in the background');  // the version it shows noted beside its draft
    await dev.resume();
    const said = await soon(p, () => { const b = document.querySelector('[data-sync-changed=changed]'); return b && b.textContent; }, null, 'the notice', {ms: 25000}) || '';
    check(said.includes('This ' + kind + ' was changed on ' + pname) && /kept/.test(said), kind + ': the page says “This ' + kind + ' was changed on ' + pname + '”, the changes kept', said);
    const t = await p.evaluate(() => [...document.querySelectorAll('[data-sync-changed] button')].map(b => { const r = b.getBoundingClientRect(); return Math.round(Math.min(r.width, r.height)); }));
    check(t.length >= 2 && t.every(x => x >= 48), kind + ': its buttons 48 px', t);
    await shot(`${kind}-26-changed--phone`, 'changed on the partner: Reload, Look at theirs');
    await p.evaluate(() => { window.__before = true; });
    await tap('[data-sync-changed] [data-sc=primary]');
    await waitFor(() => !window.__before && !!window.ParsehAppMedia && ParsehAppMedia.ready, null, 25000, 'the page loaded again by Reload');
    await draftBack(25000);
    // the notice would come with the page's first look at the unit, a moment after its start: once that has been made
    // (it has then found the page's draft), a notice not there will not come from it
    await waitFor(() => !!window.ParsehLease && ParsehLease.changed().keys.length > 0, null, 15000, 'the page’s first look at what was changed elsewhere');
    await drawn(p, kind + ': after that look');
    const v = await p.evaluate(m => ({en: (document.querySelector('.am-chunk.dk-in [data-k=en]') || {}).value, theirs: window.ParsehPlayer ? JSON.stringify(ParsehPlayer.edit.segs()).includes(m) : null,
      notice: !!document.querySelector('[data-sync-changed]')}), mark);
    check(v.en === 'MY DRAFT, NOT SAVED ' + kind, kind + ': Reload: the draft back in its sheet, as typed', v);
    if (kind === 'video') check(v.theirs === true, 'video: …the partner’s change on the page', v);
    check(!v.notice, kind + ': …and the notice not said again', v);
    await tap('.am-chunk.dk-in .dk-x');
    await leave();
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
    await dev.turn(form); await dropDrafts();
    for (const kind of ['video', 'book']) {
      await openPage(kind === 'video' ? VURL : BURL); await enter();
      const b = got[kind + form] = await read();
      check(b.labels[b.labels.length - 1] === 'Done ✓' && b.labels[b.labels.length - 2] === '⋯' && b.doneRight <= 24, `${form} ${kind}: Done ✓ is the band's last button, at its end; ⋯ just before it`, b);
      check(b.dir === 'ltr' && b.titleLeft <= 24, `${form} ${kind}: the band in the interface's direction (the title at the start), whatever the page's`, b);
      if (kind === 'video') check(b.labels.includes('✱ 2'), `${form} video: ✱ with the count, the phrases having notes`, b.labels);
      else check(!b.labels.some(l => l.startsWith('✱')), `${form} book: no ✱ (a book has no notes under its chunks)`, b.labels);
      await shot(`review-C3-${kind}-band--${form}`, 'one band: Done ✓ at the end, ⋯ before it');
      await back(`${form} ${kind}: Done`);
    }
  }
  check(JSON.stringify(got.bookphone.labels) === JSON.stringify(got.videophone.labels.filter(l => !l.startsWith('✱'))) && got.bookphone.pageDir === 'rtl', 'the same words on the reader and the player (a Persian book is right to left)', got);
  // ✱ only when there are notes: a video with none has no ✱, and a note saved in a phrase's sheet brings it
  await dev.turn('phone');
  const keep = await Deno.readTextFile(VD + '/annotations.json');
  const a = JSON.parse(keep); a.segments.forEach(sg => (sg.chunks || []).forEach(c => { delete c.note; }));
  await Deno.writeTextFile(VD + '/annotations.json', JSON.stringify(a, null, 1));
  try {
    await openPage(VURL); await enter();
    const b = await read();
    check(!b.labels.some(l => l.startsWith('✱')), 'a video with no notes: no ✱ in the band (no button for nothing)', b.labels);
    await openSheet(VBLOCK(1, 1));
    await typeIn('note', 'A NOTE FROM THE DEVICE');
    await sheetButton('Save', '.am-chunk');
    await chunkClosed(8000);
    const b2 = await read();
    check(b2.labels.includes('✱ 1'), 'a note saved: ✱ 1 comes into the band', b2.labels);
    await back('Done');
  } finally { await Deno.writeTextFile(VD + '/annotations.json', keep); }
}

// C1: a right-to-left book's side sheet stays at the right; the column narrows beside it, the chunk in view
// the column's width follows a side sheet: the kit at rest, and the page's room standing still
async function atRest(what) {
  await calm(p, what);
  await still(() => p.evaluate(() => { const c = getComputedStyle(document.body); return [c.paddingRight, c.marginRight, Devkit.sideOpen(), Math.round(scrollY)]; }), what + ': the column', {quiet: 300});
}
async function side() {
  console.log('\nreview C1: a Persian book beside a side sheet');
  for (const form of ['tablet-sideways', 'tablet', 'phone-sideways', 'phone']) {
    await dev.turn(form); await dropDrafts();
    await openPage(BURL); await enter();
    // the chunk at the start of its line: in a Persian book, the right-hand end, where the sheet comes
    const n = await p.evaluate(() => { const l = [...document.querySelectorAll('main .pass .w[data-c]')].filter(e => e.getClientRects().length);
      l.sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right); return +l[5].dataset.c; });
    await openSheet(BBLOCK(n));
    const g = await p.evaluate(n => {
      const s = document.querySelector('.am-chunk').getBoundingClientRect(), side = Devkit.sideOpen();
      const under = [...document.querySelectorAll('main .pass .w[data-c], main .row')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.bottom > 0 && r.top < innerHeight && r.right > s.left + 1; }).length;
      const b = [...document.querySelectorAll('main .pass .w[data-c="' + n + '"]')].find(e => e.getClientRects().length).getBoundingClientRect();
      const band = document.querySelector('.dk-band').getBoundingClientRect();
      return {form: document.documentElement.dataset.form, left: Math.round(s.left), right: Math.round(s.right), iw: innerWidth, side, under,
              chunk: [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)], bandBottom: Math.round(band.bottom), ih: innerHeight,
              pad: getComputedStyle(document.body).paddingRight};
    }, n);
    if (form === 'phone') check(g.side === 0 && g.pad === '0px', `${form}: a bottom sheet: the column as it was`, g);
    else {
      check(g.right >= g.iw - 1 && g.left > 0 && g.side > 0, `${form}: the sheet stays at the right in a right-to-left book (part one, decision 4)`, g);
      check(g.under === 0 && g.pad === g.side + 'px', `${form}: nothing of the text under the sheet: the column narrowed beside it (review decision 5)`, g);
      check(g.chunk[0] >= 0 && g.chunk[2] <= g.left + 1 && g.chunk[1] >= g.bandBottom - 2 && g.chunk[3] <= g.ih, `${form}: the chunk being edited in view beside the sheet`, g);
    }
    await shot(`review-C1-sheet--${form}`, 'the chunk’s sheet at the right, the column beside it');
    // review integration: the ⚙ side sheet (lane D, B5) opened over the chunk's sheet (lane E, C1) on a tablet: the
    // column narrows ONCE, by the wider of the two, never by both added up
    if (form === 'tablet' || form === 'tablet-sideways') {
      await p.evaluate(() => ParsehGear.mounted().open());
      await waitFor(() => [...document.querySelectorAll('.pg-panel')].some(e => !e.hidden && e.getClientRects().length > 0), null, 5000, 'the ⚙ sheet');
      await atRest(form + ': the ⚙ sheet over the chunk’s');
      const both = await p.evaluate(() => {
        const g = [...document.querySelectorAll('.pg-panel')].find(e => !e.hidden && e.getClientRects().length);
        const cs = getComputedStyle(document.body);
        return {gear: g ? Math.round(g.getBoundingClientRect().width) : 0, side: Devkit.sideOpen(),
                pad: parseFloat(cs.paddingRight), mar: parseFloat(cs.marginRight)};
      });
      check(both.gear > 0 && both.side > 0 && both.mar === 0 && Math.abs(both.pad - Math.max(both.gear, both.side)) <= 1, `${form}: the ⚙ sheet and the chunk's sheet both open: the column narrowed once, by the wider (review integration)`, both);
      await p.evaluate(() => ParsehGear.mounted().close());
      await waitFor(() => ![...document.querySelectorAll('.pg-panel')].some(e => !e.hidden && e.getClientRects().length > 0), null, 5000, 'the ⚙ sheet closed');
      await atRest(form + ': the ⚙ sheet closed');
    }
    await tap('.am-chunk .dk-x');
    await soon(p, () => Devkit.sideOpen() === 0 && !document.documentElement.hasAttribute('data-dk-side'), null, form + ': the side given back', {ms: 5000});
    await atRest(form + ': the sheet closed');
    const after = await p.evaluate(() => ({side: Devkit.sideOpen(), pad: getComputedStyle(document.body).paddingRight, attr: document.documentElement.hasAttribute('data-dk-side')}));
    check(after.side === 0 && after.pad === '0px' && !after.attr, `${form}: the sheet closed, the column wide again`, after);
    await back(form + ': Done');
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
  await dev.turn('phone'); await dropDrafts();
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
    check(r.bad.length === 0, `${code}: every vocabulary line cut into rows and put back unchanged is the same bytes (${r.n} lines, ${JSON.stringify(r.kinds)})`, r.bad.slice(0, 5));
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
  check(v.rows >= 2 && !v.raw && !/\\/.test(v.text) && /^Change /.test(v.names[0]) && /^Remove /.test(v.names[1]), 'book: the vocabulary is rows, each with ✎ and ×, no macro in sight', v);
  check(v.adds.join('|') === '＋ word|＋ verb', 'book: ＋ word and ＋ verb under the rows', v.adds);
  await p.evaluate(() => document.querySelector('.am-chunk .am-vocrows').scrollIntoView({block: 'center'}));
  await measure('phone the vocabulary rows');
  await shot('review-C2-rows--phone', 'the vocabulary as rows');
  // opened, its row opened and put back with nothing changed, saved: nothing written, the source byte for byte
  await tap('.am-chunk .am-vocrows .dk-rows-row:nth-child(1) .dk-rows-edit', {scroll: true});
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the row’s sheet');
  const f = await p.evaluate(() => [...document.querySelectorAll('.am-vocsheet.dk-in [data-v]')].map(x => x.dataset.v + '=' + x.value));
  check(f.length >= 3 && f[0].startsWith('w=') && f.every(x => !/\\/.test(x)), 'book: a row’s sheet has its word, transliteration and meaning as plain fields', f);
  await measure('phone a row’s sheet');
  await shot('review-C2-row-sheet--phone', 'a row’s sheet: word, transliteration, meaning');
  await sheetButton('Done', '.am-vocsheet');
  await sheetButton('Save', '.am-chunk');
  await soon(p, () => document.querySelector('.am-chunk .am-said').textContent !== '', null, 'what Save says', {ms: 5000});
  await drawn(p, 'after a Save with no edit');
  const said = await p.evaluate(() => document.querySelector('.am-chunk .am-said').textContent);
  check(said === 'Nothing changed.' && (await texOf()) === tex0, 'book: opened and saved with no edit: nothing written, the source byte for byte', said);
  // one meaning changed: only that meaning changes in the source
  const exp = await p.evaluate(() => { const f = document.querySelector('.am-chunk [data-k=voc]'); const ps = ParsehAppMedia.voc.pieces(f.value);
    const i = ps.findIndex(x => x.kind === 'dw'), q = ps.filter(x => x.kind !== 'blank').indexOf(ps[i]);
    return {row: q, old: f.value, want: ParsehAppMedia.voc.join(ps.map((x, k) => k === i ? Object.assign({}, x, {src: ParsehAppMedia.voc.apply(x, {m: 'A MEANING, AND MORE'})}) : x))}; });
  await tap(`.am-chunk .am-vocrows .dk-rows-row:nth-child(${exp.row + 1}) .dk-rows-edit`, {scroll: true});
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the row’s sheet');
  await typeAt('.am-vocsheet.dk-in [data-v=m]', 'A MEANING, AND MORE');
  await sheetButton('Done', '.am-vocsheet');
  await saveVoc();
  const tex1 = await texOf();
  check(exp.want.includes('A MEANING, AND MORE') && tex1 === tex0.replace(voc0, exp.want) && tex1 !== tex0, 'book: one meaning changed: the source changed in that meaning alone, the rest byte for byte', {want: exp.want, voc: voc0, ...apart(tex0.replace(voc0, exp.want), tex1)});
  // ＋ word: a row added, written as \dw; × takes it away again: the source as it was
  await openSheet(BBLOCK(n));
  await sheetButton('＋ word', '.am-chunk');
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the new row’s sheet');
  for (const [k, t] of [['w', 'کتاب'], ['t', 'ketāb'], ['m', 'book, pl. کتب']]) await typeAt(`.am-vocsheet.dk-in [data-v=${k}]`, t, {replace: false});
  await sheetButton('Done', '.am-vocsheet');
  await saveVoc();
  const tex2 = await texOf();
  check(tex2.includes('; \\dw{کتاب}{ketāb} book, pl. \\pw{کتب}'), 'book: ＋ word wrote \\dw{…}{…} with its meaning, a word of the book in it marked \\pw', tex2.slice(tex2.indexOf('ketāb') - 200, tex2.indexOf('ketāb') + 60));
  await openSheet(BBLOCK(n));
  await tap('.am-chunk .am-vocrows .dk-rows-row:last-child .dk-rows-remove', {scroll: true});
  await saveVoc();
  check((await texOf()) === tex1, 'book: × took the row away: the source as before it was added, byte for byte');
  // a brace is the source's: refused in the row, the row's sheet stays; More → Edit the source has the macros
  await openSheet(BBLOCK(n));
  await tap('.am-chunk .am-vocrows .dk-rows-row:nth-child(1) .dk-rows-edit', {scroll: true});
  await waitFor(() => document.querySelector('.am-vocsheet.dk-in'), null, 5000, 'the row’s sheet');
  await typeAt('.am-vocsheet.dk-in [data-v=m]', ' {x}', {replace: false});
  await sheetButton('Done', '.am-vocsheet');
  await soon(p, () => /Edit the source/.test((document.querySelector('.am-vocsheet.dk-in .am-said') || {}).textContent || ''), null, 'the brace refused', {ms: 5000});
  const bad = await p.evaluate(() => { const s = document.querySelector('.am-vocsheet.dk-in'); return s ? s.querySelector('.am-said').textContent : null; });
  check(bad && /Edit the source/.test(bad), 'book: a brace in a row is refused in words, pointing to Edit the source; the row’s sheet stays', bad);
  await p.evaluate(() => { const f = document.querySelector('.am-vocsheet.dk-in [data-v=m]'); f.value = f.value.replace(' {x}', ' & more'); });
  await sheetButton('Done', '.am-vocsheet');
  await soon(p, () => /“&”/.test((document.querySelector('.am-vocsheet.dk-in .am-said') || {}).textContent || ''), null, '“&” refused', {ms: 5000});
  const amp = await p.evaluate(() => { const s = document.querySelector('.am-vocsheet.dk-in'); return s ? s.querySelector('.am-said').textContent : null; });
  check(amp && /“&”/.test(amp) && /and/.test(amp), 'book: “&” refused in the row as the book’s checks refuse it (write “and”)', amp);
  await tap('.am-vocsheet.dk-in .dk-x');
  await sheetButton('More…', '.am-chunk'); await sheetButton('Edit the source of the vocabulary', '.am-more');
  await waitFor(() => document.querySelector('.am-vocsource-sheet.dk-in'), null, 5000, 'the source');
  const src = await p.evaluate(() => document.querySelector('.am-vocsource-sheet.dk-in textarea').value);
  check(src === await p.evaluate(n => srcOf(n).voc, n), 'book: More → Edit the source shows the macros, as the book writes them', src);
  await measure('phone the vocabulary’s source');
  await shot('review-C2-source--phone', 'More → Edit the source of the vocabulary');
  await p.evaluate(() => { const t = document.querySelector('.am-vocsource-sheet.dk-in textarea'); t.value = t.value + '; \\dw{آب}{āb} water'; t.dispatchEvent(new Event('input', {bubbles: true})); });
  await sheetButton('Done', '.am-vocsource-sheet');
  await soon(p, () => /آب/.test(([...document.querySelectorAll('.am-chunk.dk-in .am-vocrows .dk-rows-row')].pop() || {}).innerText || ''), null, 'the rows drawn again', {ms: 5000});
  const last = await p.evaluate(() => [...document.querySelectorAll('.am-chunk.dk-in .am-vocrows .dk-rows-row')].pop().innerText);
  check(/آب/.test(last) && /water/.test(last) && !(await texOf()).includes('{آب}'), 'book: the source’s Done draws the rows again (nothing written before Save)', last);
  await tap('.am-chunk.dk-in .dk-x');
  await dropDrafts();
  // the rows in the tablet sideways side sheet
  await dev.turn('tablet-sideways'); await openPage(BURL); await enter(); await openSheet(BBLOCK(n));
  await p.evaluate(() => document.querySelector('.am-chunk .am-vocrows').scrollIntoView({block: 'center'}));
  await measure('tablet-sideways the vocabulary rows');
  await shot('review-C2-rows--tablet-sideways', 'the vocabulary as rows, in the side sheet');
  await tap('.am-chunk.dk-in .dk-x');
  await leave();
}

// with the app mode off (a computer's browser) nothing of this is on the pages
async function computer() {
  console.log('\nthe app mode off: the computer’s reader and player as they were');
  const ctx = await dev.browser.newContext({viewport: {width: 1280, height: 800}});
  await relink(ctx);
  const q = await ctx.newPage();
  asked(q);
  try {
    for (const url of [BURL, VURL]) {
      await q.goto(dev.base + url); await drawn(q, 'the computer’s ' + url);
      const r = await q.evaluate(() => ({app: document.documentElement.getAttribute('data-app'), kit: !!window.Devkit, layer: !!window.ParsehAppMedia,
        band: !!document.querySelector('.dk-band'), sw: !!document.querySelector('#am-edit'), side: document.documentElement.hasAttribute('data-dk-side'),
        css: [...document.styleSheets].some(s => /appmedia|devkit/.test(s.href || '')), pad: getComputedStyle(document.body).paddingRight}));
      check(!r.app && !r.kit && !r.layer && !r.band && !r.sw && !r.side && !r.css, `computer ${url}: no app mode, no kit, no edit layer, no band, no rule of it`, r);
    }
  } finally { await ctx.close(); }
}

/* each case: what is broken, the file it is broken in, the change, and what the suite asks of it -> {ok, seen}, as its
   own check above asks it; a fault that shows is waited for, one that does not is read once the page is drawn */
async function broken() {
  console.log('\nbroken code is caught');
  const cases = [
    ['the page’s own tap under the mark (blockTap not exclusive)', /devkit\.js$/, [['if (o.exclusive) {', 'if (false) {']],
     async () => { await openPage(VURL); await enter(); await markBlock(VBLOCK(1, 1), {marks: false});
       await soon(p, () => { const c = document.querySelector('#cloud'); return !!c && !c.hidden && c.getClientRects().length > 0; }, null, 'the page’s own gloss', {ms: 5000});
       const seen = await p.evaluate(tapDid, VBLOCK(1, 1));
       return {ok: !seen.cloud && seen.pen, seen}; }],
    ['the sheet not under the video', /devkit\.js$/, [["box.classList.toggle('dk-below', on)", "box.classList.toggle('dk-below', false)"]],
     async () => { await openPage(VURL); await enter(); await openSheet(VBLOCK(1, 1));
       const seen = await p.evaluate(() => [document.querySelector('.am-chunk').getBoundingClientRect().top, document.querySelector('#vid').getBoundingClientRect().bottom]);
       return {ok: Math.abs(seen[0] - seen[1]) <= 2, seen}; }],
    ['the draft not saved as typed', /appmedia\.js$/, [['function changed() { kept = {at: at.key, v: values(box)}; draft.save(); }', 'function changed() { kept = {at: at.key, v: values(box)}; }'],
                                                        ["document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden' && cur) draft.flush(); });", '']],
     async () => { await openPage(VURL); await enter(); await openSheet(VBLOCK(1, 0)); await typeIn('en', 'lost?');
       await dev.background();                     // whatever would be written is written now, not 600 ms later
       await until(() => asked(p).size === 0, 'what leaving the page writes', {ms: 15000});
       await p.reload();
       await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready, null, 30000, 'the page again');
       await drawn(p, 'the page again');           // its question for a draft answered
       const seen = await p.evaluate(() => { const f = document.querySelector('.am-chunk.dk-in [data-k=en]'); return f ? f.value : null; });
       return {ok: seen === 'lost?', seen}; }],
    // review lane E
    ['the rows joined with a byte changed (C2)', /appmedia\.js$/, [["join: function (ps) { return ps.map(function (p) { return p.src; }).join(';'); }", "join: function (ps) { return ps.map(function (p) { return p.src.trim(); }).join(' ; '); }"]],
     async () => { await openPage(BURL);
       const seen = await p.evaluate(() => { for (let n = 0; n < 400; n++) { const c = srcOf(n); if (c && c.voc && ParsehAppMedia.voc.join(ParsehAppMedia.voc.pieces(c.voc)) !== c.voc) return n; } return null; });
       return {ok: seen === null, seen}; }],
    ['the column not narrowed beside the side sheet (C1)', /appmedia\.css$/, [['padding-right:var(--dk-side-open)!important', 'padding-right:0!important']],
     async () => { await dev.turn('tablet-sideways'); await openPage(BURL); await enter(); await openSheet(BBLOCK(await bookChunk()));
       const seen = await p.evaluate(() => ({pad: getComputedStyle(document.body).paddingRight, side: Devkit.sideOpen()}));
       if (!(seen.side > 0)) throw Error('no side sheet is open: nothing is proved of the column beside it');
       return {ok: seen.pad === seen.side + 'px', seen}; }],
  ];
  for (const [name, file, changes, probe] of cases) {
    await dropDrafts();
    await dev.turn('phone');
    let served = 0;
    const its = u => file.test(u.pathname);        // one and the same function, so that it is taken away again
    const handler = async route => {
      const r = await route.fetch(); let t = await r.text(); served++;
      for (const [from, to] of changes) { if (!t.includes(from)) failed('the proof changes nothing: ' + from + ' is not in ' + route.request().url()); t = t.replace(from, to); }
      await route.fulfill({response: r, body: t});
    };
    await p.context().route(its, handler);
    const got = await probe();
    await p.context().unroute(its, handler);
    await dev.turn('phone');
    check(served > 0 && !got.ok, 'broken: ' + name + ' — caught', {served, ...got});
  }
  await dropDrafts();
}

try {
  const parts = [['forms', forms], ['learner', learner], ['words', words], ['divide', divide], ['llm', llm], ['info', info],
    ['chapter', chapter], ['note,notes', note], ['draft,back', draft], ['delete', del], ['look', look], ['wordline', wordline], ['kanbun', kanbun],
    ['llmkill', llmkill], ['float', float], ['changed', changed], ['band', band], ['side', side], ['vocrows', vocrows], ['computer', computer], ['broken', broken]];
  const known = parts.flatMap(([names]) => names.split(','));
  for (const name of ONLY) if (!known.includes(name)) throw Error('E3_ONLY names no part of this suite: ' + name + ' (' + known.join(', ') + ')');
  // a part of the suite is asked for to repeat it apart (tests/repeat.py --env): its log says that it is not the suite
  if (ONLY.length) console.log('A PART OF THE SUITE, not the suite: E3_ONLY=' + ONLY.join(','));
  for (const [names, run] of parts) {
    if (!names.split(',').some(want)) continue;
    const t0 = Date.now();
    await run();
    console.log(`  (${names}: ${Math.round((Date.now() - t0) / 1000)} s)`);
  }
  check(!flags.stack, 'no page error', flags.stack);
} catch (e) {
  failed('the suite ran to its end: ' + (e.stack || e));
} finally {
  if (SHOTS && SHOTLIST.length) {
    const rows = SHOTLIST.map(s => `<figure><img src="${s.name}.png" loading="lazy"><figcaption>${s.name.replace(/--/, ' · ')}<br>${s.caption}</figcaption></figure>`).join('\n');
    await Deno.writeTextFile(SHOTS + '/index.html', `<!doctype html><meta charset="utf-8"><title>3E built — editing inside a video and a book</title>
<style>body{font:14px system-ui;margin:16px;background:#f3eff1}figure{display:inline-block;vertical-align:top;margin:8px;width:300px}
img{max-width:300px;max-height:420px;border:1px solid #ccc;background:#fff}figcaption{font-size:12px}</style>
<h1>Editing inside a video and a book on a device (a0.7.1, 3E, as built)</h1><p>tests/app_media_edit.mjs, by touch, in the five forms, the device's limits on.</p>${rows}`);
  }
  await dev.close();
  if (!counts().failed) await Deno.remove(RUN, {recursive: true}).catch(() => {});   // a red keeps its photographs
}
done();
